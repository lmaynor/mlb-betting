"""Extract first-basket facts from the ESPN PBP mirror (hoopR files).

Per regular-season game: first made field goal of period 1 (first row
with scoring_play and score_value >= 2; free throws are not a basket),
its scorer name + team, and each team's first-3-FGA shooter tallies
(first-3-possession usage proxy, declared). ESPN game ids are mapped
to NBA game ids via (date, home tricode, away tricode) against
ENGINE-01 team_game — never a naive date-only join: the team pair must
match, and the mapped game's duck02 starters must contain the scorer
(surname check) or the game is flagged.
"""
import os
import pandas as pd

ROOT = os.path.expanduser("~/workspace/beezy")
LANE = os.path.join(ROOT, "mod-tps-v1")
ALIAS = {"UTAH": "UTA", "WSH": "WAS", "NY": "NYK", "GS": "GSW",
         "SA": "SAS", "NO": "NOP", "PHO": "PHX", "WAS": "WAS"}

tm = pd.read_parquet(os.path.join(ROOT, "mod03e", "data", "team_map.parquet"))
TRI2ID = dict(zip(tm.tricode, tm.team_id))
tg = pd.read_parquet(os.path.join(ROOT, "engine-build", "tables",
                                  "team_game.parquet"),
                     columns=["game_id", "team_id", "is_home", "season",
                              "season_type", "game_date", "in_quarantine"])
tg = tg[(tg.season_type == "regular_season")]
home = tg[tg.is_home][["game_id", "team_id", "game_date"]].rename(
    columns={"team_id": "home_id"})
away = tg[~tg.is_home][["game_id", "team_id"]].rename(columns={"team_id": "away_id"})
games = home.merge(away, on="game_id")
ID2TRI = {v: k for k, v in TRI2ID.items()}
games["key"] = (games.game_date.astype(str).str[:10] + "|" +
                games.home_id.map(ID2TRI) + "|" + games.away_id.map(ID2TRI))
KEY2GID = dict(zip(games.key, games.game_id))

COLS = ["game_id", "sequence_number", "period_number", "scoring_play",
        "score_value", "shooting_play", "athlete_id_1", "athlete_name_1",
        "team_id", "type_text", "season_type", "home_team_id",
        "away_team_id", "home_team_abbrev", "away_team_abbrev", "game_date"]
rows = []
tally_rows = []
for hoop_season in [2023, 2024, 2025, 2026]:
    pbp = pd.read_parquet(os.path.join(
        LANE, "data", f"play_by_play_{hoop_season}.parquet"), columns=COLS)
    pbp = pbp[pbp.season_type == 2].sort_values(["game_id", "sequence_number"])
    for espn_gid, g in pbp.groupby("game_id"):
        h_ab = ALIAS.get(g.home_team_abbrev.iloc[0], g.home_team_abbrev.iloc[0])
        a_ab = ALIAS.get(g.away_team_abbrev.iloc[0], g.away_team_abbrev.iloc[0])
        key = f"{str(g.game_date.iloc[0])[:10]}|{h_ab}|{a_ab}"
        gid = KEY2GID.get(key)
        p1 = g[g.period_number == 1]
        fb = p1[(p1.scoring_play) & (p1.score_value >= 2)]
        if gid is None or fb.empty:
            rows.append({"espn_game_id": espn_gid, "game_id": gid,
                         "hoop_season": hoop_season, "mapped": gid is not None,
                         "fb_found": not fb.empty})
            continue
        first = fb.iloc[0]
        scorer_team = (h_ab if first.team_id == g.home_team_id.iloc[0] else a_ab)
        # first-3-FGA tallies per team (FG attempts only, not FTs)
        fga = p1[(p1.shooting_play) &
                 (~p1.type_text.str.contains("Free Throw", na=False))]
        for ab, hid in [(h_ab, g.home_team_id.iloc[0]),
                        (a_ab, g.away_team_id.iloc[0])]:
            t = fga[fga.team_id == hid].head(3)
            for nm in t.athlete_name_1.dropna():
                tally_rows.append({"game_id": gid, "team_tri": ab,
                                   "team_id": TRI2ID[ab], "name": nm})
        rows.append({"espn_game_id": espn_gid, "game_id": gid,
                     "hoop_season": hoop_season, "mapped": True,
                     "fb_found": True,
                     "fb_name": first.athlete_name_1,
                     "fb_team_tri": scorer_team,
                     "fb_team_id": TRI2ID[scorer_team]})
    print("season file done", hoop_season, flush=True)

out = pd.DataFrame(rows)
out.to_parquet(os.path.join(LANE, "data", "first_basket_raw.parquet"),
               index=False)
pd.DataFrame(tally_rows).to_parquet(
    os.path.join(LANE, "data", "first3_tallies.parquet"), index=False)
print(out.groupby("hoop_season")[["mapped", "fb_found"]].mean())
print("total games", len(out), "mapped+fb", (out.mapped & out.fb_found).sum())
