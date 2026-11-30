"""Phase 2 Open-Bet Outcome-Residual Head (RUL-20261128 Section 4) for eligible NBA families.

Merged Head 1 + Head 2 for the single-book open-taking track:
  - Fixed offset z0 = logit(p_hat_close^Phase1)
  - Heavily L2-regularized hierarchical GLM on binary outcome Y_side in {0, 1}
  - Trained on strictly chronological expanding-window OOS Phase 1 predictions (<= 2025-07-31)
    across the broad candidate slice: (p_hat_close - q_open_devig >= +0.005) OR (p_hat_close - q_open_raw >= -0.010)
  - Single-book trap features: open_book_parent_id x side, raw_open_hold, open_price_skew,
    piecewise spline on pred_close_minus_open, teammate_questionable_flag,
    hours_to_tip_at_open, line_minus_player_l10_median
  - Graded on untouched Fold 2 (2025-08-01..2026-07-31): H2-gated rule (p_outcome_H2 - q_open_raw >= +0.005)
    vs ungated Phase 1 1pp rule.
"""
from __future__ import annotations

import gc
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from modeling.build1.audits import _clustered_logistic_slope, _score_subset_bets
from modeling.build1.datasets import (
    BOXSCORE_DURATION_HOURS,
    CLIP,
    assert_open_asof_discipline,
    logit_arr,
)
from modeling.build1.library_io import DEFAULT_CACHE_DIR, load_nba_outside_assets
from modeling.build1.models import (
    GLM_GRID,
    HALF_LIFE_GRID,
    DesignPreprocessor,
    WeightedOffsetGLM,
    _add_open_kind_flags,
    assert_strictly_chronological,
    attach_close_target,
    calibration_slope_and_ece,
    clustered_student_t,
    compute_sample_weights,
    cross_entropy_vec,
    family_feature_names,
    fit_line_shift_scale,
)

OUT_DIR = Path("docs/analysis/modeling_build1")
CACHE_DIR = DEFAULT_CACHE_DIR

H2_PENALTY_GRID = (
    (100.0, 300.0),
    (300.0, 1000.0),
    (1000.0, 3000.0),
    (3000.0, 10000.0),
    (10000.0, 30000.0),
)
MIN_BOOK_SIDE_OBS_TRAIN = 100
H2_EXEC_EDGE_FLOOR = 0.005
P1_EXEC_FLOOR = 0.010
P1_EXEC_CEIL = 0.080


def attach_open_asof_l10_median(
    df: pd.DataFrame,
    player_boxscores: pd.DataFrame,
    stat_col: str = "rebounds",
) -> pd.Series:
    """Compute strictly open-as-of player L10 median (prior boxscore end <= open_upd_utc)."""
    op_ts = pd.to_datetime(df["open_upd_utc"], utc=True, errors="coerce")
    if op_ts.isna().any():
        raise ValueError(f"open_upd_utc has {int(op_ts.isna().sum())} NaT values")

    pb_real = player_boxscores[
        player_boxscores["season_type"].isin([2, 3, 5])
        & player_boxscores["athlete_id"].notna()
        & player_boxscores["game_id"].notna()
    ].copy()
    played = pb_real[(~pb_real["did_not_play"].fillna(False).astype(bool)) & pb_real["minutes"].notna()].copy()
    played["athlete_id"] = played["athlete_id"].astype(int)
    played["stat_val"] = pd.to_numeric(played[stat_col], errors="coerce")
    played["pb_end_utc"] = pd.to_datetime(played["game_date_time"], utc=True, errors="coerce") + pd.Timedelta(
        hours=BOXSCORE_DURATION_HOURS
    )
    played = played.dropna(subset=["stat_val", "pb_end_utc"]).sort_values(
        ["athlete_id", "pb_end_utc", "game_id"], kind="mergesort"
    )
    played["stat_med10"] = (
        played.groupby("athlete_id", sort=False)["stat_val"]
        .transform(lambda s: s.rolling(10, min_periods=1).median())
    )

    q = pd.DataFrame({
        "_pos": np.arange(len(df)),
        "athlete_id": df["native_id"].astype(int).to_numpy(),
        "open_upd_utc": op_ts.to_numpy(),
    })
    q["open_upd_utc"] = pd.to_datetime(q["open_upd_utc"], utc=True)
    q_sorted = q.sort_values("open_upd_utc", kind="mergesort")
    pb_asof = played[["athlete_id", "pb_end_utc", "stat_med10"]].sort_values("pb_end_utc", kind="mergesort")

    m = pd.merge_asof(
        q_sorted,
        pb_asof,
        left_on="open_upd_utc",
        right_on="pb_end_utc",
        by="athlete_id",
        allow_exact_matches=True,
        direction="backward",
    ).sort_values("_pos")

    # Hard assert: no boxscore end > open_upd_utc
    viol = int((m["pb_end_utc"].notna() & (m["pb_end_utc"] > m["open_upd_utc"])).sum())
    if viol > 0:
        raise AssertionError(f"OPEN_ASOF_VIOLATION (stat_med10): {viol} rows leaked pb_end_utc > open_upd_utc")
    return pd.Series(m["stat_med10"].to_numpy(dtype=float), index=df.index, name="stat_med10")


def generate_oos_phase1_glm_preds(df: pd.DataFrame, series: str) -> pd.DataFrame:
    """Expanding-window strictly chronological OOS Phase 1 GLM predictions for seasons 2022, 2023, 2024 (<= 2025-07-31)."""
    d = _add_open_kind_flags(df)
    dates = d["date"].astype(str).str[:10]
    feat_cols = family_feature_names(series)

    oos_chunks = []
    # Sub-folds inside <= 2025-07-31:
    # - Season 2022 (2022-08-01..2023-07-31): fit <= 2022-07-31 (tune val >= 2022-02-01)
    # - Season 2023 (2023-08-01..2024-07-31): fit <= 2023-07-31 (tune val >= 2022-10-01)
    # - Season 2024 (2024-08-01..2025-07-31): fit <= 2024-07-31 (tune val >= 2023-10-01)
    sub_folds = [
        ("2022-07-31", "2022-02-01", "2022-08-01", "2023-07-31", "p2_oos_s2022"),
        ("2023-07-31", "2022-10-01", "2023-08-01", "2024-07-31", "p2_oos_s2023"),
        ("2024-07-31", "2023-10-01", "2024-08-01", "2025-07-31", "p2_oos_s2024"),
    ]
    for fit_end, val_start, gr_start, gr_end, label in sub_folds:
        train_full = d[(dates <= fit_end) & d["passes_train_depth"]].copy()
        tr_in = train_full[dates.loc[train_full.index] < val_start].copy()
        va_in = train_full[(dates.loc[train_full.index] >= val_start) & d.loc[train_full.index, "passes_eval_depth"]].copy()
        gr = d[(dates >= gr_start) & (dates <= gr_end) & d["passes_train_depth"]].copy()

        assert_strictly_chronological(tr_in, va_in, f"{label}_inner")
        assert_strictly_chronological(train_full, gr, f"{label}_outer")
        assert_open_asof_discipline(train_full, label=f"{label}_train")
        assert_open_asof_discipline(gr, label=f"{label}_grade")

        beta_in = fit_line_shift_scale(tr_in)
        y_tr_in = attach_close_target(tr_in, beta_in).to_numpy(float)
        y_va_in = attach_close_target(va_in, beta_in).to_numpy(float)
        prep_in = DesignPreprocessor.fit(tr_in, feat_cols)
        X_tr, is_bk = prep_in.transform_glm(tr_in)
        X_va, _ = prep_in.transform_glm(va_in)
        off_tr = tr_in["z_open"].to_numpy(float)
        off_va = va_in["z_open"].to_numpy(float)

        best_loss = float("inf")
        best_hp = (HALF_LIFE_GRID[1], GLM_GRID[2][0], GLM_GRID[2][1])
        val_ref = str(tr_in["date"].max())
        for hl in HALF_LIFE_GRID:
            w_in = compute_sample_weights(tr_in, val_ref, hl)
            for lam_m, lam_b in GLM_GRID:
                pen = np.where(is_bk, lam_b, lam_m)
                mdl = WeightedOffsetGLM(pen).fit(X_tr, y_tr_in, off_tr, w_in)
                ll = float(np.mean(cross_entropy_vec(y_va_in, mdl.predict(X_va, off_va))))
                if ll < best_loss:
                    best_loss = ll
                    best_hp = (hl, lam_m, lam_b)

        beta_f = fit_line_shift_scale(train_full)
        y_tr_f = attach_close_target(train_full, beta_f).to_numpy(float)
        prep_f = DesignPreprocessor.fit(train_full, feat_cols)
        X_tr_f, is_bk_f = prep_f.transform_glm(train_full)
        X_gr_f, _ = prep_f.transform_glm(gr)
        hl, lm, lb = best_hp
        w_f = compute_sample_weights(train_full, fit_end, hl)
        glm_f = WeightedOffsetGLM(np.where(is_bk_f, lb, lm)).fit(
            X_tr_f, y_tr_f, train_full["z_open"].to_numpy(float), w_f
        )
        gr["p_glm"] = glm_f.predict(X_gr_f, gr["z_open"].to_numpy(float))
        oos_chunks.append(gr)

    return pd.concat(oos_chunks, ignore_index=True)


def build_side_candidate_frame(df: pd.DataFrame, apply_candidate_filter: bool = True) -> pd.DataFrame:
    """Expand prop-level rows to Over/Under side rows with single-book trap features."""
    rows = []
    p_glm = np.clip(df["p_glm"].to_numpy(float), *CLIP)
    p_open_dev = np.clip(df["p_open"].to_numpy(float), *CLIP)
    imp_o = df["imp_open_over"].to_numpy(float)
    imp_u = df["imp_open_under"].to_numpy(float)
    dec_o = df["dec_open_over"].to_numpy(float)
    dec_u = df["dec_open_under"].to_numpy(float)
    y_bin = df["y_open"].to_numpy(float)
    stat_med10 = pd.to_numeric(df["stat_med10"], errors="coerce").to_numpy(float)
    line_diff = np.where(np.isfinite(stat_med10), df["open_line"].to_numpy(float) - stat_med10, np.nan)
    tq_flag = (df["team_q_count"].fillna(0.0).to_numpy(float) > 0.0).astype(float)

    for side in ("over", "under"):
        is_o = side == "over"
        p_cl_s = p_glm if is_o else (1.0 - p_glm)
        q_dev_s = p_open_dev if is_o else (1.0 - p_open_dev)
        q_raw_s = imp_o if is_o else imp_u
        dec_s = dec_o if is_o else dec_u
        y_s = y_bin if is_o else (1.0 - y_bin)

        edge_devig = p_cl_s - q_dev_s
        edge_raw = p_cl_s - q_raw_s

        sub = pd.DataFrame({
            "row_id": df["row_id"].to_numpy(),
            "date": df["date"].to_numpy(),
            "open_parent_book_id": df["open_parent_book_id"].to_numpy(),
            "n_close_parent_books": df["n_close_parent_books"].to_numpy(),
            "side": side,
            "side_is_over": np.full(len(df), 1.0 if is_o else 0.0, dtype=float),
            "p_hat_close_side": p_cl_s,
            "z0_side": logit_arr(p_cl_s),
            "q_open_devig_side": q_dev_s,
            "q_open_raw_side": q_raw_s,
            "dec_open_side": dec_s,
            "y_side": y_s,
            "pred_close_minus_open_devig": edge_devig,
            "pred_close_minus_open": edge_raw,
            "hinge_15": np.maximum(0.0, edge_raw - 0.015),
            "hinge_30": np.maximum(0.0, edge_raw - 0.030),
            "raw_open_hold": df["open_hold"].to_numpy(float),
            "open_price_skew": np.abs(q_raw_s - 0.5),
            "teammate_questionable_flag": tq_flag,
            "hours_to_tip_at_open": df["open_lead_hours"].to_numpy(float),
            "line_minus_player_l10_median": line_diff,
        })
        if apply_candidate_filter:
            mask = (edge_devig >= 0.005) | (edge_raw >= -0.010)
            sub = sub[mask].copy()
        rows.append(sub)

    return pd.concat(rows, ignore_index=True)


HEAD2_CONTINUOUS_FEATURES = [
    "side_is_over",
    "raw_open_hold",
    "open_price_skew",
    "pred_close_minus_open",
    "hinge_15",
    "hinge_30",
    "teammate_questionable_flag",
    "hours_to_tip_at_open",
    "line_minus_player_l10_median",
]


@dataclass
class Head2Preprocessor:
    """Training-only median imputation and hierarchical open_parent_book_id x side encoding."""

    feature_cols: list[str]
    medians: dict[str, float]
    book_side_cells: list[tuple[int, str]]

    @classmethod
    def fit(cls, train_df: pd.DataFrame) -> "Head2Preprocessor":
        medians = {}
        for c in HEAD2_CONTINUOUS_FEATURES:
            vals = pd.to_numeric(train_df[c], errors="coerce")
            medians[c] = float(vals.median()) if vals.notna().any() else 0.0
        pairs = list(zip(
            pd.to_numeric(train_df["open_parent_book_id"], errors="coerce").fillna(-1).astype(int),
            train_df["side"].astype(str),
        ))
        vc = pd.Series(pairs).value_counts()
        cells = sorted(k for k, v in vc.items() if k[0] != -1 and int(v) >= MIN_BOOK_SIDE_OBS_TRAIN)
        return cls(feature_cols=list(HEAD2_CONTINUOUS_FEATURES), medians=medians, book_side_cells=cells)

    def transform(self, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, list[str]]:
        cols = []
        is_cell = []
        names = []
        for c in self.feature_cols:
            v = pd.to_numeric(df[c], errors="coerce").fillna(self.medians[c]).to_numpy(dtype=float)
            cols.append(v)
            is_cell.append(False)
            names.append(c)
        opb = pd.to_numeric(df["open_parent_book_id"], errors="coerce").fillna(-1).astype(int).to_numpy()
        sd = df["side"].astype(str).to_numpy()
        for bid, side_str in self.book_side_cells:
            cols.append(((opb == bid) & (sd == side_str)).astype(float))
            is_cell.append(True)
            names.append(f"bk_{bid}_x_{side_str}")
        return np.column_stack(cols), np.asarray(is_cell, dtype=bool), names


def fit_and_grade_phase2_head(
    train_cand_df: pd.DataFrame,
    eval_full_df: pd.DataFrame,
    eval_cand_df: pd.DataFrame,
) -> dict:
    """Fit heavily L2-regularized Outcome-Residual Head 2 on train_cand_df and grade Fold 2 execution."""
    dates_tr = train_cand_df["date"].astype(str).str[:10]
    tr_in = train_cand_df[dates_tr <= "2024-07-31"].copy()
    va_in = train_cand_df[dates_tr >= "2024-08-01"].copy()
    assert_strictly_chronological(tr_in, va_in, "phase2_h2_inner")
    assert_strictly_chronological(train_cand_df, eval_cand_df, "phase2_h2_outer")

    prep_in = Head2Preprocessor.fit(tr_in)
    X_tr, is_cell_in, _ = prep_in.transform(tr_in)
    X_va, _, _ = prep_in.transform(va_in)
    y_tr = tr_in["y_side"].to_numpy(float)
    y_va = va_in["y_side"].to_numpy(float)
    off_tr = tr_in["z0_side"].to_numpy(float)
    off_va = va_in["z0_side"].to_numpy(float)

    best_ll = float("inf")
    best_hp = (HALF_LIFE_GRID[2], H2_PENALTY_GRID[2][0], H2_PENALTY_GRID[2][1])
    val_ref = str(tr_in["date"].max())
    for hl in HALF_LIFE_GRID:
        w_in = compute_sample_weights(tr_in, val_ref, hl)
        for lam_m, lam_b in H2_PENALTY_GRID:
            pen = np.where(is_cell_in, lam_b, lam_m)
            mdl = WeightedOffsetGLM(pen).fit(X_tr, y_tr, off_tr, w_in)
            ll = float(np.mean(cross_entropy_vec(y_va, mdl.predict(X_va, off_va))))
            if ll < best_ll:
                best_ll = ll
                best_hp = (hl, lam_m, lam_b)

    # Refit on full OOS candidate slice <= 2025-07-31
    prep_full = Head2Preprocessor.fit(train_cand_df)
    X_full, is_cell_f, feat_names = prep_full.transform(train_cand_df)
    X_ev, _, _ = prep_full.transform(eval_cand_df)
    hl_f, lm_f, lb_f = best_hp
    w_full = compute_sample_weights(train_cand_df, "2025-07-31", hl_f)
    h2_model = WeightedOffsetGLM(np.where(is_cell_f, lb_f, lm_f)).fit(
        X_full,
        train_cand_df["y_side"].to_numpy(float),
        train_cand_df["z0_side"].to_numpy(float),
        w_full,
    )

    p_h2_cand = h2_model.predict(X_ev, eval_cand_df["z0_side"].to_numpy(float))
    eval_cand = eval_cand_df.copy()
    eval_cand["p_outcome_H2"] = p_h2_cand

    # Candidate-slice outcome metrics (H2 vs Phase 1 offset p_hat_close_side)
    y_ev_cand = eval_cand["y_side"].to_numpy(float)
    p_p1_cand = eval_cand["p_hat_close_side"].to_numpy(float)
    ll_p1 = cross_entropy_vec(y_ev_cand, p_p1_cand)
    ll_h2 = cross_entropy_vec(y_ev_cand, p_h2_cand)
    cand_ll_gain = clustered_student_t(ll_p1 - ll_h2, eval_cand["date"].to_numpy())
    cand_cal_p1 = _clustered_logistic_slope(y_ev_cand, p_p1_cand, eval_cand["date"].to_numpy())
    cand_cal_h2 = _clustered_logistic_slope(y_ev_cand, p_h2_cand, eval_cand["date"].to_numpy())
    cand_ece_p1 = calibration_slope_and_ece(y_ev_cand, p_p1_cand)["ece"]
    cand_ece_h2 = calibration_slope_and_ece(y_ev_cand, p_h2_cand)["ece"]

    # Score best-side Phase 1 fired bets (one-sided per prop) and attach H2 predictions
    all_sides_ev = build_side_candidate_frame(eval_full_df, apply_candidate_filter=False)
    X_all_ev, _, _ = prep_full.transform(all_sides_ev)
    all_sides_ev["p_outcome_H2"] = h2_model.predict(X_all_ev, all_sides_ev["z0_side"].to_numpy(float))
    h2_lookup = all_sides_ev.set_index(["row_id", "side"])["p_outcome_H2"].to_dict()

    fired = eval_full_df[eval_full_df["fired_glm_1pp"]].copy()
    fired["p_outcome_H2"] = [
        float(h2_lookup[(rid, sd)]) for rid, sd in zip(fired["row_id"], fired["side"])
    ]
    fired["h2_edge_raw"] = fired["p_outcome_H2"] - fired["taken_prob"]
    fired["passes_p1_ceil"] = (fired["edge_glm"] >= P1_EXEC_FLOOR) & (fired["edge_glm"] <= P1_EXEC_CEIL)
    fired["passes_h2_gate"] = fired["passes_p1_ceil"] & (fired["h2_edge_raw"] >= H2_EXEC_EDGE_FLOOR)

    dates_all = pd.to_datetime(eval_full_df["date"].astype(str).str[:10])
    weeks = max((int((dates_all.max() - dates_all.min()).days) + 1) / 7.0, 1e-6)

    def _grade_exec_slice(sub: pd.DataFrame) -> dict:
        res = _score_subset_bets(sub)
        res["fire_rate_per_week"] = round(len(sub) / weeks, 2)
        if len(sub) > 0:
            res["mean_h2_prob"] = round(float(sub["p_outcome_H2"].mean()), 4)
            res["mean_h2_edge_pp"] = round(float(sub["h2_edge_raw"].mean() * 100.0), 3)
            res["y_bar_minus_p_h2_bar_pp"] = round(
                float((sub["outcome_taken"].mean() - sub["p_outcome_H2"].mean()) * 100.0), 3
            )
        return res

    ungated_res = _grade_exec_slice(fired)
    h2_gated_res = _grade_exec_slice(fired[fired["passes_h2_gate"]])
    h2_vetoed_res = _grade_exec_slice(fired[~fired["passes_h2_gate"]])

    coefs = {nm: round(float(val), 5) for nm, val in zip(["intercept"] + feat_names, h2_model.w)}

    return {
        "model_spec": {
            "base_offset": "logit(p_hat_close^Phase1)",
            "target": "Y_side in {0, 1}",
            "candidate_slice_rule": "(p_hat_close - q_open_devig >= 0.005) OR (p_hat_close - q_open_raw >= -0.010)",
            "h2_gate_rule": f"p_hat_close - q_open_raw in [{P1_EXEC_FLOOR}, {P1_EXEC_CEIL}] AND p_outcome_H2 - q_open_raw >= {H2_EXEC_EDGE_FLOOR}",
            "n_train_candidate_rows": int(len(train_cand_df)),
            "n_train_inner": int(len(tr_in)),
            "n_val_inner": int(len(va_in)),
            "n_eval_candidate_rows": int(len(eval_cand)),
            "n_book_side_cells": int(len(prep_full.book_side_cells)),
            "tuned_hp": {"half_life": hl_f, "lam_main": lm_f, "lam_book_side": lb_f, "val_ce": round(best_ll, 6)},
            "top_coefs": dict(sorted(coefs.items(), key=lambda kv: -abs(kv[1]))[:15]),
            "all_coefs": coefs,
        },
        "eval_candidate_slice": {
            "n_side_rows": int(len(eval_cand)),
            "G": int(eval_cand["date"].nunique()),
            "outcome_ll_gain_h2_vs_p1_close": cand_ll_gain,
            "slope_p1_close": cand_cal_p1,
            "ece_p1_close": round(float(cand_ece_p1), 6),
            "slope_p_outcome_h2": cand_cal_h2,
            "ece_p_outcome_h2": round(float(cand_ece_h2), 6),
        },
        "execution_comparison_fold2": {
            "ungated_p1_1pp": ungated_res,
            "h2_gated": h2_gated_res,
            "h2_vetoed": h2_vetoed_res,
            "n_exceeded_8pp_ceiling": int((~fired["passes_p1_ceil"]).sum()),
        },
        "fired_bets_table": fired[
            [
                "row_id", "date", "open_parent_book_id", "side", "open_line", "taken_odds", "taken_prob",
                "p_glm", "p_close_target", "p_outcome_H2", "edge_glm", "h2_edge_raw",
                "passes_h2_gate", "outcome_taken",
            ]
        ].to_dict("records"),
    }


def run_phase2_for_rebounds(
    out_dir: Path = OUT_DIR,
    cache_dir: Path = CACHE_DIR,
) -> dict:
    """Run Phase 2 Open-Bet Outcome-Residual Head for clean-eligible NBA Rebounds."""
    clean_res = json.loads((out_dir / "clean_rerun_results.json").read_text(encoding="utf-8"))
    reb_gates = clean_res["families"]["nba/props/rebounds"]["recalibrated_gate_grid"]
    eligible = bool(clean_res["families"]["nba/props/rebounds"]["passes_gates_1_5_and_7"])
    if not eligible:
        raise RuntimeError("nba/props/rebounds did not pass gates 1-5 and 7; Phase 2 head must not run")

    ds_df = pd.read_parquet(cache_dir / "joined_nba_props_rebounds.parquet")
    eval_f2 = pd.read_parquet(out_dir / "fold2_preds_clean_nba_props_rebounds.parquet")
    assets = load_nba_outside_assets(cache_dir=cache_dir)
    pb = assets["player_boxscores"]

    ds_df["stat_med10"] = attach_open_asof_l10_median(ds_df, pb, stat_col="rebounds")
    eval_f2["stat_med10"] = attach_open_asof_l10_median(eval_f2, pb, stat_col="rebounds")
    del assets, pb
    gc.collect()

    oos_train_df = generate_oos_phase1_glm_preds(ds_df, series="nba/props/rebounds")
    train_cand = build_side_candidate_frame(oos_train_df, apply_candidate_filter=True)
    eval_cand = build_side_candidate_frame(eval_f2, apply_candidate_filter=True)

    res = fit_and_grade_phase2_head(train_cand, eval_f2, eval_cand)
    res["family"] = "nba/props/rebounds"
    res["phase1_clean_gate_check"] = {
        "passes_gates_1_5_and_7": eligible,
        "overall_phase2_eligible": reb_gates["overall_phase2_eligible"],
    }

    (out_dir / "phase2_rebounds_results.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return res


if __name__ == "__main__":
    out = run_phase2_for_rebounds()
    print(json.dumps({k: v for k, v in out.items() if k != "fired_bets_table"}, indent=2))
