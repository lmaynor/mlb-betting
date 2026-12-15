"""Tests for the OPS-94 parallel first-basket settlement path (nba.data.first_basket_live).

Offline: synthetic ESPN summary payloads in the shape confirmed against the live endpoint
Dec 7, 2026 (header.competitions competitors, boxscore.players[].statistics[].athletes[],
plays[] with sequenceNumber / scoringPlay / scoreValue / participants / team).
"""
import pandas as pd
import pytest

from nba.data import first_basket_live as L
from nba.data.first_basket_outcomes import OUTCOME_COLUMNS


def _athlete(aid, name):
    return {"athlete": {"id": str(aid), "displayName": name}, "starter": True, "stats": []}


def _play(seq, text, type_text, *, scoring=False, shooting=False, value=0, team=None, scorer=None):
    p = {"sequenceNumber": str(seq), "scoringPlay": scoring, "shootingPlay": shooting,
         "scoreValue": value, "text": text, "type": {"text": type_text},
         "period": {"number": 1}, "participants": [], "team": {"id": str(team)} if team else {}}
    if scorer is not None:
        p["participants"] = [{"athlete": {"id": str(scorer)}}]
    return p


def _summary(plays, game_id="401909999"):
    return {
        "header": {"id": game_id, "season": {"year": 2027, "type": 2},
                   "competitions": [{"date": "2026-11-15T00:00:00Z", "competitors": [
                       {"homeAway": "home", "team": {"id": "3", "abbreviation": "NO"}},
                       {"homeAway": "away", "team": {"id": "7", "abbreviation": "DEN"}}]}]},
        "boxscore": {"players": [
            {"team": {"abbreviation": "NO"},
             "statistics": [{"athletes": [_athlete(11, "Zion Williamson"),
                                          _athlete(12, "Jeremiah Fears")]}]},
            {"team": {"abbreviation": "DEN"},
             "statistics": [{"athletes": [_athlete(21, "Nikola Jokic"),
                                          _athlete(22, "Aaron Gordon")]}]}]},
        "plays": plays,
    }


def ft_first_summary():
    """Game opens on a made free throw (away), then a home dunk."""
    return _summary([
        _play(4, "jump ball", "Jumpball", team=7),
        _play(9, "Aaron Gordon makes free throw 1 of 2", "Free Throw - 1 of 2",
              scoring=True, shooting=True, value=1, team=7, scorer=22),
        _play(14, "Jeremiah Fears makes dunk", "Dunk", scoring=True, shooting=True,
              value=2, team=3, scorer=12),
        _play(20, "Nikola Jokic makes 26-foot three point jumper", "Jump Shot",
              scoring=True, shooting=True, value=3, team=7, scorer=21),
    ])


def test_both_variants_derived_and_differ_on_ft_opener():
    rec = L.derive_game_outcome(ft_first_summary())
    assert rec is not None
    assert list(rec.keys()) == OUTCOME_COLUMNS
    assert rec["first_point_player"] == "Aaron Gordon"
    assert rec["first_point_method"] == "free_throw"
    assert rec["first_point_team"] == "DEN"
    assert rec["first_fg_player"] == "Jeremiah Fears"
    assert rec["first_fg_method"] == "dunk"
    assert rec["first_fg_team"] == "NO"
    assert rec["game_id"] == "401909999" and rec["season"] == 2027
    assert rec["game_date"] == "2026-11-14"          # ET date of a 00:00Z tip
    assert rec["home_team"] == "NO" and rec["away_team"] == "DEN"
    assert rec["first_team_point_home_player"] == "Jeremiah Fears"
    assert rec["first_team_point_away_player"] == "Aaron Gordon"
    assert rec["first_team_fg_away_player"] == "Nikola Jokic"


def test_variants_agree_when_opener_is_a_field_goal():
    s = _summary([
        _play(5, "Zion Williamson makes layup", "Layup", scoring=True, shooting=True,
              value=2, team=3, scorer=11),
        _play(9, "Nikola Jokic makes free throw 1 of 1", "Free Throw - 1 of 1",
              scoring=True, shooting=True, value=1, team=7, scorer=21),
    ])
    rec = L.derive_game_outcome(s)
    assert rec["first_point_player"] == rec["first_fg_player"] == "Zion Williamson"


def test_unsorted_plays_are_ordered_by_sequence_number():
    s = ft_first_summary()
    s["plays"] = list(reversed(s["plays"]))
    rec = L.derive_game_outcome(s)
    assert rec["first_point_player"] == "Aaron Gordon"


def test_no_scoring_play_settles_nothing():
    s = _summary([_play(4, "jump ball", "Jumpball", team=7)])
    assert L.derive_game_outcome(s) is None


def test_unnamed_scorer_settles_nothing():
    s = _summary([
        _play(9, "Someone makes free throw 1 of 2", "Free Throw - 1 of 2",
              scoring=True, shooting=True, value=1, team=7, scorer=999),  # not in box score
    ])
    assert L.derive_game_outcome(s) is None


def test_ft_only_game_has_null_fg_variant():
    s = _summary([
        _play(9, "Aaron Gordon makes free throw 1 of 2", "Free Throw - 1 of 2",
              scoring=True, shooting=True, value=1, team=7, scorer=22),
    ])
    rec = L.derive_game_outcome(s)
    assert rec["first_point_player"] == "Aaron Gordon"
    assert rec["first_fg_player"] is None and rec["first_fg_team"] is None


def test_build_outcomes_live_omits_underivable_games(monkeypatch):
    monkeypatch.setattr(L, "fetch_game_summary",
                        lambda gid, session=None: ft_first_summary()
                        if gid == "401909999" else _summary([]))
    df = L.build_outcomes_live(["401909999", "401900000"])
    assert list(df.columns) == OUTCOME_COLUMNS
    assert len(df) == 1 and df.iloc[0]["game_id"] == "401909999"


def test_live_outcome_key_layout():
    assert L.live_outcome_key(2027) == \
        "FirstScorer/outcomes_live/basketball_nba/first_basket_2027.parquet"


def _load_live_runner():
    import importlib.util
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "derive_first_scorer_outcomes_live",
        root / "scripts" / "derive_first_scorer_outcomes_live.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_live_runner_gate_needs_both_switches():
    mod = _load_live_runner()
    assert mod.execution_allowed(False, {mod.ENABLE_ENV: "1"})[0] is False
    assert mod.execution_allowed(True, {})[0] is False
    assert mod.execution_allowed(True, {mod.ENABLE_ENV: "1"})[0] is True
