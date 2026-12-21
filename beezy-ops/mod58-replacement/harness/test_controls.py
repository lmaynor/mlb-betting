"""Synthetic tests for the MOD-58 replacement decision-layer controls."""
import numpy as np
import pandas as pd
import pytest

import controls


def make_frame(n_games=12, per_game=20, seed=7, informative=True):
    rng = np.random.default_rng(seed)
    rows = []
    for g in range(n_games):
        gid = f"g{g:03d}"
        date = f"2026-11-{1 + g:02d}"
        for i in range(per_game):
            q = rng.uniform(0.2, 0.8)
            if informative:
                p = np.clip(q + rng.normal(0, 0.03), 0.02, 0.98)
                latent = 0.5 * q + 0.5 * p
            else:  # model is pure noise around 0.5: adds nothing over q
                p = np.clip(0.5 + rng.normal(0, 0.05), 0.02, 0.98)
                latent = q
            y = float(rng.random() < latent)
            rows.append(dict(game_id=gid, date=date, opportunity_id=f"{gid}-{i}",
                             y=y, p_model_cal=p, q_consensus=q, q_pre=q,
                             p_pre=float(np.clip(p + rng.normal(0, 0.01), 0.02, 0.98)),
                             ask=float(np.clip(q - 0.05 + rng.normal(0, 0.02), 0.05, 0.95)),
                             fee=0.0072, size=50.0, target_book="kalshi"))
    return pd.DataFrame(rows)


def test_identical_opportunity_sets_abstentions_retained():
    df = make_frame()
    df.loc[df.index[:5], "q_pre"] = np.nan  # anchor must abstain, rows retained
    sel = controls.fit_decision_layer(df)
    out = controls.evaluate_policies(df, sel, cap=10.0)
    det = out["detail"]
    sets = {pol: set(grp["opportunity_id"]) for pol, grp in det.groupby("policy")}
    base = sets["consensus"]
    assert all(s == base for s in sets.values())
    assert len(det) == 4 * len(df)
    for pol, t in out["policies"].items():
        assert t["n_opportunities"] == len(df)


def test_c_shrinks_to_zero_when_model_is_noise():
    df = make_frame(informative=False, n_games=30, per_game=40, seed=11)
    sel = controls.fit_decision_layer(df)
    assert sel["c"] <= 0.04, f"c should shrink to ~0 on noise, got {sel['c']}"


def test_c_positive_when_model_informative():
    df = make_frame(informative=True, n_games=30, per_game=40, seed=3)
    sel = controls.fit_decision_layer(df)
    assert sel["c"] > 0.0


def test_fee_rounding_applied():
    assert controls.fee_effective(np.array([0.0072]))[0] == pytest.approx(0.01)
    assert controls.fee_effective(np.array([0.01]))[0] == pytest.approx(0.01)
    assert controls.fee_effective(np.array([0.014]))[0] == pytest.approx(0.02)
    # and it flows into economics: edge uses the rounded fee
    df = make_frame(n_games=4, per_game=10, seed=5)
    sel = {"c": 0.0, "beta": 0.0, "selected": "blend"}
    out = controls.evaluate_policies(df, sel, cap=10.0)
    row = out["detail"]
    cons = row[row["policy"] == "consensus"].iloc[0]
    src = df[df["opportunity_id"] == cons["opportunity_id"]].iloc[0]
    assert cons["edge"] == pytest.approx(src["q_consensus"] - src["ask"] - 0.01)


def test_no_trade_returns_exactly_zero():
    df = make_frame()
    sel = controls.fit_decision_layer(df)
    out = controls.evaluate_policies(df, sel, cap=10.0)
    nt = out["policies"]["no_trade"]
    assert nt["net_pnl"] == 0.0 and nt["n_trades"] == 0 and nt["turnover_stake"] == 0.0
    det = out["detail"]
    assert det[det["policy"] == "no_trade"]["pnl"].abs().sum() == 0.0


def test_size_cap_respected():
    df = make_frame(n_games=4, per_game=10, seed=9)
    sel = {"c": 0.5, "beta": 0.5, "selected": "blend"}
    out = controls.evaluate_policies(df, sel, cap=3.0)
    assert out["detail"]["qty"].max() <= 3.0
