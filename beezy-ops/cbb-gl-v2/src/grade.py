#!/usr/bin/env python3
"""Grading helpers for the v2 stages. All stage-vs-stage comparisons are
paired per game on identical rows, SEs from the frame's game-clustered
bootstrap (one row per game, so clusters are games). Frozen links throughout
(RUL-20261202-F): the stage machinery never refits a distribution.
"""
import numpy as np
import pandas as pd

import common as C
import frame as F


def prob_metrics(df):
    """ML probability-frame metrics from pred_margin (frozen link)."""
    p = C.wp(df.pred_margin.values)
    y = df.home_win.values.astype(float)
    slope, bias = F.calib_slope_bias(y, p)
    return {"n": int(len(df)), "ll": float(C.ll_of(p, y).mean()),
            "ece": F.ece(y, p), "slope": slope, "bias_pp": bias}


def priced_join(preds, panels):
    """preds: games frame with pred_margin / pred_total. Returns the joined
    frame with model market probabilities and outcomes per market."""
    df = preds.join(panels, on="game_id", how="inner").copy()
    df["p_model_ml"] = C.wp(df.pred_margin.values)
    T = -df.cons_spread.to_numpy()
    df["p_model_sp"] = C.cover_prob(df.pred_margin.values, T)
    df["y_sp"] = np.where(df.margin.values > T, 1.0,
                          np.where(df.margin.values < T, 0.0, np.nan))
    df["p_model_to"] = C.over_prob(df.pred_total.values, df.cons_total.values)
    df["y_to"] = np.where(df.total.values > df.cons_total.values, 1.0,
                          np.where(df.total.values < df.cons_total.values, 0.0, np.nan))
    return df


def market_lls(df):
    """Model LLs per market on the priced populations (NaN-consensus rows and
    pushes excluded exactly as the v1 price grade)."""
    out = {}
    m = df.dropna(subset=["p_cons_ml"])
    out["ml"] = {"n": int(len(m)), "ll": float(C.ll_of(m.p_model_ml, m.home_win).mean())}
    s = df.dropna(subset=["p_cons_sp", "y_sp"])
    out["spread"] = {"n": int(len(s)), "ll": float(C.ll_of(s.p_model_sp, s.y_sp).mean())}
    t = df.dropna(subset=["p_cons_to", "y_to"])
    out["total"] = {"n": int(len(t)), "ll": float(C.ll_of(t.p_model_to, t.y_to).mean())}
    return out


def _paired_ll(df, pcol_new, pcol_old, ycol, cons_col):
    d = df.dropna(subset=[cons_col, ycol])
    diff = C.ll_of(d[pcol_old], d[ycol]) - C.ll_of(d[pcol_new], d[ycol])
    mean, se, lo, hi = C.paired(np.asarray(diff), d.game_id.values)
    return {"n": int(len(d)), "gain": mean, "se": se, "lo": lo, "hi": hi,
            "z": float(mean / se) if se > 0 else np.nan}


def compare_configs(new, old, panels):
    """Full paired stage comparison. new/old: games frames with pred_margin /
    pred_total for each config. Returns per-market paired gains of NEW vs OLD
    (positive = new is better), plus each config's calibration reads."""
    jn = priced_join(new, panels)
    jo = priced_join(old, panels)
    keep = ["game_id", "p_model_ml", "p_model_sp", "p_model_to"]
    m = jn[keep].merge(jo[keep], on="game_id", suffixes=("_n", "_o"))
    base = jn.set_index("game_id")
    m["home_win"] = base.home_win[m.game_id.values].values
    m["y_sp"] = base.y_sp[m.game_id.values].values
    m["y_to"] = base.y_to[m.game_id.values].values
    m["p_cons_ml"] = base.p_cons_ml[m.game_id.values].values
    m["p_cons_sp"] = base.p_cons_sp[m.game_id.values].values
    m["p_cons_to"] = base.p_cons_to[m.game_id.values].values
    res = {
        "ml": _paired_ll(m, "p_model_ml_n", "p_model_ml_o", "home_win", "p_cons_ml"),
        "spread": _paired_ll(m, "p_model_sp_n", "p_model_sp_o", "y_sp", "p_cons_sp"),
        "total": _paired_ll(m, "p_model_to_n", "p_model_to_o", "y_to", "p_cons_to"),
    }
    for tag, j in (("new", jn), ("old", jo)):
        mm = j.dropna(subset=["p_cons_ml"])
        slope, bias = F.calib_slope_bias(mm.home_win.values.astype(float),
                                         mm.p_model_ml.values)
        res[tag] = {"lls": market_lls(j), "ml_ece": F.ece(mm.home_win.values.astype(float),
                                                          mm.p_model_ml.values),
                    "ml_slope": slope, "ml_bias_pp": bias}
        s = j.dropna(subset=["p_cons_sp", "y_sp"])
        sslope, sbias = F.calib_slope_bias(s.y_sp.values, s.p_model_sp.values)
        res[tag]["spread_slope"] = sslope
        res[tag]["spread_bias_pp"] = sbias
        res[tag]["spread_ece"] = F.ece(s.y_sp.values, s.p_model_sp.values)
        t = j.dropna(subset=["p_cons_to", "y_to"])
        tslope, tbias = F.calib_slope_bias(t.y_to.values, t.p_model_to.values)
        res[tag]["total_slope"] = tslope
        res[tag]["total_bias_pp"] = tbias
        res[tag]["total_ece"] = F.ece(t.y_to.values, t.p_model_to.values)
    return res


def diagnostics(df):
    """Neutral-site mean residual (points) and monthly home-residual span on
    the pooled holdout graded population (pred_margin includes HCA)."""
    resid = df.margin.values - df.pred_margin.values
    neu = df.neutral.values.astype(bool)
    out = {"neutral_n": int(neu.sum()),
           "neutral_resid_mean": float(resid[neu].mean()) if neu.any() else np.nan,
           "neutral_resid_se": float(resid[neu].std(ddof=1) / np.sqrt(neu.sum())) if neu.any() else np.nan}
    home = df[~neu]
    hr = home.margin.values - home.pred_margin.values
    months = home.date.dt.month.values
    means = {}
    for mo in [11, 12, 1, 2, 3, 4]:
        if (months == mo).any():
            means[mo] = float(hr[months == mo].mean())
    out["monthly_home_resid"] = means
    out["monthly_span"] = float(max(means.values()) - min(means.values())) if means else np.nan
    return out
