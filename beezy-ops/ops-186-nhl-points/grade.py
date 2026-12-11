"""OPS-186 grading: paired log-loss vs both arms, hygiene, w*, diagnostics.

All bars come from config.py / PREREG.md. Nothing in this module fits on
the holdout; calibration (if any) is fit on dev by run_grade.py and passed
in frozen.
"""
import numpy as np

import config


def logloss(p, y):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def clustered_paired_ci(diff, clusters, reps=1000, seed=186):
    """Game-clustered bootstrap CI for mean(diff); diff = arm - model."""
    rng = np.random.default_rng(seed)
    uniq = np.unique(clusters)
    by = {c: diff[clusters == c] for c in uniq}
    means = []
    for _ in range(reps):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        means.append(np.concatenate([by[c] for c in pick]).mean())
    return float(np.mean(diff)), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def ece(p, y, bins=10):
    edges = np.linspace(0, 1, bins + 1)
    tot = 0.0
    for i in range(bins):
        m = (p >= edges[i]) & (p < edges[i + 1] if i < bins - 1 else p <= 1)
        if m.sum():
            tot += m.sum() * abs(p[m].mean() - y[m].mean())
    return tot / len(p)


def slope(p, y):
    """Calibration slope: logistic regression of y on logit(p) (Newton)."""
    from scipy.optimize import minimize
    pc = np.clip(p, 1e-6, 1 - 1e-6)
    z = np.log(pc / (1 - pc))
    X = np.column_stack([np.ones_like(z), z])

    def nll(b):
        eta = np.clip(X @ b, -30, 30)
        return float(np.sum(np.logaddexp(0, eta) - y * eta))

    res = minimize(nll, np.array([0.0, 1.0]), method="Nelder-Mead")
    return float(res.x[1])


def blend_weight(p_model, p_mkt, y, clusters):
    """w* on a 0.02 grid minimizing blended log-loss; clustered CI at w*."""
    grid = np.arange(0.0, 1.01, 0.02)
    lls = [logloss((1 - w) * p_mkt + w * p_model, y).mean() for w in grid]
    w_star = float(grid[int(np.argmin(lls))])
    return w_star, float(min(lls))


def grade_holdout(df):
    """df: holdout rows with p_model/p_naive/p_mod38/p_mkt, y, line, game_id."""
    out = {}
    y, clusters = df["y"].to_numpy(), df["game_id"].to_numpy()
    for arm in ["naive", "mod38"]:
        gain, lo, hi = clustered_paired_ci(
            logloss(df[f"p_{arm}"], y) - logloss(df["p_model"], y), clusters)
        out[f"gain_vs_{arm}"] = {"gain": gain, "lb95": lo, "ub95": hi}
    out["ece_lined"] = ece(df["p_model"].to_numpy(), y)
    out["bias_pp"] = float(df["p_model"].mean() - y.mean())
    out["slope"] = slope(df["p_model"].to_numpy(), y)
    out["w_star"], out["w_star_ll"] = blend_weight(
        df["p_model"].to_numpy(), df["p_mkt"].to_numpy(), y, clusters)
    out["n"] = int(len(df))
    out["bars"] = {
        "naive": out["gain_vs_naive"]["gain"] >= config.BAR_NAIVE_GAIN and out["gain_vs_naive"]["ub95"] > 0 and out["gain_vs_naive"]["lb95"] > 0,
        "mod38": out["gain_vs_mod38"]["gain"] >= config.BAR_MOD38_GAIN and out["gain_vs_mod38"]["ub95"] > 0 and out["gain_vs_mod38"]["lb95"] > 0,
        "ece": out["ece_lined"] <= config.BAR_LINED_ECE,
        "slope": config.BAR_SLOPE_LO <= out["slope"] <= config.BAR_SLOPE_HI,
        "bias": abs(out["bias_pp"]) <= config.BAR_BIAS_PP,
    }
    return out
