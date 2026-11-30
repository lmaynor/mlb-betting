"""
Tests for mlb_core.odds.bestbook_api (client) + bestbook_adapter
(BestBook API lines payload -> The-Odds-API shape -> parlay_adapter SGO
events).

Fixtures:
  - bestbook_nba_lines_bos_dal.json: a REAL BestBook API response,
    captured live 2026-11-30 from GET /v1/events/nba:2026-11-30-BOS-DAL/
    lines?types=moneyline,spread,total,player_points, trimmed to a
    representative line set (prices cut to <=3 books per line).
  - bestbook_mlb_lines_constructed.json: CONSTRUCTED from the documented
    BestBook line schema (bestbook.app/api) in the same payload shape.
    It is NOT a captured response: BestBook's catalog has no MLB league
    (verified live 2026-11-30), so no real MLB payload exists to
    capture. It exists to prove the adapter + parlay_adapter round-trip
    the day a baseball league appears.
"""

import json
from pathlib import Path

import pytest

from mlb_core.data import id_resolver as R
from mlb_core.odds import bestbook_adapter as BA
from mlb_core.odds import parlay_adapter as A
from mlb_core.odds.bestbook_api import BestBookApiClient, BestBookApiError

FIXTURES = Path(__file__).parent / "fixtures"
DATE = "2024-05-01"


def _load(name):
    return json.loads((FIXTURES / name).read_text())


def _book(event, key):
    return next(b for b in event["bookmakers"] if b["key"] == key)


def _market(event, book, key):
    return next(m for m in _book(event, book)["markets"] if m["key"] == key)


# ---------------------------------------------------------------------------
# Adapter: real NBA payload
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def nba_events():
    return BA.lines_payload_to_events(_load("bestbook_nba_lines_bos_dal.json"))


def test_nba_game_event_meta(nba_events):
    game, _ = nba_events
    assert game["id"] == "nba:2026-11-30-BOS-DAL"
    assert game["away_team"] == "Boston Celtics"
    assert game["home_team"] == "Dallas Mavericks"
    assert game["commence_time"] == "2026-12-01T01:10:00Z"


def test_nba_moneyline_maps_to_h2h_with_full_team_names(nba_events):
    game, _ = nba_events
    outcomes = {o["name"]: o["price"]
                for o in _market(game, "fanduel", "h2h")["outcomes"]}
    # yes side = away (Boston), no side = home (Dallas)
    assert outcomes == {"Boston Celtics": -154, "Dallas Mavericks": 130}


def test_nba_spread_sign_convention(nba_events):
    game, _ = nba_events
    outcomes = {(o["name"], o["point"]): o["price"]
                for o in _market(game, "ballybet", "spreads")["outcomes"]}
    assert outcomes[("Boston Celtics", -0.5)] == -165
    assert outcomes[("Dallas Mavericks", 0.5)] == 123   # the no side, negated


def test_nba_total_over_under(nba_events):
    game, _ = nba_events
    outcomes = {(o["name"], o["point"]): o["price"]
                for o in _market(game, "betway", "totals")["outcomes"]}
    assert outcomes == {("Over", 216.5): -120, ("Under", 216.5): 100}


def test_nba_props_outcomes_carry_player_description(nba_events):
    _, props = nba_events
    outcomes = _market(props, "fanduel", "player_points")["outcomes"]
    pritchard = {(o["name"], o["point"]): o["price"] for o in outcomes
                 if o["description"] == "Payton Pritchard"}
    assert ("Over", 14.5) in pritchard and ("Under", 14.5) in pritchard


def test_adapter_drops_non_full_periods(nba_events):
    _, props = nba_events
    # The fixture's Cooper Flagg line is period "1q" -- it must not leak
    # into the full-game props event.
    players = {o["description"]
               for b in props["bookmakers"] for m in b["markets"]
               for o in m["outcomes"]}
    assert "Cooper Flagg" not in players


def test_book_key_translation():
    assert BA.book_key("dk") == "draftkings"
    assert BA.book_key("px") == "prophetx"
    assert BA.book_key("pin") == "pinnacle"
    assert BA.book_key("novig") == "novig"          # already canonical
    assert BA.book_key("some-new-book") == "some-new-book"   # pass-through


# ---------------------------------------------------------------------------
# Adapter -> parlay_adapter round-trip: constructed MLB payload
# ---------------------------------------------------------------------------

def test_mlb_constructed_payload_round_trips_to_sgo(monkeypatch):
    monkeypatch.setitem(R._schedule_cache, DATE, {("LAA", "CLE"): [745101]})
    monkeypatch.setitem(R._player_cache, "2024", (
        {"mike trout": {545361}, "shane bieber": {669456}},
        {("mike trout", "LAA"): 545361, ("shane bieber", "CLE"): 669456}))
    payload = _load("bestbook_mlb_lines_constructed.json")
    game_ev, props_ev = BA.lines_payload_to_events(payload)
    events = A.parlay_slate_to_sgo_events([game_ev], {payload["event"]["id"]: props_ev}, DATE)
    assert len(events) == 1
    odds = events[0]["odds"]
    assert events[0]["eventID"] == "745101"
    assert odds["points-home-game-ml-home"]["byBookmaker"]["draftkings"]["odds"] == "-130"
    assert odds["points-away-game-ml-away"]["byBookmaker"]["fanduel"]["odds"] == "105"
    assert "batting_homeRuns-545361-game-yn-yes" in odds
    assert odds["batting_homeRuns-545361-game-yn-yes"]["byBookmaker"]["draftkings"]["odds"] == "280"
    assert "pitching_strikeouts-669456-game-ou-over" in odds
    assert "pitching_strikeouts-669456-game-ou-under" in odds


# ---------------------------------------------------------------------------
# Client: parsing + error surfacing (fake session, no network)
# ---------------------------------------------------------------------------

class _Resp:
    def __init__(self, payload, status=200):
        self._payload, self.status_code = payload, status

    def json(self):
        return self._payload


class _Session:
    def __init__(self, payload, status=200):
        self._payload, self._status = payload, status
        self.calls = []

    def get(self, url, params=None, timeout=None, headers=None):
        self.calls.append((url, params, headers))
        return _Resp(self._payload, self._status)


def test_client_events_and_auth_header():
    sess = _Session({"events": [{"id": "nba:2026-11-30-BOS-DAL"}]})
    client = BestBookApiClient(api_key="test-key", session=sess)
    assert client.events("nba") == [{"id": "nba:2026-11-30-BOS-DAL"}]
    url, params, headers = sess.calls[0]
    assert url.endswith("/v1/events") and params == {"league": "nba"}
    assert headers["Authorization"] == "Bearer test-key"


def test_client_surfaces_catalog_error():
    sess = _Session({"error": 'league: no such value "mlb"'}, status=400)
    client = BestBookApiClient(api_key="test-key", session=sess)
    with pytest.raises(BestBookApiError, match="no such value"):
        client.events("mlb")


def test_client_requires_a_key(monkeypatch):
    monkeypatch.delenv("BESTBOOK_API_KEY", raising=False)
    monkeypatch.delenv("BESTBOOK_KEY", raising=False)
    client = BestBookApiClient(session=_Session({}))
    with pytest.raises(BestBookApiError, match="BESTBOOK_API_KEY"):
        client.events("nba")
