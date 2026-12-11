"""RES-15: re-price NBA double-double / triple-double proxy constructs with
Run 1's measured correlations vs the shipped table values.

Population: frozen RES-10 distribution panel (~/workspace/res10-work/dists.parquet,
NBA Form A rows). Marginals use the production pop screen's own tail function
(copied verbatim from scripts/distribution_pop_screen.py in mlb-betting-fixes).
Joints: Gaussian copula (the same latent-normal family the tetrachoric
correlations were measured on), computed with scipy.stats.mvn.mvnun.

Rho sets:
  TABLE_PAIRWISE: pts-reb 0.18, pts-ast 0.15, reb-ast 0.22 (SGP tables)
  SHIPPED: DD all pairs 0.18 (nba_dd_proxy archetype); TD all pairs 0.22 (rho_true)
  MEASURED (RES-12 Run 1, literal 10/10 lines): pts-reb 0.416, pts-ast 0.439, reb-ast 0.256
Market comparison: AN milestone 10+ prices from RES-10's priced.parquet
(median implied across books per player-game-stat), joined under independence.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import ndtr, owens_t

BASE = Path(__file__).parent
W = Path("/home/hatch/workspace/res10-work")

# --- tail probabilities, verbatim logic from distribution_pop_screen.py ---
def _negbin_cdf(k, mu, alpha):
    n = 1.0 / np.maximum(alpha, 1e-9)
    return stats.nbinom.cdf(k, n, n / (n + mu))

def tail_prob(mu, disp, family, t):
    if family == "negbin":
        return 1.0 - _negbin_cdf(t - 1.0, mu, disp)
    return 1.0 - stats.norm.cdf((t - 0.5 - mu) / np.maximum(disp, 1e-9))

# --- load + pivot the distribution panel ---
d = pd.read_parquet(W / "dists.parquet")
d = d[(d.league == "nba") & (d.source == "nba05_form_a")
      & (d.stat.isin(["points", "rebounds", "assists"]))]
piv = {}
for stat in ("points", "rebounds", "assists"):
    s = d[d.stat == stat].set_index(["date", "name_key"])
    piv[stat] = s[["mu", "disp", "family", "y"]].add_suffix(f"_{stat}")
pg = piv["points"].join(piv["rebounds"], how="inner").join(piv["assists"], how="inner")
pg = pg.dropna(subset=["y_points", "y_rebounds", "y_assists"]).reset_index()
print(f"player-games with all three distributions + outcomes: {len(pg)}")

for stat, short in (("points", "P"), ("rebounds", "R"), ("assists", "A")):
    pg[f"p{short}"] = tail_prob(pg[f"mu_{stat}"].to_numpy(), pg[f"disp_{stat}"].to_numpy(),
                                pg[f"family_{stat}"].iloc[0], 10.0)
    pg[f"hit{short}"] = (pg[f"y_{stat}"] >= 10).astype(float)

pg["dd_y"] = ((pg.hitP > 0) & ((pg.hitR > 0) | (pg.hitA > 0))).astype(float)
pg["td_y"] = ((pg.hitP > 0) & (pg.hitR > 0) & (pg.hitA > 0)).astype(float)

summary = {"n_player_games": int(len(pg)),
           "marginals": {s: dict(mean_fair=float(pg[f"p{s}"].mean()),
                                 realized_rate=float(pg[f"hit{s}"].mean()))
                         for s in "PRA"},
           "realized": dict(dd_rate=float(pg.dd_y.mean()), td_rate=float(pg.td_y.mean()))}

# --- copula joints ---
def bvn_cdf(h, k, rho):
    """P(Z1 <= h, Z2 <= k) for standard bivariate normal, via Owen's T.
    Vectorized. Validated below against scipy multivariate_normal.cdf."""
    h = np.asarray(h, dtype=float); k = np.asarray(k, dtype=float)
    if abs(rho) < 1e-12:
        return ndtr(h) * ndtr(k)
    s = np.sqrt(1.0 - rho * rho)
    # nudge exact-zero thresholds (error ~1e-9) to keep the Owen form finite
    h = np.where(np.abs(h) < 1e-9, np.sign(h + 1e-12) * 1e-9 + 1e-9, h)
    k = np.where(np.abs(k) < 1e-9, np.sign(k + 1e-12) * 1e-9 + 1e-9, k)
    a = (k / h - rho) / s
    b = (h / k - rho) / s
    return ndtr(h) * ndtr(k) + owens_t(h, a) + owens_t(k, b)

# Gauss-Legendre nodes for the conditioning integrals
_GL_X, _GL_W = np.polynomial.legendre.leggauss(64)

def _gl_grid(t, width=12.0):
    mid = t + width / 2.0
    z = mid[:, None] + (width / 2.0) * _GL_X[None, :]
    w = (width / 2.0) * _GL_W[None, :]
    return z, w

def bvn_exceed(t1, t2, rho):
    """P(Z1 > t1, Z2 > t2) by conditioning on Z1:
    E[ 1(Z1>t1) * Phi((rho*Z1 - t2)/sqrt(1-rho^2)) ], Gauss-Legendre."""
    t1 = np.asarray(t1, dtype=float); t2 = np.asarray(t2, dtype=float)
    if abs(rho) < 1e-12:
        return (1.0 - ndtr(t1)) * (1.0 - ndtr(t2))
    z, w = _gl_grid(t1)
    dens = np.exp(-0.5 * z * z) / np.sqrt(2.0 * np.pi)
    inner = ndtr((rho * z - t2[:, None]) / np.sqrt(1.0 - rho * rho))
    return (w * dens * inner).sum(axis=1)

def tri_exceed(t1, t2, t3, r12, r13, r23):
    """P(Z1>t1, Z2>t2, Z3>t3): condition on Z1 = z; (Z2, Z3)|z is bivariate
    normal with means r12 z, r13 z, sds sqrt(1-r^2), conditional corr
    (r23 - r12 r13) / sqrt((1-r12^2)(1-r13^2)); the inner bivariate
    exceedance is itself evaluated by conditioning quadrature on Z2."""
    t1 = np.asarray(t1, dtype=float); t2 = np.asarray(t2, dtype=float)
    t3 = np.asarray(t3, dtype=float)
    s2 = np.sqrt(1.0 - r12 * r12); s3 = np.sqrt(1.0 - r13 * r13)
    rc = (r23 - r12 * r13) / (s2 * s3)
    out = np.empty(len(t1))
    CH = 400
    for i in range(0, len(t1), CH):
        sl = slice(i, min(i + CH, len(t1)))
        z, w = _gl_grid(t1[sl])                                # (m, 64)
        dens = np.exp(-0.5 * z * z) / np.sqrt(2.0 * np.pi)
        u2 = (t2[sl][:, None] - r12 * z) / s2                   # standardized thr for Z2|z
        u3 = (t3[sl][:, None] - r13 * z) / s3
        inner = bvn_exceed(u2.ravel(), u3.ravel(), rc).reshape(z.shape)
        out[sl] = (w * dens * inner).sum(axis=1)
    return out

def joints(frame, rpr, rpa, rra):
    """Return (dd, td) joint probabilities for rows of frame."""
    tP = stats.norm.ppf(1.0 - frame.pP.to_numpy())
    tR = stats.norm.ppf(1.0 - frame.pR.to_numpy())
    tA = stats.norm.ppf(1.0 - frame.pA.to_numpy())
    jPR = bvn_exceed(tP, tR, rpr)
    jPA = bvn_exceed(tP, tA, rpa)
    jPRA = tri_exceed(tP, tR, tA, rpr, rpa, rra)
    dd = jPR + jPA - jPRA
    return dd, jPRA

# validation: bvn + tri vs scipy multivariate_normal.cdf on random points
rng = np.random.default_rng(15)
_tv = rng.normal(size=(300, 3)) * 1.2
for (a, b, c) in ((0.18, 0.15, 0.22), (0.416, 0.439, 0.256), (0.0, 0.0, 0.0)):
    R = np.array([[1.0, a, b], [a, 1.0, c], [b, c, 1.0]])
    ref = np.array([stats.multivariate_normal.cdf([-x, -y, -z], cov=R)
                    for x, y, z in _tv])
    mine = tri_exceed(_tv[:, 0], _tv[:, 1], _tv[:, 2], a, b, c)
    err = float(np.abs(ref - mine).max())
    print(f"trivariate validation rho=({a},{b},{c}): max abs err {err:.2e}")
    assert err < 2e-4, err
    ref2 = np.array([stats.multivariate_normal.cdf([-x, -y], cov=R[:2, :2])
                     for x, y in _tv[:, :2]])
    err2 = float(np.abs(ref2 - bvn_exceed(_tv[:, 0], _tv[:, 1], a)).max())
    print(f"bivariate validation rho={a}: max abs err {err2:.2e}")
    assert err2 < 2e-4, err2

RHO_SETS = {
    "table_pairwise": (0.18, 0.15, 0.22),
    "measured": (0.416, 0.439, 0.256),
}
SHIPPED_DD = (0.18, 0.18, 0.18)
SHIPPED_TD = (0.22, 0.22, 0.22)

# independence control on a sample
samp = pg.head(2000).copy()
dd_ind, td_ind = joints(samp.assign(pP=samp.pP, pR=samp.pR, pA=samp.pA), 0.0, 0.0, 0.0)
prod_dd = samp.pP * (samp.pR + samp.pA - samp.pR * samp.pA)
prod_td = samp.pP * samp.pR * samp.pA
control_err = float(max(np.abs(dd_ind - prod_dd).max(), np.abs(td_ind - prod_td).max()))
summary["independence_control_max_abs_err"] = control_err
print(f"independence control max abs err: {control_err:.2e}")

rel = pg[pg[["pP", "pR", "pA"]].max(axis=1) >= 0.005].copy()
print(f"copula population (max marginal >= 0.005): {len(rel)}")
for name, (a, b, c) in RHO_SETS.items():
    dd, td = joints(rel, a, b, c)
    rel[f"dd_{name}"] = dd; rel[f"td_{name}"] = td
dd_s, _ = joints(rel, *SHIPPED_DD)
_, td_s = joints(rel, *SHIPPED_TD)
rel["dd_shipped"] = dd_s; rel["td_shipped"] = td_s
rel["dd_indep"] = rel.pP * (rel.pR + rel.pA - rel.pR * rel.pA)
rel["td_indep"] = rel.pP * rel.pR * rel.pA

def block(frame, label):
    out = {"label": label, "n": int(len(frame)),
           "realized_dd": float(frame.dd_y.mean()), "realized_td": float(frame.td_y.mean())}
    for k in ("table_pairwise", "measured", "shipped", "indep"):
        out[f"dd_{k}"] = float(frame[f"dd_{k}"].mean())
        out[f"td_{k}"] = float(frame[f"td_{k}"].mean())
        out[f"dd_bias_{k}"] = float(frame[f"dd_{k}"].mean() - frame.dd_y.mean())
        out[f"td_bias_{k}"] = float(frame[f"td_{k}"].mean() - frame.td_y.mean())
    out["dd_ratio_measured_over_shipped"] = float(
        (frame.dd_measured.sum()) / max(frame.dd_shipped.sum(), 1e-12))
    out["td_ratio_measured_over_shipped"] = float(
        (frame.td_measured.sum()) / max(frame.td_shipped.sum(), 1e-12))
    return out

summary["all_rows"] = block(rel, "copula population")
sub = rel[rel[["pP", "pR", "pA"]].max(axis=1) >= 0.10]
summary["dd_relevant_subset"] = block(sub, "max marginal >= 0.10")

# decile calibration, measured DD
rel["decile"] = pd.qcut(rel.dd_measured, 10, labels=False, duplicates="drop")
cal = (rel.groupby("decile")
       .agg(n=("dd_y", "size"), mean_fair=("dd_measured", "mean"),
            realized=("dd_y", "mean")).reset_index())
cal.to_csv(BASE / "ddtd_calibration.csv", index=False)
summary["dd_measured_deciles"] = cal.to_dict("records")

# --- market comparison: AN milestone 10+ medians from priced.parquet ---
pr = pd.read_parquet(W / "out" / "priced.parquet",
                     columns=["league", "stat", "surface", "date", "game_date",
                              "name_key", "threshold", "implied"])
ms = pr[(pr.league == "nba") & (pr.surface == "milestone") & (pr.threshold == 10)
        & (pr.stat.isin(["points", "rebounds", "assists"]))]
med = (ms.groupby(["game_date", "name_key", "stat"]).implied.median().unstack("stat")
       .rename(columns={"points": "mP", "rebounds": "mR", "assists": "mA"})
       .dropna().reset_index().rename(columns={"game_date": "date"}))
joined = rel.merge(med, on=["date", "name_key"], how="inner")
print(f"market-joined player-games: {len(joined)}")
if len(joined):
    joined["dd_mkt_indep"] = joined.mP * (joined.mR + joined.mA - joined.mR * joined.mA)
    joined["td_mkt_indep"] = joined.mP * joined.mR * joined.mA
    summary["market_subset"] = dict(
        n=int(len(joined)), realized_dd=float(joined.dd_y.mean()),
        realized_td=float(joined.td_y.mean()),
        dd_mkt_indep=float(joined.dd_mkt_indep.mean()),
        td_mkt_indep=float(joined.td_mkt_indep.mean()),
        dd_measured=float(joined.dd_measured.mean()),
        dd_shipped=float(joined.dd_shipped.mean()),
        td_measured=float(joined.td_measured.mean()),
        td_shipped=float(joined.td_shipped.mean()))

rel.to_parquet(BASE / "ddtd_rows.parquet", index=False)
(BASE / "ddtd_summary.json").write_text(json.dumps(summary, indent=1, default=float))
print(json.dumps(summary, indent=1, default=float))
