"""Offline unit tests for B-V3 (minutes_overlap for MOD-04 cluster (g)).

Covers:
- shared-minutes aggregation and game-length OT calculation (including
  duplicate lineup IDs, unresolved/non-5 diagnostics, zero-duration rows)
- minutes_overlap arithmetic (exact independence = 1.0 case, zero shared
  minutes, overtime denominator)
- walk-forward causality and truncation-exactness (a future game cannot alter
  any past feature or marginal CDF endpoint; tampered frame triggers failure)
- bivariate Gaussian copula rectangle probability, vectorized vs
  w_c1_audit.bivariate_normal_cdf parity, boundary handling, and randomized PIT
- exact agreement between fast cluster-matrix ECE bootstrap and
  common_stats.clustered_bootstrap_ci
- all verdict branches: CAUSALITY_CHECK_FAILED, SAMPLE_LOCK_NOT_MET,
  PASS_OFFLINE_RESEARCH_ONLY, and FAIL (each individual gate)
- end-to-end CLI run on synthetic parquet inputs with cache hit verification
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ADOPTION_DIR = Path(__file__).resolve().parents[1]
if str(ADOPTION_DIR) not in sys.path:
    sys.path.insert(0, str(ADOPTION_DIR))

import b_v3_minutes_overlap as bv3
from common_stats import clustered_bootstrap_ci


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_synthetic_season(
    *,
    n_games: int = 16,
    players: tuple[int, ...] = (1, 2, 3, 4),
    team: str = "AAA",
    m_map: dict[int, float] | None = None,
    shared_12_per_game: float = 12.0,
    end_period: int = 4,
    include_ot_on_last: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Build deterministic synthetic (player_games, possessions, games_meta)."""
    m_map = m_map or {p: 24.0 for p in players}
    pg_rows = []
    poss_rows = []
    meta_rows = []

    for g in range(n_games):
        gid = 22500001 + g
        g_date = pd.Timestamp("2025-10-21") + pd.Timedelta(days=g)
        ep = end_period + (1 if (include_ot_on_last and g == n_games - 1) else 0)
        meta_rows.append(
            {
                "game_id": gid,
                "season": "2025-26",
                "season_type": "regular_season",
                "game_date": g_date,
            }
        )
        for p in players:
            pg_rows.append(
                {
                    "game_id": gid,
                    "person_id": p,
                    "season": "2025-26",
                    "team": team,
                    "pts": 10 + ((g + p) % 7),
                    "ast": 3 + ((g * 2 + p) % 4),
                    "reb": 4 + ((g + p * 2) % 5),
                    "tpm": 1,
                    "minutes": m_map[p],
                }
            )
        # Possession 1: players (1, 2, 3, 4, 99) on court for shared_12_per_game min.
        poss_rows.append(
            {
                "game_id": gid,
                "start_period": 1,
                "end_period": ep,
                "duration_seconds": shared_12_per_game * 60.0,
                "home_on_court": [1, 2, 3, 4, 99],
                "away_on_court": [201, 202, 203, 204, 205],
                "lineup_resolved": True,
            }
        )

    return pd.DataFrame(pg_rows), pd.DataFrame(poss_rows), pd.DataFrame(meta_rows)


def _make_scored_df_for_verdict(
    *,
    n_games: int = 320,
    ll_gain_const: float = 0.005,
    pit_base_shift: float = 0.08,
    pit_cand_shift: float = 0.0,
    ks_cand_extra_shift: float = 0.0,
    bad_family: str | None = None,
) -> pd.DataFrame:
    """Create a synthetic scored pair-family DataFrame meeting sample lock."""
    rng = np.random.default_rng(123)
    rows = []
    for g in range(n_games):
        gid = 22500001 + g
        for pair_idx in range(4):
            pa = 100 + pair_idx * 2
            pb = 101 + pair_idx * 2
            for fam in bv3.COMBO_STATS:
                u = float(rng.random())
                # Within-bin skew produces realistic non-zero decile ECE for miscalibrated arm.
                b_idx = min(9, int(u * 10.0))
                frac = u * 10.0 - b_idx
                pb_val = float(np.clip((b_idx + frac * (1.0 - pit_base_shift * 6.0)) / 10.0, 0.0, 1.0)) if pit_base_shift > 0 else u
                if bad_family is not None and fam == bad_family:
                    pc_val = float(np.clip(u + ks_cand_extra_shift, 0.0, 1.0))
                else:
                    pc_val = float(np.clip((b_idx + frac * (1.0 - pit_cand_shift * 6.0)) / 10.0, 0.0, 1.0)) if pit_cand_shift > 0 else u
                ll_b = 4.0 + float(rng.normal(0.0, 0.02))
                ll_c = ll_b - ll_gain_const + float(rng.normal(0.0, 0.002))
                rows.append(
                    {
                        "game_id": gid,
                        "player_a": pa,
                        "player_b": pb,
                        "family": fam,
                        "co_minutes_mean": 15.0,
                        "minutes_overlap": 1.1,
                        "rho_baseline": 0.15,
                        "rho_candidate": 0.22,
                        "ll_baseline": ll_b,
                        "ll_candidate": ll_c,
                        "ll_gain": ll_b - ll_c,
                        "pit_baseline": pb_val,
                        "pit_candidate": pc_val,
                    }
                )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 1. Shared-minutes aggregation & OT game length
# ---------------------------------------------------------------------------

def test_shared_minutes_aggregation_and_game_length():
    poss = pd.DataFrame(
        [
            # Regulation game (max_period=4 -> 48 min); home lineup has duplicate ID 2.
            {
                "game_id": 100,
                "start_period": 1,
                "end_period": 4,
                "duration_seconds": 120.0,
                "home_on_court": [2, 1, 2, 3, 4],  # uniq = {1,2,3,4} (non-5)
                "away_on_court": [10, 11, 12, 13, 14],
                "lineup_resolved": False,
            },
            # Zero-duration possession in OT (max_period=6 -> 58 min).
            {
                "game_id": 100,
                "start_period": 6,
                "end_period": 6,
                "duration_seconds": 0.0,
                "home_on_court": [1, 2, 3, 4, 5],
                "away_on_court": [10, 11, 12, 13, 14],
                "lineup_resolved": True,
            },
            # Second possession in same game where (1, 2) share another 60s.
            {
                "game_id": 100,
                "start_period": 2,
                "end_period": 2,
                "duration_seconds": 60.0,
                "home_on_court": [1, 2, 5, 6, 7],
                "away_on_court": [10, 11, 15, 16, 17],
                "lineup_resolved": True,
            },
            # Separate 1-OT game (max_period=5 -> 53 min).
            {
                "game_id": 101,
                "start_period": 5,
                "end_period": 5,
                "duration_seconds": 300.0,
                "home_on_court": [1, 2, 3, 4, 5],
                "away_on_court": [10, 11, 12, 13, 14],
                "lineup_resolved": True,
            },
        ]
    )

    pair_df, lengths_df, diag = bv3.compute_game_shared_minutes(poss)

    len_map = dict(zip(lengths_df["game_id"], lengths_df["game_length_minutes"]))
    assert len_map == {100: 58.0, 101: 53.0}
    assert diag["n_ot_games"] == 2
    assert diag["n_lineup_unresolved_rows"] == 1
    assert diag["n_non_positive_duration_rows"] == 1
    assert diag["n_non5_home_lineups"] == 1

    def _sm(g: int, a: int, b: int) -> float:
        sub = pair_df[(pair_df["game_id"] == g) & (pair_df["player_a"] == a) & (pair_df["player_b"] == b)]
        assert len(sub) == 1
        return float(sub["shared_minutes"].iloc[0])

    # Pair (1, 2) in game 100: 120s + 60s = 180s = 3.0 min (NOT double-counted for dup ID 2).
    assert _sm(100, 1, 2) == pytest.approx(3.0)
    # Pair (1, 3) in game 100: only 120s = 2.0 min.
    assert _sm(100, 1, 3) == pytest.approx(2.0)
    # Away pair (10, 11) in game 100: 120s + 60s = 3.0 min.
    assert _sm(100, 10, 11) == pytest.approx(3.0)
    # No cross-team pair (1, 10) should exist.
    assert len(pair_df[(pair_df["player_a"] == 1) & (pair_df["player_b"] == 10)]) == 0
    # No self-pair (2, 2) should exist.
    assert len(pair_df[pair_df["player_a"] == pair_df["player_b"]]) == 0


# ---------------------------------------------------------------------------
# 2. Overlap arithmetic: independence == 1.0 & zero shared minutes
# ---------------------------------------------------------------------------

def test_minutes_overlap_independence_and_zero_shared():
    # m_A = 24, m_B = 24, game_length = 48 -> E[shared] = 24*24/48 = 12.0 min.
    # Actual shared = 12.0 min -> overlap = 1.0 exactly.
    pg, poss, meta = _make_synthetic_season(
        n_games=12,
        players=(1, 2),
        m_map={1: 24.0, 2: 24.0},
        shared_12_per_game=12.0,
    )
    pair_shared, lengths, _ = bv3.compute_game_shared_minutes(poss)
    order_df, order_src = bv3.prepare_game_order(lengths["game_id"].tolist(), games_meta_df=meta)
    assert order_src == "games_meta_game_date"

    pf_df, excl, active_pg = bv3.build_walkforward_dataset(pg, pair_shared, lengths, order_df)
    # Games 0..9 excluded (n_prior_player < 10); games 10 and 11 eligible (2 games * 4 families = 8 rows).
    assert len(pf_df) == 8
    assert np.allclose(pf_df["minutes_overlap"].to_numpy(), 1.0, atol=0.0, rtol=0.0)
    assert np.allclose(pf_df["co_minutes_mean"].to_numpy(), 12.0, atol=0.0, rtol=0.0)
    assert excl["excluded_pair_games_prior_shared_lt_5"] == 5
    assert excl["excluded_pair_games_player_prior_lt_10"] == 5

    # Now test OT game denominator: length=53, m_A=26.5, m_B=20 -> E[shared]=10.0.
    # Actual shared = 5.0 -> overlap = 0.5.
    pg2, poss2, meta2 = _make_synthetic_season(
        n_games=12,
        players=(1, 2),
        m_map={1: 26.5, 2: 20.0},
        shared_12_per_game=5.0,
        end_period=5,
    )
    ps2, len2, _ = bv3.compute_game_shared_minutes(poss2)
    ord2, _ = bv3.prepare_game_order(len2["game_id"].tolist(), games_meta_df=meta2)
    pf2, _, _ = bv3.build_walkforward_dataset(pg2, ps2, len2, ord2)
    assert np.allclose(pf2["minutes_overlap"].to_numpy(), 0.5, atol=1e-12)
    assert np.allclose(pf2["co_minutes_mean"].to_numpy(), 5.0, atol=1e-12)

    # Zero shared minutes across all prior games still counts those games toward >=5 threshold!
    pg3, poss3, meta3 = _make_synthetic_season(
        n_games=12,
        players=(1, 2),
        m_map={1: 24.0, 2: 24.0},
        shared_12_per_game=0.0,
    )
    ps3, len3, _ = bv3.compute_game_shared_minutes(poss3)
    assert len(ps3) == 0
    ord3, _ = bv3.prepare_game_order(len3["game_id"].tolist(), games_meta_df=meta3)
    pf3, _, _ = bv3.build_walkforward_dataset(pg3, ps3, len3, ord3)
    assert len(pf3) == 8
    assert np.allclose(pf3["minutes_overlap"].to_numpy(), 0.0)
    assert np.allclose(pf3["co_minutes_mean"].to_numpy(), 0.0)


# ---------------------------------------------------------------------------
# 3. Walk-forward causality & truncation-exactness
# ---------------------------------------------------------------------------

def test_future_game_cannot_change_past_features_and_truncation_check():
    pg_a, poss_a, meta_a = _make_synthetic_season(
        n_games=20,
        players=(1, 2, 3, 4),
        m_map={1: 30.0, 2: 24.0, 3: 18.0, 4: 20.0},
        shared_12_per_game=11.0,
    )
    # Perturb ONLY the final game (game_id = 22500020) dramatically.
    pg_b = pg_a.copy()
    poss_b = poss_a.copy()
    last_gid = 22500020
    pg_b.loc[pg_b["game_id"] == last_gid, "pts"] = 99
    pg_b.loc[pg_b["game_id"] == last_gid, "minutes"] = 48.0
    poss_b.loc[poss_b["game_id"] == last_gid, "duration_seconds"] = 2880.0
    poss_b.loc[poss_b["game_id"] == last_gid, "end_period"] = 6

    ps_a, len_a, _ = bv3.compute_game_shared_minutes(poss_a)
    ps_b, len_b, _ = bv3.compute_game_shared_minutes(poss_b)
    ord_a, _ = bv3.prepare_game_order(len_a["game_id"].tolist(), games_meta_df=meta_a)

    pf_a, _, active_a = bv3.build_walkforward_dataset(pg_a, ps_a, len_a, ord_a)
    pf_b, _, _ = bv3.build_walkforward_dataset(pg_b, ps_b, len_b, ord_a)

    # Every single earlier row must be bit-for-bit identical.
    early_a = pf_a[pf_a["game_id"] < last_gid].reset_index(drop=True)
    early_b = pf_b[pf_b["game_id"] < last_gid].reset_index(drop=True)
    pd.testing.assert_frame_equal(early_a, early_b, check_exact=True)

    # Truncation-exactness check passes on >= 20 sampled (pair, game) rows.
    chk = bv3.run_truncation_exactness_check(pf_a, active_a, ps_a, n_samples=20, seed=7)
    assert chk["passed"] is True
    assert chk["n_checked"] == 20
    assert chk["n_exact_bit_equal"] == 20
    assert chk["max_abs_diff"] == 0.0

    # Tampering with a single feature triggers causality failure.
    pf_tampered = pf_a.copy()
    pf_tampered.loc[pf_tampered.index[:30], "minutes_overlap"] += 0.01
    chk_fail = bv3.run_truncation_exactness_check(pf_tampered, active_a, ps_a, n_samples=20, seed=7)
    assert chk_fail["passed"] is False
    assert chk_fail["n_mismatches"] > 0


# ---------------------------------------------------------------------------
# 4. Game-date ordering prevents out-of-order game_id leakage
# ---------------------------------------------------------------------------

def test_game_date_ordering_overrides_game_id_order():
    pg, poss, meta = _make_synthetic_season(n_games=12, players=(1, 2), shared_12_per_game=10.0)
    # Swap game_date so game_id 22500012 actually happened FIRST (on day -1).
    meta = meta.copy()
    meta.loc[meta["game_id"] == 22500012, "game_date"] = pd.Timestamp("2025-10-01")
    ps, lengths, _ = bv3.compute_game_shared_minutes(poss)
    order_df, src = bv3.prepare_game_order(lengths["game_id"].tolist(), games_meta_df=meta)
    assert src == "games_meta_game_date"
    assert int(order_df.iloc[0]["game_id"]) == 22500012
    assert int(order_df.iloc[0]["game_order"]) == 0


# ---------------------------------------------------------------------------
# 5. Copula rectangle probability, w_c1 parity, randomized PIT & ECE bootstrap
# ---------------------------------------------------------------------------

def test_copula_rect_prob_matches_wc1_and_pit_bounds():
    cases = [
        (0.0, 0.2, 0.1, 0.4, 0.5),
        (0.1, 0.35, 0.2, 0.6, -0.6),
        (0.3, 0.5, 0.4, 0.7, 0.0),
        (0.6, 0.9, 0.7, 1.0, 0.8),
        (0.0, 1.0, 0.0, 1.0, 0.7),
        (0.2, 0.4, 0.5, 0.55, 0.85),
    ]
    u_lo = np.array([c[0] for c in cases])
    u_hi = np.array([c[1] for c in cases])
    v_lo = np.array([c[2] for c in cases])
    v_hi = np.array([c[3] for c in cases])
    rho = np.array([c[4] for c in cases])

    p_vec, cll_vec = bv3.gaussian_copula_rect_prob_and_cll(u_lo, u_hi, v_lo, v_hi, rho)
    for i, c in enumerate(cases):
        p_ref, cll_ref = bv3.gaussian_copula_cell_scalar_wc1(*c)
        assert p_vec[i] == pytest.approx(p_ref, abs=1e-10)
        assert cll_vec[i] == pytest.approx(cll_ref, abs=1e-10)

    # Full unit square has probability 1.0.
    assert p_vec[4] == pytest.approx(1.0, abs=1e-12)

    # Partition of [0, 1]^2 into 2x2 grid sums to 1.0 for any rho.
    grid_cells = [
        (0.0, 0.4, 0.0, 0.3),
        (0.4, 1.0, 0.0, 0.3),
        (0.0, 0.4, 0.3, 1.0),
        (0.4, 1.0, 0.3, 1.0),
    ]
    gp, _ = bv3.gaussian_copula_rect_prob_and_cll(
        np.array([x[0] for x in grid_cells]),
        np.array([x[1] for x in grid_cells]),
        np.array([x[2] for x in grid_cells]),
        np.array([x[3] for x in grid_cells]),
        np.full(4, 0.65),
    )
    assert float(gp.sum()) == pytest.approx(1.0, abs=1e-10)

    # Vectorized CDF matches w_c1 scalar reference.
    a = np.array([-1.2, 0.0, 1.5])
    b = np.array([0.4, 0.0, -0.8])
    r = np.array([0.3, 0.85, -0.7])
    c_vec = bv3.bivariate_normal_cdf_vec(a, b, r)
    for i in range(3):
        assert c_vec[i] == pytest.approx(bv3.wc1_bivariate_normal_cdf(float(a[i]), float(b[i]), float(r[i])), abs=1e-11)

    # Randomized PIT stays inside [0, 1] and is monotone in u_rand.
    u_r0 = np.zeros_like(p_vec)
    u_r1 = np.ones_like(p_vec)
    pit0 = bv3.randomized_joint_pit(cll_vec, p_vec, u_r0)
    pit1 = bv3.randomized_joint_pit(cll_vec, p_vec, u_r1)
    assert np.all((pit0 >= 0.0) & (pit0 <= 1.0))
    assert np.all((pit1 >= 0.0) & (pit1 <= 1.0))
    assert np.all(pit1 >= pit0)


def test_cluster_bootstrap_ece_matches_common_stats():
    rng = np.random.default_rng(42)
    n = 120
    pit_b = rng.random(n)
    pit_c = rng.random(n)
    gids = np.repeat(np.arange(12), 10)

    fast = bv3._cluster_bootstrap_ece_reduction(pit_b, pit_c, gids, n_boot=200, alpha=0.05, seed=99)

    def _stat(idx_floats: list[float]) -> float:
        idx = [int(v) for v in idx_floats]
        return bv3.decile_ece(pit_b[idx]) - bv3.decile_ece(pit_c[idx])

    ref = clustered_bootstrap_ci(
        list(range(n)),
        gids.tolist(),
        stat_fn=_stat,
        n_boot=200,
        alpha=0.05,
        seed=99,
    )
    assert fast["point"] == pytest.approx(ref["point"], abs=1e-12)
    assert fast["ci_low"] == pytest.approx(ref["ci_low"], abs=1e-12)
    assert fast["ci_high"] == pytest.approx(ref["ci_high"], abs=1e-12)


# ---------------------------------------------------------------------------
# 6. Verdict branches
# ---------------------------------------------------------------------------

def test_verdict_branches():
    ok_causality = {"passed": True, "n_checked": 20, "n_mismatches": 0}
    bad_causality = {"passed": False, "n_checked": 20, "n_mismatches": 2}

    df_pass = _make_scored_df_for_verdict(
        n_games=320,
        ll_gain_const=0.004,
        pit_base_shift=0.10,
        pit_cand_shift=0.0,
    )

    # 1. Causality failure blocks any pass/fail verdict.
    r_caus = bv3.evaluate_gates_and_verdict(df_pass, causality_check=bad_causality, n_boot=200)
    assert r_caus["verdict"] == "CAUSALITY_CHECK_FAILED"
    assert r_caus["gates"] is None

    # 2. Sample lock not met (< 5000 rows or < 300 games).
    df_small = df_pass[df_pass["game_id"] < 22500051].copy()
    r_lock = bv3.evaluate_gates_and_verdict(df_small, causality_check=ok_causality, n_boot=200)
    assert r_lock["verdict"] == "SAMPLE_LOCK_NOT_MET"
    assert r_lock["sample_lock"]["met"] is False
    assert r_lock["gates"] is None

    # 3. Full pass -> PASS_OFFLINE_RESEARCH_ONLY.
    r_pass = bv3.evaluate_gates_and_verdict(df_pass, causality_check=ok_causality, n_boot=200)
    assert r_pass["verdict"] == "PASS_OFFLINE_RESEARCH_ONLY"
    assert r_pass["gates"]["gate1_paired_joint_ll_gain"]["passed"] is True
    assert r_pass["gates"]["gate2_joint_pit_ece_reduction"]["passed"] is True
    assert r_pass["gates"]["gate3_worst_family_pit_ks_non_regression"]["passed"] is True
    assert "offline cluster (g) research only" in r_pass["promotion_scope"]

    # 4. Fail Gate 1 (LL gain < 0.0010).
    df_fail_ll = _make_scored_df_for_verdict(
        n_games=320, ll_gain_const=0.0002, pit_base_shift=0.10, pit_cand_shift=0.0
    )
    r_f1 = bv3.evaluate_gates_and_verdict(df_fail_ll, causality_check=ok_causality, n_boot=200)
    assert r_f1["verdict"] == "FAIL"
    assert r_f1["gates"]["gate1_paired_joint_ll_gain"]["passed"] is False

    # 5. Fail Gate 2 (no ECE reduction).
    df_fail_ece = _make_scored_df_for_verdict(
        n_games=320, ll_gain_const=0.004, pit_base_shift=0.0, pit_cand_shift=0.02
    )
    r_f2 = bv3.evaluate_gates_and_verdict(df_fail_ece, causality_check=ok_causality, n_boot=200)
    assert r_f2["verdict"] == "FAIL"
    assert r_f2["gates"]["gate2_joint_pit_ece_reduction"]["passed"] is False

    # 6. Fail Gate 3 (one family KS worsens by > 0.005).
    df_fail_ks = _make_scored_df_for_verdict(
        n_games=320,
        ll_gain_const=0.004,
        pit_base_shift=0.10,
        pit_cand_shift=0.0,
        bad_family="pra",
        ks_cand_extra_shift=0.08,
    )
    r_f3 = bv3.evaluate_gates_and_verdict(df_fail_ks, causality_check=ok_causality, n_boot=200)
    assert r_f3["verdict"] == "FAIL"
    assert r_f3["gates"]["gate3_worst_family_pit_ks_non_regression"]["passed"] is False
    assert r_f3["gates"]["gate3_worst_family_pit_ks_non_regression"]["worst_family"] == "pra"


# ---------------------------------------------------------------------------
# 7. End-to-end CLI smoke test with parquet cache reuse
# ---------------------------------------------------------------------------

def test_cli_end_to_end_and_cache(tmp_path: Path):
    pg, poss, meta = _make_synthetic_season(
        n_games=18,
        players=(1, 2, 3, 4),
        m_map={1: 28.0, 2: 24.0, 3: 20.0, 4: 18.0},
        shared_12_per_game=10.0,
    )
    pg_path = tmp_path / "player_games.parquet"
    poss_dir = tmp_path / "possessions"
    poss_dir.mkdir()
    poss_path = poss_dir / "data.parquet"
    meta_path = tmp_path / "games.parquet"
    out_dir = tmp_path / "out"

    pg.to_parquet(pg_path, index=False)
    poss.to_parquet(poss_path, index=False)
    meta.to_parquet(meta_path, index=False)

    rc = bv3.main(
        [
            "--out", str(out_dir),
            "--possessions", str(poss_dir),
            "--player-games", str(pg_path),
            "--games-meta", str(meta_path),
            "--n-boot", "100",
            "--min-fit-rows", "20",
        ]
    )
    assert rc == 0
    res_path = out_dir / "b_v3_result.json"
    assert res_path.exists()
    assert (out_dir / "pair_shared_minutes.parquet").exists()

    res1 = json.loads(res_path.read_text(encoding="utf-8"))
    assert res1["possessions_diagnostics"]["cache_hit"] is False
    assert res1["causality_check"]["passed"] is True
    assert res1["causality_check"]["n_checked"] == 20
    assert res1["verdict"] == "SAMPLE_LOCK_NOT_MET"
    assert res1["calibration_fit"]["n_batches"] > 0

    # Second run reuses the cached pair_shared_minutes.parquet.
    res2 = bv3.run_b_v3(
        possessions_path=poss_dir,
        player_games_path=pg_path,
        out_dir=out_dir,
        games_meta_path=meta_path,
        n_boot=100,
        min_fit_rows=20,
    )
    assert res2["possessions_diagnostics"]["cache_hit"] is True
    assert res2["sample_lock"]["n_graded_rows"] == res1["sample_lock"]["n_graded_rows"]
