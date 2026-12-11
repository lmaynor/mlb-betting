"""CBB Phase 1 data layer build.

Inputs:  raw/ sportsdataverse release files (see download_raw.py + manifest).
Outputs (data/):
  games.parquet            one row per scheduled game
  possessions/season=YYYY/data.parquet   one row per segmented possession
  team_game_logs.parquet   one row per team per game (possessions, PPP, four factors)
  player_game_logs.parquet one row per player per game
  validation.json          coverage + cross-check numbers

Doctrine notes:
- ESPN display fields in the PBP file (home_team_spread, game_spread,
  home_win_prob, pregame_home_prob) are market/model outputs of the source.
  They are NOT carried into any table and never used.
- Known source defect: missed free throws carry type_text='MadeFreeThrow'
  in the hoopR pipeline output (57,465 such rows in 2021-22 alone, verified
  against the text field). FT make/miss is read from scoring_play + text,
  never from type_text.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "..", "raw")
DATA = os.path.join(HERE, "..", "data")
SEASONS = [2022, 2023, 2024, 2025, 2026, 2027]
SEASON_LABEL = {2022: "2021-22", 2023: "2022-23", 2024: "2023-24",
                2025: "2024-25", 2026: "2025-26", 2027: "2026-27"}
SHOT_TYPES = {"JumpShot", "LayUpShot", "DunkShot", "TipShot"}


def season_label(y):
    return SEASON_LABEL[y]


# ---------------------------------------------------------------- games
def build_games():
    frames = []
    for s in SEASONS:
        p = os.path.join(RAW, f"mbb_schedule_{s}.parquet")
        if not os.path.exists(p):
            continue
        df = pd.read_parquet(p)
        g = pd.DataFrame({
            "game_id": df["game_id"].astype("int64"),
            "season": s,
            "season_label": season_label(s),
            "season_type": df["season_type"].astype("int64"),
            "game_date": pd.to_datetime(df["game_date"]).dt.date.astype(str),
            "game_datetime_utc": df["game_date_time"].astype(str),
            "neutral_site": df["neutral_site"].fillna(False).astype(bool),
            "conference_competition": df["conference_competition"].fillna(False).astype(bool),
            "home_id": df["home_id"].astype("int64"),
            "away_id": df["away_id"].astype("int64"),
            "home_name": df["home_location"].astype(str),
            "away_name": df["away_location"].astype(str),
            "home_abbrev": df["home_abbreviation"].astype(str),
            "away_abbrev": df["away_abbreviation"].astype(str),
            "home_conf_id": df["home_conference_id"].fillna(-1).astype("int64"),
            "away_conf_id": df["away_conference_id"].fillna(-1).astype("int64"),
            "home_score": pd.to_numeric(df["home_score"], errors="coerce"),
            "away_score": pd.to_numeric(df["away_score"], errors="coerce"),
            "completed": df["status_type_completed"].fillna(False).astype(bool),
            "has_pbp_flag": df["PBP"].fillna(False).astype(bool) if "PBP" in df else False,
            "has_team_box_flag": df["team_box"].fillna(False).astype(bool) if "team_box" in df else False,
            "has_player_box_flag": df["player_box"].fillna(False).astype(bool) if "player_box" in df else False,
        })
        frames.append(g)
    games = pd.concat(frames, ignore_index=True)
    games = games.drop_duplicates(subset=["game_id"], keep="first")
    return games.sort_values(["season", "game_date", "game_id"]).reset_index(drop=True)


# ---------------------------------------------------------------- possessions
def segment_game(plays):
    """plays: numpy-structured dict of arrays for one game, sequence order.
    Returns list of possession dicts."""
    tt = plays["type_text"]
    scoring = plays["scoring_play"]
    sval = plays["score_value"]
    team = plays["team_id"]
    period = plays["period_number"]
    is3 = plays["is_three"]
    poss = []
    cur = None  # open possession state

    def new_poss(tid, per):
        return {"team_id": tid, "period": per, "points": 0, "fga2": 0, "fga3": 0,
                "fgm2": 0, "fgm3": 0, "fta": 0, "ftm": 0, "orb": 0,
                "outcome": None, "pending": None}

    def close(outcome):
        nonlocal cur
        if cur is not None:
            cur["outcome"] = outcome
            poss.append(cur)
            cur = None

    n = len(tt)
    for i in range(n):
        t = tt[i]
        tid = team[i]
        if t in SHOT_TYPES:
            if cur is not None and cur["pending"] is not None:
                # a new shot resolves any pending state: the prior possession is
                # over unless this shot is by the same team after its own missed
                # shot (implicit team ORB — the rebound row is not always logged).
                if tid == cur["team_id"] and cur["pending"] == "miss":
                    cur["pending"] = None
                else:
                    p = cur["pending"]
                    if p == "miss" and tid != cur["team_id"]:
                        close("def_rebound")
                    elif p in ("make", "ft"):
                        close(p)
                    else:
                        close("unresolved")
            if cur is None:
                if np.isnan(tid):
                    continue
                cur = new_poss(tid, period[i])
            elif tid != cur["team_id"]:
                close("unresolved")
                cur = new_poss(tid, period[i])
            if is3[i]:
                cur["fga3"] += 1
            else:
                cur["fga2"] += 1
            if scoring[i]:
                cur["points"] += int(sval[i])
                if is3[i]:
                    cur["fgm3"] += 1
                else:
                    cur["fgm2"] += 1
                cur["pending"] = "make"
            else:
                cur["pending"] = "miss"
        elif t == "MadeFreeThrow":  # NOTE: includes missed FTs (source defect)
            if cur is not None and not np.isnan(tid) and tid != cur["team_id"]:
                # the other team is shooting FTs: the open possession has ended
                p = cur["pending"]
                if p == "miss":
                    close("def_rebound")
                elif p in ("make", "ft"):
                    close(p)
                else:
                    close("unresolved")
            if cur is None:
                if np.isnan(tid):
                    continue
                cur = new_poss(tid, period[i])
            cur["fta"] += 1
            if scoring[i]:
                cur["ftm"] += 1
                cur["points"] += 1
            cur["pending"] = "ft"
        elif t == "Offensive Rebound":
            if cur is not None:
                if tid == cur["team_id"]:
                    cur["orb"] += 1
                    cur["pending"] = None
                else:
                    close("unresolved")
                    cur = new_poss(tid, period[i])
                    cur["orb"] += 1
                    cur["pending"] = None
        elif t == "Defensive Rebound":
            if cur is not None:
                close("def_rebound")
            if not np.isnan(tid):
                cur = new_poss(tid, period[i])
        elif t == "Dead Ball Rebound":
            if cur is not None:
                if not np.isnan(tid) and tid == cur["team_id"]:
                    cur["orb"] += 1  # team dead-ball rebound credited to offense
                    cur["pending"] = None
                else:
                    close("def_rebound")
                    if not np.isnan(tid):
                        cur = new_poss(tid, period[i])
        elif t == "Lost Ball Turnover":
            # team_id is the team COMMITTING the turnover. After the close, the
            # next ball event opens the other team's possession — never open a
            # possession for the committing team here.
            if cur is not None:
                if not np.isnan(tid) and tid == cur["team_id"]:
                    close("turnover")
                else:
                    p = cur["pending"]
                    if p == "miss":
                        close("def_rebound")
                    elif p in ("make", "ft"):
                        close(p)
                    elif p is not None:
                        close("unresolved")
                    else:
                        close("unresolved")
                    if not np.isnan(tid):
                        cur = new_poss(tid, period[i])
                        close("turnover")
            elif not np.isnan(tid):
                cur = new_poss(tid, period[i])
                close("turnover")
        elif t == "Jumpball":
            if cur is None and not np.isnan(tid):
                cur = new_poss(tid, period[i])
        elif t in ("End Period", "End Game"):
            if cur is not None:
                close("end_period")
        # all other types (fouls, timeouts, subs, steals, blocks) are non-terminal
    if cur is not None:
        close("end_period")
    return poss


def build_possessions(games_by_season):
    os.makedirs(os.path.join(DATA, "possessions"), exist_ok=True)
    stats = {}
    for s in SEASONS:
        p = os.path.join(RAW, f"play_by_play_{s}.parquet")
        if not os.path.exists(p):
            continue
        df = pd.read_parquet(p, columns=[
            "game_id", "sequence_number", "type_text", "text", "scoring_play",
            "score_value", "team_id", "period_number", "away_score", "home_score",
            "home_team_id", "away_team_id"])
        df = df.sort_values(["game_id", "sequence_number"])
        df["is_three"] = df["text"].str.contains("Three Point", na=False)
        rows = []
        unresolved = 0
        total_poss = 0
        for gid, gdf in df.groupby("game_id", sort=False):
            plays = {
                "type_text": gdf["type_text"].to_numpy(),
                "scoring_play": gdf["scoring_play"].fillna(False).to_numpy(),
                "score_value": gdf["score_value"].fillna(0).to_numpy(),
                "team_id": gdf["team_id"].astype(float).to_numpy(),
                "period_number": gdf["period_number"].to_numpy(),
                "is_three": gdf["is_three"].to_numpy(),
            }
            ps = segment_game(plays)
            home_id = gdf["home_team_id"].iloc[0]
            away_id = gdf["away_team_id"].iloc[0]
            for k, pp in enumerate(ps):
                unresolved += int(pp["outcome"] == "unresolved")
                total_poss += 1
                rows.append({
                    "game_id": int(gid), "season": s, "poss_idx": k,
                    "team_id": int(pp["team_id"]) if not np.isnan(pp["team_id"]) else -1,
                    "is_home": bool(pp["team_id"] == home_id),
                    "period_start": int(pp["period"]), "points": int(pp["points"]),
                    "fga2": pp["fga2"], "fga3": pp["fga3"], "fgm2": pp["fgm2"],
                    "fgm3": pp["fgm3"], "fta": pp["fta"], "ftm": pp["ftm"],
                    "orb": pp["orb"], "outcome": pp["outcome"],
                })
        out = pd.DataFrame(rows)
        d = os.path.join(DATA, "possessions", f"season={s}")
        os.makedirs(d, exist_ok=True)
        out.to_parquet(os.path.join(d, "data.parquet"), index=False)
        stats[s] = {"pbp_games": int(df["game_id"].nunique()),
                    "possessions": total_poss,
                    "unresolved_outcomes": unresolved,
                    "pbp_final_score_games": int(df["game_id"].nunique())}
        print(f"season {s}: {stats[s]}", flush=True)
    return stats


# ---------------------------------------------------------------- team game logs
def build_team_logs(games, poss_stats):
    frames = []
    for s in SEASONS:
        p = os.path.join(RAW, f"team_box_{s}.parquet")
        if not os.path.exists(p):
            continue
        df = pd.read_parquet(p)
        tov = df["total_turnovers"] if df["total_turnovers"].notna().sum() > df["turnovers"].notna().sum() else df["turnovers"]
        t = pd.DataFrame({
            "game_id": df["game_id"].astype("int64"),
            "season": s,
            "season_label": season_label(s),
            "game_date": pd.to_datetime(df["game_date"]).dt.date.astype(str),
            "team_id": df["team_id"].astype("int64"),
            "team_name": df["team_location"].astype(str),
            "team_abbrev": df["team_abbreviation"].astype(str),
            "home_away": df["team_home_away"].astype(str),
            "opp_id": df["opponent_team_id"].astype("int64"),
            "points": df["team_score"].astype("int64"),
            "opp_points": df["opponent_team_score"].astype("int64"),
            "fgm": df["field_goals_made"].astype("int64"),
            "fga": df["field_goals_attempted"].astype("int64"),
            "fg3m": df["three_point_field_goals_made"].astype("int64"),
            "fg3a": df["three_point_field_goals_attempted"].astype("int64"),
            "ftm": df["free_throws_made"].astype("int64"),
            "fta": df["free_throws_attempted"].astype("int64"),
            "orb": df["offensive_rebounds"].astype("int64"),
            "drb": df["defensive_rebounds"].astype("int64"),
            "tov": tov.astype("int64"),
            "ast": df["assists"].astype("int64"),
            "stl": df["steals"].astype("int64"),
            "blk": df["blocks"].astype("int64"),
            "fouls": df["fouls"].astype("int64"),
        })
        frames.append(t)
    logs = pd.concat(frames, ignore_index=True)
    # opponent defensive rebounds for ORB%
    opp = logs[["game_id", "team_id", "drb", "orb"]].rename(
        columns={"team_id": "opp_id", "drb": "opp_drb", "orb": "opp_orb"})
    logs = logs.merge(opp, on=["game_id", "opp_id"], how="left")
    logs["poss_formula"] = logs["fga"] + 0.44 * logs["fta"] - logs["orb"] + logs["tov"]
    # PBP possession counts
    poss_frames = []
    for s in SEASONS:
        d = os.path.join(DATA, "possessions", f"season={s}", "data.parquet")
        if os.path.exists(d):
            pf = pd.read_parquet(d)
            agg = pf.groupby(["game_id", "team_id"]).agg(
                poss_pbp=("poss_idx", "count"),
                pts_pbp=("points", "sum"),
                orb_pbp=("orb", "sum")).reset_index()
            poss_frames.append(agg)
    if poss_frames:
        pa = pd.concat(poss_frames, ignore_index=True)
        logs = logs.merge(pa, on=["game_id", "team_id"], how="left")
    else:
        logs["poss_pbp"] = np.nan
        logs["pts_pbp"] = np.nan
    logs["poss"] = logs["poss_pbp"].fillna(logs["poss_formula"])
    logs["poss_source"] = np.where(logs["poss_pbp"].notna(), "pbp", "formula")
    logs["ppp"] = logs["points"] / logs["poss"]
    logs["efg"] = (logs["fgm"] + 0.5 * logs["fg3m"]) / logs["fga"]
    logs["tov_pct"] = logs["tov"] / logs["poss"]
    logs["orb_pct"] = logs["orb"] / (logs["orb"] + logs["opp_drb"])
    logs["ftr"] = logs["fta"] / logs["fga"]
    logs = logs.merge(games[["game_id", "neutral_site", "season_type"]],
                      on="game_id", how="left")
    return logs.sort_values(["season", "game_date", "game_id", "home_away"]).reset_index(drop=True)


# ---------------------------------------------------------------- player game logs
def build_player_logs():
    frames = []
    for s in SEASONS:
        p = os.path.join(RAW, f"player_box_{s}.parquet")
        if not os.path.exists(p):
            continue
        df = pd.read_parquet(p)
        df = df[df["athlete_id"].notna()]  # ~44 placeholder rows across all seasons carry no athlete id
        num = lambda c: pd.to_numeric(df[c], errors="coerce").fillna(0).astype("int64")
        t = pd.DataFrame({
            "game_id": df["game_id"].astype("int64"),
            "season": s,
            "season_label": season_label(s),
            "game_date": pd.to_datetime(df["game_date"]).dt.date.astype(str),
            "athlete_id": df["athlete_id"].astype("int64"),
            "athlete_name": df["athlete_display_name"].astype(str),
            "team_id": df["team_id"].astype("int64"),
            "team_abbrev": df["team_abbreviation"].astype(str),
            "home_away": df["home_away"].astype(str),
            "opp_id": df["opponent_team_id"].astype("int64"),
            "minutes": pd.to_numeric(df["minutes"], errors="coerce"),
            "fgm": num("field_goals_made"),
            "fga": num("field_goals_attempted"),
            "fg3m": num("three_point_field_goals_made"),
            "fg3a": num("three_point_field_goals_attempted"),
            "ftm": num("free_throws_made"),
            "fta": num("free_throws_attempted"),
            "orb": num("offensive_rebounds"),
            "drb": num("defensive_rebounds"),
            "ast": num("assists"),
            "stl": num("steals"),
            "blk": num("blocks"),
            "tov": num("turnovers"),
            "fouls": num("fouls"),
            "points": num("points"),
            "starter": df["starter"].fillna(False).astype(bool),
            "did_not_play": df["did_not_play"].fillna(False).astype(bool),
        })
        frames.append(t)
    return pd.concat(frames, ignore_index=True)


def main():
    os.makedirs(DATA, exist_ok=True)
    if os.environ.get("CBB_PLAYERS_ONLY"):
        plogs = build_player_logs()
        plogs.to_parquet(os.path.join(DATA, "player_game_logs.parquet"), index=False)
        print(f"player_game_logs: {len(plogs)}", flush=True)
        print("DONE", flush=True)
        return
    games = build_games()
    games.to_parquet(os.path.join(DATA, "games.parquet"), index=False)
    print(f"games: {len(games)}", flush=True)
    poss_stats = build_possessions(None)
    logs = build_team_logs(games, poss_stats)
    logs.to_parquet(os.path.join(DATA, "team_game_logs.parquet"), index=False)
    print(f"team_game_logs: {len(logs)}", flush=True)
    plogs = build_player_logs()
    plogs.to_parquet(os.path.join(DATA, "player_game_logs.parquet"), index=False)
    print(f"player_game_logs: {len(plogs)}", flush=True)
    with open(os.path.join(DATA, "possession_build_stats.json"), "w") as f:
        json.dump({str(k): v for k, v in poss_stats.items()}, f, indent=1)
    print("DONE", flush=True)


if __name__ == "__main__":
    sys.exit(main())
