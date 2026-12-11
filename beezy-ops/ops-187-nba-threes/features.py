"""Strictly causal hoopR features for NBA threes (OPS-187).

One row per player-game. Every feature uses PRIOR games only (EWM state is
read before the game's own box score is folded in). No market price appears
anywhere in this module. A leakage test in tests/ corrupts a game's own box
score and proves its feature row does not change.

Opponent features (MOD-43 preregistration amendment, Dec 11, 2026): the
opponent columns describe the OPPONENT TEAM's defensive concession in its
prior games (3PA allowed per 100 opponent possessions, 3PA share of FGA
allowed, and 3P% allowed shrunk with a 400-attempt league prior). They are
computed in a separate chronological team-game sweep keyed by team_id --
NOT from per-athlete state -- because a team's concession in one game is a
single observation no matter how many of its players have rows in it, and
the team facing it is identified by opponent_team_id. The original code
read these columns from per-athlete state that was never written, so they
were NaN on every row; see the build report's amendment section.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

HL = 10.0
HL_MAKE = 40.0
LEAGUE_PCT = 0.358
OPP_PCT_PRIOR_ATTEMPTS = 400.0   # config.OPP_PCT_PRIOR_ATTEMPTS (Q5 heavy shrink)
OPP_CONC_DEFAULT = 30.0          # model.threes_pmf's own default for this column
OPP_SHARE_DEFAULT = 0.35

def _ewm_update(state, value, halflife):
    if state is None or np.isnan(state):
        return float(value)
    a = 1.0 - 0.5 ** (1.0 / halflife)
    return (1 - a) * state + a * float(value)

def _opponent_snapshots(box: pd.DataFrame) -> dict:
    """(game_id, opponent_team_id) -> opponent defensive features BEFORE
    that game, from a chronological sweep over deduped team-games.

    A team-game's defensive observation is what that team ALLOWED: the
    opposing team's totals, carried on its players' rows as opp_fg3a /
    opp_fga / opp_fg3 (and opp_fta / opp_oreb / opp_tov for possessions).
    Each (game_id, team_id) contributes exactly one observation, folded in
    only after every team in that game has had its snapshot taken.
    Returns {} when the box carries no team identifiers (legacy synthetic
    frames); callers then keep the historical NaN behaviour for those rows.
    """
    if "team_id" not in box.columns or "opponent_team_id" not in box.columns:
        return {}
    need = ["game_id", "game_date", "team_id", "opp_fg3a", "opp_fga", "opp_fg3"]
    if any(c not in box.columns for c in need):
        return {}
    tg = box.drop_duplicates(["game_id", "team_id"])[
        ["game_id", "game_date", "team_id", "opp_fg3a", "opp_fga", "opp_fg3"]
        + [c for c in ("opp_fta", "opp_oreb", "opp_tov") if c in box.columns]
    ].copy()
    for c in ("opp_fta", "opp_oreb", "opp_tov"):
        if c not in tg.columns:
            tg[c] = 0.0
    tg = tg.sort_values(["game_date", "game_id", "team_id"]).reset_index(drop=True)
    state: dict = {}
    snaps: dict = {}
    for game_id, grp in tg.groupby("game_id", sort=False):
        # snapshot first for every team in this game (features are causal)
        for r in grp.itertuples(index=False):
            s = state.get(r.team_id, {})
            att = s.get("pct_att", 0.0); mk = s.get("pct_makes", 0.0)
            snaps[(game_id, r.team_id)] = {
                "opp_pa3_conc": s.get("conc", OPP_CONC_DEFAULT),
                "opp_pa3_share": s.get("share", OPP_SHARE_DEFAULT),
                # shrunk cumulative 3P% allowed; league prior before any game
                "opp_pct_allowed": (mk + OPP_PCT_PRIOR_ATTEMPTS * LEAGUE_PCT)
                                   / (att + OPP_PCT_PRIOR_ATTEMPTS),
            }
        # then fold this game's allowed totals in, once per team
        for r in grp.itertuples(index=False):
            s = state.get(r.team_id, {})
            poss = r.opp_fga + 0.44 * r.opp_fta - r.opp_oreb + r.opp_tov
            if poss and poss > 0:
                s["conc"] = _ewm_update(s.get("conc"), 100.0 * r.opp_fg3a / poss, HL)
            if r.opp_fga:
                s["share"] = _ewm_update(s.get("share"), r.opp_fg3a / r.opp_fga, HL)
            s["pct_makes"] = s.get("pct_makes", 0.0) + float(r.opp_fg3 or 0)
            s["pct_att"] = s.get("pct_att", 0.0) + float(r.opp_fg3a or 0)
            state[r.team_id] = s
    # key snapshots by the team being FACED: a player row's opponent is
    # opponent_team_id, and that team's snapshot for this game is keyed above
    # by its own team_id -- the same key space, so look up (game_id, opp_id).
    return snaps

def build_features(box: pd.DataFrame) -> pd.DataFrame:
    """box: hoopR player box scores with columns game_id, game_date,
    athlete_id, minutes, fg3a (3PA), fg3 (3PM), fga, fta, tov, starter,
    did_not_play, team possessions inputs (team_fga, team_fta, team_oreb,
    team_tov) and opponent equivalents (opp_fg3a, opp_fga, opp_fg3, plus
    opp_fta, opp_oreb, opp_tov and team_id / opponent_team_id for the
    opponent defensive features)."""
    opp_snaps = _opponent_snapshots(box)
    box = box.sort_values(["athlete_id", "game_date", "game_id"]).reset_index(drop=True)
    out = []
    state: dict = {}
    for r in box.itertuples(index=False):
        s = state.get(r.athlete_id, {})
        mins = float(r.minutes or 0.0)
        poss_team = (r.team_fga + 0.44 * r.team_fta - r.team_oreb + r.team_tov) if r.team_fga else np.nan
        opp = opp_snaps.get((r.game_id, getattr(r, "opponent_team_id", None)), {})
        out.append({
            "game_id": r.game_id, "game_date": r.game_date, "athlete_id": r.athlete_id,
            "min_mean": s.get("min_mean", 20.0), "min_sd": s.get("min_sd", 5.0),
            "dnp_rate": s.get("dnp_rate", 0.0), "starter_rate": s.get("starter_rate", 0.0),
            "pa3_per_min": s.get("pa3_per_min", 0.12),
            "pa3_share": s.get("pa3_share", 0.35), "ft_rate": s.get("ft_rate", 0.25),
            "usage_per_min": s.get("usage_per_min", 0.45),
            "make_ewm": s.get("make_ewm", np.nan),          # slow EWM 3P%
            "career_makes": s.get("career_makes", 0.0), "career_att": s.get("career_att", 0.0),
            "pace": s.get("pace", 100.0),
            "opp_pa3_conc": opp.get("opp_pa3_conc", np.nan),
            "opp_pa3_share": opp.get("opp_pa3_share", np.nan),
            "opp_pct_allowed": opp.get("opp_pct_allowed", np.nan),
            "actual_3pm": int(r.fg3 or 0), "actual_3pa": int(r.fg3a or 0),
            "is_dnp": bool(r.did_not_play),
        })
        # fold THIS game in only after its feature row is written
        played = mins > 0 and not r.did_not_play
        s["min_mean"] = _ewm_update(s.get("min_mean"), mins, HL)
        prev = s.get("_mins", [])
        prev.append(mins); s["_mins"] = prev[-20:]
        s["min_sd"] = float(np.std(prev)) if len(prev) > 2 else 5.0
        s["dnp_rate"] = _ewm_update(s.get("dnp_rate"), 0.0 if played else 1.0, HL)
        s["starter_rate"] = _ewm_update(s.get("starter_rate"), 1.0 if r.starter else 0.0, HL)
        if played and mins > 0:
            s["pa3_per_min"] = _ewm_update(s.get("pa3_per_min"), (r.fg3a or 0) / mins, HL)
            s["usage_per_min"] = _ewm_update(s.get("usage_per_min"),
                ((r.fga or 0) + 0.44 * (r.fta or 0) + (r.tov or 0)) / mins, HL)
            if r.fga:
                s["pa3_share"] = _ewm_update(s.get("pa3_share"), (r.fg3a or 0) / r.fga, HL)
                s["ft_rate"] = _ewm_update(s.get("ft_rate"), (r.fta or 0) / r.fga, HL)
            if r.fg3a:
                s["make_ewm"] = _ewm_update(s.get("make_ewm"), (r.fg3 or 0) / r.fg3a, HL_MAKE)
            s["career_makes"] = s.get("career_makes", 0.0) + (r.fg3 or 0)
            s["career_att"] = s.get("career_att", 0.0) + (r.fg3a or 0)
        if not np.isnan(poss_team):
            s["pace"] = _ewm_update(s.get("pace"), poss_team, HL)
        state[r.athlete_id] = s
    return pd.DataFrame(out)
