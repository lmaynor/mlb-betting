"""Two-sided pair discipline for the contest board (OPS-110 arbitrage guards, Dec 14 2026).

Every price pass composes a market's two sides from somewhere: BestBook and the ParlayAPI seed take the best
price per side across many books; ESPN carries one book's (DraftKings') pair. Composing per side can post a pair
whose implied probabilities sum below a normal book margin -- in the worst case below 1.0, a negative overround a
player can bet both ways for a locked profit (the Dec 14 odds-source audit, gap A). This module is the floor every
composed pair must clear and the deterministic repair when one does not:

  1. if a single book's own two-sided pair at the same line clears the floor, store that pair (the tightest such
     pair, so the repair costs the bettor as little as possible; ties break on the pair itself, never on input
     order);
  2. else shade the worse-priced side (the lower decimal; a tie shades side B) until the pair clears the floor --
     if that side cannot carry the floor alone (a near-certainty longshot kept), shade the other side instead.

A repaired pair comes back marked adjusted so the caller can stamp its provenance (source "<base>+floored"):
the board never silently holds a pair that is not the one its source posted. The codebase had no overround
convention before this module (its margins are per-product: alt lines 5%, SGP 7%, live 7%, cash out 5%), so the
floor is the value the owner approved for these guards: 1.045 total implied probability.
"""
from __future__ import annotations

import math

from contest.odds import american_to_decimal

OVERRUND_FLOOR = 1.045   # total implied probability a stored two-sided pair must reach
_EPS = 1e-12


def implied(american: int) -> float:
    """Implied probability of an American price, vig included."""
    return 1.0 / float(american_to_decimal(american))


def overround(price_a: int, price_b: int) -> float:
    return implied(price_a) + implied(price_b)


def _shade_to(keep: int, price: int) -> int | None:
    """Worsen `price` (American) until implied(keep) + implied(price) >= OVERRUND_FLOOR, or None when this side
    cannot carry the floor alone (the kept side's implied probability leaves a need of 1.0 or more)."""
    need = OVERRUND_FLOOR - implied(keep)
    if need >= 1.0:
        return None
    if need <= 0.0:
        return int(price)
    cap = 1.0 / need                       # the highest decimal the shaded side may pay
    if cap >= 2.0:
        out = int((cap - 1.0) * 100)       # positive odds: truncate toward zero (that direction is worse)
        out = max(out, 100)
    else:
        out = -math.ceil(100.0 / (cap - 1.0))
        out = min(out, -100)
    while overround(keep, out) < OVERRUND_FLOOR - _EPS:   # absorb float error, one tick worse at a time
        out -= 1
    return out


def _shade_pair(price_a: int, price_b: int) -> tuple[int, int]:
    dec_a, dec_b = american_to_decimal(price_a), american_to_decimal(price_b)
    worse = 0 if dec_a < dec_b else 1      # the worse price for the bettor; a tie shades side B
    pair = [int(price_a), int(price_b)]
    shaded = _shade_to(pair[1 - worse], pair[worse])
    if shaded is None:                     # the worse side cannot carry it: shade the other side instead
        shaded = _shade_to(pair[worse], pair[1 - worse])
        if shaded is None:                 # unreachable for a genuine two-sided market; never store sub-floor
            pair[worse] = -100_000
            return pair[0], pair[1]
        pair[1 - worse] = shaded
        return pair[0], pair[1]
    pair[worse] = shaded
    return pair[0], pair[1]


def compose_pair(price_a: int, price_b: int, candidates: list[tuple[int, int]] | tuple = ()) -> tuple[int, int, bool]:
    """The pair to store for one market at one line: (price_a, price_b, adjusted).

    `candidates` are single books' own (price_a, price_b) pairs at the same line, the fallback pool. An
    unadjusted pair is returned exactly as composed when it already clears the floor."""
    price_a, price_b = int(price_a), int(price_b)
    if overround(price_a, price_b) >= OVERRUND_FLOOR - _EPS:
        return price_a, price_b, False
    valid = [(int(a), int(b)) for a, b in candidates if overround(int(a), int(b)) >= OVERRUND_FLOOR - _EPS]
    if valid:
        a, b = min(valid, key=lambda p: (overround(p[0], p[1]), p[0], p[1]))
        return a, b, True
    a, b = _shade_pair(price_a, price_b)
    return a, b, True
