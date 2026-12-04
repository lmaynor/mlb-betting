#!/usr/bin/env python3
"""Vectorized batch prediction from causal states. Same math as
predict.py (validated against it and against preds_v21a), grouped by
(season, cutoff date) so each state row is blended once per group.
k_h / k_a may be scalars or per-game arrays (Rank 2 prior-trust)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from predict import load_state  # noqa: E402


def _b(adj, gp, k, prior):
    return (gp * adj + k * prior) / (gp + k)


def batch_predict(games, cutoffs, g0=3.0, k_h=None, k_a=None, s3=0.80, w_ff=0.0):
    n = len(games)
    cut = pd.to_datetime(pd.Series(np.asarray(cutoffs))).dt.date
    cut_day = np.array([np.datetime64(d, "D").astype(np.int64) for d in cut])
    kh = np.full(n, g0) if k_h is None else np.broadcast_to(np.asarray(k_h, float), (n,)).copy()
    ka = np.full(n, g0) if k_a is None else np.broadcast_to(np.asarray(k_a, float), (n,)).copy()
    cols = ["margin_spine", "total_spine", "margin_ff", "total_ff", "margin_ex", "total_ex",
            "poss_exp", "gp_h", "gp_a", "off_h", "def_h", "off_a", "def_a",
            "tov_o_h", "tov_d_h", "orb_o_h", "orb_d_h", "ftr_o_h", "ftr_d_h",
            "tov_o_a", "tov_d_a", "orb_o_a", "orb_d_a", "ftr_o_a", "ftr_d_a",
            "bench_h", "bench_a", "cont_h", "cont_a", "r3_h", "r3_a", "pace_h", "pace_a"]
    out = {c: np.full(n, np.nan) for c in cols}
    seasons = games.season.values.astype(int)
    home = games.home_id.values.astype(int)
    away = games.away_id.values.astype(int)
    keys = pd.DataFrame({"s": seasons, "c": cut_day, "i": np.arange(n)})
    for (s, c), grp in keys.groupby(["s", "c"]):
        st = load_state(int(s))
        z = st["z"]
        r = min(int(np.searchsorted(st["dates"], c, side="left")), len(st["dates"]) - 1)
        idx = grp.i.values
        ih = np.array([st["tix"][t] for t in home[idx]])
        ia = np.array([st["tix"][t] for t in away[idx]])
        gp_all = z["gp"][r]
        lg, lgx = st["lg"], st["lg_x"][s3]
        res = {}
        for tag, ii, kk in [("h", ih, kh[idx]), ("a", ia, ka[idx])]:
            g = gp_all[ii]
            res[f"off_{tag}"] = _b(z["adj_off"][r][ii], g, kk, z["prior_off"][ii])
            res[f"def_{tag}"] = _b(z["adj_def"][r][ii], g, kk, z["prior_def"][ii])
            pace_raw = np.where(g > 0, z["pace_sum"][r][ii] / np.maximum(g, 1), z["prior_pace"][ii])
            res[f"pace_{tag}"] = (g * pace_raw + kk * z["prior_pace"][ii]) / (g + kk)
            res[f"gp_{tag}"] = g
            res[f"xoff_{tag}"] = _b(z[f"xoff_{s3}"][r][ii], g, kk, z["prior_off"][ii] - lg["eff"] + lgx)
            res[f"xdef_{tag}"] = _b(z[f"xdef_{s3}"][r][ii], g, kk, z["prior_def"][ii] - lg["eff"] + lgx)
            for f in ["tov", "orb", "ftr"]:
                res[f"{f}_o_{tag}"] = _b(z[f"{f}_o"][r][ii], g, kk, z[f"fp_{f}_o"][ii])
                res[f"{f}_d_{tag}"] = _b(z[f"{f}_d"][r][ii], g, kk, z[f"fp_{f}_d"][ii])
            bd, bn = z["bench_den"][r][ii], z["bench_num"][r][ii]
            res[f"bench_{tag}"] = np.where(bd > 0, bn / np.maximum(bd, 1e-9), np.nan)
            cd, cn = z["cont_den"][r][ii], z["cont_num"][r][ii]
            res[f"cont_{tag}"] = np.where(cd > 0, cn / np.maximum(cd, 1e-9), np.nan)
            rd, rn = z["r3_den"][r][ii], z["r3_num"][r][ii]
            res[f"r3_{tag}"] = np.where(rd > 0, rn / np.maximum(rd, 1e-9), np.nan)
        pe = res["pace_h"] * res["pace_a"] / lg["pace"]
        res["poss_exp"] = pe
        res["margin_spine"] = (res["off_h"] + res["def_a"] - res["off_a"] - res["def_h"]) * pe / 100.0
        res["total_spine"] = (res["off_h"] + res["def_a"] + res["off_a"] + res["def_h"]
                              - 2 * lg["eff"]) * pe / 100.0
        res["margin_ff"] = (res["xoff_h"] + res["xdef_a"] - res["xoff_a"] - res["xdef_h"]) * pe / 100.0
        res["total_ff"] = (res["xoff_h"] + res["xdef_a"] + res["xoff_a"] + res["xdef_h"]
                           - 2 * lgx) * pe / 100.0
        res["margin_ex"] = (1 - w_ff) * res["margin_spine"] + w_ff * res["margin_ff"]
        res["total_ex"] = (1 - w_ff) * res["total_spine"] + w_ff * res["total_ff"]
        for cname in cols:
            out[cname][idx] = res[cname]
    return pd.DataFrame(out, index=games.index)
