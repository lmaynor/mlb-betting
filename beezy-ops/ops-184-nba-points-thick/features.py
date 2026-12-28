"""Causal rolling feature builder from hoopR NBA player box scores.

Reads hoopR regular-season box scores (season_type == 2) and computes strictly
prior exponentially weighted (halflife=10 games) player and team features per
(game_id, athlete_id), ensuring zero same-game or future-game leakage.

RULE: No market price (line, odds, closing probability) may appear in any
feature or in fitting the distribution's mean/dispersion. Prices are used only
in grade.py / run.py grading joins.
"""

from __future__ import annotations

import glob
import os
import sys
from pathlib import Path
from typing import Iterable, Optional, Sequence, Union

import numpy as np
import pandas as pd

DEFAULT_HOOPR_DIR = Path(
    "/home/hatch/workspace/beezy/modeling-build1-cache/NBA/hoopr/player_boxscores"
)
DEFAULT_SEASONS: tuple[int, ...] = (2022, 2023, 2024, 2025, 2026, 2027)
EWM_HALFLIFE = 10

HOOPR_COLUMNS: list[str] = [
    "game_id",
    "season",
    "game_date",
    "athlete_id",
    "minutes",
    "field_goals_made",
    "field_goals_attempted",
    "three_point_field_goals_made",
    "three_point_field_goals_attempted",
    "free_throws_made",
    "free_throws_attempted",
    "offensive_rebounds",
    "turnovers",
    "points",
    "starter",
    "did_not_play",
    "team_abbreviation",
    "opponent_team_abbreviation",
    "team_score",
    "opponent_team_score",
    "season_type",
]

FEATURE_COLUMNS: list[str] = [
    "min_mean",
    "min_sd",
    "ppm",
    "usage_pm",
    "share3",
    "ftr",
    "fg_pct",
    "pps",
    "starter_rate",
    "dnp_rate",
    "n_prior",
    "pace_team",
    "opp_conc",
    "pm_2ptm",
    "pm_3ptm",
    "pm_ftm",
]


def _default_input_paths(
    boxscore_dir: Union[str, Path] = DEFAULT_HOOPR_DIR,
    seasons: Sequence[int] = DEFAULT_SEASONS,
) -> list[Path]:
    """Return existing hoopR player_box_{season}.parquet paths in season order."""
    base = Path(boxscore_dir)
    paths = [base / f"player_box_{s}.parquet" for s in seasons]
    existing = [p for p in paths if p.exists()]
    if not existing:
        existing = sorted(Path(p) for p in glob.glob(str(base / "player_box_*.parquet")))
    return existing


def load_hoopr_boxscores(
    input_paths: Optional[Iterable[Union[str, Path]]] = None,
    boxscore_dir: Union[str, Path] = DEFAULT_HOOPR_DIR,
) -> pd.DataFrame:
    """Load only needed columns from hoopR boxscore parquets and filter season_type == 2."""
    paths = (
        [Path(p) for p in input_paths]
        if input_paths is not None
        else _default_input_paths(boxscore_dir=boxscore_dir)
    )
    if not paths:
        raise FileNotFoundError(f"No hoopR boxscore parquet files found under {boxscore_dir}")

    frames: list[pd.DataFrame] = []
    for path in paths:
        df = pd.read_parquet(path, columns=HOOPR_COLUMNS)
        df = df[df["season_type"] == 2]
        if not df.empty:
            frames.append(df)

    if not frames:
        return pd.DataFrame(columns=HOOPR_COLUMNS)
    out = pd.concat(frames, ignore_index=True)
    # Coordinator fix (OPS-184 build night): 33 rows in the 2026 hoopR
    # file carry a NaN athlete_id and cannot join or carry state; drop
    # them (they also cannot be priced panel rows, which key on the id).
    return out.dropna(subset=["athlete_id", "game_id"])


def _shifted_ewm_mean(series: pd.Series, group_keys: pd.Series, halflife: int = EWM_HALFLIFE) -> pd.Series:
    """Compute EWM mean on a series strictly shifted by 1 observation within group."""
    if series.empty:
        return pd.Series(dtype=np.float64, index=series.index)
    shifted = series.groupby(group_keys, sort=False).shift(1)
    res = (
        shifted.groupby(group_keys, sort=False)
        .ewm(halflife=halflife, min_periods=1, ignore_na=True)
        .mean()
        .droplevel(0)
    )
    return res.reindex(series.index)


def _shifted_ewm_std(series: pd.Series, group_keys: pd.Series, halflife: int = EWM_HALFLIFE) -> pd.Series:
    """Compute EWM std on a series strictly shifted by 1 observation within group."""
    if series.empty:
        return pd.Series(dtype=np.float64, index=series.index)
    shifted = series.groupby(group_keys, sort=False).shift(1)
    res = (
        shifted.groupby(group_keys, sort=False)
        .ewm(halflife=halflife, min_periods=2, ignore_na=True)
        .std()
        .droplevel(0)
    )
    return res.reindex(series.index)


def _safe_ratio(num: pd.Series, den: pd.Series) -> pd.Series:
    """Divide num by den, returning NaN where den <= 0 or either input is NaN."""
    valid = (den > 0) & num.notna() & den.notna()
    out = pd.Series(np.nan, index=num.index, dtype=np.float64)
    out.loc[valid] = num.loc[valid] / den.loc[valid]
    return out


def compute_team_features(raw_df: pd.DataFrame, halflife: int = EWM_HALFLIFE) -> pd.DataFrame:
    """Compute strictly prior team pace and opponent concession per (game_id, team_abbreviation)."""
    df = raw_df.copy()
    for col in ("field_goals_attempted", "free_throws_attempted", "turnovers", "offensive_rebounds"):
        df[col] = df[col].fillna(0.0).astype(np.float64)

    team_games = (
        df.groupby(
            ["game_id", "game_date", "team_abbreviation", "opponent_team_abbreviation"],
            as_index=False,
        )
        .agg(
            fga=("field_goals_attempted", "sum"),
            fta=("free_throws_attempted", "sum"),
            tov=("turnovers", "sum"),
            oreb=("offensive_rebounds", "sum"),
            opp_pts=("opponent_team_score", "first"),
        )
        .sort_values(["team_abbreviation", "game_date", "game_id"], kind="mergesort")
        .reset_index(drop=True)
    )

    team_games["poss"] = (
        team_games["fga"] + 0.44 * team_games["fta"] + team_games["tov"] - team_games["oreb"]
    )
    poss_valid = team_games["poss"].where(team_games["poss"] > 0.0, np.nan)
    pts_allowed_per_poss = team_games["opp_pts"].astype(np.float64) / poss_valid

    team_keys = team_games["team_abbreviation"]
    team_games["pace_team"] = _shifted_ewm_mean(poss_valid, team_keys, halflife=halflife)
    team_games["team_conc_entering"] = _shifted_ewm_mean(
        pts_allowed_per_poss, team_keys, halflife=halflife
    )

    # Opponent concession entering a game is the defending team's prior concession.
    opp_lookup = team_games[["game_id", "team_abbreviation", "team_conc_entering"]].rename(
        columns={
            "team_abbreviation": "opponent_team_abbreviation",
            "team_conc_entering": "opp_conc",
        }
    )
    team_games = team_games.merge(
        opp_lookup, on=["game_id", "opponent_team_abbreviation"], how="left"
    )
    return team_games[["game_id", "team_abbreviation", "pace_team", "opp_conc"]]


def build_features_from_df(raw_df: pd.DataFrame, halflife: int = EWM_HALFLIFE) -> pd.DataFrame:
    """Compute causal player and team features from an in-memory regular-season boxscore DataFrame."""
    df = raw_df[raw_df["season_type"] == 2].copy()
    df["game_date"] = pd.to_datetime(df["game_date"]).dt.date
    df = df.sort_values(["athlete_id", "game_date", "game_id"], kind="mergesort").reset_index(drop=True)

    team_feats = compute_team_features(df, halflife=halflife)

    dnp_flag = df["did_not_play"].fillna(False).astype(bool)
    minutes_raw = df["minutes"].astype(np.float64)
    active = (~dnp_flag) & minutes_raw.notna() & (minutes_raw > 0.0)

    def _active_series(col: str) -> pd.Series:
        vals = df[col].astype(np.float64)
        return vals.where(active, np.nan)

    min_act = _active_series("minutes")
    pts_act = _active_series("points")
    fgm_act = _active_series("field_goals_made")
    fga_act = _active_series("field_goals_attempted")
    fg3m_act = _active_series("three_point_field_goals_made")
    fg3a_act = _active_series("three_point_field_goals_attempted")
    ftm_act = _active_series("free_throws_made")
    fta_act = _active_series("free_throws_attempted")
    tov_act = _active_series("turnovers")
    starter_act = df["starter"].fillna(False).astype(np.float64).where(active, np.nan)
    dnp_all = dnp_flag.astype(np.float64)

    fg2m_act = (fgm_act - fg3m_act).clip(lower=0.0)
    usage_num_act = fga_act + 0.44 * fta_act + tov_act
    shot_att_act = fga_act + 0.44 * fta_act

    athletes = df["athlete_id"]

    # Ratio-of-EWMs keeps rate stats bounded on low-minute games and ensures
    # 2 * pm_2ptm + 3 * pm_3ptm + pm_ftm == ppm when 2PM + 3PM == FGM.
    ewm_min = _shifted_ewm_mean(min_act, athletes, halflife=halflife)
    ewm_min_sd = _shifted_ewm_std(min_act, athletes, halflife=halflife)
    ewm_pts = _shifted_ewm_mean(pts_act, athletes, halflife=halflife)
    ewm_usage = _shifted_ewm_mean(usage_num_act, athletes, halflife=halflife)
    ewm_fgm = _shifted_ewm_mean(fgm_act, athletes, halflife=halflife)
    ewm_fga = _shifted_ewm_mean(fga_act, athletes, halflife=halflife)
    ewm_fg3m = _shifted_ewm_mean(fg3m_act, athletes, halflife=halflife)
    ewm_fg3a = _shifted_ewm_mean(fg3a_act, athletes, halflife=halflife)
    ewm_fg2m = _shifted_ewm_mean(fg2m_act, athletes, halflife=halflife)
    ewm_ftm = _shifted_ewm_mean(ftm_act, athletes, halflife=halflife)
    ewm_fta = _shifted_ewm_mean(fta_act, athletes, halflife=halflife)
    ewm_shot_att = _shifted_ewm_mean(shot_att_act, athletes, halflife=halflife)

    active_num = active.astype(np.int32)
    n_prior = (
        active_num.groupby(athletes, sort=False)
        .shift(1, fill_value=0)
        .groupby(athletes, sort=False)
        .cumsum()
        .astype(np.int32)
    )

    out = pd.DataFrame(
        {
            "game_id": df["game_id"].astype(np.int64),
            "athlete_id": df["athlete_id"].astype(np.int64),
            "game_date": df["game_date"],
            "team_abbreviation": df["team_abbreviation"],
            "min_mean": ewm_min,
            "min_sd": ewm_min_sd,
            "ppm": _safe_ratio(ewm_pts, ewm_min),
            "usage_pm": _safe_ratio(ewm_usage, ewm_min),
            "share3": _safe_ratio(ewm_fg3a, ewm_fga),
            "ftr": _safe_ratio(ewm_fta, ewm_fga),
            "fg_pct": _safe_ratio(ewm_fgm, ewm_fga),
            "pps": _safe_ratio(ewm_pts, ewm_shot_att),
            "starter_rate": _shifted_ewm_mean(starter_act, athletes, halflife=halflife),
            "dnp_rate": _shifted_ewm_mean(dnp_all, athletes, halflife=halflife),
            "n_prior": n_prior,
            "pm_2ptm": _safe_ratio(ewm_fg2m, ewm_min),
            "pm_3ptm": _safe_ratio(ewm_fg3m, ewm_min),
            "pm_ftm": _safe_ratio(ewm_ftm, ewm_min),
        }
    )

    out = out.merge(team_feats, on=["game_id", "team_abbreviation"], how="left")
    out = out.drop(columns=["team_abbreviation"])

    float_cols = [c for c in FEATURE_COLUMNS if c != "n_prior"]
    for col in float_cols:
        out[col] = out[col].astype(np.float32)

    return out


def build_features(
    input_paths: Optional[Iterable[Union[str, Path]]] = None,
    boxscore_dir: Union[str, Path] = DEFAULT_HOOPR_DIR,
    halflife: int = EWM_HALFLIFE,
) -> pd.DataFrame:
    """Load hoopR regular-season box scores and build strictly causal rolling features."""
    raw = load_hoopr_boxscores(input_paths=input_paths, boxscore_dir=boxscore_dir)
    return build_features_from_df(raw, halflife=halflife)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python features.py <output_parquet_path>")
    out_path = Path(sys.argv[1])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    feats = build_features()
    feats.to_parquet(out_path, index=False)
    print(f"Wrote {len(feats)} feature rows to {out_path}")
