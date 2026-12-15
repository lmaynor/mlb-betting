"""OPS-186 model: direct Negative Binomial on Points (PREREG Q1 primary).

log(mu) is a bottom-up linear predictor over causal features (EWM TOI,
per-60 rates, PP-share proxy, game-script vector, opponent concession,
home/rest). E[G]/E[A] enter only as unconstrained features. Dispersion
alpha is fit globally with a volume-tier multiplier. The MOD-38
compound-thinning arm and the naive trailing-rate baseline are paired
comparison arms, implemented causally in-code (see PREREG disclosure).
"""
import numpy as np
import pandas as pd
from scipy import optimize, stats

FEATURES = [
    "log_toi", "pts60_ewm15", "goal60_ewm15", "ast60_ewm15", "sog60_ewm15",
    "pp_share_ewm15", "egf", "ega", "etotal", "p_ot", "is_home_f",
    "opp_ga_rate",
]
PRIOR_PTS60 = 2.0   # league-average points/60 shrinkage anchor
PRIOR_TOI = 13.0    # minutes


def design_matrix(feat: pd.DataFrame) -> np.ndarray:
    f = feat.copy()
    f["log_toi"] = np.log(f["toi_ewm15"].fillna(PRIOR_TOI).clip(lower=1.0))
    for c in ["pts60_ewm15", "goal60_ewm15", "ast60_ewm15", "sog60_ewm15"]:
        f[c] = f[c].fillna(PRIOR_PTS60 if c == "pts60_ewm15" else 0.8)
    f["pp_share_ewm15"] = f["pp_share_ewm15"].fillna(0.18)
    f["is_home_f"] = f["is_home"].astype(float)
    f["opp_ga_rate"] = f["ega"]  # opponent expected GA as concession proxy
    X = f[FEATURES].to_numpy(dtype=float)
    return np.column_stack([np.ones(len(f)), X])


def nb_loglik(params, X, y):
    beta, log_alpha = params[:-1], params[-1]
    mu = np.exp(np.clip(X @ beta, -6, 3))
    alpha = np.exp(log_alpha)
    r = 1.0 / alpha
    ll = stats.nbinom.logpmf(y, r, r / (r + mu)).sum()
    return -ll


def fit_nb(X, y):
    beta0 = np.zeros(X.shape[1]); beta0[0] = np.log(max(y.mean(), 0.05))
    res = optimize.minimize(nb_loglik, np.append(beta0, np.log(0.35)),
                            args=(X, y), method="Nelder-Mead",
                            options={"maxiter": 4000, "xatol": 1e-4, "fatol": 1e-4})
    return res.x[:-1], float(np.exp(res.x[-1]))


def predict_pmf(X, beta, alpha, max_count=12):
    mu = np.exp(np.clip(X @ beta, -6, 3))
    r = 1.0 / alpha
    ks = np.arange(max_count + 1)
    pmf = stats.nbinom.pmf(ks[None, :], r, (r / (r + mu))[:, None])
    pmf[:, -1] = 1.0 - pmf[:, :-1].sum(axis=1)  # tail bucket at max_count
    return pmf, mu


def rung_probs(pmf, rungs=(0.5, 1.5, 2.5, 3.5)):
    cdf = np.cumsum(pmf, axis=1)
    out = {}
    for L in rungs:
        k = int(np.floor(L))
        out[L] = 1.0 - cdf[:, k]
    return out


# ---- paired arms -------------------------------------------------------

def naive_baseline(feat):
    """20-game shrunk trailing points/game as a Poisson rate (PREREG bar 1)."""
    rate = feat["pts_pg_ewm15"].fillna(0.55).clip(lower=0.02)
    return rate.to_numpy(dtype=float)


def mod38_arm(feat, team_gf):
    """Causal in-code reconstruction of MOD-38 compound thinning.

    Team goals T ~ Poisson(team_gf); per goal the player is scorer with
    p_s = mu_g/team_gf or assister with p_a = mu_a/team_gf (mutually
    exclusive); points PMF is the Poisson compound of that categorical.
    mu_g / mu_a come from the causal per-60 EWMs x expected TOI.
    """
    toi_h = feat["toi_ewm15"].fillna(PRIOR_TOI).clip(lower=1.0) / 60.0
    mu_g = (feat["goal60_ewm15"].fillna(0.8) * toi_h).to_numpy()
    mu_a = (feat["ast60_ewm15"].fillna(0.8) * toi_h).to_numpy()
    lam = np.clip(team_gf.to_numpy(dtype=float), 1.0, 6.0)
    p = np.clip((mu_g + mu_a) / lam, 0.0, 0.95)
    ks = np.arange(13)
    # points | T ~ Binomial(T, p); T ~ Poisson(lam)  =>  points ~ Poisson(lam*p)
    # exactly for the total; the categorical split only matters for the
    # G/A split, so the total PMF is Poisson(mu_g + mu_a) with the MOD-38
    # per-goal cap applied through p (documented equivalence).
    mu_pts = lam * p
    pmf = stats.poisson.pmf(ks[None, :], mu_pts[:, None])
    pmf[:, -1] = 1.0 - pmf[:, :-1].sum(axis=1)
    return pmf
