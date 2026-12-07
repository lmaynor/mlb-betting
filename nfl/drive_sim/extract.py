"""Day 1a: build the drive-level table from mirrored nflverse PBP + the games table.

One row per (game_id, fixed_drive): start state (yardline, clock, score,
timeouts), terminal outcome in the ruling's 8-outcome vocabulary, points for
each side, duration, and whether the drive opened with a kickoff. Output is
cached as parquet in the lane folder so later stages never re-pull GCS.

    GCS_BUCKET=... python -m nfl.drive_sim.extract
"""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from nfl.data.read import load

log = logging.getLogger("nfl.drive_sim.extract")
OUT_DIR = Path.home() / "workspace" / "beezy" / "nfl-drive-sim" / "data"
SEASONS = list(range(2018, 2026))

OUTCOME_MAP = {
    "Touchdown": "TD_OFF",
    "Field goal": "FG_GOOD",
    "Missed field goal": "FG_MISS",
    "Punt": "PUNT",
    "Turnover": "TURNOVER",
    "Turnover on downs": "DOWNS_FAIL",
    "Opp touchdown": "DEF_TD",
    "Safety": "SAFETY",
    "End of half": "END_HALF",
}

PBP_COLS = [
    "game_id", "season", "week", "play_id", "drive", "fixed_drive", "posteam",
    "defteam", "yardline_100", "qtr", "game_half", "half_seconds_remaining",
    "game_seconds_remaining", "total_home_score", "total_away_score", "wp",
    "home_timeouts_remaining", "away_timeouts_remaining", "fixed_drive_result",
    "play_type",
]


def _alias(t: str) -> str:
    return {"JAC": "JAX", "OAK": "LV", "SD": "LAC", "STL": "LAR", "LA": "LAR",
            "WSH": "WAS"}.get(str(t), str(t))


def build_drives(pbp: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    meta = games.set_index("game_id")[["home_team", "away_team", "gameday"]]
    pbp = pbp.sort_values(["game_id", "play_id"]).copy()
    # Start-of-drive scores come from the row immediately BEFORE the drive's
    # first row (the previous play in the game): if a drive scores on its
    # first play, that play's own row already carries the updated score, so
    # the first scrimmage row would understate the drive's points.
    pbp["prev_home"] = pbp.groupby("game_id")["total_home_score"].shift(1)
    pbp["prev_away"] = pbp.groupby("game_id")["total_away_score"].shift(1)
    first_rows = pbp.drop_duplicates(["game_id", "fixed_drive"], keep="first")
    start_scores = {(r.game_id, r.fixed_drive):
                    (r.prev_home if pd.notna(r.prev_home) else 0.0,
                     r.prev_away if pd.notna(r.prev_away) else 0.0)
                    for r in first_rows.itertuples(index=False)}
    rows = []
    for (gid, fd), g in pbp.groupby(["game_id", "fixed_drive"], sort=False):
        scr = g[g["play_type"].notna() & (g["play_type"] != "kickoff")
                & g["posteam"].notna()]
        if scr.empty:
            continue
        first, last = scr.iloc[0], g.iloc[-1]
        home = meta.at[gid, "home_team"]
        poss = _alias(first["posteam"])
        rows.append({
            "game_id": gid,
            "season": int(first["season"]),
            "gameday": meta.at[gid, "gameday"],
            "fixed_drive": int(fd),
            "posteam": poss,
            "defteam": _alias(first["defteam"]),
            "is_home": poss == home,
            "half": 1 if first["game_half"] == "Half1" else (2 if first["game_half"] == "Half2" else 3),
            "start_yardline_100": float(first["yardline_100"]),
            "start_half_sec": float(first["half_seconds_remaining"]),
            "start_game_sec": float(first["game_seconds_remaining"]),
            "end_game_sec": float(last["game_seconds_remaining"]),
            "score_home_start": float(start_scores[(gid, fd)][0]),
            "score_away_start": float(start_scores[(gid, fd)][1]),
            "score_home_end": float(last["total_home_score"]),
            "score_away_end": float(last["total_away_score"]),
            "to_home_start": float(first["home_timeouts_remaining"]) if pd.notna(first["home_timeouts_remaining"]) else 3.0,
            "to_away_start": float(first["away_timeouts_remaining"]) if pd.notna(first["away_timeouts_remaining"]) else 3.0,
            "wp_start": float(first["wp"]) if pd.notna(first["wp"]) else np.nan,
            "min_yardline_100": float(scr["yardline_100"].min()),
            "outcome_raw": first["fixed_drive_result"],
            "starts_with_kickoff": bool((g["play_type"] == "kickoff").any()),
            "n_plays": int(len(scr)),
        })
    d = pd.DataFrame(rows)
    d = d.sort_values(["gameday", "game_id", "fixed_drive"]).reset_index(drop=True)
    # Points: nflverse score columns sometimes update on the row AFTER the
    # scoring play (which sits in the next drive's group), so a drive's own
    # last row understates its points on ~5% of scoring drives. Compute each
    # drive's points from the NEXT drive's start snapshot instead, closing the
    # last drive of each game against the final score in the schedules table.
    fin = games.set_index("game_id")[["home_score", "away_score"]]
    next_home = d.groupby("game_id")["score_home_start"].shift(-1)
    next_away = d.groupby("game_id")["score_away_start"].shift(-1)
    last_mask = next_home.isna()
    next_home.loc[last_mask] = [fin.at[g, "home_score"] for g in d.loc[last_mask, "game_id"]]
    next_away.loc[last_mask] = [fin.at[g, "away_score"] for g in d.loc[last_mask, "game_id"]]
    d_home = next_home - d["score_home_start"]
    d_away = next_away - d["score_away_start"]
    d["pts_for"] = np.where(d["is_home"], d_home, d_away)
    d["pts_against"] = np.where(d["is_home"], d_away, d_home)
    # unlabelled drives: a game's final drive with no recorded result is a
    # clock-expiry truncation; anything else unlabelled is dropped (2 rows).
    last_drive = d.groupby("game_id")["fixed_drive"].transform("max")
    d.loc[d["outcome_raw"].isna() & (d["fixed_drive"] == last_drive), "outcome_raw"] = "End of half"
    d = d[d["outcome_raw"].notna()].copy()
    d["outcome"] = d["outcome_raw"].map(OUTCOME_MAP)
    d["duration_s"] = d["start_game_sec"] - d["end_game_sec"]
    d["score_diff_start"] = np.where(d["is_home"], d["score_home_start"] - d["score_away_start"],
                                     -(d["score_home_start"] - d["score_away_start"])) * 1.0
    # score_diff from the POSSESSING team's perspective is confusing downstream;
    # store the canonical home-minus-away diff as well.
    d["home_diff_start"] = d["score_home_start"] - d["score_away_start"]
    d = d.sort_values(["gameday", "game_id", "fixed_drive"]).reset_index(drop=True)
    return d


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sched = load("schedules")
    sched = sched[sched["season"].isin(SEASONS) & (sched["game_type"] == "REG")
                  & sched["home_score"].notna()].copy()
    for c in ("home_team", "away_team"):
        sched[c] = sched[c].map(_alias)
    games = sched[["game_id", "season", "week", "gameday", "home_team", "away_team",
                   "home_score", "away_score", "spread_line", "total_line",
                   "home_moneyline", "away_moneyline", "roof", "home_qb_id",
                   "away_qb_id"]].copy()
    games.to_parquet(OUT_DIR / "games.parquet", index=False)
    frames = [load("pbp", seasons=[s], columns=PBP_COLS) for s in SEASONS]
    pbp = pd.concat(frames, ignore_index=True)
    pbp = pbp[pbp["game_id"].isin(set(games["game_id"]))]
    drives = build_drives(pbp, games)
    drives.to_parquet(OUT_DIR / "drives.parquet", index=False)
    log.info("games=%d drives=%d", len(games), len(drives))
    print(f"games={len(games)} drives={len(drives)}")
    print(drives["outcome"].value_counts(dropna=False).to_string())
    print("kickoff-start drives:", int(drives["starts_with_kickoff"].sum()))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
