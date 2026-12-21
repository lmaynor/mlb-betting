import numpy as np
import pytest
from scipy.special import expit, logit

from model.calibration import apply_calibration, fit_calibration
from model.gam import game_weights


def test_calibration_near_identity_on_calibrated_data():
    rng = np.random.default_rng(11)
    n = 20000
    z = rng.normal(0, 1.2, n)
    p = expit(z)
    y = (rng.random(n) < p).astype(float)
    gid = np.arange(n)  # one row per game -> equal weights are uniform
    ab = fit_calibration(p, y, game_weights(gid), penalty=0.01)
    assert ab[0] == pytest.approx(0.0, abs=0.08)
    assert ab[1] == pytest.approx(1.0, abs=0.12)


def test_calibration_corrects_overconfidence_direction():
    rng = np.random.default_rng(3)
    n = 20000
    z = rng.normal(0, 1.0, n)
    p_true = expit(z)
    y = (rng.random(n) < p_true).astype(float)
    p_over = expit(2.0 * z)  # overconfident version of the same ranking
    ab = fit_calibration(p_over, y, np.full(n, 1.0 / n), penalty=0.01)
    assert 0.2 < ab[1] < 0.8  # slope shrinks back toward the truth (~0.5)
    p_cal = apply_calibration(p_over, ab)
    ll_raw = -np.mean(y * np.log(p_over) + (1 - y) * np.log1p(-p_over))
    ll_cal = -np.mean(y * np.log(p_cal) + (1 - y) * np.log1p(-p_cal))
    assert ll_cal < ll_raw


def test_apply_calibration_identity():
    p = np.array([0.1, 0.5, 0.9])
    assert apply_calibration(p, np.array([0.0, 1.0])) == pytest.approx(p)
