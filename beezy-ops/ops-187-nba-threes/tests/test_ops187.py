import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent.parent))
import model, features

ROW = {"min_mean": 28.0, "min_sd": 4.0, "dnp_rate": 0.02, "pa3_per_min": 0.22,
       "career_makes": 800.0, "career_att": 2100.0, "make_ewm": 0.37,
       "pace": 101.0, "opp_pa3_conc": 31.0, "opp_pct_allowed": 0.36,
       "pm3_per_min": 0.08}
PARAMS = {"pa3_size": 6.0, "direct_size": 4.0, "pooled_size": 3.0}

def test_pmf_normalizes():
    pmf = model.threes_pmf(ROW, PARAMS)
    assert abs(pmf.sum() - 1.0) < 1e-9 and (pmf >= 0).all()

def test_p_over_monotone_decreasing():
    pmf = model.threes_pmf(ROW, PARAMS)
    ps = [model.p_over(pmf, r) for r in (0.5, 1.5, 2.5, 3.5, 4.5)]
    assert all(a > b for a, b in zip(ps, ps[1:]))

def test_log_shift_direction():
    a = model.threes_pmf(ROW, PARAMS, log_shift=0.0)
    b = model.threes_pmf(ROW, PARAMS, log_shift=0.2)
    assert model.p_over(b, 2.5) > model.p_over(a, 2.5)

def test_shrinkage_bounds():
    p = model.shrunk_make_rate(3, 5, np.nan)   # tiny history -> near league
    assert abs(p - model.LEAGUE_PCT) < 0.05
    p2 = model.shrunk_make_rate(900, 2000, 0.44)
    assert 0.35 < p2 < 0.46

def test_dnp_mass_at_zero():
    r = dict(ROW, dnp_rate=0.5)
    pmf = model.threes_pmf(r, PARAMS)
    assert pmf[0] >= 0.5

def test_active_conditional_removes_dnp():
    pmf = model.threes_pmf(ROW, PARAMS)
    ac = model.active_conditional(pmf, 0.02)
    assert abs(ac.sum() - 1.0) < 1e-9 and ac[0] <= pmf[0] + 1e-12

def test_leakage_features_ignore_own_game():
    base = dict(game_id=1, game_date=pd.Timestamp("2026-01-01"), athlete_id=7,
                minutes=30.0, fg3a=8, fg3=3, fga=15, fta=4, tov=2, starter=True,
                did_not_play=False, team_fga=88, team_fta=20, team_oreb=10, team_tov=12)
    g2 = dict(base, game_id=2, game_date=pd.Timestamp("2026-01-03"))
    a = features.build_features(pd.DataFrame([base, g2]))
    corrupt = dict(g2, fg3a=99, fg3=99, minutes=48.0)
    b = features.build_features(pd.DataFrame([base, corrupt]))
    cols = ["min_mean", "pa3_per_min", "make_ewm", "career_att"]
    assert np.allclose(a.iloc[1][cols].astype(float), b.iloc[1][cols].astype(float))
