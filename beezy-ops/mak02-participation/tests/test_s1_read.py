"""Tests for OPS-225 S1 January 20 read module (F13)."""

from __future__ import annotations

import json
import random
from datetime import datetime

import pytest

import candidate as cand
from funnel import FunnelStore
from journal import Journal, Q_SENT
from s1_clv import ClvStore
from s1_config import FROZEN_CFG, QUOTES_STOP_TS
from s1_read import _compute_cr1_clusters, build_read, compute_missingness_bounds

D1 = datetime(2026, 12, 26, 19, 0, tzinfo=cand.ET).timestamp()
D2 = datetime(2026, 12, 27, 19, 0, tzinfo=cand.ET).timestamp()
D3 = datetime(2026, 12, 28, 19, 0, tzinfo=cand.ET).timestamp()


def _seed_settled_fill(
    store: ClvStore,
    j: Journal,
    rid: str,
    *,
    games: tuple[str, ...],
    start_ts: float,
    minutes_out: float,
    fair_no: float,
    price: float,
    leg_clvs: list[float | None],
    outcome: str,
    cashflow: float,
    dec_ts: float = 1798200000.0,
    reconciled: bool = True,
):
    d = cand.Decision(
        cand.QUOTE,
        cand.QUOTE,
        rid,
        band="primary",
        arm="live",
        fair_no=fair_no,
        quote_price=price,
        tick_delta=round(price - fair_no, 4),
        component_games=games,
        component_id=f"c:{rid}",
        event_date="2026-12-26",
        resolved_quantity=1.0,
    )
    leg_dicts = [
        {
            "ticker": f"{rid}-L{i}",
            "side": "yes",
            "game_key": games[i % len(games)],
            "start_ts": start_ts,
            "game_start_ts": start_ts,
            "p_cons_yes": 0.50,
            "p_quote": 0.50,
        }
        for i in range(len(leg_clvs))
    ]
    j.record_decision(d, leg_dicts, dec_ts)
    qid = f"q:{rid}"
    j.persist_intent(
        quote_id=qid,
        decision_id=f"dec:{rid}",
        rfq_id=rid,
        price=price,
        quantity=1.0,
        reserved_fee=0.01,
        reserved_exposure=round(price + 0.01, 4),
        band="primary",
        component_id=f"c:{rid}",
        event_date="2026-12-26",
        fair_at_submission=fair_no,
        ts=dec_ts,
    )
    j.set_quote_state(qid, Q_SENT, dec_ts, venue_quote_id=f"vq-{rid}")
    pos_id = j.record_execution(
        execution_id=f"ex:{rid}",
        quote_id=qid,
        venue_execution_id=f"vex:{rid}",
        side="no",
        price=price,
        quantity=1.0,
        fee_actual=0.01,
        ts=dec_ts + 1.0,
    )
    j.set_quote_state(qid, "executed", dec_ts + 1.0)
    j.settle_position(pos_id, outcome, cashflow, dec_ts + 10.0)
    if reconciled:
        j.mark_reconciled(pos_id, dec_ts + 11.0)

    store.record_print(
        rfq_id=rid,
        quote_id=qid,
        band="primary",
        quote_price=price,
        fair_no=fair_no,
        reserve=0.01,
        ts=dec_ts,
        legs=leg_dicts,
        minutes_out=minutes_out,
    )
    store.mark_filled(rid)
    for idx, clv_val in enumerate(leg_clvs):
        if clv_val is None:
            store.record_missing_close(rid, idx, start_ts + 10.0)
        else:
            store.record_leg_close(rid, idx, 0.50 - clv_val, closed_ts=start_ts + 10.0)


def test_read_clv_pooled_vs_fill_weighted_bootstrap_and_strata(tmp_path):
    store = ClvStore(str(tmp_path / "clv.sqlite3"))
    j = Journal(str(tmp_path / "j.sqlite3"))

    # Fill 1 (D1, 2 legs, overlap 30m): CLVs +0.02, +0.02 -> print mean = +0.02
    _seed_settled_fill(
        store, j, "f1",
        games=("g1", "g2"), start_ts=D1, minutes_out=30.0,
        fair_no=0.75, price=0.75, leg_clvs=[0.02, 0.02],
        outcome="no_win", cashflow=0.24, dec_ts=1798200000.0,
    )
    # Fill 2 (D2, 1 leg, wide 300m): CLV -0.01 -> print mean = -0.01
    _seed_settled_fill(
        store, j, "f2",
        games=("g3", "g4"), start_ts=D2, minutes_out=300.0,
        fair_no=0.75, price=0.74, leg_clvs=[-0.01],
        outcome="no_win", cashflow=0.25, dec_ts=1798200050.0,
    )
    # Fill 3 (D3, 1 leg, wide 300m): CLV +0.03 -> print mean = +0.03
    _seed_settled_fill(
        store, j, "f3",
        games=("g5", "g6"), start_ts=D3, minutes_out=300.0,
        fair_no=0.80, price=0.79, leg_clvs=[0.03],
        outcome="yes_win", cashflow=-0.80, dec_ts=1798200100.0,
    )
    # Overlap control-priority abstention + start-lock REJ_CONCURRENT_CAP event before unlock
    d_cp = cand.Decision(
        cand.ABSTAIN, "S1_CONTROL_PRIORITY", "cp-1",
        component_games=("g1", "g2"),
    )
    j.record_decision(
        d_cp,
        [{"ticker": "A", "side": "yes", "game_key": "g1", "p_cons_yes": 0.50, "game_start_ts": D1}],
        D1 - 30 * 60,
    )
    j.event("quote_gate_rejected", "rej-1", {"reason": "REJ_CONCURRENT_CAP"}, 1798200005.0)

    out1 = build_read(store, j, now=D3 + 100.0)
    out2 = build_read(store, j, now=D3 + 100.0)
    # JSON-serializable and deterministic
    assert json.dumps(out1) == json.dumps(out2)

    # Pooled = (0.02 + 0.02 - 0.01 + 0.03) / 4 = 0.015; fill-weighted = (0.02 - 0.01 + 0.03) / 3 = 0.013333
    assert out1["clv"]["pooled_leg_clv"] == pytest.approx(0.015)
    assert out1["clv"]["fill_weighted_clv"] == pytest.approx(0.04 / 3.0, abs=1e-6)
    assert out1["clv"]["basket_size_distribution"] == {"1": 2, "2": 1}

    # Bootstrap deterministic and contains point estimate
    cu = out1["clustered_uncertainty"]
    assert cu["n_clusters"] == 3
    assert cu["dof"] == 2
    assert cu["se_cr1"] > 0
    lo_b, hi_b = cu["wild_bootstrap_ci_95"]
    assert lo_b <= cu["point_estimate"] <= hi_b

    # Strata: overlap (30m) vs wide_only (300m)
    assert out1["strata"]["overlap"]["fills"] == 1
    assert out1["strata"]["overlap"]["pooled_leg_clv"] == pytest.approx(0.02)
    assert out1["strata"]["wide_only"]["fills"] == 2
    assert out1["strata"]["wide_only"]["pooled_leg_clv"] == pytest.approx(0.01)
    bal_tot = out1["strata"]["overlap_split_balance"]["total"]
    assert bal_tot["control_live"] == {"decisions": 1, "candidate_selected": 0, "gate_passed": 0, "sends": 0, "fills": 0}
    assert bal_tot["s1_stratum"] == {"decisions": 0, "candidate_selected": 0, "gate_passed": 0, "sends": 0, "fills": 0}
    assert bal_tot["total_decisions"] == 1

    # Settlement stat: (1-0.75 + 1-0.75 + 0-0.80) / 3 = -0.30 / 3 = -0.10
    assert out1["settlement"]["n_settled"] == 3
    assert out1["settlement"]["mean_settle_minus_fair"] == pytest.approx(-0.10)

    # Criterion undefined/inconclusive because total_pnl = 0.24 + 0.25 - 0.80 = -0.31 <= 0
    lg = out1["largest_game_pnl"]
    assert lg["rule"] == "pnl_share"
    assert lg["criterion_status"] == "undefined_inconclusive"
    assert lg["ratio"] is None
    assert lg["passes_35pct"] is None
    assert lg["diagnostics"]["gross_loss_share"] == pytest.approx(1.0)

    # Start-lock captured REJ_CONCURRENT_CAP before 1798200011.0
    assert out1["start_lock"]["unlocked"] is True
    assert out1["start_lock"]["rej_concurrent_cap_count"] == 1
    store.close()
    j.close()


def test_missingness_bounds_10pct_fixture(tmp_path):
    store = ClvStore(str(tmp_path / "clv_b.sqlite3"))
    j = Journal(str(tmp_path / "j_b.sqlite3"))

    # 10 legs total across 5 two-leg prints: 9 observed at -0.004, 1 missing (m = 0.10)
    # Bounds: [(1-0.1)*(-0.004) - 0.05*0.1, (1-0.1)*(-0.004) + 0.01*0.1] = [-0.0086, -0.0026]
    # Contains -0.005 -> bounds_cross_threshold = True
    for i in range(4):
        _seed_settled_fill(
            store, j, f"b{i}",
            games=(f"ga{i}", f"gb{i}"), start_ts=D1, minutes_out=200.0,
            fair_no=0.75, price=0.74, leg_clvs=[-0.004, -0.004],
            outcome="no_win", cashflow=0.25, dec_ts=1798200000.0 + i,
        )
    _seed_settled_fill(
        store, j, "b4",
        games=("ga4", "gb4"), start_ts=D1, minutes_out=200.0,
        fair_no=0.75, price=0.74, leg_clvs=[-0.004, None],
        outcome="no_win", cashflow=0.25, dec_ts=1798200010.0,
    )

    out = build_read(store, j, now=D1 + 100.0)
    mb = out["missingness_bounds"]
    assert mb["missing_fraction"] == pytest.approx(0.10)
    assert mb["observed_mean"] == pytest.approx(-0.004)
    assert mb["lower"] == pytest.approx(-0.0086)
    assert mb["upper"] == pytest.approx(-0.0026)
    assert mb["bounds_cross_threshold"] is True
    store.close()
    j.close()


def _rfq_id_for_split(prefix: str, target_arm: str) -> str:
    for i in range(500):
        rid = f"{prefix}-{i}"
        if cand.split_arm(rid, FROZEN_CFG) == target_arm:
            return rid
    raise AssertionError(f"no {target_arm} rfq_id found")


def test_r3_f9_balance_population_includes_nonpriority_abstentions(tmp_path):
    store = ClvStore(str(tmp_path / "clv_bal.sqlite3"))
    j = Journal(str(tmp_path / "j_bal.sqlite3"))
    s1_rid = _rfq_id_for_split("bal-s1", "control")
    live_rid = _rfq_id_for_split("bal-lv", "live")

    # Non-priority gate abstention inside control window on s1_stratum RFQ
    d1 = cand.Decision(cand.ABSTAIN, "S1_BOOK_COUNT", s1_rid, component_games=("g1", "g2"))
    j.record_decision(
        d1,
        [{"ticker": "A", "side": "yes", "game_key": "g1", "p_cons_yes": 0.50, "game_start_ts": D1}],
        D1 - 30 * 60,
    )
    # Non-priority abstention inside control window on control_live RFQ
    d2 = cand.Decision(cand.ABSTAIN, "S1_LEG_AGE", live_rid, component_games=("g1", "g2"))
    j.record_decision(
        d2,
        [{"ticker": "B", "side": "yes", "game_key": "g1", "p_cons_yes": 0.50, "game_start_ts": D1}],
        D1 - 25 * 60,
    )

    out = build_read(store, j, now=D1 + 100.0)
    tot = out["strata"]["overlap_split_balance"]["total"]
    assert tot["s1_stratum"] == {"decisions": 1, "candidate_selected": 0, "gate_passed": 0, "sends": 0, "fills": 0}
    assert tot["control_live"] == {"decisions": 1, "candidate_selected": 0, "gate_passed": 0, "sends": 0, "fills": 0}
    assert tot["total_decisions"] == 2
    store.close()
    j.close()


def test_r3_f9_missingness_counts_unresolved_and_no_data_case(tmp_path):
    store = ClvStore(str(tmp_path / "clv_miss.sqlite3"))
    # 5 two-leg fills -> 10 legs total: 6 observed (+0.01), 2 missing, 2 unresolved
    for i in range(3):
        rid = f"obs-{i}"
        store.record_print(
            rfq_id=rid, quote_id=f"q:{rid}", band="primary", quote_price=0.75,
            fair_no=0.75, reserve=0.0, ts=1798200000.0,
            legs=[
                {"ticker": f"{rid}-0", "side": "yes", "game_key": "g1", "start_ts": D1, "p_quote": 0.50},
                {"ticker": f"{rid}-1", "side": "yes", "game_key": "g2", "start_ts": D1, "p_quote": 0.50},
            ],
        )
        store.mark_filled(rid)
        store.record_leg_close(rid, 0, 0.49, closed_ts=D1)
        store.record_leg_close(rid, 1, 0.49, closed_ts=D1)

    store.record_print(
        rfq_id="miss-all", quote_id="q:miss-all", band="primary", quote_price=0.75,
        fair_no=0.75, reserve=0.0, ts=1798200000.0,
        legs=[
            {"ticker": "M0", "side": "yes", "game_key": "g1", "start_ts": D1, "p_quote": 0.50},
            {"ticker": "M1", "side": "yes", "game_key": "g2", "start_ts": D1, "p_quote": 0.50},
        ],
    )
    store.mark_filled("miss-all")
    store.record_missing_close("miss-all", 0, D1)
    store.record_missing_close("miss-all", 1, D1)

    store.record_print(
        rfq_id="unres-all", quote_id="q:unres-all", band="primary", quote_price=0.75,
        fair_no=0.75, reserve=0.0, ts=1798200000.0,
        legs=[
            {"ticker": "U0", "side": "yes", "game_key": "g1", "start_ts": D1, "p_quote": 0.50},
            {"ticker": "U1", "side": "yes", "game_key": "g2", "start_ts": D1, "p_quote": 0.50},
        ],
    )
    store.mark_filled("unres-all")

    mb = compute_missingness_bounds(store)
    assert mb["no_data"] is False
    assert mb["legs_total"] == 10
    assert mb["legs_observed"] == 6
    assert mb["legs_missing"] == 2
    assert mb["legs_unresolved"] == 2
    assert mb["legs_unobserved"] == 4
    assert mb["missing_fraction"] == pytest.approx(0.4)
    assert mb["observed_weight"] == pytest.approx(0.6)
    assert mb["lower"] == pytest.approx(0.6 * 0.01 - 0.05 * 0.4)
    assert mb["upper"] == pytest.approx(0.6 * 0.01 + 0.01 * 0.4)
    assert mb["sensitivity_bounds"]["lower"] == pytest.approx(0.6 * 0.01 - 0.10 * 0.4)
    assert mb["sensitivity_bounds"]["upper"] == pytest.approx(0.6 * 0.01 + 0.02 * 0.4)
    store.close()

    # Zero observed legs -> no_data True and bounds_cross_threshold True
    empty_store = ClvStore(str(tmp_path / "clv_empty.sqlite3"))
    mb0 = compute_missingness_bounds(empty_store)
    assert mb0["no_data"] is True
    assert mb0["observed_mean"] is None
    assert mb0["bounds_cross_threshold"] is True
    empty_store.close()


def test_r3_f9_settlement_uncertainty_and_low_cluster_flag(tmp_path):
    store = ClvStore(str(tmp_path / "clv_su.sqlite3"))
    j = Journal(str(tmp_path / "j_su.sqlite3"))
    _seed_settled_fill(
        store, j, "s1", games=("g1", "g2"), start_ts=D1, minutes_out=200.0,
        fair_no=0.70, price=0.70, leg_clvs=[0.01], outcome="no_win", cashflow=0.29,
    )
    _seed_settled_fill(
        store, j, "s2", games=("g3", "g4"), start_ts=D2, minutes_out=200.0,
        fair_no=0.75, price=0.75, leg_clvs=[0.01], outcome="no_win", cashflow=0.24,
    )
    _seed_settled_fill(
        store, j, "s3", games=("g5", "g6"), start_ts=D3, minutes_out=200.0,
        fair_no=0.80, price=0.80, leg_clvs=[0.01], outcome="yes_win", cashflow=-0.80,
    )

    out = build_read(store, j, now=D3 + 100.0)
    su = out["settlement_uncertainty"]
    assert su["n_clusters"] == 3
    assert su["dof"] == 2
    assert su["se_cr1"] > 0
    assert su["ci_95_cr1"][0] <= su["point_estimate"] <= su["ci_95_cr1"][1]
    assert su["low_cluster_count"] is True
    assert out["clustered_uncertainty"]["low_cluster_count"] is True
    assert "wild_bootstrap_note" in out["clustered_uncertainty"]
    store.close()
    j.close()


def test_r3_f9_start_lock_requires_reconciliation_event(tmp_path):
    store = ClvStore(str(tmp_path / "clv_sl.sqlite3"))
    j = Journal(str(tmp_path / "j_sl.sqlite3"))
    _seed_settled_fill(
        store, j, "sl-1", games=("g1", "g2"), start_ts=D1, minutes_out=200.0,
        fair_no=0.75, price=0.74, leg_clvs=[0.01], outcome="no_win", cashflow=0.25,
        dec_ts=1798200000.0, reconciled=False,
    )
    # Gate rejection referencing sl-1 (joined on ref) inside lock window
    d_cf = cand.Decision(
        cand.QUOTE, cand.QUOTE, "cf-1", band="primary", arm="live",
        fair_no=0.75, quote_price=0.74, tick_delta=-0.01,
        component_games=("g3", "g4"), component_id="c:cf-1",
        event_date="2026-12-26", resolved_quantity=1.0,
    )
    j.record_decision(d_cf, [], 1798200004.0)
    j.event("quote_gate_rejected", "cf-1", {"reason": "REJ_CONCURRENT_CAP"}, 1798200005.0)

    out_locked = build_read(store, j, now=D1 + 100.0)
    sl_locked = out_locked["start_lock"]
    assert sl_locked["unlocked"] is False
    assert sl_locked["end_ts"] == pytest.approx(min(D1 + 100.0, QUOTES_STOP_TS))
    assert sl_locked["gate_rejections_during_lock"] == 1
    assert sl_locked["eligible_counterfactuals"] == 1

    # Now mark reconciled -> unlocks at reconciliation event ts
    pos = j.positions(state="settled")[0]
    j.mark_reconciled(pos["position_id"], 1798200020.0)
    out_unlocked = build_read(store, j, now=D1 + 100.0)
    assert out_unlocked["start_lock"]["unlocked"] is True
    assert out_unlocked["start_lock"]["end_ts"] == pytest.approx(1798200020.0)
    store.close()
    j.close()


def test_r3_f9_denominators_unknown_without_funnel(tmp_path):
    store = ClvStore(str(tmp_path / "clv_den.sqlite3"))
    j = Journal(str(tmp_path / "j_den.sqlite3"))
    _seed_settled_fill(
        store, j, "den-1", games=("g1", "g2"), start_ts=D1, minutes_out=200.0,
        fair_no=0.75, price=0.74, leg_clvs=[0.01], outcome="no_win", cashflow=0.25,
    )

    out_no_funnel = build_read(store, j, now=D1 + 100.0)
    stages = out_no_funnel["denominators"]["stages"]
    assert stages["received"] == {
        "count": "unknown",
        "source": "funnel_unavailable",
        "loss_counters": {
            "expired_shed": "unknown",
            "queue_overflow_dropped": "unknown",
            "writer_dropped_ops": "unknown",
        },
        "complete": False,
    }
    assert stages["admission"] == {
        "count": "unknown",
        "source": "funnel_unavailable",
        "loss_counters": {
            "expired_shed": "unknown",
            "queue_overflow_dropped": "unknown",
            "writer_dropped_ops": "unknown",
        },
        "complete": False,
    }
    assert stages["decisions"]["source"] == "journal"
    assert stages["sends"]["source"] == "journal"
    assert stages["fills"]["source"] == "journal"

    funnel = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    funnel.record_rfq({
        "rfq_id": "den-1",
        "first_seen_ts": 1798200000.0,
        "received_ts": 1798200000.0,
        "leg_count": 2,
    })
    out_with_funnel = build_read(store, j, now=D1 + 100.0, funnel_store=funnel)
    stages_f = out_with_funnel["denominators"]["stages"]
    assert stages_f["received"]["count"] == 1
    assert stages_f["received"]["source"] == "funnel_store"
    assert stages_f["admission"]["count"] == 1
    funnel.close()
    store.close()
    j.close()


def test_r3_f9_largest_game_nonpositive_is_inconclusive_diagnostic_only(tmp_path):
    store = ClvStore(str(tmp_path / "clv_lg.sqlite3"))
    j = Journal(str(tmp_path / "j_lg.sqlite3"))
    _seed_settled_fill(
        store, j, "lg-1", games=("g1", "g2"), start_ts=D1, minutes_out=200.0,
        fair_no=0.75, price=0.74, leg_clvs=[0.01], outcome="no_win", cashflow=0.10,
    )
    _seed_settled_fill(
        store, j, "lg-2", games=("g1", "g3"), start_ts=D2, minutes_out=200.0,
        fair_no=0.75, price=0.74, leg_clvs=[0.01], outcome="yes_win", cashflow=-0.30,
    )

    out = build_read(store, j, now=D2 + 100.0)
    lg = out["largest_game_pnl"]
    assert lg["total_pnl"] == pytest.approx(-0.20)
    assert lg["ratio"] is None
    assert lg["criterion_status"] == "undefined_inconclusive"
    assert lg["passes_35pct"] is None
    assert lg["attribution"] == "full_to_each_game_non_additive"
    assert "loss_share" not in lg and "gross_loss_share" not in lg
    assert lg["diagnostics"]["gross_loss_share"] == pytest.approx(1.0)
    assert out["verdicts"]["safety"] == "inconclusive"
    store.close()
    j.close()


def test_r3_f9_verdict_rules_fixtures(tmp_path):
    # Fixture 1: met across clv_check and settlement_check (5 slate dates so G >= 5)
    s_met = ClvStore(str(tmp_path / "clv_met.sqlite3"))
    j_met = Journal(str(tmp_path / "j_met.sqlite3"))
    for i in range(5):
        _seed_settled_fill(
            s_met, j_met, f"met-{i}",
            games=(f"ga{i}", f"gb{i}"), start_ts=D1 + i * 86400.0, minutes_out=200.0,
            fair_no=0.65 + (i % 3) * 0.01, price=0.64, leg_clvs=[0.01],
            outcome="no_win", cashflow=0.35, dec_ts=1798200000.0 + i,
        )
    out_met = build_read(s_met, j_met, now=D1 + 5 * 86400.0)
    assert out_met["verdicts"]["clv_check"] == "met"
    assert out_met["verdicts"]["settlement_check"] == "met"
    assert out_met["verdicts"]["overall"]["read_type"] == "descriptive"
    s_met.close()
    j_met.close()

    # Fixture 2: not_met across clv_check and settlement_check (5 slate dates)
    s_nm = ClvStore(str(tmp_path / "clv_nm.sqlite3"))
    j_nm = Journal(str(tmp_path / "j_nm.sqlite3"))
    for i in range(5):
        _seed_settled_fill(
            s_nm, j_nm, f"nm-{i}",
            games=(f"ga{i}", f"gb{i}"), start_ts=D1 + i * 86400.0, minutes_out=200.0,
            fair_no=0.70 + (i % 3) * 0.01, price=0.69, leg_clvs=[-0.02],
            outcome="yes_win", cashflow=-0.70, dec_ts=1798200000.0 + i,
        )
    out_nm = build_read(s_nm, j_nm, now=D1 + 5 * 86400.0)
    assert out_nm["verdicts"]["clv_check"] == "not_met"
    assert out_nm["verdicts"]["settlement_check"] == "not_met"
    s_nm.close()
    j_nm.close()

    # Fixture 3: inconclusive across clv_check (bounds cross -0.005) and settlement_check (CI crosses 0)
    s_inc = ClvStore(str(tmp_path / "clv_inc.sqlite3"))
    j_inc = Journal(str(tmp_path / "j_inc.sqlite3"))
    for i in range(5):
        is_win = i < 3
        _seed_settled_fill(
            s_inc, j_inc, f"inc-{i}",
            games=(f"ga{i}", f"gb{i}"), start_ts=D1 + i * 86400.0, minutes_out=200.0,
            fair_no=0.75, price=0.74,
            leg_clvs=[-0.004] if i < 4 else [None],
            outcome="no_win" if is_win else "yes_win",
            cashflow=0.25 if is_win else -0.75,
            dec_ts=1798200000.0 + i,
        )
    out_inc = build_read(s_inc, j_inc, now=D1 + 5 * 86400.0)
    assert out_inc["verdicts"]["clv_check"] == "inconclusive"
    assert out_inc["verdicts"]["settlement_check"] == "inconclusive"
    s_inc.close()
    j_inc.close()


def test_r3_f9_cr1_coverage_simulation():
    for g in (10, 15, 23):
        rng = random.Random(20261226 + g)
        covered = 0
        reps = 200
        for _ in range(reps):
            clusters = {}
            for c in range(g):
                n_c = 2 + (c % 5)  # unequal cluster sizes: 2..6
                u_c = rng.gauss(0.0, 0.02)
                clusters[f"d-{c}"] = [u_c + rng.gauss(0.0, 0.03) for _ in range(n_c)]
            res = _compute_cr1_clusters(clusters)
            lo, hi = res["ci_95_cr1"]
            if lo <= 0.0 <= hi:
                covered += 1
        cov = covered / reps
        assert 0.85 <= cov <= 1.0, f"G={g} coverage {cov} outside [0.85, 1.0]"


def test_r4_l1_clv_precision_rule_verdicts(tmp_path):
    from s1_read import build_read

    # 1. Counterexample: 1 observed leg / 1 slate / favorable point estimate -> inconclusive
    s1 = ClvStore(str(tmp_path / "clv_1leg.sqlite3"))
    j1 = Journal(str(tmp_path / "j_1leg.sqlite3"))
    _seed_settled_fill(
        s1, j1, "one-leg", games=("g1", "g2"), start_ts=D1, minutes_out=200.0,
        fair_no=0.70, price=0.69, leg_clvs=[0.05], outcome="no_win", cashflow=0.30,
    )
    out1 = build_read(s1, j1, now=D1 + 100.0)
    assert out1["missingness_bounds"]["lower"] >= -0.005
    assert out1["clustered_uncertainty"]["ci_95_cr1"] is None
    assert out1["verdicts"]["clv_check"] == "inconclusive"
    s1.close()
    j1.close()

    # 2. Disagreement: G >= 5, missingness lower >= -0.005, but CR1 CI crosses -0.005 -> inconclusive
    s2 = ClvStore(str(tmp_path / "clv_dis.sqlite3"))
    j2 = Journal(str(tmp_path / "j_dis.sqlite3"))
    clvs = [0.08, -0.04, 0.08, -0.04, 0.02]  # mean +0.02, wide CI crossing -0.005
    for i, cval in enumerate(clvs):
        _seed_settled_fill(
            s2, j2, f"dis-{i}", games=(f"ga{i}", f"gb{i}"), start_ts=D1 + i * 86400.0,
            minutes_out=200.0, fair_no=0.70, price=0.69, leg_clvs=[cval],
            outcome="no_win", cashflow=0.30, dec_ts=1798200000.0 + i,
        )
    out2 = build_read(s2, j2, now=D1 + 5 * 86400.0)
    assert out2["missingness_bounds"]["lower"] >= -0.005
    assert out2["clustered_uncertainty"]["ci_95_cr1"][0] < -0.005
    assert out2["verdicts"]["clv_check"] == "inconclusive"
    s2.close()
    j2.close()


def test_r4_l1_clv_precision_rule_simulation(tmp_path):
    from s1_read import CLV_READ_THRESHOLD, MISSING_Z_HIGH, MISSING_Z_LOW, compute_verdicts

    j_dummy = Journal(str(tmp_path / "sim_j.sqlite3"))
    settlement_ok = {
        "n_settled": 120,
        "distinct_slate_dates": 15,
        "mean_settle_minus_fair": 0.02,
        "n_positions_total": 120,
        "completeness_ratio": 1.0,
    }
    su_ok = {"ci_95_cr1": [0.001, 0.039], "low_cluster_count": False}
    lg_ok = {"ratio": 0.20, "criterion_status": "defined", "missing_cashflow_positions": 0}

    # Verify false-met rate <= nominal 0.05 at boundary/adverse effects across G, unequal sizes, missingness
    for g in (10, 15, 20):
        for miss_frac in (0.0, 0.15):
            rng = random.Random(20270120 + g * 100 + int(miss_frac * 100))
            false_mets = 0
            covered = 0
            reps = 200
            mu_true = -0.005
            for _ in range(reps):
                clusters = {}
                obs_vals = []
                n_total_legs = 0
                for c in range(g):
                    n_c = 2 + (c % 5)  # unequal slate sizes 2..6
                    u_c = rng.gauss(0.0, 0.015)
                    c_obs = []
                    for _k in range(n_c):
                        n_total_legs += 1
                        val = mu_true + u_c + rng.gauss(0.0, 0.025)
                        if rng.random() >= miss_frac:
                            c_obs.append(val)
                            obs_vals.append(val)
                    if c_obs:
                        clusters[f"d-{c}"] = c_obs
                cu = _compute_cr1_clusters(clusters)
                if cu["ci_95_cr1"] is not None:
                    lo_ci, hi_ci = cu["ci_95_cr1"]
                    if lo_ci <= mu_true <= hi_ci:
                        covered += 1
                n_obs = len(obs_vals)
                m = (n_total_legs - n_obs) / n_total_legs if n_total_legs else 1.0
                obs_w = 1.0 - m
                x = sum(obs_vals) / n_obs if n_obs else 0.0
                mb = {
                    "no_data": n_obs == 0,
                    "lower": obs_w * x + MISSING_Z_LOW * m,
                    "upper": obs_w * x + MISSING_Z_HIGH * m,
                }
                v = compute_verdicts(
                    settlement=settlement_ok,
                    settlement_uncertainty=su_ok,
                    largest_game_pnl=lg_ok,
                    missingness_bounds=mb,
                    journal=j_dummy,
                    clustered_uncertainty=cu,
                )
                if v["clv_check"] == "met":
                    false_mets += 1
            false_met_rate = false_mets / reps
            cov = covered / reps
            assert false_met_rate <= 0.05, f"G={g}, miss={miss_frac} false_met_rate={false_met_rate}"
            assert 0.85 <= cov <= 1.0, f"G={g}, miss={miss_frac} cov={cov}"
    j_dummy.close()


def test_r4_l2_all_read_bars_and_safety_integrity_gates(tmp_path):
    from funnel import FunnelWriter
    from journal import Q_SEND_UNCERTAIN
    from s1_read import build_read

    # 1. Fill rate < 5% with >= 50 settled fills -> volume_fillability not_met + operationally_dead
    s1 = ClvStore(str(tmp_path / "clv_fr.sqlite3"))
    j1 = Journal(str(tmp_path / "j_fr.sqlite3"))
    for i in range(50):
        _seed_settled_fill(
            s1, j1, f"fr-fill-{i}", games=(f"ga{i}", f"gb{i}"),
            start_ts=D1 + (i % 10) * 86400.0, minutes_out=200.0,
            fair_no=0.70, price=0.69, leg_clvs=[0.01], outcome="no_win", cashflow=0.30,
            dec_ts=1798200000.0 + i,
        )
    # Add 1000 unfilled sent quotes -> 50 / 1050 = 4.76% < 5%
    for k in range(1000):
        rid = f"fr-unfill-{k}"
        d = cand.Decision(
            cand.QUOTE, cand.QUOTE, rid, band="primary", arm="live",
            fair_no=0.70, quote_price=0.69, tick_delta=-0.01,
            component_games=("gx", "gy"), component_id="cx", event_date="2026-12-26", resolved_quantity=1.0,
        )
        j1.record_decision(d, [], 1798200000.0)
        j1.persist_intent(
            quote_id=f"q:{rid}", decision_id=f"dec:{rid}", rfq_id=rid,
            price=0.69, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.70,
            band="primary", component_id="cx", event_date="2026-12-26",
            fair_at_submission=0.70, ts=1798200000.0,
        )
        j1.set_quote_state(f"q:{rid}", Q_SENT, 1798200000.0, venue_quote_id=f"vq-{rid}")
    out_fr = build_read(s1, j1, now=D1 + 10 * 86400.0)
    assert out_fr["verdicts"]["volume_fillability"] == "not_met"
    assert out_fr["verdicts"]["operationally_dead"] is True
    assert out_fr["verdicts"]["fill_rate"] < 0.05
    s1.close()
    j1.close()

    # 2. confirm_deadline_exceeded decline -> missed_confirm_penalties=1 -> safety not_met
    #    AND missing cashflow -> safety inconclusive when no penalty
    s2 = ClvStore(str(tmp_path / "clv_saf.sqlite3"))
    j2 = Journal(str(tmp_path / "j_saf.sqlite3"))
    for i in range(4):
        _seed_settled_fill(
            s2, j2, f"saf-{i}", games=(f"ga{i}", f"gb{i}"), start_ts=D1 + i * 86400.0,
            minutes_out=200.0, fair_no=0.70, price=0.69, leg_clvs=[0.01],
            outcome="no_win", cashflow=0.25, dec_ts=1798200000.0 + i,
        )
    # 5th position has missing cashflow (None) -> total_pnl > 0, ratio <= 0.35, but missing_cashflow=1 -> inconclusive
    _seed_settled_fill(
        s2, j2, "saf-mcf", games=("ga4", "gb4"), start_ts=D1 + 4 * 86400.0,
        minutes_out=200.0, fair_no=0.70, price=0.69, leg_clvs=[0.01],
        outcome="no_win", cashflow=0.25, dec_ts=1798200010.0,
    )
    j2._c.execute("UPDATE positions SET cashflow = NULL WHERE position_id = 'pos:ex:saf-mcf'")
    j2._c.commit()
    out_mcf = build_read(s2, j2, now=D1 + 5 * 86400.0)
    assert out_mcf["largest_game_pnl"]["passes_35pct"] is True
    assert out_mcf["largest_game_pnl"]["missing_cashflow_positions"] == 1
    assert out_mcf["verdicts"]["safety"] == "inconclusive"

    # Now fix cashflow and add confirm_deadline_exceeded -> proxy count=1, criterion inconclusive,
    # safety stays met (missed-confirm proxy never contributes met/not_met venue-penalty verdict)
    j2._c.execute("UPDATE positions SET cashflow = 0.25 WHERE position_id = 'pos:ex:saf-mcf'")
    j2._c.commit()
    j2.event("s1_last_look", "saf-0", {"outcome": "decline", "reason": "confirm_deadline_exceeded"}, D1)
    out_pen = build_read(s2, j2, now=D1 + 5 * 86400.0)
    assert out_pen["verdicts"]["missed_confirm_penalties"] == 1
    assert out_pen["verdicts"]["missed_confirm_penalties_is_proxy"] is True
    assert out_pen["verdicts"]["missed_confirm_venue_penalty_criterion"] == "inconclusive"
    assert out_pen["verdicts"]["safety"] == "met"
    s2.close()
    j2.close()

    # 3. Clean complete fixture -> safety met; integrity inconclusive without venue_reconciliation,
    #    met with matching venue_reconciliation; quarantined or SEND_UNCERTAIN -> integrity not_met
    s3 = ClvStore(str(tmp_path / "clv_clean.sqlite3"))
    j3 = Journal(str(tmp_path / "j_clean.sqlite3"))
    f_store = FunnelStore(str(tmp_path / "f_clean.sqlite3"), defer_commits=True)
    f_writer = FunnelWriter(f_store)
    for i in range(4):
        _seed_settled_fill(
            s3, j3, f"cln-{i}", games=(f"ga{i}", f"gb{i}"), start_ts=D1 + i * 86400.0,
            minutes_out=200.0, fair_no=0.70, price=0.69, leg_clvs=[0.01],
            outcome="no_win", cashflow=0.25, dec_ts=1798200000.0 + i,
        )
    f_store.record_metrics(1798200000, {"expired_shed": 0, "ws_dropped": 0})
    f_store.flush()
    out_no_vr = build_read(s3, j3, now=D1 + 5 * 86400.0, funnel_store=f_writer)
    assert out_no_vr["verdicts"]["safety"] == "met"
    assert out_no_vr["verdicts"]["integrity"] == "inconclusive"
    assert out_no_vr["verdicts"]["integrity_reason"] == "venue_reconciliation_unavailable"

    out_clean = build_read(
        s3, j3, now=D1 + 5 * 86400.0, funnel_store=f_writer,
        venue_reconciliation={"execution_count": 4, "cash_net": 1.0},
    )
    assert out_clean["verdicts"]["safety"] == "met"
    assert out_clean["verdicts"]["integrity"] == "met"
    assert out_clean["verdicts"]["overall"]["integrity"] == "met"
    assert out_clean["verdicts"]["fill_rate"] == pytest.approx(1.0)

    # Without funnel -> integrity inconclusive
    out_nof = build_read(s3, j3, now=D1 + 5 * 86400.0, funnel_store=None)
    assert out_nof["verdicts"]["integrity"] == "inconclusive"

    # Quarantine a print -> integrity not_met
    s3.quarantine_print("cln-0", "payload_mismatch")
    out_q = build_read(s3, j3, now=D1 + 5 * 86400.0, funnel_store=f_writer)
    assert out_q["verdicts"]["integrity"] == "not_met"

    # Unresolved SEND_UNCERTAIN -> integrity not_met
    s3._conn.execute("UPDATE clv_prints SET state='recorded' WHERE rfq_id='cln-0'")
    s3._conn.commit()
    d_su = cand.Decision(
        cand.QUOTE, cand.QUOTE, "cln-su", band="primary", arm="live",
        fair_no=0.70, quote_price=0.69, tick_delta=-0.01,
        component_games=("gx", "gy"), component_id="cx", event_date="2026-12-26", resolved_quantity=1.0,
    )
    j3.record_decision(d_su, [], D1)
    j3.persist_intent(
        quote_id="q:cln-su", decision_id="dec:cln-su", rfq_id="cln-su",
        price=0.69, quantity=1.0, reserved_fee=0.01, reserved_exposure=0.70,
        band="primary", component_id="cx", event_date="2026-12-26",
        fair_at_submission=0.70, ts=D1,
    )
    j3.set_quote_state("q:cln-su", Q_SEND_UNCERTAIN, D1)
    out_su = build_read(s3, j3, now=D1 + 5 * 86400.0, funnel_store=f_writer)
    assert out_su["verdicts"]["integrity"] == "not_met"
    f_writer.close()
    s3.close()
    j3.close()


def test_r4_l3_candidate_selected_vs_gate_passed_and_funnel_health(tmp_path):
    from funnel import FunnelWriter
    from s1_read import build_read

    store = ClvStore(str(tmp_path / "clv_l3.sqlite3"))
    j = Journal(str(tmp_path / "j_l3.sqlite3"))
    s1_rid = _rfq_id_for_split("l3-rej", "control")
    d_rej = cand.Decision(
        cand.QUOTE, cand.QUOTE, s1_rid, band="primary", arm="live",
        fair_no=0.75, quote_price=0.74, tick_delta=-0.01,
        component_games=("g1", "g2"), component_id="c:rej",
        event_date="2026-12-26", resolved_quantity=1.0,
    )
    j.record_decision(
        d_rej,
        [{"ticker": "A", "side": "yes", "game_key": "g1", "p_cons_yes": 0.50, "game_start_ts": D1}],
        D1 - 30 * 60,
    )
    j.event("quote_gate_rejected", s1_rid, {"reason": "REJ_CONCURRENT_CAP"}, D1 - 30 * 60)

    # 1. Payloads without loss counters -> "unknown", not 0, complete=False
    f1 = FunnelStore(str(tmp_path / "f1.sqlite3"))
    f1.record_rfq({"rfq_id": s1_rid, "first_seen_ts": D1 - 30 * 60, "received_ts": D1 - 30 * 60, "leg_count": 2})
    f1.record_metrics(1798200000, {"decisions": 1})
    out1 = build_read(store, j, now=D1, funnel_store=f1)
    s1_m = out1["strata"]["overlap_split_balance"]["total"]["s1_stratum"]
    assert s1_m["candidate_selected"] == 1
    assert s1_m["gate_passed"] == 0
    den1 = out1["denominators"]
    assert den1["funnel_health"] == {
        "expired_shed": "unknown",
        "queue_overflow_dropped": "unknown",
        "writer_dropped_ops": "unknown",
    }
    assert den1["stages"]["received"]["complete"] is False
    f1.close()

    # 2. Payloads carrying expired_shed > 0 -> loss counter reported and complete=False
    f2 = FunnelStore(str(tmp_path / "f2.sqlite3"), defer_commits=True)
    fw2 = FunnelWriter(f2)
    f2.record_metrics(1798200000, {"expired_shed": 3, "ws_dropped": 0})
    f2.flush()
    out2 = build_read(store, j, now=D1, funnel_store=fw2)
    den2 = out2["denominators"]
    assert den2["funnel_health"] == {
        "expired_shed": 3,
        "queue_overflow_dropped": 0,
        "writer_dropped_ops": 0,
    }
    assert den2["stages"]["received"]["loss_counters"]["expired_shed"] == 3
    assert den2["stages"]["received"]["complete"] is False
    fw2.close()

    # 3. All counters 0 with healthy FunnelWriter -> complete=True
    f3 = FunnelStore(str(tmp_path / "f3.sqlite3"), defer_commits=True)
    fw3 = FunnelWriter(f3)
    f3.record_metrics(1798200000, {"expired_shed": 0, "ws_dropped": 0})
    f3.flush()
    out3 = build_read(store, j, now=D1, funnel_store=fw3)
    assert out3["denominators"]["stages"]["received"]["complete"] is True
    assert out3["denominators"]["stages"]["admission"]["complete"] is True
    fw3.close()

    store.close()
    j.close()


def test_r4_l4_settlement_completeness_and_multi_position_quote(tmp_path):
    from s1_read import build_read

    # 1. One quote with TWO settled+reconciled positions -> BOTH counted
    s1 = ClvStore(str(tmp_path / "clv_2pos.sqlite3"))
    j1 = Journal(str(tmp_path / "j_2pos.sqlite3"))
    for i in range(5):
        _seed_settled_fill(
            s1, j1, f"mp-{i}", games=(f"ga{i}", f"gb{i}"), start_ts=D1 + i * 86400.0,
            minutes_out=200.0, fair_no=0.65, price=0.64, leg_clvs=[0.01],
            outcome="no_win", cashflow=0.35, dec_ts=1798200000.0 + i,
        )
    # Add a second partial fill (second position) on quote q:mp-0
    pos2 = j1.record_execution(
        execution_id="ex:mp-0-b", quote_id="q:mp-0", venue_execution_id="vex:mp-0-b",
        side="no", price=0.64, quantity=1.0, fee_actual=0.01, ts=1798200002.0,
    )
    j1.settle_position(pos2, "no_win", 0.35, 1798200010.0)
    j1.mark_reconciled(pos2, 1798200011.0)

    out_2pos = build_read(s1, j1, now=D1 + 5 * 86400.0)
    st = out_2pos["settlement"]
    assert st["n_positions_total"] == 6
    assert st["n_matched_settled"] == 6
    assert st["n_settled"] == 6
    assert st["completeness_ratio"] == pytest.approx(1.0)
    assert out_2pos["verdicts"]["settlement_check"] == "met"

    # 2. Quarantining one print -> unmatched_print=1 -> settlement_check & safety inconclusive
    s1.quarantine_print("mp-1", "payload_mismatch")
    out_q = build_read(s1, j1, now=D1 + 5 * 86400.0)
    assert out_q["settlement"]["n_unmatched_print"] == 1
    assert out_q["settlement"]["completeness_ratio"] < 1.0
    assert out_q["verdicts"]["settlement_check"] == "inconclusive"
    assert out_q["verdicts"]["safety"] == "inconclusive"
    s1.close()
    j1.close()

    # 3. Settled position without position_reconciled event -> unreconciled=1 -> inconclusive
    s2 = ClvStore(str(tmp_path / "clv_unrec.sqlite3"))
    j2 = Journal(str(tmp_path / "j_unrec.sqlite3"))
    for i in range(5):
        _seed_settled_fill(
            s2, j2, f"ur-{i}", games=(f"ga{i}", f"gb{i}"), start_ts=D1 + i * 86400.0,
            minutes_out=200.0, fair_no=0.65, price=0.64, leg_clvs=[0.01],
            outcome="no_win", cashflow=0.35, dec_ts=1798200000.0 + i,
            reconciled=(i != 4),
        )
    out_ur = build_read(s2, j2, now=D1 + 5 * 86400.0)
    assert out_ur["settlement"]["n_unreconciled"] == 1
    assert out_ur["settlement"]["completeness_ratio"] == pytest.approx(0.8)
    assert out_ur["verdicts"]["settlement_check"] == "inconclusive"
    assert out_ur["verdicts"]["safety"] == "inconclusive"
    s2.close()
    j2.close()
