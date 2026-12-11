import json, glob, collections
from datetime import datetime, timezone

files = sorted(glob.glob('/home/hatch/workspace/beezy/rfq-overnight-data-2026-11-26/tape/*.jsonl'))
rfqs = []
for fn in files:
    for line in open(fn):
        line = line.strip()
        if line:
            r = json.loads(line)
            if r.get('kind') == 'rfq':
                rfqs.append(r)
rfqs.sort(key=lambda r: r['ts'])
T = datetime(2026, 11, 26, 5, 29, 16, tzinfo=timezone.utc).timestamp()
sub = [r for r in rfqs if r['ts'] <= T]
adm = [r for r in sub if r.get('is_fire') and r.get('in_denominator')]
print('interim subset admitted:', len(adm))

def nu_notes(r): return (r.get('notes') or {}).get('n_unpriced')
def nu_status_nonOK(r): return sum(1 for s in (r.get('notes') or {}).get('legs_status', []) if s.get('status') != 'OK')
def nu_unmapped(r): return sum(1 for s in (r.get('notes') or {}).get('legs_status', []) if s.get('status') == 'REJ_UNMAPPED_TICKER')
def nu_legs(r): return r['n_legs'] - len(r.get('legs') or [])
def nu_status_unpricedish(r):
    bad = {'REJ_UNMAPPED_TICKER', 'REJ_LOW_BOOKS', 'REJ_HIGH_DISPERSION', 'REJ_STALE_CONSENSUS'}
    return sum(1 for s in (r.get('notes') or {}).get('legs_status', []) if s.get('status') in bad)

for name, f in [('notes.n_unpriced', nu_notes), ('status!=OK', nu_status_nonOK), ('unmapped only', nu_unmapped),
                ('n_legs-len(legs)', nu_legs), ('unpricedish set', nu_status_unpricedish)]:
    dist = collections.Counter()
    missing = 0
    for r in adm:
        v = f(r)
        if v is None: missing += 1; v = -1
        dist['A' if v == 0 else 'B' if v <= 3 else 'OC'] += 1
    print(f'{name}: A={dist["A"]} B={dist["B"]} OC={dist["OC"]} missing={missing}  (interim read: A=66 B=49 OC=62)')

# dedup variants on interim subset
first_seen = {}
dup_any_prior = 0
for r in sub:
    key = (r.get('creator_id'), r.get('combo_id'))
    if r.get('is_fire') and r.get('in_denominator') and key in first_seen:
        dup_any_prior += 1
    first_seen.setdefault(key, r)
print('dedup variant B (fire is dup if ANY earlier rfq shares creator+combo):', dup_any_prior, 'copies among interim admitted (census/neon imply 11)')

seen = set(); dup_within = 0
for r in adm:
    key = (r.get('creator_id'), r.get('combo_id'))
    if key in seen: dup_within += 1
    seen.add(key)
print('dedup variant A (within admitted only, creator+combo):', dup_within)

seen = set(); dup_combo = 0
for r in adm:
    if r.get('combo_id') in seen: dup_combo += 1
    seen.add(r.get('combo_id'))
print('dedup variant C (within admitted, combo_id only):', dup_combo)

first_seen = {}
dup_any_prior_combo = 0
for r in sub:
    key = r.get('combo_id')
    if r.get('is_fire') and r.get('in_denominator') and key in first_seen:
        dup_any_prior_combo += 1
    first_seen.setdefault(key, r)
print('dedup variant D (fire is dup if ANY earlier rfq shares combo_id):', dup_any_prior_combo)
