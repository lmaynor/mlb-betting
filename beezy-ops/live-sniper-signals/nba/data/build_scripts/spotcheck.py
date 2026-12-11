#!/usr/bin/env python3
"""Deep spot checks: 3 games compared end to end, stats.nba.com v3 PBP
vs the independent ESPN feed (summary plays fetched live).

Games: (A) 2022-23 reg opener 22200001 BOS vs PHI; (B) 2023-24 Finals
game 1 (0042300401, stored as 42300401); (C) first OT game of the
2025-26 regular season found in the built data.

Compares: final score, team counting stats (FGA, 3PA, FTA, TOV, OREB,
DREB) from each source, and stitched possessions vs the standard
box-score possession estimate 0.5*((FGA+0.44*FTA-OREB+TOV) + opp same).
"""
import json
import urllib.request
from pathlib import Path

import pandas as pd

import build_holdout as bh

BASE = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba/data")
UA = {"User-Agent": "beezy-research/0.1"}


def espn_plays(espn_gid):
    path = bh.SUM_DIR / f"{espn_gid}.json"
    if not path.exists():
        url = ("https://site.api.espn.com/apis/site/v2/sports/basketball/"
               f"nba/summary?event={espn_gid}")
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=40) as r:
            path.write_bytes(r.read())
    return json.loads(path.read_text()).get("plays", [])


def v3_team_stats(season, stype, gid):
    ev = pd.read_parquet(BASE / "events" / f"season={season}"
                         / f"season_type={stype}" / "data.parquet")
    ev = ev[ev["game_id"] == gid]
    poss = pd.read_parquet(BASE / "possessions" / f"season={season}"
                           / f"season_type={stype}" / "data.parquet")
    poss = poss[poss["game_id"] == gid]
    out = {}
    for t, grp in ev.groupby("team_id"):
        out[int(t)] = {
            "fga": int(grp["event_type"].isin(
                ["FG_MAKE_2PT", "FG_MAKE_3PT", "FG_MISS_2PT",
                 "FG_MISS_3PT"]).sum()),
            "tpa": int(grp["event_type"].isin(
                ["FG_MAKE_3PT", "FG_MISS_3PT"]).sum()),
            "fta": int(((grp["event_type"] == "FREE_THROW")
                        & (grp["ft_kind"] != "technical")).sum()),
            "tov": int((grp["event_type"] == "TURNOVER").sum()),
            "oreb": int(((grp["event_type"] == "REBOUND")
                         & (grp["reb_offensive"] == True)).sum()),  # noqa: E712
            "dreb": int(((grp["event_type"] == "REBOUND")
                         & (grp["reb_offensive"] == False)).sum()),  # noqa: E712
            "poss_stitched": int((poss["offense_team_id"] == t).sum()),
        }
    return out, int(ev["score_home"].iloc[-1]), int(ev["score_away"].iloc[-1])


def espn_team_stats(plays, team_map):
    out = {}
    for p in plays:
        t = team_map.get(str((p.get("team") or {}).get("id", "")), 0)
        if not t:
            continue
        d = out.setdefault(t, {"fga": 0, "tpa": 0, "fta": 0, "tov": 0,
                               "oreb": 0, "dreb": 0})
        et, extra = bh.map_event_type(p)
        if et.startswith(("FG_MAKE", "FG_MISS")):
            d["fga"] += 1
            if et.endswith("3PT"):
                d["tpa"] += 1
        elif et == "FREE_THROW" and extra.get("ft_kind") != "technical":
            d["fta"] += 1
        elif et == "TURNOVER":
            d["tov"] += 1
        elif et == "REBOUND":
            d["oreb" if extra.get("reb_offensive") else "dreb"] += 1
    return out


def poss_formula(s, o):
    return 0.5 * ((s["fga"] + 0.44 * s["fta"] - s["oreb"] + s["tov"])
                  + (o["fga"] + 0.44 * o["fta"] - o["oreb"] + o["tov"]))


def main():
    games = pd.read_parquet(BASE / "games.parquet")
    _, team_map = bh.espn_index()
    picks = []
    g = games[games["game_id"] == 22200001].iloc[0]
    picks.append(("A_reg_opener_2022-23", "2022-23", "regular_season", g))
    finals = games[(games["season"] == "2023-24")
                   & (games["season_type"] == "playoffs")
                   & (games["game_id"] % 10000 >= 401)
                   & (games["game_id"] % 10000 < 500)].sort_values("game_id")
    picks.append(("B_finals_g1_2023-24", "2023-24", "playoffs",
                  finals.iloc[0]))
    ot = games[(games["season"] == "2025-26")
               & (games["season_type"] == "regular_season")
               & (games["n_periods"] >= 5)].sort_values("game_id")
    picks.append(("C_ot_game_2025-26", "2025-26", "regular_season",
                  ot.iloc[0]))

    report = {}
    for label, season, stype, g in picks:
        gid = int(g["game_id"])
        espn_gid = str(g["espn_game_id"])
        plays = espn_plays(espn_gid)
        v3s, fh, fa = v3_team_stats(season, stype, gid)
        es = espn_team_stats(plays, team_map)
        home, away = int(g["home_team_id"]), int(g["away_team_id"])
        entry = {"game_id": gid, "espn_game_id": espn_gid,
                 "date": str(g["game_date"]),
                 "matchup": f"{g['away_tricode']}@{g['home_tricode']}",
                 "v3_final": [fh, fa],
                 "espn_final": [int(g["espn_final_home"]),
                                int(g["espn_final_away"])],
                 "teams": {}}
        for t, name in [(home, "home"), (away, "away")]:
            vs, es_t = v3s.get(t, {}), es.get(t, {})
            opp = away if t == home else home
            entry["teams"][name] = {
                "v3": vs, "espn": es_t,
                "diff": {k: vs.get(k, 0) - es_t.get(k, 0)
                         for k in ["fga", "tpa", "fta", "tov", "oreb", "dreb"]},
                "poss_formula_from_v3_counts": round(
                    poss_formula(vs, v3s.get(opp, {})), 1),
                "poss_stitched": vs.get("poss_stitched"),
            }
        report[label] = entry
        print(json.dumps({label: entry}, indent=1, default=str))
    (BASE / "spotcheck.json").write_text(json.dumps(report, indent=1,
                                                    default=str))


if __name__ == "__main__":
    main()
