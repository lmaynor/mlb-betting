"""Pure order construction: caller intent -> the exact SDK payload.

Single construction site shared by preview, dry, and live, so what
dry mode prints is what live mode sends. No network, no env reads.

Venue conventions (docs.polymarket.us, orders overview):
  - price.value is ALWAYS the YES (long) side price, whatever the
    intent; trading NO at price X means price.value = 1 - X. The
    caller of THIS module always speaks YES terms (the price they
    mean for the YES contract); intent selects direction only.
  - price must be within [0.01, 0.99] and on the market's tick;
    quantity must meet the market's minimum. Both are validated
    against the live market record in venue.py before any submit;
    the pure checks here are the venue-independent bounds.
  - v1 order shape is the owner's first-order shape: LIMIT, IOC,
    MANUAL indicator (an automated caller passes AUTOMATIC
    explicitly; nothing here silently chooses for it).
"""
from dataclasses import dataclass

from .fees import premium_usd, taker_fee_bound

INTENTS = (
    "ORDER_INTENT_BUY_LONG",    # buy YES
    "ORDER_INTENT_SELL_LONG",   # sell YES
    "ORDER_INTENT_BUY_SHORT",   # buy NO
    "ORDER_INTENT_SELL_SHORT",  # sell NO
)

BUY_INTENTS = ("ORDER_INTENT_BUY_LONG", "ORDER_INTENT_BUY_SHORT")

# Venue's documented price floor/ceiling (fee schedule: trade price $0.01 to
# $0.99), NOT a tick assumption — ticks are read per market from the live
# market record.
MIN_PRICE = 0.01
MAX_PRICE = 0.99


class OrderRejected(Exception):
    """Construction-time refusal with a stable named reason."""
    def __init__(self, reason, detail=""):
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason
        self.detail = detail


def _price_str(p: float) -> str:
    """Canonical venue price string: 4dp max, trailing zeros stripped,
    never fewer than 2 decimal places (0.98 -> '0.98', 0.5 -> '0.50')."""
    s = f"{p:.4f}".rstrip("0")
    if s.endswith("."):
        s += "00"
    elif len(s.split(".")[1]) == 1:
        s += "0"
    return s


@dataclass
class OrderIntent:
    market_slug: str
    intent: str               # one of INTENTS
    limit_price: float        # YES-terms price, 0.01..0.99
    quantity: float           # contracts
    night: str                # ledger night key, ET date YYYY-MM-DD
    manual_indicator: str = "MANUAL_ORDER_INDICATOR_MANUAL"
    tif: str = "TIME_IN_FORCE_IMMEDIATE_OR_CANCEL"

    @property
    def is_buy(self):
        return self.intent in BUY_INTENTS

    @property
    def premium_usd(self):
        return premium_usd(self.quantity, self.limit_price)

    @property
    def fee_bound_usd(self):
        return taker_fee_bound(self.quantity, self.limit_price,
                               "buy" if self.is_buy else "sell")

    def validate(self, tick=None, min_qty=None):
        if self.intent not in INTENTS:
            raise OrderRejected("BAD_INTENT", self.intent)
        if not self.market_slug or not isinstance(self.market_slug, str):
            raise OrderRejected("BAD_SLUG", repr(self.market_slug))
        if not (MIN_PRICE <= self.limit_price <= MAX_PRICE):
            raise OrderRejected("PRICE_OUT_OF_BOUNDS",
                                f"{self.limit_price} outside {MIN_PRICE}-{MAX_PRICE}")
        if self.quantity <= 0:
            raise OrderRejected("BAD_QUANTITY", repr(self.quantity))
        if tick:
            ratio = self.limit_price / tick
            if abs(ratio - round(ratio)) > 1e-9:
                raise OrderRejected(
                    "PRICE_OFF_TICK",
                    f"{self.limit_price} not on tick {tick}")
        if min_qty and self.quantity < min_qty:
            raise OrderRejected(
                "BELOW_MIN_QTY", f"{self.quantity} < {min_qty}")
        return self

    def to_create_params(self, tick, min_qty=None):
        """The exact dict handed to client.orders.create (and, wrapped
        in {'request': ...}, to client.orders.preview). Requires `tick`
        from the market record."""
        if tick is None or isinstance(tick, bool) or not (tick > 0):
            raise ValueError(f"tick must be a positive number, got {tick!r}")
        self.validate(tick=tick, min_qty=min_qty)
        return {
            "marketSlug": self.market_slug,
            "intent": self.intent,
            "type": "ORDER_TYPE_LIMIT",
            "price": {"value": _price_str(self.limit_price),
                      "currency": "USD"},
            "quantity": self.quantity,
            "tif": self.tif,
            "manualOrderIndicator": self.manual_indicator,
        }
