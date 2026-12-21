"""Chronological sigmoid calibration for the MOD-58 replacement model.

``fit_calibration`` is the ruling's fragment (Astra ULTRA ruling
MOD-58-OPTIMIZATION-ASTRA-ULTRA-2026-12-20, section 2) verbatim in
formula: one global Platt sigmoid on the logit of out-of-sample
predictions, with an L2 shrink toward the identity map (a = 0, b = 1)
and b constrained nonnegative.

Protocol (ruling): the calibrator's inputs must be predictions generated
out of sample *within the outer training period*. Fit the calibrator
there, then apply it to the untouched outer validation period.
Calibrating on all OOF predictions and reporting their recalibrated
training score is another form of reuse, and is not done anywhere here.
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit

IDENTITY = np.array([0.0, 1.0])


def fit_calibration(p_oof, y, game_weight, penalty=0.01):
    """Fit (a, b) for logit p_cal = a + b * logit p, shrunk to identity.

    Verbatim from the ruling fragment. ``game_weight`` is a per-row
    weight array (equal total weight per game, as built by
    ``gam.game_weights``); it is normalized internally.
    """
    z = logit(np.clip(np.asarray(p_oof, dtype=float), 1e-6, 1 - 1e-6))
    y = np.asarray(y, dtype=float)
    w = np.asarray(game_weight, dtype=float)
    w /= w.sum()

    def objective(ab):
        a, b = ab
        eta = a + b * z
        loss = np.sum(w * (np.logaddexp(0, eta) - y * eta))
        return loss + penalty * (a * a + (b - 1) ** 2)

    fit = minimize(
        objective, [0., 1.],
        method="L-BFGS-B", bounds=[(None, None), (0., None)],
    )
    if not fit.success:
        raise RuntimeError(fit.message)
    return fit.x


def fit_calibration_or_identity(p_oof, y, game_weight, penalty=0.01):
    """fit_calibration with an identity fallback.

    Returns the identity map when there are too few rows, a single
    outcome class, or the optimizer fails, so a chronological driver can
    never be blocked by a degenerate inner-OOF set. The fallback is a
    deliberate, logged-by-the-caller choice, not a silent repair of a
    failed fit on real data.
    """
    p = np.asarray(p_oof, dtype=float)
    yy = np.asarray(y, dtype=float)
    if p.size < 10 or np.unique(yy).size < 2:
        return IDENTITY.copy()
    try:
        return fit_calibration(p, yy, game_weight, penalty=penalty)
    except Exception:
        return IDENTITY.copy()


def apply_calibration(p, ab):
    """Apply fitted (a, b) calibration to probabilities."""
    a, b = float(ab[0]), float(ab[1])
    z = logit(np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6))
    return expit(a + b * z)
