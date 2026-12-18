"""BestBook live pass (OPS-124 wiring into OPS-121): live games priced from BestBook's board at raw book prices
under source "bestbook-live", written after the Kalshi pass so BestBook wins the markets it covers; placement and
cash out accept the tag. Offline: the BestBook API is a fake callable serving a recorded-shape board."""
from datetime import timedelta

import pytest
from sqlalchemy import text

from contest import bestbook, refresh, store
from contest.cashout import cashout_offer
from contest.espn import parse_event
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.slips import GameInfo, Leg, Quote, Slip, validate_slip
from contest.sync import sync_events
from tests._contest_engine import make_engine
from tests.test_contest_bestbook import BB_EVENTS, BB_LINES, _price, _row
from tests.test_contest_live import LIVE_AT, _live_board, _live_espn
from tests.test_contest_service import KICK

SLUG = "bowls"
RULES_LIVE = ContestRules(sport="ncaaf", live_enabled=True, cashout_sigmas={"spread": 13.5, "total": 13.0},
                          key_weights_override={0: 1.0})
RULES_OFF = ContestRules(sport="ncaaf", live_enabled=False)


def _setup(tmp_path, rules=RULES_LIVE):
    eng = make_engine(tmp_path)
    ensure_schema(eng)
    cid = store.create_contest(eng, SLUG, "Bowls", rules, LIVE_AT)
    store.create_invite(eng, cid, "INV", 10, LIVE_AT)
    store.join_contest(eng, cid, "u1", "Alice", "INV", LIVE_AT)
    sync_events(eng, cid, [parse_event(_live_espn("401", period=3, clock_s=252.0))], LIVE_AT)
    return eng, cid


def _http(path):
    if path.startswith("/v1/events?"):
        return BB_EVENTS
    assert path == "/v1/events/cfb%3A2026-12-19-BYU-KU/lines"
    return BB_LINES


def _quotes(engine, gid):
    with engine.connect() as c:
        rows = c.execute(text("SELECT market, side, line, price, source FROM contest_quote WHERE game_id = :g"),
                         {"g": gid}).all()
    return {(m, s): (ln, px, src) for m, s, ln, px, src in rows}


# The FAU shape (Dec 18, 2026): ESPN's short names on the contest game, BestBook's spelled-out names on its
# event. Before the shared canonicalization layer the live pass matched nothing for such a game.
BB_EVENTS_FAU = [{"id": "cfb:2026-12-19-CONN-FAU", "league": "cfb", "date": "2026-12-19", "start": "2026-12-19T17:00:00Z",
                  "away": {"id": "CONN", "name": "Connecticut"}, "home": {"id": "FAU", "name": "Florida Atlantic"}}]
BB_LINES_FAU = [
    _row("spread", "CONN", -24.5, [_price("dk", -110, "yes"), _price("dk", -110, "no")]),
    _row("total", None, 53.5, [_price("dk", -110, "yes"), _price("dk", -110, "no")]),
]


def _http_fau(path):
    if path.startswith("/v1/events?"):
        return BB_EVENTS_FAU
    assert path == "/v1/events/cfb%3A2026-12-19-CONN-FAU/lines"
    return BB_LINES_FAU


def test_live_pass_matches_bestbooks_spelled_out_school_names(tmp_path):
    eng = make_engine(tmp_path)
    ensure_schema(eng)
    cid = store.create_contest(eng, SLUG, "Bowls", RULES_LIVE, LIVE_AT)
    live = parse_event(_live_espn("401", period=3, clock_s=252.0, home_name="FAU", away_name="UConn"))
    sync_events(eng, cid, [live], LIVE_AT)
    gid = store.games_of(eng, cid)[0]["id"]
    res = bestbook.bestbook_live_pass(eng, cid, [live], LIVE_AT, http=_http_fau)
    assert res["unmatched"] == [] and res["errors"] == [] and res["games"] == 1
    q = _quotes(eng, gid)
    assert q[("spread", "away")][0] == -24.5 and q[("spread", "away")][2].startswith("bestbook-live")
    assert q[("spread", "home")][0] == 24.5 and q[("total", "over")][0] == 53.5
    assert q[("total", "over")][2].startswith("bestbook-live")


def test_live_pass_writes_book_prices_unmargined_with_the_bestbook_live_source(tmp_path):
    eng, cid = _setup(tmp_path)
    gid = store.games_of(eng, cid)[0]["id"]
    res = bestbook.bestbook_live_pass(eng, cid, [parse_event(_live_espn("401"))], LIVE_AT, http=_http)
    assert res["games"] == 1 and res["quotes"] == 4 and res["errors"] == []
    q = _quotes(eng, gid)
    # the same composed prices the pregame pass picks, at the RAW book price (no live margin stacked on) --
    # including the overround floor's repair of both sub-floor pairs, stamped "+floored" (OPS-110 guards)
    assert q[("spread", "home")] == (5.5, -105, "bestbook-live+floored")
    assert q[("spread", "away")] == (-5.5, -115, "bestbook-live+floored")
    assert q[("total", "over")] == (47.5, -115, "bestbook-live+floored")
    assert q[("total", "under")] == (47.5, -105, "bestbook-live+floored")


def test_live_pass_overwrites_kalshi_live_only_where_bestbook_covers(tmp_path):
    eng, cid = _setup(tmp_path)
    gid = store.games_of(eng, cid)[0]["id"]
    kalshi = {(gid, "spread", "home"): Quote(5.5, -115, LIVE_AT, source="kalshi-live"),
              (gid, "spread", "away"): Quote(-5.5, -115, LIVE_AT, source="kalshi-live"),
              (gid, "ml", "home"): Quote(None, 170, LIVE_AT, source="kalshi-live"),
              (gid, "ml", "away"): Quote(None, -200, LIVE_AT, source="kalshi-live")}
    store.write_quotes(eng, gid, {(m, s): q for (g, m, s), q in kalshi.items()}, LIVE_AT, source="kalshi-live")
    bestbook.bestbook_live_pass(eng, cid, [parse_event(_live_espn("401"))], LIVE_AT, http=_http)
    q = _quotes(eng, gid)
    assert q[("spread", "home")] == (5.5, -105, "bestbook-live+floored")   # covered: BestBook wins (pair floor-repaired)
    assert q[("ml", "home")] == (None, 170, "kalshi-live")         # dark on BestBook: the Kalshi quote stands
    assert q[("ml", "away")] == (None, -200, "kalshi-live")


def test_live_pass_is_off_with_the_switch_and_ignores_pregame_events(tmp_path):
    eng, cid = _setup(tmp_path, RULES_OFF)
    gid = store.games_of(eng, cid)[0]["id"]
    res = bestbook.bestbook_live_pass(eng, cid, [parse_event(_live_espn("401"))], LIVE_AT, http=_http)
    assert res["games"] == 0 and res["quotes"] == 0
    assert all(src != "bestbook-live" for _, _, src in _quotes(eng, gid).values())

    (tmp_path / "pre").mkdir(parents=True, exist_ok=True)
    eng2, cid2 = _setup(tmp_path / "pre", RULES_LIVE)
    from tests.test_contest_service import espn_event
    res2 = bestbook.bestbook_live_pass(eng2, cid2, [espn_event("401")], LIVE_AT, http=_http)
    assert res2["games"] == 0 and res2["quotes"] == 0


def test_placement_and_cashout_accept_bestbook_live_quotes(tmp_path):
    eng, cid = _setup(tmp_path)
    gid = store.games_of(eng, cid)[0]["id"]
    brd = _live_board(gid, source="bestbook-live")
    bet = store.place_bet(eng, cid, "u1", Slip("straight", (Leg(gid, "spread", "home", -3.5, -110),), 10_000, "k1"),
                          LIVE_AT, brd)
    assert bet["phase"] == "live"
    games = {gid: GameInfo(KICK, "scheduled", period=3, clock_s=240.0, is_live=True)}
    offer = cashout_offer("straight", 10_000, [Leg(gid, "spread", "home", -3.5, -110)], brd, RULES_LIVE, games, LIVE_AT)
    assert offer.cents > 0
    validate_slip(Slip("straight", (Leg(gid, "spread", "home", -3.5, -110),), 10_000, "k2"),
                  RULES_LIVE, 500_000, 0, LIVE_AT, games, brd)


def test_halftime_refresh_invokes_the_bestbook_live_pass_under_the_same_switch(tmp_path, monkeypatch):
    monkeypatch.setenv("BESTBOOK_KEY", "")          # hermetic: the pass no-ops on the missing key, no network

    def fake_http(url, params=None):
        if "espn.com" in url:
            return {"events": [_live_espn("401")]}
        if "kalshi.com" in url:
            return {"markets": []}
        raise AssertionError(url)

    eng, cid = _setup(tmp_path)
    res = refresh.halftime_refresh(eng, SLUG, LIVE_AT, http=fake_http)
    assert res["bestbook_live"]["errors"] == [{"error": "BESTBOOK_KEY not set"}]

    (tmp_path / "off").mkdir(parents=True, exist_ok=True)
    eng_off, cid_off = _setup(tmp_path / "off", RULES_OFF)
    res_off = refresh.halftime_refresh(eng_off, SLUG, LIVE_AT, http=fake_http)
    assert "bestbook_live" not in res_off
