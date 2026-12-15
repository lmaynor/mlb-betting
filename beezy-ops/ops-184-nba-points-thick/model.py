"""Thick discrete points distributions for NBA player points props.

Implements:
- PointsModel: 7-node truncated-Normal minutes mixture + causal DNP mass +
  tier-specific Negative Binomial scoring conditional on minutes.
- ComponentModel: fork A using the same minutes mixture and independent
  Poisson 2PT/3PT/FT make streams convolved on the 0..80 points grid.

RULE: No market price (line, odds, closing probability) may appear in any
feature or in fitting the distribution's mean/dispersion. Prices are used only
in grade.py / run.py grading joins.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence, Union

import numpy as np
import pandas as pd
from scipy.special import gammaln
from scipy.stats import norm

MAX_POINTS = 80
POINTS_GRID = np.arange(MAX_POINTS + 1, dtype=np.float64)
CDF_KNOTS = np.arange(-0.5, MAX_POINTS + 1.0, 1.0, dtype=np.float64)
MINUTES_QUANTILES = np.linspace(0.05, 0.95, 7)

DEFAULT_MIN_MEAN = 20.0
DEFAULT_MIN_SD = 5.0
DEFAULT_PPM = 0.50
DEFAULT_LEAGUE_CONC = 1.12
REST_DAYS_CAP = 4.0

TIER_NAMES: tuple[str, ...] = ("<8", "8-15", "15-22", "22+")
ADJUSTMENT_NAMES: tuple[str, ...] = ("pace", "conc", "home", "rest", "absent")


def _row_to_df(row: Union[Mapping[str, Any], pd.Series, pd.DataFrame]) -> pd.DataFrame:
    """Normalize a single row mapping/Series or DataFrame into a 1+ row DataFrame."""
    if isinstance(row, pd.DataFrame):
        return row
    if isinstance(row, pd.Series):
        return row.to_frame().T
    return pd.DataFrame([dict(row)])


def compute_p_dnp(df: pd.DataFrame) -> np.ndarray:
    """Compute v1 causal DNP probability heuristic (not fit on outcomes).

    Formula: clip(0.5 * dnp_rate + 0.3 * own_inj_q_or_worse + 0.1 * own_inj_listed, 0, 0.6).
    """
    n = len(df)
    dnp_rate = (
        pd.to_numeric(df["dnp_rate"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)
        if "dnp_rate" in df.columns
        else np.zeros(n, dtype=np.float64)
    )
    inj_q = (
        pd.to_numeric(df["own_inj_q_or_worse"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)
        if "own_inj_q_or_worse" in df.columns
        else np.zeros(n, dtype=np.float64)
    )
    inj_listed = (
        pd.to_numeric(df["own_inj_listed"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)
        if "own_inj_listed" in df.columns
        else np.zeros(n, dtype=np.float64)
    )
    raw = 0.5 * dnp_rate + 0.3 * inj_q + 0.1 * inj_listed
    return np.clip(raw, 0.0, 0.6)


def minutes_quantile_grid(min_mean: np.ndarray, min_sd: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return 7-node quantile grid in [1, 48] and Normal CDF difference weights.

    Args:
        min_mean: Array of expected active minutes, shape (N,).
        min_sd: Array of active minutes std, shape (N,).

    Returns:
        (nodes, weights) each of shape (N, 7), with row weights summing to 1.0.
    """
    mu = np.asarray(min_mean, dtype=np.float64)
    sigma = np.maximum(np.asarray(min_sd, dtype=np.float64), 3.0)
    n = len(mu)

    f_a = norm.cdf((1.0 - mu) / sigma)
    f_b = norm.cdf((48.0 - mu) / sigma)
    mass = f_b - f_a

    nodes = np.empty((n, len(MINUTES_QUANTILES)), dtype=np.float64)
    weights = np.empty((n, len(MINUTES_QUANTILES)), dtype=np.float64)

    degenerate = mass < 1e-9
    valid = ~degenerate

    if np.any(valid):
        mu_v = mu[valid, None]
        sig_v = sigma[valid, None]
        fa_v = f_a[valid, None]
        fb_v = f_b[valid, None]
        mass_v = mass[valid, None]

        p_untrunc = np.clip(fa_v + MINUTES_QUANTILES[None, :] * mass_v, 1e-12, 1.0 - 1e-12)
        nodes_v = np.clip(mu_v + sig_v * norm.ppf(p_untrunc), 1.0, 48.0)

        # Cell boundaries in [1, 48] at midpoints between quantile nodes.
        mids = 0.5 * (nodes_v[:, :-1] + nodes_v[:, 1:])
        bounds = np.concatenate(
            [np.ones((nodes_v.shape[0], 1)), mids, np.full((nodes_v.shape[0], 1), 48.0)],
            axis=1,
        )
        f_bounds = np.clip((norm.cdf((bounds - mu_v) / sig_v) - fa_v) / mass_v, 0.0, 1.0)
        w_v = np.maximum(np.diff(f_bounds, axis=1), 0.0)
        w_sum = w_v.sum(axis=1, keepdims=True)
        w_v = np.where(w_sum > 0, w_v / w_sum, 1.0 / len(MINUTES_QUANTILES))

        nodes[valid] = nodes_v
        weights[valid] = w_v

    if np.any(degenerate):
        fallback_m = np.clip(mu[degenerate], 1.0, 48.0)[:, None]
        nodes[degenerate] = fallback_m
        weights[degenerate] = 1.0 / len(MINUTES_QUANTILES)

    return nodes, weights


def interp_cdf_matrix(unshifted_cdfs: np.ndarray, targets: np.ndarray) -> np.ndarray:
    """Evaluate the EXACT discrete CDF of an integer count at real targets.

    For integer-valued X, F(t) = P(X <= t) = P(X <= floor(t)): a step
    function, constant between integers and jumping by P(X = k) at each
    integer k. Hence P(X > L) = 1 - F(floor(L)) for ANY real line L --
    half-integer (24.5 -> 1 - F(24)) or integer (25 -> 1 - F(25), the
    push mass P(X = 25) excluded from the over).

    ITEM 6 boundary fix (Dec 11, 2026): the previous implementation
    linearly interpolated the CDF between half-integer continuity knots.
    That agreed with the exact CDF only at half-integer targets; at an
    integer target k it returned F(k) - 0.5 * P(X = k), overstating
    P(X > k) by half the push mass, and at quarter targets it was off by
    0.25 * P(X = k). Under the retired +0.50 shift every half-integer
    strike mapped to an integer target, so every served/rung probability
    carried the +0.5 * P(X = line - 0.5) overstatement. Do not
    reintroduce interpolation here; regression tests in
    tests/test_ops184.py pin the exact values against a hand-computed
    reference distribution.
    """
    cdfs = np.asarray(unshifted_cdfs, dtype=np.float64)
    n = cdfs.shape[0]
    t = np.asarray(targets, dtype=np.float64)

    def _exact(tt: np.ndarray, rows: np.ndarray) -> np.ndarray:
        tt_b, rows_b = np.broadcast_arrays(
            np.asarray(tt, dtype=np.float64), np.asarray(rows, dtype=np.int64)
        )
        k = np.floor(tt_b).astype(np.int64)
        out = np.where(tt_b < 0.0, 0.0, np.where(tt_b >= MAX_POINTS, 1.0, 0.0))
        mid = (tt_b >= 0.0) & (tt_b < MAX_POINTS)
        if np.any(mid):
            out = np.array(out, dtype=np.float64)
            out[mid] = cdfs[rows_b[mid], k[mid]]
        return out

    if t.ndim == 1 and t.shape[0] == n and cdfs.shape[0] == n and t.shape != (0,):
        # Per-row targets, shape (N,). (Also matches (M,) when M == N by
        # design of the callers: prob_over passes one line per row.)
        return _exact(t, np.arange(n))

    # Broadcast targets of shape (M,), (1, M) or (N, M) across all N rows.
    t_2d = np.broadcast_to(t, (n, t.shape[-1])) if t.ndim == 1 else t
    return _exact(t_2d, np.arange(n)[:, None])


def _interp_cdf_matrix_smooth(unshifted_cdfs: np.ndarray, targets: np.ndarray) -> np.ndarray:
    """Continuity-corrected linear interpolation of discrete CDFs.

    Used ONLY by pmf_batch to reconstruct a binned PMF of the shifted
    variable on the integer grid (a binning operation, where smoothing
    across bin edges is the point). Never use this for P(X > L) or any
    other probability evaluation: at non-half-integer targets it does
    not equal the discrete CDF (see interp_cdf_matrix).
    """
    n = unshifted_cdfs.shape[0]
    padded = np.concatenate([np.zeros((n, 1), dtype=np.float64), unshifted_cdfs], axis=1)
    padded[:, -1] = 1.0

    t = np.asarray(targets, dtype=np.float64)
    if t.ndim == 1 and t.shape[0] == n:
        u = t + 0.5
        out = np.empty(n, dtype=np.float64)
        low = u <= 0.0
        high = u >= (MAX_POINTS + 1.0)
        mid = ~(low | high)
        out[low] = 0.0
        out[high] = 1.0
        if np.any(mid):
            idx = np.floor(u[mid]).astype(np.int64)
            frac = u[mid] - idx
            rows = np.flatnonzero(mid)
            out[mid] = (1.0 - frac) * padded[rows, idx] + frac * padded[rows, idx + 1]
        return out

    t_2d = np.broadcast_to(t, (n, t.shape[-1])) if t.ndim == 1 else t
    u = t_2d + 0.5
    idx = np.clip(np.floor(u).astype(np.int64), 0, MAX_POINTS)
    frac = np.clip(u - idx, 0.0, 1.0)
    rows = np.arange(n)[:, None]
    out = (1.0 - frac) * padded[rows, idx] + frac * padded[rows, idx + 1]
    out = np.where(u <= 0.0, 0.0, out)
    out = np.where(u >= (MAX_POINTS + 1.0), 1.0, out)
    return out


def assign_volume_tier(expected_pts: np.ndarray) -> np.ndarray:
    """Map expected points to volume tier index: 0 (<8), 1 (8-15), 2 (15-22), 3 (22+)."""
    pts = np.asarray(expected_pts, dtype=np.float64)
    tiers = np.zeros(pts.shape, dtype=np.int64)
    tiers[(pts >= 8.0) & (pts < 15.0)] = 1
    tiers[(pts >= 15.0) & (pts < 22.0)] = 2
    tiers[pts >= 22.0] = 3
    return tiers


def nb_pmf_grid(mu: np.ndarray, k: np.ndarray, grid: np.ndarray = POINTS_GRID) -> np.ndarray:
    """Evaluate Negative Binomial PMF(mean=mu, dispersion=k) on integer grid (0..80)."""
    mu_safe = np.maximum(np.asarray(mu, dtype=np.float64), 1e-9)[..., None]
    k_safe = np.maximum(np.asarray(k, dtype=np.float64), 1e-6)[..., None]
    x = grid[(None,) * mu.ndim + (slice(None),)]

    p = k_safe / (k_safe + mu_safe)
    log_pmf = (
        gammaln(x + k_safe)
        - gammaln(k_safe)
        - gammaln(x + 1.0)
        + k_safe * np.log(p)
        + x * np.log(1.0 - p)
    )
    pmf = np.exp(log_pmf)
    row_sums = pmf.sum(axis=-1, keepdims=True)
    return np.where(row_sums > 0.0, pmf / row_sums, 0.0)


def fit_nb_dispersion_moment(
    y: np.ndarray,
    mu_nodes: np.ndarray,
    weights: np.ndarray,
    k_min: float = 1.5,
    k_max: float = 200.0,
) -> float:
    """Fit NB dispersion k by moment matching residuals after subtracting minutes-mixture variance."""
    mu_bar = np.sum(weights * mu_nodes, axis=1)
    var_minutes = np.sum(weights * (mu_nodes ** 2), axis=1) - (mu_bar ** 2)
    denom = float(np.sum(np.sum(weights * (mu_nodes ** 2), axis=1)))
    if denom <= 1e-9:
        return k_max
    excess = float(np.sum((y - mu_bar) ** 2 - mu_bar - var_minutes))
    if excess <= 0.0:
        return k_max
    inv_k = excess / denom
    return float(np.clip(1.0 / inv_k, k_min, k_max))


class _BasePointsModel:
    """Shared GLM adjustment and CDF/PMF interface for thick points models."""

    def __init__(self, shift: float = 0.0) -> None:
        self.shift = float(shift)
        self.intercept: float = 0.0
        self.betas: dict[str, float] = {name: 0.0 for name in ADJUSTMENT_NAMES}
        self.league_ppm: float = DEFAULT_PPM
        self.league_conc: float = DEFAULT_LEAGUE_CONC
        self.glm_backend: str = "unfit"
        self.is_fitted: bool = False

    def _build_adjustment_matrix(self, df: pd.DataFrame) -> np.ndarray:
        """Build design matrix for pace, opponent concession, home, rest, and absent minutes."""
        n = len(df)
        pace = (
            pd.to_numeric(df["pace_team"], errors="coerce").fillna(100.0).to_numpy(dtype=np.float64)
            / 100.0
            - 1.0
            if "pace_team" in df.columns
            else np.zeros(n, dtype=np.float64)
        )
        conc = (
            pd.to_numeric(df["opp_conc"], errors="coerce")
            .fillna(self.league_conc)
            .to_numpy(dtype=np.float64)
            - self.league_conc
            if "opp_conc" in df.columns
            else np.zeros(n, dtype=np.float64)
        )
        home = (
            pd.to_numeric(df["is_home"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)
            if "is_home" in df.columns
            else np.zeros(n, dtype=np.float64)
        )
        rest = (
            np.clip(
                pd.to_numeric(df["rest_days"], errors="coerce").fillna(2.0).to_numpy(dtype=np.float64),
                0.0,
                REST_DAYS_CAP,
            )
            if "rest_days" in df.columns
            else np.full(n, 2.0, dtype=np.float64)
        )
        absent = (
            pd.to_numeric(df["team_missing_min_l10"], errors="coerce")
            .fillna(0.0)
            .to_numpy(dtype=np.float64)
            / 100.0
            if "team_missing_min_l10" in df.columns
            else np.zeros(n, dtype=np.float64)
        )
        return np.column_stack([pace, conc, home, rest, absent])

    def _extract_minutes_and_ppm(self, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Extract min_mean, min_sd, and ppm with prediction-time history fallbacks."""
        n = len(df)
        min_mean = (
            pd.to_numeric(df["min_mean"], errors="coerce").to_numpy(dtype=np.float64)
            if "min_mean" in df.columns
            else np.full(n, np.nan)
        )
        min_sd = (
            pd.to_numeric(df["min_sd"], errors="coerce").to_numpy(dtype=np.float64)
            if "min_sd" in df.columns
            else np.full(n, np.nan)
        )
        ppm = (
            pd.to_numeric(df["ppm"], errors="coerce").to_numpy(dtype=np.float64)
            if "ppm" in df.columns
            else np.full(n, np.nan)
        )

        min_mean = np.where(np.isfinite(min_mean) & (min_mean > 0.0), min_mean, DEFAULT_MIN_MEAN)
        min_sd = np.where(np.isfinite(min_sd) & (min_sd > 0.0), min_sd, DEFAULT_MIN_SD)
        ppm = np.where(np.isfinite(ppm) & (ppm > 0.0), ppm, self.league_ppm)
        return min_mean, min_sd, ppm

    def _rate_multiplier(self, df: pd.DataFrame) -> np.ndarray:
        """Compute multiplicative rate adjustment exp(intercept + X @ beta)."""
        X = self._build_adjustment_matrix(df)
        beta_vec = np.array([self.betas[name] for name in ADJUSTMENT_NAMES], dtype=np.float64)
        eta = self.intercept + X @ beta_vec
        return np.exp(np.clip(eta, -1.5, 1.5))

    def rate_per_minute(self, row: Union[Mapping[str, Any], pd.Series, pd.DataFrame]) -> np.ndarray:
        """Compute adjusted scoring rate per minute for a row or DataFrame."""
        df = _row_to_df(row)
        _, _, ppm = self._extract_minutes_and_ppm(df)
        return np.clip(ppm * self._rate_multiplier(df), 1e-4, 3.0)

    def _fit_rate_glm(self, fit_df: pd.DataFrame) -> pd.DataFrame:
        """Fit multiplicative Poisson GLM adjustment betas on valid non-DNP fit rows."""
        min_m = pd.to_numeric(fit_df["min_mean"], errors="coerce")
        ppm_s = pd.to_numeric(fit_df["ppm"], errors="coerce")
        actual_s = pd.to_numeric(fit_df["actual"], errors="coerce")
        if "is_dnp" in fit_df.columns:
            not_dnp = ~fit_df["is_dnp"].fillna(False).astype(bool)
        else:
            not_dnp = pd.Series(True, index=fit_df.index)

        mask = min_m.notna() & (min_m > 0.0) & ppm_s.notna() & (ppm_s > 0.0) & actual_s.notna() & (actual_s >= 0.0) & not_dnp
        valid = fit_df.loc[mask].copy()
        if valid.empty:
            raise ValueError("No valid training rows with min_mean, ppm, and actual points")

        self.league_ppm = float(pd.to_numeric(valid["ppm"], errors="coerce").mean())
        if "opp_conc" in valid.columns and valid["opp_conc"].notna().any():
            self.league_conc = float(pd.to_numeric(valid["opp_conc"], errors="coerce").mean())
        else:
            self.league_conc = DEFAULT_LEAGUE_CONC

        X = self._build_adjustment_matrix(valid)
        y = pd.to_numeric(valid["actual"], errors="coerce").to_numpy(dtype=np.float64)
        exposure = np.maximum(
            pd.to_numeric(valid["min_mean"], errors="coerce").to_numpy(dtype=np.float64)
            * pd.to_numeric(valid["ppm"], errors="coerce").to_numpy(dtype=np.float64),
            1e-6,
        )

        # Prefer statsmodels Poisson GLM, then sklearn PoissonRegressor, else closed-form mean ratio.
        try:
            import statsmodels.api as sm  # type: ignore

            X_sm = sm.add_constant(X, has_constant="add")
            res = sm.GLM(
                y, X_sm, family=sm.families.Poisson(), offset=np.log(exposure)
            ).fit()
            params = np.asarray(res.params, dtype=np.float64)
            self.intercept = float(params[0])
            self.betas = {name: float(params[i + 1]) for i, name in enumerate(ADJUSTMENT_NAMES)}
            self.glm_backend = "statsmodels"
        except Exception:
            try:
                from sklearn.linear_model import PoissonRegressor

                reg = PoissonRegressor(alpha=1e-4, fit_intercept=True, max_iter=500)
                reg.fit(X, y / exposure, sample_weight=exposure)
                self.intercept = float(reg.intercept_)
                self.betas = {
                    name: float(reg.coef_[i]) for i, name in enumerate(ADJUSTMENT_NAMES)
                }
                self.glm_backend = "sklearn"
            except Exception:
                # Closed-form global rate ratio fallback when neither GLM library is available.
                self.intercept = float(np.log(max(y.sum(), 1e-6) / max(exposure.sum(), 1e-6)))
                self.betas = {name: 0.0 for name in ADJUSTMENT_NAMES}
                self.glm_backend = "closed_form_fallback"

        return valid

    def _unshifted_pmf_batch(self, df: pd.DataFrame) -> np.ndarray:
        """Return unshifted PMF matrix of shape (N, 81)."""
        raise NotImplementedError

    def pmf_batch(self, df: pd.DataFrame) -> np.ndarray:
        """Return shifted PMF matrix of shape (N, 81) on integer points 0..80."""
        unshifted = self._unshifted_pmf_batch(df)
        if abs(self.shift) < 1e-12:
            return unshifted

        cdfs = np.cumsum(unshifted, axis=1)
        # Evaluate shifted CDF at half-integer bin edges 0.5, 1.5, ..., 79.5.
        # Binned-PMF reconstruction only: the smooth (continuity-corrected)
        # interpolation is intentional here and is NOT a probability
        # evaluation (prob_over / cdf_grid use the exact discrete CDF).
        edges = np.arange(0.5, MAX_POINTS, 1.0, dtype=np.float64) - self.shift
        cdf_edges = _interp_cdf_matrix_smooth(cdfs, edges)
        left = np.concatenate([np.zeros((len(df), 1), dtype=np.float64), cdf_edges], axis=1)
        right = np.concatenate([cdf_edges, np.ones((len(df), 1), dtype=np.float64)], axis=1)
        pmf = np.maximum(right - left, 0.0)
        row_sums = pmf.sum(axis=1, keepdims=True)
        return np.where(row_sums > 0.0, pmf / row_sums, 0.0)

    def cdf_grid_batch(self, df: pd.DataFrame, strikes: Sequence[float]) -> np.ndarray:
        """Return P(points + shift <= strike) for all rows and strikes, shape (N, len(strikes))."""
        unshifted = self._unshifted_pmf_batch(df)
        cdfs = np.cumsum(unshifted, axis=1)
        targets = np.asarray(strikes, dtype=np.float64) - self.shift
        return interp_cdf_matrix(cdfs, targets)

    def prob_over_batch(self, df: pd.DataFrame, lines: Union[Sequence[float], np.ndarray, pd.Series]) -> np.ndarray:
        """Return P(points + shift > line) for each row and matching line, shape (N,)."""
        unshifted = self._unshifted_pmf_batch(df)
        cdfs = np.cumsum(unshifted, axis=1)
        targets = np.asarray(lines, dtype=np.float64) - self.shift
        return 1.0 - interp_cdf_matrix(cdfs, targets)

    def pmf(self, row: Union[Mapping[str, Any], pd.Series]) -> np.ndarray:
        """Return shifted PMF on integer points 0..80 for a single row."""
        return self.pmf_batch(_row_to_df(row))[0]

    def cdf_grid(self, row: Union[Mapping[str, Any], pd.Series], strikes: Sequence[float]) -> np.ndarray:
        """Return P(points + shift <= strike) across strikes for a single row."""
        return self.cdf_grid_batch(_row_to_df(row), strikes)[0]

    def prob_over(self, row: Union[Mapping[str, Any], pd.Series], line: float) -> float:
        """Return P(points + shift > line) for a single row."""
        return float(self.prob_over_batch(_row_to_df(row), np.array([line], dtype=np.float64))[0])


class PointsModel(_BasePointsModel):
    """Thick Negative-Binomial points distribution mixed over a 7-node minutes grid + DNP mass."""

    def __init__(self, shift: float = 0.0) -> None:
        super().__init__(shift=shift)
        self.k_pool: float = 15.0
        self.k_by_tier: dict[str, float] = {name: 15.0 for name in TIER_NAMES}

    def fit(self, fit_df: pd.DataFrame) -> "PointsModel":
        """Fit rate-adjustment GLM and per-volume-tier NB dispersion k on fit_df."""
        valid = self._fit_rate_glm(fit_df)
        min_mean, min_sd, _ = self._extract_minutes_and_ppm(valid)
        rates = self.rate_per_minute(valid)
        y = pd.to_numeric(valid["actual"], errors="coerce").to_numpy(dtype=np.float64)

        nodes, weights = minutes_quantile_grid(min_mean, min_sd)
        mu_nodes = rates[:, None] * nodes
        expected_pts = rates * min_mean
        tiers = assign_volume_tier(expected_pts)

        self.k_pool = fit_nb_dispersion_moment(y, mu_nodes, weights)
        self.k_by_tier = {}
        for tier_idx, tier_name in enumerate(TIER_NAMES):
            t_mask = tiers == tier_idx
            if int(np.sum(t_mask)) >= 30:
                self.k_by_tier[tier_name] = fit_nb_dispersion_moment(
                    y[t_mask], mu_nodes[t_mask], weights[t_mask]
                )
            else:
                self.k_by_tier[tier_name] = self.k_pool

        self.is_fitted = True
        return self

    def _unshifted_pmf_batch(self, df: pd.DataFrame) -> np.ndarray:
        min_mean, min_sd, _ = self._extract_minutes_and_ppm(df)
        rates = self.rate_per_minute(df)
        p_dnp = compute_p_dnp(df)

        nodes, weights = minutes_quantile_grid(min_mean, min_sd)
        mu_nodes = rates[:, None] * nodes
        expected_pts = rates * min_mean
        tiers = assign_volume_tier(expected_pts)
        k_vals = np.array([self.k_by_tier[TIER_NAMES[t]] for t in tiers], dtype=np.float64)

        # Evaluate NB PMF across all (N, 7) nodes at once -> (N, 7, 81).
        node_pmfs = nb_pmf_grid(mu_nodes, np.broadcast_to(k_vals[:, None], mu_nodes.shape))
        active_pmf = np.sum(weights[:, :, None] * node_pmfs, axis=1)

        pmf = (1.0 - p_dnp)[:, None] * active_pmf
        pmf[:, 0] += p_dnp
        row_sums = pmf.sum(axis=1, keepdims=True)
        return np.where(row_sums > 0.0, pmf / row_sums, 0.0)

    def to_dict(self) -> dict[str, Any]:
        """Serialize model parameters to a JSON-compatible dictionary."""
        return {
            "model_type": "PointsModel",
            "shift": self.shift,
            "intercept": self.intercept,
            "betas": dict(self.betas),
            "league_ppm": self.league_ppm,
            "league_conc": self.league_conc,
            "glm_backend": self.glm_backend,
            "k_pool": self.k_pool,
            "k_by_tier": dict(self.k_by_tier),
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "PointsModel":
        """Reconstruct a fitted PointsModel from a dictionary."""
        obj = cls(shift=float(payload["shift"]))
        obj.intercept = float(payload["intercept"])
        obj.betas = {k: float(v) for k, v in payload["betas"].items()}
        obj.league_ppm = float(payload["league_ppm"])
        obj.league_conc = float(payload["league_conc"])
        obj.glm_backend = str(payload.get("glm_backend", "loaded"))
        obj.k_pool = float(payload["k_pool"])
        obj.k_by_tier = {k: float(v) for k, v in payload["k_by_tier"].items()}
        obj.is_fitted = True
        return obj


def _poisson_pmf_vec(lam: float, k_max: int) -> np.ndarray:
    """Compute Poisson PMF vector for integers 0..k_max."""
    k = np.arange(k_max + 1, dtype=np.float64)
    lam_safe = max(float(lam), 1e-9)
    log_p = k * np.log(lam_safe) - lam_safe - gammaln(k + 1.0)
    p = np.exp(log_p)
    s = p.sum()
    return p / s if s > 0.0 else p


def _convolve_component_pmf(lam2: float, lam3: float, lam_ft: float) -> np.ndarray:
    """Convolve 2*Poisson(lam2) + 3*Poisson(lam3) + Poisson(lam_ft) on 0..80 grid."""
    p2 = np.zeros(MAX_POINTS + 1, dtype=np.float64)
    p2_raw = _poisson_pmf_vec(lam2, MAX_POINTS // 2)
    p2[0 : len(p2_raw) * 2 : 2] = p2_raw

    p3 = np.zeros(MAX_POINTS + 1, dtype=np.float64)
    p3_raw = _poisson_pmf_vec(lam3, MAX_POINTS // 3)
    p3[0 : len(p3_raw) * 3 : 3] = p3_raw

    p_ft = _poisson_pmf_vec(lam_ft, MAX_POINTS)

    p23 = np.convolve(p2, p3)[: MAX_POINTS + 1]
    pmf = np.convolve(p23, p_ft)[: MAX_POINTS + 1]
    s = pmf.sum()
    return pmf / s if s > 0.0 else pmf


class ComponentModel(_BasePointsModel):
    """Fork A: 2PT/3PT/FT Poisson stream convolution over the 7-node minutes mixture."""

    def __init__(self, shift: float = 0.0) -> None:
        super().__init__(shift=shift)
        self.league_pm_2ptm: float = 0.15
        self.league_pm_3ptm: float = 0.04
        self.league_pm_ftm: float = 0.08

    def fit(self, fit_df: pd.DataFrame) -> "ComponentModel":
        """Fit shared rate-adjustment GLM and store league fallback component make rates."""
        valid = self._fit_rate_glm(fit_df)
        if all(c in valid.columns for c in ("pm_2ptm", "pm_3ptm", "pm_ftm")):
            pm2 = pd.to_numeric(valid["pm_2ptm"], errors="coerce")
            pm3 = pd.to_numeric(valid["pm_3ptm"], errors="coerce")
            pmft = pd.to_numeric(valid["pm_ftm"], errors="coerce")
            mask = pm2.notna() & pm3.notna() & pmft.notna()
            if mask.any():
                self.league_pm_2ptm = float(np.maximum(pm2.loc[mask].mean(), 1e-4))
                self.league_pm_3ptm = float(np.maximum(pm3.loc[mask].mean(), 1e-4))
                self.league_pm_ftm = float(np.maximum(pmft.loc[mask].mean(), 1e-4))
            else:
                self._set_default_component_fallbacks()
        else:
            self._set_default_component_fallbacks()

        self.is_fitted = True
        return self

    def _set_default_component_fallbacks(self) -> None:
        self.league_pm_2ptm = 0.60 * self.league_ppm / 2.0
        self.league_pm_3ptm = 0.25 * self.league_ppm / 3.0
        self.league_pm_ftm = 0.15 * self.league_ppm

    def _extract_component_rates(self, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Extract adjusted per-minute 2PT/3PT/FT make rates with history fallbacks."""
        n = len(df)
        pm2 = (
            pd.to_numeric(df["pm_2ptm"], errors="coerce").to_numpy(dtype=np.float64)
            if "pm_2ptm" in df.columns
            else np.full(n, np.nan)
        )
        pm3 = (
            pd.to_numeric(df["pm_3ptm"], errors="coerce").to_numpy(dtype=np.float64)
            if "pm_3ptm" in df.columns
            else np.full(n, np.nan)
        )
        pmft = (
            pd.to_numeric(df["pm_ftm"], errors="coerce").to_numpy(dtype=np.float64)
            if "pm_ftm" in df.columns
            else np.full(n, np.nan)
        )

        no_hist = ~(np.isfinite(pm2) & np.isfinite(pm3) & np.isfinite(pmft))
        pm2 = np.where(no_hist, self.league_pm_2ptm, np.maximum(pm2, 0.0))
        pm3 = np.where(no_hist, self.league_pm_3ptm, np.maximum(pm3, 0.0))
        pmft = np.where(no_hist, self.league_pm_ftm, np.maximum(pmft, 0.0))

        adj = self._rate_multiplier(df)
        return pm2 * adj, pm3 * adj, pmft * adj

    def _unshifted_pmf_batch(self, df: pd.DataFrame) -> np.ndarray:
        min_mean, min_sd, _ = self._extract_minutes_and_ppm(df)
        r2, r3, rft = self._extract_component_rates(df)
        p_dnp = compute_p_dnp(df)
        nodes, weights = minutes_quantile_grid(min_mean, min_sd)

        n = len(df)
        out = np.zeros((n, MAX_POINTS + 1), dtype=np.float64)
        for i in range(n):
            active_i = np.zeros(MAX_POINTS + 1, dtype=np.float64)
            for j in range(nodes.shape[1]):
                m = float(nodes[i, j])
                active_i += weights[i, j] * _convolve_component_pmf(
                    r2[i] * m, r3[i] * m, rft[i] * m
                )
            pmf_i = (1.0 - p_dnp[i]) * active_i
            pmf_i[0] += p_dnp[i]
            s = pmf_i.sum()
            out[i] = pmf_i / s if s > 0.0 else pmf_i
        return out

    def to_dict(self) -> dict[str, Any]:
        """Serialize model parameters to a JSON-compatible dictionary."""
        return {
            "model_type": "ComponentModel",
            "shift": self.shift,
            "intercept": self.intercept,
            "betas": dict(self.betas),
            "league_ppm": self.league_ppm,
            "league_conc": self.league_conc,
            "glm_backend": self.glm_backend,
            "league_pm_2ptm": self.league_pm_2ptm,
            "league_pm_3ptm": self.league_pm_3ptm,
            "league_pm_ftm": self.league_pm_ftm,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "ComponentModel":
        """Reconstruct a fitted ComponentModel from a dictionary."""
        obj = cls(shift=float(payload["shift"]))
        obj.intercept = float(payload["intercept"])
        obj.betas = {k: float(v) for k, v in payload["betas"].items()}
        obj.league_ppm = float(payload["league_ppm"])
        obj.league_conc = float(payload["league_conc"])
        obj.glm_backend = str(payload.get("glm_backend", "loaded"))
        obj.league_pm_2ptm = float(payload["league_pm_2ptm"])
        obj.league_pm_3ptm = float(payload["league_pm_3ptm"])
        obj.league_pm_ftm = float(payload["league_pm_ftm"])
        obj.is_fitted = True
        return obj
