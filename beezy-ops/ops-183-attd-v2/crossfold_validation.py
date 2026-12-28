"""MOD-45 ITEM 5: honest cross-fold blend validation + OOF recalibration.

Replaces the in-sample headline of the Dec 11 grade. Everything is scored on
the rescued per-fold prediction parquets (grade_outputs/), BettingPros-matched
active rows only (vacate_frac < 0.99, panel_prob present) — the same population
the original blend weights were fit on.

Honest structure:
- 2024 fold: NO prior OOF fold exists in the package (fold A is the first
  walk-forward fold; training seasons 2021-2023 produced no banked OOF
  predictions). So for 2024 there is no dev-fitted temperature and no
  dev-fitted blend weight; it is reported raw only, and it serves as the DEV
  fold for 2025.
- 2025 fold (the honest headline): logit scale fit on 2024 OOF rows only,
  frozen; blend weight frozen at the 2024 value 0.28 (and, separately, the
  protocol dev-fit weight fit on 2024 rows only); both scored untouched on
  2025. Intervals are game-clustered paired intervals from grading_protocol
  (clusters = game_id; each game_id is a unique date matchup in this bank).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import grading_protocol as gp
from recalibration import apply_logit_scale, fit_recalibration_oof

HERE = Path(__file__).resolve().parent
FROZEN_W_2024 = 0.28  # the 2024 in-sample w* from results.json, frozen for transport to 2025
COLS = ["game_id", "player_id", "vacate_frac", "p_anytime", "panel_prob", "actual_anytime_td"]


def load_matched(name: str) -> pd.DataFrame:
    df = pd.read_parquet(HERE / "grade_outputs" / name, columns=COLS)
    m = df[(df["vacate_frac"] < 0.99) & df["panel_prob"].notna()].copy()
    m["row_key"] = m["game_id"].astype(str) + "|" + m["player_id"].astype(str)
    return m.reset_index(drop=True)


def ll(p, y):
    return float(gp.logloss(np.asarray(p, float), np.asarray(y, float)).mean())


def paired_gain(p_better, p_base, y, clusters):
    """Clustered interval for mean log-loss gain of p_better over p_base (>0 = better)."""
    diff = gp.logloss(np.asarray(p_base, float), np.asarray(y, float)) - gp.logloss(
        np.asarray(p_better, float), np.asarray(y, float))
    return gp.clustered_paired_interval(diff, np.asarray(clusters), reps=1000, seed=42)


def main() -> None:
    d24 = load_matched("preds_fold_A_2024.parquet")
    d25 = load_matched("preds_fold_B_2025.parquet")
    y24, pm24, pk24 = (d24[c].to_numpy(float) for c in ("actual_anytime_td", "p_anytime", "panel_prob"))
    y25, pm25, pk25 = (d25[c].to_numpy(float) for c in ("actual_anytime_td", "p_anytime", "panel_prob"))
    cl25 = d25["game_id"].to_numpy()

    # --- Recalibration: temperature for 2025 fit on 2024 OOF rows only ---
    rec = fit_recalibration_oof(pm24, y24, d24["row_key"], d25["row_key"])
    pm25_cal = apply_logit_scale(pm25, rec.scale)
    pm24_cal_insample = apply_logit_scale(pm24, rec.scale)  # dev-side diagnostics only

    # Dev-OOF calibration gate evaluated on the dev fold AFTER recalibration
    # (the recalibration is the fix the gate exists to force; slope/ECE on the
    # raw dev predictions are recorded alongside).
    gate_raw = gp.dev_calibration_gate(pm24, y24)
    gate_cal = gp.dev_calibration_gate(pm24_cal_insample, y24)

    # --- Blend weights, both fit on 2024 rows only ---
    w_dev = gp.fit_blend_weight_dev(pm24_cal_insample, pk24, y24, d24["row_key"])
    gp.check_blend_provenance(w_dev, d25["row_key"])
    # The frozen 0.28 was fit on 2024 rows (in-sample there, dev w.r.t. 2025);
    # provenance vs the 2025 graded rows is disjoint by construction (checked).
    frozen_rec = gp.BlendWeightRecord(weight=FROZEN_W_2024, fit_source="dev_oof",
                                      fit_row_keys=tuple(d24["row_key"]), frozen=True)
    gp.check_blend_provenance(frozen_rec, d25["row_key"])

    def blend(pm, w):
        return w * pm + (1.0 - w) * pk25

    arms = {
        "market_alone": pk25,
        "model_alone_raw": pm25,
        "model_alone_recalibrated": pm25_cal,
        "blend_raw_w0.28_frozen": blend(pm25, FROZEN_W_2024),
        "blend_recal_w0.28_frozen": blend(pm25_cal, FROZEN_W_2024),
        f"blend_recal_w{w_dev.weight:.2f}_devfit": blend(pm25_cal, w_dev.weight),
    }
    out = {
        "protocol": gp.PROTOCOL_VERSION,
        "population": "BettingPros-matched active rows (vacate_frac<0.99, panel_prob present)",
        "n_2024_dev": int(len(d24)), "n_2025_holdout": int(len(d25)),
        "n_clusters_2025_games": int(d25["game_id"].nunique()),
        "cluster_unit": "game_id (unique date matchup in this bank)",
        "fold_2024_prior_oof": "NONE in package: fold A is the first walk-forward fold; "
                               "no banked OOF predictions exist for 2021-2023 training seasons, "
                               "so 2024 gets no dev-fitted temperature and no dev-fitted blend "
                               "weight. 2024 is reported raw and serves as dev for 2025.",
        "recalibration": {
            "logit_scale_for_2025_fit_on_2024_oof": rec.scale,
            "slope_2024_raw": gp.calibration_slope(pm24, y24),
            "slope_2024_after_scale_devside": gp.calibration_slope(pm24_cal_insample, y24),
            "slope_2025_raw": gp.calibration_slope(pm25, y25),
            "slope_2025_recalibrated_oos": gp.calibration_slope(pm25_cal, y25),
            "ece_2025_raw": gp.ece(pm25, y25),
            "ece_2025_recalibrated_oos": gp.ece(pm25_cal, y25),
            "gate_on_2024_raw": gate_raw.as_dict(),
            "gate_on_2024_recalibrated_devside": gate_cal.as_dict(),
        },
        "blend_weights": {
            "frozen_2024_w_star": FROZEN_W_2024,
            "protocol_devfit_on_2024_recalibrated": w_dev.weight,
            "in_sample_2025_w_star_for_reference_only": 0.205,
        },
        "holdout_2025_logloss": {k: ll(v, y25) for k, v in arms.items()},
        "holdout_2025_paired_gain_vs_market": {
            k: paired_gain(v, pk25, y25, cl25) for k, v in arms.items() if k != "market_alone"
        },
    }
    path = HERE / "grade_outputs" / "crossfold_results.json"
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
