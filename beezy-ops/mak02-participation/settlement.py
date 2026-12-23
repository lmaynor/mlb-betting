"""
mak02-participation/settlement.py -- settlement reconstruction and cash reconciliation.

The responder's payoff, identified correctly (Astra addendum, settlement-side warning):
this candidate BUYS NO. For a position of `a` contracts bought NO at price q with actual
fee F:

    basket YES wins  <=>  EVERY leg wins on its selected side.
    NO wins          <=>  at least one leg does not win on its selected side.
    cashflow(NO win)  = a * (1 - q) - F
    cashflow(YES win) = -(a * q) - F

Reconstruction takes per-leg outcomes keyed by ticker: True when the leg won on its
selected side, False when it did not, None when the leg is not yet finally graded. Any
None leg leaves the position UNRESOLVED: it stays open, keeps its full maximum-loss
treatment in E, and contributes nothing to L. That is the ruling's unresolved-case
handling, demonstrated in the fixtures on a known win, a known loss, and an unresolved
case.

Reconciliation is independent of the outcome math: the position's booked cash events
(premium, fee, payout) must sum to the recorded cashflow to the centicent, or the
position does not reconcile and the campaign start-lock does not release.
"""

from __future__ import annotations

from journal import Journal

EPS = 1e-9


def basket_yes_wins(leg_outcomes: dict, tickers) -> bool | None:
    """True/False when every leg is graded; None while any leg is unresolved."""
    vals = []
    for t in tickers:
        v = leg_outcomes.get(t)
        if v is None:
            return None
        vals.append(bool(v))
    return all(vals)


def cashflow_for(price: float, quantity: float, fee_actual: float, yes_wins: bool) -> float:
    if yes_wins:
        return round(-(price * quantity) - fee_actual, 4)
    return round(quantity * (1.0 - price) - fee_actual, 4)


def reconstruct_and_settle(journal: Journal, position_id: str, leg_outcomes: dict,
                           leg_tickers, ts: float) -> str:
    """Settle one position from leg outcomes. Returns 'no_win' | 'yes_win' | 'unresolved'.
    An unresolved position is left open (maximum-loss treatment in E continues)."""
    p = journal.get_position(position_id)
    if p is None:
        raise KeyError(f"unknown position {position_id}")
    if p["state"] == "settled":
        return p["outcome"]
    yes = basket_yes_wins(leg_outcomes, leg_tickers)
    if yes is None:
        journal.event("position_unresolved", position_id,
                      {"missing": [t for t in leg_tickers if leg_outcomes.get(t) is None]}, ts)
        return "unresolved"
    fee = p["fee_actual"]
    if fee is None:
        raise ValueError(f"position {position_id} has no actual fee; cannot settle economics")
    cf = cashflow_for(p["price"], p["quantity"], fee, yes)
    outcome = "yes_win" if yes else "no_win"
    journal.settle_position(position_id, outcome, cf, ts)
    return outcome


def reconcile_position(journal: Journal, position_id: str, ts: float) -> bool:
    """Booked cash events must reproduce the recorded cashflow exactly (centicent
    tolerance). Marks the position reconciled only on a clean match."""
    p = journal.get_position(position_id)
    if p is None or p["state"] != "settled":
        return False
    total = round(sum(e["amount"] for e in journal.cash_events(ref=position_id)), 4)
    if abs(total - p["cashflow"]) > 0.0001 + EPS:
        journal.event("reconcile_failed", position_id,
                      {"cash_events_sum": total, "cashflow": p["cashflow"]}, ts)
        return False
    journal.mark_reconciled(position_id, ts)
    return True
