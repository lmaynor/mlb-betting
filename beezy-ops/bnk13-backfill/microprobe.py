"""BNK-13 backfill micro-probes #2: resolve the open inventory questions."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-fixes")
from mlb_core.odds import bettingpros as bp  # noqa: E402

HERE = Path(__file__).resolve().parent
inv = json.loads((HERE / "inventory.json").read_text())
by_slug = {(s, m["slug"]): m for s, ms in inv["catalog"].items() for m in ms}

sess = bp.make_session()
sess.headers["User-Agent"] = "Beezy Research (beezy.fyi; research@beezy.fyi)"


def get(path, params):
    time.sleep(1.0)
    return bp.api_get(sess, path, params)


def probe(sport, slug, ds):
    m = by_slug.get((sport, slug))
    if not m:
        print(f"{sport}/{slug} {ds}: NOT IN CATALOG")
        return
    data = get("events", {"sport": sport, "date": ds})
    events = [e["id"] for e in (data.get("events") or []) if e.get("id") is not None]
    if not events:
        print(f"{sport}/{slug} {ds}: events=0")
        return
    data = get("offers", {"sport": sport, "market_id": m["id"],
                          "event_id": ":".join(str(e) for e in events),
                          "location": "ALL", "limit": 10, "page": 1})
    offers = data.get("offers") or []
    pages = (data.get("_pagination") or {}).get("total_pages")
    print(f"{sport}/{slug} {ds}: events={len(events)} offers_p1={len(offers)} pages={pages}")


# raw event home/visitor shape
data = get("events", {"sport": "NBA", "date": "2026-11-17"})
for e in (data.get("events") or [])[:3]:
    print("NBA event:", json.dumps({k: e.get(k) for k in ("id", "home", "visitor", "scheduled")}))
data = get("events", {"sport": "NHL", "date": "2026-11-17"})
for e in (data.get("events") or [])[:3]:
    print("NHL event:", json.dumps({k: e.get(k) for k in ("id", "home", "visitor", "scheduled")}))

probe("NCAAF", "passing-yards", "2026-11-14")
probe("NCAAF", "rushing-yards", "2026-11-14")
probe("NCAAF", "passing-yards", "2025-11-29")
probe("NFL", "first-to-10-points", "2026-11-08")
probe("NFL", "first-score", "2026-11-15")
probe("NHL", "team-total-goals", "2022-11-02")
probe("NHL", "team-total-goals", "2024-11-01")
probe("NBA", "first-basket", "2025-01-15")
probe("WNBA", "assists", "2024-05-14")
print("microprobe done")
