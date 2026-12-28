"""Pre-registered inner-validation tuning and single-shot Fold 2 evaluator for Modeling Build 1 improvements.

Strict anti-overfit & open-as-of rules:
  1. Reproduce the frozen Rebounds clean verdict control first (`clean_rerun_results.json`).
  2. All tuning, feature windows, stale-open guard thresholds, line-move pairing settings,
     outcome conjunction viability, hierarchical shrinkage strengths, and Rebounds hardening
     thresholds are decided SOLELY on train + inner validation (`<= 2025-07-31`).
  3. Any change that fails to improve inner validation (`<= 2025-07-31`) is recorded as FAIL
     and NEVER evaluated on Fold 2 (`2025-08-01..2026-07-31`).
  4. Fold 2 is read ONCE per family per surviving rule at the end with the full RUL-20261128
     7-layer gate grid and side-by-side same-line + line-move open-line CLV metrics.
  5. Original verdicts (`clean_rerun_results.json`, `sweep_results.json`, `fold_results.json`)
     are never modified.
"""
from __future__ import annotations

import argparse
import gc
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from modeling.build1.audits import (
    _score_subset_bets,
    audit_a1_intraday_leakage,
    audit_a2_calib_control,
    audit_a3_stratification,
    audit_a4_points_slope,
    audit_a5_rebounds_ece,
    compute_recalibrated_gate_grid,
)
from modeling.build1.consensus_open import (
    OPEN_CONSENSUS_FEATURES,
    OPEN_CONSENSUS_WINDOWS,
    STALE_GUARD_TAUS,
    stale_open_guard_stats,
)
from modeling.build1.datasets import CLIP, assert_open_asof_discipline
from modeling.build1.library_io import DEFAULT_CACHE_DIR, manifest_sha256
from modeling.build1.line_move_pairs import (
    LINE_MOVE_MIN_BOOKS_GRID,
    LINE_MOVE_TRAIN_SCOPE_GRID,
    build_line_move_train_mask,
    grade_line_move_price_clv,
    pair_counts_summary,
    score_same_line_side_by_side,
)
from modeling.build1.models import (
    GLM_GRID,
    HALF_LIFE_GRID,
    LGB_ROUNDS_GRID,
    NBA_OUTSIDE_FEATURES,
    SHARED_OPEN_FEATURES,
    DesignPreprocessor,
    WeightedOffsetGLM,
    _add_open_kind_flags,
    _fit_calibration_only,
    _fit_lgb_model,
    _predict_lgb,
    assert_strictly_chronological,
    attach_close_target,
    build_fold2_export_frame,
    clustered_student_t,
    compute_sample_weights,
    cross_entropy_vec,
    fit_line_shift_scale,
    fit_predict_walkforward_fold,
    grade_bet_rule,
    grade_close_predictions,
)
from modeling.build1.nba_dataset_builder import (
    NBA_IMPROVEMENT_SERIES,
    select_open_consensus_window,
)
from modeling.build1.outcome_conjunction import (
    MOD02_CONJUNCTION_MIN_EDGE,
    OpenAsofOutcomeEngine,
    conjunction_availability,
    grade_conjunction_rule,
)
from modeling.build1.rebounds_hardening import (
    grade_side_aware_rule,
    select_rebounds_hardening_inner,
)
from modeling.build1.shrinkage_interactions import (
    INTERACTION_FEATURES,
    SHRINKAGE_GRID,
    HierarchicalOffsetGLM,
    add_predeclared_interactions,
)
from modeling.build1.sweep_panels import grade_and_gate_fold

OUT_DIR = Path("docs/analysis/modeling_build1")
IMP_CACHE_DIR = Path("/home/hatch/workspace/beezy/modeling-build1-cache")
RESULTS_JSON_PATH = OUT_DIR / "improvement_results.json"

FIT_END_DATE = "2025-07-31"
VAL_START_DATE = "2024-10-01"
FOLD2_START_DATE = "2025-08-01"
FOLD2_END_DATE = "2026-07-31"


def git_head_sha() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def _assert_conjunction_asof(df_in: pd.DataFrame, out_sc: pd.DataFrame, label: str) -> None:
    """Assert per-row open-as-of discipline on conjunction outcome inputs."""
    assert_open_asof_discipline(df_in, label=label)
    if len(df_in) == 0 or "outcome_max_pb_ns" not in out_sc.columns:
        return
    op_ns = pd.to_datetime(df_in["open_upd_utc"], utc=True, errors="coerce").astype("int64").to_numpy()
    pb_ns = out_sc["outcome_max_pb_ns"].to_numpy(dtype="int64")
    valid = pb_ns >= 0
    viol = int((valid & (pb_ns > op_ns)).sum())
    if viol > 0:
        raise AssertionError(f"CONJUNCTION_ASOF_VIOLATION ({label}): {viol} rows have outcome_max_pb_ns > open_upd_utc")


def _inner_splits(
    df: pd.DataFrame,
    fit_end_date: str = FIT_END_DATE,
    val_start_date: str = VAL_START_DATE,
    min_val_inner: int = 50,
    label: str = "inner_split",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return strictly prepared (train_full, tr_inner, va_inner) <= fit_end_date."""
    d = _add_open_kind_flags(df)
    dates = d["date"].astype(str).str[:10]
    train_full = d[(dates <= fit_end_date) & d["passes_train_depth"]].copy()
    tr_inner = train_full[dates.loc[train_full.index] < val_start_date].copy()
    va_inner = train_full[
        (dates.loc[train_full.index] >= val_start_date) & train_full["passes_eval_depth"]
    ].copy()
    if len(va_inner) < min_val_inner:
        va_inner = train_full[dates.loc[train_full.index] >= val_start_date].copy()
    assert_strictly_chronological(tr_inner, va_inner, label)
    assert_open_asof_discipline(tr_inner, label=f"{label}:tr_inner")
    assert_open_asof_discipline(va_inner, label=f"{label}:va_inner")
    return train_full, tr_inner, va_inner


def _eval_preds_on_inner(
    va_inner: pd.DataFrame,
    p_va: np.ndarray,
    y_va_base: np.ndarray,
) -> dict:
    """Compute leak-free inner validation metrics against y_open, same-line close, and base close target."""
    y_bin = va_inner["y_open"].to_numpy(dtype=float)
    same = va_inner["is_same_line"].to_numpy(dtype=bool)
    p_modal = np.clip(va_inner["p_close_modal"].to_numpy(dtype=float), *CLIP)

    ll_base_target = float(np.mean(cross_entropy_vec(y_va_base, p_va)))
    ll_y = float(np.mean(cross_entropy_vec(y_bin, p_va)))
    ll_same = float(np.mean(cross_entropy_vec(p_modal[same], p_va[same]))) if int(same.sum()) > 0 else float("nan")

    sc = va_inner.copy()
    sc["p_close_target"] = y_va_base
    sc["p_glm"] = p_va
    bm = grade_bet_rule(sc, "p_glm", threshold=0.01, max_edge=0.08, include_line_move_at_open=True)
    return {
        "val_ce_base_target": ll_base_target,
        "val_y_ll": ll_y,
        "val_same_ll": ll_same,
        "n_same_val": int(same.sum()),
        "bet_1pp": {
            "n_bets": int(bm.get("n_bets", 0)),
            "ev_pct": (bm.get("mean_ev_at_close_pct") or {}).get("mean"),
            "prob_clv_pp": (bm.get("mean_prob_clv_pp") or {}).get("mean"),
            "roi_pct": (bm.get("roi_pct") or {}).get("mean"),
        },
    }


def _tune_glm_inner(
    tr_inner: pd.DataFrame,
    va_inner: pd.DataFrame,
    feat_cols: list[str],
    y_va_base: np.ndarray,
    train_scope: str = "all",
    min_n_close_at_open: int = 3,
    use_shrinkage: bool = False,
    lam_p: float | None = None,
    lam_pb: float | None = None,
    glm_grid: tuple[tuple[float, float], ...] = GLM_GRID,
    fit_lgb: bool = False,
) -> dict:
    """Tune offset GLM (or HierarchicalOffsetGLM) strictly on tr_inner -> va_inner."""
    tr_mask = build_line_move_train_mask(tr_inner, train_scope)
    tr_fit = tr_inner.loc[tr_mask].copy()
    beta_in = fit_line_shift_scale(tr_fit)
    y_tr_in = attach_close_target(tr_fit, beta_in, min_n_close_at_open=min_n_close_at_open).to_numpy(dtype=float)

    prep = DesignPreprocessor.fit(tr_fit, feat_cols)
    off_tr = tr_fit["z_open"].to_numpy(dtype=float)
    off_va = va_inner["z_open"].to_numpy(dtype=float)
    val_ref = str(tr_fit["date"].max())

    if not use_shrinkage:
        X_tr_glm, is_bk = prep.transform_glm(tr_fit)
        X_va_glm, _ = prep.transform_glm(va_inner)

    best = {"val_ce": float("inf")}
    for hl in HALF_LIFE_GRID:
        w_in = compute_sample_weights(tr_fit, val_ref, hl)
        for lam_m, lam_b in glm_grid:
            if use_shrinkage:
                mdl = HierarchicalOffsetGLM(
                    prep, lam_main=lam_m, lam_book=lam_b, lam_player=lam_p, lam_pb=lam_pb
                ).fit(tr_fit, y_tr_in, w_in)
                p_va = mdl.predict(va_inner)
            else:
                pen = np.where(is_bk, lam_b, lam_m)
                mdl = WeightedOffsetGLM(pen).fit(X_tr_glm, y_tr_in, off_tr, w_in)
                p_va = mdl.predict(X_va_glm, off_va)

            stats = _eval_preds_on_inner(va_inner, p_va, y_va_base)
            # Use target CE when min_n==3 & all rows, else compare directly on y_ll + same_ll
            score_ce = stats["val_ce_base_target"]
            if score_ce < best["val_ce"]:
                best = {
                    "val_ce": score_ce,
                    "hp": {
                        "half_life": float(hl),
                        "lam_main": float(lam_m),
                        "lam_book": float(lam_b),
                        "lam_player": None if lam_p is None else float(lam_p),
                        "lam_pb": None if lam_pb is None else float(lam_pb),
                    },
                    "p_va": p_va,
                    "metrics": stats,
                }

    if fit_lgb:
        X_tr_lgb, mono = prep.transform_lgb(tr_fit)
        X_va_lgb, _ = prep.transform_lgb(va_inner)
        best_lgb = {"val_ce": float("inf")}
        for hl in HALF_LIFE_GRID:
            w_in = compute_sample_weights(tr_fit, val_ref, hl)
            for n_rnd in LGB_ROUNDS_GRID:
                bst = _fit_lgb_model(X_tr_lgb, y_tr_in, off_tr, w_in, mono, n_rnd)
                p_va_l = _predict_lgb(bst, X_va_lgb, off_va)
                ce_l = float(np.mean(cross_entropy_vec(y_va_base, p_va_l)))
                if ce_l < best_lgb["val_ce"]:
                    best_lgb = {
                        "val_ce": ce_l,
                        "hp": {"half_life": float(hl), "num_boost_round": int(n_rnd)},
                        "p_va": p_va_l,
                    }
        best["lgb"] = best_lgb
    return best


def reproduce_frozen_rebounds_control(out_dir: Path = OUT_DIR, cache_dir: Path = DEFAULT_CACHE_DIR) -> dict:
    """Reproduce frozen clean Rebounds verdict using the unchanged Phase 1 pipeline."""
    clean_json = json.loads((out_dir / "clean_rerun_results.json").read_text(encoding="utf-8"))
    frozen = clean_json["families"]["nba/props/rebounds"]
    dedup = pd.read_csv(out_dir / "parent_book_dedup.csv")
    reb_df = pd.read_parquet(cache_dir / "joined_nba_props_rebounds.parquet")

    scored_f2, meta_f2 = fit_predict_walkforward_fold(
        reb_df,
        series="nba/props/rebounds",
        fit_end_date=FIT_END_DATE,
        val_start_date=VAL_START_DATE,
        grade_start_date=FOLD2_START_DATE,
        grade_end_date=FOLD2_END_DATE,
        fold_name="fold2_2025_26",
    )
    graded = grade_and_gate_fold(scored_f2, dedup, max_edge=0.08)
    gates = graded["recalibrated_gate_grid"]
    g_ctrl = {
        "n_eval": int(meta_f2["n_grade_eval"]),
        "delta_ll_open": gates["layer_1_global_close_accuracy"]["delta_ll_open"],
        "delta_ll_calib": gates["layer_2_feature_value_add"]["delta_ll_calib"],
        "slope_close": gates["layer_3_close_target_calibration"]["slope_close"],
        "n_bets_1pp": gates["layer_7_sample_and_fire_rate"]["raw_n_bets"],
        "ev_1pp": gates["layer_4_primary_economic_clv"]["raw_ev_at_close_pct"],
        "roi_1pp": graded["fold2_bets"]["p_glm_1pp"]["roi_pct"]["mean"],
        "overall_pass": gates["overall_phase2_eligible"],
    }
    f_gates = frozen["recalibrated_gate_grid"]
    f_ctrl = {
        "n_eval": int(frozen["fold2_meta"]["n_grade_eval"]),
        "delta_ll_open": f_gates["layer_1_global_close_accuracy"]["delta_ll_open"],
        "delta_ll_calib": f_gates["layer_2_feature_value_add"]["delta_ll_calib"],
        "slope_close": f_gates["layer_3_close_target_calibration"]["slope_close"],
        "n_bets_1pp": f_gates["layer_7_sample_and_fire_rate"]["raw_n_bets"],
        "ev_1pp": f_gates["layer_4_primary_economic_clv"]["raw_ev_at_close_pct"],
        "roi_1pp": round(frozen["fold2_bets"]["p_glm_1pp"]["roi_pct"]["mean"], 3)
        if frozen["fold2_bets"]["p_glm_1pp"]["roi_pct"]["mean"] is not None
        else None,
        "overall_pass": f_gates["overall_phase2_eligible"],
    }
    matched = (
        g_ctrl["n_eval"] == f_ctrl["n_eval"]
        and g_ctrl["n_bets_1pp"] == f_ctrl["n_bets_1pp"]
        and abs(g_ctrl["delta_ll_open"] - f_ctrl["delta_ll_open"]) <= 1e-6
        and abs(g_ctrl["ev_1pp"] - f_ctrl["ev_1pp"]) <= 0.05
        and g_ctrl["overall_pass"] == f_ctrl["overall_pass"]
    )
    if not matched:
        raise AssertionError(f"CONTROL_REPRODUCTION_MISMATCH: got {g_ctrl} vs frozen {f_ctrl}")
    return {"reproduced": g_ctrl, "frozen": f_ctrl, "exact_match": matched}


def _run_inner_selection_for_series(
    series: str,
    df_raw: pd.DataFrame,
    engine: OpenAsofOutcomeEngine,
) -> tuple[dict, pd.DataFrame]:
    """Run all Change A-E selections strictly on `<= 2025-07-31` and return frozen inner plan."""
    base_feats = SHARED_OPEN_FEATURES + NBA_OUTSIDE_FEATURES
    df_w60 = add_predeclared_interactions(select_open_consensus_window(df_raw, 60))
    train_full, tr_inner, va_inner = _inner_splits(df_w60, label=f"{series}:w60")

    # Canonical fixed evaluation target on va_inner (strictly training-derived beta_in)
    beta_in_base = fit_line_shift_scale(tr_inner)
    y_va_base = attach_close_target(va_inner, beta_in_base, min_n_close_at_open=3).to_numpy(dtype=float)

    # 0. BASELINE inner val
    base_tune = _tune_glm_inner(
        tr_inner, va_inner, base_feats, y_va_base, train_scope="all", min_n_close_at_open=3, fit_lgb=True
    )
    base_ce = float(base_tune["val_ce"])
    base_y_ll = float(base_tune["metrics"]["val_y_ll"])
    base_same_ll = float(base_tune["metrics"]["val_same_ll"])
    base_ev = base_tune["metrics"]["bet_1pp"]["ev_pct"]

    # 1. CHANGE A: consensus window W in {15, 30, 60} + stale-open guard tau
    win_results = {}
    best_w = 60
    best_a_tune = None
    best_a_ce = float("inf")
    for w in OPEN_CONSENSUS_WINDOWS:
        df_w = add_predeclared_interactions(select_open_consensus_window(df_raw, int(w)))
        _, tr_w, va_w = _inner_splits(df_w, label=f"{series}:w{w}")
        res_w = _tune_glm_inner(
            tr_w, va_w, base_feats + OPEN_CONSENSUS_FEATURES, y_va_base,
            train_scope="all", min_n_close_at_open=3, fit_lgb=False,
        )
        win_results[f"W{w}"] = {
            "val_ce": round(float(res_w["val_ce"]), 6),
            "delta_ce_vs_base": round(float(res_w["val_ce"]) - base_ce, 6),
            "val_y_ll": round(float(res_w["metrics"]["val_y_ll"]), 6),
            "hp": res_w["hp"],
        }
        if res_w["val_ce"] < best_a_ce:
            best_a_ce = float(res_w["val_ce"])
            best_w = int(w)
            best_a_tune = res_w

    pass_a_feat = bool(best_a_ce < base_ce - 1e-6)

    # Guard test on best_w features (evaluated on va_inner predictions of base vs +A)
    df_best_w = add_predeclared_interactions(select_open_consensus_window(df_raw, best_w))
    _, _, va_bw = _inner_splits(df_best_w, label=f"{series}:w{best_w}")
    va_bw = va_bw.copy()
    va_bw["p_close_target"] = y_va_base
    va_bw["p_eval_a"] = best_a_tune["p_va"] if pass_a_feat else base_tune["p_va"]
    base_g_bm = grade_bet_rule(va_bw, "p_eval_a", 0.01, max_edge=0.08, include_line_move_at_open=True)
    base_g_ev = (base_g_bm.get("mean_ev_at_close_pct") or {}).get("mean")
    guard_grid = {}
    best_tau = None
    best_tau_ev = base_g_ev if base_g_ev is not None else -999.0
    for tau in STALE_GUARD_TAUS:
        keep_m, stale_m = stale_open_guard_stats(va_bw, "p_eval_a", threshold=0.01, max_edge=0.08, off_cons_tau=tau)
        n_drop = int(stale_m.sum())
        if int(keep_m.sum()) > 0:
            bm_g = grade_bet_rule(va_bw.loc[keep_m].copy(), "p_eval_a", threshold=-1.0, max_edge=None, include_line_move_at_open=True)
            ev_g = (bm_g.get("mean_ev_at_close_pct") or {}).get("mean")
        else:
            ev_g = None
        guard_grid[f"tau_{tau:.2f}"] = {
            "n_dropped_stale": n_drop,
            "n_kept": int(keep_m.sum()),
            "ev_pct": ev_g,
        }
        if n_drop >= 1 and ev_g is not None and base_g_ev is not None and ev_g > best_tau_ev + 0.05:
            best_tau_ev = float(ev_g)
            best_tau = float(tau)

    pass_a = bool(pass_a_feat or best_tau is not None)

    # 2. CHANGE B: line-move open-line pairing & training subset on inner val (judged strictly on val_y_ll + val_same_ll!)
    pair_counts_train = pair_counts_summary(train_full)
    b_grid = {}
    best_b = None
    best_b_key = (float("inf"), float("inf"))
    for min_n in LINE_MOVE_MIN_BOOKS_GRID:
        for scope in LINE_MOVE_TRAIN_SCOPE_GRID:
            if min_n == 3 and scope == "all":
                res_b = base_tune
            else:
                res_b = _tune_glm_inner(
                    tr_inner, va_inner, base_feats, y_va_base,
                    train_scope=scope, min_n_close_at_open=int(min_n), fit_lgb=False,
                )
            yll = float(res_b["metrics"]["val_y_ll"])
            sll = float(res_b["metrics"]["val_same_ll"])
            tag = f"min{min_n}_{scope}"
            b_grid[tag] = {
                "min_n_close_at_open": int(min_n),
                "train_scope": scope,
                "val_y_ll": round(yll, 6),
                "delta_y_ll_vs_base": round(yll - base_y_ll, 6),
                "val_same_ll": round(sll, 6),
                "delta_same_ll_vs_base": round(sll - base_same_ll, 6),
                "bet_1pp": res_b["metrics"]["bet_1pp"],
                "hp": res_b["hp"],
            }
            if not (min_n == 3 and scope == "all"):
                # Require simultaneous non-degradation on same_line close LL AND improvement on realized y_open LL (or strong same_ll improvement without y_ll loss)
                improves = (yll < base_y_ll - 1e-6 and sll <= base_same_ll + 2e-6) or (
                    sll < base_same_ll - 2e-6 and yll <= base_y_ll + 1e-6
                )
                if improves:
                    score_key = (yll - base_y_ll) + (sll - base_same_ll)
                    if (score_key, yll) < best_b_key:
                        best_b_key = (score_key, yll)
                        best_b = {
                            "tag": tag,
                            "min_n_close_at_open": int(min_n),
                            "train_scope": scope,
                            "tune": res_b,
                        }
    pass_b = best_b is not None

    # 3. CHANGE C: Open-as-of served outcome model conjunction on inner val (`<= 2025-07-31`)
    avail_c, reason_c, mod02_c = conjunction_availability(series)
    va_c_in = va_inner.copy()
    va_c_in["p_close_target"] = y_va_base
    va_c_in["p_glm"] = base_tune["p_va"]
    out_sc = engine.score_frame(va_c_in, series)
    _assert_conjunction_asof(va_c_in, out_sc, label=f"{series}:inner_val:conj")
    for col in out_sc.columns:
        va_c_in[col] = out_sc[col].to_numpy()
    conj_blend_res = grade_conjunction_rule(
        va_c_in, close_col="p_glm", close_threshold=0.01, max_edge=0.08,
        outcome_col="p_outcome_blend", outcome_min_edge=MOD02_CONJUNCTION_MIN_EDGE,
    )
    conj_raw_diag = grade_conjunction_rule(
        va_c_in, close_col="p_glm", close_threshold=0.01, max_edge=0.08,
        outcome_col="p_outcome_model", outcome_min_edge=MOD02_CONJUNCTION_MIN_EDGE,
    )
    n_conj_in = int(conj_blend_res.get("n_conj_fires", 0))
    ev_conj_in = (conj_blend_res.get("bet_metrics", {}).get("mean_ev_at_close_pct") or {}).get("mean")
    pass_c = bool(
        avail_c
        and n_conj_in >= 5
        and ev_conj_in is not None
        and (base_ev is None or ev_conj_in > base_ev)
    )
    change_c_info = {
        "available": avail_c,
        "reason": reason_c,
        "mod02_blend_c": mod02_c,
        "inner_val_n_rows": int(len(va_c_in)),
        "inner_val_n_outcome_scored": int(conj_blend_res.get("n_outcome_scored", 0)),
        "inner_val_n_close_fires": int(conj_blend_res.get("n_close_fires", 0)),
        "inner_val_blend_conj_fires": n_conj_in,
        "inner_val_blend_ev_pct": ev_conj_in,
        "inner_val_raw_model_diagnostic": {
            "n_conj_fires": int(conj_raw_diag.get("n_conj_fires", 0)),
            "ev_pct": (conj_raw_diag.get("bet_metrics", {}).get("mean_ev_at_close_pct") or {}).get("mean"),
            "roi_pct": (conj_raw_diag.get("bet_metrics", {}).get("roi_pct") or {}).get("mean"),
        },
        "pass_inner_val": pass_c,
    }

    # 4. CHANGE D: Hierarchical shrinkage & pre-declared interactions on inner val
    df_d = df_best_w if pass_a_feat else df_w60
    _, tr_d, va_d = _inner_splits(df_d, label=f"{series}:change_d")
    d_grid = {}
    best_d = None
    best_d_ce = float("inf")

    # D1: Interactions only
    res_int = _tune_glm_inner(tr_d, va_d, base_feats + INTERACTION_FEATURES, y_va_base, fit_lgb=False)
    d_grid["interactions_only"] = {
        "val_ce": round(float(res_int["val_ce"]), 6),
        "delta_ce_vs_base": round(float(res_int["val_ce"]) - base_ce, 6),
        "hp": res_int["hp"],
    }
    if res_int["val_ce"] < best_d_ce:
        best_d_ce = float(res_int["val_ce"])
        best_d = {"tag": "interactions_only", "use_int": True, "use_shrinkage": False, "tune": res_int}

    # D2: Shrinkage alone & Shrinkage + Interactions over SHRINKAGE_GRID
    d_glm_subset = ((100.0, 300.0), (300.0, 1000.0))
    for use_int in (False, True):
        f_cols_d = base_feats + (INTERACTION_FEATURES if use_int else [])
        for lp, lpb in SHRINKAGE_GRID:
            tag = f"{'both' if use_int else 'shrink'}_p{int(lp)}_pb{int(lpb)}"
            res_sh = _tune_glm_inner(
                tr_d, va_d, f_cols_d, y_va_base,
                use_shrinkage=True, lam_p=lp, lam_pb=lpb, glm_grid=d_glm_subset, fit_lgb=False,
            )
            d_grid[tag] = {
                "val_ce": round(float(res_sh["val_ce"]), 6),
                "delta_ce_vs_base": round(float(res_sh["val_ce"]) - base_ce, 6),
                "hp": res_sh["hp"],
            }
            if res_sh["val_ce"] < best_d_ce:
                best_d_ce = float(res_sh["val_ce"])
                best_d = {"tag": tag, "use_int": use_int, "use_shrinkage": True, "lam_p": lp, "lam_pb": lpb, "tune": res_sh}

    pass_d = bool(best_d is not None and best_d_ce < base_ce - 1e-6)

    # 5. CHANGE E (Rebounds ONLY): inner expanding OOS <= 2025-07-31
    change_e_info = None
    if series == "nba/props/rebounds":
        inner_oos_frames = []
        d_flags = _add_open_kind_flags(df_raw)
        dates_all = d_flags["date"].astype(str).str[:10]
        for (f_end, v_start, g_start, g_end) in (
            ("2022-07-31", "2022-02-01", "2022-10-01", "2023-07-31"),
            ("2023-07-31", "2023-02-01", "2023-10-01", "2024-07-31"),
            ("2024-07-31", "2024-02-01", "2024-10-01", "2025-07-31"),
        ):
            tr_e = d_flags[(dates_all <= f_end) & d_flags["passes_train_depth"]].copy()
            tr_e_in = tr_e[dates_all.loc[tr_e.index] < v_start].copy()
            va_e_in = tr_e[(dates_all.loc[tr_e.index] >= v_start) & tr_e["passes_eval_depth"]].copy()
            if len(va_e_in) < 50:
                va_e_in = tr_e[dates_all.loc[tr_e.index] >= v_start].copy()
            ge_e = d_flags[(dates_all >= g_start) & (dates_all <= g_end) & d_flags["passes_eval_depth"]].copy()
            if len(tr_e_in) >= 100 and len(va_e_in) >= 30 and len(ge_e) >= 50:
                assert_strictly_chronological(tr_e_in, va_e_in, f"{series}:e_inner:{f_end}")
                assert_strictly_chronological(tr_e, ge_e, f"{series}:e_oos:{f_end}")
                assert_open_asof_discipline(tr_e, label=f"{series}:e_oos_tr:{f_end}")
                assert_open_asof_discipline(ge_e, label=f"{series}:e_oos_ge:{f_end}")
                b_e = fit_line_shift_scale(tr_e_in)
                y_v_e = attach_close_target(va_e_in, b_e, min_n_close_at_open=3).to_numpy(dtype=float)
                res_e = _tune_glm_inner(tr_e_in, va_e_in, base_feats, y_v_e, fit_lgb=False)
                # Fit on tr_e and predict ge_e
                bf_e = fit_line_shift_scale(tr_e)
                yt_e = attach_close_target(tr_e, bf_e, min_n_close_at_open=3).to_numpy(dtype=float)
                pf_e = DesignPreprocessor.fit(tr_e, base_feats)
                X_tr_e, ib_e = pf_e.transform_glm(tr_e)
                X_ge_e, _ = pf_e.transform_glm(ge_e)
                w_e = compute_sample_weights(tr_e, f_end, res_e["hp"]["half_life"])
                pen_e = np.where(ib_e, res_e["hp"]["lam_book"], res_e["hp"]["lam_main"])
                mdl_e = WeightedOffsetGLM(pen_e).fit(X_tr_e, yt_e, tr_e["z_open"].to_numpy(dtype=float), w_e)
                ge_sc = ge_e.copy()
                ge_sc["p_close_target"] = attach_close_target(ge_sc, bf_e, min_n_close_at_open=3).to_numpy(dtype=float)
                ge_sc["p_glm"] = mdl_e.predict(X_ge_e, ge_sc["z_open"].to_numpy(dtype=float))
                inner_oos_frames.append(ge_sc)
        if inner_oos_frames:
            inner_oos = pd.concat(inner_oos_frames, axis=0, ignore_index=True)
            change_e_info = select_rebounds_hardening_inner(inner_oos, model_col="p_glm", max_edge=0.08, min_inner_bets=10)
            change_e_info["inner_oos_n"] = int(len(inner_oos))

    # 6. COMBINED STACK check on inner val (ONLY strictly passing changes combined!)
    stack_flags = {"A_feat": pass_a_feat, "A_guard": best_tau is not None, "B": pass_b, "C": pass_c, "D": pass_d}
    df_stack = df_best_w if pass_a_feat else df_w60
    stack_feats = list(base_feats)
    if pass_a_feat:
        stack_feats += OPEN_CONSENSUS_FEATURES
    if pass_d and best_d["use_int"]:
        stack_feats += INTERACTION_FEATURES
    stack_scope = best_b["train_scope"] if pass_b else "all"
    stack_min_n = int(best_b["min_n_close_at_open"]) if pass_b else 3
    stack_shrink = bool(pass_d and best_d["use_shrinkage"])
    stack_lp = best_d.get("lam_p") if stack_shrink else None
    stack_lpb = best_d.get("lam_pb") if stack_shrink else None

    _, tr_st, va_st = _inner_splits(df_stack, label=f"{series}:stack")
    has_multi_model = sum([pass_a_feat or (best_tau is not None), pass_b, pass_d]) >= 2
    has_multi_any = sum([pass_a_feat or (best_tau is not None), pass_b, pass_c, pass_d]) >= 2
    if has_multi_model:
        stack_tune = _tune_glm_inner(
            tr_st, va_st, stack_feats, y_va_base,
            train_scope=stack_scope, min_n_close_at_open=stack_min_n,
            use_shrinkage=stack_shrink, lam_p=stack_lp, lam_pb=stack_lpb,
            glm_grid=((100.0, 300.0), (300.0, 1000.0)) if stack_shrink else GLM_GRID,
            fit_lgb=True,
        )
        stack_info = {
            "included": stack_flags,
            "val_ce": round(float(stack_tune["val_ce"]), 6),
            "val_y_ll": round(float(stack_tune["metrics"]["val_y_ll"]), 6),
            "val_same_ll": round(float(stack_tune["metrics"]["val_same_ll"]), 6),
            "hp": stack_tune["hp"],
            "lgb_hp": stack_tune["lgb"]["hp"],
        }
    elif has_multi_any:
        stack_tune = None
        stack_info = {"included": stack_flags, "note": "single passing model change combined with Change C conjunction"}
    else:
        stack_tune = None
        stack_info = {"included": stack_flags, "note": "fewer than 2 passing changes; identical to single best passing change"}

    plan = {
        "series": series,
        "inner_val_n": int(len(va_inner)),
        "train_full_n": int(len(train_full)),
        "pair_counts_train": pair_counts_train,
        "baseline": {
            "val_ce": round(base_ce, 6),
            "val_y_ll": round(base_y_ll, 6),
            "val_same_ll": round(base_same_ll, 6),
            "hp": base_tune["hp"],
            "lgb_hp": base_tune["lgb"]["hp"],
            "bet_1pp": base_tune["metrics"]["bet_1pp"],
        },
        "change_A": {
            "pass_inner_val": pass_a,
            "pass_features": pass_a_feat,
            "best_window_min": best_w,
            "best_val_ce": round(best_a_ce, 6),
            "window_grid": win_results,
            "guard_tau": best_tau,
            "guard_grid": guard_grid,
            "best_hp": best_a_tune["hp"],
        },
        "change_B": {
            "pass_inner_val": pass_b,
            "best_config": (
                {
                    "tag": best_b["tag"],
                    "min_n_close_at_open": best_b["min_n_close_at_open"],
                    "train_scope": best_b["train_scope"],
                    "val_y_ll": round(float(best_b["tune"]["metrics"]["val_y_ll"]), 6),
                    "val_same_ll": round(float(best_b["tune"]["metrics"]["val_same_ll"]), 6),
                    "hp": best_b["tune"]["hp"],
                }
                if pass_b
                else None
            ),
            "grid": b_grid,
        },
        "change_C": change_c_info,
        "change_D": {
            "pass_inner_val": pass_d,
            "best_config": (
                {
                    "tag": best_d["tag"],
                    "use_interactions": best_d["use_int"],
                    "use_shrinkage": best_d["use_shrinkage"],
                    "lam_p": best_d.get("lam_p"),
                    "lam_pb": best_d.get("lam_pb"),
                    "val_ce": round(best_d_ce, 6),
                    "hp": best_d["tune"]["hp"],
                }
                if pass_d
                else None
            ),
            "grid": d_grid,
        },
        "change_E": change_e_info,
        "stack": stack_info,
        "_frozen_stack_cfg": {
            "df_stack": df_stack,
            "feats": stack_feats,
            "scope": stack_scope,
            "min_n": stack_min_n,
            "shrink": stack_shrink,
            "lp": stack_lp,
            "lpb": stack_lpb,
            "tune": stack_tune,
        },
        "_frozen_base_lgb_hp": base_tune["lgb"]["hp"],
    }
    return plan, df_best_w


def _score_custom_fired_gates(
    scored_f2: pd.DataFrame,
    dedup: pd.DataFrame,
    fire_mask: np.ndarray,
    bet_over: np.ndarray,
    label_rule: dict,
) -> dict:
    """Evaluate RUL-20261128 7-layer gates on a custom fired subset (e.g., Change A guard, C conjunction, E hardening)."""
    fire_mask = np.asarray(fire_mask, dtype=bool)
    bet_over = np.asarray(bet_over, dtype=bool)
    export_f2 = build_fold2_export_frame(scored_f2, max_edge=0.08)
    a1 = audit_a1_intraday_leakage(export_f2)
    a2 = audit_a2_calib_control(export_f2, max_edge=0.08)
    a4 = audit_a4_points_slope(export_f2)
    a5 = audit_a5_rebounds_ece(export_f2)
    base_gates = compute_recalibrated_gate_grid(export_f2, a1, a2, a4, a5)

    n_bets = int(fire_mask.sum())
    bm = grade_side_aware_rule(
        scored_f2,
        "p_glm",
        over_thr=float(label_rule.get("over_thr", 0.01)),
        under_thr=float(label_rule.get("under_thr", 0.01)),
        max_edge=0.08,
        excluded_books=label_rule.get("excluded_books", []),
        extra_keep_mask=fire_mask,
        include_line_move_at_open=True,
    )
    ev_mean = (bm.get("mean_ev_at_close_pct") or {}).get("mean")
    ev_lo = (bm.get("mean_ev_at_close_pct") or {}).get("ci_lo")
    prob_mean = (bm.get("mean_prob_clv_pp") or {}).get("mean")
    prob_lo = (bm.get("mean_prob_clv_pp") or {}).get("ci_lo")
    roi_mean = (bm.get("roi_pct") or {}).get("mean")
    roi_hi = (bm.get("roi_pct") or {}).get("ci_hi")
    G_bets = int(bm.get("G", 0))
    fire_wk = float(bm.get("fire_rate_per_week", 0.0))

    export_custom = export_f2.copy()
    export_custom["fired_glm_1pp"] = fire_mask
    export_custom["side"] = np.where(bet_over, "over", "under")
    export_custom["taken_odds"] = np.where(
        bet_over,
        scored_f2["open_over_odds"].to_numpy(dtype=float),
        scored_f2["open_under_odds"].to_numpy(dtype=float),
    )
    export_custom["taken_dec"] = np.where(
        bet_over,
        scored_f2["dec_open_over"].to_numpy(dtype=float),
        scored_f2["dec_open_under"].to_numpy(dtype=float),
    )
    export_custom["taken_prob"] = np.where(
        bet_over,
        scored_f2["imp_open_over"].to_numpy(dtype=float),
        scored_f2["imp_open_under"].to_numpy(dtype=float),
    )

    # Post-A1 clean subset on custom fire mask
    inj_cov = export_custom["inj_covered"].fillna(False).to_numpy(dtype=bool)
    inj_ts = pd.to_datetime(export_custom["inj_asof_utc"], utc=True, errors="coerce")
    op_ts = pd.to_datetime(export_custom["open_upd_utc"], utc=True, errors="coerce")
    inj_clean = (~inj_cov) | (inj_ts <= op_ts).fillna(False).to_numpy(dtype=bool)
    clean_mask = fire_mask & inj_clean
    if int(clean_mask.sum()) == n_bets:
        clean_bm = bm
    elif int(clean_mask.sum()) == 0:
        clean_bm = {"n_bets": 0, "G": 0, "fire_rate_per_week": 0.0}
    else:
        clean_bm = grade_side_aware_rule(
            scored_f2,
            "p_glm",
            over_thr=float(label_rule.get("over_thr", 0.01)),
            under_thr=float(label_rule.get("under_thr", 0.01)),
            max_edge=0.08,
            excluded_books=label_rule.get("excluded_books", []),
            extra_keep_mask=clean_mask,
            include_line_move_at_open=True,
        )
    clean_n = int(clean_bm.get("n_bets", 0))
    clean_G = int(clean_bm.get("G", 0))
    clean_fire_wk = float(clean_bm.get("fire_rate_per_week", 0.0))
    clean_ev = (clean_bm.get("mean_ev_at_close_pct") or {}).get("mean")
    clean_ev_lo = (clean_bm.get("mean_ev_at_close_pct") or {}).get("ci_lo")
    clean_prob = (clean_bm.get("mean_prob_clv_pp") or {}).get("mean")
    clean_prob_lo = (clean_bm.get("mean_prob_clv_pp") or {}).get("ci_lo")

    # Gate 5 control attribution on custom fire mask vs p_calib 1pp
    cal_1 = a2["threshold_1pp"]["p_calib"]
    ev_cal = (cal_1.get("mean_ev_at_close_pct") or {}).get("mean")
    n_cal = int(cal_1.get("n_bets", 0))
    f_cal = export_custom["fired_calib_1pp"].to_numpy(dtype=bool)
    rule_only_slice = _score_subset_bets(export_custom.loc[fire_mask & (~f_cal)])
    rule_only_ev = (rule_only_slice.get("mean_ev_at_close_pct") or {}).get("mean")
    ev_diff = (ev_mean - ev_cal) if (ev_mean is not None and ev_cal is not None) else None
    g5_pass = bool(
        (ev_diff is not None and ev_diff >= 0.50)
        or (n_bets > n_cal and rule_only_ev is not None and rule_only_ev >= 2.0)
    )

    # Fired slice outcome consistency on custom fire mask
    f_slice = _score_subset_bets(export_custom.loc[fire_mask])
    y_minus_pc = f_slice.get("y_bar_minus_p_close_bar_pp")
    excess_ece = a5["excess_ece_glm_over_pclose"]
    roi_kill = bool(n_bets >= 100 and roi_hi is not None and roi_hi < 0.0)

    g4_pass_raw = bool(
        n_bets >= 2
        and ev_mean is not None and ev_mean >= 2.00
        and ev_lo is not None and ev_lo > 0.50
        and prob_mean is not None and prob_mean >= 1.00
        and prob_lo is not None and prob_lo > 0.00
    )
    g4_pass_clean = bool(
        clean_n >= 2
        and clean_ev is not None and clean_ev >= 2.00
        and clean_ev_lo is not None and clean_ev_lo > 0.50
        and clean_prob is not None and clean_prob >= 1.00
        and clean_prob_lo is not None and clean_prob_lo > 0.00
    )
    g6_pass = bool(
        (y_minus_pc is not None and y_minus_pc >= -3.0)
        and (not roi_kill)
        and (excess_ece <= 0.005)
    )
    min_cadence = 1.0 if (ev_mean is not None and ev_mean >= 4.0) else 3.0
    g7_pass_raw = bool(
        n_bets >= 50
        and G_bets >= 35
        and len(scored_f2) >= 10000
        and scored_f2["date"].nunique() >= 100
        and fire_wk >= min_cadence
    )
    min_cadence_clean = 1.0 if (clean_ev is not None and clean_ev >= 4.0) else 3.0
    g7_pass_clean = bool(
        clean_n >= 50
        and clean_G >= 35
        and a1["eval_panel"]["n_all_sources_clean"] >= 10000
        and scored_f2["date"].nunique() >= 100
        and clean_fire_wk >= min_cadence_clean
    )
    g1_pass = base_gates["layer_1_global_close_accuracy"]["pass"]
    g2_pass = base_gates["layer_2_feature_value_add"]["pass"]
    g3_pass = base_gates["layer_3_close_target_calibration"]["pass"]
    a1_pass = base_gates["pre_phase2_audit_a1_leakage_free"]["pass"]
    overall = bool(g1_pass and g2_pass and g3_pass and g4_pass_clean and g5_pass and g6_pass and g7_pass_clean and a1_pass)

    gate_grid = {
        "layer_1_global_close_accuracy": base_gates["layer_1_global_close_accuracy"],
        "layer_2_feature_value_add": base_gates["layer_2_feature_value_add"],
        "layer_3_close_target_calibration": base_gates["layer_3_close_target_calibration"],
        "layer_4_primary_economic_clv": {
            "raw_ev_at_close_pct": round(float(ev_mean), 3) if ev_mean is not None else None,
            "raw_ev_ci_lo_pct": round(float(ev_lo), 3) if ev_lo is not None else None,
            "raw_prob_clv_pp": round(float(prob_mean), 3) if prob_mean is not None else None,
            "raw_prob_ci_lo_pp": round(float(prob_lo), 3) if prob_lo is not None else None,
            "pass_raw_leaked": g4_pass_raw,
            "clean_n_bets": clean_n,
            "clean_ev_at_close_pct": round(float(clean_ev), 3) if clean_ev is not None else None,
            "clean_ev_ci_lo_pct": round(float(clean_ev_lo), 3) if clean_ev_lo is not None else None,
            "pass_post_a1_clean": g4_pass_clean,
        },
        "layer_5_control_attribution": {
            "ev_diff_pp": round(float(ev_diff), 4) if ev_diff is not None else None,
            "glm_only_marginal_ev_pct": rule_only_ev,
            "pass": g5_pass,
        },
        "layer_6_outcome_consistency": {
            "y_bar_minus_p_close_bar_pp": y_minus_pc,
            "excess_ece_over_p_close": excess_ece,
            "roi_100_kill": roi_kill,
            "pass": g6_pass,
        },
        "layer_7_sample_and_fire_rate": {
            "raw_n_bets": n_bets,
            "raw_G_bets": G_bets,
            "raw_fire_per_week": fire_wk,
            "pass_raw_leaked": g7_pass_raw,
            "clean_n_bets": clean_n,
            "clean_G_bets": clean_G,
            "clean_fire_per_week": clean_fire_wk,
            "pass_post_a1_clean": g7_pass_clean,
        },
        "pre_phase2_audit_a1_leakage_free": {
            **base_gates["pre_phase2_audit_a1_leakage_free"],
            "fired_total": n_bets,
        },
        "overall_phase2_eligible": overall,
    }

    return {
        "rule": label_rule,
        "bet_metrics": bm,
        "recalibrated_gate_grid": gate_grid,
        "layer_4_ev_pct": ev_mean,
        "layer_4_ev_ci_lo": ev_lo,
        "layer_4_prob_clv_pp": prob_mean,
        "layer_4_prob_ci_lo": prob_lo,
        "layer_4_pass": g4_pass_clean,
        "layer_6_y_minus_pc_pp": y_minus_pc,
        "layer_6_roi_pct": roi_mean,
        "layer_6_pass": g6_pass,
        "layer_7_n_bets": n_bets,
        "layer_7_G_bets": G_bets,
        "layer_7_fire_wk": fire_wk,
        "layer_7_pass": g7_pass_clean,
        "overall_phase2_eligible": overall,
        "A3_stratification": audit_a3_stratification(export_custom, dedup),
    }


def _fit_and_grade_fold2_once(
    df_cfg: pd.DataFrame,
    dedup: pd.DataFrame,
    series: str,
    feat_cols: list[str],
    hp: dict,
    train_scope: str = "all",
    min_n_close_at_open: int = 3,
    use_shrinkage: bool = False,
    lgb_hp: dict | None = None,
    guard_tau: float | None = None,
    rebounds_rule: dict | None = None,
) -> dict:
    """Fit ONCE on train_full <= 2025-07-31 and evaluate ONCE on Fold 2 (2025-08-01..2026-07-31)."""
    d = _add_open_kind_flags(df_cfg)
    dates = d["date"].astype(str).str[:10]
    train_full = d[(dates <= FIT_END_DATE) & d["passes_train_depth"]].copy()
    grade_eval = d[(dates >= FOLD2_START_DATE) & (dates <= FOLD2_END_DATE) & d["passes_eval_depth"]].copy()

    assert_strictly_chronological(train_full, grade_eval, f"{series}:fold2")
    assert_open_asof_discipline(train_full, label=f"{series}:fold2:train")
    assert_open_asof_discipline(grade_eval, label=f"{series}:fold2:eval")

    tr_mask = build_line_move_train_mask(train_full, train_scope)
    tr_fit = train_full.loc[tr_mask].copy()
    beta_full = fit_line_shift_scale(tr_fit)
    y_tr_full = attach_close_target(tr_fit, beta_full, min_n_close_at_open=min_n_close_at_open).to_numpy(dtype=float)

    prep = DesignPreprocessor.fit(tr_fit, feat_cols)
    w_glm = compute_sample_weights(tr_fit, FIT_END_DATE, float(hp["half_life"]))
    off_tr = tr_fit["z_open"].to_numpy(dtype=float)
    off_te = grade_eval["z_open"].to_numpy(dtype=float)

    if use_shrinkage:
        mdl = HierarchicalOffsetGLM(
            prep,
            lam_main=float(hp["lam_main"]),
            lam_book=float(hp["lam_book"]),
            lam_player=hp.get("lam_player"),
            lam_pb=hp.get("lam_pb"),
        ).fit(tr_fit, y_tr_full, w_glm)
        p_glm_te = mdl.predict(grade_eval)
    else:
        X_tr, is_bk = prep.transform_glm(tr_fit)
        X_te, _ = prep.transform_glm(grade_eval)
        pen = np.where(is_bk, float(hp["lam_book"]), float(hp["lam_main"]))
        mdl = WeightedOffsetGLM(pen).fit(X_tr, y_tr_full, off_tr, w_glm)
        p_glm_te = mdl.predict(X_te, off_te)

    cal_full = _fit_calibration_only(tr_fit, y_tr_full, w_glm)
    p_cal_te = cal_full.predict(grade_eval[["z_open"]].to_numpy(dtype=float), off_te)

    # Fit LightGBM (reused cleanly for export/audit schema compatibility)
    hl_lgb = float((lgb_hp or hp)["half_life"])
    n_rnd = int((lgb_hp or {}).get("num_boost_round", 80))
    w_lgb = compute_sample_weights(tr_fit, FIT_END_DATE, hl_lgb)
    X_tr_l, mono = prep.transform_lgb(tr_fit)
    X_te_l, _ = prep.transform_lgb(grade_eval)
    bst = _fit_lgb_model(X_tr_l, y_tr_full, off_tr, w_lgb, mono, n_rnd)
    p_lgb_te = _predict_lgb(bst, X_te_l, off_te)

    scored = grade_eval.copy()
    scored["p_close_target"] = attach_close_target(
        grade_eval, beta_full, min_n_close_at_open=min_n_close_at_open
    ).to_numpy(dtype=float)
    scored["p_open_ctrl"] = np.clip(grade_eval["p_open"].to_numpy(dtype=float), *CLIP)
    scored["p_calib"] = p_cal_te
    scored["p_glm"] = p_glm_te
    scored["p_lgb"] = p_lgb_te

    graded = grade_and_gate_fold(scored, dedup, max_edge=0.08)
    same_side = score_same_line_side_by_side(scored, model_col="p_glm", threshold=0.01, max_edge=0.08)
    bet_open_paired = grade_bet_rule(scored, "p_glm", threshold=0.01, max_edge=0.08, include_line_move_at_open=True)

    p_hat = scored["p_glm"].to_numpy(dtype=float)
    eo = p_hat - scored["imp_open_over"].to_numpy(dtype=float)
    eu = (1.0 - p_hat) - scored["imp_open_under"].to_numpy(dtype=float)
    bet_o = eo >= eu
    be = np.where(bet_o, eo, eu)
    base_fire = (be >= 0.01) & (be <= 0.08)
    lm_clv = grade_line_move_price_clv(scored, base_fire, bet_o)

    out = {
        "n_train_fit": int(len(tr_fit)),
        "n_fold2_eval": int(len(scored)),
        "G_fold2_eval": int(scored["date"].nunique()),
        "pair_counts_fold2": pair_counts_summary(scored),
        "line_shift_beta": round(float(beta_full), 4),
        "hp": hp,
        "train_scope": train_scope,
        "min_n_close_at_open": int(min_n_close_at_open),
        "use_shrinkage": use_shrinkage,
        "fold2_grades": graded["fold2_grades"],
        "fold2_bets": graded["fold2_bets"],
        "bet_1pp_with_line_move_open_price_clv": bet_open_paired,
        "line_move_open_price_clv": lm_clv,
        "same_line_side_by_side": same_side,
        "recalibrated_gate_grid": graded["recalibrated_gate_grid"],
        "A3_stratification": graded["A3"],
    }
    if guard_tau is not None:
        keep_m, stale_m = stale_open_guard_stats(scored, "p_glm", threshold=0.01, max_edge=0.08, off_cons_tau=guard_tau)
        guard_custom = _score_custom_fired_gates(
            scored,
            dedup,
            keep_m,
            bet_o,
            {"name": "stale_open_guard", "over_thr": 0.01, "under_thr": 0.01, "tau": float(guard_tau)},
        )
        out["stale_open_guard_fold2"] = {
            "tau": float(guard_tau),
            "n_dropped_stale": int(stale_m.sum()),
            "n_kept": int(keep_m.sum()),
            "bet_metrics": guard_custom["bet_metrics"],
            "recalibrated_gate_grid": guard_custom["recalibrated_gate_grid"],
            "A3_stratification": guard_custom["A3_stratification"],
        }
    if rebounds_rule is not None:
        from modeling.build1.rebounds_hardening import apply_side_aware_rule
        fire_r, bo_r = apply_side_aware_rule(
            scored,
            "p_glm",
            over_thr=rebounds_rule["over_thr"],
            under_thr=rebounds_rule["under_thr"],
            max_edge=0.08,
            excluded_books=rebounds_rule.get("excluded_books", []),
        )
        out["rebounds_change_E_fold2"] = _score_custom_fired_gates(scored, dedup, fire_r, bo_r, rebounds_rule)

    out["_scored_fold2"] = scored
    return out


def _grade_conjunction_fold2(
    scored_f2: pd.DataFrame,
    dedup: pd.DataFrame,
    series: str,
    engine: OpenAsofOutcomeEngine,
    guard_tau: float | None = None,
) -> dict:
    """Score Fold 2 once with open-as-of MOD-02 outcome model and grade the +C conjunction rule."""
    sc = scored_f2.copy()
    if "p_outcome_blend" not in sc.columns:
        out_sc = engine.score_frame(sc, series)
        _assert_conjunction_asof(sc, out_sc, label=f"{series}:fold2:conj")
        for col in out_sc.columns:
            sc[col] = out_sc[col].to_numpy()

    p_hat = sc["p_glm"].to_numpy(dtype=float)
    imp_o = sc["imp_open_over"].to_numpy(dtype=float)
    imp_u = sc["imp_open_under"].to_numpy(dtype=float)
    eo = p_hat - imp_o
    eu = (1.0 - p_hat) - imp_u
    bet_o = eo >= eu
    be = np.where(bet_o, eo, eu)
    base_fire = (be >= 0.01) & (be <= 0.08)
    if guard_tau is not None:
        keep_m, _ = stale_open_guard_stats(sc, "p_glm", threshold=0.01, max_edge=0.08, off_cons_tau=guard_tau)
        base_fire = base_fire & keep_m

    conj_res = grade_conjunction_rule(
        sc,
        close_col="p_glm",
        close_threshold=0.01,
        max_edge=0.08,
        outcome_col="p_outcome_blend",
        outcome_min_edge=MOD02_CONJUNCTION_MIN_EDGE,
        base_fire_mask=base_fire,
    )
    p_out = sc["p_outcome_blend"].to_numpy(dtype=float)
    out_edge_same = np.where(bet_o, p_out - imp_o, (1.0 - p_out) - imp_u)
    conj_fire = base_fire & np.isfinite(p_out) & (out_edge_same >= MOD02_CONJUNCTION_MIN_EDGE)
    custom = _score_custom_fired_gates(
        sc,
        dedup,
        conj_fire,
        bet_o,
        {
            "name": "MOD02_conjunction",
            "over_thr": 0.01,
            "under_thr": 0.01,
            "outcome_min_edge": MOD02_CONJUNCTION_MIN_EDGE,
            "guard_tau": guard_tau,
        },
    )
    return {
        "conjunction_rule": conj_res,
        "recalibrated_gate_grid": custom["recalibrated_gate_grid"],
        "bet_metrics": custom["bet_metrics"],
        "A3_stratification": custom["A3_stratification"],
    }


def _strip_internal(d: dict) -> dict:
    return {k: v for k, v in d.items() if not k.startswith("_")}


def run_all_improvements(
    out_dir: Path = OUT_DIR,
    imp_cache_dir: Path = IMP_CACHE_DIR,
    orig_cache_dir: Path = DEFAULT_CACHE_DIR,
    skip_control: bool = False,
) -> dict:
    """Execute inner-validation tuning (`<= 2025-07-31`) then single-shot Fold 2 grading for all 10 NBA props."""
    dedup = pd.read_csv(out_dir / "parent_book_dedup.csv")

    print("=== Step 1: Reproduce frozen Rebounds clean verdict control ===")
    control = (
        {"skipped": True}
        if skip_control
        else reproduce_frozen_rebounds_control(out_dir=out_dir, cache_dir=orig_cache_dir)
    )
    print(f"[Control] match={control.get('exact_match')}: {control.get('reproduced')}")

    print("\n=== Step 2: Initialize open-as-of MOD-02 Outcome Engine ===")
    engine = OpenAsofOutcomeEngine(cache_dir=orig_cache_dir, out_dir=out_dir)

    print("\n=== Step 3: Stage 1 — Inner-Validation Selection (`<= 2025-07-31`) across 10 NBA prop families ===")
    plans: dict[str, dict] = {}
    cached_best_w: dict[str, pd.DataFrame] = {}
    cached_raw: dict[str, pd.DataFrame] = {}

    for series in NBA_IMPROVEMENT_SERIES:
        slug = series.replace("/", "_")
        p_path = imp_cache_dir / f"joined_imp_{slug}.parquet"
        df_raw = pd.read_parquet(p_path)
        plan, df_bw = _run_inner_selection_for_series(series, df_raw, engine)
        plans[series] = plan
        cached_best_w[series] = df_bw
        cached_raw[series] = df_raw
        print(
            f"[InnerVal] {series:34s} | "
            f"A={plan['change_A']['pass_inner_val']}(W={plan['change_A']['best_window_min']},tau={plan['change_A']['guard_tau']}) | "
            f"B={plan['change_B']['pass_inner_val']}({plan['change_B']['best_config']['tag'] if plan['change_B']['pass_inner_val'] else 'none'}) | "
            f"C={plan['change_C']['pass_inner_val']}(av={plan['change_C']['available']},fires={plan['change_C']['inner_val_blend_conj_fires']}) | "
            f"D={plan['change_D']['pass_inner_val']}({plan['change_D']['best_config']['tag'] if plan['change_D']['pass_inner_val'] else 'none'})"
        )
        if series == "nba/props/rebounds" and plan["change_E"]:
            ce = plan["change_E"]
            print(
                f"           Rebounds Change E inner frozen: over>={ce['selected_over_thr']:.4f}, "
                f"under>={ce['selected_under_thr']:.4f}, excluded={ce['selected_excluded_books']}"
            )

    # Serialize frozen Stage 1 decisions cleanly (dropping internal DataFrame refs)
    freeze_manifest = {
        s: {k: v for k, v in p.items() if not k.startswith("_")}
        for s, p in plans.items()
    }

    print("\n=== Step 4: Stage 2 — Single-Shot Fold 2 Evaluation (`2025-08-01..2026-07-31`) ===")
    fold2_results: dict[str, dict] = {}
    base_feats = SHARED_OPEN_FEATURES + NBA_OUTSIDE_FEATURES

    for series in NBA_IMPROVEMENT_SERIES:
        plan = plans[series]
        df_raw = cached_raw[series]
        df_w60 = add_predeclared_interactions(select_open_consensus_window(df_raw, 60))
        df_bw = cached_best_w[series]

        res_fam: dict[str, dict] = {}
        rebounds_rule = None
        if series == "nba/props/rebounds" and plan["change_E"] and plan["change_E"].get("inner_improved_vs_base"):
            ce = plan["change_E"]
            rebounds_rule = {
                "over_thr": ce["selected_over_thr"],
                "under_thr": ce["selected_under_thr"],
                "excluded_books": ce["selected_excluded_books"],
            }

        # BASE (evaluated once on Fold 2)
        base_out = _fit_and_grade_fold2_once(
            df_w60, dedup, series, base_feats,
            hp=plan["baseline"]["hp"],
            lgb_hp=plan["_frozen_base_lgb_hp"],
            rebounds_rule=rebounds_rule,
        )
        base_scored = base_out.pop("_scored_fold2")
        res_fam["BASE"] = base_out

        # +A (only if passed inner val)
        a_scored = None
        if plan["change_A"]["pass_inner_val"]:
            feats_a = base_feats + (OPEN_CONSENSUS_FEATURES if plan["change_A"]["pass_features"] else [])
            hp_a = plan["change_A"]["best_hp"] if plan["change_A"]["pass_features"] else plan["baseline"]["hp"]
            a_out = _fit_and_grade_fold2_once(
                df_bw, dedup, series, feats_a,
                hp=hp_a,
                lgb_hp=plan["_frozen_base_lgb_hp"],
                guard_tau=plan["change_A"]["guard_tau"],
            )
            a_scored = a_out.pop("_scored_fold2")
            res_fam["PLUS_A"] = a_out

        # +B (only if passed inner val)
        b_scored = None
        if plan["change_B"]["pass_inner_val"]:
            bc = plan["change_B"]["best_config"]
            b_out = _fit_and_grade_fold2_once(
                df_w60, dedup, series, base_feats,
                hp=bc["hp"],
                train_scope=bc["train_scope"],
                min_n_close_at_open=bc["min_n_close_at_open"],
                lgb_hp=plan["_frozen_base_lgb_hp"],
            )
            b_scored = b_out.pop("_scored_fold2")
            res_fam["PLUS_B"] = b_out

        # +C (only if passed inner val — scored once on BASE's Fold 2 frame)
        if plan["change_C"]["pass_inner_val"]:
            res_fam["PLUS_C"] = _grade_conjunction_fold2(base_scored, dedup, series, engine, guard_tau=None)

        # +D (only if passed inner val)
        d_scored = None
        if plan["change_D"]["pass_inner_val"]:
            dc = plan["change_D"]["best_config"]
            feats_d = base_feats + (INTERACTION_FEATURES if dc["use_interactions"] else [])
            df_d_use = df_bw if plan["change_A"]["pass_features"] else df_w60
            d_out = _fit_and_grade_fold2_once(
                df_d_use, dedup, series, feats_d,
                hp=dc["hp"],
                use_shrinkage=dc["use_shrinkage"],
                lgb_hp=plan["_frozen_base_lgb_hp"],
            )
            d_scored = d_out.pop("_scored_fold2")
            res_fam["PLUS_D"] = d_out

        # Combined STACK (when >= 2 passing changes)
        st_cfg = plan["_frozen_stack_cfg"]
        if st_cfg["tune"] is not None:
            st_out = _fit_and_grade_fold2_once(
                st_cfg["df_stack"], dedup, series, st_cfg["feats"],
                hp=st_cfg["tune"]["hp"],
                train_scope=st_cfg["scope"],
                min_n_close_at_open=st_cfg["min_n"],
                use_shrinkage=st_cfg["shrink"],
                lgb_hp=st_cfg["tune"]["lgb"]["hp"],
                guard_tau=plan["change_A"]["guard_tau"],
                rebounds_rule=rebounds_rule,
            )
            st_scored = st_out.pop("_scored_fold2")
            if plan["change_C"]["pass_inner_val"]:
                st_out["conjunction_fold2"] = _grade_conjunction_fold2(
                    st_scored, dedup, series, engine, guard_tau=plan["change_A"]["guard_tau"]
                )
            res_fam["STACK"] = st_out
        elif plan["change_C"]["pass_inner_val"] and any(
            [plan["change_A"]["pass_inner_val"], plan["change_B"]["pass_inner_val"], plan["change_D"]["pass_inner_val"]]
        ):
            # Single passing model change + C conjunction
            win_tag, win_scored = (
                ("PLUS_D", d_scored) if d_scored is not None else (
                    ("PLUS_B", b_scored) if b_scored is not None else ("PLUS_A", a_scored)
                )
            )
            res_fam["STACK"] = {
                "base_model_variant": win_tag,
                **_grade_conjunction_fold2(
                    win_scored, dedup, series, engine, guard_tau=plan["change_A"]["guard_tau"]
                ),
            }

        fold2_results[series] = res_fam
        b_g = res_fam["BASE"]["recalibrated_gate_grid"]
        best_tag = "STACK" if "STACK" in res_fam else (
            "PLUS_D" if "PLUS_D" in res_fam else (
                "PLUS_B" if "PLUS_B" in res_fam else (
                    "PLUS_A" if "PLUS_A" in res_fam else (
                        "PLUS_C" if "PLUS_C" in res_fam else "BASE"
                    )
                )
            )
        )
        if best_tag == "PLUS_A" and "stale_open_guard_fold2" in res_fam["PLUS_A"] and not plan["change_A"]["pass_features"]:
            k_g = res_fam["PLUS_A"]["stale_open_guard_fold2"]["recalibrated_gate_grid"]
        elif best_tag == "STACK" and "stale_open_guard_fold2" in res_fam["STACK"]:
            k_g = res_fam["STACK"]["stale_open_guard_fold2"]["recalibrated_gate_grid"]
        else:
            k_g = res_fam[best_tag]["recalibrated_gate_grid"]
        print(
            f"[Fold2]    {series:34s} | "
            f"BASE pass={b_g['overall_phase2_eligible']} ev={b_g['layer_4_primary_economic_clv']['raw_ev_at_close_pct']}% n={b_g['layer_7_sample_and_fire_rate']['raw_n_bets']} | "
            f"{best_tag:6s} pass={k_g['overall_phase2_eligible']} ev={k_g['layer_4_primary_economic_clv']['raw_ev_at_close_pct']}% n={k_g['layer_7_sample_and_fire_rate']['raw_n_bets']}"
        )
        del cached_raw[series]
        del cached_best_w[series]
        gc.collect()

    out_payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "code_sha_at_run": git_head_sha(),
        "manifest_sha256": manifest_sha256(),
        "walkforward_split": {
            "fit_end_date": FIT_END_DATE,
            "val_start_date": VAL_START_DATE,
            "fold2_grade_window": f"{FOLD2_START_DATE}..{FOLD2_END_DATE}",
        },
        "rebounds_control_reproduction": control,
        "inner_val_frozen_decisions": freeze_manifest,
        "fold2_results": fold2_results,
    }
    RESULTS_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_JSON_PATH.write_text(json.dumps(out_payload, indent=2, default=str) + "\n", encoding="utf-8")
    print(f"\nSaved full results -> {RESULTS_JSON_PATH}")
    return out_payload


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Run Build 1 NBA prop improvements (inner-val -> single-shot Fold 2)")
    ap.add_argument("--skip-control", action="store_true", help="Skip repeating clean_rerun control verification")
    args = ap.parse_args()
    run_all_improvements(skip_control=args.skip_control)
