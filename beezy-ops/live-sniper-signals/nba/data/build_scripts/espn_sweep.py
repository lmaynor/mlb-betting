#!/usr/bin/env python3
"""ESPN scoreboard sweep: per-day game index for 2022-23..2026-27 YTD.

Independent second source used for (a) game dates, (b) final-score
verification of the stats.nba.com v3 PBP, (c) the 2026-27 holdout game
list. ESPN UA rule: no '@' in the User-Agent or ESPN returns 403.

Output: raw/espn_scoreboard_days.jsonl (one record per day queried).
"""
import json
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

UA = {"User-Agent": "beezy-research/0.1"}
OUT = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba/data/raw/espn_scoreboard_days.jsonl")
URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={}"

WINDOWS = [
    ("2022-23", date(2022, 10, 1), date(2023, 6, 30)),
    ("2023-24", date(2023, 10, 1), date(2024, 6, 30)),
    ("2024-25", date(2024, 10, 1), date(2025, 6, 30)),
    ("2025-26", date(2025, 10, 1), date(2026, 6, 30)),
    ("2026-27", date(2026, 10, 1), date(2026, 11, 29)),
]


def fetch(day: date, season: str):
    url = URL.format(day.strftime("%Y%m%d"))
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            payload = json.loads(r.read().decode("utf-8"))
        events = []
        for ev in payload.get("events", []):
            comp = ev.get("competitions", [{}])[0]
            teams = {}
            for c in comp.get("competitors", []):
                teams[c.get("homeAway")] = {
                    "espn_team_id": c.get("team", {}).get("id"),
                    "abbr": c.get("team", {}).get("abbreviation"),
                    "score": c.get("score"),
                }
            status = ev.get("status", {}).get("type", {})
            events.append({
                "espn_game_id": ev.get("id"),
                "date": ev.get("date"),
                "name": ev.get("name"),
                "home": teams.get("home"),
                "away": teams.get("away"),
                "status": status.get("name"),
                "completed": status.get("completed"),
            })
        return {"season": season, "query_date": day.isoformat(), "events": events}
    except Exception as e:  # noqa: BLE001
        return {"season": season, "query_date": day.isoformat(), "error": str(e), "events": []}


def main():
    jobs = []
    for season, start, end in WINDOWS:
        d = start
        while d <= end:
            jobs.append((d, season))
            d += timedelta(days=1)
    print(f"{len(jobs)} day queries")
    done = 0
    with OUT.open("w") as f, ThreadPoolExecutor(max_workers=5) as ex:
        for rec in ex.map(lambda j: fetch(*j), jobs):
            f.write(json.dumps(rec) + "\n")
            done += 1
            if done % 200 == 0:
                print(f"{done}/{len(jobs)}", flush=True)
    print("done")


if __name__ == "__main__":
    main()
