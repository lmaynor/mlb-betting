"""OPS-102 data assembly: hoopR mirror parquets -> compact first-basket tables.

Per hoopR season (end-year 2020..2027): games, tips, early events (first 5 offensive
events per team), team possessions (state machine), player-game box lines.
Regular season + playoffs kept; season_type carried for filtering downstream.
"""
import re
import sys

import numpy as np
import pandas as pd

OUT = sys.argv[1] if len(sys.argv) > 1 else "data"
SEASONS = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else list(range(2020, 2028))
BUCKET = "gs://concrete-crow-445205-m4-mlb-data"

PBP_COLS = ["game_id", "sequence_number", "type_text", "text", "period_number",
            "scoring_play", "shooting_play", "score_value", "team_id", "home_team_id",
            "home_team_abbrev", "away_team_abbrev", "athlete_id_1", "athlete_name_1",
            "athlete_id_2", "athlete_name_2", "athlete_id_3", "athlete_name_3",
            "game_date", "season", "season_type"]
BOX_COLS = ["game_id", "season", "season_type", "game_date", "athlete_id",
            "athlete_display_name", "team_id", "team_abbreviation", "minutes",
            "field_goals_made", "field_goals_attempted", "free_throws_made",
            "free_throws_attempted", "offensive_rebounds", "turnovers", "points",
            "starter", "did_not_play", "athlete_position_abbreviation", "home_away"]

JB_RE = re.compile(r"^(.*?) vs\. (.*?) \((.*?) gains possession\)")
FT_LAST_RE = re.compile(r"(\d) of (\d)")


def parse_tip(text):
    m = JB_RE.match(str(text))
    if not m:
        return None
    return m.group(1).strip(), m.group(2).strip(), m.group(3).strip()


def team_of(team_id, home_id, home_ab, away_ab):
    return home_ab if team_id == home_id else away_ab


def process_game(g, box_g):
    """g: one game's PBP sorted by sequence. Returns dict of per-game tables."""
    g = g.sort_values("sequence_number", kind="mergesort")
    home_ab = g["home_team_abbrev"].iloc[0]
    away_ab = g["away_team_abbrev"].iloc[0]
    home_id = g["home_team_id"].iloc[0]
    name2team = {}
    if box_g is not None:
        for _, r in box_g.iterrows():
            name2team[r["athlete_display_name"]] = r["team_abbreviation"]
    # --- tip ---
    tip = None
    p1 = g[g["period_number"] == 1]
    jb = p1[p1["type_text"].str.replace(" ", "", regex=False).str.lower() == "jumpball"]
    if len(jb):
        parsed = parse_tip(jb.iloc[0]["text"])
        if parsed:
            j1, j2, rec = parsed
            rec_team = name2team.get(rec)
            # jumper listed first is home jumper in ESPN text convention? verify via teams:
            t1, t2 = name2team.get(j1), name2team.get(j2)
            if t1 == home_ab and t2 == away_ab:
                hj, aj = j1, j2
            elif t2 == home_ab and t1 == away_ab:
                hj, aj = j2, j1
            else:  # fall back to athlete columns order
                hj, aj = jb.iloc[0]["athlete_name_1"], jb.iloc[0]["athlete_name_2"]
            winner = None
            if rec_team == home_ab:
                winner = "home"
            elif rec_team == away_ab:
                winner = "away"
            tip = {"home_jumper": hj, "away_jumper": aj, "recovery": rec,
                   "winner_side": winner}
    # --- early events + possessions state machine ---
    early = {home_ab: [], away_ab: []}
    poss = {home_ab: {"poss": 0, "spt": 0, "sfg": 0},
            away_ab: {"poss": 0, "spt": 0, "sfg": 0}}
    cur = None          # team abbrev currently in possession
    cur_scored_pt = False
    cur_scored_fg = False
    cur_started = False
    first3 = {home_ab: [], away_ab: []}   # scored_pt flags for first 3 possessions
    pending_ft = None   # (team, shooter) awaiting trip end

    def end_possession():
        nonlocal cur, cur_scored_pt, cur_scored_fg, cur_started
        if cur is not None and cur_started:
            poss[cur]["poss"] += 1
            poss[cur]["spt"] += int(cur_scored_pt)
            poss[cur]["sfg"] += int(cur_scored_fg)
            if len(first3[cur]) < 3:
                first3[cur].append(int(cur_scored_pt))
        cur, cur_scored_pt, cur_scored_fg, cur_started = None, False, False, False

    def start_possession(team):
        nonlocal cur, cur_scored_pt, cur_scored_fg, cur_started
        if cur == team:
            return
        end_possession()
        cur, cur_scored_pt, cur_scored_fg, cur_started = team, False, False, True

    rows = g.to_dict("records")
    for i, r in enumerate(rows):
        tt = str(r["type_text"])
        team = team_of(r["team_id"], home_id, home_ab, away_ab) if pd.notna(r["team_id"]) else None
        if tt.replace(" ", "").lower() == "jumpball":
            if tip and tip["winner_side"]:
                start_possession(home_ab if tip["winner_side"] == "home" else away_ab)
            continue
        if "Free Throw" in tt:
            # free throw: belongs to `team` (shooter's team); trip ends on last FT
            if team:
                start_possession(team)
                if r["scoring_play"]:
                    cur_scored_pt = True
                m = FT_LAST_RE.search(str(r["text"]))
                last = (m and m.group(1) == m.group(2)) or ("Technical" in tt) or ("Clear Path" in tt)
                if last:
                    # possession ends unless offensive rebound follows; handled by next event:
                    nxt = rows[i + 1] if i + 1 < len(rows) else None
                    if not (nxt is not None and "Offensive Rebound" in str(nxt["type_text"])
                            and team_of(nxt["team_id"], home_id, home_ab, away_ab) == team):
                        end_possession()
            continue
        if r["shooting_play"]:
            if team:
                start_possession(team)
                if len(early[team]) < 5:
                    early[team].append((r["athlete_name_1"], "fga"))
                if r["scoring_play"]:
                    cur_scored_pt = True
                    cur_scored_fg = True
                    end_possession()
                # missed shot: possession resolves at the rebound
            continue
        if tt == "Shooting Foul":
            # athlete_id_2 is the fouled shooter (draws the trip)
            shooter_team = None
            fouled = r["athlete_name_2"]
            if fouled in name2team:
                shooter_team = name2team[fouled]
            if shooter_team:
                start_possession(shooter_team)
                if len(early[shooter_team]) < 5:
                    # count as an early event only if no FGA on the same play (and-1 has both)
                    prev = rows[i - 1] if i > 0 else None
                    if not (prev is not None and prev["shooting_play"]
                            and prev["athlete_name_1"] == fouled):
                        early[shooter_team].append((fouled, "ft_trip"))
            continue
        if "Rebound" in tt:
            if team and cur is not None and team != cur:
                end_possession()   # defensive rebound ends possession
                start_possession(team)
            elif team and cur is None:
                start_possession(team)
            continue
        if "Turnover" in tt:
            if team:
                start_possession(team)
                end_possession()
            continue
        if "Foul" in tt and "Shooting" not in tt:
            continue
    end_possession()
    return tip, early, poss, first3


def main():
    games_all, tips_all, early_all, poss_all, pgame_all = [], [], [], [], []
    for s in SEASONS:
        pbp = pd.read_parquet(f"data/raw/play_by_play_{s}.parquet", columns=PBP_COLS)
        box = pd.read_parquet(f"data/raw/player_box_{s}.parquet", columns=BOX_COLS)
        box_by_game = {gid: bg for gid, bg in box.groupby("game_id")}
        n_tip = 0
        for gid, g in pbp.groupby("game_id"):
            first = g.iloc[0]
            games_all.append({
                "game_id": str(gid), "season": int(first["season"]),
                "season_type": int(first["season_type"]),
                "game_date": str(first["game_date"])[:10],
                "home_team": first["home_team_abbrev"], "away_team": first["away_team_abbrev"],
            })
            tip, early, poss, first3 = process_game(g, box_by_game.get(gid))
            if tip:
                n_tip += 1
                tips_all.append({"game_id": str(gid), **tip})
            for team, evs in early.items():
                for k, (player, kind) in enumerate(evs, 1):
                    early_all.append({"game_id": str(gid), "team": team, "seq": k,
                                      "player": player, "kind": kind})
            for team, pv in poss.items():
                poss_all.append({"game_id": str(gid), "team": team, **pv,
                                 "first3_scored": sum(first3[team]),
                                 "first_poss_scored": first3[team][0] if first3[team] else np.nan})
        bg = box.copy()
        bg["minutes"] = pd.to_numeric(bg["minutes"], errors="coerce")
        pgame_all.append(pd.DataFrame({
            "game_id": bg["game_id"].astype(str), "season": bg["season"],
            "season_type": bg["season_type"], "game_date": bg["game_date"].astype(str).str[:10],
            "team": bg["team_abbreviation"], "athlete_id": bg["athlete_id"],
            "player": bg["athlete_display_name"], "starter": bg["starter"].astype(bool),
            "minutes": bg["minutes"], "fga": bg["field_goals_attempted"],
            "fgm": bg["field_goals_made"], "fta": bg["free_throws_attempted"],
            "ftm": bg["free_throws_made"], "oreb": bg["offensive_rebounds"],
            "tov": bg["turnovers"], "pts": bg["points"],
            "pos": bg["athlete_position_abbreviation"],
            "dnp": bg["did_not_play"].astype(bool),
        }))
        print(f"season {s}: games {pbp.game_id.nunique()} tips {n_tip}", flush=True)
    pd.DataFrame(games_all).to_parquet(f"{OUT}/games.parquet", index=False)
    pd.DataFrame(tips_all).to_parquet(f"{OUT}/tips.parquet", index=False)
    pd.DataFrame(early_all).to_parquet(f"{OUT}/early.parquet", index=False)
    pd.DataFrame(poss_all).to_parquet(f"{OUT}/poss.parquet", index=False)
    pd.concat(pgame_all, ignore_index=True).to_parquet(f"{OUT}/pgame.parquet", index=False)
    print("done")


if __name__ == "__main__":
    main()
