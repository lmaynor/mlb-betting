"""RES-07 diagnostic: are the NBA task5 best-price selections fresh quotes or stale outliers?
Rebuilds the task5 selection per stat (2025 season) and splits ROI by best-quote age tercile.
"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-main")
sys.path.insert(0, "/home/hatch/workspace/beezy/res07-work")
import frame as F  # noqa: E402
from assemble import dec_to_am  # noqa: E402
from ev.daily_projections import blend_p_over  # noqa: E402

p = pd.read_parquet("/home/hatch/workspace/beezy/res07-work/out/nba/priced.parquet")
e = pd.read_parquet("/home/hatch/workspace/beezy/res07-work/out/nba/extras.parquet")
p = p[p["pregame"] & (~p["push"]) & p["over"].notna()].copy()
m = p.merge(e, left_on=["event_id", "player_id", "bp_stat", "line"],
            right_on=["event_id", "player_id", "stat", "line"], how="left", suffixes=("", "_ex"))
m["season"] = F.season_of(m["game_date"])
W = {"points": 0.06, "rebounds": 0.14, "threes": 0.07, "assists": 0.03, "pra": 0.06}

for stat, c in W.items():
    d = m[(m["stat"] == stat) & (m["season"] == 2025)].copy()
    d["p_blend"] = [blend_p_over(pm, pk, c=c) for pm, pk in zip(d["p_ship_noabs"], d["p_over_cons"])]
    imp_o = 1.0 / d["best_o"]
    imp_u = 1.0 / d["best_u"]
    gap_o = d["p_blend"] - imp_o
    gap_u = (1 - d["p_blend"]) - imp_u
    d["is_over"] = gap_o >= gap_u
    d["gap"] = np.where(d["is_over"], gap_o, gap_u)
    sel = d[d["gap"] >= 0.05].copy()
    sel["dec"] = np.where(sel["is_over"], sel["best_o"], sel["best_u"])
    sel["age"] = np.where(sel["is_over"], sel["age_best_o"], sel["age_best_u"])
    sel["win"] = np.where(sel["is_over"], sel["over"], 1 - sel["over"])
    sel["ret"] = np.where(sel["win"] == 1, sel["dec"] - 1.0, -1.0)
    print(f"\n{stat}: props {len(d)}, task5 sel {len(sel)} ({100*len(sel)/len(d):.1f}%), "
          f"ROI {sel['ret'].mean():+.3f}, median best dec {sel['dec'].median():.3f}, "
          f"median age of best quote {sel['age'].median():.0f} min, share age>120min "
          f"{(sel['age'] > 120).mean():.2f}, share over {sel['is_over'].mean():.2f}")
    qs = sel["age"].quantile([1 / 3, 2 / 3]).to_numpy()
    for lab, sub in (("fresh third", sel[sel["age"] <= qs[0]]),
                     ("mid third", sel[(sel["age"] > qs[0]) & (sel["age"] <= qs[1])]),
                     ("stale third", sel[sel["age"] > qs[1]])):
        if len(sub):
            print(f"  {lab}: n={len(sub)} ROI {sub['ret'].mean():+.3f} age<= {sub['age'].max():.0f} min")
    allb = d.copy()
    allb["ret_o"] = np.where(allb["over"] == 1, allb["best_o"] - 1.0, -1.0)
    allb["ret_u"] = np.where(allb["over"] == 0, allb["best_u"] - 1.0, -1.0)
    print(f"  blind at best (all props): over {allb['ret_o'].mean():+.3f}, under {allb['ret_u'].mean():+.3f}; "
          f"median age best_o {allb['age_best_o'].median():.0f} min")
