#!/usr/bin/env python3
"""HCA fitting protocol (RUL-20261202-F Top-Tier #1), shared by V2_1 (engine
A) and V2_2 (engine B). Every fit is a function of a fit window of seasons
strictly before the fold season.

- h_0: mean walk-forward residual (margin - pred_raw) on non-neutral games
  where BOTH teams had >= GP_MIN games played (converged-ratings subset, so
  the November prior-convergence artifact that inflated v1's closed-form
  6.09 does not leak into the venue parameter). The all-games closed form
  (v1's estimator) is computed alongside for the record.
- h_conf_delta: conference minus non-conference mean residual after h_0,
  same subset.
- h_team: per-team home deviation after (h_0 + conf delta), empirical-Bayes
  shrunk toward zero deviation with strength k_hca:
      dev_i = (n_i * raw_dev_i) / (n_i + k_hca)
  which is the ruling's (n*h_raw + k*h_0)/(n + k) with the deviation taken
  net of h_0. k_hca is tuned strictly inside the fit window (fit on
  seasons < s-1, validate on season s-1 by frozen-link ML LL).
"""
import numpy as np
import pandas as pd

import common as C

GP_MIN = 8


def _conv_mask(df):
    return (~df.neutral.values.astype(bool)) & (np.minimum(df.gp_h, df.gp_a) >= GP_MIN)


def fit_h0(df):
    resid = (df.margin - df.pred_margin_raw).values
    m = _conv_mask(df)
    hn = (~df.neutral).astype(float).values
    allgames = float(hn @ resid / (hn @ hn))
    return {"h0": float(resid[m].mean()), "h0_allgames_closedform": allgames,
            "n_conv": int(m.sum())}


def fit_conf_delta(df, h0):
    resid = (df.margin - df.pred_margin_raw - h0 * (~df.neutral)).values
    m = _conv_mask(df) & df.conf_game.values.astype(bool)
    m0 = _conv_mask(df) & (~df.conf_game.values.astype(bool))
    if m.sum() < 50 or m0.sum() < 50:
        return {"conf_delta": 0.0, "n_conf": int(m.sum()), "n_nonconf": int(m0.sum())}
    return {"conf_delta": float(resid[m].mean() - resid[m0].mean()),
            "n_conf": int(m.sum()), "n_nonconf": int(m0.sum())}


def _team_devs(df, h0, conf_delta):
    hca = h0 * (~df.neutral) + conf_delta * (df.conf_game & ~df.neutral)
    resid = (df.margin - df.pred_margin_raw - hca).values
    home_mask = ~df.neutral.values.astype(bool)
    s = pd.DataFrame({"team": df.home_id.values[home_mask],
                      "resid": resid[home_mask]})
    g = s.groupby("team").resid.agg(["mean", "count"])
    return g["mean"].to_dict(), g["count"].to_dict()


def apply_hca(df, h0, conf_delta=0.0, team_dev=None, k_hca=None):
    """Returns the HCA points term for each row of df."""
    base = np.where(df.neutral.values.astype(bool), 0.0,
                    h0 + conf_delta * df.conf_game.values.astype(float))
    if team_dev is not None:
        raw, cnt = team_dev
        dev = np.array([raw.get(int(t), 0.0) for t in df.home_id.values])
        n = np.array([cnt.get(int(t), 0) for t in df.home_id.values], dtype=float)
        shrunk = np.where(n > 0, n * dev / (n + k_hca), 0.0)
        base = base + np.where(df.neutral.values.astype(bool), 0.0, shrunk)
    return base


def tune_k_hca(games_all, window_seasons, val_season, raw_col="pred_margin_raw",
               conf_delta_on=True, grid=(20.0, 40.0, 60.0, 100.0, 1e9)):
    """Fit h_0 (+conf) and team devs on window_seasons excluding val_season;
    pick k by frozen-link ML LL on val_season graded games."""
    inner = games_all[games_all.season.isin([s for s in window_seasons if s < val_season])]
    h0 = fit_h0(inner)["h0"]
    cd = fit_conf_delta(inner, h0)["conf_delta"] if conf_delta_on else 0.0
    devs = _team_devs(inner, h0, cd)
    val = games_all[(games_all.season == val_season) & games_all.graded].copy()
    res = {}
    for k in grid:
        hca = apply_hca(val, h0, cd, devs, k)
        p = C.wp(val.pred_margin_raw.values + hca)
        res[k] = float(C.ll_of(p, val.home_win.values).mean())
    best_k = min(res, key=res.get)
    return {"k": float(best_k), "val_ll_by_k": {str(k): v for k, v in res.items()},
            "inner_h0": h0, "inner_conf_delta": cd}
