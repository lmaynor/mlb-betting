import json, time, random, urllib.request, urllib.error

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
        print(f'{name}: ERROR {e}'); time.sleep(1.2); return None
    rec = {'name': name, 'status': status, 'bytes': len(body)}
    data = None
    if status == 200 and body[:1] in (b'{', b'['):
        try: data = json.loads(body)
        except Exception: pass
    if isinstance(data, dict) and 'markets' in data:
        rows = 0; types = set(); alt = 0
        for bid, bd in (data.get('markets') or {}).items():
            for period, typed in bd.items():
                for t, rs in typed.items():
                    types.add(t); rows += len(rs)
                    alt += sum(1 for r in rs if r.get('is_alt_market'))
        rec.update({'games': len(data.get('games') or []), 'rows': rows,
                    'types': sorted(types), 'alt_flag_rows': alt})
        if save:
            with open(f'samples/{name}.json', 'wb') as f: f.write(body)
    elif status == 200:
        rec['note'] = 'non-markets JSON or HTML'
        if save:
            with open(f'samples/{name}.bin', 'wb') as f: f.write(body)
    else:
        rec['body_head'] = body[:200].decode('utf-8', 'replace')
    LOG.append(rec)
    print(f"{name}: status={status} bytes={len(body)} games={rec.get('games')} rows={rec.get('rows')} types={len(rec.get('types') or [])} alt={rec.get('alt_flag_rows')}")
    time.sleep(1.1 + random.random()*0.4)
    return data

REB = 'core_bet_type_23_rebounds'
MS10 = 'core_bet_type_202_741_player_rebounds_milestones_10_or_more'
fetch('api_rebounds_20261115', f'{API}?bookIds={BOOKS}&customPickTypes={REB}&date=20261115')
fetch('api_rebounds_20250115', f'{API}?bookIds={BOOKS}&customPickTypes={REB}&date=20250115')
fetch('api_alltypes_20261115', f'{API}?bookIds={BOOKS}&date=20261115')
fetch('api_mixed_reb_ms10_20261115', f'{API}?bookIds={BOOKS}&customPickTypes={REB},{MS10}&date=20261115')
fetch('api_rebounds_game295432_20261114', f'{API}?bookIds={BOOKS}&customPickTypes={REB}&date=20261114&gameId=295432')
fetch('gamepage_295432', 'https://www.actionnetwork.com/nba-game/denver-nuggets-vs-new-orleans-pelicans/295432', save=True)

with open('probe_log2.json','w') as f: json.dump(LOG, f, indent=1)
print('done', len(LOG))
