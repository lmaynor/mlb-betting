#!/usr/bin/env python3
"""OPS-62 hook runner for the per-slate witness guard (INV-04).

Wraps the desk's witness_guard.py checks (OPS-61) with OPS-56-style
escalation state: a slate with any DARK priced game alerts (Tier 1)
on the first poll and pages (Tier 2) when the darkness is sustained
to the next poll, when every priced game is dark, or when stamp
conflicts appear at any poll (the ruling's T-90/T-20 legs,
approximated by the 30-minute hook cadence). Silent when no slate
exists today or every priced game resolves.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from integrity_common import Guard  # noqa: E402

BEEZY = os.path.expanduser("~/workspace/beezy")
DESK_DIR = os.path.join(BEEZY, "live-sniper-signals", "nba",
                        "props_taker_desk")
ET = ZoneInfo("America/New_York")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", type=float, default=None)
    ap.add_argument("--state-dir", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--date", default=None)
    ap.add_argument("--desk-dir", default=DESK_DIR)
    args = ap.parse_args()
    g = Guard("witness_guard_runner", args.state_dir, args.now,
              args.dry_run)
    date = args.date or datetime.fromtimestamp(g.now, ET).strftime("%Y-%m-%d")
    sys.path.insert(0, args.desk_dir)
    import witness_guard as wg
    games = wg.slate_games(date)
    if not games:
        g.save()
        return 0
    counts, diag = wg.resolved_counts_diag(set(games), wg.TAIL_BYTES)
    dark = [gm for gm in games if counts.get(gm, 0) == 0]
    if diag["conflicts"] > 0:
        g.trip("inv04_conflicts",
               f"INV-04 stamp conflicts on slate {date}: "
               f"{diag['conflicts']} rows where the write-time stamp "
               f"disagreed with mapping/parse resolution", page=True)
    else:
        g.clean("inv04_conflicts")
    if diag["fallback_recovered_share"] > 0.15:
        g.trip("inv04_recovered_share",
               f"INV-04 fallback-recovered share "
               f"{diag['fallback_recovered_share']} > 0.15 on slate "
               f"{date}", page_after=2)
    else:
        g.clean("inv04_recovered_share")
    if dark and len(dark) == len(games):
        g.trip("inv04_dark",
               f"INV-04 ALL priced games DARK on slate {date}: "
               f"{', '.join(sorted(dark))}", page=True)
    elif dark:
        g.trip("inv04_dark",
               f"INV-04 DARK priced games on slate {date}: "
               f"{', '.join(sorted(dark))} have zero resolved "
               f"BestBook witness rows", page_after=2)
    else:
        g.clean("inv04_dark")
    g.save()
    return 1 if g.trips else 0


if __name__ == "__main__":
    sys.exit(main())
