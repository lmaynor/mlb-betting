"""Leg-level outcome audit over the full pull using the maker replay's own
audit_legs (HIT_exact / HIT_curve / NO_SNAPSHOT / STARTED / MISS_*) per series."""
import json, sys, time
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rfq-taker")
sys.path.insert(0, "/home/hatch/workspace/beezy/rfq-fullbank-run")
from datetime import datetime, timedelta, timezone
from ev.kalshi_rfq_replay import (CompositeStore, SnapshotStore, fetch_cycle_frames,
    load_combos, raw_game_line_snapshots, raw_prop_snapshots, store_from_game_lines,
    store_from_raw, audit_legs)
from ev.kalshi_rfq_taker_replay import settled_to_fixture

CACHE = "/home/hatch/workspace/beezy/rfq-fullbank-run/cache"
combos, _ = load_combos("/home/hatch/workspace/argon-evidence/combos_full.jsonl")
fixtures = [settled_to_fixture(c) for c in combos]
days = sorted({(datetime.fromtimestamp(f["ts"], timezone.utc).date() + timedelta(days=k)).isoformat()
               for f in fixtures if f.get("ts") for k in (-1, 0)})
stores = [SnapshotStore.from_cycle_frames(fetch_cycle_frames(days))]
for sport in ("nfl", "nba", "nhl"):
    snaps = raw_prop_snapshots(sport, days, cache_dir=CACHE)
    stores.append(store_from_raw(sport, snaps))
    if sport in ("nba", "nhl"):
        gl = raw_game_line_snapshots(sport, days, cache_dir=CACHE)
        stores.append(store_from_game_lines(sport, gl))
store = CompositeStore(stores)
print(f"store snapshots: {len(store)}", flush=True)
t0 = time.time()
out = audit_legs(combos, store, 7200.0)
print(f"audit_legs done in {time.time()-t0:.0f}s", flush=True)
with open("/home/hatch/workspace/beezy/rfq-fullbank-run/leg_audit_results.json", "w") as f:
    json.dump(out, f, indent=2)
for fam in sorted(out, key=lambda k: -sum(out[k].values())):
    print(fam, out[fam])
