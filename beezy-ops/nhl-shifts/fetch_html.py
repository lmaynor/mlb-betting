import pandas as pd, requests, time, os
UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
OUT = os.path.expanduser('~/workspace/beezy/nhl-shifts/raw_html')
log = pd.read_csv(os.path.expanduser('~/workspace/beezy/nhl-shifts/fetch_log.csv'))
empty = log[log.total == 0].game_id.tolist()
print('fallback games:', len(empty))
res = []
for gid in empty:
    num = str(gid)[4:]  # last 6 digits
    for t in ('TH', 'TV'):
        path = f'{OUT}/{t}{num}.HTM'
        if os.path.exists(path):
            res.append((gid, t, os.path.getsize(path), 'cached')); continue
        try:
            r = requests.get(f'https://www.nhl.com/scores/htmlreports/20262027/{t}{num}.HTM', headers=UA, timeout=30)
            if r.status_code == 200:
                open(path, 'wb').write(r.content)
                res.append((gid, t, len(r.content), 'http200'))
            else:
                res.append((gid, t, None, f'http{r.status_code}'))
        except Exception as e:
            res.append((gid, t, None, f'err:{type(e).__name__}'))
        time.sleep(0.35)
pd.DataFrame(res, columns=['game_id','report','bytes','status']).to_csv(os.path.expanduser('~/workspace/beezy/nhl-shifts/fetch_html_log.csv'), index=False)
print(pd.DataFrame(res)[3].value_counts().to_string() if False else pd.DataFrame(res, columns=['game_id','report','bytes','status']).status.value_counts().to_string())
