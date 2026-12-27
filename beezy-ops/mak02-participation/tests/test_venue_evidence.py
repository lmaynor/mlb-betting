"""OPS-226 venue-evidence build tests (Phase 3, 2026-12-26).

One named test per evidence item from the consolidated Astra R2/R3 rulings:
(a) identifier-level venue reconciliation,
(b) the Jan 20 read gated on that reconciliation,
(c1) final-set median recompute after age revalidation (S2 and S1),
(c2) S2 decline reservations held to venue terminal state,
(c3) S2 read penalty labeling (covered in test_s2_read.py; asserted here
     end-to-end through build_read),
(d) confirm-latency instrumentation (measurement only).
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta

import pytest

import candidate as cand
import s2_runner  # noqa: F401 -- sys.path setup
from consensus_tape import TapeConsensus  # noqa: F401
from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_DECLINED
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s1_config import s1_candidate_config, s1_risk_config
from s1_engine import S1Engine
from s1_runner import S1Runner
from s2_config import S2Config
from s2_decide import S2LegInput, S2RFQInput, S2_QUOTE
from s2_engine import S2Engine
from s2_read import (
    VERDICT_INCONCLUSIVE,
    VERDICT_MET,
    VERDICT_NOT_MET,
    compute_integrity,
    compute_projection_bar,
)
from s2_runner import S2Runner
from s2_clv import PRINT_VALID
from confirm_latency import summarize_confirm_latency
from venue_reconcile import (
    STATUS_FIELD_MISMATCH,
    STATUS_MATCHED,
    STATUS_NOT_FOUND,
    STATUS_SETTLEMENT_MATCHED,
    STATUS_VENUE_ONLY_FILL,
    VenueReconcileStore,
    fetch_venue_history,
    reconcile,
    run_reconciliation,
)

NOW = 1798300000.0


# --------------------------------------------------------------------------
# (a) Identifier-level venue reconciliation
# --------------------------------------------------------------------------

class _FakeVenueClient:
    """Cursor-paginated venue history, shaped like the live Kalshi client."""

    def __init__(self, *, fills_pages, settlements, positions, balance=None):
        self._fills_pages = fills_pages  # list of (rows, next_cursor)
        self._settlements = settlements
        self._positions = positions
        self._balance = balance or {"balance": 50021, "portfolio_value": 0}

    def request(self, method, path, params=None):
        params = params or {}
        if path == "/portfolio/fills":
            cursor = params.get("cursor")
            # pages are chained: page i is served when cursor == previous next
            idx = 0
            if cursor:
                for i, (_rows, nxt) in enumerate(self._fills_pages):
                    if nxt == cursor:
                        idx = i + 1
                        break
            rows, nxt = self._fills_pages[idx]
            return {"fills": rows, "cursor": nxt or ""}
        if path == "/portfolio/settlements":
            return {"settlements": self._settlements, "cursor": ""}
        if path == "/portfolio/positions":
            return {"market_positions": self._positions, "cursor": ""}
        raise AssertionError(f"unexpected path {path}")

    def get_balance(self):
        return dict(self._balance)


def _fill(fill_id, trade_id, order_id, ticker, count, fee):
    return {
        "fill_id": fill_id, "trade_id": trade_id, "order_id": order_id,
        "ticker": ticker, "market_ticker": ticker, "count_fp": f"{count:.2f}",
        "fee_cost": f"{fee:.6f}", "side": "no", "outcome_side": "no",
        "created_time": "2026-12-26T00:00:00Z",
    }


def _seed_journal_with_executions(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    dec = cand.Decision(
        cand.QUOTE, cand.QUOTE, "rfq-1",
        band="primary", arm="live", fair_no=0.75, quote_price=0.75,
        tick_delta=0.0, component_games=("g1", "g2"), component_id="c1",
        event_date="2026-12-26", resolved_quantity=10.0,
    )
    legs = [
        {"ticker": "TK1", "side": "yes", "game_key": "g1", "p_cons_yes": 0.7},
        {"ticker": "TK2", "side": "no", "game_key": "g2", "p_cons_yes": 0.5},
    ]
    j.record_decision(dec, legs, NOW)
    j.persist_intent(
        quote_id="q:rfq-1", decision_id="dec:rfq-1", rfq_id="rfq-1",
        price=0.75, quantity=10.0, reserved_fee=0.14, reserved_exposure=7.64,
        band="primary", component_id="c1", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW,
    )
    j.mark_sent("q:rfq-1", "vq-rfq-1", NOW)
    p1 = j.record_execution(
        execution_id="ex-1", quote_id="q:rfq-1", venue_execution_id="trade-1",
        side="no", price=0.75, quantity=10.0, fee_actual=0.14, ts=NOW + 1,
    )
    j.record_execution(
        execution_id="ex-2", quote_id="q:rfq-1", venue_execution_id="order-2",
        side="no", price=0.75, quantity=10.0, fee_actual=0.14, ts=NOW + 2,
    )
    j.record_execution(
        execution_id="ex-3", quote_id="q:rfq-1", venue_execution_id="trade-3",
        side="no", price=0.75, quantity=10.0, fee_actual=0.14, ts=NOW + 3,
    )
    j.settle_position(p1, "no_win", 2.36, NOW + 7200)
    return j


def test_venue_reconcile_identifier_join_and_completeness(tmp_path):
    j = _seed_journal_with_executions(tmp_path)
    fills_page1 = [
        _fill("f1", "trade-1", "ord-1", "COMBO1", 10.0, 0.14),   # ex-1 exact match
        _fill("f2", "trade-2", "order-2", "COMBO1", 10.0, 0.50),  # ex-2 fee mismatch
    ]
    fills_page2 = [
        _fill("f9", "trade-9", "ord-9", "TK1", 3.0, 0.05),        # venue-only, arm ticker
        _fill("f8", "trade-8", "ord-8", "KXOTHER", 1.0, 0.01),    # Luc's own, ignored
    ]
    client = _FakeVenueClient(
        fills_pages=[(fills_page1, "c1"), (fills_page2, None)],
        settlements=[{
            "ticker": "COMBO1", "event_ticker": "EV1", "market_result": "no",
            "revenue_dollars": "2.3600", "fee_cost": "0.140000",
            "settled_time": "2026-12-26T02:00:00Z",
        }],
        positions=[],
    )
    store = VenueReconcileStore(str(tmp_path / "vr.sqlite3"))
    summary = run_reconciliation(
        client, j, store, arm="ops-226-s2",
        funnel_path=None, now=NOW,
    )
    # run_reconciliation derives combo tickers from the funnel only; supply
    # the mapping directly for the settlement join instead:
    venue = fetch_venue_history(client)
    assert venue["complete"] is True
    assert venue["sections"]["fills"]["pages"] == 2
    result = reconcile(j, venue, combo_ticker_by_rfq={"rfq-1": "COMBO1"})
    s = result["summary"]
    assert s["complete"] is True
    assert s["executions_total"] == 3
    assert s["executions_matched"] == 1
    assert len(s["field_mismatches"]) == 1
    assert s["field_mismatches"][0]["execution_id"] == "ex-2"
    assert s["unreconciled_execution_ids"] == ["ex-3"]
    assert len(s["venue_only_fills"]) == 1
    assert s["venue_only_fills"][0]["ticker"] == "TK1"
    assert s["other_account_fills_ignored"] == 1
    assert s["settlements_checked"][0]["status"] == STATUS_SETTLEMENT_MATCHED
    assert s["cash_mismatches"] == []
    statuses = {(it["kind"], it["key"]): it["status"] for it in result["items"]}
    assert statuses[("execution", "ex-1")] == STATUS_MATCHED
    assert statuses[("execution", "ex-2")] == STATUS_FIELD_MISMATCH
    assert statuses[("execution", "ex-3")] == STATUS_NOT_FOUND
    assert statuses[("venue_fill", "f9")] == STATUS_VENUE_ONLY_FILL
    assert summary["run_id"]
    assert store.latest_summary() is not None
    store.close()
    j.close()


def test_venue_reconcile_incomplete_pagination_is_not_clean(tmp_path):
    j = _seed_journal_with_executions(tmp_path)
    loop_row = _fill("f1", "trade-1", "ord-1", "COMBO1", 10.0, 0.14)
    client = _FakeVenueClient(
        fills_pages=[([loop_row], "again"), ([loop_row], "again"), ([loop_row], "again")],
        settlements=[], positions=[],
    )
    venue = fetch_venue_history(client, max_pages=3)
    assert venue["complete"] is False
    assert venue["sections"]["fills"]["terminated_cleanly"] is False
    assert venue["sections"]["fills"]["hit_page_cap"] is True
    j.close()


# --------------------------------------------------------------------------
# (b) The read gated on the reconciliation
# --------------------------------------------------------------------------

def _joined_info(records, *, executions_total=1):
    return {
        "records": records,
        "executions_total": executions_total,
        "positions_total": executions_total,
        "orphan_positions": 0,
        "matched_valid": executions_total,
        "quarantined": 0,
        "unreconciled": 0,
        "unmatched_executions": 0,
        "unsettled": 0,
        "unreconciled_cash": 0,
        "settled_reconciled_valid": executions_total,
        "completeness_ratio": 1.0,
        "completeness_ok": True,
        "quotes": [],
        "decisions_by_id": {},
        "decisions_by_rfq": {},
        "positions": [],
    }


_CLEAN_VR = {
    "complete": True, "executions_total": 1, "executions_matched": 1,
    "unreconciled_execution_ids": [], "discrepancies": [], "venue_only_fills": [],
}


def test_read_integrity_gates_on_venue_reconciliation(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    joined = _joined_info([])
    assert compute_integrity(j, joined)["verdict"] == VERDICT_INCONCLUSIVE
    assert compute_integrity(j, joined, _CLEAN_VR)["verdict"] == VERDICT_MET
    bad = dict(_CLEAN_VR, discrepancies=[{"kind": "execution_field", "execution_id": "ex-2"}])
    assert compute_integrity(j, joined, bad)["verdict"] == VERDICT_NOT_MET
    unrec = dict(_CLEAN_VR, unreconciled_execution_ids=["ex-3"])
    out = compute_integrity(j, joined, unrec)
    assert out["verdict"] == VERDICT_INCONCLUSIVE
    assert out["venue_reconciliation"]["unreconciled_execution_ids"] == ["ex-3"]
    incomplete = dict(_CLEAN_VR, complete=False)
    assert compute_integrity(j, joined, incomplete)["verdict"] == VERDICT_INCONCLUSIVE
    j.close()


def test_read_projection_excludes_venue_unreconciled_settled_fills():
    base = datetime(2027, 1, 1, 18, 0, tzinfo=cand.ET)
    op_days = [(base + timedelta(days=d)).date().isoformat() for d in range(10)]
    records = []
    for d in range(10):
        for i in range(10):
            day = (base + timedelta(days=d)).date().isoformat()
            records.append({
                "execution": {"execution_id": f"ex-{d}-{i}", "ts": (base + timedelta(days=d)).timestamp()},
                "position": {"cashflow": -1.0},
                "quote": None, "decision": None, "print": None, "print_legs": [],
                "print_status": "valid", "is_settled": True,
                "is_cash_reconciled": True, "slate_date": day, "exec_date": day,
                "rfq_id": f"rfq-{d}-{i}",
            })
    joined = _joined_info(records, executions_total=100)
    for r in records:
        r["print_status"] = PRINT_VALID
    out_bad = compute_projection_bar(joined, operating_days=op_days, venue_reconciliation=_CLEAN_VR)
    assert out_bad["verdict"] == VERDICT_NOT_MET
    out_unavail = compute_projection_bar(joined, operating_days=op_days)
    assert out_unavail["verdict"] == VERDICT_INCONCLUSIVE
    assert out_unavail["reason"] == "venue_reconciliation_unavailable"
    vr_unrec = dict(_CLEAN_VR, unreconciled_execution_ids=["ex-0-0"])
    out_excl = compute_projection_bar(joined, operating_days=op_days, venue_reconciliation=vr_unrec)
    assert out_excl["venue_unreconciled_settled_excluded"] == 1
    assert out_excl["denominator_settled_valid_fills"] == 99


# --------------------------------------------------------------------------
# (c1) Final-set median recompute after age revalidation
# --------------------------------------------------------------------------

class _StubTape:
    def __init__(self, books_by_ticker):
        self._books = books_by_ticker

    def leg_constituents(self, ticker):
        entry = self._books.get(ticker)
        if entry is None:
            return None
        books, bb_event = entry
        return {"books": books, "bb_event": bb_event}


def _book(fair, ts):
    return {"fair": fair, "ts_a": ts, "ts_b": ts}


def _snap():
    return GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", NOW + 3600, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", NOW + 3600, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
        },
        fetched_at=NOW,
    )


def _seed_two_leg_decision(j, rfq_id, p1, p2):
    dec = cand.Decision(
        cand.QUOTE, cand.QUOTE, rfq_id,
        band="primary", arm="live", fair_no=0.625, quote_price=0.64,
        tick_delta=0.0,
        component_games=("nba:2026-12-26:CHI@MIA", "nba:2026-12-26:POR@BOS"),
        component_id="c1", event_date="2026-12-26", resolved_quantity=10.0,
    )
    legs = [
        {"ticker": "LEG1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA",
         "p_cons_yes": p1, "bb_event": "nba:2026-12-26-CHI-MIA"},
        {"ticker": "LEG2", "side": "yes", "game_key": "nba:2026-12-26:POR@BOS",
         "p_cons_yes": p2, "bb_event": "nba:2026-12-26-POR-BOS"},
    ]
    j.record_decision(dec, legs, NOW)
    j.persist_intent(
        quote_id=f"q:{rfq_id}", decision_id=f"dec:{rfq_id}", rfq_id=rfq_id,
        price=0.64, quantity=10.0, reserved_fee=0.14, reserved_exposure=6.4,
        band="primary", component_id="c1", event_date="2026-12-26",
        fair_at_submission=0.625, ts=NOW,
    )


def _tape_books(leg1_fairs_ts, leg2_fair=0.50):
    return {
        "LEG1": ([_book(f, t) for f, t in leg1_fairs_ts], "nba:2026-12-26-CHI-MIA"),
        "LEG2": ([_book(leg2_fair, NOW - 1.0)] * 3, "nba:2026-12-26-POR-BOS"),
    }


def test_s2_final_set_recompute_via_market_check_path(tmp_path):
    # Initial set at now=NOW+1: med(0.60, 0.70, 0.80, 0.90) = 0.75 = submission.
    # Final wall NOW+1.5: the 0.60 book (age 600.5 > 600) drops out, leaving
    # med(0.70, 0.80, 0.90) = 0.80, a 5c adverse move on the FINAL set.
    j = Journal(str(tmp_path / "j.sqlite3"))
    _seed_two_leg_decision(j, "rfq-final2", 0.75, 0.50)
    books = _tape_books([(0.60, NOW - 599.0), (0.70, NOW - 1.0), (0.80, NOW - 1.0), (0.90, NOW - 1.0)])
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(j, cfg=cfg, transport=None, armed=False, clock=lambda: NOW)
    runner = S2Runner(
        engine=eng, journal=j, tape=_StubTape(books), espn_state=_snap,
        client=None, transport=None, s2_cfg=cfg,
        clock=lambda: NOW + 1.5, mono_clock=lambda: 100.0,
    )
    runner._check_leg_markets_s2 = lambda tickers, now: (True, None)
    fair, fresh, game_ok, adverse, reason, mkts_ok = runner._basket_state_for_rfq_s2(
        "rfq-final2", NOW + 1.0, check_markets=True
    )
    assert adverse is True
    assert reason == "leg_adverse_move"
    j.close()


def test_s2_final_set_recompute_passes_and_recomputes_fair(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    _seed_two_leg_decision(j, "rfq-final3", 0.71, 0.50)
    # Initial med(0.60, 0.70, 0.72, 0.74) = 0.71; final set drops 0.60 ->
    # med(0.70, 0.72, 0.74) = 0.72 (1c move, inside the 1.5c threshold).
    books = _tape_books([(0.60, NOW - 599.0), (0.70, NOW - 1.0), (0.72, NOW - 1.0), (0.74, NOW - 1.0)])
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(j, cfg=cfg, transport=None, armed=False, clock=lambda: NOW)
    runner = S2Runner(
        engine=eng, journal=j, tape=_StubTape(books), espn_state=_snap,
        client=None, transport=None, s2_cfg=cfg,
        clock=lambda: NOW + 1.5, mono_clock=lambda: 100.0,
    )
    runner._check_leg_markets_s2 = lambda tickers, now: (True, None)
    fair, fresh, game_ok, adverse, reason, mkts_ok = runner._basket_state_for_rfq_s2(
        "rfq-final3", NOW + 1.0, check_markets=True
    )
    assert adverse is False and reason is None
    expected = cand.consensus_no_fair([
        cand.LegInput("LEG1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.72, NOW, 0.0),
        cand.LegInput("LEG2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, 0.0),
    ])
    assert fair == pytest.approx(expected)
    j.close()


def test_s1_final_set_median_recompute_declines_on_final_set_move(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    _seed_two_leg_decision(j, "rfq-s1-final", 0.75, 0.50)
    books = _tape_books([(0.60, NOW - 599.0), (0.70, NOW - 1.0), (0.80, NOW - 1.0), (0.90, NOW - 1.0)])
    cfg = s1_candidate_config()
    rc = s1_risk_config()
    eng = S1Engine(j, cfg=cfg, risk_cfg=rc, transport=None, armed=False, clock=lambda: NOW)
    runner = S1Runner(
        engine=eng, journal=j, tape=_StubTape(books), espn_state=_snap,
        transport=None, cfg=cfg, clock=lambda: NOW + 1.5,
        market_status_provider=lambda _tk: ("active", time.monotonic()),
    )
    fair, inputs_fresh, game_ok = runner._basket_state_for_rfq("rfq-s1-final", NOW + 1.0)
    assert inputs_fresh is False  # declined on the final set
    evs = j._c.execute(
        "SELECT payload_json FROM events WHERE kind = 's1_last_look' AND ref = 'rfq-s1-final'"
    ).fetchall()
    payloads = [json.loads(r["payload_json"]) for r in evs]
    assert any(
        p.get("reason") == "leg_adverse_move" and p.get("final_revalidation") is True
        for p in payloads
    )
    j.close()


# --------------------------------------------------------------------------
# (c2) + (d) Decline holds and confirm-latency instrumentation
# --------------------------------------------------------------------------

class _HoldTransport:
    def __init__(self):
        self.sent = []
        self.deleted = []
        self.confirmed = []
        self.venue_quotes = {}
        self.last_429 = None

    def send_quote(self, rfq_id, yes_bid, no_bid):
        self.sent.append((rfq_id, yes_bid, no_bid))
        vid = f"vq-{rfq_id}"
        self.venue_quotes[vid] = {"id": vid, "rfq_id": rfq_id, "status": "open", "no_contracts_fp": "10.00"}
        return vid, 5.0

    def get_quote(self, venue_quote_id):
        return self.venue_quotes.get(venue_quote_id)

    def get_quotes(self, status="open"):
        return [dict(r) for r in self.venue_quotes.values() if r.get("status") == status]

    def delete_quote(self, venue_quote_id):
        self.deleted.append(venue_quote_id)
        if venue_quote_id in self.venue_quotes:
            self.venue_quotes[venue_quote_id]["status"] = "cancelled"

    def confirm_quote(self, venue_quote_id, rfq_id, *, deadline_mono=None):
        self.confirmed.append((venue_quote_id, rfq_id))

    def get_market(self, ticker):
        return {"ticker": ticker, "status": "active"}

    def get_settlements(self):
        return []


def _rfq_input(rfq_id):
    return S2RFQInput(
        rfq_id,
        "KXMVECROSS-S2",
        (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW - 10.0, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW - 10.0, NOW + 3600, "pregame", n_books=3),
        ),
        # $10 budget: venue-derived bound at 0.65 is 15.01, so the fake
        # venue's 10.00 readback verifies (Amendment 1).
        target_cost_dollars=10.0,
    )


def test_s2_decline_reservation_held_until_venue_terminal_and_latency_recorded(tmp_path):
    wall = [NOW]
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _HoldTransport()
    eng = S2Engine(
        j, cfg=S2Config(require_probe_confirmation=False), transport=t, armed=True,
        env={ENABLE_ENV_FLAG: "1"}, clock=lambda: wall[0], mono_clock=lambda: 100.4,
        state_dir=str(tmp_path),
    )
    d = eng.process_rfq(_rfq_input("rfq-hold"), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE
    out = eng.on_quote_accepted(
        "q:rfq-hold", "no", None, False, True,
        now=NOW + 1.0, receipt_mono=100.0, accept_mono=100.4,
    )
    assert out == "DECLINED"
    assert j.get_quote("q:rfq-hold")["state"] == Q_DECLINED
    # (c2) reservation HELD at decline time:
    assert eng.ledger.get_quote_row("q:rfq-hold")["state"] == "reserved"
    assert eng.ledger.snapshot(NOW + 1.0)["concurrent_wc"] > 0.0
    # (d) latency event recorded for the declined outcome:
    lat = summarize_confirm_latency(j)
    assert lat["events"] == 1
    assert lat["outcomes"].get("declined_last_look") == 1
    assert lat["receipt_to_handler_s"]["p50"] == pytest.approx(0.4)
    # The full sweep reports the hold as not all-terminal, and its hold
    # processing sends a delete while the venue still shows the quote open
    # (the fake marks it cancelled on delete, but the hold persists until a
    # later pass observes the terminal state):
    sweep = eng._reconcile_cross_stores_and_venue(
        NOW + 1.0, cancel_resting=False, reason="evidence_test"
    )
    assert sweep["decline_held_count"] == 1
    assert sweep["all_terminal"] is False
    assert "vq-rfq-hold" in t.deleted
    assert eng.ledger.get_quote_row("q:rfq-hold")["state"] == "reserved"
    # A later pass observes the venue cancellation -> released:
    eng._process_decline_holds(NOW + 3.0)
    assert eng.ledger.get_quote_row("q:rfq-hold")["state"] == "released"
    assert eng.ledger.snapshot(NOW + 3.0)["concurrent_wc"] == 0.0
    eng.ledger.close()
    j.close()


def test_s2_decline_hold_books_execution_when_venue_executed(tmp_path):
    wall = [NOW]
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _HoldTransport()
    eng = S2Engine(
        j, cfg=S2Config(require_probe_confirmation=False), transport=t, armed=True,
        env={ENABLE_ENV_FLAG: "1"}, clock=lambda: wall[0], mono_clock=lambda: 100.4,
        state_dir=str(tmp_path),
    )
    d = eng.process_rfq(_rfq_input("rfq-exec"), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE
    out = eng.on_quote_accepted(
        "q:rfq-exec", "no", None, False, True,
        now=NOW + 1.0, receipt_mono=100.0, accept_mono=100.4,
    )
    assert out == "DECLINED"
    t.venue_quotes["vq-rfq-exec"]["status"] = "executed"
    eng._process_decline_holds(NOW + 2.0)
    execs = j._c.execute("SELECT * FROM executions").fetchall()
    assert len(execs) == 1
    # The risk ledger's executed state is "open_position" (reserved ->
    # open_position -> settled/released).
    assert eng.ledger.get_quote_row("q:rfq-exec")["state"] == "open_position"
    evs = j._c.execute(
        "SELECT kind FROM events WHERE kind = 's2_decline_hold_executed_booked'"
    ).fetchall()
    assert len(evs) == 1
    eng.ledger.close()
    j.close()


def test_s2_decline_hold_releases_on_absent_proof(tmp_path):
    wall = [NOW]
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _HoldTransport()
    eng = S2Engine(
        j, cfg=S2Config(require_probe_confirmation=False), transport=t, armed=True,
        env={ENABLE_ENV_FLAG: "1"}, clock=lambda: wall[0], mono_clock=lambda: 100.4,
        state_dir=str(tmp_path),
    )
    d = eng.process_rfq(_rfq_input("rfq-absent"), snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE
    out = eng.on_quote_accepted(
        "q:rfq-absent", "no", None, False, True,
        now=NOW + 1.0, receipt_mono=100.0, accept_mono=100.4,
    )
    assert out == "DECLINED"
    del t.venue_quotes["vq-rfq-absent"]  # venue has no record of the quote
    wall[0] = NOW + 2.0
    eng._process_decline_holds(NOW + 2.0)
    assert eng.ledger.get_quote_row("q:rfq-absent")["state"] == "reserved"
    wall[0] = NOW + 2.0 + 121.0
    eng._process_decline_holds(NOW + 2.0 + 121.0)
    assert eng.ledger.get_quote_row("q:rfq-absent")["state"] == "released"
    eng.ledger.close()
    j.close()
