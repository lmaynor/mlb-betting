"""Nightly capture: bank one scoreboard date's completed 2026-27
regular-season games from ESPN and rebuild the normalized tables.

Default date is yesterday in America/New_York (ESPN scoreboard dates follow
the Eastern game night). Pass an explicit date to backfill or re-run a night:

    python3 capture_nightly.py              # yesterday (ET)
    python3 capture_nightly.py 20261202     # a specific date

Storage follows PBP_STORE (see espn_pbp.py): local disk by default, GCS when
PBP_STORE=gcs (the Cloud Run Job, OPS-41). Idempotent in both stores: games
whose raw payload is already banked and valid are skipped, so re-running a
date is safe. Appends one line per run to capture_log.jsonl in the store and
prints the same entry to stdout (the Cloud Run execution log).

Exit code is 1 when any expected game failed to bank, so a Cloud Run
execution surfaces a short night as failed instead of silently green.
not_final games (still in progress at run time) do not fail the run; the
next scheduled run picks them up once they are final.
"""

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import espn_pbp


def append_log(entry):
    line = json.dumps(entry) + "\n"
    if espn_pbp.STORE == "gcs":
        prior = ""
        if espn_pbp.store_exists("capture_log.jsonl"):
            prior = espn_pbp.store_read_bytes("capture_log.jsonl").decode("utf-8")
        espn_pbp.store_write_bytes("capture_log.jsonl", (prior + line).encode("utf-8"))
    else:
        with open(os.path.join(espn_pbp.BASE, "capture_log.jsonl"), "a") as f:
            f.write(line)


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
        "store": espn_pbp.STORE,
        **cov,
        "normalized_games_total": n_games,
        "normalized_plays_total": n_plays,
    }
    append_log(entry)
    print(json.dumps(entry, indent=1))
    return 1 if cov["failures"] else 0


if __name__ == "__main__":
    sys.exit(main())
