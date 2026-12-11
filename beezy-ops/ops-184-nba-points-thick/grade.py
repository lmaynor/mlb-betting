"""Grading metrics, calibration diagnostics, rung bias tables, and game-clustered bootstrap."""

from __future__ import annotations


# --- Shared grading protocol (ITEM 4, MOD-42..47 Neon fix program, 2026-12-11) ---
# Vendored copy of ~/workspace/beezy/grading-protocol/grading_protocol.py.
# Before any holdout grade: fit blend weights on dev/OOF only and freeze them
# (grading_protocol.fit_blend_weight_dev + check_blend_provenance), run the
# dev-OOF calibration gate (dev_calibration_gate) and unseal via
# unseal_holdout (raises HoldoutSealedError on failure; record the dev
# numbers instead), and report shards via apply_shard_discipline
# (n>=100 AND >=40 distinct games, Holm step-down on confirmatory claims).
try:
    import grading_protocol as _grading_protocol
    GRADING_PROTOCOL_VERSION = _grading_protocol.PROTOCOL_VERSION
except Exception:  # protocol module absent: grading must not silently proceed
    GRADING_PROTOCOL_VERSION = None

from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

STRIKES_DIAG = np.arange(4.5, 45.0, 1.0, dtype=np.float64)
BANDS: tuple[tuple[str, float, float], ...] = (
    ("low", 4.5, 24.5),
    ("mid", 25.5, 34.5),
    ("high", 35.5, 44.5),
)


def log_loss(y: np.ndarray, p: np.ndarray, eps: float = 1e-6) -> float:
    """Compute binary log loss with probability clipping."""
    y_arr = np.asarray(y, dtype=np.float64)
    p_arr = np.clip(np.asarray(p, dtype=np.float64), eps, 1.0 - eps)
    return float(-np.mean(y_arr * np.log(p_arr) + (1.0 - y_arr) * np.log(1.0 - p_arr)))


def ece(y: np.ndarray, p: np.ndarray, n_bins: int = 10) -> float:
    """Compute Expected Calibration Error over n_bins equal-width probability bins."""
    y_arr = np.asarray(y, dtype=np.float64)
    p_arr = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    n = len(y_arr)
    if n == 0:
        return float("nan")

    edges = np.linspace(0.0, 1.0, n_bins + 1)
    total = 0.0
    for b in range(n_bins):
        lo, hi = edges[b], edges[b + 1]
        if b < n_bins - 1:
            mask = (p_arr >= lo) & (p_arr < hi)
        else:
            mask = (p_arr >= lo) & (p_arr <= hi)
        cnt = int(np.sum(mask))
        if cnt > 0:
            total += (cnt / n) * abs(float(np.mean(y_arr[mask])) - float(np.mean(p_arr[mask])))
    return float(total)


def calibration_slope_intercept(
    y: np.ndarray, p: np.ndarray, eps: float = 1e-6
) -> tuple[float, float]:
    """Fit logistic regression of y on logit(p) and return (slope, intercept)."""
    y_arr = np.asarray(y, dtype=np.float64)
    if len(y_arr) < 2 or len(np.unique(y_arr)) < 2:
        return float("nan"), float("nan")
    p_arr = np.clip(np.asarray(p, dtype=np.float64), eps, 1.0 - eps)
    logit_p = np.log(p_arr / (1.0 - p_arr)).reshape(-1, 1)
    clf = LogisticRegression(C=1e10, solver="lbfgs", max_iter=500)
    clf.fit(logit_p, y_arr.astype(np.int64))
    return float(clf.coef_[0, 0]), float(clf.intercept_[0])


def calibration_slope(y: np.ndarray, p: np.ndarray, eps: float = 1e-6) -> float:
    """Return logistic calibration slope of y on logit(p)."""
    slope, _ = calibration_slope_intercept(y, p, eps=eps)
    return slope


def _band_for_strike(strike: float) -> str:
    for name, lo, hi in BANDS:
        if lo - 1e-9 <= strike <= hi + 1e-9:
            return name
    return "other"


def rung_bias_table(
    actual: np.ndarray,
    prob_over_matrix: np.ndarray,
    strikes: Sequence[float] = STRIKES_DIAG,
    eps: float = 1e-6,
) -> dict[str, Any]:
    """Compute per-band and per-strike bias (mean_pred - mean_actual) and log loss."""
    act = np.asarray(actual, dtype=np.float64)[:, None]
    strikes_arr = np.asarray(strikes, dtype=np.float64)
    probs = np.clip(np.asarray(prob_over_matrix, dtype=np.float64), eps, 1.0 - eps)
    y_mat = (act > strikes_arr[None, :]).astype(np.float64)
    ll_mat = -(y_mat * np.log(probs) + (1.0 - y_mat) * np.log(1.0 - probs))

    per_strike: list[dict[str, Any]] = []
    for j, s in enumerate(strikes_arr):
        mean_p = float(np.mean(probs[:, j]))
        mean_y = float(np.mean(y_mat[:, j]))
        per_strike.append(
            {
                "strike": float(s),
                "band": _band_for_strike(float(s)),
                "mean_pred": mean_p,
                "mean_actual": mean_y,
                "bias": mean_p - mean_y,
                "log_loss": float(np.mean(ll_mat[:, j])),
                "n_rows": int(probs.shape[0]),
            }
        )

    by_band: dict[str, dict[str, Any]] = {}
    for band_name, lo, hi in BANDS:
        b_mask = (strikes_arr >= lo - 1e-9) & (strikes_arr <= hi + 1e-9)
        if np.any(b_mask):
            p_sub = probs[:, b_mask]
            y_sub = y_mat[:, b_mask]
            ll_sub = ll_mat[:, b_mask]
            mean_p = float(np.mean(p_sub))
            mean_y = float(np.mean(y_sub))
            by_band[band_name] = {
                "mean_pred": mean_p,
                "mean_actual": mean_y,
                "bias": mean_p - mean_y,
                "log_loss": float(np.mean(ll_sub)),
                "n_strikes": int(np.sum(b_mask)),
                "n_obs": int(p_sub.size),
            }

    mean_p_all = float(np.mean(probs))
    mean_y_all = float(np.mean(y_mat))
    by_band["overall"] = {
        "mean_pred": mean_p_all,
        "mean_actual": mean_y_all,
        "bias": mean_p_all - mean_y_all,
        "log_loss": float(np.mean(ll_mat)),
        "n_strikes": int(len(strikes_arr)),
        "n_obs": int(probs.size),
    }

    return {"by_band": by_band, "per_strike": per_strike}


def game_clustered_bootstrap(
    y: np.ndarray,
    p_model: np.ndarray,
    p_incumbent: np.ndarray,
    game_ids: np.ndarray,
    n_boot: int = 1000,
    seed: int = 42,
    eps: float = 1e-6,
) -> dict[str, Any]:
    """Bootstrap paired log-loss difference (ll_model - ll_incumbent) by resampling game_id clusters."""
    y_arr = np.asarray(y, dtype=np.float64)
    pm = np.clip(np.asarray(p_model, dtype=np.float64), eps, 1.0 - eps)
    pi = np.clip(np.asarray(p_incumbent, dtype=np.float64), eps, 1.0 - eps)
    gids = np.asarray(game_ids)

    ll_m_row = -(y_arr * np.log(pm) + (1.0 - y_arr) * np.log(1.0 - pm))
    ll_i_row = -(y_arr * np.log(pi) + (1.0 - y_arr) * np.log(1.0 - pi))

    # Aggregate sums per game cluster for fast exact cluster bootstrap.
    _, inv = np.unique(gids, return_inverse=True)
    n_games = int(inv.max() + 1) if len(inv) > 0 else 0
    if n_games == 0:
        raise ValueError("Cannot run bootstrap on empty input")

    cnt_g = np.bincount(inv, minlength=n_games).astype(np.float64)
    sum_m_g = np.bincount(inv, weights=ll_m_row, minlength=n_games)
    sum_i_g = np.bincount(inv, weights=ll_i_row, minlength=n_games)

    ll_m_obs = float(ll_m_row.mean())
    ll_i_obs = float(ll_i_row.mean())
    diff_obs = ll_m_obs - ll_i_obs

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_games, size=(n_boot, n_games))
    boot_cnt = cnt_g[idx].sum(axis=1)
    boot_m = sum_m_g[idx].sum(axis=1) / boot_cnt
    boot_i = sum_i_g[idx].sum(axis=1) / boot_cnt
    diffs = boot_m - boot_i

    return {
        "n_games": n_games,
        "n_rows": int(len(y_arr)),
        "n_boot": int(n_boot),
        "seed": int(seed),
        "ll_model": ll_m_obs,
        "ll_incumbent": ll_i_obs,
        "diff_mean": float(diff_obs),
        "boot_mean": float(np.mean(diffs)),
        "boot_se": float(np.std(diffs, ddof=1)) if n_boot > 1 else 0.0,
        "ci_low": float(np.percentile(diffs, 2.5)),
        "ci_high": float(np.percentile(diffs, 97.5)),
        "p_model_better": float(np.mean(diffs < 0.0)),
    }


def single_arm_metrics(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    """Compute log loss, ECE (10 bins), calibration slope, and calibration intercept."""
    slope, intercept = calibration_slope_intercept(y, p)
    return {
        "n_rows": int(len(y)),
        "mean_pred": float(np.mean(p)),
        "mean_actual": float(np.mean(y)),
        "log_loss": log_loss(y, p),
        "ece": ece(y, p, n_bins=10),
        "calibration_slope": slope,
        "calibration_intercept": intercept,
    }


def grade_predictions(
    df: pd.DataFrame,
    model_probs: np.ndarray,
    prob_over_strikes: np.ndarray | None = None,
    y_col: str = "y_eval",
    inc_cols: Sequence[str] = ("p_calib", "p_glm", "p_lgb"),
    game_id_col: str = "game_id",
    n_boot: int = 1000,
    seed: int = 42,
) -> dict[str, Any]:
    """Compute full grading report for served model vs incumbents on a paired dataset."""
    y = df[y_col].to_numpy(dtype=np.float64)
    gids = df[game_id_col].to_numpy()
    p_mod = np.asarray(model_probs, dtype=np.float64)

    out: dict[str, Any] = {
        "model": single_arm_metrics(y, p_mod),
        "incumbents": {},
        "paired_vs_incumbent": {},
    }

    for col in inc_cols:
        if col in df.columns and df[col].notna().all():
            p_inc = df[col].to_numpy(dtype=np.float64)
            out["incumbents"][col] = single_arm_metrics(y, p_inc)
            out["paired_vs_incumbent"][col] = game_clustered_bootstrap(
                y, p_mod, p_inc, gids, n_boot=n_boot, seed=seed
            )

    if prob_over_strikes is not None and "actual" in df.columns:
        out["rung_bias"] = rung_bias_table(
            df["actual"].to_numpy(dtype=np.float64),
            prob_over_strikes,
            strikes=STRIKES_DIAG,
        )

    return out


def close_witness_metrics(
    df: pd.DataFrame,
    model_probs_at_close: np.ndarray,
    actual_col: str = "actual",
    close_line_col: str = "close_modal_line",
    market_prob_col: str = "p_close_modal",
) -> dict[str, Any]:
    """Compute secondary close-line witness metrics excluding close-line pushes."""
    actual = pd.to_numeric(df[actual_col], errors="coerce").to_numpy(dtype=np.float64)
    close_line = pd.to_numeric(df[close_line_col], errors="coerce").to_numpy(dtype=np.float64)
    p_market = pd.to_numeric(df[market_prob_col], errors="coerce").to_numpy(dtype=np.float64)
    p_model = np.asarray(model_probs_at_close, dtype=np.float64)
    if len(p_model) != len(df):
        raise ValueError(
            f"Length mismatch: df has {len(df)} rows, model_probs_at_close has {len(p_model)}"
        )

    valid = np.isfinite(actual) & np.isfinite(close_line)
    is_push = valid & (actual == close_line)
    n_pushes = int(np.sum(is_push))

    keep = valid & ~is_push & np.isfinite(p_market) & np.isfinite(p_model)
    n_rows = int(np.sum(keep))
    if n_rows == 0:
        empty_metrics = {
            "n_rows": 0,
            "mean_pred": float("nan"),
            "mean_actual": float("nan"),
            "log_loss": float("nan"),
            "ece": float("nan"),
            "calibration_slope": float("nan"),
            "calibration_intercept": float("nan"),
        }
        return {
            "n_rows": 0,
            "n_pushes": n_pushes,
            "model_at_close": dict(empty_metrics),
            "market_close_devig": dict(empty_metrics),
        }

    y_close = (actual[keep] > close_line[keep]).astype(np.float64)
    return {
        "n_rows": n_rows,
        "n_pushes": n_pushes,
        "model_at_close": single_arm_metrics(y_close, p_model[keep]),
        "market_close_devig": single_arm_metrics(y_close, p_market[keep]),
    }
