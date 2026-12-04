#!/usr/bin/env python3
"""Independent verification for RES-31: recompute headline correlations from
player_season_aggregates.csv using pandas .corr (the study used numpy corrcoef
on paired arrays) and compare against values.json."""
import json
import pandas as pd

OUT = "/home/hatch/workspace/beezy/signal-vs-noise-nhl"
agg = pd.read_csv(f"{OUT}/player_season_aggregates.csv")
vals = json.load(open(f"{OUT}/values.json"))["targets"]

def paired(df, idcol, stat, target, mask24=None, mask25=None):
    a = df[df.season_year == 2024].set_index(idcol)
    b = df[df.season_year == 2025].set_index(idcol)
    if mask24 is not None:
        a = a[mask24(a)]
    if mask25 is not None:
        b = b[mask25(b)]
    j = pd.concat([a[stat].rename("x"), b[target].rename("y"), b[stat].rename("z")],
                  axis=1, join="inner").dropna()
    return (j["x"].corr(j["y"]), j["x"].corr(j["z"]), len(j))

checks = []
sk = agg[agg.kind == "skater"]
gp40 = lambda d: d["gp"] >= 40
checks.append(("skaters", "attempts_pg", paired(sk, "player_id", "attempts_pg", "sog_pg", gp40, gp40)))
checks.append(("skaters", "close_pg", paired(sk, "player_id", "close_pg", "goals_pg", gp40, gp40)))
checks.append(("skaters", "pts_pg", paired(sk, "player_id", "pts_pg", "pts_pg", gp40, gp40)))
checks.append(("skaters", "shoot_pct", paired(sk, "player_id", "shoot_pct", "goals_pg",
                                              lambda d: (d["gp"] >= 40) & (d["sog"] >= 50),
                                              lambda d: (d["gp"] >= 40) & (d["sog"] >= 50))))
checks.append(("skaters", "fo_pct", paired(sk, "player_id", "fo_pct", "pts_pg",
                                           lambda d: (d["gp"] >= 40) & (d["fo_active_games"] >= 20),
                                           lambda d: (d["gp"] >= 40) & (d["fo_active_games"] >= 20))))
go = agg[agg.kind == "goalie"]
st25 = lambda d: d["starts"] >= 25
checks.append(("goalies", "save_pct", paired(go, "player_id", "save_pct", "ga_per_start", st25, st25)))
checks.append(("goalies", "saves_per_start", paired(go, "player_id", "saves_per_start", "saves_per_start", st25, st25)))
tm = agg[agg.kind == "team"]
checks.append(("teams", "goal_diff_pg", paired(tm, "team_abbr", "goal_diff_pg", "goal_diff_pg")))

worst = 0.0
for fam, stat, (p, r, n) in checks:
    v = vals[fam][stat]
    dp, dr = abs(p - v["predicts"]), abs(r - v["repeats"])
    worst = max(worst, dp, dr)
    print(f"{fam:8s} {stat:16s} pandas predicts {p:.4f} vs json {v['predicts']:.4f} | "
          f"repeats {r:.4f} vs {v['repeats']:.4f} | n {n} vs {v['n']} | max diff {max(dp, dr):.2e}")
print(f"\nWorst agreement across {len(checks)} checks: {worst:.2e}")
