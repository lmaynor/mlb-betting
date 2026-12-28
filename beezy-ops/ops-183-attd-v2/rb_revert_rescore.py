"""MOD-45 RB revert re-score (Dec 11, 2026, WR/TE program ITEM 1).

Re-scores the FROZEN band-recalibrated blend (band map + w = 0.32, both fit
on 2024 OOF rows only, provenance-checked) on the untouched 2025 fold,
before and after the RB revert implemented in frozen_blend.py:

  - before: blend = 0.32 * band_recalibrated_model + 0.68 * market
  - after:  RB rows serve the market probability exactly; all other rows
            are blended exactly as before.

Method is identical to hillclimb_validation.py step 2: the same matched-row
filter (vacate_frac < 0.99, panel_prob present), the same band fit and
blend-weight fit on 2024, and game-clustered paired intervals vs the market
alone via grading_protocol.clustered_paired_interval (reps=1000, seed=42).

REPRODUCTION GATE: the before arm must reproduce the recorded headline in
grade_outputs/hillclimb_results.json — paired gain +0.00073
[-0.00086, +0.00227] (exact stored values checked to 1e-9). If it does
not, this script raises and writes nothing rather than proceeding on a
mismatched baseline.

Evidence for the change (frozen_blend.py docstring): AI Studio ruling
MOD-45-WRTE-AISTUDIO-RULING-2026-12-11.md section 6; RB shard of the
frozen blend on 2025: -0.00476 [-0.00856, -0.00117], n=1,876
(grade_outputs/exploratory_shards_2025.json).

Output: grade_outputs/rb_revert_results.json. Light re-score only, run on
the banked per-fold prediction parquets.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import grading_protocol as gp
from band_recalibration import fit_band_recalibration_oof
from frozen_blend import apply_frozen_blend
from hillclimb_validation import ll, paired_gain

HERE = Path(__file__).resolve().parent
COLS = ["game_id", "player_id", "position", "vacate_frac", "p_anytime",
        "panel_prob", "actual_anytime_td"]
RECORDED = {  # hillclimb_results.json step2 headline, blend_bandwise_w0.32_devfit
    "mean": 0.0007340043907811616,
    "lo": -0.0008624418623512032,
    "hi": 0.0022749996395599347,
}


def load_matched(name: str) -> pd.DataFrame:
    df = pd.read_parquet(HERE / "grade_outputs" / name, columns=COLS)
    m = df[(df["vacate_frac"] < 0.99) & df["panel_prob"].notna()].copy()
    m["row_key"] = m["game_id"].astype(str) + "|" + m["player_id"].astype(str)
    return m.reset_index(drop=True)


def main() -> None:
    d24 = load_matched("preds_fold_A_2024.parquet")
    d25 = load_matched("preds_fold_B_2025.parquet")
    y24, pm24, pk24 = (d24[c].to_numpy(float)
                       for c in ("actual_anytime_td", "p_anytime", "panel_prob"))
    y25, pm25, pk25 = (d25[c].to_numpy(float)
                       for c in ("actual_anytime_td", "p_anytime", "panel_prob"))
    cl25 = d25["game_id"].to_numpy()
    pos25 = d25["position"].astype(str).to_numpy()

    # Frozen configuration, refit on 2024 only exactly as hillclimb step 1-2.
    band = fit_band_recalibration_oof(pm24, y24, d24["row_key"], d25["row_key"])
    pm25_band = band.apply(pm25)
    w_rec = gp.fit_blend_weight_dev(band.apply(pm24), pk24, y24, d24["row_key"])
    gp.check_blend_provenance(w_rec, d25["row_key"])
    w = w_rec.weight

    blend_before = w * pm25_band + (1.0 - w) * pk25
    iv_before = paired_gain(blend_before, pk25, y25, cl25)

    # --- reproduction gate: stop rather than proceed on a mismatch --------
    for k in ("mean", "lo", "hi"):
        if abs(iv_before[k] - RECORDED[k]) > 1e-9:
            raise SystemExit(
                f"REPRODUCTION FAILURE: before-arm {k} = {iv_before[k]!r} does "
                f"not reproduce the recorded headline {RECORDED[k]!r} from "
                "hillclimb_results.json; rb_revert_results.json NOT written.")

    blend_after = apply_frozen_blend(pm25_band, pk25, positions=pos25, w=w)
    iv_after = paired_gain(blend_after, pk25, y25, cl25)

    rb = pos25 == "RB"
    iv_rb_after = paired_gain(blend_after[rb], pk25[rb], y25[rb], cl25[rb])
    iv_nonrb_after = paired_gain(blend_after[~rb], pk25[~rb], y25[~rb], cl25[~rb])
    iv_rb_before = paired_gain(blend_before[rb], pk25[rb], y25[rb], cl25[rb])

    out = {
        "lane": "MOD-45 WR/TE program ITEM 1: RB revert to market baseline",
        "date": "2026-12-11",
        "ruling": "argon-rulings/MOD-45-WRTE-AISTUDIO-RULING-2026-12-11.md section 6",
        "evidence_rb_shard_2025": {"gain": -0.004761919037881182,
                                   "ci": [-0.00855621917755151, -0.001170223377462633],
                                   "n": 1876, "n_games": 272,
                                   "source": "grade_outputs/exploratory_shards_2025.json"},
        "method": "frozen band recalibration + blend weight fit on 2024 OOF only, "
                  "provenance-checked; untouched 2025; game-clustered paired "
                  "intervals vs market alone (grading_protocol, reps=1000, seed=42); "
                  "identical to hillclimb_validation.py step 2",
        "interpretation_caveat": "The RB shard that motivated the revert was "
                                 "measured on this same 2025 fold (exploratory), "
                                 "so the after-revert 2025 gain is NOT an "
                                 "untouched-holdout claim for the reverted "
                                 "configuration; it is the mechanical consequence "
                                 "of removing a significantly negative shard, "
                                 "to be forward-graded on new slates.",
        "blend_weight_fit_on_2024_bandwise": w,
        "n_2025_holdout": int(len(d25)),
        "n_games_2025": int(d25["game_id"].nunique()),
        "n_rb_rows_2025": int(rb.sum()),
        "reproduction_check": {
            "recorded_headline_gain": RECORDED["mean"],
            "recorded_headline_ci": [RECORDED["lo"], RECORDED["hi"]],
            "reproduced": True,
            "max_abs_diff_vs_recorded": float(max(
                abs(iv_before[k] - RECORDED[k]) for k in ("mean", "lo", "hi"))),
        },
        "before_rb_revert": {
            "blend_logloss": ll(blend_before, y25),
            "market_logloss": ll(pk25, y25),
            "paired_gain_vs_market": iv_before,
        },
        "after_rb_revert": {
            "blend_logloss": ll(blend_after, y25),
            "market_logloss": ll(pk25, y25),
            "paired_gain_vs_market": iv_after,
        },
        "shards_after_revert": {
            "position_RB": {"n": int(rb.sum()),
                            "paired_gain_vs_market": iv_rb_after,
                            "note": "exactly 0 by construction: RB rows serve "
                                    "the market probability"},
            "position_non_RB": {"n": int((~rb).sum()),
                                "paired_gain_vs_market": iv_nonrb_after},
        },
        "shard_rb_before_revert_check": {
            "paired_gain_vs_market": iv_rb_before,
            "note": "recomputed here on the frozen blend; compare the "
                    "exploratory shard in exploratory_shards_2025.json",
        },
    }
    path = HERE / "grade_outputs" / "rb_revert_results.json"
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
