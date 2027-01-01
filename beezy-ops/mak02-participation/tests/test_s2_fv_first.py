"""Tests for S2 FV-first re-aim (OPS-226, Dec 29, 2026).

Covers sections A-G and all required cases in section I:
  1. Kalshi YYMMMDD event-date parsing regression
  2. Thin-edge margin floor pricing (largest tick clearing 0.01 + verified 0.035 fee)
  3. Margin floor binds -> S2_ABSTAIN_MARGIN_FLOOR
  4. FV legs exempt from book count; plain/shadow legs non-exempt
  5. Runner traced case (a): dark tape + serving artifact -> QUOTE via model_fv_prop
  6. Runner traced case (b): dark tape + no serving row -> S2_ABSTAIN_FV_MISSING
  7. Traced case (e): 1-book midpoint shadow leg yields no send
  8. ParlayAnchorClient unit tests (de-vig modal line, totals, credit cap, ambiguity, HTTP 500)
  9. Runner traced case (f): dark tape + serving row + ParlayAPI -> anchored_dist_prop / parlayapi
 10. ESPN stale-snapshot audit event and CLV actual reserve deduction
"""

from __future__ import annotations

import json
import math

import pytest

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
import candidate as cand
import consensus_tape
import parlay_anchor
import prop_pricing
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from pricing_construction import PRICE_SOURCE_TAGS
from s2_clv import S2ClvStore
from s2_config import S2Config
from s2_decide import (
    FV_PRICE_SOURCES,
    MARGIN_FLOOR,
    S2LegInput,
    S2RFQInput,
    S2_ABSTAIN,
    S2_BOOK_COUNT,
    S2_ESPN_SNAPSHOT_STALE,
    S2_FV_MISSING,
    S2_MARGIN_FLOOR,
    S2_QUOTE,
    decide_s2,
    verified_fee_per_unit,
)
from s2_engine import S2Engine
from s2_risk import S2RiskLedger
from s2_runner import S2Runner

NOW = 1798560000.0  # 2026-12-29T16:00:00Z
TIP = NOW + 3600.0  # 2026-12-29T17:00:00Z

HAND_PARAMS = {
    "reb": {
        "lg": {"lg_pace": 99.5, "miss_lg": 0.465},
        "links": {
            "2025-26": {"alpha": 0.024, "platt": [-0.05, 0.33]},
            "2026-27": {"alpha": 0.020, "platt": [-0.04, 0.29]},
        },
    },
    "ast": {
        "r_pop": 3.8,
        "s_hat": 0.90,
        "alpha_base": 0.08,
        "beta_cal": {"a": 0.05, "b": 0.41},
        "hinge": {"a": 0.00, "b": 0.30, "c": 0.33},
        "chosen_calibration": "new_hinge",
    },
    "tpm": {
        "r_pop": 1.9,
        "s_hat": 0.97,
        "alpha_base": 0.13,
        "beta_cal": {"a": 0.04, "b": 0.61},
        "hinge": {"a": 0.03, "b": 0.60, "c": 0.02},
        "chosen_calibration": "new_hinge",
    },
}

SYNTH_AST_ROW = {
    "rate36_mu": 6.2,
    "rate36_var": 0.35,
    "mu_comp": 32.0,
    "sd_comp": 3.2,
    "mu_blow": 27.0,
    "sd_blow": 3.8,
    "mu_ot": 36.0,
    "sd_ot": 3.5,
    "w_competitive": 0.70,
    "w_blowout": 0.24,
    "w_ot": 0.06,
}

SYNTH_TPM_ROW = {
    "rate36_mu": 3.2,
    "rate36_var": 0.25,
    "mu_comp": 31.0,
    "sd_comp": 3.0,
    "mu_blow": 26.0,
    "sd_blow": 3.5,
    "mu_ot": 35.0,
    "sd_ot": 3.0,
    "w_competitive": 0.72,
    "w_blowout": 0.22,
    "w_ot": 0.06,
}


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


def _write_serving(serving_dir, date_str: str, rows: list[dict], *, states_asof: str = "2026-12-29T15:30:00Z"):
    payload = {
        "date": date_str,
        "states_asof": states_asof,
        "injuries_status": "fresh",
        "rows": rows,
    }
    (serving_dir / f"serving_{date_str}.json").write_text(json.dumps(payload), encoding="utf-8")


def _make_runner(
    tmp_path,
    *,
    tape_rows: list[dict] | None = None,
    snap_games: dict[str, GameState] | None = None,
    snap_fetched_at: float = NOW,
    serving_dir=None,
    parlay_client=None,
    clv_store=None,
):
    tape_path = tmp_path / "tape.jsonl"
    content = "" if not tape_rows else ("\n".join(json.dumps(r) for r in tape_rows) + "\n")
    tape_path.write_text(content, encoding="utf-8")
    tape = TapeConsensus(str(tape_path), catalog_path="")
    j = Journal(str(tmp_path / "journal.sqlite3"))
    t = _RecordingTransport()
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
    snap = GameStateSnapshot(games=snap_games or {}, fetched_at=snap_fetched_at)
    s_dir = str(serving_dir) if serving_dir is not None else str(tmp_path / "empty_serving")
    runner = S2Runner(
        engine=eng,
        journal=j,
        tape=tape,
        espn_state=lambda: snap,
        client=t,
        transport=t,
        s2_cfg=cfg,
        clv_store=clv_store,
        clock=lambda: NOW,
        mono_clock=lambda: 100.0,
        prop_serving_dir=s_dir,
        parlay_client=parlay_client,
    )
    runner.prop_params = HAND_PARAMS
    return j, t, eng, runner, snap


# --- 1. Tape date parsing regression ---

def test_parse_event_segment_yymmmdd(tmp_path):
    assert consensus_tape._parse_event_segment("26DEC29LACIND") == (
        "nba:2026-12-29-LAC-IND", "LAC", "IND"
    )
    assert consensus_tape._parse_event_segment("26DEC26PORWAS") == (
        "nba:2026-12-26-POR-WAS", "POR", "WAS"
    )
    assert consensus_tape._parse_event_segment("27JAN02BOSNYK") == (
        "nba:2027-01-02-BOS-NYK", "BOS", "NYK"
    )
    tape_path = tmp_path / "empty.jsonl"
    tape_path.write_text("", encoding="utf-8")
    tape = TapeConsensus(str(tape_path), catalog_path="")
    ident = tape.prop_identity("KXNBA3PT-26DEC29LACIND-LACAGORDON32-4")
    assert ident is not None
    assert ident["is_prot"] is False
    assert any(k[0] == "nba:2026-12-29-LAC-IND" for k in ident["candidates"])


# --- 2. Margin floor pricing (decide level) ---

@pytest.mark.parametrize(
    ("p1", "p2"),
    [
        (0.70, 0.50),  # fair_no = 0.65
        (0.60, 0.50),  # fair_no = 0.70
        (0.55, 0.40),  # fair_no = 0.78
        (0.50, 0.30),  # fair_no = 0.85
        (0.40, 0.25),  # fair_no = 0.90
    ],
)
def test_margin_floor_largest_valid_tick(p1, p2):
    legs = (
        S2LegInput("L1", "yes", "nba", "nba:2026-12-29:LAC@IND", p1, NOW, TIP, "pregame", n_books=3),
        S2LegInput("L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", p2, NOW, TIP, "pregame", n_books=3),
    )
    rfq = S2RFQInput("rfq-mf", "KXMVECROSS-S2", legs, contracts=5.0)
    d = decide_s2(rfq, NOW)
    assert d.action == S2_QUOTE
    fair_no = 1.0 - p1 * p2
    assert d.fair_no == pytest.approx(fair_no, abs=1e-12)
    assert d.margin_demanded == pytest.approx(MARGIN_FLOOR)
    assert d.quote_price is not None
    actual_margin = fair_no - d.quote_price - verified_fee_per_unit(d.quote_price)
    assert actual_margin >= MARGIN_FLOOR - 1e-12
    assert d.margin_after_fee == pytest.approx(actual_margin, abs=1e-12)
    assert d.reserve == pytest.approx(fair_no - d.quote_price, abs=1e-12)

    # One tick higher must violate the margin floor or exceed fair.
    next_tick = round(d.quote_price + 0.01, 4)
    next_margin = fair_no - next_tick - verified_fee_per_unit(next_tick)
    assert next_margin < MARGIN_FLOOR - 1e-12 or next_tick >= fair_no


# --- 3. Margin floor binds ---

def test_margin_floor_binds_abstains():
    cfg = S2Config(band=(0.02, 0.05), tick=0.02)
    # p1=0.985, p2=0.985 -> fair_no = 1 - 0.970225 = 0.029775 (inside [0.02, 0.05])
    # price=0.02 -> 0.029775 - 0.02 - fee(0.02=0.0007) = 0.009075 < 0.01 -> no legal tick
    legs = (
        S2LegInput("L1", "yes", "nba", "nba:2026-12-29:LAC@IND", 0.985, NOW, TIP, "pregame", n_books=3),
        S2LegInput("L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.985, NOW, TIP, "pregame", n_books=3),
    )
    d = decide_s2(S2RFQInput("rfq-mf-bind", "KXMVECROSS-S2", legs, contracts=5.0), NOW, cfg=cfg)
    assert d.action == S2_ABSTAIN
    assert d.reason == S2_MARGIN_FLOOR
    assert d.quote_price is None
    assert d.margin_demanded is None
    assert d.margin_after_fee is None


# --- 4. FV leg exempt from book count ---

def test_fv_leg_exempt_from_book_count_and_plain_non_exempt(tmp_path):
    for tag in ("model_fv_prop", "prot_model_fv", "lastknown_tape", "parlayapi_ref"):
        assert tag in FV_PRICE_SOURCES
        assert tag in PRICE_SOURCE_TAGS

    ledger = S2RiskLedger(str(tmp_path / "ledger.sqlite3"), cfg=S2Config())
    try:
        comp_idx = cand.ComponentIndex()
        fv_legs = (
            S2LegInput(
                "L1", "yes", "nba", "nba:2026-12-29:LAC@IND", 0.50, NOW, TIP, "pregame",
                n_books=0, price_source="model_fv_prop", anchor_source="model",
            ),
            S2LegInput(
                "L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.60, NOW, TIP, "pregame",
                n_books=3, price_source="direct_2book", anchor_source="tape",
            ),
        )
        d_ok = decide_s2(
            S2RFQInput("rfq-fv-ok", "KXMVECROSS-S2", fv_legs, target_cost_dollars=10.0),
            NOW,
            book_counts={"L1": 0, "L2": 3},
            ledger=ledger,
            components=comp_idx,
        )
        assert d_ok.action == S2_QUOTE

        plain_legs = (
            S2LegInput(
                "L1", "yes", "nba", "nba:2026-12-29:LAC@IND", 0.50, NOW, TIP, "pregame",
                n_books=1, price_source=None,
            ),
            S2LegInput(
                "L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.60, NOW, TIP, "pregame",
                n_books=3, price_source="direct_2book",
            ),
        )
        d_bad = decide_s2(
            S2RFQInput("rfq-plain-bad", "KXMVECROSS-S2", plain_legs, target_cost_dollars=10.0),
            NOW,
            book_counts={"L1": 1, "L2": 3},
            ledger=ledger,
            components=comp_idx,
        )
        assert d_bad.action == S2_ABSTAIN
        assert d_bad.reason == S2_BOOK_COUNT
    finally:
        ledger.close()


# --- 5. Runner traced case (a): empty tape + serving artifact -> QUOTE via model_fv_prop ---

def test_runner_traced_a_empty_tape_model_fv_quotes(tmp_path):
    serving_dir = tmp_path / "serving"
    serving_dir.mkdir()
    _write_serving(
        serving_dir,
        "2026-12-29",
        [
            {
                "game": "GSW@NYK",
                "team": "GSW",
                "surname": "Stephen Curry",
                "person_id": 201939,
                "starter": True,
                "exp_minutes": 34.0,
                "minutes_class": "20plus",
                "injury_tags": [],
                "reb": None,
                "ast": SYNTH_AST_ROW,
                "tpm": None,
            },
            {
                "game": "LAC@IND",
                "team": "LAC",
                "surname": "Aaron Gordon",
                "person_id": 203932,
                "starter": True,
                "exp_minutes": 32.0,
                "minutes_class": "20plus",
                "injury_tags": [],
                "reb": None,
                "ast": None,
                "tpm": SYNTH_TPM_ROW,
            },
        ],
        states_asof="2026-12-29T15:30:00Z",
    )
    snap_games = {
        "nba:2026-12-29:GSW@NYK": GameState(
            "nba:2026-12-29:GSW@NYK", "e1", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
        ),
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e2", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
    }
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    j, t, eng, runner, _snap = _make_runner(
        tmp_path, tape_rows=[], snap_games=snap_games, serving_dir=serving_dir, clv_store=clv
    )
    try:
        tk1 = "KXNBAAST-26DEC29GSWNYK-GSWSCURRY30-6"   # line 5.5
        tk2 = "KXNBA3PT-26DEC29LACIND-LACAGORDON32-3"  # line 2.5
        d = runner.on_rfq_created(
            {
                "id": "rfq-fv-model",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBAAST-26DEC29GSWNYK", "market_ticker": tk1, "side": "yes"},
                    {"event_ticker": "KXNBA3PT-26DEC29LACIND", "market_ticker": tk2, "side": "yes"},
                ],
                "target_cost_dollars": "1.00",
            },
            received_ts=NOW,
        )
        assert d is not None
        # Updated for OPS-226 S2 timestamp-integrity fix (Astra D4/D5): model-implied
        # legs no longer fabricate source_ts = float(now), so an all-model basket has
        # no observable snapshot age and aborts unsent at the send boundary instead of
        # sending (decide_s2 itself still records QUOTE in the decisions table).
        assert d.action == S2_ABSTAIN, f"expected ABSTAIN/SEND_FRESHNESS_ABORTED, got {d.action}/{d.reason}"
        assert d.reason == "S2_SEND_FRESHNESS_ABORTED"
        assert t.sent == []

        dec_row = j.decision_for_rfq("rfq-fv-model")
        assert dec_row is not None
        assert dec_row["action"] == S2_QUOTE
        legs = dec_row["legs"]
        assert len(legs) == 2
        for l in legs:
            assert l["price_source"] in ("model_fv_prop", "prot_model_fv")
            assert l["anchor_source"] == "model"
            assert l["approx_kind"] == "model_implied_anchor"
            assert l["artifact_states_asof"] == "2026-12-29T15:30:00Z"
            assert l["source_ts"] is None

        # CLV outbox is voided when send is aborted unsent (OPS-226 S2 timestamp-integrity fix).
        pr = clv.get_print("rfq-fv-model")
        assert pr is not None
        assert pr["state"] == "void"
    finally:
        clv.close()
        eng.ledger.close()
        j.close()


# --- 6. Runner traced case (b): no serving row + empty tape -> S2_ABSTAIN_FV_MISSING ---

def test_runner_traced_b_fv_missing(tmp_path):
    snap_games = {
        "nba:2026-12-29:GSW@NYK": GameState(
            "nba:2026-12-29:GSW@NYK", "e1", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
        ),
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e2", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
    }
    j, t, eng, runner, _snap = _make_runner(tmp_path, tape_rows=[], snap_games=snap_games)
    try:
        d = runner.on_rfq_created(
            {
                "id": "rfq-fv-missing",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBAAST-26DEC29GSWNYK", "market_ticker": "KXNBAAST-26DEC29GSWNYK-GSWSCURRY30-6", "side": "yes"},
                    {"event_ticker": "KXNBA3PT-26DEC29LACIND", "market_ticker": "KXNBA3PT-26DEC29LACIND-LACAGORDON32-3", "side": "yes"},
                ],
                "target_cost_dollars": "10.00",
            },
            received_ts=NOW,
        )
        assert d is not None
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_FV_MISSING
        assert t.sent == []
    finally:
        eng.ledger.close()
        j.close()


# --- 7. Traced case (e): 1-book midpoint shadow leg yields no send ---

def test_runner_traced_e_shadow_midpoint_no_send(tmp_path):
    ev = "nba:2026-12-29-LAC-IND"
    low_tk = "KXNBATOTAL-26DEC29LACIND-224"
    high_tk = "KXNBATOTAL-26DEC29LACIND-226"
    dem_tk = "KXNBATOTAL-26DEC29LACIND-225"
    rows = [
        {"tk": low_tk, "book": "dk", "side": "yes", "prob": 0.54, "t": NOW - 10.0, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False},
        {"tk": low_tk, "book": "dk", "side": "no", "prob": 0.50, "t": NOW - 10.0, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False},
        {"tk": high_tk, "book": "dk", "side": "yes", "prob": 0.50, "t": NOW - 10.0, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False},
        {"tk": high_tk, "book": "dk", "side": "no", "prob": 0.54, "t": NOW - 10.0, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False},
    ]
    snap_games = {
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e1", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
        "nba:2026-12-29:GSW@NYK": GameState(
            "nba:2026-12-29:GSW@NYK", "e2", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
        ),
    }
    j, t, eng, runner, _snap = _make_runner(tmp_path, tape_rows=rows, snap_games=snap_games)
    try:
        d = runner.on_rfq_created(
            {
                "id": "rfq-shadow-only",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBATOTAL-26DEC29LACIND", "market_ticker": dem_tk, "side": "yes"},
                    {"event_ticker": "KXNBAGAME-26DEC29GSWNYK", "market_ticker": "KXNBAGAME-26DEC29GSWNYK-GSW", "side": "yes"},
                ],
                "target_cost_dollars": "10.00",
            },
            received_ts=NOW,
        )
        assert d is not None
        assert d.action == S2_ABSTAIN
        assert t.sent == []
    finally:
        eng.ledger.close()
        j.close()


# --- 8. ParlayAnchorClient unit tests ---

def _fake_game_payload():
    return [
        {
            "id": "ev-lac-ind",
            "commence_time": "2026-12-30T00:00:00Z",
            "away_team": "LA Clippers",
            "home_team": "Indiana Pacers",
            "bookmakers": [
                {
                    "key": "draftkings",
                    "last_update": "2026-12-29T15:59:00Z",
                    "markets": [
                        {
                            "key": "totals",
                            "outcomes": [
                                {"name": "Over", "price": 1.90, "point": 225.5},
                                {"name": "Under", "price": 1.90, "point": 225.5},
                            ],
                        }
                    ],
                },
                {
                    "key": "fanduel",
                    "last_update": "2026-12-29T15:59:30Z",
                    "markets": [
                        {
                            "key": "totals",
                            "outcomes": [
                                {"name": "Over", "price": 1.80, "point": 225.5},
                                {"name": "Under", "price": 2.00, "point": 225.5},
                            ],
                        }
                    ],
                },
                {
                    "key": "sleeper",  # excluded DFS book
                    "last_update": "2026-12-29T15:59:59Z",
                    "markets": [
                        {
                            "key": "totals",
                            "outcomes": [
                                {"name": "Over", "price": 1.10, "point": 225.5},
                                {"name": "Under", "price": 5.00, "point": 225.5},
                            ],
                        }
                    ],
                },
            ],
        }
    ]


def _fake_prop_payload():
    return {
        "id": "ev-lac-ind",
        "bookmakers": [
            {
                "key": "draftkings",
                "last_update": "2026-12-29T15:58:00Z",
                "markets": [
                    {
                        "key": "player_assists",
                        "outcomes": [
                            {"name": "Over Stephen Curry", "description": "Stephen Curry", "price": 1.80, "point": 5.5},
                            {"name": "Under Stephen Curry", "description": "Stephen Curry", "price": 2.00, "point": 5.5},
                            {"name": "Over Amen Thompson", "description": "Amen Thompson", "price": 1.90, "point": 4.5},
                            {"name": "Under Amen Thompson", "description": "Amen Thompson", "price": 1.90, "point": 4.5},
                        ],
                    }
                ],
            },
            {
                "key": "fanduel",
                "last_update": "2026-12-29T15:59:00Z",
                "markets": [
                    {
                        "key": "player_assists",
                        "outcomes": [
                            {"name": "Over Stephen Curry", "description": "Stephen Curry", "price": 1.90, "point": 5.5},
                            {"name": "Under Stephen Curry", "description": "Stephen Curry", "price": 1.90, "point": 5.5},
                            {"name": "Over Ausar Thompson", "description": "Ausar Thompson", "price": 1.90, "point": 4.5},
                            {"name": "Under Ausar Thompson", "description": "Ausar Thompson", "price": 1.90, "point": 4.5},
                        ],
                    }
                ],
            },
            {
                "key": "betmgm",
                "last_update": "2026-12-29T15:59:10Z",
                "markets": [
                    {
                        "key": "player_assists",
                        "outcomes": [
                            {"name": "Over", "description": "Stephen Curry", "price": 1.85, "point": 6.5},
                            {"name": "Under", "description": "Stephen Curry", "price": 1.95, "point": 6.5},
                        ],
                    }
                ],
            },
        ],
    }


def test_parlay_client_prop_anchor_totals_cap_ambiguity_and_500():
    calls: list[str] = []

    def transport(url, headers):
        calls.append(url)
        assert headers.get("X-API-Key") == "secret-test-key"
        assert "secret-test-key" not in url
        if "/events/" in url:
            return 200, {"x-requests-last": "4", "x-requests-remaining": "5000"}, _fake_prop_payload()
        return 200, {"x-requests-last": "3", "x-requests-remaining": "5004"}, _fake_game_payload()

    client = parlay_anchor.ParlayAnchorClient(
        api_key="secret-test-key",
        cache_ttl_s=600.0,
        daily_credit_cap=10,
        clock=lambda: NOW,
        transport=transport,
    )

    # Modal line for Curry is 5.5 (2 books vs 1 book at 6.5)
    pa = client.prop_anchor("nba:2026-12-29-LAC-IND", "player_assists", "curry", "Stephen Curry")
    assert pa is not None
    assert pa["line"] == 5.5
    assert pa["n_books"] == 2
    p_dk = (1.0 / 1.80) / (1.0 / 1.80 + 1.0 / 2.00)
    p_fd = 0.5
    assert pa["p"] == pytest.approx((p_dk + p_fd) / 2.0, abs=1e-12)
    assert pa["source"] == "parlayapi"

    # Ambiguous surname returns None when player_full is None
    assert client.prop_anchor("nba:2026-12-29-LAC-IND", "player_assists", "thompson", None) is None

    # game_leg_price for totals excludes sleeper
    gp = client.game_leg_price("nba:2026-12-29-LAC-IND", "total", "", 225.5)
    assert gp is not None
    assert gp["n_books"] == 2
    assert gp["p"] == pytest.approx((0.5 + p_dk) / 2.0, abs=1e-12)
    assert client.credits_used_today == 7

    # Credit cap refuses new uncached fetch (7 + 4 > 10)
    client_capped = parlay_anchor.ParlayAnchorClient(
        api_key="secret-test-key",
        daily_credit_cap=5,
        clock=lambda: NOW,
        transport=transport,
    )
    assert client_capped.game_leg_price("nba:2026-12-29-LAC-IND", "total", "", 225.5) is not None
    assert client_capped.credits_used_today == 3
    assert client_capped.prop_anchor("nba:2026-12-29-LAC-IND", "player_assists", "curry", "Stephen Curry") is None

    # HTTP 500 returns None without raising
    err_client = parlay_anchor.ParlayAnchorClient(
        api_key="secret-test-key",
        clock=lambda: NOW,
        transport=lambda u, h: (500, {}, None),
    )
    assert err_client.game_leg_price("nba:2026-12-29-LAC-IND", "total", "", 225.5) is None
    assert err_client.prop_anchor("nba:2026-12-29-LAC-IND", "player_assists", "curry", "Stephen Curry") is None


# --- 9. Runner traced case (f): dark tape + serving row + ParlayAPI anchor ---

def test_runner_traced_f_parlayapi_anchor(tmp_path):
    serving_dir = tmp_path / "serving"
    serving_dir.mkdir()
    _write_serving(
        serving_dir,
        "2026-12-29",
        [
            {
                "game": "LAC@IND",
                "team": "LAC",
                "surname": "Stephen Curry",
                "person_id": 201939,
                "starter": True,
                "exp_minutes": 34.0,
                "minutes_class": "20plus",
                "injury_tags": [],
                "reb": None,
                "ast": SYNTH_AST_ROW,
                "tpm": None,
            },
        ],
    )
    snap_games = {
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e1", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
    }

    def fake_transport(url, headers):
        if "/events/" in url:
            return 200, {"x-requests-last": "4"}, _fake_prop_payload()
        return 200, {"x-requests-last": "3"}, _fake_game_payload()

    pclient = parlay_anchor.ParlayAnchorClient(
        api_key="k",
        clock=lambda: NOW,
        transport=fake_transport,
    )
    j, _t, eng, runner, snap = _make_runner(
        tmp_path,
        tape_rows=[],
        snap_games=snap_games,
        serving_dir=serving_dir,
        parlay_client=pclient,
    )
    try:
        tk = "KXNBAAST-26DEC29LACIND-LACSCURRY30-6"  # line 5.5
        built, bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBAAST-26DEC29LACIND", "market_ticker": tk, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        assert failures == {}
        assert len(built) == 1
        assert built[0].price_source == "anchored_dist_prop"
        assert built[0].anchor_source == "parlayapi"
        assert built[0].anchor_line == 5.5
        assert built[0].n_books == 2
        assert bc[tk] == 2
    finally:
        eng.ledger.close()
        j.close()


# --- 10. ESPN stale-snapshot audit event ---

def test_espn_stale_branch_journals_block_audit(tmp_path):
    serving_dir = tmp_path / "serving"
    serving_dir.mkdir()
    _write_serving(
        serving_dir,
        "2026-12-29",
        [
            {
                "game": "GSW@NYK",
                "team": "GSW",
                "surname": "Stephen Curry",
                "person_id": 201939,
                "starter": True,
                "exp_minutes": 34.0,
                "minutes_class": "20plus",
                "injury_tags": [],
                "reb": None,
                "ast": SYNTH_AST_ROW,
                "tpm": None,
            },
            {
                "game": "LAC@IND",
                "team": "LAC",
                "surname": "Aaron Gordon",
                "person_id": 203932,
                "starter": True,
                "exp_minutes": 32.0,
                "minutes_class": "20plus",
                "injury_tags": [],
                "reb": None,
                "ast": None,
                "tpm": SYNTH_TPM_ROW,
            },
        ],
    )
    snap_games = {
        "nba:2026-12-29:GSW@NYK": GameState(
            "nba:2026-12-29:GSW@NYK", "e1", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
        ),
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e2", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
    }
    j, t, eng, runner, _snap = _make_runner(
        tmp_path,
        tape_rows=[],
        snap_games=snap_games,
        snap_fetched_at=NOW - 300.0,  # > 180s stale
        serving_dir=serving_dir,
    )
    try:
        d = runner.on_rfq_created(
            {
                "id": "rfq-stale-audit",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBAAST-26DEC29GSWNYK", "market_ticker": "KXNBAAST-26DEC29GSWNYK-GSWSCURRY30-6", "side": "yes"},
                    {"event_ticker": "KXNBA3PT-26DEC29LACIND", "market_ticker": "KXNBA3PT-26DEC29LACIND-LACAGORDON32-3", "side": "yes"},
                ],
                "target_cost_dollars": "1.00",
            },
            received_ts=NOW,
        )
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_ESPN_SNAPSHOT_STALE
        assert t.sent == []

        row = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_espn_block_audit' AND ref = ?",
            ("rfq-stale-audit",),
        ).fetchone()
        assert row is not None
        payload = json.loads(row["payload_json"])
        assert payload["snapshot_age_sec"] == pytest.approx(300.0)
        assert payload["leg_price_sources"] == ["model_fv_prop", "model_fv_prop"]
        assert payload["would_quote"] is True
        assert payload["decision_reason"] == S2_QUOTE
    finally:
        eng.ledger.close()
        j.close()


# --- 11. s2_fv_missing_legs journaling (OPS-226 WS4 Part 2) ---

def _fv_missing_events(j: Journal, rfq_id: str) -> list[dict]:
    rows = j._c.execute(
        "SELECT payload_json FROM events WHERE kind = 's2_fv_missing_legs' AND ref = ?",
        (rfq_id,),
    ).fetchall()
    return [json.loads(r["payload_json"]) for r in rows]


def test_fv_missing_journals_leg_failure_map(tmp_path):
    tk_ast = "KXNBAAST-26DEC29GSWNYK-GSWSCURRY30-6"
    tk_3pt = "KXNBA3PT-26DEC29LACIND-LACAGORDON32-3"
    snap_games = {
        "nba:2026-12-29:GSW@NYK": GameState(
            "nba:2026-12-29:GSW@NYK", "e1", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
        ),
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e2", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
    }
    j, t, eng, runner, _snap = _make_runner(tmp_path, tape_rows=[], snap_games=snap_games)
    try:
        d = runner.on_rfq_created(
            {
                "id": "rfq-fv-missing-map",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBAAST-26DEC29GSWNYK", "market_ticker": tk_ast, "side": "yes"},
                    {"event_ticker": "KXNBA3PT-26DEC29LACIND", "market_ticker": tk_3pt, "side": "yes"},
                ],
                "target_cost_dollars": "10.00",
            },
            received_ts=NOW,
        )
        assert d is not None
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_FV_MISSING
        assert t.sent == []

        evs = _fv_missing_events(j, "rfq-fv-missing-map")
        assert len(evs) == 1
        assert evs[0]["legs"] == [
            {
                "ticker": tk_3pt,
                "check": "lt2_constituents",
                "is_prop": True,
                "prop_refusal": None,
                "prop_unpriced": True,
            },
            {
                "ticker": tk_ast,
                "check": "lt2_constituents",
                "is_prop": True,
                "prop_refusal": None,
                "prop_unpriced": True,
            },
        ]
    finally:
        eng.ledger.close()
        j.close()


def test_fv_missing_fast_screen_journals_leg_failure_map(tmp_path):
    tk_ast = "KXNBAAST-26DEC29GSWNYK-GSWSCURRY30-6"
    tk_game = "KXNBAGAME-26DEC29LACIND-LAC"
    snap_games = {
        "nba:2026-12-29:GSW@NYK": GameState(
            "nba:2026-12-29:GSW@NYK", "e1", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
        ),
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e2", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
    }
    j, _t, eng, runner, _snap = _make_runner(tmp_path, tape_rows=[], snap_games=snap_games)
    try:
        msg = {
            "id": "rfq-fv-missing-fast",
            "market_ticker": "KXMVECROSS-S2",
            "mve_selected_legs": [
                {"event_ticker": "KXNBAAST-26DEC29GSWNYK", "market_ticker": tk_ast, "side": "yes"},
                {"event_ticker": "KXNBAGAME-26DEC29LACIND", "market_ticker": tk_game, "side": "yes"},
            ],
            "target_cost_dollars": "10.00",
        }
        outcome = runner.fast_screen(msg, received_ts=NOW)
        assert outcome is not None
        assert outcome.decision.reason == S2_FV_MISSING
        assert outcome.leg_failure_detail is not None

        d = runner.record_fast_abstain(outcome, received_ts=NOW)
        assert d.reason == S2_FV_MISSING
        evs = _fv_missing_events(j, "rfq-fv-missing-fast")
        assert len(evs) == 1
        assert evs[0]["legs"] == [
            {
                "ticker": tk_ast,
                "check": "lt2_constituents",
                "is_prop": True,
                "prop_refusal": None,
                "prop_unpriced": True,
            },
            {
                "ticker": tk_game,
                "check": "lt2_constituents",
                "is_prop": False,
                "prop_refusal": None,
                "prop_unpriced": False,
            },
        ]
    finally:
        eng.ledger.close()
        j.close()


def test_non_fv_missing_emits_no_fv_missing_legs_event(tmp_path):
    serving_dir = tmp_path / "serving"
    serving_dir.mkdir()
    _write_serving(
        serving_dir,
        "2026-12-29",
        [
            {
                "game": "GSW@NYK",
                "team": "GSW",
                "surname": "Stephen Curry",
                "person_id": 201939,
                "starter": True,
                "exp_minutes": 34.0,
                "minutes_class": "20plus",
                "injury_tags": [],
                "reb": None,
                "ast": SYNTH_AST_ROW,
                "tpm": None,
            },
            {
                "game": "LAC@IND",
                "team": "LAC",
                "surname": "Aaron Gordon",
                "person_id": 203932,
                "starter": True,
                "exp_minutes": 32.0,
                "minutes_class": "20plus",
                "injury_tags": [],
                "reb": None,
                "ast": None,
                "tpm": SYNTH_TPM_ROW,
            },
        ],
    )
    snap_games = {
        "nba:2026-12-29:GSW@NYK": GameState(
            "nba:2026-12-29:GSW@NYK", "e1", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
        ),
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e2", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
    }
    j, t, eng, runner, _snap = _make_runner(
        tmp_path,
        tape_rows=[],
        snap_games=snap_games,
        snap_fetched_at=NOW - 300.0,
        serving_dir=serving_dir,
    )
    try:
        d = runner.on_rfq_created(
            {
                "id": "rfq-non-fv-missing",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBAAST-26DEC29GSWNYK", "market_ticker": "KXNBAAST-26DEC29GSWNYK-GSWSCURRY30-6", "side": "yes"},
                    {"event_ticker": "KXNBA3PT-26DEC29LACIND", "market_ticker": "KXNBA3PT-26DEC29LACIND-LACAGORDON32-3", "side": "yes"},
                ],
                "target_cost_dollars": "1.00",
            },
            received_ts=NOW,
        )
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_ESPN_SNAPSHOT_STALE
        assert t.sent == []
        assert _fv_missing_events(j, "rfq-non-fv-missing") == []
    finally:
        eng.ledger.close()
        j.close()
