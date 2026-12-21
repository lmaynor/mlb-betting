import numpy as np
import pytest

from model.minutes_projection import (
    bl1_raw_minutes,
    conserve_minutes,
    project_bl1_minutes,
)


def test_conserve_minutes_budget_and_caps():
    rng = np.random.default_rng(5)
    H = 24.0
    raw = rng.uniform(0, 40, size=12)
    eligible = np.ones(12, dtype=bool)
    eligible[11] = False
    m = conserve_minutes(raw, eligible, H)
    assert m.sum() == pytest.approx(5 * H, abs=1e-9)
    assert np.all(m >= 0) and np.all(m <= H)
    assert m[11] == 0.0  # ineligible player pinned to zero


def test_conserve_minutes_exact_budget_randomized():
    rng = np.random.default_rng(9)
    for H in (6.0, 12.0, 36.0, 48.0):
        raw = rng.uniform(0, 50, size=13)
        m = conserve_minutes(raw, np.ones(13, dtype=bool), H)
        assert abs(m.sum() - 5 * H) < 1e-9


def test_conserve_minutes_insufficient_eligible_raises():
    with pytest.raises(ValueError):
        conserve_minutes(np.ones(4), np.ones(4, dtype=bool), 24.0)  # caps sum 96 < 120


def test_bl1_raw_minutes_formula():
    rows = [{"prior_mpg": 24.0}, {"prior_mpg": 36.0}, {"mpg": 12.0}]
    raw = bl1_raw_minutes(rows, horizon_minutes=24.0)
    # prior MPG x remaining/48, per climb_minutes.py BL1 (rem_sec / 2880).
    assert raw == pytest.approx(np.array([12.0, 18.0, 6.0]))


def test_project_bl1_minutes_conserves():
    rows = [{"prior_mpg": float(v), "eligible": v > 0}
            for v in (34, 30, 26, 22, 18, 14, 10, 6, 0, 0, 28, 24)]
    m = project_bl1_minutes(rows, horizon_minutes=20.0)
    assert m.sum() == pytest.approx(100.0, abs=1e-9)
    assert np.all(m <= 20.0)
    assert m[8] == 0.0 and m[9] == 0.0
