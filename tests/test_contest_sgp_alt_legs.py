"""Alt legs inside same-game groups (owner go 2026-12-19): a spread/total leg of an SGP, SGPx or grouped
parlay may sit on the served alt ladder, not only on the main line. Its latent threshold shifts by
(main - held) / sigma (contest.sgp.group_conditions, the group_conditions_held move), its carried price
must be the ladder price off the current main quote (the same alt check straights run, pregame and live),
and the 0.01 joint floor applies to the shifted joint. The fixture board is the diagnosis game of
Dec 19, 2026 (~/workspace/beezy/CONTEST-SGP-UNPRICED-PAIR-2026-12-19.md): Miami -8.5, total 61.5,
Texas Tech +10 at -135 the alt rung Luc's slip could not price."""
import json
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa

from tests._contest_engine import make_engine

from contest import store
from contest.altlines import alt_price
from contest.odds import american_to_decimal, payout_cents
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.sgp import group_conditions, group_conditions_held, joint_prob, sgp_price, ticket_price
from contest.slips import GameInfo, Leg, Quote, Slip, SlipError, validate_slip

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
KICK = NOW + timedelta(hours=5)
AFTER = KICK + timedelta(hours=4)
# Production-shaped rules from the diagnosis note: sgp margin 700bp (the default), rho override 0.17, sigmas 15.0 / 15.5 (the defaults).
R = ContestRules(sport="ncaaf", sgp_rho_bp=1700)


def diag_board(game_id=10, at=NOW):
    """The diagnosis board: spread -8.5 (home -105 / away -115), total 61.5 (-110 / -110), ML -330 / +260."""
    t = at - timedelta(seconds=30)
    return {
        (game_id, "spread", "home"): Quote(-8.5, -105, t), (game_id, "spread", "away"): Quote(8.5, -115, t),
        (game_id, "total", "over"): Quote(61.5, -110, t), (game_id, "total", "under"): Quote(61.5, -110, t),
        (game_id, "ml", "home"): Quote(None, -330, t), (game_id, "ml", "away"): Quote(None, 260, t),
    }


def ladder_price(board, game_id, market, side, line, rules=R):
    from contest.odds import OPPOSITE
    return alt_price(market, side, board[(game_id, market, side)], board[(game_id, market, OPPOSITE[side])], line, rules)


LUC_PAIR = (Leg(10, "spread", "away", 10.0, -135), Leg(10, "total", "over", 61.5, -110))


def test_the_screenshot_pair_prices():
    b = diag_board()
    assert ladder_price(b, 10, "spread", "away", 10.0) == -135          # the alt rung Luc held, at the price he held it
    assert sgp_price(LUC_PAIR, b, R) == 275                              # joint 0.2483 through the shifted latent, margin once
    gc = group_conditions(LUC_PAIR, b, R)
    assert joint_prob(gc["legs"], gc["rho"]) == pytest.approx(0.2483, abs=1e-3)
    spread_leg = next(m for m in gc["legs"] if m["market"] == "spread")
    assert spread_leg["hi"] == pytest.approx(0.12716, abs=1e-4)          # t_cover shifted by (main - held) / sigma = 1.5 / 15


def test_alt_spread_main_total_main_spread_alt_total_and_two_alt_legs_all_price():
    b = diag_board()
    main_spread = Leg(10, "spread", "away", 8.5, -115)
    alt_total = Leg(10, "total", "over", 58.5, ladder_price(b, 10, "total", "over", 58.5))
    assert alt_total.price == -155
    assert sgp_price((LUC_PAIR[0], LUC_PAIR[1]), b, R) == 275            # alt spread + main total
    assert sgp_price((main_spread, alt_total), b, R) == 250              # main spread + alt total
    assert sgp_price((LUC_PAIR[0], alt_total), b, R) == 220              # two alt legs in one group
    assert sgp_price((main_spread, LUC_PAIR[1]), b, R) == 310            # the main-line pair, for reference


def test_main_line_conditions_are_unchanged_placement_equals_held():
    b = diag_board()
    main_pair = (Leg(10, "spread", "away", 8.5, -115), Leg(10, "total", "over", 61.5, -110))
    assert group_conditions(main_pair, b, R) == group_conditions_held(main_pair, b, R)


def test_a_moneyline_leg_stays_main_only_and_pairs_with_an_alt_total():
    b = diag_board()
    alt_total = Leg(10, "total", "over", 58.5, ladder_price(b, 10, "total", "over", 58.5))
    ml_pair = (Leg(10, "ml", "home", None, -330), alt_total)
    assert sgp_price(ml_pair, b, R) is not None


def test_the_joint_floor_applies_to_the_shifted_joint():
    # An extreme main (home -24.5 at +200, total 41.5 with the over -500) puts both ladder-edge alt legs at
    # small marginals, opposed under the curve's clamped rho of 0.30: the shifted joint lands under the floor.
    t = NOW - timedelta(seconds=30)
    b = {
        (7, "spread", "home"): Quote(-24.5, 200, t), (7, "spread", "away"): Quote(24.5, -260, t),
        (7, "total", "over"): Quote(41.5, -500, t), (7, "total", "under"): Quote(41.5, 350, t),
        (7, "ml", "home"): Quote(None, 200, t), (7, "ml", "away"): Quote(None, -260, t),
    }
    rules = ContestRules(sport="ncaaf")
    legs = (Leg(7, "spread", "home", -38.5, ladder_price(b, 7, "spread", "home", -38.5, rules)),
            Leg(7, "total", "under", 27.5, ladder_price(b, 7, "total", "under", 27.5, rules)))
    assert all(leg.price is not None for leg in legs)                    # both legs ARE on the ladder
    gc = group_conditions(legs, b, rules)
    assert gc is not None and joint_prob(gc["legs"], gc["rho"]) < 0.01
    assert sgp_price(legs, b, rules) is None                             # ...and the floor still refuses the ticket


GAMES = {10: GameInfo(KICK, "scheduled"), 2: GameInfo(KICK, "scheduled")}


def test_the_screenshot_pair_validates_for_placement():
    validate_slip(Slip("sgp", LUC_PAIR, 10_000, "k", sgp_price(LUC_PAIR, diag_board(), R)), R, 500_000, 0, NOW, GAMES, diag_board())


def test_a_grouped_parlay_leg_on_the_ladder_validates_too():
    b = diag_board()
    b.update({
        (2, "spread", "home"): Quote(-3.5, -110, NOW - timedelta(seconds=30)),
        (2, "spread", "away"): Quote(3.5, -110, NOW - timedelta(seconds=30)),
        (2, "total", "over"): Quote(50.5, -110, NOW - timedelta(seconds=30)),
        (2, "total", "under"): Quote(50.5, -110, NOW - timedelta(seconds=30)),
        (2, "ml", "home"): Quote(None, -170, NOW - timedelta(seconds=30)),
        (2, "ml", "away"): Quote(None, 145, NOW - timedelta(seconds=30)),
    })
    legs = LUC_PAIR + (Leg(2, "ml", "home", None, -170),)               # SGPx shape: the alt-inclusive group plus a singleton
    slip = Slip("sgpx", legs, 10_000, "k", ticket_price(legs, b, R))
    validate_slip(slip, R, 500_000, 0, NOW, GAMES, b)


def test_an_alt_leg_at_the_wrong_ladder_price_is_price_changed():
    b = diag_board()
    legs = (Leg(10, "spread", "away", 10.0, -125), LUC_PAIR[1])          # the ladder says -135, not -125
    with pytest.raises(SlipError) as e:
        validate_slip(Slip("sgp", legs, 10_000, "k", 275), R, 500_000, 0, NOW, GAMES, b)
    assert e.value.code == "PRICE_CHANGED" and e.value.detail["price"] == -135


def test_a_moved_main_reprices_a_grouped_alt_leg_through_the_alt_check():
    moved = diag_board()
    t = NOW - timedelta(seconds=30)
    moved[(10, "spread", "home")] = Quote(-9.5, -110, t)                 # the main moved a point after the slip was built
    moved[(10, "spread", "away")] = Quote(9.5, -110, t)
    new_price = ladder_price(moved, 10, "spread", "away", 10.0)
    assert new_price is not None and new_price != -135
    with pytest.raises(SlipError) as e:
        validate_slip(Slip("sgp", LUC_PAIR, 10_000, "k", 275), R, 500_000, 0, NOW, GAMES, moved)
    assert e.value.code == "PRICE_CHANGED" and e.value.detail["price"] == new_price


def test_a_moved_main_can_take_a_grouped_alt_leg_off_the_ladder():
    moved = diag_board()
    t = NOW - timedelta(seconds=30)
    moved[(10, "spread", "home")] = Quote(-24.5, -110, t)                # +10 is now 14.5 points off the main: past the ladder's reach
    moved[(10, "spread", "away")] = Quote(24.5, -110, t)
    assert ladder_price(moved, 10, "spread", "away", 10.0) is None
    with pytest.raises(SlipError) as e:
        validate_slip(Slip("sgp", LUC_PAIR, 10_000, "k", 275), R, 500_000, 0, NOW, GAMES, moved)
    assert e.value.code == "BAD_LINE"


LIVE_R = ContestRules(sport="ncaaf", sgp_rho_bp=1700, live_enabled=True)
LIVE_GAMES = {10: GameInfo(KICK - timedelta(hours=2), "scheduled", period=2, clock_s=300.0, is_live=True),
              2: GameInfo(KICK, "scheduled")}


def live_board():
    b = diag_board()
    t = NOW - timedelta(seconds=10)
    for key, q in list(b.items()):
        b[key] = Quote(q.line, q.price, t, source="bestbook-live")
    b.update({
        (2, "spread", "home"): Quote(-3.5, -110, NOW - timedelta(seconds=30)),
        (2, "spread", "away"): Quote(3.5, -110, NOW - timedelta(seconds=30)),
        (2, "total", "over"): Quote(50.5, -110, NOW - timedelta(seconds=30)),
        (2, "total", "under"): Quote(50.5, -110, NOW - timedelta(seconds=30)),
        (2, "ml", "home"): Quote(None, -170, NOW - timedelta(seconds=30)),
        (2, "ml", "away"): Quote(None, 145, NOW - timedelta(seconds=30)),
    })
    return b


def test_a_live_sgpx_group_alt_leg_runs_the_live_alt_check():
    b = live_board()
    legs = LUC_PAIR + (Leg(2, "ml", "home", None, -170),)
    validate_slip(Slip("sgpx", legs, 10_000, "k", ticket_price(legs, b, LIVE_R)), LIVE_R, 500_000, 0, NOW, LIVE_GAMES, b)
    wrong = (Leg(10, "spread", "away", 10.0, -125), LUC_PAIR[1], Leg(2, "ml", "home", None, -170))
    with pytest.raises(SlipError) as e:
        validate_slip(Slip("sgpx", wrong, 10_000, "k", ticket_price(legs, b, LIVE_R)), LIVE_R, 500_000, 0, NOW, LIVE_GAMES, b)
    assert e.value.code == "PRICE_CHANGED" and e.value.detail["price"] == -135   # repriced off the LIVE main quote


# ------------------------------------------------------------------------------------------------ store: place and settle

@pytest.fixture
def world(tmp_path):
    engine = make_engine(tmp_path)
    ensure_schema(engine)
    cid = store.create_contest(engine, "sgp-alt", "SGP alt test", R, NOW)
    store.create_invite(engine, cid, "WELCOME", 5, NOW)
    gid = store.upsert_game(engine, cid, "ev10", KICK, "TTU", "MIA", round_label="Bowl")
    store.join_contest(engine, cid, "u1", "Alex", "WELCOME", NOW)
    return engine, cid, gid


def bal(world):
    engine, cid, _ = world
    with engine.connect() as c:
        return int(c.execute(sa.text("SELECT balance_cents FROM contest_entry WHERE user_id = 'u1'")).scalar_one())


def test_the_screenshot_pair_places_stores_the_shifted_model_and_pays_the_ticket(world):
    engine, cid, gid = world
    b = diag_board(gid)
    legs = (Leg(gid, "spread", "away", 10.0, -135), Leg(gid, "total", "over", 61.5, -110))
    ticket = sgp_price(legs, b, R)
    bet = store.place_bet(engine, cid, "u1", Slip("sgp", legs, 10_000, "k1", ticket), NOW, b)
    assert bet["ticket_price"] == 275 == ticket
    model = json.loads(bet["group_model"])
    spread_leg = next(m for m in model[0]["legs"] if m["market"] == "spread")
    assert spread_leg["hi"] == pytest.approx(0.12716, abs=1e-4)          # the stored model carries the shifted threshold
    store.settle_game(engine, gid, 35, 30, AFTER)                        # home by 5: away +10 covers; 65 points beats 61.5
    assert bal(world) == 500_000 - 10_000 + payout_cents(10_000, american_to_decimal(275))
    assert store.reconcile(engine, cid) == []


def test_a_pushed_alt_leg_drops_out_and_the_survivor_pays_at_its_own_ladder_price(world):
    engine, cid, gid = world
    b = diag_board(gid)
    over62 = ladder_price(b, gid, "total", "over", 62.0)
    legs = (Leg(gid, "spread", "away", 10.0, -135), Leg(gid, "total", "over", 62.0, over62))
    store.place_bet(engine, cid, "u1", Slip("sgp", legs, 10_000, "k2", sgp_price(legs, b, R)), NOW, b)
    store.settle_game(engine, gid, 30, 32, AFTER)                        # exactly 62 points pushes the alt total; away wins outright, +10 covers
    assert bal(world) == 500_000 - 10_000 + payout_cents(10_000, american_to_decimal(-135))
    assert store.reconcile(engine, cid) == []
