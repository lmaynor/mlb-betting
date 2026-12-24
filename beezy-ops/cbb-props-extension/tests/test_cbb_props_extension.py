"""Offline tests for the CBB props extension (synthetic data only; no GCS, no network)."""
import importlib
import os
import sys

import numpy as np
import pandas as pd
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "code"))
import model_lib as ml  # noqa: E402


def test_p_over_is_survival_with_dnp_mass():
    p = ml.p_over(mu=2.0, r=5.0, dnp=0.1, line=1.5)
    assert 0 < p < 0.9
    assert ml.p_over(2.0, 5.0, 0.0, 0.5) > ml.p_over(2.0, 5.0, 0.0, 1.5) > ml.p_over(2.0, 5.0, 0.0, 2.5)
    assert ml.p_over(2.0, 5.0, 1.0, 0.5) == pytest.approx(0.0)


def test_fit_dispersion_recovers_size():
    rng = np.random.default_rng(1)
    mu = rng.uniform(1, 4, 40000)
    r_true = 6.0
    y = rng.negative_binomial(r_true, r_true / (r_true + mu))
    assert ml.fit_dispersion(mu, y) == pytest.approx(r_true, rel=0.2)


def test_rung_grid_floor_and_count():
    rows, lines = ml.rung_grid(np.array([0.2, 3.1, 7.6]))
    assert set(lines[rows == 0]) == {0.5, 1.5, 2.5}          # round(0.2)=0 -> thresholds 0..2
    assert len(lines[rows == 1]) == 5 and lines[rows == 1].min() == 1.5
    assert (lines % 1 == 0.5).all()


def test_power_devig_sums_to_one_and_removes_vig():
    po, pu = np.array([0.55, 0.60]), np.array([0.52, 0.45])
    f = ml.power_devig(po, pu)
    k_check = f + ml.power_devig(pu, po)
    assert np.allclose(k_check, 1.0, atol=1e-6)
    assert (f < po).all()


def test_platt_recovers_slope_and_intercept():
    rng = np.random.default_rng(2)
    p = rng.uniform(0.05, 0.95, 50000)
    z = ml.logit(p)
    y = (rng.uniform(size=p.size) < 1 / (1 + np.exp(-(0.8 * z + 0.3)))).astype(float)
    a, b = ml.platt_fit(p, y)
    assert a == pytest.approx(0.8, abs=0.05) and b == pytest.approx(0.3, abs=0.05)
    assert ml.slope_of(ml.platt_apply(p, a, b), y) == pytest.approx(1.0, abs=0.05)


def test_ece_zero_for_perfect_and_positive_for_biased():
    rng = np.random.default_rng(3)
    p = rng.uniform(size=100000)
    y = (rng.uniform(size=p.size) < p).astype(float)
    assert ml.ece(p, y) < 0.01
    assert ml.ece(np.clip(p + 0.1, 0, 1), y) > 0.05


def test_cluster_boot_lb_below_mean_below_ub():
    rng = np.random.default_rng(4)
    d = rng.normal(0.01, 0.1, 5000)
    c = rng.integers(0, 200, 5000)
    m, se, lb, ub = ml.cluster_boot(d, c)
    assert lb < m < ub and se > 0


def test_verdict_labels_follow_preregistered_rules():
    assert ml.tier2_verdict(0.01, 1.0, 0.5, [0.001] * 6) == "PASS"
    assert ml.tier2_verdict(0.01, 1.0, 0.5, [0.001, -0.0001, 0.001, 0.001, 0.001, 0.001]) == "PARTIAL"
    assert ml.tier2_verdict(0.01, 1.0, 1.3, [0.001] * 6) == "KILL"
    assert ml.tier2_verdict(0.031, 1.0, 0.5, [0.001] * 6) == "KILL"
    assert ml.tier2_verdict(0.01, 1.2, 0.5, [0.001] * 6) == "KILL"
    assert ml.probonly_verdict(0.01, 1.0, 0.5, 0.01).startswith("PROBABILITY-ONLY PASS")
    assert ml.probonly_verdict(0.01, 1.0, 0.5, -0.01).startswith("PROBABILITY-ONLY FAIL")
    assert "UNGRADEABLE" in ml.probonly_verdict(0.01, 1.0, 0.5, 0.01)


def _synthetic(tmp_path, n_per_season=1500):
    rng = np.random.default_rng(5)
    seasons = ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]
    rows = []
    gid = 0
    for si, s in enumerate(seasons):
        for i in range(n_per_season):
            gid += 1
            rate = rng.choice([0.03, 0.06, 0.09])
            em = rng.uniform(16, 34)
            mu = em * rate
            y = rng.negative_binomial(6, 6 / (6 + mu))
            rows.append(dict(game_id=gid // 4, season_label=s, game_date=pd.Timestamp(f"{2021 + si}-12-01") + pd.Timedelta(days=int(i % 90)),
                             athlete_id=i % 300 + 1, name=f"P{i % 300}", exp_min=em, dnp_prob=0.02, game_pace_rel=1.0,
                             rate_blk=rate, ctx_blk=1.0, rate_ast=rate, ctx_ast=1.0, minutes=em, played=True,
                             blk=y, ast=y))
    df = pd.DataFrame(rows)
    df["athlete_id"] = df.athlete_id + (df.game_id % 7) * 1000     # unique-ish within game
    df = df.drop_duplicates(["game_id", "athlete_id"]).reset_index(drop=True)
    df.to_parquet(tmp_path / "outcomes.parquet")
    # priced panel for ast: close + open at line 1.5/2.5 with a noisy fair prob
    t = df[df.season_label.isin(["2024-25", "2025-26", "2026-27"])].copy()
    pr = []
    for snap in ["close", "open"]:
        x = t[["game_id", "athlete_id", "game_date", "season_label"]].copy()
        x["snapshot"] = snap
        x["line"] = 1.5
        mu = t.exp_min * t.rate_ast
        x["p_over_fair"] = np.clip(ml.p_over(mu.to_numpy(), 6.0, 0.02, 1.5) + rng.normal(0, 0.03, len(x)), 0.1, 0.9)
        x["hold"] = 0.06
        x["over"] = x.p_over_fair + 0.03
        x["under"] = 1 - x.p_over_fair + 0.03
        pr.append(x)
    pd.concat(pr).to_parquet(tmp_path / "an_panel_ast.parquet")


def test_pipeline_end_to_end_on_synthetic(tmp_path, monkeypatch):
    _synthetic(tmp_path)
    monkeypatch.setenv("CBBEXT_WORK", str(tmp_path))
    monkeypatch.setenv("CBBEXT_OUT", str(tmp_path / "out"))
    sys.modules.pop("build_model", None)
    bm = importlib.import_module("build_model")
    data = bm.load()
    res_blk = bm.run_stat("blk", data)
    assert res_blk["winner"] in ("A", "B")
    po = res_blk["probability_only"]
    assert abs(po["pooled"]["bias_pp"]) < 2.0 and po["pooled"]["n"] > 1000
    assert "priced" not in res_blk
    res_ast = bm.run_stat("ast", data)
    t2 = res_ast["priced"]["tier2_close_main_line"]
    assert t2["verdict"] in ("PASS", "PARTIAL", "KILL")
    assert set(t2["blends"]) == {"0.15", "0.2", "0.25", "0.3", "0.35", "0.4"}
    assert res_ast["priced"]["executable_vs_open"]["both"]["fires"] >= 0
