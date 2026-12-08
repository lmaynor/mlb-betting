"""OPS-102 assembly pass 2: Q1 starter stints + first-5-possession scoring detail.

stints.parquet: game_id, team, player, q1_stint_seconds (to first Q1 sub-out; 720 if
  never subbed in Q1), survival6 (stint >= 360s).
earlyposs.parquet: one row per team per game per possession index 1..5:
  game_id, team (offense), def_team, poss_idx, fg_scorer (player or None),
  fg_bucket (G/W/B or None), any_pt (bool: any point scored in the possession).
earlyshot.parquet: per early FGA event (first 5 team FGA+trips, same order as
  early.parquet): game_id, team, seq, player, made (bool), paint (bool).
"""
import re
import sys

import pandas as pd

OUT = "data"
SEASONS = list(range(2020, 2028))
PBP_COLS = ["game_id", "sequence_number", "type_text", "text", "period_number",
            "scoring_play", "shooting_play", "score_value", "team_id", "home_team_id",
            "home_team_abbrev", "away_team_abbrev", "athlete_name_1", "athlete_name_2",
            "clock_minutes", "clock_seconds", "game_date", "season", "season_type"]
FT_LAST_RE = re.compile(r"(\d) of (\d)")
DIST_RE = re.compile(r"(\d+)-foot")


def paint_flag(row):
    tt = str(row["type_text"])
    if any(k in tt for k in ("Layup", "Dunk", "Hook", "Tip", "Alley")):
        return True
    m = DIST_RE.search(str(row["text"]))
    if m:
        return int(m.group(1)) <= 8
    return False


def process_game(g, box_g):
    g = g.sort_values("sequence_number", kind="mergesort")
    home_ab = g["home_team_abbrev"].iloc[0]
    away_ab = g["away_team_abbrev"].iloc[0]
    home_id = g["home_team_id"].iloc[0]
    name2team, name2pos = {}, {}
    if box_g is not None:
        for _, r in box_g.iterrows():
            name2team[r["athlete_display_name"]] = r["team_abbreviation"]
            name2pos[r["athlete_display_name"]] = r["athlete_position_abbreviation"]
    bucket = {"PG": "G", "SG": "G", "SF": "W", "PF": "W", "C": "B"}

    def team_of(tid):
        return home_ab if tid == home_id else away_ab

    # --- stints ---
    stint = {}
    starters = set()
    if box_g is not None:
        starters = set(box_g.loc[box_g["starter"].astype(bool), "athlete_display_name"])
    for _, r in g[g["period_number"] == 1].iterrows():
        if "Substitution" in str(r["type_text"]):
            out_p = r["athlete_name_2"]
            if out_p in starters and out_p not in stint:
                remain = float(r["clock_minutes"] or 0) * 60 + float(r["clock_seconds"] or 0)
                stint[out_p] = 720.0 - remain
    stint_rows = [{"player": p, "team": name2team.get(p),
                   "q1_stint_seconds": stint.get(p, 720.0),
                   "survival6": 1 if stint.get(p, 720.0) >= 360.0 else 0}
                  for p in starters]

    # --- first-5-possessions detail (state machine, mirrors assemble.py) ---
    poss_rows = []
    poss_count = {home_ab: 0, away_ab: 0}
    cur = None
    cur_fg_scorer = None
    cur_any_pt = False

    def end_poss():
        nonlocal cur, cur_fg_scorer, cur_any_pt
        if cur is not None:
            poss_count[cur] += 1
            if poss_count[cur] <= 5:
                poss_rows.append({
                    "team": cur, "def_team": away_ab if cur == home_ab else home_ab,
                    "poss_idx": poss_count[cur], "fg_scorer": cur_fg_scorer,
                    "fg_bucket": bucket.get(name2pos.get(cur_fg_scorer)) if cur_fg_scorer else None,
                    "any_pt": cur_any_pt})
        cur, cur_fg_scorer, cur_any_pt = None, None, False

    def start_poss(team):
        nonlocal cur
        if cur == team:
            return
        end_poss()
        cur = team

    shot_rows = []
    early_count = {home_ab: 0, away_ab: 0}
    rows = g.to_dict("records")
    for i, r in enumerate(rows):
        tt = str(r["type_text"])
        team = team_of(r["team_id"]) if pd.notna(r["team_id"]) else None
        if tt.replace(" ", "").lower() == "jumpball":
            m = re.match(r"^(.*?) vs\. (.*?) \((.*?) gains possession\)", str(r["text"]))
            if m and name2team.get(m.group(3)):
                start_poss(name2team[m.group(3)])
            continue
        if "Free Throw" in tt:
            if team:
                start_poss(team)
                if r["scoring_play"]:
                    cur_any_pt = True
                m = FT_LAST_RE.search(str(r["text"]))
                last = (m and m.group(1) == m.group(2)) or ("Technical" in tt)
                if last:
                    nxt = rows[i + 1] if i + 1 < len(rows) else None
                    if not (nxt is not None and "Offensive Rebound" in str(nxt["type_text"])
                            and team_of(nxt["team_id"]) == team):
                        end_poss()
            continue
        if r["shooting_play"]:
            if team:
                start_poss(team)
                if early_count[team] < 5:
                    early_count[team] += 1
                    shot_rows.append({"team": team, "seq": early_count[team],
                                      "player": r["athlete_name_1"],
                                      "made": bool(r["scoring_play"]),
                                      "paint": paint_flag(r)})
                if r["scoring_play"]:
                    cur_any_pt = True
                    cur_fg_scorer = r["athlete_name_1"]
                    end_poss()
            continue
        if tt == "Shooting Foul":
            fouled = r["athlete_name_2"]
            st = name2team.get(fouled)
            if st:
                start_poss(st)
                if early_count[st] < 5:
                    prev = rows[i - 1] if i > 0 else None
                    if not (prev is not None and prev["shooting_play"]
                            and prev["athlete_name_1"] == fouled):
                        early_count[st] += 1
                        shot_rows.append({"team": st, "seq": early_count[st],
                                          "player": fouled, "made": False,
                                          "paint": False})
            continue
        if "Rebound" in tt:
            if team and cur is not None and team != cur:
                end_poss()
                start_poss(team)
            elif team and cur is None:
                start_poss(team)
            continue
        if "Turnover" in tt:
            if team:
                start_poss(team)
                end_poss()
            continue
    end_poss()
    return stint_rows, poss_rows, shot_rows


def main():
    stints, poss, shots = [], [], []
    for s in SEASONS:
        pbp = pd.read_parquet(f"data/raw/play_by_play_{s}.parquet", columns=PBP_COLS)
        box = pd.read_parquet(f"data/raw/player_box_{s}.parquet",
                              columns=["game_id", "athlete_display_name", "team_abbreviation",
                                       "starter", "athlete_position_abbreviation"])
        box_by_game = {gid: bg for gid, bg in box.groupby("game_id")}
        for gid, g in pbp.groupby("game_id"):
            sr, pr, shr = process_game(g, box_by_game.get(gid))
            for r in sr:
                stints.append({"game_id": str(gid), **r})
            for r in pr:
                poss.append({"game_id": str(gid), **r})
            for r in shr:
                shots.append({"game_id": str(gid), **r})
        print(f"season {s} done", flush=True)
    pd.DataFrame(stints).to_parquet(f"{OUT}/stints.parquet", index=False)
    pd.DataFrame(poss).to_parquet(f"{OUT}/earlyposs.parquet", index=False)
    pd.DataFrame(shots).to_parquet(f"{OUT}/earlyshot.parquet", index=False)
    print("done")


if __name__ == "__main__":
    main()
