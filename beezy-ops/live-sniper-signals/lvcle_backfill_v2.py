#!/usr/bin/env python3
"""Spread/total backfill for LVCLE, window kickoff -> 03:16:30Z seam.

Replays the committed v2 logic (signal_runner_v2.py, imported
read-only) over:
  - the reconstructed ESPN tape (scoreboard + events at ESPN
    wallclock times; the recorded ESPN tape is empty in the window),
  - the REAL auxiliary book tape (spread_total_books.jsonl, LVCLE
    rows with t < 03:16:26Z): intact all game except the 01:25-01:41Z
    reboot gap, used by the logic for depth exactly as live, and
  - snapshot-equivalent touch rows DERIVED from those aux books
    (yb = best yes bid, nb = best no bid, ya = 1 - nb, na = 1 - yb;
    sizes from the touch levels), because the measurement snapshot
    tape has the same 00:49Z -> 03:16Z hole as the moneyline tape.
    The logic, gates, classes and bars are the runner's own,
    unmodified; only the touch source differs, and every emitted
    signal is graded with depth from the real aux books
    (depth_proxy=false where the aux tape covers the ticker).

Aux coverage is 26 of the 44 discovered spread/total tickers; the
other 18 never receive a touch print and cannot fire.

ISOLATION: V2_STATE_PATH -> v2_backfill_state_LVCLE.json,
V2_SIGNALS_PATH -> spread_total_signals_backfill_LVCLE.jsonl
(the module's own env hooks). Live files are never written.
"""
from __future__ import annotations

import json
import os
import sys

OUTDIR = "/home/hatch/workspace/beezy/live-sniper-signals"
os.environ["V2_SIGNALS_PATH"] = f"{OUTDIR}/spread_total_signals_backfill_LVCLE.jsonl"
os.environ["V2_STATE_PATH"] = f"{OUTDIR}/v2_backfill_state_LVCLE.json"
sys.path.insert(0, OUTDIR)

import signal_runner_v2 as v2  # noqa: E402

CODE = "LVCLE"
REAL_CUT = 1796008586.0


def derive_snap(row: dict) -> dict | None:
    ob = row.get("ob") or {}
    yes = [(float(p), float(s)) for p, s in ob.get("yes_dollars") or []]
    no = [(float(p), float(s)) for p, s in ob.get("no_dollars") or []]
    if not yes or not no:
        return None
    yb, ybs = max(yes)
    nb, nbs = max(no)
    ya, na = 1.0 - nb, 1.0 - yb
    if not (0 < yb < ya < 1):
        return None
    return {"t": row["t"], "ts": row.get("ts"), "tk": row["tk"],
            "ev": row.get("ev"), "series": row.get("series"),
            "yb": f"{yb:.4f}", "ya": f"{ya:.4f}",
            "nb": f"{nb:.4f}", "na": f"{na:.4f}",
            "ybs": f"{ybs:.2f}", "yas": f"{nbs:.2f}",
            "nbs": f"{nbs:.2f}", "nas": f"{ybs:.2f}",
            "last": None, "status": "active", "hb": 0, "_src": "snap"}


def main() -> int:
    with open(f"{OUTDIR}/lvcle_reconstructed_tape.jsonl") as f:
        rows = [json.loads(l) for l in f if l.strip()]
    n_recon = len(rows)
    n_aux = n_snap = 0
    aux_rows, snap_rows = [], []
    with open(f"{OUTDIR}/spread_total_books.jsonl") as f:
        for l in f:
            if '"code": "LVCLE"' not in l:
                continue
            r = json.loads(l)
            if r.get("t", 0) >= REAL_CUT:
                continue
            r["_src"] = "auxbook"
            aux_rows.append(r)
            n_aux += 1
            s = derive_snap(r)
            if s is not None:
                snap_rows.append(s)
                n_snap += 1
    # aux rows before their derived snaps at equal t (stable sort in
    # StreamV2.process preserves this), so depth lookup sees the book.
    rows.extend(aux_rows)
    rows.extend(snap_rows)
    state = v2.load_state()
    stream = v2.StreamV2(state, [CODE], backfill=True)
    stream.process(rows)
    v2.save_state(state)
    g = state["games"][CODE]
    v2.log(f"lvcle v2 backfill: recon_rows={n_recon} aux_rows={n_aux} "
           f"derived_snaps={n_snap} stats={g['stats']} "
           f"open={list(g['positions'])} final={g['final']} "
           f"preview_error={g['preview_error']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
