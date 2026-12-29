"""Offline unit tests for B-V2 volatility normalization persistence test.

Zero network / GCS access: all BettingPros and nflverse frames are synthetic.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
PKG_DIR = HERE.parent
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import b_v2_volatility as bv2  # noqa: E402


# ---- Synthetic frame builders ----------------------------------------------------------

def _make_bp_panel(
    game_dates: list[str],
    players: list[tuple[str, str, str, str]],  # (name, team, away, home)
    lines: dict[tuple[str, str], float],
) -> pd.DataFrame:
    rows = []
    for gi, (gd, (name, team, away, home)) in enumerate(
        (gd, p) for gd in game_dates for p in players
    ):
        base = lines[(gd, name)]
        # Two sportsbooks quoting both over/under, plus open + consensus + alt line.
        for side in ("over", "under"):
            rows.append(
                {
                    "date": gd,
                    "event_id": f"ev_{gd}_{away}_{home}",
                    "player": name,
                    "team": team,
                    "away": away,
                    "home": home,
                    "line": base,
                    "side": side,
                    "book": "FanDuel",
                    "book_kind": "book",
                    "is_main": True,
                    "is_open": False,
                    "updated": f"{gd}T17:00:00Z",
                }
            )
            rows.append(
                {
                    "date": gd,
                    "event_id": f"ev_{gd}_{away}_{home}",
                    "player": name,
                    "team": team,
                    "away": away,
                    "home": home,
                    "line": base + 2.0,
                    "side": side,
                    "book": "DraftKings",
                    "book_kind": "book",
                    "is_main": True,
                    "is_open": False,
                    "updated": f"{gd}T17:00:00Z",
                }
            )
        # Stale earlier quote that should lose to latest updated.
        rows.append(
            {
                "date": gd,
                "event_id": f"ev_{gd}_{away}_{home}",
                "player": name,
                "team": team,
                "away": away,
                "home": home,
                "line": base + 50.0,
                "side": "over",
                "book": "FanDuel",
                "book_kind": "book",
                "is_main": True,
                "is_open": False,
                "updated": f"{gd}T12:00:00Z",
            }
        )
        # Excluded rows: consensus, open, non-main alt line.
        rows.append(
            {
                "date": gd,
                "event_id": f"ev_{gd}_{away}_{home}",
                "player": name,
                "team": team,
                "away": away,
                "home": home,
                "line": 999.0,
                "side": "over",
                "book": "Consensus",
                "book_kind": "consensus",
                "is_main": True,
                "is_open": False,
                "updated": f"{gd}T18:00:00Z",
            }
        )
        rows.append(
            {
                "date": gd,
                "event_id": f"ev_{gd}_{away}_{home}",
                "player": name,
                "team": team,
                "away": away,
                "home": home,
                "line": 888.0,
                "side": "over",
                "book": "FanDuel",
                "book_kind": "open",
                "is_main": True,
                "is_open": True,
                "updated": f"{gd}T08:00:00Z",
            }
        )
        rows.append(
            {
                "date": gd,
                "event_id": f"ev_{gd}_{away}_{home}",
                "player": name,
                "team": team,
                "away": away,
                "home": home,
                "line": 777.0,
                "side": "over",
                "book": "FanDuel",
                "book_kind": "book",
                "is_main": False,
                "is_open": False,
                "updated": f"{gd}T18:00:00Z",
            }
        )
    return pd.DataFrame(rows)


def _make_synthetic_season(
    *,
    n_players: int,
    stat_col: str,
    persistent: bool,
    seed: int,
    n_games_per_half: int = 7,
    season_year: int = 2024,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate paired synthetic BP main-line rows and nflverse actuals frames."""
    rng = np.random.default_rng(seed)
    h1_weeks = list(range(1, 1 + n_games_per_half))
    h2_weeks = list(range(10, 10 + n_games_per_half))
    all_weeks = h1_weeks + h2_weeks

    bp_rows = []
    act_rows = []
    for p_idx in range(n_players):
        pname = f"Player {p_idx:03d}"
        pid = f"00-{p_idx:07d}"
        team = "KC" if p_idx % 2 == 0 else "BUF"
        opp = "BUF" if team == "KC" else "KC"
        base_line = 10.0 + (p_idx % 10) * 10.0
        # Latent persistent volatility scale across both halves vs independent per-half noise.
        if persistent:
            scale_h1 = float(np.exp(rng.normal(0.0, 0.85)))
            scale_h2 = scale_h1 * float(np.exp(rng.normal(0.0, 0.15)))
        else:
            scale_h1 = float(np.exp(rng.normal(0.0, 0.85)))
            scale_h2 = float(np.exp(rng.normal(0.0, 0.85)))
        lean_h1 = float(rng.normal(0.0, 5.0))
        lean_h2 = float(rng.normal(0.0, 5.0))

        for w in all_weeks:
            month = 9 + (w - 1) // 4
            day = 1 + ((w - 1) % 4) * 7
            gd = f"{season_year}-{month:02d}-{day:02d}"
            gid = f"{season_year}_{w:02d}_{opp}_{team}"
            line_val = float(base_line + rng.normal(0.0, 1.5))
            is_h1 = w <= 9
            lean = lean_h1 if is_h1 else lean_h2
            sc = scale_h1 if is_h1 else scale_h2
            # Alternate +/- sign deterministically with jitter so lean stays centered
            # and within-half mean |swing| tightly reflects sc.
            sign = 1.0 if (w + p_idx) % 2 == 0 else -1.0
            actual_val = line_val + lean + sign * (4.0 * sc + abs(float(rng.normal(0.0, 0.5))))
            bp_rows.append(
                {
                    "date": gd,
                    "event_id": gid,
                    "player": pname,
                    "team": team,
                    "away": opp,
                    "home": team,
                    "line": line_val,
                    "side": "over",
                    "book": "FanDuel",
                    "book_kind": "book",
                    "is_main": True,
                    "is_open": False,
                    "updated": f"{gd}T17:00:00Z",
                }
            )
            act_rows.append(
                {
                    "season": season_year,
                    "week": w,
                    "game_id": gid,
                    "game_date": gd,
                    "team_norm": team,
                    "player_id": pid,
                    "player_key": pid,
                    "player_name": pname,
                    "player_norm": bv2.normalize_player_name(pname),
                    stat_col: actual_val,
                }
            )
    return pd.DataFrame(bp_rows), pd.DataFrame(act_rows)


# ---- Unit tests ------------------------------------------------------------------------

def test_bp_closing_main_line_aggregation_and_filtering():
    bp = _make_bp_panel(
        ["2024-09-08"],
        [("Patrick Mahomes II", "KC", "BAL", "KC")],
        {("2024-09-08", "Patrick Mahomes II"): 260.0},
    )
    out = bv2.aggregate_bp_closing_main_lines(bp)
    assert len(out) == 1
    row = out.iloc[0]
    # FanDuel latest=260.0, DraftKings=262.0 -> median across books = 261.0.
    assert row["line"] == pytest.approx(261.0)
    assert row["n_books"] == 2
    assert row["player_norm"] == "patrick mahomes"


def test_join_event_pair_fallback_handles_stale_team():
    lines = pd.DataFrame(
        [
            {
                "game_date": "2024-09-08",
                "event_id": "e1",
                "player_norm": "davante adams",
                "player_raw": "Davante Adams",
                "team_norm": "NYJ",  # stale current team
                "away_norm": "LV",
                "home_norm": "LAC",
                "line": 65.5,
                "n_books": 4,
            }
        ]
    )
    actuals = pd.DataFrame(
        [
            {
                "game_date": "2024-09-08",
                "team_norm": "LV",
                "player_norm": "davante adams",
                "game_id": "2024_01_LV_LAC",
                "week": 1,
                "player_id": "00-0031381",
                "receiving_yards": 59.0,
            }
        ]
    )
    matched, stats = bv2.join_lines_to_actuals(lines, actuals, actual_col="receiving_yards")
    assert len(matched) == 1
    assert stats["matched_exact_team"] == 0
    assert stats["matched_event_pair_fallback"] == 1
    assert stats["miss_rate"] == 0.0
    assert matched.iloc[0]["player_key"] == "00-0031381"


def test_lean_removal_exact():
    # Two players, each with constant residual offset (pure lean) + symmetric swing.
    # Player A: lean=+10, swings=[-2, +2, -2, +2, -2, +2] -> |swing|=2
    # Player B: lean=-100, swings=[-6, +6, -6, +6, -6, +6] -> |swing|=6
    # All lines identical -> single bin, expected_swing = mean(2, 6) = 4.0
    # Normalized |swing|: A -> 0.5, B -> 1.5
    rows = []
    for i in range(6):
        s = -1 if i % 2 == 0 else 1
        rows.append({"player_key": "A", "line": 50.0, "actual": 50.0 + 10.0 + 2.0 * s})
        rows.append({"player_key": "B", "line": 50.0, "actual": 50.0 - 100.0 + 6.0 * s})
    vol, diag = bv2.compute_half_volatility(pd.DataFrame(rows), n_bins=10)
    assert diag["n_bins_used"] == 1
    assert diag["n_zero_expected_swing_rows"] == 0
    by_p = vol.set_index("player_key")
    assert by_p.loc["A", "lean_p"] == pytest.approx(10.0)
    assert by_p.loc["B", "lean_p"] == pytest.approx(-100.0)
    assert by_p.loc["A", "v_p"] == pytest.approx(0.5)
    assert by_p.loc["B", "v_p"] == pytest.approx(1.5)


def test_bin_normalization_and_zero_expected_swing_guard():
    # Two line levels with completely different swing scales.
    # Low bin (line=10): swings +/- 2 -> expected_swing = 2 -> |norm| = 1.0
    # High bin (line=100): swings +/- 20 -> expected_swing = 20 -> |norm| = 1.0
    # So bin normalization equalizes volatility across volume levels!
    rows = []
    for p, line_v, amp in [("LOW", 10.0, 2.0), ("HIGH", 100.0, 20.0)]:
        for i in range(6):
            s = -1 if i % 2 == 0 else 1
            rows.append({"player_key": p, "line": line_v, "actual": line_v + amp * s})
    vol, diag = bv2.compute_half_volatility(pd.DataFrame(rows), n_bins=2)
    assert diag["n_bins_used"] == 2
    by_p = vol.set_index("player_key")
    assert by_p.loc["LOW", "v_p"] == pytest.approx(1.0)
    assert by_p.loc["HIGH", "v_p"] == pytest.approx(1.0)

    # Zero-variance degenerate bin should not divide by zero or crash.
    zero_rows = pd.DataFrame(
        [{"player_key": "Z", "line": 20.0, "actual": 25.0} for _ in range(6)]
    )
    zvol, zdiag = bv2.compute_half_volatility(zero_rows, n_bins=5)
    assert zdiag["n_zero_expected_swing_rows"] == 6
    assert pd.isna(zvol.loc[0, "v_p"])


def test_qualifying_player_filter_min_games_each_half():
    # Player Q has 6 games in H1 and 6 games in H2 -> qualifies.
    # Player M has 6 games in H1 and 5 games in H2 -> excluded.
    # Player W19 is in week 19 (playoffs) -> ignored.
    rows = []
    for w in [1, 2, 3, 4, 5, 6, 10, 11, 12, 13, 14, 15]:
        s = -1 if w % 2 == 0 else 1
        rows.append(
            {"player_key": "Q", "game_id": f"gQ_{w}", "week": w, "line": 50.0, "actual": 50.0 + 3.0 * s}
        )
    for w in [1, 2, 3, 4, 5, 6, 10, 11, 12, 13, 14]:
        s = -1 if w % 2 == 0 else 1
        rows.append(
            {"player_key": "M", "game_id": f"gM_{w}", "week": w, "line": 50.0, "actual": 50.0 + 8.0 * s}
        )
    rows.append({"player_key": "M", "game_id": "gM_19", "week": 19, "line": 50.0, "actual": 60.0})

    paired, diag = bv2.build_split_half_table(pd.DataFrame(rows), min_games_per_half=6)
    assert list(paired["player_key"]) == ["Q"]
    assert diag["n_players_any_half"] == 2
    assert diag["n_qualifying_players"] == 1
    assert diag["half1"]["n_players"] == 1
    assert diag["half2"]["n_players"] == 1


def test_spearman_matches_scipy_including_ties():
    scipy_stats = pytest.importorskip("scipy.stats")
    x = [1.0, 2.0, 2.0, 4.0, 5.0, 5.0, 5.0, 9.0, 10.0]
    y = [2.0, 1.0, 3.0, 4.0, 4.0, 6.0, 5.0, 8.0, 12.0]
    got = bv2.spearman_corr(x, y)
    exp = float(scipy_stats.spearmanr(x, y).statistic)
    assert got == pytest.approx(exp, abs=1e-12)


def test_bootstrap_determinism_and_one_sided_pvalue():
    rng = np.random.default_rng(7)
    x = rng.normal(size=80)
    y = 0.7 * x + rng.normal(scale=0.5, size=80)
    r1 = bv2.paired_correlation_bootstrap(x, y, lb_null=0.10, n_boot=400, seed=12345)
    r2 = bv2.paired_correlation_bootstrap(x, y, lb_null=0.10, n_boot=400, seed=12345)
    assert r1 == r2
    assert r1["spearman"]["point"] > 0.5
    assert r1["spearman"]["lb_95_one_sided"] > 0.10
    assert r1["spearman"]["p_raw_gt_lb"] < 0.01

    # Pure noise should not pass LB > 0.10.
    x2 = rng.normal(size=80)
    y2 = rng.normal(size=80)
    rn = bv2.paired_correlation_bootstrap(x2, y2, lb_null=0.10, n_boot=400, seed=99)
    assert rn["spearman"]["p_raw_gt_lb"] > 0.05


def test_holm_bonferroni_m8_vs_m_tested():
    # With 7 valid tests + 1 None ('targets'), p_raw = 0.0065:
    #   m_tested = 7 -> threshold = 0.05 / 7 = 0.00714 -> REJECT
    #   m_prereg = 8 -> threshold = 0.05 / 8 = 0.00625 -> DO NOT REJECT
    p_map = {
        "pass_yds": 0.0065,
        "rush_yds": 0.40,
        "rec_yds": 0.50,
        "receptions": 0.60,
        "pass_attempts": 0.70,
        "completions": 0.80,
        "rush_attempts": 0.90,
        "targets": None,
    }
    tested, fixed_m = bv2._apply_holm_with_preregistered_m(p_map, m_preregistered=8, alpha=0.05)
    assert tested["pass_yds"]["reject"] is True
    assert fixed_m["pass_yds"]["reject"] is False
    assert fixed_m["pass_yds"]["p_adj"] == pytest.approx(0.0065 * 8)
    assert fixed_m["targets"] == {"p_raw": None, "p_adj": None, "reject": False, "rank": None}


def test_end_to_end_verdict_branches(tmp_path: Path):
    """Covers PASS->S2 PASS, PASS->S2 FAIL, FAIL, UNGRADED_UNDER_40, UNGRADED_NO_BP_SERIES."""
    s1_bp: dict[str, pd.DataFrame] = {}
    s2_bp: dict[str, pd.DataFrame] = {}
    s1_act_parts: list[pd.DataFrame] = []
    s2_act_parts: list[pd.DataFrame] = []

    # Family 1 (pass_yds): persistent in S1 AND S2 -> REPLICATED_ELIGIBLE_FOR_STORE
    bp1, act1 = _make_synthetic_season(
        n_players=50, stat_col="passing_yards", persistent=True, seed=101, season_year=2024
    )
    bp2, act2 = _make_synthetic_season(
        n_players=50, stat_col="passing_yards", persistent=True, seed=201, season_year=2025
    )
    s1_bp["nfl/props/passing-yards"] = bp1
    s2_bp["nfl/props/passing-yards"] = bp2
    s1_act_parts.append(act1)
    s2_act_parts.append(act2)

    # Family 2 (rush_yds): persistent in S1, noise in S2 -> CANDIDATE_PERSISTENT_S2_FAIL
    bp1, act1 = _make_synthetic_season(
        n_players=50, stat_col="rushing_yards", persistent=True, seed=102, season_year=2024
    )
    bp2, act2 = _make_synthetic_season(
        n_players=50, stat_col="rushing_yards", persistent=False, seed=202, season_year=2025
    )
    s1_bp["nfl/props/rushing-yards"] = bp1
    s2_bp["nfl/props/rushing-yards"] = bp2
    s1_act_parts.append(act1)
    s2_act_parts.append(act2)

    # Family 3 (rec_yds): noise in S1 -> FAIL (S2 NOT_RUN)
    bp1, act1 = _make_synthetic_season(
        n_players=50, stat_col="receiving_yards", persistent=False, seed=103, season_year=2024
    )
    s1_bp["nfl/props/receiving-yards"] = bp1
    s1_act_parts.append(act1)

    # Family 4 (receptions): only 25 players -> UNGRADED_UNDER_40
    bp1, act1 = _make_synthetic_season(
        n_players=25, stat_col="receptions", persistent=True, seed=104, season_year=2024
    )
    s1_bp["nfl/props/receptions"] = bp1
    s1_act_parts.append(act1)

    # Families 5-7: noise in S1 (quick fill)
    for idx, (series, col) in enumerate(
        [
            ("nfl/props/passing-attempts", "attempts"),
            ("nfl/props/passing-completions", "completions"),
            ("nfl/props/rushing-attempts", "carries"),
        ],
        start=5,
    ):
        bp1, act1 = _make_synthetic_season(
            n_players=45, stat_col=col, persistent=False, seed=100 + idx, season_year=2024
        )
        s1_bp[series] = bp1
        s1_act_parts.append(act1)

    # Merge synthetic actuals per player/week/season (distinct stat columns don't collide).
    def _combine_actuals(parts: list[pd.DataFrame]) -> pd.DataFrame:
        key_cols = ["season", "week", "game_id", "game_date", "team_norm", "player_id", "player_key", "player_name", "player_norm"]
        out = parts[0]
        for p in parts[1:]:
            val_cols = [c for c in p.columns if c not in key_cols]
            out = out.merge(p[key_cols + val_cols], on=key_cols, how="outer")
        return out

    s1_act = _combine_actuals(s1_act_parts)
    s2_act = _combine_actuals(s2_act_parts)

    def fake_bp_loader(series_id: str, start: str, end: str):
        if series_id == "nfl/props/targets":
            return None, "MISSING_IN_MANIFEST"
        store = s1_bp if start.startswith("2024") else s2_bp
        if series_id not in store:
            return pd.DataFrame(), "EMPTY_IN_WINDOW"
        return store[series_id], "OK"

    def fake_actuals_loader(season: int, start: str, end: str):
        df = s1_act if season == 2024 else s2_act
        return df, {"season": season, "rows_in_window": int(len(df)), "window": [start, end]}

    result = bv2.run_study(
        bp_loader=fake_bp_loader,
        actuals_loader=fake_actuals_loader,
        n_boot=400,
        seed=20261229,
    )

    assert result["scope"] == "NFL only"
    assert result["paired_superiority_over_current"] == "NOT_APPLICABLE"
    assert result["m_preregistered"] == 8
    assert result["holm_summary"]["m_tested"] == 6  # 7 loaded minus receptions (<40)
    assert result["config"]["split_half"]["half1_weeks"] == [1, 9]
    assert result["config"]["split_half"]["half2_weeks"] == [10, 18]

    by_id = {r["family_id"]: r for r in result["families"]}
    assert by_id["pass_yds"]["season1_tag"] == "CANDIDATE_PERSISTENT"
    assert by_id["pass_yds"]["season2_replication"]["status"] == "PASS"
    assert by_id["pass_yds"]["final_tag"] == "REPLICATED_ELIGIBLE_FOR_STORE"

    assert by_id["rush_yds"]["season1_tag"] == "CANDIDATE_PERSISTENT"
    assert by_id["rush_yds"]["season2_replication"]["status"] == "FAIL"
    assert by_id["rush_yds"]["final_tag"] == "CANDIDATE_PERSISTENT_S2_FAIL"

    assert by_id["rec_yds"]["season1_verdict"] == "FAIL"
    assert by_id["rec_yds"]["season2_replication"]["status"] == "NOT_RUN_SEASON1_NONPASS"
    assert by_id["rec_yds"]["final_tag"] == "FAIL"

    assert by_id["receptions"]["n_qualifying_players"] == 25
    assert by_id["receptions"]["season1_verdict"] == "UNGRADED_UNDER_40"
    assert by_id["receptions"]["final_tag"] == "UNGRADED_UNDER_40"

    assert by_id["targets"]["bp_load_status"] == "MISSING_IN_MANIFEST"
    assert by_id["targets"]["final_tag"] == "UNGRADED_NO_BP_SERIES"

    # Confirm JSON serializability and readable summary.
    out_file = tmp_path / "b_v2_result.json"
    out_file.write_text(json.dumps(result, indent=2), encoding="utf-8")
    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert len(loaded["families"]) == 8
    text = bv2.format_summary(result)
    assert "NFL only" in text
    assert "REPLICATED_ELIGIBLE_FOR_STORE" in text
