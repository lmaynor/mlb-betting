"""MOD-33 Fix 2: per-fold causal recalibration (PREREG-AMENDMENT Fix 2).

Pure functions, fitted on prior folds' graded rows only:
  * integer mean shift delta + temperature T for the margin and total
    PMFs (delta = rounded prior-fold mean bias clipped to [-4, 4];
    T grid-searched on prior-fold PMF log-loss);
  * Platt recalibration per market on logit(p), fitted on prior rows'
    post-transform probabilities.
"""
from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression

T_GRID = np.round(np.arange(0.70, 1.501, 0.05), 2)


def hist_mean(hist: np.ndarray, support: np.ndarray) -> float:
    return float((hist * support).sum())


def shift_hist(hist: np.ndarray, delta: int) -> np.ndarray:
    if delta == 0:
        return hist.copy()
    out = np.zeros_like(hist)
    if delta > 0:
        out[delta:] = hist[:-delta]
    else:
        out[:delta] = hist[-delta:]
    s = out.sum()
    return out / s if s > 0 else hist.copy()


def temper_hist(hist: np.ndarray, T: float) -> np.ndarray:
    if T == 1.0:
        return hist.copy()
    p = np.power(np.clip(hist, 0, None), 1.0 / T)
    s = p.sum()
    return p / s if s > 0 else hist.copy()


def fit_delta_T(hists: np.ndarray, support: np.ndarray,
                actuals: np.ndarray) -> tuple[int, float]:
    """hists: (n_games, n_bins) raw PMFs; actuals: integer outcomes on
    the same support grid (clipped to the grid)."""
    means = hists @ support
    delta = int(np.clip(round(float(np.mean(actuals - means))), -4, 4))
    idx = {v: i for i, v in enumerate(support)}
    cols = np.array([idx[int(np.clip(a, support[0], support[-1]))]
                     for a in actuals])
    shifted = np.array([shift_hist(h, delta) for h in hists])
    best_T, best_ll = 1.0, np.inf
    for T in T_GRID:
        tot = 0.0
        for i in range(len(hists)):
            p = temper_hist(shifted[i], float(T))
            tot -= np.log(max(p[cols[i]], 1e-12))
        if tot < best_ll:
            best_ll, best_T = tot, float(T)
    return delta, best_T


def apply_pmf(hist: np.ndarray, delta: int, T: float) -> np.ndarray:
    return temper_hist(shift_hist(hist, delta), T)


class Platt:
    def __init__(self):
        self.model: LogisticRegression | None = None

    def fit(self, p: np.ndarray, y: np.ndarray) -> "Platt":
        p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
        z = np.log(p / (1 - p)).reshape(-1, 1)
        self.model = LogisticRegression(C=1e6, max_iter=1000)
        self.model.fit(z, np.asarray(y, float))
        return self

    def apply(self, p: np.ndarray) -> np.ndarray:
        if self.model is None:
            return np.asarray(p, float)
        p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
        z = np.log(p / (1 - p)).reshape(-1, 1)
        return self.model.predict_proba(z)[:, 1]
