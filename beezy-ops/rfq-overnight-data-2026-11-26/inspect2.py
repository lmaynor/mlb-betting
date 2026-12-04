import json, glob, collections

files = sorted(glob.glob('/home/hatch/workspace/beezy/rfq-overnight-data-2026-11-26/tape/*.jsonl'))
rfqs = []
for fn in files:
    for line in open(fn):
        line = line.strip()
        if not line: continue
        r = json.loads(line)
        if r.get('kind') == 'rfq':
            rfqs.append(r)

fires = [r for r in rfqs if r.get('is_fire')]
adm = [r for r in fires if r.get('in_denominator')]
print('rfq total', len(rfqs), 'fires', len(fires), 'admitted', len(adm))
print('bounded values on fires:', collections.Counter(str(r.get('bounded')) for r in fires))
print('bounded values on admitted:', collections.Counter(str(r.get('bounded')) for r in adm))
print('tier values on admitted:', collections.Counter(str(r.get('tier')) for r in adm))
print('family on admitted:', collections.Counter(str(r.get('family')) for r in adm))

# how are unpriced legs represented?
def leg_priced(leg):
    return leg.get('p_leg') is not None or leg.get('p_true_yes') is not None

unpriced_counts = collections.Counter()
ps_values = collections.Counter()
for r in adm:
    n_un = 0
    for leg in r['legs']:
        ps_values[str(leg.get('pricing_source'))] += 1
        if not leg_priced(leg):
            n_un += 1
    unpriced_counts[n_un] += 1
print('unpriced-leg count distribution (admitted fires):', dict(sorted(unpriced_counts.items())))
print('pricing_source values (admitted legs):', dict(ps_values))

# check a bounded fire's legs in detail
bf = next((r for r in adm if r.get('bounded')), None)
if bf:
    print()
    print('=== bounded fire: n_legs', bf['n_legs'], 'bounded', bf['bounded'], 'tier', bf.get('tier'))
    for leg in bf['legs']:
        print({k: leg.get(k) for k in ('series','ticker','pricing_source','p_leg','p_true_yes','age_sec','assumed_leg','settle_key','q_kalshi_bid','q_kalshi_ask')})
    print('notes keys:', list((bf.get('notes') or {}).keys()))
    print('notes:', json.dumps(bf.get('notes'))[:1500])

# non-fire rfq structure: legs representation
nf = next((r for r in rfqs if not r.get('is_fire')), None)
print()
print('=== non-fire sample: reason', nf.get('reason'), 'n_legs', nf.get('n_legs'))
print('legs type:', type(nf.get('legs')), 'len', len(nf.get('legs') or []))
if nf.get('legs'):
    print(json.dumps(nf['legs'][0], indent=1)[:1200])
print('notes:', json.dumps(nf.get('notes'))[:1500])
print('rfq subfield keys:', list((nf.get('rfq') or {}).keys()) if isinstance(nf.get('rfq'), dict) else type(nf.get('rfq')))
