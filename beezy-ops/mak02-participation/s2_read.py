"""
OPS-226 S2 January 20, 2027 read module (`s2_read.py`).

PRESPECIFICATION OF STATISTICS (read-only over `S2ClvStore`, `Journal`, optional
`S2RiskLedger` and `FunnelStore`):

1. Settlement & execution completeness:
   Joins from ALL `executions` and `positions` in `Journal` to validated (`VALID`)
   prints in `S2ClvStore`. Unmatched, unsettled, quarantined, and unreconciled
   records are counted explicitly in every denominator. No verdict may return `MET`
   on an incomplete subset (`completeness_ratio < 1.0` or missing denominator ->
   `INCONCLUSIVE`).

2. Projection bar:
   Projected monthly net run-rate over settled valid fills (`30.0 * mean_daily_pnl`),
   with a slate-date-clustered 95% Student's t interval (`t_{0.975, G-1}`).
   Verdicts:
     * `INCONCLUSIVE` if completeness < 1.0 or `executions_total == 0`
     * `NOT YET EVALUABLE` if `n_settled < 100`
     * `INCONCLUSIVE` if `ci_95_monthly is None` or `G < 5`
     * `MET` if `projected_monthly_net >= 250.0` and `ci_95_monthly[0] > 0.0`
     * `NOT MET` otherwise.

3. Adverse-selection check (`mean leg CLV >= -0.5c`):
   Computed over `VALID` non-quarantined filled prints only; quarantined and
   unreconciled prints are excluded from observed CLV and counted in unobserved
   missingness denominators. Prespecified precision rule combines CR1 clustered
   interval (`t_{0.975, G-1}`, requiring `G >= 5`) with missingness sensitivity bounds
   (`z in [-0.05, +0.01]`, plus wider sensitivity `[-0.10, +0.02]`).

4. Safety:
   Reports `cap_breaches` (count), `missed_last_look_confirm_penalties` (count of
   internal confirm-failure/deadline events, labeled a proxy via
   `missed_confirm_penalties_is_proxy: True`; the missed-confirm venue-penalty
   criterion `missed_confirm_venue_penalty_criterion` is always `"inconclusive"`
   because the venue penalty schedule is unmeasured, and the proxy count does
   not by itself produce a MET / NOT MET safety verdict), and `largest_game_pnl`
   share (`<= 35%`, defined ONLY when `total_pnl > 0`, else `UNDEFINED`).

5. Integrity:
   Reports `unexplained_sends`, `readback_breaches`, `executed_over_readback`,
   `readback_unavailable`, and `completeness_ratio`.

6. Pacing / Selectivity:
   Reports `fills_per_day`, `fill_rate_on_quotes_sent` (the quoted slice, not global
   acceptance), and `fill_budget_stop_days`.
"""

from __future__ import annotations

import json
import math
import time
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Iterable

import candidate as cand
from journal import (
    QUOTE_RESERVED_STATES,
    Journal,
    Q_CANCELLED,
    Q_DECLINED,
    Q_EXECUTED,
    Q_EXPIRED,
    Q_INTENT,
)
from s1_read import _compute_cr1_clusters, t_crit_975_two_sided
from s2_clv import (
    PRINT_QUARANTINED,
    PRINT_VALID,
    S2ClvStore,
)
from s2_config import (
    BAND,
    QUOTES_STOP_TS,
)
from s2_risk import S2RiskLedger

CLV_READ_THRESHOLD = -0.005
PROJECTION_MONTHLY_BAR = 250.0
PROJECTION_MIN_FILLS = 100
LARGEST_GAME_CEILING = 0.35
LOW_CLUSTER_THRESHOLD = 5
MISSING_Z_LOW = -0.05
MISSING_Z_HIGH = 0.01
SENSITIVITY_Z_LOW = -0.10
SENSITIVITY_Z_HIGH = 0.02

VERDICT_MET = "MET"
VERDICT_NOT_MET = "NOT MET"
VERDICT_NOT_YET_EVALUABLE = "NOT YET EVALUABLE"
VERDICT_INCONCLUSIVE = "INCONCLUSIVE"

_SENT_QUOTE_STATES = (
    (set(QUOTE_RESERVED_STATES) - {Q_INTENT})
    | {Q_EXECUTED, Q_CANCELLED, Q_EXPIRED, Q_DECLINED}
)


def _join_execution_records(clv_store: S2ClvStore, journal: Journal) -> dict:
    """Join from ALL journal executions and positions to validated S2 CLV prints."""
    with journal._lock:
        executions = [dict(r) for r in journal._c.execute("SELECT * FROM executions ORDER BY ts ASC").fetchall()]
        positions = [dict(r) for r in journal._c.execute("SELECT * FROM positions").fetchall()]
        quotes = [dict(r) for r in journal._c.execute("SELECT * FROM quotes").fetchall()]
        decisions = [Journal._decision_row(r) for r in journal._c.execute("SELECT * FROM decisions").fetchall()]

    pos_by_exec: dict[str, dict] = {str(p["execution_id"]): p for p in positions}
    quotes_by_id: dict[str, dict] = {str(q["quote_id"]): q for q in quotes}
    decs_by_id: dict[str, dict] = {str(d["decision_id"]): d for d in decisions if d is not None}
    decs_by_rfq: dict[str, dict] = {str(d["rfq_id"]): d for d in decisions if d is not None}

    with clv_store._lock:
        prints_by_rfq: dict[str, dict] = {
            str(r["rfq_id"]): dict(r)
            for r in clv_store._conn.execute("SELECT * FROM clv_prints WHERE state != 'void'").fetchall()
        }
        legs_by_rfq: dict[str, list[dict]] = defaultdict(list)
        for r in clv_store._conn.execute("SELECT * FROM clv_legs ORDER BY rfq_id ASC, leg_seq ASC").fetchall():
            legs_by_rfq[str(r["rfq_id"])].append(dict(r))

    joined: list[dict] = []
    matched_valid = 0
    quarantined = 0
    unreconciled = 0
    unmatched_exec = 0
    unsettled = 0
    unreconciled_cash = 0
    settled_reconciled_valid = 0

    for ex in executions:
        exec_id = str(ex["execution_id"])
        quote_id = str(ex["quote_id"])
        pos = pos_by_exec.get(exec_id)
        q = quotes_by_id.get(quote_id)
        rfq_id = str(q["rfq_id"]) if q is not None else None
        dec = (
            decs_by_id.get(str(q["decision_id"]))
            if (q is not None and q.get("decision_id"))
            else (decs_by_rfq.get(rfq_id) if rfq_id else None)
        )
        pr = prints_by_rfq.get(rfq_id) if rfq_id else None
        p_legs = legs_by_rfq.get(rfq_id, []) if rfq_id else []

        if pos is None or q is None or dec is None:
            unmatched_exec += 1
            print_status = "UNRECONCILED"
        elif pr is None:
            unreconciled += 1
            print_status = "MISSING"
        else:
            validated_state, _why = S2ClvStore.validate_print_against_journal(pr, p_legs, dec, q)
            if pr["state"] == PRINT_QUARANTINED or validated_state == PRINT_QUARANTINED:
                quarantined += 1
                print_status = PRINT_QUARANTINED
            elif pr["state"] != PRINT_VALID or validated_state != PRINT_VALID:
                unreconciled += 1
                print_status = "UNRECONCILED"
            else:
                matched_valid += 1
                print_status = PRINT_VALID

        is_settled = (
            pos is not None
            and pos.get("state") == "settled"
            and pos.get("outcome") in ("no_win", "yes_win")
            and pos.get("cashflow") is not None
        )
        if not is_settled:
            unsettled += 1
        is_cash_reconciled = (
            pos is not None
            and int(pos.get("reconciled") or 0) == 1
        )
        if not is_cash_reconciled:
            unreconciled_cash += 1
        if print_status == PRINT_VALID and is_settled and is_cash_reconciled:
            settled_reconciled_valid += 1

        # Determine slate date from legs or quote event_date or execution ts
        slate_date = None
        if p_legs:
            min_start = min(float(l["start_ts"]) for l in p_legs)
            slate_date = datetime.fromtimestamp(min_start, cand.ET).date().isoformat()
        elif dec is not None and dec.get("legs"):
            starts = [float(l["game_start_ts"]) for l in dec["legs"] if l.get("game_start_ts")]
            if starts:
                slate_date = datetime.fromtimestamp(min(starts), cand.ET).date().isoformat()
        if slate_date is None and q is not None and q.get("event_date"):
            slate_date = str(q["event_date"])
        exec_date = datetime.fromtimestamp(float(ex["ts"]), cand.ET).date().isoformat()
        if slate_date is None:
            slate_date = exec_date

        joined.append({
            "execution": ex,
            "position": pos,
            "quote": q,
            "decision": dec,
            "print": pr,
            "print_legs": p_legs,
            "print_status": print_status,
            "is_settled": is_settled,
            "is_cash_reconciled": is_cash_reconciled,
            "slate_date": slate_date,
            "exec_date": exec_date,
            "rfq_id": rfq_id,
        })

    # Detect orphan positions without executions
    exec_ids = {str(ex["execution_id"]) for ex in executions}
    orphan_positions = sum(1 for p in positions if str(p["execution_id"]) not in exec_ids)

    exec_total = len(executions)
    completeness_ratio = (
        round(settled_reconciled_valid / exec_total, 6) if exec_total > 0 else None
    )
    completeness_ok = (
        exec_total > 0
        and matched_valid == exec_total
        and orphan_positions == 0
        and unsettled == 0
        and unreconciled_cash == 0
    )

    return {
        "records": joined,
        "executions_total": exec_total,
        "positions_total": len(positions),
        "orphan_positions": orphan_positions,
        "matched_valid": matched_valid,
        "quarantined": quarantined,
        "unreconciled": unreconciled,
        "unmatched_executions": unmatched_exec,
        "unsettled": unsettled,
        "unreconciled_cash": unreconciled_cash,
        "settled_reconciled_valid": settled_reconciled_valid,
        "completeness_ratio": completeness_ratio,
        "completeness_ok": completeness_ok,
        "quotes": quotes,
        "decisions_by_id": decs_by_id,
        "decisions_by_rfq": decs_by_rfq,
        "positions": positions,
    }


def _resolve_operating_days(
    operating_days: Iterable[str] | None,
    journal: Journal | None,
    *,
    as_of: float | None = None,
) -> dict:
    """Resolve prespecified eligible operating days and coverage completeness.

    When ``operating_days`` is omitted, resolves ``s2_operating_day`` events
    bounded inside the arm's service-active window derived from the runner's
    own ``s2_runner_start`` / ``s2_runner_stop`` journal events.
    """
    if operating_days is not None:
        days = sorted({str(d).strip() for d in operating_days if str(d).strip()})
        return {
            "days": days,
            "source": "param",
            "coverage_complete": len(days) > 0,
            "missing_dates": [],
            "expected_days": len(days),
            "window": None,
        }
    if journal is None:
        return {
            "days": None,
            "source": "unknown",
            "coverage_complete": False,
            "missing_dates": [],
            "expected_days": None,
            "window": None,
        }

    with journal._lock:
        op_rows = journal._c.execute(
            "SELECT DISTINCT ref FROM events WHERE kind = 's2_operating_day' AND ref IS NOT NULL ORDER BY ref ASC"
        ).fetchall()
        win_rows = journal._c.execute(
            "SELECT kind, ts, payload_json FROM events "
            "WHERE kind IN ('s2_runner_start', 's2_runner_stop') ORDER BY ts ASC, id ASC"
        ).fetchall()

    recorded_days = sorted({str(r["ref"]).strip() for r in op_rows if r["ref"] and str(r["ref"]).strip()})
    start_ts_list: list[float] = []
    stop_ts_list: list[float] = []
    for r in win_rows:
        payload = json.loads(r["payload_json"] or "{}")
        if payload.get("armed") is False:
            continue
        if r["kind"] == "s2_runner_start":
            start_ts_list.append(float(r["ts"]))
        elif r["kind"] == "s2_runner_stop":
            stop_ts_list.append(float(r["ts"]))

    if not start_ts_list:
        return {
            "days": None,
            "source": "journal_missing_service_window" if recorded_days else "unknown",
            "coverage_complete": False,
            "missing_dates": [],
            "expected_days": None,
            "window": None,
        }

    win_start_ts = min(start_ts_list)
    max_start_ts = max(start_ts_list)
    max_stop_ts = max(stop_ts_list) if stop_ts_list else None
    if max_stop_ts is not None and max_stop_ts >= max_start_ts:
        win_end_ts = max_stop_ts
        window_closed = True
    else:
        now_ts = time.time() if as_of is None else float(as_of)
        effective_as_of = min(now_ts, QUOTES_STOP_TS) if max_start_ts < QUOTES_STOP_TS else now_ts
        win_end_ts = max(max_start_ts, effective_as_of)
        window_closed = False

    start_date = datetime.fromtimestamp(win_start_ts, cand.ET).date()
    end_date = datetime.fromtimestamp(win_end_ts, cand.ET).date()
    expected_dates: list[str] = []
    cur_d = start_date
    while cur_d <= end_date:
        expected_dates.append(cur_d.isoformat())
        cur_d += timedelta(days=1)

    recorded_set = set(recorded_days)
    days_in_window = [d for d in expected_dates if d in recorded_set]
    missing_dates = [d for d in expected_dates if d not in recorded_set]
    coverage_complete = len(missing_dates) == 0 and len(days_in_window) > 0
    return {
        "days": days_in_window,
        "source": "journal_service_window",
        "coverage_complete": coverage_complete,
        "missing_dates": missing_dates,
        "expected_days": len(expected_dates),
        "window": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "expected_days": len(expected_dates),
            "closed": window_closed,
        },
    }


def compute_projection_bar(
    joined_info: dict,
    *,
    operating_days: Iterable[str] | None = None,
    journal: Journal | None = None,
    as_of: float | None = None,
    venue_reconciliation: dict | None = None,
) -> dict:
    """Projected monthly net run-rate over prespecified operating days with clustered 95% CI."""
    # Venue-truth gate (R2/R3): settled fills the venue reconciliation could
    # not verify are excluded from the projection and counted explicitly;
    # they are never silently dropped and never counted as verified. Without
    # a reconciliation input the projection cannot be MET or NOT MET.
    vr = _venue_reconciliation_block(venue_reconciliation)
    unreconciled_ids = set(vr["unreconciled_execution_ids"])
    settled_valid = []
    venue_unreconciled_settled_excluded = 0
    for r in joined_info["records"]:
        if not (r["is_settled"] and r["print_status"] == PRINT_VALID):
            continue
        if str(r["execution"]["execution_id"]) in unreconciled_ids:
            venue_unreconciled_settled_excluded += 1
            continue
        settled_valid.append(r)
    op_info = _resolve_operating_days(operating_days, journal, as_of=as_of)
    op_days: list[str] | None = op_info["days"]
    op_source: str = op_info["source"]
    coverage_complete: bool = bool(op_info["coverage_complete"])
    missing_dates: list[str] = list(op_info["missing_dates"])

    by_exec_date_fills: dict[str, list[float]] = defaultdict(list)
    by_slate_date_fills: dict[str, list[float]] = defaultdict(list)
    for r in settled_valid:
        cf = float(r["position"]["cashflow"])
        ex_d = r.get("exec_date") or r["slate_date"]
        by_exec_date_fills[ex_d].append(cf)
        by_slate_date_fills[r["slate_date"]].append(cf)

    n_settled = len(settled_valid)
    distinct_slate_dates = len(by_slate_date_fills)
    if op_days is not None:
        op_set = set(op_days)
        unrecorded_exec_days = sorted(d for d in by_exec_date_fills if d not in op_set)
        if unrecorded_exec_days:
            missing_dates = sorted(set(missing_dates) | set(unrecorded_exec_days))
            coverage_complete = False
        # Slate dates are NOT unioned into operating days; zero-fill recorded days still count.
        by_date_totals = {d: sum(by_exec_date_fills.get(d, ())) for d in op_days}
        zero_fill_days = sum(1 for d in op_days if d not in by_exec_date_fills)
    else:
        by_date_totals = {d: sum(cfs) for d, cfs in by_slate_date_fills.items()}
        zero_fill_days = None

    g_count = len(by_date_totals)
    daily_totals = [by_date_totals[d] for d in sorted(by_date_totals.keys())]
    total_pnl = sum(float(r["position"]["cashflow"]) for r in settled_valid)
    window_pnl = sum(daily_totals)

    if g_count >= 1:
        mean_daily = window_pnl / g_count
        projected_monthly = round(mean_daily * 30.0, 4)
    else:
        mean_daily = None
        projected_monthly = None

    if g_count >= 2 and mean_daily is not None:
        ss = sum((y - mean_daily) ** 2 for y in daily_totals)
        se_daily = math.sqrt(max(0.0, ss / (g_count * (g_count - 1))))
        t_crit = t_crit_975_two_sided(g_count - 1)
        ci_95_monthly = [
            round(30.0 * (mean_daily - t_crit * se_daily), 4),
            round(30.0 * (mean_daily + t_crit * se_daily), 4),
        ]
    else:
        se_daily = None
        t_crit = None
        ci_95_monthly = None

    low_cluster_count = g_count < LOW_CLUSTER_THRESHOLD

    reason: str | None = None
    if not coverage_complete or op_days is None:
        verdict = VERDICT_INCONCLUSIVE
        reason = "operating_day_coverage_incomplete"
    elif joined_info["executions_total"] == 0:
        verdict = VERDICT_INCONCLUSIVE
        reason = "no_executions"
    elif not joined_info["completeness_ok"] or joined_info["unsettled"] > 0:
        verdict = VERDICT_INCONCLUSIVE
        reason = "completeness_incomplete"
    elif n_settled < PROJECTION_MIN_FILLS:
        verdict = VERDICT_NOT_YET_EVALUABLE
    elif ci_95_monthly is None or low_cluster_count:
        verdict = VERDICT_INCONCLUSIVE
        reason = "low_cluster_count"
    elif projected_monthly is not None and projected_monthly >= PROJECTION_MONTHLY_BAR - 1e-9 and ci_95_monthly[0] > 0.0:
        verdict = VERDICT_MET
    else:
        verdict = VERDICT_NOT_MET

    if (
        verdict in (VERDICT_MET, VERDICT_NOT_MET)
        and joined_info["executions_total"] > 0
        and (vr["status"] == "unavailable" or not vr["complete"])
    ):
        verdict = VERDICT_INCONCLUSIVE
        reason = "venue_reconciliation_unavailable"

    return {
        "verdict": verdict,
        "reason": reason,
        "venue_reconciliation_status": vr["status"],
        "venue_reconciliation_complete": vr["complete"],
        "venue_unreconciled_settled_excluded": venue_unreconciled_settled_excluded,
        "denominator_settled_valid_fills": n_settled,
        "denominator_total_executions": joined_info["executions_total"],
        "unsettled_count": joined_info["unsettled"],
        "distinct_slate_dates": distinct_slate_dates,
        "operating_days_count": g_count if op_days is not None else None,
        "expected_operating_days_count": op_info["expected_days"],
        "operating_days_source": op_source,
        "operating_days": list(op_days) if op_days is not None else None,
        "missing_operating_days": missing_dates,
        "coverage_complete": coverage_complete,
        "service_active_window": op_info["window"],
        "zero_fill_operating_days": zero_fill_days,
        "low_cluster_count": low_cluster_count,
        "total_settled_pnl": round(total_pnl, 4),
        "mean_daily_pnl": round(mean_daily, 4) if mean_daily is not None else None,
        "projected_monthly_net": projected_monthly,
        "se_daily_cr1": round(se_daily, 4) if se_daily is not None else None,
        "t_crit_95": round(t_crit, 6) if t_crit is not None else None,
        "ci_95_monthly": ci_95_monthly,
        "monthly_bar": PROJECTION_MONTHLY_BAR,
        "min_fills_required": PROJECTION_MIN_FILLS,
    }


def compute_adverse_selection(joined_info: dict) -> dict:
    """Adverse-selection check (`mean leg CLV >= -0.5c`) with clustered CI + missingness bounds."""
    clusters: dict[str, list[float]] = defaultdict(list)
    obs_clvs: list[float] = []
    legs_total = 0
    legs_observed = 0
    legs_missing_explicit = 0
    legs_excluded_quarantine = 0
    legs_excluded_unreconciled = 0

    for r in joined_info["records"]:
        p_status = r["print_status"]
        p_legs = r["print_legs"]
        dec = r["decision"]
        dec_legs = (dec or {}).get("legs") or []
        n_legs = len(p_legs) if p_legs else (len(dec_legs) if dec_legs else 1)
        legs_total += n_legs

        if p_status == PRINT_QUARANTINED:
            legs_excluded_quarantine += n_legs
            continue
        if p_status != PRINT_VALID:
            legs_excluded_unreconciled += n_legs
            continue

        for leg in p_legs:
            if leg.get("close_status") == "observed" and leg.get("leg_clv") is not None:
                val = float(leg["leg_clv"])
                obs_clvs.append(val)
                clusters[r["slate_date"]].append(val)
                legs_observed += 1
            elif leg.get("close_status") == "missing":
                legs_missing_explicit += 1

    legs_unobserved = max(0, legs_total - legs_observed)
    cr1 = _compute_cr1_clusters(clusters)
    x = (sum(obs_clvs) / len(obs_clvs)) if obs_clvs else None

    if legs_total <= 0 or legs_observed == 0 or x is None:
        return {
            "verdict": VERDICT_INCONCLUSIVE,
            "mean_leg_clv": None,
            "threshold": CLV_READ_THRESHOLD,
            "legs_total": legs_total,
            "legs_observed": legs_observed,
            "legs_unobserved": legs_unobserved,
            "legs_missing_explicit": legs_missing_explicit,
            "legs_excluded_quarantine": legs_excluded_quarantine,
            "legs_excluded_unreconciled": legs_excluded_unreconciled,
            "missing_fraction": 1.0 if legs_total > 0 else None,
            "clustered_uncertainty": cr1,
            "missingness_bounds": None,
            "combined_bounds": None,
            "sensitivity_bounds": None,
        }

    m = legs_unobserved / legs_total
    obs_w = legs_observed / legs_total
    miss_lower = round(obs_w * x + MISSING_Z_LOW * m, 6)
    miss_upper = round(obs_w * x + MISSING_Z_HIGH * m, 6)
    sens_lower = round(obs_w * x + SENSITIVITY_Z_LOW * m, 6)
    sens_upper = round(obs_w * x + SENSITIVITY_Z_HIGH * m, 6)

    cr1_ci = cr1.get("ci_95_cr1")
    low_g = bool(cr1.get("low_cluster_count"))
    if cr1_ci is not None:
        comb_lower = round(obs_w * float(cr1_ci[0]) + MISSING_Z_LOW * m, 6)
        comb_upper = round(obs_w * float(cr1_ci[1]) + MISSING_Z_HIGH * m, 6)
    else:
        comb_lower = None
        comb_upper = None

    if not joined_info["completeness_ok"] or cr1_ci is None or low_g or comb_lower is None or comb_upper is None:
        verdict = VERDICT_INCONCLUSIVE
    elif comb_lower >= CLV_READ_THRESHOLD - 1e-12 and miss_lower >= CLV_READ_THRESHOLD - 1e-12:
        verdict = VERDICT_MET
    elif comb_upper < CLV_READ_THRESHOLD - 1e-12 and miss_upper < CLV_READ_THRESHOLD - 1e-12:
        verdict = VERDICT_NOT_MET
    else:
        verdict = VERDICT_INCONCLUSIVE

    return {
        "verdict": verdict,
        "mean_leg_clv": round(x, 6),
        "threshold": CLV_READ_THRESHOLD,
        "legs_total": legs_total,
        "legs_observed": legs_observed,
        "legs_unobserved": legs_unobserved,
        "legs_missing_explicit": legs_missing_explicit,
        "legs_excluded_quarantine": legs_excluded_quarantine,
        "legs_excluded_unreconciled": legs_excluded_unreconciled,
        "missing_fraction": round(m, 6),
        "clustered_uncertainty": {
            "point_estimate": cr1["point_estimate"],
            "n_obs": cr1["n_obs"],
            "n_clusters": cr1["n_clusters"],
            "dof": cr1["dof"],
            "se_cr1": cr1["se_cr1"],
            "t_crit_95": cr1["t_crit_95"],
            "ci_95_cr1": cr1["ci_95_cr1"],
            "low_cluster_count": cr1["low_cluster_count"],
            "cluster_dates": cr1["cluster_dates"],
        },
        "missingness_bounds": {
            "z_range": [MISSING_Z_LOW, MISSING_Z_HIGH],
            "lower": miss_lower,
            "upper": miss_upper,
        },
        "combined_bounds": {
            "lower": comb_lower,
            "upper": comb_upper,
        },
        "sensitivity_bounds": {
            "z_range": [SENSITIVITY_Z_LOW, SENSITIVITY_Z_HIGH],
            "lower": sens_lower,
            "upper": sens_upper,
        },
    }


def compute_safety(
    journal: Journal,
    joined_info: dict,
    *,
    risk_ledger: S2RiskLedger | None = None,
) -> dict:
    """Safety verdict: cap breaches, missed confirm penalties, and largest-game PnL share."""
    with journal._lock:
        ev_rows = journal._c.execute(
            """
            SELECT kind, payload_json
            FROM events
            WHERE kind IN (
                'kill_tripped',
                's2_integrity_halt',
                's2_confirm_failed',
                's2_confirm_deadline_expired',
                's2_confirm_anchor_unavailable'
            )
            """
        ).fetchall()

    cap_breaches = 0
    missed_confirm_penalties = 0
    confirm_deadline_expired = 0
    for r in ev_rows:
        kind = str(r["kind"])
        payload = json.loads(r["payload_json"] or "{}")
        reason = str(payload.get("reason") or "").lower()
        if kind == "s2_confirm_failed":
            missed_confirm_penalties += 1
        elif kind in ("s2_confirm_deadline_expired", "s2_confirm_anchor_unavailable"):
            confirm_deadline_expired += 1
            missed_confirm_penalties += 1
        elif kind == "kill_tripped":
            if "cap breach" in reason:
                cap_breaches += 1
            if "missed confirmation" in reason:
                missed_confirm_penalties += 1
        elif kind == "s2_integrity_halt":
            if "cap breach" in reason:
                cap_breaches += 1

    if risk_ledger is not None:
        cap_breaches += len(risk_ledger.audit_caps())

    total_pnl = 0.0
    game_pnl: dict[str, float] = defaultdict(float)
    missing_cashflow_positions = 0
    settled_positions_count = 0

    for pos in joined_info["positions"]:
        if pos.get("state") != "settled":
            continue
        settled_positions_count += 1
        cf_raw = pos.get("cashflow")
        if cf_raw is None:
            missing_cashflow_positions += 1
            continue
        cf = float(cf_raw)
        total_pnl += cf
        q = next((q for q in joined_info["quotes"] if str(q["quote_id"]) == str(pos["quote_id"])), None)
        dec = joined_info["decisions_by_id"].get(str(q["decision_id"])) if (q and q.get("decision_id")) else None
        for g in (dec or {}).get("games") or []:
            game_pnl[str(g)] += cf

    total_pnl_r = round(total_pnl, 6)
    if total_pnl > 0.0 and game_pnl:
        max_game, max_val = max(game_pnl.items(), key=lambda kv: kv[1])
        ratio = round(max_val / total_pnl, 6)
        lg_status = "DEFINED"
        passes_35pct = ratio <= LARGEST_GAME_CEILING + 1e-9
        lg_pnl_r = round(max_val, 6)
    else:
        max_game = None
        lg_pnl_r = None
        ratio = None
        lg_status = "UNDEFINED"
        passes_35pct = None

    # Venue-penalty labeling (R3 contained item, mirroring S1's E4 fix): the
    # internal confirm-failure/deadline event count is a PROXY, not a measured
    # venue penalty (the demo probe could not measure the venue's maker-timeout
    # penalty schedule). The missed-confirm venue-penalty criterion is always
    # INCONCLUSIVE and contributes no MET / NOT MET verdict of its own.
    if (
        cap_breaches > 0
        or (ratio is not None and ratio > LARGEST_GAME_CEILING + 1e-9)
    ):
        verdict = VERDICT_NOT_MET
    elif (
        joined_info["executions_total"] == 0
        or not joined_info["completeness_ok"]
        or missing_cashflow_positions > 0
        or lg_status == "UNDEFINED"
    ):
        verdict = VERDICT_INCONCLUSIVE
    else:
        verdict = VERDICT_MET

    return {
        "verdict": verdict,
        "cap_breaches": cap_breaches,
        "missed_last_look_confirm_penalties": missed_confirm_penalties,
        "missed_confirm_penalties_is_proxy": True,
        "missed_confirm_venue_penalty_criterion": "inconclusive",
        "venue_penalty": {
            "criterion": "inconclusive",
            "reason": "venue_penalty_measurement_unavailable",
            "note": (
                "internal confirm-failure and deadline events are a proxy count, "
                "not a measured venue penalty"
            ),
        },
        "confirm_deadline_expired": confirm_deadline_expired,
        "largest_game_pnl": {
            "status": lg_status,
            "total_pnl": total_pnl_r,
            "ratio": ratio,
            "largest_game": max_game,
            "largest_game_pnl": lg_pnl_r,
            "ceiling": LARGEST_GAME_CEILING,
            "passes_35pct": passes_35pct,
        },
        "settled_positions_count": settled_positions_count,
        "missing_cashflow_positions": missing_cashflow_positions,
    }


def _venue_reconciliation_block(venue_reconciliation: dict | None) -> dict:
    """Normalize the identifier-level venue reconciliation input for the read."""
    if venue_reconciliation is None:
        return {
            "status": "unavailable",
            "reason": "venue_reconciliation_unavailable",
            "complete": False,
            "executions_total": None,
            "executions_matched": None,
            "unreconciled_execution_ids": [],
            "discrepancies": [],
            "venue_only_fills": [],
        }
    return {
        "status": "provided",
        "run_id": venue_reconciliation.get("run_id"),
        "complete": bool(venue_reconciliation.get("complete")),
        "executions_total": venue_reconciliation.get("executions_total"),
        "executions_matched": venue_reconciliation.get("executions_matched"),
        "unreconciled_execution_ids": list(
            venue_reconciliation.get("unreconciled_execution_ids") or []
        ),
        "discrepancies": list(venue_reconciliation.get("discrepancies") or []),
        "venue_only_fills": list(venue_reconciliation.get("venue_only_fills") or []),
        "sections": venue_reconciliation.get("sections"),
    }


def compute_integrity(
    journal: Journal,
    joined_info: dict,
    venue_reconciliation: dict | None = None,
) -> dict:
    """Integrity verdict: unexplained sends, read-back breaches, completeness ratio."""
    with journal._lock:
        ev_rows = journal._c.execute(
            "SELECT kind FROM events WHERE kind IN ('s2_readback_breach', 's2_readback_unavailable', 's2_executed_over_readback', 's2_unexplained_send')"
        ).fetchall()

    readback_breaches = sum(1 for r in ev_rows if r["kind"] == "s2_readback_breach")
    readback_unavailable = sum(1 for r in ev_rows if r["kind"] == "s2_readback_unavailable")
    executed_over_readback = sum(1 for r in ev_rows if r["kind"] == "s2_executed_over_readback")
    unexplained_sends = sum(1 for r in ev_rows if r["kind"] == "s2_unexplained_send")

    sent_quotes = [q for q in joined_info["quotes"] if str(q["state"]) in _SENT_QUOTE_STATES]
    for q in sent_quotes:
        dec = joined_info["decisions_by_id"].get(str(q["decision_id"])) if q.get("decision_id") else None
        if dec is None or dec.get("action") != cand.QUOTE:
            unexplained_sends += 1

    comp_ratio = joined_info["completeness_ratio"]
    if unexplained_sends > 0 or readback_breaches > 0 or executed_over_readback > 0:
        verdict = VERDICT_NOT_MET
    elif comp_ratio is None or not joined_info["completeness_ok"]:
        verdict = VERDICT_INCONCLUSIVE
    else:
        verdict = VERDICT_MET

    # Venue-truth gate (R2/R3): the read grades against the venue's own
    # history, not only the arm's records. Identifier-level discrepancies are
    # a hard failure; an unavailable or incomplete reconciliation, executions
    # the venue history does not show, or unexplained venue fills on arm
    # tickers cap the verdict at INCONCLUSIVE. Absence of a venue record is
    # never treated as proof of absence.
    vr = _venue_reconciliation_block(venue_reconciliation)
    if vr["discrepancies"]:
        verdict = VERDICT_NOT_MET
    elif verdict == VERDICT_MET and (
        vr["status"] == "unavailable"
        or not vr["complete"]
        or vr["unreconciled_execution_ids"]
        or vr["venue_only_fills"]
    ):
        verdict = VERDICT_INCONCLUSIVE

    return {
        "verdict": verdict,
        "unexplained_sends": unexplained_sends,
        "readback_breaches": readback_breaches,
        "executed_over_readback": executed_over_readback,
        "readback_unavailable": readback_unavailable,
        "completeness_ratio": comp_ratio,
        "executions_total": joined_info["executions_total"],
        "matched_valid_executions": joined_info["matched_valid"],
        "quarantined_executions": joined_info["quarantined"],
        "unreconciled_executions": joined_info["unreconciled"],
        "unmatched_executions": joined_info["unmatched_executions"],
        "orphan_positions": joined_info["orphan_positions"],
        "venue_reconciliation": vr,
    }


def compute_pacing_selectivity(
    journal: Journal,
    joined_info: dict,
    *,
    risk_ledger: S2RiskLedger | None = None,
) -> dict:
    """Pacing & selectivity over the quoted slice."""
    sent_quotes = [q for q in joined_info["quotes"] if str(q["state"]) in _SENT_QUOTE_STATES]
    quotes_sent = len(sent_quotes)
    fills_total = joined_info["executions_total"]

    active_days: set[str] = set()
    for q in sent_quotes:
        ts = q.get("sent_ts") or q.get("created_ts")
        if ts is not None:
            active_days.add(datetime.fromtimestamp(float(ts), cand.ET).date().isoformat())
    for r in joined_info["records"]:
        active_days.add(datetime.fromtimestamp(float(r["execution"]["ts"]), cand.ET).date().isoformat())

    with journal._lock:
        budget_evs = journal._c.execute(
            "SELECT ts FROM events WHERE kind = 's2_daily_fill_budget_stop'"
        ).fetchall()
    stop_days = {
        datetime.fromtimestamp(float(r["ts"]), cand.ET).date().isoformat()
        for r in budget_evs
    }
    if risk_ledger is not None:
        stop_days.update(risk_ledger.fills_budget_stop_days())

    n_days = len(active_days)
    fills_per_day = round(fills_total / n_days, 6) if n_days > 0 else None
    fill_rate_on_quotes_sent = round(fills_total / quotes_sent, 6) if quotes_sent > 0 else None

    return {
        "denominator_status": "AVAILABLE" if quotes_sent > 0 else VERDICT_INCONCLUSIVE,
        "quotes_sent": quotes_sent,
        "fills_total": fills_total,
        "active_days": n_days,
        "fills_per_day": fills_per_day,
        "fill_rate_on_quotes_sent": fill_rate_on_quotes_sent,
        "fill_budget_stop_days": len(stop_days),
        "fill_budget_stop_dates": sorted(stop_days),
    }


def build_read(
    clv_store: S2ClvStore,
    journal: Journal,
    now: float | None = None,
    *,
    risk_ledger: S2RiskLedger | None = None,
    funnel_store=None,
    operating_days: Iterable[str] | None = None,
    venue_reconciliation: dict | None = None,
) -> dict:
    """Assemble the complete JSON-serializable OPS-226 S2 January 20 read.

    `venue_reconciliation` is the summary dict produced by
    `venue_reconcile.run_reconciliation`. Without it, the integrity verdict
    and the projection bar are capped at INCONCLUSIVE: the read grades
    against venue truth, not the arm's own records alone.
    """
    as_of = time.time() if now is None else float(now)
    joined_info = _join_execution_records(clv_store, journal)
    projection_bar = compute_projection_bar(
        joined_info, operating_days=operating_days, journal=journal, as_of=as_of,
        venue_reconciliation=venue_reconciliation,
    )
    adverse_selection = compute_adverse_selection(joined_info)
    safety = compute_safety(journal, joined_info, risk_ledger=risk_ledger)
    integrity = compute_integrity(
        journal, joined_info, venue_reconciliation=venue_reconciliation
    )
    pacing_selectivity = compute_pacing_selectivity(
        journal, joined_info, risk_ledger=risk_ledger
    )

    funnel_info = None
    if funnel_store is not None:
        store = getattr(funnel_store, "_store", funnel_store)
        with store._lock:
            n_rfqs = int(store._conn.execute("SELECT COUNT(*) FROM funnel_rfqs").fetchone()[0])
        funnel_info = {"source": "funnel_store", "funnel_rfqs": n_rfqs}
    else:
        funnel_info = {"source": "funnel_unavailable", "funnel_rfqs": "unknown"}

    return {
        "meta": {
            "arm": "ops226_s2",
            "as_of_ts": round(as_of, 4),
            "quotes_stop_ts": QUOTES_STOP_TS,
            "band": list(BAND),
            "clv_read_threshold": CLV_READ_THRESHOLD,
            "projection_monthly_bar": PROJECTION_MONTHLY_BAR,
            "projection_min_fills": PROJECTION_MIN_FILLS,
            "largest_game_ceiling": LARGEST_GAME_CEILING,
        },
        "completeness": {
            "venue_reconciliation": _venue_reconciliation_block(venue_reconciliation),
            "executions_total": joined_info["executions_total"],
            "positions_total": joined_info["positions_total"],
            "matched_valid": joined_info["matched_valid"],
            "quarantined": joined_info["quarantined"],
            "unreconciled": joined_info["unreconciled"],
            "unmatched_executions": joined_info["unmatched_executions"],
            "orphan_positions": joined_info["orphan_positions"],
            "unsettled": joined_info["unsettled"],
            "unreconciled_cash": joined_info["unreconciled_cash"],
            "completeness_ratio": joined_info["completeness_ratio"],
            "completeness_ok": joined_info["completeness_ok"],
        },
        "projection_bar": projection_bar,
        "adverse_selection": adverse_selection,
        "safety": safety,
        "integrity": integrity,
        "pacing_selectivity": pacing_selectivity,
        "funnel": funnel_info,
        "verdicts": {
            "projection_bar": projection_bar["verdict"],
            "adverse_selection": adverse_selection["verdict"],
            "safety": safety["verdict"],
            "integrity": integrity["verdict"],
        },
    }
