"""OPS-92: pull NHL shift charts for all 473 banked games (2026-10-01..12-06).

Source: api.nhle.com shiftcharts endpoint, declared UA. Cached per game so
the pull is resumable. Output: cache_shifts/shift_{game_id}.json
"""
import json
import os
import time

import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
UA = "Beezy Research (beezy.fyi; research@beezy.fyi)"
CACHE = os.path.join(HERE, "cache_shifts")
os.makedirs(CACHE, exist_ok=True)

pg = pd.read_csv(os.path.expanduser(
    "~/workspace/beezy/goals-vnext-v1-2026-12-07/player_games.csv"))
game_ids = sorted(pg["game_id"].unique())
print(f"{len(game_ids)} games", flush=True)

s = requests.Session()
s.headers.update({"User-Agent": UA})
done, failed = 0, []
for gid in game_ids:
    path = os.path.join(CACHE, f"shift_{gid}.json")
    if os.path.exists(path):
        done += 1
        continue
    url = f"https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={gid}"
    try:
        r = s.get(url, timeout=30)
        r.raise_for_status()
        data = r.json()
        if not data.get("data"):
            failed.append((gid, "empty"))
            continue
        with open(path, "w") as f:
            json.dump(data, f)
        done += 1
    except Exception as e:  # noqa: BLE001
        failed.append((gid, str(e)[:80]))
    if done % 50 == 0:
        print(f"{done} done, {len(failed)} failed", flush=True)
    time.sleep(0.05)
print(f"FINISHED: {done} cached, {len(failed)} failed")
for gid, err in failed:
    print("FAILED", gid, err)
