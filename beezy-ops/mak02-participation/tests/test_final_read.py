"""Tests for final_read.py using tiny fixture SQLite stores on tmp_path."""

from __future__ import annotations

import json
import sqlite3

import pytest

import candidate as cand
import final_read as fr
import health_check as hc
from journal import (
    Journal,
    Q_ACCEPTED,
    Q_CONFIRMED,
    Q_EXECUTED,
    Q_SEND_UNCERTAIN,
)
import settlement

try:
    from funnel import FunnelStore
except ImportError:  # pragma: no cover
    FunnelStore = None


def _insert_decision(
    j: Journal,
    rfq_id: str,
    *,
    ts: float,
    action: str = cand.QUOTE,
    reason: str = cand.QUOTE,
    arm: str = "live",
    band: str = "primary",
    price: float = 0.70,
    event_date: str = "2026-12-23",
    games: tuple[str, ...] = ("nba:2026-12-23:CHI@MIA", "nba:2026-12-23:POR@BOS"),
) -> str:
    d = cand.Decision(
        action=action,
        reason=reason,
        rfq_id=rfq_id,
        band=band,
        arm=arm,
        fair_no=price,
        quote_price=price,
        tick_delta=0.0,
        component_games=games,
        component_id=f"cmp:{event_date}",
        event_date=event_date,
        resolved_quantity=1.0,
    )
    legs = [
        {"ticker": "KXNBAGAME-26DEC23CHIMIA-CHI", "side": "yes", "player_norm": None},
        {"ticker": "KXNBAGAME-26DEC23PORBOS-POR", "side": "yes", "player_norm": None},
    ]
    return j.record_decision(d, legs, ts)


def _create_funnel(path: str, rows: list[dict]) -> None:
    if FunnelStore is not None:
        fs = FunnelStore(path)
        try:
            for r in rows:
                fs.record_rfq(r)
        finally:
            fs.close()
        return
    conn = sqlite3.connect(path)
    try:
        conn.execute(
            """
            CREATE TABLE funnel_rfqs (
                rfq_id TEXT PRIMARY KEY, first_seen_ts REAL NOT NULL, received_ts REAL,
                market_ticker TEXT, contracts_raw REAL, resolved_quantity REAL,
                quantity_status TEXT, leg_count INTEGER, legs_json TEXT, game_keys_json TEXT,
                cross_game INTEGER, earliest_start_ts REAL, time_to_start_sec REAL,
                tts_bin TEXT, consensus_coverage INTEGER, min_books INTEGER, fair_no REAL,
                hypothetical_price REAL, band_hypothetical TEXT, eligibility_json TEXT,
                decision_action TEXT, decision_reason TEXT, decision_arm TEXT,
                decision_band TEXT, decision_latency_ms REAL, fair_t1 REAL, fair_t5 REAL,
                fair_t10 REAL, samples_done INTEGER NOT NULL DEFAULT 0, deleted_ts REAL
            )
            """
        )
        for r in rows:
            cols = list(r.keys())
            conn.execute(
                f"INSERT INTO funnel_rfqs ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                [r[c] for c in cols],
            )
        conn.commit()
    finally:
        conn.close()


def test_availability_math_excludes_large_gap(tmp_path):
    avail_path = str(tmp_path / "availability.sqlite3")
    store = hc.AvailabilityStore(avail_path)
    try:
        # 100 eligible minutes: [0, 6000]
        store.upsert_eligible_windows([("2026-12-23", "nba:2026-12-23:A@B", 0.0, 6000.0)])
        # Samples every 5 minutes (300s) from 0..2400 (40 min armed)
        # Gap from 2400..4200 (30 min gap overlapping 20 min eligible? Wait: let's make gap 3600..5400 overlap 20 min
        # by putting window [0, 4800] + [6000, 7200] = 100 eligible min, gap [3600, 5400] = 30 min gap overlapping [3600, 4800] = 20 eligible min)
        store.upsert_eligible_windows([
            ("2026-12-23", "nba:2026-12-23:A@B", 0.0, 4800.0),
            ("2026-12-23", "nba:2026-12-23:C@D", 6000.0, 7200.0),
        ])
    finally:
        store.close()

    # Rebuild cleanly with exact 100 eligible minutes = [0, 4800] (80m) + [6000, 7200] (20m)
    avail_path2 = str(tmp_path / "availability2.sqlite3")
    store2 = hc.AvailabilityStore(avail_path2)
    try:
        store2.upsert_eligible_windows([
            ("2026-12-23", "nba:2026-12-23:A@B", 0.0, 4800.0),
            ("2026-12-23", "nba:2026-12-23:C@D", 6000.0, 7200.0),
        ])
        # Armed on [0, 3600] (60m) with 300s cadence; gap [3600, 5400] (30m, overlaps 20m eligible [3600,4800]);
        # armed on [5400, 7200] (covers 20m eligible [6000,7200]). Total armed = 80m, unknown = 20m, known = 80m -> 100%.
        # Also test a partial outage variant below.
        for t in range(0, 3601, 300):
            store2.record_sample(float(t), "armed_healthy")
        for t in range(5400, 7201, 300):
            store2.record_sample(float(t), "armed_healthy")
    finally:
        store2.close()

    res = fr.compute_availability(avail_path2, start_ts=0.0, end_ts=7200.0)
    assert res["eligible_minutes"] == pytest.approx(100.0)
    assert res["unobserved_eligible_minutes"] == pytest.approx(0.0)
    assert res["unknown_minutes"] == pytest.approx(20.0)
    assert res["known_eligible_minutes"] == pytest.approx(100.0)
    assert res["armed_minutes"] == pytest.approx(80.0)
    assert res["availability_pct"] == pytest.approx(100.0)
    assert res["outages"] == []

    # Same 100 eligible min, 20 min unknown, 60 min armed + 20 min killed -> 75.0%.
    avail_path3 = str(tmp_path / "availability3.sqlite3")
    store3 = hc.AvailabilityStore(avail_path3)
    try:
        store3.upsert_eligible_windows([
            ("2026-12-23", "nba:2026-12-23:A@B", 0.0, 4800.0),
            ("2026-12-23", "nba:2026-12-23:C@D", 6000.0, 7200.0),
        ])
        for t in range(0, 3600, 300):
            store3.record_sample(float(t), "armed_healthy")
        store3.record_sample(3600.0, "armed_healthy")
        store3.record_sample(5400.0, "armed_healthy")
        for t in range(5700, 6000, 300):
            store3.record_sample(float(t), "armed_healthy")
        for t in range(6000, 7200, 300):
            store3.record_sample(float(t), "killed")
        store3.record_sample(7200.0, "armed_healthy")
    finally:
        store3.close()

    res3 = fr.compute_availability(avail_path3, start_ts=0.0, end_ts=7200.0)
    assert res3["eligible_minutes"] == pytest.approx(100.0)
    assert res3["unobserved_eligible_minutes"] == pytest.approx(0.0)
    assert res3["unknown_minutes"] == pytest.approx(20.0)
    assert res3["known_eligible_minutes"] == pytest.approx(100.0)
    assert res3["armed_minutes"] == pytest.approx(60.0)
    assert res3["availability_pct"] == pytest.approx(75.0)
    assert len(res3["outages"]) == 1
    assert res3["outages"][0]["duration_minutes"] == pytest.approx(20.0)
    assert res3["outages"][0]["states"] == ["killed"]


def test_availability_excludes_unobserved_pre_sample_time(tmp_path):
    avail_path = str(tmp_path / "availability_mid.sqlite3")
    store = hc.AvailabilityStore(avail_path)
    try:
        # Single 100-minute eligible window: [0, 6000]
        store.upsert_eligible_windows([("2026-12-23", "nba:2026-12-23:A@B", 0.0, 6000.0)])
        # Samples begin halfway through (t=50 min) with 5-minute (300s <= 600s) cadence
        for t in range(3000, 6001, 300):
            store.record_sample(float(t), "armed_healthy")
    finally:
        store.close()

    res = fr.compute_availability(avail_path, start_ts=0.0, end_ts=6000.0)
    assert res["eligible_minutes"] == pytest.approx(100.0)
    assert res["unobserved_eligible_minutes"] == pytest.approx(50.0)
    assert res["known_eligible_minutes"] == pytest.approx(50.0)
    assert res["armed_minutes"] == pytest.approx(50.0)
    assert res["unknown_minutes"] == pytest.approx(0.0)
    assert res["availability_pct"] == pytest.approx(100.0)
    assert res["outages"] == []

    # Check markdown rendering includes the excluded unobserved field.
    jpath = str(tmp_path / "journal.sqlite3")
    Journal(jpath).close()
    md = fr.build_final_read(journal_path=jpath, availability_path=avail_path, as_of=6000.0)["markdown"]
    assert "Unobserved eligible minutes (excluded): `50.0`" in md


def test_availability_fewer_than_two_samples(tmp_path):
    for label, sample_ts in (("zero", []), ("one", [3000.0])):
        avail_path = str(tmp_path / f"availability_{label}.sqlite3")
        store = hc.AvailabilityStore(avail_path)
        try:
            store.upsert_eligible_windows([("2026-12-23", "nba:2026-12-23:A@B", 0.0, 6000.0)])
            for ts in sample_ts:
                store.record_sample(ts, "armed_healthy")
        finally:
            store.close()

        res = fr.compute_availability(avail_path, start_ts=0.0, end_ts=6000.0)
        assert res["eligible_minutes"] == pytest.approx(100.0)
        assert res["unobserved_eligible_minutes"] == pytest.approx(100.0)
        assert res["known_eligible_minutes"] == pytest.approx(0.0)
        assert res["armed_minutes"] == pytest.approx(0.0)
        assert res["unknown_minutes"] == pytest.approx(0.0)
        assert res["availability_pct"] is None
        assert res.get("note")


def test_funnel_stages_and_denominators(tmp_path):
    jpath = str(tmp_path / "journal.sqlite3")
    fpath = str(tmp_path / "funnel.sqlite3")
    j = Journal(jpath)
    try:
        dec_id = _insert_decision(j, "r-live", ts=100.0)
        j.persist_intent(
            quote_id="q1", decision_id=dec_id, rfq_id="r-live", price=0.70, quantity=1.0,
            reserved_fee=0.015, reserved_exposure=0.715, band="primary",
            component_id="cmp:2026-12-23", event_date="2026-12-23",
            fair_at_submission=0.70, ts=101.0,
        )
        j.mark_sent("q1", "vq1", 102.0)
        j.mark_acked("q1", 103.0)
        j.set_quote_state("q1", Q_ACCEPTED, 104.0)
        j.set_quote_state("q1", Q_CONFIRMED, 105.0)
        j.set_quote_state("q1", Q_EXECUTED, 106.0)
        pos_id = j.record_execution(
            execution_id="e1", quote_id="q1", venue_execution_id="ve1",
            side="no", price=0.70, quantity=1.0, fee_actual=0.01, ts=106.0,
        )
        j.settle_position(pos_id, "no_win", 0.29, 200.0)
    finally:
        j.close()

    rows = [
        {"rfq_id": "r1", "first_seen_ts": 1.0, "cross_game": 0, "resolved_quantity": 1.0, "consensus_coverage": 1, "band_hypothetical": "primary"},
        {"rfq_id": "r2", "first_seen_ts": 2.0, "cross_game": 1, "resolved_quantity": 2.0, "consensus_coverage": 1, "band_hypothetical": "primary"},
        {"rfq_id": "r3", "first_seen_ts": 3.0, "cross_game": 1, "resolved_quantity": None, "consensus_coverage": 1, "band_hypothetical": "primary"},
        {"rfq_id": "r4", "first_seen_ts": 4.0, "cross_game": 1, "resolved_quantity": 1.0, "consensus_coverage": 0, "band_hypothetical": None},
        {"rfq_id": "r5", "first_seen_ts": 5.0, "cross_game": 1, "resolved_quantity": 1.0, "consensus_coverage": 1, "band_hypothetical": "out"},
        {
            "rfq_id": "r6", "first_seen_ts": 6.0, "cross_game": 1, "resolved_quantity": 1.0,
            "consensus_coverage": 1, "band_hypothetical": "primary",
            "decision_action": "QUOTE", "decision_arm": "live", "decision_band": "primary",
        },
        {
            "rfq_id": "r7", "first_seen_ts": 7.0, "cross_game": 1, "resolved_quantity": 1.0,
            "consensus_coverage": 1, "band_hypothetical": "secondary",
            "decision_action": "ABSTAIN", "decision_arm": "control", "decision_band": "secondary",
        },
    ]
    _create_funnel(fpath, rows)

    payload = fr.build_final_read(journal_path=jpath, funnel_path=fpath, as_of=300.0)
    by_stage = {s["stage"]: s for s in payload["report"]["funnel"]["stages"]}
    assert by_stage["observed_unique_rfqs"]["count"] == 7
    assert by_stage["nba_scoped"]["count"] == 7
    assert by_stage["cross_game"]["count"] == 6
    assert by_stage["quantity_one"]["count"] == 4
    assert by_stage["quantity_one"]["breakdown"]["quantity_larger"] == 1
    assert by_stage["quantity_one"]["breakdown"]["quantity_unknown"] == 1
    assert by_stage["consensus_coverage"]["count"] == 3
    assert by_stage["in_band"]["count"] == 2
    assert by_stage["in_band"]["by_band"] == {"primary": 1, "secondary": 1}
    assert by_stage["engine_decision_exists"]["count"] == 2
    assert by_stage["decision_arm_live"]["count"] == 1
    assert by_stage["decision_arm_control"]["count"] == 1
    assert by_stage["quotes_sent"]["count"] == 1
    assert by_stage["quotes_acked"]["count"] == 1
    assert by_stage["quotes_accepted"]["count"] == 1
    assert by_stage["quotes_confirmed"]["count"] == 1
    assert by_stage["executed"]["count"] == 1
    assert by_stage["settled"]["count"] == 1
    assert by_stage["quantity_one"]["of_previous_pct"] == pytest.approx(66.67)


def test_fee_reconciliation_and_integrity_fail_on_uncertain_send(tmp_path):
    jpath = str(tmp_path / "journal.sqlite3")
    j = Journal(jpath)
    try:
        d1 = _insert_decision(j, "r1", ts=100.0)
        j.persist_intent(
            quote_id="q1", decision_id=d1, rfq_id="r1", price=0.70, quantity=1.0,
            reserved_fee=0.015, reserved_exposure=0.715, band="primary",
            component_id="cmp:1", event_date="2026-12-23", fair_at_submission=0.70, ts=101.0,
        )
        j.set_quote_state("q1", Q_SEND_UNCERTAIN, 102.0)

        d2 = _insert_decision(j, "r2", ts=110.0)
        j.persist_intent(
            quote_id="q2", decision_id=d2, rfq_id="r2", price=0.70, quantity=1.0,
            reserved_fee=0.015, reserved_exposure=0.715, band="primary",
            component_id="cmp:2", event_date="2026-12-23", fair_at_submission=0.70, ts=111.0,
        )
        j.record_execution(
            execution_id="e1", quote_id="q2", venue_execution_id="ve1",
            side="no", price=0.70, quantity=1.0, fee_actual=0.01, ts=112.0,
        )
        d3 = _insert_decision(j, "r3", ts=120.0)
        j.persist_intent(
            quote_id="q3", decision_id=d3, rfq_id="r3", price=0.70, quantity=1.0,
            reserved_fee=0.015, reserved_exposure=0.715, band="primary",
            component_id="cmp:3", event_date="2026-12-23", fair_at_submission=0.70, ts=121.0,
        )
        j.record_execution(
            execution_id="e2", quote_id="q3", venue_execution_id="ve2",
            side="no", price=0.70, quantity=1.0, fee_actual=None, ts=122.0,
        )
        j.event("fee_reconciliation_pending", "q3", {}, 122.0)
    finally:
        j.close()

    report = fr.build_final_read(journal_path=jpath, as_of=200.0)["report"]
    assert report["integrity"]["status"] == "FAIL"
    assert report["integrity"]["unexplained_sends"] == 1
    assert report["fee_reconciliation"]["executions_total"] == 2
    assert report["fee_reconciliation"]["executions_with_fee"] == 1
    assert report["fee_reconciliation"]["fee_reconciliation_pct"] == pytest.approx(50.0)
    assert report["fee_reconciliation"]["unresolved_fee_pauses"] == 1
    assert report["verdict"]["verdict"] == "STOP_AND_REPAIR"


def test_economics_two_clusters_vs_one_cluster_and_verdict(tmp_path):
    j1_path = str(tmp_path / "j1.sqlite3")
    j1 = Journal(j1_path)
    try:
        d1 = _insert_decision(j1, "r1", ts=100.0, event_date="2026-12-23")
        j1.persist_intent(
            quote_id="q1", decision_id=d1, rfq_id="r1", price=0.70, quantity=1.0,
            reserved_fee=0.015, reserved_exposure=0.715, band="primary",
            component_id="cmp:1", event_date="2026-12-23", fair_at_submission=0.70, ts=101.0,
        )
        j1.set_quote_state("q1", Q_EXECUTED, 102.0)
        p1 = j1.record_execution(
            execution_id="e1", quote_id="q1", venue_execution_id="ve1",
            side="no", price=0.70, quantity=1.0, fee_actual=0.01, ts=102.0,
        )
        j1.settle_position(p1, "no_win", 0.29, 200.0)
    finally:
        j1.close()

    r1 = fr.build_final_read(journal_path=j1_path, as_of=300.0)["report"]
    assert r1["economics"]["primary"]["economics"] == "not_estimable"
    assert r1["economics"]["primary"]["lower_bound"] is None
    assert r1["verdict"]["verdict"] == "INCONCLUSIVE"

    # Two settled positions on different event_dates -> finite lower_bound.
    j2_path = str(tmp_path / "j2.sqlite3")
    j2 = Journal(j2_path)
    try:
        for idx, (ed, cf) in enumerate((("2026-12-23", 0.29), ("2026-12-24", -0.71))):
            d = _insert_decision(j2, f"r{idx}", ts=100.0 + idx, event_date=ed)
            j2.persist_intent(
                quote_id=f"q{idx}", decision_id=d, rfq_id=f"r{idx}", price=0.70, quantity=1.0,
                reserved_fee=0.015, reserved_exposure=0.715, band="primary",
                component_id=f"cmp:{idx}", event_date=ed, fair_at_submission=0.70, ts=101.0 + idx,
            )
            j2.set_quote_state(f"q{idx}", Q_EXECUTED, 102.0 + idx)
            p = j2.record_execution(
                execution_id=f"e{idx}", quote_id=f"q{idx}", venue_execution_id=f"ve{idx}",
                side="no", price=0.70, quantity=1.0, fee_actual=0.01, ts=102.0 + idx,
            )
            outcome = "no_win" if cf > 0 else "yes_win"
            j2.settle_position(p, outcome, cf, 200.0 + idx)
            settlement.reconcile_position(j2, p, 201.0 + idx)
    finally:
        j2.close()

    r2 = fr.build_final_read(journal_path=j2_path, as_of=300.0)["report"]
    pr = r2["economics"]["primary"]
    assert pr["economics"] == "estimable"
    assert pr["clusters_count"] == 2
    assert pr["settled_contracts"] == pytest.approx(2.0)
    assert pr["net_dollars"] == pytest.approx(-0.42)
    assert pr["net_per_contract"] == pytest.approx(-0.21)
    assert pr["lower_bound"] is not None
    assert pr["upper_bound"] is not None
    assert pr["lower_bound"] < pr["net_per_contract"] < pr["upper_bound"]
    assert r2["integrity"]["status"] == "PASS"


def test_selection_comparison_raw_and_matched(tmp_path):
    fpath = str(tmp_path / "funnel.sqlite3")
    cfg = cand.CandidateConfig()
    legs_no_wins = json.dumps([
        {"market_ticker": "KXNBAGAME-26DEC23CHIMIA-CHI", "side": "yes"},
        {"market_ticker": "KXNBAGAME-26DEC23PORBOS-POR", "side": "yes"},
    ])
    legs_yes_wins = json.dumps([
        {"market_ticker": "KXNBAGAME-26DEC23NYKLAL-NYK", "side": "yes"},
        {"market_ticker": "KXNBAGAME-26DEC23GSWPHX-GSW", "side": "yes"},
    ])
    rows = [
        # Stratum ('primary', 2, '10-30'): one quantity_one (NO wins), one quantity_larger (YES wins)
        {
            "rfq_id": "o1", "first_seen_ts": 1.0, "cross_game": 1, "consensus_coverage": 1,
            "resolved_quantity": 1.0, "leg_count": 2, "time_to_start_sec": 1200.0,
            "tts_bin": "10-30", "fair_no": 0.70, "hypothetical_price": 0.70,
            "band_hypothetical": "primary", "min_books": 3, "legs_json": legs_no_wins,
        },
        {
            "rfq_id": "l1", "first_seen_ts": 2.0, "cross_game": 1, "consensus_coverage": 1,
            "resolved_quantity": 5.0, "leg_count": 2, "time_to_start_sec": 1500.0,
            "tts_bin": "10-30", "fair_no": 0.70, "hypothetical_price": 0.70,
            "band_hypothetical": "primary", "min_books": 2, "legs_json": legs_yes_wins,
        },
        # Unmatched stratum ('secondary', 3, '30-60'): only quantity_larger
        {
            "rfq_id": "l2", "first_seen_ts": 3.0, "cross_game": 1, "consensus_coverage": 1,
            "resolved_quantity": 10.0, "leg_count": 3, "time_to_start_sec": 2400.0,
            "tts_bin": "30-60", "fair_no": 0.92, "hypothetical_price": 0.92,
            "band_hypothetical": "secondary", "min_books": 4, "legs_json": legs_no_wins,
        },
    ]
    _create_funnel(fpath, rows)

    outcome_map = {
        "KXNBAGAME-26DEC23CHIMIA-CHI": False,
        "KXNBAGAME-26DEC23PORBOS-POR": True,
        "KXNBAGAME-26DEC23NYKLAL-NYK": True,
        "KXNBAGAME-26DEC23GSWPHX-GSW": True,
    }
    res = fr.selection_comparison(fpath, lambda tk, _side: outcome_map.get(tk))
    fee_70 = cand.fee_max(1.0, 0.70, cfg)
    pnl_no_70 = settlement.cashflow_for(0.70, 1.0, fee_70, False)
    pnl_yes_70 = settlement.cashflow_for(0.70, 1.0, fee_70, True)

    assert res["quantity_one"]["n"] == 1
    assert res["quantity_one"]["settled_n"] == 1
    assert res["quantity_one"]["mean_pnl_per_contract"] == pytest.approx(pnl_no_70)
    assert res["quantity_larger"]["n"] == 2
    assert res["quantity_larger"]["settled_n"] == 2
    assert res["quantity_larger"]["mean_leg_count"] == pytest.approx(2.5)
    assert res["matched"]["label"] == "descriptive_not_causal"
    assert res["matched"]["matched_strata_count"] == 1
    assert res["matched"]["overlap_strata_count"] == 1
    assert res["matched"]["matched_diff_one_minus_larger"] == pytest.approx(pnl_no_70 - pnl_yes_70)
