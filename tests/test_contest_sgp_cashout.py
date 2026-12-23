"""contest.cashout on same-game parlays: the group is valued under the placement correlation model
(contest/sgp.py), never as a product of independent leg probabilities."""
import math
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from contest.cashout import CashoutRefused, cashout_offer
from contest.odds import OPPOSITE, american_to_decimal, payout_cents
from contest.rules import ContestRules
from contest.sgp import build_group_model, group_conditions, group_conditions_held, joint_prob, ticket_price
from contest.slips import GameInfo, Leg, Quote

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
KICK = NOW + timedelta(hours=5)
FLAT = ContestRules(sport="ncaaf", cashout_sigmas={"spread": 13.5, "total": 13.0}, key_weights_override={0: 1.0})
GAMES = {1: GameInfo(KICK, "scheduled")}


def board(spread_line=-14.5, total_line=51.5, at=NOW, source=None):
    """A full two-sided board for game 1: spread and total at -110, moneyline -600/+400."""
    t = at - timedelta(seconds=30)
    q = {}

    def put(market, side, line, price):
        q[(1, market, side)] = Quote(line, price, t, source)

    put("spread", "home", spread_line, -110)
    put("spread", "away", -spread_line, -110)
    put("total", "over", total_line, -110)
    put("total", "under", total_line, -110)
    put("ml", "home", None, -600)
    put("ml", "away", None, 400)
    return q


def offer(kind, legs, brd, rules=FLAT, games=GAMES, now=NOW, **kw):
    return cashout_offer(kind, 10_000, legs, brd, rules, games, now, **kw)


SGP_LEGS = [Leg(1, "spread", "home", -14.5, -110), Leg(1, "total", "over", 51.5, -110)]


def test_two_leg_sgp_prices_off_the_correlation_model_not_the_product():
    brd = board()
    ticket = ticket_price(SGP_LEGS, brd, FLAT)
    o = offer("sgp", SGP_LEGS, brd, ticket_price=ticket)
    conds = group_conditions(SGP_LEGS, brd, FLAT)          # held lines == board lines: held conditions are the placement conditions
    joint = joint_prob(conds["legs"], conds["rho"])
    assert conds["rho"] > 0.1                              # a 14.5-point favourite: the OPS-157 curve gives real correlation
    assert o.win_prob == pytest.approx(joint)
    assert o.win_prob > 0.25                               # favourite + over, positively correlated: above the independent product
    payout = payout_cents(10_000, american_to_decimal(ticket))
    assert o.payout_cents == payout
    assert o.cents == math.floor(payout * joint * 0.95)
    assert o.leg_probs == pytest.approx((joint,))          # one joint piece, not two marginals


def test_two_leg_sgp_against_the_correlation_prices_below_the_product():
    legs = [Leg(1, "spread", "away", 14.5, -110), Leg(1, "total", "over", 51.5, -110)]   # underdog cover + over: opposed under rho > 0
    brd = board()
    o = offer("sgp", legs, brd, ticket_price=ticket_price(legs, brd, FLAT))
    conds = group_conditions(legs, brd, FLAT)
    assert o.win_prob == pytest.approx(joint_prob(conds["legs"], conds["rho"]))
    assert o.win_prob < 0.25


def test_three_leg_sgpx_with_a_group_model():
    legs = SGP_LEGS + [Leg(1, "ml", "home", None, -600)]
    brd = board()
    gm = build_group_model(legs, brd, FLAT)
    ticket = ticket_price(legs, brd, FLAT)
    o = offer("sgpx", legs, brd, ticket_price=ticket, group_model=gm)
    conds = group_conditions(legs, brd, FLAT)
    joint = joint_prob(conds["legs"], conds["rho"])
    assert o.win_prob == pytest.approx(joint)
    assert o.cents == math.floor(o.payout_cents * joint * 0.95)
    assert o.cents > 0


def test_a_moved_line_still_cash_out_at_the_held_line():
    brd = board(spread_line=-6.5)                          # the board moved: home is now -6.5, the player holds -3.5
    legs = [Leg(1, "spread", "home", -3.5, -110), Leg(1, "total", "over", 51.5, -110)]
    # -3.5 sits on the alt ladder off the moved -6.5 main, so placement conditions price it too (owner go
    # 2026-12-19), at exactly the shifted thresholds cash out reads at the held line.
    conds = group_conditions_held(legs, brd, FLAT)
    assert group_conditions(legs, brd, FLAT) == conds
    o = offer("sgp", legs, brd, ticket_price=ticket_price(legs, board(spread_line=-3.5), FLAT))
    assert o.win_prob == pytest.approx(joint_prob(conds["legs"], conds["rho"]))
    at_board = offer("sgp", [Leg(1, "spread", "home", -6.5, -110), Leg(1, "total", "over", 51.5, -110)], brd,
                     ticket_price=ticket_price([Leg(1, "spread", "home", -6.5, -110), Leg(1, "total", "over", 51.5, -110)], brd, FLAT))
    assert o.win_prob > at_board.win_prob                  # holding -3.5 against a -6.5 board is worth more


def test_sgp_cash_out_in_play_and_the_close_gates():
    live_rules = replace(FLAT, live_enabled=True)
    live_games = {1: GameInfo(KICK, "scheduled", period=2, clock_s=300.0, is_live=True)}
    brd = board(source="kalshi-live")
    ticket = ticket_price(SGP_LEGS, brd, FLAT)
    o = offer("sgp", SGP_LEGS, brd, rules=live_rules, games=live_games, ticket_price=ticket)
    assert o.cents > 0                                     # in play, second quarter: offered, at live quotes

    def refusal(games, rules=live_rules, brd=brd):
        with pytest.raises(CashoutRefused) as e:
            offer("sgp", SGP_LEGS, brd, rules=rules, games=games, ticket_price=ticket)
        return e.value.code

    late = {1: GameInfo(KICK, "scheduled", period=4, clock_s=119.0, is_live=True)}   # under 2:00 in the 4th: closed
    assert refusal(late) == "GAME_CLOSED"
    final = {1: GameInfo(KICK, "final")}
    assert refusal(final) == "GAME_CLOSED"
    pregame_source = board()                               # live game, only pregame quotes: no live price to cash against
    assert refusal(live_games, brd=pregame_source) == "NO_QUOTE"


def test_a_surviving_leg_cash_out_on_its_own():
    brd = board()
    ticket = ticket_price(SGP_LEGS, brd, FLAT)
    o = offer("sgp", SGP_LEGS, brd, leg_results=("win", None), ticket_price=ticket)
    assert o.win_prob == pytest.approx(0.5)                # the total leg alone, at a flat board
    # The won leg still PAYS at the full ticket price: survivor-at-its-own-price repricing is settlement's
    # treatment of a PUSHED leg, not a won one. (This assertion priced the survivor alone until the Dec 22,
    # 2026 cashout fix; that was the same defect as the cross-game parlay's, through win_decimal's
    # one-leg subset case. Ruling RUL-20261222-cashout-pricing: settled wins lock at p = 1.0 on the
    # original payout.)
    assert o.payout_cents == payout_cents(10_000, american_to_decimal(ticket))
    assert o.cents == math.floor(o.payout_cents * o.win_prob * 0.95)
    with pytest.raises(CashoutRefused) as e:               # a lost leg kills the whole slip, as before
        offer("sgp", SGP_LEGS, brd, leg_results=("loss", None), ticket_price=ticket)
    assert e.value.code == "LEG_LOST"


def test_sgp_without_a_stored_ticket_price_refuses():
    with pytest.raises(CashoutRefused) as e:
        offer("sgp", SGP_LEGS, board())
    assert e.value.code == "NO_QUOTE"
