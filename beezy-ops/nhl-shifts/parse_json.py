import pandas as pd, json, os, glob
def mmss(s):
    if s is None: return None
    p = str(s).split(':')
    return int(p[0])*60 + int(p[1]) if len(p) == 2 else None
rows = []
for path in glob.glob(os.path.expanduser('~/workspace/beezy/nhl-shifts/raw_json/*.json')):
    d = json.load(open(path))
    for r in d.get('data', []):
        rows.append({
            'game_id': r['gameId'], 'player_id': r['playerId'],
            'player_name': f"{r['firstName']} {r['lastName']}",
            'team_abbr': r['teamAbbrev'], 'period': r['period'],
            'shift_number': r['shiftNumber'],
            'start_time': r['startTime'], 'end_time': r['endTime'],
            'start_sec': mmss(r['startTime']), 'end_sec': mmss(r['endTime']),
            'duration': r['duration'], 'duration_sec': mmss(r['duration']),
            'source': 'json'})
df = pd.DataFrame(rows)
df.to_parquet(os.path.expanduser('~/workspace/beezy/nhl-shifts/shifts_json.parquet'), index=False)
print('json shift rows:', len(df), '| games:', df.game_id.nunique(), '| periods:', sorted(df.period.unique()))
print('duration check mismatches:', (df.end_sec - df.start_sec != df.duration_sec).sum())
print(df.groupby('period').size().to_string())
