#!/usr/bin/env python3
"""Reproduce the shot-layer validation numbers from the banked tables:
coordinate-vs-feed distance agreement, the xFG model's honest 2025-26
holdout metrics (fit on 2023-24 + 2024-25 only), and FGA reconciliation
against DUCK-02 player-game box totals. Writes tables/shots_summary.json."""
import json

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

BEEZY = "/home/hatch/workspace/beezy"
OUT = f"{BEEZY}/nba-advanced/tables"
DUCK02 = f"{BEEZY}/refit-program/duck02"
SEASONS = ("2023-24", "2024-25", "2025-26")

shots = pd.read_parquet(f"{OUT}/shots.parquet")
summary = {}
d = (shots["dist_ft"] - shots["feed_dist_ft"]).abs()
summary["coord_validation"] = dict(
    n=int(len(shots)), median_abs_diff_ft=float(d.median()),
    pct_within_1ft=float((d <= 1.0).mean()))

ZONES = ["restricted_area", "paint", "mid_range", "corner_3", "above_break_3"]
TYPES = ["dunk", "layup", "tip", "floater", "hook", "jump_other"]

def design(df):
    X = pd.DataFrame(index=df.index)
    X["dist"] = df["dist_ft"]
    X["dist2"] = df["dist_ft"] ** 2
    X["logdist"] = np.log1p(df["dist_ft"])
    X["clock"] = df["shot_clock_rem"]
    X["clock_missing"] = df["clock_missing"]
    for z in ZONES[1:]:
        X[f"zone_{z}"] = (df["zone"] == z).astype(int)
    for t in TYPES[1:]:
        X[f"type_{t}"] = (df["type_group"] == t).astype(int)
    return X

fit_mask = (shots["season_type"] == "regular_season") & (~shots["is_heave"])
train = shots[fit_mask & shots["season"].isin(["2023-24", "2024-25"])]
test = shots[fit_mask & (shots["season"] == "2025-26")]
m = LogisticRegression(C=1e6, max_iter=2000)
m.fit(design(train), train["made"].astype(int))
p = m.predict_proba(design(test))[:, 1]
y = test["made"].astype(int)
cal = (pd.DataFrame({"dec": pd.qcut(p, 10, duplicates="drop"), "p": p, "y": y})
       .groupby("dec", observed=True).mean())
summary["xfg_holdout_2025_26"] = dict(
    n=int(len(test)), auc=float(roc_auc_score(y, p)),
    logloss=float(log_loss(y, p)), brier=float(brier_score_loss(y, p)),
    base_rate=float(y.mean()),
    calibration_deciles=[(round(float(a), 3), round(float(b), 3))
                         for a, b in zip(cal["p"], cal["y"])])

con = duckdb.connect()
pg = con.execute(f"""
select person_id, season, sum(fga) as fga_box
from '{DUCK02}/player_game_repaired.parquet'
where season in {SEASONS} and season_type = 'regular_season'
group by 1, 2
""").fetchdf()
agg = pd.read_parquet(f"{OUT}/shot_quality.parquet")[["person_id", "season", "fga"]]
rec = agg.merge(pg, on=["person_id", "season"], how="outer", indicator=True)
both = rec[rec["_merge"] == "both"]
summary["fga_reconciliation"] = dict(
    player_seasons_both=int(len(both)),
    player_seasons_events_only=int((rec["_merge"] == "left_only").sum()),
    player_seasons_box_only=int((rec["_merge"] == "right_only").sum()),
    pct_exact_fga=float((both["fga"] == both["fga_box"]).mean()),
    mean_abs_fga_diff=float((both["fga"] - both["fga_box"]).abs().mean()),
    total_fga_events=int(both["fga"].sum()), total_fga_box=int(both["fga_box"].sum()))
summary["shots_banked"] = int(len(shots))
print(json.dumps(summary, indent=1, default=str))
with open(f"{OUT}/shots_summary.json", "w") as fh:
    json.dump(summary, fh, indent=1, default=str)
