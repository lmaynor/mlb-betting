"""Gating analysis: for every traded combo in the banked pull, which leg families
block evaluation under the harness's own store + 120-min snapshot age?
Mirrors scripts/kalshi_rfq_taker_replay.py store construction exactly."""
import json, sys, time
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rfq-taker")
sys.path.insert(0, "/home/hatch/workspace/beezy/rfq-fullbank-run")
from datetime import datetime, timedelta, timezone
from collections import Counter, defaultdict
from ev.kalshi_rfq_replay import (CompositeStore, SnapshotStore, fetch_cycle_frames,
    load_combos, raw_game_line_snapshots, raw_prop_snapshots, store_from_game_lines, store_from_raw, epoch)
from ev.kalshi_rfq_taker_replay import settled_to_fixture
from families import family_of, COVERED_FAMILIES

CACHE = "/home/hatch/workspace/beezy/rfq-fullbank-run/cache"
MAX_AGE = 120.0 * 60.0

combos, _ = load_combos("/home/hatch/workspace/argon-evidence/combos_full.jsonl")
fixtures = [settled_to_fixture(c) for c in combos]
days = sorted({(datetime.fromtimestamp(f["ts"], timezone.utc).date() + timedelta(days=k)).isoformat()
               for f in fixtures if f.get("ts") for k in (-1, 0)})
print(f"days for stores: {days[0]}..{days[-1]} ({len(days)})", flush=True)

stores = [SnapshotStore.from_cycle_frames(fetch_cycle_frames(days))]
for sport in ("nfl", "nba", "nhl"):
    snaps = raw_prop_snapshots(sport, days, cache_dir=CACHE)
    print(f"raw {sport}: {len(snaps)} snapshots", flush=True)
    stores.append(store_from_raw(sport, snaps))
    if sport in ("nba", "nhl"):
        gl = raw_game_line_snapshots(sport, days, cache_dir=CACHE)
        print(f"game lines {sport}: {len(gl)} snapshots", flush=True)
        stores.append(store_from_game_lines(sport, gl))
store = CompositeStore(stores)
print(f"store snapshots: {len(store)} | tickers banked: {len(store.tickers)}", flush=True)

def classify(c):
    legs = c["legs"]
    if not store.may_price(legs):
        return ("no_banked_leg", None)
    t = epoch(c["created_time"])
    book = store.book_at(t, MAX_AGE)
    if book is None:
        return ("no_snapshot_120m", None)
    unpriced = set()
    for tk, side in legs:
        try:
            fv = book.get(tk, t)
        except Exception:
            fv = None
        if fv is None:
            f = family_of(tk.split("-")[0])
            unpriced.add(f if f not in COVERED_FAMILIES else "covered_miss")
    if not unpriced:
        return ("evaluable", None)
    if len(unpriced) == 1:
        return ("solely", next(iter(unpriced)))
    return ("combination", frozenset(unpriced))

agg_all = Counter()
agg_24 = Counter()
solely = Counter()
combo_with = Counter()       # family appears in a combination block
marginal = Counter()         # = solely counts per family (unlock if covered)
t0 = time.time()
for i, c in enumerate(combos):
    cat, detail = classify(c)
    small = 2 <= len(c["legs"]) <= 4
    if cat in ("no_banked_leg", "no_snapshot_120m", "evaluable"):
        agg_all[cat] += 1
        if small: agg_24[cat] += 1
    elif cat == "solely":
        agg_all["blocked_solely"] += 1
        solely[detail] += 1
        marginal[detail] += 1
        if small: agg_24["blocked_solely"] += 1
    else:
        agg_all["blocked_combination"] += 1
        if small: agg_24["blocked_combination"] += 1
        for f in detail: combo_with[f] += 1
    if (i + 1) % 25000 == 0:
        print(f"{i+1}/{len(combos)} elapsed {time.time()-t0:.0f}s", flush=True)

out = {
    "n_combos": len(combos),
    "agg_all": dict(agg_all),
    "agg_2_4_legs": dict(agg_24),
    "solely_by_family": dict(solely.most_common()),
    "in_combination_by_family": dict(combo_with.most_common()),
    "marginal_unlock_ranked": marginal.most_common(),
    "elapsed_sec": round(time.time() - t0, 1),
}
print(json.dumps(out, indent=2))
with open("/home/hatch/workspace/beezy/rfq-fullbank-run/gating_results.json", "w") as f:
    json.dump(out, f, indent=2)
