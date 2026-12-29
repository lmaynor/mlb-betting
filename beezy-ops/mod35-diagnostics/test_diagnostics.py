"""Synthetic-data tests for the C2 diagnostics. No banked data, no network.
Runs with pytest or plain `python3 test_diagnostics.py`."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import leakage_tripwire as lt  # noqa: E402
import zero_shot_drift as zd  # noqa: E402


def _clean_frame(n=4000, seed=1):
    rng = np.random.default_rng(seed)
    mu = rng.uniform(1.0, 3.5, n)
    sog = rng.poisson(mu)
    return pd.DataFrame({
        "game_id": np.arange(n) // 20, "player_id": np.arange(n),
        "sog": sog,
        "exp_toi": rng.normal(18, 2, n),          # unrelated pre-game feature
        "attempt_rate": mu + rng.normal(0, 1.5, n),  # noisy pre-game mean
        "pos_group": rng.integers(0, 2, n),
    })


def test_tripwire_clean_frame_passes_and_selftest_trips():
    df = _clean_frame()
    feats = ["exp_toi", "attempt_rate", "pos_group"]
    r = lt.check_frame(df, "sog", feats, ["game_id", "player_id"], 0.8)
    assert r["leakage_found"] is False
    assert lt.inject_and_check(df, "sog", feats, ["game_id", "player_id"],
                               0.8)["tripped_on_injected_column"] is True


def test_tripwire_catches_leaky_column_by_correlation():
    df = _clean_frame()
    df["shot_mix_leak"] = df["sog"] * 1.0 + np.random.default_rng(2).normal(
        0, 0.1, len(df))
    r = lt.check_frame(df, "sog", ["exp_toi", "shot_mix_leak"],
                       ["game_id"], 0.8)
    assert r["leakage_found"] is True
    assert [h["column"] for h in r["correlation_hits"]] == ["shot_mix_leak"]


def test_tripwire_catches_banned_name_and_identity():
    df = _clean_frame()
    df["blocked_shots"] = np.random.default_rng(3).integers(0, 3, len(df))
    df["sog_copy"] = df["sog"]
    r = lt.check_frame(df, "sog", ["blocked_shots", "sog_copy"],
                       ["game_id"], 0.8)
    assert [f["column"] for f in r["name_flags"]] == ["blocked_shots"]
    assert [h["column"] for h in r["identity_hits"]] == ["sog_copy"]


def test_tripwire_clock_exact_counts():
    df = _clean_frame(n=100)
    df["game_start"] = pd.Timestamp("2026-01-01 00:00", tz="UTC")
    df["asof"] = pd.Timestamp("2025-12-31 12:00", tz="UTC")
    bad = df.index[[5, 6, 45]]           # games 0, 0, 2 (20 rows per game)
    df.loc[bad, "asof"] = pd.Timestamp("2026-01-01 00:00", tz="UTC")  # == start
    r = lt.check_frame(df, "sog", ["exp_toi"], ["game_id"], 0.8,
                       "asof", "game_start")
    assert r["clock"]["violating_rows"] == 3
    assert r["clock"]["violating_games"] == 2
    assert r["clock"]["violating_game_ids_first"] == ["0", "2"]
    assert r["leakage_found"] is True


def test_tripwire_cli_exit_codes(tmp_path):
    df = _clean_frame()
    p = tmp_path / "f.csv"
    df.to_csv(p, index=False)
    assert lt.main(["--frame", str(p), "--feature-cols",
                    "exp_toi,attempt_rate,pos_group",
                    "--out", str(tmp_path / "v.json")]) == 0
    df["leak"] = df["sog"]
    df.to_csv(p, index=False)
    assert lt.main(["--frame", str(p), "--feature-cols", "exp_toi,leak"]) == 1
    assert lt.main(["--frame", str(tmp_path / "nope.csv")]) == 2


def test_ece_hand_values():
    # values pinned in beezy-ops/mod48-ece-function-fix test_ece_regression.py
    p = np.full(100, 0.2)
    y = np.tile([1.0, 0.0], 50)
    assert abs(zd.ece_equal_count(p, y) - 0.30) < 1e-12
    p2 = np.concatenate([np.full(100, 0.25), np.full(100, 0.75)])
    y2 = np.concatenate([np.tile([1.0, 0.0], 50)] * 2)
    assert abs(zd.ece_equal_count(p2, y2) - 0.25) < 1e-12
    pp = np.concatenate([np.zeros(50), np.ones(50)])
    assert zd.ece_equal_count(pp, pp.copy()) == 0.0


def test_season_label():
    s = zd.nhl_season(pd.Series(["2025-10-05", "2026-02-01", "2026-09-30"]))
    assert list(s) == ["2025-26", "2025-26", "2026-27"]


def _scored_frame(seed=7):
    """Two seasons; the arm is exactly calibrated in 2024-25 and
    over-predicts P(zero) by a known amount in 2025-26."""
    rng = np.random.default_rng(seed)
    rows = []
    gid = 0
    for season_start, dates, shift in ((2024, ["2024-11-15", "2025-01-15"], 0.0),
                                       (2025, ["2025-11-15", "2026-01-15"], 0.05)):
        for dt in dates:
            for _ in range(150):
                gid += 1
                for _ in range(10):
                    mu = rng.uniform(1.0, 3.0)
                    sog = rng.poisson(mu)
                    p0 = np.exp(-mu)                      # true P(0)
                    over = 1.0 - np.exp(-mu) * (1 + mu)   # true P(>=2), line 1.5
                    rows.append({"date": dt, "game_id": gid, "sog": sog,
                                 "line": 1.5, "p_over": over,
                                 "p_zero": min(p0 + shift, 0.99), "mu": mu})
    return pd.DataFrame(rows)


def test_drift_table_recovers_known_gap_and_hand_counts():
    df = _scored_frame()
    t = zd.build_tables(df, [{"name": "arm", "p_over": "p_over",
                              "p_zero": "p_zero", "mu": "mu"}],
                        date_col="date", game_col="game_id", target="sog",
                        line_col="line", season_col=None, zero_line=None,
                        bootstrap=200)
    a = t["arms"]["arm"]
    assert t["n_rows_used"] == len(df) == 6000
    # hand counts per season
    for season, sub in df.groupby(zd.nhl_season(df["date"])):
        g = a["by_season"][season]
        assert g["n_rows"] == len(sub)
        assert abs(g["actual_zero_rate"] - (sub["sog"] == 0).mean()) < 1e-12
        assert abs(g["pred_zero_rate"] - sub["p_zero"].mean()) < 1e-12
    assert abs(a["by_season"]["2024-25"]["zero_gap_pp"]) < 2.0   # calibrated
    assert 3.0 < a["by_season"]["2025-26"]["zero_gap_pp"] < 7.0  # about +5pp
    lo, hi = a["by_season"]["2025-26"]["zero_gap_pp_ci95"]
    assert lo > 0 and hi > lo                                    # clustered CI
    assert set(a["by_month"]) == {"2024-11", "2025-01", "2025-11", "2026-01"}
    assert sorted(int(k) for k in a["by_decile"]) == list(range(1, 11))
    assert sum(g["n_rows"] for g in a["by_decile"].values()) == 6000


def test_drift_is_deterministic_on_rerun():
    df = _scored_frame()
    kw = dict(date_col="date", game_col="game_id", target="sog",
              line_col="line", season_col=None, zero_line=None, bootstrap=100)
    arm = [{"name": "arm", "p_over": "p_over", "p_zero": "p_zero"}]
    t1 = zd.build_tables(df, arm, **kw)
    t2 = zd.build_tables(df, arm, **kw)
    assert t1 == t2


def test_zero_from_over_line_uses_only_that_line():
    df = _scored_frame().head(200).copy()
    df.loc[df.index[:100], "line"] = 0.5
    df.loc[df.index[:100], "p_over"] = 0.7
    t = zd.build_tables(df, [{"name": "arm", "p_over": "p_over"}],
                        date_col="date", game_col="game_id", target="sog",
                        line_col="line", season_col=None, zero_line=0.5)
    p = t["arms"]["arm"]["pooled"]
    assert p["n_rows_zero_view"] == 100
    assert abs(p["pred_zero_rate"] - 0.3) < 1e-12


if __name__ == "__main__":
    import tempfile
    import traceback
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                if fn.__code__.co_varnames[:1] == ("tmp_path",):
                    with tempfile.TemporaryDirectory() as td:
                        fn(Path(td))
                else:
                    fn()
                print("PASS", name)
            except Exception:
                fails += 1
                print("FAIL", name)
                traceback.print_exc()
    sys.exit(1 if fails else 0)
