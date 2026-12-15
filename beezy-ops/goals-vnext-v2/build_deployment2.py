"""OPS-92: score-state deployment in the final 3:00 of regulation.

For each shift-covered player-game, seconds of period-3 ice time in the
17:00-20:00 window split by the score state during those seconds:
  protect_toi_sec  his team leads by 1 or 2 (the empty-net defending unit)
  chase_toi_sec    his team trails by 1 or 2 (the goalie-pulled attack unit)
Score state is reconstructed from the PBP goal timeline (score after each
goal); the window is split at goal times inside it. Output merged into
deployment.csv as two new columns.
"""
import json
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def sec(t):
    m, s = t.split(":")
    return int(m) * 60 + int(s)


def main():
    dep = pd.read_csv(os.path.join(HERE, "deployment.csv"))
    ev = pd.read_csv(os.path.join(HERE, "goal_events.csv"))
    gm = pd.read_csv(os.path.join(HERE, "game_first_last.csv"))
    home_of = dict(zip(gm["game_id"], gm["home_team"]))
    extra = {}
    for gid, g in dep.groupby("game_id"):
        goals = ev[(ev["game_id"] == gid) & (ev["period"] <= 3)].sort_values(
            ["period", "sec_in_period"])
        # score segments in period 3: (start_sec, away, home) after each goal
        segs = [(0, 0, 0)]
        for _, gl in goals.iterrows():
            if gl["period"] == 3:
                segs.append((gl["sec_in_period"], gl["away_score"], gl["home_score"]))
            else:
                segs[0] = (0, gl["away_score"], gl["home_score"])
        segs.sort()
        home = home_of[gid]
        shifts = json.load(open(os.path.join(HERE, "cache_shifts", f"shift_{gid}.json")))["data"]
        agg = {}
        for sh in shifts:
            if sh["period"] != 3 or sh.get("duration") in (None, "00:00"):
                continue
            st, en_ = sec(sh["startTime"]), sec(sh["endTime"])
            lo, hi = max(st, 1020), min(en_, 1200)
            if hi <= lo:
                continue
            # split [lo, hi] at goal boundaries inside the window
            cuts = sorted({lo, hi} | {s for s, _, _ in segs if lo < s < hi})
            prot = chase = 0.0
            for a, b in zip(cuts[:-1], cuts[1:]):
                state = [x for x in segs if x[0] <= a][-1]
                diff = (state[2] - state[1]) if sh["teamAbbrev"] == home else (state[1] - state[2])
                if diff in (1, 2):
                    prot += b - a
                elif diff in (-1, -2):
                    chase += b - a
            key = sh["playerId"]
            p, c = agg.get(key, (0.0, 0.0))
            agg[key] = (p + prot, c + chase)
        for pid, (p, c) in agg.items():
            extra[(gid, pid)] = (p, c)
    dep["protect_toi_sec"] = [extra.get((g, p), (0.0, 0.0))[0]
                              for g, p in zip(dep["game_id"], dep["player_id"])]
    dep["chase_toi_sec"] = [extra.get((g, p), (0.0, 0.0))[1]
                            for g, p in zip(dep["game_id"], dep["player_id"])]
    dep.to_csv(os.path.join(HERE, "deployment.csv"), index=False)
    print(f"protect TOI total: {dep['protect_toi_sec'].sum():.0f}s over "
          f"{(dep['protect_toi_sec'] > 0).sum()} player-games")
    print(f"chase TOI total: {dep['chase_toi_sec'].sum():.0f}s over "
          f"{(dep['chase_toi_sec'] > 0).sum()} player-games")


if __name__ == "__main__":
    main()
