"""price_verdicts — shared PriceVerdictRow writer (tape.v1, RUL-20261202-D §2).

Every consumer evaluation pass emits exactly one terminal verdict row to
a shared append-only JSONL sink, in one four-stage vocabulary, so
cross-consumer funnel audits sum to 100.0% with zero silent drops.

The writer enforces the ruling's two mandatory schema invariants as
HARD errors (ValueError), making the historical misclassifications
unwritable:

1. funnel_stage != DATA_ABORT  =>  venue_ask_prob is not null AND
   net_edge_prob is not null. (Null price/edge vectors are permitted
   ONLY on DATA_ABORT rows.)
2. verdict_code == GATE_RECHECK_ASK_DRIFT  =>  venue_ask_prob is not
   null AND recheck_ask_prob is not null. (The 165 null-ask "drift"
   aborts of Nov 30 can never be written again: a drift verdict
   requires two real asks.)

This module validates and appends; it does not compute verdicts.
Stdlib only.
"""

from __future__ import annotations

import json
import os
import uuid

SCHEMA_VERSION = "tape.v1"

FUNNEL_STAGES = ("DATA_ABORT", "PRICE_REJECT", "GATE_BLOCK", "ACTIONABLE")

VERDICT_CODES = {
    "DATA_ABORT": (
        "DATA_TAPE_UNHYDRATED",
        "DATA_VENUE_NO_QUOTE",
        "DATA_QUOTE_STALE",
        "DATA_PANEL_INSUFFICIENT",
        "DATA_FAIR_UNAVAILABLE",
    ),
    "PRICE_REJECT": (
        "PRICE_NO_EDGE",
        "PRICE_SPREAD_WIDE",
        "PRICE_DEPTH_THIN",
        "PRICE_BAND_EXCLUDED",
    ),
    "GATE_BLOCK": (
        "GATE_POLICY_BLOCK",
        "GATE_CAP_OR_COOLDOWN",
        "GATE_RECHECK_ASK_DRIFT",
        "GATE_RECHECK_DEPTH_LOST",
    ),
    "ACTIONABLE": (
        "PASS_SHADOW_CANDIDATE",
        "PASS_ORDER_INTENT",
    ),
}

CONSUMER_MODES = ("LIVE", "SHADOW", "REPLAY")
SIDES = ("YES", "NO")
HYDRATION_STATES = (
    "UNHYDRATED_TAPE", "HYDRATED_NO_QUOTE", "HYDRATED_ONE_SIDED",
    "HYDRATED_STALE", "HYDRATED_FRESH",
)

# Ruling section 2B minimum field set.
IDENTITY_FIELDS = (
    "consumer_id", "consumer_mode", "slate_date_et", "market_key",
    "venue", "venue_market_id", "side",
)
TIMING_FIELDS = (
    "eval_ts_utc_ms", "hydration_status", "quote_age_ms",
    "freshness_ttl_ms", "used_rest_fallback",
)
PRICE_VECTOR_FIELDS = (
    "p_model", "p_panel", "p_blend", "panel_k_books",
    "panel_dispersion_prob", "venue_ask_prob", "venue_bid_prob",
    "ask_depth_usd", "net_edge_prob", "min_edge_threshold",
)
RECHECK_FIELDS = (
    "recheck_ask_prob", "recheck_ask_drift_prob", "recheck_depth_usd",
)


class PriceVerdictWriter:
    """Append-only PriceVerdictRow sink with hard schema assertions."""

    def __init__(self, path):
        self.path = path
        self._fh = open(path, "a", encoding="utf-8")

    def close(self):
        self._fh.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def validate(self, row):
        """Raise ValueError on any contract violation; return the row
        normalized with defaults filled (verdict_id, tape_schema_version,
        gate_reason_detail, recheck vector nulls)."""
        if not isinstance(row, dict):
            raise ValueError("verdict row must be a dict")
        stage = row.get("funnel_stage")
        code = row.get("verdict_code")
        if stage not in FUNNEL_STAGES:
            raise ValueError("funnel_stage must be one of %r, got %r"
                             % (FUNNEL_STAGES, stage))
        if code not in VERDICT_CODES[stage]:
            raise ValueError("verdict_code %r is not in stage %s vocabulary %r"
                             % (code, stage, VERDICT_CODES[stage]))
        for field in IDENTITY_FIELDS + TIMING_FIELDS:
            if field not in row:
                raise ValueError("missing required field: %s" % field)
        if row["consumer_mode"] not in CONSUMER_MODES:
            raise ValueError("consumer_mode must be one of %r"
                             % (CONSUMER_MODES,))
        if row["side"] not in SIDES:
            raise ValueError("side must be one of %r" % (SIDES,))
        if row["hydration_status"] not in HYDRATION_STATES:
            raise ValueError("hydration_status must be one of %r"
                             % (HYDRATION_STATES,))
        if not isinstance(row["used_rest_fallback"], bool):
            raise ValueError("used_rest_fallback must be bool")
        for field in PRICE_VECTOR_FIELDS + RECHECK_FIELDS:
            row.setdefault(field, None)
        row.setdefault("gate_reason_detail", None)
        row.setdefault("verdict_id", str(uuid.uuid4()))
        row["tape_schema_version"] = SCHEMA_VERSION

        # --- Mandatory assertion 1 (ruling 2B) ---
        if stage != "DATA_ABORT":
            if row["venue_ask_prob"] is None:
                raise ValueError(
                    "ASSERTION 1: funnel_stage=%s requires non-null "
                    "venue_ask_prob (null price vectors are DATA_ABORT-only)"
                    % stage)
            if row["net_edge_prob"] is None:
                raise ValueError(
                    "ASSERTION 1: funnel_stage=%s requires non-null "
                    "net_edge_prob (null price vectors are DATA_ABORT-only)"
                    % stage)
        # --- Mandatory assertion 2 (ruling 2B) ---
        if code == "GATE_RECHECK_ASK_DRIFT":
            if row["venue_ask_prob"] is None:
                raise ValueError(
                    "ASSERTION 2: GATE_RECHECK_ASK_DRIFT requires a "
                    "non-null trigger venue_ask_prob; a null trigger ask "
                    "is DATA_TAPE_UNHYDRATED / DATA_VENUE_NO_QUOTE, "
                    "never drift")
            if row["recheck_ask_prob"] is None:
                raise ValueError(
                    "ASSERTION 2: GATE_RECHECK_ASK_DRIFT requires a "
                    "non-null recheck_ask_prob")
        if code == "PASS_ORDER_INTENT" and not row.get("quote_id"):
            raise ValueError(
                "PASS_ORDER_INTENT requires a non-null quote_id (ruling 2A)")
        return row

    def write(self, row):
        """Validate (hard-fail on violation), append one JSON line, flush."""
        row = self.validate(dict(row))
        self._fh.write(json.dumps(row, sort_keys=True) + "\n")
        self._fh.flush()
        return row["verdict_id"]


def read_verdicts(path):
    """Read back a verdict sink (audits/tests). Returns list of dicts."""
    out = []
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out
