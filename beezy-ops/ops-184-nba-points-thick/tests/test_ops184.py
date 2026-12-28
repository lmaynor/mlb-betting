"""Unit tests for OPS-184 NBA Points thick model."""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_PKG_DIR = Path(__file__).resolve().parents[1]
if str(_PKG_DIR) not in sys.path:
    sys.path.insert(0, str(_PKG_DIR))

from diagnostic import run_location_diagnostic  # noqa: E402
from features import FEATURE_COLUMNS, build_features_from_df  # noqa: E402
from grade import (  # noqa: E402
    calibration_slope,
    close_witness_metrics,
    ece,
    game_clustered_bootstrap,
    log_loss,
    rung_bias_table,
)
from model import MAX_POINTS, ComponentModel, PointsModel, compute_p_dnp, interp_cdf_matrix  # noqa: E402
from run import _grade_window, _load_locked_model, get_paired_grading_df  # noqa: E402


def _make_synthetic_boxscores(n_games: int = 8) -> pd.DataFrame:
    """Create a deterministic two-team synthetic regular-season boxscore table."""
    rows = []
    start = date(2025, 11, 1)
    for g in range(n_games):
        g_id = 1000 + g
        g_date = start + timedelta(days=2 * g)
        team_pts = 110 + (g % 5) * 3
        opp_pts = 106 + ((g + 2) % 5) * 2
        for team, opp, ts, os_ in [("BOS", "NY", team_pts, opp_pts), ("NY", "BOS", opp_pts, team_pts)]:
            for idx in range(2):
                aid = (10 if team == "BOS" else 20) + idx
                is_dnp = (g == 3) and (aid == 10)
                fg3m = 0 if is_dnp else 2 + (g + idx) % 3
                fg2m = 0 if is_dnp else 4 + (g % 4)
                fgm = fg2m + fg3m
                ftm = 0 if is_dnp else 3 + idx
                pts = 2 * fg2m + 3 * fg3m + ftm
                rows.append(
                    {
                        "game_id": g_id,
                        "season": 2026,
                        "game_date": g_date,
                        "athlete_id": aid,
                        "minutes": np.nan if is_dnp else float(28 + 4 * idx + (g % 3)),
                        "field_goals_made": np.nan if is_dnp else fgm,
                        "field_goals_attempted": np.nan if is_dnp else fgm + 6,
                        "three_point_field_goals_made": np.nan if is_dnp else fg3m,
                        "three_point_field_goals_attempted": np.nan if is_dnp else fg3m + 3,
                        "free_throws_made": np.nan if is_dnp else ftm,
                        "free_throws_attempted": np.nan if is_dnp else ftm + 1,
                        "offensive_rebounds": 0 if is_dnp else 2,
                        "turnovers": 0 if is_dnp else 2,
                        "points": np.nan if is_dnp else pts,
                        "starter": (not is_dnp) and (idx == 0),
                        "did_not_play": is_dnp,
                        "team_abbreviation": team,
                        "opponent_team_abbreviation": opp,
                        "team_score": ts,
                        "opponent_team_score": os_,
                        "season_type": 2,
                    }
                )
    return pd.DataFrame(rows)


def _make_synthetic_panel(n_rows: int = 200, seed: int = 123, actual_shift: float = 0.0) -> pd.DataFrame:
    """Create a synthetic fit/dev panel with realistic feature columns and NegBin-like actuals."""
    rng = np.random.default_rng(seed)
    min_mean = rng.uniform(14.0, 36.0, size=n_rows)
    min_sd = rng.uniform(3.0, 7.0, size=n_rows)
    ppm = rng.uniform(0.35, 0.85, size=n_rows)
    pace_team = rng.normal(100.0, 3.0, size=n_rows)
    opp_conc = rng.normal(1.12, 0.05, size=n_rows)
    is_home = rng.integers(0, 2, size=n_rows).astype(float)
    rest_days = rng.integers(1, 5, size=n_rows).astype(float)
    team_missing_min_l10 = rng.uniform(0.0, 40.0, size=n_rows)

    mu = min_mean * ppm * np.exp(0.03 * is_home + 0.005 * (pace_team - 100.0)) + actual_shift
    mu = np.maximum(mu, 1.0)
    k = 12.0
    p_nb = k / (k + mu)
    actual = rng.negative_binomial(k, p_nb).astype(float)

    return pd.DataFrame(
        {
            "game_id": np.arange(n_rows) // 4 + 5000,
            "min_mean": min_mean,
            "min_sd": min_sd,
            "ppm": ppm,
            "pm_2ptm": 0.6 * ppm / 2.0,
            "pm_3ptm": 0.25 * ppm / 3.0,
            "pm_ftm": 0.15 * ppm,
            "dnp_rate": np.zeros(n_rows),
            "own_inj_listed": np.zeros(n_rows),
            "own_inj_q_or_worse": np.zeros(n_rows),
            "pace_team": pace_team,
            "opp_conc": opp_conc,
            "is_home": is_home,
            "rest_days": rest_days,
            "team_missing_min_l10": team_missing_min_l10,
            "is_dnp": np.zeros(n_rows, dtype=bool),
            "actual": actual,
        }
    )


def test_feature_no_same_game_leakage() -> None:
    """(a) Corrupting a game's box score must leave that game's feature row identical."""
    raw = _make_synthetic_boxscores(n_games=8)
    feats_clean = build_features_from_df(raw)

    target_game = 1005
    target_athlete = 10
    raw_corrupt = raw.copy()
    mask_game = raw_corrupt["game_id"] == target_game
    # Corrupt both the target athlete's stats and opponent/team scoring stats in target_game.
    raw_corrupt.loc[mask_game, "points"] = 99
    raw_corrupt.loc[mask_game, "minutes"] = 47.0
    raw_corrupt.loc[mask_game, "field_goals_made"] = 35
    raw_corrupt.loc[mask_game, "field_goals_attempted"] = 45
    raw_corrupt.loc[mask_game, "three_point_field_goals_made"] = 15
    raw_corrupt.loc[mask_game, "three_point_field_goals_attempted"] = 20
    raw_corrupt.loc[mask_game, "free_throws_made"] = 14
    raw_corrupt.loc[mask_game, "free_throws_attempted"] = 15
    raw_corrupt.loc[mask_game, "turnovers"] = 12
    raw_corrupt.loc[mask_game, "offensive_rebounds"] = 15
    raw_corrupt.loc[mask_game, "team_score"] = 199
    raw_corrupt.loc[mask_game, "opponent_team_score"] = 199
    raw_corrupt.loc[mask_game, "did_not_play"] = False

    feats_corrupt = build_features_from_df(raw_corrupt)

    row_clean = (
        feats_clean[
            (feats_clean["game_id"] == target_game) & (feats_clean["athlete_id"] == target_athlete)
        ]
        .iloc[0]
    )
    row_corrupt = (
        feats_corrupt[
            (feats_corrupt["game_id"] == target_game)
            & (feats_corrupt["athlete_id"] == target_athlete)
        ]
        .iloc[0]
    )

    for col in FEATURE_COLUMNS:
        v1, v2 = row_clean[col], row_corrupt[col]
        if pd.isna(v1):
            assert pd.isna(v2), f"Mismatch in {col} on target game"
        else:
            assert v1 == pytest.approx(v2, rel=0.0, abs=1e-7), f"Leakage detected in {col}"

    # Verify the subsequent game DOES reflect the corrupted game's box score.
    next_clean = feats_clean[
        (feats_clean["game_id"] == target_game + 1) & (feats_clean["athlete_id"] == target_athlete)
    ].iloc[0]
    next_corrupt = feats_corrupt[
        (feats_corrupt["game_id"] == target_game + 1) & (feats_corrupt["athlete_id"] == target_athlete)
    ].iloc[0]
    assert next_clean["ppm"] != pytest.approx(next_corrupt["ppm"], abs=1e-5)

    # Verify ppm == 2*pm_2ptm + 3*pm_3ptm + pm_ftm on non-null rows.
    valid = feats_clean["ppm"].notna()
    reconstructed = (
        2.0 * feats_clean.loc[valid, "pm_2ptm"]
        + 3.0 * feats_clean.loc[valid, "pm_3ptm"]
        + feats_clean.loc[valid, "pm_ftm"]
    )
    np.testing.assert_allclose(feats_clean.loc[valid, "ppm"], reconstructed, rtol=1e-5, atol=1e-5)


@pytest.mark.parametrize("model_cls", [PointsModel, ComponentModel])
def test_pmf_normalization_and_monotone_prob_over(model_cls: type) -> None:
    """(b) PMF sums to 1 within 1e-6 and prob_over is non-increasing in line."""
    fit_df = _make_synthetic_panel(n_rows=200, seed=7)
    lines = np.arange(0.5, 45.5, 1.0)

    for shift in (-1.5, 0.0, 1.5):
        mdl = model_cls(shift=shift).fit(fit_df)
        sample_rows = [
            fit_df.iloc[0].to_dict(),
            # Missing-history fallback row.
            {"min_mean": np.nan, "ppm": np.nan, "pm_2ptm": np.nan, "pm_3ptm": np.nan, "pm_ftm": np.nan},
        ]
        for row in sample_rows:
            pmf = mdl.pmf(row)
            assert pmf.shape == (81,)
            assert np.all(pmf >= 0.0)
            assert abs(float(pmf.sum()) - 1.0) < 1e-6

            probs = [mdl.prob_over(row, float(line)) for line in lines]
            assert all(0.0 <= p <= 1.0 for p in probs)
            assert all(probs[i] >= probs[i + 1] - 1e-12 for i in range(len(probs) - 1))


@pytest.mark.parametrize("model_cls", [PointsModel, ComponentModel])
def test_shift_moves_prob_over_in_expected_direction(model_cls: type) -> None:
    """(c) Positive shift increases prob_over; negative shift decreases prob_over."""
    fit_df = _make_synthetic_panel(n_rows=200, seed=11)
    row = fit_df.iloc[5].to_dict()
    line = 17.5

    m_neg = model_cls(shift=-2.0).fit(fit_df)
    m_zero = model_cls(shift=0.0).fit(fit_df)
    m_pos = model_cls(shift=2.0).fit(fit_df)

    p_neg = m_neg.prob_over(row, line)
    p_zero = m_zero.prob_over(row, line)
    p_pos = m_pos.prob_over(row, line)

    assert p_neg < p_zero < p_pos


@pytest.mark.parametrize("model_cls", [PointsModel, ComponentModel])
def test_dnp_mass_reduces_prob_over_zero_point_five(model_cls: type) -> None:
    """(d) A row with dnp_rate=1 has p_dnp >= 0.5 and prob_over(0.5) < 0.5."""
    fit_df = _make_synthetic_panel(n_rows=200, seed=19)
    mdl = model_cls(shift=0.0).fit(fit_df)

    row = fit_df.iloc[0].to_dict()
    row["dnp_rate"] = 1.0
    row["own_inj_q_or_worse"] = 0.0
    row["own_inj_listed"] = 0.0

    p_dnp = compute_p_dnp(pd.DataFrame([row]))[0]
    assert p_dnp == pytest.approx(0.5)
    assert mdl.prob_over(row, 0.5) < 0.5

    # Clipped at 0.6 when injury flags are also active.
    row["own_inj_q_or_worse"] = 1.0
    row["own_inj_listed"] = 1.0
    assert compute_p_dnp(pd.DataFrame([row]))[0] == pytest.approx(0.6)


def test_model_serialization_roundtrip() -> None:
    """to_dict / from_dict preserves predictions identically for both models."""
    fit_df = _make_synthetic_panel(n_rows=180, seed=29)
    row = fit_df.iloc[10].to_dict()

    for cls in (PointsModel, ComponentModel):
        mdl = cls(shift=0.75).fit(fit_df)
        reloaded = cls.from_dict(mdl.to_dict())
        np.testing.assert_allclose(mdl.pmf(row), reloaded.pmf(row), atol=1e-12)
        assert mdl.prob_over(row, 18.5) == pytest.approx(reloaded.prob_over(row, 18.5), abs=1e-12)


def test_diagnostic_detects_systematic_shift() -> None:
    """run_location_diagnostic picks a positive shift when dev actuals are shifted up."""
    fit_df = _make_synthetic_panel(n_rows=400, seed=31, actual_shift=0.0)
    dev_df = _make_synthetic_panel(n_rows=400, seed=32, actual_shift=3.0)
    res = run_location_diagnostic(fit_df=fit_df, dev_df=dev_df)
    assert res["chosen_shift"] > 0.0
    assert "low" in res["dev_bias_unshifted"]
    assert "mid" in res["dev_bias_unshifted"]
    assert "high" in res["dev_bias_unshifted"]


def test_grade_metrics_bootstrap_and_push_exclusion() -> None:
    """Verify ECE, calibration slope, rung bias, deterministic cluster bootstrap, and pushes."""
    rng = np.random.default_rng(99)
    n = 300
    p_true = rng.uniform(0.2, 0.8, size=n)
    y = rng.binomial(1, p_true)
    p_inc = np.clip(p_true + rng.normal(0.0, 0.12, size=n), 0.02, 0.98)
    game_ids = np.arange(n) // 5

    assert log_loss(y, p_true) < log_loss(y, p_inc)
    assert 0.0 <= ece(y, p_true) <= 1.0
    slope = calibration_slope(y, p_true)
    assert np.isfinite(slope) and slope > 0.0

    b1 = game_clustered_bootstrap(y, p_true, p_inc, game_ids, n_boot=200, seed=42)
    b2 = game_clustered_bootstrap(y, p_true, p_inc, game_ids, n_boot=200, seed=42)
    assert b1 == b2
    assert b1["diff_mean"] < 0.0
    assert b1["n_games"] == 60

    actual = rng.uniform(5.0, 40.0, size=50)
    strikes = np.array([10.5, 28.5, 38.5])
    probs = (actual[:, None] > strikes[None, :]).astype(float) * 0.8 + 0.1
    rt = rung_bias_table(actual, probs, strikes=strikes)
    assert set(rt["by_band"].keys()) == {"low", "mid", "high", "overall"}

    df_pair = pd.DataFrame(
        {
            "in_incumbent": [True, True, True, False],
            "actual": [20.0, 22.0, 18.0, 25.0],
            "open_line": [20.0, 21.5, 19.5, 20.5],
        }
    )
    graded, n_total, n_pushes = get_paired_grading_df(df_pair)
    assert n_total == 3
    assert n_pushes == 1
    assert len(graded) == 2
    assert graded["y_eval"].tolist() == [1, 0]


def test_close_witness_metrics_and_unshifted_rung_grading() -> None:
    """close_witness_metrics returns finite log losses and counts pushes; _grade_window emits both additions."""
    df_cw = pd.DataFrame(
        {
            "actual": [20.0, 15.0, 25.0, 18.0, 30.0, 12.0, 22.0, 16.0, 28.0, 14.0],
            "close_modal_line": [20.0, 15.0, 22.5, 19.5, 27.5, 14.5, 20.5, 18.5, 24.5, 16.5],
            "p_close_modal": [0.50, 0.50, 0.62, 0.41, 0.68, 0.35, 0.58, 0.39, 0.66, 0.33],
        }
    )
    model_probs_at_close = np.array([0.48, 0.52, 0.65, 0.38, 0.71, 0.31, 0.60, 0.42, 0.69, 0.29])

    cw = close_witness_metrics(df_cw, model_probs_at_close)
    assert cw["n_pushes"] == 2
    assert cw["n_rows"] == 8
    assert set(cw.keys()) == {"n_rows", "n_pushes", "model_at_close", "market_close_devig"}
    for arm_key in ("model_at_close", "market_close_devig"):
        arm = cw[arm_key]
        assert arm["n_rows"] == 8
        assert np.isfinite(arm["log_loss"])
        assert 0.0 <= arm["ece"] <= 1.0
        assert np.isfinite(arm["calibration_slope"])

    # Also verify stage-level window grading helper builds unshifted rung bias & close_witness.
    fit_df = _make_synthetic_panel(n_rows=120, seed=55)
    mdl = PointsModel(shift=1.5).fit(fit_df)
    cfg = {"chosen_arm": "primary", "primary_model": mdl.to_dict()}
    unshifted = _load_locked_model(cfg, shift_override=0.0)
    assert unshifted.shift == pytest.approx(0.0)

    win_df = fit_df.iloc[:10].copy()
    win_df["in_incumbent"] = True
    win_df["open_line"] = 18.5
    win_df["close_modal_line"] = 19.5
    win_df["p_close_modal"] = 0.52
    win_df["p_calib"] = 0.50
    win_df["p_glm"] = 0.50
    win_df["p_lgb"] = 0.50
    # Force 1 open-only push (row 0) and 2 close-only pushes (rows 1, 2).
    win_df.iloc[0, win_df.columns.get_loc("actual")] = 18.5
    win_df.iloc[1, win_df.columns.get_loc("actual")] = 19.5
    win_df.iloc[2, win_df.columns.get_loc("actual")] = 19.5
    win_df.iloc[3, win_df.columns.get_loc("actual")] = 24.0
    win_df.iloc[4, win_df.columns.get_loc("actual")] = 12.0

    report, _, _ = _grade_window(win_df, mdl, unshifted)
    assert "rung_bias_unshifted" in report
    assert (
        report["rung_bias"]["by_band"]["low"]["mean_pred"]
        > report["rung_bias_unshifted"]["by_band"]["low"]["mean_pred"]
    )
    assert report["n_pushes"] == 1
    assert report["close_witness"]["n_pushes"] == 2
    assert report["close_witness"]["n_rows"] == 8
    assert np.isfinite(report["close_witness"]["model_at_close"]["log_loss"])
    assert np.isfinite(report["close_witness"]["market_close_devig"]["log_loss"])


# ---------------------------------------------------------------------------
# ITEM 6 regression tests (Dec 11, 2026): discrete CDF boundary audit.
# Hand-computed reference distribution:
#   P(Y=0)=0.05, P(Y=10)=0.10, P(Y=24)=0.20, P(Y=25)=0.30, P(Y=26)=0.25,
#   P(Y=40)=0.10  (sums to 1)
# Exact discrete rule: P(Y + s > L) = 1 - F(floor(L - s)).
# The pre-fix interpolated CDF overstated P(Y > k) at integer k by
# 0.5 * P(Y = k) and, under the retired +0.50 shift, overstated every
# half-integer strike by 0.5 * P(Y = strike - 0.5).
# ---------------------------------------------------------------------------

_REF_PMF = np.zeros(MAX_POINTS + 1)
_REF_PMF[0] = 0.05
_REF_PMF[10] = 0.10
_REF_PMF[24] = 0.20
_REF_PMF[25] = 0.30
_REF_PMF[26] = 0.25
_REF_PMF[40] = 0.10


class _RefStubModel(PointsModel):
    """PointsModel whose unshifted PMF is the hand-computed reference."""

    def _unshifted_pmf_batch(self, df: pd.DataFrame) -> np.ndarray:
        return np.tile(_REF_PMF, (len(df), 1))


_REF_ROW = {"min_mean": 20.0}


@pytest.mark.parametrize(
    "shift,line,expected",
    [
        # shift 0: half-integer lines exact; integer lines exclude the push mass.
        (0.0, 0.0, 0.95),
        (0.0, 0.5, 0.95),
        (0.0, 10.0, 0.85),
        (0.0, 10.5, 0.85),
        (0.0, 24.0, 0.65),
        (0.0, 24.5, 0.65),
        (0.0, 25.0, 0.35),  # NOT 0.50: P(Y=25)=0.30 is a push, not an over.
        (0.0, 25.5, 0.35),
        (0.0, 26.0, 0.10),
        (0.0, 40.0, 0.0),
        (0.0, 40.5, 0.0),
        # +0.50 shift (retired in production; the boundary rule must still
        # be exact if a shift is ever passed): half-integer strikes map to
        # integer targets and must NOT gain 0.5 * P(Y = line - 0.5).
        (0.5, 0.5, 0.95),
        (0.5, 10.5, 0.85),
        (0.5, 24.5, 0.65),  # pre-fix defect returned 0.75
        (0.5, 25.5, 0.35),  # pre-fix defect returned 0.50
        (0.5, 40.5, 0.0),
        # Quarter shifts: no fractional-mass leakage either way.
        (0.25, 24.5, 0.65),
        (0.25, 25.0, 0.65),
        (-0.5, 24.5, 0.35),
        (-0.5, 25.5, 0.10),
    ],
)
def test_prob_over_exact_discrete_boundary(shift: float, line: float, expected: float) -> None:
    """prob_over equals 1 - F(floor(line - shift)) on the reference distribution."""
    mdl = _RefStubModel(shift=shift)
    assert mdl.prob_over(_REF_ROW, line) == pytest.approx(expected, abs=1e-12)


def test_cdf_grid_exact_at_integer_and_half_integer_strikes() -> None:
    """cdf_grid at strike 25 is F(25)=0.65 (push mass included in the CDF)."""
    mdl = _RefStubModel(shift=0.0)
    got = mdl.cdf_grid(_REF_ROW, [24.5, 25.0, 25.5, 40.0])
    np.testing.assert_allclose(got, [0.35, 0.65, 0.65, 1.0], atol=1e-12)


def test_interp_cdf_matrix_is_step_function_not_interpolated() -> None:
    """Direct unit check: F(t) is constant between integers, jumps at integers."""
    cdfs = np.cumsum(_REF_PMF)[None, :]
    targets = np.array([[24.0, 24.25, 24.5, 24.99, 25.0, 25.5, 25.99, 26.0]])
    got = interp_cdf_matrix(cdfs, targets)
    np.testing.assert_allclose(got[0], [0.35, 0.35, 0.35, 0.35, 0.65, 0.65, 0.65, 0.90], atol=1e-12)
    # Per-row (N,) form agrees.
    got_rows = interp_cdf_matrix(np.tile(cdfs, (3, 1)), np.array([25.0, 24.5, 26.0]))
    np.testing.assert_allclose(got_rows, [0.65, 0.35, 0.90], atol=1e-12)
