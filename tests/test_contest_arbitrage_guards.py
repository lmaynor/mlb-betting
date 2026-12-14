"""The OPS-110 arbitrage guards (Dec 14 2026), closing the two gaps of the odds-source audit:

  A. the overround floor at quote composition (contest.pricing): a composed pair that sums under 1.045 total
     implied probability is repaired -- a single book's own pair when one clears the floor, else a shade --
     and stamped "<source>+floored", so the board never posts a negative-overround pair;
  B. the both-sides hedge guard (validate_slip within a ticket, store._hedge_check across bets): an entry may
     not hold both sides of the same (game, market, line), in one ticket or across separate bets;
  C. placement freshness (contest.freshness): a pregame quote older than 5 minutes is re-verified against a
     fresh pull of its game's pricing sources before the slip is validated; a moved price refuses
     PRICE_CHANGED, an unobtainable pull refuses QUOTE_STALE.

Offline: every feed is a fake callable or a monkeypatched pull, per the suite's hermetic rule.
"""
from datetime import timedelta

import pytest

from contest import bestbook, freshness, pricing, service, store
from contest.altlines import alt_price
from contest.pricing import compose_pair, overround
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.service import RequestError
from contest.slips import GameInfo, Leg, Quote, Slip, SlipError, validate_slip
from contest.sync import sync_events
from tests._contest_engine import make_engine
from tests.test_contest_bestbook import _price, _row
from tests.test_contest_service import KICK, NOW, espn_event

SLUG = "bowls"
RULES = ContestRules(sport="ncaaf")


# ------------------------------------------------------------------------------------------------------------ the floor

def test_a_pair_at_or_above_the_floor_is_stored_exactly_as_composed():
    assert compose_pair(-110, -110) == (-110, -110, False)          # 1.0476: a normal book pair
    assert compose_pair(-108, -112) == (-108, -112, False)


def test_the_minus_105_pair_falls_back_to_the_single_book_pair():
    # Best-of-both -105/-105 (a locked 2.4% profit for a two-sided bettor) with two books posting their own
    # pairs at the line: the tightest pair that clears the floor wins, deterministically, in either order.
    cands = [(-110, -110), (-115, -105)]
    assert compose_pair(-105, -105, cands) == (-115, -105, True)
    assert compose_pair(-105, -105, cands[::-1]) == (-115, -105, True)
    assert overround(-115, -105) >= pricing.OVERRUND_FLOOR


def test_the_minus_105_pair_with_no_book_pair_is_shaded_on_the_worse_side():
    # No single-book pair clears the floor either (each book posts a sub-floor pair of its own): shade side B on a tie.
    a, b, adj = compose_pair(-105, -105, [(-102, -102), (-104, -104)])
    assert (a, b, adj) == (-105, -115, True)
    assert overround(a, b) >= pricing.OVERRUND_FLOOR
    assert compose_pair(-105, -105, [(-102, -102), (-104, -104)]) == (a, b, True)   # deterministic


def test_shading_keeps_the_better_side_and_moves_the_worse_one_minimally():
    # DraftKings' +185 / -225 sums to 1.0432: the worse side (-225) shades one tick at a time to -227.
    assert compose_pair(185, -225, [(185, -225)]) == (185, -227, True)
    assert overround(185, -226) < pricing.OVERRUND_FLOOR <= overround(185, -227)


def test_a_bestbook_rung_of_minus_105s_is_stored_as_the_single_book_pair():
    lines = [
        _row("spread", "BYU", -5.5, [_price("dk", -110, "yes"), _price("fan", -105, "yes"),
                                      _price("dk", -110, "no"), _price("fan", -105, "no")]),
        _row("total", None, 47.5, [_price("dk", -110, "yes"), _price("dk", -110, "no")]),
    ]
    q, adjusted = bestbook.quotes_from_lines_marked(lines, {"KU": "home", "BYU": "away"}, NOW)
    # composed best-of-both is -105/-105; dk's own -110/-110 pair is the only one clearing the floor
    assert q[("spread", "away")].price == -110 and q[("spread", "home")].price == -110
    assert adjusted == {("spread", "home"), ("spread", "away")}
    # the total's composed pair already clears the floor and is stored untouched
    assert q[("total", "over")].price == -110 and ("total", "over") not in adjusted


# ------------------------------------------------------------------------------------------------------------ the hedge guard

@pytest.fixture
def w(tmp_path):
    engine = make_engine(tmp_path)
    ensure_schema(engine)
    cid = store.create_contest(engine, SLUG, "Bowl Bankroll", RULES, NOW)
    store.create_invite(engine, cid, "WELCOME", 5, NOW)
    sync_events(engine, cid, [espn_event("1"), espn_event("2", kick=KICK + timedelta(hours=3))], NOW)
    service.join(engine, SLUG, "u1", {"inviteCode": "WELCOME", "displayName": "Alex"}, NOW)
    service.join(engine, SLUG, "u2", {"inviteCode": "WELCOME", "displayName": "Blake"}, NOW)
    return engine, cid


def _place(engine, user, kind, picks, key, stake=10_000, **kw):
    return service.place(engine, SLUG, user, {"kind": kind, "picks": picks, "stakeCents": stake, "key": key, **kw}, NOW)


def _pick(gid, market, side, line, price):
    return {"gameId": gid, "market": market, "side": side, "line": line, "price": price}


def test_a_second_straight_on_the_other_side_is_refused(w):
    engine, _ = w
    _place(engine, "u1", "straight", [_pick(1, "spread", "home", 5.5, -112)], "a")
    with pytest.raises(RequestError) as e:
        _place(engine, "u1", "straight", [_pick(1, "spread", "away", -5.5, -108)], "b")
    assert e.value.code == "HEDGE_BOTH_SIDES" and e.value.http == 409
    # the same side again, another market, and another player on the other side are all unaffected
    _place(engine, "u1", "straight", [_pick(1, "spread", "home", 5.5, -112)], "c")
    _place(engine, "u1", "straight", [_pick(1, "total", "over", 47.5, -108)], "d")
    _place(engine, "u2", "straight", [_pick(1, "spread", "away", -5.5, -108)], "e")


def test_a_hedge_through_a_parlay_leg_is_refused_and_an_alt_line_is_not_a_hedge(w):
    engine, cid = w
    _place(engine, "u1", "straight", [_pick(1, "total", "under", 47.5, -112)], "a")
    with pytest.raises(RequestError) as e:
        _place(engine, "u1", "parlay", [_pick(1, "total", "over", 47.5, -108), _pick(2, "spread", "home", 5.5, -112)], "b")
    assert e.value.code == "HEDGE_BOTH_SIDES"
    # the other side at a DIFFERENT line (an alt line) is a middle, not the same (game, market, line): allowed
    board = store.load_board(engine, cid)
    alt = alt_price("total", "over", board[(1, "total", "over")], board[(1, "total", "under")], 44.5, RULES)
    _place(engine, "u1", "straight", [_pick(1, "total", "over", 44.5, alt)], "c")


def test_a_ticket_holding_both_sides_is_refused_by_validate_slip():
    games = {1: GameInfo(KICK, "scheduled"), 2: GameInfo(KICK, "scheduled")}
    board = {(1, "spread", "home"): Quote(5.5, -112, NOW), (1, "spread", "away"): Quote(-5.5, -108, NOW),
             (2, "spread", "home"): Quote(5.5, -112, NOW)}
    slip = Slip("parlay", (Leg(1, "spread", "home", 5.5, -112), Leg(1, "spread", "away", -5.5, -108),
                           Leg(2, "spread", "home", 5.5, -112)), 10_000, "x")
    with pytest.raises(SlipError) as e:
        validate_slip(slip, RULES, 500_000, 0, NOW, games, board)
    assert e.value.code == "HEDGE_BOTH_SIDES"


def test_a_cashed_out_position_no_longer_blocks_the_other_side(w):
    engine, _ = w
    f = _place(engine, "u1", "straight", [_pick(1, "spread", "home", 5.5, -112)], "a")
    bet_id = int(f["myBets"][0]["id"])
    with pytest.raises(RequestError) as e:
        service.cash_out(engine, SLUG, "u1", {"betIds": [bet_id], "expectedCents": 1}, NOW)
    service.cash_out(engine, SLUG, "u1", {"betIds": [bet_id], "expectedCents": e.value.detail["cents"]}, NOW)
    _place(engine, "u1", "straight", [_pick(1, "spread", "away", -5.5, -108)], "b")   # cashed out: not an open position


# ------------------------------------------------------------------------------------------------------------ freshness

def _stale_world(tmp_path, monkeypatch, espn_pull):
    """A contest whose board was written 20 minutes ago; the ESPN pull is stubbed to `espn_pull`."""
    engine = make_engine(tmp_path)
    ensure_schema(engine)
    cid = store.create_contest(engine, SLUG, "Bowl Bankroll", RULES, NOW)
    store.create_invite(engine, cid, "WELCOME", 5, NOW)
    sync_events(engine, cid, [espn_event("1")], NOW - timedelta(minutes=20))
    service.join(engine, SLUG, "u1", {"inviteCode": "WELCOME", "displayName": "Alex"}, NOW)
    monkeypatch.setattr(freshness, "_espn_pull", espn_pull)
    monkeypatch.setattr(freshness, "_bestbook_pull", lambda *a, **k: None)
    monkeypatch.setattr(freshness, "_seed_pull", lambda *a, **k: None)
    return engine, cid


def test_a_stale_quote_with_an_unchanged_fresh_pull_is_accepted_at_the_stored_price(tmp_path, monkeypatch):
    def pull(engine, contest, game, now, http=None):
        sync_events(engine, contest["id"], [espn_event("1")], now)      # ESPN serves the same lines again
    engine, _ = _stale_world(tmp_path, monkeypatch, pull)
    f = service.place(engine, SLUG, "u1", {"kind": "straight", "picks": [_pick(1, "spread", "home", 5.5, -112)],
                                           "stakeCents": 10_000, "key": "k"}, NOW)
    assert f["balanceCents"] == 490_000 and f["myBets"][0]["legs"][0]["price"] == -112


def test_a_stale_quote_whose_fresh_price_moved_is_refused_price_changed(tmp_path, monkeypatch):
    def pull(engine, contest, game, now, http=None):
        sync_events(engine, contest["id"], [espn_event("1", spread="+4.5")], now)   # the line moved a point
    engine, _ = _stale_world(tmp_path, monkeypatch, pull)
    with pytest.raises(RequestError) as e:
        service.place(engine, SLUG, "u1", {"kind": "straight", "picks": [_pick(1, "spread", "home", 5.5, -112)],
                                           "stakeCents": 10_000, "key": "k"}, NOW)
    # the stale price is never accepted: the old main line now prices as an alt off the FRESH main quote, and
    # the named -112 is not that price, so the slip refuses PRICE_CHANGED and nothing is written
    assert e.value.code == "PRICE_CHANGED"
    assert service.feed(engine, SLUG, "u1", NOW)["balanceCents"] == 500_000
    # and the board now carries the fresh line, which takes bets at the fresh price
    f = service.place(engine, SLUG, "u1", {"kind": "straight", "picks": [_pick(1, "spread", "home", 4.5, -112)],
                                           "stakeCents": 10_000, "key": "k2"}, NOW)
    assert f["balanceCents"] == 490_000 and f["myBets"][0]["legs"][0]["line"] == 4.5


def test_a_stale_quote_with_no_pull_obtainable_is_refused_never_accepted(tmp_path, monkeypatch):
    engine, _ = _stale_world(tmp_path, monkeypatch, lambda *a, **k: None)             # every pull comes back empty
    with pytest.raises(RequestError) as e:
        service.place(engine, SLUG, "u1", {"kind": "straight", "picks": [_pick(1, "spread", "home", 5.5, -112)],
                                           "stakeCents": 10_000, "key": "k"}, NOW)
    assert e.value.code == "QUOTE_STALE" and e.value.http == 409
    assert service.feed(engine, SLUG, "u1", NOW)["balanceCents"] == 500_000


def test_a_fresh_quote_triggers_no_pull_at_all(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("no pull may run for a fresh quote")
    engine = make_engine(tmp_path)
    ensure_schema(engine)
    cid = store.create_contest(engine, SLUG, "Bowl Bankroll", RULES, NOW)
    store.create_invite(engine, cid, "WELCOME", 5, NOW)
    sync_events(engine, cid, [espn_event("1")], NOW - timedelta(minutes=4))          # 4 minutes old: inside the trigger
    service.join(engine, SLUG, "u1", {"inviteCode": "WELCOME", "displayName": "Alex"}, NOW)
    monkeypatch.setattr(freshness, "_espn_pull", boom)
    f = service.place(engine, SLUG, "u1", {"kind": "straight", "picks": [_pick(1, "spread", "home", 5.5, -112)],
                                           "stakeCents": 10_000, "key": "k"}, NOW)
    assert f["balanceCents"] == 490_000
