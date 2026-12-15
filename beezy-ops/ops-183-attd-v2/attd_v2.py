"""OPS-183 NFL Anytime TD v2 — Pure functions and causal walk-forward model.

Implements the architecture ruling RUL-20261210-OPS-183-attd-v2-agy.md:
- Strictly fundamental / bottom-up (no market odds anywhere in inputs or targets).
- Separate 7-bucket yardline xTD rates for carries and targets, Beta-shrunk (m=50)
  toward a 3-bucket coarse parent ({1-5, 6-20, 21-99}).
- QB rushing carve-out: non-QB shares sum over T_non_QB = T_team_off - lambda_QB_rush.
- Team offensive TD expectation = matched pace * (r_off * r_def / r_0) * M_home,
  with 34-week causal league baselines, offseason retention 0.45, and 0.50 QB-change discount.
- Per-position player active-game half-lives (RB 4, WR 6, TE 7, QB 8), prior retention 0.40,
  opportunity-rate stabilization (m_opp=35), trade resets, and snap-surge trigger.
- Teammate-out reallocation: 4x4 non-negative Ridge (alpha=25) matrix, 70/30 top-3 allocation,
  injury status weights (Out=1.0, Doubtful=0.85, Questionable+DNP=0.25), anti-double-counting
  via (1 - W_without_j), and backup-QB team multiplier [0.78, 0.92].
- Negative Binomial NB(lambda, theta_pos) count distribution P(0), P(1), P(2+) and P(anytime TD).
- Memory-light per-season PBP ingestion.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import gc
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

SKILL_POSITIONS = ("RB", "WR", "TE", "QB")
NON_QB_POSITIONS = ("RB", "WR", "TE")
POS_TO_IDX = {p: i for i, p in enumerate(SKILL_POSITIONS)}

# 7-bucket yardline_100 partition: {1-2, 3-5, 6-10, 11-20, 21-35, 36-55, 56-99}
YARDLINE_BUCKETS: Tuple[Tuple[int, int], ...] = (
    (1, 2),
    (3, 5),
    (6, 10),
    (11, 20),
    (21, 35),
    (36, 55),
    (56, 99),
)
YARDLINE_BUCKET_LABELS: Tuple[str, ...] = (
    "1-2",
    "3-5",
    "6-10",
    "11-20",
    "21-35",
    "36-55",
    "56-99",
)
# 3-bucket coarse parent: {1-5, 6-20, 21-99}
COARSE_PARENT_MAP: Tuple[int, ...] = (0, 0, 1, 1, 2, 2, 2)

DEFAULT_R_MATRIX = np.array(
    [
        [0.70, 0.10, 0.05, 0.00],  # RB out -> RB, WR, TE, QB
        [0.05, 0.65, 0.10, 0.00],  # WR out -> RB, WR, TE, QB
        [0.05, 0.20, 0.55, 0.00],  # TE out -> RB, WR, TE, QB
        [0.00, 0.00, 0.00, 0.00],  # QB out -> handled via backup QB + team mult
    ],
    dtype=np.float64,
)

DEFAULT_POS_MEAN_SHARE: Dict[str, float] = {
    "RB": 0.145,
    "WR": 0.085,
    "TE": 0.075,
    "QB": 0.16,  # starting QB rushing xTD/game fallback
}

DEFAULT_POS_MEAN_OPP_SHARE: Dict[str, float] = {
    "RB": 0.155,
    "WR": 0.085,
    "TE": 0.070,
    "QB": 0.10,
}

DEFAULT_POS_MEAN_XTD_PER_OPP: Dict[str, float] = {
    "RB": 0.040,
    "WR": 0.042,
    "TE": 0.043,
    "QB": 0.065,
}


@dataclass(frozen=True)
class AttdV2Config:
    """Hyperparameters mandated by RUL-20261210-OPS-183-attd-v2-agy.md."""

    # Q1: yardline rates
    m_yardline: float = 50.0

    # Q2: team-TD fundamentals
    league_rolling_weeks: int = 34
    default_r0: float = 0.0395
    default_p0: float = 62.5
    h_team_off: float = 8.0
    k_team_off_plays: float = 625.0
    h_team_def: float = 10.0
    k_team_def_plays: float = 875.0
    h_pace_off: float = 8.0
    k_pace_off_games: float = 8.0
    h_pace_def: float = 10.0
    k_pace_def_games: float = 12.0
    home_mult_bounds: Tuple[float, float] = (1.02, 1.07)
    away_mult_bounds: Tuple[float, float] = (0.93, 0.98)
    rho_offseason_team: float = 0.45
    qb_change_off_discount: float = 0.50

    # Q3: player recency & shrinkage
    pos_halflife: Dict[str, float] = field(
        default_factory=lambda: {"RB": 4.0, "WR": 6.0, "TE": 7.0, "QB": 8.0}
    )
    pos_k_games: Dict[str, float] = field(
        default_factory=lambda: {"RB": 3.5, "WR": 3.5, "TE": 4.5, "QB": 6.0}
    )
    rho_offseason_player: float = 0.40
    m_opp_rate: float = 35.0
    blend_raw_n_eff: float = 4.0
    post_trade_halflife: float = 2.5
    post_trade_games: int = 4
    snap_surge_threshold: float = 0.20
    snap_surge_eta: float = 0.35

    # Q4: teammate-out reallocation
    ridge_alpha: float = 25.0
    prop_weight: float = 0.70
    top3_uniform_weight: float = 0.30
    backup_qb_mult_prior: float = 0.85
    backup_qb_mult_bounds: Tuple[float, float] = (0.78, 0.92)
    backup_qb_mult_shrink_n: float = 25.0

    # Q5: NB dispersion & calibration
    kappa_bounds: Tuple[float, float] = (0.95, 1.05)
    theta_bounds: Tuple[float, float] = (1.5, 25.0)
    default_theta: Dict[str, float] = field(
        default_factory=lambda: {"RB": 5.0, "WR": 5.5, "TE": 5.5, "QB": 4.5}
    )
    qb_rec_default: float = 0.005


def normalize_position(pos: Optional[str]) -> str:
    """Normalize NFL position into RB/WR/TE/QB/OTHER (FB merged into RB)."""
    if not isinstance(pos, str):
        return "OTHER"
    p = pos.strip().upper()
    if p in ("RB", "FB", "HB"):
        return "RB"
    if p in ("WR", "TE", "QB"):
        return p
    return "OTHER"


def yardline_bucket_index(yardline_100: np.ndarray | Sequence[float]) -> np.ndarray:
    """Map yardline_100 in [1, 99] (clamped) to 7-bucket index 0..6."""
    y = np.asarray(yardline_100, dtype=np.float64)
    y = np.clip(np.nan_to_num(y, nan=50.0), 1.0, 99.0)
    idx = np.full(y.shape, 6, dtype=np.int32)
    idx[y <= 55.0] = 5
    idx[y <= 35.0] = 4
    idx[y <= 20.0] = 3
    idx[y <= 10.0] = 2
    idx[y <= 5.0] = 1
    idx[y <= 2.0] = 0
    return idx


def injury_vacate_fraction(report_status: Optional[str], practice_status: Optional[str]) -> float:
    """Map pregame injury report_status + practice_status to vacated fraction v in [0, 1]."""
    rep = report_status.strip().lower() if isinstance(report_status, str) else ""
    prac = practice_status.strip().lower() if isinstance(practice_status, str) else ""
    if rep in ("out", "ir", "injured reserve", "suspended", "sus"):
        return 1.00
    if rep == "doubtful":
        return 0.85
    if rep == "questionable":
        if "did not participate" in prac or prac == "dnp":
            return 0.25
        return 0.00
    return 0.00


def fit_yardline_rates(
    opp_df: pd.DataFrame,
    m: float = 50.0,
) -> Dict[str, np.ndarray]:
    """Fit 7-bucket carry & target TD rates with Beta shrinkage toward 3-bucket parent.

    opp_df columns expected:
        opp_type ('carry' or 'target'), bucket (0..6), opps, tds
    Returns dict with keys 'carry' and 'target', each a length-7 float64 array.
    """
    rates: Dict[str, np.ndarray] = {}
    fallback = {"carry": 0.036, "target": 0.044}
    coarse_arr = np.array(COARSE_PARENT_MAP, dtype=np.int32)

    for opp_type in ("carry", "target"):
        sub = opp_df[opp_df["opp_type"] == opp_type] if len(opp_df) > 0 else opp_df
        bucket_opps = np.zeros(7, dtype=np.float64)
        bucket_tds = np.zeros(7, dtype=np.float64)
        if len(sub) > 0:
            grp = sub.groupby("bucket", as_index=False)[["opps", "tds"]].sum()
            for row in grp.itertuples(index=False):
                b = int(row.bucket)
                if 0 <= b < 7:
                    bucket_opps[b] += float(row.opps)
                    bucket_tds[b] += float(row.tds)

        total_opps = bucket_opps.sum()
        global_rate = float(bucket_tds.sum() / total_opps) if total_opps > 0 else fallback[opp_type]

        parent_opps = np.zeros(3, dtype=np.float64)
        parent_tds = np.zeros(3, dtype=np.float64)
        for b in range(7):
            c = coarse_arr[b]
            parent_opps[c] += bucket_opps[b]
            parent_tds[c] += bucket_tds[b]

        parent_rate = np.where(
            parent_opps > 0,
            parent_tds / np.maximum(parent_opps, 1.0),
            global_rate,
        )

        out = np.empty(7, dtype=np.float64)
        for b in range(7):
            c = coarse_arr[b]
            out[b] = (bucket_tds[b] + m * parent_rate[c]) / (bucket_opps[b] + m)
        rates[opp_type] = out
    return rates


def score_game_xtd(opp_df: pd.DataFrame, rates: Dict[str, np.ndarray]) -> pd.DataFrame:
    """Aggregate bucketed opportunities into per-(game_id, player_id) xTD, carries, targets."""
    if len(opp_df) == 0:
        return pd.DataFrame(
            columns=["game_id", "season", "week", "team", "player_id", "carries", "targets", "xtd_rush", "xtd_rec", "xtd"]
        )
    df = opp_df.copy()
    bucket_idx = df["bucket"].to_numpy(dtype=np.int32)
    is_carry = (df["opp_type"] == "carry").to_numpy()
    rate_vec = np.where(
        is_carry,
        rates["carry"][bucket_idx],
        rates["target"][bucket_idx],
    )
    opps_arr = df["opps"].to_numpy(dtype=np.float64)
    df["xtd_val"] = opps_arr * rate_vec
    df["carries"] = np.where(is_carry, opps_arr, 0.0)
    df["targets"] = np.where(~is_carry, opps_arr, 0.0)
    df["xtd_rush"] = np.where(is_carry, df["xtd_val"], 0.0)
    df["xtd_rec"] = np.where(~is_carry, df["xtd_val"], 0.0)

    agg = df.groupby(["game_id", "season", "week", "team", "player_id"], as_index=False)[
        ["carries", "targets", "xtd_rush", "xtd_rec"]
    ].sum()
    agg["xtd"] = agg["xtd_rush"] + agg["xtd_rec"]
    return agg


def compute_team_td_expectation(
    r_off: float,
    r_def: float,
    r_0: float,
    p_off: float,
    p_def: float,
    m_home: float = 1.0,
    m_backup_qb: float = 1.0,
) -> float:
    """Q2 team offensive TD expectation: matched pace * (r_off * r_def / r_0) * M_home * M_qb."""
    pace = 0.5 * p_off + 0.5 * p_def
    eff = (r_off * r_def) / max(r_0, 1e-6)
    return float(max(0.05, pace * eff * m_home * m_backup_qb))


def fit_redistribution_matrix(
    inj_rows: pd.DataFrame,
    alpha: float = 25.0,
) -> np.ndarray:
    """Fit 4x4 non-negative Ridge-regularized redistribution matrix R_{g->h}.

    inj_rows requires columns:
      vac_RB, vac_WR, vac_TE, delta_RB, delta_WR, delta_TE
    (QB row/col stays zero per Q4: do not redistribute QB rushing share to RBs).
    """
    if len(inj_rows) < 20:
        return DEFAULT_R_MATRIX.copy()

    V = inj_rows[["vac_RB", "vac_WR", "vac_TE"]].to_numpy(dtype=np.float64)
    active_mask = V.sum(axis=1) > 1e-6
    V = V[active_mask]
    if len(V) < 20:
        return DEFAULT_R_MATRIX.copy()

    Y = inj_rows.loc[active_mask, ["delta_RB", "delta_WR", "delta_TE"]].to_numpy(dtype=np.float64)
    VtV = V.T @ V + alpha * np.eye(3, dtype=np.float64)
    W = np.linalg.solve(VtV, V.T @ Y)  # shape (3, 3), W[g, h] = R_{g->h}
    W = np.clip(W, 0.0, None)

    # Guard total retention tau_g <= 0.95 so losing a star never inflates team TDs
    for g in range(3):
        row_sum = float(W[g].sum())
        if row_sum > 0.95:
            W[g] *= 0.95 / row_sum

    R = np.zeros((4, 4), dtype=np.float64)
    R[:3, :3] = W
    return R


def reallocate_teammate_out(
    positions: Sequence[str],
    base_shares: np.ndarray,
    vacate_fracs: np.ndarray,
    w_without: np.ndarray,
    r_matrix: np.ndarray,
    prop_weight: float = 0.70,
    top3_uniform_weight: float = 0.30,
) -> Tuple[np.ndarray, np.ndarray, float]:
    """Apply Q4 teammate-out reallocation for non-QB players on one team-game.

    Args:
        positions: sequence of 'RB'|'WR'|'TE' for players on the team.
        base_shares: baseline healthy xTD shares (already normalized/stabilized).
        vacate_fracs: v_{j,t} in [0, 1] from pregame injury report.
        w_without: W_{without j} in [0, 1] fraction of team EWM accumulated since j last played.
        r_matrix: 4x4 redistribution matrix (rows g=from, cols h=to).
        prop_weight: 0.70 proportional to baseline share.
        top3_uniform_weight: 0.30 uniform over top-3 depth.

    Returns:
        (adjusted_shares, vacated_by_group[3], total_vacated)
    """
    n = len(positions)
    if n == 0:
        return np.zeros(0, dtype=np.float64), np.zeros(3, dtype=np.float64), 0.0

    pos_arr = np.array([POS_TO_IDX.get(p, -1) for p in positions], dtype=np.int32)
    base = np.asarray(base_shares, dtype=np.float64)
    v = np.clip(np.asarray(vacate_fracs, dtype=np.float64), 0.0, 1.0)
    w_wo = np.clip(np.asarray(w_without, dtype=np.float64), 0.0, 1.0)

    # Unabsorbed vacated share per player: V_{j,t} = v_{j,t} * s_{j,pre} * (1 - W_without_j)
    unabsorbed = v * base * (1.0 - w_wo)
    vac_by_group = np.zeros(3, dtype=np.float64)
    for g in range(3):
        vac_by_group[g] = float(unabsorbed[pos_arr == g].sum())

    # Incoming share for each group h = sum_g V_g * R_{g->h}
    incoming_by_group = vac_by_group @ r_matrix[:3, :3]

    adj = (1.0 - v) * base
    for h in range(3):
        delta_h = float(incoming_by_group[h])
        if delta_h <= 0.0:
            continue
        mask_h = (pos_arr == h) & (v < 1.0)
        if not np.any(mask_h):
            continue
        idxs = np.where(mask_h)[0]
        avail_factor = 1.0 - v[idxs]
        prop_scores = base[idxs] * avail_factor
        prop_sum = float(prop_scores.sum())

        # Top-3 depth by baseline share among active players in group h
        order = np.argsort(-base[idxs], kind="mergesort")
        top3_mask = np.zeros(len(idxs), dtype=np.float64)
        top3_mask[order[: min(3, len(idxs))]] = 1.0
        unif_scores = top3_mask * avail_factor
        unif_sum = float(unif_scores.sum())

        if prop_sum > 1e-12 and unif_sum > 1e-12:
            weights = prop_weight * (prop_scores / prop_sum) + top3_uniform_weight * (
                unif_scores / unif_sum
            )
        elif unif_sum > 1e-12:
            weights = unif_scores / unif_sum
        else:
            weights = np.full(len(idxs), 1.0 / len(idxs), dtype=np.float64)

        adj[idxs] += delta_h * weights

    return np.clip(adj, 0.0, None), vac_by_group, float(vac_by_group.sum())


def nb_count_distribution(
    lam: np.ndarray | float,
    theta: np.ndarray | float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Negative Binomial NB(lambda, theta) count distribution.

    Returns (p_anytime, p_0, p_1, p_2plus) where P(0) + P(1) + P(2+) = 1.
    """
    lam_arr = np.asarray(lam, dtype=np.float64)
    theta_arr = np.asarray(theta, dtype=np.float64)
    scalar = lam_arr.ndim == 0 and theta_arr.ndim == 0
    lam_b, theta_b = np.broadcast_arrays(lam_arr, theta_arr)

    lam_pos = np.maximum(lam_b, 0.0)
    th_pos = np.maximum(theta_b, 1e-4)

    ratio = th_pos / (th_pos + lam_pos)
    p0 = np.where(lam_pos > 0.0, np.power(ratio, th_pos), 1.0)
    p1 = np.where(lam_pos > 0.0, lam_pos * np.power(ratio, th_pos + 1.0), 0.0)
    p0 = np.clip(p0, 0.0, 1.0)
    p1 = np.clip(p1, 0.0, 1.0 - p0)
    p2p = np.clip(1.0 - p0 - p1, 0.0, 1.0)
    p_any = np.clip(1.0 - p0, 0.0, 1.0)

    if scalar:
        return (
            np.asarray(float(p_any)),
            np.asarray(float(p0)),
            np.asarray(float(p1)),
            np.asarray(float(p2p)),
        )
    return p_any, p0, p1, p2p


def poisson_count_distribution(
    lam: np.ndarray | float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Poisson(lambda) count distribution (for incumbent / baseline comparisons)."""
    lam_arr = np.maximum(np.asarray(lam, dtype=np.float64), 0.0)
    p0 = np.exp(-lam_arr)
    p1 = lam_arr * p0
    p0 = np.clip(p0, 0.0, 1.0)
    p1 = np.clip(p1, 0.0, 1.0 - p0)
    p2p = np.clip(1.0 - p0 - p1, 0.0, 1.0)
    p_any = np.clip(1.0 - p0, 0.0, 1.0)
    return p_any, p0, p1, p2p


def _nb_count_nll(y_tds: np.ndarray, lam: np.ndarray, theta: float) -> float:
    _, p0, p1, p2p = nb_count_distribution(lam, theta)
    eps = 1e-9
    ll = np.where(
        y_tds == 0,
        np.log(np.clip(p0, eps, 1.0)),
        np.where(
            y_tds == 1,
            np.log(np.clip(p1, eps, 1.0)),
            np.log(np.clip(p2p, eps, 1.0)),
        ),
    )
    return float(-ll.mean())


def _optimize_theta_1d(y_tds: np.ndarray, lam: np.ndarray, bounds: Tuple[float, float]) -> float:
    """Pure-NumPy grid + golden-section search for 1D NB dispersion theta."""
    lo, hi = bounds
    if len(y_tds) < 30 or np.sum(lam > 0) < 20:
        return 5.0
    grid = np.linspace(lo, hi, 48)
    losses = np.array([_nb_count_nll(y_tds, lam, float(t)) for t in grid])
    best_i = int(np.argmin(losses))
    a = float(grid[max(0, best_i - 1)])
    b = float(grid[min(len(grid) - 1, best_i + 1)])
    phi = (np.sqrt(5.0) - 1.0) / 2.0
    for _ in range(24):
        c = b - phi * (b - a)
        d = a + phi * (b - a)
        if _nb_count_nll(y_tds, lam, c) < _nb_count_nll(y_tds, lam, d):
            b = d
        else:
            a = c
    return float(0.5 * (a + b))


def fit_kappa(
    y_tds: np.ndarray,
    lam_raw: np.ndarray,
    bounds: Tuple[float, float] = (0.95, 1.05),
) -> float:
    """Fit causal mean-conservation multiplier kappa in [0.95, 1.05]."""
    denom = float(np.sum(lam_raw))
    if denom <= 1e-9:
        return 1.0
    raw = float(np.sum(y_tds)) / denom
    return float(np.clip(raw, bounds[0], bounds[1]))


def fit_nb_dispersion(
    y_tds: np.ndarray,
    lam: np.ndarray,
    positions: Sequence[str],
    bounds: Tuple[float, float] = (1.5, 25.0),
    defaults: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    """Fit per-position NB dispersion theta_RB, theta_WR/TE, theta_QB on 0/1/2+ log loss."""
    defs = defaults or {"RB": 5.0, "WR": 5.5, "TE": 5.5, "QB": 4.5}
    pos_arr = np.asarray([normalize_position(p) for p in positions])
    mask_pos = lam > 1e-6

    out: Dict[str, float] = {}
    # RB
    rb_m = (pos_arr == "RB") & mask_pos
    out["RB"] = _optimize_theta_1d(y_tds[rb_m], lam[rb_m], bounds) if rb_m.sum() >= 50 else defs["RB"]

    # WR/TE pooled per ruling Q5
    wrte_m = np.isin(pos_arr, ["WR", "TE"]) & mask_pos
    wrte_theta = (
        _optimize_theta_1d(y_tds[wrte_m], lam[wrte_m], bounds) if wrte_m.sum() >= 50 else defs["WR"]
    )
    out["WR"] = wrte_theta
    out["TE"] = wrte_theta

    # QB
    qb_m = (pos_arr == "QB") & mask_pos
    out["QB"] = _optimize_theta_1d(y_tds[qb_m], lam[qb_m], bounds) if qb_m.sum() >= 50 else defs["QB"]
    return out


# ---------------------------------------------------------------------------
# Memory-light data loading (one season of PBP at a time)
# ---------------------------------------------------------------------------

PBP_REQUIRED_COLS = [
    "game_id",
    "season",
    "week",
    "season_type",
    "posteam",
    "defteam",
    "yardline_100",
    "rush_attempt",
    "pass_attempt",
    "two_point_attempt",
    "rush_touchdown",
    "pass_touchdown",
    "td_player_id",
    "rusher_player_id",
    "receiver_player_id",
]


def process_pbp_season(
    pbp_path: str | Path,
    season_types: Tuple[str, ...] = ("REG",),
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Read one season PBP parquet and aggregate immediately to compact team & opp tables.

    Never retains raw PBP in memory across seasons.
    Returns:
        team_games_df: (game_id, season, week, team, opponent, off_tds, plays)
        player_opps_df: (game_id, season, week, team, player_id, opp_type, bucket, opps, tds)
    """
    pbp = pd.read_parquet(pbp_path, columns=PBP_REQUIRED_COLS)
    pbp = pbp[pbp["season_type"].isin(season_types) & pbp["posteam"].notna()].copy()

    two_pt = pbp["two_point_attempt"].fillna(0) == 1
    rush_att = (pbp["rush_attempt"].fillna(0) == 1) & (~two_pt)
    pass_att = (pbp["pass_attempt"].fillna(0) == 1) & (~two_pt)
    scrim = rush_att | pass_att

    off_td = (
        (pbp["rush_touchdown"].fillna(0) == 1) | (pbp["pass_touchdown"].fillna(0) == 1)
    ) & (~two_pt)

    pbp["_scrim"] = scrim.astype(np.int32)
    pbp["_off_td"] = off_td.astype(np.int32)

    team_games = (
        pbp[scrim | off_td]
        .groupby(["game_id", "season", "week", "posteam", "defteam"], as_index=False)[
            ["_off_td", "_scrim"]
        ]
        .sum()
        .rename(columns={"posteam": "team", "defteam": "opponent", "_off_td": "off_tds", "_scrim": "plays"})
    )

    # Carries
    c_mask = rush_att & pbp["rusher_player_id"].notna()
    c_df = pbp.loc[
        c_mask,
        ["game_id", "season", "week", "posteam", "rusher_player_id", "yardline_100", "rush_touchdown"],
    ].copy()
    c_df["bucket"] = yardline_bucket_index(c_df["yardline_100"].to_numpy())
    c_df["tds"] = (c_df["rush_touchdown"].fillna(0) == 1).astype(np.int32)
    c_df["opps"] = np.int32(1)
    c_agg = (
        c_df.groupby(["game_id", "season", "week", "posteam", "rusher_player_id", "bucket"], as_index=False)[
            ["opps", "tds"]
        ]
        .sum()
        .rename(columns={"posteam": "team", "rusher_player_id": "player_id"})
    )
    c_agg["opp_type"] = "carry"

    # Targets
    t_mask = pass_att & pbp["receiver_player_id"].notna()
    t_df = pbp.loc[
        t_mask,
        [
            "game_id",
            "season",
            "week",
            "posteam",
            "receiver_player_id",
            "yardline_100",
            "pass_touchdown",
            "td_player_id",
        ],
    ].copy()
    t_df["bucket"] = yardline_bucket_index(t_df["yardline_100"].to_numpy())
    t_df["tds"] = (
        (t_df["pass_touchdown"].fillna(0) == 1)
        & (t_df["td_player_id"] == t_df["receiver_player_id"])
    ).astype(np.int32)
    t_df["opps"] = np.int32(1)
    t_agg = (
        t_df.groupby(["game_id", "season", "week", "posteam", "receiver_player_id", "bucket"], as_index=False)[
            ["opps", "tds"]
        ]
        .sum()
        .rename(columns={"posteam": "team", "receiver_player_id": "player_id"})
    )
    t_agg["opp_type"] = "target"

    player_opps = pd.concat([c_agg, t_agg], ignore_index=True)

    del pbp, c_df, t_df, c_agg, t_agg
    gc.collect()
    return team_games, player_opps


def load_season_auxiliary(
    nflverse_dir: Path,
    season: int,
    pfr_to_gsis: Dict[str, str],
    player_pos_fallback: Dict[str, str],
    season_types: Tuple[str, ...] = ("REG",),
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load player_stats, snap_counts (mapped to gsis_id), and injuries for one season."""
    ps_path = nflverse_dir / "player_stats" / f"player_stats_{season}.parquet"
    sc_path = nflverse_dir / "snap_counts" / f"snap_counts_{season}.parquet"
    inj_path = nflverse_dir / "injuries" / f"injuries_{season}.parquet"

    ps = pd.read_parquet(
        ps_path,
        columns=[
            "game_id",
            "season",
            "week",
            "season_type",
            "team",
            "player_id",
            "position",
            "rushing_tds",
            "receiving_tds",
            "carries",
            "targets",
        ],
    )
    ps = ps[ps["season_type"].isin(season_types)].copy()
    ps["pos_norm"] = ps["position"].map(normalize_position)
    ps["actual_tds"] = (ps["rushing_tds"].fillna(0) + ps["receiving_tds"].fillna(0)).astype(np.int32)

    sc_types = ("REG",) if season_types == ("REG",) else tuple(set(season_types) | {"WC", "DIV", "CON", "SB"})
    sc = pd.read_parquet(
        sc_path,
        columns=["game_id", "season", "week", "game_type", "team", "pfr_player_id", "position", "offense_snaps", "offense_pct", "st_snaps"],
    )
    sc = sc[sc["game_type"].isin(sc_types)].copy()
    sc["player_id"] = sc["pfr_player_id"].map(pfr_to_gsis)
    sc = sc.dropna(subset=["player_id"]).drop_duplicates(["game_id", "player_id"])
    sc["pos_norm"] = sc["position"].map(normalize_position)

    inj = pd.read_parquet(
        inj_path,
        columns=["season", "week", "game_type", "team", "gsis_id", "position", "report_status", "practice_status"],
    )
    inj = inj[inj["game_type"].isin(sc_types) & inj["gsis_id"].notna()].copy()
    inj["pos_norm"] = inj["position"].map(normalize_position)
    inj["vacate_frac"] = [
        injury_vacate_fraction(r, p) for r, p in zip(inj["report_status"], inj["practice_status"])
    ]
    inj = inj.drop_duplicates(["season", "week", "team", "gsis_id"], keep="last")
    # Fill missing positions from players table if needed
    missing_pos = inj["pos_norm"] == "OTHER"
    if missing_pos.any():
        inj.loc[missing_pos, "pos_norm"] = (
            inj.loc[missing_pos, "gsis_id"].map(player_pos_fallback).fillna("OTHER")
        )
    return ps, sc, inj


def build_league_table_from_cache(
    nflverse_dir: str | Path,
    seasons: Sequence[int],
    season_types: Tuple[str, ...] = ("REG",),
) -> Dict[str, pd.DataFrame]:
    """Load and aggregate all seasons sequentially (memory-light) into compact tables."""
    root = Path(nflverse_dir)
    schedules = pd.read_parquet(
        root / "schedules" / "schedules.parquet",
        columns=["game_id", "season", "game_type", "week", "gameday", "away_team", "home_team", "location"],
    )
    schedules = schedules[schedules["season"].isin(seasons) & schedules["game_type"].isin(season_types)].copy()

    players = pd.read_parquet(
        root / "players" / "players.parquet",
        columns=["gsis_id", "pfr_id", "position"],
    )
    pfr_to_gsis = (
        players[["gsis_id", "pfr_id"]]
        .dropna()
        .drop_duplicates("pfr_id")
        .set_index("pfr_id")["gsis_id"]
        .to_dict()
    )
    player_pos_fallback = (
        players[["gsis_id", "position"]]
        .dropna()
        .drop_duplicates("gsis_id")
        .assign(pos_norm=lambda d: d["position"].map(normalize_position))
        .set_index("gsis_id")["pos_norm"]
        .to_dict()
    )

    team_games_list: List[pd.DataFrame] = []
    player_opps_list: List[pd.DataFrame] = []
    ps_list: List[pd.DataFrame] = []
    sc_list: List[pd.DataFrame] = []
    inj_list: List[pd.DataFrame] = []

    for yr in sorted(seasons):
        pbp_path = root / "pbp" / f"pbp_{yr}.parquet"
        tg, po = process_pbp_season(pbp_path, season_types=season_types)
        ps, sc, inj = load_season_auxiliary(
            root, yr, pfr_to_gsis, player_pos_fallback, season_types=season_types
        )
        team_games_list.append(tg)
        player_opps_list.append(po)
        ps_list.append(ps)
        sc_list.append(sc)
        inj_list.append(inj)

    team_games = pd.concat(team_games_list, ignore_index=True)
    # Merge home/away/neutral flags from schedules
    sched_key = schedules[["game_id", "home_team", "away_team", "location", "gameday"]].drop_duplicates("game_id")
    team_games = team_games.merge(sched_key, on="game_id", how="left")
    team_games["is_home"] = (team_games["team"] == team_games["home_team"]).astype(np.int32)
    team_games["is_neutral"] = (team_games["location"].fillna("") == "Neutral").astype(np.int32)

    return {
        "schedules": schedules,
        "team_games": team_games,
        "player_opps": pd.concat(player_opps_list, ignore_index=True),
        "player_stats": pd.concat(ps_list, ignore_index=True),
        "snap_counts": pd.concat(sc_list, ignore_index=True),
        "injuries": pd.concat(inj_list, ignore_index=True),
    }


# ---------------------------------------------------------------------------
# Sequential causal simulation & model fitting
# ---------------------------------------------------------------------------


@dataclass
class _TeamState:
    off_td_num: float = 0.0
    off_plays_den: float = 0.0
    def_td_num: float = 0.0
    def_plays_den: float = 0.0
    pace_off_num: float = 0.0
    pace_off_den: float = 0.0
    pace_def_num: float = 0.0
    pace_def_den: float = 0.0
    qb_snaps_ewm: Dict[str, float] = field(default_factory=dict)
    prev_week_qb: Optional[str] = None
    last_evaluated_qb: Optional[str] = None


@dataclass
class _PlayerState:
    team: Optional[str] = None
    pos: str = "WR"
    ewm_xtd_share_num: float = 0.0
    ewm_opp_share_num: float = 0.0
    ewm_xtd_num: float = 0.0
    ewm_opps: float = 0.0
    ewm_den: float = 0.0
    ewm_snaps: float = 0.0
    ewm_snap_pct_num: float = 0.0
    ewm_snap_pct_den: float = 0.0
    ewm_qb_rush_xtd: float = 0.0
    ewm_qb_rec_xtd: float = 0.0
    ewm_qb_carries: float = 0.0
    games_missed_on_team: int = 0
    post_trade_games_rem: int = 0
    post_trade_prior_share: Optional[float] = None
    # Incumbent / naive baseline tracking
    inc_ewm_tds: float = 0.0
    inc_ewm_den: float = 0.0
    naive_share_num: float = 0.0
    naive_share_den: float = 0.0


class ATTDv2Model:
    """Causal bottom-up NFL Anytime TD v2 model (pure fit/predict walk-forward flow)."""

    def __init__(self, config: Optional[AttdV2Config] = None) -> None:
        self.cfg = config or AttdV2Config()
        self.r_matrix: np.ndarray = DEFAULT_R_MATRIX.copy()
        self.backup_qb_mult: float = self.cfg.backup_qb_mult_prior
        self.kappa: float = 1.0
        self.theta_pos: Dict[str, float] = dict(self.cfg.default_theta)
        self.pos_mean_share: Dict[str, float] = dict(DEFAULT_POS_MEAN_SHARE)
        self.pos_mean_opp_share: Dict[str, float] = dict(DEFAULT_POS_MEAN_OPP_SHARE)
        self.pos_mean_xtd_per_opp: Dict[str, float] = dict(DEFAULT_POS_MEAN_XTD_PER_OPP)
        self.mean_nonqb_xtd_per_opp: float = 0.041
        self.mean_nonqb_team_xtd: float = 2.15
        self.inc_pos_mean_td: Dict[str, float] = {"RB": 0.30, "WR": 0.22, "TE": 0.16, "QB": 0.14}
        self.naive_pos_mean_share: Dict[str, float] = dict(DEFAULT_POS_MEAN_SHARE)
        self.fitted_: bool = False

    def _reset_states(self) -> None:
        self._team_states: Dict[str, _TeamState] = {}
        self._player_states: Dict[str, _PlayerState] = {}
        self._team_naive_td_num: Dict[str, float] = {}
        self._team_naive_td_den: Dict[str, float] = {}
        self._league_week_history: List[Tuple[int, int, float, float, int]] = []
        self._home_away_history: List[Tuple[int, float]] = []  # (is_home_non_neutral, off_tds)
        self._backup_qb_records: List[Tuple[float, float]] = []  # (actual_off_tds, expected_healthy_tds)

    def _apply_offseason_retention(self) -> None:
        rho_t = self.cfg.rho_offseason_team
        for ts in self._team_states.values():
            ts.off_td_num *= rho_t
            ts.off_plays_den *= rho_t
            ts.def_td_num *= rho_t
            ts.def_plays_den *= rho_t
            ts.pace_off_num *= rho_t
            ts.pace_off_den *= rho_t
            ts.pace_def_num *= rho_t
            ts.pace_def_den *= rho_t
            ts.qb_snaps_ewm = {q: v * rho_t for q, v in ts.qb_snaps_ewm.items()}

        for t in self._team_naive_td_num:
            self._team_naive_td_num[t] *= rho_t
            self._team_naive_td_den[t] *= rho_t

        rho_p = self.cfg.rho_offseason_player
        for ps in self._player_states.values():
            ps.ewm_xtd_share_num *= rho_p
            ps.ewm_opp_share_num *= rho_p
            ps.ewm_xtd_num *= rho_p
            ps.ewm_opps *= rho_p
            ps.ewm_den *= rho_p
            ps.ewm_snaps *= rho_p
            ps.ewm_snap_pct_num *= rho_p
            ps.ewm_snap_pct_den *= rho_p
            ps.ewm_qb_rush_xtd *= rho_p
            ps.ewm_qb_rec_xtd *= rho_p
            ps.ewm_qb_carries *= rho_p
            ps.inc_ewm_tds *= rho_p
            ps.inc_ewm_den *= rho_p
            ps.naive_share_num *= rho_p
            ps.naive_share_den *= rho_p

    def _league_baselines(self) -> Tuple[float, float, float, float]:
        """Causal trailing 34-game-week r0, P0 and home/away multipliers."""
        hist = self._league_week_history[-self.cfg.league_rolling_weeks :]
        if not hist:
            r0 = self.cfg.default_r0
            p0 = self.cfg.default_p0
        else:
            tot_tds = sum(x[2] for x in hist)
            tot_plays = sum(x[3] for x in hist)
            tot_games = sum(x[4] for x in hist)
            r0 = tot_tds / max(tot_plays, 1.0) if tot_plays > 0 else self.cfg.default_r0
            p0 = tot_plays / max(tot_games, 1) if tot_games > 0 else self.cfg.default_p0

        ha = self._home_away_history
        home_vals = [td for ih, td in ha if ih == 1]
        away_vals = [td for ih, td in ha if ih == 0]
        if len(home_vals) >= 50 and len(away_vals) >= 50:
            hm = sum(home_vals) / len(home_vals)
            am = sum(away_vals) / len(away_vals)
            overall = 0.5 * (hm + am)
            m_home = float(np.clip(hm / max(overall, 1e-6), *self.cfg.home_mult_bounds))
            m_away = float(np.clip(am / max(overall, 1e-6), *self.cfg.away_mult_bounds))
        else:
            m_home = 1.045
            m_away = 0.955
        return float(r0), float(p0), m_home, m_away

    def _team_expected_tds(
        self,
        team: str,
        opp: str,
        is_home: int,
        is_neutral: int,
        r0: float,
        p0: float,
        m_home: float,
        m_away: float,
        qb_out_v: float,
        backup_mult: float,
    ) -> float:
        ts = self._team_states.setdefault(team, _TeamState())
        ds = self._team_states.setdefault(opp, _TeamState())

        r_off = (ts.off_td_num + self.cfg.k_team_off_plays * r0) / (
            ts.off_plays_den + self.cfg.k_team_off_plays
        )
        r_def = (ds.def_td_num + self.cfg.k_team_def_plays * r0) / (
            ds.def_plays_den + self.cfg.k_team_def_plays
        )
        p_off = (ts.pace_off_num + self.cfg.k_pace_off_games * p0) / (
            ts.pace_off_den + self.cfg.k_pace_off_games
        )
        p_def = (ds.pace_def_num + self.cfg.k_pace_def_games * p0) / (
            ds.pace_def_den + self.cfg.k_pace_def_games
        )
        m_loc = 1.0 if is_neutral else (m_home if is_home else m_away)
        m_qb = 1.0 - qb_out_v * (1.0 - backup_mult)
        return compute_team_td_expectation(r_off, r_def, r0, p_off, p_def, m_loc, m_qb)

    def _prepare_week_slate(
        self,
        week_tg: pd.DataFrame,
        week_ps: pd.DataFrame,
        week_sc: pd.DataFrame,
        week_inj: pd.DataFrame,
    ) -> pd.DataFrame:
        """Build prediction slate for one week using ONLY player/team/pos identities + pregame injuries.

        Actual stats/snaps are kept separately for grading and post-prediction EWM updates,
        ensuring zero leakage into prediction features.
        """
        game_info = week_tg[["game_id", "season", "week", "team", "opponent", "is_home", "is_neutral"]].drop_duplicates(
            ["game_id", "team"]
        )

        # Union of players appearing in snap_counts, player_stats, or injuries for this week
        rows: Dict[Tuple[str, str, str], str] = {}  # (game_id, team, player_id) -> pos

        for r in week_sc.itertuples(index=False):
            if r.pos_norm in SKILL_POSITIONS:
                rows[(r.game_id, r.team, r.player_id)] = r.pos_norm

        for r in week_ps.itertuples(index=False):
            if r.pos_norm in SKILL_POSITIONS:
                rows.setdefault((r.game_id, r.team, r.player_id), r.pos_norm)

        team_to_game = {
            r.team: (r.game_id, r.opponent, r.is_home, r.is_neutral)
            for r in game_info.itertuples(index=False)
        }
        inj_map: Dict[Tuple[str, str], Tuple[float, str, str]] = {}
        for r in week_inj.itertuples(index=False):
            inj_map[(r.team, r.gsis_id)] = (
                float(r.vacate_frac),
                str(r.report_status) if pd.notna(r.report_status) else "",
                r.pos_norm,
            )
            if r.pos_norm in SKILL_POSITIONS and r.team in team_to_game:
                gid = team_to_game[r.team][0]
                rows.setdefault((gid, r.team, r.gsis_id), r.pos_norm)

        slate_records = []
        for (gid, team, pid), pos in rows.items():
            if team not in team_to_game:
                continue
            _, opp, is_home, is_neutral = team_to_game[team]
            v, rep_status, _ = inj_map.get((team, pid), (0.0, "", pos))
            slate_records.append(
                {
                    "game_id": gid,
                    "season": int(game_info["season"].iloc[0]),
                    "week": int(game_info["week"].iloc[0]),
                    "team": team,
                    "opponent": opp,
                    "is_home": int(is_home),
                    "is_neutral": int(is_neutral),
                    "player_id": pid,
                    "position": pos,
                    "vacate_frac": float(v),
                    "report_status": rep_status,
                }
            )
        return pd.DataFrame(slate_records)

    def _predict_week_from_state(
        self,
        slate: pd.DataFrame,
        r_matrix: np.ndarray,
        backup_qb_mult: float,
        kappa: float,
        theta_pos: Dict[str, float],
    ) -> pd.DataFrame:
        """Predict one week strictly from current EWM states and pregame slate/injuries."""
        if len(slate) == 0:
            return slate.copy()

        r0, p0, m_home, m_away = self._league_baselines()
        out_chunks: List[pd.DataFrame] = []

        for (gid, team), grp in slate.groupby(["game_id", "team"], sort=False):
            opp = str(grp["opponent"].iloc[0])
            is_home = int(grp["is_home"].iloc[0])
            is_neutral = int(grp["is_neutral"].iloc[0])

            ts = self._team_states.setdefault(team, _TeamState())

            # Identify QBs in slate
            qb_mask = (grp["position"] == "QB").to_numpy()
            qb_rows = grp[qb_mask]

            # Determine trailing majority-snap QB and check pregame starter change
            ewm_maj_qb = (
                max(ts.qb_snaps_ewm.items(), key=lambda kv: kv[1])[0]
                if ts.qb_snaps_ewm
                else None
            )
            pregame_qb = None
            qb_starter_v = 0.0
            if len(qb_rows) > 0:
                # Prefer prev_week_qb if active, else highest qb_snaps_ewm among active QBs
                active_qbs = qb_rows[qb_rows["vacate_frac"] < 0.85]
                if ts.prev_week_qb and ts.prev_week_qb in active_qbs["player_id"].values:
                    pregame_qb = ts.prev_week_qb
                elif len(active_qbs) > 0:
                    pregame_qb = max(
                        active_qbs["player_id"].tolist(),
                        key=lambda pid: ts.qb_snaps_ewm.get(pid, 0.0),
                    )
                else:
                    pregame_qb = str(qb_rows["player_id"].iloc[0])

                if ewm_maj_qb and ewm_maj_qb in qb_rows["player_id"].values:
                    qb_starter_v = float(
                        qb_rows.loc[qb_rows["player_id"] == ewm_maj_qb, "vacate_frac"].iloc[0]
                    )

                # Q2 Starting-QB-change discount (applied once per QB transition, offense only)
                if (
                    ewm_maj_qb is not None
                    and pregame_qb is not None
                    and pregame_qb != ewm_maj_qb
                    and ts.last_evaluated_qb != pregame_qb
                ):
                    disc = self.cfg.qb_change_off_discount
                    ts.off_td_num *= disc
                    ts.off_plays_den *= disc
                    ts.pace_off_num *= disc
                    ts.pace_off_den *= disc
                    ts.last_evaluated_qb = pregame_qb
                elif ts.last_evaluated_qb is None and pregame_qb is not None:
                    ts.last_evaluated_qb = pregame_qb

            team_exp_tds = self._team_expected_tds(
                team, opp, is_home, is_neutral, r0, p0, m_home, m_away, qb_starter_v, backup_qb_mult
            )

            # QB predictions
            qb_rush_total = 0.0
            qb_preds: Dict[str, Tuple[float, float]] = {}  # pid -> (lam_raw, base_share_proxy)
            for row in qb_rows.itertuples(index=False):
                pid = str(row.player_id)
                ps = self._player_states.get(pid)
                v_qb = float(row.vacate_frac)
                is_starter = pid == pregame_qb
                k_qb = self.cfg.pos_k_games["QB"]
                prior_rush = self.pos_mean_share["QB"] if is_starter else 0.015

                if ps is not None and ps.ewm_den > 0:
                    n_eff = ps.ewm_den
                    raw_rush = (ps.ewm_qb_rush_xtd + k_qb * prior_rush) / (n_eff + k_qb)
                    xtd_per_carry = (ps.ewm_qb_rush_xtd + self.cfg.m_opp_rate * self.pos_mean_xtd_per_opp["QB"]) / (
                        ps.ewm_qb_carries + self.cfg.m_opp_rate
                    )
                    carries_pg = (ps.ewm_qb_carries + k_qb * (prior_rush / self.pos_mean_xtd_per_opp["QB"])) / (
                        n_eff + k_qb
                    )
                    w_raw = n_eff / (n_eff + self.cfg.blend_raw_n_eff)
                    rush_lam = w_raw * raw_rush + (1.0 - w_raw) * (carries_pg * xtd_per_carry)
                    rec_lam = (ps.ewm_qb_rec_xtd + k_qb * self.cfg.qb_rec_default) / (n_eff + k_qb)
                else:
                    rush_lam = prior_rush
                    rec_lam = self.cfg.qb_rec_default

                if not is_starter and qb_starter_v == 0.0:
                    rush_lam *= 0.10
                    rec_lam *= 0.10

                lam_qb_raw = (1.0 - v_qb) * (rush_lam + rec_lam)
                qb_rush_total += (1.0 - v_qb) * rush_lam
                qb_preds[pid] = (lam_qb_raw, (1.0 - v_qb) * rush_lam)

            t_non_qb = max(team_exp_tds - qb_rush_total, 0.10)

            # Non-QB predictions
            non_qb_rows = grp[~qb_mask].copy()
            n_non = len(non_qb_rows)
            raw_base_shares = np.zeros(n_non, dtype=np.float64)
            w_without_arr = np.zeros(n_non, dtype=np.float64)
            vac_arr = non_qb_rows["vacate_frac"].to_numpy(dtype=np.float64)
            pos_list = non_qb_rows["position"].tolist()
            pids_non = non_qb_rows["player_id"].tolist()

            for idx, (pid, pos, v_p) in enumerate(zip(pids_non, pos_list, vac_arr)):
                ps = self._player_states.get(pid)
                k_pos = self.cfg.pos_k_games[pos]
                mu_share = self.pos_mean_share[pos]
                mu_opp_s = self.pos_mean_opp_share[pos]
                mu_xpo = self.pos_mean_xtd_per_opp[pos]

                if ps is not None:
                    gamma_g = 2.0 ** (-1.0 / self.cfg.pos_halflife[pos])
                    if ps.team == team and ps.games_missed_on_team > 0:
                        w_without_arr[idx] = 1.0 - (gamma_g ** ps.games_missed_on_team)

                    # Trade / team-change prior
                    if ps.team is not None and ps.team != team:
                        snap_den = max(ps.ewm_snaps, 1.0)
                        per_snap_xtd = ps.ewm_xtd_num / snap_den
                        exp_pct = (
                            ps.ewm_snap_pct_num / max(ps.ewm_snap_pct_den, 1e-6)
                            if ps.ewm_snap_pct_den > 0
                            else 0.45
                        )
                        exp_snaps = exp_pct * 62.5
                        trade_share_est = (per_snap_xtd * exp_snaps) / max(self.mean_nonqb_team_xtd, 0.5)
                        share_est = float(np.clip(0.50 * trade_share_est + 0.50 * mu_share, 0.005, 0.45))
                    elif ps.post_trade_games_rem > 0 and ps.post_trade_prior_share is not None and ps.ewm_den > 0:
                        prior_s = ps.post_trade_prior_share
                        n_eff = ps.ewm_den
                        raw_s = (ps.ewm_xtd_share_num + k_pos * prior_s) / (n_eff + k_pos)
                        raw_base_shares[idx] = raw_s
                        continue
                    elif ps.ewm_den > 0:
                        n_eff = ps.ewm_den
                        raw_s = (ps.ewm_xtd_share_num + k_pos * mu_share) / (n_eff + k_pos)
                        opp_s = (ps.ewm_opp_share_num + k_pos * mu_opp_s) / (n_eff + k_pos)
                        xpo = (ps.ewm_xtd_num + self.cfg.m_opp_rate * mu_xpo) / (
                            ps.ewm_opps + self.cfg.m_opp_rate
                        )
                        opp_based_s = opp_s * (xpo / max(self.mean_nonqb_xtd_per_opp, 1e-4))
                        w_raw = n_eff / (n_eff + self.cfg.blend_raw_n_eff)
                        share_est = w_raw * raw_s + (1.0 - w_raw) * opp_based_s
                    else:
                        share_est = 0.35 * mu_share
                else:
                    share_est = 0.35 * mu_share

                raw_base_shares[idx] = max(0.0, share_est)

            # Healthy baseline normalization (guards IR non-double-counting via 1 - W_without)
            eff_present_weight = (1.0 - vac_arr) + vac_arr * (1.0 - w_without_arr)
            z_team = float(np.sum(raw_base_shares * eff_present_weight))
            if z_team > 1e-9:
                base_shares = raw_base_shares / z_team
            else:
                base_shares = raw_base_shares

            # Identify top-2 team xTD players pre-injury for reporting slice
            top2_idxs = set(np.argsort(-base_shares, kind="mergesort")[: min(2, n_non)].tolist())
            top2_teammate_out = any(
                (i in top2_idxs) and (vac_arr[i] >= 0.85) for i in range(n_non)
            )

            adj_shares, vac_by_group, total_vacated = reallocate_teammate_out(
                pos_list,
                base_shares,
                vac_arr,
                w_without_arr,
                r_matrix,
                prop_weight=self.cfg.prop_weight,
                top3_uniform_weight=self.cfg.top3_uniform_weight,
            )

            # Naive baseline team TDs/game
            t_naive_num = self._team_naive_td_num.get(team, 0.0)
            t_naive_den = self._team_naive_td_den.get(team, 0.0)
            team_naive_td = (t_naive_num + 8.0 * (r0 * p0)) / (t_naive_den + 8.0)

            # Assemble predictions for all players in grp
            recs = []
            non_qb_lookup = {
                pid: (
                    float(base_shares[i]),
                    float(adj_shares[i]),
                    float(adj_shares[i] * t_non_qb),
                )
                for i, pid in enumerate(pids_non)
            }

            for row in grp.itertuples(index=False):
                pid = str(row.player_id)
                pos = str(row.position)
                ps = self._player_states.get(pid)

                if pos == "QB":
                    lam_raw, b_share = qb_preds[pid]
                    adj_s = b_share
                else:
                    b_share, adj_s, lam_raw = non_qb_lookup[pid]

                lam = float(kappa * lam_raw)
                th = float(theta_pos.get(pos, 5.0))
                p_any, p0_nb, p1_nb, p2p_nb = nb_count_distribution(lam, th)

                # Incumbent EWM approx (causal H=4.0 player TDs/game Poisson)
                inc_prior = self.inc_pos_mean_td.get(pos, 0.20)
                if ps is not None and ps.inc_ewm_den > 0:
                    inc_lam = (ps.inc_ewm_tds + 4.0 * inc_prior) / (ps.inc_ewm_den + 4.0)
                else:
                    inc_lam = inc_prior
                inc_lam *= 1.0 - float(row.vacate_frac)
                inc_p, inc_p0, inc_p1, inc_p2p = poisson_count_distribution(inc_lam)

                # Naive share-of-actual-TDs baseline
                naive_prior = self.naive_pos_mean_share.get(pos, 0.10)
                if ps is not None and ps.naive_share_den > 0:
                    naive_s = (ps.naive_share_num + 4.0 * naive_prior) / (ps.naive_share_den + 4.0)
                else:
                    naive_s = naive_prior
                naive_lam = (1.0 - float(row.vacate_frac)) * naive_s * team_naive_td
                naive_p, naive_p0, naive_p1, naive_p2p = poisson_count_distribution(naive_lam)

                recs.append(
                    {
                        "game_id": gid,
                        "season": int(row.season),
                        "week": int(row.week),
                        "team": team,
                        "opponent": opp,
                        "is_home": is_home,
                        "player_id": pid,
                        "position": pos,
                        "vacate_frac": float(row.vacate_frac),
                        "report_status": str(row.report_status),
                        "team_expected_tds": float(team_exp_tds),
                        "qb_rush_lambda": float(qb_rush_total),
                        "base_share": float(b_share),
                        "adj_share": float(adj_s),
                        "team_vacated_share": float(total_vacated),
                        "vac_RB": float(vac_by_group[0]),
                        "vac_WR": float(vac_by_group[1]),
                        "vac_TE": float(vac_by_group[2]),
                        "teammate_out_affected": bool(total_vacated > 1e-6 or qb_starter_v >= 0.85),
                        "top2_teammate_out": bool(top2_teammate_out),
                        "lam_raw": float(lam_raw),
                        "lam": lam,
                        "p_anytime": float(p_any),
                        "p_0": float(p0_nb),
                        "p_1": float(p1_nb),
                        "p_2plus": float(p2p_nb),
                        "incumbent_lam": float(inc_lam),
                        "incumbent_p_anytime": float(inc_p),
                        "incumbent_p_0": float(inc_p0),
                        "incumbent_p_1": float(inc_p1),
                        "incumbent_p_2plus": float(inc_p2p),
                        "naive_lam": float(naive_lam),
                        "naive_p_anytime": float(naive_p),
                        "naive_p_0": float(naive_p0),
                        "naive_p_1": float(naive_p1),
                        "naive_p_2plus": float(naive_p2p),
                    }
                )
            out_chunks.append(pd.DataFrame(recs))

        return pd.concat(out_chunks, ignore_index=True)

    def _observe_week(
        self,
        week_tg: pd.DataFrame,
        week_xtd: pd.DataFrame,
        week_ps: pd.DataFrame,
        week_sc: pd.DataFrame,
        week_inj: pd.DataFrame,
        week_preds: Optional[pd.DataFrame] = None,
    ) -> Tuple[List[dict], List[Tuple[float, float]]]:
        """Update all team and player EWM states AFTER week outcomes are observed."""
        gamma_off = 2.0 ** (-1.0 / self.cfg.h_team_off)
        gamma_def = 2.0 ** (-1.0 / self.cfg.h_team_def)
        gamma_pace_off = 2.0 ** (-1.0 / self.cfg.h_pace_off)
        gamma_pace_def = 2.0 ** (-1.0 / self.cfg.h_pace_def)

        # Build quick lookup maps for completed week
        xtd_map = {
            (r.game_id, r.team, r.player_id): (
                float(r.carries),
                float(r.targets),
                float(r.xtd_rush),
                float(r.xtd_rec),
                float(r.xtd),
            )
            for r in week_xtd.itertuples(index=False)
        }
        ps_map = {
            (r.game_id, r.team, r.player_id): (int(r.actual_tds), r.pos_norm)
            for r in week_ps.itertuples(index=False)
        }
        sc_map = {
            (r.game_id, r.team, r.player_id): (
                float(r.offense_snaps) if pd.notna(r.offense_snaps) else 0.0,
                float(r.offense_pct) if pd.notna(r.offense_pct) else 0.0,
                r.pos_norm,
            )
            for r in week_sc.itertuples(index=False)
        }
        inj_out_set = {
            (r.team, r.gsis_id)
            for r in week_inj.itertuples(index=False)
            if float(r.vacate_frac) >= 0.99
        }

        # League week summary
        s_val = int(week_tg["season"].iloc[0])
        w_val = int(week_tg["week"].iloc[0])
        self._league_week_history.append(
            (
                s_val,
                w_val,
                float(week_tg["off_tds"].sum()),
                float(week_tg["plays"].sum()),
                int(len(week_tg)),
            )
        )
        for r in week_tg.itertuples(index=False):
            if int(r.is_neutral) == 0:
                self._home_away_history.append((int(r.is_home), float(r.off_tds)))

        # Team updates (offense + defense)
        team_qb_snaps: Dict[str, Dict[str, float]] = {}
        for (gid, team, pid), (snaps, pct, pos_sc) in sc_map.items():
            if pos_sc == "QB" and snaps > 0:
                team_qb_snaps.setdefault(team, {})[pid] = snaps

        for r in week_tg.itertuples(index=False):
            team = str(r.team)
            opp = str(r.opponent)
            off_tds = float(r.off_tds)
            plays = float(r.plays)

            ts = self._team_states.setdefault(team, _TeamState())
            ts.off_td_num = gamma_off * ts.off_td_num + off_tds
            ts.off_plays_den = gamma_off * ts.off_plays_den + plays
            ts.pace_off_num = gamma_pace_off * ts.pace_off_num + plays
            ts.pace_off_den = gamma_pace_off * ts.pace_off_den + 1.0

            # QB snap EWM update
            ts.qb_snaps_ewm = {q: gamma_off * v for q, v in ts.qb_snaps_ewm.items()}
            q_snaps = team_qb_snaps.get(team, {})
            if q_snaps:
                for qid, sn in q_snaps.items():
                    ts.qb_snaps_ewm[qid] = ts.qb_snaps_ewm.get(qid, 0.0) + sn
                ts.prev_week_qb = max(q_snaps.items(), key=lambda kv: kv[1])[0]

            ds = self._team_states.setdefault(opp, _TeamState())
            ds.def_td_num = gamma_def * ds.def_td_num + off_tds
            ds.def_plays_den = gamma_def * ds.def_plays_den + plays
            ds.pace_def_num = gamma_pace_def * ds.pace_def_num + plays
            ds.pace_def_den = gamma_pace_def * ds.pace_def_den + 1.0

            self._team_naive_td_num[team] = gamma_off * self._team_naive_td_num.get(team, 0.0) + off_tds
            self._team_naive_td_den[team] = gamma_off * self._team_naive_td_den.get(team, 0.0) + 1.0

        # Injury-week regression targets for R_{g->h} and backup QB stats
        inj_reg_records: List[dict] = []
        backup_qb_obs: List[Tuple[float, float]] = []

        # Collect all players seen this week per team
        team_players: Dict[str, Dict[str, str]] = {}
        for (gid, team, pid), (_, _, pos_sc) in sc_map.items():
            if pos_sc in SKILL_POSITIONS:
                team_players.setdefault(team, {})[pid] = pos_sc
        for (gid, team, pid), (_, pos_ps) in ps_map.items():
            if pos_ps in SKILL_POSITIONS:
                team_players.setdefault(team, {}).setdefault(pid, pos_ps)
        for (gid, team, pid) in xtd_map:
            if team not in team_players or pid not in team_players[team]:
                pos_guess = self._player_states[pid].pos if pid in self._player_states else "OTHER"
                if pos_guess in SKILL_POSITIONS:
                    team_players.setdefault(team, {})[pid] = pos_guess

        # Also decay players currently on a team's roster who were Out / missed this team game
        playing_teams = {str(r.team): str(r.game_id) for r in week_tg.itertuples(index=False)}
        team_off_td_map = {str(r.team): float(r.off_tds) for r in week_tg.itertuples(index=False)}

        # First compute team non-QB totals in this game
        for team, gid in playing_teams.items():
            p_dict = team_players.get(team, {})
            nonqb_xtd_tot = 0.0
            nonqb_opps_tot = 0.0
            for pid, pos in p_dict.items():
                if pos in NON_QB_POSITIONS:
                    c, t, _, _, xtd = xtd_map.get((gid, team, pid), (0.0, 0.0, 0.0, 0.0, 0.0))
                    nonqb_xtd_tot += xtd
                    nonqb_opps_tot += c + t

            actual_group_shares = {"RB": 0.0, "WR": 0.0, "TE": 0.0}
            for pid, pos in p_dict.items():
                if pos in NON_QB_POSITIONS and nonqb_xtd_tot > 1e-9:
                    xtd = xtd_map.get((gid, team, pid), (0.0, 0.0, 0.0, 0.0, 0.0))[4]
                    actual_group_shares[pos] += xtd / nonqb_xtd_tot

            if week_preds is not None:
                gp = week_preds[(week_preds["game_id"] == gid) & (week_preds["team"] == team)]
                if len(gp) > 0:
                    vac_rb = float(gp["vac_RB"].iloc[0])
                    vac_wr = float(gp["vac_WR"].iloc[0])
                    vac_te = float(gp["vac_TE"].iloc[0])
                    if vac_rb + vac_wr + vac_te > 1e-6 and nonqb_xtd_tot > 0.1:
                        nonqb_gp = gp[gp["position"].isin(NON_QB_POSITIONS)]
                        base_g = nonqb_gp.groupby("position")["base_share"].sum().to_dict()
                        inj_reg_records.append(
                            {
                                "vac_RB": vac_rb,
                                "vac_WR": vac_wr,
                                "vac_TE": vac_te,
                                "delta_RB": actual_group_shares["RB"] - base_g.get("RB", 0.0),
                                "delta_WR": actual_group_shares["WR"] - base_g.get("WR", 0.0),
                                "delta_TE": actual_group_shares["TE"] - base_g.get("TE", 0.0),
                            }
                        )
                    # Track backup QB observations when starter was Out
                    ts = self._team_states[team]
                    if ts.last_evaluated_qb and (team, ts.last_evaluated_qb) in inj_out_set:
                        exp_no_qb_mult = float(gp["team_expected_tds"].iloc[0]) / max(
                            self.backup_qb_mult, 0.5
                        )
                        backup_qb_obs.append((team_off_td_map[team], exp_no_qb_mult))

            # Update player EWM states for every tracked player whose current team is `team`
            tracked_on_team = {
                pid for pid, pst in self._player_states.items() if pst.team == team
            } | set(p_dict.keys())

            team_actual_tds = max(team_off_td_map[team], 1.0)
            for pid in tracked_on_team:
                pos = p_dict.get(pid) or self._player_states[pid].pos
                if pos not in SKILL_POSITIONS:
                    continue
                pst = self._player_states.setdefault(pid, _PlayerState(team=team, pos=pos))

                # Handle trade/team change transition
                if pst.team is not None and pst.team != team and pid in p_dict:
                    snap_den = max(pst.ewm_snaps, 1.0)
                    per_snap = pst.ewm_xtd_num / snap_den
                    exp_pct = (
                        pst.ewm_snap_pct_num / max(pst.ewm_snap_pct_den, 1e-6)
                        if pst.ewm_snap_pct_den > 0
                        else 0.45
                    )
                    mu_s = self.pos_mean_share[pos]
                    prior_est = float(
                        np.clip(
                            0.50 * (per_snap * exp_pct * 62.5 / max(self.mean_nonqb_team_xtd, 0.5))
                            + 0.50 * mu_s,
                            0.005,
                            0.45,
                        )
                    )
                    pst.team = team
                    pst.pos = pos
                    pst.ewm_xtd_share_num = 0.0
                    pst.ewm_opp_share_num = 0.0
                    pst.ewm_xtd_num = 0.0
                    pst.ewm_opps = 0.0
                    pst.ewm_den = 0.0
                    pst.games_missed_on_team = 0
                    pst.post_trade_games_rem = self.cfg.post_trade_games
                    pst.post_trade_prior_share = prior_est
                else:
                    pst.team = team
                    pst.pos = pos

                # Choose half-life (fast post-trade H=2.5 for first 4 games on new club)
                hl = (
                    self.cfg.post_trade_halflife
                    if pst.post_trade_games_rem > 0
                    else self.cfg.pos_halflife[pos]
                )
                gamma = 2.0 ** (-1.0 / hl)

                c, t, xr, xrec, xtd = xtd_map.get((gid, team, pid), (0.0, 0.0, 0.0, 0.0, 0.0))
                act_td, _ = ps_map.get((gid, team, pid), (0, pos))
                snaps, snap_pct, _ = sc_map.get((gid, team, pid), (0.0, 0.0, pos))

                # Depth-chart snap-surge trigger (strictly completed game t-1 before next game)
                if (
                    snaps > 0
                    and pst.ewm_snap_pct_den > 0
                    and (snap_pct - (pst.ewm_snap_pct_num / pst.ewm_snap_pct_den))
                    >= self.cfg.snap_surge_threshold
                ):
                    eta = self.cfg.snap_surge_eta
                    pst.ewm_xtd_share_num *= eta
                    pst.ewm_opp_share_num *= eta
                    pst.ewm_xtd_num *= eta
                    pst.ewm_opps *= eta
                    pst.ewm_den *= eta
                    pst.ewm_snap_pct_num *= eta
                    pst.ewm_snap_pct_den *= eta

                # Always decay earlier observations by elapsed team-game
                pst.ewm_xtd_share_num *= gamma
                pst.ewm_opp_share_num *= gamma
                pst.ewm_xtd_num *= gamma
                pst.ewm_opps *= gamma
                pst.ewm_den *= gamma
                pst.ewm_snaps *= gamma
                pst.ewm_snap_pct_num *= gamma
                pst.ewm_snap_pct_den *= gamma
                pst.ewm_qb_rush_xtd *= gamma
                pst.ewm_qb_rec_xtd *= gamma
                pst.ewm_qb_carries *= gamma

                gamma_inc = 2.0 ** (-1.0 / 4.0)
                pst.inc_ewm_tds *= gamma_inc
                pst.inc_ewm_den *= gamma_inc
                gamma_naive = 2.0 ** (-1.0 / 6.0)
                pst.naive_share_num *= gamma_naive
                pst.naive_share_den *= gamma_naive

                is_out = (team, pid) in inj_out_set
                dressed_active = (
                    (gid, team, pid) in sc_map
                    or (gid, team, pid) in ps_map
                    or (c + t) > 0
                )
                if (not is_out) and dressed_active:
                    pst.games_missed_on_team = 0
                    if pst.post_trade_games_rem > 0:
                        pst.post_trade_games_rem -= 1
                    opps = c + t
                    xtd_s = xtd / nonqb_xtd_tot if (pos in NON_QB_POSITIONS and nonqb_xtd_tot > 1e-9) else 0.0
                    opp_s = opps / nonqb_opps_tot if (pos in NON_QB_POSITIONS and nonqb_opps_tot > 1e-9) else 0.0

                    pst.ewm_xtd_share_num += xtd_s
                    pst.ewm_opp_share_num += opp_s
                    pst.ewm_xtd_num += xtd
                    pst.ewm_opps += opps
                    pst.ewm_den += 1.0
                    pst.ewm_snaps += snaps
                    pst.ewm_snap_pct_num += snap_pct
                    pst.ewm_snap_pct_den += 1.0

                    if pos == "QB":
                        pst.ewm_qb_rush_xtd += xr
                        pst.ewm_qb_rec_xtd += xrec
                        pst.ewm_qb_carries += c

                    pst.inc_ewm_tds += float(act_td)
                    pst.inc_ewm_den += 1.0
                    pst.naive_share_num += float(act_td) / team_actual_tds
                    pst.naive_share_den += 1.0
                else:
                    # Out / inactive: excluded from rate denominator so healthy rate isn't diluted
                    pst.games_missed_on_team += 1

        return inj_reg_records, backup_qb_obs

    def _estimate_causal_priors(
        self,
        tables: Dict[str, pd.DataFrame],
        train_seasons: Sequence[int],
        rates: Dict[str, np.ndarray],
    ) -> None:
        """Compute empirical position-mean shares and rates strictly from train_seasons."""
        po = tables["player_opps"]
        po_tr = po[po["season"].isin(train_seasons)]
        if len(po_tr) == 0:
            return
        xtd_df = score_game_xtd(po_tr, rates)
        sc_tr = tables["snap_counts"][tables["snap_counts"]["season"].isin(train_seasons)]
        ps_tr = tables["player_stats"][tables["player_stats"]["season"].isin(train_seasons)]

        # Active offensive player-games
        active = sc_tr[sc_tr["offense_snaps"] > 0][
            ["game_id", "season", "week", "team", "player_id", "pos_norm"]
        ].drop_duplicates(["game_id", "player_id"])
        ps_act = ps_tr[ps_tr["pos_norm"].isin(SKILL_POSITIONS)][
            ["game_id", "season", "week", "team", "player_id", "pos_norm", "actual_tds"]
        ]
        pool = active.merge(
            ps_act, on=["game_id", "season", "week", "team", "player_id", "pos_norm"], how="outer"
        )
        pool = pool[pool["pos_norm"].isin(SKILL_POSITIONS)].copy()
        pool["actual_tds"] = pool["actual_tds"].fillna(0.0)
        pool = pool.merge(
            xtd_df[["game_id", "team", "player_id", "carries", "targets", "xtd_rush", "xtd_rec", "xtd"]],
            on=["game_id", "team", "player_id"],
            how="left",
        )
        for col in ("carries", "targets", "xtd_rush", "xtd_rec", "xtd"):
            pool[col] = pool[col].fillna(0.0)
        pool["opps"] = pool["carries"] + pool["targets"]

        nonqb = pool[pool["pos_norm"].isin(NON_QB_POSITIONS)].copy()
        if len(nonqb) > 0:
            team_tot = nonqb.groupby(["game_id", "team"], as_index=False)[["xtd", "opps", "actual_tds"]].sum()
            team_tot = team_tot.rename(
                columns={"xtd": "tm_xtd", "opps": "tm_opps", "actual_tds": "tm_tds"}
            )
            nonqb = nonqb.merge(team_tot, on=["game_id", "team"], how="left")
            nonqb = nonqb[nonqb["tm_xtd"] > 0.05].copy()
            nonqb["xtd_share"] = nonqb["xtd"] / nonqb["tm_xtd"]
            nonqb["opp_share"] = nonqb["opps"] / np.maximum(nonqb["tm_opps"], 1.0)
            nonqb["td_share"] = nonqb["actual_tds"] / np.maximum(nonqb["tm_tds"], 1.0)

            for pos in NON_QB_POSITIONS:
                sub = nonqb[nonqb["pos_norm"] == pos]
                if len(sub) > 0:
                    self.pos_mean_share[pos] = float(sub["xtd_share"].mean())
                    self.pos_mean_opp_share[pos] = float(sub["opp_share"].mean())
                    tot_o = float(sub["opps"].sum())
                    self.pos_mean_xtd_per_opp[pos] = (
                        float(sub["xtd"].sum() / tot_o) if tot_o > 0 else DEFAULT_POS_MEAN_XTD_PER_OPP[pos]
                    )
                    self.inc_pos_mean_td[pos] = float(sub["actual_tds"].mean())
                    self.naive_pos_mean_share[pos] = float(sub["td_share"].mean())

            tot_nonqb_o = float(nonqb["opps"].sum())
            if tot_nonqb_o > 0:
                self.mean_nonqb_xtd_per_opp = float(nonqb["xtd"].sum() / tot_nonqb_o)
            self.mean_nonqb_team_xtd = float(team_tot["tm_xtd"].mean())

        qbs = pool[pool["pos_norm"] == "QB"]
        if len(qbs) > 0:
            # Top-snap QB per team-game approximates starter
            qb_sorted = qbs.sort_values("carries", ascending=False).drop_duplicates(["game_id", "team"])
            self.pos_mean_share["QB"] = float(max(0.05, qb_sorted["xtd_rush"].mean()))
            self.inc_pos_mean_td["QB"] = float(qb_sorted["actual_tds"].mean())
            tot_qbc = float(qbs["carries"].sum())
            if tot_qbc > 0:
                self.pos_mean_xtd_per_opp["QB"] = float(qbs["xtd_rush"].sum() / tot_qbc)

    def fit_and_predict_fold(
        self,
        tables: Dict[str, pd.DataFrame],
        train_seasons: Sequence[int],
        grade_season: int,
    ) -> pd.DataFrame:
        """Fit strictly on <= max(train_seasons), then walk-forward predict grade_season."""
        self._reset_states()
        train_seasons = sorted(train_seasons)
        all_seasons = train_seasons + [grade_season]

        po_all = tables["player_opps"]
        tg_all = tables["team_games"]
        ps_all = tables["player_stats"]
        sc_all = tables["snap_counts"]
        inj_all = tables["injuries"]

        # Estimate empirical priors causally on train_seasons
        train_rates = fit_yardline_rates(
            po_all[po_all["season"].isin(train_seasons)], m=self.cfg.m_yardline
        )
        self._estimate_causal_priors(tables, train_seasons, train_rates)

        # Pass 1: run sequential simulation across train_seasons (warm up 1st season, collect >=2nd season)
        warmup_season = train_seasons[0]
        train_preds_list: List[pd.DataFrame] = []
        inj_reg_all: List[dict] = []
        backup_qb_all: List[Tuple[float, float]] = []

        for s_idx, season in enumerate(train_seasons):
            if s_idx > 0:
                self._apply_offseason_retention()

            # Causal yardline table for season `season`: strictly prior seasons (< season),
            # or expanding prior weeks (< W) for the very first season.
            if s_idx > 0:
                season_rates = fit_yardline_rates(
                    po_all[po_all["season"] < season], m=self.cfg.m_yardline
                )
            else:
                season_rates = None

            s_tg = tg_all[tg_all["season"] == season]
            s_po = po_all[po_all["season"] == season]
            s_ps = ps_all[ps_all["season"] == season]
            s_sc = sc_all[sc_all["season"] == season]
            s_inj = inj_all[inj_all["season"] == season]

            for week in sorted(s_tg["week"].unique()):
                w_tg = s_tg[s_tg["week"] == week]
                w_po = s_po[s_po["week"] == week]
                w_ps = s_ps[s_ps["week"] == week]
                w_sc = s_sc[s_sc["week"] == week]
                w_inj = s_inj[s_inj["week"] == week]

                if season_rates is None:
                    rates_w = fit_yardline_rates(
                        s_po[s_po["week"] < week], m=self.cfg.m_yardline
                    )
                else:
                    rates_w = season_rates

                w_xtd = score_game_xtd(w_po, rates_w)
                slate = self._prepare_week_slate(w_tg, w_ps, w_sc, w_inj)
                preds = self._predict_week_from_state(
                    slate,
                    DEFAULT_R_MATRIX,
                    self.cfg.backup_qb_mult_prior,
                    1.0,
                    self.cfg.default_theta,
                )

                # Attach actuals only AFTER prediction for training-fold fitting
                if season > warmup_season and len(preds) > 0:
                    act_df = w_ps[w_ps["pos_norm"].isin(SKILL_POSITIONS)][
                        ["game_id", "team", "player_id", "actual_tds"]
                    ]
                    preds_act = preds.merge(act_df, on=["game_id", "team", "player_id"], how="left")
                    preds_act["actual_tds"] = preds_act["actual_tds"].fillna(0).astype(np.int32)
                    train_preds_list.append(preds_act)

                inj_recs, bqb_recs = self._observe_week(w_tg, w_xtd, w_ps, w_sc, w_inj, preds)
                if season > warmup_season:
                    inj_reg_all.extend(inj_recs)
                    backup_qb_all.extend(bqb_recs)

        # Fit fold parameters strictly on causal training predictions (2022..max(train_seasons))
        if inj_reg_all:
            self.r_matrix = fit_redistribution_matrix(pd.DataFrame(inj_reg_all), alpha=self.cfg.ridge_alpha)
        else:
            self.r_matrix = DEFAULT_R_MATRIX.copy()

        if backup_qb_all:
            obs_td = sum(x[0] for x in backup_qb_all)
            exp_td = sum(x[1] for x in backup_qb_all)
            n_b = len(backup_qb_all)
            s_n = self.cfg.backup_qb_mult_shrink_n
            raw_m = (obs_td + s_n * self.cfg.backup_qb_mult_prior * 2.2) / max(
                exp_td + s_n * 2.2, 1e-6
            )
            self.backup_qb_mult = float(np.clip(raw_m, *self.cfg.backup_qb_mult_bounds))
        else:
            self.backup_qb_mult = self.cfg.backup_qb_mult_prior

        if train_preds_list:
            tr_df = pd.concat(train_preds_list, ignore_index=True)
            active_tr = tr_df[tr_df["vacate_frac"] < 0.99].copy()
            self.kappa = fit_kappa(
                active_tr["actual_tds"].to_numpy(dtype=np.float64),
                active_tr["lam_raw"].to_numpy(dtype=np.float64),
                bounds=self.cfg.kappa_bounds,
            )
            self.theta_pos = fit_nb_dispersion(
                active_tr["actual_tds"].to_numpy(dtype=np.int32),
                (self.kappa * active_tr["lam_raw"]).to_numpy(dtype=np.float64),
                active_tr["position"].tolist(),
                bounds=self.cfg.theta_bounds,
                defaults=self.cfg.default_theta,
            )
        else:
            self.kappa = 1.0
            self.theta_pos = dict(self.cfg.default_theta)
        self.fitted_ = True

        # Predict grade_season strictly causally week-by-week with frozen fold parameters
        self._apply_offseason_retention()
        grade_rates = fit_yardline_rates(
            po_all[po_all["season"] < grade_season], m=self.cfg.m_yardline
        )
        g_tg = tg_all[tg_all["season"] == grade_season]
        g_po = po_all[po_all["season"] == grade_season]
        g_ps = ps_all[ps_all["season"] == grade_season]
        g_sc = sc_all[sc_all["season"] == grade_season]
        g_inj = inj_all[inj_all["season"] == grade_season]

        grade_preds_list: List[pd.DataFrame] = []
        for week in sorted(g_tg["week"].unique()):
            w_tg = g_tg[g_tg["week"] == week]
            w_po = g_po[g_po["week"] == week]
            w_ps = g_ps[g_ps["week"] == week]
            w_sc = g_sc[g_sc["week"] == week]
            w_inj = g_inj[g_inj["week"] == week]

            w_xtd = score_game_xtd(w_po, grade_rates)
            slate = self._prepare_week_slate(w_tg, w_ps, w_sc, w_inj)
            preds = self._predict_week_from_state(
                slate,
                self.r_matrix,
                self.backup_qb_mult,
                self.kappa,
                self.theta_pos,
            )
            if len(preds) > 0:
                act_df = w_ps[w_ps["pos_norm"].isin(SKILL_POSITIONS)][
                    ["game_id", "team", "player_id", "actual_tds"]
                ]
                sc_cols = [c for c in ("game_id", "team", "player_id", "offense_snaps", "st_snaps") if c in w_sc.columns]
                sc_act = w_sc[sc_cols]
                preds = preds.merge(act_df, on=["game_id", "team", "player_id"], how="left")
                preds["actual_tds"] = preds["actual_tds"].fillna(0).astype(np.int32)
                preds = preds.merge(sc_act, on=["game_id", "team", "player_id"], how="left")
                preds["offense_snaps"] = preds["offense_snaps"].fillna(0.0)
                preds["st_snaps"] = preds["st_snaps"].fillna(0.0) if "st_snaps" in preds.columns else 0.0
                preds["actual_anytime_td"] = (preds["actual_tds"] >= 1).astype(np.int32)
                grade_preds_list.append(preds)

            self._observe_week(w_tg, w_xtd, w_ps, w_sc, w_inj, preds)

        return pd.concat(grade_preds_list, ignore_index=True) if grade_preds_list else pd.DataFrame()
