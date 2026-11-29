"""Preview -> state edit -> live fair (MAK-05; Luc's shape, Nov 29).

The live fair is built exactly as the owner specified:

  1. PREVIEW: our own fundamental pregame fair for the matchup, from
     EPA-based team strength components (off_epa / def_epa_allowed per
     team), adjusted to the CONFIRMED active roster via the injury
     module. Never the market's opening line, never a league-average
     prior. (The market open may appear in reports as an outside
     witness only.)
  2. STATE EDIT: live game state (score, clock, and with a play-by-
     play feed also down/distance/field position/possession/timeouts)
     edits the preview play by play.
  3. LIVE FAIR: moneyline probability, spread distribution (final
     margin), total distribution, all derived from the edited preview.

Mechanically, the fitted state models take the preview's strength
components as inputs whose weight decays with elapsed clock
(strength x sec/3600), while score/clock terms grow: the preview is
literally the model's kickoff-state output, and the state edit is the
difference the live state makes. decompose() exposes that split for
audit: preview value, state edit, live fair.

Injury edits (confirmed exits only, per the injury module) rewrite the
preview's strength components and are logged on the Preview; the live
fair then flows from the edited preview.
"""
from __future__ import annotations

import json
import numpy as np
import pandas as pd

from .state_model import margin_feats, total_feats


def _logit(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return float(np.log(p / (1 - p)))


class Preview:
    """Fundamental pregame fair for one matchup (home perspective)."""

    def __init__(self, home: str, away: str, off_h: float, defa_h: float,
                 off_a: float, defa_a: float, provenance: dict | None = None):
        self.home, self.away = home, away
        self.off_h, self.defa_h, self.off_a, self.defa_a = off_h, defa_h, off_a, defa_a
        self.provenance = provenance or {}
        self.edits: list[dict] = []

    @property
    def strength_diff(self) -> float:
        return (self.off_h - self.defa_a) - (self.off_a - self.defa_h)

    @property
    def off_sum(self) -> float:
        return self.off_h + self.off_a

    def components(self) -> dict:
        return {"off_h": self.off_h, "defa_h": self.defa_h,
                "off_a": self.off_a, "defa_a": self.defa_a,
                "strength_diff": self.strength_diff, "off_sum": self.off_sum}

    def edited(self, team: str, delta_off: float = 0.0, delta_defa: float = 0.0,
               reason: str = "") -> "Preview":
        """Return a new Preview with an injury edit applied to one team's
        strength components (deltas are SUBTRACTED from the component)."""
        p = Preview(self.home, self.away, self.off_h, self.defa_h,
                    self.off_a, self.defa_a, dict(self.provenance))
        p.edits = list(self.edits)
        if team == self.home:
            p.off_h -= delta_off; p.defa_h += delta_defa
        elif team == self.away:
            p.off_a -= delta_off; p.defa_a += delta_defa
        else:
            raise ValueError(f"team {team} not in matchup")
        p.edits.append({"team": team, "delta_off": delta_off,
                        "delta_defa": delta_defa, "reason": reason})
        return p


class LiveFair:
    def __init__(self, models: dict, preview: Preview):
        self.models = models
        self.preview = preview

    # -- internal helpers -------------------------------------------------
    def _state_row(self, sd: float, sec: float, cur_total: float = 0.0) -> pd.DataFrame:
        c = self.preview.components()
        return pd.DataFrame([{
            "sd": sd, "sec": sec, "cur_total": cur_total,
            "strength_diff": c["strength_diff"],
            "off_h": c["off_h"], "defa_h": c["defa_h"],
            "off_a": c["off_a"], "defa_a": c["defa_a"],
        }])

    def _wp(self, sd: float, sec: float) -> float:
        return self.models["wp"].predict_state(sd, sec, self.preview.strength_diff)

    def _margin_mean(self, sd: float, sec: float) -> float:
        row = self._state_row(sd, sec)
        mu, _ = self.models["margin"].mean_sd(margin_feats(row), np.array([sec]))
        return float(mu[0])

    def _total_mean(self, cur_total: float, sec: float, sd: float = 0.0) -> float:
        row = self._state_row(sd, sec, cur_total)
        mu, _ = self.models["total"].mean_sd(total_feats(row), np.array([sec]))
        return float(mu[0])

    # -- public API --------------------------------------------------------
    def preview_fair(self) -> dict:
        """The preview itself: model output at the kickoff state."""
        return {"wp_home": round(self._wp(0.0, 3600.0), 4),
                "margin_home": round(self._margin_mean(0.0, 3600.0), 2),
                "total": round(self._total_mean(0.0, 3600.0), 2),
                "components": {k: round(v, 4) for k, v in self.preview.components().items()},
                "edits": self.preview.edits,
                "provenance": self.preview.provenance}

    def live_fair(self, sd: float, sec: float, cur_total: float = 0.0) -> dict:
        """Live fair at a scoreboard state (home perspective)."""
        return {"wp_home": round(self._wp(sd, sec), 4),
                "margin_home": round(self._margin_mean(sd, sec), 2),
                "total": round(self._total_mean(cur_total, sec, sd), 2)}

    def prob_margin_over(self, sd: float, sec: float, x: float) -> float:
        row = self._state_row(sd, sec)
        return float(self.models["margin"].prob_over(
            margin_feats(row), np.array([sec]), x)[0])

    def prob_total_over(self, sd: float, sec: float, cur_total: float, x: float) -> float:
        row = self._state_row(sd, sec, cur_total)
        return float(self.models["total"].prob_over(
            total_feats(row), np.array([sec]), x)[0])

    def decompose(self, sd: float, sec: float, cur_total: float = 0.0) -> dict:
        """Audit view: preview value, state edit, live fair."""
        pv = self.preview_fair()
        lv = self.live_fair(sd, sec, cur_total)
        return {
            "state": {"score_diff_home": sd, "seconds_remaining": sec,
                      "current_total": cur_total},
            "moneyline_wp_home": {
                "preview": pv["wp_home"], "live": lv["wp_home"],
                "state_edit_pp": round((lv["wp_home"] - pv["wp_home"]) * 100, 2),
                "state_edit_logit": round(_logit(lv["wp_home"]) - _logit(pv["wp_home"]), 3)},
            "spread_margin_home": {
                "preview": pv["margin_home"], "live": lv["margin_home"],
                "state_edit_pts": round(lv["margin_home"] - pv["margin_home"], 2)},
            "total": {
                "preview": pv["total"], "live": lv["total"],
                "state_edit_pts": round(lv["total"] - pv["total"], 2)},
        }


def build_preview(home: str, away: str, strengths: pd.DataFrame,
                  provenance: dict | None = None) -> Preview:
    s = strengths.set_index("team")
    return Preview(home, away,
                   float(s.at[home, "off_epa"]), float(s.at[home, "def_epa_allowed"]),
                   float(s.at[away, "off_epa"]), float(s.at[away, "def_epa_allowed"]),
                   provenance=provenance)


def apply_pregame_injuries(preview: Preview, avail, event_id: str,
                           qb_names: dict, deltas: dict,
                           top_players: dict, roster_valid: bool = True) -> Preview:
    """Edit a preview for confirmed inactives (injury module, piece 1).

    qb_names: {team_abbr: listed starting QB full name} (schedules).
    top_players: {team_abbr: {"RB": last_name, "WR": last_name}} for the
    team-season top rusher / receiver (player_stats).
    roster_valid: False when the core-roster capture is not this game's
    T-85m capture; roster-based edits are then skipped entirely and only
    league-report QB outs are priced.
    Returns the edited Preview; every edit and every unpriced inactive
    starter is recorded in provenance.
    """
    from .injuries import confirmed_inactives, qb_ruled_out, surname
    p = preview
    notes = {"qb_out": {}, "priced_edits": [], "unpriced_inactive_starters": [],
             "roster_valid": roster_valid}
    ina = confirmed_inactives(avail, str(event_id)) if roster_valid \
        else confirmed_inactives(avail, str(event_id)).iloc[0:0]
    for team in (preview.home, preview.away):
        qb_out = qb_ruled_out(avail, event_id, team, qb_names.get(team),
                              roster_valid=roster_valid)
        notes["qb_out"][team] = bool(qb_out)
        if qb_out:
            d = deltas["qb_off_epa_delta_starter_out"]
            p = p.edited(team, delta_off=d,
                         reason=f"starting QB ruled out ({qb_names.get(team)})")
            notes["priced_edits"].append({"team": team, "position": "QB",
                                          "delta_off_epa": d})
        if not ina.empty:
            team_ina = ina[ina["team_abbr"] == team]
            last_names = {surname(x) for x in team_ina["player"]}
            for pos, key in (("RB", "rb1_absence"), ("WR", "wr1_absence")):
                top_last = surname(top_players.get(team, {}).get(pos) or "")
                if top_last and top_last in last_names:
                    d = deltas[key]["delta_off_epa"]
                    if d is not None:
                        p = p.edited(team, delta_off=d,
                                     reason=f"top {pos} confirmed inactive")
                        notes["priced_edits"].append(
                            {"team": team, "position": pos, "delta_off_epa": d})
            starters_out = team_ina[team_ina["designation"] == "starter"]
            for r in starters_out.itertuples():
                notes["unpriced_inactive_starters"].append(
                    {"team": team, "player": r.player})
    p.provenance = {**p.provenance, "injuries": notes}
    return p
