"""Unit and leakage tests for OPS-183 NFL Anytime TD v2."""

from __future__ import annotations

import numpy as np
import pandas as pd

from attd_v2 import (
    ATTDv2Model,
    AttdV2Config,
    DEFAULT_R_MATRIX,
    compute_team_td_expectation,
    fit_redistribution_matrix,
    fit_yardline_rates,
    injury_vacate_fraction,
    nb_count_distribution,
    reallocate_teammate_out,
    yardline_bucket_index,
)
from walkforward import (
    american_to_implied_prob,
    compute_binary_metrics,
    compute_count_metrics,
    compute_market_blend_w_star,
    norm_name,
)


def _make_synthetic_tables(corrupt_from_season: int | None = None, corrupt_from_week: int | None = None) -> dict:
    """Create a multi-season synthetic league dataset (2022, 2023, 2024) for testing."""
    rng = np.random.default_rng(1234)
    teams = ["BUF", "KC", "DAL", "SF"]
    roster_template = [
        ("QB1", "QB", 0.08, 0.12),
        ("RB1", "RB", 0.40, 0.42),
        ("RB2", "RB", 0.10, 0.10),
        ("WR1", "WR", 0.22, 0.20),
        ("WR2", "WR", 0.14, 0.12),
        ("TE1", "TE", 0.14, 0.12),
    ]

    tg_rows = []
    po_rows = []
    ps_rows = []
    sc_rows = []
    inj_rows = []
    sched_rows = []

    pairings = [
        [(0, 1), (2, 3)],
        [(0, 2), (1, 3)],
        [(0, 3), (1, 2)],
        [(1, 0), (3, 2)],
        [(2, 0), (3, 1)],
        [(3, 0), (2, 1)],
    ]

    for season in [2022, 2023, 2024]:
        for week in range(1, 7):
            corrupt = (
                corrupt_from_season is not None
                and corrupt_from_week is not None
                and (season > corrupt_from_season or (season == corrupt_from_season and week >= corrupt_from_week))
            )
            pairs = pairings[(week - 1) % len(pairings)]
            for g_i, (a_idx, h_idx) in enumerate(pairs):
                away = teams[a_idx]
                home = teams[h_idx]
                gid = f"{season}_{week:02d}_{away}_{home}"
                sched_rows.append(
                    {
                        "game_id": gid,
                        "season": season,
                        "game_type": "REG",
                        "week": week,
                        "gameday": f"{season}-09-{week:02d}",
                        "away_team": away,
                        "home_team": home,
                        "location": "Home",
                    }
                )
                for tm, opp, is_h in [(home, away, 1), (away, home, 0)]:
                    # Inject RB1 Out in week 5 of 2024 on BUF/KC, and week 3 of 2023 on BUF
                    rb1_out = (season == 2024 and week == 5 and tm in ("BUF", "KC")) or (
                        season == 2023 and week == 3 and tm == "BUF"
                    )
                    team_off_tds = 0
                    team_plays = 62 if not corrupt else 110

                    for p_code, pos, share_w, opp_w in roster_template:
                        pid = f"{tm}_{p_code}"
                        is_out = rb1_out and p_code == "RB1"
                        if is_out:
                            inj_rows.append(
                                {
                                    "season": season,
                                    "week": week,
                                    "game_type": "REG",
                                    "team": tm,
                                    "gsis_id": pid,
                                    "pos_norm": pos,
                                    "report_status": "Out",
                                    "practice_status": "Did Not Participate In Practice",
                                    "vacate_frac": 1.0,
                                }
                            )
                            continue

                        mult = 1.35 if (rb1_out and p_code in ("RB2", "WR1")) else 1.0
                        if corrupt:
                            mult *= 10.0

                        n_opps = max(1, int(round(40 * opp_w * mult)))
                        bucket = 0 if pos == "RB" and p_code == "RB1" else (2 if pos == "TE" else 4)
                        opp_type = "carry" if pos in ("RB", "QB") else "target"
                        td_prob = 0.08 if bucket <= 2 else 0.03
                        tds = int(rng.binomial(n_opps, min(td_prob * (3.0 if corrupt else 1.0), 0.9)))
                        team_off_tds += tds

                        po_rows.append(
                            {
                                "game_id": gid,
                                "season": season,
                                "week": week,
                                "team": tm,
                                "player_id": pid,
                                "opp_type": opp_type,
                                "bucket": bucket,
                                "opps": n_opps,
                                "tds": tds,
                            }
                        )
                        ps_rows.append(
                            {
                                "game_id": gid,
                                "season": season,
                                "week": week,
                                "season_type": "REG",
                                "team": tm,
                                "player_id": pid,
                                "position": pos,
                                "pos_norm": pos,
                                "rushing_tds": tds if opp_type == "carry" else 0,
                                "receiving_tds": tds if opp_type == "target" else 0,
                                "actual_tds": tds,
                                "carries": n_opps if opp_type == "carry" else 0,
                                "targets": n_opps if opp_type == "target" else 0,
                            }
                        )
                        sc_rows.append(
                            {
                                "game_id": gid,
                                "season": season,
                                "week": week,
                                "game_type": "REG",
                                "team": tm,
                                "player_id": pid,
                                "position": pos,
                                "pos_norm": pos,
                                "offense_snaps": 45.0 if not corrupt else 90.0,
                                "offense_pct": 0.72 if not corrupt else 0.99,
                                "st_snaps": 0.0,
                            }
                        )

                    tg_rows.append(
                        {
                            "game_id": gid,
                            "season": season,
                            "week": week,
                            "team": tm,
                            "opponent": opp,
                            "off_tds": team_off_tds,
                            "plays": team_plays,
                            "is_home": is_h,
                            "is_neutral": 0,
                        }
                    )

    return {
        "schedules": pd.DataFrame(sched_rows),
        "team_games": pd.DataFrame(tg_rows),
        "player_opps": pd.DataFrame(po_rows),
        "player_stats": pd.DataFrame(ps_rows),
        "snap_counts": pd.DataFrame(sc_rows),
        "injuries": pd.DataFrame(inj_rows),
    }


def test_field_position_rates_monotone_and_shrunk():
    """Closer yardline buckets must have higher xTD rates than deep buckets, with carry/target split."""
    rows = []
    # Synthetic realistic rates across the 7 buckets: 1-2, 3-5, 6-10, 11-20, 21-35, 36-55, 56-99
    carry_counts = [(200, 110), (350, 95), (600, 75), (900, 45), (1500, 28), (2000, 14), (2500, 5)]
    target_counts = [(40, 14), (320, 96), (700, 125), (1200, 115), (1800, 80), (2200, 45), (2500, 18)]

    for b, (opps, tds) in enumerate(carry_counts):
        rows.append({"opp_type": "carry", "bucket": b, "opps": opps, "tds": tds})
    for b, (opps, tds) in enumerate(target_counts):
        rows.append({"opp_type": "target", "bucket": b, "opps": opps, "tds": tds})

    rates = fit_yardline_rates(pd.DataFrame(rows), m=50.0)
    assert set(rates.keys()) == {"carry", "target"}
    for kind in ("carry", "target"):
        r = rates[kind]
        assert r.shape == (7,)
        assert np.all((r > 0.0) & (r < 1.0))
        # Monotone decreasing from goal line (bucket 0) to midfield/deep (bucket 6)
        assert np.all(np.diff(r) <= 1e-9), f"{kind} rates not monotone: {r}"

    # Goal-line (1-2) carries convert higher than goal-line targets
    assert rates["carry"][0] > rates["target"][0]
    # Deep (21-35) targets convert higher than deep carries
    assert rates["target"][4] > rates["carry"][4]

    # Verify Beta shrinkage m=50 pulls sparse bucket 0 target (14/40=0.35) toward 1-5 parent
    raw_0 = 14.0 / 40.0
    parent_1_5 = (14.0 + 96.0) / (40.0 + 320.0)
    expected_0 = (14.0 + 50.0 * parent_1_5) / (40.0 + 50.0)
    assert np.isclose(rates["target"][0], expected_0)
    assert rates["target"][0] < raw_0

    # Verify yardline_bucket_index boundaries
    assert list(yardline_bucket_index([1, 2, 3, 5, 6, 10, 11, 20, 21, 35, 36, 55, 56, 99])) == [
        0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6
    ]


def test_shares_sum_approx_le_one_and_teammate_out():
    """Non-QB shares sum <= 1 per team-game (healthy ~1.0, teammate-Out < 1.0 without renorm)."""
    tables = _make_synthetic_tables()
    model = ATTDv2Model(AttdV2Config())
    preds = model.fit_and_predict_fold(tables, train_seasons=[2022, 2023], grade_season=2024)
    assert len(preds) > 0

    non_qb = preds[preds["position"] != "QB"]
    team_sums = non_qb.groupby(["game_id", "team"], as_index=False).agg(
        adj_sum=("adj_share", "sum"),
        tm_out=("teammate_out_affected", "any"),
    )
    assert np.all(team_sums["adj_sum"] <= 1.0 + 1e-6)
    healthy = team_sums[~team_sums["tm_out"]]
    injured = team_sums[team_sums["tm_out"]]
    assert np.allclose(healthy["adj_sum"], 1.0, atol=1e-6)
    assert len(injured) > 0
    assert np.all(injured["adj_sum"] < 1.0 - 1e-4)

    # Direct unit test of reallocate_teammate_out + anti-double-counting decay
    base = np.array([0.40, 0.10, 0.25, 0.15, 0.10])
    pos = ["RB", "RB", "WR", "WR", "TE"]
    vac = np.array([1.0, 0.0, 0.0, 0.0, 0.0])
    adj_w0, _, tot_v0 = reallocate_teammate_out(pos, base, vac, np.zeros(5), DEFAULT_R_MATRIX)
    assert adj_w0[0] == 0.0
    assert adj_w0[1] > base[1]  # RB2 receives boost
    assert adj_w0[2] > base[2]  # WR1 receives small spillover
    assert adj_w0.sum() < 1.0  # Unabsorbed loss retained (tau_RB = 0.85)
    assert np.isclose(adj_w0.sum(), 1.0 - 0.15 * 0.40, atol=1e-9)

    # Multi-week IR anti-double-counting: as W_without -> 1.0, explicit reallocation vanishes
    adj_w90, _, tot_v90 = reallocate_teammate_out(pos, base, vac, np.array([0.90, 0, 0, 0, 0]), DEFAULT_R_MATRIX)
    assert tot_v90 < tot_v0 * 0.15
    assert adj_w90[1] < adj_w0[1]


def test_no_future_leakage_week_w():
    """Features and predictions for week W must be bit-for-bit identical if week >= W stats are corrupted."""
    tables_clean = _make_synthetic_tables()
    tables_corrupt = _make_synthetic_tables(corrupt_from_season=2024, corrupt_from_week=4)

    m1 = ATTDv2Model(AttdV2Config())
    preds_clean = m1.fit_and_predict_fold(tables_clean, train_seasons=[2022, 2023], grade_season=2024)

    m2 = ATTDv2Model(AttdV2Config())
    preds_corrupt = m2.fit_and_predict_fold(tables_corrupt, train_seasons=[2022, 2023], grade_season=2024)

    key_cols = ["game_id", "team", "player_id"]
    check_cols = ["lam", "p_anytime", "p_0", "p_1", "p_2plus", "team_expected_tds", "base_share", "adj_share"]

    # Predictions for weeks <= 4 in 2024 must be unaffected by corruption in weeks >= 4
    c_w = preds_clean[preds_clean["week"] <= 4].sort_values(key_cols).reset_index(drop=True)
    k_w = preds_corrupt[preds_corrupt["week"] <= 4].sort_values(key_cols).reset_index(drop=True)
    assert len(c_w) == len(k_w) > 0
    for col in check_cols:
        assert np.allclose(c_w[col].to_numpy(), k_w[col].to_numpy(), atol=1e-12), f"Leakage in {col}!"

    # Meanwhile week 5 (after corrupted week 4 was observed) SHOULD change, proving the test is sensitive
    c_w5 = preds_clean[preds_clean["week"] == 5].sort_values(key_cols).reset_index(drop=True)
    k_w5 = preds_corrupt[preds_corrupt["week"] == 5].sort_values(key_cols).reset_index(drop=True)
    assert not np.allclose(c_w5["team_expected_tds"].to_numpy(), k_w5["team_expected_tds"].to_numpy())


def test_probability_bounds_and_count_distribution_sum():
    """Probabilities stay in [0, 1] and NB count distribution P(0) + P(1) + P(2+) == 1."""
    for lam in [0.0, 1e-9, 0.05, 0.35, 1.2, 4.5]:
        for th in [0.8, 3.5, 5.5, 15.0]:
            p_any, p0, p1, p2p = nb_count_distribution(lam, th)
            for p in (p_any, p0, p1, p2p):
                assert 0.0 <= float(p) <= 1.0
            assert np.isclose(float(p0 + p1 + p2p), 1.0, atol=1e-12)
            assert np.isclose(float(p_any), float(1.0 - p0), atol=1e-12)

    # Also check across full model output
    tables = _make_synthetic_tables()
    model = ATTDv2Model(AttdV2Config())
    preds = model.fit_and_predict_fold(tables, train_seasons=[2022, 2023], grade_season=2024)
    for col in ("p_anytime", "p_0", "p_1", "p_2plus", "incumbent_p_anytime", "naive_p_anytime"):
        arr = preds[col].to_numpy()
        assert np.all(np.isfinite(arr))
        assert np.all((arr >= 0.0) & (arr <= 1.0))

    rung_sum = preds["p_0"] + preds["p_1"] + preds["p_2plus"]
    assert np.allclose(rung_sum.to_numpy(), 1.0, atol=1e-10)
    assert np.allclose(preds["p_anytime"].to_numpy(), 1.0 - preds["p_0"].to_numpy(), atol=1e-10)


def test_injury_weights_team_expectation_and_metrics():
    """Verify injury status mapping, team TD expectation, Ridge fit, and walkforward metrics."""
    assert injury_vacate_fraction("Out", "Full Participation in Practice") == 1.0
    assert injury_vacate_fraction("Doubtful", "Did Not Participate In Practice") == 0.85
    assert injury_vacate_fraction("Questionable", "Did Not Participate In Practice") == 0.25
    assert injury_vacate_fraction("Questionable", "Limited Participation in Practice") == 0.0
    assert injury_vacate_fraction(None, None) == 0.0

    t_healthy = compute_team_td_expectation(0.045, 0.042, 0.040, 64.0, 62.0, m_home=1.05, m_backup_qb=1.0)
    t_backup = compute_team_td_expectation(0.045, 0.042, 0.040, 64.0, 62.0, m_home=1.05, m_backup_qb=0.85)
    assert np.isclose(t_backup, 0.85 * t_healthy)

    # Ridge redistribution stays non-negative and tau <= 0.95
    rng = np.random.default_rng(7)
    V = rng.uniform(0.0, 0.4, size=(100, 3))
    true_R = np.array([[0.70, 0.10, 0.05], [0.05, 0.65, 0.10], [0.05, 0.20, 0.55]])
    Y = V @ true_R + rng.normal(0.0, 0.02, size=(100, 3))
    inj_df = pd.DataFrame(
        {
            "vac_RB": V[:, 0],
            "vac_WR": V[:, 1],
            "vac_TE": V[:, 2],
            "delta_RB": Y[:, 0],
            "delta_WR": Y[:, 1],
            "delta_TE": Y[:, 2],
        }
    )
    R_hat = fit_redistribution_matrix(inj_df, alpha=25.0)
    assert R_hat.shape == (4, 4)
    assert np.all(R_hat >= 0.0)
    assert np.all(R_hat[3, :] == 0.0)
    assert np.all(R_hat[:3, :3].sum(axis=1) <= 0.95 + 1e-9)

    # Walkforward metrics helpers
    assert norm_name("Patrick Mahomes II") == "patrick mahomes"
    assert norm_name("Marvin Harrison Jr.") == "marvin harrison"
    probs = american_to_implied_prob(np.array([150, -150, 100]))
    assert np.allclose(probs, [0.4, 0.6, 0.5])

    y_bin = np.array([0, 0, 1, 0, 1, 0, 0, 1, 0, 0, 1, 0], dtype=float)
    p_bin = np.array([0.1, 0.2, 0.7, 0.15, 0.6, 0.1, 0.2, 0.8, 0.1, 0.2, 0.6, 0.1])
    bm = compute_binary_metrics(y_bin, p_bin)
    assert bm["n"] == 12
    assert bm["underpowered"] is True
    assert 0.0 < bm["log_loss"] < 1.0
    assert 0.0 <= bm["ece_10"] <= 1.0
    assert bm["calibration_slope"] is not None and bm["calibration_slope"] > 0.0

    cm = compute_count_metrics(
        np.array([0, 1, 2, 0]),
        np.array([0.7, 0.5, 0.3, 0.8]),
        np.array([0.25, 0.35, 0.4, 0.15]),
        np.array([0.05, 0.15, 0.3, 0.05]),
    )
    assert cm["n"] == 4
    assert cm["count_log_loss_012"] > 0.0

    blend = compute_market_blend_w_star(
        np.tile(y_bin, 3),
        np.tile(p_bin, 3),
        np.full(36, 0.33),
        np.repeat(np.arange(12), 3),
        n_boot=20,
    )
    assert 0.0 <= blend["w_star"] <= 1.0
