"""OPS-186 synthetic smoke tests (no real data, no fit on real windows)."""
import numpy as np
import pandas as pd

import features
import grade as grade_mod
import model


def _synthetic_skater(n_players=6, n_games=30, seed=186):
    rng = np.random.default_rng(seed)
    rows = []
    for pid in range(1, n_players + 1):
        for g in range(n_games):
            toi = rng.normal(1000, 200)
            pts = rng.poisson(0.8)
            rows.append(dict(game_id=1000 + g, season_year=2025, game_type=2,
                             date=f"2025-11-{(g % 28) + 1:02d}", team_id=10,
                             team_abbr="TST", is_home=True, player_id=pid,
                             name=f"P{pid}", position="C", sweater=pid,
                             toi_sec=toi, played=True,
                             goals=int(pts > 0), assists=int(pts > 1),
                             points=int(pts), plus_minus=0, pim=0, hits=0,
                             power_play_goals=0, sog=3, blocked_shots=0,
                             shifts=20, giveaways=0, takeaways=0,
                             faceoff_pct=0.5, power_play_assists=0,
                             power_play_points=int(pts > 1)))
    return pd.DataFrame(rows)


def test_features_are_causal():
    sk = _synthetic_skater()
    f1 = features.build_player_features(sk)
    sk2 = sk.copy()
    sk2.loc[sk2["date"] >= "2025-11-15", "points"] = 99  # corrupt the future
    f2 = features.build_player_features(sk2)
    early1 = f1[f1["date"] < "2025-11-15"].sort_values(["player_id", "date"])
    early2 = f2[f2["date"] < "2025-11-15"].sort_values(["player_id", "date"])
    cols = [c for c in f1.columns if "ewm" in c]
    assert np.allclose(early1[cols].fillna(-1), early2[cols].fillna(-1))


def test_pmf_and_rungs():
    rng = np.random.default_rng(0)
    X = np.column_stack([np.ones(50), rng.normal(size=(50, 12)) * 0.1])
    beta = np.zeros(13); beta[0] = np.log(0.9)
    pmf, mu = model.predict_pmf(X, beta, 0.35)
    assert np.allclose(pmf.sum(axis=1), 1.0, atol=1e-8)
    rp = model.rung_probs(pmf)
    assert np.all(rp[0.5] > rp[1.5]) and np.all(rp[1.5] > rp[2.5])


def test_mod38_arm_is_pmf():
    feat = pd.DataFrame({"toi_ewm15": [900.0, 300.0], "goal60_ewm15": [1.0, 0.4],
                         "ast60_ewm15": [1.6, 0.5]})
    pmf = model.mod38_arm(feat, pd.Series([3.1, 2.8]))
    assert np.allclose(pmf.sum(axis=1), 1.0, atol=1e-8)


def test_grade_helpers():
    rng = np.random.default_rng(1)
    p = rng.uniform(0.2, 0.8, 400); y = (rng.uniform(size=400) < p).astype(int)
    assert grade_mod.ece(p, y) < 0.2
    w, _ = grade_mod.blend_weight(p, rng.uniform(0.2, 0.8, 400), y,
                                  np.repeat(np.arange(100), 4))
    assert 0.0 <= w <= 1.0


if __name__ == "__main__":
    test_features_are_causal(); test_pmf_and_rungs()
    test_mod38_arm_is_pmf(); test_grade_helpers()
    print("all tests passed")
