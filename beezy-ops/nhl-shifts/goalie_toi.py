import pandas as pd, numpy as np, os
B = os.path.expanduser('~/workspace/beezy/nhl-shifts')
sh = pd.read_parquet(f'{B}/shifts_all.parquet')
box = pd.read_csv('/tmp/box_goalies.csv')  # cache vintage (Nov 25) goalie boxscores for bank games
# shifts TOI per goalie-game: exclude shootout period 5 (box TOI excludes SO)
g = sh[sh.period < 5].copy()
g['dur'] = g.duration_sec.fillna(g.end_sec - g.start_sec)
toi = g.groupby(['game_id','player_id'], as_index=False).agg(
    shifts_toi_sec=('dur','sum'), n_shifts=('dur','size'),
    last_shift_end_period=('period','max'))
lastend = g.sort_values(['game_id','player_id','period','end_sec']).groupby(['game_id','player_id']).tail(1)[['game_id','player_id','period','end_sec']].rename(columns={'period':'last_period','end_sec':'last_end_sec'})
toi = toi.merge(lastend, on=['game_id','player_id'], how='left')
m = box.merge(toi, on=['game_id','player_id'], how='left')
m['diff_sec'] = m.shifts_toi_sec - m.toi_sec
m['abs_diff_sec'] = m.diff_sec.abs()
m['flag_gt30'] = m.abs_diff_sec > 30
m['has_shift_data'] = m.shifts_toi_sec.notna()
cols = ['game_id','date','team_abbr','is_home','player_id','name','starter','played','toi_sec','shifts_toi_sec','n_shifts','diff_sec','abs_diff_sec','flag_gt30','has_shift_data','last_period','last_end_sec','shots_against','saves']
m[cols].to_csv(f'{B}/goalie_toi_summary.csv', index=False)
st = m[m.starter]
print('goalie-game rows:', len(m), '| with shift data:', m.has_shift_data.sum())
print('starters:', len(st), '| starters with shift data:', st.has_shift_data.sum())
cmp = m[m.has_shift_data]
print('agreement (all goalies): exact:', (cmp.abs_diff_sec==0).sum(), '| <=5s:', (cmp.abs_diff_sec<=5).sum(), '| <=30s:', (cmp.abs_diff_sec<=30).sum(), '| >30s:', cmp.flag_gt30.sum(), 'of', len(cmp))
cs = st[st.has_shift_data]
print('agreement (starters): exact:', (cs.abs_diff_sec==0).sum(), '| <=5s:', (cs.abs_diff_sec<=5).sum(), '| <=30s:', (cs.abs_diff_sec<=30).sum(), '| >30s:', cs.flag_gt30.sum(), 'of', len(cs))
print('diff stats:', cmp.diff_sec.describe().to_string())
print(cmp[cmp.flag_gt30][['game_id','date','team_abbr','name','starter','toi_sec','shifts_toi_sec','diff_sec']].head(25).to_string())
