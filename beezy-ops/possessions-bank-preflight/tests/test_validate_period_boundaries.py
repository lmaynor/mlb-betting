import os
import sys

import pandas as pd
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import synthetic as S  # noqa: E402
import validate_period_boundaries as V  # noqa: E402


def errs(f):
    return f[f["severity"] == "ERROR"]


def checks_for(f, gid):
    return set(f[f.game_id == gid]["check"])


def test_clean_games_pass_including_2ot():
    bank = pd.concat([S.make_game(1, 0), S.make_game(2, 1), S.make_game(3, 2)])
    assert len(V.validate(bank)) == 0
    V.assert_clean(bank)


def test_unrepaired_bank_error_findings_are_exactly_the_defect_games():
    f = V.validate(S.unrepaired_bank())
    assert sorted(errs(f)["game_id"].unique()) == [101, 102, 103, 104, 105]
    assert sorted(f["game_id"].unique()) == [101, 102, 103, 104, 105]   # controls silent
    for g in (101, 102, 103):                      # label 4 with OT clock
        assert {"P3_ABS_MISMATCH", "P6_REG_TIE", "P8_REG_TO_OT_CROSS"} <= checks_for(f, g)
    assert {"P5_OT_OPEN_SCORE", "P6_REG_TIE"} <= checks_for(f, 104)   # dead-ball FT
    assert "P3_ABS_MISMATCH" not in checks_for(f, 104)
    # real-shaped mislabel: P3 is blind, P6 and P8 still fire
    assert "P3_ABS_MISMATCH" not in checks_for(f, 105)
    assert {"P6_REG_TIE", "P8_REG_TO_OT_CROSS"} <= checks_for(f, 105)


def test_repaired_sample_passes():
    assert len(V.validate(S.repaired_bank())) == 0


def test_assert_clean_raises_loudly_on_unrepaired():
    with pytest.raises(V.PeriodBoundaryError) as e:
        V.assert_clean(S.unrepaired_bank())
    assert e.value.findings["game_id"].nunique() == 5


def test_warn_only_does_not_gate():
    g = S.make_game(12, 1)
    # a possession starting with 0.5 s left in period 4 that ends in OT is benign
    i = S.first_ot_index(g)
    g.loc[i, "start_period"] = 4
    g.loc[i, "start_clock_seconds"] = 0.5
    g.loc[i, "start_abs"] = 2879.5
    f = V.validate(g)
    assert "P8_REG_TO_OT_CROSS" in set(f["check"])
    # P6 still fires here because the first OT possession is no longer tied; WARN rows do not gate
    assert set(f[f.check == "P8_REG_TO_OT_CROSS"]["severity"]) == {"WARN"}


def test_deterministic():
    a = V.validate(S.unrepaired_bank())
    b = V.validate(S.unrepaired_bank().sample(frac=1.0, random_state=3))
    pd.testing.assert_frame_equal(a, b)


def test_first_period_set_clock_range_and_dup():
    g = S.make_game(6, 0)
    g.loc[0, "start_period"] = 2
    assert "P1_FIRST_PERIOD" in set(V.validate(g)["check"])
    gap = S.make_game(5, 1)
    gap.loc[gap.start_period == 3, "start_period"] = 4   # periods now 1,2,4,5
    assert "P1_PERIOD_SET" in set(V.validate(gap)["check"])
    h = S.make_game(7, 0)
    h.loc[3, "start_clock_seconds"] = 999.0
    f = V.validate(h)
    assert "P2_CLOCK_RANGE" in set(f["check"])
    d = pd.concat([S.make_game(8, 0), S.make_game(8, 0).iloc[:1]])
    assert "P0_DUP_SEQ" in set(V.validate(d)["check"])


def test_out_of_order_feed_sequence_is_not_flagged():
    """The real bank's poss_seq is feed order, so start_abs is locally non-monotone.
    That must NOT be flagged."""
    g = S.make_game(9, 0)
    g.loc[5, "start_abs"], g.loc[4, "start_abs"] = g.loc[4, "start_abs"], g.loc[5, "start_abs"]
    g.loc[5, "start_clock_seconds"], g.loc[4, "start_clock_seconds"] = (
        g.loc[4, "start_clock_seconds"], g.loc[5, "start_clock_seconds"])
    assert len(V.validate(g)) == 0


def test_n_periods_with_games_frame():
    bank = S.make_game(10, 1)
    ok = pd.DataFrame({"game_id": [10], "n_periods": [5]})
    bad = pd.DataFrame({"game_id": [10], "n_periods": [4]})
    assert len(V.validate(bank, ok)) == 0
    assert "P7_N_PERIODS" in set(V.validate(bank, bad)["check"])


def test_missing_column_is_a_loud_error():
    with pytest.raises(ValueError, match="P0_SCHEMA"):
        V.validate(S.make_game(11, 0).drop(columns=["start_abs"]))


def test_cli_exit_codes(tmp_path):
    pytest.importorskip("pyarrow")
    S.unrepaired_bank().to_parquet(tmp_path / "bad.parquet")
    assert V.main(["--possessions", str(tmp_path / "bad.parquet")]) == 1
    S.repaired_bank().to_parquet(tmp_path / "good.parquet")
    assert V.main(["--possessions", str(tmp_path / "good.parquet")]) == 0
