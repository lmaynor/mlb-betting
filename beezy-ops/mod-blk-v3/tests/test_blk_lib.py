"""Offline unit tests for MOD-BLK-v3 pure functions."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import nbinom

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "code"))
import blk_lib as L  # noqa: E402


def test_nb_logpmf_matches_scipy():
    rng = np.random.default_rng(1)
    mu = rng.uniform(0.05, 3.0, 200)
    alpha = rng.uniform(0.02, 0.6, 200)
    y = rng.integers(0, 6, 200).astype(float)
    n = 1.0 / alpha
    want = nbinom.logpmf(y, n, n / (n + mu))
    assert np.allclose(L.nb_logpmf(y, mu, alpha), want, atol=1e-9)


def test_shrink_vec_nested_constant_and_evidence_weighting():
    n = np.array([0, 10, 100, 400])
    assert np.allclose(L.shrink_vec(n, 0.7, 0), 0.7)          # k = 0 is constant
    s = L.shrink_vec(n, 0.8, 10)
    assert s[0] == 0.0                                         # no evidence, no deviation kept
    assert np.all(np.diff(s) > 0) and s[-1] < 0.8              # monotone, capped at s_max
    assert np.isclose(s[1], 0.8 * 10 / 20)


def test_rate_from_gamma_zero_is_identity():
    mu36 = np.array([0.4, 1.5])
    s = np.array([0.5, 0.5])
    z = np.array([0.1, -0.1])
    base = L.rate_from(mu36, 0.74, s)
    assert np.allclose(L.rate_from(mu36, 0.74, s, z, 0.0), base)
    assert np.allclose(L.rate_from(mu36, 0.74, s, z, 1.0), base * np.exp(z))


def test_opp_volume_context_is_strictly_prior():
    tt = pd.DataFrame({
        "game_id": [1, 2, 3, 4],
        "team_id": [10, 10, 10, 10],
        "game_date": pd.to_datetime(["2024-01-01", "2024-01-03", "2024-01-05", "2024-01-07"]),
        "fga2": [40.0, 50.0, 60.0, 100.0],
    })
    out = L.opp_volume_context(tt, league_mean=45.0, k_games=15, fit_cutoff="2024-10-01")
    r = out.set_index("game_id")["opp_rate_shrunk"]
    assert np.isclose(r[1], 45.0)                              # no prior games: league mean
    assert np.isclose(r[2], (40 + 15 * 45) / 16)
    assert np.isclose(r[3], (90 + 15 * 45) / 17)
    # changing a LATER game never changes an earlier game's value
    tt2 = tt.copy()
    tt2.loc[3, "fga2"] = 0.0
    r2 = L.opp_volume_context(tt2, 45.0, 15, "2024-10-01").set_index("game_id")["opp_rate_shrunk"]
    assert np.allclose(r[[1, 2, 3, 4]], r2[[1, 2, 3, 4]])


def test_fit_shrink_recovers_constant_when_truth_is_constant():
    rng = np.random.default_rng(7)
    N = 6000
    mu36 = rng.gamma(4.0, 0.2, N)
    var = np.full(N, 0.05)
    n_prior = rng.integers(5, 300, N)
    expo = rng.uniform(15, 36, N)
    r_pop = 0.8
    rate = r_pop + 0.6 * (mu36 - r_pop)
    y = rng.poisson(rate * expo / 36.0).astype(float)
    p_const = L.fit_shrink(y, mu36, var, n_prior, expo, r_pop, evid=False)
    p_evid = L.fit_shrink(y, mu36, var, n_prior, expo, r_pop, evid=True)
    assert abs(p_const["s_max"] - 0.6) < 0.1
    # nested: the evidence form can only match or beat the constant on fit LL
    # (grids differ slightly, allow tiny slack)
    assert p_evid["ll"] >= p_const["ll"] - 3.0


def test_blend_witness_prefers_model_when_it_carries_information():
    rng = np.random.default_rng(3)
    N = 6000
    truth = rng.uniform(0.1, 0.9, N)
    y = (rng.uniform(size=N) < truth).astype(float)
    cons = np.clip(truth + rng.normal(0, 0.12, N), 0.02, 0.98)
    model = np.clip(truth + rng.normal(0, 0.12, N), 0.02, 0.98)
    cl = np.arange(N) // 3
    w = L.blend_witness(cons, model, y, cl, np.random.default_rng(0), B=100)
    assert 0.25 <= w["c_star"] <= 0.75       # two equally noisy views: near half
    junk = rng.uniform(0.02, 0.98, N)
    w2 = L.blend_witness(cons, junk, y, cl, np.random.default_rng(0), B=100)
    assert w2["c_star"] <= 0.20 and w2["c_star"] < w["c_star"]


def test_cal_line_for_mapping():
    assert L.cal_line_for(0.5) == 0.5 and L.cal_line_for(1.0) == 1.5
    assert L.cal_line_for(2.0) == 2.5 and L.cal_line_for(3.5) == 2.5
