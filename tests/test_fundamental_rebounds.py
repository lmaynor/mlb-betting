"""Tests for modeling.build1.fundamental_rebounds (MOD-04 cluster (b))."""
import numpy as np
import pandas as pd

from modeling.build1.fundamental_rebounds import (
    _missed_final_ft,
    compute_game_chances,
    fit_nb_dispersion,
    p_over_line,
)


def _ev(**kw):
    base = dict(team_id=1.0, type_id=0, type_text="", shooting_play=False,
                scoring_play=False, points_attempted=0.0,
                athlete_id_1=np.nan, athlete_id_2=np.nan)
    base.update(kw)
    return base


def test_missed_final_ft_only():
    assert _missed_final_ft("Free Throw - 2 of 2", False)
    assert _missed_final_ft("Free Throw - 1 of 1", False)
    assert not _missed_final_ft("Free Throw - 1 of 2", False)
    assert not _missed_final_ft("Free Throw - 2 of 2", True)
    assert not _missed_final_ft("Jump Shot", False)


def test_compute_game_chances_credits_on_floor_players():
    rows = [
        # missed FG by team 1: team 1 gets off chances, team 2 def chances
        _ev(type_id=92, type_text="Jump Shot", shooting_play=True, scoring_play=False,
            points_attempted=2.0, athlete_id_1=101.0),
        _ev(type_id=156, type_text="Offensive Rebound", athlete_id_1=101.0),
        # sub on team 1: 105 in for 101
        _ev(type_id=584, type_text="Substitution", athlete_id_1=105.0, athlete_id_2=101.0),
        # missed final FT by team 2
        _ev(team_id=2.0, type_id=100, type_text="Free Throw - 2 of 2",
            shooting_play=True, scoring_play=False, points_attempted=1.0, athlete_id_1=201.0),
        _ev(team_id=2.0, type_id=155, type_text="Defensive Rebound", athlete_id_1=202.0),
        # non-final missed FT: no chance
        _ev(team_id=2.0, type_id=99, type_text="Free Throw - 1 of 2",
            shooting_play=True, scoring_play=False, points_attempted=1.0, athlete_id_1=201.0),
    ]
    df = pd.DataFrame(rows)
    starters = {1: {101, 102, 103, 104, 106}, 2: {201, 202, 203, 204, 205}}
    players, diag = compute_game_chances(df, starters)
    assert diag["n_chances"] == 2
    assert players[101]["off_chances"] == 1 and players[101]["pbp_off_reb"] == 1
    assert players[105]["off_chances"] == 0  # 105 entered after the FG chance
    assert players[105]["def_chances"] == 1  # but was on floor for the missed FT
    assert players[202]["pbp_def_reb"] == 1


def test_p_over_line_monotone_and_centered():
    mu = np.array([5.0, 10.0])
    p = p_over_line(mu, 13.0, np.array([4.5, 9.5]))
    assert 0.5 < p[0] < 0.75 and 0.5 < p[1] < 0.75
    p2 = p_over_line(mu, 13.0, np.array([7.5, 12.5]))
    assert p2[0] < p[0] and p2[1] < p[1]


def test_fit_nb_dispersion_positive():
    rng = np.random.default_rng(7)
    mu = rng.uniform(3.0, 12.0, size=2000)
    r_true = 10.0
    y = rng.negative_binomial(r_true, r_true / (r_true + mu))
    r = fit_nb_dispersion(mu, y.astype(float))
    assert 4.0 <= r <= 30.0
