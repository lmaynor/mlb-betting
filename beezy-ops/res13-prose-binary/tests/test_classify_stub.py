"""tests/test_classify_stub.py: Test offline classification with StubDecisionsClient.
"""

import json
import os
import pandas as pd
import pytest

from classify import StubDecisionsClient, run_classify_primary, run_classify_phase2


def test_classify_stub_primary_and_caching(tmp_path):
    # Create small frame
    frame_rows = [
        {
            "player": "Test Player",
            "rotowire_id": 999,
            "game_id": "game-xyz",
            "game_date": "2022-02-01",
            "team_abbr": "BOS",
            "opponent_abbr": "MIA",
            "matchup": "BOS@MIA",
            "item_date": "2022-01-31",
            "item_headline": "Questionable Tuesday",
            "item_body": "Dealing with knee soreness.",
            "n_items_window": 1,
        }
    ]
    frame_csv = str(tmp_path / "frame_test.csv")
    pd.DataFrame(frame_rows).to_csv(frame_csv, index=False)

    cache_path = str(tmp_path / "answers_test.jsonl")
    stub_client = StubDecisionsClient()

    # Run classify
    n_classified = run_classify_primary(
        frame_csv=frame_csv,
        cache_path=cache_path,
        client=stub_client,
        workers=2,
    )
    assert n_classified == 1
    assert os.path.exists(cache_path)

    # Verify output content
    with open(cache_path, "r", encoding="utf-8") as f:
        line = f.readline()
        rec = json.loads(line)
        assert rec["frame_key"] == "Test Player|game-xyz"
        assert 0.0 <= rec["p_sit"] <= 1.0
        assert rec["abstained"] is False
        assert rec["raw_status"] == "ok"

    # Run again: cache hit should skip all items
    n_again = run_classify_primary(
        frame_csv=frame_csv,
        cache_path=cache_path,
        client=stub_client,
        workers=2,
    )
    assert n_again == 0


def test_classify_stub_phase2(tmp_path):
    # Setup data dir with one rotowire file
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    rw_dir = data_dir / "rotowire_parsed"
    rw_dir.mkdir()

    p_records = [
        {"player": "Test Player", "rotowire_id": 999, "published_date": "2022-01-30", "headline": "Questionable Sunday", "body": "Knee soreness."},
        {"player": "Test Player", "rotowire_id": 999, "published_date": "2022-01-31", "headline": "Ruled out Monday", "body": "Will not play."},
    ]
    with open(rw_dir / "999.jsonl", "w", encoding="utf-8") as f:
        for r in p_records:
            f.write(json.dumps(r) + "\n")

    # True positives list
    tp_list = [
        {
            "player": "Test Player",
            "rotowire_id": 999,
            "game_id": "game-xyz",
            "game_date": "2022-02-01",
            "team_abbr": "BOS",
            "matchup": "BOS@MIA",
        }
    ]
    tp_path = str(tmp_path / "true_positives.json")
    with open(tp_path, "w", encoding="utf-8") as f:
        json.dump(tp_list, f)

    cache_path = str(tmp_path / "answers_items_test.jsonl")
    stub_client = StubDecisionsClient()

    n_p2 = run_classify_phase2(
        true_positives_path=tp_path,
        data_dir=str(data_dir),
        cache_path=cache_path,
        client=stub_client,
        workers=2,
    )
    assert n_p2 == 2
    assert os.path.exists(cache_path)
