"""End-to-end runner for Modeling Build 1 Phase 1 (Deliverables 1 through 6 + checkpoints)."""
from __future__ import annotations

import gc
import json
import subprocess
from pathlib import Path

import pandas as pd

from modeling.build1.book_dedup import run_book_dedup
from modeling.build1.crosswalks import run_crosswalks
from modeling.build1.datasets import SERIES_META, assemble_family_dataset
from modeling.build1.library_io import (
    BUILD1_SERIES,
    DEFAULT_CACHE_DIR,
    load_nba_outside_assets,
    load_nhl_outside_assets,
    manifest_sha256,
)
from modeling.build1.models import (
    build_fold2_export_frame,
    evaluate_family_verdict,
    fit_predict_walkforward_fold,
    grade_bet_rule,
    grade_close_predictions,
    run_future_garble_test,
)
from modeling.build1.schema_audit import run_schema_audit

OUT_DIR = Path("docs/analysis/modeling_build1")
CACHE_DIR = DEFAULT_CACHE_DIR


def git_head_sha() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def step_1_to_3(out_dir: Path = OUT_DIR, cache_dir: Path = CACHE_DIR) -> dict:
    """Ensure Deliverables 1-3 checkpoints exist on disk."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if not (out_dir / "schema_audit.json").exists():
        run_schema_audit(out_path=out_dir / "schema_audit.json", cache_dir=cache_dir)
    if not (out_dir / "parent_book_dedup.csv").exists():
        run_book_dedup(out_dir=out_dir, cache_dir=cache_dir)
    if not (out_dir / "crosswalk_coverage.json").exists():
        run_crosswalks(out_dir=out_dir, cache_dir=cache_dir)
    return json.loads((out_dir / "crosswalk_coverage.json").read_text(encoding="utf-8"))


def step_4_build_datasets(out_dir: Path = OUT_DIR, cache_dir: Path = CACHE_DIR) -> dict:
    """Deliverable 4: Build and checkpoint joined datasets + manifest before modeling."""
    cov = step_1_to_3(out_dir, cache_dir)
    dedup = pd.read_csv(out_dir / "parent_book_dedup.csv")
    nba_xw = pd.read_csv(out_dir / "crosswalk_nba.csv")
    nhl_xw = pd.read_csv(out_dir / "crosswalk_nhl.csv")
    nba_gm = pd.read_csv(out_dir / "game_matches_nba.csv")
    nhl_gm = pd.read_csv(out_dir / "game_matches_nhl.csv")

    manifests = {}
    for series in BUILD1_SERIES:
        meta = SERIES_META[series]
        xw = nba_xw if meta["sport"] == "NBA" else nhl_xw
        gm = nba_gm if meta["sport"] == "NBA" else nhl_gm
        ds_df, pushes_df, mf = assemble_family_dataset(
            series=series,
            dedup_table=dedup,
            crosswalk=xw,
            game_matches=gm,
            coverage_info=cov[series],
            cache_dir=cache_dir,
        )
        slug = series.replace("/", "_")
        ds_df.to_parquet(cache_dir / f"joined_{slug}.parquet", index=False)
        pushes_df.to_parquet(cache_dir / f"pushes_{slug}.parquet", index=False)
        manifests[series] = mf
        print(f"[Dataset] {series}: graded={mf['n_non_push_graded']}, eval_depth={mf['n_eval_depth_non_push']}, pushes={mf['n_pushes_excluded']}, dnp={mf['n_dnp_voided']}")
        del ds_df, pushes_df
        gc.collect()

    (out_dir / "dataset_manifest.json").write_text(json.dumps(manifests, indent=2) + "\n", encoding="utf-8")
    return manifests


def verify_reproduced_fold_results(
    new_results: dict,
    frozen_results: dict,
    tol: float = 1e-4,
) -> list[str]:
    """Compare refit headline metrics against frozen fold_results.json; return list of discrepancies."""
    diffs: list[str] = []
    for series, fr_fam in frozen_results.get("families", {}).items():
        nw_fam = new_results.get("families", {}).get(series)
        if nw_fam is None:
            diffs.append(f"{series}: missing from new results")
            continue
        for fold_key in ("fold2_grades", "fold3_grades"):
            for mdl in ("p_open_ctrl", "p_calib", "p_glm", "p_lgb"):
                f_m = fr_fam[fold_key][mdl]
                n_m = nw_fam[fold_key][mdl]
                for k in ("n", "G"):
                    if f_m[k] != n_m[k]:
                        diffs.append(f"{series}.{fold_key}.{mdl}.{k}: {n_m[k]} != {f_m[k]}")
                for k in ("ce_model", "ce_open", "ce_calib"):
                    if abs(float(n_m[k]) - float(f_m[k])) > tol:
                        diffs.append(f"{series}.{fold_key}.{mdl}.{k}: {n_m[k]} != {f_m[k]}")
                for grp in ("gain_vs_open", "gain_vs_calib", "cal_vs_outcome", "cal_vs_close"):
                    for subk in ("mean", "z", "slope", "ece"):
                        if subk in f_m[grp]:
                            fv = float(f_m[grp][subk])
                            nv = float(n_m[grp][subk])
                            if not (pd.isna(fv) and pd.isna(nv)) and abs(nv - fv) > tol:
                                diffs.append(f"{series}.{fold_key}.{mdl}.{grp}.{subk}: {nv} != {fv}")
        for bet_key, f_b in fr_fam.get("fold2_bets", {}).items():
            n_b = nw_fam["fold2_bets"][bet_key]
            if f_b.get("n_bets") != n_b.get("n_bets"):
                diffs.append(f"{series}.fold2_bets.{bet_key}.n_bets: {n_b.get('n_bets')} != {f_b.get('n_bets')}")
            for grp in ("mean_prob_clv_pp", "mean_ev_at_close_pct", "roi_pct"):
                if grp in f_b:
                    fv = float(f_b[grp]["mean"])
                    nv = float(n_b[grp]["mean"])
                    if not (pd.isna(fv) and pd.isna(nv)) and abs(nv - fv) > tol:
                        diffs.append(f"{series}.fold2_bets.{bet_key}.{grp}: {nv} != {fv}")
        fg = fr_fam.get("garble_test", {})
        ng = nw_fam.get("garble_test", {})
        for k in ("leak", "power_ok", "n_checked_before", "n_changed_after"):
            if fg.get(k) != ng.get(k):
                diffs.append(f"{series}.garble_test.{k}: {ng.get(k)} != {fg.get(k)}")
    return diffs


def step_5_6_modeling(out_dir: Path = OUT_DIR, cache_dir: Path = CACHE_DIR) -> dict:
    """Deliverables 5 & 6: Walk-forward Fold 2 + Fold 3 lockbox, controls, garble test, bet grading, Fold 2 export."""
    manifests = json.loads((out_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
    frozen_path = out_dir / "fold_results.json"
    frozen_results = json.loads(frozen_path.read_text(encoding="utf-8")) if frozen_path.exists() else None
    results = {
        "manifest_sha256": manifest_sha256(),
        "code_sha_at_run": git_head_sha(),
        "families": {},
    }

    for series in BUILD1_SERIES:
        slug = series.replace("/", "_")
        df = pd.read_parquet(cache_dir / f"joined_{slug}.parquet")
        mf = manifests[series]
        print(f"\n=== Modeling {series} (rows={len(df)}) ===")

        # Fold 2 (Primary Historical OOS): fit <= 2025-07-31 (tune on val >= 2024-10-01), grade 2025-08-01..2026-07-31
        val_start_f2 = "2024-10-01"
        scored_f2, meta_f2 = fit_predict_walkforward_fold(
            df,
            series=series,
            fit_end_date="2025-07-31",
            val_start_date=val_start_f2,
            grade_start_date="2025-08-01",
            grade_end_date="2026-07-31",
            fold_name="fold2_2025_26",
        )
        scored_f2.to_parquet(cache_dir / f"preds_fold2_{slug}.parquet", index=False)
        export_f2 = build_fold2_export_frame(scored_f2)
        export_path = out_dir / f"fold2_preds_{slug}.parquet"
        export_f2.to_parquet(export_path, index=False)
        print(f"[Export] {series}: wrote {len(export_f2)} Fold 2 eval rows to {export_path}")
        del export_f2

        # Fold 3 (Untouched Lockbox): fit <= 2026-11-15 (tune on >= 2026-02-01), grade 2026-11-16..2026-11-26
        scored_f3, meta_f3 = fit_predict_walkforward_fold(
            df,
            series=series,
            fit_end_date="2026-11-15",
            val_start_date="2026-02-01",
            grade_start_date="2026-11-16",
            grade_end_date="2026-11-26",
            fold_name="fold3_lockbox",
        )
        scored_f3.to_parquet(cache_dir / f"preds_fold3_{slug}.parquet", index=False)

        # Grade models and controls on identical rows
        f2_grades = {m: grade_close_predictions(scored_f2, m) for m in ("p_open_ctrl", "p_calib", "p_glm", "p_lgb")}
        f3_grades = {m: grade_close_predictions(scored_f3, m) for m in ("p_open_ctrl", "p_calib", "p_glm", "p_lgb")}

        f2_bets = {
            f"{m}_1pp": grade_bet_rule(scored_f2, m, 0.01)
            for m in ("p_glm", "p_lgb", "p_calib")
        }
        f2_bets.update({
            f"{m}_2pp": grade_bet_rule(scored_f2, m, 0.02)
            for m in ("p_glm", "p_lgb", "p_calib")
        })
        f3_bets = {
            f"{m}_1pp": grade_bet_rule(scored_f3, m, 0.01)
            for m in ("p_glm", "p_lgb", "p_calib")
        }
        f3_bets.update({
            f"{m}_2pp": grade_bet_rule(scored_f3, m, 0.02)
            for m in ("p_glm", "p_lgb", "p_calib")
        })

        verdict = evaluate_family_verdict(
            f2_grades["p_glm"],
            f2_grades["p_lgb"],
            f2_bets["p_glm_1pp"],
            f3_grades["p_glm"],
            fold2_bet1_lgb=f2_bets["p_lgb_1pp"],
            fold3_lgb=f3_grades["p_lgb"],
        )

        del scored_f2, scored_f3
        gc.collect()

        # Future-garble leakage test on Fold 2 with cutoff 2026-01-15 (load & release assets per family)
        if SERIES_META[series]["sport"] == "NBA":
            assets = load_nba_outside_assets(cache_dir=cache_dir)
        else:
            assets = load_nhl_outside_assets(cache_dir=cache_dir)

        garble_res = run_future_garble_test(series, df, assets, cache_dir, cutoff_date="2026-01-15")
        print(f"[Garble] {series}: leak={garble_res['leak']}, power_ok={garble_res['power_ok']}, checked_before={garble_res['n_checked_before']}, changed_after={garble_res['n_changed_after']}")
        print(f"[Verdict] {series}: {verdict['verdict']} (ship={verdict['shipped_model']}, kills={verdict['kill_reasons']})")

        results["families"][series] = {
            "manifest": mf,
            "fold2_meta": meta_f2,
            "fold2_grades": f2_grades,
            "fold2_bets": f2_bets,
            "fold3_meta": meta_f3,
            "fold3_grades": f3_grades,
            "fold3_bets": f3_bets,
            "verdict": verdict,
            "garble_test": garble_res,
        }
        del df, assets
        gc.collect()

    if frozen_results is not None:
        diffs = verify_reproduced_fold_results(results, frozen_results)
        if diffs:
            raise RuntimeError("FROZEN_REPRO_MISMATCH:\n" + "\n".join(diffs[:30]))
        print("[Verify] Reproduced frozen fold_results.json headline numbers within tolerance.")

    (out_dir / "fold_results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return results


if __name__ == "__main__":
    step_4_build_datasets()
    step_5_6_modeling()
