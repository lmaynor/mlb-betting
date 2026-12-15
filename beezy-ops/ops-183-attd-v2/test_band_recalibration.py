"""Tests for the MOD-45 band-wise recalibration (Lane C hillclimb, step 1)."""

from __future__ import annotations

import numpy as np
import pytest

import grading_protocol as gp
from band_recalibration import (apply_platt, fit_band_recalibration_oof,
                                fit_band_table, fit_platt)


def _nonmonotone_sample(n=20000, seed=3):
    """Low band overpredicts, mid band underpredicts (the MOD-45 shape)."""
    rng = np.random.default_rng(seed)
    p = rng.beta(1.6, 6.0, size=n)
    p = np.clip(p, 0.005, 0.95)
    true = p.copy()
    low = p < 0.10
    mid = (p >= 0.25) & (p < 0.45)
    true[low] = p[low] * 0.6
    true[mid] = np.clip(p[mid] * 1.3, 0, 0.97)
    y = (rng.random(n) < true).astype(float)
    return p, y


def test_band_map_is_monotone():
    p, y = _nonmonotone_sample()
    rec = fit_band_recalibration_oof(p, y, [f"d{i}" for i in range(len(p))], ["h0"])
    grid = np.linspace(0.001, 0.99, 500)
    cal = rec.apply(grid)
    assert np.all(np.diff(cal) >= -1e-12)


def test_band_map_captures_nonmonotone_shape():
    p, y = _nonmonotone_sample()
    rec = fit_band_recalibration_oof(p, y, [f"d{i}" for i in range(len(p))], ["h0"])
    t = rec.table
    corr = t.as_dict()["correction_at_anchor"]
    assert corr[0] < 0  # low band corrected DOWN
    assert corr[2] > 0  # 25-45% band corrected UP
    ll_raw = gp.logloss(p, y).mean()
    ll_cal = gp.logloss(rec.apply(p), y).mean()
    assert ll_cal < ll_raw


def test_no_leakage_provenance_refuses_overlap():
    p, y = _nonmonotone_sample(n=2000)
    keys = [f"d{i}" for i in range(len(p))]
    with pytest.raises(gp.BlendLeakError):
        fit_band_recalibration_oof(p, y, keys, [keys[0]])


def test_platt_fit_improves_or_matches_on_compressed_sample():
    rng = np.random.default_rng(5)
    z = rng.normal(-1.4, 1.0, size=8000)
    p_true = 1 / (1 + np.exp(-z))
    y = (rng.random(8000) < p_true).astype(float)
    p_comp = 1 / (1 + np.exp(-(z / 1.45)))
    a, b = fit_platt(p_comp, y)
    assert gp.logloss(apply_platt(p_comp, a, b), y).mean() < gp.logloss(p_comp, y).mean()


def test_band_table_bands_match_preregistered_edges():
    p, y = _nonmonotone_sample(n=3000)
    t = fit_band_table(p, y)
    assert t.edges == (0.0, 0.10, 0.25, 0.45, 1.0)
    assert sum(t.n) == 3000
