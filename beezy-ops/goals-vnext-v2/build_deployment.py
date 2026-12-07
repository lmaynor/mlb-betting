"""OPS-92: per player-game deployment from shift charts.

Per skater per game:
  toi_sec        total TOI (periods 1-4; shootout has no shifts)
  p1_toi_sec     period-1 TOI
  starter        1 if a period-1 shift starts at 00:00
  ot_toi_sec     period-4 (OT) TOI
  late_toi_sec   period-3 TOI in shifts overlapping the final 3:00 (17:00+)
  n_shifts
Goalies excluded (player set = skaters in v1 player_games.csv).
"""
import glob
import json
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache_shifts")


def sec(t):
    m, s = t.split(":")
    return int(m) * 60 + int(s)


def main():
    pg = pd.read_csv(os.path.expanduser(
        "~/workspace/beezy/goals-vnext-v1-2026-12-07/player_games.csv"))
    skaters = set(zip(pg["game_id"], pg["player_id"]))
    rows = []
    files = sorted(glob.glob(os.path.join(CACHE, "shift_*.json")))
    print(f"{len(files)} shift files")
    for path in files:
        d = json.load(open(path))
        agg = {}
        for sh in d["data"]:
            key = (sh["gameId"], sh["playerId"])
            if key not in skaters:
                continue
            a = agg.setdefault(key, {"game_id": sh["gameId"],
                                     "player_id": sh["playerId"],
                                     "team": sh["teamAbbrev"],
                                     "toi_sec": 0, "p1_toi_sec": 0,
                                     "starter": 0, "ot_toi_sec": 0,
                                     "late_toi_sec": 0, "n_shifts": 0})
            dur = sec(sh["duration"]) if sh.get("duration") else \
                sec(sh["endTime"]) - sec(sh["startTime"])
            start = sec(sh["startTime"])
            per = sh["period"]
            a["toi_sec"] += dur
            a["n_shifts"] += 1
            if per == 1:
                a["p1_toi_sec"] += dur
                if start == 0:
                    a["starter"] = 1
            elif per == 4:
                a["ot_toi_sec"] += dur
            if per == 3:
                end = start + dur
                a["late_toi_sec"] += max(0, min(end, 1200) - max(start, 1020))
        rows.extend(agg.values())
    dep = pd.DataFrame(rows)
    dep.to_csv(os.path.join(HERE, "deployment.csv"), index=False)
    print(f"deployment rows: {len(dep)} (player_games rows: {len(pg)})")
    print(f"starter share of skaters: {dep['starter'].mean():.3f} "
          f"(expect ~12/36 = 0.333)")
    print(f"games covered: {dep['game_id'].nunique()}")


if __name__ == "__main__":
    main()
