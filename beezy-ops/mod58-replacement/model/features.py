"""Feature construction for the MOD-58 replacement win model.

Contains the ruling's ``win_features`` fragment (Astra ULTRA ruling
MOD-58-OPTIMIZATION-ASTRA-ULTRA-2026-12-20, section 2) plus
``adapt_state``, which converts a reconstructed state from
``live-nba-model/pbp.py`` and a priors row from
``live-nba-model/priors.py:compute_team_priors_for_game`` into the
``state`` / ``priors`` dicts the fragment expects.

Minimal changes made to the ruling fragment (noted per the task brief):

1. ``TIME_KNOTS`` is exposed as a plain list of ints
   ``[0, 120, 360, 720, 1440, 2880]`` (the fragment had a float ndarray);
   ``win_features`` converts it to a float array internally. Values are
   unchanged.
2. The basis construction is kept semantically identical (piecewise-linear
   hat basis via ``np.interp`` against each unit vector), only reformatted.
3. ``extra`` is explicitly cast to float so boolean bonus / overtime flags
   in an adapted state dict cannot produce an object array. No formula
   changed.

Everything else in ``win_features`` is verbatim in spirit and formula:
37 features = 5 basis-interacted blocks of 6 (intercept, z, tanh(z/2),
prior_advantage, possession) + 7 extra terms.
"""

from __future__ import annotations

from typing import Any

import numpy as np

# Fixed piecewise-linear time knots, seconds (ruling, section 2).
TIME_KNOTS = [0, 120, 360, 720, 1440, 2880]
_TIME_KNOTS_F = np.asarray(TIME_KNOTS, dtype=float)
N_FEATURES = 37
# Feature-block layout of the 30 main coefficients (6 knots each).
MAIN_BLOCKS = {
    "intercept": slice(0, 6),
    "z": slice(6, 12),
    "tanh": slice(12, 18),
    "prior_advantage": slice(18, 24),
    "possession": slice(24, 30),
}
EXTRA_NAMES = [
    "ft_expectation",
    "ft_retention",
    "bonus_diff",
    "timeout_diff_scaled",
    "shot_clock_state",
    "shot_clock_missing",
    "is_overtime",
]

_BONUS_FOUL_THRESHOLD = 5  # NBA team-foul bonus threshold per period.


def win_features(state, priors):
    # OT uses current-period time; regulation uses total regulation time.
    t = float(state["forecast_seconds"])
    n = priors["combined_pace_per_48"] * t / 2880.0
    scale = np.sqrt(n + 1.0)

    basis = np.array([
        np.interp(t, _TIME_KNOTS_F, np.eye(len(_TIME_KNOTS_F))[k])
        for k in range(len(_TIME_KNOTS_F))
    ])

    z = state["home_margin"] / scale
    prior_advantage = (
        0.5 * n * (priors["home_ppp"] - priors["away_ppp"]) / scale
    )

    # FT possession is encoded separately to avoid counting it twice.
    poss = 0.0 if state["ft_remaining"] else state["possession_sign"]
    main = np.concatenate([
        basis,
        basis * z,
        basis * np.tanh(z / 2.0),
        basis * prior_advantage,
        basis * poss / scale,
    ])

    sc = state["shot_clock"]
    extra = np.array([
        state["ft_team_sign"] * state["ft_remaining"]
            * state["ft_probability"] / scale,
        state["ft_team_sign"] * state["ft_retains_possession"] / scale,
        state["home_in_bonus"] - state["away_in_bonus"],
        (state["timeouts_home"] - state["timeouts_away"]) / 7.0,
        poss * ((sc / 24.0) - 0.5) / scale if sc is not None else 0.0,
        float(sc is None),
        float(state["is_overtime"]),
    ], dtype=float)
    return np.concatenate([main, extra])


def _side_sign(side: Any) -> int:
    if side == "HOME":
        return 1
    if side == "AWAY":
        return -1
    return 0


def adapt_state(reconstructed_state, priors_row):
    """Convert a pbp.py reconstructed state + priors row to fragment dicts.

    Parameters
    ----------
    reconstructed_state:
        One state dict from ``pbp.reconstruct_game_states`` (keys: period,
        clock_seconds_remaining, home_score, away_score, poss_team,
        shot_clock, ft_pending, team_fouls_home, team_fouls_away,
        timeouts_home, timeouts_away, review_active).
    priors_row:
        Output of ``priors.compute_team_priors_for_game``:
        ``{"home": {...}, "away": {...}, "league": {...}}`` where each team
        dict carries off_ppp, def_ppp, pace, ft_pct, poss_played, b2b and
        the league dict carries league_ppp, hca_ppp, b2b_ppp.

    Returns
    -------
    (state, priors) tuple of dicts ready for ``win_features``.

    Adaptation choices (documented per the task brief):

    * ``forecast_seconds``: total regulation seconds remaining for
      periods <= 4, i.e. ``(4 - period) * 720 + clock`` (same formula as
      ``pbp.total_seconds_remaining``); for OT (period >= 5) it is the
      current-period clock only, per the ruling's terminal handling.
    * ``home_ppp`` / ``away_ppp``: each team's expected PPP against this
      opponent, in the target-mean form used across priors.py:
      ``off_ppp * opp_def_ppp / league_ppp``. HCA and rest are applied
      exactly ONCE, here, and nowhere else in the replacement core:
      ``hca_ppp`` (league param, additive PPP) is added to the home
      team's PPP only, and ``b2b_ppp`` (league param, negative) is added
      to a team's PPP only when that team's own ``b2b`` flag in the
      priors row is true. The raw priors are never pre-adjusted, so
      applying this adapter twice would double-count; callers must not
      also bake HCA/rest into the priors row.
    * ``combined_pace_per_48``: each team's ``pace`` prior is already an
      estimate of the *combined* possessions per 48 minutes in games
      involving that team (see priors.py: pace_game is built from both
      teams' possessions). The combined pace is therefore the
      possessions-played-weighted average of the two pace priors
      (weighting by each prior's causal sample size, ``poss_played``),
      NOT their sum. Falls back to the plain mean when neither team has
      any prior possessions.
    * Bonus: a team is in the bonus when its *opponent's* period team
      fouls are >= 5 (``team_fouls_away >= 5`` puts home in the bonus).
    * FT probability: the shooting team's ``ft_pct`` prior. With no FT
      pending, ft_remaining / ft_team_sign / ft_probability /
      ft_retains_possession are all 0.
    * Possession sign: +1 HOME, -1 AWAY, 0 for "NONE"/unknown.
    * ``review_active`` is passed through as an extra key (ignored by
      ``win_features``) so the decision layer can suppress decisions on
      review states, as the ruling requires.
    """
    rs = reconstructed_state
    home = priors_row["home"]
    away = priors_row["away"]
    league = priors_row.get("league") or {}
    league_ppp = float(league.get("league_ppp", 1.13))
    hca_ppp = float(league.get("hca_ppp", 0.025))
    b2b_ppp = float(league.get("b2b_ppp", -0.015))

    period = int(rs["period"])
    clock = float(rs["clock_seconds_remaining"])
    if period <= 4:
        forecast_seconds = (4 - period) * 720.0 + clock
    else:
        forecast_seconds = clock

    # Expected PPP vs this opponent (target-mean form), HCA/rest once.
    home_ppp = float(home["off_ppp"]) * float(away["def_ppp"]) / league_ppp
    away_ppp = float(away["off_ppp"]) * float(home["def_ppp"]) / league_ppp
    home_ppp += hca_ppp
    if home.get("b2b"):
        home_ppp += b2b_ppp
    if away.get("b2b"):
        away_ppp += b2b_ppp

    # Combined pace: possessions-weighted average of the two pace priors.
    w_home = float(home.get("poss_played", 0.0) or 0.0)
    w_away = float(away.get("poss_played", 0.0) or 0.0)
    if w_home + w_away > 0:
        combined_pace = (
            w_home * float(home["pace"]) + w_away * float(away["pace"])
        ) / (w_home + w_away)
    else:
        combined_pace = 0.5 * (float(home["pace"]) + float(away["pace"]))

    ft_pending = rs.get("ft_pending")
    if ft_pending:
        shooting_team = ft_pending.get("shooting_team")
        ft_team_sign = _side_sign(shooting_team)
        ft_probability = float(
            home["ft_pct"] if shooting_team == "HOME"
            else away["ft_pct"] if shooting_team == "AWAY"
            else league.get("league_ft_pct", 0.78)
        )
        ft_remaining = int(ft_pending.get("remaining", 0))
        ft_retains = 1 if ft_pending.get("retains_possession") else 0
    else:
        ft_team_sign = 0
        ft_probability = 0.0
        ft_remaining = 0
        ft_retains = 0

    shot_clock = rs.get("shot_clock")
    state = {
        "forecast_seconds": float(forecast_seconds),
        "home_margin": int(rs["home_score"]) - int(rs["away_score"]),
        "possession_sign": _side_sign(rs.get("poss_team")),
        "ft_remaining": ft_remaining,
        "ft_team_sign": ft_team_sign,
        "ft_probability": ft_probability,
        "ft_retains_possession": ft_retains,
        "home_in_bonus": 1 if int(rs.get("team_fouls_away", 0)) >= _BONUS_FOUL_THRESHOLD else 0,
        "away_in_bonus": 1 if int(rs.get("team_fouls_home", 0)) >= _BONUS_FOUL_THRESHOLD else 0,
        "timeouts_home": int(rs.get("timeouts_home", 0)),
        "timeouts_away": int(rs.get("timeouts_away", 0)),
        "shot_clock": None if shot_clock is None else float(shot_clock),
        "is_overtime": period >= 5,
        "review_active": bool(rs.get("review_active", False)),
    }
    priors = {
        "combined_pace_per_48": float(combined_pace),
        "home_ppp": float(home_ppp),
        "away_ppp": float(away_ppp),
    }
    return state, priors


def features_for_state(reconstructed_state, priors_row):
    """Convenience: adapt + featurize in one call. Returns a (37,) array."""
    state, priors = adapt_state(reconstructed_state, priors_row)
    return win_features(state, priors)
