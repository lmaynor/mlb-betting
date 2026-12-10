"""Location diagnostic run before the main model fit.

Fits a baseline unadjusted Negative Binomial distribution (mean = min_mean * ppm,
pooled dispersion k from the fit window) and evaluates rung bias across
strikes 4.5..44.5 on the dev window, selecting the location shift in
[-4.0, +4.0] step 0.25 that minimizes dev multi-rung log loss.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from grade import STRIKES_DIAG, log_loss, rung_bias_table
from model import (
    DEFAULT_MIN_MEAN,
    DEFAULT_PPM,
    interp_cdf_matrix,
    nb_pmf_grid,
)

SHIFT_GRID = np.round(np.arange(-4.0, 4.0 + 1e-9, 0.25), 4)


def _fit_pooled_baseline(fit_df: pd.DataFrame) -> tuple[float, float]:
    """Return (k_pool, league_ppm) from valid fit-window rows."""
    min_m = pd.to_numeric(fit_df["min_mean"], errors="coerce")
    ppm_s = pd.to_numeric(fit_df["ppm"], errors="coerce")
    actual_s = pd.to_numeric(fit_df["actual"], errors="coerce")
    not_dnp = (
        ~fit_df["is_dnp"].fillna(False).astype(bool)
        if "is_dnp" in fit_df.columns
        else pd.Series(True, index=fit_df.index)
    )
    mask = (
        min_m.notna()
        & (min_m > 0.0)
        & ppm_s.notna()
        & (ppm_s > 0.0)
        & actual_s.notna()
        & (actual_s >= 0.0)
        & not_dnp
    )
    valid = fit_df.loc[mask]
    if valid.empty:
        raise ValueError("No valid rows in fit_df for baseline dispersion diagnostic")

    league_ppm = float(pd.to_numeric(valid["ppm"], errors="coerce").mean())
    mu = (
        pd.to_numeric(valid["min_mean"], errors="coerce").to_numpy(dtype=np.float64)
        * pd.to_numeric(valid["ppm"], errors="coerce").to_numpy(dtype=np.float64)
    )
    y = pd.to_numeric(valid["actual"], errors="coerce").to_numpy(dtype=np.float64)

    denom = float(np.sum(mu ** 2))
    if denom <= 1e-9:
        k_pool = 200.0
    else:
        excess = float(np.sum((y - mu) ** 2 - mu))
        k_pool = float(np.clip(denom / excess, 1.5, 200.0)) if excess > 0.0 else 200.0
    return k_pool, league_ppm


def run_location_diagnostic(
    fit_df: pd.DataFrame,
    dev_df: pd.DataFrame,
    strikes: np.ndarray = STRIKES_DIAG,
    shift_grid: np.ndarray = SHIFT_GRID,
) -> dict[str, Any]:
    """Run baseline NB diagnostic on dev window and grid-search optimal location shift.

    Args:
        fit_df: Fit-window DataFrame (used only for pooled dispersion and league_ppm).
        dev_df: Dev-window DataFrame containing min_mean, ppm, and actual.
        strikes: Array of strikes to evaluate (default 4.5..44.5).
        shift_grid: Candidate location shifts (default -4.0..+4.0 step 0.25).

    Returns:
        Dictionary with chosen_shift, k_pool, league_ppm, dev_bias_unshifted,
        dev_bias_shifted, and shift_grid_losses.
    """
    k_pool, league_ppm = _fit_pooled_baseline(fit_df)

    min_m_dev = pd.to_numeric(dev_df["min_mean"], errors="coerce").to_numpy(dtype=np.float64)
    ppm_dev = pd.to_numeric(dev_df["ppm"], errors="coerce").to_numpy(dtype=np.float64)
    min_m_dev = np.where(np.isfinite(min_m_dev) & (min_m_dev > 0.0), min_m_dev, DEFAULT_MIN_MEAN)
    ppm_dev = np.where(np.isfinite(ppm_dev) & (ppm_dev > 0.0), ppm_dev, league_ppm or DEFAULT_PPM)

    mu_dev = np.maximum(min_m_dev * ppm_dev, 1e-6)
    k_arr = np.full_like(mu_dev, k_pool)

    pmfs = nb_pmf_grid(mu_dev, k_arr)
    cdfs = np.cumsum(pmfs, axis=1)
    actual_dev = pd.to_numeric(dev_df["actual"], errors="coerce").to_numpy(dtype=np.float64)
    y_mat = (actual_dev[:, None] > strikes[None, :]).astype(np.float64)

    grid_losses: list[dict[str, float]] = []
    best_shift = 0.0
    best_loss = float("inf")
    best_prob_over: np.ndarray | None = None
    unshifted_prob_over: np.ndarray | None = None

    for shift in shift_grid:
        s_val = float(shift)
        targets = strikes[None, :] - s_val
        prob_over = 1.0 - interp_cdf_matrix(cdfs, targets)
        ll = log_loss(y_mat.ravel(), prob_over.ravel())
        grid_losses.append({"shift": s_val, "dev_multi_rung_log_loss": ll})
        if abs(s_val) < 1e-12:
            unshifted_prob_over = prob_over
        if ll < best_loss:
            best_loss = ll
            best_shift = s_val
            best_prob_over = prob_over

    if unshifted_prob_over is None:
        unshifted_prob_over = 1.0 - interp_cdf_matrix(cdfs, strikes[None, :])

    bias_unshifted = rung_bias_table(actual_dev, unshifted_prob_over, strikes=strikes)
    bias_shifted = rung_bias_table(actual_dev, best_prob_over, strikes=strikes)

    return {
        "chosen_shift": float(best_shift),
        "best_dev_multi_rung_log_loss": float(best_loss),
        "k_pool": float(k_pool),
        "league_ppm": float(league_ppm),
        "n_dev_rows": int(len(dev_df)),
        "dev_bias_unshifted": bias_unshifted["by_band"],
        "dev_bias_shifted": bias_shifted["by_band"],
        "dev_bias_table_unshifted": bias_unshifted,
        "dev_bias_table_shifted": bias_shifted,
        "shift_grid_losses": grid_losses,
    }
