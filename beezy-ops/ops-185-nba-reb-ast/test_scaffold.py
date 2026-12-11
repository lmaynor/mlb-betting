"""Synthetic unit and smoke tests for OPS-185 (no network, no real data)."""

import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

import config
import data_assembly
import dependence_check
import features
import fit
import grade
import run_heavy


def test_config_windows_ordered_and_non_overlapping():
    fit_start, fit_end = config.FIT_WINDOW
    dev_start, dev_end = config.DEV_WINDOW
    hold_start, hold_end = config.HOLDOUT_WINDOW

    assert fit_start < fit_end
    assert dev_start < dev_end
    assert hold_start < hold_end
    assert fit_end < dev_start
    assert dev_end < hold_start


def test_ra_grid_covers_0_to_60():
    assert list(config.RA_GRID) == list(range(61))
    assert config.RA_TAIL_BUCKET == "61+"


def test_features_on_synthetic_frame():
    df = pd.DataFrame(
        {
            "game_id": ["g1", "g2"],
            "person_id": [101, 102],
            "team_id": [1, 2],
            "game_date": ["2025-11-01", "2026-02-15"],
            "reb36_mu": [8.5, 4.2],
            "ast36_mu": [3.1, 7.4],
            "exp_minutes": [30.0, 32.0],
            "t1_pace": [99.5, 101.0],
            "t1_pts": [112.0, 118.5],
        }
    )

    reb_df = features.rebound_features(df)
    assert list(reb_df.columns) == ["reb36_mu", "exp_minutes", "t1_pace"]
    assert len(reb_df) == 2

    ast_df = features.assist_features(df)
    assert list(ast_df.columns) == ["ast36_mu", "exp_minutes", "t1_pace", "t1_pts"]
    assert len(ast_df) == 2

    row_reb = features.rebound_features(df.iloc[0])
    assert row_reb["reb36_mu"] == 8.5

    try:
        features.rebound_features(df.drop(columns=["reb36_mu"]))
    except KeyError:
        pass
    else:
        raise AssertionError("Expected KeyError when reb36_mu is missing")


def test_split_windows_synthetic():
    df = pd.DataFrame(
        {
            "game_date": ["2024-01-15", "2025-11-10", "2026-03-01", "2026-05-01"],
        }
    )
    out = data_assembly.split_windows(df)
    assert list(out["window"]) == ["fit", "dev", "holdout", "other"]


def test_excluded_features_has_market_odds():
    assert "market_odds_lines" in features.EXCLUDED_FEATURES


def test_panel_from_frames_devig_skin_dedupe_and_dnp():
    # Synthetic lookup tables (game on 2025-11-15 NY time -> 2025-11-16 01:00 UTC; alias NOR -> NOP)
    person_map = pd.DataFrame(
        {
            "person_id": [101, 102, 103],
            "full_name": ["Nikola Jokić", "De'Aaron Fox", "Bench Player"],
            "norm_name": [
                data_assembly.norm("Nikola Jokić"),
                data_assembly.norm("De'Aaron Fox"),
                data_assembly.norm("Bench Player"),
            ],
            "position": ["C", "G", "F"],
        }
    )
    team_map = pd.DataFrame({"team_id": [1610612740], "tricode": ["NOP"]})
    team_game = pd.DataFrame(
        {
            "game_id": [22500010],
            "team_id": [1610612740],
            "is_home": [True],
            "season": ["2025-26"],
            "season_type": ["regular_season"],
            "game_date": [pd.Timestamp("2025-11-15")],
            "home_team_id": [1610612740],
        }
    )
    # Player 101 played (reb=10, ast=8 -> 18); player 102 is DNP (no outcome row)
    outcomes = pd.DataFrame(
        {
            "game_id": [22500010],
            "person_id": [101],
            "reb": [10.0],
            "ast": [8.0],
            "season_type": ["regular_season"],
        }
    )

    def row(
        player_id,
        player,
        line,
        side,
        book,
        odds,
        book_kind="book",
        is_main=True,
        season_type="REG",
        event_status="closed",
        updated="2025-11-15 23:00:00",
        team="WRONG_BP_TEAM",
    ):
        return {
            "event_id": 5001,
            "scheduled": "2025-11-16 01:00:00",  # 2025-11-15 20:00 America/New_York
            "season_type": season_type,
            "event_status": event_status,
            "home": "NOR",  # alias for NOP
            "away": "LAL",
            "player_id": player_id,
            "player": player,
            "team": team,
            "line": line,
            "side": side,
            "book": book,
            "book_kind": book_kind,
            "odds": odds,
            "is_main": is_main,
            "updated": updated,
        }

    rows = [
        # Consensus / dfs / non-main / non-closed rows that MUST be dropped
        row(1, "Nikola Jokic Jr.", 16.5, "over", "Consensus", -110, book_kind="consensus"),
        row(1, "Nikola Jokic Jr.", 16.5, "under", "Consensus", -110, book_kind="consensus"),
        row(1, "Nikola Jokic Jr.", 16.5, "over", "PrizePicks", -119, book_kind="dfs"),
        row(1, "Nikola Jokic Jr.", 16.5, "over", "DraftKings", -200, is_main=False),
        row(1, "Nikola Jokic Jr.", 16.5, "over", "DraftKings", -110, event_status="open"),
        # Player 1 (Jokic):
        # DraftKings has stale snapshot -130/+100 at 22:00 and latest -110/-110 at 23:00 on 16.5
        # Also DraftKings has alt-main line 17.5 (-150/+120 -> q_over=0.60, farther from 0.5 than 16.5 q_over=0.5238)
        row(1, "Nikola Jokic Jr.", 16.5, "over", "DraftKings", -130, updated="2025-11-15 22:00:00"),
        row(1, "Nikola Jokic Jr.", 16.5, "over", "DraftKings", -110, updated="2025-11-15 23:00:00"),
        row(1, "Nikola Jokic Jr.", 16.5, "under", "DraftKings", -110, updated="2025-11-15 23:00:00"),
        row(1, "Nikola Jokic Jr.", 17.5, "over", "DraftKings", -150),
        row(1, "Nikola Jokic Jr.", 17.5, "under", "DraftKings", 120),
        # FanDuel has identical (16.5, -110, -110) -> skin dupe of DraftKings, collapsed!
        row(1, "Nikola Jokic Jr.", 16.5, "over", "FanDuel", -110),
        row(1, "Nikola Jokic Jr.", 16.5, "under", "FanDuel", -110),
        # BetMGM has (16.5, -120, +100) -> independent second book!
        # q_over = 120/220 = 6/11, q_under = 100/200 = 0.5 -> p_over = (6/11)/(6/11 + 0.5) = 12/23
        row(1, "Nikola Jokic Jr.", 16.5, "over", "BetMGM", -120),
        row(1, "Nikola Jokic Jr.", 16.5, "under", "BetMGM", 100),
        # Player 2 (De'Aaron Fox, DNP priced): two independent books at 11.5
        row(2, "De'Aaron Fox", 11.5, "over", "DraftKings", -115),
        row(2, "De'Aaron Fox", 11.5, "under", "DraftKings", -105),
        row(2, "De'Aaron Fox", 11.5, "over", "Caesars", -120),
        row(2, "De'Aaron Fox", 11.5, "under", "Caesars", -110),
        # Player 3 (Bench Player): only 1 independent book (FanDuel + BetRivers share identical skin) -> MUST drop!
        row(3, "Bench Player", 5.5, "over", "FanDuel", -110),
        row(3, "Bench Player", 5.5, "under", "FanDuel", -110),
        row(3, "Bench Player", 5.5, "over", "BetRivers", -110),
        row(3, "Bench Player", 5.5, "under", "BetRivers", -110),
    ]

    bp_df = pd.DataFrame(rows)
    panel, stats = data_assembly.panel_from_frames(
        [bp_df],
        person_map_df=person_map,
        team_map_df=team_map,
        team_game_df=team_game,
        outcomes_df=outcomes,
    )

    assert list(panel.columns) == data_assembly.PANEL_COLUMNS
    assert len(panel) == 2
    assert stats["dropped_skin_dupes"] == 2  # Jokic FD + Bench BetRivers
    assert stats["dropped_lt2_books"] == 1  # Bench Player
    assert stats["no_outcome_kept"] == 1  # Fox DNP

    r1 = panel[panel["person_id"] == 101].iloc[0]
    assert r1["line"] == 16.5
    assert r1["n_books"] == 2  # DK + BetMGM (FD skin deduped)
    expected_p1 = np.median([0.5, (6.0 / 11.0) / (6.0 / 11.0 + 0.5)])
    assert np.isclose(r1["p_panel"], expected_p1, atol=1e-10)
    assert r1["actual"] == 18.0
    assert r1["y_over"] == 1
    assert bool(r1["dnp_priced"]) is False
    assert r1["game_date"] == "2025-11-15"

    r2 = panel[panel["person_id"] == 102].iloc[0]
    assert r2["actual"] == 0.0
    assert r2["y_over"] == 0
    assert bool(r2["dnp_priced"]) is True


def _synthetic_fit_frame(n_games: int = 12, players_per_game: int = 8) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    rows = []
    for g in range(n_games):
        gid = 22300001 + g
        gdate = f"2023-11-{10 + (g % 15):02d}" if g < 6 else f"2026-02-{10 + (g % 15):02d}"
        season = "2023-24" if g < 6 else "2025-26"
        t1_pace = float(rng.uniform(96.0, 103.0))
        t1_pts = float(rng.uniform(108.0, 118.0))
        margin = float(rng.uniform(-12.0, 12.0))
        for p in range(players_per_game):
            reb36 = float(rng.uniform(3.0, 13.0))
            ast36 = float(rng.uniform(2.0, 10.0))
            exp_m = float(rng.uniform(16.0, 34.0))
            real_m = float(np.clip(exp_m + rng.normal(0.0, 4.0), 0.0, 48.0))
            reb = float(rng.poisson(max(reb36 * real_m / 36.0, 0.1)))
            ast = float(rng.poisson(max(ast36 * real_m / 36.0, 0.1)))
            rows.append(
                {
                    "game_id": gid,
                    "person_id": 1000 + p,
                    "team_id": 1610612737 + (p // 4),
                    "game_date": gdate,
                    "season": season,
                    "pos_group": ["G", "F", "C"][p % 3],
                    "reb36_mu": reb36,
                    "ast36_mu": ast36,
                    "exp_minutes": exp_m,
                    "realized_minutes": real_m,
                    "t1_pace": t1_pace,
                    "t1_pts": t1_pts,
                    "margin_mean": margin,
                    "is_starter": p < 5,
                    "absent_A": 0.1 if g % 2 == 0 else 0.0,
                    "w_competitive": 0.72,
                    "w_blowout": 0.22,
                    "w_ot": 0.06,
                    "mu_comp": exp_m,
                    "sd_comp": 5.0,
                    "mu_blow": max(exp_m - 3.0, 2.0),
                    "sd_blow": 5.5,
                    "mu_ot": min(exp_m + 4.0, 48.0),
                    "sd_ot": 6.0,
                    "p_foul": 0.05,
                    "reb": reb,
                    "ast": ast,
                    "ra": reb + ast,
                    "dnp": False,
                }
            )
    return pd.DataFrame(rows)


def test_nb_loglik_finite_and_fit_runs_on_synthetic():
    df = _synthetic_fit_frame(n_games=6, players_per_game=6)
    ll = fit.nb_mixture_loglik(df, y_col="reb", rate_col="reb36_mu", calib=1.0, r=10.0, chunk_size=10)
    assert np.isfinite(ll)
    assert ll < 0.0

    params = fit.fit_all_params(df, chunk_size=12)
    for key in ("reb", "ast", "ra_direct"):
        assert np.isfinite(params[key]["calib"]) and params[key]["calib"] > 0.0
        assert np.isfinite(params[key]["r"]) and params[key]["r"] > 0.0
        assert np.isfinite(params[key]["loglik"])


def test_predict_pmfs_sum_to_one_and_deterministic():
    df = _synthetic_fit_frame(n_games=4, players_per_game=5)
    params = {
        "reb": {"calib": 1.0, "r": 12.0},
        "ast": {"calib": 1.0, "r": 10.0},
        "ra_direct": {"calib": 1.0, "r": 11.0},
    }
    preds1 = fit.predict_pmfs(df, params, n_draws=500, chunk_rows=4)
    preds2 = fit.predict_pmfs(df, params, n_draws=500, chunk_rows=4)

    for key in ("pmf_joint", "pmf_direct", "pmf_baseline", "pmf_reb", "pmf_ast"):
        arr = preds1[key]
        assert arr.shape == (len(df), 62)
        assert arr.dtype == np.float32
        assert np.all(arr >= 0.0)
        row_sums = arr.sum(axis=1)
        assert np.allclose(row_sums, 1.0, atol=1e-4)
        assert np.array_equal(arr, preds2[key])


def test_beta_calibration_and_grade_pipeline_synthetic():
    rng = np.random.default_rng(185)
    n = 300
    p_raw = rng.uniform(0.15, 0.85, size=n)
    logit_true = 0.2 + 1.1 * np.log(p_raw) - 0.9 * np.log(1.0 - p_raw)
    prob_true = 1.0 / (1.0 + np.exp(-logit_true))
    y = (rng.random(n) < prob_true).astype(float)

    beta = grade.fit_beta_calibration(p_raw, y)
    assert np.isfinite(beta["a"]) and np.isfinite(beta["b"]) and np.isfinite(beta["c"])
    p_cal = grade.apply_beta_calibration(p_raw, beta)
    assert p_cal.shape == (n,)
    assert np.all((p_cal > 0.0) & (p_cal < 1.0))

    # Full end-to-end synthetic calibrate + grade_holdout + diagnostics + parquet roundtrip
    dev_df = _synthetic_fit_frame(n_games=6, players_per_game=6)
    dev_df["game_date"] = [f"2025-11-{10 + (i % 10):02d}" for i in range(len(dev_df))]
    ho_df = _synthetic_fit_frame(n_games=6, players_per_game=6)
    ho_df["game_id"] = ho_df["game_id"] + 100
    ho_df["game_date"] = [f"2026-02-{10 + (i % 10):02d}" for i in range(len(ho_df))]
    eval_df = pd.concat([dev_df, ho_df], ignore_index=True)

    params = {
        "reb": {"calib": 1.0, "r": 12.0},
        "ast": {"calib": 1.0, "r": 10.0},
        "ra_direct": {"calib": 1.0, "r": 11.0},
    }
    preds = fit.predict_pmfs(eval_df, params, n_draws=300, chunk_rows=16)

    with tempfile.TemporaryDirectory() as tmpdir:
        pred_path = str(Path(tmpdir) / "preds.parquet")
        run_heavy.save_predictions_parquet(eval_df, preds, pred_path)
        meta_df, loaded_pmfs = grade.load_predictions(pred_path)
        assert np.allclose(loaded_pmfs["pmf_joint"], preds["pmf_joint"], atol=1e-6)

    panel_rows = eval_df.iloc[::2][["game_id", "person_id", "game_date", "ra"]].copy()
    panel_rows["player"] = "Player"
    panel_rows["line"] = 9.5
    panel_rows["p_panel"] = 0.5
    panel_rows["n_books"] = 3
    panel_rows["actual"] = panel_rows["ra"]
    panel_rows["y_over"] = (panel_rows["actual"] > panel_rows["line"]).astype(int)
    panel_rows["dnp_priced"] = False
    panel_df = panel_rows[data_assembly.PANEL_COLUMNS].reset_index(drop=True)

    cal = grade.calibrate(panel_df, meta_df, loaded_pmfs)
    assert cal["n_dev_lined"] > 0
    ho_res = grade.grade_holdout(panel_df, meta_df, loaded_pmfs, cal)
    assert ho_res["n_holdout_lined"] > 0
    assert 0.0 <= ho_res["blend"]["w_star"] <= 1.0
    diag = grade.diagnostics(panel_df, meta_df, loaded_pmfs, cal)
    assert diag["post_trade_14d"]["status"] == "skipped"


def test_dependence_check_ast_terciles_synthetic():
    df = _synthetic_fit_frame(n_games=6, players_per_game=9)
    res = dependence_check.run_dependence_check(df)
    assert "variance_ratio_by_pos" in res
    assert "variance_ratio_by_ast_tercile" in res
    assert set(res["variance_ratio_by_ast_tercile"].keys()) == {"T1_low", "T2_mid", "T3_high"}
    assert np.isfinite(res["variance_ratio_overall"])
