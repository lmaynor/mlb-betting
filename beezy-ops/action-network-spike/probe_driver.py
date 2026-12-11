import json, time, random, urllib.request, urllib.error, os

UA = 'Beezy Research (beezy.fyi; research@beezy.fyi)'
API = 'https://api.actionnetwork.com/web/v2/scoreboard/nba/markets'
BOOKS = '15,30,68,69,75,123'
LOG = []

def fetch(name, url, save=True):
    req = urllib.request.Request(url, headers={
        'User-Agent': UA,
        'Origin': 'https://www.actionnetwork.com',
        'Referer': 'https://www.actionnetwork.com/'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read(); status = r.status
    except urllib.error.HTTPError as e:
        body = e.read(); status = e.code
    except Exception as e:
        LOG.append({'name': name, 'status': 'ERR', 'error': str(e)})
        print(f'{name}: ERROR {e}')
        time.sleep(1.1 + random.random()*0.4)
        return None
    rec = {'name': name, 'status': status, 'bytes': len(body)}
    data = None
    if status == 200:
        try: data = json.loads(body)
        except Exception: pass
    if data is not None:
        rows = 0; types = set(); books = set()
        for bid, bd in (data.get('markets') or {}).items():
            books.add(bid)
            for period, typed in bd.items():
                for t, rs in typed.items():
                    types.add(t); rows += len(rs)
        rec.update({'games': len(data.get('games') or []), 'rows': rows,
                    'books': sorted(books), 'types': sorted(types),
                    'game_statuses': sorted({g.get('status') for g in data.get('games') or []})})
        if save:
            with open(f'samples/{name}.json', 'wb') as f: f.write(body)
    LOG.append(rec)
    print(f"{name}: status={status} bytes={len(body)} games={rec.get('games')} rows={rec.get('rows')} books={rec.get('books')}")
    time.sleep(1.1 + random.random()*0.4)
    return data

MS = {2:1243, 3:735, 4:736, 5:737, 6:738, 7:739, 8:740, 10:741, 12:742, 13:743, 14:744, 15:745, 16:746, 17:1138, 18:1273, 20:1242}
def ms_type(n): return f'core_bet_type_202_{MS[n]}_player_rebounds_milestones_{n}_or_more'

# A. multi-type single call: all 16 rebound milestone types, today
alltypes = ','.join(ms_type(n) for n in MS)
fetch('api_altreb_all_ms_20261116', f'{API}?bookIds={BOOKS}&customPickTypes={alltypes}&date=20261116')

# B. date-depth ladder: alt-reb milestone 10+ and assists main
for d in ['20261113','20261101','20261022','20260412','20260115','20250115']:
    fetch(f'api_altreb_ms10_{d}', f'{API}?bookIds={BOOKS}&customPickTypes={ms_type(10)}&date={d}')
for d in ['20261113','20261101','20261022','20260412','20260115','20250115']:
    fetch(f'api_assists_{d}', f'{API}?bookIds={BOOKS}&customPickTypes=core_bet_type_26_assists&date={d}')

# C. rebounds main for the validation-diff date (most recent completed)
fetch('api_rebounds_20261114', f'{API}?bookIds={BOOKS}&customPickTypes=core_bet_type_23_rebounds&date=20261114')

with open('probe_log.json','w') as f: json.dump(LOG, f, indent=1)
print('log entries:', len(LOG))
