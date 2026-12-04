"""Desk FIRE decision row -> Kalshi order (pure construction, no I/O).

A FIRE row is the prop taker desk's decision record (desk_core.py;
identical shape in the live desk and in replay output). The fields
this module consumes:

  ticker          full Kalshi market ticker, e.g.
                  KXNBAREB-26NOV28BKNCHA-BKNJRANDLE30-6
  side            contract side to BUY: "yes" (over) or "no" (under)
  ask_side        the takeable ask for that side, dollars 0..1 — this
                  is the decision's price and becomes the limit price
  size_contracts  contracts, from the desk's sizing (used as-is)
  date            slate date "YYYY-MM-DD"
  player / game / strike   carried through for logs and the coid

Kalshi order conventions (mlb.execution.kalshi.client.create_order):
an order is always expressed in YES terms. book_side "bid" buys YES
at `price`; book_side "ask" sells YES at `price`, which is buying NO
at 1 - price. So:

  side "yes": book_side "bid", venue price = ask_side
  side "no":  book_side "ask", venue price = 1 - ask_side

The desk is a TAKER at a pregame decision price, but the order rests
as a good_till_canceled LIMIT at that price (BRIDGE.md canary shape:
place at the decision's price; the desk's books are pregame and the
fill poll, not an IOC cross, decides the outcome). Nothing here
re-derives size or price: what the desk decided is what gets ordered,
subject only to the caps in ledger.py.
"""
import hashlib
from dataclasses import dataclass

from config import SERIES_TICKER


class DecisionError(ValueError):
    pass


@dataclass
class OrderIntent:
    ticker: str
    side: str              # "yes" | "no" — contract side bought
    limit_price: float     # dollars, price OF THE TRADED SIDE
    contracts: int
    client_order_id: str
    date: str
    player: str = None
    game: str = None
    strike: float = None

    @property
    def book_side(self):
        return "bid" if self.side == "yes" else "ask"

    @property
    def venue_price(self):
        """Price in the YES terms the venue order speaks."""
        p = self.limit_price if self.side == "yes" \
            else 1.0 - self.limit_price
        return round(p, 4)

    @property
    def stake_usd(self):
        """Cash committed by the order: contracts x traded-side price.
        This is the figure the per-market and per-slate caps bind
        (the desk row's size_usd is its Kelly stake at its own
        reference price and can differ by a few cents)."""
        return round(self.contracts * self.limit_price, 4)


def client_order_id_for(ticker, side, contracts, limit_price, date):
    """Deterministic per decision: resubmitting the same decision
    (retry, restart) reuses the same coid, so the venue dedupes it
    instead of doubling the order — the executor's discipline."""
    h = hashlib.sha256(
        f"{date}|{ticker}|{side}|{contracts}|{limit_price:.4f}"
        .encode()).hexdigest()[:20]
    return f"kxreb-{h}"


def intent_from_fire(row):
    """Validate a desk decision row and build the OrderIntent.
    Raises DecisionError on anything that is not a well-formed FIRE
    for this series — a malformed decision must never become an
    order."""
    if row.get("reason") != "FIRE":
        raise DecisionError(f"not a FIRE row (reason={row.get('reason')!r})")
    ticker = row.get("ticker") or ""
    if not ticker.startswith(SERIES_TICKER + "-"):
        raise DecisionError(f"ticker not in {SERIES_TICKER}: {ticker!r}")
    side = row.get("side")
    if side not in ("yes", "no"):
        raise DecisionError(f"side must be yes|no, got {side!r}")
    ask = row.get("ask_side")
    if ask is None or not (0.0 < float(ask) < 1.0):
        raise DecisionError(f"ask_side not a tradeable price: {ask!r}")
    contracts = row.get("size_contracts")
    if not contracts or int(contracts) <= 0:
        raise DecisionError(f"size_contracts not positive: {contracts!r}")
    contracts = int(contracts)
    limit_price = round(float(ask), 4)
    date = row.get("date") or ""
    return OrderIntent(
        ticker=ticker, side=side, limit_price=limit_price,
        contracts=contracts,
        client_order_id=client_order_id_for(ticker, side, contracts,
                                            limit_price, date),
        date=date, player=row.get("player"), game=row.get("game"),
        strike=row.get("strike"))


def build_create_kwargs(intent, exchange_index=None):
    """The exact kwargs handed to KalshiClient.create_order. This is
    the single construction site: the live submit path and the dry
    run both build through here, so what dry mode prints is what live
    mode sends."""
    return {
        "ticker": intent.ticker,
        "client_order_id": intent.client_order_id,
        "book_side": intent.book_side,
        "count": float(intent.contracts),
        "price": intent.venue_price,
        "time_in_force": "good_till_canceled",
        "exchange_index": exchange_index,
    }


def wire_body_preview(intent, exchange_index=None):
    """The JSON body KalshiClient.create_order builds from the kwargs
    above (fixed-point strings; see client.py create_order). Shown in
    dry mode as the fully-formed order payload. exchange_index is
    resolved from the venue's market read at submit time in live
    mode; when None the client omits the field."""
    body = {
        "ticker": intent.ticker,
        "client_order_id": intent.client_order_id,
        "side": intent.book_side,
        "count": f"{float(intent.contracts):.2f}",
        "price": f"{intent.venue_price:.4f}",
        "time_in_force": "good_till_canceled",
        "self_trade_prevention_type": "taker_at_cross",
    }
    if exchange_index is not None:
        body["exchange_index"] = exchange_index
    return body
