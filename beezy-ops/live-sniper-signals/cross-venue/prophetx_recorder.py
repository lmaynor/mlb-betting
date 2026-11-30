#!/usr/bin/env python3
"""ProphetX in-play NFL book recorder (READ-ONLY, production-readonly client).

Cross-venue canvass for the live NFL sniper, Nov 29, 2026. Uses the MAK-04
repo client (~/workspace/mlb-betting-prophetx-live/mlb/execution/prophetx)
in environment="production-readonly", which refuses every POST except
/auth/login: no orders are possible through this process. Credentials come
from the environment (PROPHETX_ACCESS_KEY / PROPHETX_SECRET_KEY), injected
by the supervisor script from Secret Manager; nothing is written to disk.

Writes change-triggered full-game moneyline/spread/total ladders to
~/workspace/beezy/live-sniper-signals/prophetx_books.jsonl. Each rung carries
the venue's own updated_at (nanosecond epoch), which is what makes
cross-venue repricing latency gradeable tonight.

Hard stop: 2026-11-30T08:00:00Z.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-prophetx-live")
from mlb.execution.prophetx.client import ProphetXClient  # noqa: E402

OUT = Path("/home/hatch/workspace/beezy/live-sniper-signals/prophetx_books.jsonl")
HARD_STOP = datetime(2026, 11, 30, 8, 0, 0, tzinfo=timezone.utc)
CYCLE_TARGET_SEC = 20.0
NFL_TOURNAMENT = 31

EVENTS = {
    1700008867: "NELAC",
    1700008896: "WASARI",
    1700008857: "SEASF",
    1700008874: "LVCLE",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def units_of(market: dict) -> list[dict]:
    if isinstance(market.get("market_strikes"), list):
        return market["market_strikes"]
    if isinstance(market.get("selections"), list):
        return [market]
    return []


def keep_unit(market: dict, unit: dict) -> bool:
    cat = (market.get("category_name") or "")
    if "Half" in cat or "Quarter" in cat:
        return False
    sub = (unit.get("sub_type") or market.get("sub_type") or "").lower()
    typ = (unit.get("type") or market.get("type") or "").lower()
    name = (market.get("name") or "")
    if "half" in sub or "quarter" in sub:
        return False
    if name == "Moneyline":
        return True
    return typ in ("spread", "total") or sub in ("spread", "total")


def compact_unit(market: dict, unit: dict) -> dict:
    outcomes = []
    for ladder in unit.get("selections") or []:
        rungs = []
        for r in (ladder or [])[:12]:
            rungs.append({
                "price": r.get("price"), "qty": r.get("quantity"),
                "value": r.get("value"), "updated_at_ns": r.get("updated_at"),
            })
        if ladder:
            outcomes.append({
                "outcome_id": ladder[0].get("outcome_id"),
                "name": ladder[0].get("name"),
                "competitor_id": ladder[0].get("competitor_id"),
                "rungs": rungs,
            })
    return {
        "market_id": market.get("id"), "market_name": market.get("name"),
        "unit_name": unit.get("name"), "strike": unit.get("strike", market.get("strike")),
        "sub_type": unit.get("sub_type") or market.get("sub_type"),
        "type": unit.get("type") or market.get("type"),
        "status": unit.get("status") or market.get("status"),
        "outcomes": outcomes,
    }


def append(rows: list[dict]) -> None:
    if not rows:
        return
    with OUT.open("a") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def main() -> None:
    client = ProphetXClient(environment="production-readonly", pace_s=0.25)
    seen: dict[str, str] = {}
    ev_status: dict[int, str] = {}
    cycle = 0
    print(f"[{now_iso()}] prophetx recorder start, cycle target {CYCLE_TARGET_SEC}s", flush=True)
    while datetime.now(timezone.utc) < HARD_STOP:
        t0 = time.time()
        cycle += 1
        rows: list[dict] = []
        try:
            events = {e["event_id"]: e for e in client.get_sport_events(NFL_TOURNAMENT)}
            for eid, game in EVENTS.items():
                e = events.get(eid)
                if e and ev_status.get(eid) != e.get("status"):
                    ev_status[eid] = e.get("status")
                    rows.append({
                        "venue": "prophetx", "kind": "event_status", "ts_utc": now_iso(),
                        "poll_interval_sec": CYCLE_TARGET_SEC, "cycle": cycle,
                        "game": game, "event_id": eid, "status": e.get("status"),
                        "scheduled": e.get("scheduled"),
                        "live_disabled": e.get("live_disabled"),
                        "updated_at": e.get("updated_at"),
                    })
                markets = client.get_markets(eid)
                changed = 0
                for m in markets:
                    for u in units_of(m):
                        if not keep_unit(m, u):
                            continue
                        cu = compact_unit(m, u)
                        key = f"{eid}:{cu['market_id']}:{cu['unit_name']}"
                        h = hashlib.md5(json.dumps(cu["outcomes"], sort_keys=True).encode()).hexdigest()
                        if seen.get(key) == h:
                            continue
                        seen[key] = h
                        changed += 1
                        rows.append({
                            "venue": "prophetx", "kind": "ladder", "ts_utc": now_iso(),
                            "poll_interval_sec": CYCLE_TARGET_SEC, "cycle": cycle,
                            "game": game, "event_id": eid, **cu,
                        })
                rows.append({
                    "venue": "prophetx", "kind": "heartbeat", "ts_utc": now_iso(),
                    "poll_interval_sec": CYCLE_TARGET_SEC, "cycle": cycle,
                    "game": game, "event_id": eid,
                    "event_status": ev_status.get(eid), "markets_seen": len(markets),
                    "ladders_changed": changed, "ladders_tracked": len(seen),
                })
            append(rows)
            print(f"[{now_iso()}] cycle {cycle}: {len(rows)} rows, {time.time()-t0:.1f}s", flush=True)
        except Exception as e:
            print(f"[{now_iso()}] ERROR cycle {cycle}: {type(e).__name__}: {e}", flush=True)
        time.sleep(max(1.0, CYCLE_TARGET_SEC - (time.time() - t0)))
    print(f"[{now_iso()}] prophetx recorder hard stop reached", flush=True)


if __name__ == "__main__":
    main()
