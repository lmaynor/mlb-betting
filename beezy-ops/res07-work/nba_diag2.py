"""RES-07 check B: NBA task5 ROI when the chosen side's best quote is required to be pre-tip
(age >= 0 minutes before scheduled start), with clean age buckets. Uses banked extras ages."""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-main")
sys.path.insert(0, "/home/hatch/workspace/beezy/res07-work")
import frame as F  # noqa: E402
from ev.daily_projections import blend_p_over  # noqa: E402

p = pd.read_parquet("/home/hatch/workspace/beezy/res07-work/out/nba/priced.parquet")
e = pd.read_parquet("/home/hatch/workspace/beezy/res07-work/out/nba/extras.parquet")
p = p[p["pregame"] & (~p["push"]) & p["over"].notna()].copy()
m = p.merge(e, left_on=["event_id", "player_id", "bp_stat", "line"],
            right_on=["event_id", "player_id", "stat", "line"], how="left", suffixes=("", "_ex"))
m["season"] = F.season_of(m["game_date"])
W = {"points": 0.06, "rebounds": 0.14, "threes": 0.07, "assists": 0.03, "pra": 0.06}

for stat, c in W.items():
    d = m[(m["stat"] == stat) & (m["season"].isin([2024, 2025]))].copy()
    d["p_blend"] = [blend_p_over(pm, pk, c=c) for pm, pk in zip(d["p_ship_noabs"], d["p_over_cons"])]
    gap_o = d["p_blend"] - 1.0 / d["best_o"]
    gap_u = (1 - d["p_blend"]) - 1.0 / d["best_u"]
    d["is_over"] = gap_o >= gap_u
    d["gap"] = np.where(d["is_over"], gap_o, gap_u)
    sel = d[d["gap"] >= 0.05].copy()
    sel["dec"] = np.where(sel["is_over"], sel["best_o"], sel["best_u"])
    sel["age"] = np.where(sel["is_over"], sel["age_best_o"], sel["age_best_u"])
    sel["win"] = np.where(sel["is_over"], sel["over"], 1 - sel["over"])
    sel["ret"] = np.where(sel["win"] == 1, sel["dec"] - 1.0, -1.0)
    pre = sel[sel["age"] >= 0]
    print(f"\n{stat} (2024+2025): task5 n={len(sel)} ROI {sel['ret'].mean():+.3f} | "
          f"post-tip-best share {(sel['age'] < 0).mean():.2f} | pre-tip-only n={len(pre)} ROI {pre['ret'].mean():+.3f}")
    for lab, sub in (("age<0 post-tip", sel[sel["age"] < 0]),
                     ("0-30m", sel[(sel["age"] >= 0) & (sel["age"] < 30)]),
                     ("30-180m", sel[(sel["age"] >= 30) & (sel["age"] < 180)]),
                     (">=180m", sel[sel["age"] >= 180])):
        if len(sub):
            print(f"  {lab}: n={len(sub)} ROI {sub['ret'].mean():+.3f}")
