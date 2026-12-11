"""MOD-REB-v2 fit + grade.

Model (per player-game row, all inputs pre-game):
  mu(m) = (m/36) * reb36_mu(priors v2) * (share_o * env_o + share_d * env_d)
  env_o = (pace * miss-per-poss of own team) / league reference
  env_d = same for the opponent;  share from the sequential OREB-share state.
  Y | m ~ NegBin(mu(m), alpha), Var = mu + alpha * mu^2.
  P(Y > L) integrates over the T2 minutes mixture (3 macro regimes x the
  independent foul replacement) by 9-point Gauss-Hermite per branch.

Walk-forward chain (<s asserted):
  fit fold 2023-24 -> score 2024-25 ; fit fold 2024-25 -> score 2025-26.
  Per fold transition: alpha by kappa-matching on the fit fold, then a
  2-parameter Beta (Platt-on-logit) calibration fit on the fit fold.
Nothing is fit on a scored fold. Trunk constants (ENGINE-01) were all
fit before 2024-10-01, strictly before both scored seasons.
"""
import json

import numpy as np
import pandas as pd
from numpy.polynomial.hermite import hermgauss
from scipy.optimize import brentq, minimize
from scipy.special import expit, logit
from scipy.stats import nbinom

B = "/home/hatch/workspace/beezy"
OUT = f"{B}/mod-reb-v2/outputs"
EPS = 1e-6
rng = np.random.default_rng(20261202)

rows = pd.read_parquet(f"{OUT}/rows_all.parquet")
meta = json.load(open(f"{OUT}/bridge_meta.json"))
MISS_LG = meta["miss_per_poss_lg"]

# league pace reference from the burn-in season (team_game, 2022-23)
tg = pd.read_parquet(f"{B}/engine-build/tables/team_game.parquet")
tg["game_date"] = pd.to_datetime(tg["game_date"])
LG_PACE = float(tg[tg["game_date"] < "2023-10-01"]["poss"].mean())
print("LG_PACE", round(LG_PACE, 2), "MISS_LG", MISS_LG)

need = ["reb36_mu", "oreb_share_hat", "pace_g", "fga_poss_hat", "fg_pct_hat",
        "opp_fga_poss_hat", "opp_fg_pct_hat", "mu_comp", "sd_comp", "mu_blow",
        "sd_blow", "mu_ot", "sd_ot", "p_foul", "mu_foul", "sd_foul"]
bad = rows[need].isna().any(axis=1)
print("rows dropped for missing inputs:", int(bad.sum()))
rows = rows[~bad].copy()
quar = rows["in_quarantine"] == True
print("quarantined rows excluded from grading:", int(quar.sum()))
rows = rows[~quar].copy()

# ------------------------------------------------------------ node tensor
gx, gw = hermgauss(9)
gx = gx * np.sqrt(2.0)
gw = gw / np.sqrt(np.pi)

env_o = (rows["pace_g"] * rows["fga_poss_hat"] * (1 - rows["fg_pct_hat"])
         / (LG_PACE * MISS_LG)).to_numpy()
env_d = (rows["pace_g"] * rows["opp_fga_poss_hat"] * (1 - rows["opp_fg_pct_hat"])
         / (LG_PACE * MISS_LG)).to_numpy()
rate = (rows["reb36_mu"] / 36.0
        * (rows["oreb_share_hat"] * env_o
           + (1 - rows["oreb_share_hat"]) * env_d)).to_numpy()

regimes = [("mu_comp", "sd_comp", "w_competitive"),
           ("mu_blow", "sd_blow", "w_blowout"),
           ("mu_ot", "sd_ot", "w_ot")]
pf = rows["p_foul"].to_numpy()
mu_f = rows["mu_foul"].to_numpy()
sd_f = rows["sd_foul"].to_numpy()

n = len(rows)
MU = np.zeros((n, 54))     # node means of Y
WT = np.zeros((n, 54))     # node weights
col = 0
for mc, sc, wc in regimes:
    mu_r = rows[mc].to_numpy()
    sd_r = rows[sc].to_numpy()
    w_r = rows[wc].to_numpy()
    for branch_mu, branch_sd, branch_w in (
            (mu_r, sd_r, 1 - pf), (mu_f, sd_f, pf)):
        m_nodes = np.clip(branch_mu[:, None] + branch_sd[:, None] * gx[None, :],
                          0.0, None)
        MU[:, col:col + 9] = m_nodes * rate[:, None]
        WT[:, col:col + 9] = (w_r * branch_w)[:, None] * gw[None, :]
        col += 9
EY = (WT * MU).sum(axis=1)
EMU2 = (WT * MU ** 2).sum(axis=1)
rows["mu_y"] = EY
LINE = rows["line"].to_numpy()
Y = rows["y"].to_numpy()
OVER = rows["over"].to_numpy()


def raw_probs(alpha):
    r = 1.0 / alpha
    pnb = r / (r + MU)
    sf = nbinom.sf(np.floor(LINE)[:, None], r, pnb)
    return (WT * sf).sum(axis=1)


def kappa(alpha, idx):
    var = (EY[idx] + EMU2[idx] + alpha * EMU2[idx] - EY[idx] ** 2)
    return float(np.mean((Y[idx] - EY[idx]) ** 2 / var))


def fit_alpha(idx):
    f = lambda a: kappa(a, idx) - 1.0
    lo, hi = 1e-4, 3.0
    if f(lo) < 0:
        return lo
    if f(hi) > 0:
        return hi
    return float(brentq(f, lo, hi, xtol=1e-4))


def fit_platt(p, y):
    z = logit(np.clip(p, EPS, 1 - EPS))

    def nll(ab):
        q = expit(ab[0] + ab[1] * z)
        q = np.clip(q, EPS, 1 - EPS)
        return -np.mean(y * np.log(q) + (1 - y) * np.log(1 - q))

    res = minimize(nll, np.array([0.0, 1.0]), method="Nelder-Mead",
                   options={"xatol": 1e-4, "fatol": 1e-7})
    return float(res.x[0]), float(res.x[1])


def apply_platt(p, ab):
    return expit(ab[0] + ab[1] * logit(np.clip(p, EPS, 1 - EPS)))


# ------------------------------------------------------------ metrics
def ll(y, p):
    p = np.clip(p, EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ece(y, p, bins=10):
    qs = np.quantile(p, np.linspace(0, 1, bins + 1))
    qs[0], qs[-1] = -np.inf, np.inf
    idx = np.clip(np.digitize(p, qs[1:-1]), 0, bins - 1)
    out = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            out += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(out)


def slope_int(y, p):
    a, b = fit_platt(p, y)
    return a, b


def cluster_boot(drow, clusters, B=2000):
    """Bootstrap the mean of per-row values drow, clustered by game."""
    s = pd.Series(drow).groupby(clusters).sum()
    cnt = pd.Series(drow).groupby(clusters).count()
    sv, nv = s.to_numpy(), cnt.to_numpy()
    boots = np.empty(B)
    for i in range(B):
        pick = rng.integers(0, len(sv), len(sv))
        boots[i] = sv[pick].sum() / nv[pick].sum()
    return float(np.std(boots)), float(np.percentile(boots, 2.5)), \
        float(np.percentile(boots, 97.5))


def paired(d, p_model, p_base, label):
    gain = ll(d["over"].to_numpy(), p_base) - ll(d["over"].to_numpy(), p_model)
    se, lo, hi = cluster_boot(gain, d["game_id"].to_numpy())
    return {"vs": label, "ll_model": float(np.mean(ll(d["over"].to_numpy(), p_model))),
            "ll_base": float(np.mean(ll(d["over"].to_numpy(), p_base))),
            "paired_gain": float(np.mean(gain)), "se": se, "ci95": [lo, hi]}


def blend_uplift(d, p_model, p_base, label):
    y = d["over"].to_numpy()
    cl = d["game_id"].to_numpy()
    ws = np.round(np.arange(0.0, 0.601, 0.01), 2)
    llw = np.stack([ll(y, (1 - w) * p_base + w * p_model) for w in ws], axis=1)
    c_star = float(ws[int(np.argmin(llw.mean(axis=0)))])
    # cluster sums of ll per w
    cs = np.zeros((len(np.unique(cl)), len(ws)))
    codes = pd.factorize(cl)[0]
    np.add.at(cs, codes, llw)
    cnt = np.bincount(codes).astype(float)
    Brep = 500
    c_boots = np.empty(Brep)
    for i in range(Brep):
        pick = rng.integers(0, len(cs), len(cs))
        c_boots[i] = ws[int(np.argmin(cs[pick].sum(axis=0) / cnt[pick].sum()))]
    out = {"vs": label, "c_star": c_star,
           "p_c_star_gt_0": float(np.mean(c_boots > 0)),
           "per_w": {}}
    for w in [0.15, 0.20, 0.25, 0.30, 0.35, 0.40]:
        j = int(np.where(ws == w)[0][0])
        gain = ll(y, p_base) - llw[:, j]
        se, lo, hi = cluster_boot(gain, cl, B=1000)
        out["per_w"][str(w)] = {"gain": float(np.mean(gain)), "se": se,
                                "ci95": [lo, hi], "lb_gt_0": bool(lo > 0)}
    out["uplift_pass"] = any(v["lb_gt_0"] for v in out["per_w"].values())
    return out


def grade(d, p_raw, p_cal, alpha_used, extra_bases):
    y = d["over"].to_numpy()
    res = {"n": int(len(d)), "games": int(d["game_id"].nunique()),
           "alpha_used": alpha_used}
    a, b = slope_int(y, p_cal)
    res["model"] = {"ll_raw": float(np.mean(ll(y, p_raw))),
                    "ll_cal": float(np.mean(ll(y, p_cal))),
                    "ece_cal": ece(y, p_cal), "slope": b, "intercept": a,
                    "bias_pp": float(100 * np.mean(p_cal - y))}
    var = (d["mu_y"] + EMU2[[i for i in d.index]] if False else None)
    res["paired"] = [paired(d, p_cal, pb, lab) for lab, pb in extra_bases]
    band = (p_cal >= 0.40) & (p_cal < 0.48)
    res["band_4048"] = {"n": int(band.sum()),
                        "bias_pp": float(100 * np.mean(p_cal[band] - y[band])) if band.sum() else None,
                        "realized_over_rate": float(np.mean(y[band])) if band.sum() else None,
                        "mean_p": float(np.mean(p_cal[band])) if band.sum() else None}
    over_lean = p_cal >= 0.5
    res["side_split"] = {
        "over_lean": {"n": int(over_lean.sum()),
                      "bias_pp": float(100 * np.mean(p_cal[over_lean] - y[over_lean])) if over_lean.sum() else None},
        "under_lean": {"n": int((~over_lean).sum()),
                       "bias_pp": float(100 * np.mean((1 - p_cal[~over_lean]) - (1 - y[~over_lean]))) if (~over_lean).sum() else None}}
    res["blend"] = [blend_uplift(d, p_cal, pb, lab) for lab, pb in extra_bases]
    return res


# ------------------------------------------------------------ the chain
FIT_FOR = {"2024-25": "2023-24", "2025-26": "2024-25"}
SEASON_OF = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
for score_season, fit_season in FIT_FOR.items():
    assert fit_season < score_season, "<s violation"
print("<s assertions pass:", FIT_FOR)

rows = rows.reset_index(drop=True)
pos = {idx: i for i, idx in enumerate(rows.index)}

def fold_rows(source, season_start):
    return rows[(rows["source"] == source)
                & (rows["season_start"] == season_start)]


results = {}
graded_frames = []

# F1: priced 2023-24 (fit alpha + calibration on itself, chain seed)
f1 = fold_rows("priced", 2023)
i1 = f1.index.to_numpy()
a1 = fit_alpha(i1)
p1_raw = raw_probs(a1)[i1]
cal1 = fit_platt(p1_raw, f1["over"].to_numpy())
k1 = kappa(a1, i1)
print(f"F1 fit: alpha={a1:.4f} kappa={k1:.3f} platt={cal1} n={len(f1)}")

# S1: priced 2024-25
s1 = fold_rows("priced", 2024)
i_s1 = s1.index.to_numpy()
p_s1_raw_all = raw_probs(a1)
p_s1_raw = p_s1_raw_all[i_s1]
p_s1_cal = apply_platt(p_s1_raw, cal1)
bases_s1 = [("consensus", s1["p_cons"].to_numpy())]
g1 = grade(s1, p_s1_raw, p_s1_cal, a1, bases_s1)
g1["kappa"] = kappa(a1, i_s1)
results["2024-25_vs_consensus"] = g1
s1o = s1.copy(); s1o["p_model_raw"] = p_s1_raw; s1o["p_model"] = p_s1_cal
graded_frames.append(s1o)
print("S1 graded:", json.dumps(g1["model"]), "paired:", g1["paired"][0]["paired_gain"])

# refit on S1 -> S2
a2 = fit_alpha(i_s1)
p_s1_raw2 = raw_probs(a2)[i_s1]
cal2 = fit_platt(p_s1_raw2, s1["over"].to_numpy())
print(f"S1 refit for S2: alpha={a2:.4f} kappa={kappa(a2, i_s1):.3f} platt={cal2}")

# S2: fold2 2025-26
s2 = fold_rows("fold2", 2025)
i_s2 = s2.index.to_numpy()
p_s2_raw = raw_probs(a2)[i_s2]
p_s2_cal = apply_platt(p_s2_raw, cal2)
stack = s2["p_stack"].to_numpy()
bases_s2 = [("STACK+E", stack)]
g2 = grade(s2, p_s2_raw, p_s2_cal, a2, bases_s2)
g2["kappa"] = kappa(a2, i_s2)
# consensus on the subset that has close-at-open
has_cons = s2["p_cons"].notna().to_numpy()
if has_cons.sum() > 400:
    d2c = s2[has_cons]
    g2["paired_consensus_subset"] = paired(
        d2c, p_s2_cal[has_cons], d2c["p_cons"].to_numpy(), "consensus_close_at_open")
    g2["blend_consensus_subset"] = blend_uplift(
        d2c, p_s2_cal[has_cons], d2c["p_cons"].to_numpy(), "consensus_close_at_open")
    g2["n_consensus_subset"] = int(has_cons.sum())
# STACK+E's own calibration record on the same rows, for the ledger context
a_st, b_st = slope_int(s2["over"].to_numpy(), stack)
g2["stack_self"] = {"ll": float(np.mean(ll(s2["over"].to_numpy(), stack))),
                    "ece": ece(s2["over"].to_numpy(), stack), "slope": b_st,
                    "intercept": a_st,
                    "bias_pp": float(100 * np.mean(stack - s2["over"].to_numpy()))}
band_st = (stack >= 0.40) & (stack < 0.48)
g2["stack_band_4048"] = {"n": int(band_st.sum()),
                         "bias_pp": float(100 * np.mean(stack[band_st] - s2["over"].to_numpy()[band_st])) if band_st.sum() else None}
results["2025-26_vs_stack"] = g2
s2o = s2.copy(); s2o["p_model_raw"] = p_s2_raw; s2o["p_model"] = p_s2_cal
graded_frames.append(s2o)
print("S2 graded:", json.dumps(g2["model"]), "paired vs STACK:", g2["paired"][0]["paired_gain"])

fit_record = {"alpha_F1": a1, "platt_F1": cal1, "kappa_F1": k1,
              "alpha_S1": a2, "platt_S1": cal2, "kappa_S1_at_alpha_S1": kappa(a2, i_s1),
              "fit_for": FIT_FOR}
json.dump({"fit_record": fit_record, "results": results},
          open(f"{OUT}/metrics.json", "w"), indent=1)
pd.concat(graded_frames).to_parquet(f"{OUT}/graded_rows.parquet", index=False)
print("saved metrics + graded rows")
