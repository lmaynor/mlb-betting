import os
import sys

import pandas as pd
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import synthetic as S  # noqa: E402
import validate_period_boundaries as V  # noqa: E402


def keys(f):
    return sorted(set(zip(f["game_id"], f["check"])))


def test_clean_games_pass_including_2ot():
    bank = pd.concat([S.make_game(1, 0), S.make_game(2, 1), S.make_game(3, 2)])
    assert len(V.validate(bank)) == 0
    V.assert_clean(bank)


def test_unrepaired_bank_flags_exactly_the_known_defects():
    f = V.validate(S.unrepaired_bank())
    flagged_games = sorted(f["game_id"].unique())
    assert flagged_games == [101, 102, 103, 104]          # no control game flagged
    by_game = {g: sorted(set(f[f.game_id == g]["check"])) for g in flagged_games}
    for g in (101, 102, 103):                              # mislabeled start_period = 4
        assert "P3_ABS_MISMATCH" in by_game[g]
        assert "P6_REG_TIE" in by_game[g]                  # reconstruction would also break
    assert "P5_BOUNDARY_SCORE" in by_game[104]             # dead-ball FT absorbed
    assert "P6_REG_TIE" in by_game[104]
    assert "P3_ABS_MISMATCH" not in by_game[104]


def test_repaired_sample_passes():
    assert len(V.validate(S.repaired_bank())) == 0


def test_assert_clean_raises_loudly_on_unrepaired():
    with pytest.raises(V.PeriodBoundaryError) as e:
        V.assert_clean(S.unrepaired_bank())
    assert e.value.findings["game_id"].nunique() == 4


def test_deterministic():
    a = V.validate(S.unrepaired_bank())
    b = V.validate(S.unrepaired_bank().sample(frac=1.0, random_state=3))
    pd.testing.assert_frame_equal(a, b)


def test_period_regress_and_gap():
    g = S.make_game(5, 1)
    gap = g.copy()
    gap.loc[gap.start_period == 3, "start_period"] = 4   # period 3 relabeled 4 -> gap 2->4
    assert "P1_PERIOD_GAP" in set(V.validate(gap)["check"])
    reg = g.copy()
    reg.loc[reg.index[8], "start_period"] = 1
    assert "P1_PERIOD_REGRESS" in set(V.validate(reg)["check"])


def test_first_period_and_clock_range_and_dup():
    g = S.make_game(6, 0)
    g.loc[0, "start_period"] = 2
    assert "P1_FIRST_PERIOD" in set(V.validate(g)["check"])
    h = S.make_game(7, 0)
    h.loc[3, "start_clock_seconds"] = 999.0
    assert "P2_CLOCK_RANGE" in set(V.validate(h)["check"])
    d = pd.concat([S.make_game(8, 0), S.make_game(8, 0).iloc[:1]])
    assert "P0_DUP_SEQ" in set(V.validate(d)["check"])


def test_abs_regress():
    g = S.make_game(9, 0)
    g.loc[5, "start_abs"] = 0.0
    assert "P4_ABS_REGRESS" in set(V.validate(g)["check"])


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
