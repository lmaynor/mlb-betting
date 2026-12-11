import json, glob, collections, sys

files = sorted(glob.glob('/home/hatch/workspace/beezy/rfq-overnight-data-2026-11-26/tape/*.jsonl'))
print('chunks:', len(files), files[0].split('/')[-1], files[-1].split('/')[-1])

kinds = collections.Counter()
first_ts = last_ts = None
sample_rfq = None
sample_fire = None
sample_follow = None
n_rfq = 0
for fn in files:
    for line in open(fn):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        k = r.get('kind') or r.get('type') or 'UNKNOWN'
        kinds[k] += 1
        ts = r.get('ts') or r.get('created_ts')
        if ts:
            if first_ts is None or ts < first_ts: first_ts = ts
            if last_ts is None or ts > last_ts: last_ts = ts
        if k == 'rfq':
            n_rfq += 1
            if sample_rfq is None: sample_rfq = r
            if r.get('is_fire') and sample_fire is None: sample_fire = r
        if k == 'followup' and sample_follow is None:
            sample_follow = r

print('kinds:', dict(kinds))
print('window:', first_ts, '->', last_ts)
print()
print('=== sample rfq keys ===')
print(sorted(sample_rfq.keys()))
print()
print('=== sample FIRE keys ===')
print(sorted(sample_fire.keys()))
print()
print(json.dumps(sample_fire, indent=1)[:6000])
