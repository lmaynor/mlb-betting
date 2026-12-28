"""OPS-92: extract goal-event structure from the banked PBP cache (OPS-91).

Per game: every goal (scorer, team, period, clock, situation code, goalie in
net or not, score after), the first goal, the last goal (shootout attempts
excluded; shootout goals are not goals for this market), and late-state flags
on the last goal (empty-net, OT winner, game-tying, go-ahead, insurance).

situationCode = [away goalie in net, away skaters, home skaters, home goalie
in net]; goalie digit 1 = in net, 0 = pulled. A goal is EMPTY-NET when the
PBP carries no goalieInNetId for the scored-upon net (cross-checked against
the defending team's goalie digit == 0). A goal where the SCORING team's own
goalie is pulled with goalieInNetId present is a delayed-penalty goal, not
an empty-netter; it is flagged separately.
"""
import glob
import json
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PBP = os.path.expanduser("~/workspace/beezy/goals-vnext-v11-2026-12-07/cache")


def mmss(t):
    m, s = t.split(":")
    return int(m) * 60 + int(s)


def main():
    goal_rows, game_rows = [], []
    files = sorted(glob.glob(os.path.join(PBP, "pbp_*.json")))
    for path in files:
        d = json.load(open(path))
        gid = d["id"]
        home = d["homeTeam"]["abbrev"]
        away = d["awayTeam"]["abbrev"]
        goals = []
        for p in d["plays"]:
            if p.get("typeDescKey") != "goal":
                continue
            pd_ = p["periodDescriptor"]
            if pd_.get("periodType") == "SO":
                continue  # shootout attempts are not goals for this market
            det = p["details"]
            sc = p.get("situationCode", "1551")
            scorer_team = home if det["eventOwnerTeamId"] == d["homeTeam"]["id"] else away
            # defending team's goalie digit: home goal -> away goalie (digit 0)
            def_goalie_digit = sc[0] if scorer_team == home else sc[3]
            own_goalie_digit = sc[3] if scorer_team == home else sc[0]
            en = "goalieInNetId" not in det
            goals.append({
                "game_id": gid, "event_id": p["eventId"],
                "sort_order": p["sortOrder"],
                "period": pd_["number"], "period_type": pd_.get("periodType", "REG"),
                "time_in_period": p["timeInPeriod"],
                "sec_in_period": mmss(p["timeInPeriod"]),
                "sec_remaining_period": mmss(p["timeRemaining"]),
                "situation": sc,
                "scorer_id": det["scoringPlayerId"],
                "scorer_team": scorer_team,
                "goalie_in_net_id": det.get("goalieInNetId"),
                "empty_net": bool(en),
                "def_goalie_digit": def_goalie_digit,
                "own_goalie_pulled": own_goalie_digit == "0",
                "away_score": det["awayScore"], "home_score": det["homeScore"],
            })
        goals.sort(key=lambda g: g["sort_order"])
        for i, g in enumerate(goals):
            g["goal_index"] = i
            g["n_goals_game"] = len(goals)
            g["is_first"] = i == 0
            g["is_last"] = i == len(goals) - 1
            # score state BEFORE this goal
            prev = goals[i - 1] if i else None
            g["away_before"] = prev["away_score"] if prev else 0
            g["home_before"] = prev["home_score"] if prev else 0
            goal_rows.append(g)
        if goals:
            last = goals[-1]
            lteam = last["scorer_team"]
            lscore = last["home_score"] if lteam == home else last["away_score"]
            oscore = last["away_score"] if lteam == home else last["home_score"]
            b_l = last["home_before"] if lteam == home else last["away_before"]
            b_o = last["away_before"] if lteam == home else last["home_before"]
            game_rows.append({
                "game_id": gid, "home_team": home, "away_team": away,
                "n_goals": len(goals),
                "first_scorer_id": goals[0]["scorer_id"],
                "first_scorer_team": goals[0]["scorer_team"],
                "first_period": goals[0]["period"],
                "first_sec": goals[0]["sec_in_period"],
                "last_scorer_id": last["scorer_id"],
                "last_scorer_team": lteam,
                "last_period": last["period"],
                "last_period_type": last["period_type"],
                "last_sec_remaining": last["sec_remaining_period"],
                "last_empty_net": last["empty_net"],
                "last_is_ot": last["period_type"] == "OT",
                "last_tied_before": b_l == b_o,
                "last_goahead": (b_l == b_o) and (lscore == oscore + 1),
                "last_insurance": (b_l == b_o + 1),
                "went_ot": any(g["period_type"] == "OT" for g in goals),
                "final_home": goals[-1]["home_score"],
                "final_away": goals[-1]["away_score"],
            })
        else:
            game_rows.append({
                "game_id": gid, "home_team": home, "away_team": away,
                "n_goals": 0,
            })
    goals_df = pd.DataFrame(goal_rows)
    games_df = pd.DataFrame(game_rows)
    goals_df.to_csv(os.path.join(HERE, "goal_events.csv"), index=False)
    games_df.to_csv(os.path.join(HERE, "game_first_last.csv"), index=False)
    print(f"games: {len(games_df)}, goals: {len(goals_df)}")
    print("games with no goals:", int((games_df['n_goals'] == 0).sum()))
    en = goals_df[goals_df["empty_net"]]
    print(f"empty-net goals: {len(en)} ({len(en)/len(goals_df):.1%} of goals)")
    # cross-check EN flag vs defending goalie digit
    bad = goals_df[goals_df["empty_net"] & (goals_df["def_goalie_digit"] != "0")]
    bad2 = goals_df[(~goals_df["empty_net"]) & (goals_df["def_goalie_digit"] == "0")]
    print(f"EN flag vs digit mismatches: en-but-digit1={len(bad)}, net-but-digit0={len(bad2)}")
    last = games_df[games_df["n_goals"] > 0]
    print(f"last goals empty-net: {last['last_empty_net'].mean():.1%}, "
          f"OT winners: {last['last_is_ot'].mean():.1%}")


if __name__ == "__main__":
    main()
