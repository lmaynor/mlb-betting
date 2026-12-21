import numpy as np
import pytest

from model.features import TIME_KNOTS, adapt_state, features_for_state, win_features


def _fragment_state(**over):
    s = {
        "forecast_seconds": 1440.0,
        "home_margin": 5,
        "possession_sign": 1,
        "ft_remaining": 0,
        "ft_team_sign": 0,
        "ft_probability": 0.0,
        "ft_retains_possession": 0,
        "home_in_bonus": 0,
        "away_in_bonus": 1,
        "timeouts_home": 5,
        "timeouts_away": 3,
        "shot_clock": 14.0,
        "is_overtime": False,
    }
    s.update(over)
    return s


def _priors(**over):
    p = {"combined_pace_per_48": 200.0, "home_ppp": 1.15, "away_ppp": 1.08}
    p.update(over)
    return p


def test_time_knots_match_ruling():
    assert TIME_KNOTS == [0, 120, 360, 720, 1440, 2880]


def test_win_features_shape_37():
    x = win_features(_fragment_state(), _priors())
    assert x.shape == (37,)
    assert np.all(np.isfinite(x))


def test_win_features_shape_ot_and_missing_shot_clock():
    x = win_features(
        _fragment_state(forecast_seconds=200.0, shot_clock=None, is_overtime=True),
        _priors(),
    )
    assert x.shape == (37,)
    assert x[35] == 1.0  # shot-clock missing flag
    assert x[36] == 1.0  # overtime flag
    assert x[34] == 0.0  # no shot-clock state when missing


def test_win_features_ft_zeroes_possession_block():
    # With FTs pending, the possession block must be zero (FT encoded separately).
    x = win_features(
        _fragment_state(ft_remaining=2, ft_team_sign=1, ft_probability=0.8,
                        ft_retains_possession=0),
        _priors(),
    )
    assert np.allclose(x[24:30], 0.0)
    assert x[30] > 0  # FT expectation term present


def _reconstructed(**over):
    s = {
        "period": 3,
        "clock_seconds_remaining": 300.0,
        "home_score": 70,
        "away_score": 64,
        "poss_team": "HOME",
        "shot_clock": 18.0,
        "ft_pending": None,
        "team_fouls_home": 3,
        "team_fouls_away": 5,
        "timeouts_home": 4,
        "timeouts_away": 6,
        "review_active": False,
    }
    s.update(over)
    return s


def _priors_row(home_b2b=False, away_b2b=True):
    return {
        "home": {"off_ppp": 1.16, "def_ppp": 1.10, "pace": 202.0,
                 "ft_pct": 0.80, "poss_played": 1000.0, "b2b": home_b2b},
        "away": {"off_ppp": 1.12, "def_ppp": 1.06, "pace": 198.0,
                 "ft_pct": 0.75, "poss_played": 1000.0, "b2b": away_b2b},
        "league": {"league_ppp": 1.13, "league_ft_pct": 0.78,
                   "hca_ppp": 0.025, "b2b_ppp": -0.015},
    }


def test_adapt_state_regulation_forecast_seconds():
    state, _ = adapt_state(_reconstructed(), _priors_row())
    assert state["forecast_seconds"] == pytest.approx(720.0 + 300.0)
    assert state["home_margin"] == 6
    assert state["possession_sign"] == 1
    assert state["is_overtime"] is False


def test_adapt_state_overtime_uses_current_period_clock():
    state, _ = adapt_state(
        _reconstructed(period=5, clock_seconds_remaining=200.0), _priors_row()
    )
    assert state["forecast_seconds"] == pytest.approx(200.0)
    assert state["is_overtime"] is True


def test_adapt_state_bonus_from_opponent_fouls():
    state, _ = adapt_state(_reconstructed(), _priors_row())
    assert state["home_in_bonus"] == 1  # away has 5 team fouls
    assert state["away_in_bonus"] == 0  # home has 3


def test_adapt_state_ppp_target_mean_hca_rest_once():
    _, priors = adapt_state(_reconstructed(), _priors_row())
    league_ppp = 1.13
    exp_home = 1.16 * 1.06 / league_ppp + 0.025          # HCA, not b2b
    exp_away = 1.12 * 1.10 / league_ppp - 0.015          # b2b, no HCA
    assert priors["home_ppp"] == pytest.approx(exp_home)
    assert priors["away_ppp"] == pytest.approx(exp_away)
    # Equal possessions -> plain mean of the two combined pace priors.
    assert priors["combined_pace_per_48"] == pytest.approx(200.0)


def test_adapt_state_ft_pending_uses_shooting_team_ft_pct():
    state, _ = adapt_state(
        _reconstructed(ft_pending={"remaining": 2, "shooting_team": "AWAY",
                                   "retains_possession": True}),
        _priors_row(),
    )
    assert state["ft_remaining"] == 2
    assert state["ft_team_sign"] == -1
    assert state["ft_probability"] == pytest.approx(0.75)
    assert state["ft_retains_possession"] == 1


def test_adapt_state_unknown_possession_is_zero():
    state, _ = adapt_state(_reconstructed(poss_team="NONE"), _priors_row())
    assert state["possession_sign"] == 0


def test_features_for_state_end_to_end_shape():
    x = features_for_state(_reconstructed(), _priors_row())
    assert x.shape == (37,)
    assert np.all(np.isfinite(x))
