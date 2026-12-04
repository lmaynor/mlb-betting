"""Nightly capture: bank one scoreboard date's completed 2026-27
regular-season games from ESPN and rebuild the normalized tables.

Default date is yesterday in America/New_York (ESPN scoreboard dates follow
the Eastern game night). Pass an explicit date to backfill or re-run a night:

    python3 capture_nightly.py              # yesterday (ET)
    python3 capture_nightly.py 20261202     # a specific date

Idempotent: games whose raw file is already on disk and valid are skipped,
so re-running a date is safe. Appends one line per run to capture_log.jsonl.
"""

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import espn_pbp

BASE = os.path.dirname(os.path.abspath(__file__))


def main():
    if len(sys.argv) > 1:
        ds = sys.argv[1]
    else:
        ds = (datetime.now(ZoneInfo("America/New_York")) - timedelta(days=1)).strftime("%Y%m%d")
    cov = espn_pbp.bank_date(ds)
    n_games, n_plays = espn_pbp.normalize()
    entry = {
        "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "date": ds,
        **cov,
        "normalized_games_total": n_games,
        "normalized_plays_total": n_plays,
    }
    with open(os.path.join(BASE, "capture_log.jsonl"), "a") as f:
        f.write(json.dumps(entry) + "\n")
    print(json.dumps(entry, indent=1))


if __name__ == "__main__":
    main()
