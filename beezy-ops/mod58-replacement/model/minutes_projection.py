"""Feasible minutes allocations for the MOD-58 replacement lane.

Per the Astra ULTRA ruling (MOD-58-OPTIMIZATION-ASTRA-ULTRA-2026-12-20,
section 2): independent minutes budgets are rejected; the cheap feasible
baseline is BL1 raw minutes projected onto the bounded, conserving team
budget by ``conserve_minutes`` (the ruling's fragment, verbatim in
spirit). For a regulation-only horizon H: 0 <= m_i <= H, unavailable
players at zero, and sum_i m_i = 5H exactly.

BL1 definition, found in the round-1 code at
``live-nba-model/climb_minutes.py`` ("BL1 prior-MPG prorated: shrunk
prior MPG (PlayerPriorDB.prior_for, causal by date) x (remaining game
seconds / 2880)", implemented there as ``mpg * (rem_sec / 2880.0)``):

    raw_i = prior_mpg_i * horizon_minutes / 48

where horizon_minutes is the *remaining* game minutes (rem_sec / 60).
BL1 has NO elapsed-minutes term: the elapsed-pace adjustment is BL2, a
different baseline, and is deliberately not folded into BL1 here. No
actual-player-rate features are used anywhere in this module: the only
per-player input is the causal prior MPG.
"""

from __future__ import annotations

import numpy as np


def conserve_minutes(raw, eligible, horizon_minutes):
    """Bounded conserving projection of raw minutes onto the 5*H budget.

    Verbatim in spirit from the ruling fragment: Euclidean projection
    m_i = clip(raw_i - offset, 0, cap_i) with cap_i = horizon for
    eligible players and 0 otherwise, the offset found by bisection so
    sum_i m_i = 5 * horizon_minutes.
    """
    raw = np.asarray(raw, float)
    cap = np.where(eligible, horizon_minutes, 0.0)
    budget = 5.0 * horizon_minutes
    if cap.sum() < budget:
        raise ValueError("Insufficient eligible players")

    # Euclidean projection: m_i = clip(raw_i - offset, 0, cap_i).
    lo, hi = np.min(raw - cap), np.max(raw)
    for _ in range(100):
        offset = (lo + hi) / 2
        if np.clip(raw - offset, 0, cap).sum() > budget:
            lo = offset
        else:
            hi = offset
    return np.clip(raw - (lo + hi) / 2, 0, cap)


def _row_value(row, *keys):
    for k in keys:
        if isinstance(row, dict):
            if k in row and row[k] is not None:
                return row[k]
        elif hasattr(row, k):
            return getattr(row, k)
    raise KeyError(f"player row missing any of {keys}: {row!r}")


def bl1_raw_minutes(player_rows, horizon_minutes):
    """BL1 raw (unprojected) remaining minutes per player.

    player_rows: sequence of mappings/objects with a causal prior MPG
    under key/attr ``prior_mpg`` (or ``mpg``). Returns
    ``prior_mpg * horizon_minutes / 48`` per row, clipped below at 0.
    Eligibility is NOT applied here; it enters through the caps in
    ``conserve_minutes`` (see ``project_bl1_minutes``).
    """
    mpg = np.array(
        [float(_row_value(r, "prior_mpg", "mpg")) for r in player_rows],
        dtype=float,
    )
    return np.clip(mpg, 0.0, None) * (float(horizon_minutes) / 48.0)


def player_eligibility(player_rows):
    """Eligibility flags from player rows (``eligible`` key/attr, default True)."""
    out = []
    for r in player_rows:
        try:
            out.append(bool(_row_value(r, "eligible")))
        except KeyError:
            out.append(True)
    return np.array(out, dtype=bool)


def project_bl1_minutes(player_rows, horizon_minutes):
    """BL1 raw minutes projected onto the feasible 5*H budget."""
    raw = bl1_raw_minutes(player_rows, horizon_minutes)
    eligible = player_eligibility(player_rows)
    return conserve_minutes(raw, eligible, horizon_minutes)
