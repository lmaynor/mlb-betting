#!/usr/bin/env python3
"""Novig in-play NFL book recorder (READ-ONLY, public catalog API, no key).

Cross-venue canvass for the live NFL sniper, Nov 29, 2026. Polls the Novig
public catalog (GET /v3/public/* only) for today's remaining NFL games and
writes change-triggered BBO rows plus near-the-money full books to
~/workspace/beezy/live-sniper-signals/novig_books.jsonl.

BBO semantics (from the venue payload): every outcome carries a best `bid`
{price, qty}; the executable ask for outcome A is 1 - best_bid(B) with B's
bid qty as available size. Full books are bids-only ladders per outcome
(every resting order is a bid to buy that outcome).

Hard stop: 2026-11-30T08:00:00Z. No orders, no signed routes, GET only.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE = "https://api.novig.com"
UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
OUT = Path("/home/hatch/workspace/beezy/live-sniper-signals/novig_books.jsonl")
HARD_STOP = datetime(2026, 11, 30, 8, 0, 0, tzinfo=timezone.utc)
CYCLE_TARGET_SEC = 10.0

EVENTS = {
    "01a1edd4-e4d3-7671-955d-25d2fea9d42a": "NELAC",
    "01a1edd4-e549-7d22-a069-c786927c9b24": "WASARI",
    "01a1edd4-e6c8-7870-9971-33a8a813a139": "SEASF",
    "01a1edd4-e785-72b1-9d94-34c2b08dcb4a": "LVCLE",
}
MARKET_TYPES = ("MONEY", "SPREAD", "TOTAL")

sess = requests.Session()
sess.headers.update(UA)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get(path: str, **params) -> dict:
    r = sess.get(BASE + path, params=params, timeout=15)
    r.raise_for_status()
    return r.json()


def list_markets(mtype: str) -> list[dict]:
    out, after = [], None
    for _ in range(10):
        p = {"league": "NFL", "marketType": mtype, "limit": 500}
        if after:
            p["after"] = after
        page = get("/v3/public/catalog/markets", **p)
        out += [m for m in page.get("items", []) if m.get("eventId") in EVENTS]
        after = page.get("next")
        if not after:
            break
    return out


def touch_sig(m: dict) -> str:
    parts = []
    for o in m.get("outcomes", []):
        b = o.get("bid") or {}
        parts.append(f"{o.get('outcomeId')}:{b.get('price')}:{b.get('qty')}")
    return "|".join(parts) + f"#{m.get('status')}#{m.get('volume')}"


def mid_of(m: dict) -> float | None:
    bids = []
    for o in m.get("outcomes", []):
        b = o.get("bid") or {}
        try:
            bids.append(float(b["price"]))
        except (KeyError, TypeError, ValueError):
            return None
    if len(bids) != 2:
        return None
    return (bids[0] + (1.0 - bids[1])) / 2.0


def append(rows: list[dict]) -> None:
    if not rows:
        return
    with OUT.open("a") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def main() -> None:
    seen: dict[str, str] = {}
    book_seq: dict[str, int] = {}
    cycle = 0
    print(f"[{now_iso()}] novig recorder start, cycle target {CYCLE_TARGET_SEC}s", flush=True)
    while datetime.now(timezone.utc) < HARD_STOP:
        t0 = time.time()
        cycle += 1
        rows: list[dict] = []
        try:
            markets: list[dict] = []
            for mt in MARKET_TYPES:
                markets += list_markets(mt)
            open_mkts = [m for m in markets if m.get("status") == "OPEN"]
            changed = 0
            for m in open_mkts:
                sig = touch_sig(m)
                if seen.get(m["marketId"]) == sig:
                    continue
                seen[m["marketId"]] = sig
                changed += 1
                rows.append({
                    "venue": "novig", "kind": "bbo", "ts_utc": now_iso(),
                    "poll_interval_sec": CYCLE_TARGET_SEC, "cycle": cycle,
                    "game": EVENTS.get(m.get("eventId")), "event_id": m.get("eventId"),
                    "market_id": m["marketId"], "market_type": m.get("marketType"),
                    "description": m.get("description"), "strike": m.get("strike"),
                    "status": m.get("status"), "starts_ts": (m.get("startsTs") or 0) / 1000.0,
                    "volume": m.get("volume"), "open_interest": m.get("openInterest"),
                    "fee": m.get("fee"),
                    "outcomes": [{
                        "outcome_id": o.get("outcomeId"), "name": o.get("name"),
                        "bid_price": (o.get("bid") or {}).get("price"),
                        "bid_qty": (o.get("bid") or {}).get("qty"),
                    } for o in m.get("outcomes", [])],
                })
            # near-the-money full books: per event+type, 3 strikes whose mid is
            # closest to 0.50, plus the MONEY market; write when seq changes.
            by_key: dict[tuple, list[dict]] = {}
            for m in open_mkts:
                by_key.setdefault((m.get("eventId"), m.get("marketType")), []).append(m)
            book_targets: list[dict] = []
            for (ev, mt), ms in by_key.items():
                if mt == "MONEY":
                    book_targets += ms
                else:
                    ms_sorted = sorted(ms, key=lambda m: abs((mid_of(m) or 0.0) - 0.5))
                    book_targets += ms_sorted[:3]
            for m in book_targets:
                try:
                    b = get(f"/v3/public/catalog/markets/{m['marketId']}/book", depth=10)
                except Exception as e:
                    print(f"[{now_iso()}] WARN book {m['marketId']}: {e}", flush=True)
                    continue
                seq = b.get("seq")
                if book_seq.get(m["marketId"]) == seq:
                    continue
                book_seq[m["marketId"]] = seq
                rows.append({
                    "venue": "novig", "kind": "book", "ts_utc": now_iso(),
                    "poll_interval_sec": CYCLE_TARGET_SEC, "cycle": cycle,
                    "game": EVENTS.get(m.get("eventId")), "event_id": m.get("eventId"),
                    "market_id": m["marketId"], "market_type": m.get("marketType"),
                    "strike": m.get("strike"), "seq": seq, "orders": b.get("orders"),
                })
            rows.append({
                "venue": "novig", "kind": "heartbeat", "ts_utc": now_iso(),
                "poll_interval_sec": CYCLE_TARGET_SEC, "cycle": cycle,
                "open_markets": len(open_mkts), "changed": changed,
                "books_tracked": len(book_seq),
            })
            append(rows)
            print(f"[{now_iso()}] cycle {cycle}: {len(open_mkts)} open, {changed} changed, "
                  f"{len(rows)} rows, {time.time()-t0:.1f}s", flush=True)
        except Exception as e:
            print(f"[{now_iso()}] ERROR cycle {cycle}: {e}", flush=True)
        elapsed = time.time() - t0
        time.sleep(max(1.0, CYCLE_TARGET_SEC - elapsed))
    print(f"[{now_iso()}] novig recorder hard stop reached", flush=True)


if __name__ == "__main__":
    main()
