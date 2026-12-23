"""Cash out: sell an open bet back to the contest at what the current board says it is worth, less a margin.

    value = full payout x P(every leg still wins) x (1 - margin)          (rounded DOWN to the cent, never above the payout)

* P(leg) starts from the CURRENT two-sided price of the leg's market with the vig removed (that is where de-vigging is needed:
  a cash-out must value the bet at fair odds, then take the margin once, in the open).
* A leg bought at a different line than the board now shows is moved to the held line with the contest's margin model
  (contest/margin_model.py: a discretised normal refit to the current price, with key-number weights on football spreads). A line that
  moved IN YOUR FAVOR therefore lifts the value, and it can end above the stake (closing-line value). The same model prices alt
  lines, so buying an alt and cashing it out at once cannot beat the margin. Sigmas and key weights are placeholders fitted to one
  season of closing lines: UNVALIDATED.
* A parlay with legs on different games multiplies its legs' probabilities. Legs grouped on ONE game are valued together
  under the same bivariate-normal latent that priced them at placement (contest/sgp.py group_conditions_held: the latent is
  refit to the current board and each threshold is read at the line the player holds), never as a product of independent
  leg probabilities. A same-game group's full payout comes from the stored ticket price / group model, exactly as
  settlement prices it (slips.win_decimal).
* Offered only while every leg's game is unplayed and betting is open (the same 15-minute close as placing a bet) and every quote is
  fresh. In-game cash-out needs live prices we do not have except in the halftime window; teasers are priced from a fixed table and
  are not offered.
* LIVE GRADING (Dec 19, 2026): a leg on a live game is graded against the game as it stands, not as a fresh game.
  Points already scored decide a total leg outright (an under whose line the score has passed has LOST, however
  the board still prices it; an over at or past its line, or an under sitting exactly on it, can no longer lose
  or win respectively and drops out like a settled leg). The sigmas that move a held line to the live line are
  scaled by sqrt(seconds remaining / game length), so the model prices the REMAINING game's variance around
  the live line instead of a full game's: late in a game the same live line means a far tighter distribution.
  Before this, a certainly-lost under was priced off the live total with the full-game sigma and a dead parlay
  carried a cash-out worth a third of its stake (Luc's bet 36, Iowa/Tennessee, Dec 19, 2026: under 36.5 with 43
  points already scored, served $306.84 on a $1,000 stake at 20:19Z; see
  ~/workspace/beezy/CONTEST-CASHOUT-LIVE-GRADING-2026-12-19.md).
* A position whose live fair value falls below DEAD_VALUE_MAX_STAKE_BP of its stake is not offered at all:
  cash out closes rather than paying a nominal amount. The 5% figure is the owner's to tune.
* TWO LEG SETS (Dec 22, 2026; Neon ruling RUL-20261222-cashout-pricing): the payout and the probability are
  computed over different legs. PAYOUT legs = won legs + open legs: a settled winner is certain (p = 1.0 in
  the probability product) but it still PAYS, at its full held decimal. PROBABILITY legs = the open legs
  only. Push / void legs sit in neither set: settlement strips them from the payout and reprices the ticket
  without them, and the payout set inherits that by going through win_decimal exactly as settle_bet prices
  its winners. Before this split, one set (the open legs) fed both sides, so every settled winner silently
  divided the offer by its own decimal odds: Luc's Dec 22, 2026 parlay (two settled winners, Toledo +10.5
  and Miami (OH) ML, Washington -9.5 live at halftime) was offered $750 on a $4,466 payout because the
  payout base had shrunk to the live leg alone, $946.43. See
  ~/workspace/beezy/CASHOUT-DIAGNOSIS-2026-12-22.md.

Nothing here touches a database: store.cash_out applies an offer atomically.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Mapping, Sequence

from contest import sgp as sgp_model
from contest.margin_model import fair_prob_at
from contest.odds import OPPOSITE, american_to_decimal, devig, payout_cents
from contest.rules import ContestRules
from contest.slips import LIVE_QUOTE_SOURCES, GameInfo, Leg, Quote, live_closed, live_quote_unavailable, seconds_remaining, win_decimal


# Below this share of the stake (basis points), a position's cash out CLOSES instead of offering a nominal
# amount. 5% is a placeholder chosen Dec 19, 2026; it is the owner's number to tune.
DEAD_VALUE_MAX_STAKE_BP = 500



class CashoutRefused(Exception):
    """No offer, or an offer that no longer matches. `code` is machine-readable; `detail` carries data the client needs
    (for VALUE_CHANGED: the new value in cents)."""

    def __init__(self, code: str, message: str = "", detail: dict | None = None):
        super().__init__(f"{code}: {message}" if message else code)
        self.code, self.message, self.detail = code, message, detail or {}


@dataclass(frozen=True)
class CashoutOffer:
    cents: int                   # what the player would receive now
    payout_cents: int            # the full payout if every leg wins (at the prices held)
    win_prob: float              # chance every leg still wins, per the current board
    leg_probs: tuple[float, ...]


def leg_probability(leg: Leg, board: Mapping[tuple, Quote], sigma: float, rules: ContestRules) -> float:
    """P(this leg wins) on the current board, moved from the current line to the line the player holds."""
    q = board.get((leg.game_id, leg.market, leg.side))
    o = board.get((leg.game_id, leg.market, OPPOSITE[leg.side]))
    if q is None or o is None:
        raise CashoutRefused("NO_QUOTE", f"no two-sided price for game {leg.game_id} {leg.market}")
    p = devig(q.price, o.price)
    if leg.market == "ml":
        return p
    if leg.line is None or q.line is None:
        raise CashoutRefused("NO_QUOTE", "missing line")
    if leg.line == q.line:
        return p
    # the line the player HOLDS vs the line now on offer: refit the margin model to the current price, read it at the held line
    return fair_prob_at(leg.market, leg.side, p, q.line, leg.line, sigma, rules.key_weights() if leg.market == "spread" else None)


def _live_sigma_scale(g: GameInfo | None) -> float:
    """How much of the full game's variance is still to be played in a live game: sqrt of the share of
    regulation remaining, 1.0 pregame or when the clock is unknown. Variance accrues with time played, so
    the standard deviation of the FINAL margin/total around the live line scales with the square root."""
    if g is None or not g.is_live:
        return 1.0
    rem = seconds_remaining(g.period, g.clock_s)
    if rem is None:
        return 1.0
    return min(1.0, math.sqrt(max(rem, 0.0) / 3600.0))


def _live_leg_decided(leg: Leg, g: GameInfo | None) -> str | None:
    """'lost' or 'done' when the points already scored in a live game settle a total leg's fate, else None.

    Points cannot be un-scored, so a total leg's remaining uncertainty is only about points still to come:
    an over at or past its line cannot lose ('done': won, or a push at exactly the line, which settlement
    drops the same way); an under the score has passed cannot win or push ('lost'); an under sitting exactly
    on its line can at best push ('done'). Spread and moneyline legs are never decided this way: a margin
    can always move. Pregame legs and live legs without a stored score are untouched."""
    if g is None or not g.is_live or g.home_score is None or g.away_score is None:
        return None
    if leg.market != "total" or leg.line is None:
        return None
    scored = g.home_score + g.away_score
    if leg.side == "over":
        return "done" if scored >= leg.line else None
    if scored > leg.line:
        return "lost"
    return "done" if scored == leg.line else None


def _win_probability(remaining: Sequence[Leg], board: Mapping[tuple, Quote], rules: ContestRules,
                     games: Mapping[int, GameInfo] | None = None) -> tuple[float, tuple[float, ...]]:
    """P(every remaining leg wins) on the current board, and the per-piece probabilities whose product it is.

    Legs are grouped by game: a singleton contributes its own leg_probability; a same-game group of 2-3 contributes ONE
    piece, the group's joint probability under the placement correlation model refit to the current board, so the
    pieces still multiply to the win probability (a group's entry is the joint, not a per-leg marginal). A live game's
    pieces are priced with the remaining game's sigmas (see _live_sigma_scale)."""
    by_game: dict[int, list[Leg]] = {}
    for leg in remaining:
        by_game.setdefault(leg.game_id, []).append(leg)
    pieces: list[float] = []
    for game_id, g_legs in by_game.items():
        scale = _live_sigma_scale(games.get(game_id) if games else None)
        if len(g_legs) == 1:
            leg = g_legs[0]
            pieces.append(leg_probability(leg, board, 1.0 if leg.market == "ml" else rules.cashout_sigma(leg.market) * scale, rules))
        else:
            conds = sgp_model.group_conditions_held(g_legs, board, rules, sigma_scale=scale)
            if conds is None:
                raise CashoutRefused("NO_QUOTE", f"no same-game price for game {g_legs[0].game_id}")
            pieces.append(sgp_model.joint_prob(conds["legs"], conds["rho"]))
    return math.prod(pieces), tuple(pieces)


def cashout_offer(kind: str, stake_cents: int, legs: Sequence[Leg], board: Mapping[tuple, Quote], rules: ContestRules,
                  games: Mapping[int, GameInfo], now: datetime,
                  leg_results: Sequence[str | None] | None = None,
                  ticket_price: int | None = None, group_model=None) -> CashoutOffer:
    """The current cash-out value of an open straight, parlay, or same-game parlay, or CashoutRefused.

    `ticket_price` / `group_model` are the bet's stored placement figures (store passes them): a same-game parlay's
    payout is its ticket price while its group lives, exactly as settlement prices it. Boosted bets cash out on the
    base (unboosted) payout, as boosted parlays already do: the boost stays consumed (see store._restore_boost)."""
    if not rules.cashout_enabled:
        raise CashoutRefused("DISABLED", "cash out is off for this contest")
    if kind == "teaser":
        raise CashoutRefused("TEASER", "teasers cannot be cashed out")
    results = leg_results if leg_results is not None else (None,) * len(legs)
    # The two leg sets of the module docstring: `payout_legs` (won + open) prices the payout, `remaining`
    # (open only) prices the probability. Push / void legs go to neither: they strip out of the payout,
    # repricing the ticket, exactly as settlement treats them.
    payout_legs: list[Leg] = []
    remaining: list[Leg] = []
    for leg, res in zip(legs, results):
        if res in ("loss", "lost"):
            raise CashoutRefused("LEG_LOST", "a leg has already lost")
        if res in ("win", "won"):
            payout_legs.append(leg)
            continue
        if res in ("push", "void"):
            continue
        payout_legs.append(leg)
        remaining.append(leg)
    # Live grading: a total leg the score has already decided is graded now, not at the final whistle.
    # A decided loss closes the offer exactly like a graded one; a decided win/push drops out of the
    # PROBABILITY set, and the survivors reprice there (a same-game group that drops to one leg prices
    # that leg standalone, matching settlement's survivor treatment). It stays in the PAYOUT set: the
    # score has already banked those points, so the leg pays like a graded win (an over at or past its
    # line) or, sitting exactly on its line, is carried at the same decided treatment the probability
    # side already gave it.
    live_remaining: list[Leg] = []
    for leg in remaining:
        decided = _live_leg_decided(leg, games.get(leg.game_id))
        if decided == "lost":
            raise CashoutRefused("LEG_LOST", "a leg has already lost on the current score")
        if decided is None:
            live_remaining.append(leg)
    remaining = live_remaining
    if not remaining:
        raise CashoutRefused("GAME_CLOSED", "every leg has finished")
    for leg in remaining:
        g = games.get(leg.game_id)
        if g is None or g.status != "scheduled":
            raise CashoutRefused("GAME_CLOSED", f"game {leg.game_id} is closed to cash out")
        if g.is_live:
            if not rules.live_enabled or live_closed(g.period, g.clock_s, rules):
                raise CashoutRefused("GAME_CLOSED", f"game {leg.game_id} is closed to cash out")
            for side in (leg.side, OPPOSITE[leg.side]):
                q = board.get((leg.game_id, leg.market, side))
                if q is not None:
                    if q.source not in LIVE_QUOTE_SOURCES:
                        raise CashoutRefused("NO_QUOTE", f"no live price for game {leg.game_id} {leg.market}")
                    if (now - q.fetched_at).total_seconds() > rules.live_quote_max_age_s:
                        raise CashoutRefused("QUOTE_STALE", "prices are too old to cash out against")
                    if live_quote_unavailable(q, now):
                        raise CashoutRefused("QUOTE_UNAVAILABLE", "this live price is being refreshed; cash out is suspended until it refreshes")
        else:
            # Owner rule (2026-12-12, as amended): no pregame clock close for cash out either, not even
            # past the listed kickoff. Until ESPN's stored state reports the game started, the leg is
            # pregame and cashes out at pregame quotes; the stale-quote check below is the only clock guard.
            for side in (leg.side, OPPOSITE[leg.side]):
                q = board.get((leg.game_id, leg.market, side))
                if q is not None and (now - q.fetched_at).total_seconds() > rules.quote_max_age_s:
                    raise CashoutRefused("QUOTE_STALE", "prices are too old to cash out against")
    p, pieces = _win_probability(remaining, board, rules, games)
    if kind == "sgp" and len(payout_legs) >= 2 and ticket_price is None and group_model is None:
        raise CashoutRefused("NO_QUOTE", "a same-game parlay needs its stored ticket price to cash out")
    if kind in ("parlay", "sgpx") and ticket_price is not None and not group_model and len(payout_legs) != len(legs):
        # Settlement's guard (grading.settle_bet): a stored ticket price stands only for the ticket as
        # placed. Once a leg has pushed or voided out, the ticket reprices off the payout legs' own held
        # prices instead. (With a group model, win_decimal's group path reprices the survivors itself,
        # and a won leg inside the group holds the group's joint price rather than triggering that
        # repricing: only the stripped legs change the group's terms.)
        payout = payout_cents(stake_cents, win_decimal(kind, payout_legs, rules))
    else:
        payout = payout_cents(stake_cents, win_decimal(kind, payout_legs, rules, ticket_price, group_model))
    value = int(math.floor(payout * p * (1 - rules.cashout_margin_bp / 10_000)))
    value = max(0, min(value, payout))
    if value * 10_000 < stake_cents * DEAD_VALUE_MAX_STAKE_BP:
        raise CashoutRefused("DEAD", "this position is worth less than 5% of its stake; cash out is closed")
    return CashoutOffer(cents=value, payout_cents=payout, win_prob=p, leg_probs=pieces)
