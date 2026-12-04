#!/usr/bin/env python3
"""
manual_buy.py -- owner-directed discretionary live buy (Luc's call, in chat).

Places ONE IOC buy for --target-usd worth of YES contracts on --ticker,
only if the live best ask is at or below --max-ask (the owner's
price-holds discipline). Verifies the venue position after the fill and
appends a MANUAL_BUY record to manual_trades.jsonl beside this file.

Arming -- ALL must hold or it prints NOT_ARMED and exits 2:
  1. live/LIVE_ENABLED exists, AND
  2. environment KALSHI_PROD_QUOTES_ARMED=1, AND
  3. --confirm passed.

Usage:
  python manual_buy.py --ticker KXNFLGAME-26NOV29WASARI-ARI \
      --target-usd 25 --max-ask 0.30 --tag WASARI-ARI-VALUE --confirm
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
LOG_PATH = os.path.join(LIVE_DIR, "manual_trades.jsonl")
REPO_PATH = "/home/hatch/workspace/mlb-betting-combined"
GCLOUD = "/home/hatch/google-cloud-sdk/bin/gcloud"
GCP_PROJECT = "concrete-crow-445205-m4"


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


def log(rec: dict):
    rec = {"ts_utc": datetime.now(timezone.utc).isoformat(), **rec}
    with open(LOG_PATH, "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps(rec), flush=True)
    return rec


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--target-usd", type=float, required=True)
    ap.add_argument("--max-ask", type=float, required=True)
    ap.add_argument("--tag", default="")
    ap.add_argument("--confirm", action="store_true")
    args = ap.parse_args()

    armed = os.path.exists(ENABLED_PATH) \
        and os.environ.get("KALSHI_PROD_QUOTES_ARMED") == "1" \
        and args.confirm
    if not armed:
        log({"kind": "NOT_ARMED", "ticker": args.ticker,
             "msg": "manual buy not run: arming gates not all satisfied"})
        return 2

    client = build_client()
    try:
        series = client.get_series(args.ticker.rsplit("-", 1)[0])
        mult = float(series.get("fee_multiplier") or 1.0)
    except Exception:
        mult = 1.0
    market = client.get_market(args.ticker)
    shard = int(market.get("exchange_index", 0))
    book = client.get_orderbook(args.ticker)
    ask = book.best_ask("yes")
    bid = book.best_bid("yes")
    log({"kind": "BOOK", "ticker": args.ticker, "tag": args.tag,
         "best_ask": ask, "best_bid": bid, "shard": shard})
    if ask is None or bid is None:
        log({"kind": "ABORT", "ticker": args.ticker, "tag": args.tag,
             "reason": "one-sided book"})
        return 1
    if ask > args.max_ask:
        log({"kind": "ABORT", "ticker": args.ticker, "tag": args.tag,
             "reason": f"ask {ask} above price-holds cap {args.max_ask}"})
        return 1
    pre = venue_position(client, args.ticker)
    if pre != 0.0:
        log({"kind": "ABORT", "ticker": args.ticker, "tag": args.tag,
             "reason": f"existing venue position {pre}; refusing to stack"})
        return 1

    count = int(args.target_usd // ask)
    if count < 1:
        log({"kind": "ABORT", "ticker": args.ticker, "tag": args.tag,
             "reason": "target buys less than 1 contract"})
        return 1
    limit = round(min(ask + 0.01, args.max_ask), 4)
    coid = f"manual-{args.tag or 'x'}-{int(time.time() * 1000)}"
    resp = client.create_order(ticker=args.ticker, client_order_id=coid,
                               book_side="bid", count=float(count),
                               price=limit,
                               time_in_force="immediate_or_cancel",
                               exchange_index=shard)
    log({"kind": "ORDER_RESPONSE", "ticker": args.ticker, "tag": args.tag,
         "client_order_id": coid, "requested": count, "limit": limit,
         "response": resp})
    time.sleep(1.5)
    pos = venue_position(client, args.ticker)
    filled = float(resp.get("fill_count") or 0)
    avg = float(resp.get("average_fill_price") or ask)
    fee = float(resp.get("average_fee_paid") or 0) * filled
    log({"kind": "MANUAL_BUY", "ticker": args.ticker, "tag": args.tag,
         "side": "YES", "contracts": pos, "fill_count": filled,
         "avg_fill_price": avg, "fee_total": round(fee, 4),
         "cost_approx": round(filled * avg + fee, 4),
         "order_id": resp.get("order_id")})
    if pos <= 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
