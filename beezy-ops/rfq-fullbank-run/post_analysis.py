import json, sys
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rfq-taker")
sys.path.insert(0, "/home/hatch/workspace/beezy/rfq-fullbank-run")
from families import family_of
from collections import Counter, defaultdict
from mlb.execution.kalshi.fees import taker_fee

recs = [json.loads(l) for l in open("/home/hatch/workspace/beezy/rfq-fullbank-run/evaluable_records.jsonl")]
combos = {}
for l in open("/home/hatch/workspace/beezy/rfq-fullbank-run/evaluable_combos.jsonl"):
    c = json.loads(l)
    combos[c["ticker"]] = c
print("records:", len(recs))
print("status counts:", Counter(r.get("status") for r in recs))
ev = [r for r in recs if r.get("status") == "OK"]
fires = [r for r in ev if r["fires"]]
adm = [r for r in fires if r.get("admitted")]
print(f"evaluated {len(ev)} | fires {len(fires)} | admitted {len(adm)}")
# ROI on admitted graded fires: pnl / (ask_no + fee per contract)
tot_pnl = sum(r["pnl_per_contract"] for r in adm)
tot_coll = sum(r["ask_no"] + taker_fee(r["ask_no"], 100, 1.0)/100.0 for r in adm)
print(f"admitted graded: n={len(adm)} sum_pnl/contract={tot_pnl:.2f} sum_collateral/contract={tot_coll:.2f} aggregate ROI={tot_pnl/tot_coll:.3f}")
print(f"mean ask_no admitted: {sum(r['ask_no'] for r in adm)/len(adm):.3f} | mean bid_yes: {sum(r['bid_yes'] for r in adm)/len(adm):.3f}")
print(f"fires not admitted (caps): {len(fires)-len(adm)}")
print(f"admitted wins (yes_won False = NO take won): {sum(1 for r in adm if r['yes_won'] is False)}/{len(adm)}")
# ex-ante vs realized
print(f"mean scanner roi_no_taker on admitted: {sum(r['roi_no_taker'] for r in adm)/len(adm):.3f}")
# fires by day and family
by_day = Counter(r.get("day") for r in adm)
print("admitted by close day:", dict(sorted(by_day.items())))
fam_touch = Counter()
for r in adm:
    fams = {family_of(tk.split('-')[0]) for tk, _ in combos[r["combo_id"]]["legs"]}
    for f in fams: fam_touch[f] += 1
print("admitted fires touching family:", dict(fam_touch.most_common()))
# clustering: distinct games among admitted fires' legs
games = Counter()
players = Counter()
for r in adm:
    for tk, _ in combos[r["combo_id"]]["legs"]:
        parts = tk.split("-")
        games[parts[1] if len(parts) > 1 else tk] += 1
print(f"distinct game-events across admitted legs: {len(games)}; top: {games.most_common(5)}")
# pnl concentration
pnl_by_day = defaultdict(float)
for r in adm: pnl_by_day[r.get("day")] += r["pnl_per_contract"]
top_day = max(pnl_by_day, key=pnl_by_day.get)
print(f"pnl by day: {dict(sorted(pnl_by_day.items()))}")
print(f"top day {top_day} share of total pnl: {pnl_by_day[top_day]/tot_pnl:.1%}")
# all fires (incl not admitted) graded hypothetically: pnl exists only for fires; run_candidates grades only admitted? check
fires_with_pnl = [r for r in fires if r.get("pnl_per_contract") is not None]
print(f"fires with pnl recorded: {len(fires_with_pnl)} (admitted {len(adm)})")
if len(fires_with_pnl) > len(adm):
    tp = sum(r["pnl_per_contract"] for r in fires_with_pnl)
    tc = sum(r["ask_no"] + taker_fee(r["ask_no"], 100, 1.0)/100.0 for r in fires_with_pnl)
    print(f"ALL fires hypothetical: n={len(fires_with_pnl)} mean pnl={tp/len(fires_with_pnl):.4f} agg ROI={tp/tc:.3f}")
