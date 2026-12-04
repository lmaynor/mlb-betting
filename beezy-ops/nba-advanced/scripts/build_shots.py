#!/usr/bin/env python3
"""BNK: NBA advanced layer, part 3. Shot-location bank + expected FG% model.

Source: our own banked play-by-play events (nbastats_v3 feed) in
~/workspace/beezy/live-sniper-signals/nba/data/events/ — every FG attempt
carries legacy shot coordinates (tenths of a foot, hoop at origin) and a
feed distance. No stats.nba.com pull is needed (and that host is unreachable
from this VM in any case).

xFG model (exact spec): logistic regression (sklearn, lbfgs, C=1e6 i.e.
effectively unpenalized, features standardized) on non-heave regular-season
attempts with features: distance (ft, from coordinates), distance^2,
log1p(distance), zone indicators (restricted area / paint / mid-range /
corner 3 / above-break 3), shot-type group (dunk / layup / tip / floater /
hook / jump-other, from the feed subtype), shot clock remaining (clipped
0-24, median-imputed with a missingness flag). Fit on 2023-24 + 2024-25,
honestly evaluated on 2025-26, then refit on all three seasons for the
banked xfg values (in-sample descriptive for the fit seasons; stated in the
report). Heaves (feed flag) are banked but excluded from fit and from the
headline player aggregates (counted separately).

Outputs:
  tables/shots.parquet             one row per FGA with xfg
  tables/shot_quality.parquet      player-season shot quality vs shot making
Prints a JSON summary (coordinate validation, model metrics, FGA
reconciliation vs DUCK-02 player-game box totals) to stdout.
"""
import json

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

BEEZY = "/home/hatch/workspace/beezy"
NB = f"{BEEZY}/live-sniper-signals/nba/data"
DUCK02 = f"{BEEZY}/refit-program/duck02"
OUT = f"{BEEZY}/nba-advanced/tables"
SEASONS = ("2023-24", "2024-25", "2025-26")

con = duckdb.connect()
con.execute("set memory_limit='3GB'; set threads=2")
EV = f"read_parquet('{NB}/events/*/*/data.parquet', hive_partitioning=true, union_by_name=true)"

shots = con.execute(f"""
select game_id, season, season_type, period, clock_seconds,
       person_id, player_name, team_id, team_tricode,
       event_type, event_subtype as subtype,
       shot_x_legacy / 10.0 as x_ft, shot_y_legacy / 10.0 as y_ft,
       shot_distance_ft as feed_dist_ft,
       sqrt(power(shot_x_legacy, 2) + power(shot_y_legacy, 2)) / 10.0 as dist_ft,
       shot_clock_rem, is_heave,
       case when event_type like 'FG_MAKE%' then true else false end as made,
       case when event_type like '%3PT' then 3 else 2 end as shot_value,
       points_scored
from {EV}
where season in {SEASONS} and event_type like 'FG_%'
""").fetchdf()

summary = {}
d = (shots["dist_ft"] - shots["feed_dist_ft"]).abs()
summary["coord_validation"] = dict(
    n=len(shots), median_abs_diff_ft=float(d.median()),
    pct_within_1ft=float((d <= 1.0).mean()))

def zone(df):
    out = np.full(len(df), "mid_range", dtype=object)
    is3 = df["shot_value"].to_numpy() == 3
    corner = is3 & (df["x_ft"].abs().to_numpy() >= 22.0) & (df["y_ft"].to_numpy() <= 10.0)
    out[is3] = "above_break_3"
    out[corner] = "corner_3"
    ra = (~is3) & (df["dist_ft"].to_numpy() <= 4.0)
    paint = (~is3) & ~ra & (df["x_ft"].abs().to_numpy() <= 8.0) & (df["y_ft"].to_numpy() <= 14.0)
    out[ra] = "restricted_area"
    out[paint] = "paint"
    return out

def type_group(s):
    s = str(s).lower()
    if "dunk" in s:
        return "dunk"
    if "layup" in s:
        return "layup"
    if "tip" in s:
        return "tip"
    if "floating" in s or "floater" in s:
        return "floater"
    if "hook" in s:
        return "hook"
    return "jump_other"

shots["zone"] = zone(shots)
shots["type_group"] = shots["subtype"].apply(type_group)
shots["clock_missing"] = shots["shot_clock_rem"].isna().astype(int)
med_clock = shots["shot_clock_rem"].median()
shots["shot_clock_rem"] = shots["shot_clock_rem"].clip(0, 24).fillna(med_clock)

FEATURES_ZONES = ["restricted_area", "paint", "mid_range", "corner_3", "above_break_3"]
FEATURES_TYPES = ["dunk", "layup", "tip", "floater", "hook", "jump_other"]

def design(df):
    X = pd.DataFrame(index=df.index)
    X["dist"] = df["dist_ft"]
    X["dist2"] = df["dist_ft"] ** 2
    X["logdist"] = np.log1p(df["dist_ft"])
    X["clock"] = df["shot_clock_rem"]
    X["clock_missing"] = df["clock_missing"]
    for z in FEATURES_ZONES[1:]:
        X[f"zone_{z}"] = (df["zone"] == z).astype(int)
    for t in FEATURES_TYPES[1:]:
        X[f"type_{t}"] = (df["type_group"] == t).astype(int)
    return X

fit_mask = (shots["season_type"] == "regular_season") & (~shots["is_heave"])
train = shots[fit_mask & shots["season"].isin(["2023-24", "2024-25"])]
test = shots[fit_mask & (shots["season"] == "2025-26")]

def fit(df):
    m = LogisticRegression(C=1e6, max_iter=2000)
    m.fit(design(df), df["made"].astype(int))
    return m

m_tr = fit(train)
p_te = m_tr.predict_proba(design(test))[:, 1]
y_te = test["made"].astype(int)
dec = pd.qcut(p_te, 10, duplicates="drop")
cal = pd.DataFrame({"dec": dec, "p": p_te, "y": y_te}).groupby("dec", observed=True).mean()
summary["xfg_holdout_2025_26"] = dict(
    n=int(len(test)), auc=float(roc_auc_score(y_te, p_te)),
    logloss=float(log_loss(y_te, p_te)), brier=float(brier_score_loss(y_te, p_te)),
    base_rate=float(y_te.mean()),
    calibration_deciles=[(round(float(a), 3), round(float(b), 3))
                         for a, b in zip(cal["p"], cal["y"])])

m_all = fit(shots[fit_mask])
shots["xfg"] = m_all.predict_proba(design(shots))[:, 1]
shots["expected_pts"] = shots["xfg"] * shots["shot_value"]
shots["pts_above_expected"] = shots["points_scored"] - shots["expected_pts"]
shots.to_parquet(f"{OUT}/shots.parquet", index=False)

reg = shots[fit_mask].copy()
agg = reg.groupby(["person_id", "season"], as_index=False).agg(
    player_name=("player_name", "first"), fga=("made", "size"), fgm=("made", "sum"),
    fg_pct=("made", "mean"), xfg_mean=("xfg", "mean"),
    pts_above_expected=("pts_above_expected", "sum"),
    heaves=("is_heave", "sum"))
for val in (2, 3):
    sub = reg[reg["shot_value"] == val].groupby(["person_id", "season"]).agg(
        fga_v=("made", "size"), fg_pct_v=("made", "mean"), xfg_v=("xfg", "mean"))
    agg = agg.merge(sub, on=["person_id", "season"], how="left",
                    suffixes=("", f"_{val}"))
    agg = agg.rename(columns={"fga_v": f"fga{val}", "fg_pct_v": f"fg_pct{val}",
                              "xfg_v": f"xfg{val}"})
agg["making_pct_pts"] = 100 * (agg["fg_pct"] - agg["xfg_mean"])
agg["efg_pct"] = (agg["fgm"] + 0.5 * reg[reg["shot_value"] == 3].groupby(
    ["person_id", "season"])["made"].sum().reindex(
    pd.MultiIndex.from_frame(agg[["person_id", "season"]])).to_numpy()) / agg["fga"]
agg.to_parquet(f"{OUT}/shot_quality.parquet", index=False)

# FGA reconciliation vs DUCK-02 player-game box totals (regular season)
pg = con.execute(f"""
select person_id, season, sum(fga) as fga_box, sum(fgm) as fgm_box
from '{DUCK02}/player_game_repaired.parquet'
where season in {SEASONS} and season_type = 'regular_season'
group by 1, 2
""").fetchdf()
rec = agg.merge(pg, on=["person_id", "season"], how="outer", indicator=True)
both = rec[rec["_merge"] == "both"]
summary["fga_reconciliation"] = dict(
    player_seasons_both=int(len(both)),
    player_seasons_events_only=int((rec["_merge"] == "left_only").sum()),
    player_seasons_box_only=int((rec["_merge"] == "right_only").sum()),
    pct_exact_fga=float((both["fga"] == both["fga_box"]).mean()),
    mean_abs_fga_diff=float((both["fga"] - both["fga_box"]).abs().mean()),
    total_fga_events=int(both["fga"].sum()), total_fga_box=int(both["fga_box"].sum()))
summary["shot_quality_rows"] = len(agg)
summary["shots_banked"] = len(shots)
with open(f"{OUT}/shots_summary.json", "w") as fh:
    json.dump(summary, fh, indent=1, default=str)
print(json.dumps(summary, indent=1, default=str))
