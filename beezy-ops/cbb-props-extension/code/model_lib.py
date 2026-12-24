"""Pure functions for the CBB props extension (no file IO). Unit-tested offline."""
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression

LB_PCT = 1.25   # pre-registered: lower bounds are the 1.25th bootstrap percentile (Bonferroni over 4 stats)
UB_PCT = 98.75
BOOT_B = 400            # default bootstrap draws when a caller passes B=None


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def p_over(mu, r, dnp, line):
    """P(count > line) for NegBin(mean mu, size r) with a DNP zero mass (count 0 when DNP)."""
    mu = np.asarray(mu, float)
    k = np.floor(np.asarray(line, float))
    sf = stats.nbinom.sf(k, r, r / (r + np.maximum(mu, 1e-9)))
    return (1.0 - np.asarray(dnp, float)) * sf


def fit_dispersion(mu, y, lo=0.5, hi=200.0):
    """Method-of-moments NegBin size on played rows; Poisson-like data push r to the cap."""
    mu, y = np.asarray(mu, float), np.asarray(y, float)
    denom = np.sum((y - mu) ** 2 - mu)
    r = np.sum(mu ** 2) / denom if denom > 0 else hi
    return float(np.clip(r, lo, hi))


def rung_grid(mu, k_half=2):
    """Integer thresholds k = max(0, round(mu)-k_half) .. round(mu)+k_half per row -> lines k+0.5.
    Returns (row_index, line) arrays; duplicate thresholds from the floor at 0 are dropped."""
    mu = np.asarray(mu, float)
    c = np.rint(mu).astype(int)
    rows, lines = [], []
    for d in range(-k_half, k_half + 1):
        k = c + d
        ok = k >= 0
        # drop the duplicate thresholds created when the floor at 0 would repeat a rung
        if d < 0:
            ok &= (c + d) >= 0
        rows.append(np.nonzero(ok)[0])
        lines.append(k[ok] + 0.5)
    return np.concatenate(rows), np.concatenate(lines)


def platt_fit(p, y):
    m = LogisticRegression(C=1e6, solver="lbfgs").fit(logit(p).reshape(-1, 1), np.asarray(y, float))
    return float(m.coef_[0][0]), float(m.intercept_[0])


def platt_apply(p, a, b):
    return 1.0 / (1.0 + np.exp(-(a * logit(p) + b)))


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def slope_of(p, y):
    m = LogisticRegression(C=1e6, solver="lbfgs").fit(logit(p).reshape(-1, 1), np.asarray(y, float))
    return float(m.coef_[0][0])


def ece(p, y, bins=10):
    p, y = np.asarray(p, float), np.asarray(y, float)
    q = np.quantile(p, np.linspace(0, 1, bins + 1))
    q[0], q[-1] = -np.inf, np.inf
    idx = np.digitize(p, q[1:-1])
    tot = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            tot += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(tot)


def cluster_boot(diff, cluster, B=None, seed=7):
    """Mean of diff with a cluster bootstrap. Returns (mean, se, LB at LB_PCT, UB at UB_PCT)."""
    B = BOOT_B if B is None else B
    diff = np.asarray(diff, float)
    codes, _ = pd.factorize(pd.Series(cluster))
    n = codes.max() + 1
    sums = np.bincount(codes, weights=diff, minlength=n)
    sizes = np.bincount(codes, minlength=n).astype(float)
    rng = np.random.default_rng(seed)
    boots = np.empty(B)
    for b in range(B):
        ix = rng.integers(0, n, n)
        boots[b] = sums[ix].sum() / sizes[ix].sum()
    est = sums.sum() / sizes.sum()
    return float(est), float(boots.std()), float(np.percentile(boots, LB_PCT)), float(np.percentile(boots, UB_PCT))


def bias_ci(p, y, cluster, B=None, seed=11):
    """Bias in percentage points (mean p - mean y) with cluster bootstrap 95% interval."""
    B = BOOT_B if B is None else B
    d = (np.asarray(p, float) - np.asarray(y, float)) * 100.0
    est, se, _, _ = cluster_boot(d, cluster, B, seed)
    codes, _ = pd.factorize(pd.Series(cluster))
    n = codes.max() + 1
    sums = np.bincount(codes, weights=d, minlength=n)
    sizes = np.bincount(codes, minlength=n).astype(float)
    rng = np.random.default_rng(seed)
    bt = np.array([sums[ix].sum() / sizes[ix].sum() for ix in (rng.integers(0, n, n) for _ in range(B))])
    return est, float(np.percentile(bt, 2.5)), float(np.percentile(bt, 97.5))


def power_devig(po, pu):
    """Two-way power devig: exponent k with po^k + pu^k = 1; returns fair P(over)."""
    po = np.asarray(po, float)
    pu = np.asarray(pu, float)
    lo, hi = np.full_like(po, 0.2), np.full_like(po, 6.0)
    for _ in range(60):
        k = (lo + hi) / 2
        s = po ** k + pu ** k
        lo = np.where(s > 1, k, lo)
        hi = np.where(s > 1, hi, k)
    k = (lo + hi) / 2
    return po ** k / (po ** k + pu ** k)


def tier2_verdict(ece_v, slope_v, bias_pp, blend_lbs):
    """Pre-registered Tier-2 label for a priced market.
    PASS: ECE < 0.030, slope in [0.85, 1.15], |bias| < 1.25pp, blend-uplift LB > 0 at every w in [0.15, 0.40].
    PARTIAL: the three calibration prongs pass but blend uplift LB <= 0 at one or more weights.
    KILL: any calibration prong fails."""
    cal = (ece_v < 0.030) and (0.85 <= slope_v <= 1.15) and (abs(bias_pp) < 1.25)
    if not cal:
        return "KILL"
    return "PASS" if all(lb > 0 for lb in blend_lbs) else "PARTIAL"


def probonly_verdict(ece_v, slope_v, bias_pp, flat_gain_lb):
    """Pre-registered probability-only label: bars ECE < 0.028, slope in [0.85, 1.15], |bias| < 1.25pp,
    paired log-loss gain over the flat prior with LB > 0. Price bar is UNGRADEABLE regardless."""
    ok = (ece_v < 0.028) and (0.85 <= slope_v <= 1.15) and (abs(bias_pp) < 1.25) and (flat_gain_lb > 0)
    return "PROBABILITY-ONLY PASS (price bar UNGRADEABLE)" if ok else "PROBABILITY-ONLY FAIL (price bar UNGRADEABLE)"
