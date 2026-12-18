"""Polymarket US fee math — the venue's real schedule, nothing else.

Source: Polymarket US fee schedule (docs.polymarket.us/fees, read
Nov 30, 2026). Standard trades use the symmetric formula

    fee = Theta * C * p * (1 - p)

with Theta = 0.0695 flat for ALL API taker trades (no volume minimum;
app/web traders tier from 0.11 down to the same 0.0695). Fees are
charged at match time, so an order's fee is computed on its FILL
price and FILL quantity; for pre-trade gate math we evaluate the
formula at the limit price and full quantity (the worst case for a
buy, since p*(1-p) is concave and the limit is the highest price an
IOC buy can fill at... except fills below the limit near 0.50 can
carry a slightly larger p*(1-p); callers that need a strict bound
should evaluate at min(limit, 0.50) for buys — see taker_fee_bound).

Combo trades (docs.polymarket.us/fees, read Dec 17, 2026) use the
three-term formula per fill of C contracts at combo price p with taker
coefficient Theta:

    fee = Theta * C * p * (1 - p)
        + 0.06 * C * p * (1 - p)^4
        + 0.60 * p^8 * C * p * (1 - p)

where the 0.06 * C * p * (1 - p)^4 curve has been fixed since Nov 11,
2026 and the 0.60 * p^8 * C * p * (1 - p) term took effect Dec 17, 2026
13:00 ET for every tier (buy or sell). The 70% API taker rebate applies
to the full combo fee as well, but remains post-trade money and is NEVER
netted into gate math (same rule as straights).

Precision: the venue settles fees to 5 decimal places; we CEIL to 5
decimals so gate math never understates the fee.

REBATE (comment only, NEVER netted into gate math): through
Dec 31, 2026 the venue rebates 70% of API taker fees on straight
trades as a POST-TRADE rebate. A rebate is not a fee reduction: it
arrives later, it can change or end, and sizing/gating against money
not yet received is how canaries die. Gate math uses the gross fee,
always.
"""
from decimal import Decimal, ROUND_CEILING

TAKER_THETA_API = 0.0695
COMBO_FIXED_COEF = 0.06
COMBO_P8_COEF = 0.60
FEE_DECIMALS = 5
_FEE_QUANT = Decimal("0.00001")


def taker_fee(contracts: float, price: float) -> float:
    """Gross taker fee in USD for `contracts` filled at `price`,
    ceiled to the venue's 5-decimal fee precision. Computed in
    Decimal from the decimal string forms so an exactly-on-precision
    fee (100 contracts at 0.50 -> 1.7375) is not ceiled up by binary
    float error."""
    if contracts <= 0:
        return 0.0
    if not (0.0 < price < 1.0):
        raise ValueError(f"price {price} outside (0, 1)")
    raw = (Decimal(str(TAKER_THETA_API)) * Decimal(str(contracts))
           * Decimal(str(price)) * (Decimal(1) - Decimal(str(price))))
    return float(raw.quantize(_FEE_QUANT, rounding=ROUND_CEILING))


def combo_taker_fee(contracts: float, price: float,
                    theta: float = TAKER_THETA_API) -> float:
    """Gross combo taker fee in USD for `contracts` filled at combo
    `price` with taker coefficient `theta`, ceiled to 5 decimals."""
    if contracts <= 0:
        return 0.0
    if not (0.0 < price < 1.0):
        raise ValueError(f"price {price} outside (0, 1)")
    d_theta = Decimal(str(theta))
    d_c = Decimal(str(contracts))
    d_p = Decimal(str(price))
    d_q = Decimal(1) - d_p
    pq = d_c * d_p * d_q
    raw = (
        d_theta * pq
        + Decimal(str(COMBO_FIXED_COEF)) * d_c * d_p * (d_q ** 4)
        + Decimal(str(COMBO_P8_COEF)) * (d_p ** 8) * pq
    )
    return float(raw.quantize(_FEE_QUANT, rounding=ROUND_CEILING))


def taker_fee_bound(contracts: float, limit_price: float, side: str) -> float:
    """Worst-case taker fee for an IOC order at `limit_price`: the
    p*(1-p) term peaks at p=0.50, so a buy limited above 0.50 can
    fill at 0.50 and pay more fee than the at-limit figure; a sell
    limited below 0.50 likewise. Evaluate at the fill price closest
    to 0.50 the limit allows."""
    if side == "buy":
        # a buy fills at prices <= limit; the worst p*(1-p) over
        # (0, limit] is at p = min(limit, 0.50)
        p = min(limit_price, 0.50)
    else:
        # a sell fills at prices >= limit; worst over [limit, 1)
        p = max(limit_price, 0.50)
    return taker_fee(contracts, p)


def premium_usd(contracts: float, price: float) -> float:
    """Cash committed at the limit, before fees: contracts x price."""
    return round(contracts * price, 4)


def total_cost_usd(contracts: float, price: float) -> float:
    """Premium + worst-case taker fee at the limit (buy-side bound)."""
    return round(premium_usd(contracts, price)
                 + taker_fee_bound(contracts, price, "buy"), 4)
