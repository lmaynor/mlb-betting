"""B-V1: NFL snap-share totals-over-window vs average-of-percentages (amended test).

Spec: SGPLab sweep borrow B-V1 as amended by the Neon ruling of Dec 29, 2026,
Question 4.

Parent audit (verified in ``nfl/features/props_features.py``)
------------------------------------------------------------
- ``BASES`` (lines 106-108) includes ``"tgt_share"``, ``"ay_share"``, ``"wopr"``,
  ``"snaps"``, and ``"snap_pct"``.
- ``add_trailing`` (lines 180-220) computes ``l3``/``l5`` as the unweighted
  arithmetic mean of the entity's previous 3/5 appearances (``shift(1)`` first,
  cross-season, missed games skipped), ``szn`` as the exclusive same-season mean,
  and ``ewm`` as the shifted exponentially weighted mean.
- ``_attach_team_missing_shares`` calls ``_post_window_mean`` (lines 702-708),
  likewise an unweighted mean of per-game usage shares.
- Totals-over-window (``sum(player_snaps) / sum(team_snaps)``) exists nowhere in
  ``nfl/``. Existing columns and ``nfl/features/props_features.py`` are NEVER
  modified by this lane.

Team offensive snaps derivation
-------------------------------
nflverse ``snap_counts`` carries per-player ``offense_snaps`` and ``offense_pct``
(fraction in ``[0, 1]``, typically rounded to 2 decimal places) but no explicit
``team_offense_snaps`` column. For each ``(game_id, team)``:

1. Select anchor players with finite ``offense_snaps > 0`` and
   ``0.5 <= offense_pct <= 1.05`` (OL/QB/every-down skill players; offensive
   linemen frequently play 100% of team offensive snaps and are tight anchors).
2. Compute each anchor's implied team-snap count:
   ``est_team_snaps = offense_snaps / offense_pct``.
3. Take ``team_snaps = round(median(est_team_snaps))`` across anchors in that
   ``(game_id, team)`` (clamped to ``>= 1``).
4. If a ``(game_id, team)`` has zero rows meeting ``offense_pct >= 0.5``, fall
   back to rows with ``offense_snaps > 0`` and ``0 < offense_pct <= 1.05`` and
   flag ``used_fallback=True`` in the validation diagnostics.
5. Validate near-constancy across anchors within each team-game by reporting
   range, standard deviation, max absolute deviation from the median, share of
   team-games with ``range <= 2``, and an exact cross-check against players
   with ``offense_pct == 1.0`` where present.

Partial-game nuance
-------------------
Totals-over-window strictly downweights **short/partial team games** (unequal
denominators: e.g. a 45-snap game gets 45/75 = 60% the weight of a 75-snap game,
whereas average-of-percentages weights both equally at 1/k). It does NOT
downweight a player's early injury exit inside a normal-length team game (where
the denominator is still ~65 snaps). The partial-game check below tests the
short-team-game denominator property empirically and explicitly states this scope.

Adoption rule (Neon ruling, Dec 29, 2026, Question 4)
-----------------------------------------------------
``ADOPT-RECOMMENDATION`` only if BOTH:
  (i)  >= 5% of active player-weeks shift by ``|candidate - current| > 1pp``, AND
  (ii) next-game MAE/RMSE improves (player-clustered 95% CI on candidate - current
       excludes 0 in the improving direction, without significant worsening on the
       other metric) OR ties within 0.1pp with verified cleaner partial-game
       behavior,
with zero downstream prop log-loss degradation. When no light downstream prop
log-loss harness exists without a full retrain, ``downstream_prop_logloss`` is
recorded as ``NOT_RUN`` and a passing result is emitted as
``PASS_PENDING_DOWNSTREAM`` (never ``ADOPT-RECOMMENDATION``). Otherwise
``NOT_ADOPTED``.

Adoption, if passed, means default-for-new-models plus a coordinated retrain —
never an in-place swap of existing feature columns or models.

Dependencies: Python stdlib, pandas, pyarrow, numpy (+ requests via
``nfl.data.nflverse`` during live downloads). Offline tests require no network.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]

try:
    from .common_stats import clustered_bootstrap_ci, percentile
except ImportError:  # pragma: no cover - direct script execution
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from common_stats import clustered_bootstrap_ci, percentile  # type: ignore

# Mirror nfl/features/props_features.py constants without mutating or coupling writes.
TEAM_ALIAS = {"OAK": "LV", "SD": "LAC", "STL": "LA"}
SKILL_POS = frozenset({"QB", "RB", "FB", "WR", "TE"})

SHIFT_THRESHOLD = 0.01          # 1 percentage point (1pp) in [0, 1] fraction units
SHIFT_PASS_SHARE = 0.05         # >= 5% of active player-weeks
TIE_TOLERANCE = 0.001           # 0.1 percentage point (0.1pp) in [0, 1] fraction units
PARTIAL_TEAM_SNAP_RATIO = 0.85  # game < 85% of season median team snaps = short/partial team game
MIN_PARTIAL_WINDOWS = 30        # minimum partial windows required to verify the tie branch
WINDOW_SIZE = 5                 # store's l5 convention
DEFAULT_MIN_PERIODS = 2         # active player-week requirement
DEFAULT_N_BOOT = 2000
DEFAULT_SEED = 20261229
ANCHOR_MIN_PCT = 0.5
ANCHOR_MAX_PCT = 1.05

DOWNSTREAM_NOT_RUN_REASON = (
    "No light dev harness exists in this repo that scores NFL prop log-loss from a "
    "feature frame without a full retrain. nfl/models/ablation.py and "
    "nfl/models/walkforward.py require full per-(stat, season) model retraining via "
    "nfl.models.props.train_stat; nfl/props/engine_eval.py replays "
    "ev.daily_projections (empirical_ewm_v1) directly from player_stats and does not "
    "consume snap_pct features; nfl/props/residual.py evaluates "
    "nfl.models.hierarchical_live and requires local BettingPros NFL consensus files "
    "plus a full residual table build."
)

ADOPTION_POLICY_NOTE = (
    "Adoption, if passed, means default-for-new-models plus a coordinated retrain — "
    "never an in-place swap of existing feature columns or models "
    "(nfl/features/props_features.py remains untouched)."
)

PARENT_AUDIT_CITATION = {
    "source": "nfl/features/props_features.py",
    "verified": True,
    "findings": [
        "BASES (lines 106-108) includes tgt_share, ay_share, wopr, snaps, snap_pct.",
        "add_trailing (lines 180-220) computes l3/l5 as unweighted means of previous 3/5 appearances (shift(1), cross-season, missed games skipped); szn and ewm are likewise means of per-game percentages.",
        "_attach_team_missing_shares uses _post_window_mean (lines 702-708), also an unweighted mean of per-game usage shares.",
        "No totals-over-window (sum player snaps / sum team snaps) formulation exists anywhere in nfl/.",
    ],
}


# ---- Helpers ---------------------------------------------------------------------------

def _alias_team(series: pd.Series) -> pd.Series:
    return series.astype(str).replace(TEAM_ALIAS)


def _infer_player_col(df: pd.DataFrame) -> str:
    for col in ("player_id", "pfr_player_id", "gsis_id"):
        if col in df.columns:
            return col
    raise ValueError("snap frame must contain one of: player_id, pfr_player_id, gsis_id")


def _clean_float(val: Any) -> float | None:
    if val is None:
        return None
    f = float(val)
    return f if math.isfinite(f) else None


def _safe_quantiles(vals: Sequence[float]) -> dict[str, float | None]:
    return {
        "p50": _clean_float(percentile(vals, 50.0)),
        "p90": _clean_float(percentile(vals, 90.0)),
        "p99": _clean_float(percentile(vals, 99.0)),
    }


def _order_key(df: pd.DataFrame) -> pd.Series:
    season = pd.to_numeric(df["season"], errors="coerce").fillna(0).astype(np.int64)
    week = pd.to_numeric(df["week"], errors="coerce").fillna(0).astype(np.int64)
    return season * 100 + week


# ---- Data fetch ------------------------------------------------------------------------

def fetch_snap_counts(season: int, cache_path: Path | None = None) -> pd.DataFrame:
    """Download ``snap_counts_{season}.parquet`` via ``nfl.data.nflverse.NflverseClient``."""
    if cache_path is not None and cache_path.exists():
        return pd.read_parquet(cache_path)
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from nfl.config import DATASETS
    from nfl.data.nflverse import NflverseClient

    url = DATASETS["snap_counts"].url(int(season))
    client = NflverseClient()
    data = client.get_bytes(url)
    if data is None:
        raise FileNotFoundError(f"nflverse snap_counts asset not published (404): {url}")
    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_bytes(data)
    return pd.read_parquet(io.BytesIO(data))


# ---- Team-snaps derivation & validation ------------------------------------------------

def derive_team_snaps(
    snaps_df: pd.DataFrame,
    *,
    anchor_min_pct: float = ANCHOR_MIN_PCT,
    anchor_max_pct: float = ANCHOR_MAX_PCT,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Derive per-``(game_id, team)`` offensive snap totals from player snap counts.

    Returns ``(team_snaps_df, validation_summary)``.
    """
    required = {"game_id", "team", "offense_snaps", "offense_pct"}
    missing = required - set(snaps_df.columns)
    if missing:
        raise ValueError(f"snap_counts frame missing required columns: {sorted(missing)}")

    work = snaps_df[["game_id", "team", "offense_snaps", "offense_pct"]].copy()
    work["team"] = _alias_team(work["team"])
    work["offense_snaps"] = pd.to_numeric(work["offense_snaps"], errors="coerce")
    work["offense_pct"] = pd.to_numeric(work["offense_pct"], errors="coerce")

    valid_pos = (
        work["offense_snaps"].notna()
        & work["offense_pct"].notna()
        & np.isfinite(work["offense_snaps"].to_numpy(dtype=float))
        & np.isfinite(work["offense_pct"].to_numpy(dtype=float))
        & (work["offense_snaps"] > 0)
        & (work["offense_pct"] > 0)
        & (work["offense_pct"] <= anchor_max_pct)
    )
    work = work[valid_pos].copy()
    work["est_team_snaps"] = work["offense_snaps"] / work["offense_pct"]
    work["is_primary_anchor"] = work["offense_pct"] >= anchor_min_pct
    work["is_full_snap"] = work["offense_pct"] == 1.0

    rows: list[dict[str, Any]] = []
    exact_diffs: list[float] = []

    for (game_id, team), grp in work.groupby(["game_id", "team"], sort=True):
        prim = grp[grp["is_primary_anchor"]]
        if len(prim) > 0:
            use = prim
            used_fallback = False
        else:
            use = grp
            used_fallback = True

        est = use["est_team_snaps"].to_numpy(dtype=float)
        est_rounded = np.rint(est)
        med_est = float(np.median(est))
        team_snaps = float(max(1.0, round(med_est)))
        est_std = float(np.std(est, ddof=0)) if len(est) > 1 else 0.0
        est_range = float(np.max(est_rounded) - np.min(est_rounded)) if len(est_rounded) > 0 else 0.0
        est_max_dev = float(np.max(np.abs(est - team_snaps))) if len(est) > 0 else 0.0

        full = grp[grp["is_full_snap"]]
        if len(full) > 0:
            full_med = float(np.median(full["offense_snaps"].to_numpy(dtype=float)))
            exact_diffs.append(abs(team_snaps - full_med))

        rows.append(
            {
                "game_id": game_id,
                "team": team,
                "team_snaps": team_snaps,
                "n_anchors": int(len(use)),
                "est_std": est_std,
                "est_range": est_range,
                "est_max_abs_dev": est_max_dev,
                "used_fallback": used_fallback,
            }
        )

    out_cols = [
        "game_id",
        "team",
        "team_snaps",
        "n_anchors",
        "est_std",
        "est_range",
        "est_max_abs_dev",
        "used_fallback",
    ]
    team_snaps_df = pd.DataFrame(rows, columns=out_cols)

    if team_snaps_df.empty:
        summary: dict[str, Any] = {
            "method": (
                f"round(median(offense_snaps / offense_pct)) over players with "
                f"{anchor_min_pct} <= offense_pct <= {anchor_max_pct} and offense_snaps > 0"
            ),
            "n_team_games": 0,
            "fallback_team_games": 0,
        }
        return team_snaps_df, summary

    stds = team_snaps_df["est_std"].tolist()
    ranges = team_snaps_df["est_range"].tolist()
    devs = team_snaps_df["est_max_abs_dev"].tolist()
    anchors = team_snaps_df["n_anchors"].tolist()
    ts_vals = team_snaps_df["team_snaps"].tolist()
    n_tg = len(team_snaps_df)

    summary = {
        "method": (
            f"round(median(offense_snaps / offense_pct)) over players with "
            f"{anchor_min_pct} <= offense_pct <= {anchor_max_pct} and offense_snaps > 0; "
            f"fallback to offense_pct > 0 when no primary anchor exists"
        ),
        "n_team_games": int(n_tg),
        "fallback_team_games": int(team_snaps_df["used_fallback"].sum()),
        "team_snaps_distribution": {
            "min": _clean_float(min(ts_vals)),
            "p10": _clean_float(percentile(ts_vals, 10.0)),
            "p50": _clean_float(percentile(ts_vals, 50.0)),
            "p90": _clean_float(percentile(ts_vals, 90.0)),
            "max": _clean_float(max(ts_vals)),
            "mean": _clean_float(float(np.mean(ts_vals))),
        },
        "n_anchors": {
            "min": int(min(anchors)),
            "p50": _clean_float(percentile(anchors, 50.0)),
            "max": int(max(anchors)),
        },
        "within_team_game_spread": {
            "est_std_median": _clean_float(percentile(stds, 50.0)),
            "est_std_p90": _clean_float(percentile(stds, 90.0)),
            "est_std_max": _clean_float(max(stds)),
            "est_range_median": _clean_float(percentile(ranges, 50.0)),
            "est_range_p90": _clean_float(percentile(ranges, 90.0)),
            "est_range_max": _clean_float(max(ranges)),
            "max_abs_dev_p90": _clean_float(percentile(devs, 90.0)),
            "max_abs_dev_max": _clean_float(max(devs)),
            "share_range_le_2_snaps": _clean_float(sum(r <= 2.0 for r in ranges) / n_tg),
        },
        "full_snap_100pct_crosscheck": {
            "n_team_games_with_100pct_player": int(len(exact_diffs)),
            "share_exact_match": (
                _clean_float(sum(d == 0.0 for d in exact_diffs) / len(exact_diffs))
                if exact_diffs
                else None
            ),
            "share_within_1_snap": (
                _clean_float(sum(d <= 1.0 for d in exact_diffs) / len(exact_diffs))
                if exact_diffs
                else None
            ),
            "max_abs_diff": _clean_float(max(exact_diffs)) if exact_diffs else None,
        },
    }
    return team_snaps_df, summary


# ---- Player-game preparation & window features -----------------------------------------

def prepare_player_games(
    snaps_df: pd.DataFrame,
    team_snaps_df: pd.DataFrame,
    *,
    reg_only: bool = True,
    skill_only: bool = True,
    player_col: str | None = None,
) -> tuple[pd.DataFrame, str]:
    """Filter and sort offensive player-game rows matching ``props_features.py`` conventions."""
    pcol = player_col or _infer_player_col(snaps_df)
    required = {pcol, "game_id", "team", "season", "week", "offense_snaps", "offense_pct"}
    missing = required - set(snaps_df.columns)
    if missing:
        raise ValueError(f"snap_counts frame missing required columns: {sorted(missing)}")

    pg = snaps_df.copy()
    pg["team"] = _alias_team(pg["team"])
    pg["offense_snaps"] = pd.to_numeric(pg["offense_snaps"], errors="coerce")
    pg["offense_pct"] = pd.to_numeric(pg["offense_pct"], errors="coerce")

    if reg_only and "game_type" in pg.columns:
        pg = pg[pg["game_type"] == "REG"]
    # Offensive appearances only (mirrors props_features.py line 365; drops def/ST-only rows).
    pg = pg[pg["offense_snaps"].fillna(0.0) > 0.0]
    if skill_only and "position" in pg.columns:
        pg = pg[pg["position"].isin(SKILL_POS)]

    pg = pg.merge(
        team_snaps_df[["game_id", "team", "team_snaps"]],
        on=["game_id", "team"],
        how="left",
    )
    pg["_ord"] = _order_key(pg)
    # Defensive deduplication per (player, game): keep row with largest offense_snaps.
    pg = pg.sort_values([pcol, "_ord", "game_id", "offense_snaps"], kind="mergesort")
    pg = pg.drop_duplicates([pcol, "game_id"], keep="last")
    pg = pg.sort_values([pcol, "_ord", "game_id"], kind="mergesort").reset_index(drop=True)
    return pg, pcol


def _window_arrays(
    df: pd.DataFrame,
    player_col: str,
    window: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return ``(pct_arr, snaps_arr, team_arr, valid_mask)`` each shaped ``(n, window)``
    holding strictly prior appearances ``shift(1) .. shift(window)`` within ``player_col``.
    """
    g = df.groupby(player_col, sort=False)
    pct_arr = np.column_stack([g["offense_pct"].shift(k).to_numpy(dtype=float) for k in range(1, window + 1)])
    snaps_arr = np.column_stack([g["offense_snaps"].shift(k).to_numpy(dtype=float) for k in range(1, window + 1)])
    team_arr = np.column_stack([g["team_snaps"].shift(k).to_numpy(dtype=float) for k in range(1, window + 1)])
    valid = (
        np.isfinite(pct_arr)
        & np.isfinite(snaps_arr)
        & np.isfinite(team_arr)
        & (team_arr > 0.0)
    )
    return pct_arr, snaps_arr, team_arr, valid


def snap_share_window_total(
    df: pd.DataFrame,
    *,
    player_col: str | None = None,
    window: int = WINDOW_SIZE,
    min_periods: int = DEFAULT_MIN_PERIODS,
) -> pd.Series:
    """Candidate pre-game snap-share feature: totals-over-window.

    Computes ``sum(offense_snaps) / sum(team_snaps)`` over the player's previous
    ``window`` appearances (strictly ``shift(1)``; missed games skipped;
    cross-season allowed), matching ``nfl/features/props_features.py`` ``add_trailing``
    window conventions. Returns ``NaN`` when fewer than ``min_periods`` valid
    appearances exist in the window. Preserves the input index.
    """
    if window < 1:
        raise ValueError(f"window must be >= 1, got {window!r}")
    if min_periods < 1:
        raise ValueError(f"min_periods must be >= 1, got {min_periods!r}")
    pcol = player_col or _infer_player_col(df)
    required = {pcol, "season", "week", "game_id", "offense_snaps", "offense_pct", "team_snaps"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"DataFrame missing required columns: {sorted(missing)}")
    if df.empty:
        return pd.Series(dtype=float, index=df.index, name="snap_share_window_total")

    orig_index = df.index
    work = df[[pcol, "season", "week", "game_id", "offense_snaps", "offense_pct", "team_snaps"]].copy()
    work["_pos"] = np.arange(len(work))
    work["_ord"] = _order_key(work)
    work["offense_snaps"] = pd.to_numeric(work["offense_snaps"], errors="coerce")
    work["offense_pct"] = pd.to_numeric(work["offense_pct"], errors="coerce")
    work["team_snaps"] = pd.to_numeric(work["team_snaps"], errors="coerce")
    work = work.sort_values([pcol, "_ord", "game_id"], kind="mergesort")

    _, snaps_arr, team_arr, valid = _window_arrays(work, pcol, window)
    cnt = np.sum(valid, axis=1)
    num = np.sum(np.where(valid, snaps_arr, 0.0), axis=1)
    den = np.sum(np.where(valid, team_arr, 0.0), axis=1)
    out_vals = np.where((cnt >= min_periods) & (den > 0.0), num / np.where(den > 0.0, den, 1.0), np.nan)

    result = pd.Series(np.nan, index=orig_index, dtype=float, name="snap_share_window_total")
    result.iloc[work["_pos"].to_numpy()] = out_vals
    return result


def snap_pct_l5_mean(
    df: pd.DataFrame,
    *,
    player_col: str | None = None,
    window: int = WINDOW_SIZE,
    min_periods: int = DEFAULT_MIN_PERIODS,
) -> pd.Series:
    """Current store formulation: unweighted mean of ``offense_pct`` over previous ``window`` appearances.

    Matches ``nfl/features/props_features.py`` ``add_trailing(..., stats=("l5",))``
    (evaluated on the identical valid appearance mask as ``snap_share_window_total``).
    Preserves the input index.
    """
    pcol = player_col or _infer_player_col(df)
    if df.empty:
        return pd.Series(dtype=float, index=df.index, name="snap_pct_l5")

    orig_index = df.index
    work = df[[pcol, "season", "week", "game_id", "offense_snaps", "offense_pct", "team_snaps"]].copy()
    work["_pos"] = np.arange(len(work))
    work["_ord"] = _order_key(work)
    work["offense_snaps"] = pd.to_numeric(work["offense_snaps"], errors="coerce")
    work["offense_pct"] = pd.to_numeric(work["offense_pct"], errors="coerce")
    work["team_snaps"] = pd.to_numeric(work["team_snaps"], errors="coerce")
    work = work.sort_values([pcol, "_ord", "game_id"], kind="mergesort")

    pct_arr, _, _, valid = _window_arrays(work, pcol, window)
    cnt = np.sum(valid, axis=1)
    tot = np.sum(np.where(valid, pct_arr, 0.0), axis=1)
    out_vals = np.where(cnt >= min_periods, tot / np.maximum(cnt, 1), np.nan)

    result = pd.Series(np.nan, index=orig_index, dtype=float, name="snap_pct_l5")
    result.iloc[work["_pos"].to_numpy()] = out_vals
    return result


def compute_window_frame(
    pg: pd.DataFrame,
    *,
    player_col: str,
    window: int = WINDOW_SIZE,
    min_periods: int = DEFAULT_MIN_PERIODS,
) -> pd.DataFrame:
    """Attach both formulations, rounding-noise baseline, and drop-min-game leverage stats.

    ``pg`` must be sorted by ``(player_col, _ord, game_id)`` with a unique reset index.
    """
    out = pg.copy()
    pct_arr, snaps_arr, team_arr, valid = _window_arrays(out, player_col, window)

    cnt = np.sum(valid, axis=1)
    ok = cnt >= min_periods

    pct_sum = np.sum(np.where(valid, pct_arr, 0.0), axis=1)
    snaps_sum = np.sum(np.where(valid, snaps_arr, 0.0), axis=1)
    team_sum = np.sum(np.where(valid, team_arr, 0.0), axis=1)

    unr_ratio = np.where(valid, snaps_arr / np.where(valid, team_arr, 1.0), 0.0)
    unr_sum = np.sum(unr_ratio, axis=1)

    safe_cnt = np.maximum(cnt, 1)
    safe_team = np.where(team_sum > 0.0, team_sum, 1.0)

    current = np.where(ok, pct_sum / safe_cnt, np.nan)
    candidate = np.where(ok & (team_sum > 0.0), snaps_sum / safe_team, np.nan)
    unrounded_mean = np.where(ok, unr_sum / safe_cnt, np.nan)

    # Window team-snap extremes and drop-lowest-snap-game leverage (for partial-game check).
    team_for_min = np.where(valid, team_arr, np.inf)
    team_for_max = np.where(valid, team_arr, -np.inf)
    min_win_ts = np.where(ok, np.min(team_for_min, axis=1), np.nan)
    max_win_ts = np.where(ok, np.max(team_for_max, axis=1), np.nan)

    # Break ties toward oldest game (largest shift index k): reverse column order then argmin.
    rev_idx = (window - 1) - np.argmin(team_for_min[:, ::-1], axis=1)
    row_idx = np.arange(len(out))
    drop_pct = pct_arr[row_idx, rev_idx]
    drop_snaps = snaps_arr[row_idx, rev_idx]
    drop_team = team_arr[row_idx, rev_idx]

    ok_drop = ok & (cnt >= 2)
    rem_cnt = np.maximum(cnt - 1, 1)
    rem_team = team_sum - np.where(ok_drop, drop_team, 0.0)
    safe_rem_team = np.where(rem_team > 0.0, rem_team, 1.0)
    curr_drop_min = np.where(ok_drop, (pct_sum - np.where(ok_drop, drop_pct, 0.0)) / rem_cnt, np.nan)
    cand_drop_min = np.where(
        ok_drop & (rem_team > 0.0),
        (snaps_sum - np.where(ok_drop, drop_snaps, 0.0)) / safe_rem_team,
        np.nan,
    )

    out["n_window"] = cnt
    out["current"] = current
    out["candidate"] = candidate
    out["unrounded_mean"] = unrounded_mean
    out["delta"] = candidate - current
    out["abs_delta"] = np.abs(candidate - current)
    out["min_win_team_snaps"] = min_win_ts
    out["max_win_team_snaps"] = max_win_ts
    out["leverage_current"] = np.abs(current - curr_drop_min)
    out["leverage_candidate"] = np.abs(candidate - cand_drop_min)
    out["y_unrounded"] = np.where(
        np.isfinite(out["team_snaps"].to_numpy(dtype=float)) & (out["team_snaps"].to_numpy(dtype=float) > 0.0),
        out["offense_snaps"].to_numpy(dtype=float) / np.where(out["team_snaps"].to_numpy(dtype=float) > 0.0, out["team_snaps"].to_numpy(dtype=float), 1.0),
        np.nan,
    )
    return out


# ---- Step 1: Shift distribution --------------------------------------------------------

def evaluate_shift_distribution(active: pd.DataFrame) -> dict[str, Any]:
    """Summarize ``candidate - current`` shift distribution on active player-weeks."""
    n = int(len(active))
    if n == 0:
        return {
            "n_player_weeks": 0,
            "n_players": 0,
            "n_shifted_gt_1pp": 0,
            "share_shifted_gt_1pp": None,
            "p50_abs_delta": None,
            "p90_abs_delta": None,
            "p99_abs_delta": None,
            "max_abs_delta": None,
            "mean_delta": None,
            "mean_abs_delta": None,
            "rounding_noise_diagnostic": None,
            "by_position": {},
        }

    pcol = _infer_player_col(active)
    deltas = active["delta"].to_numpy(dtype=float)
    abs_deltas = active["abs_delta"].to_numpy(dtype=float)
    shifted = abs_deltas > SHIFT_THRESHOLD

    # Distinguish true denominator-weighting shift from nflverse 2-decimal offense_pct rounding.
    weight_shift = np.abs(active["candidate"].to_numpy(dtype=float) - active["unrounded_mean"].to_numpy(dtype=float))
    round_shift = np.abs(active["unrounded_mean"].to_numpy(dtype=float) - active["current"].to_numpy(dtype=float))

    by_pos: dict[str, Any] = {}
    if "position" in active.columns:
        for pos, grp in active.groupby("position", sort=True):
            ad = grp["abs_delta"].to_numpy(dtype=float)
            by_pos[str(pos)] = {
                "n_player_weeks": int(len(grp)),
                "share_shifted_gt_1pp": _clean_float(float(np.mean(ad > SHIFT_THRESHOLD))),
                "p50_abs_delta": _clean_float(percentile(ad.tolist(), 50.0)),
                "p90_abs_delta": _clean_float(percentile(ad.tolist(), 90.0)),
                "p99_abs_delta": _clean_float(percentile(ad.tolist(), 99.0)),
            }

    return {
        "n_player_weeks": n,
        "n_players": int(active[pcol].nunique()),
        "n_shifted_gt_1pp": int(np.sum(shifted)),
        "share_shifted_gt_1pp": _clean_float(float(np.mean(shifted))),
        "p50_abs_delta": _clean_float(percentile(abs_deltas.tolist(), 50.0)),
        "p90_abs_delta": _clean_float(percentile(abs_deltas.tolist(), 90.0)),
        "p99_abs_delta": _clean_float(percentile(abs_deltas.tolist(), 99.0)),
        "max_abs_delta": _clean_float(float(np.max(abs_deltas))),
        "mean_delta": _clean_float(float(np.mean(deltas))),
        "mean_abs_delta": _clean_float(float(np.mean(abs_deltas))),
        "rounding_noise_diagnostic": {
            "pure_weighting_share_gt_1pp": _clean_float(float(np.mean(weight_shift > SHIFT_THRESHOLD))),
            "pure_weighting_p90_abs_delta": _clean_float(percentile(weight_shift.tolist(), 90.0)),
            "pure_weighting_p99_abs_delta": _clean_float(percentile(weight_shift.tolist(), 99.0)),
            "pure_rounding_share_gt_1pp": _clean_float(float(np.mean(round_shift > SHIFT_THRESHOLD))),
            "pure_rounding_p90_abs_delta": _clean_float(percentile(round_shift.tolist(), 90.0)),
            "pure_rounding_max_abs_delta": _clean_float(float(np.max(round_shift))),
        },
        "by_position": by_pos,
    }


# ---- Step 2: Out-of-sample prediction evaluation & partial-game check -----------------

def _subset_accuracy(
    sub: pd.DataFrame,
    *,
    y_col: str,
    player_col: str,
    n_boot: int,
    seed: int,
) -> dict[str, Any]:
    n = int(len(sub))
    if n == 0:
        return {
            "n_player_weeks": 0,
            "n_players": 0,
            "mae_current": None,
            "mae_candidate": None,
            "mae_diff": None,
            "rmse_current": None,
            "rmse_candidate": None,
            "rmse_diff": None,
            "mse_diff": None,
            "bias_current": None,
            "bias_candidate": None,
            "mae_diff_ci": None,
            "mse_diff_ci": None,
        }

    y = sub[y_col].to_numpy(dtype=float)
    curr = sub["current"].to_numpy(dtype=float)
    cand = sub["candidate"].to_numpy(dtype=float)
    clusters = sub[player_col].tolist()

    err_curr = curr - y
    err_cand = cand - y
    ae_curr = np.abs(err_curr)
    ae_cand = np.abs(err_cand)
    se_curr = err_curr ** 2
    se_cand = err_cand ** 2

    d_ae = (ae_cand - ae_curr).tolist()
    d_se = (se_cand - se_curr).tolist()

    mae_curr = float(np.mean(ae_curr))
    mae_cand = float(np.mean(ae_cand))
    mse_curr = float(np.mean(se_curr))
    mse_cand = float(np.mean(se_cand))
    rmse_curr = math.sqrt(mse_curr)
    rmse_cand = math.sqrt(mse_cand)

    mae_ci = clustered_bootstrap_ci(d_ae, clusters, n_boot=n_boot, alpha=0.05, seed=seed)
    mse_ci = clustered_bootstrap_ci(d_se, clusters, n_boot=n_boot, alpha=0.05, seed=seed + 1)

    return {
        "n_player_weeks": n,
        "n_players": int(sub[player_col].nunique()),
        "mae_current": _clean_float(mae_curr),
        "mae_candidate": _clean_float(mae_cand),
        "mae_diff": _clean_float(mae_cand - mae_curr),
        "rmse_current": _clean_float(rmse_curr),
        "rmse_candidate": _clean_float(rmse_cand),
        "rmse_diff": _clean_float(rmse_cand - rmse_curr),
        "mse_diff": _clean_float(mse_cand - mse_curr),
        "bias_current": _clean_float(float(np.mean(err_curr))),
        "bias_candidate": _clean_float(float(np.mean(err_cand))),
        "mae_diff_ci": mae_ci,
        "mse_diff_ci": mse_ci,
    }


def evaluate_partial_game_check(
    active: pd.DataFrame,
    *,
    team_snaps_median: float,
    player_col: str,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
    min_partial_windows: int = MIN_PARTIAL_WINDOWS,
) -> dict[str, Any]:
    """Check whether totals-over-window exhibits cleaner short/partial team-game behavior.

    Definition:
      A window is flagged as containing a short/partial team game when
      ``min(team_snaps in window) < 0.85 * team_snaps_median``.
      - ``leverage_*`` = ``|pred_all_window - pred_dropping_lowest_snap_game|``.
      - ``verified`` is True iff ``n_partial_windows >= min_partial_windows``,
        ``mean_leverage_candidate < mean_leverage_current``, AND
        ``partial_window_mae_diff <= 0.0``.
    """
    threshold = PARTIAL_TEAM_SNAP_RATIO * float(team_snaps_median)
    n_all = int(len(active))
    if n_all == 0 or not math.isfinite(threshold):
        return {
            "definition": (
                f"Active windows containing >= 1 game with team_snaps < "
                f"{PARTIAL_TEAM_SNAP_RATIO:.2f} * season median team_snaps"
            ),
            "partial_team_snap_threshold": _clean_float(threshold),
            "n_partial_windows": 0,
            "share_partial_windows": None,
            "mean_leverage_current": None,
            "mean_leverage_candidate": None,
            "leverage_reduction": None,
            "partial_window_mae_current": None,
            "partial_window_mae_candidate": None,
            "partial_window_mae_diff": None,
            "partial_window_mae_diff_ci": None,
            "min_partial_windows": int(min_partial_windows),
            "verified": False,
            "analytic_note": (
                "Totals-over-window addresses unequal team-game denominators (short/partial "
                "team games vs long/OT games). It does NOT downweight player early injury "
                "exits occurring inside normal-length team games."
            ),
        }

    mask = active["min_win_team_snaps"] < threshold
    part = active[mask]
    n_part = int(len(part))

    if n_part == 0:
        return {
            "definition": (
                f"Active windows containing >= 1 game with team_snaps < "
                f"{PARTIAL_TEAM_SNAP_RATIO:.2f} * season median team_snaps"
            ),
            "partial_team_snap_threshold": _clean_float(threshold),
            "n_partial_windows": 0,
            "share_partial_windows": 0.0,
            "mean_leverage_current": None,
            "mean_leverage_candidate": None,
            "leverage_reduction": None,
            "partial_window_mae_current": None,
            "partial_window_mae_candidate": None,
            "partial_window_mae_diff": None,
            "partial_window_mae_diff_ci": None,
            "min_partial_windows": int(min_partial_windows),
            "verified": False,
            "analytic_note": (
                "Totals-over-window addresses unequal team-game denominators (short/partial "
                "team games vs long/OT games). It does NOT downweight player early injury "
                "exits occurring inside normal-length team games."
            ),
        }

    lev_curr = float(part["leverage_current"].mean())
    lev_cand = float(part["leverage_candidate"].mean())
    y = part["offense_pct"].to_numpy(dtype=float)
    ae_curr = np.abs(part["current"].to_numpy(dtype=float) - y)
    ae_cand = np.abs(part["candidate"].to_numpy(dtype=float) - y)
    mae_curr = float(np.mean(ae_curr))
    mae_cand = float(np.mean(ae_cand))
    mae_diff = mae_cand - mae_curr
    mae_ci = clustered_bootstrap_ci(
        (ae_cand - ae_curr).tolist(),
        part[player_col].tolist(),
        n_boot=n_boot,
        alpha=0.05,
        seed=seed + 10,
    )

    verified = bool(
        (n_part >= min_partial_windows)
        and (lev_cand < lev_curr)
        and (mae_diff <= 0.0)
    )
    return {
        "definition": (
            f"Active windows containing >= 1 game with team_snaps < "
            f"{PARTIAL_TEAM_SNAP_RATIO:.2f} * season median team_snaps"
        ),
        "partial_team_snap_threshold": _clean_float(threshold),
        "n_partial_windows": n_part,
        "share_partial_windows": _clean_float(n_part / n_all),
        "mean_leverage_current": _clean_float(lev_curr),
        "mean_leverage_candidate": _clean_float(lev_cand),
        "leverage_reduction": _clean_float(lev_curr - lev_cand),
        "partial_window_mae_current": _clean_float(mae_curr),
        "partial_window_mae_candidate": _clean_float(mae_cand),
        "partial_window_mae_diff": _clean_float(mae_diff),
        "partial_window_mae_diff_ci": mae_ci,
        "min_partial_windows": int(min_partial_windows),
        "verified": verified,
        "analytic_note": (
            "Totals-over-window addresses unequal team-game denominators (short/partial "
            "team games vs long/OT games). It does NOT downweight player early injury "
            "exits occurring inside normal-length team games."
        ),
    }


def evaluate_prediction_accuracy(
    active: pd.DataFrame,
    *,
    player_col: str,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Evaluate strictly pre-game next-game snap-share predictions (overall & affected)."""
    affected = active[active["abs_delta"] > SHIFT_THRESHOLD]
    overall = _subset_accuracy(active, y_col="offense_pct", player_col=player_col, n_boot=n_boot, seed=seed)
    affected_metrics = _subset_accuracy(
        affected, y_col="offense_pct", player_col=player_col, n_boot=n_boot, seed=seed + 2
    )
    unrounded_sens = _subset_accuracy(
        active[active["y_unrounded"].notna()],
        y_col="y_unrounded",
        player_col=player_col,
        n_boot=n_boot,
        seed=seed + 4,
    )
    return {
        "target": "offense_pct (next game, strictly pre-game window ending prior game)",
        "diff_sign_convention": "candidate - current (negative = candidate better)",
        "overall": overall,
        "affected_gt_1pp": affected_metrics,
        "sensitivity_unrounded_target": unrounded_sens,
    }


# ---- Verdict ---------------------------------------------------------------------------

def determine_verdict(
    step1: dict[str, Any],
    step2: dict[str, Any],
    partial_check: dict[str, Any],
    downstream: dict[str, Any],
) -> dict[str, Any]:
    """Apply the exact Neon ruling (Dec 29, 2026, Question 4) pass bar."""
    shift_share = step1.get("share_shifted_gt_1pp")
    shift_pass = bool(shift_share is not None and shift_share >= SHIFT_PASS_SHARE)

    overall = step2.get("overall") or {}
    mae_diff = overall.get("mae_diff")
    rmse_diff = overall.get("rmse_diff")
    mae_ci = overall.get("mae_diff_ci") or {}
    mse_ci = overall.get("mse_diff_ci") or {}

    mae_ci_high = mae_ci.get("ci_high")
    mae_ci_low = mae_ci.get("ci_low")
    mse_ci_high = mse_ci.get("ci_high")
    mse_ci_low = mse_ci.get("ci_low")

    mae_improved = mae_ci_high is not None and mae_ci_high < 0.0
    mae_worsened = mae_ci_low is not None and mae_ci_low > 0.0
    rmse_improved = mse_ci_high is not None and mse_ci_high < 0.0
    rmse_worsened = mse_ci_low is not None and mse_ci_low > 0.0

    improved = bool((mae_improved or rmse_improved) and not (mae_worsened or rmse_worsened))
    tied_within_tol = bool(
        (not improved)
        and (not mae_worsened)
        and (not rmse_worsened)
        and mae_diff is not None
        and rmse_diff is not None
        and abs(mae_diff) <= TIE_TOLERANCE
        and abs(rmse_diff) <= TIE_TOLERANCE
    )
    partial_verified = bool(partial_check.get("verified", False))
    tie_branch_pass = bool(tied_within_tol and partial_verified)
    accuracy_pass = bool(improved or tie_branch_pass)

    if improved:
        accuracy_branch = "IMPROVED_CI_EXCLUDES_ZERO"
    elif tie_branch_pass:
        accuracy_branch = "TIE_WITHIN_0_1PP_PARTIAL_GAME_VERIFIED"
    elif tied_within_tol and not partial_verified:
        accuracy_branch = "TIE_WITHIN_0_1PP_PARTIAL_GAME_NOT_VERIFIED"
    elif mae_worsened or rmse_worsened:
        accuracy_branch = "WORSENED_CI_EXCLUDES_ZERO"
    else:
        accuracy_branch = "INCONCLUSIVE_NO_IMPROVEMENT"

    ds_status = str(downstream.get("status", "NOT_RUN"))
    if shift_pass and accuracy_pass:
        if ds_status == "NOT_RUN":
            verdict = "PASS_PENDING_DOWNSTREAM"
            adopt_recommendation = False
            reason = (
                "Both shift materiality (>=5% >1pp) and accuracy/tie gates passed, "
                "but downstream_prop_logloss is NOT_RUN (no light dev harness without "
                "retrain). Verdict is PASS_PENDING_DOWNSTREAM pending a downstream "
                "retrain evaluation."
            )
        elif ds_status == "PASS":
            verdict = "ADOPT-RECOMMENDATION"
            adopt_recommendation = True
            reason = (
                "Shift materiality (>=5% >1pp), accuracy/tie gate, and downstream "
                "prop log-loss non-degradation all passed."
            )
        else:
            verdict = "NOT_ADOPTED"
            adopt_recommendation = False
            reason = f"Downstream prop log-loss check did not pass (status={ds_status})."
    else:
        verdict = "NOT_ADOPTED"
        adopt_recommendation = False
        fails = []
        if not shift_pass:
            fails.append(f"shift gate failed ({shift_share} < {SHIFT_PASS_SHARE})")
        if not accuracy_pass:
            fails.append(f"accuracy gate failed ({accuracy_branch})")
        reason = "; ".join(fails)

    return {
        "verdict": verdict,
        "adopt_recommendation": adopt_recommendation,
        "reason": reason,
        "gates": {
            "shift_gt_1pp_share": _clean_float(shift_share),
            "shift_pass_threshold": SHIFT_PASS_SHARE,
            "shift_pass": shift_pass,
            "accuracy_branch": accuracy_branch,
            "mae_improved_ci_excludes_zero": mae_improved,
            "rmse_improved_ci_excludes_zero": rmse_improved,
            "tied_within_0_1pp": tied_within_tol,
            "partial_game_verified": partial_verified,
            "accuracy_pass": accuracy_pass,
            "downstream_status": ds_status,
        },
        "adoption_policy": ADOPTION_POLICY_NOTE,
    }


# ---- Orchestration ---------------------------------------------------------------------

def run_analysis(
    snaps_df: pd.DataFrame,
    *,
    emit_seasons: Iterable[int] = (2025,),
    history_seasons: Sequence[int] = (),
    reg_only: bool = True,
    skill_only: bool = True,
    window: int = WINDOW_SIZE,
    min_periods: int = DEFAULT_MIN_PERIODS,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
    min_partial_windows: int = MIN_PARTIAL_WINDOWS,
    downstream_prop_logloss: dict[str, Any] | None = None,
    include_all_offense_sensitivity: bool = True,
) -> dict[str, Any]:
    """Pure end-to-end B-V1 analysis over a ``snap_counts`` frame (no I/O)."""
    emit = sorted({int(s) for s in emit_seasons})
    team_snaps_df, ts_validation = derive_team_snaps(snaps_df)
    ts_median = (
        float(ts_validation["team_snaps_distribution"]["p50"])
        if ts_validation.get("team_snaps_distribution")
        else float("nan")
    )

    pg, pcol = prepare_player_games(
        snaps_df,
        team_snaps_df,
        reg_only=reg_only,
        skill_only=skill_only,
    )
    win = compute_window_frame(pg, player_col=pcol, window=window, min_periods=min_periods)

    emit_mask = win["season"].astype(int).isin(emit)
    active_mask = (
        emit_mask
        & win["current"].notna()
        & win["candidate"].notna()
        & np.isfinite(win["offense_pct"].to_numpy(dtype=float))
    )
    active = win[active_mask].copy()

    step1 = evaluate_shift_distribution(active)
    step2 = evaluate_prediction_accuracy(active, player_col=pcol, n_boot=n_boot, seed=seed)
    partial_check = evaluate_partial_game_check(
        active,
        team_snaps_median=ts_median,
        player_col=pcol,
        n_boot=n_boot,
        seed=seed,
        min_partial_windows=min_partial_windows,
    )
    downstream = downstream_prop_logloss or {
        "status": "NOT_RUN",
        "reason": DOWNSTREAM_NOT_RUN_REASON,
    }
    verdict = determine_verdict(step1, step2, partial_check, downstream)

    sensitivity: dict[str, Any] = {}
    if include_all_offense_sensitivity and skill_only and "position" in snaps_df.columns:
        pg_all, pcol_all = prepare_player_games(
            snaps_df,
            team_snaps_df,
            reg_only=reg_only,
            skill_only=False,
        )
        win_all = compute_window_frame(pg_all, player_col=pcol_all, window=window, min_periods=min_periods)
        active_all = win_all[
            win_all["season"].astype(int).isin(emit)
            & win_all["current"].notna()
            & win_all["candidate"].notna()
            & np.isfinite(win_all["offense_pct"].to_numpy(dtype=float))
        ].copy()
        sensitivity["all_offense_positions"] = {
            "step1_shift_distribution": evaluate_shift_distribution(active_all),
            "step2_overall": _subset_accuracy(
                active_all,
                y_col="offense_pct",
                player_col=pcol_all,
                n_boot=n_boot,
                seed=seed + 100,
            ),
        }

    return {
        "spec": "B-V1 (SGPLab sweep borrow, amended by Neon ruling 2026-12-29 Q4)",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "config": {
            "emit_seasons": emit,
            "history_seasons_loaded": list(history_seasons),
            "reg_only": bool(reg_only),
            "population": "SKILL_POS (QB/RB/FB/WR/TE), offense_snaps > 0" if skill_only else "all offensive positions, offense_snaps > 0",
            "player_id_col": pcol,
            "window_games": int(window),
            "min_prior_appearances": int(min_periods),
            "shift_threshold_pp": 1.0,
            "n_boot": int(n_boot),
            "seed": int(seed),
            "note_cross_season": (
                "Cross-season windowing is enabled in code; with history_seasons_loaded=[] "
                "only 2025 appearances enter the window."
            ),
        },
        "parent_audit_verification": PARENT_AUDIT_CITATION,
        "team_snaps_derivation": ts_validation,
        "step1_shift_distribution": step1,
        "step2_evaluation": step2,
        "partial_game_check": partial_check,
        "downstream_prop_logloss": downstream,
        "verdict": verdict,
        "sensitivity": sensitivity,
    }


def _format_summary(result: dict[str, Any]) -> str:
    s1 = result["step1_shift_distribution"]
    ov = result["step2_evaluation"]["overall"]
    af = result["step2_evaluation"]["affected_gt_1pp"]
    pg = result["partial_game_check"]
    v = result["verdict"]
    ts = result["team_snaps_derivation"]

    def _pct(x: float | None) -> str:
        return "n/a" if x is None else f"{100.0 * x:.2f}%"

    def _pp(x: float | None) -> str:
        return "n/a" if x is None else f"{100.0 * x:+.3f}pp"

    def _app(x: float | None) -> str:
        return "n/a" if x is None else f"{100.0 * x:.3f}pp"

    mae_ci = ov.get("mae_diff_ci") or {}
    lines = [
        "B-V1: NFL snap-share totals-over-window vs average-of-percentages",
        f"Team-snaps derivation: {ts['n_team_games']} team-games (fallback={ts['fallback_team_games']})",
        f"Step 1 (active player-weeks n={s1['n_player_weeks']}, players={s1['n_players']}):",
        f"  |delta| > 1pp: {s1['n_shifted_gt_1pp']} ({_pct(s1['share_shifted_gt_1pp'])})",
        f"  |delta| p50/p90/p99: {_app(s1['p50_abs_delta'])} / {_app(s1['p90_abs_delta'])} / {_app(s1['p99_abs_delta'])}",
        "Step 2 (next-game offense_pct prediction, candidate - current):",
        f"  Overall MAE: current={_app(ov['mae_current'])} cand={_app(ov['mae_candidate'])} diff={_pp(ov['mae_diff'])} "
        f"(95% CI [{_pp(mae_ci.get('ci_low'))}, {_pp(mae_ci.get('ci_high'))}])",
        f"  Overall RMSE: current={_app(ov['rmse_current'])} cand={_app(ov['rmse_candidate'])} diff={_pp(ov['rmse_diff'])}",
        f"  Affected (>1pp, n={af['n_player_weeks']}): MAE diff={_pp(af['mae_diff'])}, RMSE diff={_pp(af['rmse_diff'])}",
        f"Partial-game check: n={pg['n_partial_windows']} verified={pg['verified']} "
        f"(lev curr={_app(pg['mean_leverage_current'])} cand={_app(pg['mean_leverage_candidate'])})",
        f"Downstream prop log-loss: {result['downstream_prop_logloss']['status']}",
        f"VERDICT: {v['verdict']} ({v['reason']})",
        f"Policy: {v['adoption_policy']}",
    ]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="B-V1 NFL snap-share totals-over-window audit")
    parser.add_argument("--out", required=True, help="Output directory (writes b_v1_result.json)")
    parser.add_argument("--season", type=int, default=2025, help="Target NFL season (default: 2025)")
    parser.add_argument(
        "--history-seasons",
        type=int,
        default=0,
        help="Optional number of prior seasons to fetch for cross-season week-1 carry-in (default: 0)",
    )
    parser.add_argument(
        "--input",
        default=None,
        help="Optional local snap_counts parquet file (skips nflverse download)",
    )
    parser.add_argument(
        "--positions",
        choices=("skill", "all"),
        default="skill",
        help="Primary population: skill (QB/RB/FB/WR/TE, matching props_features.py) or all offense",
    )
    parser.add_argument("--min-window-games", type=int, default=DEFAULT_MIN_PERIODS)
    parser.add_argument("--n-boot", type=int, default=DEFAULT_N_BOOT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args(argv)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    history: list[int] = []
    if args.input:
        snaps_df = pd.read_parquet(args.input)
        if "season" in snaps_df.columns:
            history = sorted({int(s) for s in snaps_df["season"].dropna().unique() if int(s) < args.season})
    else:
        frames = []
        for s in range(args.season - args.history_seasons, args.season + 1):
            cache = out_dir / f"snap_counts_{s}.parquet"
            frames.append(fetch_snap_counts(s, cache_path=cache))
            if s < args.season:
                history.append(s)
        snaps_df = pd.concat(frames, ignore_index=True)

    result = run_analysis(
        snaps_df,
        emit_seasons=(args.season,),
        history_seasons=history,
        skill_only=(args.positions == "skill"),
        min_periods=args.min_window_games,
        n_boot=args.n_boot,
        seed=args.seed,
    )

    out_json = out_dir / "b_v1_result.json"
    out_json.write_text(json.dumps(result, indent=2) + "\n")
    print(_format_summary(result))
    print(f"Wrote {out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
