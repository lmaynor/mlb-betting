import json, sys
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rfq-taker")
sys.path.insert(0, "/home/hatch/workspace/beezy/rfq-fullbank-run")
from ev.kalshi_rfq_replay import load_combos
from families import family_of, market_type, COVERED_FAMILIES
from collections import Counter, defaultdict

combos, _ = load_combos("/home/hatch/workspace/argon-evidence/combos_full.jsonl")
with open("/home/hatch/workspace/beezy/rfq-fullbank-run/leg_results_derived.json") as f:
    derived = json.load(f)
import pickle
with open("/home/hatch/workspace/argon-evidence/all_leg_results.pkl","rb") as f:
    pkl = pickle.load(f)
# validate propagation against pkl on overlap
both = [(tk, derived[tk], pkl[tk]) for tk in derived if tk in pkl]
agree = sum(1 for _,a,b in both if a==b)
print(f"propagation vs Nov-10 pkl: overlap={len(both)} agree={agree} ({agree/len(both):.4f})")

# occurrence-level + market-level stats per (family, market_type)
occ = defaultdict(Counter)     # (fam,mt) -> hits, n_resolved, n_all
mkt = defaultdict(Counter)     # (fam,mt) -> yes, n_resolved_markets
seen_mkt = defaultdict(set)
for c in combos:
    for tk, side in c["legs"]:
        s = tk.split("-")[0]
        key = (family_of(s), market_type(s))
        occ[key]["n_all"] += 1
        r = derived.get(tk)
        if r is not None:
            occ[key]["n_res"] += 1
            if (r == 1) == (side == "yes"):
                occ[key]["hits"] += 1
        if tk not in seen_mkt[key]:
            seen_mkt[key].add(tk)
            if r is not None:
                mkt[key]["n_res"] += 1
                if r == 1: mkt[key]["yes"] += 1
            mkt[key]["n_all"] += 1

print(f"\n{'family':16s} {'mkt_type':11s} {'occ_n':>7s} {'occ_res%':>8s} {'side_hit%':>9s} {'mkt_n':>6s} {'mkt_res':>7s} {'YES%':>6s}")
for key in sorted(occ, key=lambda k: -occ[k]["n_all"]):
    fam, mt = key
    o, m = occ[key], mkt[key]
    if fam in COVERED_FAMILIES: continue
    print(f"{fam:16s} {mt:11s} {o['n_all']:7d} {o['n_res']/max(o['n_all'],1):8.1%} {o['hits']/max(o['n_res'],1):9.3f} {m['n_all']:6d} {m['n_res']:7d} {m['yes']/max(m['n_res'],1):6.3f}")
