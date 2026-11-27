"""OPS-20 (D): per-row audit decomposition for served prop predictions.

Every row served by ev.daily_projections.make_row emits ONE audit record here, built by the
serving code path itself from the exact locals that produced the row, AFTER the final
transformation (pre-blend calibration, the logit blend and its clamp, the env multiplier, the
saves hardening stamp, the concave EV shrink). Nothing in this module reads config to
reconstruct a served number after the fact: the record is written by the code that computed
the number, which is the whole point (the Nov 2026 NHL saves parity break was a post-processing
transform silently moving served probabilities +0.06-0.07 off the graded track, invisible
because the served row carried no decomposition).

Storage is a sidecar, keyed by prediction_id: records go to an in-process sink (drain() for
callers/tests) and, when EV_SERVE_AUDIT_PATH is set, are appended as JSON lines to that file.
The predictions files / board rows are untouched; existing consumers see no change. Emission
never raises: a broken audit path must not take down serving, so failures are counted
(failure_count()) and the first one is logged.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import subprocess
import time
from collections import deque
from datetime import datetime, timezone

log = logging.getLogger("ev.serve_audit")

# Bump when ev.daily_projections' post-processing changes (blend calibration/clamp, env
# multiplier, saves hardening, concave shrink): audit rows stamped with an older version are
# not comparable to rows stamped with a newer one.
POSTPROC_VERSION = "daily-projections-postproc-v1"

AUDIT_PATH_ENV = "EV_SERVE_AUDIT_PATH"
_SINK: deque = deque(maxlen=200_000)
_FAILURES = 0
_SHA: str | None = None


def git_sha() -> str:
    """The serving code's git SHA: EV_SERVE_AUDIT_GIT_SHA if set, else `git rev-parse HEAD`
    at the repo root (resolved once), else "unknown". Never raises."""
    global _SHA
    if _SHA is not None:
        return _SHA
    sha = os.environ.get("EV_SERVE_AUDIT_GIT_SHA") or ""
    if not sha:
        try:
            root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True,
                                 text=True, timeout=5)
            sha = out.stdout.strip() if out.returncode == 0 else ""
        except Exception:  # noqa: BLE001
            sha = ""
    _SHA = sha or "unknown"
    return _SHA


def prediction_id(sport, stat, player_norm, game_key, line, commence) -> str:
    """Stable id for one served prediction (sport/stat/player/game/line/commence date)."""
    key = "|".join(str(x) for x in (sport, stat, player_norm, game_key, line,
                                    str(commence)[:10] if commence else ""))
    return "pred_" + hashlib.sha256(key.encode()).hexdigest()[:24]


def feature_schema_hash(components: dict) -> str:
    """Fingerprint of the serving configuration that produced a row's features/price
    (sport, stat, family, engine, trained version, stat params), canonical-JSON hashed."""
    blob = json.dumps(components, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


def emit(record: dict) -> None:
    """Append one audit record to the sink (+ the EV_SERVE_AUDIT_PATH file when set).

    Never raises; failures increment failure_count() and the first is logged."""
    global _FAILURES
    try:
        _SINK.append(record)
        path = os.environ.get(AUDIT_PATH_ENV)
        if path:
            with open(path, "a") as fh:
                fh.write(json.dumps(record, default=str) + "\n")
    except Exception as exc:  # noqa: BLE001
        _FAILURES += 1
        if _FAILURES == 1:
            log.warning("serve audit emission failed (counting silently from here): %s", exc)


def drain() -> list:
    """Return and clear the in-process audit records (oldest first)."""
    out = list(_SINK)
    _SINK.clear()
    return out


def failure_count() -> int:
    return _FAILURES


def write_records(path: str, records: list) -> None:
    """Persist audit records as JSON lines (for callers that collect via drain())."""
    with open(path, "a") as fh:
        for r in records:
            fh.write(json.dumps(r, default=str) + "\n")


def reconstruct_blend(record: dict) -> float | None:
    """Recompute the final blended probability from a record's own decomposition:
    logit(p) = a + b logit(market) + c (logit(calibrated model) - logit(market)), then the
    recorded clamp. Returns None when the record carries no blend. This is the decomposition
    check: components recorded at serve time must reproduce the served final value."""
    b = record.get("blend")
    if not b or b.get("p_final") is None:
        return None
    pm, pk = b.get("p_model_calibrated"), b.get("p_market")
    if pm is None or pk is None:
        return None
    lo, hi = 0.01, 0.99
    pm = min(max(float(pm), lo), hi)
    pk = min(max(float(pk), lo), hi)
    lk = math.log(pk / (1 - pk))
    z = b["a"] + b["b"] * lk + b["c"] * (math.log(pm / (1 - pm)) - lk)
    p = 1.0 / (1.0 + math.exp(-z))
    if b.get("clamped"):
        p = min(max(p, b["clamp_lo"]), b["clamp_hi"])
    return p


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def now_epoch() -> float:
    return time.time()
