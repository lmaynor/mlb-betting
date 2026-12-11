import pandas as pd, re, unicodedata, os
B = os.path.expanduser('~/workspace/beezy/nhl-shifts')
def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii','ignore').decode()
    return re.sub(r'[^a-z ]', '', s.lower()).strip()
allx = pd.read_parquet(f'{B}/shifts_all.parquet')
gb = pd.read_csv('/home/hatch/workspace/beezy/modeling-build1-cache/NHL/goalie_boxscores_master.csv', usecols=['game_id','player_id','name','team_abbr'])
sb = pd.read_csv('/home/hatch/workspace/beezy/modeling-build1-cache/NHL/skater_boxscores_master.csv', usecols=['game_id','player_id','name','team_abbr'])
ros = pd.concat([gb, sb]).drop_duplicates(['game_id','player_id'])
ros['last'] = ros.name.map(lambda s: norm(s).split()[-1]); ros['fi'] = ros.name.map(lambda s: norm(s)[0])
miss = allx[allx.player_id.isna() & (allx.source=='html')]
fixed = 0
for (gid, pname), idx in miss.groupby(['game_id','player_name']).groups.items():
    parts = norm(pname).split(); last, fi = parts[-1], parts[0][0]
    cand = ros[(ros.game_id==gid) & (ros['last']==last) & (ros['fi']==fi)]
    if len(cand) == 1:
        allx.loc[idx, 'player_id'] = cand.player_id.iloc[0]; allx.loc[idx, 'team_abbr'] = cand.team_abbr.iloc[0]; fixed += 1
    else:
        print('still unresolved:', gid, pname, 'candidates:', len(cand))
print('fixed player-games:', fixed, '| remaining unresolved rows:', allx.player_id.isna().sum())
allx.to_parquet(f'{B}/shifts_all.parquet', index=False)
allx.to_csv(f'{B}/shifts_all.csv.gz', index=False, compression='gzip')
