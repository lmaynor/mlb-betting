"""tests/test_common.py: Test common normalization, keyword matching, and minutes parsing.
"""

import glob
import json
import math
import os
import pytest
import pandas as pd

from common import KEYWORDS, is_availability_relevant, minutes_to_float, norm_name


def test_norm_name_matches_all_258_archive_names():
    """SPEC requirement: All 258 archive names match box-score names under norm_name."""
    rw_files = glob.glob("data/rotowire_parsed/*.jsonl")
    assert len(rw_files) == 258, f"Expected 258 archive files, found {len(rw_files)}"

    archive_names = set()
    for f in rw_files:
        with open(f, "r", encoding="utf-8") as fp:
            line = fp.readline()
            if line:
                rec = json.loads(line)
                archive_names.add(rec["player"])

    assert len(archive_names) == 258, f"Expected 258 unique archive names, found {len(archive_names)}"

    df_box = pd.read_csv("data/player_boxscores_master.csv", usecols=["name"], low_memory=False)
    box_names = set(df_box["name"].dropna().unique())
    norm_box_names = {norm_name(n) for n in box_names}

    unmatched = [name for name in archive_names if norm_name(name) not in norm_box_names]
    assert len(unmatched) == 0, f"Unmatched archive names: {unmatched}"


def test_keyword_filter():
    """SPEC requirement: Keyword filter hand cases."""
    # Hand case 1: Game recap with no availability keywords -> False
    recap_headline = "Scores 25 points in victory"
    recap_body = "The guard dropped 25 points with 6 rebounds and 8 assists in a blowout win over the Spurs."
    assert is_availability_relevant(recap_headline, recap_body) is False

    # Hand case 2: "expected to sit" -> True
    assert is_availability_relevant("Expected to sit Friday", "Will rest against the Pistons") is True

    # Hand cases with specific keywords from pre-reg §2
    assert is_availability_relevant("Questionable tonight", "Dealing with ankle soreness") is True
    assert is_availability_relevant("Ruled out", "Will not play against Dallas") is True
    assert is_availability_relevant("Probable for Monday", "Cleared for action") is True
    assert is_availability_relevant("Game-time decision", "Coach says status is uncertain") is True
    assert is_availability_relevant(None, "Player will miss the next two weeks") is True


def test_minutes_to_float():
    """SPEC requirement: minutes_to_float hand cases."""
    # "13:06" -> 13.1
    assert minutes_to_float("13:06") == pytest.approx(13.1, abs=1e-4)

    # 0 -> 0.0
    assert minutes_to_float(0) == 0.0
    assert minutes_to_float("0:00") == 0.0
    assert minutes_to_float("0") == 0.0

    # NaN / None -> 0.0
    assert minutes_to_float(float("nan")) == 0.0
    assert minutes_to_float(None) == 0.0
    assert minutes_to_float("NaN") == 0.0
    assert minutes_to_float("") == 0.0

    # Additional standard formats
    assert minutes_to_float("36:45") == pytest.approx(36.75, abs=1e-4)
    assert minutes_to_float(24.5) == 24.5
