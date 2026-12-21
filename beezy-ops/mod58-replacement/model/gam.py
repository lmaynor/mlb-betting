"""Penalized logistic GAM for the MOD-58 replacement win model.

Specification (Astra ULTRA ruling MOD-58-OPTIMIZATION-ASTRA-ULTRA-2026-12-20,
section 2):

* Target: eventual home win, including overtime.
* Features: the 37 from ``features.win_features``.
* Equal total weight per game.
* Single penalty chosen from the locked grid {1e-4, 1e-3, 1e-2, 1e-1} by
  inner chronological validation inside expanding chronological outer
  folds.
* Penalty = ridge on all coefficients PLUS a difference penalty on
  adjacent time coefficients within each of the 5 basis-interacted
  blocks (intercept, z, tanh, prior_advantage, possession; 6 knot
  positions each).
* Monotone constraints b_k, c_k >= 0 on the z-block and tanh-block
  coefficients. Standardization divides by positive training-only
  scales, so the sign constraint is identical in standardized and
  original feature space. Enforcement: box bounds in L-BFGS-B
  (a projected/bounded optimizer), with a final clip of the constrained
  coefficients at 0 so returned coefficients satisfy the constraints
  exactly.
* Standardization (weighted mean / SD) computed from training data only,
  refit inside every inner and outer training window.
* Calibration: ``calibration.fit_calibration`` fitted on predictions
  generated out of sample within the outer training period (the inner
  folds' validation predictions under the chosen penalty), then applied
  to the outer validation fold. See calibration.py.

Only numpy / scipy are used.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

try:  # package import (model.gam) or flat import (gam on sys.path)
    from .calibration import apply_calibration, fit_calibration_or_identity
    from .features import MAIN_BLOCKS, N_FEATURES
except ImportError:  # pragma: no cover
    from calibration import apply_calibration, fit_calibration_or_identity
    from features import MAIN_BLOCKS, N_FEATURES

PENALTY_GRID = (1e-4, 1e-3, 1e-2, 1e-1)
_CONSTRAINED_BLOCKS = ("z", "tanh")
_CONSTRAINED_IDX = np.concatenate(
    [np.arange(MAIN_BLOCKS[b].start, MAIN_BLOCKS[b].stop) for b in _CONSTRAINED_BLOCKS]
)


def game_weights(game_id) -> np.ndarray:
    """Equal total weight per game: each game sums to 1 / n_games."""
    gid = np.asarray(game_id)
    games, counts = np.unique(gid, return_counts=True)
    per_game = dict(zip(games.tolist(), counts.tolist()))
    w = np.array([1.0 / per_game[g] for g in gid.tolist()], dtype=float)
    return w / len(games)


def _penalty_matrix(n_features: int = N_FEATURES) -> np.ndarray:
    """P such that beta^T P beta = ||beta||^2 + sum of squared adjacent
    differences within each basis-interacted block."""
    P = np.eye(n_features)
    for sl in MAIN_BLOCKS.values():
        idx = np.arange(sl.start, sl.stop)
        for a, b in zip(idx[:-1], idx[1:]):
            P[a, a] += 1.0
            P[b, b] += 1.0
            P[a, b] -= 1.0
            P[b, a] -= 1.0
    return P


_PENALTY_MATRIX = _penalty_matrix()


class PenalizedLogisticGAM:
    """Penalized logistic regression over the 37 win_features.

    ``coef_`` are coefficients in *standardized* feature space (use
    ``predict_proba`` / ``linear_predictor``, which apply the stored
    training-only scaler). ``to_original_scale()`` maps them back to raw
    feature space. The z/tanh block entries of both representations are
    >= 0 (standardization scales are positive).
    """

    def __init__(self, penalty: float = 1e-2):
        if penalty not in PENALTY_GRID:
            raise ValueError(f"penalty {penalty} not in locked grid {PENALTY_GRID}")
        self.penalty = float(penalty)

    def fit(self, X, y, game_id):
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float)
        if X.ndim != 2 or X.shape[1] != N_FEATURES:
            raise ValueError(f"X must be (n, {N_FEATURES}), got {X.shape}")
        if X.shape[0] != y.shape[0]:
            raise ValueError("X and y row counts differ")
        w = game_weights(game_id)

        # Standardization from training data only (game-equal weights).
        self.mean_ = np.average(X, axis=0, weights=w)
        var = np.average((X - self.mean_) ** 2, axis=0, weights=w)
        self.scale_ = np.sqrt(var)
        self.scale_[self.scale_ < 1e-12] = 1.0
        Xs = (X - self.mean_) / self.scale_

        lam = self.penalty
        P = _PENALTY_MATRIX

        def objective(beta):
            eta = Xs @ beta
            loss = np.sum(w * (np.logaddexp(0, eta) - y * eta))
            return loss + lam * float(beta @ P @ beta)

        def gradient(beta):
            eta = Xs @ beta
            resid = w * (expit(eta) - y)
            return Xs.T @ resid + 2.0 * lam * (P @ beta)

        bounds = [
            (0.0, None) if j in _CONSTRAINED_IDX_SET else (None, None)
            for j in range(N_FEATURES)
        ]
        res = minimize(
            objective, np.zeros(N_FEATURES), jac=gradient,
            method="L-BFGS-B", bounds=bounds,
        )
        if not res.success and res.fun > objective(np.zeros(N_FEATURES)):
            raise RuntimeError(f"GAM fit failed: {res.message}")
        beta = np.asarray(res.x, dtype=float)
        # Exact constraint satisfaction (removes optimizer epsilon).
        beta[_CONSTRAINED_IDX] = np.clip(beta[_CONSTRAINED_IDX], 0.0, None)
        self.coef_ = beta
        self.n_train_ = int(X.shape[0])
        self.train_games_ = int(len(np.unique(np.asarray(game_id))))
        return self

    def linear_predictor(self, X):
        X = np.asarray(X, dtype=float)
        return ((X - self.mean_) / self.scale_) @ self.coef_

    def predict_proba(self, X):
        return expit(self.linear_predictor(X))

    def to_original_scale(self):
        """Return (coef, intercept) acting on raw (unstandardized) X."""
        coef = self.coef_ / self.scale_
        intercept = -float(np.sum(self.mean_ * coef))
        return coef, intercept


_CONSTRAINED_IDX_SET = frozenset(_CONSTRAINED_IDX.tolist())


def _weighted_logloss(y, p, w) -> float:
    p = np.clip(np.asarray(p, dtype=float), 1e-8, 1 - 1e-8)
    y = np.asarray(y, dtype=float)
    return float(np.sum(w * -(y * np.log(p) + (1 - y) * np.log1p(-p))))


def _contiguous_chunks(items: list, n_chunks: int) -> list[list]:
    """Split an ordered list into up to n_chunks non-empty contiguous chunks."""
    chunks = [c.tolist() for c in np.array_split(np.arange(len(items)), n_chunks) if len(c)]
    return [[items[i] for i in c] for c in chunks]


def _normalize_games(games_frame) -> list[dict[str, Any]]:
    """Normalize the driver's input to a chronologically sorted game list.

    Accepted forms:
    * a list of per-game dicts: {"game_id", "date", "X" (n_i, 37), "y" (n_i,)}
      ("date" is any sortable chronological key, e.g. "20261101" or an int);
    * a mapping {"X", "y", "game_id", "date"} of row-level arrays, where
      "date" is per-row or per-game (first value per game is used).
    Rows within a game keep their given order.
    """
    if isinstance(games_frame, dict):
        X = np.asarray(games_frame["X"], dtype=float)
        y = np.asarray(games_frame["y"], dtype=float)
        gid = np.asarray(games_frame["game_id"])
        date = np.asarray(games_frame["date"])
        if date.shape[0] != gid.shape[0]:
            # per-game dates aligned with sorted unique game ids is ambiguous;
            # require per-row in that case.
            raise ValueError("mapping form requires per-row 'date'")
        games = []
        for g in np.unique(gid):
            mask = gid == g
            games.append({
                "game_id": g.item() if hasattr(g, "item") else g,
                "date": date[mask][0].item() if hasattr(date[mask][0], "item") else date[mask][0],
                "X": X[mask], "y": y[mask],
            })
    else:
        games = [
            {
                "game_id": g["game_id"],
                "date": g["date"],
                "X": np.asarray(g["X"], dtype=float),
                "y": np.asarray(g["y"], dtype=float),
            }
            for g in games_frame
        ]
    games.sort(key=lambda g: (g["date"], str(g["game_id"])))
    return games


def _fit_predict(train_games, test_games, penalty):
    Xtr = np.vstack([g["X"] for g in train_games])
    ytr = np.concatenate([g["y"] for g in train_games])
    gidtr = np.concatenate([np.full(len(g["y"]), str(g["game_id"])) for g in train_games])
    model = PenalizedLogisticGAM(penalty).fit(Xtr, ytr, gidtr)
    out = []
    for g in test_games:
        out.append(model.predict_proba(g["X"]))
    return model, out


def _inner_oof(train_games, penalty, inner_folds):
    """Expanding inner chronological validation within train_games.

    Returns (mean validation logloss with equal weight per validation
    game-set, oof_rows) where oof_rows covers the validation games of
    every inner fold: list of (game_id, y, p). The earliest chunk is
    never validated (it is always in an inner training window), exactly
    as in any expanding scheme.
    """
    chunks = _contiguous_chunks(train_games, inner_folds + 1)
    if len(chunks) < 2:
        return None, []
    losses, oof = [], []
    for j in range(1, len(chunks)):
        inner_train = [g for c in chunks[:j] for g in c]
        inner_val = chunks[j]
        _, preds = _fit_predict(inner_train, inner_val, penalty)
        ys = np.concatenate([g["y"] for g in inner_val])
        ps = np.concatenate(preds)
        gids = np.concatenate([np.full(len(g["y"]), str(g["game_id"])) for g in inner_val])
        losses.append(_weighted_logloss(ys, ps, game_weights(gids)))
        for g, p in zip(inner_val, preds):
            oof.append((g["game_id"], g["y"], p))
    return float(np.mean(losses)), oof


def fit_gam_chronological(games_frame, n_outer_folds=3, inner_folds=2,
                          penalties=PENALTY_GRID, calibration_penalty=0.01):
    """Expanding chronological outer-fold driver.

    For each outer fold: choose the penalty by inner chronological
    validation on the training games only, refit on all training games,
    fit sigmoid calibration on the inner-OOF predictions of the chosen
    penalty (out of sample within the outer training period only), and
    predict the untouched outer validation games.

    Returns a dict with per-fold metadata (train/test game ids and date
    ranges, chosen penalty, coefficients, scaler, calibration), and the
    concatenated outer OOF predictions (raw and calibrated). No fold
    ever trains on a game dated on or after any game it predicts:
    folds are contiguous blocks of the chronologically sorted game list.
    """
    games = _normalize_games(games_frame)
    if len(games) < 4:
        raise ValueError("need at least 4 games for chronological folds")
    chunks = _contiguous_chunks(games, n_outer_folds + 1)
    if len(chunks) < 2:
        raise ValueError("not enough games for the requested outer folds")

    folds = []
    oof_parts = []
    for j in range(1, len(chunks)):
        train_games = [g for c in chunks[:j] for g in c]
        test_games = chunks[j]

        # Inner chronological validation per candidate penalty.
        inner_scores, inner_oofs = {}, {}
        for pen in penalties:
            score, oof = _inner_oof(train_games, pen, inner_folds)
            if score is not None:
                inner_scores[pen] = score
                inner_oofs[pen] = oof
        if inner_scores:
            best = min(inner_scores.values())
            # Tie-break toward the largest (most regularized) penalty.
            chosen = max(p for p, s in inner_scores.items() if s <= best + 1e-12)
        else:
            chosen = penalties[len(penalties) // 2]

        model, test_preds = _fit_predict(train_games, test_games, chosen)

        # Calibration on inner-OOF predictions only (outer-training period).
        calib_ab = np.array([0.0, 1.0])
        inner_oof_rows = inner_oofs.get(chosen, [])
        if inner_oof_rows:
            p_in = np.concatenate([r[2] for r in inner_oof_rows])
            y_in = np.concatenate([r[1] for r in inner_oof_rows])
            gid_in = np.concatenate(
                [np.full(len(r[1]), str(r[0])) for r in inner_oof_rows]
            )
            calib_ab = fit_calibration_or_identity(
                p_in, y_in, game_weights(gid_in), penalty=calibration_penalty
            )

        coef_raw, intercept_raw = model.to_original_scale()
        fold_oof = []
        for g, p_raw in zip(test_games, test_preds):
            p_cal = apply_calibration(p_raw, calib_ab)
            fold_oof.append({
                "game_id": g["game_id"], "date": g["date"],
                "y": g["y"], "p_raw": p_raw, "p_calibrated": p_cal,
            })
        oof_parts.extend(fold_oof)
        folds.append({
            "fold": j - 1,
            "train_game_ids": [g["game_id"] for g in train_games],
            "test_game_ids": [g["game_id"] for g in test_games],
            "train_dates": [g["date"] for g in train_games],
            "test_dates": [g["date"] for g in test_games],
            "train_max_date": max(g["date"] for g in train_games),
            "test_min_date": min(g["date"] for g in test_games),
            "chosen_penalty": chosen,
            "inner_scores": inner_scores,
            "coefficients": model.coef_,
            "coefficients_original_scale": coef_raw,
            "intercept_original_scale": intercept_raw,
            "scaler_mean": model.mean_,
            "scaler_scale": model.scale_,
            "calibration_ab": calib_ab,
            "model": model,
        })

    return {
        "folds": folds,
        "oof": oof_parts,
        "oof_y": np.concatenate([p["y"] for p in oof_parts]),
        "oof_p_raw": np.concatenate([p["p_raw"] for p in oof_parts]),
        "oof_p_calibrated": np.concatenate([p["p_calibrated"] for p in oof_parts]),
        "oof_game_id": np.concatenate(
            [np.full(len(p["y"]), str(p["game_id"])) for p in oof_parts]
        ),
        "penalty_grid": tuple(penalties),
    }
