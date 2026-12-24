"""Offline tests for MOD-PER-v2 (synthetic data only; no GCS, no network)."""
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

os.environ.setdefault("PERV2_WORK", tempfile.mkdtemp(prefix="perv2_test_"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
import build_v2 as b  # noqa: E402

v1 = b.load_v1()


def synth(n=700, seed=3):
    rng = np.random.default_rng(seed)
    dates = pd.Timestamp("2022-11-01") + pd.to_timedelta(np.sort(rng.integers(0, 1200, n)), unit="D")
    exp_total = rng.normal(228, 6, n)
    exp_margin = rng.normal(1.5, 5, n)
    home = rng.integers(0, 10, n)
    away = (home + rng.integers(1, 10, n)) % 10
    df = pd.DataFrame({"game_id": np.arange(n), "game_date": dates, "exp_total": exp_total,
                       "exp_margin": exp_margin, "home_team_id": home, "away_team_id": away})
    for s, share in (("q1", 0.25), ("q2", 0.25)):
        df[f"{s}_total"] = np.round(share * exp_total + rng.normal(0, 8, n))
        df[f"{s}_margin"] = np.round(0.3 * exp_margin + rng.normal(0, 8, n))
    df["h1_total"] = df.q1_total + df.q2_total
    df["h1_margin"] = df.q1_margin + df.q2_margin
    df["margin"] = exp_margin + rng.normal(0, 13, n)
    df["game_total"] = exp_total + rng.normal(0, 18, n)
    df["set"] = np.where(df.game_date < pd.Timestamp("2024-10-01"), "fit", "holdout")
    return df


def test_recency_weights_normalised_and_halflife():
    dates = pd.Series(pd.to_datetime(["2024-10-01", "2023-10-02", "2022-10-02"]))
    w = b.recency_weights(dates, "2024-10-01")
    assert abs(w.mean() - 1.0) < 1e-12
    raw = w / w[0]
    assert abs(raw[1] - 0.5) < 1e-9 and abs(raw[2] - 0.25) < 2e-3


def test_recency_weights_symmetric_in_distance():
    dates = pd.Series(pd.to_datetime(["2024-01-01", "2024-03-01"]))
    w = b.recency_weights(dates, "2024-02-01")
    assert abs(w[0] / w[1] - 1.0) < 0.05  # 31 vs 29 days away


def test_unit_weights_equal_unweighted_fit():
    df = synth()
    fit = df[df.set == "fit"]
    a = b.fit_slice(v1, fit, "q1", None)
    c = b.fit_slice(v1, fit, "q1", np.ones(len(fit)))
    assert np.allclose(a["bt"], c["bt"]) and np.allclose(a["bm"], c["bm"])
    for k in a["adj"]:
        for t, v in a["adj"][k].items():
            assert abs(v - c["adj"][k][t]) < 1e-12


def test_shift_fit_recovers_shift_and_fixes_slope():
    rng = np.random.default_rng(1)
    z = rng.normal(0, 0.05, 20000)
    true_a = -0.3
    y = (rng.random(20000) < 1 / (1 + np.exp(-(true_a + z)))).astype(float)
    p = 1 / (1 + np.exp(-z))
    a, slope = b.shift_fit(p, y)
    assert slope == 1.0 and abs(a - true_a) < 0.06


def test_fit_pipeline_refuses_future_leak(monkeypatch):
    df = synth()
    df.loc[df.index[-1], "set"] = "fit"  # a post-cutoff game labelled fit
    with pytest.raises(AssertionError):
        b.fit_pipeline(v1, df, False, False)


def test_pipeline_runs_and_variants_differ_only_where_expected():
    df = synth()
    m_ref = b.fit_pipeline(v1, df, False, False)
    m_v2 = b.fit_pipeline(v1, df, True, True)
    assert m_ref["ess_fit"] is None and m_v2["ess_fit"] < m_v2["n_fit"]
    # c2 changes only the over calibration: slope fixed at 1
    for s in ("q1", "h1"):
        assert m_v2["calib"][s]["platt_total_over"][1] == 1.0
        assert m_ref["calib"][s]["platt_total_over"][1] != 1.0
    g = b.grade(v1, m_v2, df[df.set == "holdout"])
    met, pooled = b.point_metrics(v1, g)
    assert np.isfinite(pooled["improvement"]) and met["q1"]["n"] == int((df.set == "holdout").sum())
    # 1H = Q1 + Q2 coherence of the mean
    mu = {s: v1.predict_slice(df[df.set == "holdout"], s, m_v2["pars"][s]) for s in ("q1", "q2")}
    assert np.allclose(g["h1"]["mu_m"], mu["q1"][0] + mu["q2"][0])


def _bs(ci_scale=0.0005):
    cal = {}
    for s in ("q1", "h1"):
        cal[f"{s}_margin"] = {"ECE_CI95": [0.02, 0.03], "slope_CI95": [0.95, 1.05]}
        cal[f"{s}_total_over"] = {"ECE_CI95": [0.02, 0.03], "slope_CI95": [0.95, 1.05]}
    sl = {k: {"CI95": [0.01 - ci_scale, 0.01 + ci_scale]} for k in b.KINDS}
    return {"slices": sl, "cal": cal, "pooled": {"CI95": [0.01 - ci_scale, 0.01 + ci_scale]}}


def _m(imp, ece, slope):
    mm = {}
    for s in ("q1", "h1"):
        mm[s] = {"margin": {"improvement": imp, "ECE": ece, "slope": slope},
                 "total": {"improvement": imp, "ECE_over": ece, "slope_over": slope}}
    return mm


def test_verdict_pass_partial_kill():
    r = b.bars_and_verdict(_m(0.01, 0.01, 1.0), {"improvement": 0.01},
                           {**_bs(), "cal": {k: {"ECE_CI95": [0.005, 0.015], "slope_CI95": [0.95, 1.05]}
                                             for k in _bs()["cal"]}})
    assert r["point_verdict"] == "PASS" and r["n_bars"] == 13
    r = b.bars_and_verdict(_m(0.01, 0.04, 1.0), {"improvement": 0.01}, _bs())
    assert r["point_verdict"] == "PARTIAL"
    r = b.bars_and_verdict(_m(-0.01, 0.04, 1.0), {"improvement": -0.01}, _bs())
    assert r["point_verdict"] == "KILL"


def test_undecidable_when_ci_straddles_threshold():
    bs = _bs(ci_scale=0.02)  # LL CI [-0.01, 0.03] straddles 0.004
    r = b.bars_and_verdict(_m(0.01, 0.04, 1.0), {"improvement": 0.01}, bs)
    assert "pooled_LL" in r["undecidable"] and r["verdict_class_can_flip"]
    assert r["headline"].startswith("UNDERPOWERED")


def test_ece_null_is_near_bar_for_perfect_calibration():
    rng = np.random.default_rng(0)
    p = np.clip(rng.normal(0.5, 0.05, 2359), 0.01, 0.99)
    nulls = [v1.ece(p, (rng.random(len(p)) < p).astype(float)) for _ in range(200)]
    assert 0.020 < float(np.mean(nulls)) < 0.030  # the 0.025 bar sits at the noise floor
