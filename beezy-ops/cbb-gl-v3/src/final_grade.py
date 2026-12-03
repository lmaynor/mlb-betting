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

# blend of V3_0 with the devigged open (descriptive grid; w* fit < s is
# not available from banked opens for the tuning seasons, flagged in
# the report; the binding ROI prong does not turn on it)
of = pd.read_parquet(OUT / "openframe_v30_moneyline.parquet")
blend = G3.blend_vs_open(of)

def prong1(reads_close, reads_open):
    out = {}
    for pop, reads in [("close", reads_close), ("open", reads_open)]:
        ml = reads["ml" if pop == "close" else "moneyline"]["pooled"]
        sp = reads["spread"]["pooled"]
        to = reads["total"]["pooled"]
        out[pop] = {
            "ml": {k: ml[k] for k in ["n", "ece", "slope", "bias_pp"]},
            "spread": {k: sp[k] for k in ["n", "ece", "slope", "bias_pp"]},
            "total": {k: to[k] for k in ["n", "ece", "slope", "bias_pp"]},
            "ml_pass": bool(ml["ece"] < 0.022 and 0.85 <= ml["slope"] <= 1.15 and abs(ml["bias_pp"]) < 1.25),
        }
    out["pass"] = bool(out["close"]["ml_pass"] and out["open"]["ml_pass"])
    return out

fg = {
    "config": "V3_0 (surviving v2 configuration; Rank 1 killed at its bar, "
              "striking-distance condition not met, Ranks 2-3 not built)",
    "prong1": prong1(s0["close"], s0["open"]),
    "prong2": {
        "paired_vs_open_ml": s0["open"]["moneyline"]["pooled"],
        "blend_vs_open_grid_descriptive": blend,
        "fires": s0["fires"],
        "spread_cover_slope_vs_open": s0["open"]["spread"]["pooled"]["slope"],
        "total_cover_slope_vs_open": s0["open"]["total"]["pooled"]["slope"],
        "roi_bar": "ROI >= +2.0% at z_datecl >= +1.65 and QK log > 0 both folds",
        "pass": bool(s0["fires"]["pooled"]["roi"] >= 0.02 and s0["fires"]["pooled"]["z_datecl"] >= 1.65
                     and s0["fires"]["2025"]["qk_mean_log"] > 0 and s0["fires"]["2026"]["qk_mean_log"] > 0
                     and s0["open"]["moneyline"]["pooled"]["gain_vs_open"] >= 0),
    },
    "prong3": {
        "clv_on_fires": s0["fires"]["pooled"].get("clv_devig_c"),
        "at_close_paired": {m: s0["close"][m]["pooled"] for m in ["ml", "spread", "total"]},
        "floor_ml": -0.0100, "floor_spread_total": -0.0120,
        "pass": bool(s0["close"]["ml"]["pooled"]["gain"] >= -0.0100
                     and s0["close"]["spread"]["pooled"]["gain"] >= -0.0120
                     and s0["close"]["total"]["pooled"]["gain"] >= -0.0120),
    },
    "rank1_paired_close": {k: v for k, v in r1["paired_close_vs_v30"].items()},
    "rank1_paired_open": {k: v for k, v in r1["paired_open_vs_v30"].items()},
    "rank1_fires": r1["fires"],
}
fg["master_verdict"] = ("KILL: Prong 1 fails on both populations, Prong 2 fails "
                         "(paired vs open negative; ROI +1.13% at z 0.52 vs the +2.0% / "
                         "z 1.65 bar), Prong 3 at-close floor fails on all three markets. "
                         "RUL-20261202-H master kill switch fires.")
(OUT / "final_grade.json").write_text(json.dumps(fg, indent=1, default=float))
print(json.dumps({"prong1_pass": fg["prong1"]["pass"], "prong2_pass": fg["prong2"]["pass"],
                  "prong3_pass": fg["prong3"]["pass"],
                  "blend_best": max(blend.items(), key=lambda kv: kv[1]["gain"])}, indent=1, default=float))
print("spread slope vs open:", fg["prong2"]["spread_cover_slope_vs_open"],
      " total slope vs open:", fg["prong2"]["total_cover_slope_vs_open"])
