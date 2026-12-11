"""Derive per-leg market results from combos_full.jsonl by constraint propagation.
YES combo => every leg's side hit. NO combo => >=1 leg missed; when all but one leg
of a NO combo are known-hit, the last leg missed. Iterate to fixpoint.
Writes leg_results_derived.json {ticker: 1 if YES side won else 0} + coverage stats."""
import json, sys
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rfq-taker")
from ev.kalshi_rfq_replay import load_combos
from collections import defaultdict

combos, _ = load_combos("/home/hatch/workspace/argon-evidence/combos_full.jsonl")
result = {}   # ticker -> 1 (yes won) / 0 (no won)
# pass 1: yes combos resolve all their legs
for c in combos:
    if c["result"] == "yes":
        for tk, side in c["legs"]:
            result[tk] = 1 if side == "yes" else 0
print(f"after YES pass: {len(result)} tickers resolved")
# index no-combos by ticker for propagation
no_combos = [c for c in combos if c["result"] == "no"]
by_ticker = defaultdict(list)
for i, c in enumerate(no_combos):
    for tk, side in c["legs"]:
        by_ticker[tk].append(i)
changed = True
rounds = 0
while changed:
    changed = False
    rounds += 1
    for c in no_combos:
        unknown = []
        all_others_hit = True
        satisfied = False
        for tk, side in c["legs"]:
            r = result.get(tk)
            if r is None:
                unknown.append((tk, side))
            else:
                hit = (r == 1) == (side == "yes")
                if not hit:
                    satisfied = True
        if satisfied or len(unknown) != 1:
            continue
        tk, side = unknown[0]
        # every other leg hit, combo still NO => this leg missed
        result[tk] = 0 if side == "yes" else 1
        changed = True
    print(f"  round {rounds}: {len(result)} resolved")
print(f"final: {len(result)} / 69745 distinct tickers resolved ({len(result)/69745:.1%})")
with open("/home/hatch/workspace/beezy/rfq-fullbank-run/leg_results_derived.json", "w") as f:
    json.dump(result, f)
