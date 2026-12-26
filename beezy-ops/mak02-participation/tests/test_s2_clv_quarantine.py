"""Tests for S2 CLV quarantine, unreconciled state, event-keyed closes, and auto-halt."""

from __future__ import annotations

import pytest

import candidate as cand
from journal import Journal
from s2_clv import (
    PRINT_QUARANTINED,
    PRINT_UNRECONCILED,
    PRINT_VALID,
    S2ClvStore,
    normalize_event_id,
)

NOW = 1798300000.0
TIP = NOW + 3600.0


def _seed_journal_quote_and_fill(
    j: Journal,
    rfq_id: str,
    *,
    p1: float = 0.50,
    p2: float = 0.50,
    start_ts: float = TIP,
    price: float = 0.75,
    qty: float = 10.0,
    game1: str = "nba:2026-12-26:CHI@MIA",
    game2: str = "nba:2026-12-26:POR@BOS",
):
    d = cand.Decision(
        cand.QUOTE,
        cand.QUOTE,
        rfq_id,
        band="primary",
        arm="live",
        fair_no=0.75,
        quote_price=price,
        tick_delta=0.0,
        component_games=(game1, game2),
        component_id="comp:1",
        event_date="2026-12-26",
        resolved_quantity=qty,
    )
    legs = [
        {"ticker": "L1", "side": "yes", "game_key": game1, "p_cons_yes": p1, "source_ts": NOW, "game_start_ts": start_ts},
        {"ticker": "L2", "side": "no", "game_key": game2, "p_cons_yes": p2, "source_ts": NOW, "game_start_ts": start_ts},
    ]
    j.record_decision(d, legs, NOW)
    qid = f"q:{rfq_id}"
    j.persist_intent(
        quote_id=qid, decision_id=f"dec:{rfq_id}", rfq_id=rfq_id,
        price=price, quantity=qty, reserved_fee=0.14, reserved_exposure=price * qty + 0.14,
        band="primary", component_id="comp:1", event_date="2026-12-26",
        fair_at_submission=0.75, ts=NOW,
    )
    j.mark_sent(qid, f"vq-{rfq_id}", NOW)
    j.record_execution(
        execution_id=f"ex-{rfq_id}", quote_id=qid, venue_execution_id=f"vx-{rfq_id}",
        side="no", price=price, quantity=qty, fee_actual=0.14, ts=NOW + 1.0,
    )
    j.set_quote_state(qid, "executed", NOW + 1.0)


def test_corrupted_print_field_quarantined_and_excluded_from_capture_and_halt(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))

    _seed_journal_quote_and_fill(j, "rfq-bad-p", p1=0.50, p2=0.50)
    # Record a print whose leg 0 p_quote mismatches journal (0.60 instead of 0.50)
    clv.record_print(
        rfq_id="rfq-bad-p",
        quote_id="q:rfq-bad-p",
        band="primary",
        quote_price=0.75,
        fair_no=0.75,
        reserve=0.0,
        ts=NOW,
        legs=[
            {"ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": TIP, "p_quote": 0.60},
            {"ticker": "L2", "side": "no", "game_key": "nba:2026-12-26:POR@BOS", "start_ts": TIP, "p_quote": 0.50},
        ],
        state=PRINT_VALID,
    )
    clv.mark_filled("rfq-bad-p")

    res = clv.reconcile_with_journal(j, now=NOW + 2.0)
    assert res["quarantined"] == 1
    pr = clv.get_print("rfq-bad-p")
    assert pr["state"] == PRINT_QUARANTINED
    assert "p_quote_mismatch" in pr["quarantine_reason"]

    # Excluded from open_print_legs (close capture) and rejected by record_leg_close
    assert clv.open_print_legs() == []
    assert clv.record_leg_close("rfq-bad-p", 0, 0.55, closed_ts=NOW + 5.0) is False

    acct = clv.fills_accounting()
    assert acct["fills_total"] == 1
    assert acct["fills_excluded_quarantine"] == 1
    assert acct["fills_fully_observed"] == 0
    assert acct["pooled_mean_fully_observed"] is None

    clv.close()
    j.close()


def test_absent_decision_evidence_is_unreconciled_never_valid(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))

    # Print exists in clv_store marked VALID, but journal has NO decision for it
    clv.record_print(
        rfq_id="rfq-orphan",
        quote_id="q:rfq-orphan",
        band="primary",
        quote_price=0.75,
        fair_no=0.75,
        reserve=0.0,
        ts=NOW,
        legs=[{"ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": TIP, "p_quote": 0.50}],
        state=PRINT_VALID,
    )
    clv.mark_filled("rfq-orphan")

    res = clv.reconcile_with_journal(j, now=NOW + 1.0)
    assert res["unreconciled"] == 1
    assert clv.get_print("rfq-orphan")["state"] == PRINT_UNRECONCILED
    assert clv.open_print_legs() == []
    assert clv.fills_accounting()["fills_unreconciled"] == 1

    clv.close()
    j.close()


def test_event_keyed_closes_prevent_overwrite_and_enforce_conservative_900s_rule(tmp_path):
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))

    ev1 = "nba:2026-12-26:CHI@MIA"
    ev2 = "nba:2026-12-27:CHI@MIA"
    tip1 = NOW + 3600.0
    tip2 = NOW + 28 * 3600.0

    # Event 1 capture (valid: capture_ts <= tip1, conservative_ts within 900s of tip1)
    clv.record_close_observation(
        normalize_event_id("nba:2026-12-26-CHI-MIA"),
        "L_REUSED",
        "yes",
        p_selected=0.42,
        capture_ts=tip1 - 60.0,
        conservative_ts=tip1 - 120.0,
        n_books=3,
    )
    # Earlier capture for ev1
    clv.record_close_observation(
        ev1, "L_REUSED", "yes", p_selected=0.40,
        capture_ts=tip1 - 300.0, conservative_ts=tip1 - 310.0, n_books=3,
    )
    # Invalid capture for ev1 (captured after tip1!)
    clv.record_close_observation(
        ev1, "L_REUSED", "yes", p_selected=0.99,
        capture_ts=tip1 + 5.0, conservative_ts=tip1 - 10.0, n_books=3,
    )
    # Later observation on DIFFERENT event ev2 for same ticker & side must NOT overwrite ev1!
    clv.record_close_observation(
        ev2, "L_REUSED", "yes", p_selected=0.77,
        capture_ts=tip2 - 30.0, conservative_ts=tip2 - 45.0, n_books=3,
    )

    obs1 = clv.get_close_observation(ev1, "L_REUSED", "yes", start_ts=tip1)
    assert obs1 is not None
    assert obs1["event_id"] == ev1
    assert obs1["p_selected"] == pytest.approx(0.42)  # latest valid pregame capture for ev1

    obs2 = clv.get_close_observation(ev2, "L_REUSED", "yes", start_ts=tip2)
    assert obs2 is not None
    assert obs2["event_id"] == ev2
    assert obs2["p_selected"] == pytest.approx(0.77)

    # Conservative oldest-constituent age > 900s before tip -> rejected
    ev3 = "nba:2026-12-28:POR@BOS"
    tip3 = NOW + 50 * 3600.0
    clv.record_close_observation(
        ev3, "L_STALE_CLOSE", "yes", p_selected=0.50,
        capture_ts=tip3 - 10.0, conservative_ts=tip3 - 901.0, n_books=3,
    )
    assert clv.get_close_observation(ev3, "L_STALE_CLOSE", "yes", start_ts=tip3) is None

    clv.close()


def test_auto_halt_trips_at_20_valid_fills_with_exclusion_counts(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))

    # Add 20 VALID filled prints with mean leg CLV = -2.0c (< -1.5c)
    for i in range(20):
        rid = f"rfq-h-{i}"
        _seed_journal_quote_and_fill(j, rid)
        clv.record_print(
            rfq_id=rid, quote_id=f"q:{rid}", band="primary", quote_price=0.75,
            fair_no=0.75, reserve=0.0, ts=NOW,
            legs=[
                {"ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": TIP, "p_quote": 0.50},
                {"ticker": "L2", "side": "no", "game_key": "nba:2026-12-26:POR@BOS", "start_ts": TIP, "p_quote": 0.50},
            ],
            state=PRINT_VALID,
        )
        clv.mark_filled(rid)
        clv.record_leg_close(rid, 0, 0.52, closed_ts=TIP + 5)  # -0.02
        clv.record_leg_close(rid, 1, 0.52, closed_ts=TIP + 5)  # -0.02

    # Add 2 quarantined fills (even with huge positive CLV, must NOT rescue halt mean!)
    for k in range(2):
        rid = f"rfq-q-{k}"
        _seed_journal_quote_and_fill(j, rid)
        clv.record_print(
            rfq_id=rid, quote_id=f"q:{rid}", band="primary", quote_price=0.75,
            fair_no=0.75, reserve=0.0, ts=NOW,
            legs=[
                {"ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": TIP, "p_quote": 0.99},
            ],
            state=PRINT_QUARANTINED,
            quarantine_reason="corrupted",
        )
        clv.mark_filled(rid)

    # Add 1 VALID fill with missing close
    rid_m = "rfq-miss"
    _seed_journal_quote_and_fill(j, rid_m)
    clv.record_print(
        rfq_id=rid_m, quote_id=f"q:{rid_m}", band="primary", quote_price=0.75,
        fair_no=0.75, reserve=0.0, ts=NOW,
        legs=[
            {"ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": TIP, "p_quote": 0.50},
        ],
        state=PRINT_VALID,
    )
    clv.mark_filled(rid_m)
    clv.record_missing_close(rid_m, 0, TIP + 5)

    ev = clv.evaluate_auto_halt()
    assert ev["tripped"] is True
    assert ev["mean_leg_clv"] == pytest.approx(-0.02)
    assert ev["fills_total"] == 23
    assert ev["fills_fully_observed"] == 20
    assert ev["fills_excluded_quarantine"] == 2
    assert ev["fills_missing_closes"] == 1

    clv.close()
    j.close()
