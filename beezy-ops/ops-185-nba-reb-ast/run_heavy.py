"""One-command heavy-phase pipeline for OPS-185 (NBA Rebounds + Assists)."""

import gc
import json
import os
from typing import Dict

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

import config
import data_assembly
import dependence_check
import fit
import grade

OUTPUTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs")
PANEL_START = "2025-10-01"
PANEL_END = "2026-04-13"

META_PRED_COLUMNS = [
    "game_id",
    "person_id",
    "team_id",
    "game_date",
    "season",
    "pos_group",
    "reb",
    "ast",
    "ra",
    "dnp",
    "margin_mean",
    "is_starter",
    "absent_A",
]


def save_predictions_parquet(
    eval_df: pd.DataFrame,
    preds: Dict[str, np.ndarray],
    out_path: str,
) -> None:
    """Save eval metadata, predicted means, and float32 PMF list columns to parquet."""
    cols = [c for c in META_PRED_COLUMNS if c in eval_df.columns]
    table_dict = {}
    for c in cols:
        table_dict[c] = pa.array(eval_df[c].to_numpy())

    for mean_key in ("mean_reb", "mean_ast", "mean_ra_joint", "mean_ra_direct", "mean_ra_baseline"):
        table_dict[mean_key] = pa.array(preds[mean_key].astype(np.float32), type=pa.float32())

    for pmf_key in ("pmf_joint", "pmf_direct", "pmf_baseline", "pmf_reb", "pmf_ast"):
        arr = np.ascontiguousarray(preds[pmf_key], dtype=np.float32)
        flat = pa.array(arr.ravel(), type=pa.float32())
        table_dict[pmf_key] = pa.FixedSizeListArray.from_arrays(flat, arr.shape[1])

    table = pa.table(table_dict)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    pq.write_table(table, out_path)


def main() -> None:
    os.makedirs(OUTPUTS_DIR, exist_ok=True)
    bp_cache_dir = os.path.join(OUTPUTS_DIR, "bp_cache")
    panel_path = os.path.join(OUTPUTS_DIR, "panel_ra_2526.parquet")
    dep_path = os.path.join(OUTPUTS_DIR, "dependence_check.json")
    params_path = os.path.join(OUTPUTS_DIR, "params.json")
    preds_path = os.path.join(OUTPUTS_DIR, "predictions_2526.parquet")
    grade_path = os.path.join(OUTPUTS_DIR, "grade_holdout.json")

    # Step 1: Build RA grading panel
    print("[1/5] Building RA grading panel...", flush=True)
    panel_df, panel_stats = data_assembly.build_ra_panel_with_stats(
        PANEL_START, PANEL_END, bp_cache_dir
    )
    panel_df.to_parquet(panel_path, index=False)
    dev_lo, dev_hi = config.DEV_WINDOW
    ho_lo, ho_hi = config.HOLDOUT_WINDOW
    n_dev = int(((panel_df["game_date"] >= dev_lo) & (panel_df["game_date"] <= dev_hi)).sum())
    n_ho = int(((panel_df["game_date"] >= ho_lo) & (panel_df["game_date"] <= ho_hi)).sum())
    mean_books = float(panel_df["n_books"].mean()) if len(panel_df) else 0.0
    print(
        f"  panel rows={len(panel_df)} (dev={n_dev}, holdout={n_ho}), "
        f"mean_books={mean_books:.2f}, dnp_priced={int(panel_df['dnp_priced'].sum())}",
        flush=True,
    )
    print(f"  panel stats: {panel_stats}", flush=True)

    # Step 2: Dependence check on 2022-25 fit bank
    print("[2/5] Running dependence check on fit bank...", flush=True)
    fit_df = fit.build_fit_frame()
    dep_res = dependence_check.run_dependence_check(fit_df)
    with open(dep_path, "w") as fh:
        json.dump(dep_res, fh, indent=2)
    print(
        f"  n={dep_res['n']}, raw_corr={dep_res['raw_corr']:.4f}, "
        f"cond_corr={dep_res['cond_corr']:.4f}, "
        f"vr_overall={dep_res['variance_ratio_overall']:.4f}",
        flush=True,
    )

    # Step 3: Fit parameters on fit window
    print("[3/5] Fitting NB mixture parameters on fit window...", flush=True)
    params = fit.fit_all_params(fit_df)
    with open(params_path, "w") as fh:
        json.dump(params, fh, indent=2)
    print(
        f"  reb: calib={params['reb']['calib']:.4f}, r={params['reb']['r']:.3f}; "
        f"ast: calib={params['ast']['calib']:.4f}, r={params['ast']['r']:.3f}; "
        f"ra_direct: calib={params['ra_direct']['calib']:.4f}, r={params['ra_direct']['r']:.3f}",
        flush=True,
    )
    del fit_df
    gc.collect()

    # Step 4: Predict PMFs for 2025-26 dev + holdout eval frame
    print("[4/5] Simulating PMFs for 2025-26 eval frame...", flush=True)
    eval_df = fit.build_eval_frame()
    preds = fit.predict_pmfs(eval_df, params, n_draws=config.N_DRAWS)
    save_predictions_parquet(eval_df, preds, preds_path)
    print(f"  eval rows={len(eval_df)} saved to {preds_path}", flush=True)
    del eval_df, preds
    gc.collect()

    # Step 5: Grade holdout
    print("[5/5] Grading dev calibration and frozen holdout...", flush=True)
    meta_df, pmfs = grade.load_predictions(preds_path)
    cal = grade.calibrate(panel_df, meta_df, pmfs)
    holdout = grade.grade_holdout(panel_df, meta_df, pmfs, cal)
    diag = grade.diagnostics(panel_df, meta_df, pmfs, cal)
    payload = {
        "calibration_dev": cal,
        "holdout": holdout,
        "diagnostics": diag,
    }
    with open(grade_path, "w") as fh:
        json.dump(payload, fh, indent=2, default=str)

    print(
        f"  holdout lined={holdout['n_holdout_lined']}, "
        f"ll_model={holdout['log_loss']['model_cal']:.5f}, "
        f"ll_direct={holdout['log_loss']['direct_cal']:.5f}, "
        f"ll_base={holdout['log_loss']['baseline_cal']:.5f}, "
        f"ll_market={holdout['log_loss']['market']:.5f}",
        flush=True,
    )
    print(
        f"  vs_direct LB95={holdout['paired_comparisons']['model_vs_direct']['lb95']:.5f}, "
        f"vs_baseline LB95={holdout['paired_comparisons']['model_vs_baseline']['lb95']:.5f}, "
        f"w*={holdout['blend']['w_star']:.2f} "
        f"(CI {holdout['blend']['w_star_ci95']}, tier={holdout['blend']['tier']})",
        flush=True,
    )


if __name__ == "__main__":
    main()
