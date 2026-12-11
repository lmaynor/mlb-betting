"""Diagnostic: where does s land under (a) count LL on all fit-window
player-games (the shipped spec) vs (b) binary LL at market lines on
fit-window priced rows? And what holdout raw slope does each imply?
Estimation uses fit window only; holdout is touched only to READ the
implied slope of the two candidate s values (a specification check,
reported as such in the build report)."""
import numpy as np
import pandas as pd
from scipy.stats import nbinom
from scipy.optimize import minimize
from numpy.polynomial.hermite_e import hermegauss

BASE = "/home/hatch/workspace/beezy"
ALPHA = {"assists": 0.08, "threes": 0.13}
RATE_COL = {"assists": "ast36_mu", "threes": "fgm336_mu"}
GH_X, GH_W = hermegauss(9)
GH_W = GH_W / GH_W.sum()


def nb_sf(mu, alpha, line):
    n = 1.0 / alpha
    return nbinom.sf(np.floor(line), n, n / (n + mu))


def p_over_mixture(rate36, comps, alpha, line):
    line = np.asarray(line, float)
    total = np.zeros(len(rate36))
    for w, mm, ss in comps:
        w = np.asarray(w, float)
        acc = np.zeros(len(rate36))
        for x, gw in zip(GH_X, GH_W):
            mins = np.clip(mm + ss * x, 0.25, None)
            acc += gw * nb_sf(rate36 * mins / 36.0, alpha, line)
        total += w * acc
    return total


def comps_of(df):
    return [(df["w_competitive"].values, df["mu_comp"].values, df["sd_comp"].values),
            (df["w_blowout"].values, df["mu_blow"].values, df["sd_blow"].values),
            (df["w_ot"].values, df["mu_ot"].values, df["sd_ot"].values)]


def clip(p):
    return np.clip(p, 1e-6, 1 - 1e-6)


def logit(p):
    p = clip(p)
    return np.log(p / (1 - p))


def recal_slope(p, y):
    x = logit(p)
    X = np.column_stack([np.ones_like(x), x])

    def nll(ab):
        z = X @ ab
        return float(np.sum(np.logaddexp(0, z) - y * z))

    r = minimize(nll, np.array([0.0, 1.0]), method="BFGS")
    return float(r.x[1])


def bll(p, y):
    p = clip(p)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


J = pd.read_parquet(f"{BASE}/mod-ast-3pm-v2/outputs/joined_priced_rows.parquet")
J = J.dropna(subset=["p_ship_noabs", "mu_ship_noabs"])
for stat in ["assists", "threes"]:
    alpha = ALPHA[stat]
    rc = RATE_COL[stat]
    P = J[J["stat"] == stat]
    F = P[P["game_date"] < "2024-10-01"]
    H = P[P["game_date"] >= "2024-10-01"]
    r_pop = {"assists": 3.838, "threes": 1.883}[stat]
    print(f"\n{stat}: fit priced {len(F)}, holdout {len(H)}")
    for label, frame in [("fit", F), ("holdout", H)]:
        comps = comps_of(frame)
        line = frame["line"].values
        y = frame["over"].values
        rows = []
        for s in [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]:
            rate = r_pop + s * (frame[rc].values - r_pop)
            p = p_over_mixture(rate, comps, alpha, line)
            rows.append((s, bll(p, y), recal_slope(p, y) if label == "holdout" else np.nan))
        for s, ll, sl in rows:
            print(f"  {label} s={s:.1f} binaryLL={ll:.4f}" + (f" raw_slope={sl:.3f}" if label == "holdout" else ""))
