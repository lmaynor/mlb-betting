"""Clean Rerun (Iteration 1 post-RUL-20261128) for NBA Points & NBA Rebounds ONLY.

Enforces strict open-time as-of discipline on all timestamped feature sources
(official injury report <= open_upd_utc, else no-report state with inj_covered=0 and counts=0;
prior boxscore end = tip + 3h <= open_upd_utc), runs hard as-of assertions, logs the
injury report age-at-open distribution, reruns Fold 2 sequentially with explicit memory
release, computes Audits A1-A5 + full 7-layer recalibrated gate grid, and verifies
future-garble invariance. NHL families remain dead and excluded.
"""
from __future__ import annotations

import gc
import json
import subprocess
from pathlib import Path

import pandas as pd

from modeling.build1.audits import (
    audit_a1_intraday_leakage,
    audit_a2_calib_control,
    audit_a3_stratification,
    audit_a4_points_slope,
    audit_a5_rebounds_ece,
    compute_recalibrated_gate_grid,
)
from modeling.build1.datasets import SERIES_META, assemble_family_dataset, assert_open_asof_discipline
from modeling.build1.library_io import DEFAULT_CACHE_DIR, load_nba_outside_assets, manifest_sha256
from modeling.build1.models import (
    build_fold2_export_frame,
    grade_bet_rule,
    grade_close_predictions,
    run_future_garble_test,
)
from modeling.build1.models import fit_predict_walkforward_fold

OUT_DIR = Path("docs/analysis/modeling_build1")
CACHE_DIR = DEFAULT_CACHE_DIR
CLEAN_NBA_SERIES = ("nba/props/points", "nba/props/rebounds")


def git_head_sha() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def run_clean_rerun(out_dir: Path = OUT_DIR, cache_dir: Path = CACHE_DIR) -> dict:
    cov = json.loads((out_dir / "crosswalk_coverage.json").read_text(encoding="utf-8"))
    dedup = pd.read_csv(out_dir / "parent_book_dedup.csv")
    nba_xw = pd.read_csv(out_dir / "crosswalk_nba.csv")
    nba_gm = pd.read_csv(out_dir / "game_matches_nba.csv")

    manifests: dict[str, dict] = {}
    results: dict = {
        "manifest_sha256": manifest_sha256(),
        "code_sha_at_run": git_head_sha(),
        "excluded_families": ["nhl/props/shots", "nhl/props/assists"],
        "families": {},
    }

    for series in CLEAN_NBA_SERIES:
        meta = SERIES_META[series]
        slug = series.replace("/", "_")
        print(f"\n=== [Clean Rerun] Building dataset: {series} ===")
        ds_df, pushes_df, mf = assemble_family_dataset(
            series=series,
            dedup_table=dedup,
            crosswalk=nba_xw,
            game_matches=nba_gm,
            coverage_info=cov[series],
            cache_dir=cache_dir,
        )
        ds_df.to_parquet(cache_dir / f"joined_{slug}.parquet", index=False)
        pushes_df.to_parquet(cache_dir / f"pushes_{slug}.parquet", index=False)
        manifests[series] = mf
        del pushes_df
        gc.collect()

        asof_full = mf["open_asof_audit"]
        print(
            f"[AsOf Full] {series}: n={asof_full['n_rows']}, "
            f"inj_covered={asof_full['n_inj_covered']} ({asof_full['pct_inj_covered']}%), "
            f"inj_age_h(p05/p50/p95)={asof_full['inj_age_at_open_hours'].get('0.05')}/"
            f"{asof_full['inj_age_at_open_hours'].get('0.5')}/{asof_full['inj_age_at_open_hours'].get('0.95')}, "
            f"violations={asof_full['violations']}"
        )

        # Fold 2 (fit <= 2025-07-31, tune >= 2024-10-01, grade untouched 2025-08-01..2026-07-31)
        scored_f2, meta_f2 = fit_predict_walkforward_fold(
            ds_df,
            series=series,
            fit_end_date="2025-07-31",
            val_start_date="2024-10-01",
            grade_start_date="2025-08-01",
            grade_end_date="2026-07-31",
            fold_name="fold2_2025_26",
        )
        asof_eval = assert_open_asof_discipline(scored_f2, label=f"{series}:fold2_eval")
        print(
            f"[AsOf Eval] {series}: n={asof_eval['n_rows']}, "
            f"inj_covered={asof_eval['n_inj_covered']} ({asof_eval['pct_inj_covered']}%), "
            f"inj_age_h(p05/p50/p95)={asof_eval['inj_age_at_open_hours'].get('0.05')}/"
            f"{asof_eval['inj_age_at_open_hours'].get('0.5')}/{asof_eval['inj_age_at_open_hours'].get('0.95')}, "
            f"violations={asof_eval['violations']}"
        )

        scored_f2.to_parquet(cache_dir / f"preds_fold2_clean_{slug}.parquet", index=False)
        export_f2 = build_fold2_export_frame(scored_f2)
        export_path = out_dir / f"fold2_preds_clean_{slug}.parquet"
        export_f2.to_parquet(export_path, index=False)

        f2_grades = {m: grade_close_predictions(scored_f2, m) for m in ("p_open_ctrl", "p_calib", "p_glm", "p_lgb")}
        f2_bets = {f"{m}_1pp": grade_bet_rule(scored_f2, m, 0.01) for m in ("p_glm", "p_lgb", "p_calib")}
        f2_bets.update({f"{m}_2pp": grade_bet_rule(scored_f2, m, 0.02) for m in ("p_glm", "p_lgb", "p_calib")})

        a1 = audit_a1_intraday_leakage(export_f2)
        a2 = audit_a2_calib_control(export_f2)
        a3 = audit_a3_stratification(export_f2, dedup)
        a4 = audit_a4_points_slope(export_f2)
        a5 = audit_a5_rebounds_ece(export_f2)
        gates = compute_recalibrated_gate_grid(export_f2, a1, a2, a4, a5)

        passes_1_5_and_7 = bool(
            gates["layer_1_global_close_accuracy"]["pass"]
            and gates["layer_2_feature_value_add"]["pass"]
            and gates["layer_3_close_target_calibration"]["pass"]
            and gates["layer_4_primary_economic_clv"]["pass_post_a1_clean"]
            and gates["layer_5_control_attribution"]["pass"]
            and gates["layer_7_sample_and_fire_rate"]["pass_post_a1_clean"]
            and gates["pre_phase2_audit_a1_leakage_free"]["pass"]
        )

        del scored_f2, export_f2
        gc.collect()

        assets = load_nba_outside_assets(cache_dir=cache_dir)
        garble_res = run_future_garble_test(series, ds_df, assets, cache_dir, cutoff_date="2026-01-15")
        print(
            f"[Garble] {series}: leak={garble_res['leak']}, power_ok={garble_res['power_ok']}, "
            f"checked_before={garble_res['n_checked_before']}, changed_after={garble_res['n_changed_after']}"
        )
        print(
            f"[Gates] {series}: L1={gates['layer_1_global_close_accuracy']['pass']}, "
            f"L2={gates['layer_2_feature_value_add']['pass']}, "
            f"L3={gates['layer_3_close_target_calibration']['pass']}, "
            f"L4={gates['layer_4_primary_economic_clv']['pass_post_a1_clean']}, "
            f"L5={gates['layer_5_control_attribution']['pass']}, "
            f"L6={gates['layer_6_outcome_consistency']['pass']}, "
            f"L7={gates['layer_7_sample_and_fire_rate']['pass_post_a1_clean']}, "
            f"A1={gates['pre_phase2_audit_a1_leakage_free']['pass']} | "
            f"passes_1_5_7={passes_1_5_and_7}, overall_eligible={gates['overall_phase2_eligible']}"
        )

        results["families"][series] = {
            "manifest": mf,
            "asof_eval_audit": asof_eval,
            "fold2_meta": meta_f2,
            "fold2_grades": f2_grades,
            "fold2_bets": f2_bets,
            "A1_intraday_timestamp_leakage": a1,
            "A2_calibration_only_control": a2,
            "A3_stratification": a3,
            "A4_benchmark_relative_outcome_slope": a4,
            "A5_ece_benchmark": a5,
            "recalibrated_gate_grid": gates,
            "passes_gates_1_5_and_7": passes_1_5_and_7,
            "garble_test": garble_res,
        }
        del ds_df, assets
        gc.collect()

    (out_dir / "dataset_manifest_clean.json").write_text(json.dumps(manifests, indent=2) + "\n", encoding="utf-8")
    (out_dir / "clean_rerun_results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return results


if __name__ == "__main__":
    run_clean_rerun()
