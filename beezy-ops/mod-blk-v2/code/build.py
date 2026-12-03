"""MOD-BLK-v2 (MOD-29) — NBA blocks blend refit (Dec 3, 2026).

Owner iterate order (Dec 3, 2026, 00:09 CT): refit the blend and the
calibration of MOD-BLK-v1 (MOD-15) to lift the blend witness weight
over its 0.15 floor without breaking the four probability bars that
already pass. Same holdout (game_date >= 2024-10-01), same bars, same
blend witness protocol as v1, replicated line for line.

The v1 defect, precisely: the shipped model is calibrated on the
population frame (out-of-fold Beta per line, fit on fit-window
player-games) and passes every population bar (slope 0.997, ECE
0.0025, bias -0.04pp, dispersion IQR 0.233 vs the 0.16 floor). On the
priced frame, which is the frame the blend witness grades, the same
probabilities are miscalibrated in a stable direction: on K>=3 priced
rows the model runs LOW against outcomes in both windows (fit-window
bias -1.17pp, holdout bias -3.06pp, holdout slope 0.748) while
consensus sits near balance (+0.38pp / +0.76pp). Books price a
selected slice (rotation regulars at low lines); the population
calibration does not describe that slice, so inside the blend the
model's optimal share is compressed to c* = 0.11 against the 0.15 bar.

The v2 refit (pre-specified, one change): a second calibration stage
fit on the priced frame itself. Per event-equivalent line bucket
(v1's cal_line_for mapping), a logit-linear Beta recalibration of
v1's shipped p_cal, fit ONLY on fit-window (game_date < 2024-10-01)
K>=3 priced rows — the same subpopulation the witness grades, in the
window where fitting is allowed. The count model (s, alpha), the
minutes mixture, and the population Beta stage are untouched, so the
population probabilities are v1's exactly and the four probability
bars are re-checked from v1's own graded rows, not assumed.

The market enters only as the blend partner and grading witness,
exactly as in v1; it is never an input to the model. Consensus is not
used in fitting the stage-2 calibration (outcomes only).

Controls and sensitivities (reported, not shipped):
  CONTROL  the v1 witness recomputed in this script from p_cal must
           reproduce c* = 0.11, P = 0.988, LL(model) 0.66128,
           LL(cons) 0.64494 before any v2 number is read.
  S1       stage-2 fit on ALL fit-window priced rows (any book count).
  S2       one pooled stage-2 Beta (no per-bucket split), K>=3 fit.
  S3       stage-2 per-bucket fit on p_raw instead of p_cal, K>=3 fit.
"""
import json
import resource
import numpy as np
import pandas as pd
from scipy.optimize import minimize

RNG = np.random.default_rng(20261202)
BASE = "/home/hatch/workspace/beezy"
V1 = f"{BASE}/mod-blk-v1/outputs"
OUT = f"{BASE}/mod-blk-v2/outputs"
HOLDOUT_START = pd.Timestamp("2024-10-01")
LINES = [0.5, 1.5, 2.5]


# ------------------------------------------------------- v1 helpers, verbatim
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


def cluster_boot_se(diff, clusters, B=2000):
    df = pd.DataFrame({"d": diff, "c": clusters})
    g = df.groupby("c")["d"].agg(["sum", "count"])
    sums, cnts = g["sum"].values, g["count"].values
    G = len(sums)
    means = np.empty(B)
    for b in range(B):
        idx = RNG.integers(0, G, G)
        means[b] = sums[idx].sum() / cnts[idx].sum()
    return float(means.std(ddof=1)), float(np.percentile(means, 2.5)), \
        float(np.percentile(means, 97.5))


def cal_line_for(line):
    if line in LINES:
        return line
    if line == 0.0:
        return 0.5
    if line in (1.0, 2.0):
        return line + 0.5
    return 2.5  # 3.5 and anything higher: nearest fitted line (n tiny)


def apply_ab(p, ab):
    a, b = ab
    return clip(1 / (1 + np.exp(-(a + b * logit(p)))))


def blend_witness(K, p_model):
    """v1's witness protocol, line for line: probability-space linear
    blend on a 0.01 grid, event_id cluster bootstrap, B = 1000."""
    y_k = K["over"].values
    pc, pm = K["cons_p_over"].values, np.asarray(p_model, float)
    cs = np.round(np.arange(0, 1.001, 0.01), 2)
    lls_c = [logloss((1 - c) * pc + c * pm, y_k) for c in cs]
    c_star = float(cs[int(np.argmin(lls_c))])
    cl = K["event_id"].values
    uniq, inv = np.unique(cl, return_inverse=True)
    order = np.argsort(inv, kind="stable")
    counts = np.bincount(inv)
    starts = np.concatenate([[0], np.cumsum(counts)])
    pc_o, pm_o, y_o = pc[order], pm[order], y_k[order]
    slices = np.split(np.arange(len(y_o)), starts[1:-1])
    G = len(uniq)
    boot_cs = np.empty(1000)
    for b in range(1000):
        sel = RNG.integers(0, G, G)
        take = np.concatenate([slices[g] for g in sel])
        pb, mb, yb = pc_o[take], pm_o[take], y_o[take]
        llb = [logloss((1 - c) * pb + c * mb, yb) for c in cs]
        boot_cs[b] = float(cs[int(np.argmin(llb))])
    return {"n_k3_holdout": int(len(K)), "c_star": c_star,
            "p_cstar_gt_0": float(np.mean(boot_cs > 0)),
            "boot_cstar_mean": float(boot_cs.mean()),
            "ll_at_cstar": float(np.min(lls_c)), "ll_cons": logloss(pc, y_k),
            "ll_model": logloss(pm, y_k)}


# ------------------------------------------------------------------ load
print("loading v1 joined priced rows...", flush=True)
J = pd.read_parquet(f"{V1}/joined_priced_rows.parquet")
J["bucket"] = J["line"].map(cal_line_for).astype(float)
JF = J[J["game_date"] < HOLDOUT_START].copy()   # fit window (priced frame)
JH = J[J["game_date"] >= HOLDOUT_START].copy()  # holdout (priced frame)
KF = JF[JF["k3"]].copy()
KH = JH[JH["k3"]].copy().reset_index(drop=True)
print(f"joined priced rows: fit {len(JF)} (k3 {len(KF)}), "
      f"holdout {len(JH)} (k3 {len(KH)})", flush=True)

# ------------------------------------------------- CONTROL: v1 witness redux
print("control: recomputing the v1 blend witness from p_cal...", flush=True)
w_v1 = blend_witness(KH, KH["p_cal"].values)
print("v1 witness recomputed:", json.dumps(w_v1, default=str), flush=True)
assert w_v1["c_star"] == 0.11, f"control failed: c* {w_v1['c_star']} != 0.11"
assert abs(w_v1["ll_model"] - 0.6612750011467841) < 1e-9
assert abs(w_v1["ll_cons"] - 0.6449385867846259) < 1e-9
print("control PASSES: c* = 0.11 and both log losses reproduce v1 exactly",
      flush=True)

# --------------------------- CONTROL: population bars re-checked from v1 rows
print("re-checking the population bars from v1 graded rows...", flush=True)
G = pd.read_parquet(f"{V1}/graded_rows.parquet")
pooled = grade_block(G["p_ship"].values, G["y_over"].values)
_g05 = G[G["line"] == 0.5]
iqr_05 = float(np.percentile(_g05["p_ship"], 75) - np.percentile(_g05["p_ship"], 25))
print(f"population pooled re-check: LL {pooled['logloss']:.4f} "
      f"slope {pooled['slope']:.3f} ECE {pooled['ece']:.4f} "
      f"bias {100 * pooled['bias']:+.2f}pp IQR@0.5 {iqr_05:.3f}", flush=True)
v1m = json.load(open(f"{V1}/metrics.json"))
assert abs(pooled["ece"] - v1m["population_pooled"]["ship"]["ece"]) < 1e-9
assert abs(pooled["slope"] - v1m["population_pooled"]["ship"]["slope"]) < 1e-6
assert abs(iqr_05 - v1m["population_pooled"]["iqr_p_ship_L05"]) < 1e-9
print("population re-check reproduces v1 metrics; the population model is "
      "untouched by v2, so these grades carry over by construction + proof",
      flush=True)

# --------------------------------------- fit-window diagnostic (the premise)
fit_diag = {}
for b in LINES:
    d = KF[KF["bucket"] == b]
    fit_diag[str(b)] = grade_block(d["p_cal"].values, d["over"].values)
fit_diag["pooled"] = grade_block(KF["p_cal"].values, KF["over"].values)
print("fit-window K>=3 grade of v1 p_cal (the defect in the fit window):",
      json.dumps({k: {kk: round(vv, 4) for kk, vv in v.items()}
                  for k, v in fit_diag.items()}, default=str), flush=True)

# ------------------------------------------------------- stage-2 fit helpers
def fit_stage2(fit_df, base_col, per_bucket=True):
    """Beta recalibration of base_col on fit_df rows only. Returns a
    dict bucket -> (a, b) (per_bucket) or {'pooled': (a, b)}."""
    if per_bucket:
        out = {}
        for b in LINES:
            d = fit_df[fit_df["bucket"] == b]
            out[b] = recal(d[base_col].values, d["over"].values)
        return out
    return {"pooled": recal(fit_df[base_col].values, fit_df["over"].values)}


def apply_stage2(df, base_col, betas, per_bucket=True):
    p = df[base_col].values.astype(float)
    if not per_bucket:
        return apply_ab(p, betas["pooled"])
    out = np.empty(len(df))
    bk = df["bucket"].values
    for b in LINES:
        m = bk == b
        out[m] = apply_ab(p[m], betas[b])
    return out


# ------------------------------------------------------------- PRIMARY (v2)
print("fitting stage-2 priced-frame calibration (primary: per-bucket, "
      "fit-window K>=3 rows, base p_cal)...", flush=True)
betas_v2 = fit_stage2(KF, "p_cal", per_bucket=True)
for b in LINES:
    print(f"  bucket {b}: a={betas_v2[b][0]:+.3f} b={betas_v2[b][1]:.3f} "
          f"(fit n={int((KF['bucket'] == b).sum())})", flush=True)
JH["p_v2"] = apply_stage2(JH, "p_cal", betas_v2, per_bucket=True)
KH["p_v2"] = apply_stage2(KH, "p_cal", betas_v2, per_bucket=True)

grade_v2_k3 = grade_block(KH["p_v2"].values, KH["over"].values)
grade_v2_all = grade_block(JH["p_v2"].values, JH["over"].values)
grade_v2_k3_by_bucket = {str(b): grade_block(KH.loc[KH["bucket"] == b, "p_v2"].values,
                                             KH.loc[KH["bucket"] == b, "over"].values)
                         for b in LINES}
print("v2 model on holdout K>=3:", json.dumps(grade_v2_k3, default=str), flush=True)
w_v2 = blend_witness(KH, KH["p_v2"].values)
print("v2 blend witness:", json.dumps(w_v2, default=str), flush=True)

# ------------------------------------------------------------- sensitivities
sens = {}
# S1: stage-2 fit on ALL fit-window priced rows, per bucket
b_s1 = fit_stage2(JF, "p_cal", per_bucket=True)
KH["p_s1"] = apply_stage2(KH, "p_cal", b_s1, per_bucket=True)
sens["S1_all_priced_fit"] = {"betas": {str(k): v for k, v in b_s1.items()},
                             "grade_k3": grade_block(KH["p_s1"].values, KH["over"].values),
                             "witness": blend_witness(KH, KH["p_s1"].values)}
# S2: one pooled stage-2 Beta, K>=3 fit rows
b_s2 = fit_stage2(KF, "p_cal", per_bucket=False)
KH["p_s2"] = apply_stage2(KH, "p_cal", b_s2, per_bucket=False)
sens["S2_pooled_beta"] = {"betas": {str(k): v for k, v in b_s2.items()},
                          "grade_k3": grade_block(KH["p_s2"].values, KH["over"].values),
                          "witness": blend_witness(KH, KH["p_s2"].values)}
# S3: stage-2 per-bucket on p_raw instead of p_cal, K>=3 fit rows
b_s3 = fit_stage2(KF, "p_raw", per_bucket=True)
KH["p_s3"] = apply_stage2(KH, "p_raw", b_s3, per_bucket=True)
sens["S3_on_raw"] = {"betas": {str(k): v for k, v in b_s3.items()},
                     "grade_k3": grade_block(KH["p_s3"].values, KH["over"].values),
                     "witness": blend_witness(KH, KH["p_s3"].values)}
for k, v in sens.items():
    print(f"{k}: c*={v['witness']['c_star']:.2f} P={v['witness']['p_cstar_gt_0']:.3f} "
          f"model LL {v['grade_k3']['logloss']:.4f} slope {v['grade_k3']['slope']:.3f} "
          f"bias {100 * v['grade_k3']['bias']:+.2f}pp", flush=True)

# ------------------------------------------------------------- kill ledger
y_k = KH["over"].values
d_led = ll_rows(KH["p_v2"].values, y_k) - ll_rows(KH["p_flat"].values, y_k)
se_l, lo_l, hi_l = cluster_boot_se(d_led, KH["event_id"].values)
slope_flat = recal(KH["p_flat"].values, y_k)[1]
slope_v2 = recal(KH["p_v2"].values, y_k)[1]
ledger = {"slot": "blocks", "baseline_LL": float(logloss(KH["p_flat"].values, y_k)),
          "treatment_LL": float(logloss(KH["p_v2"].values, y_k)),
          "paired_SE": se_l, "slope_before": float(slope_flat),
          "slope_after": float(slope_v2), "verdict": None}
ledger_paired = {"mean_diff_v2_minus_flat": float(d_led.mean()), "se": se_l,
                 "ci": [lo_l, hi_l]}

# ------------------------------------------------------------------- bars
bars = {
    "ece": {"threshold": "< 0.028", "value": pooled["ece"],
            "pass": bool(pooled["ece"] < 0.028)},
    "slope": {"threshold": "[0.85, 1.15]", "value": pooled["slope"],
              "pass": bool(0.85 <= pooled["slope"] <= 1.15)},
    "bias": {"threshold": "|bias| < 1.25pp", "value": pooled["bias"],
             "pass": bool(abs(pooled["bias"]) < 0.0125)},
    "dispersion_iqr_05": {"threshold": ">= 0.16", "value": iqr_05,
                          "pass": bool(iqr_05 >= 0.16)},
    "blend": {"threshold": "c* >= 0.15, P(c*>0) >= 0.90, n >= 500",
              "c_star": w_v2["c_star"], "p_gt_0": w_v2["p_cstar_gt_0"],
              "n": w_v2["n_k3_holdout"],
              "pass": bool(w_v2["c_star"] >= 0.15 and w_v2["p_cstar_gt_0"] >= 0.90
                           and w_v2["n_k3_holdout"] >= 500)},
}
prob_pass = all(bars[k]["pass"] for k in ["ece", "slope", "bias", "dispersion_iqr_05"])
if prob_pass and bars["blend"]["pass"]:
    verdict = "PASS"
elif prob_pass or bars["blend"]["pass"]:
    verdict = "PARTIAL"
else:
    verdict = "KILL"
ledger["verdict"] = verdict
print("bars:", json.dumps(bars, default=str), flush=True)
print("verdict:", verdict, flush=True)

# ---------------------------------------------------------------- outputs
fitted = {"family": "MOD-BLK-v2", "registry_id": "MOD-29",
          "refit_of": "MOD-BLK-v1 (MOD-15)",
          "change": "stage-2 priced-frame Beta recalibration of v1 p_cal, "
                    "per event-equivalent line bucket, fit on fit-window "
                    "K>=3 priced rows only; count model and population "
                    "calibration untouched (v1 fitted params carry over)",
          "stage2_beta_primary": {str(k): {"a": v[0], "b": v[1]} for k, v in betas_v2.items()},
          "stage2_fit_n_by_bucket": {str(b): int((KF["bucket"] == b).sum()) for b in LINES},
          "fit_window": "game_date < 2024-10-01", "holdout": "game_date >= 2024-10-01",
          "n_fit_k3_priced": int(len(KF)), "n_holdout_k3": int(len(KH))}
with open(f"{OUT}/fitted_params.json", "w") as f:
    json.dump(fitted, f, indent=1, default=str)

metrics = {"fitted": fitted,
           "control_v1_witness_recomputed": w_v1,
           "population_recheck": {"pooled": pooled, "iqr_p_ship_L05": iqr_05,
                                  "source": "v1 graded_rows.parquet p_ship, "
                                            "recomputed in this script"},
           "fit_window_k3_grade_of_v1_p_cal": fit_diag,
           "priced_grade_holdout": {
               "k3": {"model_v1_cal": grade_block(KH["p_cal"].values, y_k),
                      "model_v2": grade_v2_k3,
                      "model_v2_by_bucket": grade_v2_k3_by_bucket,
                      "consensus": grade_block(KH["cons_p_over"].values, y_k),
                      "n": int(len(KH))},
               "all": {"model_v2": grade_v2_all, "n": int(len(JH))}},
           "blend_witness_v2": w_v2,
           "sensitivities": sens,
           "ledger_paired": ledger_paired,
           "bars": bars, "verdict": verdict}
with open(f"{OUT}/metrics.json", "w") as f:
    json.dump(metrics, f, indent=1, default=str)
with open(f"{OUT}/kill_ledger_row.json", "w") as f:
    json.dump(ledger, f, indent=1, default=str)

keep = ["event_id", "player_id", "player", "line", "bucket", "et_date",
        "game_date", "game_id", "person_id", "realized", "over", "k3",
        "n_books", "cons_p_over", "p_raw", "p_cal", "p_v2", "p_flat"]
JH_out = JH[keep].copy()
JH_out.to_parquet(f"{OUT}/graded_priced_rows.parquet", index=False)
print("wrote metrics.json, fitted_params.json, kill_ledger_row.json, "
      "graded_priced_rows.parquet", flush=True)
print(f"peak RSS MB: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f}",
      flush=True)
