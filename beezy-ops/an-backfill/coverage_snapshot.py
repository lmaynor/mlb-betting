import sys, json
sys.path.insert(0, '/home/hatch/workspace/mlb-betting-bnk11')
import os
os.chdir('/home/hatch/workspace/mlb-betting-bnk11')
from mlb_core import storage
from scripts.bank_action_network import _cache_storage_client
_cache_storage_client(storage)

BOOKS = {'15': 'consensus', '30': 'open', '68': 'draftkings', '69': 'fanduel',
         '75': 'betmgm', '79': 'bet365', '123': 'caesars', '71': 'espnbet', '49': 'fliff'}
out = {}
for lg in ('nba', 'nhl', 'nfl', 'ncaab', 'ncaaf', 'mlb', 'wnba', 'epl', 'mls',
           'laliga', 'bundesliga', 'seriea', 'ligue1', 'ncaaw'):
    prefix = f'Odds/actionnetwork_{lg}/'
    keys = storage.list_keys(prefix)
    pq = [k for k in keys if k.endswith('.parquet')]
    raw = [k for k in keys if k.endswith('.json.gz')]
    shards = {}
    for k in keys:
        if '/checkpoints/' not in k or not k.endswith('.json'):
            continue
        ck = json.loads(storage.read_bytes(k))
        dates = ck.get('dates', {})
        rows = 0; parts = 0; books = {}; markets = set(); empty = 0
        for d, dinfo in dates.items():
            mk = dinfo.get('markets', {})
            if not mk:
                empty += 1
            for m, minfo in mk.items():
                markets.add(m)
                if minfo.get('status') == 'banked':
                    parts += 1
                    rows += minfo.get('rows', 0)
                    for b, n in (minfo.get('books') or {}).items():
                        name = BOOKS.get(str(b), str(b))
                        books[name] = books.get(name, 0) + n
        shards[ck.get('shard')] = {
            'status': ck.get('status'), 'site': ck.get('site'),
            'range': [ck.get('start'), ck.get('end')],
            'dates_recorded': len(dates),
            'date_min': min(dates) if dates else None,
            'date_max': max(dates) if dates else None,
            'empty_dates': empty, 'partitions_from_dates': parts,
            'rows_from_dates': rows, 'books': books,
            'markets': sorted(markets),
            'adjustments': ck.get('adjustments', []),
            'updated_at': ck.get('updated_at'),
        }
    out[lg] = {'parquet_partitions': len(pq), 'raw_partitions': len(raw), 'shards': shards}
with open('/home/hatch/workspace/beezy/an-backfill/coverage_snapshot.json', 'w') as f:
    json.dump(out, f, indent=1)
print('SNAPSHOT DONE')
