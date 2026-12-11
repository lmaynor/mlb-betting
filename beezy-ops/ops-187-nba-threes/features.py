"""Strictly causal hoopR features for NBA threes (OPS-187).

One row per player-game. Every feature uses PRIOR games only (EWM state is
read before the game's own box score is folded in). No market price appears
anywhere in this module. A leakage test in tests/ corrupts a game's own box
score and proves its feature row does not change.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

HL = 10.0
HL_MAKE = 40.0

def _ewm_update(state, value, halflife):
    if state is None or np.isnan(state):
        return float(value)
    a = 1.0 - 0.5 ** (1.0 / halflife)
    return (1 - a) * state + a * float(value)

def build_features(box: pd.DataFrame) -> pd.DataFrame:
    """box: hoopR player box scores with columns game_id, game_date,
    athlete_id, minutes, fg3a (3PA), fg3 (3PM), fga, fta, tov, starter,
    did_not_play, team possessions inputs (team_fga, team_fta, team_oreb,
    team_tov) and opponent equivalents (opp_fg3a, opp_fga, opp_fg3)."""
    box = box.sort_values(["athlete_id", "game_date", "game_id"]).reset_index(drop=True)
    out = []
    state: dict = {}
    for r in box.itertuples(index=False):
        s = state.get(r.athlete_id, {})
        mins = float(r.minutes or 0.0)
        poss_team = (r.team_fga + 0.44 * r.team_fta - r.team_oreb + r.team_tov) if r.team_fga else np.nan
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
            "opp_pa3_conc": s.get("opp_pa3_conc", np.nan),  # opp 3PA allowed /100 poss
            "opp_pa3_share": s.get("opp_pa3_share", np.nan),
            "opp_pct_allowed": s.get("opp_pct_allowed", np.nan),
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
