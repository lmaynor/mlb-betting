"""Measured confirm-latency distribution for S2 (OPS-226 evidence build, R3 item 3).

Reads the `s2_confirm_latency` journal events the S2 engine now emits on every
accept-path outcome and reports the distribution of:

* receipt -> handler span (socket receipt to accept-handler entry),
* receipt -> confirm-call span (the quantity the venue's non-confirm cancel
  window actually races),
* confirm-call duration (the venue round trip itself),

against the frozen budgets the rulings questioned: the 3.0 s venue window and
the 2.5 s effective budget after the frozen 0.5 s safety margin. This module
only measures. It never feeds a decision and never retunes a parameter.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from journal import Journal  # noqa: E402

VENUE_CONFIRM_WINDOW_S = 3.0
SAFETY_MARGIN_S = 0.5
EFFECTIVE_BUDGET_S = VENUE_CONFIRM_WINDOW_S - SAFETY_MARGIN_S


def _percentile(sorted_vals: list[float], pct: float) -> float | None:
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    rank = (len(sorted_vals) - 1) * (pct / 100.0)
    lo = int(rank)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = rank - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _dist(values: list[float]) -> dict:
    vals = sorted(values)
    return {
        "n": len(vals),
        "min": round(vals[0], 6) if vals else None,
        "p50": round(_percentile(vals, 50), 6) if vals else None,
        "p90": round(_percentile(vals, 90), 6) if vals else None,
        "p99": round(_percentile(vals, 99), 6) if vals else None,
        "max": round(vals[-1], 6) if vals else None,
        "mean": round(statistics.fmean(vals), 6) if vals else None,
    }


def summarize_confirm_latency(journal: Journal) -> dict:
    with journal._lock:
        rows = journal._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_confirm_latency' ORDER BY id ASC"
        ).fetchall()
    payloads = []
    for r in rows:
        try:
            payloads.append(json.loads(r["payload_json"] or "{}"))
        except (TypeError, ValueError):
            continue
    receipt_to_handler = [
        float(p["receipt_to_handler_s"]) for p in payloads
        if p.get("receipt_to_handler_s") is not None
    ]
    receipt_to_call = [
        float(p["receipt_to_confirm_call_s"]) for p in payloads
        if p.get("receipt_to_confirm_call_s") is not None
    ]
    call_duration = [
        float(p["confirm_call_s"]) for p in payloads
        if p.get("confirm_call_s") is not None
    ]
    outcomes: dict[str, int] = {}
    for p in payloads:
        outcomes[str(p.get("outcome"))] = outcomes.get(str(p.get("outcome")), 0) + 1
    over_budget = sum(1 for v in receipt_to_call if v > EFFECTIVE_BUDGET_S)
    over_window = sum(1 for v in receipt_to_call if v > VENUE_CONFIRM_WINDOW_S)
    return {
        "events": len(payloads),
        "outcomes": outcomes,
        "receipt_to_handler_s": _dist(receipt_to_handler),
        "receipt_to_confirm_call_s": _dist(receipt_to_call),
        "confirm_call_s": _dist(call_duration),
        "budgets": {
            "venue_window_s": VENUE_CONFIRM_WINDOW_S,
            "safety_margin_s": SAFETY_MARGIN_S,
            "effective_budget_s": EFFECTIVE_BUDGET_S,
            "receipt_to_confirm_call_over_effective_budget": over_budget,
            "receipt_to_confirm_call_over_venue_window": over_window,
        },
        "note": (
            "measurement only; the frozen 3.0 s window and 0.5 s margin are "
            "reported against, never retuned from this distribution"
        ),
    }
