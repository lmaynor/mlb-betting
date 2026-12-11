import json, pickle, sys
from collections import Counter, defaultdict

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rfq-taker")
from ev.kalshi_rfq_replay import load_combos

combos, windows = load_combos("/home/hatch/workspace/argon-evidence/combos_full.jsonl")
print(f"traded combos (load_combos filter): {len(combos)}  window records: {len(windows)}")
print(f"windows truncated: {sum(1 for w in windows if w.get('truncated'))} / {len(windows)}")

series_legs = Counter()          # leg occurrences by series
series_combos = Counter()        # combos containing >=1 leg of series
legcount = Counter()
closeday = Counter()
createday = Counter()
all_series = set()
for c in combos:
    legs = c["legs"]
    legcount[len(legs)] += 1
    closeday[c["close_time"][:10]] += 1
    createday[c["created_time"][:10]] += 1
    seen = set()
    for tk, side in legs:
        s = tk.split("-")[0]
        all_series.add(s)
        series_legs[s] += 1
        if s not in seen:
            series_combos[s] += 1
            seen.add(s)

print("\nleg-count distribution:", dict(sorted(legcount.items())))
print("\nclose days:", dict(sorted(closeday.items())))
print("\ncreate days:", dict(sorted(createday.items())))
print(f"\ndistinct series: {len(all_series)}")
print("\nseries by leg occurrences (top 60):")
for s, n in series_legs.most_common(60):
    print(f"  {s:24s} legs={n:7d} combos={series_combos[s]:7d}")
