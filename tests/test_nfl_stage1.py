"""Stage 1 retest harness: scorer math + leak-purge verification gate."""
import numpy as np
import pandas as pd
import pytest

from nfl.stage1 import purge, score


def _frame(p_fund_fn, weeks=16, per_week=40, seed=7):
    rng = np.random.default_rng(seed)
    rows = []
    for wi in range(weeks):
        season, week = 2022 + wi // 8, wi % 8 + 1
        for i in range(per_week):
            p_open = rng.uniform(0.25, 0.75)
            move = rng.normal(0, 0.05)
            p_close = float(np.clip(p_open + move, 0.02, 0.98))
            rows.append({"season": season, "week": week, "game_id": f"g{wi}_{i // 6}",
                         "p_open": p_open, "p_close": p_close,
                         "p_fund": p_fund_fn(p_open, p_close, rng)})
    return pd.DataFrame(rows)


def test_perfect_fundamental_passes():
    df = _frame(lambda po, pc, rng: pc)
    m, _ = score.score_family(df, n_boot=100)
    assert m["verdict"] == "PASS"
    assert m["ss_kl"] > 0.5 and m["beta"] > 0.8 and m["hit_rate"] == 1.0
    assert m["w_median"] >= 0.9


def test_noise_fundamental_fails():
    df = _frame(lambda po, pc, rng: float(np.clip(po + rng.normal(0, 0.05), 0.02, 0.98)))
    m, _ = score.score_family(df, n_boot=100)
    assert m["verdict"] == "FAIL"
    assert m["ss_kl"] < score.BAR_SS_KL


def test_blend_weight_recovery():
    rng = np.random.default_rng(3)
    p_open = rng.uniform(0.3, 0.7, 4000)
    p_fund = rng.uniform(0.3, 0.7, 4000)
    truth = score.blend(p_open, p_fund, 0.35)
    p_close = np.clip(truth + rng.normal(0, 0.01, 4000), 0.02, 0.98)
    w = score.fit_blend_weight(p_open, p_fund, p_close)
    assert abs(w - 0.35) < 0.05


def test_insufficient_sample_is_not_a_fail():
    df = _frame(lambda po, pc, rng: pc, weeks=4, per_week=20)
    m, _ = score.score_family(df, n_boot=10)
    assert m["verdict"] == "INSUFFICIENT"


def test_purge_drops_market_and_weather():
    df = pd.DataFrame({"team_spread": [1.0], "total_line": [44.0], "implied_team_total": [22.0],
                       "implied_opp_total": [22.0], "temp_f": [50.0], "wind_mph": [5.0],
                       "snap_pct_l5": [0.8], "indoor": [1.0]})
    out = purge.purge_frame(df)
    assert list(out.columns) == ["snap_pct_l5", "indoor"]
    purge.assert_market_free(["snap_pct_l5", "indoor", "pc_tm_sec_per_play_neutral_ewm"], "clean")


def test_gate_raises_on_banned_columns():
    with pytest.raises(AssertionError):
        purge.assert_market_free(["snap_pct_l5", "team_spread"], "dirty")
    with pytest.raises(AssertionError):
        purge.assert_market_free(["my_close_prob_feature"], "dirty2")


def test_strip_env_removes_market_weather_and_roof_state():
    env = pd.DataFrame({"game_id": ["g1", "g2", "g3"], "team": ["A", "B", "C"],
                        "implied_total": [24.0, 21.0, 27.0], "team_spread": [-3.0, 2.5, -6.5],
                        "wind": [8.0, 0.0, 12.0], "temp": [55.0, 70.0, 40.0],
                        "roof": ["dome", "closed", "outdoors"]})
    out = purge.strip_env(env)
    rep = purge.assert_env_stripped(out)
    assert rep["finite_market_weather_values"] == 0
    assert sorted(out["roof"].dropna().unique()) == ["dome", "outdoors"]
    with pytest.raises(AssertionError):
        purge.assert_env_stripped(env)
