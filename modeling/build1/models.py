"""Deliverables 5 & 6: Close-prediction models (GLM + LightGBM benchmark), walk-forward Fold 2 & 3,
matched controls, future-garble leakage check, bet-rule CLV/ROI grading, and pre-registered bars.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import t as student_t

from mlb_core.eval.garble import garble_columns, prediction_diff, summarize as garble_summarize
from mlb_core.odds.utils import american_to_decimal, clv_pct_from_prices
from modeling.build1.datasets import (
    CLIP,
    SERIES_META,
    assert_open_asof_discipline,
    build_nba_pit_features,
    build_nhl_pit_features,
    logit_arr,
    sigmoid_arr,
)

SHARED_OPEN_FEATURES = [
    "z_open",
    "open_hold",
    "open_lead_hours",
    "open_is_dfs",
    "open_is_exchange",
    "has_form",
    "z_form_l10",
    "z_form_l5",
    "n_prior_games_log",
    "usage_ratio",
    "rest_days",
    "is_b2b",
    "games_in_7d",
    "is_home",
]

NBA_OUTSIDE_FEATURES = [
    "inj_covered",
    "own_inj_listed",
    "own_inj_q_or_worse",
    "team_out_count",
    "team_q_count",
    "team_missing_min_l10",
]

NFL_INJURY_BASE_FEATURES = [
    "inj_covered",
    "own_inj_listed",
    "own_inj_q_or_worse",
    "own_prac_dnp_or_lp",
    "team_out_count",
    "team_q_count",
    "team_missing_min_l10",
]

NFL_INJURY_QB_FEATURES = NFL_INJURY_BASE_FEATURES + [
    "qb_inj_q_or_worse",
    "qb_prac_dnp_or_lp",
]

NHL_SOG_FEATURES = [
    "sog_per60_l20",
    "opp_sa_l10",
    "opp_ga_l10",
    "opp_goalie_sv_pct_l10",
]

NHL_ASSISTS_FEATURES = [
    "prim_ast_l10",
    "sec_ast_l10",
    "primary_share_l20",
    "opp_sa_l10",
    "opp_ga_l10",
    "opp_goalie_sv_pct_l10",
]

HALF_LIFE_GRID = (180.0, 270.0, 365.0)
GLM_GRID = (
    (30.0, 100.0),
    (100.0, 300.0),
    (300.0, 1000.0),
    (1000.0, 3000.0),
    (3000.0, 10000.0),
)
LGB_ROUNDS_GRID = (40, 80, 140, 220)

MIN_BOOK_OBS_TRAIN = 200


def family_feature_names(series: str) -> list[str]:
    if series.startswith("nba/"):
        return SHARED_OPEN_FEATURES + NBA_OUTSIDE_FEATURES
    if series.startswith("nfl/props/"):
        if series in {
            "nfl/props/receiving-yards",
            "nfl/props/receptions",
            "nfl/props/rushing-attempts",
            "nfl/props/rushing-yards",
        }:
            return SHARED_OPEN_FEATURES + NFL_INJURY_QB_FEATURES
        return SHARED_OPEN_FEATURES + NFL_INJURY_BASE_FEATURES
    if series == "nhl/props/assists":
        return SHARED_OPEN_FEATURES + NHL_ASSISTS_FEATURES
    return SHARED_OPEN_FEATURES + NHL_SOG_FEATURES


def _add_open_kind_flags(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    kind = out["open_source_kind"].astype(str)
    out["open_is_dfs"] = (kind == "dfs").astype(float)
    out["open_is_exchange"] = (kind == "exchange").astype(float)
    return out


def compute_sample_weights(
    df: pd.DataFrame,
    ref_date: str,
    half_life_days: float,
) -> np.ndarray:
    """Argon depth-and-decay weights: (n_close_parent_books - 1) * 2^(-age_days / half_life)."""
    dt_row = pd.to_datetime(df["date"].astype(str).str[:10])
    dt_ref = pd.Timestamp(str(ref_date)[:10])
    age_days = np.maximum((dt_ref - dt_row).dt.days.to_numpy(dtype=float), 0.0)
    decay = np.exp(-math.log(2.0) * age_days / float(half_life_days))
    depth = np.maximum(df["n_close_parent_books"].to_numpy(dtype=float) - 1.0, 1.0)
    w = depth * decay
    return w / np.mean(w) if len(w) and np.mean(w) > 0 else w


def fit_line_shift_scale(train_df: pd.DataFrame) -> float:
    """Estimate PIT logit shift per unit line move strictly from training rows."""
    # Prefer rows that have both open_line closing quotes (>=2 books) and shifted close_modal_line
    sub = train_df[
        (~train_df["is_same_line"])
        & (train_df["n_close_at_open"] >= 2)
        & train_df["p_close_at_open"].notna()
        & train_df["p_close_modal"].notna()
    ]
    if len(sub) >= 50:
        dx = sub["line_move"].to_numpy(dtype=float)
        dz = logit_arr(sub["p_close_at_open"]) - logit_arr(sub["p_close_modal"])
        denom = float(np.sum(dx * dx))
        if denom > 1e-6:
            slope = float(np.sum(dx * dz) / denom)
            return float(np.clip(slope, 0.05, 3.0))

    # Fallback: logistic slope of y_open on (close_modal_line - open_line) with offset logit(p_close_modal)
    sub2 = train_df[train_df["y_open"].notna() & train_df["p_close_modal"].notna()]
    if len(sub2) >= 100:
        dx = sub2["line_move"].to_numpy(dtype=float)
        if np.std(dx) > 1e-4:
            # 1D grid/Newton for y ~ sigmoid(logit(p_close_modal) + b * dx)
            off = logit_arr(sub2["p_close_modal"])
            y = sub2["y_open"].to_numpy(dtype=float)
            b = 0.5
            for _ in range(25):
                p = sigmoid_arr(off + b * dx)
                w = p * (1.0 - p)
                g = float(np.sum(dx * (y - p)))
                h = float(np.sum((dx ** 2) * w)) + 1.0
                b += g / h
            return float(np.clip(b, 0.05, 3.0))
    return 0.50


def attach_close_target(
    df: pd.DataFrame,
    line_shift_beta: float,
    min_n_close_at_open: int = 3,
) -> pd.Series:
    """Construct closing consensus probability target at `open_line` without future-conditioning bias."""
    p_modal = np.clip(df["p_close_modal"].to_numpy(dtype=float), *CLIP)
    p_at_open = df["p_close_at_open"].to_numpy(dtype=float)
    n_at_open = df["n_close_at_open"].to_numpy(dtype=int)
    same = df["is_same_line"].to_numpy(dtype=bool)
    dline = df["line_move"].to_numpy(dtype=float)

    adj = sigmoid_arr(logit_arr(p_modal) + float(line_shift_beta) * dline)
    min_n = max(int(min_n_close_at_open), 1)
    target = np.where(
        same,
        p_modal,
        np.where((n_at_open >= min_n) & np.isfinite(p_at_open), np.clip(p_at_open, *CLIP), adj),
    )
    return pd.Series(np.clip(target, *CLIP), index=df.index, name="p_close_target")


class WeightedOffsetGLM:
    """Weighted L2-regularized soft-label logistic regression with fixed log-odds offset."""

    def __init__(self, penalty: np.ndarray, max_iter: int = 60):
        self.pen = np.concatenate([[1e-2], np.asarray(penalty, dtype=float)])
        self.max_iter = max_iter
        self.w: np.ndarray | None = None
        self.mu: np.ndarray | None = None
        self.sd: np.ndarray | None = None

    def _design(self, X: np.ndarray, fit: bool) -> np.ndarray:
        if fit:
            self.mu = np.mean(X, axis=0)
            self.sd = np.maximum(np.std(X, axis=0), 1e-6)
        return np.column_stack([np.ones(len(X)), (X - self.mu) / self.sd])

    def fit(self, X: np.ndarray, target: np.ndarray, offset: np.ndarray, weights: np.ndarray) -> "WeightedOffsetGLM":
        Xb = self._design(np.asarray(X, dtype=float), fit=True)
        y = np.asarray(target, dtype=float)
        off = np.asarray(offset, dtype=float)
        sw = np.asarray(weights, dtype=float)
        w = np.zeros(Xb.shape[1], dtype=float)

        def obj(wv: np.ndarray) -> float:
            eta = off + Xb @ wv
            ll = np.sum(sw * (np.logaddexp(0.0, eta) - y * eta))
            return float(ll + 0.5 * np.sum(self.pen * (wv ** 2)))

        cur = obj(w)
        for _ in range(self.max_iter):
            p = sigmoid_arr(off + Xb @ w)
            grad = Xb.T @ (sw * (y - p)) - self.pen * w
            wt = sw * np.clip(p * (1.0 - p), 1e-8, None)
            H = (Xb * wt[:, None]).T @ Xb + np.diag(self.pen)
            step = np.linalg.solve(H, grad)
            t = 1.0
            new = cur
            while t > 1e-4:
                new = obj(w + t * step)
                if new <= cur + 1e-12:
                    break
                t *= 0.5
            w = w + t * step
            if abs(cur - new) < 1e-9 * max(1.0, abs(cur)):
                break
            cur = new
        self.w = w
        return self

    def predict(self, X: np.ndarray, offset: np.ndarray) -> np.ndarray:
        Xb = self._design(np.asarray(X, dtype=float), fit=False)
        return np.clip(sigmoid_arr(np.asarray(offset, dtype=float) + Xb @ self.w), *CLIP)


@dataclass
class DesignPreprocessor:
    """Training-only median imputation and opening parent-book identity encoding."""

    feature_cols: list[str]
    medians: dict[str, float]
    book_ids: list[int]

    @classmethod
    def fit(cls, train_df: pd.DataFrame, feature_cols: list[str]) -> "DesignPreprocessor":
        medians = {}
        for c in feature_cols:
            vals = pd.to_numeric(train_df[c], errors="coerce")
            med = float(vals.median()) if vals.notna().any() else 0.0
            medians[c] = med
        vc = train_df["open_parent_book_id"].value_counts()
        book_ids = sorted(int(k) for k, v in vc.items() if pd.notna(k) and int(v) >= MIN_BOOK_OBS_TRAIN)
        return cls(feature_cols=list(feature_cols), medians=medians, book_ids=book_ids)

    def transform_glm(self, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        """Return (X_matrix, is_book_col_mask) with training medians filled."""
        cols = []
        is_book = []
        for c in self.feature_cols:
            v = pd.to_numeric(df[c], errors="coerce").fillna(self.medians[c]).to_numpy(dtype=float)
            cols.append(v)
            is_book.append(False)
        opb = pd.to_numeric(df["open_parent_book_id"], errors="coerce").fillna(-1).astype(int).to_numpy()
        for bid in self.book_ids:
            cols.append((opb == bid).astype(float))
            is_book.append(True)
        return np.column_stack(cols), np.asarray(is_book, dtype=bool)

    def transform_lgb(self, df: pd.DataFrame) -> tuple[pd.DataFrame, list[int]]:
        """Return DataFrame preserving NaNs for LightGBM plus monotone constraint vector."""
        out = pd.DataFrame(index=df.index)
        mono = []
        for c in self.feature_cols:
            out[c] = pd.to_numeric(df[c], errors="coerce").to_numpy(dtype=float)
            if c in ("z_form_l10", "z_form_l5"):
                mono.append(1)
            elif c == "own_inj_q_or_worse":
                mono.append(-1)
            else:
                mono.append(0)
        opb = pd.to_numeric(df["open_parent_book_id"], errors="coerce").fillna(-1).astype(int).to_numpy()
        for bid in self.book_ids:
            out[f"open_bk_{bid}"] = (opb == bid).astype(float)
            mono.append(0)
        return out, mono


def cross_entropy_vec(target: np.ndarray, p: np.ndarray) -> np.ndarray:
    t = np.clip(np.asarray(target, dtype=float), *CLIP)
    q = np.clip(np.asarray(p, dtype=float), *CLIP)
    return -(t * np.log(q) + (1.0 - t) * np.log(1.0 - q))


def _fit_calibration_only(
    train_df: pd.DataFrame,
    target: np.ndarray,
    weights: np.ndarray,
) -> WeightedOffsetGLM:
    # Model: logit(p) = logit(p_open) + a + (b - 1) * logit(p_open) = a + b * logit(p_open)
    X = train_df[["z_open"]].to_numpy(dtype=float)
    off = train_df["z_open"].to_numpy(dtype=float)
    return WeightedOffsetGLM(penalty=np.array([1.0])).fit(X, target, off, weights)


def _fit_lgb_model(
    X_tr: pd.DataFrame,
    y_tr: np.ndarray,
    off_tr: np.ndarray,
    w_tr: np.ndarray,
    mono: list[int],
    num_boost_round: int,
    seed: int = 42,
) -> lgb.Booster:
    ds = lgb.Dataset(X_tr, label=y_tr, weight=w_tr, init_score=off_tr, free_raw_data=False)
    params = {
        "objective": "xentropy",
        "learning_rate": 0.03,
        "max_depth": 3,
        "num_leaves": 7,
        "min_child_samples": 500,
        "lambda_l2": 50.0,
        "feature_fraction": 0.8,
        "bagging_fraction": 0.8,
        "bagging_freq": 1,
        "monotone_constraints": mono,
        "deterministic": True,
        "seed": seed,
        "n_jobs": 1,
        "verbose": -1,
    }
    return lgb.train(params, ds, num_boost_round=int(num_boost_round))


def _predict_lgb(bst: lgb.Booster, X_te: pd.DataFrame, off_te: np.ndarray) -> np.ndarray:
    raw = bst.predict(X_te, raw_score=True)
    return np.clip(sigmoid_arr(off_te + raw), *CLIP)


def assert_strictly_chronological(train_df: pd.DataFrame, eval_df: pd.DataFrame, label: str = "fold") -> None:
    if len(train_df) == 0 or len(eval_df) == 0:
        raise ValueError(f"{label}: empty split (train={len(train_df)}, eval={len(eval_df)})")
    max_tr = str(train_df["date"].max())
    min_ev = str(eval_df["date"].min())
    if max_tr >= min_ev:
        raise AssertionError(f"Leakage guard ({label}): max(train_date)={max_tr} >= min(grade_date)={min_ev}")


def fit_predict_walkforward_fold(
    df: pd.DataFrame,
    series: str,
    fit_end_date: str,
    val_start_date: str,
    grade_start_date: str,
    grade_end_date: str,
    fold_name: str,
) -> tuple[pd.DataFrame, dict]:
    """Chronological expanding-window fold: tune on [val_start..fit_end], refit <= fit_end, grade untouched."""
    d = _add_open_kind_flags(df)
    dates = d["date"].astype(str).str[:10]

    train_full = d[(dates <= fit_end_date) & d["passes_train_depth"]].copy()
    tr_inner = train_full[dates.loc[train_full.index] < val_start_date].copy()
    va_inner = train_full[(dates.loc[train_full.index] >= val_start_date) & d.loc[train_full.index, "passes_eval_depth"]].copy()

    grade_all = d[(dates >= grade_start_date) & (dates <= grade_end_date)].copy()
    grade_eval = grade_all[grade_all["passes_eval_depth"]].copy()
    grade_thin3 = grade_all[grade_all["is_thin_3book_era"]].copy()

    assert_strictly_chronological(tr_inner, va_inner, f"{fold_name}_inner")
    assert_strictly_chronological(train_full, grade_eval, f"{fold_name}_outer")
    asof_audit = None
    if series.startswith("nba/"):
        assert_open_asof_discipline(train_full, label=f"{series}:{fold_name}:train")
        asof_audit = assert_open_asof_discipline(grade_eval, label=f"{series}:{fold_name}:eval")

    feat_cols = family_feature_names(series)

    # Inner validation tuning: half-life, GLM penalties, and LightGBM rounds
    beta_in = fit_line_shift_scale(tr_inner)
    y_tr_in = attach_close_target(tr_inner, beta_in).to_numpy(dtype=float)
    y_va_in = attach_close_target(va_inner, beta_in).to_numpy(dtype=float)
    prep_in = DesignPreprocessor.fit(tr_inner, feat_cols)
    X_tr_glm, is_bk = prep_in.transform_glm(tr_inner)
    X_va_glm, _ = prep_in.transform_glm(va_inner)
    off_tr_in = tr_inner["z_open"].to_numpy(dtype=float)
    off_va_in = va_inner["z_open"].to_numpy(dtype=float)

    X_tr_lgb, mono = prep_in.transform_lgb(tr_inner)
    X_va_lgb, _ = prep_in.transform_lgb(va_inner)

    best_glm_loss = float("inf")
    best_glm_hp = (HALF_LIFE_GRID[1], GLM_GRID[2][0], GLM_GRID[2][1])
    best_lgb_loss = float("inf")
    best_lgb_hp = (HALF_LIFE_GRID[1], LGB_ROUNDS_GRID[1])

    val_ref_date = str(tr_inner["date"].max())
    for hl in HALF_LIFE_GRID:
        w_in = compute_sample_weights(tr_inner, val_ref_date, hl)
        for lam_m, lam_b in GLM_GRID:
            pen = np.where(is_bk, lam_b, lam_m)
            mdl = WeightedOffsetGLM(pen).fit(X_tr_glm, y_tr_in, off_tr_in, w_in)
            p_va = mdl.predict(X_va_glm, off_va_in)
            ll = float(np.mean(cross_entropy_vec(y_va_in, p_va)))
            if ll < best_glm_loss:
                best_glm_loss = ll
                best_glm_hp = (hl, lam_m, lam_b)

        for n_rnd in LGB_ROUNDS_GRID:
            bst = _fit_lgb_model(X_tr_lgb, y_tr_in, off_tr_in, w_in, mono, n_rnd)
            p_va = _predict_lgb(bst, X_va_lgb, off_va_in)
            ll = float(np.mean(cross_entropy_vec(y_va_in, p_va)))
            if ll < best_lgb_loss:
                best_lgb_loss = ll
                best_lgb_hp = (hl, n_rnd)

    # Refit on full fit window (<= fit_end_date) with tuned hyperparameters
    beta_full = fit_line_shift_scale(train_full)
    y_tr_full = attach_close_target(train_full, beta_full).to_numpy(dtype=float)
    prep_full = DesignPreprocessor.fit(train_full, feat_cols)
    X_tr_f_glm, is_bk_f = prep_full.transform_glm(train_full)
    X_te_f_glm, _ = prep_full.transform_glm(grade_eval)
    off_tr_f = train_full["z_open"].to_numpy(dtype=float)
    off_te_f = grade_eval["z_open"].to_numpy(dtype=float)

    hl_glm, lam_m, lam_b = best_glm_hp
    w_glm = compute_sample_weights(train_full, fit_end_date, hl_glm)
    pen_f = np.where(is_bk_f, lam_b, lam_m)
    glm_full = WeightedOffsetGLM(pen_f).fit(X_tr_f_glm, y_tr_full, off_tr_f, w_glm)
    cal_full = _fit_calibration_only(train_full, y_tr_full, w_glm)

    hl_lgb, n_rnd = best_lgb_hp
    w_lgb = compute_sample_weights(train_full, fit_end_date, hl_lgb)
    X_tr_f_lgb, mono_f = prep_full.transform_lgb(train_full)
    X_te_f_lgb, _ = prep_full.transform_lgb(grade_eval)
    lgb_full = _fit_lgb_model(X_tr_f_lgb, y_tr_full, off_tr_f, w_lgb, mono_f, n_rnd)

    out = grade_eval.copy()
    out["p_close_target"] = attach_close_target(grade_eval, beta_full).to_numpy(dtype=float)
    out["p_open_ctrl"] = np.clip(grade_eval["p_open"].to_numpy(dtype=float), *CLIP)
    out["p_calib"] = cal_full.predict(grade_eval[["z_open"]].to_numpy(dtype=float), off_te_f)
    out["p_glm"] = glm_full.predict(X_te_f_glm, off_te_f)
    out["p_lgb"] = _predict_lgb(lgb_full, X_te_f_lgb, off_te_f)

    # Extract top GLM coefficients for interpretability
    coef_names = ["intercept"] + prep_full.feature_cols + [f"open_bk_{b}" for b in prep_full.book_ids]
    coefs = {nm: round(float(val), 5) for nm, val in zip(coef_names, glm_full.w)}

    meta = {
        "fold": fold_name,
        "series": series,
        "fit_end_date": fit_end_date,
        "val_start_date": val_start_date,
        "grade_start_date": grade_start_date,
        "grade_end_date": grade_end_date,
        "max_train_date": str(train_full["date"].max()),
        "min_grade_date": str(grade_eval["date"].min()),
        "n_train_full": int(len(train_full)),
        "n_train_inner": int(len(tr_inner)),
        "n_val_inner": int(len(va_inner)),
        "n_grade_eval": int(len(grade_eval)),
        "n_grade_thin3": int(len(grade_thin3)),
        "G_grade_eval": int(grade_eval["date"].nunique()),
        "line_shift_beta": round(float(beta_full), 4),
        "tuned_glm_hp": {"half_life": hl_glm, "lam_main": lam_m, "lam_book": lam_b, "val_ce": round(best_glm_loss, 6)},
        "tuned_lgb_hp": {"half_life": hl_lgb, "num_boost_round": n_rnd, "val_ce": round(best_lgb_loss, 6)},
        "glm_top_coefs": dict(sorted(coefs.items(), key=lambda kv: -abs(kv[1]))[:12]),
        "open_asof_audit": asof_audit,
    }
    return out, meta


# ---------------------------------------------------------------------------- metrics & CIs
def clustered_student_t(x: np.ndarray, clusters: np.ndarray) -> dict:
    """Clustered mean, SE, z, and Student-t 95% CI on G - 1 degrees of freedom."""
    x = np.asarray(x, dtype=float)
    ok = np.isfinite(x)
    x = x[ok]
    cl = np.asarray(clusters)[ok]
    n = len(x)
    if n < 2:
        return {"n": int(n), "G": 0, "mean": float("nan"), "se": float("nan"), "z": float("nan"), "ci_lo": float("nan"), "ci_hi": float("nan")}
    codes, _ = pd.factorize(cl)
    G = int(codes.max()) + 1
    m = float(np.mean(x))
    if G < 2:
        return {"n": int(n), "G": G, "mean": m, "se": float("nan"), "z": float("nan"), "ci_lo": float("nan"), "ci_hi": float("nan")}
    s = np.bincount(codes, weights=x - m, minlength=G)
    se = math.sqrt(float(np.sum(s ** 2)) * G / (G - 1)) / n
    t_crit = float(student_t.ppf(0.975, df=G - 1))
    return {
        "n": int(n),
        "G": int(G),
        "mean": m,
        "se": se,
        "z": (m / se) if se > 0 else float("nan"),
        "ci_lo": m - t_crit * se,
        "ci_hi": m + t_crit * se,
    }


def calibration_slope_and_ece(y: np.ndarray, p: np.ndarray, bins: int = 10) -> dict:
    """Logistic calibration slope (y ~ a + b*logit(p)) and 10-bin ECE."""
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), *CLIP)
    if len(y) < 2:
        return {"intercept": 0.0, "slope": float("nan"), "ece": float("nan")}
    lp = logit_arr(p)
    X = np.column_stack([np.ones(len(y)), lp])
    beta = np.array([0.0, 1.0])
    for _ in range(40):
        pr = sigmoid_arr(X @ beta)
        w = np.clip(pr * (1.0 - pr), 1e-8, None)
        H = X.T @ (X * w[:, None]) + 1e-6 * np.eye(2)
        step = np.linalg.solve(H, X.T @ (y - pr))
        beta += step
        if np.max(np.abs(step)) < 1e-8:
            break
    # 10-bin ECE
    edges = np.linspace(0.0, 1.0, bins + 1)
    ece = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p <= hi if hi == 1.0 else p < hi)
        if m.any():
            ece += float(m.mean()) * abs(float(p[m].mean()) - float(y[m].mean()))
    return {"intercept": float(beta[0]), "slope": float(beta[1]), "ece": float(ece)}


def grade_close_predictions(scored_df: pd.DataFrame, model_col: str) -> dict:
    """Grade close-prediction log-loss vs both controls, binary outcome LL, slope, ECE."""
    y_close = scored_df["p_close_target"].to_numpy(dtype=float)
    y_bin = scored_df["y_open"].to_numpy(dtype=float)
    dates = scored_df["date"].to_numpy()

    p_m = scored_df[model_col].to_numpy(dtype=float)
    p_op = scored_df["p_open_ctrl"].to_numpy(dtype=float)
    p_cal = scored_df["p_calib"].to_numpy(dtype=float)
    p_glm = scored_df["p_glm"].to_numpy(dtype=float)

    ll_m = cross_entropy_vec(y_close, p_m)
    ll_op = cross_entropy_vec(y_close, p_op)
    ll_cal = cross_entropy_vec(y_close, p_cal)
    ll_glm = cross_entropy_vec(y_close, p_glm)

    # Positive gain = model beats control (lower log-loss)
    gain_vs_open = clustered_student_t(ll_op - ll_m, dates)
    gain_vs_calib = clustered_student_t(ll_cal - ll_m, dates)
    gain_vs_glm = clustered_student_t(ll_glm - ll_m, dates)

    # Same-line exact subset
    same = scored_df["is_same_line"].to_numpy(dtype=bool)
    gain_vs_open_same = clustered_student_t((ll_op - ll_m)[same], dates[same]) if same.sum() >= 10 else {}
    gain_vs_calib_same = clustered_student_t((ll_cal - ll_m)[same], dates[same]) if same.sum() >= 10 else {}

    # Realized binary outcome LL (against y_open)
    bin_ll_m = cross_entropy_vec(y_bin, p_m)
    bin_ll_op = cross_entropy_vec(y_bin, p_op)
    bin_ll_cal = cross_entropy_vec(y_bin, p_cal)
    bin_gain_vs_open = clustered_student_t(bin_ll_op - bin_ll_m, dates)
    bin_gain_vs_calib = clustered_student_t(bin_ll_cal - bin_ll_m, dates)

    cal_vs_outcome = calibration_slope_and_ece(y_bin, p_m)
    cal_vs_close = calibration_slope_and_ece(y_close, p_m)

    return {
        "model": model_col,
        "n": int(len(scored_df)),
        "G": int(scored_df["date"].nunique()),
        "ce_model": float(np.mean(ll_m)),
        "ce_open": float(np.mean(ll_op)),
        "ce_calib": float(np.mean(ll_cal)),
        "gain_vs_open": gain_vs_open,
        "gain_vs_calib": gain_vs_calib,
        "gain_vs_glm": gain_vs_glm,
        "same_line_n": int(same.sum()),
        "same_line_gain_vs_open": gain_vs_open_same,
        "same_line_gain_vs_calib": gain_vs_calib_same,
        "bin_gain_vs_open": bin_gain_vs_open,
        "bin_gain_vs_calib": bin_gain_vs_calib,
        "cal_vs_outcome": cal_vs_outcome,
        "cal_vs_close": cal_vs_close,
    }


def grade_bet_rule(
    scored_df: pd.DataFrame,
    model_col: str,
    threshold: float,
    max_edge: float | None = None,
    include_line_move_at_open: bool = False,
) -> dict:
    """Grade bet rule: bet when predicted close beats available opening implied prob by >= threshold (<= max_edge)."""
    p_hat = scored_df[model_col].to_numpy(dtype=float)
    imp_o = scored_df["imp_open_over"].to_numpy(dtype=float)
    imp_u = scored_df["imp_open_under"].to_numpy(dtype=float)
    dec_o = scored_df["dec_open_over"].to_numpy(dtype=float)
    dec_u = scored_df["dec_open_under"].to_numpy(dtype=float)
    p_close = scored_df["p_close_target"].to_numpy(dtype=float)
    y_bin = scored_df["y_open"].to_numpy(dtype=float)

    edge_o = p_hat - imp_o
    edge_u = (1.0 - p_hat) - imp_u
    bet_over = edge_o >= edge_u
    best_edge = np.where(bet_over, edge_o, edge_u)
    fire = best_edge >= float(threshold)
    n_over_cap = 0
    if max_edge is not None:
        n_over_cap = int((best_edge > float(max_edge)).sum())
        fire = fire & (best_edge <= float(max_edge))

    dates_all = pd.to_datetime(scored_df["date"].astype(str).str[:10])
    span_days = max(int((dates_all.max() - dates_all.min()).days) + 1, 1) if len(dates_all) else 1
    weeks = span_days / 7.0

    n_fire = int(fire.sum())
    if n_fire == 0:
        return {
            "model": model_col,
            "threshold": threshold,
            "n_bets": 0,
            "G": 0,
            "fire_rate_per_week": 0.0,
        }

    sel_over = bet_over[fire]
    taken_dec = np.where(sel_over, dec_o[fire], dec_u[fire])
    taken_imp = np.where(sel_over, imp_o[fire], imp_u[fire])
    close_prob = np.where(sel_over, p_close[fire], 1.0 - p_close[fire])
    won = np.where(sel_over, y_bin[fire] == 1.0, y_bin[fire] == 0.0)
    ret = np.where(won, taken_dec - 1.0, -1.0)

    # Realized CLV:
    # (1) prob_clv_pp: (p_close_side - imp_open_side) * 100
    # (2) ev_at_close_pct: (dec_open_side * p_close_side - 1.0) * 100  (exact price vs fair close ratio!)
    prob_clv_pp = (close_prob - taken_imp) * 100.0
    ev_at_close_pct = (taken_dec * close_prob - 1.0) * 100.0

    # (3) price CLV vs closing median sportsbook odds on same open line (where quoted)
    taken_open_am = np.where(
        sel_over,
        scored_df["open_over_odds"].to_numpy(dtype=float)[fire],
        scored_df["open_under_odds"].to_numpy(dtype=float)[fire],
    )
    med_cl_am = np.where(
        sel_over,
        scored_df["med_close_over_at_open"].to_numpy(dtype=float)[fire],
        scored_df["med_close_under_at_open"].to_numpy(dtype=float)[fire],
    )
    pair_ok = (
        np.ones(n_fire, dtype=bool)
        if include_line_move_at_open
        else scored_df["is_same_line"].to_numpy(dtype=bool)[fire]
    )
    same_mask = (
        pair_ok
        & np.isfinite(med_cl_am)
        & (np.abs(med_cl_am) >= 100.0)
        & (np.abs(taken_open_am) >= 100.0)
    )
    price_clv_med = np.array([
        clv_pct_from_prices(o, c) if ok else np.nan
        for o, c, ok in zip(taken_open_am, med_cl_am, same_mask)
    ], dtype=float)

    fire_dates = scored_df["date"].to_numpy()[fire]
    return {
        "model": model_col,
        "threshold": threshold,
        "max_edge": max_edge,
        "n_over_cap": n_over_cap,
        "n_bets": n_fire,
        "G": int(pd.Series(fire_dates).nunique()),
        "fire_rate_per_week": round(n_fire / max(weeks, 1e-6), 2),
        "win_rate": round(float(np.mean(won)), 4),
        "mean_prob_clv_pp": clustered_student_t(prob_clv_pp, fire_dates),
        "mean_ev_at_close_pct": clustered_student_t(ev_at_close_pct, fire_dates),
        "mean_price_clv_vs_med_pct": clustered_student_t(price_clv_med, fire_dates),
        "roi_pct": clustered_student_t(ret * 100.0, fire_dates),
    }


def build_fold2_export_frame(scored_df: pd.DataFrame, max_edge: float | None = None) -> pd.DataFrame:
    """Attach canonical bet-rule side, taken odds/prob, close target, and outcome columns for export."""
    out = scored_df.copy()
    imp_o = out["imp_open_over"].to_numpy(dtype=float)
    imp_u = out["imp_open_under"].to_numpy(dtype=float)
    dec_o = out["dec_open_over"].to_numpy(dtype=float)
    dec_u = out["dec_open_under"].to_numpy(dtype=float)
    odds_o = out["open_over_odds"].to_numpy(dtype=float)
    odds_u = out["open_under_odds"].to_numpy(dtype=float)
    y_bin = out["y_open"].to_numpy(dtype=float)

    cap = float(max_edge) if max_edge is not None else float("inf")
    for prefix, col, is_primary in (("", "p_glm", True), ("calib_", "p_calib", False)):
        p_hat = out[col].to_numpy(dtype=float)
        edge_o = p_hat - imp_o
        edge_u = (1.0 - p_hat) - imp_u
        bet_over = edge_o >= edge_u
        best_edge = np.where(bet_over, edge_o, edge_u)
        side = np.where(bet_over, "over", "under")
        taken_odds = np.where(bet_over, odds_o, odds_u)
        taken_prob = np.where(bet_over, imp_o, imp_u)
        taken_dec = np.where(bet_over, dec_o, dec_u)
        if is_primary:
            out["side"] = side
            out["taken_odds"] = taken_odds
            out["taken_prob"] = taken_prob
            out["taken_dec"] = taken_dec
            out["edge_glm"] = best_edge
            out["fired_glm_1pp"] = (best_edge >= 0.01) & (best_edge <= cap)
            out["fired_glm_2pp"] = (best_edge >= 0.02) & (best_edge <= cap)
            out["outcome"] = y_bin
            out["outcome_taken"] = np.where(bet_over, y_bin == 1.0, y_bin == 0.0).astype(float)
            out["p_close"] = out["p_close_target"].to_numpy(dtype=float)
        else:
            out[f"{prefix}side"] = side
            out[f"{prefix}taken_odds"] = taken_odds
            out[f"{prefix}taken_prob"] = taken_prob
            out[f"{prefix}taken_dec"] = taken_dec
            out["edge_calib"] = best_edge
            out["fired_calib_1pp"] = (best_edge >= 0.01) & (best_edge <= cap)
            out["fired_calib_2pp"] = (best_edge >= 0.02) & (best_edge <= cap)
    return out


def evaluate_family_verdict(
    fold2_glm: dict,
    fold2_lgb: dict,
    fold2_bet1_glm: dict,
    fold3_glm: dict | None,
    fold2_bet1_lgb: dict | None = None,
    fold3_lgb: dict | None = None,
) -> dict:
    """Evaluate ship rule (GLM vs LightGBM) and pre-registered Pass / Hard-Kill bars."""
    # Ship rule: ship GLM unless LightGBM clears paired log-loss by >= +0.0010 nats, z >= 2.0, slope in [0.75, 1.33]
    lgb_gain_vs_glm = fold2_lgb["gain_vs_glm"]
    lgb_slope = fold2_lgb["cal_vs_outcome"]["slope"]
    lgb_wins = (
        lgb_gain_vs_glm["mean"] >= 0.0010
        and lgb_gain_vs_glm["z"] >= 2.0
        and (0.75 <= lgb_slope <= 1.33)
    )
    shipped_model = "p_lgb" if lgb_wins else "p_glm"
    rep = fold2_lgb if lgb_wins else fold2_glm
    fold2_bet1 = (fold2_bet1_lgb or fold2_bet1_glm) if lgb_wins else fold2_bet1_glm
    fold3_rep = (fold3_lgb or fold3_glm) if lgb_wins else fold3_glm

    slope = rep["cal_vs_outcome"]["slope"]
    ece = rep["cal_vs_outcome"]["ece"]
    z_vs_open = rep["gain_vs_open"]["z"]
    d_vs_open = rep["gain_vs_open"]["mean"]
    z_vs_calib = rep["gain_vs_calib"]["z"]
    d_vs_calib = rep["gain_vs_calib"]["mean"]

    clv_ci_lo = fold2_bet1.get("mean_ev_at_close_pct", {}).get("ci_lo", float("nan"))
    clv_mean = fold2_bet1.get("mean_ev_at_close_pct", {}).get("mean", float("nan"))
    fire_wk = fold2_bet1.get("fire_rate_per_week", 0.0)

    # Pre-registered Hard Kill conditions
    kill_reasons = []
    if not (0.75 <= slope <= 1.33):
        kill_reasons.append(f"slope_outside_band ({slope:.3f})")
    if ece > 0.015:
        kill_reasons.append(f"ece_gt_0.015 ({ece:.4f})")
    if not np.isfinite(z_vs_calib) or z_vs_calib < 1.0:
        kill_reasons.append(f"z_vs_calib_lt_1.0 ({z_vs_calib:.2f})")
    if fold2_bet1.get("n_bets", 0) > 0 and (not np.isfinite(clv_mean) or clv_mean < 0.0):
        kill_reasons.append(f"negative_mean_clv ({clv_mean:.3f}%)")

    # Pre-registered Pass conditions
    pass_checks = {
        "fold2_n_ge_2000": rep["n"] >= 2000,
        "fold2_G_ge_60": rep["G"] >= 60,
        "gain_vs_open_ge_0.0015_and_z_ge_2": (d_vs_open >= 0.0015 and z_vs_open >= 2.0),
        "gain_vs_calib_ge_0.0005_and_z_ge_1.65": (d_vs_calib >= 0.0005 and z_vs_calib >= 1.65),
        "slope_in_band": (0.75 <= slope <= 1.33),
        "ece_le_0.015": (ece <= 0.015),
        "bet1_clv_lo_gt_0": (np.isfinite(clv_ci_lo) and clv_ci_lo > 0.0),
        "bet1_fire_ge_5_wk": (fire_wk >= 5.0),
        "lockbox_n_ge_200_G_ge_8": (fold3_rep is not None and fold3_rep["n"] >= 200 and fold3_rep["G"] >= 8),
    }

    if kill_reasons:
        verdict = "KILLED"
    elif all(pass_checks.values()):
        verdict = "PASS"
    else:
        verdict = "FAIL_BARS_NOT_KILLED"

    return {
        "shipped_model": shipped_model,
        "lgb_cleared_ship_rule": bool(lgb_wins),
        "verdict": verdict,
        "kill_reasons": kill_reasons,
        "pass_checks": pass_checks,
    }


def run_future_garble_test(
    series: str,
    panel_df: pd.DataFrame,
    outside_assets: dict[str, pd.DataFrame],
    store_dir,
    cutoff_date: str = "2026-01-15",
    fit_end_date: str = "2025-07-31",
    val_start_date: str = "2024-10-01",
    grade_start_date: str = "2025-08-01",
    grade_end_date: str = "2026-07-31",
) -> dict:
    """Garble post-game outside columns on/after cutoff_date and prove day <= cutoff_date is bit-identical."""
    meta = SERIES_META[series]
    # Keep only panel + identifier columns from panel_df and rebuild PIT features from clean vs garbled outside tables
    drop_feat = [
        c for c in (
            "has_form", "z_form_l10", "z_form_l5", "n_prior_games_log", "usage_ratio",
            "rest_days", "is_b2b", "games_in_7d", "is_home",
            "inj_report_id", "inj_asof_utc", "inj_min_asof_utc",
            "prior_boxscore_last_date", "prior_boxscore_tip_utc", "prior_boxscore_end_utc",
            *NBA_OUTSIDE_FEATURES, *NHL_SOG_FEATURES, *NHL_ASSISTS_FEATURES,
        )
        if c in panel_df.columns
    ]
    base_panel = panel_df.drop(columns=drop_feat).copy()

    def _score_from_assets(assets: dict[str, pd.DataFrame]) -> pd.DataFrame:
        if meta["sport"] == "NBA":
            pb = assets["player_boxscores"]
            pb_real = pb[pb["season_type"].isin([2, 3, 5]) & pb["athlete_id"].notna() & pb["game_id"].notna()].copy()
            pb_real["athlete_id"] = pb_real["athlete_id"].astype(int)
            pb_real["game_id"] = pb_real["game_id"].astype(int)
            feat = build_nba_pit_features(base_panel, pb_real, meta["box_col"], store_dir)
        else:
            feat = build_nhl_pit_features(
                base_panel,
                assets["games"],
                assets["skaters"],
                assets["goalies"],
                assets["assist_split"],
                meta["box_col"],
            )
        full = pd.concat([base_panel, feat], axis=1)
        scored, _ = fit_predict_walkforward_fold(
            full,
            series=series,
            fit_end_date=fit_end_date,
            val_start_date=val_start_date,
            grade_start_date=grade_start_date,
            grade_end_date=grade_end_date,
            fold_name="garble_check",
        )
        return scored[["row_id", "date", "p_glm", "p_lgb"]]

    clean_preds = _score_from_assets(outside_assets)

    # Garble post-game boxscore outcomes on/after cutoff_date
    garbled_assets = dict(outside_assets)
    if meta["sport"] == "NBA":
        pb = outside_assets["player_boxscores"].copy()
        mask = pb["game_date"].astype(str).str[:10] >= cutoff_date
        pb = garble_columns(pb, ["minutes", "points", "rebounds", "assists"], mask, seed=123)
        garbled_assets["player_boxscores"] = pb
    else:
        sk = outside_assets["skaters"].copy()
        g = outside_assets["games"].copy()
        g_map = g.set_index("game_id")["date"].astype(str).str[:10].to_dict()
        sk_dates = sk["game_id"].map(g_map).fillna("9999-99-99")
        sk = garble_columns(sk, ["toi_sec", "sog", "assists", "goals", "points"], sk_dates >= cutoff_date, seed=123)
        g = garble_columns(g, ["away_sog", "home_sog", "away_score", "home_score"], g["date"].astype(str).str[:10] >= cutoff_date, seed=123)
        gl = outside_assets["goalies"].copy()
        gl_dates = gl["game_id"].map(g_map).fillna("9999-99-99")
        gl = garble_columns(gl, ["shots_against", "goals_against", "saves", "toi_sec"], gl_dates >= cutoff_date, seed=123)
        asplit = outside_assets["assist_split"].copy()
        as_dates = asplit["game_id"].map(g_map).fillna("9999-99-99")
        asplit = garble_columns(asplit, ["primary_assists", "secondary_assists"], as_dates >= cutoff_date, seed=123)
        garbled_assets["skaters"] = sk
        garbled_assets["games"] = g
        garbled_assets["goalies"] = gl
        garbled_assets["assist_split"] = asplit

    garbled_preds = _score_from_assets(garbled_assets)
    diff_before = prediction_diff(clean_preds, garbled_preds, key="row_id", cols=["p_glm", "p_lgb"], date_col="date", upto=cutoff_date, after=False)
    diff_after = prediction_diff(clean_preds, garbled_preds, key="row_id", cols=["p_glm", "p_lgb"], date_col="date", upto=cutoff_date, after=True)
    n_checked = int((clean_preds["date"].astype(str) <= cutoff_date).sum())
    res = garble_summarize(diff_before, diff_after, n_checked)
    res["cutoff_date"] = cutoff_date
    return res
