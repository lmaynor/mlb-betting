"""Unit tests for the generalized 152-series sweep panels, crosswalks, game outcomes, and as-of rules."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from modeling.build1.book_dedup import build_parent_book_table
from modeling.build1.datasets import assert_open_asof_discipline
from modeling.build1.models import grade_bet_rule
from modeling.build1.sweep_games import _build_team_pit_features, _compute_game_outcome_values
from modeling.build1.sweep_nfl import _build_nfl_outcome_and_features, build_nfl_crosswalk
from modeling.build1.sweep_panels import build_generic_open_close_panels, infer_market_kind


def _make_dedup_fixture() -> pd.DataFrame:
    rows = []
    for i in range(6):
        for side, o1, o2 in [("over", -110, -112), ("under", -110, -108)]:
            for bid, name in [(10, "FanDuel"), (12, "DraftKings"), (13, "Caesars"), (19, "BetMGM")]:
                rows.append({
                    "date": "2025-11-10", "market": "total", "event_id": 100 + i, "player_id": 0,
                    "side": side, "line": 220.5, "odds": o1 if bid in (10, 12) else o2 + bid,
                    "book_id": bid, "book": name, "book_kind": "book", "is_open": False,
                })
    dedup, _ = build_parent_book_table([pd.DataFrame(rows)], min_shared=100)
    return dedup


def test_infer_market_kind_and_spread_sign_canonicalization() -> None:
    dedup = _make_dedup_fixture()
    # 1. Novelty multi-way player sides
    nov = pd.DataFrame({"side": [f"player_{i}" for i in range(15)], "line": [1.0] * 15})
    res_nov = infer_market_kind("nba/props/first-basket", nov)
    assert res_nov["compatible"] is False
    assert "novelty structure" in res_nov["reason"]

    # 2. Spread sign canonicalization: home -3.5 and away +3.5 pair on open_line = +3.5
    rows = []
    sched = "2025-11-10T23:00:00Z"
    upd_op = "2025-11-10T12:00:00Z"
    upd_cl = "2025-11-10T22:55:00Z"
    for side, line, odds in [("home", -3.5, -110), ("away", 3.5, -110)]:
        rows.append({
            "date": "2025-11-10", "market": "spread", "event_id": 500, "scheduled": sched, "season_type": "REG",
            "away": "BOS", "home": "NYK", "side": side, "line": line, "book_id": 10, "book": "FanDuel",
            "book_kind": "open", "odds": odds, "is_main": pd.NA, "is_open": True, "updated": upd_op,
        })
    for bid, bname, h_line, h_odds, a_odds in [
        (10, "FanDuel", -4.5, -110, -110),
        (12, "DraftKings", -4.5, -112, -108),
        (13, "Caesars", -4.5, -108, -112),
        (19, "BetMGM", -4.5, -115, -105),
    ]:
        for side, line, odds in [("home", h_line, h_odds), ("away", -h_line, a_odds)]:
            rows.append({
                "date": "2025-11-10", "market": "spread", "event_id": 500, "scheduled": sched, "season_type": "REG",
                "away": "BOS", "home": "NYK", "side": side, "line": line, "book_id": bid, "book": bname,
                "book_kind": "book", "odds": odds, "is_main": True, "is_open": False, "updated": upd_cl,
            })
    sp_df = pd.DataFrame(rows)
    st = infer_market_kind("nba/games/spread", sp_df)
    assert st["compatible"] is True and st["market_kind"] == "spread"
    panel, counts = build_generic_open_close_panels(sp_df, dedup, "spread", is_prop=False)
    assert len(panel) == 1
    assert panel.loc[0, "open_line"] == 3.5
    assert panel.loc[0, "close_modal_line"] == 4.5
    assert panel.loc[0, "line_move"] == 1.0  # positive move when home becomes a heavier favorite!
    assert panel.loc[0, "n_close_parent_books"] == 4


def test_team_ou_and_max_edge_ceiling() -> None:
    dedup = _make_dedup_fixture()
    rows = []
    sched = "2025-11-10T23:00:00Z"
    for tm_side, line in [("away", 110.5), ("home", 114.5)]:
        for ou, odds in [("over", -110), ("under", -110)]:
            rows.append({
                "date": "2025-11-10", "market": "team-total-points", "event_id": 600, "scheduled": sched,
                "season_type": "REG", "away": "BOS", "home": "NYK", "side": f"{tm_side}_{ou}",
                "line": line, "book_id": 10, "book": "FanDuel", "book_kind": "open", "odds": odds,
                "is_main": pd.NA, "is_open": True, "updated": "2025-11-10T12:00:00Z",
            })
            for bid, bname in [(10, "FanDuel"), (12, "DraftKings"), (13, "Caesars"), (19, "BetMGM")]:
                rows.append({
                    "date": "2025-11-10", "market": "team-total-points", "event_id": 600, "scheduled": sched,
                    "season_type": "REG", "away": "BOS", "home": "NYK", "side": f"{tm_side}_{ou}",
                    "line": line, "book_id": bid, "book": bname, "book_kind": "book", "odds": odds,
                    "is_main": True, "is_open": False, "updated": "2025-11-10T22:55:00Z",
                })
    df = pd.DataFrame(rows)
    st = infer_market_kind("nba/games/team-total-points", df)
    assert st["compatible"] is True and st["market_kind"] == "team_ou"
    panel, _ = build_generic_open_close_panels(df, dedup, "team_ou", is_prop=False)
    assert set(panel["item_id"]) == {"away", "home"}

    # Verify 8pp edge ceiling in grade_bet_rule
    scored = pd.DataFrame({
        "date": ["2025-11-01", "2025-11-02", "2025-11-03"],
        "p_glm": [0.55, 0.70, 0.56],  # 0.70 - 0.5238 = 0.176 > 0.08 ceiling
        "imp_open_over": [0.5238, 0.5238, 0.5238],
        "imp_open_under": [0.5238, 0.5238, 0.5238],
        "dec_open_over": [1.909, 1.909, 1.909],
        "dec_open_under": [1.909, 1.909, 1.909],
        "open_over_odds": [-110.0, -110.0, -110.0],
        "open_under_odds": [-110.0, -110.0, -110.0],
        "med_close_over_at_open": [-115.0, -115.0, -115.0],
        "med_close_under_at_open": [-105.0, -105.0, -105.0],
        "is_same_line": [True, True, True],
        "p_close_target": [0.54, 0.60, 0.55],
        "y_open": [1.0, 0.0, 1.0],
    })
    res_capped = grade_bet_rule(scored, "p_glm", 0.01, max_edge=0.08)
    assert res_capped["n_bets"] == 2
    assert res_capped["n_over_cap"] == 1

    # Verify closing median odds crossing [-100, +100] (e.g., 0.0) does not raise ZeroDivisionError
    scored_zero = scored.copy()
    scored_zero.loc[0, "med_close_over_at_open"] = 0.0
    res_zero = grade_bet_rule(scored_zero, "p_glm", 0.01, max_edge=0.08)
    assert res_zero["n_bets"] == 2


def test_nfl_crosswalk_snap_zero_stat_and_open_asof() -> None:
    sched = pd.DataFrame([
        {"game_id": "2025_01_KC_BAL", "season": 2025, "week": 1, "game_type": "REG",
         "gameday": "2025-09-07", "gametime": "13:00", "away_team": "KC", "home_team": "BAL"},
        {"game_id": "2025_02_KC_BUF", "season": 2025, "week": 2, "game_type": "REG",
         "gameday": "2025-09-14", "gametime": "16:25", "away_team": "KC", "home_team": "BUF"},
    ])
    players = pd.DataFrame([
        {"gsis_id": "00-0036355", "pfr_id": "MahoPa00", "display_name": "Patrick Mahomes"},
        {"gsis_id": "00-0035640", "pfr_id": "HardMe00", "display_name": "Mecole Hardman"},
    ])
    # Week 1: Mahomes has stats; Hardman had 0 targets (only in snap_counts, not player_stats!)
    ps = pd.DataFrame([
        {"game_id": "2025_01_KC_BAL", "player_id": "00-0036355", "player_display_name": "Patrick Mahomes",
         "team": "KC", "passing_yards": 310.0, "attempts": 35.0, "receiving_yards": 0.0, "targets": 0.0},
        {"game_id": "2025_02_KC_BUF", "player_id": "00-0036355", "player_display_name": "Patrick Mahomes",
         "team": "KC", "passing_yards": 250.0, "attempts": 30.0, "receiving_yards": 0.0, "targets": 0.0},
    ])
    sc = pd.DataFrame([
        {"game_id": "2025_01_KC_BAL", "pfr_player_id": "HardMe00", "player": "Mecole Hardman",
         "team": "KC", "offense_snaps": 25.0},
    ])
    bp_df = pd.DataFrame([
        {"event_id": 1, "date": "2025-09-07", "away": "KC", "home": "BAL", "player_id": 501, "player": "Patrick Mahomes II"},
        {"event_id": 1, "date": "2025-09-07", "away": "KC", "home": "BAL", "player_id": 502, "player": "Mecole Hardman Jr."},
        {"event_id": 2, "date": "2025-09-14", "away": "KC", "home": "BUF", "player_id": 501, "player": "Patrick Mahomes II"},
    ])
    nfl_assets = {"schedules": sched, "players": players, "player_stats": ps, "snap_counts": sc}
    xw, gm = build_nfl_crosswalk([bp_df], nfl_assets)
    xw_m = xw.set_index("bp_player_id")
    assert xw_m.loc[501, "gsis_id"] == "00-0036355"
    assert xw_m.loc[502, "gsis_id"] == "00-0035640"

    # Week 1 kickoff 2025-09-07 13:00 ET = 17:00Z -> pb_end = 20:30Z
    # Row 0: Week 2 open BEFORE Week 1 ends (19:00Z < 20:30Z) -> has_form must be 0!
    # Row 1: Week 2 open AFTER Week 1 ends (2025-09-10T12:00Z) -> has_form must be 1!
    panel = pd.DataFrame([
        {"event_id": 2, "game_id": "2025_02_KC_BUF", "native_id": "00-0036355", "g_date": "2025-09-14",
         "open_line": 270.5, "open_upd_utc": "2025-09-07T19:00:00Z"},
        {"event_id": 2, "game_id": "2025_02_KC_BUF", "native_id": "00-0036355", "g_date": "2025-09-14",
         "open_line": 270.5, "open_upd_utc": "2025-09-10T12:00:00Z"},
    ])
    p_out, feat = _build_nfl_outcome_and_features(panel, nfl_assets, "nfl/props/passing-yards")
    assert feat.loc[0, "has_form"] == 0.0
    assert feat.loc[1, "has_form"] == 1.0
    assert p_out.loc[0, "actual"] == 250.0
    assert bool(p_out.loc[0, "is_dnp"]) is False
    joined = pd.concat([p_out, feat], axis=1)
    audit = assert_open_asof_discipline(joined, label="nfl_test")
    assert all(v == 0 for v in audit["violations"].values())


def test_game_outcomes_and_team_pit_asof() -> None:
    gm = pd.DataFrame([
        {"game_id": 1, "game_date": "2025-11-01", "away_abbr": "BOS", "home_abbr": "NYK",
         "away_points": 100.0, "home_points": 110.0, "away_q1": 25.0, "home_q1": 30.0,
         "away_q2": 25.0, "home_q2": 25.0, "away_q3": 25.0, "home_q3": 25.0,
         "away_q4": 25.0, "home_q4": 30.0, "away_ot": np.nan, "home_ot": np.nan,
         "tip_utc": "2025-11-01T23:00:00Z", "pb_end_utc": "2025-11-02T02:00:00Z"},
    ])
    out_q1 = _compute_game_outcome_values(gm, "q1-over-under", "ou")
    assert out_q1.loc[0, "outcome_val"] == 55.0
    out_ot = _compute_game_outcome_values(gm, "overtime", "yesno")
    assert out_ot.loc[0, "outcome_val"] == 0.0

    panel = pd.DataFrame([
        {"away_c": "BOS", "home_c": "NYK", "g_date": "2025-11-05", "open_upd_utc": "2025-11-02T01:00:00Z"},  # before 02:00Z
        {"away_c": "BOS", "home_c": "NYK", "g_date": "2025-11-05", "open_upd_utc": "2025-11-03T12:00:00Z"},  # after 02:00Z
    ])
    feat = _build_team_pit_features(panel, gm)
    assert feat.loc[0, "has_form"] == 0.0
    assert feat.loc[1, "has_form"] == 1.0
    assert feat.loc[1, "home_margin_l10"] == 10.0
    joined = pd.concat([panel, feat], axis=1)
    audit = assert_open_asof_discipline(joined, label="game_pit_test")
    assert all(v == 0 for v in audit["violations"].values())
