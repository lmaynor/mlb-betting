#!/usr/bin/env python3
"""Moneyline backfill for LVCLE (LV @ CLE, SNF Nov 29 2026), window
kickoff -> 2026-11-30T03:16:30Z (the seam; the live layer owns after).

Replays the committed v1 signal logic (signal_runner.py, imported
read-only) over:
  - the recorded measurement tape, real rows with t < 03:16:26Z only
    (the relaunch re-print dump at 03:16:26.992Z and everything after
    belongs to the live layer), and
  - the reconstructed ESPN tape (lvcle_reconstructed_tape.jsonl),
    because the poller was dead for the whole window and the recorded
    ESPN tape has no in-game LVCLE rows in it.

The measurement tape's Kalshi moneyline snapshots/books have a hole
00:49Z -> 03:16Z covering the entire window, and the sniper dir's own
book tapes carry no Kalshi moneyline rows, so no executable ML touch
exists at any in-game timestamp in the window: verified events are
expected to register and expire ungraded, and the output file is
expected to hold zero signals. That emptiness is the finding, not a
failure of the replay.

ISOLATION: STATE_PATH -> lvcle_backfill_state.json, SIGNALS_PATH ->
signals_backfill_LVCLE.jsonl. Live files are never written.
"""
from __future__ import annotations

import json
import sys

OUTDIR = "/home/hatch/workspace/beezy/live-sniper-signals"
sys.path.insert(0, OUTDIR)

import signal_runner as sr  # noqa: E402

sr.STATE_PATH = f"{OUTDIR}/lvcle_backfill_state.json"
sr.SIGNALS_PATH = f"{OUTDIR}/signals_backfill_LVCLE.jsonl"

CODE = "LVCLE"
REAL_CUT = 1796008586.0  # exclude the 03:16:26.992Z re-print dump + after


def main() -> int:
    scratch = {"offsets": {}, "games": {}}
    rows = [r for r in sr.collect(scratch) if r.get("t", 0) < REAL_CUT]
    n_real = len(rows)
    with open(f"{OUTDIR}/lvcle_reconstructed_tape.jsonl") as f:
        recon = [json.loads(l) for l in f if l.strip()]
    rows.extend(recon)
    state = sr.load_state()
    stream = sr.Stream(state, [CODE], backfill=True)
    stream.process(rows)
    sr.save_state(state)
    g = state["games"][CODE]
    sr.sync_guard(g)
    sr.log(f"lvcle v1 backfill: real_rows={n_real} recon_rows={len(recon)} "
           f"stats={g['stats']} open={list(g['positions'])} "
           f"final={g['final']} preview_error={g['preview_error']} "
           f"preview={'built' if g['preview'] else None} "
           f"pending_events={len(g['pending_events'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
