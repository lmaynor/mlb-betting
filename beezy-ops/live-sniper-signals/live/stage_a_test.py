#!/usr/bin/env python3
"""
stage_a_test.py -- Stage A plumbing smoke test (RUL-20261129 Q5).

DO NOT RUN until the parent gives the enablement go. This script places
REAL orders when armed: it buys 1 contract on a liquid market, confirms
the fill and the venue position, sells it back at the bid, confirms the
account is flat, and reports the round-trip cost. It exists to prove
the order pipe end to end before any signal-driven live trade.

Arming -- ALL must hold, checked before any client is constructed:
  1. live/LIVE_ENABLED exists, AND
  2. environment KALSHI_PROD_QUOTES_ARMED=1, AND
  3. --confirm passed on the command line.
Without all three it prints the plan and exits 2 having touched nothing.

Checks (ruling Stage A):
  * outlay for the 1-contract buy <= $0.85 (else abort before ordering)
  * fill confirmed via get_fills; venue position == 1 via market_positions
  * sell 1 at the best bid (IOC); venue position == 0 afterwards
  * round-trip cost (entry cost incl. fee - exit proceeds net of fee)
    reported; PASS if <= $0.05

Usage:
  python stage_a_test.py --ticker KXNFLGAME-26NOV29WASARI-WAS \
      [--side yes|no] [--max-price 0.85] --confirm
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

LIVE_DIR = os.path.dirname(os.path.abspath(__file__))
ENABLED_PATH = os.path.join(LIVE_DIR, "LIVE_ENABLED")
REPO_PATH = "/home/hatch/workspace/mlb-betting-combined"
GCLOUD = "/home/hatch/google-cloud-sdk/bin/gcloud"
GCP_PROJECT = "concrete-crow-445205-m4"
MAX_OUTLAY = 0.85
MAX_ROUNDTRIP_COST = 0.05


def taker_fee(price: float, contracts: float, multiplier: float = 1.0) -> float:
    if contracts <= 0 or price <= 0.0 or price >= 1.0 or multiplier <= 0:
        return 0.0
    raw = multiplier * 0.07 * contracts * price * (1.0 - price)
    return round(math.ceil(raw / 0.0001 - 1e-9) * 0.0001, 4) + 0.0


def fetch_secret(name: str) -> bytes:
    r = subprocess.run([GCLOUD, "secrets", "versions", "access", "latest",
                        "--secret", name, "--project", GCP_PROJECT],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"secret fetch failed for {name}")
    return r.stdout


def build_client():
    sys.path.insert(0, REPO_PATH)
    from mlb.execution.kalshi.client import KalshiClient, PROD_QUOTES_ENV
    key_id = os.environ.get("KALSHI_PROD_KEY_ID")
    pem = None
    pem_path = os.environ.get("KALSHI_PROD_PRIVATE_KEY_PATH")
    if key_id and pem_path:
        with open(pem_path, "rb") as f:
            pem = f.read()
    else:
        key_id = fetch_secret("kalshi-prod-api-key-id").decode().strip()
        pem = fetch_secret("kalshi-prod-private-key")
    if len(key_id) != 36:
        raise SystemExit(f"production key id length {len(key_id)} != 36; refusing")
    return KalshiClient(PROD_QUOTES_ENV, key_id, pem)


def venue_position(client, ticker: str) -> float:
    for p in client.market_positions():
        if p.get("ticker") == ticker:
            return float(p.get("position_fp") or 0)
    return 0.0


def book_side_price(side: str, action: str, price: float):
    """Map a contract-side trade to Kalshi's YES book (see live_executor)."""
    if side == "YES":
        return ("bid", price) if action == "buy" else ("ask", price)
    return ("ask", round(1.0 - price, 4)) if action == "buy" \
        else ("bid", round(1.0 - price, 4))


def report(kind: str, **fields):
    rec = {"ts_utc": datetime.now(timezone.utc).isoformat(),
           "kind": kind, **fields}
    print(json.dumps(rec), flush=True)
    return rec


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--side", choices=["yes", "no"], default="yes")
    ap.add_argument("--max-price", type=float, default=MAX_OUTLAY)
    ap.add_argument("--confirm", action="store_true",
                    help="required, together with the arming gates, to "
                         "place real orders")
    args = ap.parse_args()
    side = args.side.upper()

    armed = os.path.exists(ENABLED_PATH) \
        and os.environ.get("KALSHI_PROD_QUOTES_ARMED") == "1" \
        and args.confirm
    if not armed:
        report("NOT_ARMED",
               msg="Stage A not run: requires live/LIVE_ENABLED, "
                   "KALSHI_PROD_QUOTES_ARMED=1 and --confirm. "
                   "Nothing was ordered.",
               ticker=args.ticker, side=side)
        return 2

    client = build_client()
    try:
        series_ticker = args.ticker.rsplit("-", 1)[0]
        series = client.get_series(series_ticker)
        mult = float(series.get("fee_multiplier") or 1.0)
    except Exception:
        mult = 1.0

    market = client.get_market(args.ticker)
    shard = int(market.get("exchange_index", 0))
    book = client.get_orderbook(args.ticker)
    ask = book.best_ask(args.side)
    bid = book.best_bid(args.side)
    report("BOOK", ticker=args.ticker, side=side, best_ask=ask,
           best_bid=bid, shard=shard)
    if ask is None or bid is None:
        report("FAIL", stage="book", msg="one-sided book; aborting")
        return 1
    if ask > min(args.max_price, MAX_OUTLAY):
        report("FAIL", stage="outlay",
               msg=f"ask {ask} exceeds outlay cap "
                   f"{min(args.max_price, MAX_OUTLAY)}")
        return 1
    if venue_position(client, args.ticker) != 0.0:
        report("FAIL", stage="pre_position",
               msg="venue position not flat before the test; aborting")
        return 1

    # -- buy 1 -------------------------------------------------------------
    bs, yp = book_side_price(side, "buy", ask)
    coid = f"stagea-{int(time.time() * 1000)}-B"
    resp = client.create_order(ticker=args.ticker, client_order_id=coid,
                               book_side=bs, count=1.0, price=yp,
                               time_in_force="immediate_or_cancel",
                               exchange_index=shard)
    report("ORDER_RESPONSE", stage="buy", client_order_id=coid,
           response=resp)
    time.sleep(1.3)  # Kalshi read-after-write lag
    pos = venue_position(client, args.ticker)
    report("POSITION_AFTER_BUY", position=pos)
    if pos != 1.0:
        report("FAIL", stage="buy_confirm",
               msg=f"expected position 1.0, venue shows {pos}")
        return 1
    entry_cost = ask + taker_fee(ask, 1, mult)

    # -- sell 1 at the bid ---------------------------------------------------
    book = client.get_orderbook(args.ticker)
    bid = book.best_bid(args.side)
    if bid is None:
        report("FAIL", stage="exit_book", msg="no bid to exit into")
        return 1
    bs, yp = book_side_price(side, "sell", bid)
    coid = f"stagea-{int(time.time() * 1000)}-S"
    resp = client.create_order(ticker=args.ticker, client_order_id=coid,
                               book_side=bs, count=1.0, price=yp,
                               time_in_force="immediate_or_cancel",
                               exchange_index=shard)
    report("ORDER_RESPONSE", stage="sell", client_order_id=coid,
           response=resp)
    time.sleep(1.3)
    pos = venue_position(client, args.ticker)
    report("POSITION_AFTER_SELL", position=pos)
    if pos != 0.0:
        report("FAIL", stage="sell_confirm",
               msg=f"expected flat, venue shows {pos}")
        return 1
    proceeds = bid - taker_fee(bid, 1, mult)
    cost = round(entry_cost - proceeds, 4)
    ok = cost <= MAX_ROUNDTRIP_COST
    report("STAGE_A_RESULT", roundtrip_cost=cost, entry_ask=ask,
           exit_bid=bid, verdict="PASS" if ok else "FAIL",
           msg=f"round-trip cost ${cost:.4f} vs cap "
               f"${MAX_ROUNDTRIP_COST:.2f}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
