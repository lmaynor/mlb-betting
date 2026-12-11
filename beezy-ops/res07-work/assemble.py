"""RES-07 assembly: per-candidate row frames -> frame.frame_metrics -> out/results.json.

Row frame schema for frame.py: date, cluster, y, p_cons, p_model,
best_over_odds, best_under_odds (American), med_over_dec, med_under_dec.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-main")
sys.path.insert(0, "/home/hatch/workspace/beezy/res07-work")
import frame as F  # noqa: E402
from mlb_core.odds import bettingpros_loader as L  # noqa: E402

W = "/home/hatch/workspace/beezy/res07-work"
OUT = os.path.join(W, "out")
RESULTS_PATH = os.path.join(OUT, "results.json")


def dec_to_am(dec: pd.Series) -> pd.Series:
    dec = dec.astype(float)
    return np.where(dec >= 2.0, (dec - 1.0) * 100.0, -100.0 / (dec - 1.0))


def save(results: dict):
    old = json.load(open(RESULTS_PATH)) if os.path.exists(RESULTS_PATH) else {}
    old.update(results)
    json.dump(old, open(RESULTS_PATH, "w"), indent=1, default=float)
    print("results.json keys:", len(old))


def run_windows(results: dict, name: str, rows: pd.DataFrame, c_live: float, override=None):
    rows = rows.copy()
    rows["season"] = F.season_of(rows["date"])
    for tag, sub in (("primary_2025", rows[rows["season"] == 2025]),
                     ("season_2024", rows[rows["season"] == 2024]),
                     ("pooled", rows)):
        if len(sub) < 30:
            continue
        ov = None
        if override is not None:
            ov = override.loc[sub.index].to_numpy()
        r = F.frame_metrics(sub, c_live, f"{name}|{tag}", blend_override=ov)
        results[f"{name}|{tag}"] = r
        print(f"{name}|{tag}: n={r['n']} LLgain {r['ll_gain_blend']:+.4f} ECE {r['ece_blend']:.4f} "
              f"c {r['c_refit']} task5 n={r['task5']['n']} ROIbest {r['task5']['roi_best']:+.3f} "
              f"ROImed {r['task5']['roi_med']:+.3f} res01med {r['res01_5']['roi_med']:+.3f}")


def sog(results: dict):
    d = pd.read_parquet(os.path.join(OUT, "sog_rows.parquet"))
    rows = pd.DataFrame({
        "date": d["date"], "cluster": d["date"], "y": d["y"].astype(float),
        "p_cons": d["cons_fair"], "p_model": d["p_v2"],
        "best_over_odds": d["best_over_odds"], "best_under_odds": d["best_under_odds"],
        "med_over_dec": d["med_over_dec"], "med_under_dec": d["med_under_dec"]})
    run_windows(results, "nhl_sog_c30", rows, 0.30)
    run_windows(results, "nhl_sog_frozen", rows, 0.30, override=d["p_blend_frozen"])


def nhl_trained(results: dict):
    from nhl.props import bp_eval as BE
    med = {s: pd.read_parquet(os.path.join(OUT, f"nhl_median_{s}.parquet"))
           for s in ("saves", "goals", "assists", "points")}
    base = os.path.join(OUT, "nhl_trained")
    served = {"saves": "noxg", "goals": "xg_exp", "assists": "xg_exp"}
    frames = {}
    for stat, tag in served.items():
        p = pd.read_parquet(os.path.join(base, f"props_{stat}_{tag}.parquet"))
        frames[stat] = p
    # served points = coherent goals+assists mus with the points model's own alpha
    preds = []
    for stat, tag in (("goals", "xg_exp"), ("assists", "xg_exp"), ("points", "xg_exp")):
        pr = pd.read_parquet(os.path.join(base, f"pred_{stat}_{tag}.parquet"))
        pr = pr.assign(stat=stat)
        preds.append(pr)
    from nhl.props.trained import coherent_points
    coh = coherent_points(pd.concat(preds, ignore_index=True))
    pts_pred = coh[coh["stat"] == "points"][["game_id", "player_id", "mu", "alpha"]]
    p_pts = pd.read_parquet(os.path.join(base, "props_points_xg_exp.parquet"))
    p_pts = p_pts.drop(columns=["p_model", "mu", "alpha"], errors="ignore")
    frames["points"] = BE.attach_model(p_pts, pts_pred)
    weights = {"saves": 0.35, "goals": 0.37, "assists": 0.34, "points": 0.175}
    for stat, p in frames.items():
        p = p.copy()
        p["player_norm"] = p["player_name"].astype(str).map(L.norm_name)
        m = med[stat].rename(columns={"game_date": "game_date"})
        p = p.merge(m[["game_date", "player_norm", "line", "med_over_dec", "med_under_dec"]],
                    on=["game_date", "player_norm", "line"], how="left")
        cov = p["med_over_dec"].notna().mean()
        print(f"{stat}: median price coverage {cov:.3f} on {len(p)} props")
        rows = pd.DataFrame({
            "date": p["game_date"], "cluster": p["game_id"], "y": p["won_over"].astype(float),
            "p_cons": p["cons_fair"], "p_model": p["p_model"],
            "best_over_odds": p["best_over"], "best_under_odds": p["best_under"],
            "med_over_dec": p["med_over_dec"], "med_under_dec": p["med_under_dec"]})
        run_windows(results, f"nhl_trained_{stat}", rows, weights[stat])


def nba(results: dict):
    p = pd.read_parquet(os.path.join(OUT, "nba", "priced.parquet"))
    e = pd.read_parquet(os.path.join(OUT, "nba", "extras.parquet"))
    p = p[p["pregame"] & (~p["push"]) & p["over"].notna()].copy()
    m = p.merge(e, left_on=["event_id", "player_id", "bp_stat", "line"],
                right_on=["event_id", "player_id", "stat", "line"], how="left",
                suffixes=("", "_ex"))
    print("extras merge coverage:", m["best_o"].notna().mean(), "rows", len(m))
    weights = {"points": 0.06, "rebounds": 0.14, "threes": 0.07,
               "assists": 0.03, "pra": 0.06}
    for stat, c in weights.items():
        sub = m[m["stat"] == stat]
        if not len(sub):
            print("no rows for", stat, "| stats present:", sorted(m["stat"].unique()))
            continue
        rows = pd.DataFrame({
            "date": sub["game_date"], "cluster": sub["event_id"],
            "y": sub["over"].astype(float), "p_cons": sub["p_over_cons"],
            "p_model": sub["p_ship_noabs"],
            "best_over_odds": dec_to_am(sub["best_o"]), "best_under_odds": dec_to_am(sub["best_u"]),
            "med_over_dec": sub["med_o"], "med_under_dec": sub["med_u"]})
        rows["season"] = F.season_of(rows["date"])
        for tag, w in (("primary_2025", rows[rows["season"] == 2025]),
                       ("season_2024", rows[rows["season"] == 2024]),
                       ("pooled_2425", rows[rows["season"].isin([2024, 2025])])):
            if len(w) < 30:
                continue
            r = F.frame_metrics(w, c, f"nba_{stat}|{tag}")
            results[f"nba_{stat}|{tag}"] = r
            print(f"nba_{stat}|{tag}: n={r['n']} LLgain {r['ll_gain_blend']:+.4f} ECE {r['ece_blend']:.4f} "
                  f"c {r['c_refit']} task5 n={r['task5']['n']} ROIbest {r['task5']['roi_best']:+.3f} "
                  f"ROImed {r['task5']['roi_med']:+.3f} res01med {r['res01_5']['roi_med']:+.3f}")


if __name__ == "__main__":
    results = {}
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "sog"):
        sog(results)
    if which in ("all", "nba"):
        nba(results)
    if which in ("all", "nhl"):
        nhl_trained(results)
    save(results)
