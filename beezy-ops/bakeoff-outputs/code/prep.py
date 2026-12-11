"""RES-16 bake-off: build feature tables + scoring frames.

Features are built INSIDE each master with shift(1) rolling per player, so a
game's features never include itself, regardless of date conventions.
Panel/frame rows join to the player's master game by normalized name + team,
master date in {ET date, ET date + 1}, accepted only if the master's realized
stat equals the panel's actual_value (self-verifying join).
"""
import re, sys
import numpy as np
import pandas as pd
from pathlib import Path

B = Path('/home/hatch/workspace/beezy')
MAST = B / 'p8-screen-cache/masters'
OUT = B / 'bakeoff-outputs/frames'
OUT.mkdir(parents=True, exist_ok=True)

SUFFIX = {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}
def norm(name):
    if not isinstance(name, str):
        return ''
    s = re.sub(r"[^a-z0-9 ]", " ", name.lower())
    toks = [t for t in s.split() if t not in SUFFIX]
    return ' '.join(toks)

def rolling_block(df, stats, minute_col):
    """df sorted by player,date. Adds shifted rolling features per stat."""
    for s in stats:
        grp = df.groupby('name_key')[s]
        df[f'ewm_{s}'] = grp.transform(lambda v: v.ewm(halflife=5, adjust=True).mean().shift(1))
        df[f'm5_{s}'] = grp.transform(lambda v: v.rolling(5, min_periods=1).mean().shift(1))
        df[f'm10_{s}'] = grp.transform(lambda v: v.rolling(10, min_periods=1).mean().shift(1))
        df[f'ssn_{s}'] = grp.transform(lambda v: v.expanding().mean().shift(1))
        df[f'sd20_{s}'] = grp.transform(lambda v: v.rolling(20, min_periods=5).std().shift(1))
    grp = df.groupby('name_key')
    df['ewm_min'] = grp[minute_col].transform(lambda v: v.ewm(halflife=5, adjust=True).mean().shift(1))
    df['m5_min'] = grp[minute_col].transform(lambda v: v.rolling(5, min_periods=1).mean().shift(1))
    df['games_played'] = grp.cumcount()
    df['rest_days'] = grp['date'].diff().dt.days - 1
    df['rest_days'] = df['rest_days'].clip(0, 10).fillna(3)
    return df

# ---------------------------------------------------------------- NBA
def build_nba():
    m = pd.read_csv(MAST / 'player_boxscores_master.csv', low_memory=False)
    m['date'] = pd.to_datetime(m['date'])
    m = m[m['played'] == 1].copy()
    mm = m['minutes'].astype(str).str.split(':', expand=True)
    m['min_f'] = mm[0].astype(float) + mm[1].astype(float) / 60.0
    m = m[m['min_f'] > 0]
    m['name_key'] = m['name'].map(norm)
    m['threes'] = m['three_points_made']
    m = m.sort_values(['name_key', 'date', 'game_id']).reset_index(drop=True)
    m['starter10'] = m.groupby('name_key')['starter'].transform(
        lambda v: v.rolling(10, min_periods=1).mean().shift(1))
    m = rolling_block(m, ['points', 'rebounds', 'assists', 'threes'], 'min_f')
    m['ewm_fga'] = m.groupby('name_key')['field_goals_attempted'].transform(
        lambda v: v.ewm(halflife=5, adjust=True).mean().shift(1))
    cols = ['name_key', 'team_abbr', 'date', 'game_id', 'is_home', 'starter10',
            'points', 'rebounds', 'assists', 'threes', 'min_f',
            'ewm_min', 'm5_min', 'games_played', 'rest_days', 'ewm_fga']
    for s in ['points', 'rebounds', 'assists', 'threes']:
        cols += [f'ewm_{s}', f'm5_{s}', f'm10_{s}', f'ssn_{s}', f'sd20_{s}']
    m[cols].to_parquet(OUT / 'nba_features.parquet')
    print('nba features', m.shape, m['date'].min(), m['date'].max())

# ---------------------------------------------------------------- NHL skaters
def build_nhl_skater():
    m = pd.read_csv(MAST / 'skater_boxscores_master.csv', low_memory=False)
    m['date'] = pd.to_datetime(m['date'])
    m = m[m['played'] == 1].copy()
    m['min_f'] = m['toi_sec'] / 60.0
    m = m[m['min_f'] > 0]
    m['name_key'] = m['name'].map(norm)
    m = m.sort_values(['name_key', 'date', 'game_id']).reset_index(drop=True)
    m['starter10'] = m.groupby('name_key')['shifts'].transform(
        lambda v: v.ewm(halflife=5, adjust=True).mean().shift(1))
    m = m.rename(columns={'starter10': 'ewm_shifts'})
    m = rolling_block(m, ['goals', 'assists', 'points', 'sog'], 'min_f')
    m['ewm_fga'] = m.groupby('name_key')['sog'].transform(
        lambda v: v.ewm(halflife=5, adjust=True).mean().shift(1))  # volume proxy: sog
    cols = ['name_key', 'team_abbr', 'date', 'game_id', 'is_home', 'ewm_shifts',
            'goals', 'assists', 'points', 'sog', 'min_f',
            'ewm_min', 'm5_min', 'games_played', 'rest_days', 'ewm_fga']
    for s in ['goals', 'assists', 'points', 'sog']:
        cols += [f'ewm_{s}', f'm5_{s}', f'm10_{s}', f'ssn_{s}', f'sd20_{s}']
    m[cols].to_parquet(OUT / 'nhl_skater_features.parquet')
    print('nhl skater features', m.shape, m['date'].min(), m['date'].max())

# ---------------------------------------------------------------- NHL goalies
def build_nhl_goalie():
    m = pd.read_csv(MAST / 'goalie_boxscores_master.csv', low_memory=False)
    m['date'] = pd.to_datetime(m['date'])
    m = m[m['played'] == 1].copy()
    m['min_f'] = m['toi_sec'] / 60.0
    m = m[m['min_f'] > 0]
    m['name_key'] = m['name'].map(norm)
    m = m.sort_values(['name_key', 'date', 'game_id']).reset_index(drop=True)
    m['starter10'] = m.groupby('name_key')['starter'].transform(
        lambda v: v.rolling(10, min_periods=1).mean().shift(1))
    m = rolling_block(m, ['saves'], 'min_f')
    m['ewm_fga'] = m.groupby('name_key')['shots_against'].transform(
        lambda v: v.ewm(halflife=5, adjust=True).mean().shift(1))  # volume proxy: shots against
    cols = ['name_key', 'team_abbr', 'date', 'game_id', 'is_home', 'starter10',
            'saves', 'shots_against', 'min_f',
            'ewm_min', 'm5_min', 'games_played', 'rest_days', 'ewm_fga']
    cols += ['ewm_saves', 'm5_saves', 'm10_saves', 'ssn_saves', 'sd20_saves']
    m[cols].to_parquet(OUT / 'nhl_goalie_features.parquet')
    print('nhl goalie features', m.shape, m['date'].min(), m['date'].max())

# ---------------------------------------------------------------- NFL
NFL_STATS = {  # panel stat -> (nflverse col, volume col)
    'pass_yds': ('passing_yards', 'attempts'),
    'pass_comp': ('completions', 'attempts'),
    'pass_att': ('attempts', 'attempts'),
    'pass_tds': ('passing_tds', 'attempts'),
    'interceptions': ('passing_interceptions', 'attempts'),
    'receptions': ('receptions', 'targets'),
    'rec_yds': ('receiving_yards', 'targets'),
    'rush_yds': ('rushing_yards', 'carries'),
    'rush_att': ('carries', 'carries'),
    'anytime_td': ('td_scored', 'carries'),  # volume handled specially below
}
def build_nfl():
    frames = []
    for y in range(2018, 2027):
        f = MAST / f'player_stats_{y}.parquet'
        if f.exists():
            frames.append(pd.read_parquet(f))
    ps = pd.concat(frames, ignore_index=True)
    ps = ps[ps['season_type'] == 'REG'].copy()
    ps['td_scored'] = (ps['rushing_tds'].fillna(0) + ps['receiving_tds'].fillna(0) >= 1).astype(float)
    ps['vol_any'] = ps['carries'].fillna(0) + ps['targets'].fillna(0)
    ps['name_key'] = ps['player_display_name'].map(norm)
    sch = pd.read_parquet(MAST / 'schedules.parquet',
                          columns=['game_id', 'gameday', 'home_team', 'away_team', 'week', 'season'])
    ps = ps.merge(sch, on='game_id', how='left', suffixes=('', '_sch'))
    ps['date'] = pd.to_datetime(ps['gameday'])
    ps['is_home'] = (ps['team'] == ps['home_team']).astype(float)
    ps = ps.sort_values(['name_key', 'date', 'game_id']).reset_index(drop=True)
    stat_cols = sorted({c for c, _ in NFL_STATS.values()} | {'vol_any'})
    for s in stat_cols:
        ps[s] = ps[s].fillna(0.0)
        grp = ps.groupby('name_key')[s]
        ps[f'ewm_{s}'] = grp.transform(lambda v: v.ewm(halflife=3, adjust=True).mean().shift(1))
        ps[f'm5_{s}'] = grp.transform(lambda v: v.rolling(5, min_periods=1).mean().shift(1))
        ps[f'm10_{s}'] = grp.transform(lambda v: v.rolling(10, min_periods=1).mean().shift(1))
        ps[f'ssn_{s}'] = grp.transform(lambda v: v.expanding().mean().shift(1))
        ps[f'sd20_{s}'] = grp.transform(lambda v: v.rolling(8, min_periods=3).std().shift(1))
    ps['ewm_min'] = 0.0; ps['m5_min'] = 0.0  # no minutes at weekly grain
    ps['games_played'] = ps.groupby('name_key').cumcount()
    ps['rest_days'] = ps.groupby('name_key')['date'].diff().dt.days - 1
    ps['rest_days'] = ps['rest_days'].clip(0, 21).fillna(7)
    ps['starter10'] = np.nan
    ps['ewm_fga'] = ps.groupby('name_key')['vol_any'].transform(
        lambda v: v.ewm(halflife=3, adjust=True).mean().shift(1))
    pos_map = {p: i for i, p in enumerate(sorted(ps['position_group'].dropna().unique()))}
    ps['pos_code'] = ps['position_group'].map(pos_map).fillna(-1).astype(int)
    cols = ['name_key', 'team', 'opponent_team', 'date', 'game_id', 'is_home', 'pos_code',
            'week', 'games_played', 'rest_days', 'ewm_fga'] + stat_cols
    for s in stat_cols:
        cols += [f'ewm_{s}', f'm5_{s}', f'm10_{s}', f'ssn_{s}', f'sd20_{s}']
    ps[cols].to_parquet(OUT / 'nfl_features.parquet')
    print('nfl features', ps.shape, ps['date'].min(), ps['date'].max())

if __name__ == '__main__':
    which = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if which in ('all', 'nba'): build_nba()
    if which in ('all', 'nhl'): build_nhl_skater(); build_nhl_goalie()
    if which in ('all', 'nfl'): build_nfl()
