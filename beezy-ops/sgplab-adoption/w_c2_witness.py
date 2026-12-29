"""W-C2: Contest SGP witness check (OPS-229), premise-corrected.

Premise gap (measured Dec 29, 2026)
------------------------------------
The sweep specified comparing the OPS-229 contest engine's implied joint rates
for five NBA player-prop pair families and three NFL QB pair families against
SGPLab's graded rates and our own tape-graded rates, flagging >5pp dual-witness
divergence (Tier 1) and >7.5pp internal-tape override (Tier 2).

Measured fact: the OPS-229 engine (``contest/sgp.py``, ``contest/rules.py``;
OPS-229 commit ``af52e78`` touching ``contest/slips.py``) prices ONLY
game-line SGPs (``spread x total`` and ``moneyline x total`` via latent-Gaussian
rho for ``ncaaf`` and ``ncaab``). It has NO NBA or NFL player-prop pair
families and NO implied joint rates for any of the eight families.

Accordingly, this tool:
  - grades pooled season-wide internal joint hit rates from our own banks
    (BettingPros library v1 + local NBA events/player_games + nflverse 2025),
  - compares them against hardcoded, cited SGPLab last-50 main-line witness
    rates and runtime reads from ``ev/data/sgp_market_implied_v1.csv`` (labeled
    always as the OPS-128 (MAK-02) table, never as OPS-229),
  - evaluates Tier 1 / Tier 2 / circuit-breaker mechanically (all come out
    ``NOT_EVALUABLE`` because no engine joint rates exist), and
  - writes ``w_c2_result.json`` and ``w_c2_audit_queue_note.md``.

Dependencies: Python stdlib, pandas, pyarrow, numpy (+ google-cloud-storage via
bettingpros-library-v1/reader.py and requests via nfl/data/nflverse.py during
real runs). Offline tests require no network or GCS access.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

try:
    from .common_stats import clustered_bootstrap_ci
except ImportError:  # pragma: no cover - direct script execution
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from common_stats import clustered_bootstrap_ci  # type: ignore

# ---- Paths & constants -----------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[2]
BEEZY_ROOT = Path.home() / "workspace" / "beezy"

DEFAULT_OPS128_CSV = REPO_ROOT / "ev" / "data" / "sgp_market_implied_v1.csv"
DEFAULT_NBA_PLAYER_GAMES = BEEZY_ROOT / "sgp-joint-study" / "player_games.parquet"
DEFAULT_NBA_EVENTS_DIR = (
    BEEZY_ROOT
    / "live-sniper-signals"
    / "nba"
    / "data"
    / "events"
    / "season=2025-26"
    / "season_type=regular_season"
)
DEFAULT_NBA_GAMES_PARQUET = (
    BEEZY_ROOT / "live-sniper-signals" / "nba" / "data" / "games.parquet"
)
DEFAULT_NBA_RAMIROBENTES_PBP = (
    BEEZY_ROOT
    / "live-sniper-signals"
    / "nba"
    / "data"
    / "raw"
    / "ramirobentes"
    / "pbp_regular_2026.parquet"
)
DEFAULT_BP_READER_DIR = BEEZY_ROOT / "bettingpros-library-v1"

NFLVERSE_PLAYER_STATS_2025_URL = (
    "https://github.com/nflverse/nflverse-data/releases/download/"
    "stats_player/stats_player_week_2025.parquet"
)
NFLVERSE_SCHEDULES_URL = (
    "https://github.com/nflverse/nflverse-data/releases/download/"
    "schedules/games.parquet"
)

DEFAULT_NBA_START = "2025-10-01"
DEFAULT_NBA_END = "2026-04-30"
DEFAULT_NFL_START = "2025-09-01"
DEFAULT_NFL_END = "2026-01-15"

BOOTSTRAP_SEED = 20261229
BOOTSTRAP_REPS = 2000

UNDERPOWERED_MIN_N = 30
WITNESS_DIVERGENCE_PP_THRESHOLD = 5.0
JOIN_RISK_MISS_RATE_THRESHOLD = 0.10

TIER_NOT_EVALUABLE = "NOT_EVALUABLE_NO_ENGINE_RATE"
OPS128_SOURCE_LABEL = "OPS-128 (MAK-02) table"
SGPLAB_SOURCE_CITATION = (
    "SGPLab league-average joint rates, last-50 main-line, cited in W-C2 sweep "
    "brief (2026-12-29); witness constants only, not derived from this repo."
)
CIRCUIT_BREAKER_SENTENCE = (
    "NOT_EVALUABLE (no engine joint rates exist to violate a Frechet bound)"
)
PREMISE_GAP_SUMMARY = (
    "OPS-229 contest engine (contest/sgp.py ALLOWED={spread+total, ml+total}, "
    "contest/rules.py ncaaf/ncaab only, commit af52e78 contest/slips.py live-SGP "
    "enablement) prices ONLY game-line SGPs. It has NO NBA or NFL player-prop "
    "pair families and NO implied joint rates for any of the eight W-C2 families. "
    "No engine rates were invented."
)
POOLING_DIFFERENCE_NOTE = (
    "SGPLab pools each player's last 50 main-line appearances; our internal "
    "witness pools all graded regular-season games league-wide (NBA 2025-26 "
    "regular season; NFL 2025 regular season). These aggregations are not "
    "equivalent and are not claimed as such."
)
FLEET_D5_QUEUE_LINE = (
    "Filed alongside the open fleet D5 findings in the contest audit queue "
    "(premise-corrected W-C2 witness table; Tier 1 / Tier 2 / circuit-breaker "
    "remain NOT_EVALUABLE until prop-level engine joint rates exist)."
)


@dataclass(frozen=True)
class FamilySpec:
    family_id: str
    sport: str  # "nba" | "nfl"
    display_name: str
    sgplab_rate: float
    leg1_series: str
    leg2_series: str
    leg1_stat: str  # actual column in prepared actuals frame
    leg2_stat: str  # actual column or "team_margin" / "game_total"
    leg1_side: str  # "over" | "under"
    leg2_side: str  # "over" | "under" | "cover"
    leg2_kind: str  # "prop" | "spread" | "total"
    ops128_key: tuple[str, str, str] | None = None
    manifest_note: str | None = None


# Hardcoded labeled witness constants from the W-C2 sweep brief (2026-12-29).
# Source: SGPLab league-average joint rates, last-50 main-line.
FAMILIES: tuple[FamilySpec, ...] = (
    FamilySpec(
        family_id="nba_pts_over_reb_over",
        sport="nba",
        display_name="PTS over + REB over",
        sgplab_rate=0.27,
        leg1_series="nba/props/points",
        leg2_series="nba/props/rebounds",
        leg1_stat="pts",
        leg2_stat="reb",
        leg1_side="over",
        leg2_side="over",
        leg2_kind="prop",
        ops128_key=("nba", "points x rebounds", "same_player"),
    ),
    FamilySpec(
        family_id="nba_reb_over_ast_over",
        sport="nba",
        display_name="REB over + AST over",
        sgplab_rate=0.25,
        leg1_series="nba/props/rebounds",
        leg2_series="nba/props/assists",
        leg1_stat="reb",
        leg2_stat="ast",
        leg1_side="over",
        leg2_side="over",
        leg2_kind="prop",
        ops128_key=("nba", "assists x rebounds", "same_player"),
    ),
    FamilySpec(
        family_id="nba_3pm_over_pra_over",
        sport="nba",
        display_name="3PM over + PRA over",
        sgplab_rate=0.32,
        leg1_series="nba/props/threes",
        leg2_series="nba/props/points-assists-rebounds",
        leg1_stat="tpm",
        leg2_stat="pra",
        leg1_side="over",
        leg2_side="over",
        leg2_kind="prop",
        ops128_key=None,
        manifest_note=(
            "BettingPros library v1 manifest id is 'nba/props/points-assists-rebounds' "
            "(not 'points-rebounds-assists')."
        ),
    ),
    FamilySpec(
        family_id="nba_ast_under_team_cover",
        sport="nba",
        display_name="AST under + team covers spread",
        sgplab_rate=0.24,
        leg1_series="nba/props/assists",
        leg2_series="nba/games/spread",
        leg1_stat="ast",
        leg2_stat="team_margin",
        leg1_side="under",
        leg2_side="cover",
        leg2_kind="spread",
        ops128_key=None,
    ),
    FamilySpec(
        family_id="nba_ra_over_game_total_over",
        sport="nba",
        display_name="(R+A) over + game total over",
        sgplab_rate=0.24,
        leg1_series="nba/props/rebounds-assists",
        leg2_series="nba/games/total",
        leg1_stat="ra",
        leg2_stat="game_total",
        leg1_side="over",
        leg2_side="over",
        leg2_kind="total",
        ops128_key=None,
    ),
    FamilySpec(
        family_id="nfl_qb_att_over_cmp_over",
        sport="nfl",
        display_name="NFL QB ATT over + CMP over",
        sgplab_rate=0.39,
        leg1_series="nfl/props/passing-attempts",
        leg2_series="nfl/props/passing-completions",
        leg1_stat="attempts",
        leg2_stat="completions",
        leg1_side="over",
        leg2_side="over",
        leg2_kind="prop",
        ops128_key=None,
    ),
    FamilySpec(
        family_id="nfl_qb_pass_yd_over_att_over",
        sport="nfl",
        display_name="NFL QB PASS YD over + ATT over",
        sgplab_rate=0.35,
        leg1_series="nfl/props/passing-yards",
        leg2_series="nfl/props/passing-attempts",
        leg1_stat="passing_yards",
        leg2_stat="attempts",
        leg1_side="over",
        leg2_side="over",
        leg2_kind="prop",
        ops128_key=None,
    ),
    FamilySpec(
        family_id="nfl_qb_pass_yd_over_cmp_over",
        sport="nfl",
        display_name="NFL QB PASS YD over + CMP over",
        sgplab_rate=0.39,
        leg1_series="nfl/props/passing-yards",
        leg2_series="nfl/props/passing-completions",
        leg1_stat="passing_yards",
        leg2_stat="completions",
        leg1_side="over",
        leg2_side="over",
        leg2_kind="prop",
        ops128_key=None,
    ),
)

_NAME_SUFFIXES = frozenset({"jr", "sr", "ii", "iii", "iv", "v"})

_NBA_TEAM_ALIASES: dict[str, str] = {
    "PHO": "PHX",
    "NOR": "NOP",
    "UTH": "UTA",
    "UTAH": "UTA",
    "BRK": "BKN",
    "GS": "GSW",
    "NO": "NOP",
    "NY": "NYK",
    "SA": "SAS",
    "WSH": "WAS",
}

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


# ---- Normalization & grading helpers ---------------------------------------------------

def normalize_player_name(name: Any) -> str:
    """Normalize a player display name for cross-source joins.

    Steps: Unicode NFKD accent folding, lowercase, strip periods/apostrophes,
    replace remaining punctuation with spaces, collapse whitespace, and strip
    trailing generational suffixes (Jr., Sr., II, III, IV, V).
    """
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


def normalize_team(sport: str, code: Any) -> str:
    """Map BettingPros / nflverse team abbreviations to canonical codes."""
    if code is None or (isinstance(code, float) and math.isnan(code)):
        return ""
    c = str(code).strip().upper()
    if not c:
        return ""
    sp = sport.lower()
    if sp == "nba":
        return _NBA_TEAM_ALIASES.get(c, c)
    if sp == "nfl":
        return _NFL_TEAM_ALIASES.get(c, c)
    return c


def _to_finite_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        fv = float(val)
    except (TypeError, ValueError):
        return None
    return fv if math.isfinite(fv) else None


def grade_ou_leg(actual: Any, line: Any, side: str) -> bool | None:
    """Grade an over/under leg. Returns ``None`` on missing values or push."""
    a = _to_finite_float(actual)
    ln = _to_finite_float(line)
    if a is None or ln is None:
        return None
    if a == ln:
        return None
    s = side.strip().lower()
    if s == "over":
        return a > ln
    if s == "under":
        return a < ln
    raise ValueError(f"Unsupported O/U side: {side!r}")


def grade_spread_cover(team_margin: Any, team_spread_line: Any) -> bool | None:
    """Grade whether a team covers its spread.

    Sign convention (BettingPros standard): ``team_spread_line`` is that team's
    own handicap (negative for favorites giving points, positive for underdogs
    getting points). Cover holds iff ``team_margin + team_spread_line > 0``;
    ``== 0`` is a push and returns ``None``.
    """
    m = _to_finite_float(team_margin)
    sp = _to_finite_float(team_spread_line)
    if m is None or sp is None:
        return None
    adj = m + sp
    if adj == 0.0:
        return None
    return adj > 0.0


def _to_bool_true_mask(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series.fillna(False)
    lowered = series.astype(str).str.strip().str.lower()
    return lowered.isin({"true", "1", "yes", "t"})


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


# ---- OPS-128 (MAK-02) runtime reader ---------------------------------------------------

def load_ops128_table(csv_path: Path = DEFAULT_OPS128_CSV) -> dict[tuple[str, str, str], dict[str, Any]]:
    """Read ``ev/data/sgp_market_implied_v1.csv`` at runtime (never hardcoded)."""
    out: dict[tuple[str, str, str], dict[str, Any]] = {}
    with Path(csv_path).open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            sport = str(row.get("sport") or "").strip().lower()
            pair_type = str(row.get("pair_type") or "").strip().lower()
            scope = str(row.get("scope") or "").strip().lower()
            if not (sport and pair_type and scope):
                continue
            n_ours_raw = row.get("n_ours")
            n_mkt_raw = row.get("n_market")
            out[(sport, pair_type, scope)] = {
                "status": "PRESENT",
                "source_label": OPS128_SOURCE_LABEL,
                "sport": sport,
                "leg_family": str(row.get("leg_family") or "").strip(),
                "pair_type": pair_type,
                "scope": scope,
                "n_ours": int(n_ours_raw) if n_ours_raw not in (None, "") else None,
                "rho_ours": _to_finite_float(row.get("rho_ours")),
                "allowance_ours": _to_finite_float(row.get("allowance_ours")),
                "n_market": int(n_mkt_raw) if n_mkt_raw not in (None, "") else None,
                "rho_market": _to_finite_float(row.get("rho_market")),
                "allowance_market": _to_finite_float(row.get("allowance_market")),
                "rho_blend": _to_finite_float(row.get("rho_blend")),
                "excluded": int(row.get("excluded") or 0),
            }
    return out


def lookup_ops128(
    table: Mapping[tuple[str, str, str], dict[str, Any]],
    key: tuple[str, str, str] | None,
) -> dict[str, Any]:
    if key is None:
        return {"status": "ABSENT", "source_label": OPS128_SOURCE_LABEL}
    entry = table.get(key)
    if entry is None:
        return {"status": "ABSENT", "source_label": OPS128_SOURCE_LABEL}
    return dict(entry)


# ---- BettingPros aggregation -----------------------------------------------------------

def _resolve_bp_date_col(df: pd.DataFrame) -> pd.Series:
    if "date" in df.columns:
        return df["date"].astype(str).str[:10]
    if "scheduled" in df.columns:
        ts = pd.to_datetime(df["scheduled"], utc=True, errors="coerce")
        return ts.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    raise ValueError("BettingPros frame missing both 'date' and 'scheduled' columns")


def aggregate_bp_prop_main_lines(df: pd.DataFrame, sport: str) -> pd.DataFrame:
    """Compute one main line per player-game as median across books on ``is_main`` rows.

    Takes the per-book median first (so books quoting both over and under do not
    double-weight), then takes the median across books.
    """
    cols = [
        "game_date", "event_id", "player_norm", "player_raw",
        "team_norm", "away_norm", "home_norm", "line", "n_books",
    ]
    if df is None or df.empty:
        return pd.DataFrame(columns=cols)

    work = df.copy()
    if "is_main" not in work.columns:
        raise ValueError("BettingPros prop frame missing 'is_main' column")
    work = work[_to_bool_true_mask(work["is_main"])].copy()
    work = _filter_bp_books(work)
    work["line_num"] = pd.to_numeric(work["line"], errors="coerce")
    work = work[work["line_num"].notna()].copy()
    if work.empty:
        return pd.DataFrame(columns=cols)

    work["game_date"] = _resolve_bp_date_col(work)
    work["player_raw"] = work["player"].astype(str)
    work["player_norm"] = work["player"].map(normalize_player_name)
    work = work[work["player_norm"] != ""].copy()

    work["team_norm"] = (
        work["team"].map(lambda x: normalize_team(sport, x))
        if "team" in work.columns
        else ""
    )
    work["away_norm"] = (
        work["away"].map(lambda x: normalize_team(sport, x))
        if "away" in work.columns
        else ""
    )
    work["home_norm"] = (
        work["home"].map(lambda x: normalize_team(sport, x))
        if "home" in work.columns
        else ""
    )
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


def aggregate_bp_game_main_lines(
    df: pd.DataFrame,
    market: str,
    sport: str = "nba",
) -> pd.DataFrame:
    """Compute one main game line per event as median across books.

    For ``market == 'spread'``, orients every quote to the HOME team's own
    handicap (negating ``side == 'away'`` lines) before averaging/medianing.
    """
    value_col = "home_spread_line" if market == "spread" else "total_line"
    cols = ["game_date", "event_id", "home_norm", "away_norm", value_col, "n_books"]
    if df is None or df.empty:
        return pd.DataFrame(columns=cols)

    work = _filter_bp_books(df.copy())
    if "is_main" in work.columns:
        main_mask = _to_bool_true_mask(work["is_main"])
        work = work[main_mask].copy()
    work["line_num"] = pd.to_numeric(work["line"], errors="coerce")
    work = work[work["line_num"].notna()].copy()
    if work.empty:
        return pd.DataFrame(columns=cols)

    work["game_date"] = _resolve_bp_date_col(work)
    work["home_norm"] = work["home"].map(lambda x: normalize_team(sport, x))
    work["away_norm"] = work["away"].map(lambda x: normalize_team(sport, x))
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

    if market == "spread":
        if "side" not in work.columns:
            raise ValueError("BettingPros spread frame missing 'side' column")
        side_l = work["side"].astype(str).str.strip().str.lower()
        work = work[side_l.isin({"home", "away"})].copy()
        side_l = work["side"].astype(str).str.strip().str.lower()
        work["oriented_line"] = np.where(
            side_l == "away", -work["line_num"], work["line_num"]
        )
    elif market == "total":
        work["oriented_line"] = work["line_num"]
    else:
        raise ValueError(f"Unsupported game market: {market!r}")

    if work.empty:
        return pd.DataFrame(columns=cols)

    per_book = (
        work.groupby(["game_date", "event_key", "home_norm", "away_norm", "book_key"], as_index=False)
        .agg(book_line=("oriented_line", "median"))
    )
    agg = (
        per_book.groupby(["game_date", "event_key", "home_norm", "away_norm"], as_index=False)
        .agg(**{value_col: ("book_line", "median"), "n_books": ("book_key", "nunique")})
        .rename(columns={"event_key": "event_id"})
    )
    return agg[cols]


# ---- Family joining & grading (pure, testable) -----------------------------------------

def join_candidates_to_actuals(
    candidates: pd.DataFrame,
    actuals: pd.DataFrame,
    *,
    actual_cols: Sequence[str],
    use_event_pair_fallback: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Join candidate player-game lines to actuals on ``(game_date, team_norm, player_norm)``.

    Because ``bettingpros-library-v1/reader.py`` documents that BP's ``team``
    column carries the player's *current* team rather than his game-date team,
    any row that fails the exact ``team_norm`` join is optionally rescued via
    a unique ``(game_date, player_norm)`` match whose ``actual.team_norm`` is in
    the BP event's ``{away_norm, home_norm}``. Both counts are reported.
    """
    n_candidates = int(len(candidates))
    if n_candidates == 0:
        return pd.DataFrame(), {
            "candidate_player_games": 0,
            "matched_exact_team": 0,
            "matched_event_pair_fallback": 0,
            "matched_total": 0,
            "strict_team_misses": 0,
            "join_misses": 0,
            "miss_rate": None,
            "join_risk": False,
        }

    keep_actual = ["game_date", "team_norm", "player_norm", "game_id"] + [
        c for c in actual_cols if c not in {"game_date", "team_norm", "player_norm", "game_id"}
    ]
    act = actuals[keep_actual].drop_duplicates(
        subset=["game_date", "team_norm", "player_norm"], keep="first"
    ).copy()

    cand = candidates.reset_index(drop=True).copy()
    cand["_cand_idx"] = cand.index

    exact = cand.merge(
        act,
        on=["game_date", "team_norm", "player_norm"],
        how="left",
        suffixes=("", "_act"),
    )
    matched_exact_mask = exact["game_id"].notna()
    matched_exact_df = exact[matched_exact_mask].copy()
    matched_exact_df["_match_kind"] = "exact_team"
    n_exact = int(len(matched_exact_df))
    strict_misses = n_candidates - n_exact

    unmatched_idx = exact.loc[~matched_exact_mask, "_cand_idx"].tolist()
    fallback_parts: list[pd.DataFrame] = []
    if use_event_pair_fallback and unmatched_idx and {"away_norm", "home_norm"}.issubset(cand.columns):
        rem = cand[cand["_cand_idx"].isin(unmatched_idx)].copy()
        act_by_dp = act.rename(columns={"team_norm": "_act_team_norm"})
        trial = rem.merge(
            act_by_dp, on=["game_date", "player_norm"], how="inner", suffixes=("", "_act")
        )
        if not trial.empty:
            in_event = (
                (trial["_act_team_norm"] == trial["away_norm"])
                | (trial["_act_team_norm"] == trial["home_norm"])
            )
            trial = trial[in_event].copy()
            if not trial.empty:
                uniq_counts = trial.groupby("_cand_idx")["_cand_idx"].transform("size")
                trial = trial[uniq_counts == 1].copy()
                if not trial.empty:
                    trial["team_norm"] = trial["_act_team_norm"]
                    trial = trial.drop(columns=["_act_team_norm"])
                    trial["_match_kind"] = "event_pair_fallback"
                    fallback_parts.append(trial)

    if fallback_parts:
        fb_df = pd.concat(fallback_parts, ignore_index=True)
        n_fallback = int(len(fb_df))
        matched = pd.concat([matched_exact_df, fb_df], ignore_index=True)
    else:
        n_fallback = 0
        matched = matched_exact_df

    n_matched = int(len(matched))
    join_misses = n_candidates - n_matched
    miss_rate = join_misses / n_candidates if n_candidates > 0 else None
    join_risk = bool(miss_rate is not None and miss_rate > JOIN_RISK_MISS_RATE_THRESHOLD)
    stats = {
        "candidate_player_games": n_candidates,
        "matched_exact_team": n_exact,
        "matched_event_pair_fallback": n_fallback,
        "matched_total": n_matched,
        "strict_team_misses": strict_misses,
        "join_misses": join_misses,
        "miss_rate": round(miss_rate, 6) if miss_rate is not None else None,
        "join_risk": join_risk,
    }
    return matched, stats


def build_family_candidates(
    spec: FamilySpec,
    bp_props: Mapping[str, pd.DataFrame],
    bp_games: Mapping[str, pd.DataFrame],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Pair leg1 and leg2 main lines into candidate player-games for one family."""
    p1 = bp_props.get(spec.leg1_series, pd.DataFrame()).copy()
    if p1.empty:
        return pd.DataFrame(), {"leg1_rows": 0, "leg2_rows": 0, "unpaired_leg1": 0}

    p1 = p1.rename(columns={"line": "line1", "n_books": "n_books1"})

    if spec.leg2_kind == "prop":
        p2 = bp_props.get(spec.leg2_series, pd.DataFrame()).copy()
        if p2.empty:
            return pd.DataFrame(), {
                "leg1_rows": int(len(p1)), "leg2_rows": 0, "unpaired_leg1": int(len(p1)),
            }
        p2 = p2.rename(columns={"line": "line2", "n_books": "n_books2"})
        merged = p1.merge(
            p2[["game_date", "event_id", "player_norm", "line2", "n_books2"]],
            on=["game_date", "event_id", "player_norm"],
            how="inner",
        )
        return merged, {
            "leg1_rows": int(len(p1)),
            "leg2_rows": int(len(p2)),
            "unpaired_leg1": int(len(p1) - len(merged)),
        }

    # Game-line leg (spread or total): join on (game_date, home_norm, away_norm).
    g2 = bp_games.get(spec.leg2_series, pd.DataFrame()).copy()
    if g2.empty:
        return pd.DataFrame(), {
            "leg1_rows": int(len(p1)), "leg2_rows": 0, "unpaired_leg1": int(len(p1)),
        }
    line_col = "home_spread_line" if spec.leg2_kind == "spread" else "total_line"
    g2_sub = g2[["game_date", "home_norm", "away_norm", line_col, "n_books"]].drop_duplicates(
        subset=["game_date", "home_norm", "away_norm"], keep="first"
    ).rename(columns={line_col: "line2", "n_books": "n_books2"})
    merged = p1.merge(
        g2_sub,
        on=["game_date", "home_norm", "away_norm"],
        how="inner",
    )
    return merged, {
        "leg1_rows": int(len(p1)),
        "leg2_rows": int(len(g2_sub)),
        "unpaired_leg1": int(len(p1) - len(merged)),
    }


def classify_witness_label(internal_n: int, divergence_pp: float | None) -> str:
    """Apply the W-C2 witness-tier label rule (explicitly NOT ruling Tier 1)."""
    if internal_n < UNDERPOWERED_MIN_N:
        return "UNDERPOWERED_WITNESS"
    if divergence_pp is not None and abs(divergence_pp) > WITNESS_DIVERGENCE_PP_THRESHOLD:
        return "WITNESS_DIVERGENCE"
    return "NO_FLAG"


def evaluate_family(
    spec: FamilySpec,
    bp_props: Mapping[str, pd.DataFrame],
    bp_games: Mapping[str, pd.DataFrame],
    actuals: pd.DataFrame,
    ops128_table: Mapping[tuple[str, str, str], dict[str, Any]],
    *,
    n_boot: int = BOOTSTRAP_REPS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Grade one family and emit its full witness/tier evaluation record."""
    candidates, pairing_stats = build_family_candidates(spec, bp_props, bp_games)
    actual_cols = [spec.leg1_stat, spec.leg2_stat]
    if spec.leg2_kind == "spread":
        actual_cols = list(dict.fromkeys(actual_cols + ["home_norm", "away_norm", "team_margin"]))

    matched, join_stats = join_candidates_to_actuals(
        candidates, actuals, actual_cols=actual_cols
    )

    hits: list[float] = []
    clusters: list[str] = []
    pushes_leg1 = 0
    pushes_leg2 = 0
    pushes_either = 0
    leg1_hits = 0
    leg2_hits = 0

    if not matched.empty:
        # Guard against suffixed home_norm/away_norm columns after merge.
        for row in matched.itertuples(index=False):
            a1 = getattr(row, spec.leg1_stat)
            l1 = row.line1
            r1 = grade_ou_leg(a1, l1, spec.leg1_side)

            if spec.leg2_kind == "spread":
                home_sp = _to_finite_float(row.line2)
                team_n = getattr(row, "team_norm")
                home_n = getattr(row, "home_norm")
                team_sp = None if home_sp is None else (home_sp if team_n == home_n else -home_sp)
                r2 = grade_spread_cover(getattr(row, "team_margin"), team_sp)
            else:
                r2 = grade_ou_leg(getattr(row, spec.leg2_stat), row.line2, spec.leg2_side)

            if r1 is None:
                pushes_leg1 += 1
            if r2 is None:
                pushes_leg2 += 1
            if r1 is None or r2 is None:
                pushes_either += 1
                continue
            leg1_hits += int(r1)
            leg2_hits += int(r2)
            hits.append(1.0 if (r1 and r2) else 0.0)
            clusters.append(str(row.game_id))

    internal_n = len(hits)
    ci_res = clustered_bootstrap_ci(
        hits, clusters, n_boot=n_boot, alpha=0.05, seed=seed
    )
    internal_rate = ci_res["point"]
    leg1_rate = (leg1_hits / internal_n) if internal_n > 0 else None
    leg2_rate = (leg2_hits / internal_n) if internal_n > 0 else None

    divergence_pp = (
        round((internal_rate - spec.sgplab_rate) * 100.0, 4)
        if internal_rate is not None
        else None
    )
    primary_label = classify_witness_label(internal_n, divergence_pp)
    labels = [primary_label]
    if join_stats["join_risk"]:
        labels.append("JOIN_RISK")

    return {
        "family_id": spec.family_id,
        "sport": spec.sport,
        "display_name": spec.display_name,
        "leg1_series": spec.leg1_series,
        "leg2_series": spec.leg2_series,
        "leg1_side": spec.leg1_side,
        "leg2_side": spec.leg2_side,
        "internal_rate": round(internal_rate, 6) if internal_rate is not None else None,
        "internal_n": internal_n,
        "internal_n_games": ci_res["n_clusters"],
        "internal_ci": {
            "ci_low": round(ci_res["ci_low"], 6) if ci_res["ci_low"] is not None else None,
            "ci_high": round(ci_res["ci_high"], 6) if ci_res["ci_high"] is not None else None,
            "alpha": ci_res["alpha"],
            "n_boot": ci_res["n_boot"],
            "seed": ci_res["seed"],
            "method": ci_res["method"],
        },
        "leg1_marginal_rate": round(leg1_rate, 6) if leg1_rate is not None else None,
        "leg2_marginal_rate": round(leg2_rate, 6) if leg2_rate is not None else None,
        "sgplab_rate": spec.sgplab_rate,
        "sgplab_source": SGPLAB_SOURCE_CITATION,
        "divergence_pp": divergence_pp,
        "ops128": lookup_ops128(ops128_table, spec.ops128_key),
        "engine_rate": None,
        "tier1": TIER_NOT_EVALUABLE,
        "tier2": TIER_NOT_EVALUABLE,
        "circuit_breaker": CIRCUIT_BREAKER_SENTENCE,
        "label": primary_label,
        "label_note": (
            "Witness-vs-witness flag only (NOT ruling Tier 1 — engine side does not exist)."
            if primary_label == "WITNESS_DIVERGENCE"
            else (
                "Underpowered witness sample (internal_n < 30)."
                if primary_label == "UNDERPOWERED_WITNESS"
                else None
            )
        ),
        "labels": labels,
        "join_stats": {
            **pairing_stats,
            **join_stats,
            "pushes_leg1": pushes_leg1,
            "pushes_leg2": pushes_leg2,
            "pushes_excluded": pushes_either,
        },
        "manifest_note": spec.manifest_note,
    }


# ---- Real data loaders -----------------------------------------------------------------

def load_nba_games_from_events(
    events_dir: Path = DEFAULT_NBA_EVENTS_DIR,
    games_parquet_path: Path | None = DEFAULT_NBA_GAMES_PARQUET,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Derive 2025-26 regular-season NBA game dates and final scores from events.

    Scoring audit: ``max(score_home)`` and ``max(score_away)`` from ``events``
    agree 1,230/1,230 with ESPN-verified ``games.parquet`` final scores. Naive
    ``sum(points_scored) + sum(ft_made)`` differs by +1/+2 on 23 games (e.g.,
    game 22500017 sums BOS=104 vs official/ESPN BOS=103). We therefore use
    ``max(score_home)`` / ``max(score_away)`` as the final score and log both
    checks in the audit summary.
    """
    parquet_files = sorted(Path(events_dir).glob("*.parquet"))
    if not parquet_files:
        raise FileNotFoundError(f"No NBA event parquets found under {events_dir}")
    ev_cols = [
        "game_id", "event_seq", "team_tricode", "score_home", "score_away",
        "time_actual_utc", "event_type", "points_scored", "ft_made",
    ]
    ev = pd.concat([pd.read_parquet(f, columns=ev_cols) for f in parquet_files], ignore_index=True)

    ev_sorted = ev.sort_values(["game_id", "event_seq"])
    prev_h = ev_sorted.groupby("game_id")["score_home"].shift(1).fillna(0)
    prev_a = ev_sorted.groupby("game_id")["score_away"].shift(1).fillna(0)
    inc_h = ev_sorted["score_home"] > prev_h
    inc_a = ev_sorted["score_away"] > prev_a
    team_ok = ev_sorted["team_tricode"].fillna("").astype(str).str.strip() != ""

    home_map = (
        ev_sorted[inc_h & team_ok]
        .groupby("game_id")["team_tricode"]
        .agg(lambda s: s.value_counts().index[0])
    )
    away_map = (
        ev_sorted[inc_a & team_ok]
        .groupby("game_id")["team_tricode"]
        .agg(lambda s: s.value_counts().index[0])
    )

    g_start = ev.groupby("game_id")["time_actual_utc"].min()
    game_dates_et = g_start.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")

    games = pd.DataFrame({
        "game_id": g_start.index.astype(int),
        "game_date": game_dates_et.values,
        "home_tricode": home_map.reindex(g_start.index).values,
        "away_tricode": away_map.reindex(g_start.index).values,
        "final_home_score": ev.groupby("game_id")["score_home"].max().reindex(g_start.index).astype(int).values,
        "final_away_score": ev.groupby("game_id")["score_away"].max().reindex(g_start.index).astype(int).values,
    })
    games["home_norm"] = games["home_tricode"].map(lambda x: normalize_team("nba", x))
    games["away_norm"] = games["away_tricode"].map(lambda x: normalize_team("nba", x))
    games["game_total"] = games["final_home_score"] + games["final_away_score"]

    # Audit comparison: naive FG+FT sum vs score_home + score_away.
    fg_sum = ev[ev["event_type"].isin(["FG_MAKE_2PT", "FG_MAKE_3PT"])].groupby("game_id")["points_scored"].sum()
    ft_sum = ev[(ev["event_type"] == "FREE_THROW") & (ev["ft_made"] == True)].groupby("game_id").size()  # noqa: E712
    tot_fgft = fg_sum.add(ft_sum, fill_value=0).reindex(games["game_id"]).fillna(0).astype(int).values
    fgft_diffs = int((tot_fgft != games["game_total"].values).sum())

    audit: dict[str, Any] = {
        "n_games": int(len(games)),
        "score_method": "max(score_home), max(score_away) from events bank",
        "game_date_method": "min(time_actual_utc) converted to America/New_York date",
        "fg_ft_sum_vs_score_cols_diffs": fgft_diffs,
        "games_parquet_crosscheck_diffs": None,
        "games_parquet_date_diffs": None,
    }

    if games_parquet_path is not None and Path(games_parquet_path).exists():
        gp = pd.read_parquet(games_parquet_path)
        g25 = gp[(gp["season"] == "2025-26") & (gp["season_type"] == "regular_season")].copy()
        chk = games.merge(
            g25[["game_id", "home_tricode", "away_tricode", "final_home_score", "final_away_score", "game_date"]],
            on="game_id",
            how="left",
            suffixes=("", "_gp"),
        )
        score_diffs = int(
            (
                (chk["final_home_score"] != chk["final_home_score_gp"].astype("Int64"))
                | (chk["final_away_score"] != chk["final_away_score_gp"].astype("Int64"))
                | (chk["home_tricode"] != chk["home_tricode_gp"])
                | (chk["away_tricode"] != chk["away_tricode_gp"])
            ).fillna(True).sum()
        )
        gp_dates = pd.to_datetime(chk["game_date_gp"]).dt.strftime("%Y-%m-%d")
        date_diffs = int((chk["game_date"] != gp_dates).sum())
        audit["games_parquet_crosscheck_diffs"] = score_diffs
        audit["games_parquet_date_diffs"] = date_diffs

    return games, audit


def _extract_nba_person_name_map(pbp_path: Path) -> dict[int, str]:
    """Extract ``person_id -> full_name`` from ramirobentes 2025-26 PBP parquet."""
    pbp = pd.read_parquet(
        pbp_path,
        columns=["player1_name", "player2_name", "player3_name", "lineup_home", "lineup_away"],
    )
    pat = re.compile(r"^(\d+)\s+(.+)$")
    name_map: dict[int, str] = {}
    for col in ("player1_name", "player2_name", "player3_name"):
        for val in pbp[col].dropna().unique():
            m = pat.match(str(val).strip())
            if m:
                name_map[int(m.group(1))] = m.group(2).strip()
    for col in ("lineup_home", "lineup_away"):
        for val in pbp[col].dropna().unique():
            for part in str(val).split(", "):
                m = pat.match(part.strip())
                if m:
                    name_map[int(m.group(1))] = m.group(2).strip()
    return name_map


def load_nba_actuals(
    games_df: pd.DataFrame,
    player_games_path: Path = DEFAULT_NBA_PLAYER_GAMES,
    ramirobentes_pbp_path: Path = DEFAULT_NBA_RAMIROBENTES_PBP,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Build 2025-26 regular-season NBA player-game actuals with full names and game context."""
    pg = pd.read_parquet(player_games_path)
    pg25 = pg[pg["season"] == "2025-26"].copy()
    name_map = _extract_nba_person_name_map(ramirobentes_pbp_path)
    pg25["player_name"] = pg25["person_id"].astype(int).map(name_map)
    missing_name_rows = int(pg25["player_name"].isna().sum())
    missing_name_with_minutes = int((pg25["player_name"].isna() & (pg25["minutes"] > 0)).sum())

    pg25 = pg25[pg25["player_name"].notna()].copy()
    pg25["player_norm"] = pg25["player_name"].map(normalize_player_name)
    pg25["team_norm"] = pg25["team"].map(lambda x: normalize_team("nba", x))
    pg25["pra"] = pg25["pts"] + pg25["reb"] + pg25["ast"]
    pg25["ra"] = pg25["reb"] + pg25["ast"]

    merged = pg25.merge(
        games_df[[
            "game_id", "game_date", "home_norm", "away_norm",
            "final_home_score", "final_away_score", "game_total",
        ]],
        on="game_id",
        how="inner",
    )
    is_home = merged["team_norm"] == merged["home_norm"]
    merged["team_margin"] = np.where(
        is_home,
        merged["final_home_score"] - merged["final_away_score"],
        merged["final_away_score"] - merged["final_home_score"],
    )
    audit = {
        "player_games_raw_2025_26": int(len(pg[pg["season"] == "2025-26"])),
        "non_playing_ids_without_name": missing_name_rows,
        "missing_name_with_minutes_gt_0": missing_name_with_minutes,
        "player_games_named": int(len(merged)),
        "unique_games": int(merged["game_id"].nunique()),
        "name_source": str(ramirobentes_pbp_path),
    }
    return merged, audit


def load_nfl_actuals_2025(
    start_date: str = DEFAULT_NFL_START,
    end_date: str = DEFAULT_NFL_END,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Download nflverse 2025 ``player_stats`` + ``schedules`` via ``nfl.data.nflverse``."""
    import io

    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from nfl.data.nflverse import NflverseClient

    client = NflverseClient()
    ps_bytes = client.get_bytes(NFLVERSE_PLAYER_STATS_2025_URL)
    if ps_bytes is None:
        raise RuntimeError(f"nflverse player_stats asset not found: {NFLVERSE_PLAYER_STATS_2025_URL}")
    sched_bytes = client.get_bytes(NFLVERSE_SCHEDULES_URL)
    if sched_bytes is None:
        raise RuntimeError(f"nflverse schedules asset not found: {NFLVERSE_SCHEDULES_URL}")

    ps = pd.read_parquet(io.BytesIO(ps_bytes))
    sched = pd.read_parquet(io.BytesIO(sched_bytes))

    att_col = "attempts" if "attempts" in ps.columns else "passing_attempts"
    name_col = "player_display_name" if "player_display_name" in ps.columns else "player_name"

    ps25 = ps[ps["season"] == 2025].copy()
    if "season_type" in ps25.columns:
        ps25 = ps25[ps25["season_type"].astype(str).str.upper() == "REG"].copy()
    null_id_rows = int(ps25["player_id"].isna().sum()) if "player_id" in ps25.columns else 0
    if "player_id" in ps25.columns:
        ps25 = ps25[ps25["player_id"].notna()].copy()

    # Build (season, week, team_norm) -> (game_date, game_id) from regular-season schedules.
    sc25 = sched[sched["season"] == 2025].copy()
    if "game_type" in sc25.columns:
        sc25 = sc25[sc25["game_type"].astype(str).str.upper() == "REG"].copy()
    sc25["game_date"] = sc25["gameday"].astype(str).str[:10]
    home_map = sc25[["season", "week", "home_team", "game_date", "game_id"]].rename(
        columns={"home_team": "team_raw"}
    )
    away_map = sc25[["season", "week", "away_team", "game_date", "game_id"]].rename(
        columns={"away_team": "team_raw"}
    )
    team_sched = pd.concat([home_map, away_map], ignore_index=True)
    team_sched["team_norm"] = team_sched["team_raw"].map(lambda x: normalize_team("nfl", x))
    team_sched = team_sched.drop_duplicates(subset=["season", "week", "team_norm"], keep="first")

    ps25["team_norm"] = ps25["team"].map(lambda x: normalize_team("nfl", x))
    ps25["player_name"] = ps25[name_col].astype(str)
    ps25["player_norm"] = ps25["player_name"].map(normalize_player_name)
    ps25["attempts"] = pd.to_numeric(ps25[att_col], errors="coerce").fillna(0.0)
    ps25["completions"] = pd.to_numeric(ps25["completions"], errors="coerce").fillna(0.0)
    ps25["passing_yards"] = pd.to_numeric(ps25["passing_yards"], errors="coerce").fillna(0.0)

    # Parent patch, Dec 29, 2026: nflverse player_stats also carries a game_id
    # column; without dropping it the merge suffixes both copies (game_id_x /
    # game_id_y) and merged["game_id"] raises KeyError. The schedules game_id
    # (the join-verified one) is kept.
    ps25 = ps25.drop(columns=["game_id"], errors="ignore")
    merged = ps25.merge(
        team_sched[["season", "week", "team_norm", "game_date", "game_id"]],
        on=["season", "week", "team_norm"],
        how="inner",
    )
    merged = merged[
        (merged["game_date"] >= start_date) & (merged["game_date"] <= end_date)
    ].copy()
    # Keep passers with at least one passing attempt (or QB rows).
    merged = merged[merged["attempts"] > 0].copy()

    audit = {
        "player_stats_url": NFLVERSE_PLAYER_STATS_2025_URL,
        "schedules_url": NFLVERSE_SCHEDULES_URL,
        "attempts_column_used": att_col,
        "name_column_used": name_col,
        "null_player_id_team_rows_dropped": null_id_rows,
        "qb_passer_games_in_window": int(len(merged)),
        "unique_games": int(merged["game_id"].nunique()),
        "window": [start_date, end_date],
    }
    return merged, audit


def load_bp_series(series_id: str, start: str, end: str) -> pd.DataFrame:
    if str(DEFAULT_BP_READER_DIR) not in sys.path:
        sys.path.insert(0, str(DEFAULT_BP_READER_DIR))
    import reader as bp_reader  # type: ignore

    return bp_reader.load(series_id, start, end)


# ---- Report & markdown rendering -------------------------------------------------------

def render_audit_queue_note(result: Mapping[str, Any]) -> str:
    """Render ``w_c2_audit_queue_note.md`` from the structured result dict."""
    lines: list[str] = [
        "# W-C2 Contest SGP Witness Check (OPS-229) — Audit Queue Note",
        "",
        f"- **Run timestamp (UTC):** `{result['generated_at_utc']}`",
        f"- **Status:** Premise-corrected witness check (no engine rates exist)",
        f"- **Audit queue placement:** {FLEET_D5_QUEUE_LINE}",
        "",
        "## Premise Gap (Measured Fact)",
        "",
        PREMISE_GAP_SUMMARY,
        "",
        f"**Circuit-breaker:** {CIRCUIT_BREAKER_SENTENCE}",
        "",
        "## Witness Table",
        "",
        "*(OPS-128 reads come from `ev/data/sgp_market_implied_v1.csv` and are labeled as the **OPS-128 (MAK-02) table**, never as OPS-229.)*",
        "",
        "| Family | Sport | Internal Rate (95% CI) | n (games) | SGPLab Last-50 | Div (pp) | Join Miss Rate | OPS-128 (MAK-02) table | Engine | Tier 1 | Tier 2 | Label(s) |",
        "|---|---|---:|---:|---:|---:|---:|---|---:|---|---|---|",
    ]
    for row in result["families"]:
        ir = row["internal_rate"]
        ci = row["internal_ci"]
        if ir is not None and ci["ci_low"] is not None and ci["ci_high"] is not None:
            ir_s = f"{ir:.4f} [{ci['ci_low']:.4f}, {ci['ci_high']:.4f}]"
        else:
            ir_s = "N/A"
        div_s = f"{row['divergence_pp']:+.2f}" if row["divergence_pp"] is not None else "N/A"
        mr = row["join_stats"]["miss_rate"]
        mr_s = f"{mr * 100:.1f}%" if mr is not None else "N/A"
        o = row["ops128"]
        if o["status"] == "PRESENT":
            o_s = (
                f"n_ours={o['n_ours']}, rho_ours={o['rho_ours']:.4f}, "
                f"allowance_ours={o['allowance_ours']:.4f}"
            )
        else:
            o_s = "ABSENT"
        labels_s = ", ".join(row["labels"])
        lines.append(
            f"| {row['display_name']} | {row['sport'].upper()} | {ir_s} | "
            f"{row['internal_n']} ({row['internal_n_games']}) | {row['sgplab_rate']:.2f} | "
            f"{div_s} | {mr_s} | {o_s} | null | {row['tier1']} | {row['tier2']} | {labels_s} |"
        )

    lines.extend([
        "",
        "## Method & Aggregation Notes",
        "",
        f"- **Pooling difference:** {POOLING_DIFFERENCE_NOTE}",
        "- **SGPLab witness citation:** " + SGPLAB_SOURCE_CITATION,
        "- **Confidence intervals:** Game-clustered bootstrap 95% CI via `common_stats.clustered_bootstrap_ci`.",
        "- **Push & join policy:** Pushes (`actual == line`, or `team_margin + team_spread == 0`) are excluded per family. "
        "BP props are joined on `(game_date, team, normalized_player_name)` with generational suffix/accent stripping, "
        "plus an audited event-pair fallback (`actual.team in {bp_away, bp_home}`) because BP's `team` column reflects "
        "the player's current team rather than his game-date team. Families with miss rate >10% receive `JOIN_RISK`.",
        "- **Spread cover sign convention:** BettingPros `line` on `side='home'` is the home team's handicap "
        "(negative for favorite); away lines are negated to orient to home. Cover iff `team_margin + team_spread_line > 0`.",
        "- **Manifest ID note:** NBA PRA lives at `nba/props/points-assists-rebounds` in BettingPros library v1 (not `points-rebounds-assists`).",
        "- **Label semantics:** `WITNESS_DIVERGENCE` flags `|internal - sgplab| > 5pp` with `internal_n >= 30`; "
        "it is a **witness-vs-witness flag only**, explicitly NOT the ruling's Tier 1 (because the engine side does not exist).",
        "",
        "## Join Miss Diagnostics",
        "",
        "| Family | Candidates | Exact Team | Event-Pair Fallback | Unmatched Misses | Miss Rate | Pushes Excl. |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for row in result["families"]:
        js = row["join_stats"]
        mr = js["miss_rate"]
        mr_s = f"{mr * 100:.2f}%" if mr is not None else "N/A"
        lines.append(
            f"| {row['display_name']} | {js['candidate_player_games']} | "
            f"{js['matched_exact_team']} | {js['matched_event_pair_fallback']} | "
            f"{js['join_misses']} | {mr_s} | {js['pushes_excluded']} |"
        )
    lines.append("")
    return "\n".join(lines)


def build_result_payload(
    family_results: Sequence[dict[str, Any]],
    method_statement: Mapping[str, Any],
    *,
    generated_at_utc: str | None = None,
) -> dict[str, Any]:
    ts = generated_at_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "audit": "W-C2",
        "title": "Contest SGP witness check (OPS-229), premise-corrected",
        "generated_at_utc": ts,
        "premise_gap": PREMISE_GAP_SUMMARY,
        "circuit_breaker": CIRCUIT_BREAKER_SENTENCE,
        "audit_queue_placement": FLEET_D5_QUEUE_LINE,
        "ops128_source_label": OPS128_SOURCE_LABEL,
        "sgplab_source": SGPLAB_SOURCE_CITATION,
        "pooling_difference_note": POOLING_DIFFERENCE_NOTE,
        "method_statement": dict(method_statement),
        "families": list(family_results),
    }


def write_outputs(out_dir: Path, result: Mapping[str, Any]) -> tuple[Path, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "w_c2_result.json"
    md_path = out_dir / "w_c2_audit_queue_note.md"
    json_path.write_text(json.dumps(result, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    md_path.write_text(render_audit_queue_note(result), encoding="utf-8")
    return json_path, md_path


def run_live(args: argparse.Namespace) -> dict[str, Any]:
    ops128_table = load_ops128_table(Path(args.ops128_csv))

    nba_games, nba_games_audit = load_nba_games_from_events(
        events_dir=Path(args.nba_events_dir),
        games_parquet_path=Path(args.nba_games_parquet),
    )
    nba_actuals, nba_actuals_audit = load_nba_actuals(
        nba_games,
        player_games_path=Path(args.nba_player_games),
        ramirobentes_pbp_path=Path(args.nba_pbp_names),
    )

    nba_prop_ids = sorted({
        f.leg1_series for f in FAMILIES if f.sport == "nba"
    } | {
        f.leg2_series for f in FAMILIES if f.sport == "nba" and f.leg2_kind == "prop"
    })
    nba_game_ids = sorted({
        (f.leg2_series, f.leg2_kind)
        for f in FAMILIES
        if f.sport == "nba" and f.leg2_kind in {"spread", "total"}
    })

    bp_props: dict[str, pd.DataFrame] = {}
    bp_games: dict[str, pd.DataFrame] = {}
    bp_row_counts: dict[str, int] = {}

    for sid in nba_prop_ids:
        raw = load_bp_series(sid, args.nba_start, args.nba_end)
        bp_row_counts[sid] = int(len(raw))
        bp_props[sid] = aggregate_bp_prop_main_lines(raw, "nba")

    for sid, mkt in nba_game_ids:
        raw = load_bp_series(sid, args.nba_start, args.nba_end)
        bp_row_counts[sid] = int(len(raw))
        bp_games[sid] = aggregate_bp_game_main_lines(raw, mkt, sport="nba")

    nfl_actuals, nfl_actuals_audit = load_nfl_actuals_2025(
        start_date=args.nfl_start,
        end_date=args.nfl_end,
    )
    nfl_prop_ids = sorted({
        f.leg1_series for f in FAMILIES if f.sport == "nfl"
    } | {
        f.leg2_series for f in FAMILIES if f.sport == "nfl" and f.leg2_kind == "prop"
    })
    for sid in nfl_prop_ids:
        raw = load_bp_series(sid, args.nfl_start, args.nfl_end)
        bp_row_counts[sid] = int(len(raw))
        bp_props[sid] = aggregate_bp_prop_main_lines(raw, "nfl")

    family_results = [
        evaluate_family(
            spec,
            bp_props,
            bp_games,
            nba_actuals if spec.sport == "nba" else nfl_actuals,
            ops128_table,
            n_boot=args.n_boot,
            seed=args.seed,
        )
        for spec in FAMILIES
    ]

    method_statement = {
        "nba_window": [args.nba_start, args.nba_end],
        "nba_games_audit": nba_games_audit,
        "nba_actuals_audit": nba_actuals_audit,
        "nfl_window": [args.nfl_start, args.nfl_end],
        "nfl_actuals_audit": nfl_actuals_audit,
        "bp_raw_row_counts": bp_row_counts,
        "ops128_csv_path": str(args.ops128_csv),
        "bootstrap": {
            "method": "game-clustered bootstrap percentile 95% CI (common_stats.clustered_bootstrap_ci)",
            "n_boot": args.n_boot,
            "seed": args.seed,
        },
        "main_line_rule": "median across books (per-book median first) on is_main==True rows, excluding open/consensus",
        "join_rule": "(game_date, team_norm, player_norm) primary + event-pair fallback for stale BP team column",
        "spread_cover_convention": "home_spread = line when side=='home', -line when side=='away'; cover iff team_margin + team_spread_line > 0 (push excluded)",
    }
    return build_result_payload(family_results, method_statement)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="W-C2 contest SGP witness check (OPS-229), premise-corrected."
    )
    ap.add_argument("--out", required=True, help="Output directory for JSON and audit-queue MD note.")
    ap.add_argument("--nba-start", default=DEFAULT_NBA_START)
    ap.add_argument("--nba-end", default=DEFAULT_NBA_END)
    ap.add_argument("--nfl-start", default=DEFAULT_NFL_START)
    ap.add_argument("--nfl-end", default=DEFAULT_NFL_END)
    ap.add_argument("--nba-player-games", default=str(DEFAULT_NBA_PLAYER_GAMES))
    ap.add_argument("--nba-events-dir", default=str(DEFAULT_NBA_EVENTS_DIR))
    ap.add_argument("--nba-games-parquet", default=str(DEFAULT_NBA_GAMES_PARQUET))
    ap.add_argument("--nba-pbp-names", default=str(DEFAULT_NBA_RAMIROBENTES_PBP))
    ap.add_argument("--ops128-csv", default=str(DEFAULT_OPS128_CSV))
    ap.add_argument("--n-boot", type=int, default=BOOTSTRAP_REPS)
    ap.add_argument("--seed", type=int, default=BOOTSTRAP_SEED)
    return ap.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    result = run_live(args)
    json_path, md_path = write_outputs(Path(args.out), result)
    print(f"W-C2 wrote {json_path} and {md_path}")
    for row in result["families"]:
        ir = f"{row['internal_rate']:.4f}" if row["internal_rate"] is not None else "N/A"
        dv = f"{row['divergence_pp']:+.2f}pp" if row["divergence_pp"] is not None else "N/A"
        print(
            f"  {row['family_id']:32s} n={row['internal_n']:5d} "
            f"int={ir:>6s} sgplab={row['sgplab_rate']:.2f} div={dv:>8s} "
            f"labels={','.join(row['labels'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
