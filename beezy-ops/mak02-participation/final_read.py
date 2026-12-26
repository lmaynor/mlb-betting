"""
mak02-participation/final_read.py -- mechanized Jan 20 read (Astra Dec 23, 2026 spec).

Strictly read-only against the campaign journal, funnel store, and availability store
(all opened via SQLite URI `mode=ro`). To run `risk.RiskGate.audit_caps()`, the journal
is copied via `sqlite3.Connection.backup()` into a temporary directory so the live
journal is never modified.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sqlite3
import statistics
import sys
import tempfile
import time
import urllib.parse
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import candidate as cand                                          # noqa: E402
from journal import (                                             # noqa: E402
    Journal,
    QUOTE_RESERVED_STATES,
    Q_ACCEPTED,
    Q_ACKED,
    Q_CONFIRMED,
    Q_EXECUTED,
    Q_SEND_UNCERTAIN,
    Q_SENT,
)
from risk import RiskConfig, RiskGate                             # noqa: E402
from runner import fetch_espn_json                                # noqa: E402
import settlement                                                 # noqa: E402

ET = ZoneInfo("America/New_York")
DEFAULT_STATE_DIR = os.path.expanduser("~/workspace/beezy/mak02-participation")
ESPN_SCOREBOARD_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={date}"
)
ARMED_STATES = frozenset({"armed_healthy", "restarted_ok", "hung_restarted"})
MAX_SAMPLE_GAP_SEC = 600.0
MIN_PRIMARY_CONTRACTS_FOR_STOP = 77
AVAILABILITY_TARGET_PCT = 95.0

# One-sided 95% Student's t critical values (equivalently two-sided 90%).
_T_95_TABLE: dict[int, float] = {
    1: 6.313752, 2: 2.919986, 3: 2.353363, 4: 2.131847, 5: 2.015048,
    6: 1.943180, 7: 1.894579, 8: 1.859548, 9: 1.833113, 10: 1.812461,
    11: 1.795885, 12: 1.782288, 13: 1.770933, 14: 1.761310, 15: 1.753050,
    16: 1.745884, 17: 1.739607, 18: 1.734064, 19: 1.729133, 20: 1.724718,
    21: 1.720743, 22: 1.717144, 23: 1.713872, 24: 1.710882, 25: 1.708141,
    26: 1.705618, 27: 1.703288, 28: 1.701131, 29: 1.699127, 30: 1.697261,
    40: 1.683851, 60: 1.670649, 120: 1.657651,
}
_Z_95 = 1.644854

_TEAM_ALIASES = {
    "GS": "GSW", "GSW": "GSW",
    "NO": "NOP", "NOP": "NOP",
    "NY": "NYK", "NYK": "NYK",
    "SA": "SAS", "SAS": "SAS",
    "UTAH": "UTA", "UTA": "UTA",
    "WSH": "WAS", "WAS": "WAS",
}

_MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

_WINNER_RE = re.compile(
    r"^KXNBAGAME-(\d{2})([A-Z]{3})(\d{2})([A-Z]{4,8})-([A-Z]{2,4})$"
)
_TOTAL_RE = re.compile(
    r"^KXNBATOTAL-(\d{2})([A-Z]{3})(\d{2})([A-Z]{4,8})-(\d+(?:\.\d+)?)$"
)


def t_crit_95_one_sided(df: int) -> float:
    """One-sided 95% Student's t critical value for degrees of freedom `df >= 1`."""
    if df <= 0:
        raise ValueError(f"df must be >= 1, got {df}")
    if df in _T_95_TABLE:
        return _T_95_TABLE[df]
    if df > 120:
        inv = 1.0 / df
        return _Z_95 + inv * 120.0 * (_T_95_TABLE[120] - _Z_95)
    keys = sorted(_T_95_TABLE)
    for lo, hi in zip(keys, keys[1:]):
        if lo < df < hi:
            # Linear interpolation in 1/df.
            frac = (1.0 / df - 1.0 / lo) / (1.0 / hi - 1.0 / lo)
            return _T_95_TABLE[lo] + frac * (_T_95_TABLE[hi] - _T_95_TABLE[lo])
    return _Z_95


def open_sqlite_ro(path: str) -> sqlite3.Connection:
    """Open an existing SQLite database strictly read-only via URI mode=ro."""
    abs_path = os.path.abspath(os.path.expanduser(path))
    quoted = urllib.parse.quote(abs_path, safe="/")
    conn = sqlite3.connect(f"file:{quoted}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _pct(num: float | int | None, den: float | int | None) -> float | None:
    if num is None or den is None or den <= 0:
        return None
    return round(100.0 * float(num) / float(den), 2)


def _mean_or_none(vals: list[float]) -> float | None:
    if not vals:
        return None
    return round(sum(vals) / len(vals), 6)


def _merge_intervals(intervals: list[tuple[float, float]]) -> list[tuple[float, float]]:
    clean = sorted((float(a), float(b)) for a, b in intervals if b > a)
    if not clean:
        return []
    merged: list[tuple[float, float]] = [clean[0]]
    for a, b in clean[1:]:
        pa, pb = merged[-1]
        if a <= pb:
            merged[-1] = (pa, max(pb, b))
        else:
            merged.append((a, b))
    return merged


def _overlap_intervals(
    a: float,
    b: float,
    merged: list[tuple[float, float]],
) -> list[tuple[float, float]]:
    if b <= a or not merged:
        return []
    out: list[tuple[float, float]] = []
    for s, e in merged:
        if e <= a:
            continue
        if s >= b:
            break
        lo = max(a, s)
        hi = min(b, e)
        if hi > lo:
            out.append((lo, hi))
    return out


def _overlap_length(a: float, b: float, merged: list[tuple[float, float]]) -> float:
    return sum(hi - lo for lo, hi in _overlap_intervals(a, b, merged))


# ---- 1. Availability ------------------------------------------------------------
def compute_availability(
    avail_path: str | None,
    *,
    start_ts: float | None,
    end_ts: float,
) -> dict:
    if not avail_path or not os.path.exists(avail_path):
        return {
            "eligible_minutes": 0.0,
            "unobserved_eligible_minutes": 0.0,
            "armed_minutes": 0.0,
            "unknown_minutes": 0.0,
            "known_eligible_minutes": 0.0,
            "availability_pct": None,
            "target_pct": AVAILABILITY_TARGET_PCT,
            "outages": [],
            "period_start_ts": start_ts,
            "period_end_ts": end_ts,
            "note": "availability store missing",
        }

    conn = open_sqlite_ro(avail_path)
    try:
        win_rows = conn.execute(
            "SELECT window_start_ts, window_end_ts FROM eligible_windows ORDER BY window_start_ts"
        ).fetchall()
        sample_rows = conn.execute(
            "SELECT ts, state FROM samples ORDER BY ts ASC, id ASC"
        ).fetchall()
    finally:
        conn.close()

    clipped: list[tuple[float, float]] = []
    for r in win_rows:
        ws = float(r["window_start_ts"])
        we = float(r["window_end_ts"])
        if start_ts is not None:
            ws = max(ws, start_ts)
        we = min(we, end_ts)
        if we > ws:
            clipped.append((ws, we))
    merged = _merge_intervals(clipped)
    eligible_sec = sum(e - s for s, e in merged)
    eligible_min = round(eligible_sec / 60.0, 4)

    if len(sample_rows) < 2:
        return {
            "eligible_minutes": eligible_min,
            "unobserved_eligible_minutes": eligible_min,
            "armed_minutes": 0.0,
            "unknown_minutes": 0.0,
            "known_eligible_minutes": 0.0,
            "availability_pct": None,
            "target_pct": AVAILABILITY_TARGET_PCT,
            "outages": [],
            "samples_count": len(sample_rows),
            "period_start_ts": start_ts,
            "period_end_ts": end_ts,
            "note": "fewer than 2 availability samples; observed span empty",
        }

    span_start_ts = float(sample_rows[0]["ts"])
    span_end_ts = float(sample_rows[-1]["ts"])
    span_merged = _overlap_intervals(span_start_ts, span_end_ts, merged)
    eligible_in_span_sec = sum(e - s for s, e in span_merged)
    unobserved_sec = max(0.0, eligible_sec - eligible_in_span_sec)

    armed_sec = 0.0
    unknown_sec = 0.0
    outage_pieces: list[tuple[float, float, str]] = []

    for i in range(len(sample_rows) - 1):
        t0 = float(sample_rows[i]["ts"])
        t1 = float(sample_rows[i + 1]["ts"])
        state0 = str(sample_rows[i]["state"])
        if t1 <= t0:
            continue
        ov_spans = _overlap_intervals(t0, t1, span_merged)
        if not ov_spans:
            continue
        ov_len = sum(hi - lo for lo, hi in ov_spans)
        if (t1 - t0) > MAX_SAMPLE_GAP_SEC:
            unknown_sec += ov_len
        elif state0 in ARMED_STATES:
            armed_sec += ov_len
        else:
            for lo, hi in ov_spans:
                outage_pieces.append((lo, hi, state0))

    # Merge contiguous/overlapping outage pieces into maximal spans.
    outages: list[dict] = []
    for lo, hi, st in sorted(outage_pieces, key=lambda x: (x[0], x[1])):
        if outages and lo <= outages[-1]["end_ts"] + 1e-9:
            outages[-1]["end_ts"] = max(outages[-1]["end_ts"], hi)
            if st not in outages[-1]["states"]:
                outages[-1]["states"].append(st)
            outages[-1]["duration_minutes"] = round(
                (outages[-1]["end_ts"] - outages[-1]["start_ts"]) / 60.0, 4
            )
        else:
            outages.append({
                "start_ts": lo,
                "end_ts": hi,
                "duration_minutes": round((hi - lo) / 60.0, 4),
                "states": [st],
            })

    unobserved_eligible_min = round(unobserved_sec / 60.0, 4)
    unknown_min = round(unknown_sec / 60.0, 4)
    armed_min = round(armed_sec / 60.0, 4)
    known_eligible_min = round(eligible_in_span_sec / 60.0, 4)
    denom_min = round(known_eligible_min - unknown_min, 4)
    avail_pct = (
        round(100.0 * armed_min / denom_min, 4)
        if denom_min > 0.0
        else None
    )
    return {
        "eligible_minutes": eligible_min,
        "unobserved_eligible_minutes": unobserved_eligible_min,
        "armed_minutes": armed_min,
        "unknown_minutes": unknown_min,
        "known_eligible_minutes": known_eligible_min,
        "availability_pct": avail_pct,
        "target_pct": AVAILABILITY_TARGET_PCT,
        "outages": outages,
        "samples_count": len(sample_rows),
        "period_start_ts": start_ts,
        "period_end_ts": end_ts,
    }


# ---- 2. Opportunity funnel ------------------------------------------------------
def _stage(name: str, count: int | None, prev_count: int | None, **extra) -> dict:
    item = {
        "stage": name,
        "count": count,
        "of_previous_pct": _pct(count, prev_count) if count is not None else None,
    }
    item.update(extra)
    return item


def _band_counts(rows: list[dict], key: str = "band_hypothetical") -> dict[str, int]:
    out = {"primary": 0, "secondary": 0}
    for r in rows:
        b = r.get(key)
        if b in out:
            out[b] += 1
    return out


def compute_funnel(j_conn: sqlite3.Connection, funnel_path: str | None) -> dict:
    stages: list[dict] = []
    notes: list[str] = []
    funnel_available = bool(funnel_path and os.path.exists(funnel_path))
    non_nba_skipped = 0
    unparsed_skipped = 0
    quantity_breakdown = {
        "quantity_one": None,
        "quantity_larger": None,
        "quantity_unknown": None,
        "quantity_other": None,
    }

    last_count: int | None = None
    if funnel_available:
        f_conn = open_sqlite_ro(funnel_path)  # type: ignore[arg-type]
        cc_rows: list[dict] = []
        try:
            f_rows = [dict(r) for r in f_conn.execute("SELECT * FROM funnel_rfqs").fetchall()]
            try:
                m_row = f_conn.execute(
                    "SELECT COALESCE(SUM(non_nba_count), 0) AS non_nba, "
                    "COALESCE(SUM(unparsed_count), 0) AS unparsed FROM funnel_minutes"
                ).fetchone()
                if m_row is not None:
                    non_nba_skipped = int(m_row["non_nba"])
                    unparsed_skipped = int(m_row["unparsed"])
            except sqlite3.OperationalError:
                pass
            try:
                cc_rows = [
                    dict(r) for r in f_conn.execute(
                        "SELECT cross_game, quantity_class, coverage, band_class, SUM(n) AS n "
                        "FROM funnel_class_counts GROUP BY 1, 2, 3, 4"
                    ).fetchall()
                ]
            except sqlite3.OperationalError:
                pass
        finally:
            f_conn.close()

        cc_total = sum(int(r["n"]) for r in cc_rows)
        cc_cross = sum(int(r["n"]) for r in cc_rows if int(r["cross_game"]) == 1)

        def _cc_qty(cls: str) -> int:
            return sum(
                int(r["n"]) for r in cc_rows
                if int(r["cross_game"]) == 1 and r["quantity_class"] == cls
            )

        cc_cov_one = sum(
            int(r["n"]) for r in cc_rows
            if int(r["cross_game"]) == 1
            and r["quantity_class"] == "one"
            and int(r["coverage"]) == 1
        )

        def _cc_band(band: str) -> int:
            return sum(
                int(r["n"]) for r in cc_rows
                if int(r["cross_game"]) == 1
                and r["quantity_class"] == "one"
                and int(r["coverage"]) == 1
                and r["band_class"] == band
            )

        nba_rows = f_rows
        nba_count = len(nba_rows) + cc_total
        observed = nba_count + non_nba_skipped + unparsed_skipped
        if non_nba_skipped or unparsed_skipped:
            notes.append(
                "observed_unique_rfqs includes funnel_minutes non_nba/unparsed counters "
                "(not deduplicated by rfq_id)"
            )
        if cc_total:
            notes.append(
                "funnel stages combine stored funnel_rfqs rows with funnel_class_counts "
                "retention counters (bulk non-candidate flow is counted, not row-stored)"
            )
        cross_rows = [r for r in nba_rows if r.get("cross_game") == 1]
        q_one = [r for r in cross_rows if r.get("resolved_quantity") is not None and float(r["resolved_quantity"]) == 1.0]
        q_larger = [r for r in cross_rows if r.get("resolved_quantity") is not None and float(r["resolved_quantity"]) > 1.0]
        q_unknown = [r for r in cross_rows if r.get("resolved_quantity") is None]
        q_other = [
            r for r in cross_rows
            if r.get("resolved_quantity") is not None and float(r["resolved_quantity"]) < 1.0
        ]
        cross_count = len(cross_rows) + cc_cross
        q_one_count = len(q_one) + _cc_qty("one")
        quantity_breakdown = {
            "quantity_one": q_one_count,
            "quantity_larger": len(q_larger) + _cc_qty("larger"),
            "quantity_unknown": len(q_unknown) + _cc_qty("unknown"),
            "quantity_other": len(q_other) + _cc_qty("other"),
        }
        cov_rows = [r for r in q_one if r.get("consensus_coverage") == 1]
        cov_count = len(cov_rows) + cc_cov_one
        band_rows = [r for r in cov_rows if r.get("band_hypothetical") in ("primary", "secondary")]
        in_band_by_band = _band_counts(band_rows)
        in_band_by_band["primary"] += _cc_band("primary")
        in_band_by_band["secondary"] += _cc_band("secondary")
        in_band_count = len(band_rows) + _cc_band("primary") + _cc_band("secondary")
        dec_rows = [r for r in band_rows if r.get("decision_action") is not None]
        live_rows = [r for r in dec_rows if r.get("decision_arm") == "live"]
        ctrl_rows = [r for r in dec_rows if r.get("decision_arm") == "control"]

        stages.append(_stage("observed_unique_rfqs", observed, None))
        stages.append(_stage("nba_scoped", nba_count, observed))
        stages.append(_stage("cross_game", cross_count, nba_count))
        stages.append(_stage("quantity_one", q_one_count, cross_count, breakdown=quantity_breakdown))
        stages.append(_stage("consensus_coverage", cov_count, q_one_count))
        stages.append(_stage("in_band", in_band_count, cov_count, by_band=in_band_by_band))
        stages.append(_stage("engine_decision_exists", len(dec_rows), in_band_count, by_band=_band_counts(dec_rows)))
        stages.append(_stage("decision_arm_live", len(live_rows), len(dec_rows), by_band=_band_counts(live_rows)))
        stages.append(_stage("decision_arm_control", len(ctrl_rows), len(dec_rows), by_band=_band_counts(ctrl_rows)))
        last_count = len(live_rows)
    else:
        notes.append("funnel store missing; funnel stages reported as null")
        for name in (
            "observed_unique_rfqs", "nba_scoped", "cross_game", "quantity_one",
            "consensus_coverage", "in_band", "engine_decision_exists",
            "decision_arm_live", "decision_arm_control",
        ):
            stages.append(_stage(name, None, None, note="funnel store missing"))

    # Journal stages: quotes sent -> acked -> accepted -> confirmed -> executed -> settled.
    q_rows = [dict(r) for r in j_conn.execute("SELECT * FROM quotes").fetchall()]
    ev_rows = j_conn.execute(
        "SELECT kind, ref, payload_json FROM events WHERE kind IN ('quote_sent', 'quote_acked', 'quote_state')"
    ).fetchall()
    ev_sent: set[str] = set()
    ev_acked: set[str] = set()
    ev_accepted: set[str] = set()
    ev_confirmed: set[str] = set()
    for ev in ev_rows:
        ref = ev["ref"]
        if not ref:
            continue
        kind = ev["kind"]
        if kind == "quote_sent":
            ev_sent.add(ref)
        elif kind == "quote_acked":
            ev_acked.add(ref)
        elif kind == "quote_state":
            try:
                payload = json.loads(ev["payload_json"] or "{}")
            except ValueError:
                payload = {}
            st = payload.get("state")
            if st == Q_ACCEPTED:
                ev_accepted.add(ref)
            elif st == Q_CONFIRMED:
                ev_confirmed.add(ref)

    sent_states = {Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED, Q_EXECUTED}
    acked_states = {Q_ACKED, Q_ACCEPTED, Q_CONFIRMED, Q_EXECUTED}
    accepted_states = {Q_ACCEPTED, Q_CONFIRMED, Q_EXECUTED}
    confirmed_states = {Q_CONFIRMED, Q_EXECUTED}

    sent_q = [q for q in q_rows if q.get("sent_ts") is not None or q["quote_id"] in ev_sent or q["state"] in sent_states]
    acked_q = [q for q in q_rows if q.get("ack_ts") is not None or q["quote_id"] in ev_acked or q["state"] in acked_states]
    accepted_q = [q for q in q_rows if q["quote_id"] in ev_accepted or q["state"] in accepted_states]
    confirmed_q = [q for q in q_rows if q["quote_id"] in ev_confirmed or q["state"] in confirmed_states]

    exec_rows = [
        dict(r) for r in j_conn.execute(
            "SELECT e.execution_id, q.band FROM executions e LEFT JOIN quotes q ON q.quote_id = e.quote_id"
        ).fetchall()
    ]
    settled_rows = [
        dict(r) for r in j_conn.execute(
            "SELECT p.position_id, q.band FROM positions p LEFT JOIN quotes q ON q.quote_id = p.quote_id "
            "WHERE p.state = 'settled'"
        ).fetchall()
    ]

    stages.append(_stage("quotes_sent", len(sent_q), last_count, by_band=_band_counts(sent_q, "band")))
    stages.append(_stage("quotes_acked", len(acked_q), len(sent_q), by_band=_band_counts(acked_q, "band")))
    stages.append(_stage("quotes_accepted", len(accepted_q), len(acked_q), by_band=_band_counts(accepted_q, "band")))
    stages.append(_stage("quotes_confirmed", len(confirmed_q), len(accepted_q), by_band=_band_counts(confirmed_q, "band")))
    stages.append(_stage("executed", len(exec_rows), len(confirmed_q), by_band=_band_counts(exec_rows, "band")))
    stages.append(_stage("settled", len(settled_rows), len(exec_rows), by_band=_band_counts(settled_rows, "band")))

    return {
        "stages": stages,
        "quantity_breakdown": quantity_breakdown,
        "non_nba_skipped_count": non_nba_skipped,
        "unparsed_skipped_count": unparsed_skipped,
        "notes": notes,
    }


# ---- 3. Integrity ---------------------------------------------------------------
def _backup_journal_to(ro_conn: sqlite3.Connection, dst_path: str) -> None:
    dst = sqlite3.connect(dst_path)
    try:
        ro_conn.backup(dst)
    finally:
        dst.close()


def compute_integrity(j_conn: sqlite3.Connection, tmp_journal: Journal) -> dict:
    uncertain_rows = j_conn.execute(
        "SELECT quote_id FROM quotes WHERE state = ? ORDER BY quote_id",
        (Q_SEND_UNCERTAIN,),
    ).fetchall()
    unexplained_ids = [r["quote_id"] for r in uncertain_rows]

    dup_rows = j_conn.execute(
        "SELECT rfq_id, COUNT(*) AS n FROM decisions WHERE action = 'QUOTE' "
        "GROUP BY rfq_id HAVING COUNT(*) > 1 ORDER BY rfq_id"
    ).fetchall()
    dup_rfq_ids = [{"rfq_id": r["rfq_id"], "count": int(r["n"])} for r in dup_rows]

    gate = RiskGate(tmp_journal, RiskConfig())
    cap_breaches = gate.audit_caps()

    unrec_rows = j_conn.execute(
        "SELECT e.execution_id, p.position_id, p.state, p.reconciled "
        "FROM executions e LEFT JOIN positions p ON p.execution_id = e.execution_id "
        "WHERE COALESCE(p.reconciled, 0) = 0 ORDER BY e.execution_id"
    ).fetchall()
    unreconciled = [
        {
            "execution_id": r["execution_id"],
            "position_id": r["position_id"],
            "position_state": r["state"],
        }
        for r in unrec_rows
    ]

    failed = bool(unexplained_ids or dup_rfq_ids or cap_breaches)
    return {
        "status": "FAIL" if failed else "PASS",
        "unexplained_sends": len(unexplained_ids),
        "unexplained_send_quote_ids": unexplained_ids,
        "duplicate_quote_decisions": dup_rfq_ids,
        "cap_breaches": cap_breaches,
        "unreconciled_executions": unreconciled,
    }


# ---- 4. Fee reconciliation ------------------------------------------------------
def compute_fee_reconciliation(j_conn: sqlite3.Connection) -> dict:
    rows = j_conn.execute("SELECT fee_actual FROM executions").fetchall()
    total = len(rows)
    fees = [float(r["fee_actual"]) for r in rows if r["fee_actual"] is not None]
    with_fee = len(fees)
    pct = _pct(with_fee, total)
    fee_stats = {
        "min": round(min(fees), 4) if fees else None,
        "median": round(float(statistics.median(fees)), 4) if fees else None,
        "max": round(max(fees), 4) if fees else None,
    }

    counts = {
        "fee_reconciliation_pending": 0,
        "fee_reconciled": 0,
        "fee_reconciliation_failed": 0,
    }
    ev_rows = j_conn.execute(
        "SELECT kind, COUNT(*) AS n FROM events "
        "WHERE kind IN ('fee_reconciliation_pending', 'fee_reconciled', 'fee_reconciliation_failed') "
        "GROUP BY kind"
    ).fetchall()
    for r in ev_rows:
        counts[r["kind"]] = int(r["n"])

    unresolved = (
        counts["fee_reconciliation_pending"]
        - counts["fee_reconciled"]
        - counts["fee_reconciliation_failed"]
    )
    return {
        "executions_total": total,
        "executions_with_fee": with_fee,
        "fee_reconciliation_pct": pct,
        "fee_stats": fee_stats,
        "unresolved_fee_pauses": unresolved,
        "event_counts": counts,
    }


# ---- 5. Net economics -----------------------------------------------------------
def _summarize_economics_group(rows: list[dict]) -> dict:
    """Cluster-level weighted per-contract rate and one-sided 95% t bounds.

    Formula (clustered by `event_date` slate):
      For each cluster c with positive contract count w_c = sum(quantity):
        r_c = sum(cashflow) / w_c
      Let k = number of clusters with w_c > 0, W = sum(w_c).
      Weighted mean cluster rate:
        mean_r = sum(w_c * r_c) / W   (equals net_per_contract)
      Weighted cluster variance (unbiased reliability-weight estimator):
        s_w^2 = sum(w_c * (r_c - mean_r)^2) / (W - sum(w_c^2) / W)
      Standard error:
        se = sqrt(s_w^2) / sqrt(k)
      Bounds:
        LB = mean_r - t_{0.95, k-1} * se
        UB = mean_r + t_{0.95, k-1} * se
      When k < 2 or W <= 0: lower_bound = upper_bound = None, economics = 'not_estimable'.
    """
    by_date: dict[str, dict[str, float]] = {}
    settled_contracts = 0.0
    net_dollars = 0.0
    missing_cashflow = 0

    for r in rows:
        qty = float(r["quantity"] or 0.0)
        cf = r["cashflow"]
        if cf is None:
            missing_cashflow += 1
            continue
        cf_f = float(cf)
        ed = str(r.get("event_date") or "unknown")
        slot = by_date.setdefault(ed, {"contracts": 0.0, "net_dollars": 0.0})
        slot["contracts"] += qty
        slot["net_dollars"] += cf_f
        settled_contracts += qty
        net_dollars += cf_f

    clusters = []
    for ed in sorted(by_date):
        w = by_date[ed]["contracts"]
        net = by_date[ed]["net_dollars"]
        rate = (net / w) if w > 0 else None
        clusters.append({
            "event_date": ed,
            "contracts": round(w, 4),
            "net_dollars": round(net, 4),
            "net_per_contract": round(rate, 6) if rate is not None else None,
        })

    pos_clusters = [(c["contracts"], c["net_dollars"] / c["contracts"]) for c in clusters if c["contracts"] > 0]
    k = len(pos_clusters)
    net_per_contract = (net_dollars / settled_contracts) if settled_contracts > 0 else None

    if k < 2 or settled_contracts <= 0:
        return {
            "settled_contracts": round(settled_contracts, 4),
            "net_dollars": round(net_dollars, 4),
            "net_per_contract": round(net_per_contract, 6) if net_per_contract is not None else None,
            "clusters_count": k,
            "clusters": clusters,
            "sd_cluster": None,
            "t_crit_95": None,
            "lower_bound": None,
            "upper_bound": None,
            "economics": "not_estimable",
            "missing_cashflow_positions": missing_cashflow,
        }

    W = sum(w for w, _ in pos_clusters)
    mean_r = sum(w * r for w, r in pos_clusters) / W
    w2_sum = sum(w * w for w, _ in pos_clusters)
    denom = W - (w2_sum / W)
    if denom > 0:
        var_w = sum(w * (r - mean_r) ** 2 for w, r in pos_clusters) / denom
    else:
        var_w = sum((r - mean_r) ** 2 for _, r in pos_clusters) / max(1, k - 1)
    sd_cluster = math.sqrt(max(0.0, var_w))
    t_crit = t_crit_95_one_sided(k - 1)
    se = sd_cluster / math.sqrt(k)
    lb = mean_r - t_crit * se
    ub = mean_r + t_crit * se

    return {
        "settled_contracts": round(settled_contracts, 4),
        "net_dollars": round(net_dollars, 4),
        "net_per_contract": round(mean_r, 6),
        "clusters_count": k,
        "clusters": clusters,
        "sd_cluster": round(sd_cluster, 6),
        "t_crit_95": round(t_crit, 6),
        "lower_bound": round(lb, 6),
        "upper_bound": round(ub, 6),
        "economics": "estimable",
        "missing_cashflow_positions": missing_cashflow,
    }


def compute_economics(j_conn: sqlite3.Connection) -> dict:
    rows = [
        dict(r) for r in j_conn.execute(
            """
            SELECT
                p.position_id,
                p.quantity,
                p.cashflow,
                COALESCE(d.band, q.band) AS band,
                COALESCE(d.event_date, q.event_date) AS event_date
            FROM positions p
            LEFT JOIN quotes q ON q.quote_id = p.quote_id
            LEFT JOIN decisions d ON d.decision_id = q.decision_id
            WHERE p.state = 'settled'
            """
        ).fetchall()
    ]
    primary_rows = [r for r in rows if r.get("band") == "primary"]
    secondary_rows = [r for r in rows if r.get("band") == "secondary"]
    return {
        "primary": _summarize_economics_group(primary_rows),
        "secondary": _summarize_economics_group(secondary_rows),
        "overall": _summarize_economics_group(rows),
        "formula": (
            "weighted cluster-level t bound: mean_r = sum(w_c*r_c)/W, "
            "var_w = sum(w_c*(r_c-mean_r)^2)/(W - sum(w_c^2)/W), "
            "LB/UB = mean_r -/+ t_{0.95,k-1} * (sqrt(var_w)/sqrt(k))"
        ),
    }


# ---- 6. Risk --------------------------------------------------------------------
def _reconstruct_peaks(
    j_conn: sqlite3.Connection,
    as_of: float,
) -> tuple[float | None, float | None, str | None]:
    q_rows = [dict(r) for r in j_conn.execute("SELECT * FROM quotes").fetchall()]
    if not q_rows:
        return 0.0, 0.0, "no quotes recorded"

    pos_by_quote: dict[str, list[dict]] = defaultdict(list)
    for r in j_conn.execute(
        "SELECT p.*, e.ts AS exec_ts FROM positions p "
        "LEFT JOIN executions e ON e.execution_id = p.execution_id"
    ).fetchall():
        pos_by_quote[r["quote_id"]].append(dict(r))

    dec_by_id: dict[str, dict] = {}
    for r in j_conn.execute("SELECT decision_id, games_json, players_json FROM decisions").fetchall():
        dec_by_id[r["decision_id"]] = {
            "games": json.loads(r["games_json"] or "[]"),
            "players": json.loads(r["players_json"] or "[]"),
        }

    # Events: (ts, order, delta_amount, games, players, comp_id)
    # order 0 = release, order 1 = reserve (no spurious spike on back-to-back quotes)
    events: list[tuple[float, int, float, list[str], list[str], str | None]] = []

    def add_interval(s: float, e: float, amt: float, games: list[str], players: list[str], comp: str | None):
        if e < s:
            e = s
        events.append((s, 1, amt, games, players, comp))
        events.append((e, 0, -amt, games, players, comp))

    for q in q_rows:
        cts = q.get("created_ts")
        if cts is None:
            return None, None, "quote missing created_ts; peak exposure not reconstructable"
        cts = float(cts)
        d = dec_by_id.get(q.get("decision_id") or "", {"games": [], "players": []})
        games = list(d.get("games") or [])
        players = list(d.get("players") or [])
        comp = q.get("component_id")
        st = q.get("state")
        res_amt = float(q.get("reserved_exposure") or 0.0)

        if st == Q_EXECUTED:
            positions = pos_by_quote.get(q["quote_id"], [])
            if not positions:
                uts = q.get("updated_ts")
                if uts is None:
                    return None, None, "executed quote missing position and updated_ts"
                add_interval(cts, float(uts), res_amt, games, players, comp)
            else:
                for p in positions:
                    if p["state"] == "settled":
                        if p.get("settled_ts") is None:
                            return None, None, "settled position missing settled_ts; peak not reconstructable"
                        end_ts = float(p["settled_ts"])
                    else:
                        end_ts = as_of
                    pos_amt = float(p["price"]) * float(p["quantity"]) + float(p["fee_actual"] or 0.0)
                    exec_ts = p.get("exec_ts")
                    if exec_ts is not None and float(exec_ts) >= cts:
                        et = float(exec_ts)
                        add_interval(cts, et, res_amt, games, players, comp)
                        add_interval(et, end_ts, pos_amt, games, players, comp)
                    else:
                        add_interval(cts, end_ts, max(res_amt, pos_amt), games, players, comp)
        elif st in QUOTE_RESERVED_STATES:
            add_interval(cts, as_of, res_amt, games, players, comp)
        else:
            uts = q.get("updated_ts")
            if uts is None:
                return None, None, "terminal quote missing updated_ts; peak exposure not reconstructable"
            add_interval(cts, float(uts), res_amt, games, players, comp)

    events.sort(key=lambda x: (x[0], x[1]))
    cur_e = 0.0
    peak_e = 0.0
    g_map: dict[str, float] = defaultdict(float)
    p_map: dict[str, float] = defaultdict(float)
    c_map: dict[str, float] = defaultdict(float)
    peak_shared = 0.0

    for _ts, _ord, delta, games, players, comp in events:
        cur_e += delta
        if cur_e > peak_e:
            peak_e = cur_e
        for g in games:
            g_map[g] += delta
            if g_map[g] > peak_shared:
                peak_shared = g_map[g]
        for pl in players:
            p_map[pl] += delta
            if p_map[pl] > peak_shared:
                peak_shared = p_map[pl]
        if comp:
            c_map[comp] += delta
            if c_map[comp] > peak_shared:
                peak_shared = c_map[comp]

    return (
        round(peak_e, 4),
        round(peak_shared, 4),
        "reconstructed from quotes.created_ts/updated_ts and positions.settled_ts",
    )


def compute_risk(j_conn: sqlite3.Connection, tmp_journal: Journal, as_of: float) -> dict:
    gate = RiskGate(tmp_journal, RiskConfig())
    current_exposure = gate.exposure()
    settled_losses = gate.settled_losses()
    fee_row = j_conn.execute(
        "SELECT COALESCE(SUM(-amount), 0.0) AS fees FROM cash_events WHERE kind = 'fee_paid'"
    ).fetchone()
    fees_paid = round(float(fee_row["fees"]) if fee_row is not None else 0.0, 4)
    gmap, pmap, cmap = gate.exposure_by()
    peak_e, peak_shared, peak_note = _reconstruct_peaks(j_conn, as_of)
    return {
        "current_exposure": current_exposure,
        "current_concurrent_cap": gate.concurrent_cap(),
        "current_shared_exposure_max": round(
            max([0.0, *gmap.values(), *pmap.values(), *cmap.values()]), 4
        ),
        "peak_concurrent_exposure": peak_e,
        "peak_shared_component_exposure": peak_shared,
        "peak_note": peak_note,
        "settled_losses": settled_losses,
        "fees_paid": fees_paid,
        "losses_plus_expenses": round(settled_losses + fees_paid, 4),
        "losses_note": (
            "settled_losses already deducts fees on losing positions; "
            "settled_losses + fees_paid is a conservative upper bound"
        ),
    }


# ---- 7. Selection comparison & ESPN outcomes -----------------------------------
def _normalize_team(abbr: str) -> str:
    a = abbr.strip().upper()
    return _TEAM_ALIASES.get(a, a)


def parse_espn_finals(payload: dict) -> dict[tuple[str, frozenset[str]], dict]:
    """Parse ESPN NBA scoreboard JSON into final game records keyed by (date_iso, {AWAY, HOME})."""
    out: dict[tuple[str, frozenset[str]], dict] = {}
    if not isinstance(payload, dict):
        return out
    for ev in payload.get("events") or []:
        if not isinstance(ev, dict):
            continue
        status = ((ev.get("status") or {}).get("type") or {}).get("state")
        if str(status or "").lower() != "post":
            continue
        raw_date = str(ev.get("date") or "")
        if raw_date.endswith("Z"):
            raw_date = raw_date[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(raw_date)
        except ValueError:
            continue
        if dt.tzinfo is None:
            continue
        day_et = dt.astimezone(ET).date().isoformat()
        comps = ev.get("competitions") or []
        if not comps or not isinstance(comps[0], dict):
            continue
        scores: dict[str, float] = {}
        for comp in comps[0].get("competitors") or []:
            if not isinstance(comp, dict):
                continue
            abbr = str((comp.get("team") or {}).get("abbreviation") or "").strip().upper()
            score_raw = comp.get("score")
            if not abbr or score_raw is None or score_raw == "":
                continue
            try:
                scores[_normalize_team(abbr)] = float(score_raw)
            except (TypeError, ValueError):
                continue
        if len(scores) != 2:
            continue
        out[(day_et, frozenset(scores.keys()))] = {
            "date_et": day_et,
            "scores": scores,
        }
    return out


def _ticker_date_iso(yy: str, mon: str, dd: str) -> str | None:
    m = _MONTHS.get(mon.upper())
    if m is None:
        return None
    return f"20{yy}-{m:02d}-{dd}"


def _find_game_for_matchup(
    games: dict[tuple[str, frozenset[str]], dict],
    date_iso: str,
    matchup: str,
) -> dict | None:
    for (g_date, teams), info in games.items():
        if g_date != date_iso:
            continue
        tlist = list(teams)
        if len(tlist) != 2:
            continue
        a, b = tlist[0], tlist[1]
        if matchup == f"{a}{b}" or matchup == f"{b}{a}":
            return info
        # Try alias variants if Kalshi uses e.g. NOP vs NO.
        for (k1, v1) in _TEAM_ALIASES.items():
            for (k2, v2) in _TEAM_ALIASES.items():
                if {v1, v2} == teams and matchup in (f"{k1}{k2}", f"{k2}{k1}"):
                    return info
    return None


def make_espn_outcomes_provider(
    funnel_path: str | None,
    *,
    fetcher: Callable[[str], dict] = fetch_espn_json,
) -> tuple[Callable[[str, str], bool | None], str | None]:
    """Fetch ESPN finals for funnel ET dates; degrade gracefully to all-None outcomes."""
    if not funnel_path or not os.path.exists(funnel_path):
        return (lambda _ticker, _side: None), "funnel store missing"

    conn = open_sqlite_ro(funnel_path)
    try:
        rows = conn.execute(
            "SELECT earliest_start_ts, first_seen_ts FROM funnel_rfqs"
        ).fetchall()
    finally:
        conn.close()

    dates: set[str] = set()
    for r in rows:
        ts = r["earliest_start_ts"] if r["earliest_start_ts"] is not None else r["first_seen_ts"]
        if ts is None:
            continue
        dates.add(datetime.fromtimestamp(float(ts), ET).date().strftime("%Y%m%d"))

    games: dict[tuple[str, frozenset[str]], dict] = {}
    errors: list[str] = []
    for ymd in sorted(dates):
        url = ESPN_SCOREBOARD_URL.format(date=ymd)
        try:
            payload = fetcher(url)
            games.update(parse_espn_finals(payload))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{ymd}:{type(exc).__name__}")

    def outcomes(ticker: str, side: str) -> bool | None:
        tk = str(ticker or "").strip().upper()
        sd = str(side or "").strip().lower()
        if sd not in ("yes", "no"):
            return None

        m_win = _WINNER_RE.match(tk)
        if m_win:
            yy, mon, dd, matchup, team_raw = m_win.groups()
            date_iso = _ticker_date_iso(yy, mon, dd)
            if not date_iso:
                return None
            game = _find_game_for_matchup(games, date_iso, matchup)
            if game is None:
                return None
            team = _normalize_team(team_raw)
            scores = game["scores"]
            if team not in scores:
                return None
            opp_scores = [v for k, v in scores.items() if k != team]
            if len(opp_scores) != 1 or scores[team] == opp_scores[0]:
                return None
            team_won = scores[team] > opp_scores[0]
            return team_won if sd == "yes" else (not team_won)

        m_tot = _TOTAL_RE.match(tk)
        if m_tot:
            yy, mon, dd, matchup, line_raw = m_tot.groups()
            date_iso = _ticker_date_iso(yy, mon, dd)
            if not date_iso:
                return None
            game = _find_game_for_matchup(games, date_iso, matchup)
            if game is None:
                return None
            line = float(line_raw)
            total = sum(game["scores"].values())
            if abs(total - line) <= 1e-9:
                return None
            over_won = total > line
            return over_won if sd == "yes" else (not over_won)

        return None

    note = f"ESPN fetch failed for dates: {', '.join(errors)}" if errors else None
    return outcomes, note


def _raw_selection_stats(rows: list[dict], settled_pnls: list[float]) -> dict:
    leg_counts = [float(r["leg_count"]) for r in rows if r.get("leg_count") is not None]
    tts_vals = [float(r["time_to_start_sec"]) for r in rows if r.get("time_to_start_sec") is not None]
    fair_vals = [float(r["fair_no"]) for r in rows if r.get("fair_no") is not None]
    min_books_vals = [float(r["min_books"]) for r in rows if r.get("min_books") is not None]
    band_mix: dict[str, int] = defaultdict(int)
    for r in rows:
        band_mix[str(r.get("band_hypothetical"))] += 1
    settled_n = len(settled_pnls)
    total_pnl = round(sum(settled_pnls), 6) if settled_n else 0.0
    mean_pnl = round(sum(settled_pnls) / settled_n, 6) if settled_n else None
    return {
        "n": len(rows),
        "mean_leg_count": _mean_or_none(leg_counts),
        "mean_time_to_start_sec": _mean_or_none(tts_vals),
        "mean_fair_no": _mean_or_none(fair_vals),
        "band_mix": dict(sorted(band_mix.items())),
        "mean_min_books": _mean_or_none(min_books_vals),
        "settled_n": settled_n,
        "mean_pnl_per_contract": mean_pnl,
        "total": total_pnl,
    }


def selection_comparison(
    funnel_path: str | None,
    outcomes: Callable[[str, str], bool | None] | None,
) -> dict:
    """Compare quantity_one vs quantity_larger RFQs on raw stats and hypothetical P&L."""
    if not funnel_path or not os.path.exists(funnel_path):
        empty = _raw_selection_stats([], [])
        return {
            "quantity_one": empty,
            "quantity_larger": empty,
            "matched": {
                "label": "descriptive_not_causal",
                "matched_diff_one_minus_larger": None,
                "matched_one_n": 0,
                "matched_larger_n": 0,
                "matched_strata_count": 0,
                "overlap_strata_count": 0,
            },
            "note": "funnel store missing",
        }

    cfg = cand.CandidateConfig()
    conn = open_sqlite_ro(funnel_path)
    try:
        rows = [
            dict(r) for r in conn.execute(
                "SELECT * FROM funnel_rfqs "
                "WHERE cross_game = 1 AND consensus_coverage = 1 AND band_hypothetical IS NOT NULL"
            ).fetchall()
        ]
    finally:
        conn.close()

    group_rows: dict[str, list[dict]] = {"quantity_one": [], "quantity_larger": []}
    group_pnls: dict[str, list[float]] = {"quantity_one": [], "quantity_larger": []}
    strata_raw: dict[tuple, dict[str, int]] = defaultdict(lambda: {"quantity_one": 0, "quantity_larger": 0})
    strata_pnl: dict[tuple, dict[str, list[float]]] = defaultdict(lambda: {"quantity_one": [], "quantity_larger": []})

    for r in rows:
        qty = r.get("resolved_quantity")
        if qty is None:
            continue
        qty_f = float(qty)
        if qty_f == 1.0:
            grp = "quantity_one"
        elif qty_f > 1.0:
            grp = "quantity_larger"
        else:
            continue

        group_rows[grp].append(r)
        stratum = (r.get("band_hypothetical"), r.get("leg_count"), r.get("tts_bin"))
        strata_raw[stratum][grp] += 1

        if outcomes is None or r.get("hypothetical_price") is None:
            continue
        try:
            legs = json.loads(r.get("legs_json") or "[]")
        except ValueError:
            legs = []
        if not legs:
            continue

        leg_outcomes: dict[str, bool | None] = {}
        tickers: list[str] = []
        for leg in legs:
            if not isinstance(leg, dict):
                tickers = []
                break
            tk = str(leg.get("market_ticker") or leg.get("ticker") or "")
            sd = str(leg.get("side") or "").lower()
            if not tk:
                tickers = []
                break
            tickers.append(tk)
            leg_outcomes[tk] = outcomes(tk, sd)
        if not tickers:
            continue

        yes_wins = settlement.basket_yes_wins(leg_outcomes, tickers)
        if yes_wins is None:
            continue
        price = float(r["hypothetical_price"])
        fee = cand.fee_max(1.0, price, cfg)
        pnl = settlement.cashflow_for(price, 1.0, fee, yes_wins)
        group_pnls[grp].append(pnl)
        strata_pnl[stratum][grp].append(pnl)

    overlap_strata = sum(
        1 for counts in strata_raw.values()
        if counts["quantity_one"] > 0 and counts["quantity_larger"] > 0
    )

    weighted_diff_sum = 0.0
    weight_total = 0
    matched_one_n = 0
    matched_larger_n = 0
    matched_strata = 0
    for s_vals in strata_pnl.values():
        p1 = s_vals["quantity_one"]
        p2 = s_vals["quantity_larger"]
        if not p1 or not p2:
            continue
        m1 = sum(p1) / len(p1)
        m2 = sum(p2) / len(p2)
        w = len(p1) + len(p2)
        weighted_diff_sum += w * (m1 - m2)
        weight_total += w
        matched_one_n += len(p1)
        matched_larger_n += len(p2)
        matched_strata += 1

    matched_diff = round(weighted_diff_sum / weight_total, 6) if weight_total > 0 else None
    result = {
        "quantity_one": _raw_selection_stats(group_rows["quantity_one"], group_pnls["quantity_one"]),
        "quantity_larger": _raw_selection_stats(group_rows["quantity_larger"], group_pnls["quantity_larger"]),
        "matched": {
            "label": "descriptive_not_causal",
            "matched_diff_one_minus_larger": matched_diff,
            "matched_one_n": matched_one_n,
            "matched_larger_n": matched_larger_n,
            "matched_strata_count": matched_strata,
            "overlap_strata_count": overlap_strata,
        },
    }
    if not group_pnls["quantity_one"] and not group_pnls["quantity_larger"]:
        result["note"] = "no RFQs with resolved outcomes"
    return result


# ---- 8. Comparator --------------------------------------------------------------
def compute_comparator(j_conn: sqlite3.Connection) -> dict:
    rows = j_conn.execute(
        """
        SELECT
            COALESCE(d.arm, 'unknown') AS arm,
            COUNT(DISTINCT d.decision_id) AS decisions,
            COUNT(DISTINCT q.quote_id) AS quotes,
            COUNT(DISTINCT e.execution_id) AS executions
        FROM decisions d
        LEFT JOIN quotes q ON q.decision_id = d.decision_id
        LEFT JOIN executions e ON e.quote_id = q.quote_id
        WHERE d.action = ? OR d.reason = ?
        GROUP BY COALESCE(d.arm, 'unknown')
        """,
        (cand.QUOTE, cand.R_CONTROL_ARM),
    ).fetchall()
    by_arm = {
        "live": {"decisions": 0, "quotes": 0, "executions": 0},
        "control": {"decisions": 0, "quotes": 0, "executions": 0},
    }
    for r in rows:
        arm = str(r["arm"])
        by_arm[arm] = {
            "decisions": int(r["decisions"]),
            "quotes": int(r["quotes"]),
            "executions": int(r["executions"]),
        }
    return {
        "by_arm": by_arm,
        "note": "report_only_no_causal_claim",
    }


# ---- 9. Verdict -----------------------------------------------------------------
def compute_verdict(
    *,
    integrity: dict,
    availability: dict,
    economics: dict,
) -> dict:
    reasons: list[str] = []
    if integrity.get("status") == "FAIL":
        if integrity.get("unexplained_sends"):
            reasons.append(f"unexplained_sends={integrity['unexplained_sends']}")
        if integrity.get("duplicate_quote_decisions"):
            reasons.append(f"duplicate_quote_decisions={len(integrity['duplicate_quote_decisions'])}")
        if integrity.get("cap_breaches"):
            reasons.append(f"cap_breaches={integrity['cap_breaches']}")
        return {"verdict": "STOP_AND_REPAIR", "reasons": reasons}

    avail_pct = availability.get("availability_pct")
    if avail_pct is not None and avail_pct < AVAILABILITY_TARGET_PCT:
        reasons.append(
            f"availability_pct={avail_pct:.2f}% below {AVAILABILITY_TARGET_PCT:.0f}% target"
        )
        return {"verdict": "QUALIFY_AND_REPAIR_AVAILABILITY", "reasons": reasons}

    primary = economics.get("primary") or {}
    if primary.get("economics") != "estimable":
        reasons.append(
            f"primary economics not estimable "
            f"(clusters={primary.get('clusters_count', 0)}, "
            f"settled_contracts={primary.get('settled_contracts', 0)})"
        )
        reasons.append("Luc minimum-meaningful-edge threshold is not set")
        return {"verdict": "INCONCLUSIVE", "reasons": reasons}

    lb = primary.get("lower_bound")
    ub = primary.get("upper_bound")
    clusters_k = int(primary.get("clusters_count") or 0)
    settled_c = float(primary.get("settled_contracts") or 0.0)

    if lb is not None and lb > 0.0 and clusters_k >= 2:
        reasons.append(f"primary lower_bound={lb:.6f} > 0 across {clusters_k} clusters")
        reasons.append("Luc minimum-meaningful-edge threshold is not set")
        return {"verdict": "CONSIDER_WIDENING_REQUIRES_LUC", "reasons": reasons}

    if ub is not None and ub < 0.0 and settled_c >= MIN_PRIMARY_CONTRACTS_FOR_STOP:
        reasons.append(
            f"primary upper_bound={ub:.6f} < 0 with {settled_c:.0f} settled primary contracts"
        )
        return {"verdict": "STOP_OR_REDESIGN_CANDIDATE", "reasons": reasons}

    reasons.append(
        f"primary CI [{lb}, {ub}] does not clear decision threshold "
        f"(clusters={clusters_k}, settled_contracts={settled_c:.0f})"
    )
    reasons.append("Luc minimum-meaningful-edge threshold is not set")
    return {"verdict": "INCONCLUSIVE", "reasons": reasons}


# ---- report & markdown ----------------------------------------------------------
def render_markdown(report: dict) -> str:
    v = report["verdict"]
    av = report["availability"]
    ig = report["integrity"]
    fee = report["fee_reconciliation"]
    ec = report["economics"]
    pr = ec["primary"]
    sc = ec["secondary"]
    ov = ec["overall"]
    rk = report["risk"]
    sel = report["selection_comparison"]
    cmp_ = report["comparator"]

    lines = [
        "# MAK02 Participation Final Read",
        "",
        f"- **Verdict (suggestion only):** `{v['verdict']}`",
        f"- **Reasons:** {'; '.join(v['reasons'])}",
        f"- **As-of:** `{report['as_of_ts']}`",
        "",
        "## 1. Availability",
        f"- Eligible minutes: `{av['eligible_minutes']}` | Unobserved eligible minutes (excluded): `{av['unobserved_eligible_minutes']}` | Known eligible minutes (in span): `{av['known_eligible_minutes']}` | Unknown minutes: `{av['unknown_minutes']}` | Armed minutes: `{av['armed_minutes']}`",
        f"- Availability: `{av['availability_pct']}`% (target >= `{av['target_pct']}`%)",
        f"- Outages: `{len(av['outages'])}`",
        "",
        "## 2. Opportunity Funnel",
        "| Stage | Count | Of Previous % |",
        "| --- | ---: | ---: |",
    ]
    for st in report["funnel"]["stages"]:
        pct_s = f"{st['of_previous_pct']:.2f}%" if st["of_previous_pct"] is not None else "n/a"
        cnt_s = str(st["count"]) if st["count"] is not None else "null"
        lines.append(f"| {st['stage']} | {cnt_s} | {pct_s} |")

    lines.extend([
        "",
        "## 3. Integrity",
        f"- Status: `{ig['status']}`",
        f"- Unexplained sends: `{ig['unexplained_sends']}`",
        f"- Duplicate QUOTE decisions: `{len(ig['duplicate_quote_decisions'])}`",
        f"- Cap breaches: `{len(ig['cap_breaches'])}`",
        f"- Unreconciled executions: `{len(ig['unreconciled_executions'])}`",
        "",
        "## 4. Fee Reconciliation",
        f"- Executions: `{fee['executions_with_fee']}/{fee['executions_total']}` (`{fee['fee_reconciliation_pct']}`%)",
        f"- Fee stats (min/median/max): `{fee['fee_stats']}`",
        f"- Unresolved fee pauses: `{fee['unresolved_fee_pauses']}`",
        "",
        "## 5. Net Economics",
        "| Band | Contracts | Net $ | Net/Contract | Clusters | LB (95%) | UB (95%) | Status |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ])
    for label, g in (("primary", pr), ("secondary", sc), ("overall", ov)):
        lines.append(
            f"| {label} | {g['settled_contracts']} | {g['net_dollars']} | "
            f"{g['net_per_contract']} | {g['clusters_count']} | {g['lower_bound']} | "
            f"{g['upper_bound']} | {g['economics']} |"
        )

    lines.extend([
        "",
        "## 6. Risk",
        f"- Current exposure: `{rk['current_exposure']}` (cap `{rk['current_concurrent_cap']}`)",
        f"- Peak concurrent exposure: `{rk['peak_concurrent_exposure']}` | Peak shared-component: `{rk['peak_shared_component_exposure']}`",
        f"- Settled losses: `{rk['settled_losses']}` | Fees paid: `{rk['fees_paid']}` | Losses+expenses: `{rk['losses_plus_expenses']}`",
        "",
        "## 7. Selection Comparison (descriptive, not causal)",
        f"- `quantity_one`: n=`{sel['quantity_one']['n']}`, settled=`{sel['quantity_one']['settled_n']}`, mean P&L=`{sel['quantity_one']['mean_pnl_per_contract']}`",
        f"- `quantity_larger`: n=`{sel['quantity_larger']['n']}`, settled=`{sel['quantity_larger']['settled_n']}`, mean P&L=`{sel['quantity_larger']['mean_pnl_per_contract']}`",
        f"- Matched diff (one - larger): `{sel['matched']['matched_diff_one_minus_larger']}` (strata=`{sel['matched']['matched_strata_count']}`, overlap=`{sel['matched']['overlap_strata_count']}`)",
        "",
        "## 8. Comparator (report only)",
        f"- Live: `{cmp_['by_arm'].get('live')}`",
        f"- Control: `{cmp_['by_arm'].get('control')}`",
        "",
    ])
    return "\n".join(lines)


def build_final_read(
    *,
    journal_path: str,
    funnel_path: str | None = None,
    availability_path: str | None = None,
    as_of: float | None = None,
    outcomes: Callable[[str, str], bool | None] | None = None,
    outcomes_note: str | None = None,
) -> dict:
    """Build the full final read payload `{'report': dict, 'markdown': str}`."""
    end_ts = time.time() if as_of is None else float(as_of)
    j_conn = open_sqlite_ro(journal_path)
    try:
        first_dec_row = j_conn.execute("SELECT MIN(ts) AS min_ts FROM decisions").fetchone()
        start_ts = float(first_dec_row["min_ts"]) if (first_dec_row and first_dec_row["min_ts"] is not None) else None

        with tempfile.TemporaryDirectory(prefix="mak02-final-read-") as tmpdir:
            copy_path = os.path.join(tmpdir, "journal_copy.sqlite3")
            _backup_journal_to(j_conn, copy_path)
            tmp_journal = Journal(copy_path)
            try:
                integrity = compute_integrity(j_conn, tmp_journal)
                risk = compute_risk(j_conn, tmp_journal, end_ts)
            finally:
                tmp_journal.close()

        availability = compute_availability(availability_path, start_ts=start_ts, end_ts=end_ts)
        funnel = compute_funnel(j_conn, funnel_path)
        fee_rec = compute_fee_reconciliation(j_conn)
        economics = compute_economics(j_conn)
        comparator = compute_comparator(j_conn)
    finally:
        j_conn.close()

    sel = selection_comparison(funnel_path, outcomes)
    if outcomes_note:
        sel["outcomes_note"] = outcomes_note

    verdict = compute_verdict(
        integrity=integrity,
        availability=availability,
        economics=economics,
    )

    report = {
        "as_of_ts": end_ts,
        "campaign_start_ts": start_ts,
        "availability": availability,
        "funnel": funnel,
        "integrity": integrity,
        "fee_reconciliation": fee_rec,
        "economics": economics,
        "risk": risk,
        "selection_comparison": sel,
        "comparator": comparator,
        "verdict": verdict,
    }
    markdown = render_markdown(report)
    return {"report": report, "markdown": markdown}


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Generate the mechanized Jan 20 final read.")
    p.add_argument("--journal", default=os.path.join(DEFAULT_STATE_DIR, "journal.sqlite3"))
    p.add_argument("--funnel", default=os.path.join(DEFAULT_STATE_DIR, "funnel.sqlite3"))
    p.add_argument("--availability", default=os.path.join(DEFAULT_STATE_DIR, "availability.sqlite3"))
    p.add_argument("--out", default=None, help="Output JSON path (markdown written to <out>.md).")
    p.add_argument("--as-of", type=float, default=None, help="Epoch timestamp end of read window.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    journal_path = os.path.abspath(os.path.expanduser(args.journal))
    funnel_path = os.path.abspath(os.path.expanduser(args.funnel)) if args.funnel else None
    avail_path = os.path.abspath(os.path.expanduser(args.availability)) if args.availability else None

    outcomes, outcomes_note = make_espn_outcomes_provider(funnel_path)
    payload = build_final_read(
        journal_path=journal_path,
        funnel_path=funnel_path,
        availability_path=avail_path,
        as_of=args.as_of,
        outcomes=outcomes,
        outcomes_note=outcomes_note,
    )

    if args.out:
        out_path = Path(os.path.abspath(os.path.expanduser(args.out)))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        md_path = out_path.with_suffix(".md")
        md_path.write_text(payload["markdown"], encoding="utf-8")
    else:
        sys.stdout.write(payload["markdown"] + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
