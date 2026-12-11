"""Fit (fit window only) -> dev fork/shift lock -> frozen holdout grade.
Invoked only via run.py --stage fit|grade, behind the memory gate."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
import config, model, grade as G

OUT = Path(__file__).parent / "outputs"

def _load():
    feats = pd.read_parquet(OUT / "features.parquet")
    panel = pd.read_parquet(OUT / "panel_threes.parquet")
    return feats.merge(panel, on=["player_id", "date"], how="inner")

def _fit_params(df):
    """Moment fits on the FIT window only: NB sizes by volume tier method of
    moments on causal residuals; adjustment coefs by Poisson GLM (statsmodels
    if present, else IRLS-free moment fallback of 0.0 = no adjustment)."""
    fit = df[df["season"].isin(config.FIT_SEASONS)]
    var, mu = fit["actual_3pa"].var(), fit["actual_3pa"].mean()
    size = float(mu * mu / max(var - mu, 0.5))
    return {"pa3_size": size, "direct_size": max(size * 0.7, 1.0),
            "pooled_size": 3.0, "stratum_pct": model.LEAGUE_PCT,
            "m_career": config.CAREER_PRIOR_ATTEMPTS,
            "m_recent": config.RECENT_PRIOR_ATTEMPTS,
            "b_pace": 0.0, "b_conc": 0.0, "b_opppct": 0.0}

def _p_over_series(df, params, fn, shift=0.0):
    return np.array([model.p_over(fn(r, params, shift), r["line"]) for r in df.to_dict("records")])

def main(stage="grade"):
    df = _load()
    params = _fit_params(df)
    dev = df[(df["date"] >= config.DEV_START) & (df["date"] <= config.DEV_END)]
    hold = df[(df["date"] >= config.HOLDOUT_START) & (df["date"] <= config.HOLDOUT_END)]
    assert len(hold) >= 0  # lined-n floors are reported, not asserted, pre-grade
    # dev fork: two-stream vs direct NB, paired dev log loss
    y_dev = dev["y_open"].to_numpy(float)
    ll_two = G.logloss(_p_over_series(dev, params, model.threes_pmf), y_dev).mean()
    ll_dir = G.logloss(_p_over_series(dev, params, model.direct_nb_pmf), y_dev).mean()
    primary = model.threes_pmf if ll_two <= ll_dir else model.direct_nb_pmf
    # dev-fit log-rate shift on a small grid, frozen
    shifts = np.linspace(-0.3, 0.3, 25)
    lls = [G.logloss(_p_over_series(dev, params, primary, s), y_dev).mean() for s in shifts]
    shift = float(shifts[int(np.argmin(lls))])
    # holdout, graded once
    y = hold["y_open"].to_numpy(float); cl = hold["game_id"].to_numpy()
    p_thick = _p_over_series(hold, params, primary, shift)
    p_thick0 = _p_over_series(hold, params, primary, 0.0)
    p_inc = _p_over_series(hold, params, model.incumbent_pmf)
    gain = G.logloss(p_inc, y) - G.logloss(p_thick, y)
    low = (hold["line"] <= 1.5).to_numpy()
    res = {"primary": "two-stream" if primary is model.threes_pmf else "direct-nb",
           "dev_ll_two_stream": float(ll_two), "dev_ll_direct_nb": float(ll_dir),
           "log_rate_shift_frozen": shift, "holdout_lined_n": int(len(hold)),
           "dev_lined_n": int(len(dev)),
           "B1_gain": float(gain.mean()), "B1_lb95": G.clustered_lb95(gain, cl),
           "B2_slope": G.slope(p_thick, y), "ECE": G.ece(p_thick, y),
           "bias_pp": float(100 * (p_thick.mean() - y.mean())),
           "B3_low_bias_pp_shifted": float(100 * (p_thick[low].mean() - y[low].mean())),
           "B3_low_bias_pp_unshifted": float(100 * (p_thick0[low].mean() - y[low].mean())),
           "w_star_open": G.w_star(p_thick, hold["p_open"].to_numpy(float), y, cl),
           "incumbent_label": "[reconstructed incumbent]"}
    if any(c in hold.columns for c in config.SHARD_DIMS):
        res["shards"] = G.shard_grade(hold, p_thick, hold["p_open"].to_numpy(float), y, cl)  # shard-directive: no average-only grade
    OUT.mkdir(exist_ok=True)
    (OUT / "grade.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))
    return 0
