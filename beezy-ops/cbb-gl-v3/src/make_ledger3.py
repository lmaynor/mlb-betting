import json
import sys
sys.path.insert(0, "/home/hatch/workspace/beezy/cbb-gl-v3/src")
sys.path.insert(0, "/home/hatch/workspace/beezy/cbb-gl-v2/src")
import numpy as np
import pandas as pd
import grade3 as G3

OUT = G3.OUT
s0 = json.loads((OUT / "stage0_v30.json").read_text())
r1 = json.loads((OUT / "rank1.json").read_text())
FAM = "MOD-CBB-GL-v3"
rows = []

pc = r1["paired_close_vs_v30"]["ml"]
po = r1["paired_open_vs_v30"]["moneyline"]
rows.append({
    "family": FAM, "slot": "cbb_gl_v3_rank1_four_factor",
    "baseline_LL": s0["close"]["ml"]["pooled"]["ll_model"],
    "treatment_LL": r1["close"]["ml"]["pooled"]["ll_model"],
    "paired_SE": pc["se"],
    "slope_before": s0["close"]["ml"]["pooled"]["slope"],
    "slope_after": r1["close"]["ml"]["pooled"]["slope"],
    "verdict": "KILL (Rank 1 vs V3_0, RUL-20261202-H pre-registered bar): the luck-stripped "
               "opponent-adjusted four-factor head (s3 = 0.85 / w_ff = 0.45 in the 2025 fold; "
               "s3 = 0.75 / w_ff = 0.25 in the 2026 fold, tuned per fold on the last "
               "fit-window season) clears the spread prongs (at-open +0.0041, z 5.84; at-close "
               "+0.0042, z 6.02) and adds on totals (+0.0034 / +0.0029, z 6.78 / 5.66), but the "
               "ML prongs miss the bar at both populations (at-open +0.0011, z 1.98 vs +0.0040 "
               "at 2.5 SE; at-close +0.0009, z 1.51 vs +0.0030 at 2.5 SE), the ML gain is "
               "entirely a 2026-fold effect (2025: -0.0000 at open, -0.0004 at close), and the "
               "PICKEM clause fails on its ECE condition (slope 0.970 -> 1.041 on the "
               "probability frame, but PICKEM ECE 0.0378 -> 0.0384 and pooled ECE worsens). "
               "Striking-distance stacking condition NOT met: residual priced ML error is not "
               "isolated to MID_CONF (deficits vs close after Rank 1: EARLY_NONCONF -0.0312, "
               "LATE_TOURNEY -0.0172, MID_CONF -0.0130; bias -4.3pp / -4.4pp / -2.6pp) and "
               "Rank 1 significantly harms LATE_TOURNEY ML (-0.0021, z -2.30). Per ruling "
               "section (d) the chain stops: Rank 2 (style / prior-trust / tier HCA) and "
               "Rank 3 (matchup / tempo) were NOT built. The spread/total gains are recorded "
               "as measured effects of a killed increment; under the program's "
               "non-resurrection discipline they do not authorize a carve-out."})

of = pd.read_parquet(OUT / "openframe_v30_moneyline.parquet").dropna(subset=["y"])
slope_open, _ = G3.F.calib_slope_bias(of.y.values.astype(float), of.p_open.values)
pm = s0["open"]["moneyline"]["pooled"]
rows.append({
    "family": FAM, "slot": "cbb_game_lines_ml_open_v3",
    "baseline_LL": pm["ll_open"], "treatment_LL": pm["ll_model"],
    "paired_SE": pm["se"], "slope_before": float(slope_open), "slope_after": pm["slope"],
    "verdict": "AT-OPEN GRADE (new in v3, executable-line standard): V3_0 trails the devigged "
               "single-book open head-on, paired ML -0.0051 +/- 0.0025 (z -2.04, n = 10,716) - "
               "a quarter of the at-close deficit but still negative. Firing rule (ask in "
               "[0.15, 0.85], net edge >= +0.025): 4,102 fires (2,017 / 2,085 per fold, far "
               "above the 300 / 100 minimums), flat-stake ROI +1.13% with date-clustered "
               "z 0.52 (95% CI [-3.0%, +5.6%]) vs the Prong 2 bar of +2.0% at z >= 1.65; "
               "quarter-Kelly mean log growth positive in both folds (+0.0047 / +0.0048). "
               "Mean CLV on fires vs the devigged close +0.66c (95% LB +0.51c). A descriptive "
               "logit blend with the open reaches +0.0057 paired (LB +0.0036) at the best "
               "grid weight, but w* was not fit strictly < s from banked opens, and the "
               "binding ROI prong fails regardless. Prong 2 FAIL."})

cons_slopes = {}
verdicts = {
    "ml": "FINAL CONTRACT GRADE FAIL (RUL-20261202-H): V3_0 at close, paired ML -0.0209 "
          "+/- 0.0018 vs the POWER-devig closing consensus (n = 11,020), identical to the "
          "v2 decision read. Prong 1 calibration floor FAILS on both populations (at-close "
          "ECE 0.0358 vs 0.022 bar, bias -3.58pp vs 1.25pp bar; at-open ECE 0.0362, bias "
          "-3.62pp; slope passes at 1.049 / 1.045). Prong 3 at-close sanity floor FAILS "
          "(-0.0209 vs the -0.0100 floor). Master kill switch fires.",
    "spread": "FINAL CONTRACT GRADE FAIL: paired spread -0.0237 +/- 0.0022 at close "
              "(n = 11,068), ECE 0.0784, slope -0.03; at-open cover slope vs the single-book "
              "open is +0.24, below the Prong 2 +0.50 bar. Prong 3 floor FAILS (-0.0237 vs "
              "-0.0120). Rank 1's paired spread gains (+0.0041 / +0.0042) do not rescue the "
              "pooled configuration under the ruling's pooled-kill rule.",
    "total": "FINAL CONTRACT GRADE FAIL: paired total -0.0361 +/- 0.0025 at close "
             "(n = 11,109), ECE 0.0981, slope -0.09; at-open cover slope vs the open is "
             "-0.02 vs the +0.50 bar. Prong 3 floor FAILS (-0.0361 vs -0.0120). Rank 3 (the "
             "totals matchup/tempo head) was never reached: the stacking sequence stopped "
             "at Rank 1's kill bar.",
}
for m, slot in [("ml", "cbb_game_lines_ml_price_v3"),
                ("spread", "cbb_game_lines_spread_price_v3"),
                ("total", "cbb_game_lines_total_price_v3")]:
    p = s0["close"][m]["pooled"]
    rows.append({
        "family": FAM, "slot": slot,
        "baseline_LL": p["ll_model"] + p["gain"], "treatment_LL": p["ll_model"],
        "paired_SE": p["se"], "slope_before": None, "slope_after": p["slope"],
        "verdict": verdicts[m]})

(OUT / "kill_ledger_rows.json").write_text(json.dumps(rows, indent=1, default=float))
print(f"wrote {len(rows)} kill-ledger rows")
for r in rows:
    print(" ", r["slot"], round(r["baseline_LL"], 4), "->", round(r["treatment_LL"], 4))
