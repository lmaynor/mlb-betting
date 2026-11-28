"""Offline unit tests for Modeling Build 1 Phase 1 pipeline (Deliverable 7)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from modeling.build1.audits import (
    audit_a1_intraday_leakage,
    audit_a2_calib_control,
    audit_a4_points_slope,
    audit_a5_rebounds_ece,
)
from modeling.build1.book_dedup import apply_parent_book_map, build_parent_book_table
from modeling.build1.crosswalks import build_nhl_crosswalk, measure_main_line_coverage
from modeling.build1.datasets import assemble_family_dataset, build_open_close_panels
from modeling.build1.library_io import ExcludedSeriesError, clean_bettingpros_frame, load_series
from modeling.build1.models import (
    DesignPreprocessor,
    WeightedOffsetGLM,
    assert_strictly_chronological,
    build_fold2_export_frame,
    evaluate_family_verdict,
    grade_bet_rule,
    run_future_garble_test,
)
from modeling.build1.schema_audit import audit_series_schema


def test_excluded_series_and_team_drop(tmp_path: Path) -> None:
    manifest = {
        "bucket": "test-bucket",
        "series": [
            {
                "id": "nfl/games/shutout",
                "sport": "NFL",
                "family": "games",
                "status": "EXCLUDED",
                "reason": "always empty",
                "date_start": "2021-09-01",
                "date_end": "2026-11-26",
                "sources": [],
            }
        ],
    }
    mpath = tmp_path / "manifest.json"
    mpath.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ExcludedSeriesError):
        load_series("nfl/games/shutout", manifest_file=mpath, cache_dir=tmp_path)

    raw = pd.DataFrame({
        "date": ["2025-11-01", "2025-11-01", "2025-11-01"],
        "team": ["LAL", "BOS", "NYK"],
        "odds": [-10_000_000, -50_000, -110],
    })
    cleaned = clean_bettingpros_frame(raw)
    assert "team" not in cleaned.columns
    assert list(cleaned["odds"]) == [-50_000, -110]


def test_parent_book_dedup_collapses_skins() -> None:
    rows = []
    for i in range(150):
        ev = 1000 + i
        for side, line, odds_a, odds_b, odds_c in [
            ("over", 20.5, -115, -115, -105),
            ("under", 20.5, -115, -115, -125),
        ]:
            # Books 19 and 27 identical 100% -> collapse
            rows.append({"date": "2025-11-10", "market": "points", "event_id": ev, "player_id": 10, "side": side,
                         "line": line, "odds": odds_a, "book_id": 19, "book": "BetMGM", "book_kind": "book", "is_open": False})
            rows.append({"date": "2025-11-10", "market": "points", "event_id": ev, "player_id": 10, "side": side,
                         "line": line, "odds": odds_b, "book_id": 27, "book": "PartyCasino", "book_kind": "book", "is_open": False})
            # Book 10 independent (odds always differ)
            rows.append({"date": "2025-11-10", "market": "points", "event_id": ev, "player_id": 10, "side": side,
                         "line": line, "odds": odds_c + (i % 7), "book_id": 10, "book": "FanDuel", "book_kind": "book", "is_open": False})
            # Kalshi non-reference
            rows.append({"date": "2025-11-10", "market": "points", "event_id": ev, "player_id": 10, "side": side,
                         "line": line, "odds": -110, "book_id": 68, "book": "Kalshi", "book_kind": "exchange", "is_open": False})
    df = pd.DataFrame(rows)
    dedup, pairs = build_parent_book_table([df], threshold=0.90, min_shared=50)
    m = dedup.set_index("book_id")
    assert m.loc[19, "parent_book_id"] == m.loc[27, "parent_book_id"]
    assert m.loc[10, "parent_book_id"] != m.loc[19, "parent_book_id"]
    assert bool(m.loc[68, "is_reference_book"]) is False
    assert pairs["collapsed"].sum() == 1


def test_crosswalk_fail_closed_and_pushes_and_grace() -> None:
    # Build synthetic NHL panel + NHL masters with:
    # - 1 clean player (Connor McDavid)
    # - 1 ambiguous namesake (Elias Pettersson -> two different native ids)
    # - 1 push row (actual == 3.0 == open_line)
    # - 1 late close row (>5m after scheduled)
    # - 1 broken hold (>12%)
    bp_rows = []
    for idx, (ev, dt, pid, pname, line, o_odds, u_odds, upd_min) in enumerate([
        (1, "2025-11-01", 101, "Connor McDavid", 2.5, -110, -110, -2),
        (2, "2025-11-02", 101, "Connor McDavid", 3.0, -110, -110, 1),   # exact push if sog=3
        (3, "2025-11-03", 102, "Elias Pettersson", 2.5, -110, -110, 0),
        (4, "2025-11-04", 102, "Elias Pettersson", 2.5, -110, -110, 0),
    ]):
        sched = f"{dt}T23:00:00Z"
        upd_op = f"{dt}T12:00:00Z"
        upd_cl = pd.Timestamp(sched) + pd.Timedelta(minutes=upd_min)
        # Open row
        for side, odds in [("over", o_odds), ("under", u_odds)]:
            bp_rows.append({
                "date": dt, "market": "shots", "event_id": ev, "scheduled": sched, "season_type": "REG",
                "away": "EDM", "home": "CGY", "player_id": pid, "player": pname,
                "line": line, "side": side, "book_id": 12, "book": "DraftKings", "book_kind": "open",
                "odds": odds, "is_main": pd.NA, "is_best": pd.NA, "is_open": True, "updated": upd_op,
            })
        # 4 reference close books (distinct prices) + 1 broken-hold book
        for bid, bname, bo, bu in [
            (10, "FanDuel", -115, -105),
            (12, "DraftKings", -112, -108),
            (13, "Caesars", -120, 100),
            (19, "BetMGM", -108, -112),
        ]:
            for side, odds in [("over", bo), ("under", bu)]:
                bp_rows.append({
                    "date": dt, "market": "shots", "event_id": ev, "scheduled": sched, "season_type": "REG",
                    "away": "EDM", "home": "CGY", "player_id": pid, "player": pname,
                    "line": line, "side": side, "book_id": bid, "book": bname, "book_kind": "book",
                    "odds": odds, "is_main": True, "is_best": False, "is_open": False, "updated": upd_cl.isoformat(),
                })
        # Broken hold book (>12%): -200 / -200 => 0.667+0.667-1 = 33%
        for side in ("over", "under"):
            bp_rows.append({
                "date": dt, "market": "shots", "event_id": ev, "scheduled": sched, "season_type": "REG",
                "away": "EDM", "home": "CGY", "player_id": pid, "player": pname,
                "line": line, "side": side, "book_id": 39, "book": "Fliff", "book_kind": "book",
                "odds": -200, "is_main": True, "is_best": False, "is_open": False, "updated": upd_cl.isoformat(),
            })

    bp_df = pd.DataFrame(bp_rows)
    sa = audit_series_schema(bp_df, "nhl/props/shots")
    assert sa["is_open_equals_book_kind_open"] is True
    assert sa["open_books_per_player_dist"] == {1: 4}

    dedup, _ = build_parent_book_table([bp_df], min_shared=1)
    games = pd.DataFrame([
        {"game_id": 2025020001, "game_type": 2, "date": "2025-11-01", "away_abbr": "EDM", "home_abbr": "CGY"},
        {"game_id": 2025020002, "game_type": 2, "date": "2025-11-02", "away_abbr": "EDM", "home_abbr": "CGY"},
        {"game_id": 2025020003, "game_type": 2, "date": "2025-11-03", "away_abbr": "EDM", "home_abbr": "CGY"},
        {"game_id": 2025020004, "game_type": 2, "date": "2025-11-04", "away_abbr": "EDM", "home_abbr": "CGY"},
    ])
    skaters = pd.DataFrame([
        {"game_id": 2025020001, "player_id": 8478402, "name": "Connor McDavid", "team_abbr": "EDM"},
        {"game_id": 2025020002, "player_id": 8478402, "name": "Connor McDavid", "team_abbr": "EDM"},
        {"game_id": 2025020003, "player_id": 8480012, "name": "Elias Pettersson", "team_abbr": "EDM"},
        {"game_id": 2025020004, "player_id": 8483678, "name": "Elias Pettersson", "team_abbr": "CGY"},
    ])
    goalies = pd.DataFrame(columns=["game_id", "player_id", "name", "team_abbr"])
    players = pd.DataFrame(columns=["player_id", "full_name"])
    nhl_assets = {"games": games, "skaters": skaters, "goalies": goalies, "players": players}
    xw, gm = build_nhl_crosswalk([bp_df], nhl_assets)
    assert xw.set_index("bp_player_id").loc[101, "status"] == "ok"
    assert xw.set_index("bp_player_id").loc[102, "status"] == "ambiguous_bp_split"

    cov = measure_main_line_coverage(
        bp_df, "nhl/props/shots", gm, xw, "nhl_player_id",
        played_keys={(2025020001, 8478402), (2025020002, 8478402)},
        all_box_keys={(2025020001, 8478402), (2025020002, 8478402)},
    )
    assert cov["passes_bar"] is False  # 50% < 95%
    with pytest.raises(RuntimeError, match="FAIL_CLOSED"):
        assemble_family_dataset("nhl/props/shots", dedup, xw, gm, cov)

    panel, counts = build_open_close_panels(bp_df, dedup)
    assert counts["dropped_close_broken_hold"] > 0
    assert (panel["n_close_parent_books"] == 4).all()


def test_chronological_guard_and_future_garble_and_bars(tmp_path: Path) -> None:
    tr = pd.DataFrame({"date": ["2025-11-10"]})
    ev = pd.DataFrame({"date": ["2025-11-10"]})
    with pytest.raises(AssertionError):
        assert_strictly_chronological(tr, ev, "test")

    # Synthetic NHL dataset spanning 2024-11..2026-03 for future-garble test
    rng = np.random.default_rng(7)
    dates_tr = pd.date_range("2024-10-15", "2025-03-01", freq="3D").strftime("%Y-%m-%d").tolist()
    dates_te = pd.date_range("2025-10-15", "2026-03-15", freq="3D").strftime("%Y-%m-%d").tolist()
    all_dates = dates_tr + dates_te

    games = pd.DataFrame([
        {
            "game_id": 2024020000 + i, "game_type": 2, "date": d, "away_abbr": "EDM", "home_abbr": "CGY",
            "away_sog": float(30 + (i % 5)), "home_sog": float(28 + (i % 4)), "away_score": 3, "home_score": 2,
        }
        for i, d in enumerate(all_dates)
    ])
    sk_rows = []
    gl_rows = []
    as_rows = []
    panel_rows = []
    for i, d in enumerate(all_dates):
        gid = 2024020000 + i
        for pid in range(8470001, 8470021):
            sog_v = float(rng.poisson(3.0))
            sk_rows.append({
                "game_id": gid, "player_id": pid, "name": f"Player {pid}", "team_abbr": "EDM",
                "is_home": False, "played": True, "toi_sec": 1100.0 + (pid % 5) * 60.0, "sog": sog_v, "goals": 0, "assists": 1,
            })
            as_rows.append({"game_id": gid, "player_id": pid, "primary_assists": 1, "secondary_assists": 0})
            if pid <= 8470012:
                p_op = 0.50 + 0.04 * (pid % 3 - 1)
                panel_rows.append({
                    "row_id": f"nhl/props/shots:{gid}:{pid}",
                    "event_id": gid, "game_id": gid, "native_id": pid, "bp_player_id": pid,
                    "date": d, "g_date": d, "open_line": 2.5, "close_modal_line": 2.5, "line_move": 0.0,
                    "is_same_line": True, "p_open": p_op, "z_open": float(np.log(p_op / (1 - p_op))),
                    "open_hold": 0.04, "open_lead_hours": 10.0, "open_source_kind": "book",
                    "open_parent_book_id": 12, "n_close_parent_books": 6, "n_close_at_open": 6,
                    "p_close_modal": np.clip(p_op + 0.015 * (sog_v > 2.5), 0.1, 0.9),
                    "p_close_at_open": np.clip(p_op + 0.015 * (sog_v > 2.5), 0.1, 0.9),
                    "close_disp": 0.02, "passes_train_depth": True, "passes_eval_depth": True,
                    "is_thin_3book_era": False, "y_open": float(sog_v > 2.5),
                    "open_over_odds": -110.0, "open_under_odds": -110.0,
                    "dec_open_over": 1.909, "dec_open_under": 1.909,
                    "imp_open_over": 0.5238, "imp_open_under": 0.5238,
                    "med_close_over_at_open": -115.0, "med_close_under_at_open": -105.0,
                })
        gl_rows.append({
            "game_id": gid, "player_id": 8479999, "team_abbr": "CGY", "toi_sec": 3600.0,
            "shots_against": 30.0, "goals_against": 3.0, "saves": 27.0, "starter": True,
        })

    nhl_assets = {
        "games": games,
        "skaters": pd.DataFrame(sk_rows),
        "goalies": pd.DataFrame(gl_rows),
        "assist_split": pd.DataFrame(as_rows),
    }
    res = run_future_garble_test(
        "nhl/props/shots",
        pd.DataFrame(panel_rows),
        nhl_assets,
        tmp_path,
        cutoff_date="2026-01-15",
        fit_end_date="2025-07-31",
        val_start_date="2025-01-01",
        grade_start_date="2025-08-01",
        grade_end_date="2026-07-31",
    )
    assert res["leak"] is False
    assert res["power_ok"] is True

    # Test verdict bars: kill condition when z_vs_calib < 1.0 or slope out of band
    f2_glm = {
        "n": 3000, "G": 80,
        "gain_vs_open": {"mean": 0.0020, "z": 2.5},
        "gain_vs_calib": {"mean": 0.0001, "z": 0.5},
        "cal_vs_outcome": {"slope": 0.95, "ece": 0.010},
    }
    f2_lgb = {
        "n": 3000, "G": 80,
        "gain_vs_glm": {"mean": 0.0002, "z": 0.8},
        "cal_vs_outcome": {"slope": 0.95, "ece": 0.010},
    }
    bet1 = {"n_bets": 100, "fire_rate_per_week": 6.0, "mean_ev_at_close_pct": {"mean": 1.2, "ci_lo": 0.2}}
    f3 = {"n": 250, "G": 9}
    v = evaluate_family_verdict(f2_glm, f2_lgb, bet1, f3)
    assert v["shipped_model"] == "p_glm"
    assert v["verdict"] == "KILLED"
    assert any("z_vs_calib_lt_1.0" in r for r in v["kill_reasons"])

    exp = build_fold2_export_frame(pd.DataFrame([{
        "event_id": 1, "bp_player_id": 10, "date": "2025-11-01",
        "imp_open_over": 0.5238, "imp_open_under": 0.5238,
        "dec_open_over": 1.909, "dec_open_under": 1.909,
        "open_over_odds": -110.0, "open_under_odds": -110.0,
        "p_glm": 0.55, "p_calib": 0.51, "p_close_target": 0.54, "y_open": 1.0,
    }]))
    assert exp.loc[0, "side"] == "over"
    assert bool(exp.loc[0, "fired_glm_1pp"]) is True
    assert bool(exp.loc[0, "fired_calib_1pp"]) is False
    assert exp.loc[0, "outcome_taken"] == 1.0


def test_audits_detect_intraday_leakage_and_benchmark_ece() -> None:
    rng = np.random.default_rng(11)
    n = 120
    dates = [f"2025-11-{(i % 20) + 1:02d}" for i in range(n)]
    p_op = np.full(n, 0.50)
    p_cl = np.clip(0.50 + rng.normal(0.0, 0.01, n), 0.48, 0.52)
    p_glm = p_cl.copy()
    p_glm[0] = 0.60  # fires over (>0.5238 + 0.01)
    p_glm[1] = 0.60  # fires over
    p_cal = np.full(n, 0.50)
    y = (rng.uniform(size=n) < p_cl).astype(float)
    open_ts = pd.Timestamp("2025-11-01T15:00:00Z")
    inj_ts = [open_ts + pd.Timedelta(hours=4) if i == 0 else open_ts - pd.Timedelta(hours=1) for i in range(n)]
    pb_ts = [open_ts - pd.Timedelta(hours=24) for _ in range(n)]

    df = build_fold2_export_frame(pd.DataFrame({
        "event_id": np.arange(n),
        "bp_player_id": np.arange(n),
        "date": dates,
        "open_upd_utc": [open_ts] * n,
        "inj_asof_utc": inj_ts,
        "prior_boxscore_tip_utc": pb_ts,
        "inj_covered": np.ones(n),
        "has_form": np.ones(n),
        "imp_open_over": np.full(n, 0.5238),
        "imp_open_under": np.full(n, 0.5238),
        "dec_open_over": np.full(n, 1.909),
        "dec_open_under": np.full(n, 1.909),
        "open_over_odds": np.full(n, -110.0),
        "open_under_odds": np.full(n, -110.0),
        "med_close_over_at_open": np.full(n, -110.0),
        "med_close_under_at_open": np.full(n, -110.0),
        "is_same_line": np.ones(n, dtype=bool),
        "p_open": p_op,
        "p_open_ctrl": p_op,
        "p_calib": p_cal,
        "p_glm": p_glm,
        "p_close_target": p_cl,
        "y_open": y,
    }))
    a1 = audit_a1_intraday_leakage(df)
    assert a1["fired_1pp"]["n_total"] == 2
    assert a1["fired_1pp"]["n_inj_leaked"] == 1
    assert a1["fired_1pp"]["n_inj_clean"] == 1
    assert a1["fired_1pp"]["dropped_inj_violators"]["n_bets"] == 1

    a2 = audit_a2_calib_control(df)
    assert a2["threshold_1pp"]["p_glm"]["n_bets"] == 2
    assert a2["threshold_1pp"]["p_calib"]["n_bets"] == 0

    a4 = audit_a4_points_slope(df)
    assert a4["outcome_slope_p_glm"]["n"] == n
    a5 = audit_a5_rebounds_ece(df)
    assert a5["passes_excess_ece_le_0_005"] is True
