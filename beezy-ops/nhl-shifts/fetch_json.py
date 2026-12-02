import pandas as pd, requests, time, json, os
UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
OUT = os.path.expanduser('~/workspace/beezy/nhl-shifts/raw_json')
m = pd.read_csv('/tmp/bank_game_ids.csv')
results = []
for i, row in m.iterrows():
    gid = int(row.game_id)
    path = f'{OUT}/{gid}.json'
    if os.path.exists(path):
        d = json.load(open(path)); results.append((gid, row.game_key, d.get('total'), 'cached')); continue
    try:
        r = requests.get('https://api.nhle.com/stats/rest/en/shiftcharts', params={'cayenneExp': f'gameId={gid}'}, headers=UA, timeout=30)
        if r.status_code == 200:
            d = r.json(); json.dump(d, open(path, 'w'))
            results.append((gid, row.game_key, d.get('total'), f'http{r.status_code}'))
        else:
            results.append((gid, row.game_key, None, f'http{r.status_code}'))
    except Exception as e:
        results.append((gid, row.game_key, None, f'err:{type(e).__name__}'))
    time.sleep(0.35)
res = pd.DataFrame(results, columns=['game_id','game_key','total','status'])
res.to_csv(os.path.expanduser('~/workspace/beezy/nhl-shifts/fetch_log.csv'), index=False)
print(res.status.value_counts().to_string())
print('empty (total=0):', (res.total == 0).sum(), '| missing total:', res.total.isna().sum(), '| with data:', (res.total > 0).sum())
print(res[res.total.isna() | (res.total == 0)].to_string())
