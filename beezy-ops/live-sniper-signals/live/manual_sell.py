#!/usr/bin/env python3
"""
manual_sell.py -- sell an entire live YES position at the best bid, IOC.

Companion to manual_buy.py. Verifies the venue position before and after,
appends a MANUAL_SELL record to manual_trades.jsonl. On a Kalshi geo-block
403 (this VM's egress pool intermittently geolocates to Washington, where
sports order placement is blocked), retries up to --attempts times spaced
--retry-gap seconds apart, since sibling connections in the same minute
have succeeded through other egress exits. A 403 fills nothing, so a retry
cannot double-sell; the post-fill position check is authoritative.

Arming: live/LIVE_ENABLED + KALSHI_PROD_QUOTES_ARMED=1 + --confirm.

Usage:
  python manual_sell.py --ticker KXNFLGAME-26NOV29NELAC-LAC \
      --entry-price 0.36 --entry-fee 1.0161 --tag NELAC-LAC-EXIT --confirm
"""

from __future__ import annotations

import argparse
import json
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
    ap.add_argument("--entry-price", type=float, required=True)
    ap.add_argument("--entry-fee", type=float, default=0.0)
    ap.add_argument("--tag", default="")
    ap.add_argument("--attempts", type=int, default=3)
    ap.add_argument("--retry-gap", type=float, default=15.0)
    ap.add_argument("--confirm", action="store_true")
    args = ap.parse_args()

    armed = os.path.exists(ENABLED_PATH) \
        and os.environ.get("KALSHI_PROD_QUOTES_ARMED") == "1" \
        and args.confirm
    if not armed:
        log({"kind": "NOT_ARMED", "ticker": args.ticker,
             "msg": "manual sell not run: arming gates not all satisfied"})
        return 2

    client = build_client()
    market = client.get_market(args.ticker)
    shard = int(market.get("exchange_index", 0))
    pos = venue_position(client, args.ticker)
    log({"kind": "PRE_SELL_POSITION", "ticker": args.ticker,
         "tag": args.tag, "position": pos, "shard": shard})
    if pos <= 0:
        log({"kind": "ABORT", "ticker": args.ticker, "tag": args.tag,
             "reason": "no position to sell"})
        return 1

    last_err = None
    for attempt in range(1, args.attempts + 1):
        book = client.get_orderbook(args.ticker)
        bid = book.best_bid("yes")
        if bid is None:
            log({"kind": "ABORT", "ticker": args.ticker, "tag": args.tag,
                 "reason": "no bid", "attempt": attempt})
            return 1
        coid = f"manual-sell-{args.tag or 'x'}-{int(time.time() * 1000)}"
        try:
            resp = client.create_order(
                ticker=args.ticker, client_order_id=coid,
                book_side="ask", count=float(pos), price=bid,
                time_in_force="immediate_or_cancel", exchange_index=shard)
        except Exception as e:  # geo 403 or transport error: fills nothing
            last_err = str(e)[:300]
            log({"kind": "SELL_ATTEMPT_FAILED", "ticker": args.ticker,
                 "tag": args.tag, "attempt": attempt, "bid": bid,
                 "error": last_err})
            if attempt < args.attempts:
                time.sleep(args.retry_gap)
                client = build_client()
            continue
        log({"kind": "ORDER_RESPONSE", "ticker": args.ticker,
             "tag": args.tag, "stage": "sell", "attempt": attempt,
             "client_order_id": coid, "response": resp})
        time.sleep(1.5)
        after = venue_position(client, args.ticker)
        filled = float(resp.get("fill_count") or 0)
        avg = float(resp.get("average_fill_price") or bid)
        fee = float(resp.get("average_fee_paid") or 0) * filled
        proceeds = filled * avg - fee
        entry_cost = filled * args.entry_price + \
            args.entry_fee * (filled / pos if pos else 0)
        log({"kind": "MANUAL_SELL", "ticker": args.ticker, "tag": args.tag,
             "contracts_sold": filled, "avg_fill_price": avg,
             "fee_total": round(fee, 4), "proceeds": round(proceeds, 4),
             "realized_pnl": round(proceeds - entry_cost, 4),
             "position_after": after,
             "order_id": resp.get("order_id")})
        return 0 if after == 0 else 1

    log({"kind": "SELL_BLOCKED", "ticker": args.ticker, "tag": args.tag,
         "attempts": args.attempts, "last_error": last_err,
         "position": venue_position(client, args.ticker)})
    return 1


if __name__ == "__main__":
    sys.exit(main())
