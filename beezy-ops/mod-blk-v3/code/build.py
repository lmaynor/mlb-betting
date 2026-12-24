"""MOD-BLK-v3 - NBA blocks refit (see ../PREREGISTRATION.md, committed first).

Harness = v1 (mod-blk-v1/code/build.py) + v2's stage-2 priced recalibration
(mod-blk-v2/code/build.py), replicated; the two pre-registered changes are
Change 1 (evidence-weighted per-player shrink) and Change 2 (opponent
two-point-attempt volume multiplier). Variants graded (3 + control):
  CTRL = v1 form (constant shrink, no context)         [control, not a variant]
  A    = Change 1 only
  B    = Change 2 only
  AB   = Change 1 + 2   <- DESIGNATED shipped candidate (named in the prereg)

Usage: build.py <trunk_tables_dir> <duck02_pg.parquet> <price_frame.parquet> <out_dir>
"""
import json
import resource
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blk_lib as L  # noqa: E402

TABLES, PG_PATH, PRICE_PATH, OUT = sys.argv[1:5]
OUT = Path(OUT)
OUT.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(20261223)
HOLDOUT_START = pd.Timestamp("2024-10-01")
LINES = L.LINES
K_GAMES = 15.0
VARIANTS = {"CTRL": dict(evid=False, ctx=False), "A": dict(evid=True, ctx=False),
            "B": dict(evid=False, ctx=True), "AB": dict(evid=True, ctx=True)}
SHIP = "AB"


def log(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------ load
log("loading...")
pg = pd.read_parquet(PG_PATH, columns=["game_id", "person_id", "team_id", "opp_team_id",
                                       "blk", "fga", "fga2", "minutes", "minutes_official"])
pri = pd.read_parquet(f"{TABLES}/priors_v2_snapshots.parquet",
                      columns=["game_id", "person_id", "game_date", "blk36_mu",
                               "blk36_var", "last_update_date", "n_prior_games"])
t2 = pd.read_parquet(f"{TABLES}/t2_minutes_mixture.parquet",
                     columns=["game_id", "person_id", "w_competitive", "w_blowout",
                              "w_ot", "mu_comp", "sd_comp", "mu_blow", "sd_blow",
                              "mu_ot", "sd_ot", "p_foul", "mu_foul", "sd_foul",
                              "exp_minutes", "in_quarantine"])
tg = pd.read_parquet(f"{TABLES}/team_game.parquet",
                     columns=["game_id", "team_id", "game_date", "poss"])

ug = pg.merge(pri, on=["game_id", "person_id"], how="inner")
ug = ug.merge(t2, on=["game_id", "person_id"], how="inner")
n_universe_raw = len(ug)
n_quar = int(ug["in_quarantine"].fillna(False).sum())
ug = ug[~ug["in_quarantine"].fillna(False)].copy()
mask = ug["last_update_date"].notna()
n_leak = int((ug.loc[mask, "last_update_date"] >= ug.loc[mask, "game_date"]).sum())
ug = ug[~(mask & (ug["last_update_date"] >= ug["game_date"]))].copy()
mask = ug["last_update_date"].notna()
assert (ug.loc[mask, "last_update_date"] < ug.loc[mask, "game_date"]).all()
ug["exposure"] = ug["minutes_official"].fillna(ug["minutes"])
ug = ug.sort_values(["game_date", "game_id", "person_id"]).reset_index(drop=True)
log(f"universe {n_universe_raw} -> {len(ug)} (quarantine {n_quar}, leak-dropped {n_leak}); "
    f"{ug['game_date'].min().date()} .. {ug['game_date'].max().date()}")

# ----------------------------------- CHANGE 2 context: opp 2PA volume (leak-safe)
tt = pg.groupby(["game_id", "team_id"], as_index=False)["fga2"].sum()
tt = tt.merge(tg[["game_id", "team_id", "game_date"]], on=["game_id", "team_id"], how="inner")
fit_tt = tt[tt["game_date"] < HOLDOUT_START]
league_fga2 = float(fit_tt["fga2"].mean())
tt = L.opp_volume_context(tt, league_fga2, K_GAMES, HOLDOUT_START)
oppkey = tt.set_index(["game_id", "team_id"])["opp_rate_shrunk"]
keys = list(zip(ug["game_id"].values, ug["opp_team_id"].values))
ug["opp_fga2"] = oppkey.reindex(keys).fillna(league_fga2).values
ug["opp_z"] = np.log(ug["opp_fga2"].values / league_fga2)
log(f"league fga2/team-game (fit window) {league_fga2:.3f}; opp_z sd {ug['opp_z'].std():.4f}")

# -------------------------------------------------------------------- fit
ug_fit = ug[ug["game_date"] < HOLDOUT_START].copy()
ug_hold = ug[ug["game_date"] >= HOLDOUT_START].copy()
assert ug_fit["game_date"].max() < HOLDOUT_START <= ug_hold["game_date"].min()
F = ug_fit[(ug_fit["exposure"] > 0) & ug_fit["blk"].notna()].copy()
r_pop = float(np.average(F["blk36_mu"], weights=F["exposure"]))
log(f"r_pop {r_pop:.4f} (v1 published 0.7388); fit rows {len(F)} (v1 55,665)")


def cols(d):
    return (d["blk"].values.astype(float), d["blk36_mu"].values, d["blk36_var"].values,
            d["n_prior_games"].values.astype(float), d["exposure"].values)


def fit_all(d, r_pop_l):
    """Per-variant parameters fit on rows d: shrink fits (const + evid) and
    gammas for the context variants. Returns dict variant -> params."""
    y, mu36, varr, npg, expo = cols(d)
    z = d["opp_z"].values
    sh = {False: L.fit_shrink(y, mu36, varr, npg, expo, r_pop_l, False),
          True: L.fit_shrink(y, mu36, varr, npg, expo, r_pop_l, True)}
    out = {}
    for name, spec in VARIANTS.items():
        p = dict(sh[spec["evid"]])
        if spec["ctx"]:
            g, gain = L.fit_gamma(y, mu36, varr, npg, expo, z, r_pop_l, p)
            p["gamma"], p["gamma_ll_gain"] = g, gain
        else:
            p["gamma"], p["gamma_ll_gain"] = 0.0, 0.0
        out[name] = p
    return out


log("fitting variants on the fit window...")
PARAMS = fit_all(F, r_pop)
for v, p in PARAMS.items():
    log(f"  {v}: s_max={p['s_max']} k={p['k']} alpha={p['alpha']} gamma={p['gamma']} "
        f"(gamma LL gain {p['gamma_ll_gain']:.1f}) fit LL {p['ll']:.1f}")
const_ll, evid_ll = PARAMS["CTRL"]["ll"], PARAMS["A"]["ll"]
log(f"  evidence-weighted minus nested constant fit LL: {evid_ll - const_ll:+.1f}")


def rows_rate(d, p, r_pop_l):
    s_i = L.shrink_vec(d["n_prior_games"].values, p["s_max"], p["k"])
    rate = L.rate_from(d["blk36_mu"].values, r_pop_l, s_i, d["opp_z"].values, p["gamma"])
    ae = L.alpha_eff_of(p["alpha"], rate, d["blk36_var"].values, s_i)
    return rate, ae, s_i


# ------------------------------------------------ zero-inflation decision
PI = {}
for v, p in PARAMS.items():
    rate, ae, _ = rows_rate(F, p, r_pop)
    mu = np.clip(rate * F["exposure"].values / 36.0, 1e-4, None)
    pi_hat, gain = L.zinb_profile_pi(F["blk"].values.astype(float), mu, ae)
    PI[v] = {"pi_hat": pi_hat, "gain": float(gain), "adopted": bool(gain > 10.0)}
    log(f"  ZINB {v}: pi {pi_hat} gain {gain:.1f} adopted {PI[v]['adopted']}")


def pi_scale_for(v, d_train, p, r_pop_l):
    if not PI[v]["adopted"]:
        return 1.0
    rate, ae, _ = rows_rate(d_train, p, r_pop_l)
    mu = np.clip(rate * d_train["exposure"].values / 36.0, 1e-4, None)
    pi_k, _ = L.zinb_profile_pi(d_train["blk"].values.astype(float), mu, ae)
    return 1.0 - pi_k


# ------------------------------------------------- OOF Beta calibration
log("OOF calibration (5 game folds, per variant, per line)...")
pop_fit = ug_fit[ug_fit["exp_minutes"] >= 20].copy().reset_index(drop=True)
games = pop_fit["game_id"].unique()
RNG.shuffle(games)
fold_map = {g: i % 5 for i, g in enumerate(games)}
pop_fit["fold"] = pop_fit["game_id"].map(fold_map)
F_all = ug_fit[(ug_fit["exposure"] > 0) & ug_fit["blk"].notna()].copy()
F_all["fold"] = F_all["game_id"].map(fold_map).fillna(0).astype(int)
oof = {v: {l: np.full(len(pop_fit), np.nan) for l in LINES} for v in VARIANTS}
fold_params = []
for k in range(5):
    tr = F_all[F_all["fold"] != k]
    r_pop_k = float(np.average(tr["blk36_mu"], weights=tr["exposure"]))
    pk = fit_all(tr, r_pop_k)
    fold_params.append({v: {kk: vv for kk, vv in p.items()} for v, p in pk.items()})
    te = pop_fit[pop_fit["fold"] == k]
    comps = L.comps_of(te)
    pos = te.index.values
    for v in VARIANTS:
        rate, ae, _ = rows_rate(te, pk[v], r_pop_k)
        pis = pi_scale_for(v, tr, pk[v], r_pop_k)
        for l in LINES:
            oof[v][l][pos] = L.p_over_mixture(rate, comps, ae, l, pis)
    log(f"  fold {k}: " + " | ".join(
        f"{v} s={pk[v]['s_max']} k={pk[v]['k']} a={pk[v]['alpha']} g={pk[v]['gamma']}"
        for v in VARIANTS))
BETA = {v: {} for v in VARIANTS}
for l in LINES:
    yv = (pop_fit["blk"].values > l).astype(float)
    for v in VARIANTS:
        a_b, b_b = L.recal(oof[v][l], yv)
        BETA[v][l] = (a_b, b_b)
    log(f"  Beta line {l}: " + " | ".join(f"{v} a={BETA[v][l][0]:.3f} b={BETA[v][l][1]:.3f}"
                                         for v in VARIANTS))

# ------------------------------------------- holdout population grading
log("grading holdout population...")
H = ug_hold[ug_hold["exp_minutes"] >= 20].copy().reset_index(drop=True)
comps_h = L.comps_of(H)
y_cnt = H["blk"].values.astype(float)
graded = {}
pop_summary = {}
pi_scales = {v: (1.0 - PI[v]["pi_hat"]) if PI[v]["adopted"] else 1.0 for v in VARIANTS}
for v in VARIANTS:
    rate, ae, s_i = rows_rate(H, PARAMS[v], r_pop)
    mu_h = L.mu_mixture(rate, comps_h)
    parts = []
    for l in LINES:
        yv = (y_cnt > l).astype(float)
        p_raw = L.p_over_mixture(rate, comps_h, ae, l, pi_scales[v])
        p_cal = L.apply_ab(p_raw, BETA[v][l])
        parts.append(pd.DataFrame({"game_id": H["game_id"].values, "person_id": H["person_id"].values,
                                   "game_date": H["game_date"].values, "line": l, "y_over": yv,
                                   "p_raw": p_raw, "p_cal": p_cal}))
    G = pd.concat(parts, ignore_index=True)
    graded[v] = G
    pooled = L.grade_block(G["p_cal"].values, G["y_over"].values)
    g05 = G[G["line"] == 0.5]["p_cal"]
    iqr = float(np.percentile(g05, 75) - np.percentile(g05, 25))
    season = np.where(G["game_date"].dt.month >= 10, G["game_date"].dt.year, G["game_date"].dt.year - 1)
    bias_season = {str(int(s)): float(m) * 100 for s, m in
                   (G["p_cal"] - G["y_over"]).groupby(season).mean().items()}
    by_line = {str(l): L.grade_block(G.loc[G["line"] == l, "p_cal"].values,
                                     G.loc[G["line"] == l, "y_over"].values) for l in LINES}
    pop_summary[v] = {"pooled": pooled, "iqr_05": iqr, "by_line": by_line,
                      "bias_by_season_pp": bias_season,
                      "kappa": L.kappa_count(y_cnt, mu_h, ae),
                      "mean_alpha_eff": float(ae.mean()),
                      "raw_pooled": L.grade_block(G["p_raw"].values, G["y_over"].values),
                      "mean_s_i": float(s_i.mean())}
    log(f"  {v}: pooled LL {pooled['logloss']:.4f} slope {pooled['slope']:.3f} ECE {pooled['ece']:.4f} "
        f"bias {100 * pooled['bias']:+.2f}pp IQR05 {iqr:.3f} kappa {pop_summary[v]['kappa']:.3f}")
for v in ["A", "B", "AB"]:
    d = L.ll_rows(graded[v]["p_cal"].values, graded[v]["y_over"].values) - \
        L.ll_rows(graded["CTRL"]["p_cal"].values, graded["CTRL"]["y_over"].values)
    se, lo, hi = L.cluster_boot_se(d, graded[v]["game_id"].values, RNG)
    pop_summary[v]["paired_vs_ctrl"] = {"mean_diff": float(d.mean()), "se": se, "ci": [lo, hi]}
    log(f"  {v} - CTRL pooled LL diff {d.mean():+.5f} +/- {se:.5f}")

# ------------------------------------------------------------- priced join
log("priced join...")
priced = pd.read_parquet(PRICE_PATH)
n_priced_all = len(priced)
priced = priced[priced["duck_person_id"].notna() & priced["realized"].notna()].copy()
priced["duck_person_id"] = priced["duck_person_id"].astype(int)
priced["et_date"] = pd.to_datetime(priced["et_date"])
n_priced_elig = len(priced)
uni = ug[["person_id", "game_date", "game_id", "blk"]].rename(columns={"blk": "blk_check"})
priced["rid"] = np.arange(len(priced))
matched, matched_rids, join_by_shift = None, set(), {}
for shift in [0, -1, 1]:
    rem = priced[~priced["rid"].isin(matched_rids)]
    if len(rem) == 0:
        break
    cand = rem.copy()
    cand["join_date"] = cand["et_date"] + pd.Timedelta(days=shift)
    m = cand.merge(uni, left_on=["join_date", "duck_person_id"],
                   right_on=["game_date", "person_id"], how="inner", suffixes=("", "_u"))
    m = m[m["realized"] == m["blk_check"]]
    amb = m.groupby("rid")["person_id"].nunique()
    m = m[m["rid"].isin(amb[amb == 1].index)]
    m["join_shift"] = shift
    join_by_shift[shift] = int(len(m))
    matched = m if matched is None else pd.concat([matched, m])
    matched_rids = set(matched["rid"])
join_rate = len(matched) / n_priced_elig
log(f"priced join {len(matched)}/{n_priced_elig} = {join_rate:.3f}; by shift {join_by_shift}")

inputs = ug.set_index(["game_id", "person_id"])
J = matched.copy()
jk = list(zip(J["game_id"].values, J["person_id"].values))
for col in ["blk36_mu", "blk36_var", "n_prior_games", "w_competitive", "w_blowout", "w_ot",
            "mu_comp", "sd_comp", "mu_blow", "sd_blow", "mu_ot", "sd_ot", "p_foul",
            "mu_foul", "sd_foul", "exp_minutes", "opp_z"]:
    J[col] = inputs[col].reindex(jk).values
assert J["blk36_mu"].notna().all()
J["over"] = (J["realized"].values > J["line"].values).astype(float)
J["bucket"] = J["line"].map(L.cal_line_for).astype(float)
comps_j = L.comps_of(J)
for v in VARIANTS:
    rate, ae, _ = rows_rate(J, PARAMS[v], r_pop)
    J[f"raw_{v}"] = L.p_over_mixture(rate, comps_j, ae, J["line"].values, pi_scales[v])
    J[f"cal_{v}"] = [L.apply_ab(p, BETA[v][L.cal_line_for(l)])
                     for p, l in zip(J[f"raw_{v}"].values, J["line"].values)]
# flat-prior baseline (v1 construction, CTRL alpha)
rate_flat = np.full(len(J), r_pop)
ae_flat = L.alpha_eff_of(PARAMS["CTRL"]["alpha"], rate_flat, J["blk36_var"].values, 0.0)
J["p_flat"] = L.p_over_mixture(rate_flat, comps_j, ae_flat, J["line"].values, pi_scales["CTRL"])

JF = J[J["game_date"] < HOLDOUT_START].copy()
JH = J[J["game_date"] >= HOLDOUT_START].copy()
KF = JF[JF["k3"]].copy()
KH = JH[JH["k3"]].copy().reset_index(drop=True)
log(f"priced rows: fit {len(JF)} (k3 {len(KF)}), holdout {len(JH)} (k3 {len(KH)})")


# ----------------------------- stage 2 (v2 recipe), per variant, fit-window K>=3
def stage2_fit(base):
    out = {}
    for b in LINES:
        d = KF[KF["bucket"] == b]
        out[b] = L.recal(d[base].values, d["over"].values)
    return out


def stage2_apply(d, base, betas):
    p = d[base].values.astype(float)
    out = np.empty(len(d))
    for b in LINES:
        m = d["bucket"].values == b
        out[m] = L.apply_ab(p[m], betas[b])
    return out


S2 = {}
for v in VARIANTS:
    S2[v] = stage2_fit(f"cal_{v}")
    KH[f"s2_{v}"] = stage2_apply(KH, f"cal_{v}", S2[v])
    JH[f"s2_{v}"] = stage2_apply(JH, f"cal_{v}", S2[v])
    log(f"  stage-2 {v}: " + " ".join(f"b{b}: a={S2[v][b][0]:+.3f} b={S2[v][b][1]:.3f}" for b in LINES))

y_k = KH["over"].values
cons_k = KH["cons_p_over"].values
cl_k = KH["event_id"].values
witness, priced_grade = {}, {}
for v in VARIANTS:
    for stage, col in [("stage1", f"cal_{v}"), ("stage2", f"s2_{v}")]:
        w = L.blend_witness(cons_k, KH[col].values, y_k, cl_k, RNG)
        witness[f"{v}_{stage}"] = w
        priced_grade[f"{v}_{stage}"] = L.grade_block(KH[col].values, y_k)
        log(f"  witness {v}/{stage}: c*={w['c_star']:.2f} P={w['p_cstar_gt_0']:.3f} "
            f"LL(model) {w['ll_model']:.5f} LL(blend) {w['ll_at_cstar']:.5f} LL(cons) {w['ll_cons']:.5f}")
cons_grade = L.grade_block(cons_k, y_k)
log(f"  consensus K>=3: LL {cons_grade['logloss']:.5f} slope {cons_grade['slope']:.3f}")

# controls
ctrl = witness["CTRL_stage2"]
ctrl1 = witness["CTRL_stage1"]
control_ok = bool(0.08 <= ctrl["c_star"] <= 0.14 and 0.08 <= ctrl1["c_star"] <= 0.14)
log(f"CONTROL (v1 form on rebuilt rows): stage1 c*={ctrl1['c_star']:.2f} stage2 c*={ctrl['c_star']:.2f} "
    f"-> reproduces v1/v2 range [0.08, 0.14]: {control_ok}")

# ------------------------------------------------------------- kill ledger
d_led = L.ll_rows(KH[f"s2_{SHIP}"].values, y_k) - L.ll_rows(KH["p_flat"].values, y_k)
se_l, lo_l, hi_l = L.cluster_boot_se(d_led, cl_k, RNG)
ledger = {"slot": "blocks", "baseline_LL": float(L.logloss(KH["p_flat"].values, y_k)),
          "treatment_LL": float(L.logloss(KH[f"s2_{SHIP}"].values, y_k)),
          "paired_SE": se_l, "slope_before": float(L.recal(KH["p_flat"].values, y_k)[1]),
          "slope_after": float(L.recal(KH[f"s2_{SHIP}"].values, y_k)[1]), "verdict": None}

# ------------------------------------------------------------------- bars
ps = pop_summary[SHIP]
w_ship = witness[f"{SHIP}_stage2"]
bars = {
    "ece": {"threshold": "< 0.028", "value": ps["pooled"]["ece"], "pass": bool(ps["pooled"]["ece"] < 0.028)},
    "slope": {"threshold": "[0.85, 1.15]", "value": ps["pooled"]["slope"],
              "pass": bool(0.85 <= ps["pooled"]["slope"] <= 1.15)},
    "bias": {"threshold": "|bias| < 1.25pp", "value": ps["pooled"]["bias"],
             "pass": bool(abs(ps["pooled"]["bias"]) < 0.0125)},
    "dispersion_iqr_05": {"threshold": ">= 0.16", "value": ps["iqr_05"], "pass": bool(ps["iqr_05"] >= 0.16)},
    "blend": {"threshold": "c* >= 0.15, P(c*>0) >= 0.90, n >= 500", "c_star": w_ship["c_star"],
              "p_gt_0": w_ship["p_cstar_gt_0"], "n": w_ship["n_k3_holdout"],
              "pass": bool(w_ship["c_star"] >= 0.15 and w_ship["p_cstar_gt_0"] >= 0.90
                           and w_ship["n_k3_holdout"] >= 500)},
}
prob_pass = all(bars[k]["pass"] for k in ["ece", "slope", "bias", "dispersion_iqr_05"])
verdict = "PASS" if prob_pass and bars["blend"]["pass"] else ("PARTIAL" if prob_pass or bars["blend"]["pass"] else "KILL")
ledger["verdict"] = verdict
log("bars:", json.dumps(bars, default=str))
log("verdict:", verdict)

# ---------------------------------------------------------------- outputs
fitted = {"family": "MOD-BLK-v3", "ship_variant": SHIP, "r_pop": r_pop, "params": PARAMS,
          "fold_params": fold_params, "zinb": PI,
          "beta_stage1": {v: {str(l): {"a": BETA[v][l][0], "b": BETA[v][l][1]} for l in LINES} for v in VARIANTS},
          "beta_stage2": {v: {str(b): {"a": S2[v][b][0], "b": S2[v][b][1]} for b in LINES} for v in VARIANTS},
          "league_fga2_fit": league_fga2, "k_games": K_GAMES,
          "n_fit_rows": int(len(F)), "n_holdout_pop": int(len(H))}
metrics = {"fitted": fitted, "population": pop_summary, "witness": witness,
           "priced_grade_k3": priced_grade, "consensus_k3": cons_grade,
           "control_reproduces_v1_range": control_ok,
           "join": {"frame_rows": n_priced_all, "eligible": n_priced_elig,
                    "joined": int(len(matched)), "join_rate": join_rate, "by_shift": join_by_shift},
           "n_priced": {"fit": int(len(JF)), "fit_k3": int(len(KF)),
                        "holdout": int(len(JH)), "holdout_k3": int(len(KH))},
           "ledger_paired": {"mean_diff": float(d_led.mean()), "se": se_l, "ci": [lo_l, hi_l]},
           "bars": bars, "verdict": verdict, "variants_graded": 3,
           "universe": {"rows_pre_filter": int(n_universe_raw), "quarantine_excluded": n_quar,
                        "leak_dropped": n_leak, "rows": int(len(ug))}}
(OUT / "fitted_params.json").write_text(json.dumps(fitted, indent=1, default=str))
(OUT / "metrics.json").write_text(json.dumps(metrics, indent=1, default=str))
(OUT / "kill_ledger_row.json").write_text(json.dumps(ledger, indent=1, default=str))
keep = ["event_id", "player_id", "line", "bucket", "et_date", "game_date", "game_id", "person_id",
        "realized", "over", "k3", "n_books", "cons_p_over", "p_flat"] + \
       [f"cal_{v}" for v in VARIANTS] + [f"s2_{v}" for v in VARIANTS]
JH[keep].to_parquet(OUT / "graded_priced_rows.parquet", index=False)
log("wrote outputs; peak RSS MB:", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 / 1024)
