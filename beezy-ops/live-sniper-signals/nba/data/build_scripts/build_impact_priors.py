#!/usr/bin/env python3
"""Player impact priors from the SportsDataverse nba_player_impact
release (RAPM / adj-RAPM / SPM / BPM / WAR, NBA player-id namespace).

No-lookahead construction: the ratings published for a season are fit
on that full season, so they can only serve as priors for LATER games:
  - regular-season games in season S  <- ratings from season S-1
  - playoff games in season S         <- ratings from season S
    (regular season is complete before the playoffs tip off)
One row per player per target season/stint-type; when a player has
several team stints in the source season, the highest-minutes stint is
kept (documented in DATA_DICTIONARY.md). Players with no prior-season
rating (rookies, returnees) are absent by design.
"""
from pathlib import Path

import pandas as pd

BASE = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba/data")
RAW = BASE / "raw" / "impact"

# file season (ending year) -> season label
LABEL = {2022: "2021-22", 2023: "2022-23", 2024: "2023-24",
         2025: "2024-25", 2026: "2025-26"}
NEXT = {"2021-22": "2022-23", "2022-23": "2023-24", "2023-24": "2024-25",
        "2024-25": "2025-26", "2025-26": "2026-27"}
KEEP = ["player_id", "player_name", "team_abbreviation", "min", "gp",
        "o_rapm", "d_rapm", "rapm", "o_adj_rapm", "d_adj_rapm", "adj_rapm",
        "ospm", "dspm", "spm", "obpm", "dbpm", "bpm", "war",
        "boban_filtered_skill", "boban_projected_rating"]


def load(ending_year):
    df = pd.read_parquet(RAW / f"nba_player_impact_{ending_year}.parquet")
    df = df[df["season_type"] == "Regular Season"].copy()
    df = df.sort_values("min", ascending=False) \
           .drop_duplicates("player_id", keep="first")
    return df[KEEP]


def main():
    frames = []
    for year, src_label in LABEL.items():
        df = load(year)
        # priors for next season's regular season
        nxt = NEXT[src_label]
        a = df.copy()
        a["season"] = nxt
        a["applies_to_season_type"] = "regular_season"
        a["prior_season"] = src_label
        frames.append(a)
        # priors for the same season's playoffs (RS complete by then)
        b = df.copy()
        b["season"] = src_label
        b["applies_to_season_type"] = "playoffs"
        b["prior_season"] = src_label
        frames.append(b)
    out = pd.concat(frames, ignore_index=True)
    out = out.rename(columns={"min": "prior_min", "gp": "prior_gp",
                              "team_abbreviation": "prior_team_abbreviation"})
    out["source"] = "sportsdataverse_nba_player_impact"
    out = out.sort_values(["season", "applies_to_season_type", "player_id"])
    out.to_parquet(BASE / "player_impact_priors.parquet", index=False)
    print(out.groupby(["season", "applies_to_season_type"]).size().to_string())
    print("rows:", len(out))


if __name__ == "__main__":
    main()
