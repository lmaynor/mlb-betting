"""One-time backfill: every completed 2026-27 regular-season game from
opening night (Oct 20, 2026) through Dec 2, 2026.

Usage: python3 backfill.py [start YYYYMMDD] [end YYYYMMDD]
Writes coverage.json into the store (local folder or the GCS prefix, per
PBP_STORE) and rebuilds the normalized tables. Idempotent: games already in
the raw bank are skipped. In GCS mode this is also the one-time seed that
copies a date range into the bucket bank.
"""

import json
import os
import sys
import time
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import espn_pbp


def daterange(start, end):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


def main():
    start = date(2026, 10, 20)
    end = date(2026, 12, 2)
    if len(sys.argv) > 2:
        start = datetime_from(sys.argv[1])
        end = datetime_from(sys.argv[2])
    per_date = []
    for d in daterange(start, end):
        ds = d.strftime("%Y%m%d")
        try:
            cov = espn_pbp.bank_date(ds)
        except Exception as e:
            cov = {
                "date": ds,
                "expected": None,
                "banked": 0,
                "newly_banked": 0,
                "plays": 0,
                "failures": [{"event_id": None, "error": f"scoreboard fetch: {e}"}],
                "not_final": [],
            }
        per_date.append(cov)
        print(
            f"{ds}: expected={cov['expected']} banked={cov['banked']} "
            f"new={cov['newly_banked']} plays={cov['plays']} "
            f"failures={len(cov['failures'])} not_final={len(cov['not_final'])}",
            flush=True,
        )
        time.sleep(0.3)
    n_games, n_plays = espn_pbp.normalize()
    totals = {
        "dates": len(per_date),
        "expected_games": sum(c["expected"] or 0 for c in per_date),
        "banked_games": sum(c["banked"] for c in per_date),
        "total_plays_in_banked_games": sum(c["plays"] for c in per_date),
        "normalized_games": n_games,
        "normalized_plays": n_plays,
        "failed_games": [
            {"date": c["date"], **f} for c in per_date for f in c["failures"]
        ],
        "not_final_games": [
            {"date": c["date"], **g} for c in per_date for g in c["not_final"]
        ],
    }
    espn_pbp.store_write_bytes(
        "coverage.json",
        json.dumps({"totals": totals, "per_date": per_date}, indent=1).encode("utf-8"),
    )
    print(json.dumps(totals, indent=1))


def datetime_from(s):
    return date(int(s[0:4]), int(s[4:6]), int(s[6:8]))


if __name__ == "__main__":
    main()
