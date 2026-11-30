"""build_frame.py: Construct primary and secondary evaluation frames for RES-13.

Produces:
- frame_primary.csv
- frame_secondary_counts.json
- frame_stats.json
"""

from __future__ import annotations

import argparse
import datetime
import glob
import json
import os
from collections import defaultdict
from typing import Any, Optional

import pandas as pd

from common import is_availability_relevant, norm_name


WINDOW_START = "2021-10-19"
WINDOW_END = "2026-11-11"


def load_archive_players(rotowire_dir: str) -> dict[str, dict[str, Any]]:
    """Load all archive players and their availability-relevant prose items.

    Returns dict mapping norm_name -> {
        'player': original_name,
        'rotowire_id': int,
        'items': list of dicts with published_date, headline, body, file_order
    }
    """
    archive: dict[str, dict[str, Any]] = {}
    pattern = os.path.join(rotowire_dir, "*.jsonl")
    files = sorted(glob.glob(pattern))

    for path in files:
        fname = os.path.basename(path)
        rw_id = int(fname.split(".")[0])
        with open(path, "r", encoding="utf-8") as f:
            for idx, line in enumerate(f):
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                name = rec.get("player", "")
                norm = norm_name(name)
                if not norm:
                    continue

                if norm not in archive:
                    archive[norm] = {
                        "player": name,
                        "rotowire_id": rw_id,
                        "items": [],
                    }

                headline = rec.get("headline", "")
                body = rec.get("body", "")
                pub_date = rec.get("published_date", "")

                if is_availability_relevant(headline, body):
                    archive[norm]["items"].append(
                        {
                            "published_date": pub_date,
                            "headline": headline,
                            "body": body,
                            "file_order": idx,
                        }
                    )

    return archive


def build_team_schedule(
    df_games: pd.DataFrame,
) -> tuple[dict[tuple[str, str], Optional[str]], dict[str, dict[str, str]]]:
    """Build mapping of (team_abbr, game_id) -> prev_game_id for regular season games,

    and game_id -> {'away_abbr': ..., 'home_abbr': ..., 'matchup': ...}.
    Ordered by (et_date, master_date, game_id) per Amendment 1.
    """
    # Sort games by (et_date, master_date, game_id)
    if "et_date" in df_games.columns and "master_date" in df_games.columns:
        games_sorted = df_games.sort_values(["et_date", "master_date", "game_id"])
    else:
        games_sorted = df_games.sort_values(["date", "game_id"])

    game_info: dict[str, dict[str, str]] = {}
    team_games: dict[str, list[str]] = defaultdict(list)

    for _, row in games_sorted.iterrows():
        gid = str(row["game_id"])
        away = str(row["away_abbr"])
        home = str(row["home_abbr"])
        matchup = f"{away}@{home}"
        game_info[gid] = {
            "away_abbr": away,
            "home_abbr": home,
            "matchup": matchup,
        }
        team_games[away].append(gid)
        team_games[home].append(gid)

    prev_game_map: dict[tuple[str, str], Optional[str]] = {}
    for team, gids in team_games.items():
        prev_gid = None
        for gid in gids:
            prev_game_map[(team, gid)] = prev_gid
            prev_gid = gid

    return prev_game_map, game_info


def run_build_frame(
    data_dir: str = "data",
    output_dir: str = ".",
    et_dates_path: Optional[str] = None,
) -> dict[str, Any]:
    rotowire_dir = os.path.join(data_dir, "rotowire_parsed")
    archive = load_archive_players(rotowire_dir)
    print(f"Loaded {len(archive)} archive players from {rotowire_dir}")

    # Load game_et_dates mapping
    if et_dates_path is None:
        et_dates_path = os.path.join(data_dir, "game_et_dates.csv")

    et_date_map: dict[str, str] = {}
    master_date_map: dict[str, str] = {}
    if os.path.exists(et_dates_path):
        df_et = pd.read_csv(et_dates_path, low_memory=False)
        for _, r in df_et.iterrows():
            gid = str(r["game_id"])
            et_date_map[gid] = str(r["et_date"])
            master_date_map[gid] = str(r["master_date"])
        print(f"Loaded {len(et_date_map)} game ET date mappings from {et_dates_path}")

    # Load games_master
    games_path = os.path.join(data_dir, "games_master.csv")
    df_games = pd.read_csv(games_path, low_memory=False)
    # Regular season only
    df_games = df_games[
        df_games["season_type"].astype(str).str.contains("Regular", na=False)
    ].copy()

    # Map et_date and master_date
    gids_games = df_games["game_id"].astype(str)
    if et_date_map:
        df_games["et_date"] = gids_games.map(lambda g: et_date_map.get(g)).fillna(df_games["date"].astype(str))
        df_games["master_date"] = gids_games.map(lambda g: master_date_map.get(g)).fillna(df_games["date"].astype(str))
    else:
        df_games["et_date"] = df_games["date"].astype(str)
        df_games["master_date"] = df_games["date"].astype(str)

    # Window filter on et_date in [WINDOW_START, WINDOW_END]
    df_games = df_games[
        (df_games["et_date"] >= WINDOW_START) & (df_games["et_date"] <= WINDOW_END)
    ]
    prev_game_map, game_info = build_team_schedule(df_games)

    # Load player boxscores
    box_path = os.path.join(data_dir, "player_boxscores_master.csv")
    df_box = pd.read_csv(box_path, low_memory=False)
    df_box = df_box[
        df_box["season_type"].astype(str).str.contains("Regular", na=False)
    ].copy()

    gids_box = df_box["game_id"].astype(str)
    if et_date_map:
        df_box["et_date"] = gids_box.map(lambda g: et_date_map.get(g)).fillna(df_box["date"].astype(str))
        df_box["master_date"] = gids_box.map(lambda g: master_date_map.get(g)).fillna(df_box["date"].astype(str))
    else:
        df_box["et_date"] = df_box["date"].astype(str)
        df_box["master_date"] = df_box["date"].astype(str)

    # Window filter on et_date in [WINDOW_START, WINDOW_END]
    df_box = df_box[
        (df_box["et_date"] >= WINDOW_START) & (df_box["et_date"] <= WINDOW_END)
    ]

    total_box_rows = len(df_box)
    df_box["norm_name"] = df_box["name"].map(norm_name)

    # Fast lookup for player played status: (norm_name, game_id) -> played == True
    player_played_map: dict[tuple[str, str], bool] = {}
    for row in df_box.itertuples():
        player_played_map[(row.norm_name, str(row.game_id))] = (row.played is True or row.played == 1 or str(row.played).lower() == "true")

    # Filter boxscores to archive players
    df_box_arch = df_box[df_box["norm_name"].isin(archive)].copy()
    archive_box_rows = len(df_box_arch)
    print(f"Archive player boxscore rows in window: {archive_box_rows}")

    primary_rows: list[dict[str, Any]] = []
    secondary_sits = 0
    secondary_total = 0

    flagged_g2_g1_count = 0
    no_prev_game_count = 0
    not_played_prev_count = 0

    season_breakdown: dict[str, dict[str, int]] = defaultdict(
        lambda: {"box_rows": 0, "flagged": 0, "primary": 0, "primary_sits": 0}
    )

    for row in df_box_arch.itertuples():
        norm = row.norm_name
        p_info = archive[norm]
        items = p_info["items"]
        et_date_str = str(row.et_date)
        master_date_str = str(row.master_date)
        season = str(row.season_year)
        season_breakdown[season]["box_rows"] += 1

        et_date = datetime.date.fromisoformat(et_date_str)
        et_minus_1 = (et_date - datetime.timedelta(days=1)).isoformat()
        et_minus_2 = (et_date - datetime.timedelta(days=2)).isoformat()

        # Find items in [et_date-2, et_date-1] and [et_date-2, et_date]
        items_g2_g1 = []
        has_g2_g0 = False

        for it in items:
            p_date = it["published_date"]
            if et_minus_2 <= p_date <= et_minus_1:
                items_g2_g1.append(it)
                has_g2_g0 = True
            elif p_date == et_date_str:
                has_g2_g0 = True

        is_sit = (row.played is not True and row.played != 1 and str(row.played).lower() != "true")

        if has_g2_g0:
            secondary_total += 1
            if is_sit:
                secondary_sits += 1

        if items_g2_g1:
            flagged_g2_g1_count += 1
            season_breakdown[season]["flagged"] += 1

            # Check walk-forward "played previous team game"
            gid = str(row.game_id)
            team = str(row.team_abbr)
            prev_gid = prev_game_map.get((team, gid))

            if prev_gid is None:
                no_prev_game_count += 1
                played_prev = False
            else:
                played_prev = player_played_map.get((norm, prev_gid), False)
                if not played_prev:
                    not_played_prev_count += 1

            if played_prev:
                # Select the most recent item in [et_date-2, et_date-1]
                # Ties broken by highest file_order
                items_g2_g1.sort(
                    key=lambda x: (x["published_date"], x["file_order"]),
                    reverse=True,
                )
                chosen_item = items_g2_g1[0]

                g_meta = game_info.get(gid, {})
                away_abbr = g_meta.get("away_abbr", "")
                home_abbr = g_meta.get("home_abbr", "")
                matchup = g_meta.get("matchup", f"{team}@OPP")
                opponent_abbr = away_abbr if team == home_abbr else home_abbr

                primary_rows.append(
                    {
                        "player": p_info["player"],
                        "rotowire_id": p_info["rotowire_id"],
                        "game_id": gid,
                        "game_date": et_date_str,
                        "master_date": master_date_str,
                        "team_abbr": team,
                        "opponent_abbr": opponent_abbr,
                        "matchup": matchup,
                        "item_date": chosen_item["published_date"],
                        "item_headline": chosen_item["headline"],
                        "item_body": chosen_item["body"],
                        "n_items_window": len(items_g2_g1),
                    }
                )
                season_breakdown[season]["primary"] += 1
                if is_sit:
                    season_breakdown[season]["primary_sits"] += 1

    df_primary = pd.DataFrame(primary_rows)
    primary_csv_path = os.path.join(output_dir, "frame_primary.csv")
    df_primary.to_csv(primary_csv_path, index=False)
    print(f"Wrote {len(df_primary)} primary rows to {primary_csv_path}")

    # Secondary counts
    secondary_counts = {
        "secondary_total_player_games": secondary_total,
        "secondary_sits": secondary_sits,
        "secondary_realized_sit_rate": (
            round(secondary_sits / secondary_total, 4) if secondary_total else 0.0
        ),
        "definition": "Window [g-2, g], all regular-season player-games for 258 archive players",
    }
    sec_path = os.path.join(output_dir, "frame_secondary_counts.json")
    with open(sec_path, "w", encoding="utf-8") as f:
        json.dump(secondary_counts, f, indent=2)
    print(f"Wrote secondary counts to {sec_path}: {secondary_counts}")

    # Funnel stats
    stats = {
        "window": {"start": WINDOW_START, "end": WINDOW_END},
        "archive_players": len(archive),
        "total_regular_season_boxscore_rows": total_box_rows,
        "archive_player_games_total": archive_box_rows,
        "flagged_window_g2_g1": flagged_g2_g1_count,
        "primary_new_risk_count": len(df_primary),
        "excluded_no_previous_team_game": no_prev_game_count,
        "excluded_did_not_play_previous_game": not_played_prev_count,
        "primary_realized_sits": sum(
            s["primary_sits"] for s in season_breakdown.values()
        ),
        "primary_realized_sit_rate": round(
            sum(s["primary_sits"] for s in season_breakdown.values())
            / len(df_primary),
            4,
        )
        if len(df_primary)
        else 0.0,
        "per_season_breakdown": dict(season_breakdown),
    }
    stats_path = os.path.join(output_dir, "frame_stats.json")
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print(f"Wrote frame stats to {stats_path}")

    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build RES-13 evaluation frames")
    parser.add_argument("--data-dir", default="data", help="Path to data directory")
    parser.add_argument("--output-dir", default=".", help="Path to output directory")
    parser.add_argument("--et-dates", default=None, help="Path to game_et_dates.csv (defaults to <data-dir>/game_et_dates.csv)")
    args = parser.parse_args()
    run_build_frame(args.data_dir, args.output_dir, args.et_dates)
