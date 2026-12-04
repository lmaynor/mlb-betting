"""tests/test_frame.py: Synthetic slice tests for build_frame logic.
"""

import json
import os
import shutil
import tempfile
import pandas as pd
import pytest

from build_frame import run_build_frame


@pytest.fixture
def synthetic_frame_fixture(tmp_path):
    """Fixture with 2 players and 3 games to assert:

    1. Freshest item selection (max published_date, tie broken by file_order).
    2. New-risk condition excludes continuing absence (player didn't play in previous game).
    """
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    rw_dir = data_dir / "rotowire_parsed"
    rw_dir.mkdir()

    # 1. Games master: 3 regular season games for Team BOS
    # G1: 2022-01-10 (BOS vs MIA)
    # G2: 2022-01-12 (BOS vs NYK)
    # G3: 2022-01-14 (BOS vs PHI)
    games = [
        {"game_id": "game-1", "season_year": 2022, "season_type": "Regular Season", "date": "2022-01-10", "away_abbr": "MIA", "home_abbr": "BOS"},
        {"game_id": "game-2", "season_year": 2022, "season_type": "Regular Season", "date": "2022-01-12", "away_abbr": "NYK", "home_abbr": "BOS"},
        {"game_id": "game-3", "season_year": 2022, "season_type": "Regular Season", "date": "2022-01-14", "away_abbr": "BOS", "home_abbr": "PHI"},
    ]
    pd.DataFrame(games).to_csv(data_dir / "games_master.csv", index=False)

    # 2. Box scores:
    # Player A: played in G1 (True), played in G2 (True), sit in G3 (False)
    # Player B: played in G1 (True), sat in G2 (False) [continuing absence for G3], sat in G3 (False)
    box = [
        # G1
        {"game_id": "game-1", "season_year": 2022, "season_type": "Regular Season", "date": "2022-01-10", "team_abbr": "BOS", "name": "Alice Adams", "played": True, "minutes": "30:00", "points": 20},
        {"game_id": "game-1", "season_year": 2022, "season_type": "Regular Season", "date": "2022-01-10", "team_abbr": "BOS", "name": "Bob Brown", "played": True, "minutes": "25:00", "points": 15},
        # G2
        {"game_id": "game-2", "season_year": 2022, "season_type": "Regular Season", "date": "2022-01-12", "team_abbr": "BOS", "name": "Alice Adams", "played": True, "minutes": "32:00", "points": 22},
        {"game_id": "game-2", "season_year": 2022, "season_type": "Regular Season", "date": "2022-01-12", "team_abbr": "BOS", "name": "Bob Brown", "played": False, "minutes": "0:00", "points": 0},
        # G3
        {"game_id": "game-3", "season_year": 2022, "season_type": "Regular Season", "date": "2022-01-14", "team_abbr": "BOS", "name": "Alice Adams", "played": False, "minutes": "0:00", "points": 0},
        {"game_id": "game-3", "season_year": 2022, "season_type": "Regular Season", "date": "2022-01-14", "team_abbr": "BOS", "name": "Bob Brown", "played": False, "minutes": "0:00", "points": 0},
    ]
    pd.DataFrame(box).to_csv(data_dir / "player_boxscores_master.csv", index=False)

    # 3. Rotowire files:
    # Player A (Alice Adams, rotowire_id 101):
    # Two items in [g-2, g-1] for G3 (dates 2022-01-12 to 2022-01-13):
    # - 2022-01-12: "Questionable with foot soreness" (file_order 0)
    # - 2022-01-13: "Ruled out Friday" (older file_order 1)
    # - 2022-01-13: "Freshest update: Ruled out Friday" (latest file_order 2)
    p_a_records = [
        {"player": "Alice Adams", "rotowire_id": 101, "published_date": "2022-01-12", "headline": "Questionable with soreness", "body": "Questionable for Friday."},
        {"player": "Alice Adams", "rotowire_id": 101, "published_date": "2022-01-13", "headline": "First report on 13th", "body": "Expected to sit."},
        {"player": "Alice Adams", "rotowire_id": 101, "published_date": "2022-01-13", "headline": "Freshest update on 13th", "body": "Ruled out Friday."},
    ]
    with open(rw_dir / "101.jsonl", "w", encoding="utf-8") as f:
        for r in p_a_records:
            f.write(json.dumps(r) + "\n")

    # Player B (Bob Brown, rotowire_id 102):
    # One item in [g-2, g-1] for G3 (2022-01-13):
    p_b_records = [
        {"player": "Bob Brown", "rotowire_id": 102, "published_date": "2022-01-13", "headline": "Still out", "body": "Sidelined with knee injury."},
    ]
    with open(rw_dir / "102.jsonl", "w", encoding="utf-8") as f:
        for r in p_b_records:
            f.write(json.dumps(r) + "\n")

    return str(data_dir), str(tmp_path)


def test_synthetic_frame_builder(synthetic_frame_fixture):
    data_dir, output_dir = synthetic_frame_fixture

    stats = run_build_frame(data_dir=data_dir, output_dir=output_dir)

    df_primary = pd.read_csv(os.path.join(output_dir, "frame_primary.csv"))

    # Player A should be included in primary frame (played G2 before G3)
    # Player B should be EXCLUDED from primary frame (sat in G2 -> continuing absence)
    assert len(df_primary) == 1, f"Expected 1 primary row, got {len(df_primary)}"
    row = df_primary.iloc[0]

    assert row["player"] == "Alice Adams"
    assert row["game_id"] == "game-3"
    assert row["game_date"] == "2022-01-14"
    assert row["n_items_window"] == 3

    # Assert window selection picks the freshest item:
    # Between 2022-01-12 and 2022-01-13, picks 2022-01-13.
    # Between the two items on 2022-01-13, tie is broken by highest file_order ("Freshest update on 13th")
    assert row["item_date"] == "2022-01-13"
    assert row["item_headline"] == "Freshest update on 13th"
    assert "Ruled out" in row["item_body"]

    # Assert stats recorded continuing absence exclusion
    assert stats["excluded_did_not_play_previous_game"] >= 1


def test_et_date_amendment_window_and_order(tmp_path):
    """SPEC Amendment requirement:

    A game with master_date 2021-10-22 / et_date 2021-10-21 gets frame
    game_date 2021-10-21 and a [10-19, 10-20] window.
    """
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    rw_dir = data_dir / "rotowire_parsed"
    rw_dir.mkdir()

    # 1. game_et_dates.csv
    # G1: master 2021-10-19, ET 2021-10-19
    # G2: master 2021-10-22, ET 2021-10-21
    et_dates = [
        {"game_id": "game-g1", "master_date": "2021-10-19", "et_date": "2021-10-19", "matchup": "MIA@BOS", "match_kind": "exact", "game_time_et": "7:30 PM"},
        {"game_id": "game-g2", "master_date": "2021-10-22", "et_date": "2021-10-21", "matchup": "BOS@PHI", "match_kind": "exact", "game_time_et": "7:30 PM"},
    ]
    pd.DataFrame(et_dates).to_csv(data_dir / "game_et_dates.csv", index=False)

    # 2. games_master.csv
    games = [
        {"game_id": "game-g1", "season_year": 2022, "season_type": "Regular Season", "date": "2021-10-19", "away_abbr": "MIA", "home_abbr": "BOS"},
        {"game_id": "game-g2", "season_year": 2022, "season_type": "Regular Season", "date": "2021-10-22", "away_abbr": "BOS", "home_abbr": "PHI"},
    ]
    pd.DataFrame(games).to_csv(data_dir / "games_master.csv", index=False)

    # 3. player_boxscores_master.csv
    box = [
        {"game_id": "game-g1", "season_year": 2022, "season_type": "Regular Season", "date": "2021-10-19", "team_abbr": "BOS", "name": "Charlie Clark", "played": True, "minutes": "30:00", "points": 18},
        {"game_id": "game-g2", "season_year": 2022, "season_type": "Regular Season", "date": "2021-10-22", "team_abbr": "BOS", "name": "Charlie Clark", "played": False, "minutes": "0:00", "points": 0},
    ]
    pd.DataFrame(box).to_csv(data_dir / "player_boxscores_master.csv", index=False)

    # 4. Rotowire updates:
    # Under ET date 2021-10-21, prose window [et-2, et-1] is [2021-10-19, 2021-10-20].
    # Item on 2021-10-20: IN WINDOW (should be selected as freshest in [10-19, 10-20]).
    # Item on 2021-10-21: OUT OF WINDOW (would be in window only if master_date 2021-10-22 was used).
    p_records = [
        {"player": "Charlie Clark", "rotowire_id": 201, "published_date": "2021-10-19", "headline": "Early note", "body": "Probable to play."},
        {"player": "Charlie Clark", "rotowire_id": 201, "published_date": "2021-10-20", "headline": "Window item on 20th", "body": "Questionable with hip strain."},
        {"player": "Charlie Clark", "rotowire_id": 201, "published_date": "2021-10-21", "headline": "Gameday update on 21st", "body": "Ruled out."},
    ]
    with open(rw_dir / "201.jsonl", "w", encoding="utf-8") as f:
        for r in p_records:
            f.write(json.dumps(r) + "\n")

    out_dir = str(tmp_path / "output")
    os.makedirs(out_dir, exist_ok=True)

    stats = run_build_frame(data_dir=str(data_dir), output_dir=out_dir)

    df_primary = pd.read_csv(os.path.join(out_dir, "frame_primary.csv"))
    assert len(df_primary) == 1, f"Expected 1 primary row, got {len(df_primary)}"
    row = df_primary.iloc[0]

    # Verify frame game_date is 2021-10-21 and master_date is 2021-10-22
    assert row["game_id"] == "game-g2"
    assert row["game_date"] == "2021-10-21"
    assert row["master_date"] == "2021-10-22"

    # Verify window [10-19, 10-20] selected the 10-20 item, NOT the 10-21 item
    assert row["item_date"] == "2021-10-20"
    assert row["item_headline"] == "Window item on 20th"
    assert row["n_items_window"] == 2
