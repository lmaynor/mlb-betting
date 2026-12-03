#!/usr/bin/env python3
"""Assemble kill-ledger rows (backtest-frame schema) for MOD-CBB-GL-v2 from
the stage result JSONs. Rows: every killed sub-component + the surviving
config's price-grade verdicts."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import common as C  # noqa: E402

v21 = json.loads((C.OUT / "v21.json").read_text())
v22 = json.loads((C.OUT / "v22.json").read_text())
pg = json.loads((C.OUT / "price_grade_v22.json").read_text())
FAM = "MOD-CBB-GL-v2"
rows = []

b = v21["B_vs_A"]
rows.append({
    "family": FAM, "slot": "cbb_gl_v2_h_conf_delta",
    "baseline_LL": b["old"]["lls"]["ml"]["ll"], "treatment_LL": b["new"]["lls"]["ml"]["ll"],
    "paired_SE": b["ml"]["se"],
    "slope_before": b["old"]["ml_slope"], "slope_after": b["new"]["ml_slope"],
    "verdict": "KILL (V2_1 ablation B vs A, priced population, both folds): conference HCA "
               "delta (+0.42 / +0.35 pts by fold) ML gain +0.0007 misses the ruling's +0.0010 "
               "magnitude floor (z 4.57 on a tiny effect) and spread gain is negative "
               "(-0.0003); ECE improved 0.0358 -> 0.0305 but the pre-registered bar requires "
               "the LL gain. Dropped; not resurrected in V2_2."})

c = v21["C_vs_base"]
rows.append({
    "family": FAM, "slot": "cbb_gl_v2_h_team_eb",
    "baseline_LL": c["old"]["lls"]["ml"]["ll"], "treatment_LL": c["new"]["lls"]["ml"]["ll"],
    "paired_SE": c["ml"]["se"],
    "slope_before": c["old"]["ml_slope"], "slope_after": c["new"]["ml_slope"],
    "verdict": "KILL (V2_1 ablation C vs A): empirical-Bayes team venue HCA (k_hca = 100 "
               "tuned in both folds, prior seasons only) ML gain +0.0008 (z 1.16) misses the "
               "+0.0010 / 2 SE bar and spread gain is -0.0037 (z -4.41), significant harm. "
               "ECE improved 0.0358 -> 0.0192 but the bar requires the LL gain without harm. "
               "Dropped; not resurrected in V2_2."})

s1 = v22["cmp_s1"]
rows.append({
    "family": FAM, "slot": "cbb_gl_v2_state_space",
    "baseline_LL": s1["old"]["lls"]["ml"]["ll"], "treatment_LL": s1["new"]["lls"]["ml"]["ll"],
    "paired_SE": s1["ml"]["se"],
    "slope_before": s1["old"]["ml_slope"], "slope_after": s1["new"]["ml_slope"],
    "verdict": "KILL (V2_2 ablation S1 vs V2_1-A): state-space ratings core (dynamic prior "
               "weight k_prior = 8, recency half-life 20 games, ridge/CG solver, tuned per "
               "fold on the last fit-window season) ML gain -0.0073 (z -4.37), significant "
               "harm; spread -0.0005 (z -0.22). Total gain +0.0088 (z +3.19) does not save "
               "it under the ruling's sub-bar (harm on a target market). Chain stopped: "
               "V2_2 was never completed and no later sub-component was ablated on it."})

t25 = v22["tuning"]["2025"]
t26 = v22["tuning"]["2026"]
off_ll = (t25["step2"]["grid"]["off"] + t26["step2"]["grid"]["off"]) / 2
rows.append({
    "family": FAM, "slot": "cbb_gl_v2_margin_damping",
    "baseline_LL": off_ll, "treatment_LL": off_ll, "paired_SE": 0.0,
    "slope_before": None, "slope_after": None,
    "verdict": "KILLED AT TUNING (no holdout ablation): Huber margin damping (knot 20, "
               "slopes 0.0 / 0.25 / 0.5) was selected OFF (sd = None) on the tuning season "
               "in both folds, so the candidate was identical to its base (tuning ML LL "
               "0.5552 / 0.5405 by fold, damped variants no better). The V2_2 chain then "
               "stopped at S1, so no holdout ablation was run."})
tot25 = t25["step4"]["grid"]["0.5"]
tot26 = t26["step4"]["grid"]["0.5"]
rows.append({
    "family": FAM, "slot": "cbb_gl_v2_pace_asymmetry",
    "baseline_LL": (tot25 + tot26) / 2, "treatment_LL": (tot25 + tot26) / 2,
    "paired_SE": 0.0, "slope_before": None, "slope_after": None,
    "verdict": "KILLED AT TUNING (no holdout ablation): pace asymmetry w_slow tuned to "
               "0.5 (symmetric mean tempo) on the tuning season in both folds over the grid "
               "{0.5, 0.65, 0.8, 1.0} on total density LL, so the candidate was identical "
               "to its base. The V2_2 chain stopped at S1, so no holdout ablation was run."})

cons_slopes = {"ml": 1.017, "spread": 1.089, "total": 3.099}
verdicts = {
    "ml": "PRICE GRADE FAIL (Dec 2, 2026): surviving v2 config (V2_1 config A) loses to the "
          "closing consensus, paired LL -0.0209 +/- 0.0018 (n=11,020; folds -0.0221 / -0.0197) "
          "- better than v1's -0.0332 (the HCA fix recovered about a third of the deficit) "
          "but still decisively negative; blend uplift negative at every w in [0.15, 0.40] "
          "(best w = 0.15, -0.0005); Tier-2 FAILS on the priced population (ECE 0.0358 vs "
          "0.022 bar, bias -3.58pp vs 1.25pp bar; slope 1.049 passes); median-book ROI "
          "-14.6%, best-book -0.6% (CI spans 0, price-shopping mirage pattern as in v1). "
          "RUL-20261202-F section 4 kill condition for CBB-GL Month 1-2 is MET (see total "
          "row); V2_3 is NOT authorized by this read.",
    "spread": "PRICE GRADE KILL (Dec 2, 2026): paired LL -0.0237 +/- 0.0022 (n=11,068) vs "
              "the closing spread consensus; the V2_1 HCA fix did repair the level (bias "
              "-0.26pp vs v1's +6.41pp; paired deficit improved from v1's -0.0537) but cover "
              "slope is -0.03 and ECE 0.0784 - the frozen t7 link still carries no usable "
              "spread information against the close; ROI negative at median (-6.2%) and "
              "best (-4.3%) prices.",
    "total": "PRICE GRADE KILL (Dec 2, 2026): paired LL -0.0361 +/- 0.0025 (n=11,109), "
             "unchanged from v1's -0.0362; slope -0.08, ECE 0.0981; ROI negative at median "
             "(-6.0%) and best (-4.3%) prices. DECISION READ (RUL-20261202-F section 4): "
             "Tier-2 NOT clear AND MID_CONF blend uplift is negative with its whole 95% CI "
             "below zero (best w = 0.15, gain -0.0006 [-0.0012, -0.0000], n=4,913) - both "
             "prongs of the go condition fail, so the ruling's kill condition for CBB-GL "
             "Month 1-2 is met: no V2_3 (roster continuity) build on this evidence.",
}
for m, slot in [("ml", "cbb_game_lines_ml_price_v2"),
                ("spread", "cbb_game_lines_spread_price_v2"),
                ("total", "cbb_game_lines_total_price_v2")]:
    p = pg[m]["pooled"]["paired"]
    rows.append({
        "family": FAM, "slot": slot,
        "baseline_LL": p["ll_cons"], "treatment_LL": p["ll_model"],
        "paired_SE": p["paired_SE"],
        "slope_before": cons_slopes[m], "slope_after": pg[m]["pooled"]["slope"],
        "verdict": verdicts[m]})

(C.OUT / "kill_ledger_rows.json").write_text(json.dumps(rows, indent=1, default=float))
print(f"wrote {len(rows)} kill-ledger rows")
for r in rows:
    print(" ", r["slot"])
