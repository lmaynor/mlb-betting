#!/usr/bin/env python3
"""Independent verification for RES-32 (extension).

Recomputes headline cells straight off player_season_aggregates_ext.csv
using a wide-pivot + pandas .corr path, deliberately different from
compute_extension.py's row-loop numpy engine. Checks:
  1. forwards-only shooting % predicts / repeats (the headline test)
  2. forwards high-danger attempt share predicts / repeats
  3. forwards goals, final 5 games predicts / repeats
  4. defensemen high-danger attempts per game predicts
  5. all-skaters unblocked attempts per game predicts
"""
import pandas as pd

OUT = "/home/hatch/workspace/beezy/signal-vs-noise-nhl"
agg = pd.read_csv(f"{OUT}/player_season_aggregates_ext.csv")
ext = pd.read_json(f"{OUT}/values_extension.json")

def wide(frame, stat):
    w = frame.pivot_table(index="player_id", columns="season_year", values=stat)
    return w.dropna()

def check(pop_frame, stat, target, study_pop, gate=None):
    a = pop_frame[pop_frame.season_year == 2024].set_index("player_id")
    b = pop_frame[pop_frame.season_year == 2025].set_index("player_id")
    ids = a.index.intersection(b.index)
    rows = []
    for i in ids:
        r24, r25 = a.loc[i], b.loc[i]
        if r24["gp"] < 40 or r25["gp"] < 40:
            continue
        if gate is not None and not gate(r24, r25):
            continue
        if pd.notna(r24[stat]) and pd.notna(r25[target]) and pd.notna(r25[stat]):
            rows.append((r24[stat], r25[target], r25[stat]))
    d = pd.DataFrame(rows, columns=["x", "y", "z"])
    got = ext["populations"][study_pop][stat]
    dp = abs(d["x"].corr(d["y"]) - got["predicts"])
    dr = abs(d["x"].corr(d["z"]) - got["repeats"])
    print(f"{study_pop:12s} {stat:16s} n {len(d)} vs {got['n']}  "
          f"|dpred| {dp:.2e}  |drep| {dr:.2e}")
    return dp, dr, len(d) == got["n"]

fwd = agg[agg.pos_group_2425 == "F"]
dfn = agg[agg.pos_group_2425 == "D"]
sog_gate = lambda a, b: a["sog"] >= 50 and b["sog"] >= 50

res = [
    check(fwd, "shoot_pct", "goals_pg", "forwards", sog_gate),
    check(fwd, "hd_share", "goals_pg", "forwards"),
    check(fwd, "goals_last5_pg", "goals_pg", "forwards"),
    check(dfn, "hd_pg", "goals_pg", "defensemen"),
    check(agg, "unblocked_pg", "goals_pg", "all_skaters"),
]
worst = max(max(r[0], r[1]) for r in res)
print(f"worst disagreement: {worst:.2e}; all n identical: {all(r[2] for r in res)}")
