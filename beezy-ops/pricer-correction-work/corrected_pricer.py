#!/usr/bin/env python3
"""Corrected combo pricer prototype, RE-SCOPED per RUL-20261129 (fourth
follow-up). OFFLINE, shadow only — never imported by the live quoter.

What this is now (structural package, no tape-fitted parameters):
  1. Hard scope ceiling: a combo is in scope only if it has 2 to 4 legs,
     0 unpriced legs, and a bar NO price at or below 88c. Everything else is
     refused permanently for this prototype. The bias the tape exposed lives
     in many-leg, same-game, near-99c longshots; the ceiling removes that
     population instead of trying to price through it.
  2. Fair value: the pricer's own leg-book + copula fair (fair NO =
     1 - p_yes_cons), with per-leg calibration ONLY against independent
     truth (sharp closing panel / realized leg outcomes) when such a join
     exists. No parameter in this module is fitted to Kalshi combo prints:
     fitting fair to competitor prints and then measuring margin against
     that fitted fair is circular (RUL-20261129) and is not done here.
  3. Circuit breaker (guardrail use of market data, allowed): if a
     market-implied NO fair is available and |fair NO - market NO| > 3.0c,
     refuse to quote. The market price is a tripwire, never the price.
  4. Screen quote (Gate 2 form): submitted NO = fair NO - fee - 1.0c.

The earlier tape-fitted leg-count/correlation haircut (gamma/lambda/sg
least-squares fit to the 1,043 tape executions) was built, then SCRAPPED
per RUL-20261129 before any use. See fit_backtest.SCRAPPED.py and the
results memo.
"""

BREAKER_CENTS = 3.0
MIN_LEGS, MAX_LEGS = 2, 4
MAX_NO_BID = 0.88

def in_scope(n_legs, n_unpriced, no_bid):
    return (MIN_LEGS <= n_legs <= MAX_LEGS
            and (n_unpriced or 0) == 0
            and no_bid is not None and no_bid <= MAX_NO_BID)

def fair_no_from_cons(p_yes_cons):
    """Independent fair NO from the pricer's own copula joint. No tape fit."""
    if p_yes_cons is None:
        return None
    return 1.0 - p_yes_cons

def screen_quote(fair_no, fee):
    """Gate 2 form: quote 1.0c plus fees under the independent fair."""
    if fair_no is None:
        return None
    return fair_no - fee - 0.01

def breaker_refuses(fair_no, market_no_fair):
    if fair_no is None or market_no_fair is None:
        return False
    return abs(fair_no - market_no_fair) * 100.0 > BREAKER_CENTS
