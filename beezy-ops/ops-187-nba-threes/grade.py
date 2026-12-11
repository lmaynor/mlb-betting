"""Frozen holdout grade (PREREG bars B1-B3 + hygiene + w* per Q8).
Game-clustered bootstrap; paired on identical rows; close line is a
separate witness, never mixed into B1."""
from __future__ import annotations
import numpy as np

def logloss(p, y):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def ece(p, y, bins=10):
    edges = np.linspace(0, 1, bins + 1); tot = 0.0
    for i in range(bins):
        m = (p >= edges[i]) & (p < edges[i + 1] if i < bins - 1 else p <= 1)
        if m.sum():
            tot += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(tot)

def slope(p, y):
    from scipy.stats import linregress
    edges = np.quantile(p, np.linspace(0, 1, 11))
    xs, ys = [], []
    for i in range(10):
        m = (p >= edges[i]) & (p <= edges[i + 1])
        if m.sum() > 20:
            xs.append(p[m].mean()); ys.append(y[m].mean())
    return float(linregress(xs, ys).slope) if len(xs) > 2 else float("nan")

def clustered_lb95(diff, clusters, reps=1000, seed=187):
    rng = np.random.default_rng(seed)
    uniq = np.unique(clusters); means = []
    idx = {c: np.where(clusters == c)[0] for c in uniq}
    for _ in range(reps):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        means.append(np.concatenate([diff[idx[c]] for c in pick]).mean())
    return float(np.quantile(means, 0.05))

def w_star(p_model, p_mkt, y, clusters):
    grid = np.linspace(0, 1, 101)
    lls = [logloss((1 - w) * p_mkt + w * p_model, y).mean() for w in grid]
    return float(grid[int(np.argmin(lls))])
