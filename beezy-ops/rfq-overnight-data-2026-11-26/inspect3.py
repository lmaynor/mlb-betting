import json, glob

files = sorted(glob.glob('/home/hatch/workspace/beezy/rfq-overnight-data-2026-11-26/tape/*.jsonl'))
shown = 0
for fn in files:
    for line in open(fn):
        r = json.loads(line)
        if r.get('kind') == 'rfq' and r.get('reason') == 'REJ_COMBO_LEG_UNVALIDATED' and not r.get('preview_10'):
            legs = (r.get('rfq') or {}).get('mve_selected_legs') or []
            sportsish = any(str(s.get('market_ticker','')).startswith('KXNBA') for s in legs)
            if sportsish and shown < 2:
                print(json.dumps(r['rfq'], indent=1)[:2000])
                print('notes:', json.dumps(r.get('notes'))[:800])
                print('======')
                shown += 1
    if shown >= 2:
        break
