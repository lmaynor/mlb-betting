"""Cash out: sell an open bet back to the contest at what the current board says it is worth, less a margin.

    value = full payout x P(every leg still wins) x (1 - margin)          (rounded DOWN to the cent, never above the payout)

* P(leg) starts from the CURRENT two-sided price of the leg's market with the vig removed (that is where de-vigging is needed:
  a cash-out must value the bet at fair odds, then take the margin once, in the open).
* A leg bought at a different line than the board now shows is moved to the held line with the contest's margin model
  (contest/margin_model.py: a discretised normal refit to the current price, with key-number weights on football spreads). A line that
  moved IN YOUR FAVOR therefore lifts the value, and it can end above the stake (closing-line value). The same model prices alt
  lines, so buying an alt and cashing it out at once cannot beat the margin. Sigmas and key weights are placeholders fitted to one
  season of closing lines: UNVALIDATED.
* A parlay with legs on different games multiplies its legs' probabilities; a ticket containing any same-game group cannot be cashed out.
* Offered only while every leg's game is unplayed and betting is open (the same 15-minute close as placing a bet) and every quote is
  fresh. In-game cash-out needs live prices we do not have except in the halftime window; teasers are priced from a fixed table and
  are not offered.

Nothing here touches a database: store.cash_out applies an offer atomically.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Mapping, Sequence

from contest.margin_model import fair_prob_at
from contest.odds import OPPOSITE, american_to_decimal, devig, payout_cents
from contest.rules import ContestRules
from contest.slips import LIVE_QUOTE_SOURCES, GameInfo, Leg, Quote, live_closed, win_decimal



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


def cashout_offer(kind: str, stake_cents: int, legs: Sequence[Leg], board: Mapping[tuple, Quote], rules: ContestRules,
                  games: Mapping[int, GameInfo], now: datetime,
                  leg_results: Sequence[str | None] | None = None) -> CashoutOffer:
    """The current cash-out value of an open straight or parlay, or CashoutRefused."""
    if not rules.cashout_enabled:
        raise CashoutRefused("DISABLED", "cash out is off for this contest")
    if kind == "teaser":
        raise CashoutRefused("TEASER", "teasers cannot be cashed out")
    if kind in ("sgp", "sgpx"):
        raise CashoutRefused("SGP", "same-game parlays cannot be cashed out")
    if len({leg.game_id for leg in legs}) < len(legs):
        raise CashoutRefused("SGP", "same-game parlays cannot be cashed out")
    results = leg_results if leg_results is not None else (None,) * len(legs)
    remaining: list[Leg] = []
    for leg, res in zip(legs, results):
        if res in ("loss", "lost"):
            raise CashoutRefused("LEG_LOST", "a leg has already lost")
        if res in ("win", "won", "push", "void"):
            continue
        remaining.append(leg)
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
        else:
            # Owner rule (2026-12-12): no pregame clock close for cash out either. At/past kickoff the
            # kickoff seam closes it until the ESPN state lands and the live branch above takes over.
            if now >= g.commence_time:
                raise CashoutRefused("GAME_CLOSED", f"game {leg.game_id} is closed to cash out")
            for side in (leg.side, OPPOSITE[leg.side]):
                q = board.get((leg.game_id, leg.market, side))
                if q is not None and (now - q.fetched_at).total_seconds() > rules.quote_max_age_s:
                    raise CashoutRefused("QUOTE_STALE", "prices are too old to cash out against")
    # a moneyline has no line to move, so it needs no sigma
    probs = tuple(leg_probability(leg, board, 1.0 if leg.market == "ml" else rules.cashout_sigma(leg.market), rules) for leg in remaining)
    payout = payout_cents(stake_cents, win_decimal(kind, remaining, rules))
    p = math.prod(probs)
    value = int(math.floor(payout * p * (1 - rules.cashout_margin_bp / 10_000)))
    return CashoutOffer(cents=max(0, min(value, payout)), payout_cents=payout, win_prob=p, leg_probs=probs)
