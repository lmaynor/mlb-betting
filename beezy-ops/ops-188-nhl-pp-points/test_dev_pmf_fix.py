"""MOD-44 dev-gate regression tests (Dec 11, 2026).

Root cause covered: the skater master's power_play_points column is NaN
on a small number of played, toi>0 rows inside the frozen fit window
(36 of 107,604 fit rows; 72 of 122,677 dev rows). Those NaN outcomes
reached model.fit_nb, where nbinom.logpmf(NaN) makes _nb_ll NaN for
EVERY parameter value, so Nelder-Mead returned a NaN intercept and
predict_pmf emitted an all-NaN dev pmf (dev slope NaN, ECE 0.0, CDF
unit tests failed, holdout sealed).

The fix: fit/score rows with a missing outcome (or a non-finite design
row) are excluded by the explicit, recorded rule in
model.finite_fit_mask, and predict_pmf fail-closes (raises) on
non-finite parameters instead of emitting a non-finite pmf.
"""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grading_protocol  # noqa: E402
import model  # noqa: E402


def _synthetic_xy(n=2000, seed=44):
    rng = np.random.default_rng(seed)
    X = np.column_stack([np.ones(n), rng.normal(0, 0.3, (n, 3))])
    y = rng.poisson(0.1, n).astype(float)
    mask = rng.random(n) > 0.5
    return X, y, mask


def test_finite_fit_mask_drops_nan_outcome_and_nonfinite_design_rows():
    X, y, _ = _synthetic_xy(n=100)
    y[3] = np.nan
    X[7, 1] = np.inf
    keep = model.finite_fit_mask(X, y)
    assert keep.sum() == 98
    assert not keep[3] and not keep[7]


def test_fit_nb_with_nan_outcome_rows_returns_finite_params_and_valid_pmf():
    X, y, mask = _synthetic_xy()
    y[::37] = np.nan  # the master defect, synthetic analogue
    beta, alpha_all, alpha_active = model.fit_nb(X, y, mask)
    assert np.all(np.isfinite(beta)), f"non-finite beta: {beta}"
    assert np.isfinite(alpha_all) and alpha_all > 0
    assert np.isfinite(alpha_active) and alpha_active > 0
    pmf, _mu = model.predict_pmf(X[:50], beta, alpha_active)
    ok, failures = grading_protocol.check_pmf_cdfs(pmf)
    assert ok, failures


def test_fit_nb_records_dropped_row_count():
    X, y, mask = _synthetic_xy(n=500)
    y[::50] = np.nan
    model.fit_nb(X, y, mask)
    assert model.fit_nb.last_dropped == 10


def test_predict_pmf_fail_closes_on_nonfinite_parameters():
    X, _y, _m = _synthetic_xy(n=10)
    beta = np.zeros(X.shape[1]); beta[0] = np.log(0.2)
    bad_beta = beta.copy(); bad_beta[0] = np.nan
    with pytest.raises(ValueError):
        model.predict_pmf(X, bad_beta, 0.5)
    with pytest.raises(ValueError):
        model.predict_pmf(X, beta, float("nan"))
    with pytest.raises(ValueError):
        model.predict_pmf(X, beta, 0.0)
    with pytest.raises(ValueError):
        model.predict_pmf(X, beta, -1.0)
    Xbad = X.copy(); Xbad[0, 1] = np.nan
    with pytest.raises(ValueError):
        model.predict_pmf(Xbad, beta, 0.5)


def test_predict_pmf_valid_by_construction_for_extreme_rates():
    rng = np.random.default_rng(1)
    X = np.column_stack([np.ones(200), rng.normal(0, 2.0, (200, 3))])
    beta = np.array([0.0, 3.0, -3.0, 2.0])  # pushes mu against both clips
    for alpha in (0.01, 0.5, 5.0, 20.0):
        pmf, _mu = model.predict_pmf(X, beta, alpha)
        ok, failures = grading_protocol.check_pmf_cdfs(pmf)
        assert ok, (alpha, failures)
