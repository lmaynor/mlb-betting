"""ENGINE-01 shared utilities: receipt verification (M13(1)), data access,
and grading metrics. Every build stage imports this module; the receipt
check hard-fails the stage on any input-hash mismatch.
"""
import hashlib
import json
import os

import numpy as np

ROOT = os.path.expanduser("~/workspace/beezy")
ENG = os.path.join(ROOT, "engine-build")
DUCK02 = os.path.join(ROOT, "refit-program", "duck02")
NB = os.path.join(ROOT, "live-sniper-signals", "nba", "data")
TABLES = r"/home/hatch/workspace/beezy/trunk-forward-extension/work/staged_tables"
OUTPUTS = os.path.join(ENG, "outputs")
FIT_CUTOFF = "2024-10-01"  # fit window: game_date < FIT_CUTOFF; holdout after


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_receipts():
    """M13(1) refuse-to-fit gate: training inputs must match receipts."""
    with open(os.path.join(ENG, "receipts.json")) as f:
        receipts = json.load(f)["inputs"]
    for rel, want in receipts.items():
        path = os.path.join(ROOT, rel)
        got = _sha256(path)
        if got != want:
            raise RuntimeError(
                f"RECEIPT MISMATCH for {rel}: got {got}, receipt {want}. "
                "Refusing to fit (M13(1)).")
    return receipts


def duck_con():
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='1.0GB'")
    con.execute("SET threads=2")
    con.execute("SET temp_directory='/home/hatch/workspace/tmp-engine'")
    con.execute("SET preserve_insertion_order=false")
    return con


# ------------------------------------------------------------------ metrics

def bernoulli_logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-7, 1 - 1e-7)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(p, y):
    return float(np.mean((np.asarray(p, dtype=float) - np.asarray(y, dtype=float)) ** 2))


def ece_equal_mass(p, y, n_bins=10):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    order = np.argsort(p)
    p, y = p[order], y[order]
    bins = np.array_split(np.arange(len(p)), n_bins)
    e = 0.0
    for b in bins:
        if len(b):
            e += (len(b) / len(p)) * abs(p[b].mean() - y[b].mean())
    return float(e)


def calib_slope_intercept(p, y):
    """Logistic recalibration logit(y) ~ a + b*logit(p) (Nov 24 audit method)."""
    from sklearn.linear_model import LogisticRegression
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    logit = np.log(p / (1 - p)).reshape(-1, 1)
    y = np.asarray(y, dtype=int)
    if len(np.unique(y)) < 2:
        return float("nan"), float("nan")
    m = LogisticRegression(max_iter=1000, C=1e6)
    m.fit(logit, y)
    return float(m.coef_[0][0]), float(m.intercept_[0])


def normal_logscore(x, mu, sigma):
    x = np.asarray(x, dtype=float)
    mu = np.asarray(mu, dtype=float)
    sigma = np.maximum(np.asarray(sigma, dtype=float), 1e-6)
    return float(np.mean(-0.5 * np.log(2 * np.pi * sigma ** 2)
                         - (x - mu) ** 2 / (2 * sigma ** 2)))


def crps_normal(x, mu, sigma):
    """Closed-form CRPS for a normal predictive distribution."""
    from scipy.stats import norm
    x = np.asarray(x, dtype=float)
    mu = np.asarray(mu, dtype=float)
    sigma = np.maximum(np.asarray(sigma, dtype=float), 1e-6)
    z = (x - mu) / sigma
    return float(np.mean(sigma * (z * (2 * norm.cdf(z) - 1)
                                  + 2 * norm.pdf(z) - 1 / np.sqrt(np.pi))))


def save_json(obj, name):
    os.makedirs(OUTPUTS, exist_ok=True)
    with open(os.path.join(OUTPUTS, name), "w") as f:
        json.dump(obj, f, indent=2, default=float)
