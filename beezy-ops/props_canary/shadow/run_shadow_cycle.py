#!/usr/bin/env python3
"""One fully wired desk cycle in shadow, against the live-model
probabilities, with every desk write path redirected into this
folder. The production desk (its own process, its own state files)
is never touched: this harness imports the desk module, repoints
its module-level path constants at props_canary/shadow/, redirects
the verification audit append the same way, and runs a single
cycle. Decisions land in shadow/shadow_decisions.jsonl with
prob_source='live_model' stamped by the desk itself.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DESK_DIR = HERE.parent.parent / "props_taker_desk"
sys.path.insert(0, str(DESK_DIR))
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-combined")

import desk  # noqa: E402
import verification as V  # noqa: E402

SHADOW = HERE
for name, fname in (
        ("BOOKS_PATH", "shadow_books.jsonl"),
        ("DECISIONS_PATH", "shadow_decisions.jsonl"),
        ("CLOSING_PATH", "shadow_closing_snapshots.jsonl"),
        ("CLOSING_STATE_PATH", "shadow_closing_tracker.json"),
        ("LOG_PATH", "shadow_desk.log"),
        ("STATE_PATH", "shadow_desk_state.json"),
        ("DONE_PATH", "shadow_desk.done")):
    setattr(desk, name, SHADOW / fname)
    if name == "CLOSING_STATE_PATH":
        (SHADOW / "shadow_state").mkdir(exist_ok=True)
        setattr(desk, name, SHADOW / "shadow_state" / "closing_tracker.json")


def _audit_to_shadow(snapshot: dict, path=None) -> None:
    with open(SHADOW / "shadow_verification_audit.jsonl", "a") as fh:
        fh.write(json.dumps(snapshot) + "\n")


V.append_audit = _audit_to_shadow

if __name__ == "__main__":
    d = desk.Desk()
    d.cycle()
    print("shadow cycle complete; prob sources:",
          json.dumps(d.prob_source))
    print("probs loaded:", {k: len(v) for k, v in d.probs.items()})
