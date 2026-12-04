"""tests/test_grade.py: Unit tests for grade.py verdict logic and bars.
"""

import json
import os
import pandas as pd
import pytest

from grade import run_grading


@pytest.fixture
def grading_fixture(tmp_path):
    """Create a minimal mock environment for grading evaluation."""
    workdir = tmp_path / "grade_test"
    workdir.mkdir()
    data_dir = workdir / "data"
    data_dir.mkdir()

    # Generate 400 primary cases across 20 game dates
    # Base rate of sits = 30% (120 sits, 280 plays)
    dates = [f"2022-01-{d:02d}" for d in range(1, 21)]
    cases = []
    box_rows = []
    officials_rows = []

    for i in range(400):
        player = f"Player {i}"
        gid = f"game-{i}"
        g_date = dates[i % len(dates)]
        team = f"TM{i % 10}"
        opp = f"OP{i % 10}"
        is_sit = (i < 120)  # first 120 are sits

        cases.append({
            "player": player,
            "rotowire_id": 1000 + i,
            "game_id": gid,
            "game_date": g_date,
            "team_abbr": team,
            "opponent_abbr": opp,
            "matchup": f"{team}@{opp}",
            "item_date": g_date,
            "item_headline": "Availability update",
            "item_body": "Status report",
            "n_items_window": 1,
        })

        # Boxscore row for the sitter/player
        box_rows.append({
            "game_id": gid,
            "season_year": 2022,
            "season_type": "Regular Season",
            "date": g_date,
            "name": player,
            "team_abbr": team,
            "played": not is_sit,
            "minutes": "0:00" if is_sit else "30:00",
            "points": 0 if is_sit else 20,
            "field_goals_attempted": 0 if is_sit else 15,
            "free_throws_attempted": 0 if is_sit else 5,
            "assists": 0 if is_sit else 5,
        })

        # Teammate 1 (Absorber) for this game
        tm_name = f"Teammate_{gid}_1"
        box_rows.append({
            "game_id": gid,
            "season_year": 2022,
            "season_type": "Regular Season",
            "date": g_date,
            "name": tm_name,
            "team_abbr": team,
            "played": True,
            "minutes": "35:00",  # extra minutes
            "points": 25,
            "field_goals_attempted": 18,
            "free_throws_attempted": 6,
            "assists": 6,
        })

        # Prior played games for teammate to establish baseline (~25 min, 15 pts)
        for g_prev in range(8):
            box_rows.append({
                "game_id": f"prior-game-{gid}-{g_prev}",
                "season_year": 2022,
                "season_type": "Regular Season",
                "date": "2021-12-01",
                "name": tm_name,
                "team_abbr": team,
                "played": True,
                "minutes": "25:00",
                "points": 15,
                "field_goals_attempted": 12,
                "free_throws_attempted": 4,
                "assists": 4,
            })

        # Officials row if sit
        if is_sit:
            # Report Out on game date
            officials_rows.append({
                "report_ts_et": pd.Timestamp(f"{g_date} 10:00:00", tz="America/New_York"),
                "game_date": g_date,
                "player": player,
                "team": team,
                "status": "Out",
                "reason": "Injury",
            })

    frame_csv = str(workdir / "frame_primary.csv")
    box_csv = str(data_dir / "player_boxscores_master.csv")
    off_parquet = str(workdir / "officials.parquet")

    pd.DataFrame(cases).to_csv(frame_csv, index=False)
    pd.DataFrame(box_rows).to_csv(box_csv, index=False)
    pd.DataFrame(officials_rows).to_parquet(off_parquet, index=False)

    return str(workdir), frame_csv, box_csv, off_parquet


def test_verdict_unmeasurable_on_high_abstentions(grading_fixture):
    workdir, frame_csv, box_csv, off_parquet = grading_fixture

    # Write answers where > 33.9% abstain (say 50% abstentions)
    answers_path = os.path.join(workdir, "answers_abstain.jsonl")
    df_frame = pd.read_csv(frame_csv)
    with open(answers_path, "w") as f:
        for i, r in enumerate(df_frame.itertuples()):
            abstained = (i % 2 == 0)  # 50% abstained
            rec = {
                "frame_key": f"{r.player}|{r.game_id}",
                "input_hash": f"hash-{i}",
                "p_sit": 0.10 if not abstained else None,
                "abstained": abstained,
            }
            f.write(json.dumps(rec) + "\n")

    results = run_grading(
        frame_csv=frame_csv,
        answers_jsonl=answers_path,
        officials_parquet=off_parquet,
        boxscores_csv=box_csv,
        output_dir=workdir,
    )

    assert results["metadata"]["is_excess_abstentions"] is True
    assert results["verdicts"]["claim_a_binary_accuracy"] == "UNMEASURABLE"
    assert results["verdicts"]["claim_b_lead_time"] == "UNMEASURABLE"
    assert results["verdicts"]["claim_c_absorber_effect"] == "UNMEASURABLE"


def test_verdict_kill_on_negative_log_loss_gain(grading_fixture):
    workdir, frame_csv, box_csv, off_parquet = grading_fixture

    # Write answers that anti-predict outcomes (Arm T signature: negative calibration gain)
    # Give high P_sit to players who played, and low P_sit to sits
    answers_path = os.path.join(workdir, "answers_kill.jsonl")
    df_frame = pd.read_csv(frame_csv)
    with open(answers_path, "w") as f:
        for i, r in enumerate(df_frame.itertuples()):
            # First 120 are realized sits; predict 0.05 for them
            # Last 280 are plays; predict 0.95 for them
            p_sit = 0.05 if i < 120 else 0.95
            rec = {
                "frame_key": f"{r.player}|{r.game_id}",
                "input_hash": f"hash-{i}",
                "p_sit": p_sit,
                "abstained": False,
            }
            f.write(json.dumps(rec) + "\n")

    results = run_grading(
        frame_csv=frame_csv,
        answers_jsonl=answers_path,
        officials_parquet=off_parquet,
        boxscores_csv=box_csv,
        output_dir=workdir,
    )

    assert results["claim_a"]["calibration_gain_nats"] < 0.000
    assert results["verdicts"]["claim_a_binary_accuracy"] == "KILL"


def test_verdict_pass_path(grading_fixture):
    workdir, frame_csv, box_csv, off_parquet = grading_fixture

    # Write answers that accurately predict sits
    # 120 realized sits: predict 0.90 for 110 of them (true positives with P_sit >= 0.50)
    # 280 realized plays: predict 0.05 for them
    answers_path = os.path.join(workdir, "answers_pass.jsonl")
    phase2_path = os.path.join(workdir, "answers_items_pass.jsonl")

    df_frame = pd.read_csv(frame_csv)
    with open(answers_path, "w") as f:
        for i, r in enumerate(df_frame.itertuples()):
            if i < 110:
                p_sit = 0.92
            elif i < 120:
                p_sit = 0.10
            else:
                p_sit = 0.04
            rec = {
                "frame_key": f"{r.player}|{r.game_id}",
                "input_hash": f"hash-{i}",
                "p_sit": p_sit,
                "abstained": False,
            }
            f.write(json.dumps(rec) + "\n")

    # Phase 2 signal dates: signal date = game_date - 1 day -> lead = 1 day
    with open(phase2_path, "w") as f:
        for i in range(110):
            r = df_frame.iloc[i]
            g_dt = pd.Timestamp(r["game_date"])
            sig_date = (g_dt - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            rec = {
                "frame_key": f"{r['player']}|{r['game_id']}",
                "input_hash": f"hash-p2-{i}",
                "item_date": sig_date,
                "p_sit": 0.90,
                "abstained": False,
            }
            f.write(json.dumps(rec) + "\n")

    results = run_grading(
        frame_csv=frame_csv,
        answers_jsonl=answers_path,
        officials_parquet=off_parquet,
        boxscores_csv=box_csv,
        phase2_jsonl=phase2_path,
        output_dir=workdir,
    )

    # Claim (a) should pass
    assert results["claim_a"]["calibration_gain_nats"] > 0.010
    assert results["claim_a"]["cr1_one_sided_test"]["p_value"] < 0.05
    assert results["verdicts"]["claim_a_binary_accuracy"] == "PASS"

    # Claim (b) should pass (110 true positives, lead = 1 day)
    assert results["claim_b"]["share_lead_ge_1_day"] >= 0.50
    assert results["claim_b"]["median_lead_days"] >= 1.0
    assert results["verdicts"]["claim_b_lead_time"] == "PASS"

    # Claim (c) should pass (absorbers got +10 min, +10 pts over baseline)
    assert results["claim_c"]["early_flagged"]["minutes_delta_mean"] >= 2.0
    assert results["claim_c"]["early_flagged"]["minutes_delta_95_ci"][0] > 0
    assert results["verdicts"]["claim_c_absorber_effect"] == "PASS"


def test_claim_c_et_order_key_and_official_alignment(tmp_path):
    """SPEC Amendment requirement for grade.py:

    1. Map every box row's game to (et_date, master_date, game_id) order key via game_et_dates.csv.
    2. Confirmed-sit window filter uses et_date in [WINDOW_START, WINDOW_END].
    3. Baseline history ordering and 'before g' cut use the order key (strictly smaller key = before).
    4. Officials keyed by ET game_date align with frame ET game_date.
    """
    workdir = tmp_path / "et_grade_test"
    workdir.mkdir()
    data_dir = workdir / "data"
    data_dir.mkdir()

    # ET date mapping: G1 on 2021-10-21 (master 2021-10-22), G_prior on 2021-10-19 (master 2021-10-20)
    et_dates = [
        {"game_id": "game-prior", "master_date": "2021-10-20", "et_date": "2021-10-19", "matchup": "BOS@PHI", "match_kind": "exact", "game_time_et": "7:30 PM"},
        {"game_id": "game-current", "master_date": "2021-10-22", "et_date": "2021-10-21", "matchup": "BOS@PHI", "match_kind": "exact", "game_time_et": "7:30 PM"},
    ]
    et_csv = str(data_dir / "game_et_dates.csv")
    pd.DataFrame(et_dates).to_csv(et_csv, index=False)

    # Primary frame carrying ET game_date 2021-10-21
    frame_rows = [{
        "player": "Dave Davis",
        "rotowire_id": 301,
        "game_id": "game-current",
        "game_date": "2021-10-21",
        "master_date": "2021-10-22",
        "team_abbr": "BOS",
        "opponent_abbr": "PHI",
        "matchup": "BOS@PHI",
        "item_date": "2021-10-20",
        "item_headline": "Out",
        "item_body": "Sidelined",
        "n_items_window": 1,
    }]
    frame_csv = str(workdir / "frame_primary.csv")
    pd.DataFrame(frame_rows).to_csv(frame_csv, index=False)

    # Answers: high sit probability
    answers_path = str(workdir / "answers.jsonl")
    with open(answers_path, "w") as f:
        f.write(json.dumps({
            "frame_key": "Dave Davis|game-current",
            "input_hash": "hash-dd",
            "p_sit": 0.95,
            "abstained": False,
        }) + "\n")

    # Officials: keyed by ET date 2021-10-21
    off_parquet = str(workdir / "officials.parquet")
    pd.DataFrame([{
        "report_ts_et": pd.Timestamp("2021-10-21 11:00:00", tz="America/New_York"),
        "game_date": "2021-10-21",
        "player": "Dave Davis",
        "team": "BOS",
        "status": "Out",
        "reason": "Rest",
    }]).to_parquet(off_parquet, index=False)

    # Boxscores:
    # 1. Dave Davis sat in game-current (master_date 2021-10-22, et_date 2021-10-21)
    # 2. Teammate played in game-prior (et_date 2021-10-19) -> establishes baseline 20 min
    # 3. Teammate played in game-current (et_date 2021-10-21) -> played 30 min (delta +10 min)
    box_rows = [
        # Sitter
        {"game_id": "game-current", "season_year": 2022, "season_type": "Regular Season", "date": "2021-10-22", "team_abbr": "BOS", "name": "Dave Davis", "played": False, "minutes": "0:00", "points": 0, "field_goals_attempted": 0, "free_throws_attempted": 0, "assists": 0},
        # Teammate in current game
        {"game_id": "game-current", "season_year": 2022, "season_type": "Regular Season", "date": "2021-10-22", "team_abbr": "BOS", "name": "Evan Evans", "played": True, "minutes": "30:00", "points": 20, "field_goals_attempted": 14, "free_throws_attempted": 4, "assists": 4},
        # Teammate in prior game
        {"game_id": "game-prior", "season_year": 2022, "season_type": "Regular Season", "date": "2021-10-20", "team_abbr": "BOS", "name": "Evan Evans", "played": True, "minutes": "20:00", "points": 10, "field_goals_attempted": 8, "free_throws_attempted": 2, "assists": 2},
    ]
    box_csv = str(data_dir / "player_boxscores_master.csv")
    pd.DataFrame(box_rows).to_csv(box_csv, index=False)

    results = run_grading(
        frame_csv=frame_csv,
        answers_jsonl=answers_path,
        officials_parquet=off_parquet,
        boxscores_csv=box_csv,
        output_dir=str(workdir),
        et_dates_csv=et_csv,
    )

    # Check that Dave Davis was identified as confirmed sit using ET date alignment with officials
    assert results["claim_c"]["all_confirmed_sits_selection_check"]["n_absorber_observations"] == 1
    abs_obs = results["claim_c"]["all_confirmed_sits_selection_check"]
    # Teammate baseline: 20 min in prior game; current: 30 min -> delta = +10.0 min
    assert abs_obs["minutes_delta_mean"] == pytest.approx(10.0)
    assert abs_obs["points_delta_mean"] == pytest.approx(10.0)
