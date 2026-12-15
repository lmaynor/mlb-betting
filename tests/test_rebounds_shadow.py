"""Unit tests for Stage 2 NBA Rebounds STACK+E paper shadow."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from modeling.build1.models import DesignPreprocessor, WeightedOffsetGLM, _add_open_kind_flags
from modeling.build1.rebounds_hardening import apply_side_aware_rule
from modeling.build1.rebounds_shadow import (
    PER_FIRE_COLUMNS,
    STACK_E_CONFIG,
    STACK_E_FEATURES,
    _apply_vetoes_to_fires,
    _reconstruct_glm,
    compute_forward_shadow_gate_grid,
    map_fires_to_kalshi,
    predict_with_frozen_model,
    record_veto,
    reprice_rebounds_nbinom,
    write_shadow_outputs,
)


def _synthetic_panel(n_days: int = 30, rows_per_day: int = 8, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2026-12-01", periods=n_days, freq="D").strftime("%Y-%m-%d")
    rows = []
    eid = 5000
    for d in dates:
        for j in range(rows_per_day):
            p_op = float(rng.uniform(0.42, 0.58))
            p_cl = float(np.clip(p_op + rng.normal(0.012, 0.02), 0.15, 0.85))
            p_glm = float(np.clip(p_op + (0.015 if j < 2 else 0.002), 0.15, 0.85))
            p_cal = float(np.clip(p_op + 0.001, 0.15, 0.85))
            imp_o = float(np.clip(p_op + 0.015, 0.15, 0.85))
            imp_u = float(np.clip(1.0 - p_op + 0.015, 0.15, 0.85))
            o_o = -100.0 * imp_o / (1.0 - imp_o) if imp_o >= 0.5 else 100.0 * (1.0 - imp_o) / imp_o
            o_u = -100.0 * imp_u / (1.0 - imp_u) if imp_u >= 0.5 else 100.0 * (1.0 - imp_u) / imp_u
            dec_o = 1.0 / imp_o
            dec_u = 1.0 / imp_u
            y = float(rng.random() < p_cl)
            op_ts = pd.Timestamp(f"{d}T16:00:00Z")
            rows.append(
                {
                    "date": d,
                    "g_date": d,
                    "event_id": eid + j,
                    "game_id": 9000 + eid + j,
                    "bp_player_id": 100 + j,
                    "native_id": 2000 + j,
                    "open_line": 6.5,
                    "close_modal_line": 6.5,
                    "is_same_line": True,
                    "line_move": 0.0,
                    "n_close_parent_books": 6,
                    "n_close_at_open": 6,
                    "open_book_id": 12,
                    "open_parent_book_id": 12,
                    "open_parent_book_name": "FanDuel",
                    "open_source_kind": "book",
                    "open_upd_utc": op_ts,
                    "open_over_odds": o_o,
                    "open_under_odds": o_u,
                    "dec_open_over": dec_o,
                    "dec_open_under": dec_u,
                    "imp_open_over": imp_o,
                    "imp_open_under": imp_u,
                    "p_open": p_op,
                    "p_open_ctrl": p_op,
                    "p_calib": p_cal,
                    "p_glm": p_glm,
                    "p_close_target": p_cl,
                    "p_close_modal": p_cl,
                    "p_close_at_open": p_cl,
                    "med_close_over_at_open": -120.0,
                    "med_close_under_at_open": 100.0,
                    "y_open": y,
                    "inj_covered": 1.0,
                    "inj_asof_utc": op_ts - pd.Timedelta(hours=1),
                    "inj_min_asof_utc": op_ts - pd.Timedelta(hours=18),
                    "has_form": 1.0,
                    "prior_boxscore_end_utc": op_ts - pd.Timedelta(hours=18),
                    "open_peer_max_upd_utc": op_ts - pd.Timedelta(minutes=5),
                    "bet_over": True,
                    "injury_veto": False,
                }
            )
        eid += 20
    return pd.DataFrame(rows)


def test_frozen_glm_serialization_roundtrip() -> None:
    rng = np.random.default_rng(12)
    n = 120
    df = pd.DataFrame({c: rng.normal(0.0, 1.0, size=n) for c in STACK_E_FEATURES})
    df["p_open"] = np.clip(0.5 + 0.05 * df["z_open"], 0.1, 0.9)
    df["z_open"] = np.log(df["p_open"] / (1.0 - df["p_open"]))
    df["open_source_kind"] = np.where(np.arange(n) % 5 == 0, "dfs", "book")
    df["open_parent_book_id"] = np.where(np.arange(n) % 2 == 0, 12, 19)
    df = _add_open_kind_flags(df)

    prep = DesignPreprocessor.fit(df, STACK_E_FEATURES)
    prep.book_ids = [12, 19]
    X, is_bk = prep.transform_glm(df)
    pen = np.where(is_bk, 100.0, 30.0)
    y = np.clip(df["p_open"].to_numpy() + rng.normal(0.0, 0.03, size=n), 0.01, 0.99)
    off = df["z_open"].to_numpy()
    w = np.ones(n)

    mdl = WeightedOffsetGLM(pen).fit(X, y, off, w)
    cal = WeightedOffsetGLM(np.array([1.0])).fit(df[["z_open"]].to_numpy(), y, off, w)

    art = {
        "feature_cols": prep.feature_cols,
        "medians": prep.medians,
        "book_ids": prep.book_ids,
        "glm": {
            "w": mdl.w.tolist(),
            "mu": mdl.mu.tolist(),
            "sd": mdl.sd.tolist(),
            "pen": mdl.pen.tolist(),
        },
        "calib": {
            "w": cal.w.tolist(),
            "mu": cal.mu.tolist(),
            "sd": cal.sd.tolist(),
            "pen": cal.pen.tolist(),
        },
    }
    p_glm_rt, p_cal_rt = predict_with_frozen_model(df, art)
    assert np.allclose(p_glm_rt, mdl.predict(X, off), atol=1e-12)
    assert np.allclose(p_cal_rt, cal.predict(df[["z_open"]].to_numpy(), off), atol=1e-12)
    assert _reconstruct_glm(art["glm"]).w is not None


def test_reprice_nbinom_identity_and_monotonicity() -> None:
    phi_tbl = {"log_mu": [0.5, 1.5, 2.2], "phi": [2.0, 1.5, 1.45]}
    p_exact = reprice_rebounds_nbinom(6.5, 0.54, 6.5, phi_tbl)
    assert p_exact == pytest.approx(0.54, abs=1e-9)

    p_lower_strike = reprice_rebounds_nbinom(6.5, 0.54, 5.5, phi_tbl)
    p_higher_strike = reprice_rebounds_nbinom(6.5, 0.54, 7.5, phi_tbl)
    assert 0.0 < p_higher_strike < 0.54 < p_lower_strike < 1.0


def test_kalshi_mapping_nearest_strike_and_unmapped() -> None:
    class _StubKalshi:
        def get_event_markets(self, event_ticker: str) -> list[dict]:
            if event_ticker == "KXNBAREB-26NOV27MIANYK":
                return [
                    {
                        "ticker": "KXNBAREB-26NOV27MIANYK-NYKJHART3-6",
                        "title": "Josh Hart: 6+ rebounds",
                        "floor_strike": 5.5,
                        "open_time": "2026-11-27T16:00:00Z",
                        "close_time": "2026-11-28T02:00:00Z",
                        "result": "yes",
                    },
                    {
                        "ticker": "KXNBAREB-26NOV27MIANYK-NYKJHART3-8",
                        "title": "Josh Hart: 8+ rebounds",
                        "floor_strike": 7.5,
                        "open_time": "2026-11-27T16:00:00Z",
                        "close_time": "2026-11-28T02:00:00Z",
                        "result": "no",
                    },
                ]
            return []

        def get_candlesticks(self, ticker: str, start_ts: int, end_ts: int, period_interval: int = 1) -> list[dict]:
            return []

    fires = pd.DataFrame(
        [
            {
                "fire_id": "2026-11-27:1:10:over",
                "date": "2026-11-27",
                "g_date": "2026-11-27",
                "away": "MIA",
                "home": "NYK",
                "player": "Josh Hart",
                "open_line": 7.5,
                "side": "over",
                "open_upd_utc": "2026-11-27T17:00:00Z",
                "p_glm": 0.55,
                "p_close_target": 0.56,
                "is_dnp": False,
                "grade_status": "graded",
            },
            {
                "fire_id": "2026-11-27:1:11:over",
                "date": "2026-11-27",
                "g_date": "2026-11-27",
                "away": "MIA",
                "home": "NYK",
                "player": "Unknown Bench Player",
                "open_line": 3.5,
                "side": "over",
                "open_upd_utc": "2026-11-27T17:00:00Z",
                "p_glm": 0.55,
                "p_close_target": 0.56,
                "is_dnp": False,
                "grade_status": "graded",
            },
        ]
    )
    for c in PER_FIRE_COLUMNS:
        if c not in fires.columns:
            fires[c] = np.nan

    # Provide a forward-capture snapshot for Josh Hart 8+
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        fwd_dir = Path(tmp) / "kalshi-singles-study"
        fwd_dir.mkdir(parents=True)
        snap = {
            "ticker": "KXNBAREB-26NOV27MIANYK-NYKJHART3-8",
            "ts_utc": "2026-11-27T16:59:00Z",
            "yes_bid_dollars": "0.4900",
            "yes_ask_dollars": "0.5100",
        }
        (fwd_dir / "capture.jsonl").write_text(json.dumps(snap) + "\n", encoding="utf-8")

        phi_tbl = {"log_mu": [1.0, 2.0], "phi": [1.5, 1.5]}
        mapped = map_fires_to_kalshi(fires, phi_table=phi_tbl, forward_capture_dir=fwd_dir, client=_StubKalshi())

    assert bool(mapped.loc[0, "kalshi_mapped"]) is True
    assert mapped.loc[0, "kalshi_ticker"] == "KXNBAREB-26NOV27MIANYK-NYKJHART3-8"
    assert mapped.loc[0, "kalshi_strike"] == pytest.approx(7.5)
    assert mapped.loc[0, "kalshi_yes_ask"] == pytest.approx(0.51)
    assert mapped.loc[0, "kalshi_p_repriced"] == pytest.approx(0.55, abs=1e-6)
    assert mapped.loc[0, "kalshi_grade_status"] == "graded"
    assert bool(mapped.loc[0, "kalshi_won"]) is False

    assert bool(mapped.loc[1, "kalshi_mapped"]) is False
    assert mapped.loc[1, "kalshi_unmapped_reason"] == "no_kalshi_player_market"
    assert mapped.loc[1, "kalshi_grade_status"] == "unmapped"


def test_veto_marks_void_not_deleted_and_smoke_isolated(tmp_path: Path) -> None:
    panel = _synthetic_panel(n_days=28, rows_per_day=8)
    fires = pd.DataFrame(
        [
            {
                "fire_id": "2026-12-01:5000:100:over",
                "date": "2026-12-01",
                "g_date": "2026-12-01",
                "is_smoke": True,
                "event_id": 5000,
                "game_id": 14000,
                "away": "MIA",
                "home": "NYK",
                "player": "Test Player",
                "open_line": 6.5,
                "side": "over",
                "taken_odds": -105.0,
                "open_book_name": "FanDuel",
                "edge_pp": 1.5,
                "ev_at_close_pct": 3.0,
                "actual_rebounds": 8.0,
                "post_open_inj_flag": True,
                "post_open_inj_detail": "own:Probable->Out",
                "injury_veto": False,
                "injury_veto_reason": "",
                "grade_status": "graded",
                "kalshi_mapped": False,
                "kalshi_unmapped_reason": "no_kalshi_event",
            }
        ]
    )
    for c in PER_FIRE_COLUMNS:
        if c not in fires.columns:
            fires[c] = np.nan
    fires = fires[PER_FIRE_COLUMNS]

    smoke_root = tmp_path / "smoke"
    record_veto(smoke_root, "2026-12-01:5000:100:over", "late_out_report")
    vetoed = _apply_vetoes_to_fires(fires, {"2026-12-01:5000:100:over": "late_out_report"})
    assert len(vetoed) == 1
    assert vetoed.loc[0, "grade_status"] == "void_injury_veto"
    assert bool(vetoed.loc[0, "injury_veto"]) is True

    # Write smoke output and verify main shadow_dir has zero files
    out = write_shadow_outputs(
        {
            "date": "2026-12-01",
            "is_smoke": True,
            "n_eval_rows": len(panel),
            "fires_df": vetoed,
            "eval_panel_df": panel,
            "run_root": str(smoke_root),
        },
        shadow_dir=tmp_path,
    )
    assert Path(out["per_fire_csv"]).exists()
    assert not (tmp_path / "shadow_daily_log.csv").exists()
    assert "[SMOKE TEST]" in out["summary_text"]

    # Cumulative gate grid runs cleanly and excludes vetoed fire
    grid = compute_forward_shadow_gate_grid(panel, vetoed)
    assert grid["benchmark_standard"] == "RUL-20261128_forward_shadow"
    assert grid["fire_counts"]["vetoed"] == 1
    assert "layer_4_primary_economic_clv" in grid["forward_shadow_gate_grid"]
    assert STACK_E_CONFIG["over_thr"] == 0.0075
    assert STACK_E_CONFIG["under_thr"] == 0.0200


def test_change_e_asymmetric_thresholds_and_ceiling() -> None:
    df = pd.DataFrame(
        {
            "p_glm": [0.5080, 0.5070, 0.4790, 0.4810, 0.5900],
            "imp_open_over": [0.5000, 0.5000, 0.5200, 0.5200, 0.5000],
            "imp_open_under": [0.5200, 0.5200, 0.5000, 0.5000, 0.5200],
        }
    )
    fire, bet_over = apply_side_aware_rule(
        df,
        "p_glm",
        over_thr=float(STACK_E_CONFIG["over_thr"]),
        under_thr=float(STACK_E_CONFIG["under_thr"]),
        max_edge=float(STACK_E_CONFIG["max_edge"]),
    )
    # Row 0: over +0.80pp >= 0.75pp -> fire over
    # Row 1: over +0.70pp < 0.75pp -> no fire
    # Row 2: under +2.10pp >= 2.00pp -> fire under
    # Row 3: under +1.90pp < 2.00pp -> no fire
    # Row 4: over +9.00pp > 8.00pp ceiling -> no fire
    assert list(fire) == [True, False, True, False, False]
    assert list(bet_over) == [True, True, False, False, True]


# --- Crosswalk rematch regression (shadow Nov 28, 2026 defect) ---
#
# Defect: an extension run before a slate's boxscores existed wrote the day's
# events into game_matches state with game_id = NaN. extend_nba_crosswalk then
# treated those event_ids as "known" forever, so the scoring run's inner merge
# on matched games silently dropped the whole panel and the day banked as
# "0 fires" (an empty panel, not a no-edge day). These tests reproduce that
# timeline and prove rows missing a game_id are rematched once boxscores land.

from modeling.build1.sweep_crosswalks import extend_nba_crosswalk

_GID_OLD = 401809999   # 2026-11-27 BOS @ MIA, matched long ago
_GID_NEW = 401810001   # 2026-11-28 ORL @ WAS, the pre-registered event


def _xw_assets(with_new_game: bool) -> dict[str, pd.DataFrame]:
    rows = [
        # Older game (already matched in state): one player per side.
        dict(game_id=_GID_OLD, game_date="2026-11-27", season_type=2, athlete_id=111,
             athlete_display_name="Jayson Tatum", team_abbreviation="BOS", home_away="away"),
        dict(game_id=_GID_OLD, game_date="2026-11-27", season_type=2, athlete_id=222,
             athlete_display_name="Bam Adebayo", team_abbreviation="MIA", home_away="home"),
    ]
    if with_new_game:
        rows += [
            dict(game_id=_GID_NEW, game_date="2026-11-28", season_type=2, athlete_id=12345,
                 athlete_display_name="Goga Bitadze", team_abbreviation="ORL", home_away="away"),
            dict(game_id=_GID_NEW, game_date="2026-11-28", season_type=2, athlete_id=22222,
                 athlete_display_name="Alex Sarr", team_abbreviation="WAS", home_away="home"),
        ]
    pb = pd.DataFrame(rows)
    xw = pd.DataFrame({"espn_id": [111, 222, 12345, 22222],
                       "full_name": ["Jayson Tatum", "Bam Adebayo", "Goga Bitadze", "Alex Sarr"]})
    return {"player_boxscores": pb, "players_xwalk": xw}


def _xw_bp_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            dict(event_id=28100, date="2026-11-27", away="BOS", home="MIA", player_id=9001, player="Jayson Tatum"),
            dict(event_id=28169, date="2026-11-28", away="ORL", home="WAS", player_id=4473, player="Goga Bitadze"),
        ]
    )


def _gm_row(event_id: int, bp_date: str, away: str, home: str, game_id, g_date, offset) -> dict:
    return dict(event_id=event_id, bp_date=bp_date, away_c=away, home_c=home,
                game_id=game_id, g_date=g_date, match_offset_days=offset)


def test_extend_nba_crosswalk_rematches_rows_missing_game_id() -> None:
    """A state row with game_id NaN must be rematched, not treated as known."""
    existing_gm = pd.DataFrame(
        [
            _gm_row(28100, "2026-11-27", "BOS", "MIA", _GID_OLD, "2026-11-27", 0.0),
            _gm_row(28169, "2026-11-28", "ORL", "WAS", np.nan, np.nan, np.nan),
        ]
    )
    _, gm = extend_nba_crosswalk(_xw_bp_df(), _xw_assets(with_new_game=True),
                                 existing_xw=None, existing_gm=existing_gm)
    by_event = gm.drop_duplicates("event_id").set_index("event_id")
    # The pre-registered event is repaired now that its boxscore exists.
    assert int(by_event.loc[28169, "game_id"]) == _GID_NEW
    assert str(by_event.loc[28169, "g_date"])[:10] == "2026-11-28"
    # The genuinely matched row is preserved untouched (never rematched).
    assert int(by_event.loc[28100, "game_id"]) == _GID_OLD
    # Idempotent: a second extension over the repaired state changes nothing.
    _, gm2 = extend_nba_crosswalk(_xw_bp_df(), _xw_assets(with_new_game=True),
                                  existing_xw=None, existing_gm=gm)
    pd.testing.assert_frame_equal(
        gm.drop_duplicates("event_id").sort_values("event_id").reset_index(drop=True),
        gm2.drop_duplicates("event_id").sort_values("event_id").reset_index(drop=True),
    )


def test_extend_nba_crosswalk_repairs_preregistered_event_after_boxscores_land() -> None:
    """Full Nov 28 timeline: early run writes the miss; scoring run must repair it."""
    bp = _xw_bp_df()
    # Run 1 (before tip): the new game's boxscores do not exist yet -> miss recorded.
    _, gm_early = extend_nba_crosswalk(bp, _xw_assets(with_new_game=False),
                                       existing_xw=None, existing_gm=None)
    early = gm_early.drop_duplicates("event_id").set_index("event_id")
    assert pd.isna(early.loc[28169, "game_id"])
    assert int(early.loc[28100, "game_id"]) == _GID_OLD
    # Run 2 (scoring morning): boxscores have landed -> the miss is repaired.
    _, gm_scored = extend_nba_crosswalk(bp, _xw_assets(with_new_game=True),
                                        existing_xw=None, existing_gm=gm_early)
    scored = gm_scored.drop_duplicates("event_id").set_index("event_id")
    assert int(scored.loc[28169, "game_id"]) == _GID_NEW
