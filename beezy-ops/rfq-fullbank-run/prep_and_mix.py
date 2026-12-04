import json, sys
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rfq-taker")
sys.path.insert(0, "/home/hatch/workspace/beezy/rfq-fullbank-run")
from ev.kalshi_rfq_replay import load_combos
from families import family_of, COVERED, COVERED_FAMILIES
from collections import Counter, defaultdict

combos, windows = load_combos("/home/hatch/workspace/argon-evidence/combos_full.jsonl")
total_legs = sum(len(c["legs"]) for c in combos)

fam_legs, fam_combos = Counter(), Counter()
unclassified = Counter()
eval_combos = []
eval_by_day = Counter()
for c in combos:
    fams = set()
    for tk, side in c["legs"]:
        s = tk.split("-")[0]
        f = family_of(s)
        if f == "unclassified": unclassified[s] += 1
        fam_legs[f] += 1
        fams.add(f)
    for f in fams: fam_combos[f] += 1
    legs = c["legs"]
    if 2 <= len(legs) <= 4 and all(tk.split("-")[0] in COVERED for tk, _ in legs):
        eval_combos.append(c)
        eval_by_day[c["close_time"][:10]] += 1

print(f"total traded combos {len(combos)}, total leg occurrences {total_legs}")
print(f"unclassified series: {dict(unclassified) if unclassified else 'NONE'}")
print(f"\n{'family':16s} {'legs':>8s} {'leg%':>6s} {'combos':>8s} {'combo%':>7s}")
for f, n in fam_legs.most_common():
    print(f"{f:16s} {n:8d} {n/total_legs:6.1%} {fam_combos[f]:8d} {fam_combos[f]/len(combos):7.1%}")
cov_legs = sum(n for f, n in fam_legs.items() if f in COVERED_FAMILIES)
print(f"\ncovered-family leg share: {cov_legs/total_legs:.1%}")
print(f"evaluable population (2-4 legs, all covered): {len(eval_combos)}")
print("evaluable by close day:", dict(sorted(eval_by_day.items())))
with open("/home/hatch/workspace/beezy/rfq-fullbank-run/evaluable_combos.jsonl", "w") as f:
    for c in eval_combos:
        f.write(json.dumps(c) + "\n")
print("wrote evaluable_combos.jsonl")
