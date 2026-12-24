"""MOD-BLK-v3 shared functions (pure, offline, unit-tested).

Everything the grading harness shares with v1/v2 is replicated line for line
from beezy-ops/mod-blk-v1/code/build.py and mod-blk-v2/code/build.py (grading
metrics, minutes mixture, witness). The two pre-registered v3 changes live in
`shrink_vec` (Change 1) and `opp_volume_context` (Change 2).
"""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
from numpy.polynomial.hermite_e import hermegauss
from scipy.stats import nbinom

LINES = [0.5, 1.5, 2.5]
GH_X, GH_W = hermegauss(9)
GH_W = GH_W / GH_W.sum()


# ------------------------------------------------------------ basic metrics
def clip(p, lo=1e-6, hi=1 - 1e-6):
    return np.clip(p, lo, hi)


def logit(p):
    p = clip(p)
    return np.log(p / (1 - p))


def logloss(p, y):
    p = clip(p)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ll_rows(p, y):
    p = clip(p)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def recal(p, y):
    x = logit(p)
    X = np.column_stack([np.ones_like(x), x])

    def nll(ab):
        z = X @ ab
        return float(np.sum(np.logaddexp(0, z) - y * z))

    r = minimize(nll, np.array([0.0, 1.0]), method="BFGS")
    return float(r.x[0]), float(r.x[1])


def ece_eqmass(p, y, bins=10):
    order = np.argsort(p)
    ps, ys = np.asarray(p)[order], np.asarray(y)[order]
    n = len(ps)
    edges = np.linspace(0, n, bins + 1).astype(int)
    e = 0.0
    for i in range(bins):
        s, t = edges[i], edges[i + 1]
        if t > s:
            e += (t - s) / n * abs(ps[s:t].mean() - ys[s:t].mean())
    return float(e)


def grade_block(p, y):
    a, b = recal(p, y)
    return dict(logloss=logloss(p, y), slope=b, intercept=a,
                ece=ece_eqmass(p, y), bias=float(np.mean(p - y)),
                base_rate=float(np.mean(y)))


def cluster_boot_se(diff, clusters, rng, B=2000):
    df = pd.DataFrame({"d": diff, "c": clusters})
    g = df.groupby("c")["d"].agg(["sum", "count"])
    sums, cnts = g["sum"].values, g["count"].values
    G = len(sums)
    means = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, G, G)
        means[b] = sums[idx].sum() / cnts[idx].sum()
    return float(means.std(ddof=1)), float(np.percentile(means, 2.5)), \
        float(np.percentile(means, 97.5))


def apply_ab(p, ab):
    a, b = ab
    return clip(1 / (1 + np.exp(-(a + b * logit(p)))))


def cal_line_for(line):
    if line in LINES:
        return line
    if line == 0.0:
        return 0.5
    if line in (1.0, 2.0):
        return line + 0.5
    return 2.5


# ---------------------------------------------------------- count machinery
def alpha_eff_of(alpha, rate_used, var_r, s):
    rel = np.clip((s ** 2) * var_r / np.clip(rate_used, 0.05, None) ** 2, 0.0, 0.50)
    return np.clip(alpha + rel, alpha, 0.65)


def nb_logpmf(y, mu, alpha):
    """Negative Binomial log pmf, mean mu, dispersion alpha (var = mu + alpha mu^2).
    Algebraically identical to scipy nbinom.logpmf(y, n, n/(n+mu)), n = 1/alpha."""
    n = 1.0 / np.asarray(alpha, float)
    mu = np.asarray(mu, float)
    return (gammaln(y + n) - gammaln(n) - gammaln(y + 1.0)
            + n * np.log(n / (n + mu)) + y * np.log(mu / (n + mu)))


def nb_sf(mu, alpha, line):
    n = 1.0 / alpha
    return nbinom.sf(np.floor(line), n, n / (n + mu))


def kappa_count(y, mu, alpha):
    sd = np.sqrt(mu + alpha * mu ** 2)
    return float(np.mean(((y - mu) / sd) ** 2))


def zinb_profile_pi(y, mu, ae):
    n = 1.0 / ae
    lp = nbinom.logpmf(y, n, n / (n + mu))
    best = (float(np.sum(lp)), 0.0)
    is0 = (y == 0)
    for pi in np.arange(0.01, 0.301, 0.01):
        ll0 = np.log(pi + (1 - pi) * np.exp(lp[is0]))
        ll1 = np.log(1 - pi) + lp[~is0]
        v = float(ll0.sum() + ll1.sum())
        if v > best[0]:
            best = (v, float(pi))
    return best[1], best[0] - float(np.sum(lp))


def comps_of(df):
    pf = df["p_foul"].fillna(0.0).values
    keep = 1.0 - pf
    return [(df["w_competitive"].values * keep, df["mu_comp"].values, df["sd_comp"].values),
            (df["w_blowout"].values * keep, df["mu_blow"].values, df["sd_blow"].values),
            (df["w_ot"].values * keep, df["mu_ot"].values, df["sd_ot"].values),
            (pf, df["mu_foul"].values, df["sd_foul"].fillna(1.0).values)]


def p_over_mixture(rate36, comps, alpha, line, pi_scale=1.0):
    line = np.asarray(line, float)
    total = np.zeros(len(rate36))
    for w, mm, ss in comps:
        w = np.asarray(w, float)
        if np.all(w == 0):
            continue
        acc = np.zeros(len(rate36))
        for x, gw in zip(GH_X, GH_W):
            mins = np.clip(mm + ss * x, 0.25, None)
            acc += gw * nb_sf(rate36 * mins / 36.0, alpha, line)
        total += w * acc
    return total * pi_scale


def mu_mixture(rate36, comps):
    m = np.zeros(len(rate36))
    for w, mm, ss in comps:
        m = m + np.asarray(w, float) * np.asarray(mm, float)
    return rate36 * m / 36.0


# ============================================================ CHANGE 1
def shrink_vec(n_prior, s_max, k):
    """Per-player evidence-weighted shrink s_i = s_max * n / (n + k).
    k == 0 is the nested constant shrink (s_i = s_max for everyone, v1)."""
    n = np.asarray(n_prior, float)
    if k == 0:
        return np.full(len(n), float(s_max))
    return s_max * n / (n + k)


def rate_from(mu36, r_pop, s_i, z=None, gamma=0.0):
    rate = r_pop + s_i * (mu36 - r_pop)
    if z is not None and gamma != 0.0:
        rate = rate * np.exp(gamma * z)
    return rate


def count_ll(y, mu36, varr, n_prior, expo, r_pop, s_max, k, alpha, z=None, gamma=0.0):
    s_i = shrink_vec(n_prior, s_max, k)
    rate = rate_from(mu36, r_pop, s_i, z, gamma)
    mu = np.clip(rate * expo / 36.0, 1e-4, None)
    ae = alpha_eff_of(alpha, rate, varr, s_i)
    return float(np.sum(nb_logpmf(y, mu, ae)))


S_GRID_CONST = np.round(np.arange(0.20, 1.001, 0.025), 3)      # v1 grid
A_GRID_CONST = np.round(np.arange(0.02, 0.401, 0.02), 3)       # v1 grid
S_GRID_EVID = np.round(np.arange(0.40, 1.001, 0.05), 3)        # pre-registered
K_GRID_EVID = [0, 3, 6, 10, 15, 25, 40]                        # pre-registered
A_GRID_EVID = np.round(np.arange(0.02, 0.301, 0.02), 3)        # pre-registered


def fit_shrink(y, mu36, varr, n_prior, expo, r_pop, evid):
    """Fit (s_max, k, alpha) by NB count likelihood. evid=False reproduces
    v1's constant-shrink fit (k fixed 0, v1 grids); evid=True uses the
    pre-registered grid including the nested k = 0."""
    ks = K_GRID_EVID if evid else [0]
    s_grid = S_GRID_EVID if evid else S_GRID_CONST
    a_grid = A_GRID_EVID if evid else A_GRID_CONST
    best = (-np.inf, None, None, None)
    for k in ks:
        for a in a_grid:
            for s in s_grid:
                v = count_ll(y, mu36, varr, n_prior, expo, r_pop, float(s), k, float(a))
                if v > best[0]:
                    best = (v, float(s), k, float(a))
    _, s0, k0, a0 = best
    for a in np.round(np.arange(max(0.005, a0 - 0.02), a0 + 0.0201, 0.005), 3):
        for s in np.round(np.arange(max(0.05, s0 - 0.025), s0 + 0.0251, 0.005), 3):
            v = count_ll(y, mu36, varr, n_prior, expo, r_pop, float(s), k0, float(a))
            if v > best[0]:
                best = (v, float(s), k0, float(a))
    return {"s_max": best[1], "k": best[2], "alpha": best[3], "ll": best[0]}


def fit_gamma(y, mu36, varr, n_prior, expo, z, r_pop, params):
    """Gamma for the multiplier exp(gamma * z), shrink params fixed."""
    def ll_g(g):
        return count_ll(y, mu36, varr, n_prior, expo, r_pop, params["s_max"],
                        params["k"], params["alpha"], z, g)

    g_grid = np.round(np.arange(-1.5, 1.501, 0.1), 2)
    lls = [ll_g(float(g)) for g in g_grid]
    g_hat = float(g_grid[int(np.argmax(lls))])
    best = max(lls)
    for g in np.round(np.arange(g_hat - 0.1, g_hat + 0.1001, 0.02), 2):
        v = ll_g(float(g))
        if v > best:
            best, g_hat = v, float(g)
    return g_hat, best - ll_g(0.0)


# ============================================================ CHANGE 2
def opp_volume_context(tt, league_mean, k_games, fit_cutoff):
    """Leak-safe opponent two-point-attempt volume.

    tt: one row per (game_id, team_id) with columns game_id, team_id,
        game_date, fga2 (team field goal two-point attempts that game).
    Returns tt with `opp_rate_shrunk` = (sum of the team's fga2 over strictly
    PRIOR games + k_games * league_mean) / (n prior games + k_games), and
    `league_mean_fit` used. The cumulative sum is taken in (game_date,
    game_id) order and the current game is subtracted, so a game never sees
    itself or any later game.
    """
    tt = tt.sort_values(["team_id", "game_date", "game_id"]).reset_index(drop=True)
    g = tt.groupby("team_id")
    tt["cum_prior"] = g["fga2"].cumsum() - tt["fga2"]
    tt["n_prior"] = g.cumcount()
    tt["opp_rate_shrunk"] = (tt["cum_prior"] + k_games * league_mean) / (tt["n_prior"] + k_games)
    return tt


# ============================================================ witness
def blend_witness(cons, model, y, clusters, rng, B=1000):
    """v1 protocol: probability-space linear blend, c grid step 0.01,
    cluster bootstrap over `clusters` (event ids)."""
    pc, pm = np.asarray(cons, float), np.asarray(model, float)
    cs = np.round(np.arange(0, 1.001, 0.01), 2)
    lls_c = [logloss((1 - c) * pc + c * pm, y) for c in cs]
    c_star = float(cs[int(np.argmin(lls_c))])
    uniq, inv = np.unique(clusters, return_inverse=True)
    order = np.argsort(inv, kind="stable")
    counts = np.bincount(inv)
    starts = np.concatenate([[0], np.cumsum(counts)])
    pc_o, pm_o, y_o = pc[order], pm[order], y[order]
    slices = np.split(np.arange(len(y_o)), starts[1:-1])
    G = len(uniq)
    boot_cs = np.empty(B)
    for b in range(B):
        sel = rng.integers(0, G, G)
        take = np.concatenate([slices[g] for g in sel])
        pb, mb, yb = pc_o[take], pm_o[take], y_o[take]
        llb = [logloss((1 - c) * pb + c * mb, yb) for c in cs]
        boot_cs[b] = float(cs[int(np.argmin(llb))])
    return {"n_k3_holdout": int(len(y)), "c_star": c_star,
            "p_cstar_gt_0": float(np.mean(boot_cs > 0)),
            "boot_cstar_mean": float(boot_cs.mean()),
            "boot_cstar_p05": float(np.percentile(boot_cs, 5)),
            "ll_at_cstar": float(np.min(lls_c)), "ll_cons": logloss(pc, y),
            "ll_model": logloss(pm, y)}
