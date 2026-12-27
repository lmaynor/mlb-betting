"""Bet slips: the Leg / Slip value objects, validation against the contest rules, and pricing.

Line convention (same as the banked game-line feeds): for a SPREAD leg `line` is the handicap of the side the bettor picked
(home -3.5 -> -3.5, away +3.5 -> +3.5); for a TOTAL leg it is the total number; an ML leg has line None. A teaser moves the line in
the bettor's favour by `teaser_points` (see `adjusted_line`); the leg keeps the RAW quoted line so it can be checked against the board.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import combinations
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Mapping, Sequence

from contest.altlines import alt_price
from contest.odds import OPPOSITE, american_to_decimal, parlay_decimal, payout_cents
from contest.rules import ContestRules

KINDS = ("straight", "parlay", "teaser", "sgp", "sgpx")
BOOST_KINDS = ("straight", "parlay", "sgp", "sgpx")   # profit boosts live on the straight/parlay family only (OPS-164)
SIDES = {"spread": ("home", "away"), "ml": ("home", "away"), "total": ("over", "under")}


class SlipError(Exception):
    """A slip the contest refuses. `code` is machine-readable (the API maps it to a message), `detail` carries any data the
    client needs (for PRICE_CHANGED: the current quote)."""

    def __init__(self, code: str, message: str = "", detail: dict | None = None):
        super().__init__(f"{code}: {message}" if message else code)
        self.code, self.message, self.detail = code, message, detail or {}


@dataclass(frozen=True)
class Leg:
    game_id: int
    market: str                      # spread | total | ml
    side: str                        # home|away for spread/ml, over|under for total
    line: float | None
    price: int                       # American, as quoted to the bettor
    teaser_points: float = 0.0


@dataclass(frozen=True)
class Slip:
    kind: str                        # straight | parlay | teaser | sgp | sgpx
    legs: tuple[Leg, ...]
    stake_cents: int
    idempotency_key: str
    ticket_price: int | None = None  # sgp, sgpx, or grouped parlay: the American price of the whole ticket, as quoted to the bettor
    group_model: tuple | None = None
    boost: bool = False


@dataclass(frozen=True)
class Quote:
    """The current board price for (game, market, side). `fetched_at` is the FEED's own timestamp, never the read time."""
    line: float | None
    price: int
    fetched_at: datetime
    source: str | None = None


@dataclass(frozen=True)
class GameInfo:
    commence_time: datetime          # aware UTC; the DB value, never the client's
    status: str                      # scheduled | final | void
    halftime_open: bool = False      # the halftime window (contest/halftime.py) is open on this game
    period: int | None = None
    clock_s: float | None = None
    is_live: bool = False
    home_score: int | None = None    # the stored ESPN state, live games only: points already on the board
    away_score: int | None = None


def live_closed(period: int | None, clock_s: float | None, rules: ContestRules) -> bool:
    """True when a live game is past the 4th-quarter close (2:00 remaining, all of OT, or missing period/clock)."""
    if period is None or clock_s is None:
        return True
    if period >= 5:
        return True
    if period == 4 and clock_s <= rules.live_close_clock_s:
        return True
    return False


def seconds_remaining(period: int | None, clock_s: float | None) -> float | None:
    """Seconds of regulation left in a live football game (4 x 900 s quarters, the same shape live_closed
    assumes), or None when the clock is unknown. Overtime is 0: live_closed already refuses there."""
    if period is None or clock_s is None:
        return None
    if period >= 5:
        return 0.0
    return (4 - period) * 900.0 + clock_s


# Quote sources a live leg may be priced from: the Kalshi live pass, the halftime window, and the BestBook live
# pass (OPS-124), including its overround-floor-repaired quotes (contest.pricing). Anything else (a pregame
# quote) refuses as NO_QUOTE on a live leg.
LIVE_QUOTE_SOURCES = ("kalshi-live", "kalshi-halftime", "bestbook-live", "bestbook-live+floored")

# The availability cutoff in front of the 90 s backstop (live_quote_max_age_s), per the Astra cadence ruling of
# Dec 19, 2026: a live quote that reaches this age is treated as UNAVAILABLE at request time -- the board stops
# showing it (contest.service) and placement and cash-out suspend for it -- instead of the member discovering the
# refusal at placement. Placement and cash-out refuse a quote in the cutoff band (80 s up to the 90 s limit) as
# QUOTE_UNAVAILABLE; the pre-existing 90 s check remains the final backstop beyond it (QUOTE_STALE). The ruling's
# 80 s worst-case stored-age bound (60 s tick phase + 5 s dispatch + 15 s processing/write) is conditional on a
# production timing budget that has NOT been measured; this cutoff is the enforcement half of that policy, not
# evidence the bound holds.
LIVE_QUOTE_AVAILABILITY_CUTOFF_S = 80


def live_quote_unavailable(q: Quote, now: datetime) -> bool:
    """True when a live quote has reached the availability cutoff and must be treated as unavailable."""
    return (now - q.fetched_at).total_seconds() >= LIVE_QUOTE_AVAILABILITY_CUTOFF_S


def market_line_key(leg: Leg) -> tuple:
    """The (game, market, line) a leg exposes, in the board's own terms: a spread's two sides carry mirrored
    handicaps (home -3.5 / away +3.5 are ONE line), a total's sides share the number, a moneyline has no line.
    Two legs with the same key on opposite sides are the two sides of one market (see the hedge guard)."""
    if leg.market == "spread" and leg.line is not None:
        return (leg.game_id, leg.market, leg.line if leg.side == "home" else -leg.line)
    return (leg.game_id, leg.market, leg.line)


def adjusted_line(leg: Leg) -> float | None:
    """The line used for grading: the raw line, moved `teaser_points` in the bettor's favour."""
    if leg.line is None:
        return None
    if leg.market == "spread":
        return leg.line + leg.teaser_points
    if leg.market == "total":
        return leg.line - leg.teaser_points if leg.side == "over" else leg.line + leg.teaser_points
    return leg.line


def parse_ts(s: str) -> datetime:
    dt = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def validate_slip(slip: Slip, rules: ContestRules, balance_cents: int, open_risk_cents: int, now: datetime,
                  games: Mapping[int, GameInfo], board: Mapping[tuple, Quote] | None = None) -> None:
    """Raise SlipError for the first problem found; return None when the slip may be placed.

    `board` maps (game_id, market, side) -> Quote. Pass None only in tests / admin tools: placement through the API always checks
    the board, so a client can never name its own price."""
    if slip.kind not in KINDS:
        raise SlipError("BAD_KIND", f"unknown bet kind {slip.kind!r}")
    if slip.boost and slip.kind not in BOOST_KINDS:
        raise SlipError("BOOST_KIND", "profit boosts apply to straights and parlays only, not teasers or round robins")
    n = len(slip.legs)
    lo, hi = {"straight": (1, 1), "parlay": (rules.parlay_min_legs, rules.parlay_max_legs),
              "teaser": (rules.teaser_min_legs, rules.teaser_max_legs), "sgp": (2, 2),
              "sgpx": (rules.parlay_min_legs, rules.parlay_max_legs)}[slip.kind]
    if not lo <= n <= hi:
        raise SlipError("LEG_COUNT", f"{slip.kind} needs {lo}-{hi} legs, got {n}")
    if slip.kind == "sgp":
        if not rules.sgp_enabled:
            raise SlipError("SGP_OFF", "same-game parlays are off for this contest")
        if len({leg.game_id for leg in slip.legs}) != 1:
            raise SlipError("SGP_GAME", "both legs of a same-game parlay must be on one game")
        if {leg.market for leg in slip.legs} not in ({"spread", "total"}, {"ml", "total"}):
            raise SlipError("SGP_PAIR", "a same-game parlay pairs a spread or a moneyline with the total")
    elif slip.kind == "sgpx":
        if not rules.sgp_enabled:
            raise SlipError("SGP_OFF", "same-game parlays are off for this contest")
        from contest.sgp import derive_kind
        if derive_kind(slip.legs) != "sgpx":
            raise SlipError("SGPX_SHAPE", "an SGPx needs a same-game pair or group plus a leg from another game")
    elif slip.kind == "teaser" and len({leg.game_id for leg in slip.legs}) != n:
        raise SlipError("DUP_GAME", "one leg per game on a slip")
    if slip.kind in ("parlay", "teaser", "sgp", "sgpx"):
        seen_legs = set()
        for leg in slip.legs:
            key = (leg.game_id, leg.market, leg.side)
            if key in seen_legs:
                raise SlipError("DUP_LEG", "duplicate leg on a slip")
            seen_legs.add(key)
        # Hedge guard (OPS-110 arbitrage guards): one ticket may not hold both sides of the same market at the
        # same line -- that is a locked hedge against the contest, not a bet. (The cross-bet half of the guard
        # lives in store.place_bet, which can see the entry's open positions.)
        seen_sides: dict[tuple, str] = {}
        for leg in slip.legs:
            if leg.market not in SIDES:
                continue
            key = market_line_key(leg)
            if seen_sides.get(key) not in (None, leg.side):
                raise SlipError("HEDGE_BOTH_SIDES", "a slip may not hold both sides of the same market")
            seen_sides[key] = leg.side
    for leg in slip.legs:
        if leg.market not in SIDES or leg.side not in SIDES[leg.market]:
            raise SlipError("BAD_LEG", f"bad market/side {leg.market}/{leg.side}")
        if (leg.line is None) != (leg.market == "ml"):
            raise SlipError("BAD_LEG", "ml has no line; spread and total need one")
        american_to_decimal(leg.price)
    if slip.kind == "teaser":
        pts = {leg.teaser_points for leg in slip.legs}
        if len(pts) != 1 or rules.teaser_price(next(iter(pts)), n) is None:
            raise SlipError("TEASER_POINTS", f"teaser points {sorted(pts)} not offered for {n} legs")
        if any(leg.market == "ml" for leg in slip.legs):
            raise SlipError("TEASER_MARKET", "teasers are spreads and totals only")
    elif any(leg.teaser_points for leg in slip.legs):
        raise SlipError("TEASER_POINTS", "teaser points on a non-teaser slip")
    if slip.kind == "sgp" and slip.ticket_price is None:
        raise SlipError("SGP_PRICE", "a same-game parlay needs the ticket price it was quoted")

    if slip.stake_cents < rules.min_stake_cents:
        raise SlipError("STAKE_MIN", f"minimum stake is {rules.min_stake_cents} cents")
    if slip.stake_cents > balance_cents:
        raise SlipError("INSUFFICIENT", "stake exceeds balance")
    # the percentage cap never shuts a player out: the minimum stake is always allowed (balance permitting), otherwise a balance
    # under min / pct would be neither able to bet nor eliminated
    if slip.stake_cents > rules.min_stake_cents and slip.stake_cents * 10_000 > balance_cents * rules.max_stake_bp:
        raise SlipError("STAKE_MAX", f"maximum stake is {rules.max_stake_bp / 100:g}% of balance (minimum stake always allowed)")
    if (open_risk_cents + slip.stake_cents) * 10_000 > (balance_cents + open_risk_cents) * rules.max_open_risk_bp:
        raise SlipError("OPEN_RISK", "over the open-risk cap")

    grouped_games: set[int] = set()
    if slip.kind in ("parlay", "sgpx"):
        counts: dict[int, int] = {}
        for leg in slip.legs:
            counts[leg.game_id] = counts.get(leg.game_id, 0) + 1
        grouped_games = {gid for gid, c in counts.items() if c >= 2}

    close_before = timedelta(minutes=rules.close_buffer_min)
    for leg in slip.legs:
        g = games.get(leg.game_id)
        if g is None:
            raise SlipError("NO_GAME", f"game {leg.game_id} is not in this contest")
        # the halftime window reopens a started game for STRAIGHTS only, at a tighter stake cap and quote age
        window = rules.halftime_enabled and g.halftime_open and g.status == "scheduled" and now >= g.commence_time - close_before
        if g.status != "scheduled":
            raise SlipError("GAME_CLOSED", f"betting on game {leg.game_id} is closed")
        if window and slip.kind == "straight":
            if slip.stake_cents > rules.min_stake_cents and slip.stake_cents * 10_000 > balance_cents * rules.halftime_max_stake_bp:
                raise SlipError("STAKE_MAX", f"a halftime bet is at most {rules.halftime_max_stake_bp / 100:g}% of balance")
        elif g.is_live:
            if not rules.live_enabled:
                raise SlipError("GAME_CLOSED", f"betting on game {leg.game_id} is closed")
            if slip.kind == "teaser":
                raise SlipError("LIVE_KIND", "teasers are not offered in play")
            # An SGP rides this live branch like a parlay (OPS-229): each leg takes the live quote discipline
            # below (live source, quote age, exact line/price), and the grouped ticket reprice after the loop
            # re-quotes the correlated price off this same board and refuses PRICE_CHANGED on a move.
            if live_closed(g.period, g.clock_s, rules):
                raise SlipError("GAME_CLOSED", f"betting on game {leg.game_id} is closed")
            if board is None:
                continue
            q = board.get((leg.game_id, leg.market, leg.side))
            if q is None:
                raise SlipError("NO_QUOTE", f"no current price for game {leg.game_id} {leg.market} {leg.side}")
            if q.source not in LIVE_QUOTE_SOURCES:
                raise SlipError("NO_QUOTE", f"no live price for game {leg.game_id} {leg.market} {leg.side}")
            if (now - q.fetched_at).total_seconds() > rules.live_quote_max_age_s:
                raise SlipError("QUOTE_STALE", "price is too old; refresh the board")
            if live_quote_unavailable(q, now):
                raise SlipError("QUOTE_UNAVAILABLE", "this live price is being refreshed; betting on it is suspended until it refreshes")
            if leg.line != q.line and leg.market in ("spread", "total") and slip.kind != "teaser" and not window:
                # an ALT LINE on a live game (owner go 2026-12-18): the same alt check as the pregame branch below,
                # including a grouped leg of a live parlay / SGPx (owner go 2026-12-19; the sgp kind itself never
                # reaches here, refused as LIVE_KIND above),
                # priced from the LIVE main quote (contest/altlines.py). The opposite side anchors the de-vig, so it
                # must clear the same live discipline as the picked side -- live-sourced and inside the live age limit.
                opp = board.get((leg.game_id, leg.market, OPPOSITE[leg.side]))
                if opp is None:                          # one-sided board: nothing to price an alt from, so it is the old behaviour
                    raise SlipError("PRICE_CHANGED", "the line moved", {"game_id": leg.game_id, "market": leg.market, "side": leg.side,
                                                                        "line": q.line, "price": q.price})
                if opp.source not in LIVE_QUOTE_SOURCES:
                    raise SlipError("NO_QUOTE", f"no live price for game {leg.game_id} {leg.market} {OPPOSITE[leg.side]}")
                if (now - opp.fetched_at).total_seconds() > rules.live_quote_max_age_s:
                    raise SlipError("QUOTE_STALE", "price is too old; refresh the board")
                if live_quote_unavailable(opp, now):
                    raise SlipError("QUOTE_UNAVAILABLE", "this live price is being refreshed; betting on it is suspended until it refreshes")
                ap = alt_price(leg.market, leg.side, q, opp, leg.line, rules) if leg.line is not None else None
                if ap is None:
                    raise SlipError("BAD_LINE", f"{leg.line} is not offered for game {leg.game_id} {leg.market}")
                if leg.price != ap:
                    raise SlipError("PRICE_CHANGED", "the price moved", {"game_id": leg.game_id, "market": leg.market, "side": leg.side,
                                                                          "line": leg.line, "price": ap})
                continue
            if leg.line != q.line or leg.price != q.price:
                raise SlipError("PRICE_CHANGED", "the price moved", {"game_id": leg.game_id, "market": leg.market, "side": leg.side,
                                                                      "line": q.line, "price": q.price})
            continue
        # A scheduled game with no live state is PREGAME at any clock time (owner rule 2026-12-12, as
        # amended): the market keys off ESPN's stored state, not the wall clock, so a game whose listed
        # kickoff has passed but which ESPN still reports as scheduled stays open at pregame quotes
        # until the state lands and the live branch above takes over. The pregame quote-age check below
        # is the only clock guard on this branch.
        if board is None:
            continue
        q = board.get((leg.game_id, leg.market, leg.side))
        if q is None:
            raise SlipError("NO_QUOTE", f"no current price for game {leg.game_id} {leg.market} {leg.side}")
        if (now - q.fetched_at).total_seconds() > (rules.halftime_quote_max_age_s if window else rules.quote_max_age_s):
            raise SlipError("QUOTE_STALE", "price is too old; refresh the board")
        if leg.line != q.line and leg.market in ("spread", "total") and slip.kind != "teaser" and not window:
            # an ALT LINE: the contest prices it from the main quote (contest/altlines.py), so the price must be exactly that.
            # A leg inside a same-game group runs this same check (owner go 2026-12-19): the price it carries must be the
            # ladder price off the CURRENT main quote, and the group reprice at the end of this function shifts its latent
            # threshold by the same off-main distance, so a moved main reprices or refuses a grouped alt leg exactly as it
            # does a straight or parlay one.
            opp = board.get((leg.game_id, leg.market, OPPOSITE[leg.side]))
            if opp is None:                              # one-sided board: nothing to price an alt from, so it is the old behaviour
                raise SlipError("PRICE_CHANGED", "the line moved", {"game_id": leg.game_id, "market": leg.market, "side": leg.side,
                                                                    "line": q.line, "price": q.price})
            ap = alt_price(leg.market, leg.side, q, opp, leg.line, rules) if leg.line is not None else None
            if ap is None:
                raise SlipError("BAD_LINE", f"{leg.line} is not offered for game {leg.game_id} {leg.market}")
            if leg.price != ap:
                raise SlipError("PRICE_CHANGED", "the price moved", {"game_id": leg.game_id, "market": leg.market, "side": leg.side,
                                                                      "line": leg.line, "price": ap})
            continue
        # a teaser is priced from the table, not the leg price, so only the LINE must still match there
        price_ok = slip.kind == "teaser" or leg.price == q.price
        if leg.line != q.line or not price_ok:
            raise SlipError("PRICE_CHANGED", "the price moved", {"game_id": leg.game_id, "market": leg.market, "side": leg.side,
                                                                  "line": q.line, "price": q.price})
    if slip.kind in ("sgp", "parlay", "sgpx") and board is not None and (slip.kind == "sgp" or grouped_games):
        if slip.ticket_price is None:
            raise SlipError("SGP_PRICE", "a same-game parlay needs the ticket price it was quoted")
        from contest.sgp import ticket_price                       # imported here: sgp imports altlines, which type-checks against this module
        quoted = ticket_price(slip.legs, board, rules)
        if quoted is None:
            raise SlipError("SGP_PAIR", "that combination cannot be priced right now")
        if quoted != slip.ticket_price:
            first_game = next(leg.game_id for leg in slip.legs if leg.game_id in grouped_games) if grouped_games else slip.legs[0].game_id
            raise SlipError("PRICE_CHANGED", "the ticket price moved", {"game_id": first_game, "ticket_price": quoted})


def price_slip(slip: Slip, rules: ContestRules) -> int:
    """Total return in cents (stake included) if every leg wins."""
    return payout_cents(slip.stake_cents, win_decimal(slip.kind, slip.legs, rules, slip.ticket_price, slip.group_model))


def win_decimal(kind: str, legs, rules: ContestRules, ticket_price: int | None = None, group_model=None) -> Decimal:
    """Decimal odds of an all-win bet. `legs` may be a subset (pushed / voided legs dropped); a teaser reprices from the table; a
    same-game parlay pays its ticket price while both legs live and the surviving leg at its own price once one drops out."""
    legs = tuple(legs)
    if kind == "straight" or (kind == "sgp" and len(legs) == 1):
        return american_to_decimal(legs[0].price)
    if kind == "sgp":
        if ticket_price is None:
            raise SlipError("SGP_PRICE", "a same-game parlay needs its ticket price")
        return american_to_decimal(ticket_price)
    if kind in ("parlay", "sgpx"):
        if group_model:
            from contest.sgp import joint_prob
            group_game_ids = {int(g["game_id"]) for g in group_model}
            total = Decimal(1)
            for g in group_model:
                gid = int(g["game_id"])
                surviving = [leg for leg in legs if int(leg.game_id) == gid]
                if not surviving:
                    continue
                if len(surviving) == 1:
                    total *= american_to_decimal(surviving[0].price)
                else:
                    keys = {(leg.market, leg.side) for leg in surviving}
                    model_legs = [m for m in g["legs"] if (m["market"], m["side"]) in keys]
                    joint = joint_prob(model_legs, float(g["rho"]))
                    implied = min(joint * (1.0 + rules.sgp_margin_bp / 10_000.0), 0.985)
                    total *= Decimal(1) / Decimal(str(implied))
            for leg in legs:
                if int(leg.game_id) not in group_game_ids:
                    total *= american_to_decimal(leg.price)
            return total
        if ticket_price is not None:
            return american_to_decimal(ticket_price)
        return parlay_decimal(leg.price for leg in legs)
    price = rules.teaser_price(legs[0].teaser_points, len(legs))
    if price is None:
        raise SlipError("TEASER_POINTS", f"no teaser price for {len(legs)} legs at {legs[0].teaser_points}")
    return american_to_decimal(price)


# ------------------------------------------------------------------------------------------------------------ round robins

def round_robin_slips(picks: Sequence[Leg], sizes: Sequence[int], unit_cents: int, key: str) -> list[Slip]:
    """Expand N picks into every k-leg parlay for each k in `sizes` ("by 2s", "by 3s" ...), each staked at `unit_cents`.
    A round robin is nothing but these parlays: they place, grade and settle as ordinary parlays, tied together by a group id."""
    out: list[Slip] = []
    for k in sorted(set(sizes)):
        for combo in combinations(range(len(picks)), k):
            out.append(Slip("parlay", tuple(picks[i] for i in combo), unit_cents, f"{key}#{len(out)}"))
    return out


def validate_round_robin(picks: Sequence[Leg], sizes: Sequence[int], unit_cents: int, rules: ContestRules, balance_cents: int,
                         open_risk_cents: int, now: datetime, games: Mapping[int, GameInfo],
                         board: Mapping[tuple, Quote] | None = None) -> list[Slip]:
    """Raise SlipError for the first problem; return the parlays to place. The stake limits apply to the TOTAL at risk (unit x
    parlays), not to one unit, so a round robin cannot slip a bigger exposure past the per-bet cap."""
    n = len(picks)
    if not rules.round_robin_min_picks <= n <= rules.round_robin_max_picks:
        raise SlipError("RR_PICKS", f"a round robin needs {rules.round_robin_min_picks}-{rules.round_robin_max_picks} picks, got {n}")
    if len({p.game_id for p in picks}) != n:
        raise SlipError("DUP_GAME", "one pick per game in a round robin")
    ks = sorted(set(int(k) for k in sizes))
    top = min(n, rules.round_robin_max_picks)                # a round robin may go by up to every pick, past the normal parlay cap
    if not ks or ks[0] < 2 or ks[-1] > top:
        raise SlipError("RR_SIZES", f"round robin sizes must be between 2 and {top}")
    if any(p.teaser_points for p in picks):
        raise SlipError("TEASER_POINTS", "teaser points on a round robin pick")
    count = sum(len(list(combinations(range(n), k))) for k in ks)
    if count > rules.round_robin_max_parlays:
        raise SlipError("RR_TOO_MANY", f"{count} parlays is over the limit of {rules.round_robin_max_parlays}")
    total = unit_cents * count
    if total < rules.min_stake_cents:
        raise SlipError("STAKE_MIN", f"a round robin risks at least {rules.min_stake_cents} cents in all")
    if unit_cents < rules.round_robin_min_unit_cents:
        raise SlipError("STAKE_MIN", f"minimum stake per parlay is {rules.round_robin_min_unit_cents} cents")
    if total > balance_cents:
        raise SlipError("INSUFFICIENT", f"{count} parlays x {unit_cents} cents is more than the balance")
    if total > rules.min_stake_cents and total * 10_000 > balance_cents * rules.max_stake_bp:
        raise SlipError("STAKE_MAX", f"total risk is over {rules.max_stake_bp / 100:g}% of balance")
    if (open_risk_cents + total) * 10_000 > (balance_cents + open_risk_cents) * rules.max_open_risk_bp:
        raise SlipError("OPEN_RISK", "over the open-risk cap")
    slips = round_robin_slips(picks, ks, unit_cents, "rr")
    # Each parlay is checked for its legs, games and quotes. The stake rules were applied to the TOTAL above, so the per-parlay
    # pass runs with the round robin's own unit minimum, its own leg cap, and no further percentage caps.
    per_parlay = replace(rules, min_stake_cents=rules.round_robin_min_unit_cents, parlay_max_legs=max(rules.parlay_max_legs, rules.round_robin_max_picks),
                         max_stake_bp=10_000, max_open_risk_bp=10_000)
    for sl in slips:
        validate_slip(sl, per_parlay, balance_cents, open_risk_cents, now, games, board)
    return slips


def price_round_robin(slips: Sequence[Slip], rules: ContestRules) -> int:
    """Total return in cents if every pick wins (the sum of every parlay's all-win payout)."""
    return sum(price_slip(sl, rules) for sl in slips)
