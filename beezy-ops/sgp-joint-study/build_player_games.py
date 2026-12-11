"""Stage 2 (vectorized): player-game table from training-era events + possessions
(2022-23..2025-26 regular season).
Outputs: player_games.parquet (game, person, season, team, pts, ast, reb, tpm, minutes)
         assist_pairs.parquet (game, scorer, assister, assisted FG count)
Assists parsed from FG-make descriptions '(Name N AST)'; the name is matched to the
same team-game roster (player_name strings are the same style in descriptions).
Unmatched assists are dropped and counted.
"""
import glob
import numpy as np
import pandas as pd

DATA = "/home/hatch/workspace/beezy/live-sniper-signals/nba/data"
OUT = "/home/hatch/workspace/beezy/sgp-joint-study"
seasons = ["2022-23", "2023-24", "2024-25", "2025-26"]
pg_frames, ap_frames = [], []
report = {}

for season in seasons:
    ef = glob.glob(f"{DATA}/events/season={season}/season_type=regular_season/*.parquet")
    ev = pd.concat([pd.read_parquet(f, columns=[
        "game_id", "event_type", "person_id", "player_name", "team_tricode",
        "description", "points_scored", "ft_made", "reb_is_team"]) for f in ef],
        ignore_index=True)
    ev = ev[ev.person_id.fillna(0) > 0].copy()
    ev["person_id"] = ev.person_id.astype(int)

    base = (ev.sort_values("game_id").drop_duplicates(["game_id", "person_id"])
              [["game_id", "person_id", "team_tricode"]]
              .rename(columns={"team_tricode": "team"}))
    stats = base.set_index(["game_id", "person_id"]).copy()
    stats["pts"] = 0; stats["ast"] = 0; stats["reb"] = 0; stats["tpm"] = 0

    makes = ev[ev.event_type.isin(["FG_MAKE_2PT", "FG_MAKE_3PT"])]
    s = makes.groupby(["game_id", "person_id"]).points_scored.sum()
    stats.loc[s.index, "pts"] += s
    t3 = makes[makes.event_type == "FG_MAKE_3PT"]
    s = t3.groupby(["game_id", "person_id"]).size()
    stats.loc[s.index, "tpm"] += s
    fts = ev[(ev.event_type == "FREE_THROW") & (ev.ft_made == True)]
    s = fts.groupby(["game_id", "person_id"]).size()
    stats.loc[s.index, "pts"] += s
    rebs = ev[(ev.event_type == "REBOUND") & (ev.reb_is_team == False)]
    s = rebs.groupby(["game_id", "person_id"]).size()
    stats.loc[s.index, "reb"] += s

    # assists: extract assister display name from make descriptions
    mk = makes.copy()
    mk["ast_name"] = mk.description.str.extract(r"\(([A-Za-z][A-Za-z .'\-]*) \d+ AST\)", expand=False)
    mk = mk[mk.ast_name.notna()]
    roster = (ev.drop_duplicates(["game_id", "team_tricode", "player_name"])
                [["game_id", "team_tricode", "player_name", "person_id"]]
                .rename(columns={"person_id": "assister_id", "player_name": "ast_name",
                                 "team_tricode": "team_tricode"}))
    merged = mk.merge(roster, on=["game_id", "team_tricode", "ast_name"], how="left")
    n_desc = len(merged)
    merged = merged[merged.assister_id.notna()]
    merged["assister_id"] = merged.assister_id.astype(int)
    report[season] = {"ast_descriptions": int(n_desc), "matched": int(len(merged))}
    s = merged.groupby(["game_id", "assister_id"]).size()
    s.index = pd.MultiIndex.from_arrays([s.index.get_level_values(0), s.index.get_level_values(1)],
                                        names=["game_id", "person_id"])
    stats.loc[s.index, "ast"] += s
    pairs = (merged.groupby(["game_id", "person_id", "assister_id"]).size()
                   .rename("ast_fg").reset_index()
                   .rename(columns={"person_id": "scorer_id"}))
    ap_frames.append(pairs)

    # minutes: explode on-court lists
    pf = glob.glob(f"{DATA}/possessions/season={season}/season_type=regular_season/*.parquet")
    poss = pd.concat([pd.read_parquet(f, columns=[
        "game_id", "duration_seconds", "home_on_court", "away_on_court"]) for f in pf],
        ignore_index=True)
    lists = pd.concat([poss.home_on_court, poss.away_on_court])
    lens = lists.str.len().values
    pids = np.concatenate(lists.values)
    gids = np.repeat(np.concatenate([poss.game_id.values, poss.game_id.values]), lens)
    durs = np.repeat(np.concatenate([poss.duration_seconds.values, poss.duration_seconds.values]), lens)
    mdf = pd.DataFrame({"game_id": gids, "person_id": pids.astype(int), "sec": durs})
    msec = mdf.groupby(["game_id", "person_id"]).sec.sum() / 60.0
    stats = stats.reset_index()
    stats = stats.merge(msec.rename("minutes").reset_index(),
                        on=["game_id", "person_id"], how="left")
    stats["minutes"] = stats.minutes.fillna(0).round(2)
    stats["season"] = season
    pg_frames.append(stats[["game_id", "person_id", "season", "team",
                            "pts", "ast", "reb", "tpm", "minutes"]])
    print(season, "done", len(stats), flush=True)

pg = pd.concat(pg_frames, ignore_index=True)
ap = pd.concat(ap_frames, ignore_index=True)
pg.to_parquet(f"{OUT}/player_games.parquet")
ap.to_parquet(f"{OUT}/assist_pairs.parquet")
print("TOTAL player-games:", len(pg), "| assist-pair rows:", len(ap))
print("assist matching:", report)
print(pg.groupby("season")[["pts", "ast", "reb"]].sum().to_string())
print("minutes sanity:", pg.minutes.describe()[["mean", "max"]].round(1).to_dict())
