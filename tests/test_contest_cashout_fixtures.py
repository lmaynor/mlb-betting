"""Neon fixture suite for cash out pricing (ruling RUL-20261222-cashout-pricing, Section 3B), plus the
Dec 22, 2026 defect's own pins.

The defect: cashout priced the payout off the OPEN legs only, so a settled winner divided the offer by
its own decimal odds (and a live total leg the score had already decided did the same). The fix carries
two leg sets (contest/cashout.py): payout legs = won + open, probability legs = open only; pushes and
voids strip out of the payout and reprice the ticket, exactly as settlement treats them.

Haircut note: the ruling's expected offers are computed at its 6% base haircut. The contest's standing
cashout margin is 5% (ContestRules.cashout_margin_bp = 500, unchanged by the fix), so the offers below
land a touch above the ruling's point figures; every range asserted here is the ruling's range or a band
both haircuts satisfy, and the ruling's hard bounds on Luc's ticket are asserted exactly.
"""
import math
from datetime import datetime, timedelta, timezone

import pytest

from contest import sgp as sgp_model
from contest.cashout import CashoutRefused, _live_sigma_scale, cashout_offer, leg_probability
from contest.odds import american_to_decimal, devig, payout_cents
from contest.rules import ContestRules
from contest.sgp import build_group_model, ticket_price
from contest.slips import GameInfo, Leg, Quote, win_decimal

PROD = ContestRules(sport="ncaaf", live_enabled=True)   # production shape: 5% margin, NCAAF sigmas, key weights on

# Luc's ticket (Dec 22, 2026): $500 parlay at +793, full payout $4,466.
LUC_LEGS = [
    Leg(1, "spread", "home", -9.5, -112),     # Washington -9.5 vs Arizona State, live at halftime
    Leg(2, "spread", "away", 10.5, -108),     # Toledo +10.5 at Georgia Southern, final 21-13: WON
    Leg(3, "ml", "home", None, 145),          # Miami (OH) ML vs Delaware, final 28-9: WON
]
LUC_FULL_PAYOUT = payout_cents(50_000, american_to_decimal(-112) * american_to_decimal(-108) * american_to_decimal(145))
assert LUC_FULL_PAYOUT == 446_574

HALF_NOW = datetime(2026, 12, 23, 3, 38, tzinfo=timezone.utc)        # 21:38 CT Dec 22
HALF_KICK = datetime(2026, 12, 23, 1, 40, tzinfo=timezone.utc)
LUC_GAMES = {
    1: GameInfo(HALF_KICK, "scheduled", period=2, clock_s=0.0, is_live=True, home_score=31, away_score=14),
    2: GameInfo(HALF_KICK, "final", home_score=21, away_score=13),
    3: GameInfo(HALF_KICK, "final", home_score=28, away_score=9),
}


def luc_board(live_line=-20.5):
    """The halftime two-sided live quote for ASU @ Washington (Washington up 31-14, held line -9.5)."""
    f = HALF_NOW - timedelta(seconds=10)
    return {
        (1, "spread", "home"): Quote(live_line, -110, f, source="bestbook-live"),
        (1, "spread", "away"): Quote(-live_line, -110, f, source="bestbook-live"),
    }


def test_fixture_a_lucs_ticket_two_settled_winners_one_live_leg():
    """Ruling 3A, the hard assertion: legs 2 and 3 settled WON, Washington -9.5 live at halftime.
    Fair value at the code's halftime probability (0.832 at a -20.5 live line) on the FULL payout.
    The defective build offered $750 (payout base shrunk to $946.43, the live leg alone)."""
    o = cashout_offer("parlay", 50_000, LUC_LEGS, luc_board(-20.5), PROD, LUC_GAMES, HALF_NOW,
                      leg_results=(None, "win", "win"))
    assert o.payout_cents == LUC_FULL_PAYOUT                       # the winners still pay: $4,465.74
    assert o.win_prob == pytest.approx(0.832, abs=0.005)           # the live leg alone carries probability
    assert o.cents == 352_972                                      # $3,529.72 at the standing 5% margin
    assert 325_000 <= o.cents <= 361_000                           # the ruling's expected offer range
    assert 300_000 < o.cents < 390_000                             # the ruling's hard reject bounds


def test_fixture_a_conflation_is_gone_a_push_is_not_a_win():
    """The diagnosis's proof, inverted: marking the settled legs 'push' instead of 'win' must now CHANGE
    the offer. Pushes strip out of the payout (the ticket reprices to the live leg alone); wins do not."""
    won = cashout_offer("parlay", 50_000, LUC_LEGS, luc_board(-20.5), PROD, LUC_GAMES, HALF_NOW,
                        leg_results=(None, "win", "win"))
    pushed = cashout_offer("parlay", 50_000, LUC_LEGS, luc_board(-20.5), PROD, LUC_GAMES, HALF_NOW,
                           leg_results=(None, "push", "push"))
    assert pushed.payout_cents == payout_cents(50_000, american_to_decimal(-112))
    assert pushed.cents == 74_806
    assert won.cents > 4 * pushed.cents


def test_fixture_b1_pregame_parlay_at_placement_is_below_stake():
    """Ruling 3B: a 3-leg parlay immediately after placement (nothing settled, board at the held lines)
    cashes out strictly below stake: the de-vigged fair value less the margin, never a risk-free arb.
    Board: both spread legs two-sided -110/-110 at the held lines, the moneyline two-sided +135/-155."""
    now = datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc)
    kick = now + timedelta(hours=5)
    games = {g: GameInfo(kick, "scheduled") for g in (1, 2, 3)}
    t = now - timedelta(seconds=30)
    board = {
        (1, "spread", "home"): Quote(-9.5, -110, t), (1, "spread", "away"): Quote(9.5, -110, t),
        (2, "spread", "away"): Quote(10.5, -110, t), (2, "spread", "home"): Quote(-10.5, -110, t),
        (3, "ml", "home"): Quote(None, 135, t), (3, "ml", "away"): Quote(None, -155, t),
    }
    o = cashout_offer("parlay", 50_000, LUC_LEGS, board, PROD, games, now)
    assert o.payout_cents == LUC_FULL_PAYOUT
    assert o.cents == 43_674                                       # $436.74, inside the ruling's $430-$440 band
    assert o.cents < 50_000                                        # strictly below the $500 stake


def test_fixture_b2_a_pushed_leg_strips_out_of_the_payout():
    """Ruling 3B: of Luc's legs, Toledo (-108) PUSHES and Miami (OH) (+145) is WON, Washington live.
    P_eff reprices to the two-leg ticket (-112 x +145 = $2,318.75), NOT the full $4,466: the offer is
    ~$1.8k, not ~$3.4k. (The ruling's $1,787 is at p = 0.82 exactly and its 6% haircut; the code's
    halftime model gives p = 0.8203 at a -20.0 live line and the standing margin is 5%.)"""
    o = cashout_offer("parlay", 50_000, LUC_LEGS, luc_board(-20.0), PROD, LUC_GAMES, HALF_NOW,
                      leg_results=(None, "push", "win"))
    assert o.payout_cents == payout_cents(50_000, american_to_decimal(-112) * american_to_decimal(145)) == 231_875
    assert o.win_prob == pytest.approx(0.8203, abs=0.002)
    assert o.cents == 180_698
    assert o.cents < 250_000                                       # nowhere near the unstripped ~$3.4k


def test_fixture_b3_a_settled_lost_leg_disables_cashout():
    """Ruling 3B: 1 leg settled LOST (the other two WON): cash out is disabled, the ticket is lost."""
    with pytest.raises(CashoutRefused) as e:
        cashout_offer("parlay", 50_000, LUC_LEGS, luc_board(-20.5), PROD, LUC_GAMES, HALF_NOW,
                      leg_results=(None, "win", "loss"))
    assert e.value.code == "LEG_LOST"


def test_fixture_b4_an_unstarted_leg_prices_off_the_current_line_not_placement():
    """Ruling 3B: 2 legs settled WON, the third PREGAME and steamed heavily in the player's favour
    (bet at -110, now -200 two-sided against +170: de-vigged p = 0.6429, not the ~0.50 of placement).
    The offer must credit the steam. (The ruling's $2,090 is its $3,475 ticket at 6%; this ticket's
    full payout is $4,464.67 and the standing margin is 5%: $2,726.63, against $2,120.71 had the leg
    been priced at its placement probability.)"""
    now = datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc)
    kick = now + timedelta(hours=5)
    legs = [Leg(11, "ml", "home", None, 145), Leg(12, "spread", "home", -3.5, -110), Leg(13, "spread", "home", -3.5, -110)]
    games = {11: GameInfo(kick, "final"), 12: GameInfo(kick, "final"), 13: GameInfo(kick, "scheduled")}
    t = now - timedelta(seconds=30)
    board = {(13, "spread", "home"): Quote(-3.5, -200, t), (13, "spread", "away"): Quote(3.5, 170, t)}
    o = cashout_offer("parlay", 50_000, legs, board, PROD, games, now, leg_results=("win", "win", None))
    assert o.payout_cents == payout_cents(50_000, american_to_decimal(145) * american_to_decimal(-110) * american_to_decimal(-110))
    assert o.win_prob == pytest.approx(devig(-200, 170)) == pytest.approx(0.6429, abs=0.001)
    assert o.cents == 272_663
    assert o.cents > math.floor(o.payout_cents * 0.5 * 0.95)       # strictly more than placement-probability pricing


def test_fixture_b5_a_final_game_not_yet_graded_suspends_cashout():
    """Ruling 3B / Section 2 FINAL_PENDING_GRADE: every game is final on the scoreboard but one leg has
    no stored grade yet. Cash out suspends rather than pricing (or zeroing) the ungraded leg: the server
    state for this already exists (GameInfo.status == 'final' on an open leg), and the offer refuses."""
    now = datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc)
    kick = now - timedelta(hours=5)
    games = {g: GameInfo(kick, "final") for g in (1, 2, 3)}
    t = now - timedelta(seconds=30)
    board = {
        (1, "spread", "home"): Quote(-9.5, -110, t), (1, "spread", "away"): Quote(9.5, -110, t),
        (2, "spread", "away"): Quote(10.5, -110, t), (2, "spread", "home"): Quote(-10.5, -110, t),
        (3, "ml", "home"): Quote(None, 135, t), (3, "ml", "away"): Quote(None, -155, t),
    }
    with pytest.raises(CashoutRefused) as e:
        cashout_offer("parlay", 50_000, LUC_LEGS, board, PROD, games, now, leg_results=("win", "win", None))
    assert e.value.code == "GAME_CLOSED"


def test_fixture_b6_all_legs_settled_no_cashout():
    """Ruling Section 2: once every leg has settled there is nothing to cash out; the ticket goes
    straight to settlement."""
    now = datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc)
    kick = now + timedelta(hours=5)
    games = {g: GameInfo(kick, "final") for g in (1, 2, 3)}
    with pytest.raises(CashoutRefused) as e:
        cashout_offer("parlay", 50_000, LUC_LEGS, {}, PROD, games, now, leg_results=("win", "win", "win"))
    assert e.value.code == "GAME_CLOSED"


def test_fixture_b7_a_live_sgp_prices_the_joint_never_the_product():
    """Ruling 3B: a 2-leg SGP with both legs live prices through the same-game joint model (refit to the
    live board, thresholds at the held lines, sigmas scaled to the remaining game), never p1 x p2."""
    rules = ContestRules(sport="ncaaf", live_enabled=True, cashout_sigmas={"spread": 13.5, "total": 13.0},
                         key_weights_override={0: 1.0})
    now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    kick = now + timedelta(hours=5)
    legs = [Leg(1, "spread", "home", -14.5, -110), Leg(1, "total", "over", 51.5, -110)]
    game = GameInfo(kick, "scheduled", period=2, clock_s=300.0, is_live=True, home_score=14, away_score=7)
    t = now - timedelta(seconds=10)
    board = {
        (1, "spread", "home"): Quote(-14.5, -110, t, source="kalshi-live"), (1, "spread", "away"): Quote(14.5, -110, t, source="kalshi-live"),
        (1, "total", "over"): Quote(51.5, -110, t, source="kalshi-live"), (1, "total", "under"): Quote(51.5, -110, t, source="kalshi-live"),
        (1, "ml", "home"): Quote(None, -600, t, source="kalshi-live"), (1, "ml", "away"): Quote(None, 400, t, source="kalshi-live"),
    }
    o = cashout_offer("sgp", 10_000, legs, board, rules, {1: game}, now,
                      ticket_price=ticket_price(legs, board, rules))
    scale = _live_sigma_scale(game)
    conds = sgp_model.group_conditions_held(legs, board, rules, sigma_scale=scale)
    joint = sgp_model.joint_prob(conds["legs"], conds["rho"])
    product = (leg_probability(legs[0], board, 13.5 * scale, rules)
               * leg_probability(legs[1], board, 13.0 * scale, rules))
    assert conds["rho"] > 0.1
    assert o.win_prob == pytest.approx(joint)
    assert abs(o.win_prob - product) > 0.01                        # the joint is NOT the independent product


def test_a_won_leg_inside_a_same_game_group_holds_the_group_price():
    """Diagnosis open question, ruling Section 2 / brief: a won leg inside a same-game group does NOT
    trigger survivor repricing. The group's joint price holds in the payout base (win_decimal's group
    path over the payout legs, exactly as settlement prices a fully-won group); only a pushed or voided
    group leg reprices the survivors. The probability side prices the surviving legs on their own."""
    rules = ContestRules(sport="ncaaf", cashout_sigmas={"spread": 13.5, "total": 13.0}, key_weights_override={0: 1.0})
    now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    kick = now + timedelta(hours=5)
    legs = [Leg(1, "spread", "home", -14.5, -110), Leg(1, "total", "over", 51.5, -110), Leg(2, "spread", "home", -3.5, -110)]
    t = now - timedelta(seconds=30)
    board = {
        (1, "spread", "home"): Quote(-14.5, -110, t), (1, "spread", "away"): Quote(14.5, -110, t),
        (1, "total", "over"): Quote(51.5, -110, t), (1, "total", "under"): Quote(51.5, -110, t),
        (1, "ml", "home"): Quote(None, -600, t), (1, "ml", "away"): Quote(None, 400, t),
        (2, "spread", "home"): Quote(-3.5, -110, t), (2, "spread", "away"): Quote(3.5, -110, t),
    }
    gm = build_group_model(legs, board, rules)
    ticket = ticket_price(legs, board, rules)
    games = {1: GameInfo(kick, "scheduled"), 2: GameInfo(kick, "scheduled")}
    o = cashout_offer("sgpx", 10_000, legs, board, rules, games, now,
                      leg_results=("win", None, None), ticket_price=ticket, group_model=gm)
    full = payout_cents(10_000, win_decimal("sgpx", legs, rules, ticket, gm))
    survivors_only = payout_cents(10_000, win_decimal("sgpx", legs[1:], rules, ticket, gm))
    assert o.payout_cents == full == 65_540                        # the group price holds
    assert o.payout_cents > survivors_only                         # not the survivor repricing (36,446)
    assert o.win_prob == pytest.approx(0.25)                       # the two open legs at a flat board
