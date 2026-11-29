"""As-of team strength from banked nflverse play-by-play (MAK-05 step a).

Strength is built ONLY from on-field results (EPA per play), never from
market prices. For every game we compute each team's offensive EPA/play
and defensive EPA/play allowed, then walk the schedule chronologically
maintaining a decayed, shrunk trailing mean per team per component.
The strength value attached to a game uses only games played BEFORE it,
so it is safe to use as a pregame feature at any point in the season.

Matchup strength differential (home perspective):

    strength_diff = (off_home - defa_away) - (off_away - defa_home)

in EPA/play units. Positive means the home team's offense/defense
profile is stronger than the away team's.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

DECAY = 0.85          # weight multiplier per game of age
PRIOR_GAMES = 6.0     # shrinkage prior weight (games at league mean 0.0)
SEASON_CARRY = 0.6    # extra discount applied when crossing a season boundary


def team_game_epa(pbp: pd.DataFrame) -> pd.DataFrame:
    """Per (game, team): offensive EPA/play and defensive EPA/play allowed."""
    scr = pbp[pbp["play_type"].isin(["pass", "run"]) & pbp["epa"].notna()]
    off = (scr.groupby(["game_id", "season", "week", "posteam"], as_index=False)
              .agg(off_epa=("epa", "mean"), n_off=("epa", "size"))
              .rename(columns={"posteam": "team"}))
    dfn = (scr.groupby(["game_id", "season", "week", "defteam"], as_index=False)
              .agg(def_epa_allowed=("epa", "mean"), n_def=("epa", "size"))
              .rename(columns={"defteam": "team"}))
    g = off.merge(dfn, on=["game_id", "season", "week", "team"], how="outer")
    meta = (pbp.groupby("game_id", as_index=False)
               .agg(home_team=("home_team", "first"), away_team=("away_team", "first"),
                    gameday=("gameday", "first") if "gameday" in pbp.columns else ("week", "first")))
    return g.merge(meta, on="game_id", how="left")


def compute_strengths(pbp: pd.DataFrame) -> pd.DataFrame:
    """One row per game with as-of strength components for both teams.

    Returns columns: game_id, season, week, home_team, away_team,
    off_h, defa_h, off_a, defa_a, strength_diff.
    """
    tg = team_game_epa(pbp)
    games = (tg[["game_id", "season", "week", "home_team", "away_team"]]
             .drop_duplicates()
             .sort_values(["season", "week", "game_id"])
             .reset_index(drop=True))
    by_game = {(r.game_id, r.team): r for r in tg.itertuples()}

    # state[team] = [w_off, sum_off, w_def, sum_def, last_season]
    state: dict[str, list] = {}

    def current(team: str, season: int) -> tuple[float, float]:
        st = state.get(team)
        if st is None or st[0] <= 0:
            return 0.0, 0.0
        w_off, s_off, w_def, s_def, last_season = st
        carry = SEASON_CARRY if season != last_season else 1.0
        off = (s_off * carry) / (w_off * carry + PRIOR_GAMES)
        defa = (s_def * carry) / (w_def * carry + PRIOR_GAMES)
        return off, defa

    def update(team: str, season: int, off_epa: float, def_epa: float):
        st = state.setdefault(team, [0.0, 0.0, 0.0, 0.0, season])
        if season != st[4]:
            st[0] *= SEASON_CARRY; st[1] *= SEASON_CARRY
            st[2] *= SEASON_CARRY; st[3] *= SEASON_CARRY
            st[4] = season
        st[0] = st[0] * DECAY + 1.0
        st[1] = st[1] * DECAY + off_epa
        st[2] = st[2] * DECAY + 1.0
        st[3] = st[3] * DECAY + def_epa

    rows = []
    for g in games.itertuples():
        off_h, defa_h = current(g.home_team, g.season)
        off_a, defa_a = current(g.away_team, g.season)
        rows.append({
            "game_id": g.game_id, "season": g.season, "week": g.week,
            "home_team": g.home_team, "away_team": g.away_team,
            "off_h": off_h, "defa_h": defa_h, "off_a": off_a, "defa_a": defa_a,
            "strength_diff": (off_h - defa_a) - (off_a - defa_h),
        })
        for team in (g.home_team, g.away_team):
            r = by_game.get((g.game_id, team))
            if r is not None and pd.notna(r.off_epa) and pd.notna(r.def_epa_allowed):
                update(team, g.season, float(r.off_epa), float(r.def_epa_allowed))
    return pd.DataFrame(rows)


def latest_strengths(pbp: pd.DataFrame) -> pd.DataFrame:
    """Strength components as of the most recent game in the bank (per team).

    Runs the full chronological walk and reports each team's current
    off/defa after its last banked game. Used to price today's games.
    """
    tg = team_game_epa(pbp)
    games = (tg[["game_id", "season", "week", "home_team", "away_team"]]
             .drop_duplicates()
             .sort_values(["season", "week", "game_id"]))
    by_game = {(r.game_id, r.team): r for r in tg.itertuples()}
    state: dict[str, list] = {}

    def upd(team, season, oe, de):
        st = state.setdefault(team, [0.0, 0.0, 0.0, 0.0, season])
        if season != st[4]:
            st[0] *= SEASON_CARRY; st[1] *= SEASON_CARRY
            st[2] *= SEASON_CARRY; st[3] *= SEASON_CARRY
            st[4] = season
        st[0] = st[0] * DECAY + 1.0; st[1] = st[1] * DECAY + oe
        st[2] = st[2] * DECAY + 1.0; st[3] = st[3] * DECAY + de

    last_season = None
    for g in games.itertuples():
        last_season = g.season
        for team in (g.home_team, g.away_team):
            r = by_game.get((g.game_id, team))
            if r is not None and pd.notna(r.off_epa) and pd.notna(r.def_epa_allowed):
                upd(team, g.season, float(r.off_epa), float(r.def_epa_allowed))
    out = []
    for team, st in sorted(state.items()):
        w_off, s_off, w_def, s_def, _ = st
        out.append({"team": team,
                    "off_epa": s_off / (w_off + PRIOR_GAMES),
                    "def_epa_allowed": s_def / (w_def + PRIOR_GAMES),
                    "as_of_season": last_season})
    return pd.DataFrame(out)


def matchup_strength(strengths: pd.DataFrame, home: str, away: str) -> dict:
    """strength_diff + components for one matchup from a latest_strengths frame."""
    s = strengths.set_index("team")
    oh = float(s.at[home, "off_epa"]); dh = float(s.at[home, "def_epa_allowed"])
    oa = float(s.at[away, "off_epa"]); da = float(s.at[away, "def_epa_allowed"])
    return {"off_h": oh, "defa_h": dh, "off_a": oa, "defa_a": da,
            "strength_diff": (oh - da) - (oa - dh)}
