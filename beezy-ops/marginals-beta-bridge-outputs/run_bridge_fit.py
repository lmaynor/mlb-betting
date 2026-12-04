"""Beta tail-shrink bridge fit — executed EXACTLY per the pre-registration
~/workspace/beezy/marginals-beta-bridge-preregistration-2026-11-19.md.

Protocol locks honored here:
- Frame: res10-work/dists.parquet, league=nba, source=nba05_form_a,
  stat in {points, rebounds, assists}, pivoted on (date, name_key), inner join,
  rows with any missing realized y dropped -> 12,818 player-games
  (2025-01-02 .. 2026-06-14). Frame construction + tail function copied from
  the diagnostic lane's run_diagnostic.py (which reproduced the RES-15 packet
  headlines exactly).
- Split: fit = dates 2025-01-02..2025-12-31 (8,506); holdout = 2026-01-01..
  2026-06-14 (4,312). Fit sees only the fit partition.
- Layer: per (stat, z10 band), P' = F_Beta(P_fair; a, b) (regularized
  incomplete beta), bands exactly the diagnostic's strata. FIT bands per
  pre-reg S2 table; IDENTITY bands untouched; assists z10<0 identity.
  Fit = Bernoulli maximum likelihood on fit-partition rows of the band,
  a, b in [0.05, 50]; band fitted only if fit n >= 150; non-convergence ->
  identity fallback, reported.
- DD: Gaussian-copula construction copied from RES-15's ddtd_reprice.py
  (measured correlations 0.416 / 0.439 / 0.256; dd = jPR + jPA - jPRA with
  dd_y = points-hit AND (reb-hit OR ast-hit)). NO rho re-estimation.
  DD evaluation population mirrors RES-15: max pre-layer marginal >= 0.005.
  Deciles: qcut of PRE-layer DD fair within the holdout DD population,
  fixed across pre/post (same rows, same code path).
- Bars B1-B6 graded exactly as written in pre-reg S4. No retuning anywhere.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize
from scipy.special import betainc, ndtr, owens_t

OUT = Path(__file__).parent
W10 = Path("/home/hatch/workspace/res10-work")
DIAG = Path("/home/hatch/workspace/beezy/marginals-diagnostic-outputs")
STATS = ("points", "rebounds", "assists")
SHORT = {"points": "P", "rebounds": "R", "assists": "A"}
EPS_LL = 1e-15          # log-loss evaluation clip (stated convention)
EPS_FIT = 1e-12         # clip inside the fit objective (numerical guard only)

# ---------------------------------------------------------------- tail (verbatim from run_diagnostic.py)
def _negbin_cdf(k, mu, alpha):
    mu = np.asarray(mu, dtype=float); alpha = np.asarray(alpha, dtype=float)
    pois = stats.poisson.cdf(k, mu)
    a = np.where(alpha > 0, alpha, 1.0)
    n = 1.0 / a
    nb = stats.nbinom.cdf(k, n, n / (n + mu))
    return np.where(alpha > 0, nb, pois)

def tail_prob(mu, disp, family, t):
    mu = np.asarray(mu, dtype=float); disp = np.asarray(disp, dtype=float)
    if family == "negbin":
        return 1.0 - _negbin_cdf(np.asarray(t, dtype=float) - 1.0, mu, disp)
    return 1.0 - stats.norm.cdf((np.asarray(t, dtype=float) - 0.5 - mu) / np.maximum(disp, 1e-9))

def model_var(mu, disp, family):
    mu = np.asarray(mu, dtype=float); disp = np.asarray(disp, dtype=float)
    if family == "negbin":
        return mu + np.where(disp > 0, disp, 0.0) * mu * mu
    return disp * disp

# ---------------------------------------------------------------- copula joints (verbatim from ddtd_reprice.py)
_GL_X, _GL_W = np.polynomial.legendre.leggauss(64)

def _gl_grid(t, width=12.0):
    mid = t + width / 2.0
    z = mid[:, None] + (width / 2.0) * _GL_X[None, :]
    w = (width / 2.0) * _GL_W[None, :]
    return z, w

def bvn_exceed(t1, t2, rho):
    t1 = np.asarray(t1, dtype=float); t2 = np.asarray(t2, dtype=float)
    if abs(rho) < 1e-12:
        return (1.0 - ndtr(t1)) * (1.0 - ndtr(t2))
    z, w = _gl_grid(t1)
    dens = np.exp(-0.5 * z * z) / np.sqrt(2.0 * np.pi)
    inner = ndtr((rho * z - t2[:, None]) / np.sqrt(1.0 - rho * rho))
    return (w * dens * inner).sum(axis=1)

def tri_exceed(t1, t2, t3, r12, r13, r23):
    t1 = np.asarray(t1, dtype=float); t2 = np.asarray(t2, dtype=float)
    t3 = np.asarray(t3, dtype=float)
    s2 = np.sqrt(1.0 - r12 * r12); s3 = np.sqrt(1.0 - r13 * r13)
    rc = (r23 - r12 * r13) / (s2 * s3)
    out = np.empty(len(t1))
    CH = 400
    for i in range(0, len(t1), CH):
        sl = slice(i, min(i + CH, len(t1)))
        z, w = _gl_grid(t1[sl])
        dens = np.exp(-0.5 * z * z) / np.sqrt(2.0 * np.pi)
        u2 = (t2[sl][:, None] - r12 * z) / s2
        u3 = (t3[sl][:, None] - r13 * z) / s3
        inner = bvn_exceed(u2.ravel(), u3.ravel(), rc).reshape(z.shape)
        out[sl] = (w * dens * inner).sum(axis=1)
    return out

RHO_MEASURED = (0.416, 0.439, 0.256)   # (pts-reb, pts-ast, reb-ast), RES-12 Run 1

def joints(pP, pR, pA):
    """Return (dd, td) with the RES-15 measured-correlation construction."""
    pP = np.clip(np.asarray(pP, dtype=float), 1e-12, 1 - 1e-12)
    pR = np.clip(np.asarray(pR, dtype=float), 1e-12, 1 - 1e-12)
    pA = np.clip(np.asarray(pA, dtype=float), 1e-12, 1 - 1e-12)
    tP = stats.norm.ppf(1.0 - pP); tR = stats.norm.ppf(1.0 - pR); tA = stats.norm.ppf(1.0 - pA)
    rpr, rpa, rra = RHO_MEASURED
    jPR = bvn_exceed(tP, tR, rpr)
    jPA = bvn_exceed(tP, tA, rpa)
    jPRA = tri_exceed(tP, tR, tA, rpr, rpa, rra)
    return jPR + jPA - jPRA, jPRA

# ---------------------------------------------------------------- frame
d = pd.read_parquet(W10 / "dists.parquet")
d = d[(d.league == "nba") & (d.source == "nba05_form_a") & (d.stat.isin(list(STATS)))]
piv = {}
for stat in STATS:
    s = d[d.stat == stat].set_index(["date", "name_key"])
    piv[stat] = s[["mu", "disp", "family", "y"]].add_suffix(f"_{stat}")
pg = piv["points"].join(piv["rebounds"], how="inner").join(piv["assists"], how="inner")
pg = pg.dropna(subset=["y_points", "y_rebounds", "y_assists"]).reset_index()
assert len(pg) == 12818, len(pg)

for stat in STATS:
    sh = SHORT[stat]
    pg[f"p{sh}"] = tail_prob(pg[f"mu_{stat}"], pg[f"disp_{stat}"], pg[f"family_{stat}"].iloc[0], 10.0)
    pg[f"hit{sh}"] = (pg[f"y_{stat}"] >= 10).astype(float)
pg["dd_y"] = ((pg.hitP > 0) & ((pg.hitR > 0) | (pg.hitA > 0))).astype(float)
pg["td_y"] = ((pg.hitP > 0) & (pg.hitR > 0) & (pg.hitA > 0)).astype(float)

# z10 per stat (diagnostic's computation: sd = sqrt(model_var); z10 = (9.5 - mu)/sd)
ZBINS = [(-np.inf, 0.0), (0.0, 0.75), (0.75, 1.5), (1.5, 2.25), (2.25, np.inf)]
ZLAB = ["<0", "[0,0.75)", "[0.75,1.5)", "[1.5,2.25)", ">=2.25"]
for stat in STATS:
    fam = pg[f"family_{stat}"].iloc[0]
    sd = np.sqrt(model_var(pg[f"mu_{stat}"], pg[f"disp_{stat}"], fam))
    z10 = (9.5 - pg[f"mu_{stat}"]) / sd
    lab = np.empty(len(pg), dtype=object)
    for (a, b), l in zip(ZBINS, ZLAB):
        lab[(z10 >= a) & (z10 < b)] = l
    pg[f"z10_{stat}"] = z10
    pg[f"band_{stat}"] = lab

# ---------------------------------------------------------------- frame validation vs published numbers
val = {"n_frame": int(len(pg))}
for stat in STATS:
    sh = SHORT[stat]
    val[f"marg_{stat}"] = dict(mean_fair=float(pg[f"p{sh}"].mean()), realized=float(pg[f"hit{sh}"].mean()))
# published (ddtd_summary.json / diagnostic memo): P .57722016/.58300827, R .09873738/.08800125, A .02882014/.02278046
assert abs(val["marg_points"]["mean_fair"] - 0.577220158663446) < 1e-9
assert abs(val["marg_rebounds"]["mean_fair"] - 0.09873738300445756) < 1e-9
assert abs(val["marg_assists"]["mean_fair"] - 0.028820137004252892) < 1e-9
# full-frame z10 band gaps vs the diagnostic's b_z10_bins.csv
zref = pd.read_csv(DIAG / "b_z10_bins.csv")
max_band_dev_pp = 0.0
for _, r in zref.iterrows():
    sub = pg[pg[f"band_{r.stat}"] == r.z10_bin]
    assert len(sub) == int(r.n), (r.stat, r.z10_bin, len(sub), int(r.n))
    gap = float((sub[f"p{SHORT[r.stat]}"] - sub[f"hit{SHORT[r.stat]}"]).mean() * 100)
    max_band_dev_pp = max(max_band_dev_pp, abs(gap - float(r.delta_pp)))
val["max_fullframe_band_gap_dev_pp_vs_diagnostic"] = max_band_dev_pp
assert max_band_dev_pp < 0.01, max_band_dev_pp

# full-frame DD validation vs RES-15 (ddtd_summary.json): copula pop n=12681,
# dd_measured 0.1042042422801094, realized 0.0887154009936125
pg["dd_pre"], pg["td_pre"] = joints(pg.pP, pg.pR, pg.pA)
cop_full = pg[pg[["pP", "pR", "pA"]].max(axis=1) >= 0.005]
val["copula_pop_full_n"] = int(len(cop_full))
val["dd_pre_full_mean"] = float(cop_full.dd_pre.mean())
val["dd_realized_full_mean"] = float(cop_full.dd_y.mean())
assert len(cop_full) == 12681, len(cop_full)
assert abs(val["dd_pre_full_mean"] - 0.1042042422801094) < 2e-4, val["dd_pre_full_mean"]
assert abs(val["dd_realized_full_mean"] - 0.0887154009936125) < 1e-9
cal_ref = pd.read_csv(Path("/home/hatch/workspace/beezy/breadth-exam-outputs/ddtd/ddtd_calibration.csv"))
cop_full = cop_full.copy()
cop_full["decile_ff"] = pd.qcut(cop_full.dd_pre, 10, labels=False, duplicates="drop")
ff_dec = cop_full.groupby("decile_ff").agg(mean_fair=("dd_pre", "mean"), realized=("dd_y", "mean"))
max_ff_dec_dev = 0.0
for dec in range(10):
    max_ff_dec_dev = max(max_ff_dec_dev,
                         abs(float(ff_dec.loc[dec, "mean_fair"]) - float(cal_ref.loc[dec, "mean_fair"])),
                         abs(float(ff_dec.loc[dec, "realized"]) - float(cal_ref.loc[dec, "realized"])))
val["max_fullframe_decile_dev_vs_ddtd_calibration"] = max_ff_dec_dev
assert max_ff_dec_dev < 2e-4, max_ff_dec_dev
print("FRAME VALIDATION OK:", json.dumps(val, indent=1))

# ---------------------------------------------------------------- split (locked)
pg["partition"] = np.where(pg.date <= "2025-12-31", "fit", "holdout")
fit = pg[pg.partition == "fit"].copy()
hold = pg[pg.partition == "holdout"].copy()
assert len(fit) == 8506, len(fit)
assert len(hold) == 4312, len(hold)
assert fit.date.min() == "2025-01-02" and fit.date.max() == "2025-12-31"
assert hold.date.min() == "2026-01-01" and hold.date.max() == "2026-06-14"

# fit-partition band counts vs pre-reg S2 table
EXPECTED_FIT_N = {("rebounds", "<0"): 496, ("rebounds", "[0,0.75)"): 846,
                  ("rebounds", "[0.75,1.5)"): 1278, ("rebounds", "[1.5,2.25)"): 1640,
                  ("assists", "<0"): 49, ("assists", "[0,0.75)"): 208,
                  ("assists", "[0.75,1.5)"): 588, ("assists", "[1.5,2.25)"): 844}
for (stat, band), n_exp in EXPECTED_FIT_N.items():
    n_got = int((fit[f"band_{stat}"] == band).sum())
    assert n_got == n_exp, (stat, band, n_got, n_exp)
print("SPLIT + FIT BAND COUNTS OK (fit=8506, holdout=4312)")

# ---------------------------------------------------------------- fit the layer (fit partition ONLY)
FIT_BANDS = {"rebounds": ["<0", "[0,0.75)", "[0.75,1.5)", "[1.5,2.25)"],
             "assists": ["[0,0.75)", "[0.75,1.5)", "[1.5,2.25)"]}   # assists <0 IDENTITY per S2
MIN_FIT_N = 150
BOUNDS = [(0.05, 50.0), (0.05, 50.0)]
STARTS = [(1.0, 1.0), (0.5, 0.5), (2.0, 2.0), (1.0, 3.0), (3.0, 1.0),
          (0.3, 0.7), (0.7, 0.3), (5.0, 5.0), (0.2, 1.0), (1.0, 0.2)]

def neg_loglik(params, p, y):
    a, b = params
    pp = np.clip(betainc(a, b, p), EPS_FIT, 1 - EPS_FIT)
    return -float(np.sum(y * np.log(pp) + (1.0 - y) * np.log(1.0 - pp)))

fitted = {}   # (stat, band) -> dict
for stat in ("rebounds", "assists"):
    sh = SHORT[stat]
    for band in ZLAB:
        sub = fit[fit[f"band_{stat}"] == band]
        n = len(sub)
        key = (stat, band)
        if band not in FIT_BANDS[stat]:
            fitted[key] = dict(stat=stat, band=band, status="identity_registered",
                               fit_n=int(n), a=None, b=None)
            continue
        if n < MIN_FIT_N:
            fitted[key] = dict(stat=stat, band=band, status="identity_below_min_fit_n",
                               fit_n=int(n), a=None, b=None)
            continue
        p = sub[f"p{sh}"].to_numpy(); y = sub[f"hit{sh}"].to_numpy()
        nll_identity = neg_loglik((1.0, 1.0), p, y)
        best = None
        for s0 in STARTS:
            res = minimize(neg_loglik, np.array(s0, dtype=float), args=(p, y),
                           method="L-BFGS-B", bounds=BOUNDS,
                           options=dict(maxiter=500, ftol=1e-12, gtol=1e-10))
            if res.success and (best is None or res.fun < best.fun):
                best = res
        if best is None:
            fitted[key] = dict(stat=stat, band=band, status="identity_nonconvergence_fallback",
                               fit_n=int(n), a=None, b=None, nll_identity=nll_identity)
            continue
        a_hat, b_hat = float(best.x[0]), float(best.x[1])
        fitted[key] = dict(stat=stat, band=band, status="fitted", fit_n=int(n),
                           a=a_hat, b=b_hat, nll_fit=float(best.fun), nll_identity=nll_identity,
                           optimizer_message=str(best.message))
for k, v in fitted.items():
    print(k, v)

# ---------------------------------------------------------------- apply layer to holdout
hold = hold.copy()
for stat in ("rebounds", "assists"):
    sh = SHORT[stat]
    p_new = hold[f"p{sh}"].to_numpy().copy()
    for band in ZLAB:
        f = fitted[(stat, band)]
        if f["status"] == "fitted":
            m = (hold[f"band_{stat}"] == band).to_numpy()
            p_new[m] = betainc(f["a"], f["b"], p_new[m])
    hold[f"p{sh}_post"] = p_new
hold["pP_post"] = hold["pP"]   # points untouched (B6)
hold["dd_post"], hold["td_post"] = joints(hold.pP_post, hold.pR_post, hold.pA_post)

# ---------------------------------------------------------------- metrics on holdout
def logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), EPS_LL, 1 - EPS_LL)
    y = np.asarray(y, dtype=float)
    return -float(np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))

def gap_pp(p, y):
    return float((np.asarray(p, dtype=float) - np.asarray(y, dtype=float)).mean() * 100)

M = {}
# B1 pooled gaps per stat (all holdout rows)
for stat in STATS:
    sh = SHORT[stat]
    M[f"gap_pre_{stat}_pp"] = gap_pp(hold[f"p{sh}"], hold[f"hit{sh}"])
    M[f"gap_post_{stat}_pp"] = gap_pp(hold[f"p{sh}_post"], hold[f"hit{sh}"])
    M[f"ll_pre_{stat}"] = logloss(hold[f"p{sh}"], hold[f"hit{sh}"])
    M[f"ll_post_{stat}"] = logloss(hold[f"p{sh}_post"], hold[f"hit{sh}"])
M["B1_pass"] = bool(abs(M["gap_post_rebounds_pp"]) <= 0.50 and abs(M["gap_post_assists_pp"]) <= 0.30
                    and abs(M["gap_post_rebounds_pp"]) < abs(M["gap_pre_rebounds_pp"])
                    and abs(M["gap_post_assists_pp"]) < abs(M["gap_pre_assists_pp"]))

# DD population + deciles (pre-layer assignment, fixed across pre/post)
cop = hold[hold[["pP", "pR", "pA"]].max(axis=1) >= 0.005].copy()
cop["decile"] = pd.qcut(cop.dd_pre, 10, labels=False, duplicates="drop")
assert cop.decile.nunique() == 10
dec_rows = []
for dec in range(10):
    sub = cop[cop.decile == dec]
    dec_rows.append(dict(decile=dec, n=int(len(sub)),
                         dd_fair_pre=float(sub.dd_pre.mean()), dd_fair_post=float(sub.dd_post.mean()),
                         dd_realized=float(sub.dd_y.mean()),
                         gap_pre_pp=float((sub.dd_pre - sub.dd_y).mean() * 100),
                         gap_post_pp=float((sub.dd_post - sub.dd_y).mean() * 100)))
dec_df = pd.DataFrame(dec_rows)
M["dd_pop_n"] = int(len(cop))
M["dd_gap_pre_pp"] = gap_pp(cop.dd_pre, cop.dd_y)
M["dd_gap_post_pp"] = gap_pp(cop.dd_post, cop.dd_y)
M["ece_pre"] = float(dec_df.gap_pre_pp.abs().mean() / 100)
M["ece_post"] = float(dec_df.gap_post_pp.abs().mean() / 100)
M["B2_pass"] = bool(M["ece_post"] <= 0.015 and M["ece_post"] < M["ece_pre"])
# B3
g = {int(r.decile): (float(r.gap_pre_pp), float(r.gap_post_pp)) for r in dec_df.itertuples()}
M["B3_d678_pass"] = bool(all(g[dd][1] <= 0.6 * g[dd][0] for dd in (6, 7, 8)))
M["B3_d0_pass"] = bool(abs(g[0][1]) <= abs(g[0][0]) + 0.50)
M["B3_nodecile_worse_pass"] = bool(max(abs(g[dd][1]) - abs(g[dd][0]) for dd in range(10)) <= 1.00)
M["B3_pass"] = bool(M["B3_d678_pass"] and M["B3_d0_pass"] and M["B3_nodecile_worse_pass"])
# B4
M["ll_pre_dd"] = logloss(cop.dd_pre, cop.dd_y)
M["ll_post_dd"] = logloss(cop.dd_post, cop.dd_y)
M["B4_pass"] = bool(M["ll_post_rebounds"] < M["ll_pre_rebounds"]
                    and M["ll_post_assists"] < M["ll_pre_assists"]
                    and M["ll_post_dd"] < M["ll_pre_dd"])
# TD diagnostics (not a bar)
M["td_gap_pre_pp"] = gap_pp(cop.td_pre, cop.td_y)
M["td_gap_post_pp"] = gap_pp(cop.td_post, cop.td_y)
M["ll_pre_td"] = logloss(cop.td_pre, cop.td_y)
M["ll_post_td"] = logloss(cop.td_post, cop.td_y)

# B5 band table on holdout
FULLFRAME_GAP = {(r.stat, r.z10_bin): float(r.delta_pp) for r in zref.itertuples()}
band_rows = []
B5_all = True
for stat in ("rebounds", "assists"):
    sh = SHORT[stat]
    for band in ZLAB:
        sub = hold[hold[f"band_{stat}"] == band]
        pre = gap_pp(sub[f"p{sh}"], sub[f"hit{sh}"])
        post = gap_pp(sub[f"p{sh}_post"], sub[f"hit{sh}"])
        ff = FULLFRAME_GAP[(stat, band)]
        f = fitted[(stat, band)]
        if (stat, band) == ("assists", "<0"):
            bar_desc, bar_val, passed = "reported_no_bar", None, None
        elif band == ">=2.25":
            bar_val = 0.75 if stat == "rebounds" else 0.50
            bar_desc = f"identity_band_abs_le_{bar_val}pp"
            passed = bool(abs(post) <= bar_val)
        else:
            bar_val = 0.5 * abs(ff)
            if band == "[0,0.75)":
                bar_val = min(bar_val, 2.00)
                bar_desc = "fitted: <=50% of full-frame gap and <=2.00pp (peak band)"
            else:
                bar_desc = "fitted: <=50% of full-frame gap"
            passed = bool(abs(post) <= bar_val)
        if passed is False:
            B5_all = False
        band_rows.append(dict(stat=stat, band=band, fit_status=f["status"], holdout_n=int(len(sub)),
                              gap_pre_pp=pre, gap_post_pp=post, fullframe_gap_pp=ff,
                              bar=bar_desc, bar_value_pp=bar_val, B5_pass=passed))
band_df = pd.DataFrame(band_rows)
M["B5_pass"] = bool(B5_all)
# B6 points control (validity)
M["B6_points_gap_pre_pp"] = M["gap_pre_points_pp"]
M["B6_points_gap_post_pp"] = M["gap_post_points_pp"]
M["B6_valid"] = bool(M["gap_pre_points_pp"] == M["gap_post_points_pp"]
                     and np.array_equal(hold.pP.to_numpy(), hold.pP_post.to_numpy()))
M["VERDICT"] = "PASS" if (M["B1_pass"] and M["B2_pass"] and M["B3_pass"]
                          and M["B4_pass"] and M["B5_pass"] and M["B6_valid"]) else "FAIL"

# ---------------------------------------------------------------- write outputs
params_out = [dict(stat=v["stat"], band=v["band"], status=v["status"], fit_n=v["fit_n"],
                   a=v.get("a"), b=v.get("b"),
                   nll_fit=v.get("nll_fit"), nll_identity=v.get("nll_identity"))
              for v in (fitted[(s, b)] for s in ("rebounds", "assists") for b in ZLAB)]
(OUT / "fitted_params.json").write_text(json.dumps(params_out, indent=1))
(OUT / "holdout_metrics.json").write_text(json.dumps(M, indent=1, default=float))
(OUT / "frame_validation.json").write_text(json.dumps(val, indent=1, default=float))
band_df.to_csv(OUT / "holdout_band_table.csv", index=False)
dec_df.to_csv(OUT / "holdout_decile_table.csv", index=False)
keep = ["date", "name_key", "partition", "y_points", "y_rebounds", "y_assists",
        "hitP", "hitR", "hitA", "dd_y", "td_y",
        "pP", "pR", "pA", "pP_post", "pR_post", "pA_post",
        "band_points", "band_rebounds", "band_assists",
        "z10_points", "z10_rebounds", "z10_assists", "dd_pre", "dd_post", "td_pre", "td_post"]
hold_out = hold[keep].copy()
cop_idx = cop.set_index(["date", "name_key"]).decile
hold_out["in_dd_population"] = hold_out.set_index(["date", "name_key"]).index.isin(cop_idx.index)
hold_out["decile"] = hold_out.set_index(["date", "name_key"]).index.map(cop_idx)
hold_out.to_parquet(OUT / "holdout_frame.parquet", index=False)
fit_keep = [c for c in keep if c in fit.columns]
fit[fit_keep].to_parquet(OUT / "fit_frame.parquet", index=False)

print(json.dumps(M, indent=1, default=float))
print(band_df.to_string())
print(dec_df.to_string())
print("VERDICT:", M["VERDICT"])
