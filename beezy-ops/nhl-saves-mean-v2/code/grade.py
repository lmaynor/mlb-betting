"""MOD-NHL-SV-MEAN-v2, stage 2: paired grading M_v2 vs M_v1.

Identical five-component mixture + identical level guard in both arms; the
only difference is the mean. Protocols replicate MOD-NHL-SV-v1.1 exactly
(strict split fit <= 2025-09-30; walk-forward monthly refits from 2025-01;
bank graded on the pinned Nov 25-vintage box master, guard walk-forward on
priced bank rows only). The v1 arm is re-run through this harness and
checked against v1.1's published archive_results.json / bank_results.json
before any v2 number is trusted.

Kill bar and Dec 6 reading rule: RUL-20261202-C Q1/Q2 (verbatim in
~/workspace/beezy/argon-rulings/).
"""
import json
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/beezy/nhl-saves-v11/code")
from mixture import fit_mixture, mixture_p_over, nb_p_over

B = "/home/hatch/workspace/beezy"
V11 = f"{B}/nhl-saves-v11/out"
OUT = f"{B}/nhl-saves-mean-v2/outputs"
EPS = 1e-6

# ------------------------------------------------------------------ helpers
def logloss(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def calib_slope(p, y):
    x = np.log(np.clip(p, EPS, 1 - EPS) / (1 - np.clip(p, EPS, 1 - EPS)))
    X = np.column_stack([np.ones_like(x), x])
    beta = np.zeros(2)
    for _ in range(100):
        eta = X @ beta
        mu = 1 / (1 + np.exp(-eta))
        W = np.clip(mu * (1 - mu), 1e-9, None)
        z = eta + (y - mu) / W
        new = np.linalg.solve(X.T @ (X * W[:, None]), X.T @ (W * z))
        if np.max(np.abs(new - beta)) < 1e-10:
            beta = new
            break
        beta = new
    return float(beta[1])

def grade_frame(df, p_col):
    return {"n": int(len(df)),
            "logloss": float(logloss(df[p_col].values, df.y.values).mean()),
            "brier": float(np.mean((df[p_col] - df.y) ** 2)),
            "bias_pp": float((df[p_col].mean() - df.y.mean()) * 100),
            "slope": calib_slope(df[p_col].values, df.y.values)}

def paired_gain(df, p_new, p_base, cluster="game_id"):
    """LL(base) - LL(new) per row (positive = new better), with SEs."""
    d = logloss(df[p_base].values, df.y.values) - logloss(df[p_new].values, df.y.values)
    N = len(d)
    se_iid = float(d.std(ddof=1) / np.sqrt(N))
    tmp = pd.DataFrame({"g": df[cluster].values, "d": d})
    grp = tmp.groupby("g")["d"].agg(["sum", "count"])
    G = len(grp)
    resid = grp["sum"] - grp["count"] * d.mean()
    var = (G / (G - 1)) * float((resid ** 2).sum()) / (N ** 2)
    return float(d.mean()), float(np.sqrt(var)), se_iid

def ols_slope(y, x):
    X = np.column_stack([np.ones_like(x), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return float(beta[1])

def season_of(game_id):
    return {2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}[int(str(game_id)[:4])]

# ------------------------------------------------------------------- frames
labels = pd.read_parquet(f"{V11}/goalie_game_labels.parquet")
mu2 = pd.read_parquet(f"{OUT}/mu_v2_goalie_games.parquet")
mu2a = mu2[mu2.source == "archive"][["game_id", "player_id", "mu_v2"]]
mu2b = mu2[mu2.source == "bank"][["game_id", "player_id", "mu_v2"]].rename(
    columns={"game_id": "game_id_box"})

labels2 = labels.copy()
labels2 = labels2.merge(mu2a, on=["game_id", "player_id"], how="left")
assert labels2.mu_v2.notna().all()
labels2["mu"] = labels2.mu_v2  # arm-2 fit frame: same rows, v2 mean
labels2 = labels2.drop(columns=["mu_v2"])

props = pd.read_parquet(f"{B}/res07-work/out/nhl_trained/props_saves_noxg.parquet")
props["game_date"] = pd.to_datetime(props.game_date)
props = props.merge(
    labels[["game_id", "player_id", "label", "game_type",
            "n_team40", "k_pull40", "k_hook40", "k_ot40", "k_so40",
            "n_goalie30", "k_ghook30"]],
    on=["game_id", "player_id"], how="left")
assert props.label.notna().all()
props = props.merge(mu2a, on=["game_id", "player_id"], how="left")
assert props.mu_v2.notna().all()
props["y"] = props.won_over.astype(float)
props["p_base"] = props.p_model
props["season"] = [season_of(g) for g in props.game_id]

TRAIL = ["label", "game_type", "n_team40", "k_pull40", "k_hook40", "k_ot40",
         "k_so40", "n_goalie30", "k_ghook30"]

def run_archive(fit_labels, mu_col_fit, mu_col_grade):
    """Returns (split_frame, wf_frame) with p_mix filled for one arm."""
    fl = fit_labels.copy()
    fl["mu"] = fl[mu_col_fit] if mu_col_fit != "mu" else fl["mu"]
    out = {}
    # SPLIT
    params = fit_mixture(fl[fl.date <= "2025-09-30"])
    g = props[props.game_date >= "2025-10-01"].copy()
    g["p_mix"], _ = mixture_p_over(g, params, mu_col=mu_col_grade)
    g["protocol"] = "split"
    out["split"] = g
    # WF
    props_m = props.copy()
    props_m["month"] = props_m.game_date.dt.to_period("M")
    graded = []
    for m in sorted(props_m.month.unique()):
        if m < pd.Period("2025-01", "M"):
            continue
        fit = fl[fl.date < m.start_time]
        if len(fit) < 500:
            continue
        pm = fit_mixture(fit)
        gm = props_m[props_m.month == m].copy()
        gm["p_mix"], _ = mixture_p_over(gm, pm, mu_col=mu_col_grade)
        gm["protocol"] = "wf"
        graded.append(gm)
    out["wf"] = pd.concat(graded, ignore_index=True)
    return out

print("running arm v1 (reproduction) ...")
arm1 = run_archive(labels, "mu", "mu")
print("running arm v2 ...")
labels_v2fit = labels.copy().merge(mu2a, on=["game_id", "player_id"], how="left")
arm2 = run_archive(labels_v2fit, "mu_v2", "mu_v2")

# ------------------------------------------------- reproduction check (v1)
pub = json.load(open(f"{V11}/archive_results.json"))
rep = {
    "split_base_ll": [grade_frame(arm1["split"], "p_base")["logloss"], pub["split"]["base"]["logloss"]],
    "split_mix_ll": [grade_frame(arm1["split"], "p_mix")["logloss"], pub["split"]["mix"]["logloss"]],
    "wf_mix_ll": [grade_frame(arm1["wf"], "p_mix")["logloss"], pub["wf"]["mix"]["logloss"]],
    "wf_mix_bias": [grade_frame(arm1["wf"], "p_mix")["bias_pp"], pub["wf"]["mix"]["bias_pp"]],
    "wf_mix_slope": [grade_frame(arm1["wf"], "p_mix")["slope"], pub["wf"]["mix"]["slope"]],
}
for k, (mine, theirs) in rep.items():
    ok = abs(mine - theirs) < 2e-3
    print(f"repro {k}: mine {mine:.4f} vs v1.1 {theirs:.4f} {'OK' if ok else 'MISMATCH'}")
    assert ok, k

# ------------------------------------------------------------- archive grade
res = {"reproduction": {k: v for k, v in rep.items()}}
for proto in ["split", "wf"]:
    a1, a2 = arm1[proto].copy(), arm2[proto].copy()
    key = ["game_id", "player_id"]
    m = a1[key + ["game_date", "line", "actual", "y", "cons_fair", "mu", "season", "label"]].merge(
        a2[key + ["p_mix"]].rename(columns={"p_mix": "p_v2"}), on=key, how="inner")
    m = m.merge(a1[key + ["p_mix"]].rename(columns={"p_mix": "p_v1"}), on=key, how="inner")
    m = m.merge(mu2a, on=key, how="left")
    assert len(m) == len(a1) == len(a2)
    gain, se_c, se_i = paired_gain(m, "p_v2", "p_v1")
    block = {"n": int(len(m)),
             "v1": grade_frame(m.rename(columns={"p_v1": "p"}), "p"),
             "v2": grade_frame(m.rename(columns={"p_v2": "p"}), "p"),
             "paired_gain_ll_v1_minus_v2": gain, "se_cluster_game": se_c, "se_iid": se_i,
             "cons_slope": calib_slope(m.cons_fair.values, m.y.values),
             "corr_mu1_line": float(np.corrcoef(m.mu, m.line)[0, 1]),
             "corr_mu2_line": float(np.corrcoef(m.mu_v2, m.line)[0, 1]),
             "rmse_mu1": float(np.sqrt(np.mean((m.mu - m.actual) ** 2))),
             "rmse_mu2": float(np.sqrt(np.mean((m.mu_v2 - m.actual) ** 2))),
             "r2_mu1": float(1 - np.mean((m.mu - m.actual) ** 2) / np.var(m.actual)),
             "r2_mu2": float(1 - np.mean((m.mu_v2 - m.actual) ** 2) / np.var(m.actual)),
             "beta_linefree_mu1": ols_slope(m.actual.values, m.mu.values),
             "beta_linefree_mu2": ols_slope(m.actual.values, m.mu_v2.values),
             "folds": {}}
    for sname, gsub in m.groupby("season"):
        fg, fse, _ = paired_gain(gsub, "p_v2", "p_v1")
        block["folds"][sname] = {
            "n": int(len(gsub)),
            "ll_v1": float(logloss(gsub.p_v1.values, gsub.y.values).mean()),
            "ll_v2": float(logloss(gsub.p_v2.values, gsub.y.values).mean()),
            "paired_gain": fg, "se_cluster_game": fse,
            "bias_v1_pp": float((gsub.p_v1.mean() - gsub.y.mean()) * 100),
            "bias_v2_pp": float((gsub.p_v2.mean() - gsub.y.mean()) * 100),
            "slope_v1": calib_slope(gsub.p_v1.values, gsub.y.values),
            "slope_v2": calib_slope(gsub.p_v2.values, gsub.y.values)}
    res[proto] = block
    m.to_parquet(f"{OUT}/grades_{proto}_paired.parquet", index=False)
    print(f"{proto}: n={block['n']} LL v1 {block['v1']['logloss']:.4f} v2 {block['v2']['logloss']:.4f} "
          f"gain {gain:+.4f} +- {se_c:.4f}; slope v1 {block['v1']['slope']:.3f} v2 {block['v2']['slope']:.3f}; "
          f"bias v2 {block['v2']['bias_pp']:+.2f}pp")

# ------------------------------------------------------------- blend gate
wf = pd.read_parquet(f"{OUT}/grades_wf_paired.parquet")
blend = {}
for w in [0.10, 0.15, 0.20, 0.25, 0.30, 0.35]:
    wf[f"p_blend_{w}"] = w * wf.p_v2 + (1 - w) * wf.cons_fair
    g_, se_, _ = paired_gain(wf, f"p_blend_{w}", "cons_fair")
    blend[str(w)] = {"gain_vs_consensus": g_, "se_cluster_game": se_,
                     "slope_blend": calib_slope(wf[f"p_blend_{w}"].values, wf.y.values)}
w_star = max(blend, key=lambda k: blend[k]["gain_vs_consensus"])
res["blend_gate_wf"] = {"grid": blend, "w_star": float(w_star),
                        "cons_slope": res["wf"]["cons_slope"]}
print("blend grid:", {k: round(v["gain_vs_consensus"], 5) for k, v in blend.items()},
      "w* =", w_star)

# ---------------------------------------------------------------- bank grade
bank = pd.read_parquet(f"{V11}/bank_grades.parquet")
bank = bank.merge(mu2b, on=["game_id_box", "player_id"], how="left")
assert bank.mu_v2.notna().all()
params_b2 = fit_mixture(labels2[labels2.date < "2026-11-02"])
bank["p_mix2"], _ = mixture_p_over(bank, params_b2, mu_col="mu_v2")
bank = bank.sort_values(["game_date", "event_start_ts"]).reset_index(drop=True)
K, MU0 = 6.0, 24.0
cum_a = np.concatenate([[0.0], np.cumsum(bank.saves.values)])[:-1]
cum_m2 = np.concatenate([[0.0], np.cumsum(bank.mu_v2.values)])[:-1]
bank["guard_factor2"] = (cum_a + K * MU0) / (cum_m2 + K * MU0)
bank["mu2_guarded"] = bank.mu_v2 * bank.guard_factor2
bank["p_mix2_guard"], _ = mixture_p_over(bank, params_b2, mu_col="mu2_guarded")
bank["y"] = bank.won_box.astype(float)
bank["game_id"] = bank.game_id_box

pubb = json.load(open(f"{V11}/bank_results.json"))
print(f"bank repro: v1 mix_guard bias mine {(bank.p_mix_guard.mean()-bank.y.mean())*100:+.2f}pp "
      f"vs v1.1 {pubb['mix_guard']['bias_pp']:+.2f}pp; LL mine "
      f"{logloss(bank.p_mix_guard.values, bank.y.values).mean():.4f} vs {pubb['mix_guard']['logloss']:.4f}")
assert abs((bank.p_mix_guard.mean() - bank.y.mean()) * 100 - pubb["mix_guard"]["bias_pp"]) < 0.05

bgain, bse, _ = paired_gain(bank, "p_mix2_guard", "p_mix_guard", cluster="game_key")
rng = np.random.default_rng(7)
ga = bank.groupby("game_key").agg(sp=("p_mix2_guard", "sum"), sy=("y", "sum"),
                                  n=("y", "size")).values
G = len(ga)
idx = rng.integers(0, G, size=(4000, G))
samp = ga[idx]
diffs = (samp[:, :, 0].sum(axis=1) / samp[:, :, 2].sum(axis=1)
         - samp[:, :, 1].sum(axis=1) / samp[:, :, 2].sum(axis=1))
ci = np.percentile(diffs, [2.5, 97.5]) * 100
bank_block = {
    "n": int(len(bank)),
    "bias_v1_guard_pp": float((bank.p_mix_guard.mean() - bank.y.mean()) * 100),
    "bias_v2_guard_pp": float((bank.p_mix2_guard.mean() - bank.y.mean()) * 100),
    "bias_v2_ci95_pp": [float(ci[0]), float(ci[1])],
    "bias_v2_cluster_se_pp": float(np.std(diffs) * 100),
    "ll_v1_guard": float(logloss(bank.p_mix_guard.values, bank.y.values).mean()),
    "ll_v2_guard": float(logloss(bank.p_mix2_guard.values, bank.y.values).mean()),
    "paired_gain_ll": bgain, "paired_se_cluster": bse,
    "mean_p_v2_minus_p_close_pp": float((bank.p_mix2_guard - bank.p_market).mean() * 100),
    "count_bias_v2_saves": float((bank.mu2_guarded - bank.saves).mean()),
    "guard_factor2_range": [float(bank.guard_factor2.min()), float(bank.guard_factor2.max())],
    "folds_by_month": {}}
for mname, gsub in bank.groupby(bank.game_date.astype(str).str[:7]):
    bank_block["folds_by_month"][mname] = {
        "n": int(len(gsub)),
        "bias_v2_pp": float((gsub.p_mix2_guard.mean() - gsub.y.mean()) * 100),
        "ll_v1": float(logloss(gsub.p_mix_guard.values, gsub.y.values).mean()),
        "ll_v2": float(logloss(gsub.p_mix2_guard.values, gsub.y.values).mean())}
res["bank"] = bank_block
bank.to_parquet(f"{OUT}/bank_grades_paired.parquet", index=False)
print(f"bank: bias v2 {bank_block['bias_v2_guard_pp']:+.2f}pp CI [{ci[0]:+.2f},{ci[1]:+.2f}]; "
      f"paired gain {bgain:+.4f} +- {bse:.4f}")

with open(f"{OUT}/metrics.json", "w") as f:
    json.dump(res, f, indent=2)
print("saved metrics.json")
