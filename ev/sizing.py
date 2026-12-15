"""
ev.sizing -- Shared paper-bet sizing: market-anchored blend + fractional Kelly.

One sizing rule for every paper surface (the NBA Rebounds forward shadow in
modeling.build1.rebounds_shadow, the Daily Card / alerts picks in ev.daily_card),
built 2026-11-28:

  * BLEND: the repo's standing blend doctrine -- `ev.daily_projections.blend_p_over`,
    the MOD-02 market-anchored posterior whose model weight is the doctrine constant
    `BLEND_C_BY_SPORT_STAT` (falling back to the sport default, else `BLEND_C = 0.10`)
    in ev/daily_projections.py. A flat 0.75-market / 0.25-model blend is NOT used
    here: the repo already carries a measured doctrine constant for the blend, so
    the sizing blend is that one (for NBA rebounds the constant is c = 0.14).
  * PRICE GATE: a bet exists only when the best available price beats the blend --
    the blended probability must exceed the price's vig-inclusive breakeven
    probability. Otherwise the stake is exactly $0 (the pick/fire is still logged;
    sizing never changes what fires, only what it is sized at).
  * STAKE: quarter Kelly -- `KELLY_FRACTION = 0.25`, the repo-wide fraction of
    ev.model_picks -- of the full Kelly fraction on `PAPER_BANKROLL_USD`, floored
    at $0 and capped at `MAX_STAKE_FRACTION` (5%) of the bankroll per bet.

Pure functions; no I/O, no serving state, no orders.
"""
from __future__ import annotations

from typing import Any

from mlb_core.odds.utils import kelly_pct

# Paper bankroll for every surface sized by this module (dollars, not units).
PAPER_BANKROLL_USD = 1000.0

# Quarter Kelly: the repo-wide fraction (ev.model_picks.KELLY_FRACTION = 0.25).
KELLY_FRACTION = 0.25

# Per-bet cap as a fraction of bankroll (5% -> $50 on the paper bankroll).
MAX_STAKE_FRACTION = 0.05

# gate_stamp vocabulary for the alerts pick path.
GATE_STAMPS = ("pass", "fail_price", "fail_witness", "fail_cell", "no_model_check")


def blended_probability(
    p_model_over: float | None,
    p_market_over: float | None,
    sport: str | None = None,
    stat: str | None = None,
    trained: bool = False,
) -> float | None:
    """P(over) under the repo blend doctrine (MOD-02 `blend_p_over`).

    The model weight is the doctrine constant resolved by
    `ev.daily_projections.blend_c` (BLEND_C_BY_SPORT_STAT / BLEND_C_TRAINED /
    BLEND_C). None unless both probabilities exist.
    """
    if p_model_over is None or p_market_over is None:
        return None
    from ev.daily_projections import blend_p_over

    return blend_p_over(p_model_over, p_market_over, sport=sport, stat=stat, trained=trained)


def kelly_stake_usd(
    p_blend_side: float | None,
    american_odds: Any,
    bankroll: float = PAPER_BANKROLL_USD,
) -> float:
    """Dollar stake for one bet at `american_odds` against blended side probability.

    0.0 unless the price beats the blend (the price gate); otherwise quarter Kelly
    on `bankroll`, floored at 0 and capped at MAX_STAKE_FRACTION of the bankroll.
    """
    if p_blend_side is None or american_odds is None:
        return 0.0
    try:
        odds = int(american_odds)
        p = float(p_blend_side)
    except (TypeError, ValueError):
        return 0.0
    frac = kelly_pct(p, odds, fraction=KELLY_FRACTION)
    if frac is None or frac != frac:  # NaN guard
        return 0.0
    return round(min(max(frac * float(bankroll), 0.0), MAX_STAKE_FRACTION * float(bankroll)), 2)


def size_side(
    p_model_over: float | None,
    p_market_over: float | None,
    side: str | None,
    american_odds: Any,
    sport: str | None = None,
    stat: str | None = None,
    trained: bool = False,
) -> dict:
    """The four sizing fields for one side-oriented bet.

    Returns {fair_probability, best_price, blended_probability, kelly_stake_usd}:
    the model's fair probability for the taken side, the best available price
    (American odds), the blended probability for the taken side under the repo
    blend doctrine, and the gated quarter-Kelly dollar stake on PAPER_BANKROLL_USD.
    """
    side = str(side or "").lower()
    blend_over = blended_probability(p_model_over, p_market_over, sport=sport, stat=stat, trained=trained)
    if side == "over":
        fair = None if p_model_over is None else float(p_model_over)
        blend = blend_over
    elif side == "under":
        fair = None if p_model_over is None else 1.0 - float(p_model_over)
        blend = None if blend_over is None else 1.0 - blend_over
    else:
        fair, blend = None, None
    try:
        price = None if american_odds is None else int(american_odds)
    except (TypeError, ValueError):
        price = None
    return {
        "fair_probability": fair,
        "best_price": price,
        "blended_probability": blend,
        "kelly_stake_usd": kelly_stake_usd(blend, price),
    }


def gate_stamp(
    p_blend_side: float | None,
    american_odds: Any,
    sharp_agrees: bool | None = None,
    cell_ok: bool | None = None,
) -> str:
    """Classify one pick against the taker gates, in doctrine order.

    no_model_check -- no blended probability exists (no model/market pair to check).
    fail_price     -- the best price does not beat the blend (or no usable price).
    fail_witness   -- a sharp reference book prices our side lower than the pack
                      (`sharp_agrees is False`; a missing witness does not fail).
    fail_cell      -- the (sport, stat) cell carries no measured signal.
    pass           -- every check that could be evaluated passed.
    """
    if p_blend_side is None:
        return "no_model_check"
    if kelly_stake_usd(p_blend_side, american_odds) <= 0.0:
        return "fail_price"
    if sharp_agrees is False:
        return "fail_witness"
    if cell_ok is False:
        return "fail_cell"
    return "pass"


def _num(v: Any) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None


def annotate_pick(row: dict, cell_ok: bool | None = None) -> dict:
    """The five pick fields for a board / pick row dict (does not mutate `row`).

    Reads the row's side-oriented fields first (`p_model_side`, `p_mkt_side`,
    `p_blend_side`, as written by ev.daily_projections / ev.model_picks.to_pick's
    `p_model` / `p_fair` / `p_blend`); when the board blend is absent it recomputes
    the blend from the over probabilities (`p_over_model`, `p_over_market`) under
    the repo doctrine. Best price is the row's best quote on its side.
    """
    side = str(row.get("side") or "").lower()
    p_model_side = _num(row.get("p_model_side"))
    if p_model_side is None:
        p_model_side = _num(row.get("p_model"))
    p_mkt_side = _num(row.get("p_mkt_side"))
    if p_mkt_side is None:
        p_mkt_side = _num(row.get("p_fair"))
    p_blend_side = _num(row.get("p_blend_side"))
    if p_blend_side is None:
        p_blend_side = _num(row.get("p_blend"))

    if p_blend_side is None and side in ("over", "under"):
        blend_over = blended_probability(
            _num(row.get("p_over_model")),
            _num(row.get("p_over_market")),
            sport=row.get("sport"),
            stat=row.get("stat"),
            trained=row.get("nhl_model") == "trained_v1",
        )
        if blend_over is not None:
            p_blend_side = blend_over if side == "over" else 1.0 - blend_over
    if p_model_side is None and side in ("over", "under"):
        p_over_model = _num(row.get("p_over_model"))
        if p_over_model is not None:
            p_model_side = p_over_model if side == "over" else 1.0 - p_over_model

    price = None
    for key in (f"best_{side}_odds", "american", "odds", "best_price"):
        if row.get(key) is not None:
            try:
                price = int(row[key])
                break
            except (TypeError, ValueError):
                continue

    return {
        "fair_probability": p_model_side,
        "best_price": price,
        "blended_probability": p_blend_side,
        "kelly_stake_usd": kelly_stake_usd(p_blend_side, price),
        "gate_stamp": gate_stamp(p_blend_side, price, sharp_agrees=row.get("sharp_agrees"), cell_ok=cell_ok),
    }


def pnl_usd(stake_usd: float | None, decimal_odds: float | None, won: bool | None, is_push: bool = False) -> float | None:
    """Settled dollar P&L of one sized bet; None while the bet is ungraded.

    A push returns the stake (P&L 0). A graded bet with a $0 stake (price gate
    failed) settles at $0 P&L: the sizing doctrine placed no bet.
    """
    if won is None or stake_usd is None or decimal_odds is None:
        return None
    stake = float(stake_usd)
    if is_push:
        return 0.0
    return round(stake * (float(decimal_odds) - 1.0), 2) if won else round(-stake, 2)
