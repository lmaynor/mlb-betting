"""Kalshi taker fee math + position sizing.

fee_total is the paper desk's formula verbatim (nba_paper_desk.py):
fee per order = ceil(0.07 * C * P * (1-P) * 100) / 100 dollars
(round UP to the cent). It matched the desk's booked fees on every one
of tonight's 8 paper trades, and the venue's actual fee on the Nov 29
NFL exits was within the same convention (fee-implied in the venue
CORRECTION records). Live accounting nevertheless uses VENUE-reported
fees from fills wherever fills exist; this formula is for the entry
test's round-trip estimate and for tape/shadow accounting.
"""
import math


def fee_total(contracts, price):
    """Kalshi taker fee for one order, rounded up to the cent."""
    if contracts <= 0 or price <= 0 or price >= 1:
        return 0.0
    return math.ceil(0.07 * contracts * price * (1.0 - price) * 100.0) / 100.0


def roundtrip_fee_c(ask):
    """The desk's round-trip fee estimate, in cents, for the entry test:
    fee_total for 1 contract at the touch ask, charged twice."""
    return 100.0 * (fee_total(1, ask) + fee_total(1, ask))


def contracts_for(notional_usd, ask, depth_usd, contracts_cap=None):
    """Desk sizing: min($notional, resting depth) expressed in contracts.
    Returns 0 when not even one contract fits."""
    if ask <= 0 or ask >= 1:
        return 0
    c = min(int(notional_usd // ask), int(depth_usd // ask))
    if contracts_cap is not None:
        c = min(c, contracts_cap)
    return max(0, c)
