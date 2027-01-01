"""Tests for S2 game-market midpoint pricing construction.

Covers TapeConsensus additive helpers (`raw_books_for_ticker`, `raw_books_for_key`,
`construction_plan`), `pricing_construction` (`line_consensus`, `construct_price`),
`S2LegInput` trailing fields, and `S2Runner._build_leg_inputs_partial` integration.
"""

from __future__ import annotations

import json

import pytest

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from pricing_construction import (
    BRACKET_MAX_PAIR_SUM,
    BRACKET_SYNC_MAX_S,
    CORROBORATION_TOL,
    KEY_NUMBER_GAP_FLAG,
    NBA_GAP_REJECT,
    PRICE_SOURCE_TAGS,
    construct_price,
    line_consensus,
)
from s2_config import S2Config
from s2_decide import (
    S2LegInput,
    S2RFQInput,
    S2_ABSTAIN,
    S2_BOOK_COUNT,
    S2_FV_MISSING,
    S2_LEG_BUILD_FAILED,
    S2_QUOTE,
    decide_s2,
)
from s2_engine import S2Engine
from s2_runner import S2Runner

NOW = 1798300000.0
TIP = NOW + 3600.0
EV_CHI_MIA = "nba:2026-12-26-CHI-MIA"
EV_POR_BOS = "nba:2026-12-26-POR-BOS"


class _FakeTransport:
    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.venue_quotes: dict[str, dict] = {}
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        vid = f"vq-{rfq_id}"
        self.venue_quotes[vid] = {
            "id": vid,
            "rfq_id": rfq_id,
            "status": "open",
            "no_contracts_fp": "13.00",
        }
        return vid, 5.0

    def get_quote(self, venue_quote_id: str):
        return self.venue_quotes.get(venue_quote_id)

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono=None):
        self.confirmed.append((venue_quote_id, rfq_id))

    def get_market(self, ticker: str):
        return {"ticker": ticker, "status": "active"}


def _trow(
    tk: str,
    book: str,
    side: str,
    prob: float,
    t: float,
    *,
    bb_event: str = EV_CHI_MIA,
    period: str = "full",
    removed: bool = False,
    is_placeholder_cap: bool = False,
    quote_ts: float | None = None,
) -> dict:
    row = {
        "tk": tk,
        "book": book,
        "side": side,
        "prob": prob,
        "t": t,
        "bb_event": bb_event,
        "period": period,
        "removed": removed,
        "is_placeholder_cap": is_placeholder_cap,
    }
    if quote_ts is not None:
        row["quote_ts"] = quote_ts
    return row


def _krow(
    book: str,
    side: str,
    prob: float,
    t: float,
    *,
    bb_event: str = EV_CHI_MIA,
    market: str,
    period: str = "full",
    line: float,
    team: str | None = None,
    player: str | None = None,
    removed: bool = False,
    is_placeholder_cap: bool = False,
) -> dict:
    return {
        "tk": None,
        "book": book,
        "side": side,
        "prob": prob,
        "t": t,
        "bb_event": bb_event,
        "market": market,
        "period": period,
        "line": line,
        "team": team,
        "player": player,
        "removed": removed,
        "is_placeholder_cap": is_placeholder_cap,
    }


def _pair_t(tk: str, book: str, py: float, pn: float, t: float, **kw) -> list[dict]:
    return [
        _trow(tk, book, "yes", py, t, **kw),
        _trow(tk, book, "no", pn, t, **kw),
    ]


def _pair_k(book: str, py: float, pn: float, t: float, **kw) -> list[dict]:
    return [
        _krow(book, "yes", py, t, **kw),
        _krow(book, "no", pn, t, **kw),
    ]


def _write_tape(path, rows: list[dict]) -> TapeConsensus:
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return TapeConsensus(str(path), catalog_path="")


def _make_runner(tmp_path, rows: list[dict], snap_games: dict[str, GameState]):
    tape_path = tmp_path / "tape.jsonl"
    tape = _write_tape(tape_path, rows)
    j = Journal(str(tmp_path / "journal.sqlite3"))
    t = _FakeTransport()
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(
        j,
        cfg=cfg,
        transport=t,
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
        mono_clock=lambda: 100.0,
        state_dir=str(tmp_path),
    )
    snap = GameStateSnapshot(games=snap_games, fetched_at=NOW)
    runner = S2Runner(
        engine=eng,
        journal=j,
        tape=tape,
        espn_state=lambda: snap,
        client=t,
        transport=t,
        s2_cfg=cfg,
        clock=lambda: NOW,
        mono_clock=lambda: 100.0,
    )
    return j, t, eng, runner, snap


def _default_snap_games() -> dict[str, GameState]:
    return {
        "nba:2026-12-26:CHI@MIA": GameState(
            "nba:2026-12-26:CHI@MIA", "e1", TIP, "pre", "STATUS_SCHEDULED", "MIA", "CHI"
        ),
        "nba:2026-12-26:POR@BOS": GameState(
            "nba:2026-12-26:POR@BOS", "e2", TIP, "pre", "STATUS_SCHEDULED", "BOS", "POR"
        ),
    }


def _close(j, eng):
    eng.ledger.close()
    j.close()


# --- 1. Full-total midpoint via bracket tickers ---

def test_full_total_midpoint_bracket_tickers(tmp_path):
    demanded = "KXNBATOTAL-26DEC26CHIMIA-225"
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    rows = (
        _pair_t(low_tk, "dk", 0.54, 0.50, NOW - 20.0)
        + _pair_t(high_tk, "fd", 0.50, 0.54, NOW - 10.0)
    )
    j, _t, eng, runner, snap = _make_runner(tmp_path, rows, _default_snap_games())
    try:
        plan = runner.tape.construction_plan(demanded)
        assert plan == {
            "kind": "tickered_total",
            "market": "total",
            "period": "full",
            "demanded_ticker": demanded,
            "low_ticker": low_tk,
            "high_ticker": high_tk,
        }
        p_low = 0.54 / 1.04
        p_high = 0.50 / 1.04
        expected_mid = (p_low + p_high) / 2.0

        built, bc, complete, _failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBATOTAL-26DEC26CHIMIA", "market_ticker": demanded, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        assert len(built) == 1
        leg = built[0]
        assert leg.price_source == "midpoint_bracket"
        assert leg.p_cons_yes == pytest.approx(expected_mid, abs=1e-12)
        assert leg.source_ts == pytest.approx(NOW - 20.0)
        assert leg.n_books == 2
        assert bc[demanded] == 2
        assert leg.bracket_gap == pytest.approx(p_low - p_high, abs=1e-12)
        assert leg.max_bracket_age_sec == pytest.approx(20.0)
        assert leg.bracket_sync_delta_sec == pytest.approx(10.0)
        assert leg.key_number_flag is False
    finally:
        _close(j, eng)


# --- 2. Keyed spread midpoint + sign mapping ---

def test_keyed_spread_midpoint_sign_mapping(tmp_path):
    # Kalshi CHI5 = "CHI wins by 5+" -> floor 4.5, keyed line -4.5.
    # Low bracket (higher prob): margin > 3.5 -> keyed line -3.5 (F - 1).
    # High bracket (lower prob): margin > 5.5 -> keyed line -5.5 (F + 1).
    demanded = "KXNBASPREAD-26DEC26CHIMIA-CHI5"
    rows = (
        _pair_k("dk", 0.56, 0.48, NOW - 15.0, market="spread", period="full", team="CHI", line=-3.5)
        + _pair_k("fd", 0.52, 0.52, NOW - 10.0, market="spread", period="full", team="CHI", line=-5.5)
    )
    j, _t, eng, runner, snap = _make_runner(tmp_path, rows, _default_snap_games())
    try:
        plan = runner.tape.construction_plan(demanded)
        assert plan == {
            "kind": "keyed",
            "market": "spread",
            "period": "full",
            "demanded_key": (EV_CHI_MIA, "spread", "full", "CHI", -4.5),
            "low_key": (EV_CHI_MIA, "spread", "full", "CHI", -3.5),
            "high_key": (EV_CHI_MIA, "spread", "full", "CHI", -5.5),
        }
        p_low = 0.56 / 1.04
        p_high = 0.52 / 1.04
        expected_mid = (p_low + p_high) / 2.0

        built, bc, complete, _failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBASPREAD-26DEC26CHIMIA", "market_ticker": demanded, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        leg = built[0]
        assert leg.price_source == "midpoint_bracket"
        assert leg.p_cons_yes == pytest.approx(expected_mid, abs=1e-12)
        assert leg.bracket_gap == pytest.approx(p_low - p_high, abs=1e-12)
        assert bc[demanded] == 2
        # raw_books_for_key must not claim or poison anything
        assert runner.tape.keying_report()["claimed_keys"] == 0
        assert runner.tape.keying_report()["poisoned_keys"] == 0
    finally:
        _close(j, eng)


# --- 3. Keyed 1H total midpoint ---

def test_keyed_1h_total_midpoint(tmp_path):
    demanded = "KXNBA1HTOTAL-26DEC26CHIMIA-112"
    rows = (
        _pair_k("dk", 0.54, 0.50, NOW - 25.0, market="total", period="1h", line=110.5)
        + _pair_k("fd", 0.50, 0.54, NOW - 20.0, market="total", period="1h", line=112.5)
    )
    j, _t, eng, runner, snap = _make_runner(tmp_path, rows, _default_snap_games())
    try:
        plan = runner.tape.construction_plan(demanded)
        assert plan["kind"] == "keyed"
        assert plan["market"] == "total"
        assert plan["period"] == "1h"
        assert plan["demanded_key"] == (EV_CHI_MIA, "total", "1h", "", 111.5)
        assert plan["low_key"] == (EV_CHI_MIA, "total", "1h", "", 110.5)
        assert plan["high_key"] == (EV_CHI_MIA, "total", "1h", "", 112.5)

        built, _bc, complete, _failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBA1HTOTAL-26DEC26CHIMIA", "market_ticker": demanded, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        assert built[0].price_source == "midpoint_bracket"
        assert built[0].p_cons_yes == pytest.approx(((0.54 / 1.04) + (0.50 / 1.04)) / 2.0, abs=1e-12)
    finally:
        _close(j, eng)


# --- 4. Team-total midpoint ---

def test_team_total_midpoint(tmp_path):
    demanded = "KXNBATEAMTOTAL-26DEC26CHIMIA-CHI115"
    rows = (
        _pair_k("dk", 0.57, 0.47, NOW - 15.0, market="team_total", period="full", team="CHI", line=113.5)
        + _pair_k("fd", 0.49, 0.55, NOW - 12.0, market="team_total", period="full", team="CHI", line=115.5)
    )
    j, _t, eng, runner, snap = _make_runner(tmp_path, rows, _default_snap_games())
    try:
        plan = runner.tape.construction_plan(demanded)
        assert plan["kind"] == "keyed"
        assert plan["market"] == "team_total"
        assert plan["low_key"] == (EV_CHI_MIA, "team_total", "full", "CHI", 113.5)
        assert plan["high_key"] == (EV_CHI_MIA, "team_total", "full", "CHI", 115.5)

        # Gap is (0.57-0.49)/1.04 = 0.0769 > NBA_GAP_REJECT (0.075), which applies
        # to "total" and "spread" ONLY — team_total must still price and flag key_number_flag.
        built, _bc, complete, _failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBATEAMTOTAL-26DEC26CHIMIA", "market_ticker": demanded, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        leg = built[0]
        assert leg.price_source == "midpoint_bracket"
        assert leg.p_cons_yes == pytest.approx(((0.57 / 1.04) + (0.49 / 1.04)) / 2.0, abs=1e-12)
        assert leg.bracket_gap > NBA_GAP_REJECT
        assert leg.key_number_flag is True
    finally:
        _close(j, eng)


# --- 5. Same single book on both brackets ---

def test_single_book_both_brackets(tmp_path):
    demanded = "KXNBATOTAL-26DEC26CHIMIA-225"
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    rows = (
        _pair_t(low_tk, "dk", 0.54, 0.50, NOW - 10.0)
        + _pair_t(high_tk, "dk", 0.50, 0.54, NOW - 10.0)
    )
    tape = _write_tape(tmp_path / "tape.jsonl", rows)
    res = construct_price(
        direct_books=tape.raw_books_for_ticker(demanded),
        low_books=tape.raw_books_for_ticker(low_tk),
        high_books=tape.raw_books_for_ticker(high_tk),
        now=NOW,
        max_age_s=600.0,
        market="total",
    )
    assert res is not None
    assert res["price_source"] == "midpoint_single_book_shadow"
    assert res["n_books"] == 1
    assert res["p_cons_yes"] == pytest.approx(((0.54 / 1.04) + (0.50 / 1.04)) / 2.0, abs=1e-12)
    assert res["bracket_low_books"] == ["dk"]
    assert res["bracket_high_books"] == ["dk"]
    assert res["bracket_low_p"] == pytest.approx(0.54 / 1.04)
    assert res["bracket_high_p"] == pytest.approx(0.50 / 1.04)
    assert res["devig_power_p"] is not None and res["devig_abs_diff"] >= 0.0


# --- 6. Corroboration pass ---

def test_corroboration_pass_uses_direct_price(tmp_path):
    demanded = "KXNBATOTAL-26DEC26CHIMIA-225"
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    # midpoint = (0.52 + 0.48) / 2 = 0.50; direct = 0.51 -> |0.51 - 0.50| = 0.01 <= 0.015
    rows = (
        _pair_t(demanded, "mgm", 0.51, 0.49, NOW - 5.0)
        + _pair_t(low_tk, "dk", 0.52, 0.48, NOW - 10.0)
        + _pair_t(high_tk, "fd", 0.48, 0.52, NOW - 10.0)
    )
    tape = _write_tape(tmp_path / "tape.jsonl", rows)
    res = construct_price(
        direct_books=tape.raw_books_for_ticker(demanded),
        low_books=tape.raw_books_for_ticker(low_tk),
        high_books=tape.raw_books_for_ticker(high_tk),
        now=NOW,
        max_age_s=600.0,
        market="total",
    )
    assert res is not None
    assert res["price_source"] == "direct_1book_corroborated"
    assert res["p_cons_yes"] == pytest.approx(0.51, abs=1e-12)
    assert res["source_ts"] == pytest.approx(NOW - 5.0)
    assert res["n_books"] == 3
    assert abs(0.51 - 0.50) <= CORROBORATION_TOL


# --- 7. Corroboration fail ---

def test_corroboration_fail_returns_none(tmp_path):
    demanded = "KXNBATOTAL-26DEC26CHIMIA-225"
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    # midpoint = 0.50; direct = 0.52 -> |0.52 - 0.50| = 0.02 > 0.015
    rows = (
        _pair_t(demanded, "mgm", 0.52, 0.48, NOW - 5.0)
        + _pair_t(low_tk, "dk", 0.52, 0.48, NOW - 10.0)
        + _pair_t(high_tk, "fd", 0.48, 0.52, NOW - 10.0)
    )
    tape = _write_tape(tmp_path / "tape.jsonl", rows)
    res = construct_price(
        direct_books=tape.raw_books_for_ticker(demanded),
        low_books=tape.raw_books_for_ticker(low_tk),
        high_books=tape.raw_books_for_ticker(high_tk),
        now=NOW,
        max_age_s=600.0,
        market="total",
    )
    assert res is None


# --- 8. Direct 1 book, no brackets ---

def test_direct_one_book_no_brackets_unpriced(tmp_path):
    demanded = "KXNBATOTAL-26DEC26CHIMIA-225"
    rows = _pair_t(demanded, "mgm", 0.50, 0.50, NOW - 5.0)
    j, _t, eng, runner, snap = _make_runner(tmp_path, rows, _default_snap_games())
    try:
        built, _bc, complete, _failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBATOTAL-26DEC26CHIMIA", "market_ticker": demanded, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert built == []
        assert complete is False
    finally:
        _close(j, eng)


# --- 9. Monotonicity violation ---

@pytest.mark.parametrize("p_low,p_high", [(0.50, 0.50), (0.48, 0.52)])
def test_monotonicity_violation_unpriced(tmp_path, p_low, p_high):
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    rows = (
        _pair_t(low_tk, "dk", p_low, 1.0 - p_low, NOW - 10.0)
        + _pair_t(high_tk, "fd", p_high, 1.0 - p_high, NOW - 10.0)
    )
    tape = _write_tape(tmp_path / "tape.jsonl", rows)
    assert construct_price(
        direct_books=None,
        low_books=tape.raw_books_for_ticker(low_tk),
        high_books=tape.raw_books_for_ticker(high_tk),
        now=NOW,
        max_age_s=600.0,
        market="total",
    ) is None


# --- 10. Bracket gap > 0.075 on a total ---

def test_bracket_gap_reject_total(tmp_path):
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    # gap = 0.58 - 0.50 = 0.08 > 0.075
    rows = (
        _pair_t(low_tk, "dk", 0.58, 0.42, NOW - 10.0)
        + _pair_t(high_tk, "fd", 0.50, 0.50, NOW - 10.0)
    )
    tape = _write_tape(tmp_path / "tape.jsonl", rows)
    assert construct_price(
        direct_books=None,
        low_books=tape.raw_books_for_ticker(low_tk),
        high_books=tape.raw_books_for_ticker(high_tk),
        now=NOW,
        max_age_s=600.0,
        market="total",
    ) is None
    assert construct_price(
        direct_books=None,
        low_books=tape.raw_books_for_ticker(low_tk),
        high_books=tape.raw_books_for_ticker(high_tk),
        now=NOW,
        max_age_s=600.0,
        market="spread",
    ) is None


# --- 11. Bracket sync delta > 120 s ---

def test_bracket_sync_delta_reject(tmp_path):
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    rows = (
        _pair_t(low_tk, "dk", 0.52, 0.48, NOW - (BRACKET_SYNC_MAX_S + 11.0))
        + _pair_t(high_tk, "fd", 0.48, 0.52, NOW - 10.0)
    )
    tape = _write_tape(tmp_path / "tape.jsonl", rows)
    assert construct_price(
        direct_books=None,
        low_books=tape.raw_books_for_ticker(low_tk),
        high_books=tape.raw_books_for_ticker(high_tk),
        now=NOW,
        max_age_s=600.0,
        market="total",
    ) is None


# --- 12. Stale bracket book (> 600 s) excluded; bracket empties ---

def test_stale_bracket_book_excluded(tmp_path):
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    rows = (
        _pair_t(low_tk, "dk", 0.52, 0.48, NOW - 601.0)
        + _pair_t(high_tk, "fd", 0.48, 0.52, NOW - 10.0)
    )
    tape = _write_tape(tmp_path / "tape.jsonl", rows)
    assert line_consensus(
        tape.raw_books_for_ticker(low_tk),
        now=NOW,
        max_age_s=600.0,
        pair_sum_cap=BRACKET_MAX_PAIR_SUM,
    ) is None
    assert construct_price(
        direct_books=None,
        low_books=tape.raw_books_for_ticker(low_tk),
        high_books=tape.raw_books_for_ticker(high_tk),
        now=NOW,
        max_age_s=600.0,
        market="total",
    ) is None


# --- 13. Overround book (pair sum 1.10) excluded from bracket ---

def test_overround_bracket_book_excluded_remaining_prices(tmp_path):
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    rows = (
        # Overround 1.10 (> 1.085): must be excluded from low bracket
        _pair_t(low_tk, "bov", 0.88, 0.22, NOW - 5.0)
        # Valid bracket book on low: fair 0.54 / 1.04
        + _pair_t(low_tk, "dk", 0.54, 0.50, NOW - 10.0)
        # Valid bracket book on high: fair 0.50 / 1.04
        + _pair_t(high_tk, "fd", 0.50, 0.54, NOW - 10.0)
    )
    tape = _write_tape(tmp_path / "tape.jsonl", rows)
    res = construct_price(
        direct_books=None,
        low_books=tape.raw_books_for_ticker(low_tk),
        high_books=tape.raw_books_for_ticker(high_tk),
        now=NOW,
        max_age_s=600.0,
        market="total",
    )
    assert res is not None
    assert res["price_source"] == "midpoint_bracket"
    assert res["n_books"] == 2
    assert res["p_cons_yes"] == pytest.approx(((0.54 / 1.04) + (0.50 / 1.04)) / 2.0, abs=1e-12)


# --- 14. Strict precedence: demanded line with 3 fresh books ---

def test_strict_precedence_direct_3_books(tmp_path):
    demanded = "KXNBATOTAL-26DEC26CHIMIA-225"
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    rows = (
        _pair_t(demanded, "dk", 0.60, 0.40, NOW - 10.0)
        + _pair_t(demanded, "fd", 0.62, 0.38, NOW - 8.0)
        + _pair_t(demanded, "mgm", 0.64, 0.36, NOW - 5.0)
        # Brackets would yield a very different midpoint if used
        + _pair_t(low_tk, "dk", 0.35, 0.65, NOW - 10.0)
        + _pair_t(high_tk, "fd", 0.30, 0.70, NOW - 10.0)
    )
    j, _t, eng, runner, snap = _make_runner(tmp_path, rows, _default_snap_games())
    try:
        built, bc, complete, _failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBATOTAL-26DEC26CHIMIA", "market_ticker": demanded, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        leg = built[0]
        assert leg.price_source == "direct_2book"
        assert leg.p_cons_yes == pytest.approx(0.62, abs=1e-12)
        assert leg.source_ts == pytest.approx(NOW - 10.0)
        assert bc[demanded] == 3
        assert leg.bracket_gap is None
    finally:
        _close(j, eng)


# --- 15. Direct exactly 2 valid fresh books -> no construction; BOOK_COUNT ---

def test_direct_two_books_no_construction_book_count(tmp_path):
    demanded = "KXNBATOTAL-26DEC26CHIMIA-225"
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    ml_tk = "KXNBAGAME-26DEC26PORBOS-POR"
    rows = (
        # Direct 2 valid fresh books on demanded total
        _pair_t(demanded, "dk", 0.50, 0.50, NOW - 10.0)
        + _pair_t(demanded, "fd", 0.52, 0.48, NOW - 8.0)
        # Valid brackets present (with 3+ distinct books total) — must NOT be used!
        + _pair_t(low_tk, "dk", 0.53, 0.47, NOW - 10.0)
        + _pair_t(low_tk, "brs", 0.53, 0.47, NOW - 10.0)
        + _pair_t(high_tk, "mgm", 0.49, 0.51, NOW - 10.0)
        # Second leg (direct 3-book ML)
        + _pair_t(ml_tk, "dk", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(ml_tk, "fd", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(ml_tk, "mgm", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
    )
    j, _t, eng, runner, snap = _make_runner(tmp_path, rows, _default_snap_games())
    try:
        built, bc, _complete, _failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBATOTAL-26DEC26CHIMIA", "market_ticker": demanded, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert len(built) == 1
        # OPS-226 RUL-20261231 Q3 (G.5.a): fresh 2-book direct game leg (<= 90s carry)
        # is priced via tape_carry_90s rather than constructed from brackets or left unpriced.
        assert built[0].price_source == "tape_carry_90s"
        assert built[0].anchor_source == "last_known_tape"
        assert built[0].approx_kind == "last_known_anchor"
        assert built[0].n_books == 2
        assert bc[demanded] == 2

        d = runner.on_rfq_created(
            {
                "id": "rfq-2book-no-construct",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBATOTAL-26DEC26CHIMIA", "market_ticker": demanded, "side": "yes"},
                    {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": ml_tk, "side": "yes"},
                ],
                "target_cost_dollars": "10.00",
            },
            received_ts=NOW,
        )
        assert d.action == S2_QUOTE
    finally:
        _close(j, eng)


# --- 16. Runner-level QUOTE with midpoint total + direct ML, journal legs_json ---

def test_runner_quote_journal_legs_json_tags(tmp_path):
    ml_tk = "KXNBAGAME-26DEC26PORBOS-POR"
    demanded_total = "KXNBATOTAL-26DEC26CHIMIA-225"
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"

    # Combo fair YES = 0.60 * 0.50 = 0.30 -> fair NO = 0.70 (inside S2 primary [0.603, 0.90]).
    # Give brackets 3 distinct books (dk, fd on low; mgm on high) so constructed n_books = 3
    # satisfies S2Config.min_books_per_leg = 3.
    # gap = 0.525 - 0.475 = 0.050 > KEY_NUMBER_GAP_FLAG (0.045) -> key_number_flag True.
    rows = (
        _pair_t(ml_tk, "dk", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(ml_tk, "fd", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(ml_tk, "mgm", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(low_tk, "dk", 0.525, 0.475, NOW - 30.0, bb_event=EV_CHI_MIA)
        + _pair_t(low_tk, "fd", 0.525, 0.475, NOW - 25.0, bb_event=EV_CHI_MIA)
        + _pair_t(high_tk, "mgm", 0.475, 0.525, NOW - 15.0, bb_event=EV_CHI_MIA)
    )
    j, t, eng, runner, _snap = _make_runner(tmp_path, rows, _default_snap_games())
    try:
        d = runner.on_rfq_created(
            {
                "id": "rfq-midpoint-quote",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": ml_tk, "side": "yes"},
                    {"event_ticker": "KXNBATOTAL-26DEC26CHIMIA", "market_ticker": demanded_total, "side": "yes"},
                ],
                "target_cost_dollars": "10.00",
            },
            received_ts=NOW,
        )
        assert d.action == S2_QUOTE
        assert d.fair_no == pytest.approx(0.70, abs=1e-9)
        assert len(t.sent) == 1

        row = j._c.execute(
            "SELECT legs_json FROM decisions WHERE rfq_id = ?", ("rfq-midpoint-quote",)
        ).fetchone()
        assert row is not None
        legs = json.loads(row["legs_json"])
        by_tk = {l["ticker"]: l for l in legs}

        ml_leg = by_tk[ml_tk]
        assert ml_leg["price_source"] == "direct_2book"
        assert ml_leg["bracket_gap"] is None
        assert ml_leg["key_number_flag"] is False
        assert ml_leg["prot_p_c"] is None

        tot_leg = by_tk[demanded_total]
        assert tot_leg["price_source"] == "midpoint_bracket"
        assert tot_leg["p_cons_yes"] == pytest.approx(0.50, abs=1e-12)
        assert tot_leg["bracket_gap"] == pytest.approx(0.050, abs=1e-12)
        assert tot_leg["max_bracket_age_sec"] == pytest.approx(30.0, abs=1e-9)
        assert tot_leg["bracket_sync_delta_sec"] == pytest.approx(15.0, abs=1e-9)
        assert tot_leg["key_number_flag"] is (0.050 > KEY_NUMBER_GAP_FLAG)
        assert tot_leg["prot_p_c"] is None
    finally:
        _close(j, eng)


# --- Additional edge checks ---

def test_construction_plan_ineligible_classes(tmp_path):
    tape = _write_tape(tmp_path / "tape.jsonl", [])
    assert tape.construction_plan("KXNBAGAME-26DEC26CHIMIA-CHI") is None
    assert tape.construction_plan("KXNBAPTS-26DEC26PORWAS-PORDCLINGAN23-10") is None
    assert tape.construction_plan("KXNBAPTSPROT-26DEC26PORWAS-PORDCLINGAN23-10") is None
    assert tape.construction_plan("KXNBATOTAL-26DEC26CHIMIA-ABC") is None
    assert tape.construction_plan("KXNBATOTAL-26DEC26CHIMIA-225-EXTRA") is None
    assert "midpoint_bracket" in PRICE_SOURCE_TAGS
    assert "direct_1book_corroborated" in PRICE_SOURCE_TAGS
    assert "midpoint_single_book_shadow" in PRICE_SOURCE_TAGS
    assert "midpoint_single_book_bracket" not in PRICE_SOURCE_TAGS


def test_bb_event_disagreement_fails_closed(tmp_path):
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    rows = (
        _pair_t(low_tk, "dk", 0.52, 0.48, NOW - 10.0, bb_event=EV_CHI_MIA)
        + _pair_t(high_tk, "fd", 0.48, 0.52, NOW - 10.0, bb_event=EV_POR_BOS)
    )
    tape = _write_tape(tmp_path / "tape.jsonl", rows)
    assert construct_price(
        direct_books=None,
        low_books=tape.raw_books_for_ticker(low_tk),
        high_books=tape.raw_books_for_ticker(high_tk),
        now=NOW,
        max_age_s=600.0,
        market="total",
    ) is None


def test_constructed_leg_without_espn_state_falls_through(tmp_path):
    demanded = "KXNBATOTAL-26DEC26CHIMIA-225"
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    rows = (
        _pair_t(low_tk, "dk", 0.54, 0.50, NOW - 10.0)
        + _pair_t(high_tk, "fd", 0.50, 0.54, NOW - 10.0)
    )
    j, _t, eng, runner, snap = _make_runner(tmp_path, rows, {})
    try:
        built, bc, complete, _failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBATOTAL-26DEC26CHIMIA", "market_ticker": demanded, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert built == []
        assert bc == {}
        assert complete is False
    finally:
        _close(j, eng)


# --- 17. Runner level: 1+1 midpoint brackets (n_books=2) + direct ML -> QUOTE ---

def test_runner_quote_midpoint_1plus1_nbooks_2(tmp_path):
    ml_tk = "KXNBAGAME-26DEC26PORBOS-POR"
    demanded_total = "KXNBATOTAL-26DEC26CHIMIA-225"
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"

    # Combo fair YES = 0.60 * 0.50 = 0.30 -> fair NO = 0.70 (inside S2 primary [0.603, 0.90]).
    # 1 book on low (dk) + 1 book on high (fd) -> n_books = 2 (< min_books_per_leg=3).
    rows = (
        _pair_t(ml_tk, "dk", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(ml_tk, "fd", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(ml_tk, "mgm", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(low_tk, "dk", 0.52, 0.48, NOW - 20.0, bb_event=EV_CHI_MIA)
        + _pair_t(high_tk, "fd", 0.48, 0.52, NOW - 10.0, bb_event=EV_CHI_MIA)
    )
    j, t, eng, runner, _snap = _make_runner(tmp_path, rows, _default_snap_games())
    try:
        d = runner.on_rfq_created(
            {
                "id": "rfq-midpoint-1plus1",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": ml_tk, "side": "yes"},
                    {"event_ticker": "KXNBATOTAL-26DEC26CHIMIA", "market_ticker": demanded_total, "side": "yes"},
                ],
                "target_cost_dollars": "10.00",
            },
            received_ts=NOW,
        )
        assert d.action == S2_QUOTE
        assert d.fair_no == pytest.approx(0.70, abs=1e-9)
        assert len(t.sent) == 1

        row = j._c.execute(
            "SELECT legs_json FROM decisions WHERE rfq_id = ?", ("rfq-midpoint-1plus1",)
        ).fetchone()
        by_tk = {l["ticker"]: l for l in json.loads(row["legs_json"])}
        assert by_tk[demanded_total]["price_source"] == "midpoint_bracket"
        assert by_tk[demanded_total]["n_books"] == 2
    finally:
        _close(j, eng)


# --- 18. Runner level: single-book brackets (n_books=1) are shadow-only ---

def test_runner_single_book_bracket_shadow_only(tmp_path):
    ml_tk = "KXNBAGAME-26DEC26PORBOS-POR"
    demanded_total = "KXNBATOTAL-26DEC26CHIMIA-225"
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"

    rows = (
        _pair_t(ml_tk, "dk", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(ml_tk, "fd", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(ml_tk, "mgm", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(low_tk, "dk", 0.52, 0.48, NOW - 15.0, bb_event=EV_CHI_MIA)
        + _pair_t(high_tk, "dk", 0.48, 0.52, NOW - 10.0, bb_event=EV_CHI_MIA)
    )
    j, t, eng, runner, _snap = _make_runner(tmp_path, rows, _default_snap_games())
    try:
        d = runner.on_rfq_created(
            {
                "id": "rfq-single-book-bracket",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": ml_tk, "side": "yes"},
                    {"event_ticker": "KXNBATOTAL-26DEC26CHIMIA", "market_ticker": demanded_total, "side": "yes"},
                ],
                "target_cost_dollars": "10.00",
            },
            received_ts=NOW,
        )
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_BOOK_COUNT
        assert len(t.sent) == 0

        row = j._c.execute(
            "SELECT legs_json FROM decisions WHERE rfq_id = ?", ("rfq-single-book-bracket",)
        ).fetchone()
        by_tk = {l["ticker"]: l for l in json.loads(row["legs_json"])}
        tot = by_tk[demanded_total]
        assert tot["price_source"] is None
        assert tot["shadow_price_source"] == "midpoint_single_book_shadow"
        assert tot["shadow_p_cons_yes"] == pytest.approx(0.50)
        assert tot["bracket_low_books"] == ["dk"]
        assert tot["bracket_high_books"] == ["dk"]
        assert tot["n_books"] == 1
    finally:
        _close(j, eng)


# --- 19. decide_s2 unit level: direct leg with n_books=2 still abstains S2_BOOK_COUNT ---

@pytest.mark.parametrize("price_source", ["direct_2book", None])
def test_decide_s2_direct_leg_nbooks_2_abstains(price_source):
    leg1 = S2LegInput(
        ticker="KXNBAGAME-26DEC26PORBOS-POR",
        side="yes",
        sport="nba",
        game_key="nba:2026-12-26:POR@BOS",
        p_cons_yes=0.60,
        source_ts=NOW - 10.0,
        game_start_ts=TIP,
        game_status="pregame",
        n_books=3,
        price_source="direct_2book",
    )
    leg2 = S2LegInput(
        ticker="KXNBATOTAL-26DEC26CHIMIA-225",
        side="yes",
        sport="nba",
        game_key="nba:2026-12-26:CHI@MIA",
        p_cons_yes=0.50,
        source_ts=NOW - 10.0,
        game_start_ts=TIP,
        game_status="pregame",
        n_books=2,
        price_source=price_source,
    )
    rfq = S2RFQInput(
        rfq_id="rfq-unit-direct-2",
        market_ticker="KXMVECROSS-S2",
        legs=(leg1, leg2),
        target_cost_dollars=10.0,
    )
    d = decide_s2(rfq, NOW, book_counts={leg1.ticker: 3, leg2.ticker: 2})
    assert d.action == S2_ABSTAIN
    assert d.reason == S2_BOOK_COUNT


# --- 20. decide_s2 unit level: constructed leg missing from book_counts dict abstains ---

def test_decide_s2_constructed_leg_missing_count_abstains():
    leg1 = S2LegInput(
        ticker="KXNBAGAME-26DEC26PORBOS-POR",
        side="yes",
        sport="nba",
        game_key="nba:2026-12-26:POR@BOS",
        p_cons_yes=0.60,
        source_ts=NOW - 10.0,
        game_start_ts=TIP,
        game_status="pregame",
        n_books=3,
        price_source="direct_2book",
    )
    leg2 = S2LegInput(
        ticker="KXNBATOTAL-26DEC26CHIMIA-225",
        side="yes",
        sport="nba",
        game_key="nba:2026-12-26:CHI@MIA",
        p_cons_yes=0.50,
        source_ts=NOW - 10.0,
        game_start_ts=TIP,
        game_status="pregame",
        n_books=2,
        price_source="midpoint_bracket",
    )
    rfq = S2RFQInput(
        rfq_id="rfq-unit-missing-bc",
        market_ticker="KXMVECROSS-S2",
        legs=(leg1, leg2),
        target_cost_dollars=10.0,
    )
    d = decide_s2(rfq, NOW, book_counts={leg1.ticker: 3})
    assert d.action == S2_ABSTAIN
    assert d.reason == S2_BOOK_COUNT


# --- 21. Runner level: corroborated leg with n_books=2 + direct ML -> QUOTE ---

def test_runner_quote_corroborated_nbooks_2(tmp_path):
    ml_tk = "KXNBAGAME-26DEC26PORBOS-POR"
    demanded_total = "KXNBATOTAL-26DEC26CHIMIA-225"
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"

    # Direct book: mgm at 0.51; bracket books: dk on both low (0.52) and high (0.48)
    # midpoint = 0.50; |0.51 - 0.50| = 0.01 <= 0.015; union {"mgm", "dk"} -> n_books = 2.
    # Combo fair YES = 0.60 * 0.51 = 0.306 -> fair NO = 0.694 (inside S2 primary [0.603, 0.90]).
    rows = (
        _pair_t(ml_tk, "dk", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(ml_tk, "fd", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(ml_tk, "mgm", 0.60, 0.40, NOW - 10.0, bb_event=EV_POR_BOS)
        + _pair_t(demanded_total, "mgm", 0.51, 0.49, NOW - 5.0, bb_event=EV_CHI_MIA)
        + _pair_t(low_tk, "dk", 0.52, 0.48, NOW - 10.0, bb_event=EV_CHI_MIA)
        + _pair_t(high_tk, "dk", 0.48, 0.52, NOW - 10.0, bb_event=EV_CHI_MIA)
    )
    j, t, eng, runner, _snap = _make_runner(tmp_path, rows, _default_snap_games())
    try:
        d = runner.on_rfq_created(
            {
                "id": "rfq-corroborated-n2",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": ml_tk, "side": "yes"},
                    {"event_ticker": "KXNBATOTAL-26DEC26CHIMIA", "market_ticker": demanded_total, "side": "yes"},
                ],
                "target_cost_dollars": "10.00",
            },
            received_ts=NOW,
        )
        assert d.action == S2_QUOTE
        assert d.fair_no == pytest.approx(0.694, abs=1e-9)
        assert len(t.sent) == 1

        row = j._c.execute(
            "SELECT legs_json FROM decisions WHERE rfq_id = ?", ("rfq-corroborated-n2",)
        ).fetchone()
        by_tk = {l["ticker"]: l for l in json.loads(row["legs_json"])}
        assert by_tk[demanded_total]["price_source"] == "direct_1book_corroborated"
        assert by_tk[demanded_total]["n_books"] == 2
    finally:
        _close(j, eng)


# --- 22. Runner level: constructed complete leg + leg failing build -> S2_LEG_BUILD_FAILED ---

def test_runner_constructed_plus_build_failed_reason(tmp_path):
    demanded_total = "KXNBATOTAL-26DEC26CHIMIA-225"
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    missing_tk = "KXNBAGAME-26DEC26PORBOS-POR"

    # Constructed total leg is complete with n_books=2; second leg has no tape rows at all.
    rows = (
        _pair_t(low_tk, "dk", 0.52, 0.48, NOW - 15.0, bb_event=EV_CHI_MIA)
        + _pair_t(high_tk, "fd", 0.48, 0.52, NOW - 10.0, bb_event=EV_CHI_MIA)
    )
    j, _t, eng, runner, _snap = _make_runner(tmp_path, rows, _default_snap_games())
    try:
        d = runner.on_rfq_created(
            {
                "id": "rfq-constructed-plus-missing",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBATOTAL-26DEC26CHIMIA", "market_ticker": demanded_total, "side": "yes"},
                    {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": missing_tk, "side": "yes"},
                ],
                "target_cost_dollars": "10.00",
            },
            received_ts=NOW,
        )
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_FV_MISSING
    finally:
        _close(j, eng)
