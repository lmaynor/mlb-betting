"""
OPS-225 S1 January 20, 2027 read module (`s1_read.py`).

PRESPECIFICATION OF STATISTICS (Amendment 1; read-only over `ClvStore`, `Journal`,
and optional `FunnelStore`):

0. Estimand and read type (Amendment 1, Luc Dec 25, 2026):
   Control priority remains in force inside the 10-60 minute overlap window: S1 abstains
   on RFQs the frozen control split assigns to live (`control_live`) and quotes only on
   the frozen recorded-control stratum (`s1_stratum`) inside 10-60 minutes, plus the
   wide window (60-840 minutes). Consequently, the January 20, 2027 read is a
   DESCRIPTIVE read over this reduced estimand, NOT a decisive test of unrestricted
   in-window quoting. Overlap (`10 <= minutes_out <= 60`) and wide-only strata are
   reported separately.

1. Settlement statistic & uncertainty (Obj 16, Obj 19; R4-L4):
   Mean over matched settled positions of `(settle_value - fair_no)` using the validated
   print's quote-time `fair_no`, excluding fees and early-window reserve. `settle_value`
   is `1.0` for `no_win` and `0.0` for `yes_win`. The join starts from ALL journal
   positions (handling multiple positions per quote); every position is classified as
   `matched_settled` (settled `no_win`/`yes_win`, filled `'recorded'` non-quarantined
   print with `fair_no`, and `position_reconciled` event), `unsettled`,
   `unmatched_print` (incl. quarantined), or `unreconciled`. When `n_positions_total > 0`
   and `completeness_ratio < 1.0`, `settlement_check` is `"inconclusive"`.
   Primary uncertainty is the slate-date-clustered CR1 standard error with `dof = G - 1`
   and two-sided 95% Student's t interval (`t_{0.975, G-1}`). If `G < 5`, the interval
   is still reported when `G >= 2` and flagged `"low_cluster_count": True`.

2. Largest-game PnL criterion (Obj 19; preregistered ceiling <= 35%):
   Each basket's fee-net cashflow (`positions.cashflow`) is charged in full to EACH
   of its constituent games (`"attribution": "full_to_each_game_non_additive"`).
   - When `total_pnl > 0`: `ratio = max_game_pnl / total_pnl` (`rule = "pnl_share"`,
     `criterion_status = "defined"`, `passes_35pct = ratio <= 0.35`).
   - When `total_pnl <= 0`: `ratio` is `None`, `criterion_status = "undefined_inconclusive"`,
     `passes_35pct = None`. Gross-loss share (`max_game_gross_loss / total_gross_losses`)
     is reported ONLY under a `"diagnostics"` sub-dict as a non-criterion diagnostic;
     Luc has not approved any replacement for the frozen 35% PnL rule.
   Missing cashflow positions are excluded from PnL sums and counted.

3. CLV statistics (sign: `leg_clv = p_quote - p_close`, positive favors NO):
   - Primary: pooled mean leg CLV over all observed legs of filled prints
     (`pooled_mean_all_observed`), alongside `pooled_mean_fully_observed`.
   - Sensitivity: fill-weighted mean (mean of per-print `mean_leg_clv` over
     fully-observed filled prints).
   - Basket-size distribution (`{leg_count: fill_count}`), plus fill and leg counts.

4. Clustered uncertainty (Obj 16; slate-date clusters):
   Each print's cluster is the `America/New_York` calendar date of its earliest leg
   `start_ts`. Primary procedure for BOTH leg CLV and the settlement statistic is
   CR1 cluster-robust SE with `t(G - 1)` 95% CI, flagged `"low_cluster_count": True`
   when `G < 5`. The Rademacher sign-flip percentile interval (`B = 999`, seed `20270120`)
   is retained as a sensitivity only, with `"wild_bootstrap_note": "sign-flip percentile
   interval; sensitivity only; few-cluster coverage not established"`.

5. Missingness bounds (Obj 15; no zero imputation):
   Unobserved legs = `legs_total - legs_observed` (explicit missing PLUS unresolved both
   count). `m = legs_unobserved / legs_total`; `observed_weight = legs_observed / legs_total`
   so weights sum to 1 by construction. If `legs_observed == 0`: returns `"no_data": True`,
   `observed_mean = None`, bounds equal to the full assumption range, and
   `bounds_cross_threshold = True`.
   - Prespecified primary assumption range (labeled as an assumption, not an empirical
     bound): `z in [-0.05, +0.01]`, yielding
     `[(1 - m) * x - 0.05 * m, (1 - m) * x + 0.01 * m]`.
   - Wider sensitivity assumption range under `"sensitivity_bounds"`: `z in [-0.10, +0.02]`.

6. Common-population strata & overlap split balance (Obj 14; R4-L3):
   - Separate CLV and fill summaries for `overlap` (`10 <= minutes_out <= 60`) vs
     `wide_only`.
   - Split balance is evaluated on the common pre-gate population of ALL journal
     decisions whose computed `minutes_out` lies in `control_window` (`9.5 <= mo <= 60.5`),
     regardless of action or reason. `S1_LEG_BUILD_FAILED` decisions join the balance
     population when `minutes_out` is recoverable from partial leg starts or the
     `s1_leg_build_failed` event; unrecoverable timing is counted explicitly in
     `overlap_split_balance["unknown_timing"]` (never silently dropped). Each decision
     is labeled by `cand.split_arm(rfq_id, FROZEN_CFG)`: `"control_live"` vs
     `"s1_stratum"`, and reported overall and by fair band, time bin, and game with
     counts of `decisions`, `candidate_selected` (`action == QUOTE`), `gate_passed`
     (`candidate_selected` AND a journal quote row exists), `sends`, and `fills`.

7. Start-lock accounting (Obj 17):
   Interval `[start_ts, end_ts]` runs from earliest journal decision/event until the
   earliest `'position_reconciled'` event for a settled position (no `settled_ts`
   substitution fallback), or `min(now, QUOTES_STOP_TS)` if none. Reports
   `"gate_rejections_during_lock"` (with legacy alias `"rej_concurrent_cap_count"`) and
   `"eligible_counterfactuals"` (decisions inside the lock window with `action == QUOTE`
   whose RFQ has a `'quote_gate_rejected'` event with reason `REJ_CONCURRENT_CAP` inside
   the window, or `None` with a note if the join key is absent).

8. Stage denominators (Obj 18; R4-L3):
   `build_read(..., funnel_store=None)` reports `"stages"` across
   `received`, `admission`, `decisions`, `gate_rejections`, `sends`, and `fills` with
   per-stage `"source"` labels, `"funnel_health"` (`expired_shed`,
   `queue_overflow_dropped`, `writer_dropped_ops`), and per-stage `"loss_counters"` /
   `"complete"` flags on `received` and `admission`. Missing counters report `"unknown"`
   (never `0`), and `complete` is `True` only when every loss counter is known and zero.

9. Prespecified descriptive verdicts (Obj 20) & 10. Round-4 prespecification (Amendment 1):
   - `volume_fillability`: `fill_rate = fills / responses` (`responses = sends`,
     `fills = journal positions`; `None` if `responses == 0`). `"not_met"` (with
     `"operationally_dead": True`) if `settled_fills < 50` OR (`responses > 0` and
     `fill_rate < 0.05`); `"met"` if `settled_fills >= 100` and
     `distinct_slate_dates >= 10` (and not operationally dead); else `"inconclusive"`.
   - `clv_check` (Round-4 precision rule, Amendment 1): combines missingness bounds with
     leg-CLV CR1 uncertainty (`clustered_uncertainty`). `"met"` requires ALL of:
     non-empty missingness primary `lower >= -0.005`, `ci_95_cr1` estimable with
     `n_clusters >= 5` and `not low_cluster_count`, and `ci_95_cr1[0] >= -0.005`.
     `"not_met"` requires ALL of: missingness primary `upper < -0.005`, `ci_95_cr1`
     estimable with `n_clusters >= 5` and `not low_cluster_count`, and
     `ci_95_cr1[1] < -0.005`. Else `"inconclusive"`.
   - `settlement_check`: `"inconclusive"` if (`n_positions_total > 0` and
     `completeness_ratio < 1.0`) or `mean is None` or CR1 CI is not estimable or
     `low_cluster_count` (`G < 5`); `"met"` if `mean > 0` and CR1 CI lower `> -0.005`;
     `"not_met"` if `mean <= 0` and CR1 CI upper `<= 0`; else `"inconclusive"`.
   - `safety`: checks `cap_breach_kill_count > 0` OR (`largest_game_pnl["ratio"]` is
     defined and `> 0.35`) -> `"not_met"`; `"inconclusive"` if `largest_game_pnl["ratio"]`
     is `None` OR `missing_cashflow_positions > 0` OR `n_positions_total == 0` OR
     `settlement["completeness_ratio"] < 1.0`; else `"met"`.
     `missed_confirm_penalties` = count of journal `'kill_tripped'` events whose reason
     contains `"missed confirmation"` PLUS `'s1_last_look'` events with `outcome == "decline"`
     and `reason == "confirm_deadline_exceeded"`; retained as an explicit internal proxy
     (`missed_confirm_penalties_is_proxy: True`) while the missed-confirm venue-penalty
     criterion (`missed_confirm_venue_penalty_criterion`) is always `"inconclusive"` and
     does not contribute a `"met"`/`"not_met"` venue-penalty verdict.
   - `integrity`: checks `quarantined_prints`, `unresolved_quotes` (`SEND_UNCERTAIN` +
     `CANCEL_PENDING`), `unreconciled_past_deadline` (sent quotes without a recorded
     non-quarantined CLV print past 120s), `duplicate_decisions` (same `rfq_id` with
     `> 1` decision row), and optional `venue_reconciliation` (venue execution count and
     venue cash net compared against journal `executions` and `cash_events`). `"not_met"`
     if any local count `> 0` or `venue_reconciliation` shows a discrepancy; `"inconclusive"`
     if `venue_reconciliation` is `None` (`reason: "venue_reconciliation_unavailable"`) or
     other evidence is incomplete (prints within reconciliation deadline, `clv_store`
     unavailable, funnel evidence unavailable, or `writer_dropped_ops > 0`); `"met"` only
     when all local counts are zero, reconciliation + funnel evidence is complete, and
     `venue_reconciliation` matches the journal population.
   - `overall`: `"read_type": "descriptive"` together with the five sub-verdicts (no
     single decisive verdict under Amendment 1).
"""

from __future__ import annotations

import json
import math
import random
import time
from collections import defaultdict
from datetime import datetime

import candidate as cand
from journal import (
    QUOTE_RESERVED_STATES,
    Journal,
    Q_CANCELLED,
    Q_CANCEL_PENDING,
    Q_DECLINED,
    Q_EXECUTED,
    Q_EXPIRED,
    Q_INTENT,
    Q_SEND_UNCERTAIN,
)
from s1_clv import ClvStore
from s1_config import FROZEN_CFG, QUOTES_STOP_TS, control_window
from s1_decide import fair_band

WILD_BOOTSTRAP_REPS = 999
WILD_BOOTSTRAP_SEED = 20270120
CLV_READ_THRESHOLD = -0.005
MISSING_Z_LOW = -0.05
MISSING_Z_HIGH = 0.01
SENSITIVITY_Z_LOW = -0.10
SENSITIVITY_Z_HIGH = 0.02
LARGEST_GAME_CEILING = 0.35
LOW_CLUSTER_THRESHOLD = 5
VOLUME_MET_FILLS = 100
VOLUME_MET_DATES = 10
VOLUME_NOT_MET_FILLS = 50
FILL_RATE_DEAD_THRESHOLD = 0.05
CLV_MISSING_PRINT_AGE_S = 120.0
WILD_BOOTSTRAP_NOTE = (
    "sign-flip percentile interval; sensitivity only; few-cluster coverage not established"
)

_SENT_QUOTE_STATES = (
    (set(QUOTE_RESERVED_STATES) - {Q_INTENT})
    | {Q_EXECUTED, Q_CANCELLED, Q_EXPIRED, Q_DECLINED}
)

# Two-sided 95% Student's t critical values (t_{0.975, df}).
_T_975_TABLE: dict[int, float] = {
    1: 12.706205, 2: 4.302653, 3: 3.182446, 4: 2.776445, 5: 2.570582,
    6: 2.446912, 7: 2.364624, 8: 2.306004, 9: 2.262157, 10: 2.228139,
    11: 2.200985, 12: 2.178813, 13: 2.160369, 14: 2.144787, 15: 2.131450,
    16: 2.119905, 17: 2.109816, 18: 2.100922, 19: 2.093024, 20: 2.085963,
    21: 2.079614, 22: 2.073873, 23: 2.068658, 24: 2.063899, 25: 2.059539,
    26: 2.055529, 27: 2.051831, 28: 2.048407, 29: 2.045230, 30: 2.042272,
    40: 2.021075, 60: 2.000298, 120: 1.979930,
}
_Z_975 = 1.959964


def t_crit_975_two_sided(df: int) -> float:
    """Two-sided 95% Student's t critical value for degrees of freedom `df >= 1`."""
    if df <= 0:
        raise ValueError(f"df must be >= 1, got {df}")
    if df in _T_975_TABLE:
        return _T_975_TABLE[df]
    if df > 120:
        inv = 1.0 / df
        return _Z_975 + inv * 120.0 * (_T_975_TABLE[120] - _Z_975)
    keys = sorted(_T_975_TABLE)
    for lo, hi in zip(keys, keys[1:]):
        if lo < df < hi:
            frac = (1.0 / df - 1.0 / lo) / (1.0 / hi - 1.0 / lo)
            return _T_975_TABLE[lo] + frac * (_T_975_TABLE[hi] - _T_975_TABLE[lo])
    return _Z_975


def _quantile(sorted_vals: list[float], q: float) -> float:
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _compute_cr1_clusters(clusters: dict[str, list[float]]) -> dict:
    """Shared CR1 cluster-robust SE and t(G-1) 95% CI computation across date clusters."""
    non_empty = [(d, vals) for d, vals in sorted(clusters.items()) if vals]
    n_obs = sum(len(vals) for _, vals in non_empty)
    g_count = len(non_empty)
    cluster_dates = [d for d, _ in non_empty]
    if n_obs == 0:
        return {
            "point_estimate": None,
            "n_obs": 0,
            "n_clusters": 0,
            "dof": 0,
            "se_cr1": None,
            "t_crit_95": None,
            "ci_95_cr1": None,
            "low_cluster_count": True,
            "cluster_dates": [],
            "_y_bar": None,
            "_cluster_scores": [],
        }

    y_bar = sum(v for _, vals in non_empty for v in vals) / n_obs
    low_cluster_count = g_count < LOW_CLUSTER_THRESHOLD
    if g_count < 2:
        return {
            "point_estimate": round(y_bar, 6),
            "n_obs": n_obs,
            "n_clusters": g_count,
            "dof": 0,
            "se_cr1": None,
            "t_crit_95": None,
            "ci_95_cr1": None,
            "low_cluster_count": True,
            "cluster_dates": cluster_dates,
            "_y_bar": y_bar,
            "_cluster_scores": [],
        }

    cluster_scores = [sum(v - y_bar for v in vals) for _, vals in non_empty]
    v_cr1 = (g_count / (g_count - 1)) * sum((s / n_obs) ** 2 for s in cluster_scores)
    se_cr1 = math.sqrt(max(0.0, v_cr1))
    dof = g_count - 1
    t_crit = t_crit_975_two_sided(dof)
    ci_cr1 = [round(y_bar - t_crit * se_cr1, 6), round(y_bar + t_crit * se_cr1, 6)]
    return {
        "point_estimate": round(y_bar, 6),
        "n_obs": n_obs,
        "n_clusters": g_count,
        "dof": dof,
        "se_cr1": round(se_cr1, 6),
        "t_crit_95": round(t_crit, 6),
        "ci_95_cr1": ci_cr1,
        "low_cluster_count": low_cluster_count,
        "cluster_dates": cluster_dates,
        "_y_bar": y_bar,
        "_cluster_scores": cluster_scores,
    }


def _settled_fill_records(clv_store: ClvStore, journal: Journal) -> tuple[list[dict], dict]:
    """Enumerate ALL journal positions and join to validated filled non-quarantined CLV prints.

    Returns `(settled_records, accounting)` where `accounting` classifies every
    position into `n_matched_settled`, `n_unsettled`, `n_unmatched_print`, and
    `n_unreconciled`, plus `n_filled_prints_without_position` and `completeness_ratio`.
    """
    with clv_store._lock:
        prints = [
            dict(r)
            for r in clv_store._conn.execute(
                "SELECT rfq_id, quote_id, fair_no FROM clv_prints WHERE filled = 1 AND state = 'recorded'"
            ).fetchall()
        ]
        leg_rows = clv_store._conn.execute(
            "SELECT rfq_id, MIN(start_ts) AS min_start FROM clv_legs GROUP BY rfq_id"
        ).fetchall()
    earliest_by_rfq = {
        str(r["rfq_id"]): float(r["min_start"])
        for r in leg_rows
        if r["min_start"] is not None
    }

    with journal._lock:
        reconciled_rows = journal._c.execute(
            "SELECT DISTINCT ref FROM events WHERE kind = 'position_reconciled' AND ref IS NOT NULL"
        ).fetchall()
    reconciled_pos_ids = {str(r["ref"]) for r in reconciled_rows}

    positions = journal.positions()
    pos_by_quote: dict[str, list[dict]] = defaultdict(list)
    for p in positions:
        pos_by_quote[str(p["quote_id"])].append(p)

    valid_print_by_quote: dict[str, dict] = {}
    n_filled_prints_without_position = 0
    for pr in prints:
        rid = str(pr["rfq_id"])
        qid = pr.get("quote_id")
        if not qid:
            q_row = journal.quote_for_rfq(rid)
            qid = q_row["quote_id"] if q_row is not None else None
        if not qid or str(qid) not in pos_by_quote:
            n_filled_prints_without_position += 1
        if qid and pr.get("fair_no") is not None:
            valid_print_by_quote[str(qid)] = pr

    settled: list[dict] = []
    n_matched_settled = 0
    n_unsettled = 0
    n_unmatched_print = 0
    n_unreconciled = 0

    for pos in positions:
        qid = str(pos["quote_id"])
        pid = str(pos["position_id"])
        if pos.get("state") != "settled" or pos.get("outcome") not in ("no_win", "yes_win"):
            n_unsettled += 1
            continue
        pr = valid_print_by_quote.get(qid)
        if pr is None:
            n_unmatched_print += 1
            continue
        if pid not in reconciled_pos_ids:
            n_unreconciled += 1
            continue

        n_matched_settled += 1
        rid = str(pr["rfq_id"])
        settle_val = 1.0 if pos["outcome"] == "no_win" else 0.0
        min_start = earliest_by_rfq.get(rid)
        if min_start is not None:
            slate_date = datetime.fromtimestamp(min_start, cand.ET).date().isoformat()
        else:
            q_row = journal.get_quote(qid)
            slate_date = (
                str(q_row["event_date"])
                if q_row is not None and q_row.get("event_date")
                else "unknown"
            )
        settled.append({
            "position_id": pid,
            "quote_id": qid,
            "rfq_id": rid,
            "outcome": pos["outcome"],
            "diff": settle_val - float(pr["fair_no"]),
            "slate_date": slate_date,
        })

    n_positions_total = len(positions)
    n_settlement_records_total = n_positions_total + n_filled_prints_without_position
    completeness_ratio = (
        round(n_matched_settled / n_settlement_records_total, 6)
        if n_settlement_records_total > 0
        else None
    )
    accounting = {
        "n_positions_total": n_positions_total,
        "n_matched_settled": n_matched_settled,
        "n_unsettled": n_unsettled,
        "n_unmatched_print": n_unmatched_print,
        "n_unreconciled": n_unreconciled,
        "n_filled_prints_without_position": n_filled_prints_without_position,
        "completeness_ratio": completeness_ratio,
    }
    return settled, accounting


def compute_settlement_stat(clv_store: ClvStore, journal: Journal) -> dict:
    """Mean over matched settled positions of `(settle_value - fair_no)` (fees/reserve excluded)."""
    settled, acct = _settled_fill_records(clv_store, journal)
    diffs = [r["diff"] for r in settled]
    n_no_win = sum(1 for r in settled if r["outcome"] == "no_win")
    n_yes_win = sum(1 for r in settled if r["outcome"] == "yes_win")
    distinct_dates = len({r["slate_date"] for r in settled if r["slate_date"] != "unknown"})
    raw_mean = (sum(diffs) / len(diffs)) if diffs else None
    return {
        "n_settled": len(diffs),
        "n_no_win": n_no_win,
        "n_yes_win": n_yes_win,
        "distinct_slate_dates": distinct_dates,
        "mean_settle_minus_fair": round(raw_mean, 6) if raw_mean is not None else None,
        "point_criterion": "mean_settle_minus_fair > 0",
        "point_criterion_met": (raw_mean > 0.0) if raw_mean is not None else None,
        **acct,
    }


def compute_settlement_uncertainty(clv_store: ClvStore, journal: Journal) -> dict:
    """CR1 cluster-robust SE and t(G-1) 95% CI for position-level `(settle - fair)` by slate date."""
    settled, acct = _settled_fill_records(clv_store, journal)
    clusters: dict[str, list[float]] = defaultdict(list)
    for r in settled:
        clusters[r["slate_date"]].append(r["diff"])
    cr1 = _compute_cr1_clusters(clusters)
    ci = cr1["ci_95_cr1"]
    return {
        "point_estimate": cr1["point_estimate"],
        "n_settled": cr1["n_obs"],
        "n_clusters": cr1["n_clusters"],
        "dof": cr1["dof"],
        "se_cr1": cr1["se_cr1"],
        "t_crit_95": cr1["t_crit_95"],
        "ci_95_cr1": ci,
        "interval_lower_positive": (float(ci[0]) > 0.0) if ci is not None else None,
        "low_cluster_count": cr1["low_cluster_count"],
        "cluster_dates": cr1["cluster_dates"],
        **acct,
    }


def compute_largest_game_pnl(journal: Journal) -> dict:
    """Charge each basket's fee-net cashflow in full to EACH of its games.

    When `total_pnl <= 0`, the frozen 35% PnL criterion is undefined/inconclusive
    and gross-loss share is reported only under `"diagnostics"`.
    """
    settled = journal.positions(state="settled")
    total_pnl = 0.0
    total_gross_losses = 0.0
    game_pnl: dict[str, float] = defaultdict(float)
    game_gross_losses: dict[str, float] = defaultdict(float)
    missing_cashflow = 0

    for pos in settled:
        cf_raw = pos.get("cashflow")
        if cf_raw is None:
            missing_cashflow += 1
            continue
        cf = float(cf_raw)
        total_pnl += cf
        q = journal.get_quote(pos["quote_id"]) or {}
        dec = journal.decision_by_id(q["decision_id"]) if q.get("decision_id") else None
        games = (dec or {}).get("games") or []
        for g in games:
            game_pnl[str(g)] += cf
        if cf < 0.0:
            loss = -cf
            total_gross_losses += loss
            for g in games:
                game_gross_losses[str(g)] += loss

    total_pnl_r = round(total_pnl, 6)
    total_losses_r = round(total_gross_losses, 6)

    if total_pnl > 0.0:
        if game_pnl:
            max_game, max_val = max(game_pnl.items(), key=lambda kv: kv[1])
        else:
            max_game, max_val = None, 0.0
        ratio = round(max_val / total_pnl, 6)
        return {
            "rule": "pnl_share",
            "criterion_status": "defined",
            "attribution": "full_to_each_game_non_additive",
            "total_pnl": total_pnl_r,
            "total_gross_losses": total_losses_r,
            "ratio": ratio,
            "largest_game": max_game,
            "largest_game_pnl": round(max_val, 6),
            "passes_35pct": ratio <= LARGEST_GAME_CEILING + 1e-9,
            "missing_cashflow_positions": missing_cashflow,
            "game_pnls": {g: round(v, 6) for g, v in sorted(game_pnl.items())},
            "diagnostics": None,
        }

    if game_gross_losses:
        max_loss_game, max_loss_val = max(game_gross_losses.items(), key=lambda kv: kv[1])
    else:
        max_loss_game, max_loss_val = None, 0.0
    loss_share = (
        round(max_loss_val / total_gross_losses, 6)
        if total_gross_losses > 0.0
        else None
    )
    return {
        "rule": "pnl_share",
        "criterion_status": "undefined_inconclusive",
        "attribution": "full_to_each_game_non_additive",
        "total_pnl": total_pnl_r,
        "total_gross_losses": total_losses_r,
        "ratio": None,
        "largest_game": max_loss_game,
        "largest_game_pnl": round(game_pnl.get(max_loss_game, 0.0), 6) if max_loss_game else None,
        "passes_35pct": None,
        "missing_cashflow_positions": missing_cashflow,
        "game_pnls": {g: round(v, 6) for g, v in sorted(game_pnl.items())},
        "diagnostics": {
            "gross_loss_share": loss_share,
            "largest_loss_game": max_loss_game,
            "largest_game_loss": round(max_loss_val, 6) if total_gross_losses > 0.0 else 0.0,
            "note": "diagnostic only; not approved as replacement for frozen 35% PnL criterion",
        },
    }


def compute_clv_stats(clv_store: ClvStore) -> dict:
    """CLV summary, fill-weighted sensitivity, and filled basket-size distribution."""
    acct = clv_store.fills_accounting()
    with clv_store._lock:
        full_prints = clv_store._conn.execute(
            """
            SELECT mean_leg_clv
            FROM clv_prints
            WHERE filled = 1
              AND closed = 1
              AND legs_missing = 0
              AND legs_observed > 0
              AND state NOT IN ('void', 'quarantined')
              AND mean_leg_clv IS NOT NULL
            """
        ).fetchall()
        size_rows = clv_store._conn.execute(
            """
            SELECT p.rfq_id, COUNT(l.leg_seq) AS n_legs
            FROM clv_prints p
            JOIN clv_legs l ON l.rfq_id = p.rfq_id
            WHERE p.filled = 1 AND p.state NOT IN ('void', 'quarantined')
            GROUP BY p.rfq_id
            """
        ).fetchall()

    per_print_means = [float(r["mean_leg_clv"]) for r in full_prints]
    fill_weighted = (
        round(sum(per_print_means) / len(per_print_means), 6)
        if per_print_means
        else None
    )
    basket_dist: dict[str, int] = defaultdict(int)
    for r in size_rows:
        basket_dist[str(int(r["n_legs"]))] += 1

    return {
        "pooled_leg_clv": (
            round(acct["pooled_mean_all_observed"], 6)
            if acct["pooled_mean_all_observed"] is not None
            else None
        ),
        "pooled_leg_clv_fully_observed": (
            round(acct["pooled_mean_fully_observed"], 6)
            if acct["pooled_mean_fully_observed"] is not None
            else None
        ),
        "fill_weighted_clv": fill_weighted,
        "basket_size_distribution": dict(sorted(basket_dist.items(), key=lambda kv: int(kv[0]))),
        "fills_total": acct["fills_total"],
        "fills_fully_observed": acct["fills_fully_observed"],
        "fills_with_missing_legs": acct["fills_with_missing_legs"],
        "fills_unresolved": acct["fills_unresolved"],
        "legs_total": acct["legs_total"],
        "legs_observed": acct["legs_observed"],
        "legs_missing": acct["legs_missing"],
    }


def compute_clustered_uncertainty(
    clv_store: ClvStore,
    *,
    replicates: int = WILD_BOOTSTRAP_REPS,
    seed: int = WILD_BOOTSTRAP_SEED,
) -> dict:
    """CR1 cluster-robust SE (`t(G-1)`) primary CI and wild-bootstrap sensitivity by slate date."""
    with clv_store._lock:
        rows = clv_store._conn.execute(
            """
            SELECT l.rfq_id, l.start_ts, l.leg_clv, l.close_status
            FROM clv_legs l
            JOIN clv_prints p ON p.rfq_id = l.rfq_id
            WHERE p.filled = 1 AND p.state NOT IN ('void', 'quarantined')
            ORDER BY l.rfq_id ASC, l.leg_seq ASC
            """
        ).fetchall()

    print_starts: dict[str, list[float]] = defaultdict(list)
    print_obs_clvs: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        rid = str(r["rfq_id"])
        print_starts[rid].append(float(r["start_ts"]))
        if r["close_status"] == "observed" and r["leg_clv"] is not None:
            print_obs_clvs[rid].append(float(r["leg_clv"]))

    clusters: dict[str, list[float]] = defaultdict(list)
    for rid, starts in print_starts.items():
        obs_vals = print_obs_clvs.get(rid)
        if not obs_vals:
            continue
        earliest = min(starts)
        slate_date = datetime.fromtimestamp(earliest, cand.ET).date().isoformat()
        clusters[slate_date].extend(obs_vals)

    cr1 = _compute_cr1_clusters(clusters)
    n_obs = cr1["n_obs"]
    g_count = cr1["n_clusters"]
    wild_ci = None
    if n_obs > 0 and g_count >= 2:
        y_bar = cr1["_y_bar"]
        cluster_scores = cr1["_cluster_scores"]
        rng = random.Random(seed)
        boot_means: list[float] = []
        for _ in range(replicates):
            s_boot = sum((1.0 if rng.random() < 0.5 else -1.0) * s for s in cluster_scores)
            boot_means.append(y_bar + s_boot / n_obs)
        boot_means.sort()
        wild_ci = [
            round(_quantile(boot_means, 0.025), 6),
            round(_quantile(boot_means, 0.975), 6),
        ]

    return {
        "point_estimate": cr1["point_estimate"],
        "n_observed_legs": n_obs,
        "n_clusters": g_count,
        "dof": cr1["dof"],
        "se_cr1": cr1["se_cr1"],
        "t_crit_95": cr1["t_crit_95"],
        "ci_95_cr1": cr1["ci_95_cr1"],
        "low_cluster_count": cr1["low_cluster_count"],
        "wild_bootstrap_ci_95": wild_ci,
        "wild_bootstrap_replicates": replicates,
        "wild_bootstrap_seed": seed,
        "wild_bootstrap_note": WILD_BOOTSTRAP_NOTE,
        "cluster_dates": cr1["cluster_dates"],
    }


def compute_missingness_bounds(
    clv_store: ClvStore,
    journal: Journal | None = None,
) -> dict:
    """Compute missingness bounds starting from ALL journal executions (when `journal`
    is supplied) plus all non-void filled CLV prints, counting quarantined and absent
    evidence as MISSING alongside explicit missing and unresolved legs.
    """
    legs_total = 0
    legs_observed = 0
    legs_missing = 0
    legs_unresolved = 0
    obs_clvs: list[float] = []

    def _tally_print(pr: dict | None, pr_legs: list[dict], dec_legs: list[dict]) -> None:
        nonlocal legs_total, legs_observed, legs_missing, legs_unresolved
        if pr is None or pr["state"] == "void":
            n_legs = len(dec_legs) if dec_legs else 1
            legs_total += n_legs
            legs_missing += n_legs
            return
        if pr["state"] == "quarantined" or pr["state"] != "recorded":
            n_legs = max(len(pr_legs), len(dec_legs), 1)
            legs_total += n_legs
            legs_missing += n_legs
            return
        if not pr_legs:
            n_legs = len(dec_legs) if dec_legs else 1
            legs_total += n_legs
            legs_missing += n_legs
            return
        for leg in pr_legs:
            legs_total += 1
            if leg["close_status"] == "observed" and leg["leg_clv"] is not None:
                legs_observed += 1
                obs_clvs.append(float(leg["leg_clv"]))
            elif leg["close_status"] == "missing":
                legs_missing += 1
            else:
                legs_unresolved += 1

    seen_rfqs: set[str] = set()
    if journal is not None:
        with journal._lock:
            exec_rows = journal._c.execute(
                """
                SELECT e.execution_id, e.quote_id, q.rfq_id
                FROM executions e
                LEFT JOIN quotes q ON q.quote_id = e.quote_id
                ORDER BY e.ts ASC, e.execution_id ASC
                """
            ).fetchall()
        for er in exec_rows:
            rid = er["rfq_id"]
            if not rid:
                legs_total += 1
                legs_missing += 1
                continue
            rid_s = str(rid)
            seen_rfqs.add(rid_s)
            pr = clv_store.get_print(rid_s)
            pr_legs = clv_store.get_print_legs(rid_s)
            dec = journal.decision_for_rfq(rid_s)
            dec_legs = (dec or {}).get("legs") or []
            _tally_print(pr, pr_legs, dec_legs)

    with clv_store._lock:
        store_prints = [
            dict(r)
            for r in clv_store._conn.execute(
                """
                SELECT * FROM clv_prints
                WHERE state != 'void'
                  AND (filled = 1 OR state = 'quarantined')
                """
            ).fetchall()
        ]
    for pr in store_prints:
        rid_s = str(pr["rfq_id"])
        if rid_s in seen_rfqs:
            continue
        # Only count quarantined prints without executions if journal is None or if
        # they are filled; an unfilled quarantined print without an execution is not a fill.
        if journal is not None and int(pr.get("filled") or 0) == 0:
            continue
        if journal is None and int(pr.get("filled") or 0) == 0:
            continue
        pr_legs = clv_store.get_print_legs(rid_s)
        dec = journal.decision_for_rfq(rid_s) if journal is not None else None
        dec_legs = (dec or {}).get("legs") or []
        _tally_print(pr, pr_legs, dec_legs)

    legs_unobserved = max(0, legs_total - legs_observed)
    x = (sum(obs_clvs) / len(obs_clvs)) if obs_clvs else None

    if legs_total <= 0 or legs_observed == 0 or x is None:
        return {
            "no_data": True,
            "legs_total": legs_total,
            "legs_observed": legs_observed,
            "legs_missing": legs_missing,
            "legs_unresolved": legs_unresolved,
            "legs_unobserved": legs_unobserved,
            "missing_fraction": 1.0 if legs_total > 0 else None,
            "observed_weight": 0.0 if legs_total > 0 else None,
            "observed_mean": None,
            "assumption_label": "prespecified_missingness_assumption_not_empirical_bound",
            "z_range": [MISSING_Z_LOW, MISSING_Z_HIGH],
            "lower": MISSING_Z_LOW,
            "upper": MISSING_Z_HIGH,
            "threshold": CLV_READ_THRESHOLD,
            "bounds_cross_threshold": True,
            "sensitivity_bounds": {
                "assumption_label": "wider_sensitivity_assumption_not_empirical_bound",
                "z_range": [SENSITIVITY_Z_LOW, SENSITIVITY_Z_HIGH],
                "lower": SENSITIVITY_Z_LOW,
                "upper": SENSITIVITY_Z_HIGH,
                "bounds_cross_threshold": True,
            },
        }

    m = legs_unobserved / legs_total
    obs_weight = legs_observed / legs_total
    lower = obs_weight * x + MISSING_Z_LOW * m
    upper = obs_weight * x + MISSING_Z_HIGH * m
    crosses = (lower - 1e-12 <= CLV_READ_THRESHOLD <= upper + 1e-12)

    sens_lower = obs_weight * x + SENSITIVITY_Z_LOW * m
    sens_upper = obs_weight * x + SENSITIVITY_Z_HIGH * m
    sens_crosses = (sens_lower - 1e-12 <= CLV_READ_THRESHOLD <= sens_upper + 1e-12)

    return {
        "no_data": False,
        "legs_total": legs_total,
        "legs_observed": legs_observed,
        "legs_missing": legs_missing,
        "legs_unresolved": legs_unresolved,
        "legs_unobserved": legs_unobserved,
        "missing_fraction": round(m, 6),
        "observed_weight": round(obs_weight, 6),
        "observed_mean": round(x, 6),
        "assumption_label": "prespecified_missingness_assumption_not_empirical_bound",
        "z_range": [MISSING_Z_LOW, MISSING_Z_HIGH],
        "lower": round(lower, 6),
        "upper": round(upper, 6),
        "threshold": CLV_READ_THRESHOLD,
        "bounds_cross_threshold": crosses,
        "sensitivity_bounds": {
            "assumption_label": "wider_sensitivity_assumption_not_empirical_bound",
            "z_range": [SENSITIVITY_Z_LOW, SENSITIVITY_Z_HIGH],
            "lower": round(sens_lower, 6),
            "upper": round(sens_upper, 6),
            "bounds_cross_threshold": sens_crosses,
        },
    }


def _stratum_clv_summary(prints: list[dict], legs_by_rfq: dict[str, list[dict]]) -> dict:
    obs_clvs: list[float] = []
    legs_total = 0
    legs_missing = 0
    for p in prints:
        for leg in legs_by_rfq.get(p["rfq_id"], []):
            legs_total += 1
            if leg["close_status"] == "observed" and leg["leg_clv"] is not None:
                obs_clvs.append(float(leg["leg_clv"]))
            elif leg["close_status"] == "missing":
                legs_missing += 1
    return {
        "fills": len(prints),
        "legs_total": legs_total,
        "legs_observed": len(obs_clvs),
        "legs_missing": legs_missing,
        "pooled_leg_clv": round(sum(obs_clvs) / len(obs_clvs), 6) if obs_clvs else None,
    }


def compute_strata(clv_store: ClvStore, journal: Journal) -> dict:
    """Overlap (`10 <= minutes_out <= 60`) vs wide-only CLV, plus common-population split balance."""
    with clv_store._lock:
        prints = [
            dict(r)
            for r in clv_store._conn.execute(
                "SELECT rfq_id, minutes_out FROM clv_prints WHERE filled = 1 AND state NOT IN ('void', 'quarantined')"
            ).fetchall()
        ]
        leg_rows = [
            dict(r)
            for r in clv_store._conn.execute(
                """
                SELECT l.rfq_id, l.leg_clv, l.close_status
                FROM clv_legs l
                JOIN clv_prints p ON p.rfq_id = l.rfq_id
                WHERE p.filled = 1 AND p.state NOT IN ('void', 'quarantined')
                """
            ).fetchall()
        ]
    legs_by_rfq: dict[str, list[dict]] = defaultdict(list)
    for r in leg_rows:
        legs_by_rfq[str(r["rfq_id"])].append(r)

    overlap_prints: list[dict] = []
    wide_prints: list[dict] = []
    unknown_prints: list[dict] = []
    for p in prints:
        mo = p.get("minutes_out")
        if mo is None:
            unknown_prints.append(p)
        elif 10.0 - 1e-9 <= float(mo) <= 60.0 + 1e-9:
            overlap_prints.append(p)
        else:
            wide_prints.append(p)

    # Common pre-gate population inside control_window (9.5 <= minutes_out <= 60.5):
    # ALL recorded journal decisions regardless of action or reason.
    with journal._lock:
        dec_rows = journal._c.execute("SELECT * FROM decisions").fetchall()
        quote_rows = journal._c.execute("SELECT quote_id, rfq_id, state FROM quotes").fetchall()
        lbf_events = journal._c.execute(
            "SELECT ref, ts, payload_json FROM events WHERE kind = 's1_leg_build_failed' ORDER BY id ASC"
        ).fetchall()

    fail_event_by_rfq: dict[str, tuple[float, dict]] = {}
    for ev in lbf_events:
        if ev["ref"] is not None:
            fail_event_by_rfq[str(ev["ref"])] = (
                float(ev["ts"]),
                json.loads(ev["payload_json"] or "{}"),
            )

    quotes_by_rfq: dict[str, list[dict]] = defaultdict(list)
    for qr in quote_rows:
        quotes_by_rfq[str(qr["rfq_id"])].append(dict(qr))

    filled_quote_ids = {str(p["quote_id"]) for p in journal.positions()}

    def _empty_arm_metrics() -> dict:
        return {"decisions": 0, "candidate_selected": 0, "gate_passed": 0, "sends": 0, "fills": 0}

    def _bucket() -> dict:
        return {"control_live": _empty_arm_metrics(), "s1_stratum": _empty_arm_metrics()}

    by_fair: dict[str, dict] = defaultdict(_bucket)
    by_time: dict[str, dict] = defaultdict(_bucket)
    by_game: dict[str, dict] = defaultdict(_bucket)
    overlap_totals = _bucket()
    unknown_timing_totals = _bucket()
    leg_build_failed_decisions = 0
    leg_build_failed_unknown_timing = 0

    for r in dec_rows:
        d = Journal._decision_row(r)
        if d is None:
            continue
        rfq_id = str(d["rfq_id"])
        reason = str(d.get("reason") or "")
        is_lbf = reason == "S1_LEG_BUILD_FAILED"
        if is_lbf:
            leg_build_failed_decisions += 1

        legs = d.get("legs") or []
        starts = [float(l["game_start_ts"]) for l in legs if l.get("game_start_ts") is not None]
        ev_payload = fail_event_by_rfq[rfq_id][1] if (is_lbf and rfq_id in fail_event_by_rfq) else {}
        expected_n_legs = int(ev_payload.get("n_legs") or len(legs)) if is_lbf else len(legs)
        all_starts_known = bool(legs) and len(starts) == len(legs) and len(legs) >= expected_n_legs
        mo: float | None = None
        if all_starts_known:
            mo = (min(starts) - float(d["ts"])) / 60.0
        elif is_lbf and ev_payload.get("earliest_start") is not None:
            # Only an independently verified earliest_start (never partial leg starts or
            # a bare deadline-derived estimate) may classify a failed build's timing stratum.
            base_ts = (
                float(ev_payload["received_ts"])
                if ev_payload.get("received_ts") is not None
                else float(d["ts"])
            )
            mo = (float(ev_payload["earliest_start"]) - base_ts) / 60.0

        raw_split = cand.split_arm(rfq_id, FROZEN_CFG)
        assignment = "control_live" if raw_split == "live" else "s1_stratum"
        candidate_selected = 1 if d["action"] == cand.QUOTE else 0
        rfq_quotes = quotes_by_rfq.get(rfq_id, [])
        gate_passed = 1 if (candidate_selected and len(rfq_quotes) > 0) else 0
        sends = 1 if any(str(q["state"]) in _SENT_QUOTE_STATES for q in rfq_quotes) else 0
        fills = sum(1 for q in rfq_quotes if str(q["quote_id"]) in filled_quote_ids)

        def _bump(bkt: dict) -> None:
            m = bkt[assignment]
            m["decisions"] += 1
            m["candidate_selected"] += candidate_selected
            m["gate_passed"] += gate_passed
            m["sends"] += sends
            m["fills"] += fills

        if mo is None:
            if is_lbf:
                leg_build_failed_unknown_timing += 1
            _bump(unknown_timing_totals)
            continue

        if not control_window(mo):
            continue

        _bump(overlap_totals)

        fair = d.get("fair_no")
        if (
            fair is None
            and legs
            and all(l.get("p_cons_yes") is not None and l.get("side") for l in legs)
        ):
            stubs = [
                cand.LegInput(
                    ticker=str(l.get("ticker") or ""),
                    side=str(l.get("side")).lower(),
                    sport="nba",
                    game_key=str(l.get("game_key") or ""),
                    p_cons_yes=float(l["p_cons_yes"]),
                    source_ts=float(l.get("source_ts") or 0.0),
                    game_start_ts=float(l.get("game_start_ts") or 0.0),
                )
                for l in legs
            ]
            fair = cand.consensus_no_fair(stubs)
        if fair is None:
            f_key = "unknown"
        else:
            fb = fair_band(float(fair))
            f_key = fb if fb is not None else "out_of_band"
        _bump(by_fair[f_key])

        if mo < 10.0:
            t_key = "guard_low"
        elif mo <= 30.0:
            t_key = "10_30m"
        elif mo <= 60.0:
            t_key = "30_60m"
        else:
            t_key = "guard_high"
        _bump(by_time[t_key])

        games_list = d.get("games") or sorted({str(l["game_key"]) for l in legs if l.get("game_key")})
        for g in games_list:
            _bump(by_game[str(g)])

    def _fmt_balance_entry(counts: dict) -> dict:
        c_live = counts["control_live"]["decisions"]
        s1_str = counts["s1_stratum"]["decisions"]
        tot = c_live + s1_str
        return {
            "control_live": dict(counts["control_live"]),
            "s1_stratum": dict(counts["s1_stratum"]),
            "total_decisions": tot,
            "s1_stratum_rate": round(s1_str / tot, 4) if tot > 0 else None,
        }

    def _fmt_balance(mapping: dict[str, dict]) -> dict[str, dict]:
        return {k: _fmt_balance_entry(v) for k, v in sorted(mapping.items())}

    return {
        "overlap": _stratum_clv_summary(overlap_prints, legs_by_rfq),
        "wide_only": _stratum_clv_summary(wide_prints, legs_by_rfq),
        "unknown_minutes_out": _stratum_clv_summary(unknown_prints, legs_by_rfq),
        "leg_build_failed_decisions": leg_build_failed_decisions,
        "leg_build_failed_unknown_timing": leg_build_failed_unknown_timing,
        "overlap_split_balance": {
            "population": "all_decisions_in_control_window",
            "total": _fmt_balance_entry(overlap_totals),
            "unknown_timing": _fmt_balance_entry(unknown_timing_totals),
            "by_fair": _fmt_balance(by_fair),
            "by_time": _fmt_balance(by_time),
            "by_game": _fmt_balance(by_game),
        },
    }


def compute_start_lock(journal: Journal, now: float) -> dict:
    """Compute the $2 start-lock interval (unlocks ONLY on an actual `position_reconciled`
    event for a settled position) and count lock-window rejections and counterfactuals.
    """
    with journal._lock:
        first_dec = journal._c.execute("SELECT MIN(ts) AS m FROM decisions").fetchone()["m"]
        first_ev = journal._c.execute("SELECT MIN(ts) AS m FROM events").fetchone()["m"]
        reconciled_evs = journal._c.execute(
            "SELECT ref, ts FROM events WHERE kind = 'position_reconciled' ORDER BY ts ASC"
        ).fetchall()
        rej_rows = journal._c.execute(
            "SELECT ts, ref, payload_json FROM events WHERE kind = 'quote_gate_rejected' ORDER BY ts ASC"
        ).fetchall()
        dec_rows = journal._c.execute(
            "SELECT rfq_id, ts, action FROM decisions"
        ).fetchall()

    candidates_start = [float(x) for x in (first_dec, first_ev) if x is not None]
    start_ts = min(candidates_start) if candidates_start else None

    settled_positions = journal.positions(state="settled")
    rec_ev_by_pos = {str(r["ref"]): float(r["ts"]) for r in reconciled_evs if r["ref"] is not None}
    unlock_candidates = [
        rec_ev_by_pos[str(p["position_id"])]
        for p in settled_positions
        if str(p["position_id"]) in rec_ev_by_pos
    ]
    unlock_ts: float | None = min(unlock_candidates) if unlock_candidates else None

    campaign_end = min(float(now), QUOTES_STOP_TS)
    unlocked = unlock_ts is not None
    end_ts = unlock_ts if unlocked else campaign_end
    if start_ts is not None and end_ts < start_ts:
        end_ts = start_ts

    rej_count = 0
    rej_rfq_ids: set[str] = set()
    missing_join_key = False
    if start_ts is not None:
        for r in rej_rows:
            ts = float(r["ts"])
            if ts < start_ts - 1e-9 or ts > end_ts + 1e-9:
                continue
            payload = json.loads(r["payload_json"] or "{}")
            if payload.get("reason") == "REJ_CONCURRENT_CAP":
                rej_count += 1
                rfq_ref = r["ref"] if r["ref"] is not None else payload.get("rfq_id")
                if rfq_ref:
                    rej_rfq_ids.add(str(rfq_ref))
                else:
                    missing_join_key = True

    if missing_join_key:
        eligible_counterfactuals: int | None = None
        counterfactual_note: str | None = (
            "one or more REJ_CONCURRENT_CAP events in lock window lack an rfq_id join key"
        )
    elif start_ts is None:
        eligible_counterfactuals = 0
        counterfactual_note = None
    else:
        eligible_counterfactuals = 0
        for dr in dec_rows:
            dts = float(dr["ts"])
            if dts < start_ts - 1e-9 or dts > end_ts + 1e-9:
                continue
            if dr["action"] == cand.QUOTE and str(dr["rfq_id"]) in rej_rfq_ids:
                eligible_counterfactuals += 1
        counterfactual_note = None

    return {
        "unlocked": unlocked,
        "start_ts": start_ts,
        "end_ts": end_ts if start_ts is not None else None,
        "duration_sec": round(end_ts - start_ts, 4) if start_ts is not None else 0.0,
        "gate_rejections_during_lock": rej_count,
        "rej_concurrent_cap_count": rej_count,
        "eligible_counterfactuals": eligible_counterfactuals,
        "eligible_counterfactuals_note": counterfactual_note,
    }


def _funnel_stage_counts(funnel_store) -> tuple[int, int, dict]:
    """Read `(received, admission, health)` from a `FunnelStore` (or `FunnelWriter`)."""
    store = getattr(funnel_store, "_store", funnel_store)
    with store._lock:
        rfq_rows = int(store._conn.execute("SELECT COUNT(*) FROM funnel_rfqs").fetchone()[0])
        class_n = int(
            store._conn.execute("SELECT COALESCE(SUM(n), 0) FROM funnel_class_counts").fetchone()[0]
        )
        min_row = store._conn.execute(
            "SELECT COALESCE(SUM(non_nba_count), 0), COALESCE(SUM(unparsed_count), 0) FROM funnel_minutes"
        ).fetchone()
        metric_rows = store._conn.execute("SELECT payload_json FROM runner_metrics").fetchall()

    non_nba = int(min_row[0]) if min_row is not None else 0
    unparsed = int(min_row[1]) if min_row is not None else 0
    excluded_same_game = 0
    excluded_timing_dead = 0
    expired_shed_sum = 0
    has_expired_shed = False
    overflow_sum = 0
    has_overflow = False

    for mr in metric_rows:
        payload = json.loads(mr["payload_json"] or "{}")
        excluded_same_game += int(payload.get("excluded_same_game", 0) or 0)
        excluded_timing_dead += int(payload.get("excluded_timing_dead", 0) or 0)
        if "expired_shed" in payload and payload["expired_shed"] is not None:
            has_expired_shed = True
            expired_shed_sum += int(payload["expired_shed"])
        for drop_key in ("queue_overflow_dropped", "overflow_dropped", "ws_dropped", "dropped"):
            if drop_key in payload and payload[drop_key] is not None:
                has_overflow = True
                overflow_sum += int(payload[drop_key])
                break

    expired_shed: int | str = expired_shed_sum if has_expired_shed else "unknown"
    queue_overflow_dropped: int | str = overflow_sum if has_overflow else "unknown"
    if hasattr(funnel_store, "dropped_ops"):
        writer_dropped_ops: int | str = int(funnel_store.dropped_ops)
    elif hasattr(funnel_store, "writer_dropped_ops"):
        writer_dropped_ops = int(funnel_store.writer_dropped_ops)
    else:
        writer_dropped_ops = "unknown"

    writer_healthy = bool(getattr(funnel_store, "healthy", True))
    health = {
        "expired_shed": expired_shed,
        "queue_overflow_dropped": queue_overflow_dropped,
        "writer_dropped_ops": writer_dropped_ops,
        "writer_healthy": writer_healthy,
    }
    admission_count = rfq_rows + class_n
    received_count = admission_count + non_nba + unparsed + excluded_same_game + excluded_timing_dead
    return received_count, admission_count, health


def compute_denominators(
    journal: Journal,
    *,
    funnel_store=None,
    clv_store: ClvStore | None = None,
) -> dict:
    """Responses by band, gate-rejection tally, stage denominators, funnel health, and cap/stop counts."""
    with journal._lock:
        dec_rows = journal._c.execute(
            "SELECT action, reason, band, COUNT(*) AS n FROM decisions GROUP BY action, reason, band"
        ).fetchall()
        quote_rows = journal._c.execute(
            "SELECT band, state, COUNT(*) AS n FROM quotes GROUP BY band, state"
        ).fetchall()
        rej_rows = journal._c.execute(
            "SELECT payload_json FROM events WHERE kind = 'quote_gate_rejected'"
        ).fetchall()
        kill_count = int(
            journal._c.execute(
                "SELECT COUNT(*) FROM events WHERE kind = 'kill_tripped'"
            ).fetchone()[0]
        )
        fills_count = int(
            journal._c.execute("SELECT COUNT(*) FROM positions").fetchone()[0]
        )

    decisions_total = 0
    decisions_by_reason: dict[str, int] = defaultdict(int)
    quote_decisions_by_band: dict[str, int] = defaultdict(int)
    s1_gate_abstentions: dict[str, int] = defaultdict(int)
    for r in dec_rows:
        n = int(r["n"])
        decisions_total += n
        reason = str(r["reason"])
        decisions_by_reason[reason] += n
        if r["action"] == cand.QUOTE and r["band"]:
            quote_decisions_by_band[str(r["band"])] += n
        if reason.startswith("S1_"):
            s1_gate_abstentions[reason] += n

    responses_by_band: dict[str, int] = defaultdict(int)
    quotes_by_state: dict[str, int] = defaultdict(int)
    sends_total = 0
    for r in quote_rows:
        n = int(r["n"])
        st = str(r["state"])
        quotes_by_state[st] += n
        if st in _SENT_QUOTE_STATES:
            sends_total += n
            if r["band"]:
                responses_by_band[str(r["band"])] += n

    gate_rejections: dict[str, int] = defaultdict(int)
    for r in rej_rows:
        payload = json.loads(r["payload_json"] or "{}")
        why = str(payload.get("reason") or "unknown")
        gate_rejections[why] += 1

    if funnel_store is not None:
        received_val, admission_val, f_health = _funnel_stage_counts(funnel_store)
        funnel_source = "funnel_store"
        funnel_health = {
            "expired_shed": f_health["expired_shed"],
            "queue_overflow_dropped": f_health["queue_overflow_dropped"],
            "writer_dropped_ops": f_health["writer_dropped_ops"],
        }
        loss_counters = dict(funnel_health)
        stage_complete = (
            f_health["writer_healthy"]
            and isinstance(f_health["expired_shed"], int)
            and f_health["expired_shed"] == 0
            and isinstance(f_health["queue_overflow_dropped"], int)
            and f_health["queue_overflow_dropped"] == 0
            and isinstance(f_health["writer_dropped_ops"], int)
            and f_health["writer_dropped_ops"] == 0
        )
    else:
        received_val, admission_val = "unknown", "unknown"
        funnel_source = "funnel_unavailable"
        funnel_health = {
            "expired_shed": "unknown",
            "queue_overflow_dropped": "unknown",
            "writer_dropped_ops": "unknown",
        }
        loss_counters = dict(funnel_health)
        stage_complete = False

    stages = {
        "received": {
            "count": received_val,
            "source": funnel_source,
            "loss_counters": dict(loss_counters),
            "complete": stage_complete,
        },
        "admission": {
            "count": admission_val,
            "source": funnel_source,
            "loss_counters": dict(loss_counters),
            "complete": stage_complete,
        },
        "decisions": {"count": decisions_total, "source": "journal"},
        "gate_rejections": {"count": sum(gate_rejections.values()), "source": "journal"},
        "sends": {"count": sends_total, "source": "journal"},
        "fills": {"count": fills_count, "source": "journal"},
    }

    cap_stop_counts = {
        "gate_rejections": dict(sorted(gate_rejections.items())),
        "s1_gate_abstentions": dict(sorted(s1_gate_abstentions.items())),
        "kills_tripped": kill_count,
    }
    if clv_store is not None:
        acct = clv_store.fills_accounting()
        prints_quarantined: int | None = acct["prints_quarantined"]
        legs_quarantined: int | None = acct["legs_quarantined"]
    else:
        prints_quarantined = None
        legs_quarantined = None

    return {
        "stages": stages,
        "funnel_health": funnel_health,
        "decisions_total": decisions_total,
        "quote_decisions_by_band": dict(sorted(quote_decisions_by_band.items())),
        "responses_by_band": dict(sorted(responses_by_band.items())),
        "quotes_by_state": dict(sorted(quotes_by_state.items())),
        "decisions_by_reason": dict(sorted(decisions_by_reason.items())),
        "gate_rejections_by_reason": dict(sorted(gate_rejections.items())),
        "cap_stop_exposure": cap_stop_counts,
        "prints_quarantined": prints_quarantined,
        "legs_quarantined": legs_quarantined,
    }


def _count_cap_breach_kills(journal: Journal) -> int:
    with journal._lock:
        rows = journal._c.execute(
            "SELECT payload_json FROM events WHERE kind = 'kill_tripped'"
        ).fetchall()
    count = 0
    for r in rows:
        payload = json.loads(r["payload_json"] or "{}")
        reason = str(payload.get("reason") or "").lower()
        if "cap breach" in reason:
            count += 1
    return count


def _count_missed_confirm_penalties(journal: Journal) -> int:
    with journal._lock:
        kill_rows = journal._c.execute(
            "SELECT payload_json FROM events WHERE kind = 'kill_tripped'"
        ).fetchall()
        ll_rows = journal._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's1_last_look'"
        ).fetchall()
    count = 0
    for r in kill_rows:
        payload = json.loads(r["payload_json"] or "{}")
        reason = str(payload.get("reason") or "").lower()
        if "missed confirmation" in reason:
            count += 1
    for r in ll_rows:
        payload = json.loads(r["payload_json"] or "{}")
        if payload.get("outcome") == "decline" and payload.get("reason") == "confirm_deadline_exceeded":
            count += 1
    return count


def _integrity_check(
    journal: Journal,
    clv_store: ClvStore | None,
    denominators: dict | None,
    as_of: float,
    venue_reconciliation: dict | None = None,
) -> tuple[str, dict]:
    unresolved_quotes = len(journal.quotes_in((Q_SEND_UNCERTAIN, Q_CANCEL_PENDING)))
    with journal._lock:
        dup_row = journal._c.execute(
            "SELECT COUNT(*) FROM (SELECT rfq_id FROM decisions GROUP BY rfq_id HAVING COUNT(*) > 1)"
        ).fetchone()
        journal_exec_count = int(
            journal._c.execute("SELECT COUNT(*) FROM executions").fetchone()[0]
        )
        journal_cash_net = float(
            journal._c.execute("SELECT COALESCE(SUM(amount), 0.0) FROM cash_events").fetchone()[0]
        )
    duplicate_decisions = int(dup_row[0]) if dup_row is not None else 0

    quarantined_prints = 0
    unreconciled_past_deadline = 0
    within_reconciliation_deadline = 0
    if clv_store is not None:
        with clv_store._lock:
            quarantined_prints = int(
                clv_store._conn.execute(
                    "SELECT COUNT(*) FROM clv_prints WHERE state = 'quarantined'"
                ).fetchone()[0]
            )
        for q in journal.quotes_in(tuple(_SENT_QUOTE_STATES)):
            pr = clv_store.get_print(str(q["rfq_id"]))
            if pr is not None and pr["state"] == "quarantined":
                continue
            if pr is None or pr["state"] != "recorded":
                if (as_of - float(q["created_ts"])) > CLV_MISSING_PRINT_AGE_S:
                    unreconciled_past_deadline += 1
                else:
                    within_reconciliation_deadline += 1

    stages = (denominators or {}).get("stages") or {}
    rec_stage = stages.get("received") or {}
    adm_stage = stages.get("admission") or {}
    funnel_health = (denominators or {}).get("funnel_health") or {}
    funnel_available = (
        denominators is not None
        and rec_stage.get("source") != "funnel_unavailable"
    )
    loss_keys = ("expired_shed", "queue_overflow_dropped", "writer_dropped_ops")
    funnel_counters_known = (
        denominators is not None
        and all(isinstance(funnel_health.get(k), int) for k in loss_keys)
    )
    funnel_stages_complete = (
        rec_stage.get("complete") is True
        and adm_stage.get("complete") is True
    )
    writer_dropped = funnel_health.get("writer_dropped_ops")
    writer_drops_nonzero = isinstance(writer_dropped, int) and writer_dropped > 0

    venue_exec_val = None
    venue_cash_val = None
    if venue_reconciliation is not None:
        raw_exec = (
            venue_reconciliation["execution_count"]
            if "execution_count" in venue_reconciliation
            else venue_reconciliation.get("venue_execution_count")
        )
        raw_cash = (
            venue_reconciliation["cash_net"]
            if "cash_net" in venue_reconciliation
            else venue_reconciliation.get("venue_cash_net")
        )
        if raw_exec is not None and raw_cash is not None:
            venue_exec_val = int(raw_exec)
            venue_cash_val = float(raw_cash)

    if venue_exec_val is None or venue_cash_val is None:
        venue_reconciled: bool | None = None
        venue_reconciliation_status = "unavailable"
        exec_discrepancy = None
        cash_discrepancy = None
    else:
        exec_discrepancy = venue_exec_val - journal_exec_count
        cash_discrepancy = round(venue_cash_val - journal_cash_net, 6)
        venue_reconciled = (exec_discrepancy == 0) and (abs(cash_discrepancy) <= 1e-6)
        venue_reconciliation_status = "matched" if venue_reconciled else "discrepancy"

    reasons: list[str] = []
    if quarantined_prints > 0:
        reasons.append("quarantined_prints")
    if unresolved_quotes > 0:
        reasons.append("unresolved_quotes")
    if unreconciled_past_deadline > 0:
        reasons.append("unreconciled_past_deadline")
    if duplicate_decisions > 0:
        reasons.append("duplicate_decisions")
    if venue_reconciled is False:
        reasons.append("venue_reconciliation_discrepancy")

    if reasons:
        verdict = "not_met"
    else:
        if venue_reconciled is None:
            reasons.append("venue_reconciliation_unavailable")
        if clv_store is None:
            reasons.append("clv_store_unavailable")
        if within_reconciliation_deadline > 0:
            reasons.append("within_reconciliation_deadline")
        if not funnel_available:
            reasons.append("funnel_unavailable")
        if not funnel_counters_known:
            reasons.append("funnel_counters_unknown")
        if not funnel_stages_complete:
            reasons.append("funnel_stages_incomplete")
        if writer_drops_nonzero:
            reasons.append("writer_dropped_ops")
        verdict = "inconclusive" if reasons else "met"

    details = {
        "reason": reasons[0] if reasons else None,
        "reasons": reasons,
        "quarantined_prints": quarantined_prints,
        "unresolved_quotes": unresolved_quotes,
        "unreconciled_past_deadline": unreconciled_past_deadline,
        "within_reconciliation_deadline": within_reconciliation_deadline,
        "duplicate_decisions": duplicate_decisions,
        "funnel_available": funnel_available,
        "funnel_counters_known": funnel_counters_known,
        "funnel_stages_complete": funnel_stages_complete,
        "writer_dropped_ops": writer_dropped if denominators is not None else "unknown",
        "venue_reconciliation_status": venue_reconciliation_status,
        "venue_execution_count": venue_exec_val,
        "journal_execution_count": journal_exec_count,
        "execution_count_discrepancy": exec_discrepancy,
        "venue_cash_net": venue_cash_val,
        "journal_cash_net": round(journal_cash_net, 6),
        "cash_net_discrepancy": cash_discrepancy,
    }
    return verdict, details


def compute_verdicts(
    *,
    settlement: dict,
    settlement_uncertainty: dict,
    largest_game_pnl: dict,
    missingness_bounds: dict,
    journal: Journal,
    clustered_uncertainty: dict | None = None,
    denominators: dict | None = None,
    clv_store: ClvStore | None = None,
    as_of: float | None = None,
    venue_reconciliation: dict | None = None,
) -> dict:
    """Apply the prespecified descriptive verdict rules (Amendment 1 + Round 4)."""
    now_ts = time.time() if as_of is None else float(as_of)

    # 1. Volume / fillability
    settled_fills = int(settlement["n_settled"])
    distinct_dates = int(settlement["distinct_slate_dates"])
    if denominators is not None:
        responses = int(denominators["stages"]["sends"]["count"])
        fills_total = int(denominators["stages"]["fills"]["count"])
    else:
        responses = len(journal.quotes_in(tuple(_SENT_QUOTE_STATES)))
        fills_total = len(journal.positions())
    fill_rate = round(fills_total / responses, 6) if responses > 0 else None

    if settled_fills < VOLUME_NOT_MET_FILLS or (
        fill_rate is not None and fill_rate < FILL_RATE_DEAD_THRESHOLD - 1e-12
    ):
        volume_verdict = "not_met"
        operationally_dead = True
    elif settled_fills >= VOLUME_MET_FILLS and distinct_dates >= VOLUME_MET_DATES:
        volume_verdict = "met"
        operationally_dead = False
    else:
        volume_verdict = "inconclusive"
        operationally_dead = False

    # 2a. CLV check (combined missingness bounds + clustered CR1 CI)
    mb_ok = (
        not missingness_bounds.get("no_data")
        and missingness_bounds.get("lower") is not None
        and missingness_bounds.get("upper") is not None
    )
    cu_ci = clustered_uncertainty.get("ci_95_cr1") if clustered_uncertainty else None
    cu_g = int(clustered_uncertainty.get("n_clusters") or 0) if clustered_uncertainty else 0
    cu_low_g = bool(clustered_uncertainty.get("low_cluster_count", True)) if clustered_uncertainty else True
    cu_estimable = (
        cu_ci is not None
        and len(cu_ci) == 2
        and cu_g >= LOW_CLUSTER_THRESHOLD
        and not cu_low_g
    )
    if (
        mb_ok
        and cu_estimable
        and float(missingness_bounds["lower"]) >= CLV_READ_THRESHOLD - 1e-12
        and float(cu_ci[0]) >= CLV_READ_THRESHOLD - 1e-12
    ):
        clv_verdict = "met"
    elif (
        mb_ok
        and cu_estimable
        and float(missingness_bounds["upper"]) < CLV_READ_THRESHOLD - 1e-12
        and float(cu_ci[1]) < CLV_READ_THRESHOLD - 1e-12
    ):
        clv_verdict = "not_met"
    else:
        clv_verdict = "inconclusive"

    # 2b. Settlement check (enforces full settlement completeness incl. missing positions)
    s_mean = settlement.get("mean_settle_minus_fair")
    s_ci = settlement_uncertainty.get("ci_95_cr1")
    s_low_g = bool(settlement_uncertainty.get("low_cluster_count"))
    n_pos_total = int(settlement.get("n_positions_total") or 0)
    n_missing_pos = int(settlement.get("n_filled_prints_without_position") or 0)
    comp_ratio = settlement.get("completeness_ratio")
    incomplete_settlement = (
        (n_pos_total + n_missing_pos) > 0
        and (comp_ratio is None or float(comp_ratio) < 1.0 - 1e-12)
    )
    if incomplete_settlement or s_mean is None or s_ci is None or s_low_g:
        settlement_verdict = "inconclusive"
    elif float(s_mean) > 0.0 and float(s_ci[0]) > CLV_READ_THRESHOLD:
        settlement_verdict = "met"
    elif float(s_mean) <= 0.0 and float(s_ci[1]) <= 0.0:
        settlement_verdict = "not_met"
    else:
        settlement_verdict = "inconclusive"

    precision_convention_note = (
        "settlement_check='met' requires mean_settle_minus_fair > 0 and CR1 95% CI "
        "lower bound > -0.005 (with complete settlement and G >= 5); the CI lower bound "
        "may be below zero — that is the prespecified precision convention, not evidence "
        "that the lower bound is positive"
    )
    point_criterion_met = (float(s_mean) > 0.0) if s_mean is not None else None
    interval_lower_positive = (
        (float(s_ci[0]) > 0.0) if (s_ci is not None and len(s_ci) == 2) else None
    )

    # 3. Safety (cap breaches + largest-game <= 35% + completeness gate;
    #    missed_confirm_penalties is an internal proxy and never contributes a
    #    met/not_met venue-penalty verdict).
    cap_breach_kills = _count_cap_breach_kills(journal)
    missed_confirm_penalties = _count_missed_confirm_penalties(journal)
    lg_ratio = largest_game_pnl.get("ratio")
    missing_cf = int(largest_game_pnl.get("missing_cashflow_positions") or 0)
    if (
        cap_breach_kills > 0
        or (lg_ratio is not None and float(lg_ratio) > LARGEST_GAME_CEILING + 1e-9)
    ):
        safety_verdict = "not_met"
    elif (
        lg_ratio is None
        or largest_game_pnl.get("criterion_status") == "undefined_inconclusive"
        or missing_cf > 0
        or n_pos_total == 0
        or incomplete_settlement
        or comp_ratio is None
        or float(comp_ratio) < 1.0 - 1e-12
    ):
        safety_verdict = "inconclusive"
    else:
        safety_verdict = "met"

    # 4. Integrity
    integrity_verdict, integrity_details = _integrity_check(
        journal,
        clv_store,
        denominators,
        now_ts,
        venue_reconciliation=venue_reconciliation,
    )

    return {
        "volume_fillability": volume_verdict,
        "operationally_dead": operationally_dead,
        "fill_rate": fill_rate,
        "clv_check": clv_verdict,
        "settlement_check": settlement_verdict,
        "settlement_point_criterion_met": point_criterion_met,
        "settlement_ci_95_cr1": s_ci,
        "settlement_precision_convention": precision_convention_note,
        "settlement_details": {
            "verdict": settlement_verdict,
            "point_criterion": "mean_settle_minus_fair > 0",
            "point_criterion_met": point_criterion_met,
            "interval_ci_95_cr1": s_ci,
            "interval_lower_positive": interval_lower_positive,
            "precision_convention": precision_convention_note,
        },
        "safety": safety_verdict,
        "cap_breach_kill_count": cap_breach_kills,
        "missed_confirm_penalties": missed_confirm_penalties,
        "missed_confirm_penalties_is_proxy": True,
        "missed_confirm_proxy_note": (
            "our-record internal proxy only (kill_tripped/confirm_deadline_exceeded); "
            "not a measured venue penalty"
        ),
        "missed_confirm_venue_penalty_criterion": "inconclusive",
        "missed_confirm_details": {
            "verdict": "inconclusive",
            "proxy_count": missed_confirm_penalties,
            "is_proxy": True,
            "reason": "venue_penalty_measurement_unavailable",
        },
        "integrity": integrity_verdict,
        "integrity_reason": integrity_details["reason"],
        "integrity_details": integrity_details,
        "overall": {
            "read_type": "descriptive",
            "volume_fillability": volume_verdict,
            "clv_check": clv_verdict,
            "settlement_check": settlement_verdict,
            "safety": safety_verdict,
            "missed_confirm_venue_penalty_criterion": "inconclusive",
            "integrity": integrity_verdict,
        },
    }


def build_read(
    clv_store: ClvStore,
    journal: Journal,
    now: float | None = None,
    *,
    funnel_store=None,
    venue_reconciliation: dict | None = None,
) -> dict:
    """Assemble the complete JSON-serializable January 20 descriptive read."""
    as_of = time.time() if now is None else float(now)
    settlement = compute_settlement_stat(clv_store, journal)
    settlement_uncertainty = compute_settlement_uncertainty(clv_store, journal)
    largest_game_pnl = compute_largest_game_pnl(journal)
    clv = compute_clv_stats(clv_store)
    clustered_uncertainty = compute_clustered_uncertainty(clv_store)
    missingness_bounds = compute_missingness_bounds(clv_store, journal=journal)
    strata = compute_strata(clv_store, journal)
    start_lock = compute_start_lock(journal, as_of)
    denominators = compute_denominators(
        journal, funnel_store=funnel_store, clv_store=clv_store
    )
    verdicts = compute_verdicts(
        settlement=settlement,
        settlement_uncertainty=settlement_uncertainty,
        largest_game_pnl=largest_game_pnl,
        missingness_bounds=missingness_bounds,
        journal=journal,
        clustered_uncertainty=clustered_uncertainty,
        denominators=denominators,
        clv_store=clv_store,
        as_of=as_of,
        venue_reconciliation=venue_reconciliation,
    )
    return {
        "meta": {
            "as_of_ts": round(as_of, 4),
            "quotes_stop_ts": QUOTES_STOP_TS,
            "clv_read_threshold": CLV_READ_THRESHOLD,
            "largest_game_ceiling": LARGEST_GAME_CEILING,
            "estimand": (
                "Amendment 1 (Dec 25, 2026): descriptive read over wide window (60-840m) "
                "plus recorded-control stratum inside overlap (10-60m)"
            ),
        },
        "settlement": settlement,
        "settlement_uncertainty": settlement_uncertainty,
        "largest_game_pnl": largest_game_pnl,
        "clv": clv,
        "clustered_uncertainty": clustered_uncertainty,
        "missingness_bounds": missingness_bounds,
        "strata": strata,
        "start_lock": start_lock,
        "denominators": denominators,
        "verdicts": verdicts,
    }


compute_read = build_read
