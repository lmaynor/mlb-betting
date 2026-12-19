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
from contest.slips import LIVE_QUOTE_SOURCES, GameInfo, Leg, Quote, live_closed, live_quote_unavailable, win_decimal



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


def _win_probability(remaining: Sequence[Leg], board: Mapping[tuple, Quote], rules: ContestRules) -> tuple[float, tuple[float, ...]]:
    """P(every remaining leg wins) on the current board, and the per-piece probabilities whose product it is.

    Legs are grouped by game: a singleton contributes its own leg_probability; a same-game group of 2-3 contributes ONE
    piece, the group's joint probability under the placement correlation model refit to the current board, so the
    pieces still multiply to the win probability (a group's entry is the joint, not a per-leg marginal)."""
    by_game: dict[int, list[Leg]] = {}
    for leg in remaining:
        by_game.setdefault(leg.game_id, []).append(leg)
    pieces: list[float] = []
    for g_legs in by_game.values():
        if len(g_legs) == 1:
            leg = g_legs[0]
            pieces.append(leg_probability(leg, board, 1.0 if leg.market == "ml" else rules.cashout_sigma(leg.market), rules))
        else:
            conds = sgp_model.group_conditions_held(g_legs, board, rules)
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
    p, pieces = _win_probability(remaining, board, rules)
    if kind == "sgp" and len(remaining) >= 2 and ticket_price is None and group_model is None:
        raise CashoutRefused("NO_QUOTE", "a same-game parlay needs its stored ticket price to cash out")
    payout = payout_cents(stake_cents, win_decimal(kind, remaining, rules, ticket_price, group_model))
    value = int(math.floor(payout * p * (1 - rules.cashout_margin_bp / 10_000)))
    return CashoutOffer(cents=max(0, min(value, payout)), payout_cents=payout, win_prob=p, leg_probs=pieces)
