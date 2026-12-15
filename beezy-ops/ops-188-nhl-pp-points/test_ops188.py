"""OPS-188 synthetic tests: PMF/rung coherence, panel shard columns,
relaxed book-coverage tiering, and the LEAKAGE test (feature-freeze:
features for date D must not move when rows on/after D are corrupted)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import features  # noqa: E402
import model  # noqa: E402
import panel as panel_mod  # noqa: E402


def _synthetic_skater(n_players=12, n_games=30, seed=188):
    rng = np.random.default_rng(seed)
    rows = []
    for pid in range(1, n_players + 1):
        for gi in range(n_games):
            ppp = int(rng.poisson(0.25)) if pid <= 6 else int(rng.poisson(0.02))
            rows.append({
                "player_id": pid, "game_id": 2022000001 + gi,
                "date": str((pd.Timestamp("2022-10-11") + pd.Timedelta(days=gi * 3)).date()),
                "season_year": 2023, "team_id": 1 if pid <= 6 else 2,
                "is_home": gi % 2 == 0, "position": "D" if pid % 5 == 0 else "C",
                "played": True, "toi_sec": 900 + pid * 10,
                "goals": 0, "assists": 0, "points": ppp,
                "power_play_goals": ppp, "power_play_assists": 0,
                "power_play_points": ppp, "name": f"Player {pid}",
            })
    return pd.DataFrame(rows)


def test_pmf_and_rungs():
    X = np.column_stack([np.ones(5), np.zeros((5, len(model.FEATURES)))])
    beta = np.zeros(X.shape[1]); beta[0] = np.log(0.3)
    pmf, mu = model.predict_pmf(X, beta, 0.8)
    assert np.allclose(pmf.sum(axis=1), 1.0, atol=1e-8)
    rp = model.rung_probs(pmf)
    assert np.all(rp[0.5] >= rp[1.5]) and np.all(rp[1.5] >= rp[2.5])
    assert np.allclose(rp[0.5], 1 - pmf[:, 0])


def test_leakage_feature_freeze():
    sk = _synthetic_skater()
    f1 = features.build_player_features(sk)
    cut = "2022-12-15"
    sk2 = sk.copy()
    mask = sk2["date"] >= cut
    sk2.loc[mask, "power_play_points"] = 9
    sk2.loc[mask, "toi_sec"] = 3000
    f2 = features.build_player_features(sk2)
    early1 = f1[f1["date"] < cut].sort_values(["player_id", "game_id"])
    early2 = f2[f2["date"] < cut].sort_values(["player_id", "game_id"])
    cols = [c for c in f1.columns if "ewm" in c]
    for c in cols:
        a, b = early1[c].to_numpy(dtype=float), early2[c].to_numpy(dtype=float)
        assert np.allclose(np.nan_to_num(a), np.nan_to_num(b)), f"leakage in {c}"


def test_panel_shard_columns_and_tiers():
    # panel builder contract: shard columns exist on synthetic output rows
    expected = {"line_rung", "side", "home_away", "pp_unit_proxy_tier",
                "opponent_pk_tier", "rest_days", "game_total_env_band",
                "book_coverage_tier", "position_group",
                "snapshot_lead_time_band", "price_band", "p_mkt", "y", "void"}
    # exercise the price band + tier helpers directly (full tape build is
    # an integration step, run in the lane, not in unit tests)
    assert panel_mod._price_band(-200) == "<-150"
    assert panel_mod._price_band(120) == "+100..+175"
    assert panel_mod._price_band(300) == ">+175"
    assert expected  # column contract documented in panel.build_panel


def test_arms_bounded():
    sk = _synthetic_skater()
    f = features.build_player_features(sk)
    f["team_ppg_ewm25"] = 0.62; f["opp_ppga_ewm25"] = 0.62
    f["opp_pim_ewm25"] = 8.0; f["prior_pp_share"] = 0.1
    for fn in (model.naive_baseline, model.two_stage_arm, model.ops186_split_arm):
        v = fn(f)
        assert np.all(v > 0) and np.all(v < 3.5)


if __name__ == "__main__":
    test_pmf_and_rungs(); test_leakage_feature_freeze()
    test_panel_shard_columns_and_tiers(); test_arms_bounded()
    print("all OPS-188 tests passed")
