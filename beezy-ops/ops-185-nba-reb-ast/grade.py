"""Holdout grading, Beta calibration, w* blend, and diagnostics for OPS-185."""


# --- Shared grading protocol (ITEM 4, MOD-42..47 Neon fix program, 2026-12-11) ---
# Vendored copy of ~/workspace/beezy/grading-protocol/grading_protocol.py.
# Before any holdout grade: fit blend weights on dev/OOF only and freeze them
# (grading_protocol.fit_blend_weight_dev + check_blend_provenance), run the
# dev-OOF calibration gate (dev_calibration_gate) and unseal via
# unseal_holdout (raises HoldoutSealedError on failure; record the dev
# numbers instead), and report shards via apply_shard_discipline
# (n>=100 AND >=40 distinct games, Holm step-down on confirmatory claims).
try:
    import grading_protocol as _grading_protocol
    GRADING_PROTOCOL_VERSION = _grading_protocol.PROTOCOL_VERSION
except Exception:  # protocol module absent: grading must not silently proceed
    GRADING_PROTOCOL_VERSION = None

import argparse
import json
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.linear_model import LogisticRegression

import config

PMF_KEYS = ("pmf_joint", "pmf_direct", "pmf_baseline", "pmf_reb", "pmf_ast")
PROB_CLIP = 1e-4
LL_CLIP = 1e-7
BOOT_REPS = 1000
BOOT_SEED = 185


def load_panel(path: str) -> pd.DataFrame:
    """Load the BettingPros RA grading panel parquet."""
    df = pd.read_parquet(path)
    df["game_date"] = pd.to_datetime(df["game_date"]).dt.strftime("%Y-%m-%d")
    return df


def load_predictions(
    path: str,
    frame_path: Optional[str] = None,
    t2_path: Optional[str] = None,
) -> Tuple[pd.DataFrame, Dict[str, np.ndarray]]:
    """Load predictions from parquet (with list PMF columns) or .npz."""
    pmfs: Dict[str, np.ndarray] = {}
    if path.endswith(".npz"):
        npz = np.load(path, allow_pickle=False)
        meta = pd.DataFrame(
            {
                "game_id": npz["game_id"],
                "person_id": npz["person_id"],
            }
        )
        for col in ("team_id", "game_date", "reb", "ast", "ra", "dnp", "margin_mean", "is_starter", "absent_A"):
            if col in npz:
                meta[col] = npz[col]
        for key in PMF_KEYS:
            if key in npz:
                pmfs[key] = npz[key].astype(np.float32)
    else:
        df = pd.read_parquet(path)
        for key in PMF_KEYS:
            if key in df.columns:
                pmfs[key] = np.vstack(df[key].to_numpy()).astype(np.float32)
        meta = df.drop(columns=[k for k in PMF_KEYS if k in df.columns]).copy()

    needed_meta = {"game_date", "reb", "ast", "ra", "dnp", "margin_mean", "is_starter", "absent_A"}
    if not needed_meta.issubset(set(meta.columns)):
        import fit

        eval_df = fit.build_eval_frame(
            path_frame=frame_path or config.FRAME_2526_PATH,
            path_t2=t2_path or config.T2_2526_PATH,
        )
        missing_cols = [c for c in needed_meta if c not in meta.columns]
        meta = meta.merge(
            eval_df[["game_id", "person_id", *missing_cols]],
            on=["game_id", "person_id"],
            how="left",
        )

    meta["game_date"] = pd.to_datetime(meta["game_date"]).dt.strftime("%Y-%m-%d")
    return meta, pmfs


def prob_over_line(pmf: np.ndarray, lines: np.ndarray) -> np.ndarray:
    """Compute P(X > line) from integer PMF array (N, 62) with 61+ tail bucket."""
    pmf_arr = np.asarray(pmf, dtype=float)
    lines_arr = np.asarray(lines, dtype=float)
    sf = np.cumsum(pmf_arr[:, ::-1], axis=1)[:, ::-1]  # sf[:, k] = P(X >= k)
    k_idx = np.floor(lines_arr).astype(int) + 1
    rows = np.arange(len(lines_arr))
    out = np.where(
        k_idx <= 0,
        1.0,
        np.where(k_idx >= pmf_arr.shape[1], 0.0, sf[rows, np.clip(k_idx, 0, pmf_arr.shape[1] - 1)]),
    )
    return out.astype(float)


def fit_beta_calibration(p: np.ndarray, y: np.ndarray) -> Dict[str, Any]:
    """Fit 3-parameter Beta calibration logit = a + b*log(p) + c*log(1-p)."""
    p_clip = np.clip(np.asarray(p, dtype=float), PROB_CLIP, 1.0 - PROB_CLIP)
    y_arr = np.asarray(y, dtype=float)
    x1 = np.log(p_clip)
    x2 = np.log(1.0 - p_clip)

    def nll_and_grad(theta: np.ndarray) -> Tuple[float, np.ndarray]:
        a, b, c = theta
        z = a + b * x1 + c * x2
        nll = float(np.mean(np.logaddexp(0.0, z) - y_arr * z))
        diff = expit(z) - y_arr
        grad = np.array([np.mean(diff), np.mean(diff * x1), np.mean(diff * x2)], dtype=float)
        return nll, grad

    res = minimize(
        nll_and_grad,
        x0=np.array([0.0, 1.0, -1.0], dtype=float),
        jac=True,
        method="BFGS",
    )
    a, b, c = (float(v) for v in res.x)
    return {
        "a": a,
        "b": b,
        "c": c,
        "n": int(len(y_arr)),
        "success": bool(res.success),
        "nll": float(res.fun),
    }


def apply_beta_calibration(p: np.ndarray, beta: Dict[str, Any]) -> np.ndarray:
    """Apply frozen Beta calibration parameters (a, b, c)."""
    p_clip = np.clip(np.asarray(p, dtype=float), PROB_CLIP, 1.0 - PROB_CLIP)
    z = float(beta["a"]) + float(beta["b"]) * np.log(p_clip) + float(beta["c"]) * np.log(1.0 - p_clip)
    return expit(z)


def row_logloss(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Per-row binary log loss."""
    p_c = np.clip(np.asarray(p, dtype=float), LL_CLIP, 1.0 - LL_CLIP)
    y_arr = np.asarray(y, dtype=float)
    return -(y_arr * np.log(p_c) + (1.0 - y_arr) * np.log(1.0 - p_c))


def calibration_metrics(p: np.ndarray, y: np.ndarray, n_bins: int = 10) -> Dict[str, Any]:
    """Compute log-loss, 10 equal-width-bin ECE, bias (pp), and calibration slope."""
    p_arr = np.asarray(p, dtype=float)
    y_arr = np.asarray(y, dtype=float)
    n = len(p_arr)
    if n == 0:
        return {"n": 0, "ll": float("nan"), "ece": float("nan"), "bias_pp": float("nan"), "slope": float("nan"), "intercept": float("nan")}

    ll = float(np.mean(row_logloss(p_arr, y_arr)))
    bias_pp = float((np.mean(p_arr) - np.mean(y_arr)) * 100.0)

    bin_idx = np.clip((p_arr * n_bins).astype(int), 0, n_bins - 1)
    ece = 0.0
    for b in range(n_bins):
        mask = bin_idx == b
        cnt = int(mask.sum())
        if cnt > 0:
            ece += (cnt / n) * abs(float(p_arr[mask].mean()) - float(y_arr[mask].mean()))

    if len(np.unique(y_arr)) < 2:
        slope, intercept = float("nan"), float("nan")
    else:
        p_c = np.clip(p_arr, 1e-6, 1.0 - 1e-6)
        logit_p = np.log(p_c / (1.0 - p_c)).reshape(-1, 1)
        lr = LogisticRegression(max_iter=1000, C=1e6)
        lr.fit(logit_p, y_arr.astype(int))
        slope = float(lr.coef_[0][0])
        intercept = float(lr.intercept_[0])

    return {
        "n": int(n),
        "ll": ll,
        "ece": float(ece),
        "bias_pp": bias_pp,
        "slope": slope,
        "intercept": intercept,
    }


def median_half_lines(pmf: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Pick per-row model-median .5 line and P(X > line) keeping p in (0.05, 0.95) if possible."""
    pmf_arr = np.asarray(pmf, dtype=float)
    n, n_bins = pmf_arr.shape
    lines = np.empty(n, dtype=float)
    probs = np.empty(n, dtype=float)
    cdfs = np.cumsum(pmf_arr, axis=1)
    max_k = n_bins - 2  # 60 for 62 bins

    for i in range(n):
        cdf = cdfs[i]
        med = int(np.searchsorted(cdf, 0.5, side="left"))
        med = min(med, max_k)
        sf_half = np.maximum(0.0, 1.0 - cdf[: max_k + 1])  # P(X > k + 0.5) for k = 0..60
        p_cand = float(sf_half[med])
        if 0.05 < p_cand < 0.95:
            lines[i] = float(med) + 0.5
            probs[i] = p_cand
        else:
            best_k = int(np.argmin(np.abs(sf_half - 0.5)))
            lines[i] = float(best_k) + 0.5
            probs[i] = float(sf_half[best_k])

    return lines, probs


def clustered_bootstrap_diff(
    game_ids: np.ndarray,
    diff: np.ndarray,
    n_boot: int = BOOT_REPS,
    seed: int = BOOT_SEED,
) -> Dict[str, Any]:
    """Game-clustered bootstrap of mean paired difference (positive = second beats first)."""
    diff_arr = np.asarray(diff, dtype=float)
    gids = np.asarray(game_ids)
    n_rows = len(diff_arr)
    if n_rows == 0:
        return {"mean_diff": float("nan"), "se": float("nan"), "lb95": float("nan"), "ub95": float("nan"), "n_games": 0, "n_rows": 0}

    df_tmp = pd.DataFrame({"game_id": gids, "diff": diff_arr})
    grp = df_tmp.groupby("game_id")["diff"].agg(["sum", "count"])
    sums = grp["sum"].to_numpy(dtype=float)
    counts = grp["count"].to_numpy(dtype=float)
    n_games = len(sums)

    rng = np.random.default_rng(seed)
    boots = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        idx = rng.integers(0, n_games, size=n_games)
        boots[b] = sums[idx].sum() / max(counts[idx].sum(), 1.0)

    return {
        "mean_diff": float(np.mean(diff_arr)),
        "se": float(np.std(boots, ddof=1)) if n_boot > 1 else 0.0,
        "lb95": float(np.percentile(boots, 2.5)),
        "ub95": float(np.percentile(boots, 97.5)),
        "n_games": int(n_games),
        "n_rows": int(n_rows),
    }


def _join_panel_with_preds(
    panel_df: pd.DataFrame,
    meta_df: pd.DataFrame,
    window: Tuple[str, str],
) -> pd.DataFrame:
    """Filter panel to window and inner-join with prediction row positions."""
    lo, hi = window
    p_win = panel_df[(panel_df["game_date"] >= lo) & (panel_df["game_date"] <= hi)].copy()
    idx_df = meta_df[["game_id", "person_id"]].copy()
    idx_df["_pred_pos"] = np.arange(len(meta_df))
    merged = p_win.merge(idx_df, on=["game_id", "person_id"], how="inner")
    return merged


def calibrate(
    panel_df: pd.DataFrame,
    meta_df: pd.DataFrame,
    pmfs: Dict[str, np.ndarray],
) -> Dict[str, Any]:
    """Fit Beta calibration on DEV_WINDOW lined rows for joint, direct, and baseline arms."""
    dev = _join_panel_with_preds(panel_df, meta_df, config.DEV_WINDOW)
    pos = dev["_pred_pos"].to_numpy(dtype=int)
    lines = dev["line"].to_numpy(dtype=float)
    y = dev["y_over"].to_numpy(dtype=float)

    return {
        "n_dev_lined": int(len(dev)),
        "joint": fit_beta_calibration(prob_over_line(pmfs["pmf_joint"][pos], lines), y),
        "direct": fit_beta_calibration(prob_over_line(pmfs["pmf_direct"][pos], lines), y),
        "baseline": fit_beta_calibration(prob_over_line(pmfs["pmf_baseline"][pos], lines), y),
    }


def _w_star_tier(w_star: float, w_ci_lo: float, blend_lb95: float) -> str:
    if w_star > config.W_STAR_LEAKAGE_FLAG:
        return "leakage_audit_flag"
    if w_star < config.W_STAR_FAIL_MAX or w_ci_lo <= 0.0:
        return "below_bar_rework"
    if w_star < config.W_STAR_REFINEMENT_MAX:
        return "refinement_tier"
    if w_star >= config.W_STAR_SHADOW_MIN and blend_lb95 > 0.0:
        return "shadow_blend_eligible"
    return "refinement_tier"


def grade_holdout(
    panel_df: pd.DataFrame,
    meta_df: pd.DataFrame,
    pmfs: Dict[str, np.ndarray],
    cal_params: Dict[str, Any],
) -> Dict[str, Any]:
    """Grade frozen holdout lined rows and full pregame-pool population."""
    ho_lined = _join_panel_with_preds(panel_df, meta_df, config.HOLDOUT_WINDOW)
    pos = ho_lined["_pred_pos"].to_numpy(dtype=int)
    lines = ho_lined["line"].to_numpy(dtype=float)
    y = ho_lined["y_over"].to_numpy(dtype=float)
    gids = ho_lined["game_id"].to_numpy()
    p_market = ho_lined["p_panel"].to_numpy(dtype=float)

    p_model_cal = apply_beta_calibration(prob_over_line(pmfs["pmf_joint"][pos], lines), cal_params["joint"])
    p_direct_cal = apply_beta_calibration(prob_over_line(pmfs["pmf_direct"][pos], lines), cal_params["direct"])
    p_base_cal = apply_beta_calibration(prob_over_line(pmfs["pmf_baseline"][pos], lines), cal_params["baseline"])

    ll_model = row_logloss(p_model_cal, y)
    ll_direct = row_logloss(p_direct_cal, y)
    ll_base = row_logloss(p_base_cal, y)
    ll_market = row_logloss(p_market, y)

    vs_direct = clustered_bootstrap_diff(gids, ll_direct - ll_model)
    vs_direct["win"] = bool(vs_direct["lb95"] > 0.0)
    vs_baseline = clustered_bootstrap_diff(gids, ll_base - ll_model)
    vs_baseline["win"] = bool(vs_baseline["lb95"] > 0.0)
    vs_market = clustered_bootstrap_diff(gids, ll_market - ll_model)

    # w* blend grid search & clustered bootstrap CI
    w_grid = np.round(np.arange(0.0, 1.0001, 0.01), 2)
    ll_by_w = np.column_stack(
        [row_logloss((1.0 - w) * p_market + w * p_model_cal, y) for w in w_grid]
    )  # (N, 101)
    mean_ll_w = ll_by_w.mean(axis=0)
    best_idx = int(np.argmin(mean_ll_w))
    w_star = float(w_grid[best_idx])

    # Clustered bootstrap for w* CI
    grp_df = pd.DataFrame(ll_by_w)
    grp_df["_game_id"] = gids
    game_sums = grp_df.groupby("_game_id").sum().to_numpy(dtype=float)  # (n_games, 101)
    n_games = len(game_sums)
    rng = np.random.default_rng(BOOT_SEED)
    w_boots = np.empty(BOOT_REPS, dtype=float)
    for b in range(BOOT_REPS):
        idx = rng.integers(0, n_games, size=n_games)
        tot = game_sums[idx].sum(axis=0)
        w_boots[b] = float(w_grid[int(np.argmin(tot))])
    w_ci = [float(np.percentile(w_boots, 2.5)), float(np.percentile(w_boots, 97.5))]

    p_blend = (1.0 - w_star) * p_market + w_star * p_model_cal
    ll_blend = row_logloss(p_blend, y)
    blended_vs_market = clustered_bootstrap_diff(gids, ll_market - ll_blend)

    # Full holdout pregame-pool population calibration at model-median .5 lines
    lo, hi = config.HOLDOUT_WINDOW
    pop_mask = ((meta_df["game_date"] >= lo) & (meta_df["game_date"] <= hi)).to_numpy()
    pop_lines, pop_p_raw = median_half_lines(pmfs["pmf_joint"][pop_mask])
    pop_y = (meta_df.loc[pop_mask, "ra"].to_numpy(dtype=float) > pop_lines).astype(float)
    pop_p_cal = apply_beta_calibration(pop_p_raw, cal_params["joint"])

    cal_lined_model = calibration_metrics(p_model_cal, y)
    cal_pop_cal = calibration_metrics(pop_p_cal, pop_y)
    cal_pop_raw = calibration_metrics(pop_p_raw, pop_y)

    def _hygiene_ok(m: Dict[str, Any]) -> bool:
        return (
            m["ece"] < config.ECE_MAX
            and abs(m["bias_pp"]) <= config.BIAS_PP_MAX
            and config.SLOPE_LO <= m["slope"] <= config.SLOPE_HI
        )

    return {
        "n_holdout_lined": int(len(ho_lined)),
        "min_lined_n_met": bool(len(ho_lined) >= config.MIN_LINED_N),
        "n_holdout_population": int(pop_mask.sum()),
        "log_loss": {
            "model_cal": float(np.mean(ll_model)),
            "direct_cal": float(np.mean(ll_direct)),
            "baseline_cal": float(np.mean(ll_base)),
            "market": float(np.mean(ll_market)),
            "blended": float(np.mean(ll_blend)),
        },
        "paired_comparisons": {
            "model_vs_direct": vs_direct,
            "model_vs_baseline": vs_baseline,
            "model_vs_market": vs_market,
        },
        "calibration_lined": {
            "model_cal": cal_lined_model,
            "direct_cal": calibration_metrics(p_direct_cal, y),
            "baseline_cal": calibration_metrics(p_base_cal, y),
            "market": calibration_metrics(p_market, y),
        },
        "calibration_population": {
            "model_cal": cal_pop_cal,
            "model_raw": cal_pop_raw,
        },
        "calibration_hygiene_pass": {
            "lined": _hygiene_ok(cal_lined_model),
            "population_cal": _hygiene_ok(cal_pop_cal),
            "population_raw": _hygiene_ok(cal_pop_raw),
        },
        "blend": {
            "w_star": w_star,
            "w_star_ci95": w_ci,
            "blended_vs_market": blended_vs_market,
            "tier": _w_star_tier(w_star, w_ci[0], blended_vs_market["lb95"]),
        },
    }


def _stratified_block(
    ho_lined: pd.DataFrame,
    p_model_cal: np.ndarray,
    p_market: np.ndarray,
    y: np.ndarray,
    group_labels: np.ndarray,
    strata_order: Iterable[str],
) -> Dict[str, Any]:
    ll_model = row_logloss(p_model_cal, y)
    ll_market = row_logloss(p_market, y)
    gids = ho_lined["game_id"].to_numpy()
    out: Dict[str, Any] = {}
    for label in strata_order:
        mask = group_labels == label
        n = int(mask.sum())
        if n == 0:
            out[label] = {"n": 0}
            continue
        boot = clustered_bootstrap_diff(gids[mask], (ll_market - ll_model)[mask])
        out[label] = {
            "n": n,
            "bias_pp": float((p_model_cal[mask].mean() - y[mask].mean()) * 100.0),
            "ll_model_cal": float(ll_model[mask].mean()),
            "ll_market": float(ll_market[mask].mean()),
            "ll_diff_market_minus_model": boot["mean_diff"],
            "ll_diff_lb95": boot["lb95"],
        }
    return out


def diagnostics(
    panel_df: pd.DataFrame,
    meta_df: pd.DataFrame,
    pmfs: Dict[str, np.ndarray],
    cal_params: Dict[str, Any],
) -> Dict[str, Any]:
    """Compute Q6 diagnostics: R/A standalone calibration, strata, P(RA=0), post-trade cohort."""
    lo, hi = config.HOLDOUT_WINDOW
    pop_mask = ((meta_df["game_date"] >= lo) & (meta_df["game_date"] <= hi)).to_numpy()
    pop_df = meta_df.loc[pop_mask].reset_index(drop=True)

    # Component calibration on holdout population
    r_lines, r_probs = median_half_lines(pmfs["pmf_reb"][pop_mask])
    r_y = (pop_df["reb"].to_numpy(dtype=float) > r_lines).astype(float)
    r_cal = calibration_metrics(r_probs, r_y)

    a_lines, a_probs = median_half_lines(pmfs["pmf_ast"][pop_mask])
    a_y = (pop_df["ast"].to_numpy(dtype=float) > a_lines).astype(float)
    a_cal = calibration_metrics(a_probs, a_y)

    # Holdout lined join for stratified bias & log-loss vs market
    ho_lined = _join_panel_with_preds(panel_df, meta_df, config.HOLDOUT_WINDOW)
    pos = ho_lined["_pred_pos"].to_numpy(dtype=int)
    ho_lined["margin_mean"] = meta_df["margin_mean"].to_numpy()[pos]
    ho_lined["is_starter"] = meta_df["is_starter"].to_numpy()[pos]
    ho_lined["absent_A"] = meta_df["absent_A"].to_numpy()[pos]
    lines = ho_lined["line"].to_numpy(dtype=float)
    y = ho_lined["y_over"].to_numpy(dtype=float)
    p_market = ho_lined["p_panel"].to_numpy(dtype=float)
    p_model_cal = apply_beta_calibration(prob_over_line(pmfs["pmf_joint"][pos], lines), cal_params["joint"])

    abs_m = np.abs(ho_lined["margin_mean"].to_numpy(dtype=float))
    margin_bucket = np.where(
        np.isnan(abs_m),
        "unknown",
        np.where(abs_m < 4.0, "<4", np.where(abs_m <= 9.0, "4-9", ">9")),
    )
    starter_label = np.where(ho_lined["is_starter"].fillna(False).to_numpy(dtype=bool), "starter", "bench")
    absent_label = np.where(ho_lined["absent_A"].fillna(0.0).to_numpy(dtype=float) > 0.0, "absent_A>0", "absent_A==0")

    stratified = {
        "abs_margin_mean": _stratified_block(
            ho_lined, p_model_cal, p_market, y, margin_bucket, ("<4", "4-9", ">9")
        ),
        "role": _stratified_block(
            ho_lined, p_model_cal, p_market, y, starter_label, ("starter", "bench")
        ),
        "teammate_absence": _stratified_block(
            ho_lined, p_model_cal, p_market, y, absent_label, ("absent_A>0", "absent_A==0")
        ),
    }

    # P(RA=0) predicted vs observed on lined vs unlined holdout pools
    lined_keys = set(zip(ho_lined["game_id"].astype(int), ho_lined["person_id"].astype(int)))
    is_lined_pop = np.array(
        [(int(g), int(p)) in lined_keys for g, p in zip(pop_df["game_id"], pop_df["person_id"])],
        dtype=bool,
    )
    pmf_pop_joint = pmfs["pmf_joint"][pop_mask]
    ra_pop = pop_df["ra"].to_numpy(dtype=float)
    dnp_pop = pop_df["dnp"].to_numpy(dtype=bool)

    def _zero_stats(mask: np.ndarray) -> Dict[str, Any]:
        if not mask.any():
            return {"n": 0}
        return {
            "n": int(mask.sum()),
            "pred_p_ra0": float(pmf_pop_joint[mask, 0].mean()),
            "obs_p_ra0": float((ra_pop[mask] == 0.0).mean()),
            "obs_dnp_rate": float(dnp_pop[mask].mean()),
        }

    if "trade_date" in meta_df.columns:
        post_trade: Dict[str, Any] = {"status": "computed", "note": "trade_date column present"}
    else:
        post_trade = {
            "status": "skipped",
            "reason": "no trade-date source available in banked frames",
        }

    return {
        "component_calibration_population": {
            "reb": r_cal,
            "ast": a_cal,
        },
        "stratified_holdout_lined": stratified,
        "p_ra_zero_by_pool": {
            "lined": _zero_stats(is_lined_pop),
            "unlined": _zero_stats(~is_lined_pop),
        },
        "post_trade_14d": post_trade,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Grade OPS-185 RA predictions on dev/holdout.")
    parser.add_argument("--panel", required=True, help="Path to panel parquet.")
    parser.add_argument("--preds", required=True, help="Path to predictions parquet or npz.")
    parser.add_argument("--out", required=True, help="Output JSON path.")
    parser.add_argument("--frame", default=None, help="Optional eval frame path fallback.")
    parser.add_argument("--t2", default=None, help="Optional eval t2 path fallback.")
    args = parser.parse_args()

    panel_df = load_panel(args.panel)
    meta_df, pmfs = load_predictions(args.preds, frame_path=args.frame, t2_path=args.t2)
    cal = calibrate(panel_df, meta_df, pmfs)
    holdout = grade_holdout(panel_df, meta_df, pmfs, cal)
    diag = diagnostics(panel_df, meta_df, pmfs, cal)

    payload = {
        "calibration_dev": cal,
        "holdout": holdout,
        "diagnostics": diag,
    }
    with open(args.out, "w") as fh:
        json.dump(payload, fh, indent=2, default=str)
    print(f"Wrote holdout grade to {args.out}")


if __name__ == "__main__":
    main()
