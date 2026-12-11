"""MOD-NHL-SV-v1.1 core: five-component game-script mixture over the served mu.

Components: clean / pulled / hook / ot / shootout.
Each component is a Negative Binomial with mean = mu * s_c and dispersion
a_c (var = mean + a_c * mean^2), fit by MLE on labeled goalie-games.
Component weights are pregame: trailing team rates (last 40 team games) and
goalie hook rate (last 30 starts), hierarchically shrunk toward league base
rates. The served global alpha is NOT retuned anywhere: the baseline keeps
each row's own banked alpha; the mixture's component dispersions are part of
the mixture fit itself, as prescribed.
"""
import numpy as np
import pandas as pd
from scipy.stats import nbinom
from scipy.optimize import minimize

COMPONENTS = ["clean", "pulled", "hook", "ot", "shootout"]


def nb_p_over(mu, alpha, line):
    """P(X > line) for X ~ NegBin(mean=mu, var=mu+alpha*mu^2); line is x.5."""
    mu = np.asarray(mu, dtype=float)
    n = 1.0 / alpha
    p = n / (n + mu)
    return 1.0 - nbinom.cdf(np.floor(line), n, p)


def fit_component(rows):
    """MLE for (s_c, a_c) on labeled rows with columns mu, saves."""
    mu = rows.mu.values.astype(float)
    y = rows.saves.values.astype(float)
    if len(rows) < 30:
        return {"s": float(y.sum() / mu.sum()), "a": 0.05, "n": int(len(rows)),
                "degenerate": True}

    def nll(theta):
        s, a = np.exp(theta[0]), np.exp(theta[1])
        m = mu * s
        n = 1.0 / a
        p = n / (n + m)
        return -np.sum(nbinom.logpmf(y, n, p))

    x0 = np.log([y.sum() / mu.sum(), 0.05])
    res = minimize(nll, x0, method="Nelder-Mead",
                   options={"maxiter": 500, "xatol": 1e-4, "fatol": 1e-4})
    s, a = np.exp(res.x)
    return {"s": float(s), "a": float(a), "n": int(len(rows)), "degenerate": False}


def fit_mixture(fit_rows):
    """fit_rows: labeled goalie-games (mu, saves, label). Returns params dict
    with per-component (s, a) and league base rates (label mix)."""
    params = {"components": {}, "base_rates": {}}
    mix = fit_rows.label.value_counts(normalize=True)
    for c in COMPONENTS:
        params["base_rates"][c] = float(mix.get(c, 0.0))
        params["components"][c] = fit_component(fit_rows[fit_rows.label == c])
    return params


def component_weights(rows, base_rates):
    """Pregame component probabilities from trailing counts.
    rows need: n_team40, k_pull40, k_hook40, k_ot40, k_so40, n_goalie30,
    k_ghook30, game_type. Returns DataFrame of weights per component."""
    def shrunk(k, n, base, k_prior):
        return (k + k_prior * base) / (n + k_prior)

    b = base_rates
    ev2comp = {"pull": "pulled", "hook": "hook", "ot": "ot", "so": "shootout"}
    team = {c: shrunk(rows[f"k_{c}40"].values, rows.n_team40.values, b[ev2comp[c]], 12.0)
            for c in ["pull", "hook", "ot", "so"]}
    # map team event names to component names
    w = {}
    w["pulled"] = team["pull"]
    w["ot"] = team["ot"]
    w["shootout"] = team["so"]
    # hook: goalie's own trailing rate shrunk toward the team hook rate
    w["hook"] = (rows.k_ghook30.values + 8.0 * team["hook"]) / (rows.n_goalie30.values + 8.0)
    w["clean"] = 1.0 - (w["pulled"] + w["ot"] + w["shootout"] + w["hook"])
    W = pd.DataFrame(w)
    for c in COMPONENTS:
        W[c] = W[c].clip(lower=0.002, upper=0.65)
    # playoffs: no shootouts
    if "game_type" in rows.columns:
        W.loc[rows.game_type.values == 3, "shootout"] = 0.0
    W["clean"] = W["clean"].clip(lower=0.05)
    W = W.div(W.sum(axis=1), axis=0)
    return W[COMPONENTS]


def mixture_p_over(rows, params, mu_col="mu"):
    """rows: priced rows with mu, line, trailing counts, game_type."""
    W = component_weights(rows, params["base_rates"])
    mu = rows[mu_col].values.astype(float)
    line = rows.line.values.astype(float)
    p = np.zeros(len(rows))
    for c in COMPONENTS:
        cp = params["components"][c]
        p += W[c].values * nb_p_over(mu * cp["s"], cp["a"], line)
    return p, W
