"""Offline unit tests for W-C2 (contest SGP witness check, OPS-229).

No network or GCS access: uses small synthetic DataFrames and the local
``ev/data/sgp_market_implied_v1.csv`` file.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

AUDIT_DIR = Path(__file__).resolve().parents[1]
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))

import w_c2_witness as wc2  # noqa: E402


# ---- Name & team normalization ---------------------------------------------------------

@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Patrick Mahomes II", "patrick mahomes"),
        ("Jabari Smith Jr.", "jabari smith"),
        ("Robert Williams III", "robert williams"),
        ("Lonnie Walker IV", "lonnie walker"),
        ("Nikola Jokić", "nikola jokic"),
        ("Luka Dončić", "luka doncic"),
        ("C.J. McCollum", "cj mccollum"),
        ("D'Angelo Russell", "dangelo russell"),
        ("Shai Gilgeous-Alexander", "shai gilgeous alexander"),
        ("  Gary Trent Jr., ", "gary trent"),
        (None, ""),
        (float("nan"), ""),
        ("", ""),
    ],
)
def test_normalize_player_name(raw, expected):
    assert wc2.normalize_player_name(raw) == expected


def test_normalize_team():
    assert wc2.normalize_team("nba", "PHO") == "PHX"
    assert wc2.normalize_team("nba", "nor") == "NOP"
    assert wc2.normalize_team("nba", "UTH") == "UTA"
    assert wc2.normalize_team("nba", "LAL") == "LAL"
    assert wc2.normalize_team("nfl", "JAX") == "JAC"
    assert wc2.normalize_team("nfl", "LA") == "LAR"
    assert wc2.normalize_team("nfl", "WSH") == "WAS"
    assert wc2.normalize_team("nfl", "KC") == "KC"


# ---- Leg outcomes: over / under / push / spread cover ----------------------------------

def test_grade_ou_leg():
    assert wc2.grade_ou_leg(25, 24.5, "over") is True
    assert wc2.grade_ou_leg(24, 24.5, "over") is False
    assert wc2.grade_ou_leg(24, 24.0, "over") is None  # push
    assert wc2.grade_ou_leg(5, 5.5, "under") is True
    assert wc2.grade_ou_leg(6, 5.5, "under") is False
    assert wc2.grade_ou_leg(5, 5.0, "under") is None  # push
    assert wc2.grade_ou_leg(None, 5.5, "over") is None
    assert wc2.grade_ou_leg(5, float("nan"), "under") is None


def test_grade_spread_cover_sign_convention():
    # Favorite giving 3.5: margin +4 covers, +3 misses.
    assert wc2.grade_spread_cover(4, -3.5) is True
    assert wc2.grade_spread_cover(3, -3.5) is False
    # Favorite giving 3.0: margin +3 pushes.
    assert wc2.grade_spread_cover(3, -3.0) is None
    # Underdog getting 3.5: margin -3 covers, -4 misses.
    assert wc2.grade_spread_cover(-3, 3.5) is True
    assert wc2.grade_spread_cover(-4, 3.5) is False
    # Underdog getting 3.0: margin -3 pushes.
    assert wc2.grade_spread_cover(-3, 3.0) is None
    # Pick'em
    assert wc2.grade_spread_cover(1, 0.0) is True
    assert wc2.grade_spread_cover(-1, 0.0) is False
    assert wc2.grade_spread_cover(0, 0.0) is None


# ---- BettingPros aggregation -----------------------------------------------------------

def test_aggregate_bp_prop_main_lines_filters_and_weights_per_book():
    raw = pd.DataFrame([
        # Book A has both over and under at 24.5 (should count once as 24.5)
        {"date": "2025-11-01", "event_id": "e1", "away": "GSW", "home": "PHO", "player": "Stephen Curry",
         "team": "GSW", "line": 24.5, "side": "over", "book": "DraftKings", "book_kind": "book", "is_main": True, "is_open": False},
        {"date": "2025-11-01", "event_id": "e1", "away": "GSW", "home": "PHO", "player": "Stephen Curry",
         "team": "GSW", "line": 24.5, "side": "under", "book": "DraftKings", "book_kind": "book", "is_main": True, "is_open": False},
        # Book B main line 25.5
        {"date": "2025-11-01", "event_id": "e1", "away": "GSW", "home": "PHO", "player": "Stephen Curry",
         "team": "GSW", "line": 25.5, "side": "over", "book": "FanDuel", "book_kind": "book", "is_main": True, "is_open": False},
        # Alt line (is_main=False) -> ignored
        {"date": "2025-11-01", "event_id": "e1", "away": "GSW", "home": "PHO", "player": "Stephen Curry",
         "team": "GSW", "line": 39.5, "side": "over", "book": "FanDuel", "book_kind": "book", "is_main": False, "is_open": False},
        # Open snapshot & consensus -> ignored
        {"date": "2025-11-01", "event_id": "e1", "away": "GSW", "home": "PHO", "player": "Stephen Curry",
         "team": "GSW", "line": 20.5, "side": "over", "book": "Open", "book_kind": "open", "is_main": True, "is_open": True},
        {"date": "2025-11-01", "event_id": "e1", "away": "GSW", "home": "PHO", "player": "Stephen Curry",
         "team": "GSW", "line": 21.5, "side": "over", "book": "Consensus", "book_kind": "consensus", "is_main": True, "is_open": False},
    ])
    out = wc2.aggregate_bp_prop_main_lines(raw, "nba")
    assert len(out) == 1
    row = out.iloc[0]
    assert row["home_norm"] == "PHX"
    assert row["player_norm"] == "stephen curry"
    assert row["n_books"] == 2
    assert row["line"] == pytest.approx(25.0)  # median of [24.5, 25.5], NOT [24.5, 24.5, 25.5]


def test_aggregate_bp_game_main_lines_spread_and_total():
    spread_raw = pd.DataFrame([
        {"date": "2025-11-01", "event_id": "e1", "away": "BOS", "home": "LAL", "side": "home",
         "line": -4.0, "book": "DK", "book_kind": "book", "is_main": True, "is_open": False},
        {"date": "2025-11-01", "event_id": "e1", "away": "BOS", "home": "LAL", "side": "away",
         "line": 4.0, "book": "DK", "book_kind": "book", "is_main": True, "is_open": False},
        {"date": "2025-11-01", "event_id": "e1", "away": "BOS", "home": "LAL", "side": "away",
         "line": 5.0, "book": "FD", "book_kind": "book", "is_main": True, "is_open": False},
    ])
    sp = wc2.aggregate_bp_game_main_lines(spread_raw, "spread", "nba")
    assert len(sp) == 1
    assert sp.iloc[0]["home_spread_line"] == pytest.approx(-4.5)  # median of [-4.0, -5.0]
    assert sp.iloc[0]["n_books"] == 2

    total_raw = pd.DataFrame([
        {"date": "2025-11-01", "event_id": "e1", "away": "BOS", "home": "LAL", "side": "over",
         "line": 225.5, "book": "DK", "book_kind": "book", "is_main": True, "is_open": False},
        {"date": "2025-11-01", "event_id": "e1", "away": "BOS", "home": "LAL", "side": "under",
         "line": 226.5, "book": "FD", "book_kind": "book", "is_main": True, "is_open": False},
    ])
    tot = wc2.aggregate_bp_game_main_lines(total_raw, "total", "nba")
    assert len(tot) == 1
    assert tot.iloc[0]["total_line"] == pytest.approx(226.0)


# ---- OPS-128 runtime read --------------------------------------------------------------

def test_load_ops128_table_from_repo_csv():
    tbl = wc2.load_ops128_table()
    pts_reb = wc2.lookup_ops128(tbl, ("nba", "points x rebounds", "same_player"))
    assert pts_reb["status"] == "PRESENT"
    assert pts_reb["source_label"] == "OPS-128 (MAK-02) table"
    assert "OPS-229" not in pts_reb["source_label"]
    assert pts_reb["n_ours"] == 378
    assert math.isclose(pts_reb["rho_ours"], 0.1823, abs_tol=1e-4)
    assert pts_reb["allowance_ours"] is not None

    ast_reb = wc2.lookup_ops128(tbl, ("nba", "assists x rebounds", "same_player"))
    assert ast_reb["status"] == "PRESENT"
    assert ast_reb["n_ours"] == 577
    assert math.isclose(ast_reb["rho_ours"], 0.2240, abs_tol=1e-4)

    missing = wc2.lookup_ops128(tbl, None)
    assert missing["status"] == "ABSENT"
    assert missing["source_label"] == "OPS-128 (MAK-02) table"


# ---- Tier labeling, pooling, fallback join & JOIN_RISK ---------------------------------

def test_classify_witness_label():
    assert wc2.classify_witness_label(0, None) == "UNDERPOWERED_WITNESS"
    assert wc2.classify_witness_label(29, 12.0) == "UNDERPOWERED_WITNESS"
    assert wc2.classify_witness_label(30, 5.0) == "NO_FLAG"
    assert wc2.classify_witness_label(30, -5.0) == "NO_FLAG"
    assert wc2.classify_witness_label(30, 5.01) == "WITNESS_DIVERGENCE"
    assert wc2.classify_witness_label(100, -7.8) == "WITNESS_DIVERGENCE"


def test_evaluate_family_pooling_pushes_fallback_and_join_risk():
    spec = wc2.FAMILIES[0]  # nba_pts_over_reb_over, sgplab_rate = 0.27
    ops128_table = wc2.load_ops128_table()

    # 4 candidates:
    #  - p1: exact match, both over hit -> joint=1
    #  - p2: stale BP team ("HOU") rescued via event_pair_fallback (away=HOU, home=PHX, actual=PHX), leg1 miss -> joint=0
    #  - p3: exact match, leg1 push (20 == 20.0) -> excluded
    #  - p4: unmatched miss -> join_misses=1 (25% > 10% -> JOIN_RISK)
    p1_df = pd.DataFrame([
        {"game_date": "2025-11-01", "event_id": "e1", "player_norm": "player one", "player_raw": "Player One Jr.",
         "team_norm": "PHX", "away_norm": "HOU", "home_norm": "PHX", "line": 19.5, "n_books": 5},
        {"game_date": "2025-11-01", "event_id": "e1", "player_norm": "player two", "player_raw": "Player Two II",
         "team_norm": "HOU", "away_norm": "HOU", "home_norm": "PHX", "line": 15.5, "n_books": 5},
        {"game_date": "2025-11-02", "event_id": "e2", "player_norm": "player three", "player_raw": "Player Three",
         "team_norm": "LAL", "away_norm": "BOS", "home_norm": "LAL", "line": 20.0, "n_books": 5},
        {"game_date": "2025-11-02", "event_id": "e2", "player_norm": "ghost player", "player_raw": "Ghost Player",
         "team_norm": "LAL", "away_norm": "BOS", "home_norm": "LAL", "line": 12.5, "n_books": 5},
    ])
    p2_df = p1_df.copy()
    p2_df["line"] = [4.5, 6.5, 5.5, 3.5]

    actuals = pd.DataFrame([
        {"game_id": 1001, "game_date": "2025-11-01", "team_norm": "PHX", "player_norm": "player one", "pts": 22, "reb": 7},
        {"game_id": 1001, "game_date": "2025-11-01", "team_norm": "PHX", "player_norm": "player two", "pts": 10, "reb": 9},
        {"game_id": 1002, "game_date": "2025-11-02", "team_norm": "LAL", "player_norm": "player three", "pts": 20, "reb": 8},
    ])

    res = wc2.evaluate_family(
        spec,
        {spec.leg1_series: p1_df, spec.leg2_series: p2_df},
        {},
        actuals,
        ops128_table,
        n_boot=200,
        seed=42,
    )
    assert res["internal_n"] == 2
    assert res["internal_n_games"] == 1
    assert res["internal_rate"] == pytest.approx(0.5)
    assert res["engine_rate"] is None
    assert res["tier1"] == "NOT_EVALUABLE_NO_ENGINE_RATE"
    assert res["tier2"] == "NOT_EVALUABLE_NO_ENGINE_RATE"
    assert res["label"] == "UNDERPOWERED_WITNESS"
    assert "JOIN_RISK" in res["labels"]
    assert res["join_stats"]["matched_exact_team"] == 2
    assert res["join_stats"]["matched_event_pair_fallback"] == 1
    assert res["join_stats"]["join_misses"] == 1
    assert res["join_stats"]["pushes_excluded"] == 1
    assert res["circuit_breaker"] == "NOT_EVALUABLE (no engine joint rates exist to violate a Frechet bound)"


def test_spread_family_grading_and_note_rendering(tmp_path):
    spec = next(f for f in wc2.FAMILIES if f.family_id == "nba_ast_under_team_cover")
    ops128_table = wc2.load_ops128_table()

    # Build 40 games: 20 hits (ast under & team cover), 20 misses (ast under & team fails to cover) -> rate 0.50 vs 0.24 (+26pp)
    ast_rows, sp_rows, act_rows = [], [], []
    for i in range(40):
        day = f"2025-11-{(i % 28) + 1:02d}"
        is_hit = i < 20
        ast_rows.append({
            "game_date": day, "event_id": f"e{i}", "player_norm": f"p{i}", "player_raw": f"P{i}",
            "team_norm": "LAL", "away_norm": "BOS", "home_norm": "LAL", "line": 6.5, "n_books": 4,
        })
        # LAL is home, favored by 3.5 -> home_spread_line = -3.5
        sp_rows.append({
            "game_date": day, "event_id": f"e{i}", "home_norm": "LAL", "away_norm": "BOS",
            "home_spread_line": -3.5, "n_books": 4,
        })
        act_rows.append({
            "game_id": 2000 + i, "game_date": day, "team_norm": "LAL", "home_norm": "LAL",
            "away_norm": "BOS", "player_norm": f"p{i}", "ast": 4,
            "team_margin": 6 if is_hit else 2,
        })
    # Flip BP team_norm on row 0 to simulate a traded player (triggers event_pair_fallback on spread family)
    ast_rows[0]["team_norm"] = "BOS"

    res = wc2.evaluate_family(
        spec,
        {spec.leg1_series: pd.DataFrame(ast_rows)},
        {spec.leg2_series: pd.DataFrame(sp_rows)},
        pd.DataFrame(act_rows),
        ops128_table,
        n_boot=200,
        seed=7,
    )
    assert res["internal_n"] == 40
    assert res["internal_rate"] == pytest.approx(0.5)
    assert res["divergence_pp"] == pytest.approx(26.0)
    assert res["label"] == "WITNESS_DIVERGENCE"
    assert res["tier1"] == "NOT_EVALUABLE_NO_ENGINE_RATE"
    assert res["tier2"] == "NOT_EVALUABLE_NO_ENGINE_RATE"
    assert res["ops128"]["status"] == "ABSENT"
    assert res["join_stats"]["matched_exact_team"] == 39
    assert res["join_stats"]["matched_event_pair_fallback"] == 1
    assert res["join_stats"]["join_misses"] == 0
    assert "JOIN_RISK" not in res["labels"]

    payload = wc2.build_result_payload([res], {"test": True}, generated_at_utc="2026-12-29T18:30:00Z")
    json_path, md_path = wc2.write_outputs(tmp_path, payload)
    loaded = json.loads(json_path.read_text(encoding="utf-8"))
    md = md_path.read_text(encoding="utf-8")

    assert loaded["circuit_breaker"] == "NOT_EVALUABLE (no engine joint rates exist to violate a Frechet bound)"
    assert "NOT_EVALUABLE (no engine joint rates exist to violate a Frechet bound)" in md
    assert "OPS-128 (MAK-02) table" in md
    assert "fleet D5 findings" in md
    assert "last 50" in md.lower()
    assert "WITNESS_DIVERGENCE" in md
