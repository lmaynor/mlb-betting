"""Frozen holdout grade (PREREG bars B1-B3 + hygiene + w* per Q8).
Game-clustered bootstrap; paired on identical rows; close line is a
separate witness, never mixed into B1."""
from __future__ import annotations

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


# --- Shard-directive output (Dec 10, 2026 amendment) -----------------------
def _band_labels(values, bands):
    import numpy as _np
    out = _np.full(len(values), None, dtype=object)
    for lo, hi in bands:
        m = (values >= lo) & (values < hi)
        out[m] = f"{lo:g}-{hi:g}"
    return out


def shard_grade(df, p_model, p_mkt, y, clusters):
    """Sharded grade: every stored shard_* dimension plus the grade-time
    model-probability and edge-size bands. A shard is a CLAIM only at
    n >= 100 with its paired-gain (market minus model log-loss) clustered
    LB95 above zero; smaller or wider shards are leads (claim=False).
    Average-only output is not acceptable."""
    import config as _config
    gain = logloss(p_mkt, y) - logloss(p_model, y)  # > 0: model beats market
    work = df.copy()
    work["_model_prob_band"] = _band_labels(p_model, _config.MODEL_PROB_BANDS)
    work["_edge_band"] = _band_labels(abs(p_model - p_mkt), _config.EDGE_BANDS)
    dims = [d for d in _config.SHARD_DIMS if d in work.columns] + ["_model_prob_band", "_edge_band"]
    shards = {}
    for dim in dims:
        rows = {}
        for key, pos in work.groupby(dim, dropna=True).indices.items():
            pos = np.asarray(pos)
            if len(pos) == 0:
                continue
            g = gain[pos]
            lb = clustered_lb95(g, clusters[pos]) if len(pos) >= 20 else float("nan")
            rows[str(key)] = {
                "n": int(len(pos)),
                "logloss_model": float(logloss(p_model[pos], y[pos]).mean()),
                "bias_pp": float(100 * (p_model[pos].mean() - y[pos].mean())),
                "gain_vs_market": float(g.mean()), "gain_lb95": float(lb),
                "claim": bool(len(pos) >= _config.SHARD_MIN_N_CLAIM and lb > 0),
            }
        shards[dim] = rows
    return shards
