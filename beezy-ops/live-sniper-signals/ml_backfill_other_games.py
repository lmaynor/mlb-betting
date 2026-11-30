#!/usr/bin/env python3
"""Moneyline backfill for the five non-focus early games (Nov 29).

Runs the committed v1 signal logic (signal_runner.py, imported
read-only) over the recorded measurement tape for ATLMIN, NOCIN,
NYGIND, NYJMIA, TENJAC, same rules and classes as the BAL@HOU
backfill, emitting to the real signals.jsonl with backfill=true.

SAFETY: the live v1 follow runner owns runner_state.json. This
script patches the module's STATE_PATH to an isolated state file
(ml_backfill_state.json) before any load/save, so the running
process's offsets are never read or written by this backfill.
The measurement tape files are read-only inputs.
"""
from __future__ import annotations

import os
import sys

OUTDIR = "/home/hatch/workspace/beezy/live-sniper-signals"
sys.path.insert(0, OUTDIR)

import signal_runner as sr  # noqa: E402

sr.STATE_PATH = f"{OUTDIR}/ml_backfill_state.json"
# SIGNALS_PATH stays the real signals.jsonl on purpose.

CODES = ["ATLMIN", "NOCIN", "NYGIND", "NYJMIA", "TENJAC"]


def main() -> int:
    # Load the isolated state if a prior pass exists so a mop-up pass
    # continues from saved offsets instead of duplicating signals.
    state = sr.load_state()
    stream = sr.Stream(state, CODES, backfill=True)
    rows = sr.collect(state)
    stream.process(rows)
    sr.save_state(state)
    for c in CODES:
        g = state["games"][c]
        sr.sync_guard(g)
        sr.log(f"ml backfill {c}: stats={g['stats']} "
               f"open={list(g['positions'])} final={g['final']} "
               f"preview_error={g['preview_error']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
