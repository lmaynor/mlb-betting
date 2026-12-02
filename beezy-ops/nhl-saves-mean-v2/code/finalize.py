"""MOD-NHL-SV-MEAN-v2, stage 3: kill-bar assembly, Dec 6 reading table,
and the shift-data hygiene QA (RUL-20261202-C Rank 3: deterministic audit
only — nothing is fit on the 163 bank games)."""
import json
import numpy as np
import pandas as pd

B = "/home/hatch/workspace/beezy"
OUT = f"{B}/nhl-saves-mean-v2/outputs"
EPS = 1e-6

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

def paired_gain(df, p_new, p_base):
    d = logloss(df[p_base].values, df.y.values) - logloss(df[p_new].values, df.y.values)
    tmp = pd.DataFrame({"g": df.game_id.values, "d": d})
    grp = tmp.groupby("g")["d"].agg(["sum", "count"])
    G, N = len(grp), len(d)
    resid = grp["sum"] - grp["count"] * d.mean()
    var = (G / (G - 1)) * float((resid ** 2).sum()) / (N ** 2)
    return float(d.mean()), float(np.sqrt(var))

M = json.load(open(f"{OUT}/metrics.json"))
wf, bk = M["wf"], M["bank"]
blend = M["blend_gate_wf"]

# v1 blend gate (for the Dec 6 table; v2's is in metrics.json)
wfp = pd.read_parquet(f"{OUT}/grades_wf_paired.parquet")
blend1 = {}
for w in [0.10, 0.15, 0.20, 0.25, 0.30, 0.35]:
    wfp[f"pb_{w}"] = w * wfp.p_v1 + (1 - w) * wfp.cons_fair
    g_, se_ = paired_gain(wfp, f"pb_{w}", "cons_fair")
    blend1[str(w)] = {"gain": g_, "se": se_, "slope": calib_slope(wfp[f"pb_{w}"].values, wfp.y.values)}
w1_star = max(blend1, key=lambda k: blend1[k]["gain"])

# ---------------------------------------------------------------- kill bar
bar1 = {"corr_mu1_line": wf["corr_mu1_line"], "corr_mu2_line": wf["corr_mu2_line"],
        "corr_gain": wf["corr_mu2_line"] - wf["corr_mu1_line"], "corr_gain_bar": 0.15,
        "rmse_mu1": wf["rmse_mu1"], "rmse_mu2": wf["rmse_mu2"],
        "rmse_drop": wf["rmse_mu1"] - wf["rmse_mu2"], "rmse_drop_bar": 0.10,
        "r2_gain": wf["r2_mu2"] - wf["r2_mu1"], "r2_gain_bar": 0.03}
bar1["pass"] = (bar1["corr_gain"] >= 0.15 and bar1["rmse_drop"] >= 0.10
                and bar1["r2_gain"] >= 0.03)
bar2 = {"archive_gain": wf["paired_gain_ll_v1_minus_v2"], "archive_se_cluster": wf["se_cluster_game"],
        "gain_bar": 0.0050, "se_multiple": wf["paired_gain_ll_v1_minus_v2"] / wf["se_cluster_game"],
        "se_multiple_bar": 2.0, "bank_gain": bk["paired_gain_ll"], "bank_se_cluster": bk["paired_se_cluster"],
        "bank_gain_bar": 0.0}
bar2["pass"] = (bar2["archive_gain"] >= 0.0050 and bar2["se_multiple"] >= 2.0
                and bar2["bank_gain"] >= 0.0)
bar3 = {"slope_v2_wf": wf["v2"]["slope"], "slope_floor_per_ruling": 0.67, "slope_cap": 1.15,
        "beta_linefree_v2": wf["beta_linefree_mu2"], "beta_bar": [0.85, 1.15]}
bar3["pass"] = (0.67 <= bar3["slope_v2_wf"] <= 1.15
                and 0.85 <= bar3["beta_linefree_v2"] <= 1.15)
bar4 = {"archive_bias_v2_pp": wf["v2"]["bias_pp"], "archive_bar_pp": 1.25,
        "bank_bias_v2_pp": bk["bias_v2_guard_pp"], "bank_bar_pp": 1.50,
        "bank_ci95_pp": bk["bias_v2_ci95_pp"],
        "bank_ci_covers_0": bk["bias_v2_ci95_pp"][0] <= 0 <= bk["bias_v2_ci95_pp"][1]}
bar4["pass"] = (abs(bar4["archive_bias_v2_pp"]) <= 1.25
                and abs(bar4["bank_bias_v2_pp"]) <= 1.50 and bar4["bank_ci_covers_0"])
g = blend["grid"]
bar5 = {"gains": {k: v["gain_vs_consensus"] for k, v in g.items()},
        "positive_across_010_025": all(g[str(w)]["gain_vs_consensus"] > 0
                                       for w in [0.10, 0.15, 0.20, 0.25]),
        "w_star": blend["w_star"], "gain_at_w_star": g[str(blend["w_star"])]["gain_vs_consensus"],
        "se_at_w_star": g[str(blend["w_star"])]["se_cluster_game"],
        "se_multiple_at_w_star": g[str(blend["w_star"])]["gain_vs_consensus"] / g[str(blend["w_star"])]["se_cluster_game"],
        "slope_blend_at_w_star": g[str(blend["w_star"])]["slope_blend"],
        "cons_slope_wf_pooled": wf["cons_slope"]}
bar5["pass"] = (bar5["positive_across_010_025"] and bar5["w_star"] >= 0.15
                and bar5["gain_at_w_star"] >= 0.0010 and bar5["se_multiple_at_w_star"] >= 1.5)
kill = {"bar1_mean_movement": bar1, "bar2_paired_logloss": bar2,
        "bar3_slope_recovery": bar3, "bar4_bias_preservation": bar4,
        "bar5_consensus_blend_uplift": bar5}
kill["verdict"] = "PASS" if all(kill[k]["pass"] for k in list(kill)) else "KILL"
with open(f"{OUT}/kill_bar.json", "w") as f:
    json.dump(kill, f, indent=2)
print("kill bar:", {k: kill[k]["pass"] for k in kill if isinstance(kill[k], dict)}, "=>", kill["verdict"])

# ------------------------------------------------------------- Dec 6 reading
dec6 = {
  "note": "All prongs computed on identical rows per arm. Liquidity prong of "
          "RUL-20261202 (Kalshi touch/depth) is not gradable from build "
          "inputs and is not read here, as in v1.1. Prong 2a floor: the "
          "ruling fixes 0.67 = 0.85 x 0.79, where 0.79 is the consensus "
          "slope on the STRICT-SPLIT population (reproduced here: 0.791). "
          "On the pooled WF rows the same consensus slopes 1.222 under this "
          "harness (fold heterogeneity inflates the pooled logit slope); "
          "the Dec 6 read must pin one population before applying 2a. Both "
          "arms fail 2a under either floor.",
  "prong1_bias": {
    "archive_wf_pp": {"v1_mixture": wf["v1"]["bias_pp"], "v2_mean": wf["v2"]["bias_pp"], "bar": 1.25},
    "bank": {"v1_guard_pp": bk["bias_v1_guard_pp"], "v2_guard_pp": bk["bias_v2_guard_pp"],
             "v2_ci95_pp": bk["bias_v2_ci95_pp"],
             "mean_p_minus_close_pp": {"v2": bk["mean_p_v2_minus_p_close_pp"]},
             "bar_pp": 1.50}},
  "prong2a_relative_slope": {
    "floor_per_ruling": 0.67, "cap": 1.15,
    "cons_slope_split_population": M["split"]["cons_slope"],
    "cons_slope_wf_pooled": wf["cons_slope"],
    "slope_wf": {"v1_mixture": wf["v1"]["slope"], "v2_mean": wf["v2"]["slope"]},
    "slope_split": {"v1_mixture": M["split"]["v1"]["slope"], "v2_mean": M["split"]["v2"]["slope"]}},
  "prong2b_linefree_beta": {"bar": [0.85, 1.15],
    "v1": wf["beta_linefree_mu1"], "v2": wf["beta_linefree_mu2"]},
  "prong3_blend_gate": {
    "v2_grid": {k: {"gain": v["gain_vs_consensus"], "se": v["se_cluster_game"],
                    "slope_blend": v["slope_blend"]} for k, v in g.items()},
    "v2_w_star": blend["w_star"],
    "v1_grid": blend1, "v1_w_star": float(w1_star)},
}
with open(f"{OUT}/dec6_reading.json", "w") as f:
    json.dump(dec6, f, indent=2)
print("saved dec6_reading.json")

# ------------------------------------------------------------- shifts QA
sh = pd.read_csv(f"{B}/nhl-shifts/goalie_toi_summary.csv")
st = sh[(sh.starter == True) & (sh.has_shift_data == True)].copy()
labels = pd.read_parquet(f"{B}/nhl-saves-v11/out/goalie_game_labels.parquet")
lab163 = labels[labels.game_id.isin(st.game_id.unique())]
# shifts-based early exit: starter's last shift ends in P3 before 1140s of
# the period (the deterministic rule stage_c validated), or in P1/P2 (hook)
st["shifts_early_exit"] = ((st.last_period < 3)
                           | ((st.last_period == 3) & (st.last_end_sec <= 1140)))
lab_key = lab163.set_index(["game_id", "player_id"])
st["label_early_exit"] = [
    bool(lab_key.loc[(g, p), "pulled_flag"] or lab_key.loc[(g, p), "hook_flag"])
    if (g, p) in lab_key.index else np.nan
    for g, p in zip(st.game_id, st.player_id)]
both = st.dropna(subset=["label_early_exit"])
qa = {
  "games_in_shifts_pull": int(st.game_id.nunique()),
  "starters_with_shift_data": int(len(st)),
  "shifts_early_exit_rate": float(st.shifts_early_exit.mean()),
  "label_pull_or_hook_rate_same_games": float(lab163.assign(
      e=lab163.pulled_flag | lab163.hook_flag).e.mean()),
  "agreement_shifts_vs_labels": float((both.shifts_early_exit == both.label_early_exit).mean()),
  "n_compared": int(len(both)),
  "note": "Deterministic audit only (Rank 3 hygiene). No parameter was fit "
          "on these games. EN separation in the mean target comes from the "
          "PBP extract's empty_net flag (goalie_id is null on 100% of EN "
          "shots), not from shifts; the shifts pull is used here only to "
          "cross-check realized early-exit (pull/hook) rates against the "
          "archive labels on the same games.",
}
with open(f"{OUT}/qa_shifts.json", "w") as f:
    json.dump(qa, f, indent=2)
print("shifts QA:", qa)

# ------------------------------------------------------------- kill ledger
ledger = {
  "slot": "MOD-NHL-SV-MEAN-v2",
  "baseline": "M_v1 (RES-07 served mean) + frozen five-component mixture (+ level guard on bank)",
  "baseline_LL": round(wf["v1"]["logloss"], 6),
  "treatment_LL": round(wf["v2"]["logloss"], 6),
  "paired_gain": round(wf["paired_gain_ll_v1_minus_v2"], 6),
  "paired_SE": round(wf["se_cluster_game"], 6),
  "paired_CI95": [round(wf["paired_gain_ll_v1_minus_v2"] - 1.96 * wf["se_cluster_game"], 6),
                  round(wf["paired_gain_ll_v1_minus_v2"] + 1.96 * wf["se_cluster_game"], 6)],
  "slope_before": round(wf["v1"]["slope"], 3),
  "slope_after": round(wf["v2"]["slope"], 3),
  "bias_pp_before": round(wf["v1"]["bias_pp"], 2),
  "bias_pp_after": round(wf["v2"]["bias_pp"], 2),
  "bank_paired_gain": round(bk["paired_gain_ll"], 6),
  "bank_bias_pp_after": round(bk["bias_v2_guard_pp"], 2),
  "verdict": ("KILL per RUL-20261202-C Q2 (pass ALL 5 bars or kill): bars 1, "
              "2, 3, 4 fail, bar 5 passes. Archive WF paired gain +0.0024 "
              "(bar 0.0050, 1.3xSE) with slope 0.446 -> 0.586 (floor 0.67); "
              "bank paired gain -0.0237 and bank bias -3.50pp. Mean v2 is "
              "not promoted; the frozen v1.1 mixture on M_v1 remains the "
              "saves model of record for the Dec 6 read."),
}
with open(f"{OUT}/kill_ledger_row.json", "w") as f:
    json.dump(ledger, f, indent=2)
print("saved kill_ledger_row.json")
