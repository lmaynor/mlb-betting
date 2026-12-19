"""Live alt lines: the live branch of slips.validate_slip runs the same alt check as the pregame branch,
priced from the LIVE main quote (owner go 2026-12-18). The opposite side anchors the de-vig, so it must
clear the same live discipline as the picked side: live-sourced and inside the live age limit.
Pure validation plus one store-level placement; pregame alt behaviour is pinned in test_contest_altlines.py."""
from datetime import datetime, timedelta, timezone

import pytest

from contest import store
from contest.altlines import alt_price
from contest.espn import parse_event
from contest.odds import american_to_decimal, payout_cents
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.slips import GameInfo, Leg, Quote, Slip, SlipError, validate_slip
from contest.sync import sync_events
from tests._contest_engine import make_engine
from tests.test_contest_live import _live_espn
from tests.test_contest_service import KICK

NOW = KICK + timedelta(minutes=75)          # mid-Q3 of game 1
RULES = ContestRules(sport="ncaaf", live_enabled=True, cashout_sigmas={"spread": 13.5, "total": 13.0},
                     key_weights_override={0: 1.0})
GAMES = {1: GameInfo(KICK, "scheduled", period=3, clock_s=300.0, is_live=True),
         2: GameInfo(KICK + timedelta(hours=3), "scheduled")}


def q(line, price=-110, at=NOW - timedelta(seconds=10), source="kalshi-live"):
    return Quote(line, price, at, source=source)


def spread_board(line=-11.0, home_px=-114, away_px=-106, **kw):
    return {(1, "spread", "home"): q(line, home_px, **kw), (1, "spread", "away"): q(-line, away_px, **kw)}


def model_price(brd, market, side, line, rules=RULES):
    sides = {"spread": ("home", "away"), "total": ("over", "under")}[market]
    other = sides[1] if side == sides[0] else sides[0]
    return alt_price(market, side, brd[(1, market, side)], brd[(1, market, other)], line, rules)


def check(s, brd, rules=RULES, games=GAMES):
    validate_slip(s, rules, 500_000, 0, NOW, games, brd)


def test_a_live_alt_leg_at_the_model_price_off_the_live_quote_places():
    brd = spread_board()
    price = model_price(brd, "spread", "home", -13.5)
    assert price is not None and price != -114                     # a real alt price, not the main quote's
    check(Slip("straight", (Leg(1, "spread", "home", -13.5, price),), 10_000, "k"), brd)


def test_a_live_alt_total_at_the_model_price_places():
    brd = {(1, "total", "over"): q(58.0, 104), (1, "total", "under"): q(58.0, -128)}
    price = model_price(brd, "total", "over", 55.5)
    assert price is not None
    check(Slip("straight", (Leg(1, "total", "over", 55.5, price),), 10_000, "k"), brd)


def test_the_live_alt_price_tracks_the_live_main_quote():
    # the same alt line priced off two different live main quotes gives two different model prices, and a leg
    # carrying the price from the old quote is refused once the board has moved
    brd_a = spread_board(line=-11.0)
    brd_b = spread_board(line=-7.0, home_px=-120, away_px=100)
    price_a = model_price(brd_a, "spread", "home", -13.5)
    price_b = model_price(brd_b, "spread", "home", -13.5)
    assert price_a != price_b
    with pytest.raises(SlipError) as e:
        check(Slip("straight", (Leg(1, "spread", "home", -13.5, price_a),), 10_000, "k"), brd_b)
    assert e.value.code == "PRICE_CHANGED" and e.value.detail["price"] == price_b and e.value.detail["line"] == -13.5
    check(Slip("straight", (Leg(1, "spread", "home", -13.5, price_b),), 10_000, "k"), brd_b)


def test_a_live_alt_leg_with_the_wrong_price_is_price_changed_with_the_model_price():
    brd = spread_board()
    good = model_price(brd, "spread", "home", -13.5)
    with pytest.raises(SlipError) as e:
        check(Slip("straight", (Leg(1, "spread", "home", -13.5, good - 20),), 10_000, "k"), brd)
    assert e.value.code == "PRICE_CHANGED" and e.value.detail["price"] == good and e.value.detail["line"] == -13.5


def test_a_live_alt_line_outside_the_ladder_is_bad_line():
    brd = spread_board()
    with pytest.raises(SlipError) as e:
        check(Slip("straight", (Leg(1, "spread", "home", -25.5, 300),), 10_000, "k"), brd)   # past the 14-point reach
    assert e.value.code == "BAD_LINE"
    with pytest.raises(SlipError) as e:
        check(Slip("straight", (Leg(1, "spread", "home", -13.25, 150),), 10_000, "k"), brd)  # off the half-point grid
    assert e.value.code == "BAD_LINE"


def test_a_live_alt_leg_is_refused_when_the_main_side_is_not_live_sourced():
    brd = spread_board(source="draftkings")
    price = model_price(brd, "spread", "home", -13.5)
    with pytest.raises(SlipError) as e:
        check(Slip("straight", (Leg(1, "spread", "home", -13.5, price),), 10_000, "k"), brd)
    assert e.value.code == "NO_QUOTE"


def test_a_live_alt_leg_is_refused_when_the_main_side_is_stale():
    brd = spread_board(at=NOW - timedelta(seconds=91))            # live age limit is 90s
    price = model_price(brd, "spread", "home", -13.5)
    with pytest.raises(SlipError) as e:
        check(Slip("straight", (Leg(1, "spread", "home", -13.5, price),), 10_000, "k"), brd)
    assert e.value.code == "QUOTE_STALE"


def test_a_live_alt_leg_is_refused_when_the_opposite_side_is_not_live_sourced():
    brd = spread_board()
    brd[(1, "spread", "away")] = q(11.0, -106, source="draftkings")
    price = model_price(brd, "spread", "home", -13.5)
    with pytest.raises(SlipError) as e:
        check(Slip("straight", (Leg(1, "spread", "home", -13.5, price),), 10_000, "k"), brd)
    assert e.value.code == "NO_QUOTE"


def test_a_live_alt_leg_is_refused_when_the_opposite_side_is_stale():
    brd = spread_board()
    brd[(1, "spread", "away")] = q(11.0, -106, at=NOW - timedelta(seconds=91))
    price = model_price(brd, "spread", "home", -13.5)
    with pytest.raises(SlipError) as e:
        check(Slip("straight", (Leg(1, "spread", "home", -13.5, price),), 10_000, "k"), brd)
    assert e.value.code == "QUOTE_STALE"


def test_a_live_alt_leg_on_a_one_sided_board_is_price_changed_with_the_main_quote():
    brd = spread_board()
    del brd[(1, "spread", "away")]                                # one-sided board: no opposite quote to price an alt from
    with pytest.raises(SlipError) as e:
        check(Slip("straight", (Leg(1, "spread", "home", -13.5, 150),), 10_000, "k"), brd)
    assert e.value.code == "PRICE_CHANGED" and e.value.detail["line"] == -11.0 and e.value.detail["price"] == -114


def test_live_alt_lines_are_bad_line_when_the_flag_is_off():
    brd = spread_board()
    off = ContestRules(sport="ncaaf", live_enabled=True, cashout_sigmas={"spread": 13.5, "total": 13.0},
                       key_weights_override={0: 1.0}, alt_lines_enabled=False)
    with pytest.raises(SlipError) as e:
        check(Slip("straight", (Leg(1, "spread", "home", -13.5, 150),), 10_000, "k"), brd, off)
    assert e.value.code == "BAD_LINE"


def test_a_live_alt_leg_is_game_closed_when_live_betting_is_off():
    brd = spread_board()
    price = model_price(brd, "spread", "home", -13.5)
    off = ContestRules(sport="ncaaf", live_enabled=False, cashout_sigmas={"spread": 13.5, "total": 13.0},
                       key_weights_override={0: 1.0})
    with pytest.raises(SlipError) as e:
        check(Slip("straight", (Leg(1, "spread", "home", -13.5, price),), 10_000, "k"), brd, off)
    assert e.value.code == "GAME_CLOSED"


def test_a_live_alt_leg_rides_in_a_parlay_with_a_pregame_leg():
    brd = {**spread_board(),
           (2, "spread", "home"): q(-7.0, -110, source="draftkings"),
           (2, "spread", "away"): q(7.0, -110, source="draftkings")}
    price = model_price(brd, "spread", "home", -13.5)
    parlay = Slip("parlay", (Leg(1, "spread", "home", -13.5, price), Leg(2, "spread", "home", -7.0, -110)), 10_000, "p")
    check(parlay, brd)


def test_the_live_main_line_leg_is_still_exact_match():
    brd = spread_board()
    check(Slip("straight", (Leg(1, "spread", "home", -11.0, -114),), 10_000, "k"), brd)
    with pytest.raises(SlipError) as e:
        check(Slip("straight", (Leg(1, "spread", "home", -11.0, -110),), 10_000, "k"), brd)
    assert e.value.code == "PRICE_CHANGED" and e.value.detail["line"] == -11.0 and e.value.detail["price"] == -114


def test_a_live_alt_bet_places_and_grades_at_its_own_line(tmp_path):
    eng = make_engine(tmp_path)
    ensure_schema(eng)
    cid = store.create_contest(eng, "bowls", "Bowls", RULES, NOW)
    store.create_invite(eng, cid, "INV", 10, NOW)
    store.join_contest(eng, cid, "u1", "Alice", "INV", NOW)
    sync_events(eng, cid, [parse_event(_live_espn("401", period=3, clock_s=252.0))], NOW)
    gid = store.games_of(eng, cid)[0]["id"]
    brd = {(gid, "spread", "home"): q(-3.5, -110), (gid, "spread", "away"): q(3.5, -110)}
    price = alt_price("spread", "home", brd[(gid, "spread", "home")], brd[(gid, "spread", "away")], -6.5, RULES)
    assert price is not None
    bet = store.place_bet(eng, cid, "u1", Slip("straight", (Leg(gid, "spread", "home", -6.5, price),), 10_000, "k1"), NOW, brd)
    assert bet["phase"] == "live"
    assert store.entry_of(eng, cid, "u1")["balance_cents"] == 490_000

    store.settle_game(eng, gid, 28, 17, NOW + timedelta(hours=1))   # home by 11: covers -6.5, would also cover -3.5
    assert store.bets_of(eng, cid, "u1")[0]["status"] == "won"
    assert store.entry_of(eng, cid, "u1")["balance_cents"] == 490_000 + payout_cents(10_000, american_to_decimal(price))
    assert store.reconcile(eng, cid) == []
