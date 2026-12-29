"""Offline unit tests for B-V1 (NFL snap-share totals-over-window vs mean-of-pct).

Zero network, zero GCS access.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

AUDIT_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = AUDIT_DIR.parents[1]
for p in (str(AUDIT_DIR), str(REPO_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import b_v1_snapshare as bv1  # noqa: E402
from nfl.features.props_features import add_trailing  # noqa: E402


def _make_team_rows(
    game_id: str,
    season: int,
    week: int,
    team: str,
    team_snaps: int,
    skill_players: list[tuple[str, str, int]],
    *,
    game_type: str = "REG",
    include_ol: bool = True,
    round_pct: int | None = None,
) -> list[dict]:
    rows = []
    if include_ol:
        for i in range(2):
            rows.append(
                {
                    "game_id": game_id,
                    "season": season,
                    "week": week,
                    "game_type": game_type,
                    "team": team,
                    "pfr_player_id": f"OL_{team}_{i}",
                    "player": f"OL {i}",
                    "position": "T",
                    "offense_snaps": float(team_snaps),
                    "offense_pct": 1.0,
                }
            )
    for pid, pos, snaps in skill_players:
        pct = snaps / team_snaps
        if round_pct is not None:
            pct = round(pct, round_pct)
        rows.append(
            {
                "game_id": game_id,
                "season": season,
                "week": week,
                "game_type": game_type,
                "team": team,
                "pfr_player_id": pid,
                "player": pid,
                "position": pos,
                "offense_snaps": float(snaps),
                "offense_pct": float(pct),
            }
        )
    return rows


# ---- Team-snaps derivation -------------------------------------------------------------

def test_derive_team_snaps_with_rounding_and_alias():
    rows = []
    # Team game 1: 68 snaps, nflverse 2-decimal rounding, alias OAK -> LV
    rows.extend(
        _make_team_rows(
            "2025_01_OAK_KC",
            2025,
            1,
            "OAK",
            68,
            [("WR1", "WR", 55), ("WR2", "WR", 41), ("RB1", "RB", 36), ("WR4", "WR", 10)],
            include_ol=True,
            round_pct=2,
        )
    )
    # Team game 2: fallback (no player with offense_pct >= 0.5)
    rows.append(
        {
            "game_id": "2025_01_FB_TEST",
            "season": 2025,
            "week": 1,
            "game_type": "REG",
            "team": "BUF",
            "pfr_player_id": "RBX",
            "player": "RBX",
            "position": "RB",
            "offense_snaps": 24.0,
            "offense_pct": 0.40,
        }
    )
    df = pd.DataFrame(rows)
    ts_df, summary = bv1.derive_team_snaps(df)

    lv = ts_df[(ts_df["game_id"] == "2025_01_OAK_KC") & (ts_df["team"] == "LV")].iloc[0]
    assert lv["team_snaps"] == 68.0
    assert lv["used_fallback"] == False  # noqa: E712
    assert lv["n_anchors"] == 5  # 2 OL + WR1 + WR2 + RB1 (WR4 < 0.5 excluded)
    assert lv["est_range"] <= 2.0

    buf = ts_df[(ts_df["game_id"] == "2025_01_FB_TEST") & (ts_df["team"] == "BUF")].iloc[0]
    assert buf["team_snaps"] == 60.0
    assert buf["used_fallback"] == True  # noqa: E712

    assert summary["n_team_games"] == 2
    assert summary["fallback_team_games"] == 1
    assert summary["full_snap_100pct_crosscheck"]["n_team_games_with_100pct_player"] == 1
    assert summary["full_snap_100pct_crosscheck"]["share_exact_match"] == 1.0


# ---- Totals-over-window arithmetic -----------------------------------------------------

def test_totals_over_window_provably_differs_from_mean_pct():
    """Toy example:
      W1: 10 / 40 = 0.25
      W2: 60 / 80 = 0.75
      mean(pct)      = (0.25 + 0.75) / 2 = 0.5000
      sum / sum      = (10 + 60) / (40 + 80) = 70 / 120 = 0.583333...
      delta          = +8.3333pp
    """
    rows = []
    rows.extend(_make_team_rows("G1", 2025, 1, "KC", 40, [("P1", "WR", 10)]))
    rows.extend(_make_team_rows("G2", 2025, 2, "KC", 80, [("P1", "WR", 60)]))
    rows.extend(_make_team_rows("G3", 2025, 3, "KC", 60, [("P1", "WR", 36)]))
    df = pd.DataFrame(rows)
    ts_df, _ = bv1.derive_team_snaps(df)
    pg, pcol = bv1.prepare_player_games(df, ts_df, skill_only=True)

    cand = bv1.snap_share_window_total(pg, player_col=pcol)
    curr = bv1.snap_pct_l5_mean(pg, player_col=pcol)

    # First two rows have < 2 prior appearances -> NaN
    assert math.isnan(cand.iloc[0])
    assert math.isnan(cand.iloc[1])
    assert math.isnan(curr.iloc[0])
    assert math.isnan(curr.iloc[1])

    # Week 3 uses W1 and W2 only
    assert curr.iloc[2] == pytest.approx(0.50, abs=1e-12)
    assert cand.iloc[2] == pytest.approx(70.0 / 120.0, abs=1e-12)
    assert (cand.iloc[2] - curr.iloc[2]) == pytest.approx(1.0 / 12.0, abs=1e-12)


# ---- Window conventions & leakage ------------------------------------------------------

def test_window_shift1_missed_games_cross_season_and_matches_add_trailing():
    rows = []
    # Cross-season: 2024 week 17 & 18 carry into 2025 week 1
    rows.extend(_make_team_rows("2024_17", 2024, 17, "SF", 50, [("P1", "RB", 20)]))  # 0.40
    rows.extend(_make_team_rows("2024_18", 2024, 18, "SF", 70, [("P1", "RB", 42)]))  # 0.60
    # 2025 week 1 (has 2 prior cross-season games!)
    rows.extend(_make_team_rows("2025_01", 2025, 1, "SF", 60, [("P1", "RB", 30)]))   # 0.50
    # Missed weeks 2 & 3 -> appear week 4 (missed games skipped)
    rows.extend(_make_team_rows("2025_04", 2025, 4, "SF", 60, [("P1", "RB", 48)]))   # 0.80
    # Weeks 5, 6, 7 so 6th prior game (2024_17) drops out at week 7
    rows.extend(_make_team_rows("2025_05", 2025, 5, "SF", 50, [("P1", "RB", 35)]))   # 0.70
    rows.extend(_make_team_rows("2025_06", 2025, 6, "SF", 80, [("P1", "RB", 64)]))   # 0.80
    rows.extend(_make_team_rows("2025_07", 2025, 7, "SF", 60, [("P1", "RB", 30)]))   # 0.50
    # Non-REG postseason row and 0-offense-snap ST row must be dropped
    rows.extend(_make_team_rows("2025_20", 2025, 20, "SF", 60, [("P1", "RB", 60)], game_type="POST"))
    rows.append(
        {
            "game_id": "2025_02",
            "season": 2025,
            "week": 2,
            "game_type": "REG",
            "team": "SF",
            "pfr_player_id": "P1",
            "player": "P1",
            "position": "RB",
            "offense_snaps": 0.0,
            "offense_pct": 0.0,
        }
    )

    df = pd.DataFrame(rows)
    ts_df, _ = bv1.derive_team_snaps(df)
    pg, pcol = bv1.prepare_player_games(df, ts_df, reg_only=True, skill_only=True)
    assert len(pg) == 7  # POST and 0-snap rows dropped

    # Unsorted input must produce identical values aligned to original index.
    pg_shuffled = pg.sample(frac=1.0, random_state=42)
    cand_shuf = bv1.snap_share_window_total(pg_shuffled, player_col=pcol)
    curr_shuf = bv1.snap_pct_l5_mean(pg_shuffled, player_col=pcol)
    cand = cand_shuf.reindex(pg.index)
    curr = curr_shuf.reindex(pg.index)

    # Compare curr directly against props_features.add_trailing on rows with >= 2 prior appearances
    tr = add_trailing(pg, pcol, ["offense_pct"], stats=("l5",))
    for i in range(2, len(pg)):
        assert curr.iloc[i] == pytest.approx(tr["offense_pct_l5"].iloc[i], abs=1e-12)

    # 2025 week 1 (index 2) uses 2024_17 (20/50) and 2024_18 (42/70)
    assert cand.iloc[2] == pytest.approx((20 + 42) / (50 + 70), abs=1e-12)
    # 2025 week 4 (index 3) skips missed weeks 2-3; uses 2024_17, 2024_18, 2025_01
    assert cand.iloc[3] == pytest.approx((20 + 42 + 30) / (50 + 70 + 60), abs=1e-12)
    # 2025 week 7 (index 6) uses previous 5 games: 2024_18, 2025_01, 2025_04, 2025_05, 2025_06 (drops 2024_17!)
    assert cand.iloc[6] == pytest.approx((42 + 30 + 48 + 35 + 64) / (70 + 60 + 60 + 50 + 80), abs=1e-12)

    # Leakage check: scramble 2025 week 4's outcomes and confirm rows at/before week 4 are bit-identical.
    df_pert = df.copy()
    mask = (df_pert["game_id"] == "2025_04") & (df_pert["pfr_player_id"] == "P1")
    df_pert.loc[mask, "offense_snaps"] = 5.0
    df_pert.loc[mask, "offense_pct"] = 5.0 / 60.0
    pg_p, _ = bv1.prepare_player_games(df_pert, ts_df, reg_only=True, skill_only=True)
    cand_p = bv1.snap_share_window_total(pg_p, player_col=pcol)
    curr_p = bv1.snap_pct_l5_mean(pg_p, player_col=pcol)
    for i in range(0, 4):  # indices 0..3 are 2024_17, 2024_18, 2025_01, 2025_04
        if math.isnan(cand.iloc[i]):
            assert math.isnan(cand_p.iloc[i])
            assert math.isnan(curr_p.iloc[i])
        else:
            assert cand.iloc[i] == cand_p.iloc[i]
            assert curr.iloc[i] == curr_p.iloc[i]
    # Week 5 (index 4) MUST change (sanity: test has power)
    assert cand.iloc[4] != cand_p.iloc[4]
    assert curr.iloc[4] != curr_p.iloc[4]


# ---- Partial-game check ----------------------------------------------------------------

def test_partial_game_leverage_reduction():
    """On a window containing a short team game, totals-over-window moves strictly less when dropping it."""
    rows = []
    # Build 40 active windows where week 1 is a short 35-snap game at 0.20 and weeks 2-5 are 75-snap games at 0.80
    for p in range(10):
        pid = f"P{p}"
        for w, ts, pct in [(1, 35, 0.20), (2, 75, 0.80), (3, 75, 0.80), (4, 75, 0.80), (5, 75, 0.80), (6, 70, 0.80)]:
            rows.extend(_make_team_rows(f"G_{w}", 2025, w, "DAL", ts, [(pid, "WR", int(round(ts * pct)))]))
    df = pd.DataFrame(rows)
    ts_df, ts_val = bv1.derive_team_snaps(df)
    pg, pcol = bv1.prepare_player_games(df, ts_df)
    win = bv1.compute_window_frame(pg, player_col=pcol)
    active = win[win["week"] == 6].copy()

    pg_check = bv1.evaluate_partial_game_check(
        active,
        team_snaps_median=ts_val["team_snaps_distribution"]["p50"],
        player_col=pcol,
        n_boot=200,
        min_partial_windows=5,
    )
    assert pg_check["n_partial_windows"] == 10
    assert pg_check["mean_leverage_candidate"] < pg_check["mean_leverage_current"]
    assert pg_check["partial_window_mae_diff"] < 0.0
    assert pg_check["verified"] is True

    # Insufficient sample fails verification even when leverage improves
    pg_low_n = bv1.evaluate_partial_game_check(
        active,
        team_snaps_median=ts_val["team_snaps_distribution"]["p50"],
        player_col=pcol,
        n_boot=200,
        min_partial_windows=30,
    )
    assert pg_low_n["verified"] is False


# ---- Verdict branches ------------------------------------------------------------------

def test_verdict_branches():
    # 1. Shift < 5% -> NOT_ADOPTED
    v1 = bv1.determine_verdict(
        {"share_shifted_gt_1pp": 0.049},
        {"overall": {"mae_diff": -0.005, "rmse_diff": -0.005, "mae_diff_ci": {"ci_low": -0.008, "ci_high": -0.002}, "mse_diff_ci": {"ci_low": -0.001, "ci_high": -0.0001}}},
        {"verified": True},
        {"status": "PASS"},
    )
    assert v1["verdict"] == "NOT_ADOPTED"
    assert v1["gates"]["shift_pass"] is False

    # 2. Shift >= 5%, MAE CI excludes 0 improving, downstream NOT_RUN -> PASS_PENDING_DOWNSTREAM
    v2 = bv1.determine_verdict(
        {"share_shifted_gt_1pp": 0.12},
        {"overall": {"mae_diff": -0.003, "rmse_diff": -0.002, "mae_diff_ci": {"ci_low": -0.005, "ci_high": -0.001}, "mse_diff_ci": {"ci_low": -0.0005, "ci_high": 0.0001}}},
        {"verified": False},
        {"status": "NOT_RUN", "reason": "no harness"},
    )
    assert v2["verdict"] == "PASS_PENDING_DOWNSTREAM"
    assert v2["adopt_recommendation"] is False
    assert v2["gates"]["accuracy_branch"] == "IMPROVED_CI_EXCLUDES_ZERO"
    assert "coordinated retrain" in v2["adoption_policy"]
    assert "never an in-place swap" in v2["adoption_policy"]

    # 3. Shift >= 5%, tie within 0.1pp + partial-game verified, downstream NOT_RUN -> PASS_PENDING_DOWNSTREAM
    v3 = bv1.determine_verdict(
        {"share_shifted_gt_1pp": 0.08},
        {"overall": {"mae_diff": -0.0004, "rmse_diff": 0.0002, "mae_diff_ci": {"ci_low": -0.001, "ci_high": 0.0002}, "mse_diff_ci": {"ci_low": -0.0002, "ci_high": 0.0003}}},
        {"verified": True},
        {"status": "NOT_RUN", "reason": "no harness"},
    )
    assert v3["verdict"] == "PASS_PENDING_DOWNSTREAM"
    assert v3["gates"]["accuracy_branch"] == "TIE_WITHIN_0_1PP_PARTIAL_GAME_VERIFIED"

    # 4. Shift >= 5%, tie within 0.1pp WITHOUT partial-game verification -> NOT_ADOPTED
    v4 = bv1.determine_verdict(
        {"share_shifted_gt_1pp": 0.08},
        {"overall": {"mae_diff": -0.0004, "rmse_diff": 0.0002, "mae_diff_ci": {"ci_low": -0.001, "ci_high": 0.0002}, "mse_diff_ci": {"ci_low": -0.0002, "ci_high": 0.0003}}},
        {"verified": False},
        {"status": "PASS"},
    )
    assert v4["verdict"] == "NOT_ADOPTED"
    assert v4["gates"]["accuracy_branch"] == "TIE_WITHIN_0_1PP_PARTIAL_GAME_NOT_VERIFIED"

    # 5. Shift >= 5%, improved, downstream PASS -> ADOPT-RECOMMENDATION
    v5 = bv1.determine_verdict(
        {"share_shifted_gt_1pp": 0.12},
        {"overall": {"mae_diff": -0.003, "rmse_diff": -0.002, "mae_diff_ci": {"ci_low": -0.005, "ci_high": -0.001}, "mse_diff_ci": {"ci_low": -0.0005, "ci_high": -0.0001}}},
        {"verified": True},
        {"status": "PASS"},
    )
    assert v5["verdict"] == "ADOPT-RECOMMENDATION"
    assert v5["adopt_recommendation"] is True

    # 6. Shift >= 5%, improved, downstream FAIL -> NOT_ADOPTED
    v6 = bv1.determine_verdict(
        {"share_shifted_gt_1pp": 0.12},
        {"overall": {"mae_diff": -0.003, "rmse_diff": -0.002, "mae_diff_ci": {"ci_low": -0.005, "ci_high": -0.001}, "mse_diff_ci": {"ci_low": -0.0005, "ci_high": -0.0001}}},
        {"verified": True},
        {"status": "FAIL"},
    )
    assert v6["verdict"] == "NOT_ADOPTED"

    # 7. Shift >= 5%, MAE worsened CI excludes 0 -> NOT_ADOPTED
    v7 = bv1.determine_verdict(
        {"share_shifted_gt_1pp": 0.12},
        {"overall": {"mae_diff": 0.003, "rmse_diff": 0.002, "mae_diff_ci": {"ci_low": 0.001, "ci_high": 0.005}, "mse_diff_ci": {"ci_low": 0.0001, "ci_high": 0.0005}}},
        {"verified": True},
        {"status": "PASS"},
    )
    assert v7["verdict"] == "NOT_ADOPTED"
    assert v7["gates"]["accuracy_branch"] == "WORSENED_CI_EXCLUDES_ZERO"


# ---- End-to-end CLI smoke test ---------------------------------------------------------

def test_cli_end_to_end_offline(tmp_path: Path):
    rows = []
    snap_seq = [40, 80, 45, 78, 50, 72]
    for p in range(6):
        pid = f"P{p}"
        for w, ts in enumerate(snap_seq, start=1):
            # Vary share positively with team snaps so totals-over-window shifts meaningfully
            pct = 0.30 if ts < 60 else 0.75
            rows.extend(_make_team_rows(f"2025_{w:02d}", 2025, w, "PHI", ts, [(pid, "WR", int(round(ts * pct)))]))
    in_path = tmp_path / "snap_counts_2025.parquet"
    pd.DataFrame(rows).to_parquet(in_path, index=False)

    out_dir = tmp_path / "out"
    rc = bv1.main(["--input", str(in_path), "--out", str(out_dir), "--n-boot", "200", "--seed", "7"])
    assert rc == 0

    res_path = out_dir / "b_v1_result.json"
    assert res_path.exists()
    data = json.loads(res_path.read_text())

    assert data["parent_audit_verification"]["verified"] is True
    assert data["step1_shift_distribution"]["n_player_weeks"] == 6 * 4  # weeks 3..6
    assert data["step1_shift_distribution"]["share_shifted_gt_1pp"] > 0.5
    assert data["step2_evaluation"]["overall"]["mae_diff_ci"]["n_clusters"] == 6
    assert data["downstream_prop_logloss"]["status"] == "NOT_RUN"
    assert data["verdict"]["verdict"] in {"PASS_PENDING_DOWNSTREAM", "NOT_ADOPTED"}
    assert "all_offense_positions" in data["sensitivity"]

    # Deterministic rerun
    out_dir2 = tmp_path / "out2"
    rc2 = bv1.main(["--input", str(in_path), "--out", str(out_dir2), "--n-boot", "200", "--seed", "7"])
    assert rc2 == 0
    data2 = json.loads((out_dir2 / "b_v1_result.json").read_text())
    assert data["step1_shift_distribution"] == data2["step1_shift_distribution"]
    assert data["step2_evaluation"] == data2["step2_evaluation"]
    assert data["verdict"] == data2["verdict"]
