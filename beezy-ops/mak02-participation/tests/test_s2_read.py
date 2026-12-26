"""Tests for S2 January 20 read verdicts, completeness, precision, and edge cases."""

from __future__ import annotations

from datetime import datetime, timedelta
import pytest

import candidate as cand
from journal import Journal
from s2_clv import PRINT_QUARANTINED, PRINT_VALID, S2ClvStore
from s2_read import (
    VERDICT_INCONCLUSIVE,
    VERDICT_MET,
    VERDICT_NOT_MET,
    VERDICT_NOT_YET_EVALUABLE,
    build_read,
)

BASE_DAY = datetime(2027, 1, 1, 18, 0, tzinfo=cand.ET)


def _seed_clean_fills(
    j: Journal,
    clv: S2ClvStore,
    *,
    n_days: int,
    fills_per_day: int,
    cashflow_fn,
    p_quote: float = 0.50,
    p_close: float = 0.48,  # +2.0c CLV (favorable NO)
    with_clv_prints: bool = True,
    n_games: int = 10,
):
    idx = 0
    for d_idx in range(n_days):
        day_dt = BASE_DAY + timedelta(days=d_idx)
        day_str = day_dt.date().isoformat()
        now_ts = day_dt.timestamp()
        tip_ts = now_ts + 3600.0
        for f_idx in range(fills_per_day):
            idx += 1
            rid = f"rfq-{idx}"
            g1 = f"nba:{day_str}:G{idx % n_games}A@G{idx % n_games}B"
            g2 = f"nba:{day_str}:H{(idx + 1) % n_games}A@H{(idx + 1) % n_games}B"
            dec = cand.Decision(
                cand.QUOTE, cand.QUOTE, rid,
                band="primary", arm="live", fair_no=0.75, quote_price=0.75,
                tick_delta=0.0, component_games=(g1, g2), component_id="c1",
                event_date=day_str, resolved_quantity=10.0,
            )
            legs = [
                {"ticker": f"TK1-{idx}", "side": "yes", "game_key": g1, "p_cons_yes": p_quote, "source_ts": now_ts, "game_start_ts": tip_ts},
                {"ticker": f"TK2-{idx}", "side": "no", "game_key": g2, "p_cons_yes": 1.0 - p_quote, "source_ts": now_ts, "game_start_ts": tip_ts},
            ]
            j.record_decision(dec, legs, now_ts)
            qid = f"q:{rid}"
            j.persist_intent(
                quote_id=qid, decision_id=f"dec:{rid}", rfq_id=rid,
                price=0.75, quantity=10.0, reserved_fee=0.14, reserved_exposure=7.64,
                band="primary", component_id="c1", event_date=day_str,
                fair_at_submission=0.75, ts=now_ts,
            )
            j.mark_sent(qid, f"vq-{rid}", now_ts)
            pos_id = j.record_execution(
                execution_id=f"ex-{rid}", quote_id=qid, venue_execution_id=f"vx-{rid}",
                side="no", price=0.75, quantity=10.0, fee_actual=0.14, ts=now_ts + 1.0,
            )
            j.set_quote_state(qid, "executed", now_ts + 1.0)
            cf = cashflow_fn(idx, d_idx)
            outcome = "no_win" if cf >= 0 else "yes_win"
            j.settle_position(pos_id, outcome, cf, tip_ts + 7200.0)
            j.mark_reconciled(pos_id, tip_ts + 7201.0)

            if with_clv_prints:
                clv.record_print(
                    rfq_id=rid, quote_id=qid, band="primary", quote_price=0.75,
                    fair_no=0.75, reserve=0.0, ts=now_ts,
                    legs=[
                        {"ticker": f"TK1-{idx}", "side": "yes", "game_key": g1, "start_ts": tip_ts, "p_quote": p_quote},
                        {"ticker": f"TK2-{idx}", "side": "no", "game_key": g2, "start_ts": tip_ts, "p_quote": p_quote},
                    ],
                    state=PRINT_VALID,
                )
                clv.mark_filled(rid)
                clv.record_leg_close(rid, 0, p_close, closed_ts=tip_ts - 60.0)
                clv.record_leg_close(rid, 1, p_close, closed_ts=tip_ts - 60.0)


def test_clean_synthetic_journal_100_fills_passes_all_verdicts(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    # 10 days x 10 fills = 100 fills, daily PnL ~$12-$16/day (> $360/mo, LB95 > 0), +2c CLV
    _seed_clean_fills(
        j, clv, n_days=10, fills_per_day=10,
        cashflow_fn=lambda idx, d: 1.50 + (d % 3) * 0.25,
        n_games=10,
    )

    op_days = [(BASE_DAY + timedelta(days=d)).date().isoformat() for d in range(10)]
    # Venue-truth gate (evidence build): a complete, clean identifier-level
    # reconciliation is now required for MET verdicts.
    clean_vr = {
        "complete": True,
        "executions_total": 100,
        "executions_matched": 100,
        "unreconciled_execution_ids": [],
        "discrepancies": [],
        "venue_only_fills": [],
    }
    rep = build_read(
        clv, j, now=BASE_DAY.timestamp() + 15 * 86400,
        operating_days=op_days, venue_reconciliation=clean_vr,
    )
    assert rep["completeness"]["completeness_ratio"] == pytest.approx(1.0)
    assert rep["projection_bar"]["verdict"] == VERDICT_MET
    assert rep["projection_bar"]["projected_monthly_net"] >= 250.0
    assert rep["projection_bar"]["ci_95_monthly"][0] > 0.0
    assert rep["adverse_selection"]["verdict"] == VERDICT_MET
    assert rep["safety"]["verdict"] == VERDICT_MET
    assert rep["safety"]["largest_game_pnl"]["passes_35pct"] is True
    assert rep["integrity"]["verdict"] == VERDICT_MET
    assert rep["pacing_selectivity"]["fills_per_day"] == pytest.approx(10.0)
    assert rep["pacing_selectivity"]["fill_rate_on_quotes_sent"] == pytest.approx(1.0)

    clv.close()
    j.close()


def test_missing_print_or_quarantined_print_never_passes_returns_inconclusive(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    _seed_clean_fills(
        j, clv, n_days=10, fills_per_day=10,
        cashflow_fn=lambda idx, d: 1.50,
        with_clv_prints=True,
    )
    # Delete 1 CLV print to create an incomplete-subset missing-print journal
    with clv._lock:
        clv._conn.execute("DELETE FROM clv_prints WHERE rfq_id = 'rfq-1'")
        clv._conn.commit()

    op_days = [(BASE_DAY + timedelta(days=d)).date().isoformat() for d in range(10)]
    rep = build_read(clv, j, now=BASE_DAY.timestamp() + 15 * 86400, operating_days=op_days)
    assert rep["completeness"]["completeness_ratio"] == pytest.approx(0.99)
    assert rep["completeness"]["unreconciled"] == 1
    assert rep["verdicts"]["projection_bar"] == VERDICT_INCONCLUSIVE
    assert rep["verdicts"]["adverse_selection"] == VERDICT_INCONCLUSIVE
    assert rep["verdicts"]["safety"] == VERDICT_INCONCLUSIVE
    assert rep["verdicts"]["integrity"] == VERDICT_INCONCLUSIVE

    clv.close()
    j.close()


def test_under_100_fills_projection_bar_not_yet_evaluable_and_negative_pnl_undefined(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    # 6 days x 5 fills = 30 fills (< 100), non-positive total PnL
    _seed_clean_fills(
        j, clv, n_days=6, fills_per_day=5,
        cashflow_fn=lambda idx, d: -1.00,
    )

    op_days = [(BASE_DAY + timedelta(days=d)).date().isoformat() for d in range(6)]
    rep = build_read(clv, j, now=BASE_DAY.timestamp() + 10 * 86400, operating_days=op_days)
    assert rep["projection_bar"]["verdict"] == VERDICT_NOT_YET_EVALUABLE
    assert rep["projection_bar"]["projected_monthly_net"] is not None
    assert rep["safety"]["largest_game_pnl"]["status"] == "UNDEFINED"
    assert rep["safety"]["largest_game_pnl"]["ratio"] is None
    assert rep["safety"]["verdict"] == VERDICT_INCONCLUSIVE
    assert rep["adverse_selection"]["verdict"] == VERDICT_MET  # 6 clusters, +2c CLV, 100% complete

    clv.close()
    j.close()


def test_low_cluster_count_returns_inconclusive_on_clv_and_projection(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    # 100 fills across only 2 slate dates (< 5 clusters -> precision rule INCONCLUSIVE)
    _seed_clean_fills(
        j, clv, n_days=2, fills_per_day=50,
        cashflow_fn=lambda idx, d: 2.00,
    )

    rep = build_read(clv, j, now=BASE_DAY.timestamp() + 5 * 86400)
    assert rep["projection_bar"]["low_cluster_count"] is True
    assert rep["projection_bar"]["verdict"] == VERDICT_INCONCLUSIVE
    assert rep["adverse_selection"]["clustered_uncertainty"]["low_cluster_count"] is True
    assert rep["adverse_selection"]["verdict"] == VERDICT_INCONCLUSIVE

    clv.close()
    j.close()


def test_readback_breach_fails_integrity_and_confirm_penalty_is_proxy(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    _seed_clean_fills(
        j, clv, n_days=5, fills_per_day=2,
        cashflow_fn=lambda idx, d: 1.00,
    )
    j.event("s2_readback_breach", "rfq-1", {"readback_count": 50}, BASE_DAY.timestamp())
    j.event("s2_confirm_failed", "rfq-1", {"error": "timeout"}, BASE_DAY.timestamp())

    rep = build_read(clv, j, now=BASE_DAY.timestamp() + 6 * 86400)
    assert rep["integrity"]["readback_breaches"] == 1
    assert rep["integrity"]["verdict"] == VERDICT_NOT_MET
    # R3 labeling: the confirm-failure count is a proxy; the venue-penalty
    # criterion is inconclusive and the proxy alone no longer fails safety.
    assert rep["safety"]["missed_last_look_confirm_penalties"] == 1
    assert rep["safety"]["missed_confirm_penalties_is_proxy"] is True
    assert rep["safety"]["missed_confirm_venue_penalty_criterion"] == "inconclusive"
    assert rep["safety"]["verdict"] != VERDICT_NOT_MET

    clv.close()
    j.close()
