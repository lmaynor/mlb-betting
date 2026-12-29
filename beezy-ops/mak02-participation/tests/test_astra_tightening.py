"""Tests for Dec 29, 2026 S2 Astra tightening:
  1. Book-side quote_ts parsing & line_consensus aggregates (instrumentation only)
  2. Power/log de-vig shadow properties
  3. construct_price devig_power_p / devig_abs_diff pairing
  4. decide_s2 fails closed on midpoint_single_book_shadow (not in exemption set)
  5. S2Engine send path journals book-age instrumentation fields without gating
"""

from __future__ import annotations

import json

import pytest

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
from consensus_tape import MAX_PAIR_SUM, TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal
from pricing_construction import construct_price, line_consensus
from s2_config import S2Config
from s2_decide import (
    S2LegInput,
    S2RFQInput,
    S2_ABSTAIN,
    S2_BOOK_COUNT,
    S2_QUOTE,
    decide_s2,
)
from s2_engine import S2Engine

NOW = 1798300000.0
TIP = NOW + 3600.0
EV_CHI_MIA = "nba:2026-12-26-CHI-MIA"


def _trow(
    tk: str,
    book: str,
    side: str,
    prob: float,
    t: float,
    *,
    bb_event: str = EV_CHI_MIA,
    quote_ts: float | None = None,
) -> dict:
    row = {
        "tk": tk,
        "book": book,
        "side": side,
        "prob": prob,
        "t": t,
        "bb_event": bb_event,
        "period": "full",
        "removed": False,
        "is_placeholder_cap": False,
    }
    if quote_ts is not None:
        row["quote_ts"] = quote_ts
    return row


def _pair_t(tk: str, book: str, py: float, pn: float, t: float, **kw) -> list[dict]:
    return [
        _trow(tk, book, "yes", py, t, **kw),
        _trow(tk, book, "no", pn, t, **kw),
    ]


def _write_tape(path, rows: list[dict]) -> TapeConsensus:
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return TapeConsensus(str(path), catalog_path="")


class _RecordingTransport:
    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"vq-{rfq_id}", 5.0

    def get_quote(self, venue_quote_id: str):
        return {"id": venue_quote_id, "no_contracts_fp": "10.00"}

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono: float | None = None):
        self.confirmed.append((venue_quote_id, rfq_id))

    def get_market(self, ticker: str):
        return {"ticker": ticker, "status": "active"}


def test_quote_ts_parsing_and_aggregates(tmp_path):
    tk = "KXNBATOTAL-26DEC26CHIMIA-225"
    rows = [
        _trow(tk, "dk", "yes", 0.52, NOW - 10.0, quote_ts=(NOW - 70.0) * 1000.0),
        _trow(tk, "dk", "no", 0.48, NOW - 10.0, quote_ts=(NOW - 50.0) * 1000.0),
        _trow(tk, "fd", "yes", 0.50, NOW - 10.0),
        _trow(tk, "fd", "no", 0.50, NOW - 10.0),
    ]
    tape = _write_tape(tmp_path / "tape.jsonl", rows)
    raw = tape.raw_books_for_ticker(tk)
    assert raw is not None
    assert raw["fd"]["yes"].quote_ts is None
    assert raw["fd"]["no"].quote_ts is None
    assert raw["dk"]["yes"].quote_ts == pytest.approx(NOW - 70.0)
    assert raw["dk"]["no"].quote_ts == pytest.approx(NOW - 50.0)

    lc = line_consensus(raw, now=NOW, max_age_s=600.0, pair_sum_cap=MAX_PAIR_SUM)
    assert lc is not None
    assert lc["oldest_quote_ts"] == pytest.approx(NOW - 70.0)
    assert lc["newest_quote_ts"] == pytest.approx(NOW - 50.0)
    assert lc["n_quote_missing"] == 1
    assert lc["n_books"] == 2
    assert lc["p"] == pytest.approx(0.51, abs=1e-12)


def test_power_devig_properties(tmp_path):
    tk_fav = "KXNBATOTAL-26DEC26CHIMIA-221"
    tk_dog = "KXNBATOTAL-26DEC26CHIMIA-222"
    tk_even = "KXNBATOTAL-26DEC26CHIMIA-223"
    rows = (
        _pair_t(tk_fav, "dk", 0.55, 0.50, NOW - 10.0)
        + _pair_t(tk_dog, "dk", 0.45, 0.60, NOW - 10.0)
        + _pair_t(tk_even, "dk", 0.50, 0.50, NOW - 10.0)
    )
    tape = _write_tape(tmp_path / "tape.jsonl", rows)

    lc_fav = line_consensus(tape.raw_books_for_ticker(tk_fav), now=NOW, max_age_s=600.0, pair_sum_cap=MAX_PAIR_SUM)
    assert lc_fav is not None
    assert lc_fav["p"] == pytest.approx(0.55 / 1.05, abs=1e-12)
    assert lc_fav["p_power"] > lc_fav["p"]

    lc_dog = line_consensus(tape.raw_books_for_ticker(tk_dog), now=NOW, max_age_s=600.0, pair_sum_cap=MAX_PAIR_SUM)
    assert lc_dog is not None
    assert lc_dog["p_power"] < lc_dog["p"]

    lc_even = line_consensus(tape.raw_books_for_ticker(tk_even), now=NOW, max_age_s=600.0, pair_sum_cap=MAX_PAIR_SUM)
    assert lc_even is not None
    assert lc_even["p_power"] == pytest.approx(0.5, abs=1e-12)
    assert lc_even["p"] == pytest.approx(0.5, abs=1e-12)


def test_construct_price_devig_pair(tmp_path):
    low_tk = "KXNBATOTAL-26DEC26CHIMIA-224"
    high_tk = "KXNBATOTAL-26DEC26CHIMIA-226"
    rows = (
        _pair_t(low_tk, "dk", 0.55, 0.49, NOW - 10.0)
        + _pair_t(low_tk, "fd", 0.54, 0.50, NOW - 10.0)
        + _pair_t(high_tk, "dk", 0.49, 0.55, NOW - 10.0)
        + _pair_t(high_tk, "fd", 0.50, 0.54, NOW - 10.0)
    )
    tape = _write_tape(tmp_path / "tape.jsonl", rows)
    low_books = tape.raw_books_for_ticker(low_tk)
    high_books = tape.raw_books_for_ticker(high_tk)

    lc_low = line_consensus(low_books, now=NOW, max_age_s=600.0, pair_sum_cap=1.085)
    lc_high = line_consensus(high_books, now=NOW, max_age_s=600.0, pair_sum_cap=1.085)
    assert lc_low is not None and lc_high is not None
    expected_power = (lc_low["p_power"] + lc_high["p_power"]) / 2.0

    res = construct_price(
        direct_books=None,
        low_books=low_books,
        high_books=high_books,
        now=NOW,
        max_age_s=600.0,
        market="total",
    )
    assert res is not None
    assert res["devig_power_p"] == pytest.approx(expected_power, abs=1e-12)
    assert res["devig_abs_diff"] == pytest.approx(abs(res["p_cons_yes"] - res["devig_power_p"]), abs=1e-12)


def test_decide_shadow_tag_not_exempt():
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
        n_books=1,
        price_source="midpoint_single_book_shadow",
    )
    rfq = S2RFQInput(
        rfq_id="rfq-shadow-not-exempt",
        market_ticker="KXMVECROSS-S2",
        legs=(leg1, leg2),
        target_cost_dollars=10.0,
    )
    d = decide_s2(rfq, NOW, book_counts={leg1.ticker: 3, leg2.ticker: 1})
    assert d.action == S2_ABSTAIN
    assert d.reason == S2_BOOK_COUNT


def test_engine_send_journals_book_ages(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecordingTransport()
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(
        j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        rfq_stamped = S2RFQInput(
            "rfq-book-ages-stamped",
            "KXMVECROSS-S2",
            (
                S2LegInput(
                    "L1", "yes", "nba", "nba:2026-12-26:CHI@MIA",
                    0.70, NOW - 120.0, TIP, "pregame", n_books=3,
                    source_quote_ts=NOW - 420.0,
                ),
                S2LegInput(
                    "L2", "yes", "nba", "nba:2026-12-26:POR@BOS",
                    0.50, NOW - 300.0, TIP, "pregame", n_books=3,
                    source_quote_ts=NOW - 600.0,
                ),
            ),
            target_cost_dollars=10.0,
        )
        d1 = eng.process_rfq(rfq_stamped, snapshot_ts=NOW, now=NOW)
        assert d1.action == S2_QUOTE
        assert len(t.sent) == 1
        row1 = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_send_freshness_ok' AND ref = ?",
            ("rfq-book-ages-stamped",),
        ).fetchone()
        assert row1 is not None
        p1 = json.loads(row1["payload_json"])
        assert p1["oldest_constituent_age_s"] == pytest.approx(300.0, abs=0.01)
        assert p1["snapshot_data_ts"] == pytest.approx(NOW - 120.0)
        assert p1["snapshot_data_age_s"] == pytest.approx(120.0, abs=0.01)
        assert p1["oldest_constituent_book_age_s"] == pytest.approx(p1["oldest_constituent_age_s"] + 300.0, abs=0.01)
        assert p1["snapshot_book_data_ts"] == pytest.approx(NOW - 420.0)
        assert p1["snapshot_book_data_age_s"] == pytest.approx(420.0, abs=0.01)
        assert p1["book_stamps_legs"] == 2
        assert p1["book_age_complete"] is True

        # Second case: no quote timestamps on any leg; instrumentation never gates.
        # Fresh game keys so per-game cap doesn't block the second quote.
        rfq_missing = S2RFQInput(
            "rfq-book-ages-missing",
            "KXMVECROSS-S2",
            (
                S2LegInput(
                    "L3", "yes", "nba", "nba:2026-12-26:NYK@LAL",
                    0.70, NOW - 120.0, TIP, "pregame", n_books=3,
                    source_quote_ts=None,
                ),
                S2LegInput(
                    "L4", "yes", "nba", "nba:2026-12-26:DEN@PHX",
                    0.50, NOW - 300.0, TIP, "pregame", n_books=3,
                    source_quote_ts=None,
                ),
            ),
            target_cost_dollars=10.0,
        )
        d2 = eng.process_rfq(rfq_missing, snapshot_ts=NOW, now=NOW)
        assert d2.action == S2_QUOTE
        assert len(t.sent) == 2
        row2 = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_send_freshness_ok' AND ref = ?",
            ("rfq-book-ages-missing",),
        ).fetchone()
        assert row2 is not None
        p2 = json.loads(row2["payload_json"])
        assert p2["oldest_constituent_book_age_s"] is None
        assert p2["snapshot_book_data_ts"] is None
        assert p2["snapshot_book_data_age_s"] is None
        assert p2["book_stamps_legs"] == 0
        assert p2["book_age_complete"] is False
    finally:
        eng.ledger.close()
        j.close()
