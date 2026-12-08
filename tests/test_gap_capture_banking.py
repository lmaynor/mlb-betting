"""Tests for the ParlayAPI gap-capture stack (nba.odds.gap_capture + scripts/bank_gap_markets.py), OPS-106.

Offline: a fake ParlayAPI client and a fake storage layer stand in, so nothing touches the network,
ParlayAPI credits, or a bucket. The disabled-by-default gate is tripwired like DEC-08's: with either
gate missing, zero client constructions, zero API calls and zero storage writes may happen.

Payload shapes are the ones observed live on 2026-12-07 (MIN @ NE): books return their own market-key
spellings (player_last_touchdown / player_last_touchdown_scorer for the requested player_last_td),
winner outcomes are Yes rows with the player in `description` (sometimes with a team tail), one book
prices a winner market as Over/Under pairs, and O/U outcomes are Over/Under rows keyed by description.
"""
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from nba import config as C
from nba.odds import gap_capture as GC

ROOT = Path(__file__).resolve().parent.parent


def _load_script():
    spec = importlib.util.spec_from_file_location("bank_gap_markets", ROOT / "scripts" / "bank_gap_markets.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def winner_event(n_players=10, book="bovada", market="player_last_touchdown_scorer", hints=True):
    outcomes = []
    for i in range(n_players):
        desc = f"Player {i}"
        if hints:
            desc += " (MIN)" if i % 2 == 0 else " (NE)"
        outcomes.append({"name": "Yes", "description": desc, "price": 500 + 100 * i, "point": 0.5})
    return {
        "id": "evW", "commence_time": "2026-12-11T01:15:00Z", "home_team": "New England Patriots",
        "away_team": "Minnesota Vikings",
        "bookmakers": [{"key": book, "markets": [{"key": market, "outcomes": outcomes}]}],
    }


def ou_event(n_players=6, book="fliff", market="player_minutes"):
    outcomes = []
    for i in range(n_players):
        for side in ("Over", "Under"):
            outcomes.append({"name": f"{side} Player {i}", "description": f"Player {i}",
                             "price": -110, "point": 30.5})
    return {
        "id": "evO", "commence_time": "2026-12-09T00:00:00Z", "home_team": "Atlanta Hawks",
        "away_team": "Boston Celtics",
        "bookmakers": [{"key": book, "markets": [{"key": market, "outcomes": outcomes}]}],
    }


# -------------------------------------------------------------------------------- registry hygiene
def test_gap_registry_is_exactly_the_wired_gaps():
    assert [s["key"] for s in C.GAP_CAPTURE_MARKETS["basketball_nba"]] == ["player_minutes"]
    assert [s["key"] for s in C.GAP_CAPTURE_MARKETS["icehockey_nhl"]] == [
        "player_hits", "player_penalty_minutes"]
    assert [s["key"] for s in C.GAP_CAPTURE_MARKETS["americanfootball_nfl"]] == [
        "player_last_td", "player_rush_tds", "player_reception_tds"]


def test_gap_markets_do_not_duplicate_existing_capture():
    for sport, specs in C.GAP_CAPTURE_MARKETS.items():
        keys = {s["key"] for s in specs}
        assert not (keys & set(C.FIRST_SCORER_MARKETS.get(sport, []))), "duplicates DEC-08"
        assert not (keys & set(C.PARLAY_PROP_MARKETS.get(sport, []))), "duplicates accumulator core"
    # player_pass_interceptions is already banked by the NFL sweep (ev/sweep_nfl_props.py)
    nfl_keys = {s["key"] for s in C.GAP_CAPTURE_MARKETS["americanfootball_nfl"]}
    assert "player_pass_interceptions" not in nfl_keys


def test_gap_keys_live_under_their_own_prefix():
    assert C.gap_capture_raw_key("basketball_nba", "2026-12-08", "ev1", "T-30") == \
        "GapCapture/basketball_nba/raw/2026-12-08/ev1_T-30.json"
    assert C.gap_capture_latest_key("icehockey_nhl") == "GapCapture/icehockey_nhl/latest.json"


# -------------------------------------------------------------------------------- flattening
def test_winner_flatten_accepts_book_key_spellings_and_team_tails():
    rows = GC.flatten_gap_markets(winner_event(), "americanfootball_nfl")
    assert len(rows) == 10
    assert all(r["market"] == "player_last_td" and r["side"] == "yes" for r in rows)
    assert rows[0]["player"] == "Player 0" and rows[0]["team_hint"] == "MIN"
    assert rows[0]["response_key"] == "player_last_touchdown_scorer"


def test_winner_flatten_takes_over_rows_from_overunder_priced_books():
    obj = winner_event(book="prophetx")
    obj["bookmakers"][0]["markets"][0]["outcomes"] = [
        {"name": "Over Player 0", "description": "Player 0", "price": 395, "point": None},
        {"name": "Under Player 0", "description": "Player 0", "price": -25000, "point": None},
    ]
    rows = GC.flatten_gap_markets(obj, "americanfootball_nfl")
    assert len(rows) == 1 and rows[0]["side"] == "yes" and rows[0]["price"] == 395


def test_ou_flatten_keeps_both_sides():
    rows = GC.flatten_gap_markets(ou_event(), "basketball_nba")
    assert len(rows) == 12
    assert {r["side"] for r in rows} == {"over", "under"}
    assert all(r["market"] == "player_minutes" and r["point"] == 30.5 for r in rows)


def test_flatten_ignores_non_gap_markets():
    obj = ou_event()
    obj["bookmakers"][0]["markets"].append({"key": "player_points", "outcomes": [
        {"name": "Over Player 0", "description": "Player 0", "price": -110, "point": 20.5}]})
    rows = GC.flatten_gap_markets(obj, "basketball_nba")
    assert {r["market"] for r in rows} == {"player_minutes"}


# -------------------------------------------------------------------------------- completeness gates
def test_winner_gate_needs_eight_outcomes():
    assert GC.evaluate_completeness(winner_event(10), "americanfootball_nfl")[0]["priced"] is True
    rec = GC.evaluate_completeness(winner_event(2), "americanfootball_nfl")[0]
    assert rec["priced"] is False and rec["outcomes"] == 2   # the live Dec 7 fliff board shape


def test_ou_gate_needs_four_two_sided_players():
    assert GC.evaluate_completeness(ou_event(6), "basketball_nba")[0]["priced"] is True
    rec = GC.evaluate_completeness(ou_event(3), "basketball_nba")[0]
    assert rec["priced"] is False and rec["two_sided_players"] == 3


def test_ou_gate_rejects_one_sided_board():
    obj = ou_event(6)
    obj["bookmakers"][0]["markets"][0]["outcomes"] = [
        o for o in obj["bookmakers"][0]["markets"][0]["outcomes"] if o["name"].startswith("Over")]
    rec = GC.evaluate_completeness(obj, "basketball_nba")[0]
    assert rec["priced"] is False and rec["two_sided_players"] == 0


# -------------------------------------------------------------------------------- accumulate (fakes)
class FakeStorage:
    def __init__(self):
        self.writes = {}

    def write_bytes(self, data, key):
        self.writes[key] = data


class FakeClient:
    credits_remaining = "99999"

    def __init__(self, slate, payloads):
        self._slate = slate
        self._payloads = payloads
        self.credits_last = 1
        self.props_calls = []

    def get_slate(self, sport):
        return self._slate

    def get_event_props(self, sport, event_id, markets):
        self.props_calls.append((event_id, tuple(markets)))
        self.credits_last = len(markets)
        return self._payloads.get(event_id)


@pytest.fixture
def fake_storage(monkeypatch):
    fs = FakeStorage()
    monkeypatch.setattr(GC.storage, "write_bytes", fs.write_bytes)
    return fs


def test_accumulate_banks_raw_first_then_summary(fake_storage):
    now = datetime(2026, 12, 11, 0, 45, tzinfo=timezone.utc)   # 30 min before the 01:15Z kick
    ev = {"id": "evW", "commence_time": "2026-12-11T01:15:00Z",
          "home_team": "New England Patriots", "away_team": "Minnesota Vikings"}
    client = FakeClient([ev], {"evW": winner_event()})
    res = GC.accumulate_gap("americanfootball_nfl", client=client, guard=False, now=now)
    assert res["events_banked"] == 1 and res["games_priced"] == 1
    assert client.props_calls == [("evW", ("player_last_td", "player_rush_tds", "player_reception_tds"))]
    raw_key = "GapCapture/americanfootball_nfl/raw/2026-12-11/evW_T-30.json"
    assert raw_key in fake_storage.writes
    assert json.loads(fake_storage.writes[raw_key])["id"] == "evW"
    summary = json.loads(fake_storage.writes[
        "GapCapture/americanfootball_nfl/2026-12-11/summary_auto.json"])
    assert summary[0]["priced"] is True and len(summary[0]["rows"]) == 10
    assert "GapCapture/americanfootball_nfl/latest.json" in fake_storage.writes


def test_accumulate_buys_nothing_outside_windows(fake_storage):
    now = datetime(2026, 12, 11, 0, 45, tzinfo=timezone.utc)
    ev = {"id": "evFar", "commence_time": (now + timedelta(hours=30)).isoformat(),
          "home_team": "A", "away_team": "B"}
    client = FakeClient([ev], {"evFar": winner_event()})
    res = GC.accumulate_gap("americanfootball_nfl", client=client, guard=False, now=now)
    assert res["events_targeted"] == 0 and client.props_calls == []


# -------------------------------------------------------------------------------- runner gates
def test_runner_plan_names_the_markets(capsys):
    mod = _load_script()
    assert mod.main(["--sport", "icehockey_nhl"], environ={}) == 0
    out = capsys.readouterr().out
    assert "PLAN ONLY" in out and "player_hits" in out and "player_penalty_minutes" in out


def test_runner_execute_requires_both_gates(capsys):
    mod = _load_script()
    assert mod.main(["--sport", "basketball_nba", "--execute"], environ={}) == 0
    assert "PLAN ONLY" in capsys.readouterr().out
    assert mod.execution_allowed(True, {"GAP_CAPTURE_ENABLED": "1"})[0] is True
    assert mod.execution_allowed(False, {"GAP_CAPTURE_ENABLED": "1"})[0] is False
    assert mod.execution_allowed(True, {})[0] is False
