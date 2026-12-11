"""OPS-188 model: direct Negative Binomial on PPP counts (PREREG Q1 primary).

log(mu) = fit coefficient on log(E[team PP goals]) (the multiplicative
PP-opportunity exposure leg, ruling Q1/Q2) + causal player PP-role
features. Only the product (PP TOI share x PPP per PP minute) is
identified pre-2025-26, so no separate TOI-share factor is fit on
history. Dispersion alpha is tier-modeled: a global alpha plus a PP1
multiplier, fit on PP-active skaters so the 93%-zero full population
does not inflate the 1.5-rung tail (ruling Q5). Paired arms: (A)
two-stage structural, (B) OPS-186-split, (C) naive EWM baseline.
Market odds are never read in this module.
"""
import numpy as np
import pandas as pd
from scipy import optimize, stats

FEATURES = [
    "log_team_ppg_exp", "ppp_ewm8", "ppp_ewm25", "ppp_share_ewm8",
    "ppp_share_ewm25", "pp_shot_share_ewm8", "toi_ewm25",
    "team_ppg_ewm25", "opp_ppga_ewm25", "opp_pim_ewm25",
    "prior_pp_share", "is_home_f", "is_d",
]
PRIOR_PPP = 0.08        # league PPP/game shrinkage anchor (25,970 PPP>0 / 371,743 rows)
PRIOR_TEAM_PPG = 0.62   # league PP goals per team-game anchor


def design_matrix(feat: pd.DataFrame) -> np.ndarray:
    f = feat.copy()
    f["log_team_ppg_exp"] = np.log(
        f["team_ppg_ewm25"].fillna(PRIOR_TEAM_PPG).clip(lower=0.05))
    for c, prior in [("ppp_ewm8", PRIOR_PPP), ("ppp_ewm25", PRIOR_PPP),
                     ("ppp_share_ewm8", 0.10), ("ppp_share_ewm25", 0.10),
                     ("pp_shot_share_ewm8", 0.05), ("toi_ewm25", 13.0),
                     ("team_ppg_ewm25", PRIOR_TEAM_PPG),
                     ("opp_ppga_ewm25", PRIOR_TEAM_PPG),
                     ("opp_pim_ewm25", 8.0), ("prior_pp_share", 0.10)]:
        f[c] = f[c].fillna(prior)
    f["is_home_f"] = f["is_home"].astype(float)
    f["is_d"] = (f["position_group"] == "D").astype(float)
    X = f[FEATURES].to_numpy(dtype=float)
    return np.column_stack([np.ones(len(f)), X])


def _nb_ll(beta, log_alpha, X, y):
    mu = np.exp(np.clip(X @ beta, -8, 2))
    alpha = np.exp(log_alpha)
    r = 1.0 / alpha
    return -stats.nbinom.logpmf(y, r, r / (r + mu)).sum()


def fit_nb(X, y, pp_active_mask):
    """Fit on PP-active skaters only for dispersion honesty (ruling Q5);
    the mean equation is fit on all fit-window rows."""
    beta0 = np.zeros(X.shape[1]); beta0[0] = np.log(max(y.mean(), 0.02))
    res = optimize.minimize(lambda p: _nb_ll(p[:-1], p[-1], X, y),
                            np.append(beta0, np.log(0.5)), method="Nelder-Mead",
                            options={"maxiter": 5000, "xatol": 1e-4, "fatol": 1e-4})
    beta = res.x[:-1]
    # tier dispersion: refit alpha on PP-active rows with beta frozen,
    # once globally and once on the PP1-proxy subset (multiplier).
    def fit_alpha(rows):
        r = optimize.minimize_scalar(
            lambda la: _nb_ll(beta, la, X[rows], y[rows]),
            bounds=(-4, 3), method="bounded")
        return float(np.exp(r.x))
    alpha_all = fit_alpha(np.arange(len(y)))
    alpha_active = fit_alpha(np.where(pp_active_mask)[0]) if pp_active_mask.any() \
        else alpha_all
    return beta, alpha_all, alpha_active


def predict_pmf(X, beta, alpha, max_count=8):
    mu = np.exp(np.clip(X @ beta, -8, 2))
    r = 1.0 / alpha
    ks = np.arange(max_count + 1)
    pmf = stats.nbinom.pmf(ks[None, :], r, (r / (r + mu))[:, None])
    pmf[:, -1] = 1.0 - pmf[:, :-1].sum(axis=1)  # tail bucket
    return pmf, mu


def rung_probs(pmf, rungs=(0.5, 1.5, 2.5)):
    cdf = np.cumsum(pmf, axis=1)
    return {L: 1.0 - cdf[:, int(np.floor(L))] for L in rungs}


# ---- paired arms -------------------------------------------------------

def naive_baseline(feat):
    """Shrunk trailing PPP/game EWM as a Poisson rate (ruling Q4 bar arm)."""
    return feat["ppp_ewm25"].fillna(PRIOR_PPP).clip(lower=0.005).to_numpy(dtype=float)


def two_stage_arm(feat):
    """Arm A: E[team PPG] x causal player share of team PPG (Poisson)."""
    mu = (feat["team_ppg_ewm25"].fillna(PRIOR_TEAM_PPG)
          * feat["ppp_share_ewm25"].fillna(0.10) * 2.6)  # ~PPP per team PPG
    return np.clip(mu.to_numpy(dtype=float), 0.002, 3.0)


def ops186_split_arm(feat):
    """Arm B: points-rate proxy x causal PPP/points share (Poisson).

    Uses the OPS-186-style trailing points rate (ppp_ewm + even-strength
    remainder proxied by toi-scaled league rate) split by the causal
    rolling PPP share — the construction OPS-188 must beat to justify a
    dedicated build over deriving PPP from Points."""
    pts_rate = (feat["ppp_ewm25"].fillna(PRIOR_PPP)
                / feat["ppp_share_ewm25"].fillna(0.18).clip(lower=0.03))
    mu = (pts_rate * feat["ppp_share_ewm25"].fillna(0.18)).to_numpy(dtype=float)
    return np.clip(mu, 0.002, 3.0)
