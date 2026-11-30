"""Blend mathematics, winner's-curse shrink, and capability mask damper.

Standalone implementation of RES-14 pricing and filtering formulas.
Citations to production source files:
  - blend_p, logit, sigmoid: ev/daily_projections.py
  - concave_shrink_factor: mlb_core/risk/calibration.py
  - damper: ev/capability_mask.py (apply_winners_curse_damper)
"""
from __future__ import annotations

from typing import Any, Tuple, Union

import numpy as np
from scipy.special import expit

# Production constants (embedded verbatim)
BLEND_C_BY_SPORT_STAT = {
  "nba": {"threes": 0.07, "rebounds": 0.14, "assists": 0.00, "ra": 0.00, "pr": 0.00,
          "pa": 0.00, "pra": 0.06, "points": 0.06, "steals": 0.00, "blocks": 0.00},
  "nhl": {"sog": 0.30, "saves": 0.15, "blocked_shots": 0.00, "points": 0.03,
          "goals": 0.03, "assists": 0.06, "pp_points": 0.00},
}
BLEND_C_TRAINED = {"nhl": {"goals": 0.37, "assists": 0.34, "points": 0.175, "saves": 0.35}}
PROD_KNEE, PROD_TAU = 0.08, 0.04                      # winner's-curse shrink
PROD_DAMPER = dict(veto_cap=0.120, knee=0.080, slope=0.50, peer_gap=0.015, corrob_cap=0.060)
SHARP_EXCHANGES = {"pinnacle", "novig", "prophetx"}
STAT_ALIAS = {"shots_on_goal": "sog"}                 # screen-panel NHL stat -> production key


def production_c(sport: str, stat: str, trained: bool = False) -> float:
    """Return production blend weight c for a given sport and stat.

    Replicated from ev/daily_projections.py.
    """
    stat = STAT_ALIAS.get(stat, stat)
    if trained:
        v = BLEND_C_TRAINED.get(sport, {}).get(stat)
        if v is not None:
            return float(v)
    return float(BLEND_C_BY_SPORT_STAT.get(sport, {}).get(stat, 0.0))


def logit(p: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
    """Numerically stable logit with clipping to [0.005, 0.995].

    Replicated from ev/daily_projections.py (the study form's CLIP).
    """
    p_clipped = np.clip(p, 0.005, 0.995)
    return np.log(p_clipped / (1.0 - p_clipped))


def sigmoid(x: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
    """Numerically stable sigmoid function.

    Replicated from ev/daily_projections.py.
    """
    return expit(x)


def blend_p(
    p_model: Union[float, np.ndarray],
    p_mkt: Union[float, np.ndarray],
    c: Union[float, np.ndarray],
    a: float = 0.0,
    b: float = 1.0,
) -> Union[float, np.ndarray]:
    """Blend model and market probabilities in logit space.

    Formula: sigmoid(a + b*logit(p_mkt) + c*(logit(p_model)-logit(p_mkt))).
    Replicated from ev/daily_projections.py.
    NOTE: production serving additionally clamps |p_blend - p_mkt| <= 0.08; the
    fit follows the study form without the clamp, as the Nov 10 / Nov 16 fits did.
    """
    l_mkt = logit(p_mkt)
    l_model = logit(p_model)
    return sigmoid(a + b * l_mkt + c * (l_model - l_mkt))


def log_loss(p: Union[float, np.ndarray], y: Union[float, np.ndarray]) -> float:
    """Mean binary log-loss with probability clipping to [1e-6, 1 - 1e-6]."""
    p_arr = np.asarray(p, dtype=float)
    y_arr = np.asarray(y, dtype=float)
    if p_arr.size == 0 or y_arr.size == 0:
        return float("nan")
    p_clipped = np.clip(p_arr, 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y_arr * np.log(p_clipped) + (1.0 - y_arr) * np.log(1.0 - p_clipped)))


def fit_c_grid(
    p_model: np.ndarray,
    p_mkt: np.ndarray,
    y: np.ndarray,
    grid: np.ndarray,
) -> Tuple[float, np.ndarray]:
    """Find best c on grid minimizing log-loss of blend_p(c).

    For each row, logit terms are linear in c:
      logit(blend_p(c)) = logit(p_mkt) + c * (logit(p_model) - logit(p_mkt))
    Computed in chunks of at most 20,000 rows to bound memory.
    Returns (best_c, ll_array).
    """
    p_model_arr = np.asarray(p_model, dtype=float)
    p_mkt_arr = np.asarray(p_mkt, dtype=float)
    y_arr = np.asarray(y, dtype=float)
    grid_arr = np.asarray(grid, dtype=float)

    n_rows = len(y_arr)
    if n_rows == 0:
        return float("nan"), np.full(len(grid_arr), np.nan)

    l_mkt = logit(p_mkt_arr)
    delta = logit(p_model_arr) - l_mkt

    chunk_size = 20000
    total_loss = np.zeros(len(grid_arr), dtype=float)

    for start in range(0, n_rows, chunk_size):
        end = min(start + chunk_size, n_rows)
        chunk_l_mkt = l_mkt[start:end, None]
        chunk_delta = delta[start:end, None]
        chunk_y = y_arr[start:end, None]

        logits = chunk_l_mkt + chunk_delta * grid_arr[None, :]
        p_blend = expit(logits)
        p_clipped = np.clip(p_blend, 1e-6, 1.0 - 1e-6)
        chunk_losses = -(chunk_y * np.log(p_clipped) + (1.0 - chunk_y) * np.log(1.0 - p_clipped))
        total_loss += np.sum(chunk_losses, axis=0)

    ll_array = total_loss / n_rows
    best_idx = int(np.argmin(ll_array))
    best_c = float(grid_arr[best_idx])
    return best_c, ll_array


def concave_shrink_factor(
    gap_raw: Union[float, np.ndarray],
    knee: float,
    tau: float,
) -> Union[float, np.ndarray]:
    """Concave winner's-curse shrink factor: exp(-max(0, |gap_raw|-knee)/tau); tau>0.

    Replicated from mlb_core/risk/calibration.py.
    """
    return np.exp(-np.maximum(0.0, np.abs(gap_raw) - knee) / tau)


def damper(
    p_model: np.ndarray,
    q_book: np.ndarray,
    p_peer_med: np.ndarray,
    n_peer_books: np.ndarray,
    has_sharp_peer: np.ndarray,
    sharp_ref_book: Any,
    veto_cap: float,
    knee: float,
    slope: float,
    peer_gap: float,
    corrob_cap: float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Apply winner's curse damper to model probabilities.

    EXACT replica of production ev/capability_mask.apply_winners_curse_damper
    as invoked by the census via apply_capability_mask:
      * Where p_peer_med is NaN, substitute p_peer_med = q_book.
      * pop_delta = p_model - q_book
      * if pop_delta > veto_cap -> (False, q_book, "DAMPER_VETO_UPPER_DIVERGENCE")
      * eff_sharp = has_sharp_peer OR (sharp_ref_book present and
        str(sharp_ref_book).lower().strip() in SHARP_EXCHANGES)
      * peer_count_ok = (n_peer_books >= 2) or eff_sharp
      * peer_closer = (p_peer_med - q_book) >= peer_gap
      * model_corroborated = (p_model - p_peer_med) <= corrob_cap
      * if not all three -> (False, q_book, "DAMPER_VETO_PEER_CORROBORATION")
      * if knee < pop_delta <= veto_cap:
          p_eff = q_book + knee + slope * (pop_delta - knee)
        else:
          p_eff = p_model
      * -> (True, p_eff, "DAMPER_PASSED")

    Returns (passed, p_effective, reason).
    """
    p_mod = np.asarray(p_model, dtype=float)
    q_bk = np.asarray(q_book, dtype=float)
    p_peer = np.asarray(p_peer_med, dtype=float)
    n_peer = np.asarray(n_peer_books, dtype=float)
    sharp_peer = np.asarray(has_sharp_peer, dtype=bool)

    n = len(p_mod)
    if n == 0:
        return (
            np.zeros(0, dtype=bool),
            np.zeros(0, dtype=float),
            np.zeros(0, dtype="<U32"),
        )

    # Where p_peer_med is NaN, substitute p_peer_med = q_book
    p_peer_eff = np.where(np.isnan(p_peer), q_bk, p_peer)
    pop_delta = p_mod - q_bk

    # Determine sharp exchange presence
    sharp_ref_arr = np.asarray(sharp_ref_book)
    is_sharp_ref = np.zeros(n, dtype=bool)
    for i in range(n):
        val = sharp_ref_arr[i] if sharp_ref_arr.ndim > 0 else sharp_ref_arr
        if val is not None and val == val and not (isinstance(val, float) and np.isnan(val)):
            s_val = str(val).lower().strip()
            if s_val in SHARP_EXCHANGES:
                is_sharp_ref[i] = True

    eff_sharp = sharp_peer | is_sharp_ref
    peer_count_ok = (n_peer >= 2) | eff_sharp
    peer_closer = (p_peer_eff - q_bk) >= peer_gap
    model_corroborated = (p_mod - p_peer_eff) <= corrob_cap

    mask_upper = pop_delta > veto_cap
    peers_ok = peer_count_ok & peer_closer & model_corroborated
    mask_peer_veto = (~mask_upper) & (~peers_ok)
    mask_passed = (~mask_upper) & peers_ok

    passed = np.copy(mask_passed)
    reason = np.empty(n, dtype="<U32")
    reason[mask_upper] = "DAMPER_VETO_UPPER_DIVERGENCE"
    reason[mask_peer_veto] = "DAMPER_VETO_PEER_CORROBORATION"
    reason[mask_passed] = "DAMPER_PASSED"

    # Effective probability
    p_effective = np.copy(q_bk)
    if np.any(mask_passed):
        damped_condition = (pop_delta[mask_passed] > knee) & (pop_delta[mask_passed] <= veto_cap)
        p_eff_passed = np.where(
            damped_condition,
            q_bk[mask_passed] + knee + slope * (pop_delta[mask_passed] - knee),
            p_mod[mask_passed],
        )
        p_effective[mask_passed] = p_eff_passed

    return passed, p_effective, reason
