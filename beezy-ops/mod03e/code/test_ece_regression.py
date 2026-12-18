"""Regression tests for step2_core_model.ece (standard equal-count ECE).

Pins the defect reconciled in MOD-48-ECE-RECONCILIATION-2026-12-18.md:
ece() took the MEAN of the ten count-weighted bin terms instead of
their SUM, deflating ECE by exactly 10x wherever this function (or its
copies in mod-48 metrics.py / mod-pra-refinement common_lane.py) graded
a panel. The cases below have exactly known standard ECE values.
"""
import os
import sys

import numpy as np
import pytest

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
if CODE_DIR not in sys.path:
    sys.path.insert(0, CODE_DIR)

import step2_core_model  # noqa: E402


def test_ece_attains_abs_bias_exactly():
    # ECE must equal |bias| = 0.30 here; the defective version gives 0.03.
    p = np.full(100, 0.2)
    y = np.tile([1.0, 0.0], 50)
    assert abs(step2_core_model.ece(p, y) - 0.30) < 1e-12
    assert abs(step2_core_model.ece(p, y) - abs(p.mean() - y.mean())) < 1e-12


def test_ece_two_groups_exact_value_bias_zero():
    # Standard ECE is exactly 0.25; the defective version gives 0.025.
    p = np.concatenate([np.full(100, 0.25), np.full(100, 0.75)])
    y = np.concatenate([np.tile([1.0, 0.0], 50), np.tile([1.0, 0.0], 50)])
    assert abs(step2_core_model.ece(p, y) - 0.25) < 1e-12


def test_ece_perfect_predictions_zero():
    p = np.concatenate([np.zeros(50), np.ones(50)])
    assert step2_core_model.ece(p, p.copy()) == 0.0


if __name__ == "__main__":
    sys.exit(pytest.main([os.path.abspath(__file__), "-q"]))
