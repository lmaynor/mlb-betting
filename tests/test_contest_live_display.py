"""The served board's live display backstop (the Dec 18, 2026 FAU fix): on a LIVE game the board shows a market
only when both sides carry a live-pass quote (contest.slips LIVE_QUOTE_SOURCES). A market still holding its
pregame quote is hidden instead of displayed next to the live score -- the FAU board showed pick'em prices
beside a 28-0 halftime score for two hours. Placement already refused those quotes; this is the same rule on
the display side. Pregame display and live games with live quotes are unchanged."""
from datetime import timedelta

import pytest

from contest import service, store
from contest.espn import parse_event
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.slips import Quote
from contest.sync import sync_events
from tests._contest_engine import make_engine
from tests.test_contest_live import LIVE_AT, _live_espn
from tests.test_contest_service import NOW, espn_event

SLUG = "bowls"


@pytest.fixture
def w(tmp_path):
    engine = make_engine(tmp_path)
    ensure_schema(engine)
    cid = store.create_contest(engine, SLUG, "Bowl Bankroll", ContestRules(sport="ncaaf", live_enabled=True), NOW)
    sync_events(engine, cid, [espn_event("401")], NOW)          # pregame: ESPN quotes on all three markets
    return engine, cid


def _go_live(engine, cid):
    sync_events(engine, cid, [parse_event(_live_espn("401"))], LIVE_AT)


def test_pregame_board_shows_every_market(w):
    engine, cid = w
    g = service.games_json(engine, cid, NOW)[0]
    assert g["status"] == "scheduled" and g["spread"] and g["total"] and g["ml"]


def test_a_live_game_with_only_pregame_quotes_shows_no_markets(w):
    engine, cid = w
    _go_live(engine, cid)
    g = service.games_json(engine, cid, LIVE_AT)[0]
    assert g["status"] == "live" and g["state"]["homeScore"] == 21     # the score still shows; only prices hide
    assert g["spread"] is None and g["total"] is None and g["ml"] is None


def test_a_live_game_shows_exactly_the_markets_a_live_pass_priced(w):
    engine, cid = w
    _go_live(engine, cid)
    gid = store.games_of(engine, cid)[0]["id"]
    store.write_quotes(engine, gid, {("spread", "home"): Quote(24.5, -110, LIVE_AT),
                                     ("spread", "away"): Quote(-24.5, -110, LIVE_AT)},
                       LIVE_AT, source="bestbook-live")
    g = service.games_json(engine, cid, LIVE_AT)[0]
    assert g["spread"] == {"line": 24.5, "away": -110, "home": -110}
    assert g["total"] is None and g["ml"] is None               # still pregame-sourced: hidden


def test_a_live_game_with_live_quotes_everywhere_is_unchanged(w):
    engine, cid = w
    _go_live(engine, cid)
    gid = store.games_of(engine, cid)[0]["id"]
    store.write_quotes(engine, gid, {
        ("spread", "home"): Quote(24.5, -110, LIVE_AT), ("spread", "away"): Quote(-24.5, -108, LIVE_AT),
        ("total", "over"): Quote(53.5, -112, LIVE_AT), ("total", "under"): Quote(53.5, -108, LIVE_AT),
        ("ml", "home"): Quote(None, 4000, LIVE_AT), ("ml", "away"): Quote(None, -10000, LIVE_AT)},
        LIVE_AT, source="kalshi-live")
    g = service.games_json(engine, cid, LIVE_AT)[0]
    assert g["spread"] == {"line": 24.5, "away": -108, "home": -110}
    assert g["total"] == {"line": 53.5, "over": -112, "under": -108}
    assert g["ml"] == {"away": -10000, "home": 4000}
