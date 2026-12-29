"""B-V3: minutes_overlap for MOD-04 cluster (g) (amended settling test).

Spec: SGPLab sweep borrow B-V3 as amended by the Neon ruling of Dec 29, 2026,
Question 4.

Background (verified against read-only ``nba/props/copula_combo.py``)
--------------------------------------------------------------------
Cluster (g) is a latent-minutes + Gaussian copula engine over same-player PRA
combo families ``COMBO_STATS = ("pr", "pa", "pra", "ra")`` with dependence fit
by role (``fit_sigma_role``) and a shared Gamma minutes factor. This offline
settling test evaluates teammate floor-sharing:

    minutes_overlap(A, B before k)
        = [sum_{g < k} shared_minutes(A, B, g)]
          / [sum_{g < k} m_A(g) * m_B(g) / game_length(g)]

where ``game_length(g) = 48 + 5 * max(0, max_period(g) - 4)``, so ``1.0``
corresponds to independence. It compares two arms on identical graded rows:

- Baseline arm: ``x = mean_{g < k} shared_minutes(A, B, g)`` (raw co-minutes).
- Candidate arm: ``x = minutes_overlap(A, B before k)``.

Method & disclosures
--------------------
- Marginals: walk-forward empirical CDF of each player's family-stat over his
  strictly prior games in the same season (``>= 10`` prior games required), with
  uniform Laplace smoothing ``alpha_total = 1.0`` over the fixed integer support
  ``{0, ..., SUPPORT_MAX[f]}`` so every integer cell has strictly positive mass
  and finite log-loss while remaining strictly monotone, proper, identical for
  both arms, and truncation-exact. **This is NOT cluster (g)'s production
  MarginalProvider (BoardMarginalProvider / NegBin-Normal).**
- Copula: bivariate Gaussian with one-parameter correlation map
  ``rho = clip(a * x, -0.9, 0.9)``. For computational tractability (refitting
  per game is slow), ``a`` is fit per ``game_date`` batch on ALL strictly prior
  graded pair rows (``game_date < d``; falls back to per-game ordering if
  ``game_date`` is absent) by minimizing prior-games joint log-loss. Initial
  cold-start batches with fewer than ``min_fit_rows`` strictly prior rows use
  ``a = 0.0`` (independence). Realized Gaussianized stat correlation
  ``mean(z_A * z_B)`` over prior rows is also logged per batch as a diagnostic.
- Rectangle probability: exact Gaussian copula cell probability over
  ``[F_A(y_A - 1), F_A(y_A)] x [F_B(y_B - 1), F_B(y_B)]``, using vectorized
  16-point Gauss-Legendre quadrature cross-checked against
  ``w_c1_audit.bivariate_normal_cdf``.
- Joint PIT: ``C(F_A(y_A - 1), F_B(y_B - 1); rho) + U * P(cell)`` with a fixed,
  seeded RNG (``U`` drawn once per row and shared identically across arms).
  This follows the exact formula specified by the ruling; note that for
  bivariate discrete outcomes this quantity is evaluated consistently across
  both arms rather than claiming exact theoretical Uniform(0, 1) under the
  true copula.
- Game ordering: ordered chronologically by ``(game_date, game_id)`` when
  ``games.parquet`` supplies ``game_date`` (because NBA ``game_id`` is not
  strictly monotonic with ``game_date``); falls back to ``game_id`` ascending
  when absent (e.g., synthetic frames).
- Causality check: for a seeded sample of at least 20 ``(pair, game)`` rows,
  recomputes ``n_prior_shared``, ``sum_shared``, ``sum_expected``,
  ``minutes_overlap``, ``co_minutes_mean``, and marginal CDF endpoints from
  frames strictly truncated to games ``< k``, asserting exact equality. Any
  failure emits ``CAUSALITY_CHECK_FAILED`` and no pass/fail verdict.
- Sample lock: ``>= 5,000`` graded pair-family rows across ``>= 300`` games;
  otherwise emits ``SAMPLE_LOCK_NOT_MET``.
- Promotion scope: passing emits ``PASS_OFFLINE_RESEARCH_ONLY`` — promotes
  ``minutes_overlap`` within offline cluster (g) research only.

Existing repository files and ``nba/props/copula_combo.py`` are NEVER modified.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd
from scipy import optimize, stats

try:
    from .common_stats import clustered_bootstrap_ci, percentile
    from .w_c1_audit import bivariate_normal_cdf as wc1_bivariate_normal_cdf
except ImportError:  # pragma: no cover - direct script execution
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from common_stats import clustered_bootstrap_ci, percentile
    from w_c1_audit import bivariate_normal_cdf as wc1_bivariate_normal_cdf

COMBO_STATS: tuple[str, ...] = ("pr", "pa", "pra", "ra")  # matches nba/props/copula_combo.py

# Fixed integer upper bounds for Laplace-smoothed offline empirical CDFs.
# Constants independent of future data so truncation-exactness holds identically.
SUPPORT_MAX: dict[str, int] = {
    "pr": 100,
    "pa": 100,
    "pra": 110,
    "ra": 50,
}
LAPLACE_ALPHA_TOTAL = 1.0

DEFAULT_POSSESSIONS_DIR = Path(
    "~/workspace/beezy/live-sniper-signals/nba/data/possessions/season=2025-26/season_type=regular_season"
).expanduser()
DEFAULT_PLAYER_GAMES = Path("~/workspace/beezy/sgp-joint-study/player_games.parquet").expanduser()
DEFAULT_GAMES_META = Path(
    "~/workspace/beezy/live-sniper-signals/nba/data/games.parquet"
).expanduser()
DEFAULT_SEASON = "2025-26"

MIN_PRIOR_SHARED_GAMES = 5
MIN_PRIOR_PLAYER_GAMES = 10
MIN_FIT_ROWS = 100
RHO_CLIP = 0.90
PROB_FLOOR = 1e-12
QUANTILE_EPS = 1e-9

SAMPLE_LOCK_MIN_ROWS = 5000
SAMPLE_LOCK_MIN_GAMES = 300
MIN_CAUSALITY_SAMPLES = 20

GATE_LL_MIN_GAIN = 0.0010
GATE_ECE_MIN_REL_RED = 0.10
GATE_ECE_MIN_ABS_RED = 0.0030
GATE_KS_MAX_WORSENING = 0.0050

DEFAULT_SEED = 20261229
DEFAULT_N_BOOT = 2000

# 16-point Gauss-Legendre nodes/weights on [-1, 1] matching w_c1_audit.bivariate_normal_cdf.
_GL16_X, _GL16_W = np.polynomial.legendre.leggauss(16)
_INV_TWO_PI = 1.0 / (2.0 * math.pi)


# ---------------------------------------------------------------------------
# Copula math helpers (vectorized GL-16 matching w_c1_audit.bivariate_normal_cdf)
# ---------------------------------------------------------------------------

def _clamp_u(u: np.ndarray) -> np.ndarray:
    return np.clip(u, QUANTILE_EPS, 1.0 - QUANTILE_EPS)


def bivariate_normal_cdf_vec(a: np.ndarray, b: np.ndarray, rho: np.ndarray) -> np.ndarray:
    """Vectorized ``P(Z1 <= a, Z2 <= b)`` for standard normal ``(Z1, Z2)`` with corr ``rho``.

    Uses the exact identity ``Phi(a)Phi(b) + int_0^rho phi_2(a, b; r) dr`` with
    16-point Gauss-Legendre quadrature (same formulation as
    ``w_c1_audit.bivariate_normal_cdf``).
    """
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    r = np.clip(np.asarray(rho, dtype=np.float64), -0.9999, 0.9999)
    base = stats.norm.cdf(a) * stats.norm.cdf(b)
    half = 0.5 * r
    a2_b2 = a * a + b * b
    ab2 = 2.0 * a * b
    acc = np.zeros_like(base, dtype=np.float64)
    for x_q, w_q in zip(_GL16_X, _GL16_W):
        t = half * (float(x_q) + 1.0)
        one_m_t2 = np.maximum(1e-12, 1.0 - t * t)
        quad = (a2_b2 - t * ab2) / (2.0 * one_m_t2)
        acc += float(w_q) * (np.exp(-quad) * _INV_TWO_PI / np.sqrt(one_m_t2))
    return np.clip(base + half * acc, 0.0, 1.0)


def _gl16_integral_vec(
    a2_b2: np.ndarray,
    ab2: np.ndarray,
    half: np.ndarray,
) -> np.ndarray:
    """Compute ``int_0^{2*half} phi_2(a, b; r) dr`` given precomputed ``a^2+b^2`` and ``2ab``."""
    acc = np.zeros(a2_b2.shape, dtype=np.float64)
    for x_q, w_q in zip(_GL16_X, _GL16_W):
        t = half * (float(x_q) + 1.0)
        one_m_t2 = np.maximum(1e-12, 1.0 - t * t)
        inv_2 = 0.5 / one_m_t2
        quad = (a2_b2 - t * ab2) * inv_2
        acc += float(w_q) * (np.exp(-quad) * _INV_TWO_PI / np.sqrt(one_m_t2))
    return half * acc


def gaussian_copula_rect_prob_and_cll(
    u_lo: np.ndarray,
    u_hi: np.ndarray,
    v_lo: np.ndarray,
    v_hi: np.ndarray,
    rho: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute ``(P_cell, C(u_lo, v_lo; rho))`` for a batch of discrete cells.

    Handles exact boundaries ``0`` and ``1`` analytically:
    ``C(0, v) = C(u, 0) = 0``, ``C(1, v) = v``, ``C(u, 1) = u``.
    """
    u_lo = np.asarray(u_lo, dtype=np.float64)
    u_hi = np.asarray(u_hi, dtype=np.float64)
    v_lo = np.asarray(v_lo, dtype=np.float64)
    v_hi = np.asarray(v_hi, dtype=np.float64)
    r = np.clip(np.asarray(rho, dtype=np.float64), -0.9999, 0.9999)

    z_ul = stats.norm.ppf(_clamp_u(u_lo))
    z_uh = stats.norm.ppf(_clamp_u(u_hi))
    z_vl = stats.norm.ppf(_clamp_u(v_lo))
    z_vh = stats.norm.ppf(_clamp_u(v_hi))

    m_ul = (u_lo > 0.0) & (u_lo < 1.0)
    m_uh = (u_hi > 0.0) & (u_hi < 1.0)
    m_vl = (v_lo > 0.0) & (v_lo < 1.0)
    m_vh = (v_hi > 0.0) & (v_hi < 1.0)

    def _corner_integral(za: np.ndarray, zb: np.ndarray, mask: np.ndarray) -> np.ndarray:
        out = np.zeros_like(r, dtype=np.float64)
        if np.any(mask):
            zm_a = za[mask]
            zm_b = zb[mask]
            out[mask] = _gl16_integral_vec(
                zm_a * zm_a + zm_b * zm_b,
                2.0 * zm_a * zm_b,
                0.5 * r[mask],
            )
        return out

    i_hh = _corner_integral(z_uh, z_vh, m_uh & m_vh)
    i_lh = _corner_integral(z_ul, z_vh, m_ul & m_vh)
    i_hl = _corner_integral(z_uh, z_vl, m_uh & m_vl)
    i_ll = _corner_integral(z_ul, z_vl, m_ul & m_vl)

    base_rect = (u_hi - u_lo) * (v_hi - v_lo)
    p_cell = np.maximum(PROB_FLOOR, np.minimum(1.0, base_rect + i_hh - i_lh - i_hl + i_ll))

    # C(u_lo, v_lo; rho) with exact boundary handling.
    c_ll = np.clip(u_lo * v_lo + i_ll, 0.0, 1.0)
    c_ll = np.where((u_lo <= 0.0) | (v_lo <= 0.0), 0.0, c_ll)
    c_ll = np.where(u_lo >= 1.0, v_lo, c_ll)
    c_ll = np.where(v_lo >= 1.0, u_lo, c_ll)
    return p_cell, c_ll


def gaussian_copula_cell_scalar_wc1(
    u_lo: float,
    u_hi: float,
    v_lo: float,
    v_hi: float,
    rho: float,
) -> tuple[float, float]:
    """Scalar reference implementation calling ``w_c1_audit.bivariate_normal_cdf``."""
    def _c(u: float, v: float) -> float:
        if u <= 0.0 or v <= 0.0:
            return 0.0
        if u >= 1.0:
            return float(min(max(v, 0.0), 1.0))
        if v >= 1.0:
            return float(min(max(u, 0.0), 1.0))
        za = float(stats.norm.ppf(min(max(u, QUANTILE_EPS), 1.0 - QUANTILE_EPS)))
        zb = float(stats.norm.ppf(min(max(v, QUANTILE_EPS), 1.0 - QUANTILE_EPS)))
        return float(wc1_bivariate_normal_cdf(za, zb, rho))

    c_hh = _c(u_hi, v_hi)
    c_lh = _c(u_lo, v_hi)
    c_hl = _c(u_hi, v_lo)
    c_ll = _c(u_lo, v_lo)
    p_cell = min(1.0, max(PROB_FLOOR, c_hh - c_lh - c_hl + c_ll))
    return p_cell, c_ll


def randomized_joint_pit(
    c_ll: np.ndarray,
    p_cell: np.ndarray,
    u_rand: np.ndarray,
) -> np.ndarray:
    """Randomized joint PIT: ``C(F_A(y_A-), F_B(y_B-); rho) + U * P(cell)``."""
    return np.clip(c_ll + u_rand * p_cell, 0.0, 1.0)


def _precompute_rect_terms(
    u_lo: np.ndarray,
    u_hi: np.ndarray,
    v_lo: np.ndarray,
    v_hi: np.ndarray,
) -> dict[str, Any]:
    """Precompute quantile squares/products for fast repeated log-loss evals."""
    z_ul = stats.norm.ppf(_clamp_u(u_lo))
    z_uh = stats.norm.ppf(_clamp_u(u_hi))
    z_vl = stats.norm.ppf(_clamp_u(v_lo))
    z_vh = stats.norm.ppf(_clamp_u(v_hi))

    m_ul = (u_lo > 0.0) & (u_lo < 1.0)
    m_uh = (u_hi > 0.0) & (u_hi < 1.0)
    m_vl = (v_lo > 0.0) & (v_lo < 1.0)
    m_vh = (v_hi > 0.0) & (v_hi < 1.0)

    def _pair(za: np.ndarray, zb: np.ndarray, mask: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        idx = np.flatnonzero(mask)
        return idx, za[idx] * za[idx] + zb[idx] * zb[idx], 2.0 * za[idx] * zb[idx]

    return {
        "n": len(u_lo),
        "base_rect": (u_hi - u_lo) * (v_hi - v_lo),
        "hh": _pair(z_uh, z_vh, m_uh & m_vh),
        "lh": _pair(z_ul, z_vh, m_ul & m_vh),
        "hl": _pair(z_uh, z_vl, m_uh & m_vl),
        "ll": _pair(z_ul, z_vl, m_ul & m_vl),
        "all_interior": bool(
            np.all(m_uh & m_vh) and np.all(m_ul & m_vh) and np.all(m_uh & m_vl) and np.all(m_ul & m_vl)
        ),
    }


def _mean_logloss_from_precomputed(pre: dict[str, Any], rho: np.ndarray) -> float:
    """Fast mean joint log-loss for candidate ``rho`` vector."""
    half = 0.5 * rho
    p_rect = pre["base_rect"].copy()

    if pre["all_interior"]:
        _, a2b2_hh, ab2_hh = pre["hh"]
        _, a2b2_lh, ab2_lh = pre["lh"]
        _, a2b2_hl, ab2_hl = pre["hl"]
        _, a2b2_ll, ab2_ll = pre["ll"]
        acc = np.zeros(pre["n"], dtype=np.float64)
        for x_q, w_q in zip(_GL16_X, _GL16_W):
            t = half * (float(x_q) + 1.0)
            one_m_t2 = np.maximum(1e-12, 1.0 - t * t)
            inv_2 = 0.5 / one_m_t2
            scale_w = float(w_q) * _INV_TWO_PI / np.sqrt(one_m_t2)
            acc += scale_w * (
                np.exp(-(a2b2_hh - t * ab2_hh) * inv_2)
                - np.exp(-(a2b2_lh - t * ab2_lh) * inv_2)
                - np.exp(-(a2b2_hl - t * ab2_hl) * inv_2)
                + np.exp(-(a2b2_ll - t * ab2_ll) * inv_2)
            )
        p_rect += half * acc
    else:
        for key, sign in (("hh", 1.0), ("lh", -1.0), ("hl", -1.0), ("ll", 1.0)):
            idx, a2b2, ab2 = pre[key]
            if idx.size == 0:
                continue
            p_rect[idx] += sign * _gl16_integral_vec(a2b2, ab2, half[idx])

    p_rect = np.maximum(PROB_FLOOR, np.minimum(1.0, p_rect))
    return float(-np.mean(np.log(p_rect)))


def fit_copula_slope(
    x: np.ndarray,
    u_lo: np.ndarray,
    u_hi: np.ndarray,
    v_lo: np.ndarray,
    v_hi: np.ndarray,
    *,
    a_bound: float,
    rho_clip: float = RHO_CLIP,
    n_grid: int = 11,
    warm_start_a: float | None = None,
) -> dict[str, float]:
    """Fit ``a`` in ``rho = clip(a * x, -rho_clip, rho_clip)`` minimizing joint log-loss.

    On the first fit (``warm_start_a is None``), evaluates a symmetric coarse grid
    to avoid flat clipped plateaus before refining with bounded Brent. On subsequent
    daily batches, checks a tight local bracket around ``warm_start_a`` first and
    falls back to the full grid if the optimum lies on either boundary.
    """
    pre = _precompute_rect_terms(u_lo, u_hi, v_lo, v_hi)

    def obj(a_val: float) -> float:
        rho = np.clip(a_val * x, -rho_clip, rho_clip)
        return _mean_logloss_from_precomputed(pre, rho)

    use_full_grid = True
    if warm_start_a is not None and math.isfinite(warm_start_a):
        half_w = max(0.05 * a_bound, 0.25 * abs(warm_start_a))
        lo_w = max(-a_bound, warm_start_a - half_w)
        hi_w = min(a_bound, warm_start_a + half_w)
        if hi_w > lo_w:
            res_w = optimize.minimize_scalar(
                obj,
                bounds=(lo_w, hi_w),
                method="bounded",
                options={"xatol": 2e-4, "maxiter": 25},
            )
            a_opt = float(res_w.x)
            ll_opt = float(res_w.fun)
            edge_tol = 0.02 * (hi_w - lo_w)
            hit_inner_edge = (a_opt - lo_w < edge_tol and lo_w > -a_bound) or (
                hi_w - a_opt < edge_tol and hi_w < a_bound
            )
            if not hit_inner_edge:
                return {"a": a_opt, "train_ll": ll_opt}
            use_full_grid = True

    if use_full_grid:
        grid = np.linspace(-a_bound, a_bound, n_grid)
        grid_losses = [obj(float(a)) for a in grid]
        best_idx = int(np.argmin(grid_losses))
        lo = float(grid[max(0, best_idx - 1)])
        hi = float(grid[min(len(grid) - 1, best_idx + 1)])

        res = optimize.minimize_scalar(
            obj,
            bounds=(lo, hi),
            method="bounded",
            options={"xatol": 2e-4, "maxiter": 30},
        )
        a_opt = float(res.x)
        ll_opt = float(res.fun)
        if grid_losses[best_idx] < ll_opt:
            a_opt = float(grid[best_idx])
            ll_opt = float(grid_losses[best_idx])
        return {"a": a_opt, "train_ll": ll_opt}

    raise RuntimeError("Unreachable")


# ---------------------------------------------------------------------------
# Data loading & precomputed per-game shared minutes
# ---------------------------------------------------------------------------

def _resolve_possession_files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    if path.is_dir():
        files = sorted(path.glob("*.parquet"))
        if not files:
            raise FileNotFoundError(f"No *.parquet files found in {path}")
        return files
    raise FileNotFoundError(f"Possessions path does not exist: {path}")


def load_possessions_df(path: Path) -> pd.DataFrame:
    files = _resolve_possession_files(path)
    want = ["game_id", "start_period", "end_period", "duration_seconds", "home_on_court", "away_on_court", "lineup_resolved"]
    frames: list[pd.DataFrame] = []
    for f in files:
        # Read only available columns so minimal synthetic parquets work cleanly.
        import pyarrow.parquet as pq

        avail = set(pq.read_schema(f).names)
        cols = [c for c in want if c in avail]
        frames.append(pd.read_parquet(f, columns=cols))
    return pd.concat(frames, ignore_index=True) if len(frames) > 1 else frames[0]


def compute_game_shared_minutes(
    poss_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Aggregate exact shared minutes per ``(game_id, player_a, player_b)`` (``player_a < player_b``)
    and game length ``48 + 5 * max(0, max_period - 4)`` from a possessions DataFrame.

    Returns ``(pair_shared_df, game_lengths_df, diagnostics)``.
    """
    required = {"game_id", "duration_seconds", "home_on_court", "away_on_court"}
    missing = sorted(required - set(poss_df.columns))
    if missing:
        raise ValueError(f"Possessions frame missing required columns: {missing}")

    has_end_p = "end_period" in poss_df.columns
    has_start_p = "start_period" in poss_df.columns
    has_resolved = "lineup_resolved" in poss_df.columns

    pair_seconds: dict[tuple[int, int, int], float] = defaultdict(float)
    max_period: dict[int, int] = {}

    n_rows = 0
    n_unresolved = 0
    n_non_positive_dur = 0
    n_non5_home = 0
    n_non5_away = 0

    gids = poss_df["game_id"].to_numpy()
    durs = poss_df["duration_seconds"].to_numpy()
    homes = poss_df["home_on_court"].to_numpy()
    aways = poss_df["away_on_court"].to_numpy()
    end_ps = poss_df["end_period"].to_numpy() if has_end_p else None
    start_ps = poss_df["start_period"].to_numpy() if has_start_p else None
    resolved = poss_df["lineup_resolved"].to_numpy() if has_resolved else None

    for i in range(len(gids)):
        n_rows += 1
        gid = int(gids[i])

        # Track max period reached even on 0-duration possessions.
        p_hi = 0
        if end_ps is not None and pd.notna(end_ps[i]):
            p_hi = max(p_hi, int(end_ps[i]))
        if start_ps is not None and pd.notna(start_ps[i]):
            p_hi = max(p_hi, int(start_ps[i]))
        prev_p = max_period.get(gid, 0)
        if p_hi > prev_p:
            max_period[gid] = p_hi

        if resolved is not None and (resolved[i] is False or resolved[i] == 0):
            n_unresolved += 1

        dur_raw = durs[i]
        if dur_raw is None or not math.isfinite(float(dur_raw)):
            n_non_positive_dur += 1
            continue
        dur = float(dur_raw)
        if dur <= 0.0:
            n_non_positive_dur += 1
            continue

        for is_home, lineup in ((True, homes[i]), (False, aways[i])):
            if lineup is None:
                continue
            # Deduplicate IDs within a side so no self-pair or double-count occurs.
            uniq = sorted({int(p) for p in lineup if p is not None and math.isfinite(float(p))})
            if len(uniq) != 5:
                if is_home:
                    n_non5_home += 1
                else:
                    n_non5_away += 1
            m = len(uniq)
            for idx_a in range(m - 1):
                pa = uniq[idx_a]
                for idx_b in range(idx_a + 1, m):
                    pair_seconds[(gid, pa, uniq[idx_b])] += dur

    # Build game_lengths_df for every game seen in possessions.
    game_len_rows = []
    n_missing_period = 0
    for gid in sorted(max_period.keys()):
        mp = max_period[gid]
        if mp <= 0:
            n_missing_period += 1
            mp_eff = 4
        else:
            mp_eff = mp
        ot = max(0, mp_eff - 4)
        game_len_rows.append(
            {
                "game_id": gid,
                "max_period": mp,
                "ot_periods": ot,
                "game_length_minutes": 48.0 + 5.0 * ot,
            }
        )
    game_lengths_df = pd.DataFrame(
        game_len_rows,
        columns=["game_id", "max_period", "ot_periods", "game_length_minutes"],
    )

    if pair_seconds:
        keys = sorted(pair_seconds.keys())
        pair_df = pd.DataFrame(
            {
                "game_id": np.fromiter((k[0] for k in keys), dtype=np.int64, count=len(keys)),
                "player_a": np.fromiter((k[1] for k in keys), dtype=np.int64, count=len(keys)),
                "player_b": np.fromiter((k[2] for k in keys), dtype=np.int64, count=len(keys)),
                "shared_seconds": np.fromiter(
                    (pair_seconds[k] for k in keys), dtype=np.float64, count=len(keys)
                ),
            }
        )
        pair_df["shared_minutes"] = pair_df["shared_seconds"] / 60.0
    else:
        pair_df = pd.DataFrame(
            columns=["game_id", "player_a", "player_b", "shared_seconds", "shared_minutes"]
        )

    diagnostics = {
        "n_possession_rows": n_rows,
        "n_games": len(game_lengths_df),
        "n_pair_game_rows_positive_shared": int(len(pair_df)),
        "n_lineup_unresolved_rows": n_unresolved,
        "n_non_positive_duration_rows": n_non_positive_dur,
        "n_non5_home_lineups": n_non5_home,
        "n_non5_away_lineups": n_non5_away,
        "n_games_missing_period_defaulted_48": n_missing_period,
        "n_ot_games": int((game_lengths_df["ot_periods"] > 0).sum()) if len(game_lengths_df) else 0,
    }
    return pair_df, game_lengths_df, diagnostics


def _cache_fingerprint(poss_path: Path) -> str:
    files = _resolve_possession_files(poss_path)
    parts = []
    for f in files:
        st = f.stat()
        parts.append(f"{f.resolve()}:{st.st_size}:{int(st.st_mtime)}")
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]


def load_or_build_shared_minutes_cache(
    poss_path: Path,
    out_dir: Path,
    *,
    rebuild_cache: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Precompute per-game pair shared minutes once and cache under ``out_dir``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    pairs_cache = out_dir / "pair_shared_minutes.parquet"
    lengths_cache = out_dir / "game_lengths.parquet"
    meta_cache = out_dir / "pair_shared_minutes_meta.json"
    fp = _cache_fingerprint(poss_path)

    if (
        not rebuild_cache
        and pairs_cache.exists()
        and lengths_cache.exists()
        and meta_cache.exists()
    ):
        meta = json.loads(meta_cache.read_text(encoding="utf-8"))
        if meta.get("fingerprint") == fp:
            pair_df = pd.read_parquet(pairs_cache)
            game_lengths_df = pd.read_parquet(lengths_cache)
            diag = dict(meta.get("diagnostics", {}))
            diag["cache_hit"] = True
            diag["cache_path"] = str(pairs_cache)
            return pair_df, game_lengths_df, diag

    poss_df = load_possessions_df(poss_path)
    pair_df, game_lengths_df, diag = compute_game_shared_minutes(poss_df)
    pair_df.to_parquet(pairs_cache, index=False)
    game_lengths_df.to_parquet(lengths_cache, index=False)
    meta_cache.write_text(
        json.dumps(
            {
                "fingerprint": fp,
                "source": str(poss_path),
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "diagnostics": diag,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    diag["cache_hit"] = False
    diag["cache_path"] = str(pairs_cache)
    return pair_df, game_lengths_df, diag


def prepare_game_order(
    game_ids: Sequence[int],
    *,
    player_games_df: pd.DataFrame | None = None,
    games_meta_df: pd.DataFrame | None = None,
    season: str = DEFAULT_SEASON,
) -> tuple[pd.DataFrame, str]:
    """Return DataFrame ``[game_id, game_date, game_order]`` sorted chronologically."""
    gid_set = sorted({int(g) for g in game_ids})
    date_map: dict[int, str] = {}
    source = "game_id_ascending_fallback"

    if games_meta_df is not None and "game_id" in games_meta_df.columns and "game_date" in games_meta_df.columns:
        gm = games_meta_df
        if "season" in gm.columns:
            gm = gm[gm["season"] == season]
        if "season_type" in gm.columns:
            gm = gm[gm["season_type"] == "regular_season"]
        for gid, dt in zip(gm["game_id"], gm["game_date"]):
            if pd.notna(dt):
                date_map[int(gid)] = pd.Timestamp(dt).strftime("%Y-%m-%d")
        if all(g in date_map for g in gid_set) and gid_set:
            source = "games_meta_game_date"
    elif player_games_df is not None and "game_date" in player_games_df.columns:
        for gid, dt in zip(player_games_df["game_id"], player_games_df["game_date"]):
            if pd.notna(dt):
                date_map[int(gid)] = pd.Timestamp(dt).strftime("%Y-%m-%d")
        if all(g in date_map for g in gid_set) and gid_set:
            source = "player_games_game_date"

    rows = [
        {
            "game_id": g,
            "game_date": date_map.get(g, f"__gid_{g}"),
        }
        for g in gid_set
    ]
    order_df = pd.DataFrame(rows, columns=["game_id", "game_date"])
    if source != "game_id_ascending_fallback":
        order_df = order_df.sort_values(["game_date", "game_id"], kind="mergesort").reset_index(drop=True)
    else:
        order_df = order_df.sort_values(["game_id"], kind="mergesort").reset_index(drop=True)
    order_df["game_order"] = np.arange(len(order_df), dtype=np.int64)
    return order_df, source


# ---------------------------------------------------------------------------
# Walk-forward features, smoothed empirical CDFs, and truncation exactness
# ---------------------------------------------------------------------------

def _laplace_empirical_cdf_pair(
    prior_counts: np.ndarray,
    prior_total: int,
    y: int,
    support_max: int,
    alpha_total: float = LAPLACE_ALPHA_TOTAL,
) -> tuple[float, float]:
    """Return ``(F(y - 1), F(y))`` for Laplace-smoothed empirical CDF over ``0..support_max``.

    For each integer ``k in [0, support_max]``, probability mass is
    ``(count(k) + s) / (prior_total + alpha_total)`` with ``s = alpha_total / (support_max + 1)``.
    If ``y > support_max``, maps to the top cell ``[1 - tail, 1 - QUANTILE_EPS]``.
    """
    n_bins = support_max + 1
    s = alpha_total / float(n_bins)
    denom = float(prior_total) + alpha_total
    if y < 0:
        return 0.0, QUANTILE_EPS
    if y > support_max:
        tail = max(QUANTILE_EPS, s / denom)
        return max(0.0, 1.0 - tail), 1.0
    c_lt = int(prior_counts[:y].sum()) if y > 0 else 0
    c_y = int(prior_counts[y])
    f_lo = (c_lt + y * s) / denom
    f_hi = (c_lt + c_y + (y + 1) * s) / denom
    return float(f_lo), float(f_hi)


def build_walkforward_dataset(
    player_games_df: pd.DataFrame,
    pair_shared_df: pd.DataFrame,
    game_lengths_df: pd.DataFrame,
    game_order_df: pd.DataFrame,
    *,
    season: str = DEFAULT_SEASON,
    min_prior_shared: int = MIN_PRIOR_SHARED_GAMES,
    min_prior_player: int = MIN_PRIOR_PLAYER_GAMES,
    alpha_total: float = LAPLACE_ALPHA_TOTAL,
) -> tuple[pd.DataFrame, dict[str, int], pd.DataFrame]:
    """Build walk-forward eligible pair-game and pair-family datasets.

    Returns ``(pair_family_df, exclusions, active_pg_df)``.
    """
    pg = player_games_df.copy()
    if "season" in pg.columns:
        pg = pg[pg["season"] == season].copy()

    valid_games = set(game_lengths_df["game_id"].astype(int)) & set(game_order_df["game_id"].astype(int))
    excl_not_in_poss = int((~pg["game_id"].astype(int).isin(valid_games)).sum())
    pg = pg[pg["game_id"].astype(int).isin(valid_games)].copy()

    team_str = pg["team"].fillna("").astype(str).str.strip()
    empty_team_mask = team_str == ""
    excl_empty_team = int(empty_team_mask.sum())
    pg = pg[~empty_team_mask].copy()
    pg["team"] = team_str[~empty_team_mask]

    pg["minutes"] = pd.to_numeric(pg["minutes"], errors="coerce").fillna(0.0)
    zero_min_mask = pg["minutes"] <= 0.0
    excl_zero_min = int(zero_min_mask.sum())
    pg = pg[~zero_min_mask].copy()

    pg["game_id"] = pg["game_id"].astype(np.int64)
    pg["person_id"] = pg["person_id"].astype(np.int64)
    pg["pts"] = pg["pts"].astype(np.int64)
    pg["ast"] = pg["ast"].astype(np.int64)
    pg["reb"] = pg["reb"].astype(np.int64)
    pg["pr"] = pg["pts"] + pg["reb"]
    pg["pa"] = pg["pts"] + pg["ast"]
    pg["pra"] = pg["pts"] + pg["reb"] + pg["ast"]
    pg["ra"] = pg["reb"] + pg["ast"]

    len_map = dict(zip(game_lengths_df["game_id"].astype(int), game_lengths_df["game_length_minutes"].astype(float)))
    order_map = dict(zip(game_order_df["game_id"].astype(int), game_order_df["game_order"].astype(int)))
    date_map = dict(zip(game_order_df["game_id"].astype(int), game_order_df["game_date"].astype(str)))

    pg["game_length_minutes"] = pg["game_id"].map(len_map)
    pg["game_order"] = pg["game_id"].map(order_map)
    pg["game_date"] = pg["game_id"].map(date_map)
    pg = pg.sort_values(["game_order", "game_id", "team", "person_id"], kind="mergesort").reset_index(drop=True)

    # Index positive shared minutes by (game_id, player_a, player_b).
    shared_lookup: dict[tuple[int, int, int], float] = {}
    if len(pair_shared_df):
        for g, pa, pb, sm in zip(
            pair_shared_df["game_id"].to_numpy(),
            pair_shared_df["player_a"].to_numpy(),
            pair_shared_df["player_b"].to_numpy(),
            pair_shared_df["shared_minutes"].to_numpy(),
        ):
            a_i, b_i = (int(pa), int(pb)) if int(pa) < int(pb) else (int(pb), int(pa))
            shared_lookup[(int(g), a_i, b_i)] = float(sm)

    # Walk-forward running states updated strictly AFTER processing each game.
    pair_n: dict[tuple[int, int], int] = defaultdict(int)
    pair_sum_shared: dict[tuple[int, int], float] = defaultdict(float)
    pair_sum_expected: dict[tuple[int, int], float] = defaultdict(float)

    player_n: dict[int, int] = defaultdict(int)
    player_hist_counts: dict[tuple[int, str], np.ndarray] = {}

    def _get_counts(pid: int, fam: str) -> np.ndarray:
        key = (pid, fam)
        arr = player_hist_counts.get(key)
        if arr is None:
            arr = np.zeros(SUPPORT_MAX[fam] + 1, dtype=np.int64)
            player_hist_counts[key] = arr
        return arr

    # Output collectors (pair-family rows).
    out_game_id: list[int] = []
    out_game_order: list[int] = []
    out_game_date: list[str] = []
    out_team: list[str] = []
    out_pa: list[int] = []
    out_pb: list[int] = []
    out_family: list[str] = []
    out_n_prior_shared: list[int] = []
    out_sum_shared: list[float] = []
    out_sum_expected: list[float] = []
    out_co_min_mean: list[float] = []
    out_min_overlap: list[float] = []
    out_n_prior_a: list[int] = []
    out_n_prior_b: list[int] = []
    out_ya: list[int] = []
    out_yb: list[int] = []
    out_ua_lo: list[float] = []
    out_ua_hi: list[float] = []
    out_vb_lo: list[float] = []
    out_vb_hi: list[float] = []

    total_pair_games = 0
    excl_pair_lt_5 = 0
    excl_zero_expected = 0
    excl_player_lt_10_pair_games = 0

    for g_order, g_df in pg.groupby("game_order", sort=True):
        gid = int(g_df["game_id"].iloc[0])
        g_date = str(g_df["game_date"].iloc[0])
        g_len = float(g_df["game_length_minutes"].iloc[0])

        # Stage 1: Score all teammate pairs in this game using strictly prior state (< g_order).
        pending_pair_updates: list[tuple[int, int, float, float]] = []
        for team, t_df in g_df.groupby("team", sort=True):
            pids = t_df["person_id"].to_numpy()
            mins = t_df["minutes"].to_numpy()
            stat_arrays = {fam: t_df[fam].to_numpy() for fam in COMBO_STATS}
            m = len(pids)
            for i in range(m - 1):
                pa = int(pids[i])
                ma = float(mins[i])
                na = player_n[pa]
                for j in range(i + 1, m):
                    pb = int(pids[j])
                    mb = float(mins[j])
                    nb = player_n[pb]
                    total_pair_games += 1

                    # Queue update for strictly AFTER this game.
                    sm_g = shared_lookup.get((gid, pa, pb), 0.0)
                    exp_g = (ma * mb) / g_len if g_len > 0.0 else 0.0
                    pending_pair_updates.append((pa, pb, sm_g, exp_g))

                    pk = (pa, pb)
                    np_shared = pair_n[pk]
                    if np_shared < min_prior_shared:
                        excl_pair_lt_5 += 1
                        continue
                    sum_exp = pair_sum_expected[pk]
                    if sum_exp <= 0.0:
                        excl_zero_expected += 1
                        continue
                    if na < min_prior_player or nb < min_prior_player:
                        excl_player_lt_10_pair_games += 1
                        continue

                    sum_sh = pair_sum_shared[pk]
                    co_mean = sum_sh / float(np_shared)
                    overlap = sum_sh / sum_exp

                    for fam in COMBO_STATS:
                        ya = int(stat_arrays[fam][i])
                        yb = int(stat_arrays[fam][j])
                        smax = SUPPORT_MAX[fam]
                        ua_lo, ua_hi = _laplace_empirical_cdf_pair(
                            _get_counts(pa, fam), na, ya, smax, alpha_total
                        )
                        vb_lo, vb_hi = _laplace_empirical_cdf_pair(
                            _get_counts(pb, fam), nb, yb, smax, alpha_total
                        )
                        out_game_id.append(gid)
                        out_game_order.append(int(g_order))
                        out_game_date.append(g_date)
                        out_team.append(str(team))
                        out_pa.append(pa)
                        out_pb.append(pb)
                        out_family.append(fam)
                        out_n_prior_shared.append(np_shared)
                        out_sum_shared.append(sum_sh)
                        out_sum_expected.append(sum_exp)
                        out_co_min_mean.append(co_mean)
                        out_min_overlap.append(overlap)
                        out_n_prior_a.append(na)
                        out_n_prior_b.append(nb)
                        out_ya.append(ya)
                        out_yb.append(yb)
                        out_ua_lo.append(ua_lo)
                        out_ua_hi.append(ua_hi)
                        out_vb_lo.append(vb_lo)
                        out_vb_hi.append(vb_hi)

        # Stage 2: Update running histories with current game (for future games > g_order only).
        for pa, pb, sm_g, exp_g in pending_pair_updates:
            pk = (pa, pb)
            pair_n[pk] += 1
            pair_sum_shared[pk] += sm_g
            pair_sum_expected[pk] += exp_g

        pids_all = g_df["person_id"].to_numpy()
        for k_idx in range(len(pids_all)):
            pid = int(pids_all[k_idx])
            player_n[pid] += 1
        for fam in COMBO_STATS:
            smax = SUPPORT_MAX[fam]
            vals = g_df[fam].to_numpy()
            for k_idx in range(len(pids_all)):
                pid = int(pids_all[k_idx])
                y_val = int(vals[k_idx])
                if 0 <= y_val <= smax:
                    _get_counts(pid, fam)[y_val] += 1

    pair_family_df = pd.DataFrame(
        {
            "game_id": np.array(out_game_id, dtype=np.int64),
            "game_order": np.array(out_game_order, dtype=np.int64),
            "game_date": out_game_date,
            "team": out_team,
            "player_a": np.array(out_pa, dtype=np.int64),
            "player_b": np.array(out_pb, dtype=np.int64),
            "family": out_family,
            "n_prior_shared": np.array(out_n_prior_shared, dtype=np.int64),
            "sum_shared": np.array(out_sum_shared, dtype=np.float64),
            "sum_expected": np.array(out_sum_expected, dtype=np.float64),
            "co_minutes_mean": np.array(out_co_min_mean, dtype=np.float64),
            "minutes_overlap": np.array(out_min_overlap, dtype=np.float64),
            "n_prior_a": np.array(out_n_prior_a, dtype=np.int64),
            "n_prior_b": np.array(out_n_prior_b, dtype=np.int64),
            "y_a": np.array(out_ya, dtype=np.int64),
            "y_b": np.array(out_yb, dtype=np.int64),
            "u_a_lo": np.array(out_ua_lo, dtype=np.float64),
            "u_a_hi": np.array(out_ua_hi, dtype=np.float64),
            "v_b_lo": np.array(out_vb_lo, dtype=np.float64),
            "v_b_hi": np.array(out_vb_hi, dtype=np.float64),
        }
    )

    exclusions = {
        "player_game_rows_not_in_possessions": excl_not_in_poss,
        "player_game_rows_empty_team_dnp": excl_empty_team,
        "player_game_rows_zero_minutes_same_team": excl_zero_min,
        "total_teammate_pair_games_both_played": total_pair_games,
        "excluded_pair_games_prior_shared_lt_5": excl_pair_lt_5,
        "excluded_pair_games_zero_expected_minutes": excl_zero_expected,
        "excluded_pair_games_player_prior_lt_10": excl_player_lt_10_pair_games,
        "excluded_pair_family_rows_prior_shared_lt_5": excl_pair_lt_5 * len(COMBO_STATS),
        "excluded_pair_family_rows_zero_expected_minutes": excl_zero_expected * len(COMBO_STATS),
        "excluded_pair_family_rows_player_prior_lt_10": excl_player_lt_10_pair_games * len(COMBO_STATS),
    }
    return pair_family_df, exclusions, pg


def run_truncation_exactness_check(
    pair_family_df: pd.DataFrame,
    active_pg_df: pd.DataFrame,
    pair_shared_df: pd.DataFrame,
    *,
    n_samples: int = MIN_CAUSALITY_SAMPLES,
    seed: int = DEFAULT_SEED,
    alpha_total: float = LAPLACE_ALPHA_TOTAL,
) -> dict[str, Any]:
    """Recompute features and marginal CDF endpoints from strictly truncated frames
    (``game_order < order(k)``) for at least ``n_samples`` sampled ``(pair, game)`` rows
    and assert exact equality with the full-frame values.
    """
    if len(pair_family_df) == 0:
        return {
            "passed": False,
            "reason": "no_eligible_rows",
            "n_requested": n_samples,
            "n_checked": 0,
            "n_mismatches": 0,
            "max_abs_diff": None,
            "mismatches": [],
        }

    # Sample unique (game_id, player_a, player_b) rows.
    uniq_rows = pair_family_df.drop_duplicates(["game_id", "player_a", "player_b"]).reset_index(drop=True)
    if len(uniq_rows) < n_samples:
        return {
            "passed": False,
            "reason": f"fewer_than_{n_samples}_eligible_pair_games",
            "n_requested": n_samples,
            "n_checked": 0,
            "n_available": int(len(uniq_rows)),
            "n_mismatches": 0,
            "max_abs_diff": None,
            "mismatches": [],
        }

    rng = np.random.default_rng(seed)
    pick_idx = rng.choice(len(uniq_rows), size=n_samples, replace=False)
    sampled = uniq_rows.iloc[pick_idx]

    # Build lookup for all family rows matching sampled (game_id, player_a, player_b).
    fam_lookup: dict[tuple[int, int, int, str], Any] = {}
    sample_keys = {
        (int(r.game_id), int(r.player_a), int(r.player_b)) for r in sampled.itertuples(index=False)
    }
    sample_gids = {k[0] for k in sample_keys}
    sub_fam = pair_family_df[pair_family_df["game_id"].isin(sample_gids)]
    for r in sub_fam.itertuples(index=False):
        key3 = (int(r.game_id), int(r.player_a), int(r.player_b))
        if key3 in sample_keys:
            fam_lookup[(key3[0], key3[1], key3[2], str(r.family))] = r

    # Index shared minutes per (game_id, player_a, player_b).
    shared_lookup: dict[tuple[int, int, int], float] = {}
    if len(pair_shared_df):
        for g, pa, pb, sm in zip(
            pair_shared_df["game_id"].to_numpy(),
            pair_shared_df["player_a"].to_numpy(),
            pair_shared_df["player_b"].to_numpy(),
            pair_shared_df["shared_minutes"].to_numpy(),
        ):
            a_i, b_i = (int(pa), int(pb)) if int(pa) < int(pb) else (int(pb), int(pa))
            shared_lookup[(int(g), a_i, b_i)] = float(sm)

    max_diff = 0.0
    n_exact_bit_equal = 0
    mismatches: list[dict[str, Any]] = []

    for r in sampled.itertuples(index=False):
        gid = int(r.game_id)
        g_ord = int(r.game_order)
        pa = int(r.player_a)
        pb = int(r.player_b)

        # Strictly truncate the active player_games frame to games < g_ord.
        trunc = active_pg_df[active_pg_df["game_order"] < g_ord]

        pa_rows = trunc[trunc["person_id"] == pa]
        pb_rows = trunc[trunc["person_id"] == pb]

        # Inner join on (game_id, team) for prior games where both played same team.
        both = pa_rows[["game_id", "game_order", "game_length_minutes", "team", "minutes"]].merge(
            pb_rows[["game_id", "team", "minutes"]],
            on=["game_id", "team"],
            suffixes=("_a", "_b"),
        ).sort_values(["game_order", "game_id"], kind="mergesort")

        n_sh_t = int(len(both))
        sum_sh_t = 0.0
        sum_exp_t = 0.0
        for b_row in both.itertuples(index=False):
            sum_sh_t += shared_lookup.get((int(b_row.game_id), pa, pb), 0.0)
            sum_exp_t += (float(b_row.minutes_a) * float(b_row.minutes_b)) / float(b_row.game_length_minutes)

        co_mean_t = sum_sh_t / float(n_sh_t) if n_sh_t > 0 else float("nan")
        overlap_t = sum_sh_t / sum_exp_t if sum_exp_t > 0.0 else float("nan")

        row_diffs = {
            "n_prior_shared": abs(n_sh_t - int(r.n_prior_shared)),
            "sum_shared": abs(sum_sh_t - float(r.sum_shared)),
            "sum_expected": abs(sum_exp_t - float(r.sum_expected)),
            "co_minutes_mean": abs(co_mean_t - float(r.co_minutes_mean)),
            "minutes_overlap": abs(overlap_t - float(r.minutes_overlap)),
            "n_prior_a": abs(int(len(pa_rows)) - int(r.n_prior_a)),
            "n_prior_b": abs(int(len(pb_rows)) - int(r.n_prior_b)),
        }

        bit_exact = (
            n_sh_t == int(r.n_prior_shared)
            and sum_sh_t == float(r.sum_shared)
            and sum_exp_t == float(r.sum_expected)
            and co_mean_t == float(r.co_minutes_mean)
            and overlap_t == float(r.minutes_overlap)
            and int(len(pa_rows)) == int(r.n_prior_a)
            and int(len(pb_rows)) == int(r.n_prior_b)
        )

        # Also verify marginal CDF endpoints across all 4 families from truncated frame.
        na_t = int(len(pa_rows))
        nb_t = int(len(pb_rows))
        for fam in COMBO_STATS:
            fr = fam_lookup.get((gid, pa, pb, fam))
            if fr is None:
                continue
            smax = SUPPORT_MAX[fam]
            ca = np.bincount(
                pa_rows[fam].to_numpy()[(pa_rows[fam].to_numpy() >= 0) & (pa_rows[fam].to_numpy() <= smax)],
                minlength=smax + 1,
            )
            cb = np.bincount(
                pb_rows[fam].to_numpy()[(pb_rows[fam].to_numpy() >= 0) & (pb_rows[fam].to_numpy() <= smax)],
                minlength=smax + 1,
            )
            ua_lo_t, ua_hi_t = _laplace_empirical_cdf_pair(ca, na_t, int(fr.y_a), smax, alpha_total)
            vb_lo_t, vb_hi_t = _laplace_empirical_cdf_pair(cb, nb_t, int(fr.y_b), smax, alpha_total)
            row_diffs[f"{fam}_ua_lo"] = abs(ua_lo_t - float(fr.u_a_lo))
            row_diffs[f"{fam}_ua_hi"] = abs(ua_hi_t - float(fr.u_a_hi))
            row_diffs[f"{fam}_vb_lo"] = abs(vb_lo_t - float(fr.v_b_lo))
            row_diffs[f"{fam}_vb_hi"] = abs(vb_hi_t - float(fr.v_b_hi))
            if not (
                ua_lo_t == float(fr.u_a_lo)
                and ua_hi_t == float(fr.u_a_hi)
                and vb_lo_t == float(fr.v_b_lo)
                and vb_hi_t == float(fr.v_b_hi)
            ):
                bit_exact = False

        local_max = max(row_diffs.values())
        if local_max > max_diff:
            max_diff = local_max
        if bit_exact:
            n_exact_bit_equal += 1
        elif local_max > 1e-12:
            mismatches.append(
                {
                    "game_id": gid,
                    "player_a": pa,
                    "player_b": pb,
                    "max_abs_diff": local_max,
                    "diffs": {k: v for k, v in row_diffs.items() if v > 1e-12},
                }
            )

    passed = len(mismatches) == 0
    return {
        "passed": passed,
        "n_requested": n_samples,
        "n_checked": int(len(sampled)),
        "n_exact_bit_equal": n_exact_bit_equal,
        "n_mismatches": len(mismatches),
        "max_abs_diff": float(max_diff),
        "tolerance": 1e-12,
        "checks_included": [
            "n_prior_shared",
            "sum_shared",
            "sum_expected",
            "co_minutes_mean",
            "minutes_overlap",
            "n_prior_a",
            "n_prior_b",
            "marginal_cdf_endpoints_all_4_families",
        ],
        "mismatches": mismatches[:10],
    }


# ---------------------------------------------------------------------------
# Scoring: per-game-date-batch walk-forward copula fit, LL, PIT, ECE, KS
# ---------------------------------------------------------------------------

def decile_ece(pits: np.ndarray) -> float:
    """Decile-binned ECE: unweighted mean of ``|mean(PIT in bin) - bin center|`` over non-empty bins."""
    pits = np.asarray(pits, dtype=np.float64)
    if pits.size == 0:
        return float("nan")
    bin_idx = np.clip(np.floor(pits * 10.0).astype(np.int64), 0, 9)
    errs = []
    for b in range(10):
        mask = bin_idx == b
        if np.any(mask):
            center = (b + 0.5) / 10.0
            errs.append(abs(float(np.mean(pits[mask])) - center))
    return float(np.mean(errs)) if errs else float("nan")


def pit_ks_distance(pits: np.ndarray) -> float:
    """Exact one-sample KS statistic comparing ``pits`` against ``Uniform(0, 1)``."""
    pits = np.asarray(pits, dtype=np.float64)
    if pits.size == 0:
        return float("nan")
    return float(stats.kstest(pits, "uniform").statistic)


def _cluster_bootstrap_ece_reduction(
    pit_base: np.ndarray,
    pit_cand: np.ndarray,
    game_ids: np.ndarray,
    *,
    n_boot: int = DEFAULT_N_BOOT,
    alpha: float = 0.05,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Game-clustered bootstrap 95% CI on ``ECE_baseline - ECE_candidate``.

    Pre-aggregates per-game decile bin sums/counts so 2,000 resamples execute in
    milliseconds while matching ``common_stats.clustered_bootstrap_ci``'s exact
    canonical cluster sorting, ``random.Random(seed)`` draws, and percentile rule.
    """
    n_obs = int(len(pit_base))
    if n_obs == 0:
        return {
            "point": None,
            "ci_low": None,
            "ci_high": None,
            "n_obs": 0,
            "n_clusters": 0,
            "n_boot": n_boot,
            "alpha": alpha,
            "seed": seed,
            "method": "cluster_bootstrap_percentile_decile_ece_exact",
        }

    ece_b_point = decile_ece(pit_base)
    ece_c_point = decile_ece(pit_cand)
    point = float(ece_b_point - ece_c_point)

    keys_str = np.array([str(g) for g in game_ids])
    cluster_keys = sorted(set(keys_str.tolist()))
    n_clusters = len(cluster_keys)
    base = {
        "n_obs": n_obs,
        "n_clusters": n_clusters,
        "n_boot": n_boot,
        "alpha": alpha,
        "seed": seed,
        "method": "cluster_bootstrap_percentile_decile_ece_exact",
    }
    if n_clusters == 1:
        return {**base, "point": point, "ci_low": point, "ci_high": point}

    key_to_idx = {k: i for i, k in enumerate(cluster_keys)}
    c_idx = np.fromiter((key_to_idx[k] for k in keys_str), dtype=np.int64, count=n_obs)

    b_bin = np.clip(np.floor(pit_base * 10.0).astype(np.int64), 0, 9)
    c_bin = np.clip(np.floor(pit_cand * 10.0).astype(np.int64), 0, 9)

    b_sum = np.zeros((n_clusters, 10), dtype=np.float64)
    b_cnt = np.zeros((n_clusters, 10), dtype=np.float64)
    c_sum = np.zeros((n_clusters, 10), dtype=np.float64)
    c_cnt = np.zeros((n_clusters, 10), dtype=np.float64)

    np.add.at(b_sum, (c_idx, b_bin), pit_base)
    np.add.at(b_cnt, (c_idx, b_bin), 1.0)
    np.add.at(c_sum, (c_idx, c_bin), pit_cand)
    np.add.at(c_cnt, (c_idx, c_bin), 1.0)

    centers = (np.arange(10, dtype=np.float64) + 0.5) / 10.0
    rng = random.Random(seed)
    boots: list[float] = []
    for _ in range(n_boot):
        picks = rng.choices(range(n_clusters), k=n_clusters)
        bs = b_sum[picks].sum(axis=0)
        bc = b_cnt[picks].sum(axis=0)
        cs = c_sum[picks].sum(axis=0)
        cc = c_cnt[picks].sum(axis=0)
        bm = bc > 0
        cm = cc > 0
        eb = float(np.mean(np.abs(bs[bm] / bc[bm] - centers[bm])))
        ec = float(np.mean(np.abs(cs[cm] / cc[cm] - centers[cm])))
        boots.append(eb - ec)

    lo_q = 100.0 * (alpha / 2.0)
    hi_q = 100.0 * (1.0 - alpha / 2.0)
    return {
        **base,
        "point": point,
        "ci_low": percentile(boots, lo_q),
        "ci_high": percentile(boots, hi_q),
    }


def score_walkforward_arms(
    pair_family_df: pd.DataFrame,
    *,
    min_fit_rows: int = MIN_FIT_ROWS,
    seed: int = DEFAULT_SEED,
    rho_clip: float = RHO_CLIP,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run per-``game_date``-batch walk-forward copula calibration and score both arms."""
    df = pair_family_df.sort_values(
        ["game_date", "game_order", "game_id", "player_a", "player_b", "family"],
        kind="mergesort",
    ).reset_index(drop=True)

    n = len(df)
    rng = np.random.default_rng(seed)
    u_rand = rng.random(n)

    x_base = df["co_minutes_mean"].to_numpy(dtype=np.float64)
    x_cand = df["minutes_overlap"].to_numpy(dtype=np.float64)
    u_lo = df["u_a_lo"].to_numpy(dtype=np.float64)
    u_hi = df["u_a_hi"].to_numpy(dtype=np.float64)
    v_lo = df["v_b_lo"].to_numpy(dtype=np.float64)
    v_hi = df["v_b_hi"].to_numpy(dtype=np.float64)
    dates = df["game_date"].to_numpy()

    # Mid-PIT Gaussianized stat correlation diagnostic per prior row.
    z_mid_a = stats.norm.ppf(_clamp_u(0.5 * (u_lo + u_hi)))
    z_mid_b = stats.norm.ppf(_clamp_u(0.5 * (v_lo + v_hi)))
    z_prod = z_mid_a * z_mid_b

    a_base_arr = np.zeros(n, dtype=np.float64)
    a_cand_arr = np.zeros(n, dtype=np.float64)
    rho_base = np.zeros(n, dtype=np.float64)
    rho_cand = np.zeros(n, dtype=np.float64)
    ll_base = np.zeros(n, dtype=np.float64)
    ll_cand = np.zeros(n, dtype=np.float64)
    pit_base = np.zeros(n, dtype=np.float64)
    pit_cand = np.zeros(n, dtype=np.float64)

    batch_trace: list[dict[str, Any]] = []
    n_cold_start_batches = 0
    n_cold_start_rows = 0
    prev_a_b: float | None = None
    prev_a_c: float | None = None

    # Group contiguous slices by game_date (sorted above).
    unique_dates: list[str] = []
    boundaries: list[tuple[int, int]] = []
    if n > 0:
        start = 0
        cur = str(dates[0])
        for i in range(1, n):
            d_i = str(dates[i])
            if d_i != cur:
                unique_dates.append(cur)
                boundaries.append((start, i))
                start = i
                cur = d_i
        unique_dates.append(cur)
        boundaries.append((start, n))

    for d_str, (s_idx, e_idx) in zip(unique_dates, boundaries):
        # Strictly prior rows: indices [0, s_idx) all have game_date < d_str.
        n_prior = s_idx
        if n_prior < min_fit_rows:
            a_b = 0.0
            a_c = 0.0
            train_ll_b = None
            train_ll_c = None
            realized_corr = float(np.mean(z_prod[:n_prior])) if n_prior > 0 else None
            n_cold_start_batches += 1
            n_cold_start_rows += e_idx - s_idx
            is_cold = True
        else:
            fit_b = fit_copula_slope(
                x_base[:n_prior],
                u_lo[:n_prior],
                u_hi[:n_prior],
                v_lo[:n_prior],
                v_hi[:n_prior],
                a_bound=0.30,
                rho_clip=rho_clip,
                warm_start_a=prev_a_b,
            )
            fit_c = fit_copula_slope(
                x_cand[:n_prior],
                u_lo[:n_prior],
                u_hi[:n_prior],
                v_lo[:n_prior],
                v_hi[:n_prior],
                a_bound=1.50,
                rho_clip=rho_clip,
                warm_start_a=prev_a_c,
            )
            a_b = fit_b["a"]
            a_c = fit_c["a"]
            prev_a_b = a_b
            prev_a_c = a_c
            train_ll_b = fit_b["train_ll"]
            train_ll_c = fit_c["train_ll"]
            realized_corr = float(np.mean(z_prod[:n_prior]))
            is_cold = False

        rb = np.clip(a_b * x_base[s_idx:e_idx], -rho_clip, rho_clip)
        rc = np.clip(a_c * x_cand[s_idx:e_idx], -rho_clip, rho_clip)
        pb, cll_b = gaussian_copula_rect_prob_and_cll(
            u_lo[s_idx:e_idx], u_hi[s_idx:e_idx], v_lo[s_idx:e_idx], v_hi[s_idx:e_idx], rb
        )
        pc, cll_c = gaussian_copula_rect_prob_and_cll(
            u_lo[s_idx:e_idx], u_hi[s_idx:e_idx], v_lo[s_idx:e_idx], v_hi[s_idx:e_idx], rc
        )

        a_base_arr[s_idx:e_idx] = a_b
        a_cand_arr[s_idx:e_idx] = a_c
        rho_base[s_idx:e_idx] = rb
        rho_cand[s_idx:e_idx] = rc
        ll_base[s_idx:e_idx] = -np.log(pb)
        ll_cand[s_idx:e_idx] = -np.log(pc)
        pit_base[s_idx:e_idx] = randomized_joint_pit(cll_b, pb, u_rand[s_idx:e_idx])
        pit_cand[s_idx:e_idx] = randomized_joint_pit(cll_c, pc, u_rand[s_idx:e_idx])

        batch_trace.append(
            {
                "batch_key": d_str,
                "n_batch_rows": int(e_idx - s_idx),
                "n_prior_fit_rows": int(n_prior),
                "cold_start": is_cold,
                "a_baseline": float(a_b),
                "a_candidate": float(a_c),
                "train_ll_baseline": train_ll_b,
                "train_ll_candidate": train_ll_c,
                "prior_realized_gaussian_corr_diag": realized_corr,
            }
        )

    scored = df.copy()
    scored["u_rand"] = u_rand
    scored["a_baseline"] = a_base_arr
    scored["a_candidate"] = a_cand_arr
    scored["rho_baseline"] = rho_base
    scored["rho_candidate"] = rho_cand
    scored["ll_baseline"] = ll_base
    scored["ll_candidate"] = ll_cand
    scored["ll_gain"] = ll_base - ll_cand
    scored["pit_baseline"] = pit_base
    scored["pit_candidate"] = pit_cand

    fit_info = {
        "batch_unit": "game_date_strictly_prior",
        "min_fit_rows": min_fit_rows,
        "rho_clip": rho_clip,
        "seed": seed,
        "n_batches": len(batch_trace),
        "n_cold_start_batches": n_cold_start_batches,
        "n_cold_start_rows": n_cold_start_rows,
        "baseline_a_bound": 0.30,
        "candidate_a_bound": 1.50,
        "final_batch": batch_trace[-1] if batch_trace else None,
        "batch_trace": batch_trace,
    }
    return scored, fit_info


def evaluate_gates_and_verdict(
    scored_df: pd.DataFrame,
    *,
    causality_check: dict[str, Any],
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
    min_rows: int = SAMPLE_LOCK_MIN_ROWS,
    min_games: int = SAMPLE_LOCK_MIN_GAMES,
) -> dict[str, Any]:
    """Apply causality gate, sample lock, and the three Neon-ruling pass bars."""
    n_rows = int(len(scored_df))
    n_games = int(scored_df["game_id"].nunique()) if n_rows > 0 else 0
    n_pair_games = (
        int(len(scored_df.drop_duplicates(["game_id", "player_a", "player_b"])))
        if n_rows > 0
        else 0
    )
    sample_lock_met = (n_rows >= min_rows) and (n_games >= min_games)

    if not causality_check.get("passed", False):
        return {
            "verdict": "CAUSALITY_CHECK_FAILED",
            "promotion_scope": None,
            "sample_lock": {
                "met": sample_lock_met,
                "min_rows": min_rows,
                "min_games": min_games,
                "n_graded_rows": n_rows,
                "n_graded_pair_games": n_pair_games,
                "n_graded_games": n_games,
            },
            "gates": None,
            "per_arm": None,
            "per_family_diagnostics": None,
        }

    if not sample_lock_met:
        return {
            "verdict": "SAMPLE_LOCK_NOT_MET",
            "promotion_scope": None,
            "sample_lock": {
                "met": False,
                "min_rows": min_rows,
                "min_games": min_games,
                "n_graded_rows": n_rows,
                "n_graded_pair_games": n_pair_games,
                "n_graded_games": n_games,
            },
            "gates": None,
            "per_arm": None,
            "per_family_diagnostics": None,
        }

    gids = scored_df["game_id"].to_numpy()
    ll_b = scored_df["ll_baseline"].to_numpy(dtype=np.float64)
    ll_c = scored_df["ll_candidate"].to_numpy(dtype=np.float64)
    ll_gain = scored_df["ll_gain"].to_numpy(dtype=np.float64)
    pit_b = scored_df["pit_baseline"].to_numpy(dtype=np.float64)
    pit_c = scored_df["pit_candidate"].to_numpy(dtype=np.float64)

    # Gate 1: paired joint LL gain >= +0.0010, game-clustered 95% CI strictly > 0.
    ll_ci = clustered_bootstrap_ci(
        ll_gain.tolist(),
        gids.tolist(),
        n_boot=n_boot,
        alpha=0.05,
        seed=seed,
    )
    gate1_pass = bool(
        ll_ci["point"] is not None
        and ll_ci["ci_low"] is not None
        and ll_ci["point"] >= GATE_LL_MIN_GAIN
        and ll_ci["ci_low"] > 0.0
    )

    # Gate 2: joint PIT ECE reduced >= 10% relative OR >= 0.3pp absolute, CI excluding 0.
    ece_b = decile_ece(pit_b)
    ece_c = decile_ece(pit_c)
    ece_abs_red = float(ece_b - ece_c)
    ece_rel_red = float(ece_abs_red / ece_b) if ece_b > 0.0 else 0.0
    ece_ci = _cluster_bootstrap_ece_reduction(
        pit_b, pit_c, gids, n_boot=n_boot, alpha=0.05, seed=seed
    )
    ece_ci_excludes_zero_pos = bool(
        ece_ci["ci_low"] is not None and ece_ci["ci_low"] > 0.0
    )
    gate2_pass = bool(
        (ece_rel_red >= GATE_ECE_MIN_REL_RED or ece_abs_red >= GATE_ECE_MIN_ABS_RED)
        and ece_ci_excludes_zero_pos
    )

    # Gate 3: worst-family PIT KS non-regression (KS_cand <= KS_base + 0.005 for every family).
    per_family: dict[str, dict[str, Any]] = {}
    worst_ks_diff = -float("inf")
    worst_ks_family: str | None = None
    gate3_pass = True

    for fam in COMBO_STATS:
        f_df = scored_df[scored_df["family"] == fam]
        if len(f_df) == 0:
            per_family[fam] = {
                "n_rows": 0,
                "diagnostic_only_no_claim": True,
                "ks_baseline": None,
                "ks_candidate": None,
                "ks_diff_cand_minus_base": None,
                "ks_pass": False,
            }
            gate3_pass = False
            continue
        f_ll_b = float(f_df["ll_baseline"].mean())
        f_ll_c = float(f_df["ll_candidate"].mean())
        f_ll_ci = clustered_bootstrap_ci(
            f_df["ll_gain"].to_numpy(dtype=np.float64).tolist(),
            f_df["game_id"].to_numpy().tolist(),
            n_boot=min(n_boot, 1000),
            alpha=0.05,
            seed=seed,
        )
        f_ece_b = decile_ece(f_df["pit_baseline"].to_numpy(dtype=np.float64))
        f_ece_c = decile_ece(f_df["pit_candidate"].to_numpy(dtype=np.float64))
        f_ks_b = pit_ks_distance(f_df["pit_baseline"].to_numpy(dtype=np.float64))
        f_ks_c = pit_ks_distance(f_df["pit_candidate"].to_numpy(dtype=np.float64))
        f_ks_diff = float(f_ks_c - f_ks_b)
        f_ks_pass = bool(f_ks_diff <= GATE_KS_MAX_WORSENING)
        if f_ks_diff > worst_ks_diff:
            worst_ks_diff = f_ks_diff
            worst_ks_family = fam
        if not f_ks_pass:
            gate3_pass = False
        per_family[fam] = {
            "n_rows": int(len(f_df)),
            "diagnostic_only_no_claim": True,
            "ll_baseline": f_ll_b,
            "ll_candidate": f_ll_c,
            "ll_gain_base_minus_cand": f_ll_ci,
            "ece_baseline": f_ece_b,
            "ece_candidate": f_ece_c,
            "ece_reduction": float(f_ece_b - f_ece_c),
            "ks_baseline": f_ks_b,
            "ks_candidate": f_ks_c,
            "ks_diff_cand_minus_base": f_ks_diff,
            "ks_pass": f_ks_pass,
        }

    all_pass = gate1_pass and gate2_pass and gate3_pass
    verdict = "PASS_OFFLINE_RESEARCH_ONLY" if all_pass else "FAIL"
    promotion_scope = (
        "Promotes minutes_overlap within offline cluster (g) research only; "
        "does NOT promote to production."
        if all_pass
        else "No promotion (failed one or more ruling pass bars)."
    )

    return {
        "verdict": verdict,
        "promotion_scope": promotion_scope,
        "sample_lock": {
            "met": True,
            "min_rows": min_rows,
            "min_games": min_games,
            "n_graded_rows": n_rows,
            "n_graded_pair_games": n_pair_games,
            "n_graded_games": n_games,
        },
        "per_arm": {
            "baseline_co_minutes": {
                "mean_joint_ll": float(np.mean(ll_b)),
                "pit_ece_decile": ece_b,
                "pit_ks_pooled": pit_ks_distance(pit_b),
                "mean_rho": float(scored_df["rho_baseline"].mean()),
                "std_rho": float(scored_df["rho_baseline"].std(ddof=0)),
                "mean_feature": float(scored_df["co_minutes_mean"].mean()),
            },
            "candidate_minutes_overlap": {
                "mean_joint_ll": float(np.mean(ll_c)),
                "pit_ece_decile": ece_c,
                "pit_ks_pooled": pit_ks_distance(pit_c),
                "mean_rho": float(scored_df["rho_candidate"].mean()),
                "std_rho": float(scored_df["rho_candidate"].std(ddof=0)),
                "mean_feature": float(scored_df["minutes_overlap"].mean()),
            },
        },
        "gates": {
            "gate1_paired_joint_ll_gain": {
                "passed": gate1_pass,
                "family_pooling": "pooled_across_all_4_families_M_1",
                "threshold_min_gain": GATE_LL_MIN_GAIN,
                "require_ci_low_gt_0": True,
                "diff_base_minus_cand": ll_ci,
            },
            "gate2_joint_pit_ece_reduction": {
                "passed": gate2_pass,
                "threshold_min_rel_reduction": GATE_ECE_MIN_REL_RED,
                "threshold_min_abs_reduction": GATE_ECE_MIN_ABS_RED,
                "require_ci_excluding_0_improving": True,
                "ece_baseline": ece_b,
                "ece_candidate": ece_c,
                "abs_reduction_base_minus_cand": ece_abs_red,
                "rel_reduction": ece_rel_red,
                "diff_base_minus_cand_ci": ece_ci,
            },
            "gate3_worst_family_pit_ks_non_regression": {
                "passed": gate3_pass,
                "threshold_max_worsening": GATE_KS_MAX_WORSENING,
                "worst_family": worst_ks_family,
                "worst_ks_diff_cand_minus_base": float(worst_ks_diff) if worst_ks_family else None,
            },
        },
        "per_family_diagnostics": per_family,
    }


# ---------------------------------------------------------------------------
# End-to-end runner & CLI
# ---------------------------------------------------------------------------

def run_b_v3(
    *,
    possessions_path: Path,
    player_games_path: Path,
    out_dir: Path,
    games_meta_path: Path | None = None,
    season: str = DEFAULT_SEASON,
    rebuild_cache: bool = False,
    n_causality_samples: int = MIN_CAUSALITY_SAMPLES,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
    min_fit_rows: int = MIN_FIT_ROWS,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    pair_shared_df, game_lengths_df, poss_diag = load_or_build_shared_minutes_cache(
        possessions_path, out_dir, rebuild_cache=rebuild_cache
    )
    player_games_df = pd.read_parquet(player_games_path)
    games_meta_df = (
        pd.read_parquet(games_meta_path)
        if (games_meta_path is not None and games_meta_path.exists())
        else None
    )

    game_order_df, order_source = prepare_game_order(
        game_lengths_df["game_id"].tolist(),
        player_games_df=player_games_df,
        games_meta_df=games_meta_df,
        season=season,
    )

    pair_family_df, exclusions, active_pg_df = build_walkforward_dataset(
        player_games_df,
        pair_shared_df,
        game_lengths_df,
        game_order_df,
        season=season,
    )

    causality = run_truncation_exactness_check(
        pair_family_df,
        active_pg_df,
        pair_shared_df,
        n_samples=n_causality_samples,
        seed=seed,
    )

    if not causality["passed"]:
        eval_out = evaluate_gates_and_verdict(
            pair_family_df,
            causality_check=causality,
            n_boot=n_boot,
            seed=seed,
        )
        fit_info = None
    else:
        scored_df, fit_info = score_walkforward_arms(
            pair_family_df,
            min_fit_rows=min_fit_rows,
            seed=seed,
        )
        eval_out = evaluate_gates_and_verdict(
            scored_df,
            causality_check=causality,
            n_boot=n_boot,
            seed=seed,
        )

    result: dict[str, Any] = {
        "borrow_id": "B-V3",
        "target_module": "nba/props/copula_combo.py (MOD-04 cluster (g), READ-ONLY)",
        "spec": "SGPLab sweep borrow B-V3 as amended by Neon ruling Dec 29, 2026, Question 4",
        "run_utc": datetime.now(timezone.utc).isoformat(),
        "season": season,
        "combo_families": list(COMBO_STATS),
        "rng_seed": seed,
        "game_order_source": order_source,
        "inputs": {
            "possessions_path": str(possessions_path),
            "player_games_path": str(player_games_path),
            "games_meta_path": str(games_meta_path) if games_meta_path else None,
        },
        "disclosures": {
            "marginal_source": (
                "Offline walk-forward empirical CDF with uniform Laplace smoothing "
                f"(alpha_total={LAPLACE_ALPHA_TOTAL}) over fixed integer support {SUPPORT_MAX}. "
                "NOT cluster (g)'s production MarginalProvider "
                "(BoardMarginalProvider / NegBin-Normal)."
            ),
            "copula_fit_cadence": (
                "One-parameter rho = clip(a * x, -0.9, 0.9) fit per game_date batch on ALL "
                "strictly prior graded pair rows (refitting per game is too slow)."
            ),
            "pit_definition": (
                "C(F_A(y_A - 1), F_B(y_B - 1); rho) + U * P(cell), with U ~ Uniform(0, 1) "
                "drawn once per row from fixed seeded RNG and shared identically across arms."
            ),
            "promotion_scope": (
                "Passing promotes minutes_overlap within offline cluster (g) research only."
            ),
        },
        "thresholds": {
            "min_prior_shared_games": MIN_PRIOR_SHARED_GAMES,
            "min_prior_player_games": MIN_PRIOR_PLAYER_GAMES,
            "min_fit_rows": min_fit_rows,
            "rho_clip": RHO_CLIP,
            "sample_lock_min_rows": SAMPLE_LOCK_MIN_ROWS,
            "sample_lock_min_games": SAMPLE_LOCK_MIN_GAMES,
        },
        "possessions_diagnostics": poss_diag,
        "exclusions": exclusions,
        "causality_check": causality,
        "calibration_fit": fit_info,
        **eval_out,
    }

    out_path = out_dir / "b_v3_result.json"
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="B-V3: minutes_overlap settling test for cluster (g)")
    p.add_argument("--out", type=Path, required=True, help="Output directory for cache & b_v3_result.json")
    p.add_argument("--possessions", type=Path, default=DEFAULT_POSSESSIONS_DIR)
    p.add_argument("--player-games", type=Path, default=DEFAULT_PLAYER_GAMES)
    p.add_argument("--games-meta", type=Path, default=DEFAULT_GAMES_META)
    p.add_argument("--season", type=str, default=DEFAULT_SEASON)
    p.add_argument("--rebuild-cache", action="store_true")
    p.add_argument("--n-causality-samples", type=int, default=MIN_CAUSALITY_SAMPLES)
    p.add_argument("--n-boot", type=int, default=DEFAULT_N_BOOT)
    p.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p.add_argument("--min-fit-rows", type=int, default=MIN_FIT_ROWS)
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.n_causality_samples < MIN_CAUSALITY_SAMPLES:
        raise ValueError(
            f"--n-causality-samples must be >= {MIN_CAUSALITY_SAMPLES}, got {args.n_causality_samples}"
        )
    res = run_b_v3(
        possessions_path=args.possessions,
        player_games_path=args.player_games,
        out_dir=args.out,
        games_meta_path=args.games_meta,
        season=args.season,
        rebuild_cache=args.rebuild_cache,
        n_causality_samples=args.n_causality_samples,
        n_boot=args.n_boot,
        seed=args.seed,
        min_fit_rows=args.min_fit_rows,
    )
    print(
        json.dumps(
            {
                "verdict": res["verdict"],
                "causality_passed": res["causality_check"]["passed"],
                "n_graded_rows": res["sample_lock"]["n_graded_rows"],
                "n_graded_games": res["sample_lock"]["n_graded_games"],
                "out": str(args.out / "b_v3_result.json"),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
