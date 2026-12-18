"""Immutable audit log for the Polymarket US order path.

Append-only JSONL, one row per event, in the tape conventions used
across the beezy lanes: `t` epoch float + `ts` ISO-8601 UTC on every
row. Rows record decisions and venue acknowledgements — never key
material, never request headers, never signatures.
"""
import json
import os
import time
from datetime import datetime, timezone


def audit(path, kind, **fields):
    row = {
        "t": time.time(),
        "ts": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
    }
    row.update(fields)
    with open(path, "a") as f:
        f.write(json.dumps(row, default=str) + "\n")
    return row


def read_audit(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]
