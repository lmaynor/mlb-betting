"""The ParlayAPI seed pass (OPS-110): matching against full team names, modal-line + best-price selection, the
BestBook supersession rule, and the spend gate. Offline: ParlayAPI is a fake callable serving a recorded-shape
odds payload; ESPN still owns the slate and BestBook still outranks the seed."""
from datetime import timedelta

import pytest
from sqlalchemy import text

from contest import parlayseed, store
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
    # ESPN's slate (Kansas home, BYU away) with its DraftKings quotes, as in the BestBook suite.
    sync_events(engine, cid, [espn_event("1"), espn_event("2", kick=KICK + timedelta(hours=3))], NOW)
    return engine, cid


def _oc(name, price, point=None):
    d = {"name": name, "price": price}
    if point is not None:
        d["point"] = point
    return d


# ParlayAPI's board for the same game: full team names, orientation flipped (BYU listed as home), two books.
PA_EVENTS = [{
    "id": "pa-1", "sport_key": "americanfootball_ncaaf", "commence_time": KICK.strftime("%Y-%m-%dT%H:%M:%SZ"),
    "home_team": "BYU Cougars", "away_team": "Kansas Jayhawks",
    "bookmakers": [
        {"key": "booka", "title": "Book A", "markets": [
            {"key": "h2h", "outcomes": [_oc("BYU Cougars", -230), _oc("Kansas Jayhawks", 190)]},
            {"key": "spreads", "outcomes": [_oc("BYU Cougars", -110, -5.5), _oc("Kansas Jayhawks", -110, 5.5)]},
            {"key": "totals", "outcomes": [_oc("Over", -110, 47.5), _oc("Under", -110, 47.5)]},
        ]},
        {"key": "bookb", "title": "Book B", "markets": [
            {"key": "h2h", "outcomes": [_oc("BYU Cougars", -225), _oc("Kansas Jayhawks", 195)]},
            {"key": "spreads", "outcomes": [_oc("BYU Cougars", -105, -5.5), _oc("Kansas Jayhawks", -115, 5.5)]},
            {"key": "totals", "outcomes": [_oc("Over", -105, 47.5), _oc("Under", -115, 48.5)]},
        ]},
    ],
}]


def _http(url):
    assert url.startswith("https://parlay-api.com/v1/sports/americanfootball_ncaaf/odds?")
    return PA_EVENTS


def _quotes(engine, gid):
    with engine.connect() as c:
        rows = c.execute(text("SELECT market, side, line, price, source FROM contest_quote WHERE game_id = :g"),
                         {"g": gid}).all()
    return {(m, s): (ln, px, src) for m, s, ln, px, src in rows}


def test_the_seed_writes_modal_lines_at_the_best_price_with_its_source(w):
    engine, cid = w
    gid = store.games_of(engine, cid)[0]["id"]
    res = parlayseed.parlay_seed_pass(engine, cid, NOW, http=_http)
    assert res["credits"] == 3 and res["errors"] == []
    assert [u["game_id"] for u in res["unmatched"]] == [store.games_of(engine, cid)[1]["id"]]
    q = _quotes(engine, gid)
    # Contest orientation (Kansas home) even though ParlayAPI listed BYU at home; full names matched by prefix.
    # Every composed best-across-books pair here sums under the overround floor, so the floor repairs all three
    # (OPS-110 guards) and stamps them "+floored": the spread takes Book B's own pair, the total Book A's, and
    # the moneyline -- no single book's pair clears the floor -- shades BYU from -225 to -241.
    assert q[("ml", "home")] == (None, 195, "parlayapi+floored")       # Kansas, best across books
    assert q[("ml", "away")] == (None, -241, "parlayapi+floored")      # BYU, shaded to the floor
    assert q[("spread", "home")] == (5.5, -115, "parlayapi+floored")   # Kansas +5.5, Book B's pair
    assert q[("spread", "away")] == (-5.5, -105, "parlayapi+floored")  # BYU -5.5, Book B's pair
    assert q[("total", "over")] == (47.5, -110, "parlayapi+floored")   # modal total is 47.5 (Book B's 48.5 under is off-line)
    assert q[("total", "under")] == (47.5, -110, "parlayapi+floored")


def test_the_seed_never_overwrites_a_bestbook_market(w):
    engine, cid = w
    gid = store.games_of(engine, cid)[0]["id"]
    from contest.slips import Quote
    store.write_quotes(engine, gid, {("spread", "home"): Quote(5.5, -108, NOW),
                                     ("spread", "away"): Quote(-5.5, -108, NOW)}, NOW, source="bestbook")
    res = parlayseed.parlay_seed_pass(engine, cid, NOW, http=_http)
    assert res["kept_bestbook"] == 2
    q = _quotes(engine, gid)
    assert q[("spread", "home")] == (5.5, -108, "bestbook")
    assert q[("ml", "home")][2] == "parlayapi+floored"         # the other markets still seed (this pair is floor-repaired)


def test_fresh_seeds_do_not_refetch(w):
    engine, cid = w
    first = parlayseed.parlay_seed_pass(engine, cid, NOW, http=_http)
    assert first["credits"] == 3
    second = parlayseed.parlay_seed_pass(engine, cid, NOW + timedelta(hours=1), http=_http)
    assert second["credits"] == 0 and second.get("skipped")


def test_no_key_and_no_http_is_a_plain_noop(w):
    engine, cid = w
    res = parlayseed.parlay_seed_pass(engine, cid, NOW, api_key="")
    assert res["games"] == 0 and res["errors"] == [{"error": "PARLAY_API_KEY not set"}]


def test_matching_needs_the_pair_and_never_guesses():
    game = {"away_team": "BYU", "home_team": "Kansas", "commence_time": KICK}
    assert parlayseed.match_event(game, PA_EVENTS)["id"] == "pa-1"
    wrong_team = [dict(PA_EVENTS[0], home_team="Utah Utes")]
    assert parlayseed.match_event(game, wrong_team) is None
    assert parlayseed.match_event(game, PA_EVENTS + PA_EVENTS) is None   # ambiguous is a skip


def test_the_name_rule_handles_parlayapis_spelled_out_schools():
    m = parlayseed.names_match
    assert m("Army", "Army Black Knights") and m("Navy", "Navy Midshipmen")
    assert m("Boise St", "Boise State Broncos") and m("San Diego St", "San Diego State Aztecs")
    assert m("App State", "Appalachian State Mountaineers") and m("W Michigan", "Western Michigan Broncos")
    assert m("MTSU", "Middle Tennessee Blue Raiders") and m("Jax State", "Jacksonville State Gamecocks")
    assert m("Pitt", "Pittsburgh Panthers") and m("UConn", "Connecticut Huskies")
    assert m("Miami", "Miami Hurricanes") and m("Miami", "Miami (OH) RedHawks")
    # ^ both Miamis match by name on purpose: the pair + 90-minute window + unique-candidate rule do the
    # disambiguating, and a collision inside one window is refused, never guessed (see match_event).
    assert not m("Kansas", "Kentucky Wildcats") and not m("Army", "Navy Midshipmen")
