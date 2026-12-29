"""Tests for check_p_ref_equivalence.

SYNTHETIC SLATE ONLY. These tests prove the checker's logic (it passes on
identical columns and fails on each defect class). They are NOT the MOD-35
equivalence proof: that needs a real banked slate scored by both the
consolidated scorer and the standalone sog_refinement2_model.py, neither of
which is reachable from the Mac checkout (see the C1 report).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import check_p_ref_equivalence as ck  # noqa: E402


def _slate(n=200, seed=0):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({
        "game_id": 1000 + np.arange(n) // 10,
        "player_id": 5000 + np.arange(n),
        "line": rng.choice([0.5, 1.5, 2.5, 3.5], n),
        "p_over_ref": rng.uniform(0.05, 0.95, n),
    })
    return df


def _standalone(df):
    return df.rename(columns={"p_over_ref": "p_ref"}).copy()


def test_identical_passes():
    a = _slate()
    r = ck.compare_p_ref(a, _standalone(a))
    assert r["passes"] and r["max_abs_diff"] == 0.0
    assert r["rows_compared"] == len(a)


def test_row_order_irrelevant():
    a = _slate()
    b = _standalone(a).sample(frac=1.0, random_state=3)
    assert ck.compare_p_ref(a, b)["passes"]


def test_tiny_difference_fails_at_exact_passes_at_atol():
    a = _slate()
    b = _standalone(a)
    b.loc[b.index[7], "p_ref"] += 1e-9
    assert not ck.compare_p_ref(a, b)["passes"]
    r = ck.compare_p_ref(a, b, atol=1e-8)
    assert r["passes"] and r["max_abs_diff"] == pytest.approx(1e-9, rel=1e-3)


def test_missing_row_fails():
    a = _slate()
    b = _standalone(a).iloc[:-1]
    r = ck.compare_p_ref(a, b)
    assert not r["passes"] and r["only_in_consolidated"] == 1


def test_extra_row_fails():
    a = _slate()
    b = _standalone(a)
    extra = b.iloc[[0]].copy()
    extra["player_id"] = 99999
    b = pd.concat([b, extra])
    r = ck.compare_p_ref(a, b)
    assert not r["passes"] and r["only_in_standalone"] == 1


def test_nan_mismatch_fails():
    a = _slate()
    b = _standalone(a)
    b.loc[b.index[3], "p_ref"] = np.nan
    r = ck.compare_p_ref(a, b)
    assert not r["passes"] and r["nan_mismatch"] == 1


def test_matching_nans_pass():
    a = _slate()
    a.loc[a.index[3], "p_over_ref"] = np.nan
    b = _standalone(a)
    assert ck.compare_p_ref(a, b)["passes"]


def test_all_nan_does_not_pass_vacuously():
    a = _slate()
    a["p_over_ref"] = np.nan
    assert not ck.compare_p_ref(a, _standalone(a))["passes"]


def test_duplicate_keys_raise():
    a = _slate()
    dup = pd.concat([a, a.iloc[[0]]])
    with pytest.raises(ValueError):
        ck.compare_p_ref(dup, _standalone(a))


def test_missing_column_raises():
    a = _slate()
    with pytest.raises(ValueError):
        ck.compare_p_ref(a, _standalone(a).drop(columns=["p_ref"]))


def test_cli_exit_codes(tmp_path, capsys):
    a = _slate()
    pa, pb_ = tmp_path / "a.csv", tmp_path / "b.csv"
    a.to_csv(pa, index=False)
    _standalone(a).to_csv(pb_, index=False)
    assert ck.main(["--consolidated", str(pa), "--standalone", str(pb_)]) == 0
    b = _standalone(a)
    b.loc[0, "p_ref"] += 0.01
    b.to_csv(pb_, index=False)
    assert ck.main(["--consolidated", str(pa), "--standalone", str(pb_)]) == 1
    assert ck.main(["--consolidated", str(tmp_path / "nope.csv"),
                    "--standalone", str(pb_)]) == 2
