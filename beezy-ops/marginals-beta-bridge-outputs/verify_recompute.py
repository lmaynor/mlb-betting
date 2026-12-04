"""Independent recomputation pass for the Beta bridge fit.

Deliberately written as a separate code path from run_bridge_fit.py:
- frame rebuilt with merge-based pivoting (not set_index/join);
- marginals computed directly from scipy.stats.nbinom / norm survival
  functions (no shared tail_prob helper);
- layer applied with scipy.stats.beta.cdf (not scipy.special.betainc);
- DD joints computed with scipy.stats.multivariate_normal.cdf
  inclusion-exclusion (not the Owen's-T / Gauss-Legendre quadrature);
- the fit itself is checked by recomputing the fit-partition NLL at the
  reported (a, b) and at perturbed / grid alternatives (local optimality);
- headline metrics and every bar B1-B6 recomputed and compared against
  holdout_metrics.json / holdout_band_table.csv / holdout_decile_table.csv.
Also cross-checks: DD log-loss on ALL holdout rows (B4 robustness), and DD
ECE under the alternative decile assignment (full-frame decile boundaries).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

OUT = Path(__file__).parent
W10 = Path("/home/hatch/workspace/res10-work")
ZLAB = ["<0", "[0,0.75)", "[0.75,1.5)", "[1.5,2.25)", ">=2.25"]
ZB = {"<0": (-np.inf, 0.0), "[0,0.75)": (0.0, 0.75), "[0.75,1.5)": (0.75, 1.5),
      "[1.5,2.25)": (1.5, 2.25), ">=2.25": (2.25, np.inf)}
RHO = {(("P", "R")): 0.416, (("P", "A")): 0.439, (("R", "A")): 0.256}
R3 = np.array([[1.0, 0.416, 0.439], [0.416, 1.0, 0.256], [0.439, 0.256, 1.0]])

# ---------------- independent frame build ----------------
raw = pd.read_parquet(W10 / "dists.parquet")
raw = raw[(raw.league == "nba") & (raw.source == "nba05_form_a")]
frames = []
for stat, sh in (("points", "P"), ("rebounds", "R"), ("assists", "A")):
    s = raw[raw.stat == stat][["date", "name_key", "mu", "disp", "family", "y"]]
    s = s.rename(columns={"mu": f"mu{sh}", "disp": f"disp{sh}", "family": f"fam{sh}", "y": f"y{sh}"})
    frames.append(s)
pg = frames[0].merge(frames[1], on=["date", "name_key"], how="inner").merge(
    frames[2], on=["date", "name_key"], how="inner")
pg = pg.dropna(subset=["yP", "yR", "yA"]).reset_index(drop=True)
assert len(pg) == 12818, len(pg)

def marginal(mu, disp, fam):
    mu = np.asarray(mu, float); disp = np.asarray(disp, float)
    if fam == "negbin":
        n = 1.0 / disp
        return stats.nbinom.sf(9, n, n / (n + mu))
    return stats.norm.sf((9.5 - mu) / disp)

for sh, fam in (("P", "normal"), ("R", "negbin"), ("A", "negbin")):
    assert pg[f"fam{sh}"].iloc[0] == fam
    pg[f"p{sh}"] = marginal(pg[f"mu{sh}"], pg[f"disp{sh}"], fam)
    pg[f"hit{sh}"] = (pg[f"y{sh}"] >= 10).astype(float)
    sd = np.sqrt(pg[f"mu{sh}"] + pg[f"disp{sh}"] * pg[f"mu{sh}"] ** 2) if fam == "negbin" \
        else pg[f"disp{sh}"].to_numpy()
    z = (9.5 - pg[f"mu{sh}"].to_numpy()) / sd
    band = np.full(len(pg), "", dtype=object)
    for lab, (a, b) in ZB.items():
        band[(z >= a) & (z < b)] = lab
    pg[f"band{sh}"] = band
pg["dd_y"] = ((pg.hitP > 0) & ((pg.hitR > 0) | (pg.hitA > 0))).astype(float)
pg["td_y"] = ((pg.hitP > 0) & (pg.hitR > 0) & (pg.hitA > 0)).astype(float)

fit = pg[pg.date <= "2025-12-31"].copy()
hold = pg[pg.date >= "2026-01-01"].copy()
assert len(fit) == 8506 and len(hold) == 4312, (len(fit), len(hold))

# ---------------- apply layer via beta.cdf ----------------
params = {(p["stat"], p["band"]): p for p in json.loads((OUT / "fitted_params.json").read_text())}
STAT_SH = {"rebounds": "R", "assists": "A"}
for stat, sh in STAT_SH.items():
    p_new = hold[f"p{sh}"].to_numpy().copy()
    for band in ZLAB:
        prm = params[(stat, band)]
        if prm["status"] == "fitted":
            m = (hold[f"band{sh}"] == band).to_numpy()
            p_new[m] = stats.beta.cdf(p_new[m], prm["a"], prm["b"])
    hold[f"p{sh}_post"] = p_new
hold["pP_post"] = hold["pP"]

# ---------------- fit optimality check (fit partition, independent) ----------------
fit_checks = {}
for (stat, band), prm in params.items():
    if prm["status"] != "fitted":
        continue
    sh = STAT_SH[stat]
    sub = fit[fit[f"band{sh}"] == band]
    p = sub[f"p{sh}"].to_numpy(); y = sub[f"hit{sh}"].to_numpy()
    def nll(a, b):
        pp = np.clip(stats.beta.cdf(p, a, b), 1e-12, 1 - 1e-12)
        return -float(np.sum(y * np.log(pp) + (1 - y) * np.log(1 - pp)))
    base = nll(prm["a"], prm["b"])
    perturbed = [nll(prm["a"] * f1, prm["b"] * f2)
                 for f1 in (0.9, 1.0, 1.1) for f2 in (0.9, 1.0, 1.1) if (f1, f2) != (1.0, 1.0)]
    grid = min(nll(a, b) for a in np.geomspace(0.1, 20, 25) for b in np.geomspace(0.1, 20, 25))
    fit_checks[f"{stat}|{band}"] = dict(
        nll_at_reported=base, nll_reported_by_main=prm["nll_fit"],
        nll_identity=nll(1.0, 1.0), nll_identity_main=prm["nll_identity"],
        beats_all_perturbations=bool(base <= min(perturbed) + 1e-9),
        grid_best_nll=float(grid), within_half_nll_of_grid_best=bool(base <= grid + 0.5))

# ---------------- DD via multivariate_normal.cdf ----------------
def dd_td(pP, pR, pA):
    pP = np.clip(np.asarray(pP, float), 1e-12, 1 - 1e-12)
    pR = np.clip(np.asarray(pR, float), 1e-12, 1 - 1e-12)
    pA = np.clip(np.asarray(pA, float), 1e-12, 1 - 1e-12)
    tP = stats.norm.ppf(1 - pP); tR = stats.norm.ppf(1 - pR); tA = stats.norm.ppf(1 - pA)
    def bvn_exc(t1, t2, rho):
        cov = [[1.0, rho], [rho, 1.0]]
        joint_le = np.array([stats.multivariate_normal.cdf([a, b], cov=cov)
                             for a, b in zip(t1, t2)])
        return 1.0 - stats.norm.cdf(t1) - stats.norm.cdf(t2) + joint_le
    jPR = bvn_exc(tP, tR, RHO[("P", "R")])
    jPA = bvn_exc(tP, tA, RHO[("P", "A")])
    jPRA = np.array([stats.multivariate_normal.cdf([-a, -b, -c], cov=R3)
                     for a, b, c in zip(tP, tR, tA)])
    return jPR + jPA - jPRA, jPRA

hold["dd_pre"], hold["td_pre"] = dd_td(hold.pP, hold.pR, hold.pA)
hold["dd_post"], hold["td_post"] = dd_td(hold.pP_post, hold.pR_post, hold.pA_post)

# ---------------- metrics ----------------
def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-15, 1 - 1e-15); y = np.asarray(y, float)
    return -float(np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def gp(p, y):
    return float((np.asarray(p, float) - np.asarray(y, float)).mean() * 100)

V = {}
for stat, sh in (("points", "P"), ("rebounds", "R"), ("assists", "A")):
    V[f"gap_pre_{stat}_pp"] = gp(hold[f"p{sh}"], hold[f"hit{sh}"])
    V[f"gap_post_{stat}_pp"] = gp(hold[f"p{sh}_post"], hold[f"hit{sh}"])
    V[f"ll_pre_{stat}"] = ll(hold[f"p{sh}"], hold[f"hit{sh}"])
    V[f"ll_post_{stat}"] = ll(hold[f"p{sh}_post"], hold[f"hit{sh}"])
cop = hold[hold[["pP", "pR", "pA"]].max(axis=1) >= 0.005].copy()
cop["decile"] = pd.qcut(cop.dd_pre, 10, labels=False, duplicates="drop")
dec = cop.groupby("decile").agg(n=("dd_y", "size"), pre=("dd_pre", "mean"),
                                post=("dd_post", "mean"), real=("dd_y", "mean")).reset_index()
dec["gap_pre_pp"] = (dec.pre - dec.real) * 100
dec["gap_post_pp"] = (dec.post - dec.real) * 100
V["ece_pre"] = float(dec.gap_pre_pp.abs().mean() / 100)
V["ece_post"] = float(dec.gap_post_pp.abs().mean() / 100)
V["ll_pre_dd"] = ll(cop.dd_pre, cop.dd_y)
V["ll_post_dd"] = ll(cop.dd_post, cop.dd_y)
V["ll_pre_dd_allrows"] = ll(hold.dd_pre, hold.dd_y)
V["ll_post_dd_allrows"] = ll(hold.dd_post, hold.dd_y)
V["dd_gap_pre_pp"] = gp(cop.dd_pre, cop.dd_y)
V["dd_gap_post_pp"] = gp(cop.dd_post, cop.dd_y)
# alternative decile assignment: full-frame dd_pre quantile boundaries
pg_dd, _ = dd_td(pg.pP, pg.pR, pg.pA)
edges = np.quantile(pg_dd, np.linspace(0, 1, 11))
edges[0], edges[-1] = -np.inf, np.inf
cop["decile_ff"] = np.digitize(cop.dd_pre, edges[1:-1])
dec_ff = cop.groupby("decile_ff").agg(pre=("dd_pre", "mean"), post=("dd_post", "mean"),
                                      real=("dd_y", "mean"))
V["ece_pre_ffboundaries"] = float(((dec_ff.pre - dec_ff.real) * 100).abs().mean() / 100)
V["ece_post_ffboundaries"] = float(((dec_ff.post - dec_ff.real) * 100).abs().mean() / 100)

V["B1_pass"] = bool(abs(V["gap_post_rebounds_pp"]) <= 0.50 and abs(V["gap_post_assists_pp"]) <= 0.30
                    and abs(V["gap_post_rebounds_pp"]) < abs(V["gap_pre_rebounds_pp"])
                    and abs(V["gap_post_assists_pp"]) < abs(V["gap_pre_assists_pp"]))
V["B2_pass"] = bool(V["ece_post"] <= 0.015 and V["ece_post"] < V["ece_pre"])
g = {int(r.decile): (float(r.gap_pre_pp), float(r.gap_post_pp)) for r in dec.itertuples()}
V["B3_pass"] = bool(all(g[d][1] <= 0.6 * g[d][0] for d in (6, 7, 8))
                    and abs(g[0][1]) <= abs(g[0][0]) + 0.50
                    and max(abs(g[d][1]) - abs(g[d][0]) for d in range(10)) <= 1.00)
V["B4_pass"] = bool(V["ll_post_rebounds"] < V["ll_pre_rebounds"]
                    and V["ll_post_assists"] < V["ll_pre_assists"]
                    and V["ll_post_dd"] < V["ll_pre_dd"])
FF = {("rebounds", "<0"): -3.935904418316945, ("rebounds", "[0,0.75)"): 5.615438916000771,
      ("rebounds", "[0.75,1.5)"): 3.7203576330882537, ("rebounds", "[1.5,2.25)"): 1.1567494856873806,
      ("rebounds", ">=2.25"): -0.25626629103722054, ("assists", "<0"): 5.881650345733892,
      ("assists", "[0,0.75)"): 6.631102226840644, ("assists", "[0.75,1.5)"): 4.4001521947821605,
      ("assists", "[1.5,2.25)"): 0.6890283754058478, ("assists", ">=2.25"): -0.0314409369327145}
b5 = {}
for stat, sh in STAT_SH.items():
    for band in ZLAB:
        sub = hold[hold[f"band{sh}"] == band]
        post = gp(sub[f"p{sh}_post"], sub[f"hit{sh}"])
        if (stat, band) == ("assists", "<0"):
            b5[f"{stat}|{band}"] = None
        elif band == ">=2.25":
            b5[f"{stat}|{band}"] = bool(abs(post) <= (0.75 if stat == "rebounds" else 0.50))
        else:
            bar = 0.5 * abs(FF[(stat, band)])
            if band == "[0,0.75)":
                bar = min(bar, 2.00)
            b5[f"{stat}|{band}"] = bool(abs(post) <= bar)
V["B5_by_band"] = b5
V["B5_pass"] = bool(all(v for v in b5.values() if v is not None))
V["B6_valid"] = bool(V["gap_pre_points_pp"] == V["gap_post_points_pp"])
V["VERDICT"] = "PASS" if (V["B1_pass"] and V["B2_pass"] and V["B3_pass"] and V["B4_pass"]
                          and V["B5_pass"] and V["B6_valid"]) else "FAIL"

# ---------------- compare against main run ----------------
M = json.loads((OUT / "holdout_metrics.json").read_text())
cmp_keys = ["gap_pre_points_pp", "gap_post_points_pp", "gap_pre_rebounds_pp", "gap_post_rebounds_pp",
            "gap_pre_assists_pp", "gap_post_assists_pp", "ll_pre_rebounds", "ll_post_rebounds",
            "ll_pre_assists", "ll_post_assists", "ll_pre_dd", "ll_post_dd",
            "ece_pre", "ece_post", "dd_gap_pre_pp", "dd_gap_post_pp"]
diffs = {k: abs(V[k] - M[k]) for k in cmp_keys}
bar_agree = {b: bool(V[b] == M[b]) for b in ("B1_pass", "B2_pass", "B3_pass", "B4_pass", "B5_pass", "B6_valid")}
band_main = pd.read_csv(OUT / "holdout_band_table.csv")
b5_main = {(r.stat, r.band): (None if pd.isna(r.B5_pass) else bool(r.B5_pass)) for r in band_main.itertuples()}
b5_agree = all(b5_main[tuple(k.split("|"))] == v for k, v in b5.items())
dec_main = pd.read_csv(OUT / "holdout_decile_table.csv")
dec_diffs = [abs(float(dec.loc[dec.decile == int(r.decile), "gap_pre_pp"].iloc[0]) - float(r.gap_pre_pp))
             + abs(float(dec.loc[dec.decile == int(r.decile), "gap_post_pp"].iloc[0]) - float(r.gap_post_pp))
             for r in dec_main.itertuples()]

report = dict(
    metric_abs_diffs=diffs,
    max_metric_abs_diff=float(max(diffs.values())),
    bar_agreement=bar_agree,
    b5_by_band_agreement=bool(b5_agree),
    decile_gap_abs_diff_sum_pp=float(sum(dec_diffs)),
    verification_verdict=V["VERDICT"],
    main_verdict=M["VERDICT"],
    verdict_agreement=bool(V["VERDICT"] == M["VERDICT"]),
    fit_optimality_checks=fit_checks,
    cross_checks=dict(
        dd_logloss_all_holdout_rows=dict(pre=V["ll_pre_dd_allrows"], post=V["ll_post_dd_allrows"],
                                         post_better=bool(V["ll_post_dd_allrows"] < V["ll_pre_dd_allrows"])),
        ece_fullframe_boundary_deciles=dict(pre=V["ece_pre_ffboundaries"],
                                            post=V["ece_post_ffboundaries"],
                                            post_le_ceiling=bool(V["ece_post_ffboundaries"] <= 0.015),
                                            post_better=bool(V["ece_post_ffboundaries"] < V["ece_pre_ffboundaries"]))),
)
(OUT / "verification.json").write_text(json.dumps(report, indent=1, default=float))
print(json.dumps(report, indent=1, default=float))
