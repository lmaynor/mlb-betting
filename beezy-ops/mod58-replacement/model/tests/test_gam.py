import numpy as np
import pytest

from model.features import win_features
from model.gam import PENALTY_GRID, PenalizedLogisticGAM, fit_gam_chronological, game_weights

RNG = np.random.default_rng(58)


def _random_state(rng):
    return {
        "forecast_seconds": float(rng.uniform(30, 2880)),
        "home_margin": int(rng.integers(-25, 26)),
        "possession_sign": int(rng.choice([-1, 0, 1])),
        "ft_remaining": 0,
        "ft_team_sign": 0,
        "ft_probability": 0.0,
        "ft_retains_possession": 0,
        "home_in_bonus": int(rng.integers(0, 2)),
        "away_in_bonus": int(rng.integers(0, 2)),
        "timeouts_home": int(rng.integers(0, 8)),
        "timeouts_away": int(rng.integers(0, 8)),
        "shot_clock": float(rng.uniform(0, 24)),
        "is_overtime": False,
    }


def _make_games(n_games=16, rows_per_game=6, seed=7):
    """Synthetic games: one outcome per game, margin drives the outcome."""
    rng = np.random.default_rng(seed)
    games = []
    for gi in range(n_games):
        strength = rng.normal(0, 3)
        rows, ys = [], []
        for _ in range(rows_per_game):
            st = _random_state(rng)
            st["home_margin"] = int(np.clip(st["home_margin"] + strength, -30, 30))
            rows.append(win_features(st, {
                "combined_pace_per_48": 200.0, "home_ppp": 1.13, "away_ppp": 1.11,
            }))
        # Outcome drawn once per game from its average state.
        eta = 0.08 * strength + 0.02 * np.mean([r[6] for r in rows])
        y = float(rng.random() < 1 / (1 + np.exp(-eta)))
        games.append({
            "game_id": f"g{gi:02d}",
            "date": f"202611{gi + 1:02d}",
            "X": np.array(rows),
            "y": np.full(rows_per_game, y),
        })
    return games


def test_game_weights_equal_per_game():
    w = game_weights(np.array(["a", "a", "a", "b"]))
    assert w[:3].sum() == pytest.approx(w[3])
    assert w.sum() == pytest.approx(1.0)


def test_penalty_grid_is_locked():
    assert PENALTY_GRID == (1e-4, 1e-3, 1e-2, 1e-1)
    with pytest.raises(ValueError):
        PenalizedLogisticGAM(penalty=0.5)


def test_fit_monotone_constraints_hold():
    games = _make_games(n_games=10, rows_per_game=8)
    X = np.vstack([g["X"] for g in games])
    y = np.concatenate([g["y"] for g in games])
    gid = np.concatenate([np.full(len(g["y"]), g["game_id"]) for g in games])
    model = PenalizedLogisticGAM(penalty=1e-3).fit(X, y, gid)
    assert model.coef_.shape == (37,)
    # z block (6:12) and tanh block (12:18) coefficients must be >= 0.
    assert np.all(model.coef_[6:18] >= 0.0)
    coef_raw, _ = model.to_original_scale()
    assert np.all(coef_raw[6:18] >= 0.0)  # positive scales preserve signs
    p = model.predict_proba(X)
    assert np.all((p > 0) & (p < 1))


def test_fit_rejects_wrong_feature_count():
    with pytest.raises(ValueError):
        PenalizedLogisticGAM(1e-2).fit(np.zeros((5, 36)), np.zeros(5), np.array(["a"] * 5))


def test_chronological_driver_no_future_training():
    games = _make_games(n_games=16, rows_per_game=5)
    result = fit_gam_chronological(games, n_outer_folds=3, inner_folds=2)
    folds = result["folds"]
    assert len(folds) == 3
    for fold in folds:
        # Never trains on a later (or same-date) game than it predicts.
        assert fold["train_max_date"] < fold["test_min_date"]
        assert not set(fold["train_game_ids"]) & set(fold["test_game_ids"])
        assert fold["chosen_penalty"] in PENALTY_GRID
        assert fold["coefficients"].shape == (37,)
        assert np.all(fold["coefficients"][6:18] >= 0.0)
        assert fold["calibration_ab"].shape == (2,)
        assert fold["calibration_ab"][1] >= 0.0
    # OOF predictions cover exactly the non-initial games, all valid probs.
    n_oof_games = sum(len(f["test_game_ids"]) for f in folds)
    assert n_oof_games == 12
    assert len(result["oof_y"]) == 12 * 5
    for key in ("oof_p_raw", "oof_p_calibrated"):
        assert np.all((result[key] > 0) & (result[key] < 1))


def test_chronological_driver_accepts_mapping_form():
    games = _make_games(n_games=12, rows_per_game=4)
    frame = {
        "X": np.vstack([g["X"] for g in games]),
        "y": np.concatenate([g["y"] for g in games]),
        "game_id": np.concatenate([np.full(len(g["y"]), g["game_id"]) for g in games]),
        "date": np.concatenate([np.full(len(g["y"]), g["date"]) for g in games]),
    }
    result = fit_gam_chronological(frame, n_outer_folds=2, inner_folds=2)
    for fold in result["folds"]:
        assert fold["train_max_date"] < fold["test_min_date"]
