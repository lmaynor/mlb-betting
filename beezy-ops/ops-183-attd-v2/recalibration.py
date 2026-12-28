"""Out-of-fold logit recalibration for MOD-45 ATTD v2 (ITEM 5, Neon fix program).

Temperature here is a logit SCALE (multiplier on logit(p)), fit by minimizing
log loss on PRIOR out-of-fold rows only. A scale > 1 expands compressed
probabilities (the model's calibration slope was 1.37-1.47, i.e. too
compressed); < 1 shrinks them. The fitted scale is frozen, provenance-checked
against the graded fold's row keys via the shared grading protocol, and only
then applied to the holdout fold. Fitting on any row of the fold being graded
raises grading_protocol.BlendLeakError.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Tuple

import numpy as np

import grading_protocol as gp

EPS = 1e-6


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def apply_logit_scale(p: np.ndarray, scale: float) -> np.ndarray:
    """Return sigmoid(scale * logit(p)), clipped to (eps, 1-eps)."""
    z = scale * _logit(p)
    out = 1.0 / (1.0 + np.exp(-z))
    return np.clip(out, EPS, 1.0 - EPS)


def _mean_logloss(p: np.ndarray, y: np.ndarray) -> float:
    return float(gp.logloss(np.asarray(p, dtype=float), np.asarray(y, dtype=float)).mean())


def fit_logit_scale(p_dev: np.ndarray, y_dev: np.ndarray) -> float:
    """Fit the logit scale on dev/OOF rows by coarse grid + golden-section refine."""
    p = np.asarray(p_dev, dtype=float)
    y = np.asarray(y_dev, dtype=float)
    if len(p) < 20 or len(np.unique(y)) < 2:
        raise ValueError("need >= 20 dev rows with both outcomes to fit a logit scale")

    def loss(s: float) -> float:
        return _mean_logloss(apply_logit_scale(p, s), y)

    grid = np.round(np.arange(0.20, 3.001, 0.05), 4)
    losses = [loss(s) for s in grid]
    s0 = float(grid[int(np.argmin(losses))])
    lo, hi = max(0.05, s0 - 0.05), s0 + 0.05
    gr = (np.sqrt(5.0) - 1.0) / 2.0
    a, b = lo, hi
    c, d = b - gr * (b - a), a + gr * (b - a)
    for _ in range(60):
        if loss(c) < loss(d):
            b, d = d, c
            c = b - gr * (b - a)
        else:
            a, c = c, d
            d = a + gr * (b - a)
    return float((a + b) / 2.0)


@dataclass
class RecalibrationRecord:
    """Frozen logit scale with dev/OOF provenance (mirrors BlendWeightRecord)."""

    scale: float
    fit_row_keys: Tuple[str, ...]
    fit_source: str = "dev_oof"
    frozen: bool = True

    def check_against(self, graded_row_keys: Iterable) -> None:
        """Refuse if the scale was fit on (or cannot be proven disjoint from) graded rows."""
        rec = gp.BlendWeightRecord(weight=self.scale, fit_source=self.fit_source,
                                   fit_row_keys=self.fit_row_keys, frozen=self.frozen)
        gp.check_blend_provenance(rec, graded_row_keys)


def fit_recalibration_oof(p_dev, y_dev, dev_row_keys, graded_row_keys) -> RecalibrationRecord:
    """Fit the logit scale on prior OOF rows ONLY and verify disjointness from the graded fold.

    The graded fold's predictions/labels are never inputs here; only its row
    keys are used, for the provenance check.
    """
    keys = tuple(str(k) for k in dev_row_keys)
    scale = fit_logit_scale(p_dev, y_dev)
    record = RecalibrationRecord(scale=scale, fit_row_keys=keys)
    record.check_against(graded_row_keys)
    return record
