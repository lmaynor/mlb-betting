import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import capture as cap


def test_parse_clock():
    assert cap.parse_clock("7:32") == 452.0
    assert cap.parse_clock(95) == 95.0
    assert cap.parse_clock(None) is None
    assert cap.parse_clock("garbage") is None


def test_normalize_fox_left_is_away_right_is_home():
    payload = {
        "header": {"leftTeam": {"score": 12}, "rightTeam": {"score": 10},
                   "eventStatus": "inprogress"},
        "plays": [
            {"id": "a", "leftTeamScore": 8, "rightTeamScore": 10},
            {"id": "b", "leftTeamScore": 12, "rightTeamScore": 10,
             "timeOfPlay": "7:32", "period": 1},
        ],
    }
    st = cap.normalize_fox(payload)
    assert st["away_score"] == 12 and st["home_score"] == 10
    assert st["clock_seconds"] == 452.0 and st["period"] == 1


def test_normalize_fox_header_fallback():
    payload = {"header": {"leftTeam": {"score": 3}, "rightTeam": {"score": 5}}}
    st = cap.normalize_fox(payload)
    assert (st["away_score"], st["home_score"]) == (3, 5)


def test_normalize_cbs_plays_components_and_real_clock():
    payload = {"plays": [
        {"id": "x1", "real_clock": "2026-12-20T19:00:10Z", "period": 1, "clock": "9:15",
         "components": [{"type": "shot", "awayScore": 10, "homeScore": 12}]},
        {"id": "x2", "real_clock": "2026-12-20T19:01:10Z", "period": 1, "clock": "8:55",
         "components": [{"type": "shot", "awayScore": 13, "homeScore": 12}]},
    ]}
    st, rows = cap.normalize_cbs_plays(payload)
    assert (st["away_score"], st["home_score"]) == (13, 12)
    assert st["clock_seconds"] == 535.0
    assert rows[0]["real_clock"] == "2026-12-20T19:00:10Z"
    assert rows[0]["components_raw"][0]["awayScore"] == 10  # raw components preserved for replay


def test_normalize_cbs_plays_empty():
    st, rows = cap.normalize_cbs_plays({"plays": []})
    assert st["home_score"] is None and rows == []
