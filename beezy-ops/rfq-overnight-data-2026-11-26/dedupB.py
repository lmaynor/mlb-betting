import json, glob, collections
files = sorted(glob.glob('/home/hatch/workspace/beezy/rfq-overnight-data-2026-11-26/tape/*.jsonl'))
rfqs = []
for fn in files:
    for line in open(fn):
        r = json.loads(line)
        if r.get('kind') == 'rfq':
            rfqs.append(r)
rfqs.sort(key=lambda r: r['ts'])
first = {}
dupB_adm = dupB_prim = 0
for r in rfqs:
    key = (r.get('creator_id'), r.get('combo_id'))
    is_dup = key in first
    first.setdefault(key, r)
    if is_dup and r.get('is_fire') and r.get('in_denominator'):
        dupB_adm += 1
        nu = (r.get('notes') or {}).get('n_unpriced') or 0
        if nu <= 3: dupB_prim += 1
print('variant B (any earlier record from same creator+combo) dup copies among admitted fires, full snapshot:', dupB_adm)
print('variant B dup copies among primary (<=3 unpriced):', dupB_prim)

# sample tickers for API checks
fire_tickers = []
wed_tickers = []
for r in rfqs:
    for leg in r.get('legs') or []:
        if r.get('is_fire') and len(fire_tickers) < 3 and leg.get('ticker'):
            fire_tickers.append(leg['ticker'])
    for s in (r.get('notes') or {}).get('legs_status') or []:
        t = s.get('ticker') or ''
        if '25NOV25' in t and len(wed_tickers) < 40:
            wed_tickers.append(t)
print('FIRE_TICKERS', json.dumps(fire_tickers))
print('WED_TICKERS', json.dumps(wed_tickers[:12]))
