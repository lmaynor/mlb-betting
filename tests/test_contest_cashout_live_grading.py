"""contest.cashout live grading (Dec 19, 2026): a leg on a live game is graded against the game as it stands.

The case of record is Luc's bet 36 (production, bowls-2026): a $1,000 sgpx whose same-game group held
Iowa +4 and Under 36.5 on Iowa @ Tennessee. Tennessee's Q4 7:39 touchdown took the score to 19-24 (43 points),
past the under's line: the parlay's true win probability was exactly 0. The pre-fix pricer never read the
score: it valued the dead under off the live total line (46.5) through the full-game sigma and served
$306.84 for the bet on the board of 20:19:25Z (verified against production data; Luc saw $407 at 14:16 CT
on the board of that minute). These tests pin the served number, then the fix.
"""
import json
import math
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa
from sqlalchemy import text

from contest import store
from contest.cashout import CashoutRefused, _live_sigma_scale, _win_probability, cashout_offer, leg_probability
from contest.odds import american_to_decimal, payout_cents
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.slips import GameInfo, Leg, Quote

NOW = datetime(2026, 12, 19, 20, 19, 25, tzinfo=timezone.utc)
KICK = NOW - timedelta(hours=3)
RULES = ContestRules(sport="ncaaf", live_enabled=True)   # production shape: sigmas 15.0/15.5, 5% margin, key weights {3: 2.5, 7: 1.9}


def Q(line, price, src=None, age_s=10):
    return Quote(line, price, NOW - timedelta(seconds=age_s), src)


def live_board(markets):
    """{(market, side): (line, price)} -> a board for game 8 with live-sourced quotes."""
    return {(8, m, s): Q(ln, px, "bestbook-live") for (m, s), (ln, px) in markets.items()}


# The board games_json served for Iowa @ Tennessee at 20:19:25Z: Q4 7:32, Iowa 19, Tennessee 24.
GAME8_LIVE = {
    ("spread", "home"): (-3.5, -233), ("spread", "away"): (3.5, 186),
    ("total", "over"): (46.5, -102), ("total", "under"): (46.5, -118),
    ("ml", "home"): (None, -400), ("ml", "away"): (None, 306),
}
GAME8 = GameInfo(KICK, "scheduled", period=4, clock_s=452.0, is_live=True, home_score=24, away_score=19)

BET36_LEGS = [
    Leg(8, "spread", "away", 4.0, -112),     # Iowa +4
    Leg(8, "total", "under", 36.5, -102),    # Under 36.5: dead at 43 points scored
    Leg(10, "spread", "home", -6.5, -140),   # Miami -6.5 (pregame)
    Leg(9, "spread", "home", -17.0, -120),   # Texas -17 (pregame)
]


def bet36_board():
    b = live_board(GAME8_LIVE)
    b.update({
        (9, "spread", "home"): Q(-18.5, -105), (9, "spread", "away"): Q(18.5, -115),
        (9, "total", "over"): Q(51.5, -108), (9, "total", "under"): Q(51.5, -112),
        (9, "ml", "home"): Q(None, -1033), (9, "ml", "away"): Q(None, 650),
        (10, "spread", "home"): Q(-7.5, -110), (10, "spread", "away"): Q(7.5, -110),
        (10, "total", "over"): Q(61.5, -115), (10, "total", "under"): Q(61.5, -105),
        (10, "ml", "home"): Q(None, -309), (10, "ml", "away"): Q(None, 245),
    })
    return b


def test_bet36_served_number_reconstructed_then_refused_on_the_score():
    board = bet36_board()
    games = {8: GAME8, 9: GameInfo(KICK, "scheduled"), 10: GameInfo(KICK, "scheduled")}
    # The pre-fix math, piece by piece (no game state: full-game sigmas, no score): exactly what production served.
    p, pieces = _win_probability(BET36_LEGS, board, RULES)
    payout = payout_cents(100_000, american_to_decimal(1085))
    served = math.floor(payout * p * 0.95)
    assert pieces[0] == pytest.approx(0.0948, abs=0.001)          # the dead game-8 pair, priced as a live chance
    assert served == 30_684                                       # $306.84 on a $1,000 stake, true value $0
    # With the score in hand, the under has already lost and the whole offer closes as LEG_LOST.
    with pytest.raises(CashoutRefused) as e:
        cashout_offer("sgpx", 100_000, BET36_LEGS, board, RULES, games, NOW,
                      leg_results=(None,) * 4, ticket_price=1085)
    assert e.value.code == "LEG_LOST"


def test_live_under_alive_but_banked_points_shrink_the_value():
    # Q4 11:05, 36 points scored (Iowa 19, Tennessee 17): the under 36.5 is alive by half a point, but any
    # score kills it. The full-game sigma still gives it ~30%; the remaining game gives it ~11%.
    leg = Leg(8, "total", "under", 36.5, -102)
    board = live_board({("total", "over"): (44.5, -110), ("total", "under"): (44.5, -110)})
    games = {8: GameInfo(KICK, "scheduled", period=4, clock_s=665.0, is_live=True, home_score=17, away_score=19)}
    o = cashout_offer("straight", 10_000, [leg], board, RULES, games, NOW)
    scale = _live_sigma_scale(games[8])
    assert o.win_prob == pytest.approx(leg_probability(leg, board, 15.5 * scale, RULES))
    unscaled = leg_probability(leg, board, 15.5, RULES)
    assert o.win_prob < 0.5 * unscaled
    assert 0 < o.cents < 10_000 * 0.25


def test_live_favourite_spread_grades_up_with_the_remaining_sigma():
    # Home leads 24-7 in the third; the held -6.5 is far likelier over the remaining game than a full one.
    leg = Leg(8, "spread", "home", -6.5, -110)
    board = live_board({("spread", "home"): (-13.5, -110), ("spread", "away"): (13.5, -110)})
    games = {8: GameInfo(KICK, "scheduled", period=3, clock_s=600.0, is_live=True, home_score=24, away_score=7)}
    o = cashout_offer("straight", 10_000, [leg], board, RULES, games, NOW)
    unscaled = leg_probability(leg, board, 15.0, RULES)
    assert o.win_prob > unscaled + 0.05
    assert o.cents > 10_000                       # a live favourite in control cashes out above the stake


def test_live_underdog_spread_grades_down_with_the_remaining_sigma():
    # Away trails by 17 with 6:40 left in the fourth; the comeback tail is far thinner than a full game of it.
    leg = Leg(8, "spread", "away", 10.5, -110)
    board = live_board({("spread", "home"): (-17.5, -110), ("spread", "away"): (17.5, -110)})
    games = {8: GameInfo(KICK, "scheduled", period=4, clock_s=400.0, is_live=True, home_score=24, away_score=7)}
    o = cashout_offer("straight", 10_000, [leg], board, RULES, games, NOW)
    unscaled = leg_probability(leg, board, 15.0, RULES)
    assert o.win_prob < 0.5 * unscaled
    assert o.cents > 500                          # thin, but still above the 5%-of-stake closure


def test_position_worth_under_five_percent_of_stake_closes():
    # Two live spread legs, both blown out late: no leg is score-decided, but the pair's live fair value is
    # a rounding error. Cash out closes (DEAD) instead of offering a nominal amount.
    legs = [Leg(1, "spread", "away", 3.0, 150), Leg(2, "spread", "home", -3.0, -110)]
    board = {
        (1, "spread", "away"): Q(24.5, -110, "bestbook-live"), (1, "spread", "home"): Q(-24.5, -110, "bestbook-live"),
        (2, "spread", "home"): Q(17.5, -110, "bestbook-live"), (2, "spread", "away"): Q(-17.5, -110, "bestbook-live"),
    }
    games = {g: GameInfo(KICK, "scheduled", period=4, clock_s=300.0, is_live=True, home_score=35, away_score=10) for g in (1, 2)}
    with pytest.raises(CashoutRefused) as e:
        cashout_offer("parlay", 10_000, legs, board, RULES, games, NOW)
    assert e.value.code == "DEAD"


def test_position_just_above_five_percent_still_offers():
    leg = Leg(8, "spread", "away", 3.0, -110)
    board = live_board({("spread", "home"): (-13.5, -110), ("spread", "away"): (13.5, -110)})
    games = {8: GameInfo(KICK, "scheduled", period=4, clock_s=600.0, is_live=True, home_score=24, away_score=14)}
    o = cashout_offer("straight", 10_000, [leg], board, RULES, games, NOW)
    assert 500 < o.cents < 1_000                  # ~7.8% of the stake: offered, above the closure


def test_decided_over_drops_out_of_the_probability_and_still_pays():
    legs = [Leg(8, "total", "over", 36.5, -110), Leg(8, "spread", "away", 4.0, -112)]
    board = live_board(GAME8_LIVE)
    o = cashout_offer("parlay", 10_000, legs, board, RULES, {8: GAME8}, NOW)
    scale = _live_sigma_scale(GAME8)
    assert o.win_prob == pytest.approx(leg_probability(legs[1], board, 15.0 * scale, RULES))
    # The decided over (43 points banked against a 36.5 line) has WON: it drops out of the probability but
    # stays in the payout at its held price, so the payout is the full two-leg ticket. Until the Dec 22,
    # 2026 cashout fix this asserted the survivor's payout alone (the same settled-winner shrinkage as the
    # graded-results path; ruling RUL-20261222-cashout-pricing).
    assert o.payout_cents == payout_cents(10_000, american_to_decimal(-110) * american_to_decimal(-112))
    assert o.cents > 0


def test_store_games_for_carries_the_live_score(tmp_path):
    # The decided-leg grading reads the score off GameInfo; store._games_for must carry it from state_json.
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'contest.db'}")
    ensure_schema(engine)
    cid = store.create_contest(engine, "bowls-2026", "Bowl Bankroll", RULES, NOW)
    gid = store.upsert_game(engine, cid, "ev8", KICK, "Iowa", "Tennessee", round_label="Bowl")
    state = {"home_score": 24, "away_score": 19, "period": 4, "clock_s": 452.0, "display_clock": "7:32"}
    with engine.begin() as c:
        c.execute(text("UPDATE contest_game SET state_json = :s WHERE id = :g"), {"s": json.dumps(state), "g": gid})
    with engine.connect() as c:
        g = store._games_for(c, cid, [Leg(gid, "total", "under", 36.5, -102)])[gid]
    assert g.is_live and g.period == 4 and g.clock_s == 452.0
    assert (g.home_score, g.away_score) == (24, 19)


def test_total_leg_sitting_exactly_on_its_line_drops_out():
    # 43 points scored: under 43.0 can at best push, over 43.0 cannot lose. Either way the leg is done;
    # as the only leg, nothing remains to price and the offer closes as finished.
    board = live_board(GAME8_LIVE)
    for side in ("under", "over"):
        with pytest.raises(CashoutRefused) as e:
            cashout_offer("straight", 10_000, [Leg(8, "total", side, 43.0, -110)], board, RULES, {8: GAME8}, NOW)
        assert e.value.code == "GAME_CLOSED"
