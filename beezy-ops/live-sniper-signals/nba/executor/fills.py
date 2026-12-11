"""Venue-truth parsing: Kalshi fills and positions.

WHY THIS MODULE EXISTS (the Nov 29 babysitter flaw): babysit_value2.py
parsed exit fills with fl.get("count") and fl.get("yes_price"). The
venue payload carries NEITHER field — contracts are in `count_fp`
(fixed-point string) and prices in `yes_price_dollars` /
`no_price_dollars`. Every fill therefore parsed as 0 contracts, the
babysitter concluded SELL_BLOCKED, and two exits that had in fact
filled (ARI 92 @ 20c, SF 48 @ 59c; see the CORRECTION records in
live/manual_trades.jsonl) were logged as failures. Venue records
outrank local logs — but only if you read the fields the venue
actually sends.

Rules enforced here:
  - STRICT parsing: a fill missing count_fp or its price fields raises
    FillParseError. A silent zero is how the babysitter bug happened;
    it cannot recur through this parser.
  - All accounting downstream (entry/exit price, fees, contracts) is
    built from parse_fill output, never from order-request parameters.
"""
from dataclasses import dataclass


class FillParseError(ValueError):
    pass


@dataclass
class Fill:
    fill_id: str
    order_id: str
    ticker: str
    action: str            # 'buy' | 'sell'
    side: str              # 'yes' | 'no' — the contract side traded
    count: float           # contracts (from count_fp)
    yes_price: float       # dollars, 0..1 (from yes_price_dollars)
    no_price: float        # dollars, 0..1 (from no_price_dollars)
    fee: float             # dollars (from fee_cost)
    ts: float              # epoch seconds (from ts, else created_time)
    is_taker: bool

    @property
    def price(self):
        """Price of the contract side actually traded, dollars."""
        return self.yes_price if self.side == "yes" else self.no_price


def _req(raw, key):
    v = raw.get(key)
    if v is None:
        raise FillParseError(f"fill missing required field {key!r}: "
                             f"keys present: {sorted(raw.keys())}")
    return v


def _ts_of(raw):
    ts = raw.get("ts")
    if ts is not None:
        return float(ts)
    ct = raw.get("created_time")
    if ct is None:
        raise FillParseError("fill missing both 'ts' and 'created_time'")
    if isinstance(ct, (int, float)):
        return float(ct)
    # ISO-8601 string
    from datetime import datetime
    return datetime.fromisoformat(str(ct).replace("Z", "+00:00")).timestamp()


def parse_fill(raw):
    """Parse one venue fill object. Raises FillParseError on any
    missing or malformed critical field — never returns a zero-fill."""
    count = float(_req(raw, "count_fp"))
    yes_price = float(_req(raw, "yes_price_dollars"))
    no_price = float(_req(raw, "no_price_dollars"))
    return Fill(
        fill_id=str(raw.get("fill_id") or ""),
        order_id=str(raw.get("order_id") or ""),
        ticker=str(_req(raw, "ticker")),
        action=str(_req(raw, "action")).lower(),
        side=str(_req(raw, "side")).lower(),
        count=count,
        yes_price=yes_price,
        no_price=no_price,
        fee=float(raw.get("fee_cost") or 0.0),
        ts=_ts_of(raw),
        is_taker=bool(raw.get("is_taker", True)),
    )


def parse_fills(raw_list):
    return [parse_fill(r) for r in raw_list or []]


def summarize_fills(fills, action=None, side=None):
    """Aggregate fills (optionally filtered by action/side) into the
    accounting triple the executor books: contracts, VWAP of the
    traded side's price, total venue fees."""
    sel = [f for f in fills
           if (action is None or f.action == action)
           and (side is None or f.side == side)]
    contracts = sum(f.count for f in sel)
    if contracts <= 0:
        return {"contracts": 0.0, "vwap": None, "fees": 0.0, "n": 0}
    vwap = sum(f.count * f.price for f in sel) / contracts
    return {"contracts": contracts, "vwap": vwap,
            "fees": sum(f.fee for f in sel), "n": len(sel)}


def parse_positions(market_positions):
    """Venue market_positions -> {ticker: signed contracts}.
    Long YES is positive (position_fp convention, the field the
    babysitter's position reader used correctly)."""
    out = {}
    for p in market_positions or []:
        tk = p.get("ticker")
        if not tk:
            continue
        raw = p.get("position_fp")
        if raw is None:
            raw = p.get("position")
        try:
            out[tk] = float(raw)
        except (TypeError, ValueError):
            raise FillParseError(f"position for {tk} unparseable: {raw!r}")
    return out
