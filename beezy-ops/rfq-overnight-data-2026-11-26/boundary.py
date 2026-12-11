import json, glob, collections
from datetime import datetime, timezone
files = sorted(glob.glob('/home/hatch/workspace/beezy/rfq-overnight-data-2026-11-26/tape/*.jsonl'))
T = datetime(2026, 11, 26, 5, 29, 16, tzinfo=timezone.utc).timestamp()
adm = []
for fn in files:
    for line in open(fn):
        r = json.loads(line)
        if r.get('kind') == 'rfq' and r['ts'] <= T and r.get('is_fire') and r.get('in_denominator'):
            adm.append(r)

def nu(r): return (r.get('notes') or {}).get('n_unpriced') or 0

by3 = [r for r in adm if nu(r) == 3]
print('fires at exactly 3 unpriced:', len(by3))
feat = collections.Counter()
for r in by3:
    legs = r.get('legs') or []
    ls = (r.get('notes') or {}).get('legs_status') or []
    feat['n_legs'] += 0
    if any(l.get('disp') is not None and l.get('disp') > 0.05 for l in legs): feat['any leg disp>0.05'] += 1
    if any(l.get('pooled') for l in legs): feat['any leg pooled'] += 1
    if any(l.get('is_hot_scratch') for l in legs): feat['any leg hot_scratch'] += 1
    if any(l.get('p_model_yes') is None for l in legs): feat['any leg p_model null'] += 1
    if len({l.get('game_key') for l in legs}) < len(legs): feat['has same-game pair'] += 1
    if (r.get('notes') or {}).get('same_game'): feat['notes.same_game'] += 1
    if any(s.get('status') == 'REJ_STALE_CONSENSUS' for s in ls): feat['has STALE_CONSENSUS status'] += 1
    statuses = collections.Counter(s.get('status') for s in ls)
    feat['status entries total'] += len(ls)
    if len(ls) != r['n_legs']: feat['legs_status len != n_legs'] += 1
print(feat)
# distribution of legs_status length vs n_legs over all interim admitted
mism = sum(1 for r in adm if len((r.get('notes') or {}).get('legs_status') or []) != r['n_legs'])
print('fires where len(legs_status) != n_legs:', mism, 'of', len(adm))
# maybe the other lane counted unpriced = n_legs - n_priced where n_priced from notes, but n_legs from raw rfq legs count?
rawlen_mismatch = 0
for r in adm:
    raw = (r.get('rfq') or {}).get('mve_selected_legs') or []
    if len(raw) != r['n_legs']: rawlen_mismatch += 1
print('fires where raw mve_selected_legs len != n_legs:', rawlen_mismatch)
# Check notes k vs n_priced
ks = collections.Counter()
for r in adm:
    n = r.get('notes') or {}
    ks[(n.get('k'), n.get('n_priced'), n.get('n_unpriced'), r['n_legs'])] += 0
rel = collections.Counter()
for r in adm:
    n = r.get('notes') or {}
    rel[('k==n_legs', n.get('k') == r['n_legs'])] += 1
    rel[('k==n_priced', n.get('k') == n.get('n_priced'))] += 1
print(rel)
# one full example at exactly 3
r = by3[0]
print()
print('example n_unpriced=3 fire: n_legs', r['n_legs'], 'notes', json.dumps(r.get('notes'))[:600])
for l in r['legs']:
    print({k: l.get(k) for k in ('ticker', 'disp', 'pooled', 'pricing_source', 'p_leg')})
