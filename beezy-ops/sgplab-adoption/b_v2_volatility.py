"""B-V2: NFL Volatility Normalization Persistence Test (amended, preregistered).

Preregistered stat-family list (LOCKED before any run; M = 8, NFL ONLY)
-----------------------------------------------------------------------
  1. pass_yds       -> BP nfl/props/passing-yards        (CORE) | nflverse: passing_yards
  2. rush_yds       -> BP nfl/props/rushing-yards        (CORE) | nflverse: rushing_yards
  3. rec_yds        -> BP nfl/props/receiving-yards      (CORE) | nflverse: receiving_yards
  4. receptions     -> BP nfl/props/receptions           (CORE) | nflverse: receptions
  5. pass_attempts  -> BP nfl/props/passing-attempts     (CORE) | nflverse: attempts
  6. completions    -> BP nfl/props/passing-completions  (CORE) | nflverse: completions
  7. rush_attempts  -> BP nfl/props/rushing-attempts     (CORE) | nflverse: carries
  8. targets        -> BP nfl/props/targets              (ABSENT from manifest v1) | nflverse: targets

Note on targets: verified 2026-12-29 against ``beezy-ops/bettingpros-library-v1/manifest.json``
and ``mlb_core/odds/bettingpros_props.py:SPORTS["NFL"]`` — no ``nfl/props/targets`` series
exists in BettingPros library v1. It remains locked in the preregistered M = 8 list and is
reported as ``UNGRADED_NO_BP_SERIES`` without fabricating lines.

Scope
-----
NFL ONLY. Do not extrapolate any verdict to NBA, MLB, NHL, or other sports.
  - Season 1 (split-half test): 2024 NFL regular season, weeks 1-9 vs 10-18
    (BettingPros load window: 2024-09-01..2025-01-15).
  - Season 2 (replication, only for families passing Season 1): 2025 NFL regular season,
    weeks 1-9 vs 10-18 (BettingPros load window: 2025-09-01..2026-01-15).

Parent audit citation (Neon ruling, Dec 29, 2026, Question 4)
-------------------------------------------------------------
NO per-player volatility feature exists in the current NFL feature store
(``nfl/features/props_features.py`` contains zero volatility/std/dispersion columns).
The only dispersion machinery in ``nfl/`` is a global per-family dispersion parameter
(NegBin / hurdle-gamma / normal) in ``nfl/models/props.py`` (``fit_negbin_alpha``,
``fit_hgamma``, ``fit_normal``, ``fit_dispersion``). Therefore the ruling's "paired
superiority over the current volatility feature" clause is recorded ``NOT_APPLICABLE``.
The absolute persistence bars below bind in full.

SGPLab formulation (exact)
--------------------------
For each matched player-game with a posted closing main line (median across books on
``is_main`` rows, excluding ``open`` and ``consensus`` pseudo-books, per-book median
after latest ``updated`` per book/side so two-sided books do not double-weight):
  - ``residual_pg = actual_pg - line_pg``
  - Split chronologically by regular-season week: Half 1 = weeks 1-9, Half 2 = weeks 10-18.
  - Qualifying players: ``>= 6`` played games in EACH half.
  - Within each half-season and stat family (over qualifying players, so a 1-game player
    cannot produce ``swing = 0`` and shrink ``expected_swing``):
      (a) Remove player lean: ``lean_p = mean(residual_pg)`` over player p's games in
          that half; ``swing_pg = residual_pg - lean_p``.
      (b) Volume normalization: bin player-games by ``line`` deciles (``pd.qcut`` with
          ``q=10, duplicates="drop"``) within the family-half;
          ``expected_swing(bin) = mean(|swing|)`` in the bin;
          ``normalized_pg = swing_pg / expected_swing(bin)``.
      (c) Player volatility for the half: ``V_p = mean(|normalized_pg|)`` over p's games
          in that half.
  - Persistence: correlate ``V_p(half1)`` vs ``V_p(half2)`` across qualifying players
    (``>= 40`` qualifying players required to grade a family).

Bars & Holm-Bonferroni construction
-----------------------------------
  - Season 1 pass requires:
      * ``n_qualifying_players >= 40``
      * BOTH Spearman (primary) AND Pearson split-half correlations ``> 0.20``
      * Bootstrap 95% lower bound ``> 0.10`` after Holm-Bonferroni across M = 8
        preregistered families (alpha = 0.05).
  - Bootstrap & one-sided p-value construction:
      Paired player resampling (``n_boot = 2000``, deterministic seed). For each metric
      (Spearman primary, Pearson secondary), test ``H0: rho <= 0.10`` vs ``H1: rho > 0.10``
      via the Phipson-Smyth finite-sample one-sided bootstrap p-value:
          ``p_raw = (1 + count(rho_boot <= 0.10)) / (1 + n_boot_valid)``
      Note the duality: ``p_raw <= 0.05`` aligns with the one-sided 95% bootstrap lower
      bound (5th percentile) exceeding ``0.10``. We also report the two-sided 95% CI
      (2.5th and 97.5th percentiles) for transparency.
      Holm-Bonferroni is applied via ``common_stats.holm_bonferroni``:
        * Primary (conservative, locked): M = 8 preregistered denominator (any
          unavailable/ungraded family receives an internal sentinel p = 1.0 when calling
          ``common_stats.holm_bonferroni`` so the step-down multiplier for graded families
          never drops below the preregistered M = 8; the unavailable family's own stored
          ``p_raw`` / ``p_adj`` stay ``None``).
        * Diagnostic: ``m_tested`` (only families with valid non-None p-values).
  - Any family passing Season 1 is tagged ``CANDIDATE_PERSISTENT`` and replicated on
    Season 2 (2025) requiring ``n >= 40``, Spearman ``> 0.20``, Pearson ``> 0.20``, and
    one-sided 95% bootstrap LB ``> 0.10`` before it may enter the feature store.

Dependencies: stdlib, numpy, pandas, pyarrow (+ google-cloud-storage via
bettingpros-library-v1/reader.py and requests via nfl/data/nflverse.py during real runs).
Offline unit tests require no network or GCS access.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import re
import sys
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import numpy as np
import pandas as pd

try:
    from .common_stats import holm_bonferroni
except ImportError:  # pragma: no cover - direct script execution
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from common_stats import holm_bonferroni  # type: ignore

# ---- Paths & constants -----------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[2]
BEEZY_ROOT = Path.home() / "workspace" / "beezy"
DEFAULT_BP_READER_DIR = BEEZY_ROOT / "bettingpros-library-v1"

NFLVERSE_SCHEDULES_URL = (
    "https://github.com/nflverse/nflverse-data/releases/download/"
    "schedules/games.parquet"
)

SEASON1_YEAR = 2024
SEASON1_START = "2024-09-01"
SEASON1_END = "2025-01-15"

SEASON2_YEAR = 2025
SEASON2_START = "2025-09-01"
SEASON2_END = "2026-01-15"

HALF1_WEEKS = (1, 9)
HALF2_WEEKS = (10, 18)
MIN_GAMES_PER_HALF = 6
MIN_QUALIFYING_PLAYERS = 40
DEFAULT_N_BINS = 10

CORR_POINT_THRESHOLD = 0.20
CORR_LB_THRESHOLD = 0.10
HOLM_ALPHA = 0.05
JOIN_RISK_MISS_RATE_THRESHOLD = 0.10

BOOTSTRAP_REPS = 2000
BOOTSTRAP_SEED = 20261229

SCOPE_LABEL = "NFL only"
PARENT_AUDIT_NOTE = (
    "NO per-player volatility feature exists in the current NFL feature store "
    "(nfl/features/props_features.py). The only dispersion machinery is a global "
    "per-family NegBin/hgamma/normal parameter in nfl/models/props.py "
    "(fit_negbin_alpha, fit_hgamma, fit_normal, fit_dispersion). Therefore the "
    "Neon ruling (2026-12-29, Question 4) 'paired superiority over the current "
    "volatility feature' clause is NOT_APPLICABLE. Absolute persistence bars bind in full."
)
PAIRED_SUPERIORITY_CLAUSE = "NOT_APPLICABLE"
PRIOR_NOTE = (
    "SGPLab prior: passing-yards volatility does not persist at all; most families "
    "are expected to fail. Failures are reported plainly."
)
TEAM_VOLATILITY_STANDING_RULE = (
    "No new team-level big-cover/big-miss volatility feature outside NBA totals may "
    "enter the feature store unless it independently clears this same two-season "
    "split-half persistence bar."
)


@dataclass(frozen=True)
class FamilySpec:
    family_id: str
    bp_series: str
    actual_cols: tuple[str, ...]
    manifest_note: str | None = None


# Locked preregistered list (M = 8, NFL ONLY).
PREREGISTERED_FAMILIES: tuple[FamilySpec, ...] = (
    FamilySpec("pass_yds", "nfl/props/passing-yards", ("passing_yards",)),
    FamilySpec("rush_yds", "nfl/props/rushing-yards", ("rushing_yards",)),
    FamilySpec("rec_yds", "nfl/props/receiving-yards", ("receiving_yards",)),
    FamilySpec("receptions", "nfl/props/receptions", ("receptions",)),
    FamilySpec(
        "pass_attempts",
        "nfl/props/passing-attempts",
        ("attempts", "passing_attempts"),
    ),
    FamilySpec("completions", "nfl/props/passing-completions", ("completions",)),
    FamilySpec(
        "rush_attempts",
        "nfl/props/rushing-attempts",
        ("carries", "rushing_attempts"),
    ),
    FamilySpec(
        "targets",
        "nfl/props/targets",
        ("targets",),
        manifest_note=(
            "Absent from beezy-ops/bettingpros-library-v1/manifest.json and "
            "mlb_core/odds/bettingpros_props.py:SPORTS['NFL'] (verified 2026-12-29)."
        ),
    ),
)

M_PREREGISTERED = len(PREREGISTERED_FAMILIES)
assert M_PREREGISTERED == 8

_NAME_SUFFIXES = frozenset({"jr", "sr", "ii", "iii", "iv", "v"})
_NFL_TEAM_ALIASES: dict[str, str] = {
    "JAX": "JAC",
    "LA": "LAR",
    "OAK": "LV",
    "SD": "LAC",
    "STL": "LAR",
    "SL": "LAR",
    "LVR": "LV",
    "ARZ": "ARI",
    "WSH": "WAS",
    "BLT": "BAL",
    "CLV": "CLE",
    "HST": "HOU",
    "GNB": "GB",
    "KAN": "KC",
    "NWE": "NE",
    "NOR": "NO",
    "SFO": "SF",
    "TAM": "TB",
}


def nflverse_player_stats_url(season: int) -> str:
    return (
        "https://github.com/nflverse/nflverse-data/releases/download/"
        f"stats_player/stats_player_week_{int(season)}.parquet"
    )


# ---- Normalization helpers -------------------------------------------------------------

def normalize_player_name(name: Any) -> str:
    """Accent-fold, lowercase, strip punctuation and generational suffixes."""
    if name is None or (isinstance(name, float) and math.isnan(name)):
        return ""
    text = str(name).strip()
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower()
    text = re.sub(r"[.'’`]", "", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    tokens = text.split()
    while tokens and tokens[-1] in _NAME_SUFFIXES:
        tokens.pop()
    return " ".join(tokens)


def normalize_nfl_team(code: Any) -> str:
    if code is None or (isinstance(code, float) and math.isnan(code)):
        return ""
    c = str(code).strip().upper()
    if not c:
        return ""
    return _NFL_TEAM_ALIASES.get(c, c)


def _to_bool_true_mask(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series.fillna(False)
    return series.astype(str).str.strip().str.lower().isin({"true", "1", "yes", "t"})


def _filter_bp_books(df: pd.DataFrame) -> pd.DataFrame:
    """Drop opening snapshots and Consensus pseudo-book rows when columns exist."""
    out = df
    if "is_open" in out.columns:
        out = out[~_to_bool_true_mask(out["is_open"])]
    if "book_kind" in out.columns:
        bk = out["book_kind"].astype(str).str.strip().str.lower()
        out = out[~bk.isin({"open", "consensus"})]
    if "book" in out.columns:
        bn = out["book"].astype(str).str.strip().str.lower()
        out = out[bn != "consensus"]
    return out


def _resolve_bp_date_col(df: pd.DataFrame) -> pd.Series:
    if "date" in df.columns:
        return df["date"].astype(str).str[:10]
    if "scheduled" in df.columns:
        ts = pd.to_datetime(df["scheduled"], utc=True, errors="coerce")
        return ts.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    raise ValueError("BettingPros frame missing both 'date' and 'scheduled' columns")


def aggregate_bp_closing_main_lines(df: pd.DataFrame) -> pd.DataFrame:
    """Collapse BettingPros NFL prop panel rows to one closing main line per player-game.

    Rules:
      - Keep ``is_main == True`` rows only.
      - Exclude ``is_open`` and ``consensus`` pseudo-books.
      - When ``updated`` exists, keep the latest quote per ``(event, player, book, side)``.
      - Take per-book median first (so two-sided books do not double-weight), then
        take the median across books.
    """
    cols = [
        "game_date",
        "event_id",
        "player_norm",
        "player_raw",
        "team_norm",
        "away_norm",
        "home_norm",
        "line",
        "n_books",
    ]
    if df is None or df.empty:
        return pd.DataFrame(columns=cols)

    work = df.copy()
    if "is_main" not in work.columns:
        raise ValueError("BettingPros prop frame missing 'is_main' column")
    work = work[_to_bool_true_mask(work["is_main"])].copy()
    work = _filter_bp_books(work)
    work["line_num"] = pd.to_numeric(work["line"], errors="coerce")
    work = work[work["line_num"].notna() & np.isfinite(work["line_num"])].copy()
    if work.empty:
        return pd.DataFrame(columns=cols)

    work["game_date"] = _resolve_bp_date_col(work)
    work["player_raw"] = work["player"].astype(str)
    work["player_norm"] = work["player"].map(normalize_player_name)
    work = work[work["player_norm"] != ""].copy()
    if work.empty:
        return pd.DataFrame(columns=cols)

    work["team_norm"] = work["team"].map(normalize_nfl_team) if "team" in work.columns else ""
    work["away_norm"] = work["away"].map(normalize_nfl_team) if "away" in work.columns else ""
    work["home_norm"] = work["home"].map(normalize_nfl_team) if "home" in work.columns else ""
    work["event_key"] = (
        work["event_id"].astype(str)
        if "event_id" in work.columns
        else work["game_date"] + ":" + work["away_norm"] + "@" + work["home_norm"]
    )
    work["book_key"] = (
        work["book"].astype(str).str.strip().str.lower()
        if "book" in work.columns
        else (
            work["book_id"].astype(str)
            if "book_id" in work.columns
            else np.arange(len(work)).astype(str)
        )
    )
    work["side_key"] = (
        work["side"].astype(str).str.strip().str.lower() if "side" in work.columns else ""
    )

    if "updated" in work.columns:
        work["_ts_updated"] = pd.to_datetime(
            work["updated"], utc=True, errors="coerce", format="mixed"
        )
        work = (
            work.sort_values("_ts_updated", kind="mergesort", na_position="first")
            .drop_duplicates(
                subset=["game_date", "event_key", "player_norm", "book_key", "side_key"],
                keep="last",
            )
            .copy()
        )

    per_book = (
        work.groupby(["game_date", "event_key", "player_norm", "book_key"], as_index=False)
        .agg(
            book_line=("line_num", "median"),
            player_raw=("player_raw", "first"),
            team_norm=("team_norm", "first"),
            away_norm=("away_norm", "first"),
            home_norm=("home_norm", "first"),
        )
    )
    agg = (
        per_book.groupby(["game_date", "event_key", "player_norm"], as_index=False)
        .agg(
            line=("book_line", "median"),
            n_books=("book_key", "nunique"),
            player_raw=("player_raw", "first"),
            team_norm=("team_norm", "first"),
            away_norm=("away_norm", "first"),
            home_norm=("home_norm", "first"),
        )
        .rename(columns={"event_key": "event_id"})
    )
    return agg[cols]


def resolve_actual_column(df: pd.DataFrame, candidates: Sequence[str]) -> str:
    for col in candidates:
        if col in df.columns:
            return col
    raise KeyError(
        f"None of actual columns {list(candidates)!r} found in actuals frame "
        f"(available sample: {list(df.columns)[:20]!r})"
    )


def join_lines_to_actuals(
    lines: pd.DataFrame,
    actuals: pd.DataFrame,
    *,
    actual_col: str,
    use_event_pair_fallback: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Join BP closing main lines to nflverse actuals on ``(game_date, team_norm, player_norm)``.

    Because BP's ``team`` column holds the player's *current* team rather than his
    game-date team, misses are rescued via a unique ``(game_date, player_norm)`` match
    whose ``actual.team_norm`` lies in BP's ``{away_norm, home_norm}``.
    Returns ``player_key`` = nflverse ``player_id`` (``gsis_id``) when present, else
    ``player_norm``, so mid-season trades stay attached to one player.
    """
    n_candidates = int(len(lines))
    empty_stats = {
        "candidate_player_games": n_candidates,
        "matched_exact_team": 0,
        "matched_event_pair_fallback": 0,
        "matched_total": 0,
        "strict_team_misses": n_candidates,
        "join_misses": n_candidates,
        "miss_rate": None if n_candidates == 0 else 1.0,
        "join_risk": False if n_candidates == 0 else True,
    }
    if n_candidates == 0 or actuals is None or actuals.empty:
        return pd.DataFrame(), empty_stats

    act = actuals.copy()
    if "player_key" not in act.columns:
        if "player_id" in act.columns:
            act["player_key"] = act["player_id"].astype(str)
        else:
            act["player_key"] = act["player_norm"].astype(str)
    act["actual"] = pd.to_numeric(act[actual_col], errors="coerce")
    act = act[act["actual"].notna() & np.isfinite(act["actual"])].copy()
    keep_cols = ["game_date", "team_norm", "player_norm", "game_id", "week", "player_key", "actual"]
    act = act[keep_cols].drop_duplicates(
        subset=["game_date", "team_norm", "player_norm"], keep="first"
    )

    cand = lines.reset_index(drop=True).copy()
    cand["_cand_idx"] = cand.index

    exact = cand.merge(
        act,
        on=["game_date", "team_norm", "player_norm"],
        how="left",
        suffixes=("", "_act"),
    )
    matched_exact_mask = exact["game_id"].notna()
    matched_exact = exact[matched_exact_mask].copy()
    matched_exact["_match_kind"] = "exact_team"
    n_exact = int(len(matched_exact))
    strict_misses = n_candidates - n_exact

    unmatched_idx = exact.loc[~matched_exact_mask, "_cand_idx"].tolist()
    fallback_parts: list[pd.DataFrame] = []
    if (
        use_event_pair_fallback
        and unmatched_idx
        and {"away_norm", "home_norm"}.issubset(cand.columns)
    ):
        rem = cand[cand["_cand_idx"].isin(unmatched_idx)].copy()
        act_dp = act.rename(columns={"team_norm": "_act_team_norm"})
        trial = rem.merge(
            act_dp, on=["game_date", "player_norm"], how="inner", suffixes=("", "_act")
        )
        if not trial.empty:
            in_event = (
                (trial["_act_team_norm"] == trial["away_norm"])
                | (trial["_act_team_norm"] == trial["home_norm"])
            )
            trial = trial[in_event].copy()
            if not trial.empty:
                sizes = trial.groupby("_cand_idx")["_cand_idx"].transform("size")
                trial = trial[sizes == 1].copy()
                if not trial.empty:
                    trial["team_norm"] = trial["_act_team_norm"]
                    trial = trial.drop(columns=["_act_team_norm"])
                    trial["_match_kind"] = "event_pair_fallback"
                    fallback_parts.append(trial)

    if fallback_parts:
        fb = pd.concat(fallback_parts, ignore_index=True)
        n_fb = int(len(fb))
        matched = pd.concat([matched_exact, fb], ignore_index=True)
    else:
        n_fb = 0
        matched = matched_exact

    n_matched = int(len(matched))
    join_misses = n_candidates - n_matched
    miss_rate = join_misses / n_candidates if n_candidates > 0 else None
    stats = {
        "candidate_player_games": n_candidates,
        "matched_exact_team": n_exact,
        "matched_event_pair_fallback": n_fb,
        "matched_total": n_matched,
        "strict_team_misses": strict_misses,
        "join_misses": join_misses,
        "miss_rate": round(miss_rate, 6) if miss_rate is not None else None,
        "join_risk": bool(miss_rate is not None and miss_rate > JOIN_RISK_MISS_RATE_THRESHOLD),
    }
    if not matched.empty:
        matched = matched.drop(columns=["_cand_idx"], errors="ignore").reset_index(drop=True)
    return matched, stats


# ---- SGPLab volatility normalization (pure, testable) ----------------------------------

def assign_half(
    weeks: pd.Series,
    *,
    half1_weeks: tuple[int, int] = HALF1_WEEKS,
    half2_weeks: tuple[int, int] = HALF2_WEEKS,
) -> pd.Series:
    """Map integer regular-season week to half label ``1``, ``2``, or ``NaN``."""
    w = pd.to_numeric(weeks, errors="coerce")
    out = pd.Series(np.nan, index=weeks.index, dtype=float)
    out[(w >= half1_weeks[0]) & (w <= half1_weeks[1])] = 1.0
    out[(w >= half2_weeks[0]) & (w <= half2_weeks[1])] = 2.0
    return out


def compute_half_volatility(
    half_df: pd.DataFrame,
    *,
    n_bins: int = DEFAULT_N_BINS,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Apply SGPLab lean removal + line-level bin normalization within one family-half.

    Expects columns ``player_key``, ``line``, ``actual`` (caller filters to qualifying
    players for the half so ``lean_p`` is never fit on sparse 1-game players).

    Returns ``(player_vol_df, diagnostics)`` where ``player_vol_df`` has columns
    ``player_key``, ``n_games``, ``lean_p``, ``mean_abs_swing``, ``v_p``, ``n_valid_norm``.
    """
    if half_df is None or half_df.empty:
        empty = pd.DataFrame(
            columns=["player_key", "n_games", "lean_p", "mean_abs_swing", "v_p", "n_valid_norm"]
        )
        return empty, {"n_rows": 0, "n_bins_used": 0, "bins": [], "n_zero_expected_swing_rows": 0}

    df = half_df[["player_key", "line", "actual"]].copy()
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["actual"] = pd.to_numeric(df["actual"], errors="coerce")
    df = df[
        df["line"].notna()
        & np.isfinite(df["line"])
        & df["actual"].notna()
        & np.isfinite(df["actual"])
    ].copy()
    if df.empty:
        empty = pd.DataFrame(
            columns=["player_key", "n_games", "lean_p", "mean_abs_swing", "v_p", "n_valid_norm"]
        )
        return empty, {"n_rows": 0, "n_bins_used": 0, "bins": [], "n_zero_expected_swing_rows": 0}

    # Step (a): residual and per-player lean removal within the half.
    df["residual"] = df["actual"] - df["line"]
    df["lean_p"] = df.groupby("player_key")["residual"].transform("mean")
    df["swing"] = df["residual"] - df["lean_p"]
    df["abs_swing"] = df["swing"].abs()

    # Step (b): volume normalization by line-level deciles within the family-half.
    n_unique_lines = int(df["line"].nunique())
    if n_unique_lines <= 1 or n_bins <= 1:
        df["line_bin"] = pd.Series("all", index=df.index, dtype=str)
    else:
        q = min(int(n_bins), n_unique_lines)
        try:
            binned = pd.qcut(df["line"], q=q, duplicates="drop")
            df["line_bin"] = binned.astype(str)
        except ValueError:
            df["line_bin"] = pd.Series("all", index=df.index, dtype=str)

    bin_stats = (
        df.groupby("line_bin", sort=False, observed=True)
        .agg(
            n_games=("abs_swing", "size"),
            line_min=("line", "min"),
            line_max=("line", "max"),
            expected_swing=("abs_swing", "mean"),
        )
        .reset_index()
        .sort_values(["line_min", "line_max"], kind="mergesort")
        .reset_index(drop=True)
    )
    df = df.merge(
        bin_stats[["line_bin", "expected_swing"]], on="line_bin", how="left"
    )
    zero_mask = (df["expected_swing"].isna()) | (df["expected_swing"] <= 0.0)
    n_zero_rows = int(zero_mask.sum())
    df["normalized"] = np.where(zero_mask, np.nan, df["swing"] / df["expected_swing"])
    df["abs_normalized"] = df["normalized"].abs()

    # Player volatility for the half: V_p = mean |normalized_pg|.
    player_vol = (
        df.groupby("player_key", as_index=False)
        .agg(
            n_games=("residual", "size"),
            lean_p=("lean_p", "first"),
            mean_abs_swing=("abs_swing", "mean"),
            v_p=("abs_normalized", "mean"),
            n_valid_norm=("abs_normalized", lambda s: int(s.notna().sum())),
        )
        .sort_values("player_key", kind="mergesort")
        .reset_index(drop=True)
    )

    bins_out = [
        {
            "bin": str(r.line_bin),
            "n_games": int(r.n_games),
            "line_min": round(float(r.line_min), 4),
            "line_max": round(float(r.line_max), 4),
            "expected_swing": round(float(r.expected_swing), 6),
        }
        for r in bin_stats.itertuples(index=False)
    ]
    diag = {
        "n_rows": int(len(df)),
        "n_players": int(len(player_vol)),
        "n_bins_requested": int(n_bins),
        "n_bins_used": int(len(bins_out)),
        "bin_method": "pd.qcut deciles of closing main line within qualifying family-half (duplicates='drop')",
        "n_zero_expected_swing_rows": n_zero_rows,
        "bins": bins_out,
    }
    return player_vol, diag


def build_split_half_table(
    matched_df: pd.DataFrame,
    *,
    half1_weeks: tuple[int, int] = HALF1_WEEKS,
    half2_weeks: tuple[int, int] = HALF2_WEEKS,
    min_games_per_half: int = MIN_GAMES_PER_HALF,
    n_bins: int = DEFAULT_N_BINS,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Compute paired ``(V_p_h1, V_p_h2)`` for players with ``>= min_games_per_half`` in EACH half."""
    empty_paired = pd.DataFrame(
        columns=["player_key", "n_games_h1", "n_games_h2", "lean_h1", "lean_h2", "v_h1", "v_h2"]
    )
    if matched_df is None or matched_df.empty:
        return empty_paired, {
            "n_matched_rows_in_reg_weeks": 0,
            "n_rows_deduped": 0,
            "n_players_any_half": 0,
            "n_players_qualifying_pre_norm": 0,
            "n_qualifying_players": 0,
            "half1": {"n_rows": 0, "n_bins_used": 0, "bins": []},
            "half2": {"n_rows": 0, "n_bins_used": 0, "bins": []},
        }

    df = matched_df.copy()
    if "player_key" not in df.columns:
        df["player_key"] = (
            df["player_id"].astype(str)
            if "player_id" in df.columns
            else df["player_norm"].astype(str)
        )
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["actual"] = pd.to_numeric(df["actual"], errors="coerce")
    df["week"] = pd.to_numeric(df["week"], errors="coerce")
    df["half"] = assign_half(df["week"], half1_weeks=half1_weeks, half2_weeks=half2_weeks)
    df = df[
        df["half"].notna()
        & df["line"].notna()
        & np.isfinite(df["line"])
        & df["actual"].notna()
        & np.isfinite(df["actual"])
    ].copy()

    # Deduplicate to one row per (player_key, game_id) when game_id exists.
    before_dedup = int(len(df))
    if "game_id" in df.columns:
        df = df.drop_duplicates(subset=["player_key", "game_id"], keep="first").copy()
    n_deduped = before_dedup - int(len(df))

    n_rows_reg = int(len(df))
    n_players_any = int(df["player_key"].nunique()) if n_rows_reg else 0
    if n_rows_reg == 0:
        return empty_paired, {
            "n_matched_rows_in_reg_weeks": 0,
            "n_rows_deduped": n_deduped,
            "n_players_any_half": 0,
            "n_players_qualifying_pre_norm": 0,
            "n_qualifying_players": 0,
            "half1": {"n_rows": 0, "n_bins_used": 0, "bins": []},
            "half2": {"n_rows": 0, "n_bins_used": 0, "bins": []},
        }

    counts = (
        df.groupby(["player_key", "half"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=[1.0, 2.0], fill_value=0)
    )
    qual_keys = set(
        counts[(counts[1.0] >= int(min_games_per_half)) & (counts[2.0] >= int(min_games_per_half))].index
    )
    n_qual_pre = len(qual_keys)

    if n_qual_pre == 0:
        return empty_paired, {
            "n_matched_rows_in_reg_weeks": n_rows_reg,
            "n_rows_deduped": n_deduped,
            "n_players_any_half": n_players_any,
            "n_players_qualifying_pre_norm": 0,
            "n_qualifying_players": 0,
            "half1": {"n_rows": 0, "n_bins_used": 0, "bins": []},
            "half2": {"n_rows": 0, "n_bins_used": 0, "bins": []},
        }

    qdf = df[df["player_key"].isin(qual_keys)].copy()
    h1_vol, h1_diag = compute_half_volatility(qdf[qdf["half"] == 1.0], n_bins=n_bins)
    h2_vol, h2_diag = compute_half_volatility(qdf[qdf["half"] == 2.0], n_bins=n_bins)

    paired = (
        h1_vol.rename(
            columns={
                "n_games": "n_games_h1",
                "lean_p": "lean_h1",
                "mean_abs_swing": "mean_abs_swing_h1",
                "v_p": "v_h1",
                "n_valid_norm": "n_valid_norm_h1",
            }
        )
        .merge(
            h2_vol.rename(
                columns={
                    "n_games": "n_games_h2",
                    "lean_p": "lean_h2",
                    "mean_abs_swing": "mean_abs_swing_h2",
                    "v_p": "v_h2",
                    "n_valid_norm": "n_valid_norm_h2",
                }
            ),
            on="player_key",
            how="inner",
        )
    )
    paired = paired[
        paired["v_h1"].notna()
        & np.isfinite(paired["v_h1"])
        & paired["v_h2"].notna()
        & np.isfinite(paired["v_h2"])
    ].sort_values("player_key", kind="mergesort").reset_index(drop=True)

    diag = {
        "n_matched_rows_in_reg_weeks": n_rows_reg,
        "n_rows_deduped": n_deduped,
        "n_players_any_half": n_players_any,
        "n_players_qualifying_pre_norm": n_qual_pre,
        "n_qualifying_players": int(len(paired)),
        "half1_weeks": list(half1_weeks),
        "half2_weeks": list(half2_weeks),
        "min_games_per_half": int(min_games_per_half),
        "half1": h1_diag,
        "half2": h2_diag,
    }
    return paired, diag


# ---- Correlation & bootstrap helpers (numpy/pandas only; matches scipy.stats.spearmanr) ----

def _average_ranks(arr: np.ndarray) -> np.ndarray:
    """Average-tie ranks matching ``scipy.stats.rankdata(..., method='average')``."""
    return pd.Series(arr, dtype=float).rank(method="average").to_numpy(dtype=float)


def pearson_corr(x: Sequence[float], y: Sequence[float]) -> float | None:
    xa = np.asarray(x, dtype=float)
    ya = np.asarray(y, dtype=float)
    mask = np.isfinite(xa) & np.isfinite(ya)
    xa, ya = xa[mask], ya[mask]
    if xa.size < 2:
        return None
    xc = xa - xa.mean()
    yc = ya - ya.mean()
    denom = float(np.sqrt(np.dot(xc, xc) * np.dot(yc, yc)))
    if denom <= 0.0:
        return None
    return float(np.clip(np.dot(xc, yc) / denom, -1.0, 1.0))


def spearman_corr(x: Sequence[float], y: Sequence[float]) -> float | None:
    """Spearman rank correlation via average ranks + Pearson (identical to scipy)."""
    xa = np.asarray(x, dtype=float)
    ya = np.asarray(y, dtype=float)
    mask = np.isfinite(xa) & np.isfinite(ya)
    xa, ya = xa[mask], ya[mask]
    if xa.size < 2:
        return None
    return pearson_corr(_average_ranks(xa), _average_ranks(ya))


def paired_correlation_bootstrap(
    x: Sequence[float],
    y: Sequence[float],
    *,
    lb_null: float = CORR_LB_THRESHOLD,
    n_boot: int = BOOTSTRAP_REPS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Paired-player nonparametric bootstrap for Pearson and Spearman split-half correlations.

    Computes:
      - Point estimates ``spearman``, ``pearson``.
      - Two-sided 95% percentile CIs (2.5%, 97.5%).
      - One-sided 95% percentile lower bound (5.0%) — aligned with testing
        ``H0: rho <= lb_null`` vs ``H1: rho > lb_null`` at alpha = 0.05.
      - Phipson-Smyth finite-sample one-sided bootstrap p-value:
        ``p_raw = (1 + count(rho_boot <= lb_null)) / (1 + n_boot_valid)``.
    """
    xa = np.asarray(x, dtype=float)
    ya = np.asarray(y, dtype=float)
    mask = np.isfinite(xa) & np.isfinite(ya)
    xa, ya = xa[mask], ya[mask]
    n = int(xa.size)

    def _empty_metric() -> dict[str, Any]:
        return {
            "point": None,
            "lb_95_one_sided": None,
            "ci_low_95_two_sided": None,
            "ci_high_95_two_sided": None,
            "p_raw_gt_lb": None,
            "n_boot_valid": 0,
            "n_boot_degenerate": 0,
        }

    if n < 3:
        return {
            "n": n,
            "n_boot": int(n_boot),
            "seed": int(seed),
            "lb_null": float(lb_null),
            "method": "paired_player_bootstrap_percentile",
            "spearman": _empty_metric(),
            "pearson": _empty_metric(),
        }

    p_point = pearson_corr(xa, ya)
    s_point = spearman_corr(xa, ya)

    rng = np.random.default_rng(int(seed))
    p_boots = np.empty(n_boot, dtype=float)
    s_boots = np.empty(n_boot, dtype=float)
    p_boots.fill(np.nan)
    s_boots.fill(np.nan)

    for b in range(n_boot):
        idx = rng.integers(0, n, size=n)
        xb = xa[idx]
        yb = ya[idx]
        pc = pearson_corr(xb, yb)
        if pc is not None:
            p_boots[b] = pc
            # Re-rank inside the bootstrap resample (exact Spearman bootstrap).
            sc = pearson_corr(_average_ranks(xb), _average_ranks(yb))
            if sc is not None:
                s_boots[b] = sc

    def _summarize(point: float | None, boots: np.ndarray) -> dict[str, Any]:
        valid = boots[np.isfinite(boots)]
        nv = int(valid.size)
        nd = int(n_boot - nv)
        if nv == 0 or point is None:
            return {
                "point": round(point, 6) if point is not None else None,
                "lb_95_one_sided": None,
                "ci_low_95_two_sided": None,
                "ci_high_95_two_sided": None,
                "p_raw_gt_lb": None,
                "n_boot_valid": nv,
                "n_boot_degenerate": nd,
            }
        # Phipson-Smyth finite-sample one-sided p-value for H0: rho <= lb_null.
        n_le = int(np.sum(valid <= lb_null))
        p_raw = (1.0 + n_le) / (1.0 + nv)
        return {
            "point": round(float(point), 6),
            "lb_95_one_sided": round(float(np.percentile(valid, 5.0)), 6),
            "ci_low_95_two_sided": round(float(np.percentile(valid, 2.5)), 6),
            "ci_high_95_two_sided": round(float(np.percentile(valid, 97.5)), 6),
            "p_raw_gt_lb": round(float(p_raw), 6),
            "n_boot_valid": nv,
            "n_boot_degenerate": nd,
        }

    return {
        "n": n,
        "n_boot": int(n_boot),
        "seed": int(seed),
        "lb_null": float(lb_null),
        "method": "paired_player_bootstrap_percentile",
        "spearman": _summarize(s_point, s_boots),
        "pearson": _summarize(p_point, p_boots),
    }


def _apply_holm_with_preregistered_m(
    p_map: Mapping[str, float | None],
    *,
    m_preregistered: int = M_PREREGISTERED,
    alpha: float = HOLM_ALPHA,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Run ``common_stats.holm_bonferroni`` both on tested families and fixed ``M``.

    For the fixed-``M`` call, each missing/ungraded family is passed as an internal
    sentinel ``p = 1.0`` so ``common_stats.holm_bonferroni`` applies the full
    preregistered step-down multiplier ``M - rank + 1`` without altering smaller
    p-values' ranking. The returned ``holm_m_prereg`` dict resets ungraded families
    back to ``p_raw=None, p_adj=None, reject=False, rank=None``.
    """
    tested_only = holm_bonferroni(dict(p_map), alpha=alpha)

    sentinel_map: dict[str, float] = {}
    missing_keys: set[str] = set()
    for k, v in p_map.items():
        if v is None or not math.isfinite(float(v)):
            sentinel_map[k] = 1.0
            missing_keys.add(k)
        else:
            sentinel_map[k] = float(v)
    # Pad if caller passes fewer than m_preregistered entries (e.g. unit tests).
    pad_idx = 0
    while len(sentinel_map) < m_preregistered:
        pad_key = f"__pad_{pad_idx}__"
        sentinel_map[pad_key] = 1.0
        pad_idx += 1

    raw_m = holm_bonferroni(sentinel_map, alpha=alpha)
    fixed_m: dict[str, dict[str, Any]] = {}
    for k in p_map.keys():
        if k in missing_keys:
            fixed_m[k] = {"p_raw": None, "p_adj": None, "reject": False, "rank": None}
        else:
            fixed_m[k] = raw_m[k]
    return tested_only, fixed_m


# ---- Verdict evaluation ----------------------------------------------------------------

def _evaluate_season1_family(
    spec: FamilySpec,
    bp_df: pd.DataFrame | None,
    actuals_df: pd.DataFrame | None,
    *,
    bp_status: str = "OK",
    min_games_per_half: int = MIN_GAMES_PER_HALF,
    min_players: int = MIN_QUALIFYING_PLAYERS,
    n_bins: int = DEFAULT_N_BINS,
    n_boot: int = BOOTSTRAP_REPS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    base: dict[str, Any] = {
        "family_id": spec.family_id,
        "bp_series": spec.bp_series,
        "actual_cols": list(spec.actual_cols),
        "manifest_note": spec.manifest_note,
        "bp_load_status": bp_status,
        "status": None,
        "n_qualifying_players": 0,
        "join_stats": None,
        "split_half_diag": None,
        "stats": None,
        "spearman": None,
        "pearson": None,
        "spearman_lb_95_one_sided": None,
        "pearson_lb_95_one_sided": None,
        "spearman_ci_95_two_sided": None,
        "pearson_ci_95_two_sided": None,
        "spearman_p_raw": None,
        "pearson_p_raw": None,
        "holm_m_prereg": None,
        "holm_m_tested": None,
        "season1_checks": None,
        "season1_verdict": None,
        "season1_tag": None,
    }

    if bp_status != "OK" or bp_df is None or bp_df.empty:
        tag = "UNGRADED_NO_BP_SERIES" if bp_status != "OK" else "UNGRADED_NO_DATA"
        base["status"] = tag
        base["season1_verdict"] = tag
        base["season1_tag"] = tag
        return base

    if actuals_df is None or actuals_df.empty:
        base["status"] = "UNGRADED_NO_ACTUALS"
        base["season1_verdict"] = "UNGRADED_NO_ACTUALS"
        base["season1_tag"] = "UNGRADED_NO_ACTUALS"
        return base

    lines = aggregate_bp_closing_main_lines(bp_df)
    actual_col = resolve_actual_column(actuals_df, spec.actual_cols)
    matched, join_stats = join_lines_to_actuals(lines, actuals_df, actual_col=actual_col)
    paired, split_diag = build_split_half_table(
        matched,
        min_games_per_half=min_games_per_half,
        n_bins=n_bins,
    )
    n_qual = int(len(paired))
    base["n_qualifying_players"] = n_qual
    base["join_stats"] = join_stats
    base["split_half_diag"] = split_diag

    if n_qual < int(min_players):
        base["status"] = "UNGRADED_UNDER_40"
        base["season1_verdict"] = "UNGRADED_UNDER_40"
        base["season1_tag"] = "UNGRADED_UNDER_40"
        return base

    boot = paired_correlation_bootstrap(
        paired["v_h1"].to_numpy(dtype=float),
        paired["v_h2"].to_numpy(dtype=float),
        lb_null=CORR_LB_THRESHOLD,
        n_boot=n_boot,
        seed=seed,
    )
    sp = boot["spearman"]
    pe = boot["pearson"]
    base["status"] = "GRADED"
    base["stats"] = boot
    base["spearman"] = sp["point"]
    base["pearson"] = pe["point"]
    base["spearman_lb_95_one_sided"] = sp["lb_95_one_sided"]
    base["pearson_lb_95_one_sided"] = pe["lb_95_one_sided"]
    base["spearman_ci_95_two_sided"] = [sp["ci_low_95_two_sided"], sp["ci_high_95_two_sided"]]
    base["pearson_ci_95_two_sided"] = [pe["ci_low_95_two_sided"], pe["ci_high_95_two_sided"]]
    base["spearman_p_raw"] = sp["p_raw_gt_lb"]
    base["pearson_p_raw"] = pe["p_raw_gt_lb"]
    return base


def _evaluate_season2_replication(
    spec: FamilySpec,
    bp_df: pd.DataFrame | None,
    actuals_df: pd.DataFrame | None,
    *,
    bp_status: str = "OK",
    min_games_per_half: int = MIN_GAMES_PER_HALF,
    min_players: int = MIN_QUALIFYING_PLAYERS,
    n_bins: int = DEFAULT_N_BINS,
    n_boot: int = BOOTSTRAP_REPS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    if bp_status != "OK" or bp_df is None or bp_df.empty:
        return {"status": "UNGRADED_NO_DATA", "bp_load_status": bp_status, "pass": False}
    if actuals_df is None or actuals_df.empty:
        return {"status": "UNGRADED_NO_ACTUALS", "bp_load_status": bp_status, "pass": False}

    lines = aggregate_bp_closing_main_lines(bp_df)
    actual_col = resolve_actual_column(actuals_df, spec.actual_cols)
    matched, join_stats = join_lines_to_actuals(lines, actuals_df, actual_col=actual_col)
    paired, split_diag = build_split_half_table(
        matched,
        min_games_per_half=min_games_per_half,
        n_bins=n_bins,
    )
    n_qual = int(len(paired))
    if n_qual < int(min_players):
        return {
            "status": "UNGRADED_UNDER_40",
            "bp_load_status": bp_status,
            "n_qualifying_players": n_qual,
            "join_stats": join_stats,
            "split_half_diag": split_diag,
            "pass": False,
        }

    boot = paired_correlation_bootstrap(
        paired["v_h1"].to_numpy(dtype=float),
        paired["v_h2"].to_numpy(dtype=float),
        lb_null=CORR_LB_THRESHOLD,
        n_boot=n_boot,
        seed=seed,
    )
    sp = boot["spearman"]
    pe = boot["pearson"]
    checks = {
        "n_ge_min": n_qual >= int(min_players),
        "spearman_gt_0_20": sp["point"] is not None and sp["point"] > CORR_POINT_THRESHOLD,
        "pearson_gt_0_20": pe["point"] is not None and pe["point"] > CORR_POINT_THRESHOLD,
        "spearman_lb95_gt_0_10": (
            sp["lb_95_one_sided"] is not None and sp["lb_95_one_sided"] > CORR_LB_THRESHOLD
        ),
        "pearson_lb95_gt_0_10": (
            pe["lb_95_one_sided"] is not None and pe["lb_95_one_sided"] > CORR_LB_THRESHOLD
        ),
        "spearman_ci95_twosided_gt_0_10": (
            sp["ci_low_95_two_sided"] is not None and sp["ci_low_95_two_sided"] > CORR_LB_THRESHOLD
        ),
        "pearson_ci95_twosided_gt_0_10": (
            pe["ci_low_95_two_sided"] is not None and pe["ci_low_95_two_sided"] > CORR_LB_THRESHOLD
        ),
    }
    passed = bool(
        checks["n_ge_min"]
        and checks["spearman_gt_0_20"]
        and checks["pearson_gt_0_20"]
        and checks["spearman_lb95_gt_0_10"]
        and checks["pearson_lb95_gt_0_10"]
    )
    return {
        "status": "PASS" if passed else "FAIL",
        "pass": passed,
        "bp_load_status": bp_status,
        "n_qualifying_players": n_qual,
        "spearman": sp["point"],
        "pearson": pe["point"],
        "spearman_lb_95_one_sided": sp["lb_95_one_sided"],
        "pearson_lb_95_one_sided": pe["lb_95_one_sided"],
        "spearman_ci_95_two_sided": [sp["ci_low_95_two_sided"], sp["ci_high_95_two_sided"]],
        "pearson_ci_95_two_sided": [pe["ci_low_95_two_sided"], pe["ci_high_95_two_sided"]],
        "spearman_p_raw": sp["p_raw_gt_lb"],
        "pearson_p_raw": pe["p_raw_gt_lb"],
        "checks": checks,
        "join_stats": join_stats,
        "split_half_diag": split_diag,
        "stats": boot,
    }


def apply_season1_holm_and_verdicts(
    season1_rows: list[dict[str, Any]],
    *,
    m_preregistered: int = M_PREREGISTERED,
    alpha: float = HOLM_ALPHA,
    min_players: int = MIN_QUALIFYING_PLAYERS,
) -> dict[str, Any]:
    """Apply Holm-Bonferroni across families and assign Season 1 verdicts/tags."""
    sp_p_map = {r["family_id"]: r["spearman_p_raw"] for r in season1_rows}
    pe_p_map = {r["family_id"]: r["pearson_p_raw"] for r in season1_rows}

    sp_tested, sp_m8 = _apply_holm_with_preregistered_m(
        sp_p_map, m_preregistered=m_preregistered, alpha=alpha
    )
    pe_tested, pe_m8 = _apply_holm_with_preregistered_m(
        pe_p_map, m_preregistered=m_preregistered, alpha=alpha
    )

    n_tested = sum(1 for v in sp_p_map.values() if v is not None)
    for r in season1_rows:
        fid = r["family_id"]
        if r["status"] != "GRADED":
            r["holm_m_prereg"] = {"spearman": sp_m8[fid], "pearson": pe_m8[fid]}
            r["holm_m_tested"] = {"spearman": sp_tested[fid], "pearson": pe_tested[fid]}
            continue

        r["holm_m_prereg"] = {"spearman": sp_m8[fid], "pearson": pe_m8[fid]}
        r["holm_m_tested"] = {"spearman": sp_tested[fid], "pearson": pe_tested[fid]}

        sp_val = r["spearman"]
        pe_val = r["pearson"]
        sp_lb = r["spearman_lb_95_one_sided"]
        pe_lb = r["pearson_lb_95_one_sided"]
        checks = {
            "n_ge_min": r["n_qualifying_players"] >= int(min_players),
            "spearman_gt_0_20": sp_val is not None and sp_val > CORR_POINT_THRESHOLD,
            "pearson_gt_0_20": pe_val is not None and pe_val > CORR_POINT_THRESHOLD,
            "spearman_raw_lb95_gt_0_10": sp_lb is not None and sp_lb > CORR_LB_THRESHOLD,
            "pearson_raw_lb95_gt_0_10": pe_lb is not None and pe_lb > CORR_LB_THRESHOLD,
            "spearman_holm_m_prereg_reject": bool(sp_m8[fid]["reject"]),
            "pearson_holm_m_prereg_reject": bool(pe_m8[fid]["reject"]),
            "spearman_holm_m_tested_reject": bool(sp_tested[fid]["reject"]),
            "pearson_holm_m_tested_reject": bool(pe_tested[fid]["reject"]),
        }
        passed = bool(
            checks["spearman_gt_0_20"]
            and checks["pearson_gt_0_20"]
            and checks["spearman_raw_lb95_gt_0_10"]
            and checks["pearson_raw_lb95_gt_0_10"]
            and checks["spearman_holm_m_prereg_reject"]
            and checks["pearson_holm_m_prereg_reject"]
        )
        r["season1_checks"] = checks
        r["season1_verdict"] = "PASS" if passed else "FAIL"
        r["season1_tag"] = "CANDIDATE_PERSISTENT" if passed else "FAIL"

    return {
        "m_preregistered": int(m_preregistered),
        "m_tested": int(n_tested),
        "alpha": float(alpha),
        "method": (
            "common_stats.holm_bonferroni on Phipson-Smyth one-sided bootstrap p-values "
            "for H0: rho <= 0.10 vs H1: rho > 0.10; primary bar uses fixed M=8 denominator "
            "(internal sentinel p=1.0 for ungraded/absent families, stored as None)."
        ),
        "spearman_m_prereg": sp_m8,
        "pearson_m_prereg": pe_m8,
        "spearman_m_tested": sp_tested,
        "pearson_m_tested": pe_tested,
    }


def assign_final_tag(
    season1_tag: str,
    season2_result: Mapping[str, Any] | None,
) -> str:
    if season1_tag != "CANDIDATE_PERSISTENT":
        return season1_tag
    if season2_result is None:
        return "CANDIDATE_PERSISTENT"
    s2_status = str(season2_result.get("status") or "")
    if s2_status == "PASS":
        return "REPLICATED_ELIGIBLE_FOR_STORE"
    if s2_status == "FAIL":
        return "CANDIDATE_PERSISTENT_S2_FAIL"
    if s2_status == "UNGRADED_UNDER_40":
        return "CANDIDATE_PERSISTENT_S2_UNDER_40"
    if s2_status in {"NOT_RUN_SKIPPED"}:
        return "CANDIDATE_PERSISTENT"
    return "CANDIDATE_PERSISTENT_S2_NO_DATA"


# ---- Real data loaders -----------------------------------------------------------------

def load_nfl_actuals(
    season: int,
    start_date: str,
    end_date: str,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load nflverse ``stats_player_week_{season}`` + ``schedules`` via ``nfl.data.nflverse``."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from nfl.data.nflverse import NflverseClient

    ps_url = nflverse_player_stats_url(season)
    client = NflverseClient()
    ps_bytes = client.get_bytes(ps_url)
    if ps_bytes is None:
        raise RuntimeError(f"nflverse player_stats asset not found: {ps_url}")
    sched_bytes = client.get_bytes(NFLVERSE_SCHEDULES_URL)
    if sched_bytes is None:
        raise RuntimeError(f"nflverse schedules asset not found: {NFLVERSE_SCHEDULES_URL}")

    ps = pd.read_parquet(io.BytesIO(ps_bytes))
    sched = pd.read_parquet(io.BytesIO(sched_bytes))

    name_col = "player_display_name" if "player_display_name" in ps.columns else "player_name"
    ps_s = ps[ps["season"] == int(season)].copy()
    if "season_type" in ps_s.columns:
        ps_s = ps_s[ps_s["season_type"].astype(str).str.upper() == "REG"].copy()
    null_id_rows = int(ps_s["player_id"].isna().sum()) if "player_id" in ps_s.columns else 0
    if "player_id" in ps_s.columns:
        ps_s = ps_s[ps_s["player_id"].notna()].copy()

    sc_s = sched[sched["season"] == int(season)].copy()
    if "game_type" in sc_s.columns:
        sc_s = sc_s[sc_s["game_type"].astype(str).str.upper() == "REG"].copy()
    sc_s["game_date"] = sc_s["gameday"].astype(str).str[:10]
    home_map = sc_s[["season", "week", "home_team", "game_date", "game_id"]].rename(
        columns={"home_team": "team_raw"}
    )
    away_map = sc_s[["season", "week", "away_team", "game_date", "game_id"]].rename(
        columns={"away_team": "team_raw"}
    )
    team_sched = pd.concat([home_map, away_map], ignore_index=True)
    team_sched["team_norm"] = team_sched["team_raw"].map(normalize_nfl_team)
    team_sched = team_sched.drop_duplicates(subset=["season", "week", "team_norm"], keep="first")

    ps_s["team_norm"] = ps_s["team"].map(normalize_nfl_team)
    ps_s["player_name"] = ps_s[name_col].astype(str)
    ps_s["player_norm"] = ps_s["player_name"].map(normalize_player_name)

    # nflverse player_stats also carries game_id; drop it so schedules game_id is kept cleanly.
    ps_s = ps_s.drop(columns=["game_id"], errors="ignore")
    merged = ps_s.merge(
        team_sched[["season", "week", "team_norm", "game_date", "game_id"]],
        on=["season", "week", "team_norm"],
        how="inner",
    )
    merged = merged[
        (merged["game_date"] >= start_date) & (merged["game_date"] <= end_date)
    ].copy()
    merged["player_key"] = (
        merged["player_id"].astype(str)
        if "player_id" in merged.columns
        else merged["player_norm"].astype(str)
    )

    audit = {
        "season": int(season),
        "player_stats_url": ps_url,
        "schedules_url": NFLVERSE_SCHEDULES_URL,
        "name_column_used": name_col,
        "null_player_id_rows_dropped": null_id_rows,
        "rows_in_window": int(len(merged)),
        "unique_games": int(merged["game_id"].nunique()),
        "window": [start_date, end_date],
    }
    return merged, audit


def load_bp_series(series_id: str, start: str, end: str) -> tuple[pd.DataFrame | None, str]:
    """Load one BettingPros library v1 series; return ``(None, status)`` if absent/excluded."""
    if str(DEFAULT_BP_READER_DIR) not in sys.path:
        sys.path.insert(0, str(DEFAULT_BP_READER_DIR))
    import reader as bp_reader  # type: ignore

    try:
        df = bp_reader.load(series_id, start, end)
    except bp_reader.UnknownSeriesError:
        return None, "MISSING_IN_MANIFEST"
    except bp_reader.ExcludedSeriesError:
        return None, "EXCLUDED_IN_MANIFEST"
    if df is None or df.empty:
        return pd.DataFrame(), "EMPTY_IN_WINDOW"
    return df, "OK"


# ---- Study orchestration ---------------------------------------------------------------

def run_study(
    *,
    families: Sequence[FamilySpec] = PREREGISTERED_FAMILIES,
    bp_loader: Callable[[str, str, str], tuple[pd.DataFrame | None, str]] = load_bp_series,
    actuals_loader: Callable[[int, str, str], tuple[pd.DataFrame, dict[str, Any]]] = load_nfl_actuals,
    season1_year: int = SEASON1_YEAR,
    season1_start: str = SEASON1_START,
    season1_end: str = SEASON1_END,
    season2_year: int = SEASON2_YEAR,
    season2_start: str = SEASON2_START,
    season2_end: str = SEASON2_END,
    skip_season2: bool = False,
    min_games_per_half: int = MIN_GAMES_PER_HALF,
    min_players: int = MIN_QUALIFYING_PLAYERS,
    n_bins: int = DEFAULT_N_BINS,
    n_boot: int = BOOTSTRAP_REPS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Execute Season 1 split-half test (all M=8 families) and Season 2 replication."""
    s1_actuals, s1_actuals_audit = actuals_loader(season1_year, season1_start, season1_end)

    season1_rows: list[dict[str, Any]] = []
    for idx, spec in enumerate(families):
        bp_df, bp_status = bp_loader(spec.bp_series, season1_start, season1_end)
        row = _evaluate_season1_family(
            spec,
            bp_df,
            s1_actuals,
            bp_status=bp_status,
            min_games_per_half=min_games_per_half,
            min_players=min_players,
            n_bins=n_bins,
            n_boot=n_boot,
            seed=seed + idx * 101,
        )
        season1_rows.append(row)

    holm_summary = apply_season1_holm_and_verdicts(
        season1_rows,
        m_preregistered=M_PREREGISTERED,
        alpha=HOLM_ALPHA,
        min_players=min_players,
    )

    candidates = [r for r in season1_rows if r["season1_tag"] == "CANDIDATE_PERSISTENT"]
    s2_actuals: pd.DataFrame | None = None
    s2_actuals_audit: dict[str, Any] | None = None

    if candidates and not skip_season2:
        s2_actuals, s2_actuals_audit = actuals_loader(season2_year, season2_start, season2_end)

    spec_by_id = {s.family_id: s for s in families}
    for idx, r in enumerate(season1_rows):
        if r["season1_tag"] != "CANDIDATE_PERSISTENT":
            s2_res: dict[str, Any] = {"status": "NOT_RUN_SEASON1_NONPASS"}
        elif skip_season2:
            s2_res = {"status": "NOT_RUN_SKIPPED"}
        else:
            spec = spec_by_id[r["family_id"]]
            bp2_df, bp2_status = bp_loader(spec.bp_series, season2_start, season2_end)
            s2_res = _evaluate_season2_replication(
                spec,
                bp2_df,
                s2_actuals,
                bp_status=bp2_status,
                min_games_per_half=min_games_per_half,
                min_players=min_players,
                n_bins=n_bins,
                n_boot=n_boot,
                seed=seed + 10_000 + idx * 101,
            )
        r["season2_replication"] = s2_res
        r["final_tag"] = assign_final_tag(str(r["season1_tag"]), s2_res)

    counts: dict[str, int] = {}
    for r in season1_rows:
        tag = str(r["final_tag"])
        counts[tag] = counts.get(tag, 0) + 1

    return {
        "audit": "B-V2 volatility normalization persistence test (amended)",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope": SCOPE_LABEL,
        "preregistered_families": [s.family_id for s in families],
        "m_preregistered": M_PREREGISTERED,
        "paired_superiority_over_current": PAIRED_SUPERIORITY_CLAUSE,
        "parent_audit": PARENT_AUDIT_NOTE,
        "prior_note": PRIOR_NOTE,
        "team_volatility_standing_rule": TEAM_VOLATILITY_STANDING_RULE,
        "config": {
            "season1": {"year": int(season1_year), "window": [season1_start, season1_end]},
            "season2": {"year": int(season2_year), "window": [season2_start, season2_end]},
            "split_half": {
                "method": "chronological regular-season week split",
                "half1_weeks": list(HALF1_WEEKS),
                "half2_weeks": list(HALF2_WEEKS),
            },
            "min_games_per_half": int(min_games_per_half),
            "min_qualifying_players": int(min_players),
            "n_line_bins": int(n_bins),
            "bars": {
                "spearman_gt": CORR_POINT_THRESHOLD,
                "pearson_gt": CORR_POINT_THRESHOLD,
                "bootstrap_lb_95_gt": CORR_LB_THRESHOLD,
                "holm_alpha": HOLM_ALPHA,
                "holm_m": M_PREREGISTERED,
            },
            "n_boot": int(n_boot),
            "seed": int(seed),
            "skip_season2": bool(skip_season2),
        },
        "actuals_audit": {
            "season1": s1_actuals_audit,
            "season2": s2_actuals_audit,
        },
        "holm_summary": holm_summary,
        "summary_counts": counts,
        "n_candidates_season1": len(candidates),
        "families": season1_rows,
    }


def format_summary(result: Mapping[str, Any]) -> str:
    cfg = result["config"]
    lines = [
        "B-V2: NFL Volatility Normalization Persistence Test (Amended)",
        f"Scope: {result['scope']}",
        f"Paired superiority clause: {result['paired_superiority_over_current']}",
        (
            f"Split-half: weeks {cfg['split_half']['half1_weeks'][0]}-{cfg['split_half']['half1_weeks'][1]} "
            f"vs {cfg['split_half']['half2_weeks'][0]}-{cfg['split_half']['half2_weeks'][1]} "
            f"(>= {cfg['min_games_per_half']} games/half, >= {cfg['min_qualifying_players']} players)"
        ),
        (
            f"Bars: Spearman > {cfg['bars']['spearman_gt']:.2f}, Pearson > {cfg['bars']['pearson_gt']:.2f}, "
            f"one-sided 95% LB > {cfg['bars']['bootstrap_lb_95_gt']:.2f} "
            f"(Holm M={result['m_preregistered']}, tested={result['holm_summary']['m_tested']})"
        ),
        "",
        f"{'Family':15s} {'n':>5s} {'Spearman':>9s} {'S_LB95':>8s} {'S_pAdj':>8s} {'Pearson':>9s} {'P_LB95':>8s} {'S2':>10s}  Final Tag",
        "-" * 104,
    ]

    def _fmt(v: Any, nd: int = 4) -> str:
        return "   -    " if v is None else f"{float(v):.{nd}f}"

    for r in result["families"]:
        sp_padj = (r.get("holm_m_prereg") or {}).get("spearman", {}).get("p_adj")
        s2_st = (r.get("season2_replication") or {}).get("status", "-")
        if s2_st == "NOT_RUN_SEASON1_NONPASS":
            s2_short = "NOT_RUN"
        elif s2_st == "NOT_RUN_SKIPPED":
            s2_short = "SKIPPED"
        else:
            s2_short = str(s2_st)[:10]
        lines.append(
            f"{r['family_id']:15s} {r['n_qualifying_players']:5d} "
            f"{_fmt(r['spearman']):>9s} {_fmt(r['spearman_lb_95_one_sided']):>8s} "
            f"{_fmt(sp_padj):>8s} {_fmt(r['pearson']):>9s} "
            f"{_fmt(r['pearson_lb_95_one_sided']):>8s} {s2_short:>10s}  {r['final_tag']}"
        )
    lines.append("")
    lines.append(f"Summary counts: {result['summary_counts']}")
    return "\n".join(lines)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="B-V2: NFL volatility normalization persistence test (amended)."
    )
    p.add_argument("--out", required=True, help="Output directory for b_v2_result.json")
    p.add_argument("--season1-year", type=int, default=SEASON1_YEAR)
    p.add_argument("--season1-start", default=SEASON1_START)
    p.add_argument("--season1-end", default=SEASON1_END)
    p.add_argument("--season2-year", type=int, default=SEASON2_YEAR)
    p.add_argument("--season2-start", default=SEASON2_START)
    p.add_argument("--season2-end", default=SEASON2_END)
    p.add_argument("--skip-season2", action="store_true")
    p.add_argument("--min-games-per-half", type=int, default=MIN_GAMES_PER_HALF)
    p.add_argument("--min-players", type=int, default=MIN_QUALIFYING_PLAYERS)
    p.add_argument("--n-bins", type=int, default=DEFAULT_N_BINS)
    p.add_argument("--n-boot", type=int, default=BOOTSTRAP_REPS)
    p.add_argument("--seed", type=int, default=BOOTSTRAP_SEED)
    return p.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    result = run_study(
        season1_year=args.season1_year,
        season1_start=args.season1_start,
        season1_end=args.season1_end,
        season2_year=args.season2_year,
        season2_start=args.season2_start,
        season2_end=args.season2_end,
        skip_season2=args.skip_season2,
        min_games_per_half=args.min_games_per_half,
        min_players=args.min_players,
        n_bins=args.n_bins,
        n_boot=args.n_boot,
        seed=args.seed,
    )
    out_path = out_dir / "b_v2_result.json"
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(format_summary(result))
    print(f"\nWrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
