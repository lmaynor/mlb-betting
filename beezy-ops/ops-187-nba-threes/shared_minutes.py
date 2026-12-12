"""Shared minutes-distribution component for MOD-43 and MOD-47.

See DESIGN.md. Discrete empirical minutes distribution (player's causal
last-20 histogram shrunk to the role population histogram, pseudo-count 8)
x a shared 5-point lognormal game shock; counts conditionally independent
given (minutes, shock); exact grid mixtures, no Monte Carlo. All fitting
is on rows strictly before the evaluation date (caller enforces folds).
"""
import numpy as np
from scipy.stats import nbinom

MAX_MIN = 48
SHOCK_GRID = np.array([-1.3556, -0.6778, 0.0, 0.6778, 1.3556])  # ~N(0,1) 5-pt
SHOCK_W = np.array([0.0669, 0.2417, 0.3827, 0.2417, 0.0669]); SHOCK_W /= SHOCK_W.sum()

def _hist(minutes_list):
    h = np.zeros(MAX_MIN + 1)
    for m in minutes_list:
        h[int(min(max(round(m), 0), MAX_MIN))] += 1
    return h

class MinutesDistribution:
    def __init__(self, pmf, dnp_mass):
        self.pmf = pmf / pmf.sum()
        self.dnp_mass = float(dnp_mass)
    def mean(self):
        return float((self.pmf * np.arange(MAX_MIN + 1)).sum())

class SharedMinutesModel:
    def __init__(self, pseudo_count=8.0, window=20):
        self.pseudo_count = pseudo_count
        self.window = window
        self.role_hist = {}       # (position, starter) -> hist counts
        self.shock_sigma = 0.10
        self.dispersion = {}      # stat -> (player r, position r)

    def fit(self, prior_rows):
        """prior_rows: dicts with position, starter, minutes (realized, prior games only)."""
        self.role_hist = {}
        for r in prior_rows:
            key = (r.get("position"), bool(r.get("starter")))
            self.role_hist.setdefault(key, np.zeros(MAX_MIN + 1))
            if r.get("minutes") is not None:
                self.role_hist[key] += _hist([r["minutes"]])
        return self

    def minutes_dist(self, prior_minutes, position=None, starter=True, dnp_rate=0.0):
        own = _hist(list(prior_minutes)[-self.window:]) if prior_minutes is not None and len(prior_minutes) else np.zeros(MAX_MIN + 1)
        role = self.role_hist.get((position, bool(starter)))
        if role is None or role.sum() == 0:
            role = own.copy()
        role_pmf = role / role.sum() if role.sum() else np.full(MAX_MIN + 1, 1.0 / (MAX_MIN + 1))
        n = own.sum()
        if n == 0:
            pmf = role_pmf
        else:
            pmf = (own + self.pseudo_count * role_pmf) / (n + self.pseudo_count)
        return MinutesDistribution(pmf, dnp_rate)

    def _shock_mults(self):
        return np.exp(self.shock_sigma * SHOCK_GRID)

    def count_pmf(self, minutes_dist, rate_per_min, r, kmax):
        """Single-count PMF: mixture over minutes x shock of NB(rate*m*shock, r)."""
        ks = np.arange(kmax + 1)
        out = np.zeros(kmax + 1)
        mults = self._shock_mults()
        active = 1.0 - minutes_dist.dnp_mass
        for mi, mp in enumerate(minutes_dist.pmf):
            if mp <= 0:
                continue
            if mi == 0:
                out[0] += active * mp; continue
            for w, mult in zip(SHOCK_W, mults):
                mu = max(rate_per_min * mi * mult, 1e-9)
                p = r / (r + mu)
                out += active * mp * w * nbinom.pmf(ks, r, p)
        out[0] += minutes_dist.dnp_mass
        s = out.sum()
        return out / s if s > 0 else out

    def joint_pmf(self, minutes_dist, rate_a, r_a, rate_b, r_b, kmax):
        """Joint PMF of two counts sharing minutes AND the game shock."""
        out = np.zeros((kmax + 1, kmax + 1))
        mults = self._shock_mults()
        active = 1.0 - minutes_dist.dnp_mass
        ks = np.arange(kmax + 1)
        for mi, mp in enumerate(minutes_dist.pmf):
            if mp <= 0:
                continue
            if mi == 0:
                out[0, 0] += active * mp; continue
            for w, mult in zip(SHOCK_W, mults):
                mua = max(rate_a * mi * mult, 1e-9); mub = max(rate_b * mi * mult, 1e-9)
                pa = nbinom.pmf(ks, r_a, r_a / (r_a + mua))
                pb = nbinom.pmf(ks, r_b, r_b / (r_b + mub))
                out += active * mp * w * np.outer(pa, pb)
        out[0, 0] += minutes_dist.dnp_mass
        s = out.sum()
        return out / s if s > 0 else out

    @staticmethod
    def implied_corr_and_var_ratio(joint, empirical_sum_var):
        ks = np.arange(joint.shape[0])
        pa = joint.sum(axis=1); pb = joint.sum(axis=0)
        ma = (pa * ks).sum(); mb = (pb * ks).sum()
        va = (pa * ks**2).sum() - ma**2; vb = (pb * ks**2).sum() - mb**2
        cov = (joint * np.outer(ks, ks)).sum() - ma * mb
        corr = cov / np.sqrt(max(va * vb, 1e-12))
        sum_var = va + vb + 2 * cov
        return float(corr), float(sum_var / empirical_sum_var) if empirical_sum_var else float("nan")
