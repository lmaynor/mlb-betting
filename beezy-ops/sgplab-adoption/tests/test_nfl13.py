"""Offline unit tests for NFL-13 (WEATHER-ALT-01).

Zero network, zero GCS access. Weather fetches use an injectable fake fetcher.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

AUDIT_DIR = Path(__file__).resolve().parents[1]
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))

import nfl13_study as nfl13  # noqa: E402


# ---- Kickoff ET -> UTC across DST edges ------------------------------------------------

@pytest.mark.parametrize(
    "gameday,gametime,expected_utc",
    [
        # EDT (UTC-4): early September TNF
        ("2021-09-09", "20:20", "2021-09-10T00:20:00+00:00"),
        # EDT (UTC-4): Sunday 13:00 ET
        ("2024-09-08", "13:00", "2024-09-08T17:00:00+00:00"),
        # EDT (UTC-4): day before fall-back (Nov 2, 2024)
        ("2024-11-02", "13:00", "2024-11-02T17:00:00+00:00"),
        # EST (UTC-5): afternoon of fall-back Sunday (Nov 3, 2024)
        ("2024-11-03", "13:00", "2024-11-03T18:00:00+00:00"),
        # EST (UTC-5): London 09:30 ET in mid-November
        ("2025-11-16", "09:30", "2025-11-16T14:30:00+00:00"),
        # EST (UTC-5): January playoff game
        ("2025-01-19", "18:30", "2025-01-19T23:30:00+00:00"),
        # EDT (UTC-4): London 09:30 ET in October
        ("2026-10-11", "09:30", "2026-10-11T13:30:00+00:00"),
        # EST (UTC-5): day before spring-forward (Mar 8, 2025)
        ("2025-03-08", "13:00", "2025-03-08T18:00:00+00:00"),
        # EDT (UTC-4): afternoon of spring-forward Sunday (Mar 9, 2025)
        ("2025-03-09", "13:00", "2025-03-09T17:00:00+00:00"),
    ],
)
def test_kickoff_et_to_utc_dst_edges(gameday, gametime, expected_utc):
    got = nfl13.kickoff_et_to_utc(gameday, gametime)
    assert got.tzinfo == timezone.utc
    assert got.isoformat() == expected_utc


# ---- Rain-window aggregation & 0.04" / 0.10" boundaries --------------------------------

def _hourly_series(day_str: str, mapping: dict[int, float | None]) -> tuple[list[str], list[float | None]]:
    times = [f"{day_str}T{h:02d}:00" for h in range(24)]
    vals = [mapping.get(h, 0.0) for h in range(24)]
    return (times, vals)


@pytest.mark.parametrize(
    "h17,h18,expected_sum,expected_rain",
    [
        (0.019, 0.020, 0.039, False),
        (0.020, 0.020, 0.040, True),   # exact inclusive boundary
        (0.040, 0.000, 0.040, True),
        (0.021, 0.020, 0.041, True),
        (0.000, 0.0399, 0.0399, False),
    ],
)
def test_rain_window_004_boundary(h17, h18, expected_sum, expected_rain):
    times, vals = _hourly_series("2024-09-08", {17: h17, 18: h18, 19: 0.50})
    ko = datetime(2024, 9, 8, 18, 0, tzinfo=timezone.utc)
    agg = nfl13.aggregate_rain_windows(times, vals, ko)
    assert agg["pre_bins_utc"] == ["2024-09-08T17:00", "2024-09-08T18:00"]
    assert agg["precip_pre2h_in"] == pytest.approx(expected_sum, abs=1e-6)
    assert agg["rain_at_kickoff"] is expected_rain
    # During-game window starts strictly after kickoff (19:00..22:00Z).
    assert agg["game_bins_utc"] == [
        "2024-09-08T19:00",
        "2024-09-08T20:00",
        "2024-09-08T21:00",
        "2024-09-08T22:00",
    ]
    assert agg["precip_game_in"] == pytest.approx(0.50, abs=1e-6)
    assert agg["rain_during_game"] is True


def test_rain_window_non_hour_kickoff_no_post_kickoff_leakage():
    # Kickoff 21:25Z -> floor=21:00Z -> pre bins 20:00, 21:00 (zero minutes post-kickoff).
    # Heavy rain in bin 22:00 (21:00..22:00) must NOT contaminate pre-kickoff rain.
    times, vals = _hourly_series("2024-10-06", {20: 0.01, 21: 0.01, 22: 0.50})
    ko = datetime(2024, 10, 6, 21, 25, tzinfo=timezone.utc)
    agg = nfl13.aggregate_rain_windows(times, vals, ko)
    assert agg["pre_bins_utc"] == ["2024-10-06T20:00", "2024-10-06T21:00"]
    assert agg["precip_pre2h_in"] == pytest.approx(0.02, abs=1e-6)
    assert agg["rain_at_kickoff"] is False
    # ceil(21:25Z) = 22:00Z -> game bins 23:00, +1..+4h.
    assert agg["game_bins_utc"][0] == "2024-10-06T23:00"


def test_rain_window_game_threshold_010_and_missing_values():
    times, vals = _hourly_series("2024-09-08", {17: None, 18: 0.02, 19: 0.05, 20: 0.049})
    ko = datetime(2024, 9, 8, 18, 0, tzinfo=timezone.utc)
    agg = nfl13.aggregate_rain_windows(times, vals, ko)
    # Missing bin must return None, never silently coerce to 0.
    assert agg["precip_pre2h_in"] is None
    assert agg["rain_at_kickoff"] is None
    assert agg["precip_game_in"] == pytest.approx(0.099, abs=1e-6)
    assert agg["rain_during_game"] is False

    times2, vals2 = _hourly_series("2024-09-08", {19: 0.05, 20: 0.05})
    agg2 = nfl13.aggregate_rain_windows(times2, vals2, ko)
    assert agg2["precip_game_in"] == pytest.approx(0.10, abs=1e-6)
    assert agg2["rain_during_game"] is True


def test_verify_previous_day1_lead():
    ko = datetime(2024, 9, 8, 18, 0, tzinfo=timezone.utc)
    res = nfl13.verify_previous_day1_lead(["2024-09-08T17:00", "2024-09-08T18:00"], ko)
    assert res["verified_ge_24h"] is True
    assert res["min_lead_hours"] == pytest.approx(24.0)
    assert res["lead_hours"] == [pytest.approx(25.0), pytest.approx(24.0)]

    bad = nfl13.verify_previous_day1_lead(["2024-09-08T19:00"], ko)
    assert bad["verified_ge_24h"] is False
    assert bad["min_lead_hours"] == pytest.approx(23.0)


# ---- Rung win logic & empirical anchored_p ---------------------------------------------

def test_grade_rung_under():
    assert nfl13.grade_rung_under(39.0, 39.5) == 1.0
    assert nfl13.grade_rung_under(40.0, 39.5) == 0.0
    # Rare exact push when consensus median main total is a half-point line (44.5 - 4.5 = 40.0)
    assert nfl13.grade_rung_under(40.0, 40.0) is None
    assert nfl13.grade_rung_under(39.0, 40.0) == 1.0
    assert nfl13.grade_rung_under(41.0, 40.0) == 0.0


def test_compute_anchored_probs_toy_residuals():
    # 10 residuals with exact boundary mass at -4.5 and -5.5 for diagnostic verification.
    residuals = [-10.0, -8.0, -7.0, -5.5, -5.0, -4.5, -2.0, 0.0, 3.0, 7.0]
    got = nfl13.compute_anchored_probs(residuals, offsets=(4.5, 5.5, 6.5, 7.5))
    # r < -4.5: [-10, -8, -7, -5.5, -5.0] => 5/10; r == -4.5: 1 => mid = 5.5/10
    assert got[4.5]["anchored_p"] == pytest.approx(0.5)
    assert got[4.5]["n_eq"] == 1
    assert got[4.5]["anchored_p_mid"] == pytest.approx(0.55)
    # r < -5.5: [-10, -8, -7] => 3/10; r == -5.5: 1 => mid = 3.5/10
    assert got[5.5]["anchored_p"] == pytest.approx(0.3)
    assert got[5.5]["anchored_p_mid"] == pytest.approx(0.35)
    # r < -6.5: [-10, -8, -7] => 3/10
    assert got[6.5]["anchored_p"] == pytest.approx(0.3)
    assert got[6.5]["n_eq"] == 0
    # r < -7.5: [-10, -8] => 2/10
    assert got[7.5]["anchored_p"] == pytest.approx(0.2)


# ---- G1 pass/fail logic ----------------------------------------------------------------

def _make_g1_df(n_rain_u: int, n_rain_o: int, n_dry_u: int, n_dry_o: int, *, include_push: bool = False) -> pd.DataFrame:
    rows = []
    idx = 0
    for _ in range(n_rain_u):
        rows.append({"game_id": f"r_u_{idx}", "gameday_str": "2023-10-01", "closing_main_total": 44.0, "final_total": 40.0, "rain_at_kickoff": True, "rain_during_game": True})
        idx += 1
    for _ in range(n_rain_o):
        rows.append({"game_id": f"r_o_{idx}", "gameday_str": "2023-10-01", "closing_main_total": 44.0, "final_total": 48.0, "rain_at_kickoff": True, "rain_during_game": False})
        idx += 1
    if include_push:
        rows.append({"game_id": "r_push", "gameday_str": "2023-10-01", "closing_main_total": 44.0, "final_total": 44.0, "rain_at_kickoff": True, "rain_during_game": False})
    for _ in range(n_dry_u):
        rows.append({"game_id": f"d_u_{idx}", "gameday_str": "2022-10-01", "closing_main_total": 44.0, "final_total": 40.0, "rain_at_kickoff": False, "rain_during_game": False})
        idx += 1
    for _ in range(n_dry_o):
        rows.append({"game_id": f"d_o_{idx}", "gameday_str": "2022-10-01", "closing_main_total": 44.0, "final_total": 48.0, "rain_at_kickoff": False, "rain_during_game": False})
        idx += 1
    return pd.DataFrame(rows)


def test_g1_pass_and_fail_modes():
    # Clear pass: 70/100 rain under (Wilson CI low ~0.604 > 0.50) vs 250/500 dry (p << 0.05)
    df_pass = _make_g1_df(70, 30, 250, 250, include_push=True)
    res_pass = nfl13.evaluate_g1(df_pass, n_boot=200, seed=42)
    assert res_pass["passed"] is True
    assert res_pass["verdict"] == "PASS"
    assert res_pass["n_pushes_excluded"] == 1
    assert res_pass["rain_at_kickoff"]["under_rate"] == pytest.approx(0.70)
    assert res_pass["rain_at_kickoff"]["wilson_ci_low"] > 0.50
    assert res_pass["two_prop_z_test"]["p_value"] <= 0.05
    assert "LOOKAHEAD_CONTEXT_ONLY" in res_pass["lookahead_context"]["label"]

    # Fail: null effect (50/100 vs 250/500)
    df_null = _make_g1_df(50, 50, 250, 250)
    res_null = nfl13.evaluate_g1(df_null, n_boot=200, seed=42)
    assert res_null["passed"] is False
    assert res_null["verdict"] == "LANE_CLOSED_G1_FAIL"

    # Fail: p <= 0.05 vs very low dry rate, BUT rain CI low <= 0.50 (55/100 vs 200/500)
    df_ci_fail = _make_g1_df(55, 45, 200, 300)
    res_ci = nfl13.evaluate_g1(df_ci_fail, n_boot=200, seed=42)
    assert res_ci["two_prop_z_test"]["p_value"] <= 0.05
    assert res_ci["rain_at_kickoff"]["wilson_ci_low"] <= 0.50
    assert res_ci["passed"] is False
    assert res_ci["verdict"] == "LANE_CLOSED_G1_FAIL"

    # Fail: wrong direction (30/100 rain under vs 250/500 dry)
    df_rev = _make_g1_df(30, 70, 250, 250)
    res_rev = nfl13.evaluate_g1(df_rev, n_boot=200, seed=42)
    assert res_rev["passed"] is False
    assert res_rev["verdict"] == "LANE_CLOSED_G1_FAIL"


# ---- G3 & G2/G4 harnesses --------------------------------------------------------------

def test_g3_without_and_with_alt_prices():
    df = _make_g1_df(40, 10, 50, 50)
    # Shift winning under games below the deepest alt rung (44 - 7.5 = 36.5).
    df.loc[df["final_total"] == 40.0, "final_total"] = 34.0
    g2_up = nfl13.evaluate_alt_roi_gate([], gate_name="G2", min_games=100, underpowered_label="UNDERPOWERED", n_boot=100)
    assert g2_up["label"] == "UNDERPOWERED"
    g3 = nfl13.evaluate_g3(df, g2_result=g2_up, n_boot=200, seed=7)
    assert g3["status"] == "RUN"
    assert g3["pooled"]["implied_roi_conversion"]["status"] == "NOT_COMPUTABLE_NO_ALT_PRICES"
    assert g3["half_g2_edge_comparison"]["status"] == "NOT_EVALUABLE"
    # Rain alt-under rate = 40/50 = 0.80 vs pooled shape = 90/150 = 0.60 => bias = -0.20
    assert g3["pooled"]["rain_at_kickoff"]["mean_bias"] == pytest.approx(-0.20)

    # With market takeable decimal prices -> implied ROI computed in identical % units
    prices = {(f"r_u_{i}", 4.5): 2.50 for i in range(40)}
    g3_p = nfl13.evaluate_g3(df, alt_takeable_prices=prices, g2_result=g2_up, n_boot=200, seed=7)
    assert g3_p["per_rung"]["-4.5"]["implied_roi_conversion"]["status"] == "COMPUTED_FROM_MARKET_PRICES"
    # -100 * (0.60 - 1.00) * 2.50 = +100.0%
    assert g3_p["per_rung"]["-4.5"]["implied_roi_conversion"]["mean_implied_roi_pct"] == pytest.approx(100.0)


def test_g2_g4_cluster_weighting_and_artifact_exclusion():
    # Game A has 4 winning rungs at 2.0 (+100% each); Game B has 1 losing rung (-100%).
    # Flat-to-risk per game cluster => pooled ROI across the 2 games is (100% + -100%)/2 = 0%.
    bets = [
        {"game_id": "A", "offset": d, "y_under": 1.0, "takeable_decimal": 2.0, "forecast_lead_hours": 24.5,
         "market_p_under_raw": 0.48, "market_p_over_raw": 0.56, "model_p_under": 0.55}
        for d in nfl13.ALT_OFFSETS
    ] + [
        {"game_id": "B", "offset": 4.5, "y_under": 0.0, "takeable_decimal": 2.0, "forecast_lead_hours": 20.0},
        {"game_id": "ART_1", "offset": 4.5, "y_under": 1.0, "takeable_decimal": 2.0, "forecast_lead_hours": 25.0},
    ]
    g2 = nfl13.evaluate_alt_roi_gate(
        bets,
        gate_name="G2",
        min_games=2,
        underpowered_label="UNDERPOWERED",
        excluded_artifact_events=["ART_1"],
        n_boot=200,
        seed=11,
    )
    assert g2["n_excluded_bp_artifact_rows"] == 1
    assert g2["n_graded_games"] == 2
    assert g2["pooled_roi_pct"] == pytest.approx(0.0)
    assert set(g2["per_rung"].keys()) == {"-4.5", "-5.5", "-6.5", "-7.5"}
    assert all("holm_m4" in v for v in g2["per_rung"].values())
    assert g2["paired_devigged_ll_witness"]["status"] == "COMPUTED"

    # G4 drops game B (lead 20h < 24h) and artifact ART_1 -> only game A remains -> LEAD (<60)
    g4 = nfl13.evaluate_alt_roi_gate(
        bets,
        gate_name="G4",
        min_games=60,
        underpowered_label="LEAD",
        excluded_artifact_events=["ART_1"],
        n_boot=200,
        seed=11,
    )
    assert g4["label"] == "LEAD"
    assert g4["n_graded_games"] == 1
    assert g4["n_lead_time_lt_24h_excluded"] == 1


# ---- Stadium overrides & BP closing / alt census ---------------------------------------

def test_stadium_international_overrides():
    assert nfl13.resolve_physical_stadium_id("2026_05_PHI_JAX", "JAX00", "Tottenham Hotspur Stadium") == "LON02"
    assert nfl13.resolve_physical_stadium_id("2025_04_MIN_PIT", "PIT00", "Acrisure Stadium") == "DUB00"
    assert nfl13.resolve_physical_stadium_id("2025_11_WAS_MIA", "MIA00", "Hard Rock Stadium") == "MAD00"
    assert nfl13.resolve_physical_stadium_id("2025_01_DAL_PHI", "PHI00", "Lincoln Financial Field") == "PHI00"


def test_bp_alt_census_and_closing_main():
    bp = pd.DataFrame([
        # Event e1: main=44.0 across DK and FD, plus 1 band-offset artifact line (39.5 = 44.0 - 4.5)
        {"date": "2024-09-08", "event_id": "e1", "away": "DAL", "home": "CLE", "book": "DraftKings", "book_kind": "book", "is_open": False, "is_main": True, "line": 44.0, "updated_at": "2024-09-08T16:50:00Z"},
        {"date": "2024-09-08", "event_id": "e1", "away": "DAL", "home": "CLE", "book": "DraftKings", "book_kind": "book", "is_open": False, "is_main": True, "line": 39.5, "updated_at": "2024-09-08T14:00:00Z"},
        {"date": "2024-09-08", "event_id": "e1", "away": "DAL", "home": "CLE", "book": "FanDuel", "book_kind": "book", "is_open": False, "is_main": True, "line": 45.0, "updated_at": "2024-09-08T16:55:00Z"},
        # Post-kickoff line must be dropped (kickoff 17:00Z)
        {"date": "2024-09-08", "event_id": "e1", "away": "DAL", "home": "CLE", "book": "FanDuel", "book_kind": "book", "is_open": False, "is_main": True, "line": 59.5, "updated_at": "2024-09-08T17:10:00Z"},
        # Open & consensus rows must be dropped
        {"date": "2024-09-08", "event_id": "e1", "away": "DAL", "home": "CLE", "book": "Open", "book_kind": "open", "is_open": True, "is_main": True, "line": 41.0, "updated_at": "2024-09-05T12:00:00Z"},
        {"date": "2024-09-08", "event_id": "e1", "away": "DAL", "home": "CLE", "book": "Consensus", "book_kind": "consensus", "is_open": False, "is_main": True, "line": 42.0, "updated_at": "2024-09-08T16:59:00Z"},
    ])
    census = nfl13.compute_bp_alt_census(bp, start_date="2023-09-01", end_date="2026-11-26")
    assert census["n_events_with_main"] == 1
    assert census["n_events_full_alt_band"] == 0

    sched = pd.DataFrame([{
        "game_id": "2024_01_DAL_CLE",
        "gameday": "2024-09-08",
        "away_team": "DAL",
        "home_team": "CLE",
        "kickoff_utc": datetime(2024, 9, 8, 17, 0, tzinfo=timezone.utc),
    }])
    closes, stats = nfl13.extract_bp_closing_main_totals(bp, sched)
    assert stats["ts_col_used"] == "updated_at"
    assert stats["n_post_kickoff_rows_dropped"] == 1
    assert len(closes) == 1
    assert closes.iloc[0]["closing_main_total"] == pytest.approx(44.5)  # median([44.0, 45.0])
    assert closes.iloc[0]["n_books"] == 2


# ---- Disk cache with injectable fetcher (zero network) ---------------------------------

def test_cached_open_meteo_client_reuses_disk_cache(tmp_path: Path):
    calls: list[tuple[str, dict, dict]] = []

    def fake_fetch(url, params, headers):
        calls.append((url, params, headers))
        return {
            "hourly_units": {"precipitation": "inch"},
            "hourly": {"time": ["2021-09-12T17:00", "2021-09-12T18:00"], "precipitation": [0.02, 0.03]},
        }

    c = nfl13.CachedOpenMeteoClient(tmp_path / "weather_cache", fetch_fn=fake_fetch, sleep_s=0.0)
    r1 = c.fetch_archive_hourly_precip(40.8128, -74.0742, "2021-09-12", "2021-09-12")
    r2 = c.fetch_archive_hourly_precip(40.8128, -74.0742, "2021-09-12", "2021-09-12")
    assert r1 == r2
    assert len(calls) == 1
    assert calls[0][2]["User-Agent"] == nfl13.USER_AGENT
    assert c.cache_hits == 1
    assert c.cache_misses == 1
    # Verify cache file actually written on disk
    assert len(list((tmp_path / "weather_cache").glob("*.json"))) == 1
