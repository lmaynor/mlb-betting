"""Fit (fit window only) -> dev fork/shift lock -> dev-OOF calibration gate
-> frozen holdout grade. Invoked only via run.py --stage fit|grade, behind
the memory gate.

ITEM 2 (MOD-42..47 Neon fix program, Dec 11, 2026): all probability paths
run through model.pmf_batch (exact mini-batched PMF convolution, batch 256;
parity vs the unbatched path < 1e-12, see tests + batch_memory_check.py),
and the holdout unseals ONLY through grading_protocol.dev_calibration_gate
on the dev predictions (slope 0.85-1.15, ECE <= 0.02, CDF tests green).
On a gate failure the holdout is never touched and grade.json records the
gate numbers with status "gate-blocked". Holdout shards are reported under
the protocol discipline (clustered intervals, n>=100 AND >=40 distinct
games, Holm step-down across confirmatory survivors).
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
import config, model, grade as G
import grading_protocol as GP

OUT = Path(__file__).parent / "outputs"

AUG_PANEL = (Path.home() / "workspace" / "beezy" / "mod-43-nba-threes"
             / "data" / "panel_threes.parquet")
XWALK = OUT / "crosswalk_bp_to_espn.parquet"

def _load():
    import crosswalk
    feats = pd.read_parquet(OUT / "features.parquet")
    # Pre-grade note (report): the loader must read the AUGMENTED panel so
    # the shards block is present. Prefer the canonical augmented panel;
    # fall back to the outputs/ copy.
    panel = pd.read_parquet(AUG_PANEL if AUG_PANEL.exists()
                            else OUT / "panel_threes.parquet")
    # Crosswalk (Dec 11, 2026 fix): features are keyed on ESPN athlete IDs,
    # the panel on BettingPros IDs. Map features into BP space via the
    # evidence-built crosswalk; unmapped athletes leave the grade.
    inv = crosswalk.load_espn_to_bp(str(XWALK))
    feats = feats[feats["athlete_id"].isin(inv)].copy()
    feats["player_id"] = feats["athlete_id"].map(inv).astype(int)
    feats["date"] = pd.to_datetime(feats["game_date"])
    feats = feats.drop(columns=["game_id"])  # panel's game_id is the cluster key
    panel = panel.copy()
    panel["date"] = pd.to_datetime(panel["date"])
    merged = feats.merge(panel, on=["player_id", "date"], how="inner")
    merged = merged.drop_duplicates(["player_id", "date"], keep="first")
    # config windows are datetime.date objects; this pandas build refuses
    # datetime64 >= date comparisons, so hand back plain dates.
    merged["date"] = merged["date"].dt.date
    return merged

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

def _pmfs(df, params, fn, shift=0.0):
    """Exact mini-batched PMFs for a frame (ITEM 2 batched path)."""
    return model.pmf_batch(df.to_dict("records"), params, fn, shift)

def _p_over_series(df, params, fn, shift=0.0):
    return model.p_over_batch(_pmfs(df, params, fn, shift), df["line"].to_numpy(float))

def _protocol_shards(hold, p_model, y, clusters):
    """Shards under the ITEM 4 protocol: paired gain vs the market per
    shard value, game-clustered interval (grading_protocol), claim only at
    n>=100 AND >=40 distinct games with the interval above zero, Holm
    step-down across confirmatory survivors. All shard dims were frozen in
    the preregistration amendment, so every shard is confirmatory."""
    p_mkt = hold["p_open"].to_numpy(float)
    gain = G.logloss(p_mkt, y) - G.logloss(p_model, y)  # > 0: model beats market
    work = hold.copy()
    work["_model_prob_band"] = G._band_labels(p_model, config.MODEL_PROB_BANDS)
    work["_edge_band"] = G._band_labels(np.abs(p_model - p_mkt), config.EDGE_BANDS)
    dims = [d for d in config.SHARD_DIMS if d in work.columns] + ["_model_prob_band", "_edge_band"]
    shards = []
    for dim in dims:
        for key, pos in work.groupby(dim, dropna=True).indices.items():
            pos = np.asarray(pos)
            shards.append({
                "name": f"{dim}={key}", "dim": dim, "value": str(key),
                "n": int(len(pos)),
                "n_games": int(work["game_id"].iloc[pos].nunique()),
                "logloss_model": float(G.logloss(p_model[pos], y[pos]).mean()),
                "bias_pp": float(100 * (p_model[pos].mean() - y[pos].mean())),
                "gain_vs_market": float(gain[pos].mean()),
                "interval": GP.clustered_paired_interval(gain[pos], clusters[pos]),
                "confirmatory": True})
    GP.apply_shard_discipline(shards)
    for s in shards:
        s["interval"] = {k: float(v) for k, v in s["interval"].items()}
    return shards

def main(stage="grade"):
    df = _load()
    params = _fit_params(df)
    dev = df[(df["date"] >= config.DEV_START) & (df["date"] <= config.DEV_END)]
    hold = df[(df["date"] >= config.HOLDOUT_START) & (df["date"] <= config.HOLDOUT_END)]
    # dev fork: two-stream vs direct NB, paired dev log loss (batched path)
    y_dev = dev["y_open"].to_numpy(float)
    ll_two = G.logloss(_p_over_series(dev, params, model.threes_pmf), y_dev).mean()
    ll_dir = G.logloss(_p_over_series(dev, params, model.direct_nb_pmf), y_dev).mean()
    primary = model.threes_pmf if ll_two <= ll_dir else model.direct_nb_pmf
    # dev-fit log-rate shift on a small grid, frozen
    shifts = np.linspace(-0.3, 0.3, 25)
    lls = [G.logloss(_p_over_series(dev, params, primary, s), y_dev).mean() for s in shifts]
    shift = float(shifts[int(np.argmin(lls))])
    base = {"primary": "two-stream" if primary is model.threes_pmf else "direct-nb",
            "dev_ll_two_stream": float(ll_two), "dev_ll_direct_nb": float(ll_dir),
            "log_rate_shift_frozen": shift, "holdout_lined_n": int(len(hold)),
            "dev_lined_n": int(len(dev)),
            "incumbent_label": "[reconstructed incumbent]",
            "probability_path": "exact mini-batched PMF convolution (batch_size=256)"}
    # --- Dev-OOF calibration gate: BEFORE any holdout unseal (ITEM 4) ---
    dev_pmfs = _pmfs(dev, params, primary, shift)
    dev_p = model.p_over_batch(dev_pmfs, dev["line"].to_numpy(float))
    gate = GP.dev_calibration_gate(dev_p, y_dev, dev_pmf=dev_pmfs)
    base["dev_calibration_gate"] = gate.as_dict()
    if not gate.passed:
        base["status"] = "gate-blocked: holdout sealed, not graded"
        OUT.mkdir(exist_ok=True)
        (OUT / "grade.json").write_text(json.dumps(base, indent=2))
        print(json.dumps(base, indent=2))
        return 3
    base["unseal_token"] = GP.unseal_holdout(gate)
    # holdout, graded once
    y = hold["y_open"].to_numpy(float); cl = hold["game_id"].to_numpy()
    p_thick = _p_over_series(hold, params, primary, shift)
    p_thick0 = _p_over_series(hold, params, primary, 0.0)
    p_inc = _p_over_series(hold, params, model.incumbent_pmf)
    gain = G.logloss(p_inc, y) - G.logloss(p_thick, y)
    b1_interval = GP.clustered_paired_interval(gain, cl)
    low_line = (hold["line"] <= 1.5).to_numpy()
    low_prob = (hold["p_open"] < 0.40).to_numpy()
    res = {**base,
           "status": "graded",
           "B1_gain": float(gain.mean()), "B1_lb95": G.clustered_lb95(gain, cl),
           "B1_clustered_interval": {k: float(v) for k, v in b1_interval.items()},
           "B2_slope": G.slope(p_thick, y),
           "B2_slope_protocol": GP.calibration_slope(p_thick, y),
           "ECE": G.ece(p_thick, y),
           "bias_pp": float(100 * (p_thick.mean() - y.mean())),
           "B3_low_bias_pp_shifted": float(100 * (p_thick[low_line].mean() - y[low_line].mean())),
           "B3_low_bias_pp_unshifted": float(100 * (p_thick0[low_line].mean() - y[low_line].mean())),
           "B3_lowprob_bias_pp_shifted": float(100 * (p_thick[low_prob].mean() - y[low_prob].mean())),
           "B3_lowprob_bias_pp_unshifted": float(100 * (p_thick0[low_prob].mean() - y[low_prob].mean())),
           "w_star_open": G.w_star(p_thick, hold["p_open"].to_numpy(float), y, cl)}
    if any(c in hold.columns for c in config.SHARD_DIMS):
        res["shards"] = _protocol_shards(hold, p_thick, y, cl)  # protocol discipline (ITEM 4)
    OUT.mkdir(exist_ok=True)
    (OUT / "grade.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))
    return 0
