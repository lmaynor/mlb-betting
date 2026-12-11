#!/usr/bin/env python3
"""Resumable pull of NHL shiftcharts for the QoC/QoT build (BNK-18 fallback lane).

Seasons pulled in owner-priority order: 2024-25, 2025-26, then 2023-24.
One JSON file per game under raw_shifts/<season_start>/<game_id>.json; games
already on disk are skipped, so a VM reboot resumes instead of restarting.
Empty games (total=0, the known feed-gap trap) are recorded in the per-season
log and handled by qoc_pull_html.py afterwards.
"""
import json
import os
import time

import requests

UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
BASE = os.path.expanduser("~/workspace/beezy/nhl-advanced")
SEASONS = [2024, 2025, 2023]  # season start years, priority order
N_GAMES = 1312
SLEEP = 0.4


def main():
    s = requests.Session()
    s.headers.update(UA)
    for start in SEASONS:
        outdir = os.path.join(BASE, "raw_shifts", str(start))
        os.makedirs(outdir, exist_ok=True)
        logpath = os.path.join(BASE, f"qoc_pull_log_{start}.csv")
        # Resume state is the files on disk only: a game whose fetch errored
        # has a log line but no file, and must be retried on the next run.
        log = open(logpath, "a")
        if not os.path.exists(logpath) or os.path.getsize(logpath) == 0:
            log.write("game_id,total,status\n")
            log.flush()
        n_new = n_empty = 0
        for n in range(1, N_GAMES + 1):
            gid = int(f"{start}02{n:04d}")
            path = os.path.join(outdir, f"{gid}.json")
            if os.path.exists(path):
                continue
            try:
                r = s.get(
                    "https://api.nhle.com/stats/rest/en/shiftcharts",
                    params={"cayenneExp": f"gameId={gid}"},
                    timeout=30,
                )
                if r.status_code == 200:
                    d = r.json()
                    with open(path, "w") as f:
                        json.dump(d, f)
                    total = d.get("total")
                    log.write(f"{gid},{total},ok\n")
                    if not total:
                        n_empty += 1
                else:
                    log.write(f"{gid},,http{r.status_code}\n")
            except Exception as e:  # noqa: BLE001
                log.write(f"{gid},,err:{type(e).__name__}\n")
            log.flush()
            n_new += 1
            if n_new % 100 == 0:
                print(f"season {start}: {n_new} fetched this run, empties so far {n_empty}", flush=True)
            time.sleep(SLEEP)
        log.close()
        print(f"season {start} pull pass complete", flush=True)


if __name__ == "__main__":
    main()
