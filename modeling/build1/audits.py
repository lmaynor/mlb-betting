"""STEP 1 Mandatory Pre-Phase-2 Audits (RUL-20261128 Section 5) on Fold 2 NBA Points & Rebounds."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as student_t

from mlb_core.odds.utils import american_to_implied_prob, clv_pct_from_prices, devig_two_way
from modeling.build1.datasets import CLIP, logit_arr, sigmoid_arr
from modeling.build1.models import (
    calibration_slope_and_ece,
    clustered_student_t,
    cross_entropy_vec,
    grade_bet_rule,
)

OUT_DIR = Path("docs/analysis/modeling_build1")


def _score_subset_bets(df_sub: pd.DataFrame, side_col: str = "side", taken_dec_col: str = "taken_dec",
                       taken_imp_col: str = "taken_prob", taken_odds_col: str = "taken_odds") -> dict:
    """Compute bet-rule CLV/ROI metrics on an arbitrary slice of already-selected bets."""
    n = len(df_sub)
    if n == 0:
        return {"n_bets": 0, "G": 0}
    sel_over = (df_sub[side_col].astype(str) == "over").to_numpy(dtype=bool)
    taken_dec = df_sub[taken_dec_col].to_numpy(dtype=float)
    taken_imp = df_sub[taken_imp_col].to_numpy(dtype=float)
    taken_odds = df_sub[taken_odds_col].to_numpy(dtype=float)
    p_close = df_sub["p_close_target"].to_numpy(dtype=float)
    y_bin = df_sub["y_open"].to_numpy(dtype=float)

    close_prob = np.where(sel_over, p_close, 1.0 - p_close)
    won = np.where(sel_over, y_bin == 1.0, y_bin == 0.0)
    ret = np.where(won, taken_dec - 1.0, -1.0)

    prob_clv_pp = (close_prob - taken_imp) * 100.0
    ev_at_close_pct = (taken_dec * close_prob - 1.0) * 100.0

    med_cl_am = np.where(
        sel_over,
        df_sub["med_close_over_at_open"].to_numpy(dtype=float),
        df_sub["med_close_under_at_open"].to_numpy(dtype=float),
    )
    same_mask = (
        df_sub["is_same_line"].to_numpy(dtype=bool)
        & np.isfinite(med_cl_am)
        & (np.abs(med_cl_am) >= 100.0)
        & (np.abs(taken_odds) >= 100.0)
    )
    price_clv_med = np.array([
        clv_pct_from_prices(o, c) if ok else np.nan
        for o, c, ok in zip(taken_odds, med_cl_am, same_mask)
    ], dtype=float)
    dates = df_sub["date"].to_numpy()
    return {
        "n_bets": int(n),
        "G": int(df_sub["date"].nunique()),
        "win_rate": round(float(np.mean(won)), 4),
        "mean_taken_prob": round(float(np.mean(taken_imp)), 4),
        "mean_close_prob": round(float(np.mean(close_prob)), 4),
        "y_bar_minus_p_close_bar_pp": round(float((np.mean(won) - np.mean(close_prob)) * 100.0), 3),
        "mean_prob_clv_pp": clustered_student_t(prob_clv_pp, dates),
        "mean_ev_at_close_pct": clustered_student_t(ev_at_close_pct, dates),
        "mean_price_clv_vs_med_pct": clustered_student_t(price_clv_med, dates),
        "roi_pct": clustered_student_t(ret * 100.0, dates),
    }


def _quantile_dict(s: pd.Series) -> dict:
    v = s.dropna()
    if len(v) == 0:
        return {}
    qs = v.quantile([0.0, 0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99, 1.0])
    return {str(k): round(float(val), 4) for k, val in qs.items()}


def audit_a1_intraday_leakage(df: pd.DataFrame) -> dict:
    """(A1) Verify feature_asof_ts <= is_open_ts on eval and fired rows; re-score dropping violators."""
    op_ts = pd.to_datetime(df["open_upd_utc"], utc=True)
    inj_ts = pd.to_datetime(df["inj_asof_utc"], utc=True)
    if "prior_boxscore_end_utc" in df.columns:
        pb_end = pd.to_datetime(df["prior_boxscore_end_utc"], utc=True)
    else:
        pb_tip = pd.to_datetime(df["prior_boxscore_tip_utc"], utc=True)
        pb_end = pb_tip + pd.Timedelta(hours=3)
    inj_min_ts = (
        pd.to_datetime(df["inj_min_asof_utc"], utc=True)
        if "inj_min_asof_utc" in df.columns
        else pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, UTC]")
    )

    inj_cov = df["inj_covered"].fillna(0.0).to_numpy(float) == 1.0
    inj_clean = (~inj_cov) | (inj_ts.notna() & (inj_ts <= op_ts))
    inj_leaked = inj_cov & (inj_ts.isna() | (inj_ts > op_ts))

    has_form = df["has_form"].fillna(0.0).to_numpy(float) == 1.0
    pb_clean = (~has_form) | (pb_end.notna() & (pb_end <= op_ts))
    pb_leaked = has_form & (pb_end.isna() | (pb_end > op_ts))

    inj_min_clean = (~inj_cov) | inj_min_ts.isna() | (inj_min_ts <= op_ts)
    all_clean = inj_clean & pb_clean & inj_min_clean

    inj_diff_h = (inj_ts[inj_cov] - op_ts[inj_cov]).dt.total_seconds() / 3600.0
    inj_age_h = (op_ts[inj_cov] - inj_ts[inj_cov]).dt.total_seconds() / 3600.0
    pb_diff_h = (pb_end[has_form] - op_ts[has_form]).dt.total_seconds() / 3600.0

    # Global close-prediction log-loss split by injury leakage status
    y_close = df["p_close_target"].to_numpy(float)
    ll_cal = cross_entropy_vec(y_close, df["p_calib"].to_numpy(float))
    ll_glm = cross_entropy_vec(y_close, df["p_glm"].to_numpy(float))
    dates = df["date"].to_numpy()

    def _subset_ll(mask: np.ndarray) -> dict:
        if int(mask.sum()) < 5:
            return {"n": int(mask.sum())}
        return {
            "n": int(mask.sum()),
            "G": int(df.loc[mask, "date"].nunique()),
            "glm_gain_vs_calib": clustered_student_t((ll_cal - ll_glm)[mask], dates[mask]),
        }

    fired1 = df["fired_glm_1pp"].to_numpy(bool)
    fired2 = df["fired_glm_2pp"].to_numpy(bool)

    return {
        "eval_panel": {
            "n_total": int(len(df)),
            "n_inj_covered": int(inj_cov.sum()),
            "n_inj_uncovered": int((~inj_cov).sum()),
            "n_inj_clean_le_open": int((inj_cov & (inj_ts <= op_ts)).sum()),
            "n_inj_leaked_gt_open": int(inj_leaked.sum()),
            "pct_inj_covered_leaked": round(100.0 * float(inj_leaked.sum()) / max(int(inj_cov.sum()), 1), 3),
            "inj_minus_open_hours_quantiles": _quantile_dict(inj_diff_h),
            "inj_age_at_open_hours_quantiles": _quantile_dict(inj_age_h),
            "n_has_form": int(has_form.sum()),
            "n_pb_end_clean_le_open": int((has_form & (pb_end <= op_ts)).sum()),
            "n_pb_end_leaked_gt_open": int(pb_leaked.sum()),
            "pct_pb_end_leaked": round(100.0 * float(pb_leaked.sum()) / max(int(has_form.sum()), 1), 3),
            "pb_end_minus_open_hours_quantiles": _quantile_dict(pb_diff_h),
            "n_all_sources_clean": int(all_clean.sum()),
            "pct_all_sources_clean": round(100.0 * float(all_clean.mean()), 3),
            "close_ll_gain_inj_clean": _subset_ll(inj_clean.to_numpy(bool)),
            "close_ll_gain_inj_leaked": _subset_ll(inj_leaked.to_numpy(bool)),
        },
        "fired_1pp": {
            "n_total": int(fired1.sum()),
            "n_inj_clean": int((fired1 & inj_clean.to_numpy(bool)).sum()),
            "n_inj_leaked": int((fired1 & inj_leaked.to_numpy(bool)).sum()),
            "n_pb_leaked": int((fired1 & pb_leaked.to_numpy(bool)).sum()),
            "n_all_clean": int((fired1 & all_clean.to_numpy(bool)).sum()),
            "inj_minus_open_hours_quantiles": _quantile_dict((inj_ts[fired1 & inj_cov] - op_ts[fired1 & inj_cov]).dt.total_seconds() / 3600.0),
            "all_fired": _score_subset_bets(df[fired1]),
            "dropped_inj_violators": _score_subset_bets(df[fired1 & inj_clean.to_numpy(bool)]),
            "inj_violators_only": _score_subset_bets(df[fired1 & inj_leaked.to_numpy(bool)]),
            "dropped_all_violators": _score_subset_bets(df[fired1 & all_clean.to_numpy(bool)]),
        },
        "fired_2pp": {
            "n_total": int(fired2.sum()),
            "n_inj_clean": int((fired2 & inj_clean.to_numpy(bool)).sum()),
            "n_inj_leaked": int((fired2 & inj_leaked.to_numpy(bool)).sum()),
            "n_all_clean": int((fired2 & all_clean.to_numpy(bool)).sum()),
            "all_fired": _score_subset_bets(df[fired2]),
            "dropped_inj_violators": _score_subset_bets(df[fired2 & inj_clean.to_numpy(bool)]),
            "dropped_all_violators": _score_subset_bets(df[fired2 & all_clean.to_numpy(bool)]),
        },
    }


def audit_a2_calib_control(df: pd.DataFrame, max_edge: float | None = None) -> dict:
    """(A2) Calibration-only control bet rule (1pp & 2pp) vs full GLM + Gate 5 attribution test."""
    glm_1 = grade_bet_rule(df, "p_glm", 0.01, max_edge=max_edge)
    cal_1 = grade_bet_rule(df, "p_calib", 0.01, max_edge=max_edge)
    glm_2 = grade_bet_rule(df, "p_glm", 0.02, max_edge=max_edge)
    cal_2 = grade_bet_rule(df, "p_calib", 0.02, max_edge=max_edge)

    f_glm = df["fired_glm_1pp"].to_numpy(bool)
    f_cal = df["fired_calib_1pp"].to_numpy(bool)
    both = f_glm & f_cal
    glm_only = f_glm & (~f_cal)
    cal_only = (~f_glm) & f_cal
    same_side_both = both & (df["side"].to_numpy() == df["calib_side"].to_numpy())

    ev_glm = glm_1.get("mean_ev_at_close_pct", {}).get("mean", float("nan"))
    ev_cal = cal_1.get("mean_ev_at_close_pct", {}).get("mean", float("nan"))
    delta_ev_pp = ev_glm - ev_cal if (np.isfinite(ev_glm) and np.isfinite(ev_cal)) else float("nan")

    n_glm = int(glm_1["n_bets"])
    n_cal = int(cal_1["n_bets"])
    alg_marginal_ev = (
        (n_glm * ev_glm - n_cal * ev_cal) / (n_glm - n_cal)
        if n_glm > n_cal and np.isfinite(ev_glm) and np.isfinite(ev_cal)
        else float("nan")
    )

    glm_only_score = _score_subset_bets(df[glm_only])
    glm_only_ev = glm_only_score.get("mean_ev_at_close_pct", {}).get("mean", float("nan"))

    cond_ev_beat = np.isfinite(delta_ev_pp) and delta_ev_pp >= 0.50
    cond_added_vol = (n_glm > n_cal) and (np.isfinite(glm_only_ev) and glm_only_ev >= 2.0)
    gate5_pass = bool(cond_ev_beat or cond_added_vol)

    return {
        "threshold_1pp": {
            "p_glm": glm_1,
            "p_calib": cal_1,
            "overlap": {
                "n_both_fire": int(both.sum()),
                "n_both_same_side": int(same_side_both.sum()),
                "n_glm_only": int(glm_only.sum()),
                "n_calib_only": int(cal_only.sum()),
                "both_scored_glm_side": _score_subset_bets(df[both]),
                "glm_only_scored": glm_only_score,
                "calib_only_scored": _score_subset_bets(
                    df[cal_only],
                    side_col="calib_side",
                    taken_dec_col="calib_taken_dec",
                    taken_imp_col="calib_taken_prob",
                    taken_odds_col="calib_taken_odds",
                ),
            },
            "gate5_attribution": {
                "ev_diff_glm_minus_calib_pp": round(float(delta_ev_pp), 4) if np.isfinite(delta_ev_pp) else None,
                "algebraic_added_volume_marginal_ev_pct": round(float(alg_marginal_ev), 4) if np.isfinite(alg_marginal_ev) else None,
                "glm_only_marginal_ev_pct": round(float(glm_only_ev), 4) if np.isfinite(glm_only_ev) else None,
                "beats_calib_by_ge_0_50pp": bool(cond_ev_beat),
                "added_volume_marginal_ev_ge_2_0pct": bool(cond_added_vol),
                "gate5_pass": gate5_pass,
            },
        },
        "threshold_2pp": {
            "p_glm": glm_2,
            "p_calib": cal_2,
        },
    }


def audit_a3_stratification(df: pd.DataFrame, dedup_df: pd.DataFrame) -> dict:
    """(A3) Stratify fired GLM 1pp bets by opening book, Over/Under, and taken-odds bucket."""
    book_name_map = dedup_df.set_index("book_id")["book"].to_dict()
    parent_name_map = dedup_df.set_index("parent_book_id")["parent_book_name"].to_dict()

    d = df.copy()
    d["open_book_name"] = d["open_book_id"].map(book_name_map).fillna(d["open_book_id"].astype(str))
    d["open_parent_name"] = d["open_parent_book_id"].map(parent_name_map).fillna(d["open_parent_book_name"].astype(str))

    # Full eval panel book mix
    eval_books = []
    vc_eval = d.groupby(["open_book_id", "open_book_name", "open_parent_book_id", "open_parent_name", "open_source_kind"]).size()
    for (bid, bname, pbid, pname, kind), cnt in vc_eval.sort_values(ascending=False).items():
        eval_books.append({
            "open_book_id": int(bid),
            "open_book_name": str(bname),
            "open_parent_book_id": int(pbid),
            "open_parent_name": str(pname),
            "open_source_kind": str(kind),
            "n_eval": int(cnt),
            "pct_eval": round(100.0 * float(cnt) / len(d), 2),
        })

    fired = d[d["fired_glm_1pp"]].copy()
    odds = fired["taken_odds"].to_numpy(float)
    fired["odds_bucket"] = np.where(
        odds < -115.0,
        "lt_-115",
        np.where(odds <= 115.0, "-115_to_+115", "gt_+115"),
    )

    by_book = {}
    for (bid, bname, pbid, pname, kind), g in fired.groupby(
        ["open_book_id", "open_book_name", "open_parent_book_id", "open_parent_name", "open_source_kind"],
        sort=False,
    ):
        key = f"{bname} (id={int(bid)}, parent={pname}, kind={kind})"
        by_book[key] = _score_subset_bets(g)

    by_side = {str(s): _score_subset_bets(g) for s, g in fired.groupby("side")}
    by_odds_bucket = {
        b: _score_subset_bets(fired[fired["odds_bucket"] == b])
        for b in ("lt_-115", "-115_to_+115", "gt_+115")
    }

    # Check Shin vs multiplicative de-vig on same-line fired bets with closing quotes
    sel_over = (fired["side"] == "over").to_numpy(bool)
    med_co = fired["med_close_over_at_open"].to_numpy(float)
    med_cu = fired["med_close_under_at_open"].to_numpy(float)
    same_ok = (
        fired["is_same_line"].to_numpy(bool)
        & np.isfinite(med_co)
        & np.isfinite(med_cu)
        & (np.abs(med_co) >= 100.0)
        & (np.abs(med_cu) >= 100.0)
    )
    shin_vs_mult = {}
    if int(same_ok.sum()) > 0:
        mult_side = []
        shin_side = []
        for o, u, is_o in zip(med_co[same_ok], med_cu[same_ok], sel_over[same_ok]):
            po = american_to_implied_prob(o)
            pu = american_to_implied_prob(u)
            mo, mu = devig_two_way(po, pu, method="multiplicative")
            so, su = devig_two_way(po, pu, method="shin")
            mult_side.append(mo if is_o else mu)
            shin_side.append(so if is_o else su)
        mult_arr = np.asarray(mult_side, float)
        shin_arr = np.asarray(shin_side, float)
        tdec = fired.loc[same_ok, "taken_dec"].to_numpy(float)
        shin_vs_mult = {
            "n_same_line_with_med": int(same_ok.sum()),
            "mean_ev_shin_pct": round(float(np.mean((tdec * shin_arr - 1.0) * 100.0)), 3),
            "mean_ev_multiplicative_pct": round(float(np.mean((tdec * mult_arr - 1.0) * 100.0)), 3),
            "diff_shin_minus_mult_pp": round(float(np.mean((shin_arr - mult_arr) * 100.0)), 4),
        }

    return {
        "eval_panel_open_books": eval_books,
        "fired_1pp_summary": {
            "n_bets": int(len(fired)),
            "mean_taken_odds_implied_prob": round(float(fired["taken_prob"].mean()), 4) if len(fired) else None,
            "median_taken_odds": float(fired["taken_odds"].median()) if len(fired) else None,
            "mean_taken_dec": round(float(fired["taken_dec"].mean()), 4) if len(fired) else None,
        },
        "by_opening_book": by_book,
        "by_side": by_side,
        "by_taken_odds_bucket": by_odds_bucket,
        "shin_vs_multiplicative_same_line_check": shin_vs_mult,
    }


def _clustered_logistic_slope(y: np.ndarray, p: np.ndarray, clusters: np.ndarray) -> dict:
    """Logistic calibration y ~ a + b * logit(p) with game-day-clustered sandwich SE and Student-t 95% CI."""
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), *CLIP)
    if len(y) < 2:
        return {
            "n": int(len(y)), "G": 0, "intercept": 0.0, "slope": float("nan"),
            "se_clustered": float("nan"), "ci_lo": float("nan"), "ci_hi": float("nan"),
            "sd_logit_p": float("nan"), "sd_p": float("nan"),
        }
    lp = logit_arr(p)
    X = np.column_stack([np.ones(len(y)), lp])
    beta = np.array([0.0, 1.0])
    for _ in range(50):
        pr = sigmoid_arr(X @ beta)
        w = np.clip(pr * (1.0 - pr), 1e-8, None)
        H = X.T @ (X * w[:, None]) + 1e-8 * np.eye(2)
        step = np.linalg.solve(H, X.T @ (y - pr))
        beta += step
        if np.max(np.abs(step)) < 1e-9:
            break
    pr = sigmoid_arr(X @ beta)
    w = np.clip(pr * (1.0 - pr), 1e-8, None)
    bread = np.linalg.inv(X.T @ (X * w[:, None]) + 1e-8 * np.eye(2))

    scores = X * (y - pr)[:, None]
    codes, _ = pd.factorize(clusters)
    G = int(codes.max()) + 1
    s0 = np.bincount(codes, weights=scores[:, 0], minlength=G)
    s1 = np.bincount(codes, weights=scores[:, 1], minlength=G)
    S = np.column_stack([s0, s1])
    meat = (G / max(G - 1, 1)) * (S.T @ S)
    vcov = bread @ meat @ bread
    se_slope = math.sqrt(max(float(vcov[1, 1]), 0.0))
    t_crit = float(student_t.ppf(0.975, df=max(G - 1, 1)))
    slope = float(beta[1])
    return {
        "n": int(len(y)),
        "G": int(G),
        "intercept": round(float(beta[0]), 6),
        "slope": round(slope, 6),
        "se_clustered": round(se_slope, 6),
        "ci_lo": round(slope - t_crit * se_slope, 6),
        "ci_hi": round(slope + t_crit * se_slope, 6),
        "sd_logit_p": round(float(np.std(lp, ddof=1)), 6),
        "sd_p": round(float(np.std(p, ddof=1)), 6),
    }


def audit_a4_points_slope(df: pd.DataFrame) -> dict:
    """(A4) NBA Points benchmark-relative outcome slope + fired-slice outcome check."""
    y = df["y_open"].to_numpy(float)
    dates = df["date"].to_numpy()

    res_glm = _clustered_logistic_slope(y, df["p_glm"].to_numpy(float), dates)
    res_close = _clustered_logistic_slope(y, df["p_close_target"].to_numpy(float), dates)
    res_open = _clustered_logistic_slope(y, df["p_open"].to_numpy(float), dates)
    res_calib = _clustered_logistic_slope(y, df["p_calib"].to_numpy(float), dates)

    # Clear / Hold / Kill per RUL-20261128 Section 2
    ci_includes_1 = res_glm["ci_lo"] <= 1.0 <= res_glm["ci_hi"]
    dist_to_close_in_se = abs(res_glm["slope"] - res_close["slope"]) / max(res_glm["se_clustered"], 1e-9)
    within_2se_of_pclose = dist_to_close_in_se <= 2.0
    pclose_tight_near_1 = (0.85 <= res_close["slope"] <= 1.15) and (res_close["se_clustered"] <= 0.20)
    glm_ci_excludes_1_33 = res_glm["ci_lo"] > 1.33 or res_glm["ci_hi"] < 0.75
    hard_kill = bool(pclose_tight_near_1 and glm_ci_excludes_1_33)
    clear_slope = bool((ci_includes_1 or within_2se_of_pclose) and not hard_kill)

    fired = df[df["fired_glm_1pp"]]
    fired_scored = _score_subset_bets(fired)
    y_minus_pclose_pp = fired_scored.get("y_bar_minus_p_close_bar_pp")
    fired_check_pass = bool(y_minus_pclose_pp is not None and y_minus_pclose_pp >= -3.0)

    return {
        "n": int(len(df)),
        "G": int(df["date"].nunique()),
        "outcome_slope_p_glm": res_glm,
        "outcome_slope_p_close": res_close,
        "outcome_slope_p_open": res_open,
        "outcome_slope_p_calib": res_calib,
        "benchmark_rule": {
            "ci_includes_1_0": bool(ci_includes_1),
            "dist_to_pclose_slope_in_se": round(float(dist_to_close_in_se), 4),
            "within_2se_of_pclose": bool(within_2se_of_pclose),
            "hard_kill_triggered": hard_kill,
            "slope_clear": clear_slope,
        },
        "fired_slice_check": {
            "n_bets": fired_scored.get("n_bets", 0),
            "win_rate": fired_scored.get("win_rate"),
            "mean_close_prob": fired_scored.get("mean_close_prob"),
            "y_bar_minus_p_close_bar_pp": y_minus_pclose_pp,
            "passes_ge_minus_3_0pp": fired_check_pass,
        },
    }


def audit_a5_rebounds_ece(df: pd.DataFrame) -> dict:
    """(A5) NBA Rebounds ECE_out(p_close) benchmark and excess ECE against +0.005 bar."""
    y = df["y_open"].to_numpy(float)
    p_close = df["p_close_target"].to_numpy(float)
    p_glm = df["p_glm"].to_numpy(float)
    p_cal = df["p_calib"].to_numpy(float)
    p_op = df["p_open"].to_numpy(float)
    dates = df["date"].to_numpy()

    cal_close = calibration_slope_and_ece(y, p_close)
    cal_glm = calibration_slope_and_ece(y, p_glm)
    cal_cal = calibration_slope_and_ece(y, p_cal)
    cal_op = calibration_slope_and_ece(y, p_op)

    bias_close = clustered_student_t(y - p_close, dates)
    bias_glm = clustered_student_t(y - p_glm, dates)
    excess_ece = cal_glm["ece"] - cal_close["ece"]
    excess_ece_calib = cal_cal["ece"] - cal_close["ece"]

    fired = df[df["fired_glm_1pp"]]
    fired_scored = _score_subset_bets(fired)

    return {
        "n": int(len(df)),
        "G": int(df["date"].nunique()),
        "ece_out_p_close": round(float(cal_close["ece"]), 6),
        "ece_out_p_glm": round(float(cal_glm["ece"]), 6),
        "ece_out_p_calib": round(float(cal_cal["ece"]), 6),
        "ece_out_p_open": round(float(cal_op["ece"]), 6),
        "excess_ece_glm_over_pclose": round(float(excess_ece), 6),
        "excess_ece_calib_over_pclose": round(float(excess_ece_calib), 6),
        "passes_excess_ece_le_0_005": bool(excess_ece <= 0.005),
        "mean_y_minus_mean_p_close": bias_close,
        "mean_y_minus_mean_p_glm": bias_glm,
        "outcome_slope_p_close": round(float(cal_close["slope"]), 6),
        "outcome_slope_p_glm": round(float(cal_glm["slope"]), 6),
        "fired_slice_check": {
            "n_bets": fired_scored.get("n_bets", 0),
            "win_rate": fired_scored.get("win_rate"),
            "mean_close_prob": fired_scored.get("mean_close_prob"),
            "y_bar_minus_p_close_bar_pp": fired_scored.get("y_bar_minus_p_close_bar_pp"),
            "passes_ge_minus_3_0pp": bool(
                fired_scored.get("y_bar_minus_p_close_bar_pp") is not None
                and fired_scored["y_bar_minus_p_close_bar_pp"] >= -3.0
            ),
        },
    }


def compute_recalibrated_gate_grid(
    df: pd.DataFrame,
    a1: dict,
    a2: dict,
    a4: dict,
    a5: dict,
) -> dict:
    """Grade family against all 7 layers of RUL-20261128 recalibrated gate table + Audit A1."""
    y_close = df["p_close_target"].to_numpy(float)
    p_op = df["p_open_ctrl"].to_numpy(float)
    p_cal = df["p_calib"].to_numpy(float)
    p_glm = df["p_glm"].to_numpy(float)
    dates = df["date"].to_numpy()

    ll_op = cross_entropy_vec(y_close, p_op)
    ll_cal = cross_entropy_vec(y_close, p_cal)
    ll_glm = cross_entropy_vec(y_close, p_glm)
    ll_oracle = cross_entropy_vec(y_close, y_close)

    gain_open = clustered_student_t(ll_op - ll_glm, dates)
    gain_cal = clustered_student_t(ll_cal - ll_glm, dates)
    oracle_kl = float(np.mean(ll_op - ll_oracle))
    kl_capture_pct = 100.0 * gain_open["mean"] / oracle_kl if oracle_kl > 0 else 0.0

    cal_close = calibration_slope_and_ece(y_close, p_glm)

    b1 = a2["threshold_1pp"]["p_glm"]
    ev_mean = b1.get("mean_ev_at_close_pct", {}).get("mean", float("nan"))
    ev_lo = b1.get("mean_ev_at_close_pct", {}).get("ci_lo", float("nan"))
    prob_mean = b1.get("mean_prob_clv_pp", {}).get("mean", float("nan"))
    prob_lo = b1.get("mean_prob_clv_pp", {}).get("ci_lo", float("nan"))
    roi_hi = b1.get("roi_pct", {}).get("ci_hi", float("nan"))
    n_bets = int(b1.get("n_bets", 0))
    G_bets = int(b1.get("G", 0))
    fire_wk = float(b1.get("fire_rate_per_week", 0.0))

    # Post-A1 clean-injury bet metrics
    clean_b1 = a1["fired_1pp"]["dropped_inj_violators"]
    clean_n = int(clean_b1.get("n_bets", 0))
    clean_G = int(clean_b1.get("G", 0))
    clean_ev = clean_b1.get("mean_ev_at_close_pct", {}).get("mean", float("nan"))
    clean_ev_lo = clean_b1.get("mean_ev_at_close_pct", {}).get("ci_lo", float("nan"))
    clean_prob = clean_b1.get("mean_prob_clv_pp", {}).get("mean", float("nan"))
    clean_prob_lo = clean_b1.get("mean_prob_clv_pp", {}).get("ci_lo", float("nan"))
    dates_all = pd.to_datetime(df["date"].astype(str).str[:10])
    weeks = max((int((dates_all.max() - dates_all.min()).days) + 1) / 7.0, 1e-6)
    clean_fire_wk = round(clean_n / weeks, 2)

    g1_pass = bool(
        gain_open["mean"] >= 0.00020
        and kl_capture_pct >= 10.0
        and gain_open["z"] >= 3.0
    )
    g2_pass = bool(gain_cal["mean"] >= 0.00005 and gain_cal["z"] >= 3.0)
    g3_pass = bool((0.85 <= cal_close["slope"] <= 1.20) and (cal_close["ece"] <= 0.008))
    g4_pass_raw = bool(
        np.isfinite(ev_mean) and ev_mean >= 2.00
        and np.isfinite(ev_lo) and ev_lo > 0.50
        and np.isfinite(prob_mean) and prob_mean >= 1.00
        and np.isfinite(prob_lo) and prob_lo > 0.00
    )
    g4_pass_clean = bool(
        clean_n >= 2
        and np.isfinite(clean_ev) and clean_ev >= 2.00
        and np.isfinite(clean_ev_lo) and clean_ev_lo > 0.50
        and np.isfinite(clean_prob) and clean_prob >= 1.00
        and np.isfinite(clean_prob_lo) and clean_prob_lo > 0.00
    )
    g5_pass = bool(a2["threshold_1pp"]["gate5_attribution"]["gate5_pass"])
    y_minus_pc = a4["fired_slice_check"]["y_bar_minus_p_close_bar_pp"]
    excess_ece = a5["excess_ece_glm_over_pclose"]
    roi_kill = bool(n_bets >= 100 and np.isfinite(roi_hi) and roi_hi < 0.0)
    g6_pass = bool(
        (y_minus_pc is not None and y_minus_pc >= -3.0)
        and (not roi_kill)
        and (excess_ece <= 0.005)
    )
    min_cadence = 1.0 if (np.isfinite(ev_mean) and ev_mean >= 4.0) else 3.0
    g7_pass_raw = bool(
        n_bets >= 50
        and G_bets >= 35
        and len(df) >= 10000
        and df["date"].nunique() >= 100
        and fire_wk >= min_cadence
    )
    min_cadence_clean = 1.0 if (np.isfinite(clean_ev) and clean_ev >= 4.0) else 3.0
    g7_pass_clean = bool(
        clean_n >= 50
        and clean_G >= 35
        and a1["eval_panel"]["n_all_sources_clean"] >= 10000
        and df["date"].nunique() >= 100
        and clean_fire_wk >= min_cadence_clean
    )
    a1_pass = bool(
        a1["fired_1pp"]["n_inj_leaked"] == 0
        and a1["fired_1pp"]["n_pb_leaked"] == 0
        and a1["eval_panel"]["pct_inj_covered_leaked"] == 0.0
        and a1["eval_panel"]["n_pb_end_leaked_gt_open"] == 0
    )

    return {
        "layer_1_global_close_accuracy": {
            "delta_ll_open": round(float(gain_open["mean"]), 6),
            "z_vs_open": round(float(gain_open["z"]), 3),
            "oracle_kl_nats": round(oracle_kl, 6),
            "oracle_kl_capture_pct": round(kl_capture_pct, 2),
            "pass": g1_pass,
        },
        "layer_2_feature_value_add": {
            "delta_ll_calib": round(float(gain_cal["mean"]), 6),
            "z_vs_calib": round(float(gain_cal["z"]), 3),
            "pass": g2_pass,
        },
        "layer_3_close_target_calibration": {
            "slope_close": round(float(cal_close["slope"]), 4),
            "ece_close": round(float(cal_close["ece"]), 6),
            "pass": g3_pass,
        },
        "layer_4_primary_economic_clv": {
            "raw_ev_at_close_pct": round(float(ev_mean), 3),
            "raw_ev_ci_lo_pct": round(float(ev_lo), 3),
            "raw_prob_clv_pp": round(float(prob_mean), 3),
            "raw_prob_ci_lo_pp": round(float(prob_lo), 3),
            "pass_raw_leaked": g4_pass_raw,
            "clean_n_bets": clean_n,
            "clean_ev_at_close_pct": round(float(clean_ev), 3) if np.isfinite(clean_ev) else None,
            "clean_ev_ci_lo_pct": round(float(clean_ev_lo), 3) if np.isfinite(clean_ev_lo) else None,
            "pass_post_a1_clean": g4_pass_clean,
        },
        "layer_5_control_attribution": {
            "ev_diff_pp": a2["threshold_1pp"]["gate5_attribution"]["ev_diff_glm_minus_calib_pp"],
            "glm_only_marginal_ev_pct": a2["threshold_1pp"]["gate5_attribution"]["glm_only_marginal_ev_pct"],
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
            "eval_inj_leaked_pct": a1["eval_panel"]["pct_inj_covered_leaked"],
            "fired_inj_leaked": a1["fired_1pp"]["n_inj_leaked"],
            "fired_total": a1["fired_1pp"]["n_total"],
            "pass": a1_pass,
        },
        "overall_phase2_eligible": bool(g1_pass and g2_pass and g3_pass and g4_pass_clean and g5_pass and g6_pass and g7_pass_clean and a1_pass),
    }


def run_all_audits(out_dir: Path = OUT_DIR) -> dict:
    """Run Audits A1-A5 and recalibrated gate grading on Fold 2 NBA Points and NBA Rebounds."""
    dedup_df = pd.read_csv(out_dir / "parent_book_dedup.csv")
    pts_df = pd.read_parquet(out_dir / "fold2_preds_nba_props_points.parquet")
    reb_df = pd.read_parquet(out_dir / "fold2_preds_nba_props_rebounds.parquet")

    pts_a1 = audit_a1_intraday_leakage(pts_df)
    pts_a2 = audit_a2_calib_control(pts_df)
    pts_a3 = audit_a3_stratification(pts_df, dedup_df)
    pts_a4 = audit_a4_points_slope(pts_df)
    pts_a5 = audit_a5_rebounds_ece(pts_df)
    pts_gates = compute_recalibrated_gate_grid(pts_df, pts_a1, pts_a2, pts_a4, pts_a5)

    reb_a1 = audit_a1_intraday_leakage(reb_df)
    reb_a2 = audit_a2_calib_control(reb_df)
    reb_a3 = audit_a3_stratification(reb_df, dedup_df)
    reb_a4 = audit_a4_points_slope(reb_df)
    reb_a5 = audit_a5_rebounds_ece(reb_df)
    reb_gates = compute_recalibrated_gate_grid(reb_df, reb_a1, reb_a2, reb_a4, reb_a5)

    res = {
        "nba/props/points": {
            "A1_intraday_timestamp_leakage": pts_a1,
            "A2_calibration_only_control": pts_a2,
            "A3_stratification": pts_a3,
            "A4_benchmark_relative_outcome_slope": pts_a4,
            "A5_ece_benchmark_diagnostic": pts_a5,
            "recalibrated_gate_grid": pts_gates,
        },
        "nba/props/rebounds": {
            "A1_intraday_timestamp_leakage": reb_a1,
            "A2_calibration_only_control": reb_a2,
            "A3_stratification": reb_a3,
            "A4_benchmark_relative_outcome_slope_diagnostic": reb_a4,
            "A5_ece_benchmark": reb_a5,
            "recalibrated_gate_grid": reb_gates,
        },
    }
    (out_dir / "audit_results.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return res


if __name__ == "__main__":
    out = run_all_audits()
    print(json.dumps(out, indent=2))
