"""ITEM 7 tests: pre-game status screen + shared-latent-minutes v2.

Synthetic only, no network, no real data.
"""
import ast
import inspect

import numpy as np
import pandas as pd

import dependence_check
import shared_minutes_v2 as v2
from test_scaffold import _synthetic_fit_frame


def _base_frame(n=6):
    df = _synthetic_fit_frame(n_games=2, players_per_game=3).iloc[:n].copy()
    return df.reset_index(drop=True)


def test_screen_keeps_rows_with_missing_realized_minutes():
    """The old screen dropped exactly these rows; the new one must not."""
    df = _base_frame()
    df["realized_minutes"] = np.nan
    kept, report = dependence_check.pregame_status_screen(df)
    assert len(kept) == len(df)
    assert report["n_rows_dropped"] == 0


def test_screen_excludes_only_on_pregame_status():
    df = _base_frame()
    df["pregame_status"] = ["Out", "Active", "Questionable", "Inactive", "Probable", "Available"]
    df["realized_minutes"] = 35.0  # post-outcome: must be ignored either way
    kept, report = dependence_check.pregame_status_screen(df)
    assert report["per_rule_counts"]["pregame_status_out"] == 2
    assert len(kept) == 4
    assert report["n_rows_dropped"] == 2
    assert len(report["dropped_row_ids"]) == 2


def test_screen_excludes_on_t2_flags_and_nonfinite_pregame_inputs():
    df = _base_frame()
    df["in_quarantine"] = [True, False, False, False, False, False]
    df["reject_reason"] = [None, "bad_t2", None, None, None, None]
    df.loc[2, "exp_minutes"] = np.nan
    kept, report = dependence_check.pregame_status_screen(df)
    assert report["per_rule_counts"]["t2_quarantine"] == 1
    assert report["per_rule_counts"]["t2_reject_reason"] == 1
    assert report["per_rule_counts"]["pregame_input_nonfinite"] == 1
    assert len(kept) == 3


def test_screen_ignores_outcome_columns():
    """NaN outcomes / started flags must not cause exclusion."""
    df = _base_frame()
    df["reb"] = np.nan
    df["ast"] = np.nan
    df["started"] = np.nan
    kept, report = dependence_check.pregame_status_screen(df)
    assert len(kept) == len(df)


def test_exclusion_path_reads_no_postoutcome_column():
    """AST check: pregame_status_screen must not subscript any
    post-outcome column name, and its column allow-list must be
    disjoint from the post-outcome set."""
    src = inspect.getsource(dependence_check.pregame_status_screen)
    tree = ast.parse(src)
    subscripted = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
            if isinstance(node.slice.value, str):
                subscripted.add(node.slice.value)
    assert not (subscripted & set(dependence_check.POST_OUTCOME_COLS))
    assert not (set(dependence_check.PREGAME_SCREEN_COLS)
                & set(dependence_check.POST_OUTCOME_COLS))
    # conditioning default is pre-game now
    defaults = dependence_check.run_dependence_check.__defaults__
    assert "realized_minutes" not in defaults[0]
    assert "exp_minutes" in defaults[0]


def test_dependence_check_runs_without_realized_minutes_column():
    df = _base_frame(6)
    df = df.drop(columns=["realized_minutes"])
    res = dependence_check.run_dependence_check(df)
    assert res["nonfinite_screen"]["screen"].startswith("pregame_status_screen")
    assert np.isfinite(res["raw_corr"])


def _params():
    return {"reb": {"calib": 1.0, "r": 12.0},
            "ast": {"calib": 1.0, "r": 10.0},
            "ra_direct": {"calib": 1.0, "r": 11.0}}


def test_v2_pmfs_valid_and_dependent():
    df = _synthetic_fit_frame(n_games=3, players_per_game=4)
    out = v2.v2_pmfs(df, _params())
    for key in ("pmf_v2", "pmf_reb_marg", "pmf_ast_marg"):
        arr = out[key]
        assert arr.shape == (len(df), 62)
        assert np.all(arr >= -1e-9)
        assert np.allclose(arr.sum(axis=1), 1.0, atol=1e-6)
    moments = v2.pmf_moments(out["pmf_reb_marg"], out["pmf_ast_marg"], out["pmf_v2"])
    # shared minutes must induce POSITIVE dependence and variance ratio > 1
    assert moments["implied_corr_mean"] > 0.02
    assert moments["implied_variance_ratio_mean"] > 1.0


def test_v2_zero_minutes_spread_gives_independence():
    """If the minutes distribution is a point mass, the shared-latent
    coupling vanishes: implied correlation ~ 0."""
    df = _synthetic_fit_frame(n_games=2, players_per_game=3)
    for c in ("sd_comp", "sd_blow", "sd_ot"):
        df[c] = 0.25  # near-degenerate minutes distribution
    df["mu_blow"] = df["mu_comp"]
    df["mu_ot"] = df["mu_comp"]
    out = v2.v2_pmfs(df, _params())
    moments = v2.pmf_moments(out["pmf_reb_marg"], out["pmf_ast_marg"], out["pmf_v2"])
    assert abs(moments["implied_corr_mean"]) < 0.02


def test_copula_arm_is_comparator_with_valid_pmf():
    df = _synthetic_fit_frame(n_games=2, players_per_game=3)
    out = v2.v2_pmfs(df, _params())
    cp = v2.copula_pmf(out["pmf_reb_marg"], out["pmf_ast_marg"], rho=0.22,
                       n_draws=500)
    assert cp.shape == out["pmf_v2"].shape
    assert np.allclose(cp.sum(axis=1), 1.0, atol=1e-6)
    assert v2.RHO_PRIOR_REFERENCE == 0.22
