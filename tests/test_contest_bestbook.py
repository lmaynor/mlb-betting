"""The BestBook price pass (OPS-60): matching, orientation, best-price selection, and the store path. Offline: the
BestBook API is a fake callable serving a recorded-shape board; ESPN still owns the slate."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from contest import bestbook, store
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.sync import sync_events
from tests._contest_engine import make_engine
from tests.test_contest_service import KICK, NOW, espn_event

SLUG = "bowls"


@pytest.fixture
def w(tmp_path):
    engine = make_engine(tmp_path)
    ensure_schema(engine)
    cid = store.create_contest(engine, SLUG, "Bowl Bankroll", ContestRules(sport="ncaaf"), NOW)
    # ESPN's slate: Kansas home, BYU away, Kansas +5.5 / total 47.5 / ML +185, -225, all sourced espn:DraftKings.
    sync_events(engine, cid, [espn_event("1"), espn_event("2", kick=KICK + timedelta(hours=3))], NOW)
    return engine, cid


def _price(book, american, side):
    return {"book": book, "american": american, "side": side, "book_ts": 1796500000000}


def _row(type_, team, line, prices):
    return {"type": type_, "period": "full", "team": team, "line": line,
            "outcomes": [{"name": team, "side": "yes"}] if team else [], "prices": prices}


# BestBook's board for the same game, with the orientation FLIPPED (Kansas listed as the away team, as BestBook does
# for neutral-site games) and the spread quoted from BYU's side. No moneyline: the ESPN ML quotes must survive.
BB_EVENTS = [{"id": "cfb:2026-12-19-BYU-KU", "league": "cfb", "date": "2026-12-19", "start": "2026-12-19T17:00:00Z",
              "away": {"id": "KU", "name": "Kansas"}, "home": {"id": "BYU", "name": "BYU"}}]
BB_LINES = [
    _row("spread", "BYU", -5.5, [_price("dk", -110, "yes"), _price("fan", -115, "yes"),
                                 _price("dk", -110, "no"), _price("fan", -105, "no")]),
    _row("spread", "BYU", -6.5, [_price("dk", 120, "yes"), _price("dk", -145, "no")]),
    _row("spread", "BYU", -4.5, [_price("dk", -150, "yes"), _price("dk", 125, "no")]),
    _row("total", None, 47.5, [_price("dk", -115, "yes"), _price("fan", -110, "yes"),
                               _price("dk", -105, "no"), _price("fan", -110, "no")]),
    _row("total", None, 50.5, [_price("dk", 140, "yes"), _price("dk", -165, "no")]),
    _row("team_total", "BYU", 27.5, [_price("dk", -110, "yes"), _price("dk", -110, "no")]),
    {"type": "spread", "period": "1h", "team": "BYU", "line": -3.5, "outcomes": [],
     "prices": [_price("dk", -110, "yes"), _price("dk", -110, "no")]},
]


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


def test_the_pass_writes_best_cross_book_prices_with_the_bestbook_source(w):
    engine, cid = w
    gid = store.games_of(engine, cid)[0]["id"]
    before = _quotes(engine, gid)
    assert before[("spread", "home")] == (5.5, -112, "espn:DraftKings")

    res = bestbook.bestbook_pass(engine, cid, NOW, http=_http)
    assert res["games"] == 1 and res["quotes"] == 4 and res["errors"] == [] and res["floored"] == 4
    assert [u["game_id"] for u in res["unmatched"]] == [store.games_of(engine, cid)[1]["id"]]

    after = _quotes(engine, gid)
    # The main rung is BYU -5.5 (the de-vigged coin flip); prices start as the best across books, on the CONTEST's
    # sides (Kansas is the contest's home team even though BestBook listed Kansas as away). Both composed pairs
    # here sum under the overround floor (best no -105 with best yes -110 = 1.036), so the floor replaces each
    # with the tightest single book's own pair at the rung and stamps the provenance "+floored" (OPS-110 guards):
    # the spread takes the fan pair (-115 / -105), the total the dk pair (-115 / -105).
    assert after[("spread", "home")] == (5.5, -105, "bestbook+floored")    # Kansas +5.5
    assert after[("spread", "away")] == (-5.5, -115, "bestbook+floored")   # BYU -5.5
    assert after[("total", "over")] == (47.5, -115, "bestbook+floored")
    assert after[("total", "under")] == (47.5, -105, "bestbook+floored")
    # BestBook posted no moneyline, so the ESPN moneyline quotes stand -- with ESPN's own floor repair on them:
    # DraftKings' +185 / -225 sums to 1.043, under the floor, so the worse side is shaded to -227 at the base pass.
    assert after[("ml", "home")] == (None, 185, "espn:DraftKings+floored")
    assert after[("ml", "away")] == (None, -227, "espn:DraftKings+floored")


def test_a_kicked_off_game_gets_nothing(w):
    engine, cid = w
    res = bestbook.bestbook_pass(engine, cid, KICK + timedelta(hours=1), http=_http)
    assert res["games"] == 0 and res["quotes"] == 0
    gid = store.games_of(engine, cid)[0]["id"]
    assert _quotes(engine, gid)[("spread", "home")][2] == "espn:DraftKings"


def test_no_key_and_no_http_is_a_plain_noop(w):
    engine, cid = w
    res = bestbook.bestbook_pass(engine, cid, NOW, api_key="")
    assert res["games"] == 0 and res["errors"] == [{"error": "BESTBOOK_KEY not set"}]


def test_matching_needs_the_pair_and_the_date_and_never_guesses():
    game = {"away_team": "BYU", "home_team": "Kansas", "commence_time": KICK}
    assert bestbook.match_event(game, BB_EVENTS)["id"] == "cfb:2026-12-19-BYU-KU"
    wrong_day = [dict(BB_EVENTS[0], date="2026-12-20")]
    assert bestbook.match_event(game, wrong_day) is None
    wrong_team = [dict(BB_EVENTS[0], home={"id": "UNC", "name": "UNC"})]
    assert bestbook.match_event(game, wrong_team) is None
    assert bestbook.match_event(game, BB_EVENTS + BB_EVENTS) is None     # ambiguous is a skip, not a guess


# The Dec 18, 2026 Boca Raton Bowl exactly as the two feeds carry it: the contest game holds ESPN's
# shortDisplayName values; BestBook's event spells the schools out, no mascots.
FAU_GAME = {"away_team": "UConn", "home_team": "FAU",
            "commence_time": datetime(2026, 12, 18, 16, 0, tzinfo=timezone.utc)}
FAU_EVENTS = [{"id": "cfb:2026-12-18-CONN-FAU", "league": "cfb", "date": "2026-12-18", "start": "2026-12-18T16:00:00Z",
               "away": {"id": "CONN", "name": "Connecticut"}, "home": {"id": "FAU", "name": "Florida Atlantic"}}]


def test_matching_expands_espns_short_names_to_bestbooks_spelled_out_ones():
    # The FAU failure: this matcher used to carry a private token-prefix rule with no alias table, so "uconn" vs
    # "connecticut" and "fau" vs "florida atlantic" both failed and the game matched NOTHING, pregame or live,
    # while BestBook carried it in full. The shared canonicalization layer (contest.teamnames) closes it.
    assert bestbook.match_event(FAU_GAME, FAU_EVENTS)["id"] == "cfb:2026-12-18-CONN-FAU"
    assert bestbook.team_sides(FAU_GAME, FAU_EVENTS[0]) == {"CONN": "away", "FAU": "home"}
    assert bestbook.names_match("UConn", "Connecticut") and bestbook.names_match("FAU", "Florida Atlantic")
    assert bestbook.names_match("Connecticut", "UConn") and bestbook.names_match("Florida Atlantic", "FAU")
    # The wider rule still refuses a different school, and the pair guard still refuses a half-match.
    assert not bestbook.names_match("UConn", "Massachusetts") and not bestbook.names_match("FAU", "Florida State")
    half = [dict(FAU_EVENTS[0], home={"id": "FSU", "name": "Florida State"})]
    assert bestbook.match_event(FAU_GAME, half) is None


def test_the_pass_prices_the_fau_game(w):
    engine, cid = w
    gid = store.upsert_game(engine, cid, "401874405", FAU_GAME["commence_time"], "UConn", "FAU",
                            round_label="Boca Raton Bowl")
    lines = [
        _row("spread", "CONN", -1.5, [_price("dk", -110, "yes"), _price("dk", -110, "no")]),
        _row("total", None, 69.5, [_price("dk", -110, "yes"), _price("dk", -110, "no")]),
        _row("moneyline", "CONN", None, [_price("dk", -118, "yes"), _price("dk", -102, "no")]),
    ]

    def http(path):
        if path.startswith("/v1/events?"):
            return FAU_EVENTS + BB_EVENTS
        if path == "/v1/events/cfb%3A2026-12-18-CONN-FAU/lines":
            return lines
        return _http(path)

    res = bestbook.bestbook_pass(engine, cid, datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc), http=http)
    assert res["errors"] == [] and all(u["game_id"] != gid for u in res["unmatched"])
    q = _quotes(engine, gid)
    assert q[("spread", "away")][0] == -1.5 and q[("spread", "away")][2].startswith("bestbook")
    assert q[("spread", "home")][0] == 1.5 and q[("total", "over")][0] == 69.5
    assert q[("ml", "away")][2].startswith("bestbook") and q[("ml", "home")][2].startswith("bestbook")
