"""
mlb_core.odds.leg_product -- RES-06 spike diagnostic: the UNREDUCED leg-product baseline
for multi-leg combo (SGP / accumulator) pricing.

When a combo is priced off per-leg fair probabilities, the naive independence baseline is
the plain product of the leg fairs -- no correlation haircut, no shrinkage, no de-vig
interplay. Production combo pricers apply reductions on top of that baseline; without
logging the baseline itself, a bad combo price cannot be attributed (legs wrong vs
reduction wrong). This module ONLY builds and logs the baseline record. It is not wired
into any pricing path; callers opt in explicitly (the RES-06 spike emits records for its
eval combos). Logging is append-only JSONL to a caller-supplied path.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path


def leg_product_baseline(leg_probs) -> float:
    """Plain product of per-leg fair probabilities (the unreduced independence baseline).

    Every leg prob must lie in (0, 1); anything else raises ValueError -- a baseline built
    on a degenerate leg is worse than no baseline.
    """
    probs = [float(p) for p in leg_probs]
    if not probs:
        raise ValueError("leg_product_baseline: at least one leg is required")
    if any(not (0.0 < p < 1.0) for p in probs):
        raise ValueError(f"leg_product_baseline: leg probs must be in (0, 1), got {probs}")
    return float(math.prod(probs))


def leg_product_record(legs, reduced_prob=None, context=None, ts: str | None = None) -> dict:
    """Build one diagnostic record.

    legs: [(label, fair_prob), ...] for the combo's legs, in combo order.
    reduced_prob: the caller's production combo probability for the same legs, if any --
    logged alongside so the reduction (reduced / baseline) is recoverable per combo.
    context: free-form dict (event id, market, book, ...) copied through untouched.
    """
    labels = [str(label) for label, _ in legs]
    probs = [float(p) for _, p in legs]
    baseline = leg_product_baseline(probs)
    rec = {
        "kind": "leg_product_baseline",
        "ts": ts or datetime.now(timezone.utc).isoformat(),
        "n_legs": len(probs),
        "legs": [{"label": label, "p_fair": p} for label, p in zip(labels, probs)],
        "leg_product": baseline,
        "reduced_prob": (float(reduced_prob) if reduced_prob is not None else None),
        "reduction_ratio": (float(reduced_prob) / baseline
                            if reduced_prob is not None and baseline > 0 else None),
        "context": dict(context or {}),
    }
    return rec


def log_leg_product_baseline(record: dict, path) -> None:
    """Append one record as a JSON line to `path` (created if needed). Spike/diagnostic
    use only -- no production caller passes a path today."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")
