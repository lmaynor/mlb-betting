import pandas as pd, numpy as np, re, os, glob, warnings
warnings.filterwarnings('ignore')
B = os.path.expanduser('~/workspace/beezy/nhl-shifts')
def mmss(s):
    try:
        p = str(s).strip().split(':'); return int(p[0])*60+int(p[1])
    except Exception: return None
HEAD = re.compile(r"^(\d+)\s+([A-ZÀ-Þ'.\- ]+),\s*([A-ZÀ-Þ'.\- ]+)$")
def parse_file(path, gid):
    try: tabs = pd.read_html(path)
    except Exception: return []
    out = []
    for t in tabs:
        if t.shape[1] < 5 or t.shape[0] < 5: continue
        c0 = t[0].astype(str)
        if not c0.str.contains('Shift #', na=False).any(): continue
        cur = None
        for _, row in t.iterrows():
            v0 = str(row[0]).strip()
            m = HEAD.match(v0)
            if m and str(row[1]).strip() == v0:
                cur = f"{m.group(3).title()} {m.group(2).title()}"; sweater = m.group(1); continue
            if v0 == 'Shift #': continue
            if cur and re.fullmatch(r'\d+', v0):
                pv = str(row[1]).strip()
                if pv == 'OT': per = 4
                elif pv == 'SO': per = 5
                else:
                    try: per = int(pv)
                    except Exception: continue
                st = str(row[2]).split('/')[0].strip(); en = str(row[3]).split('/')[0].strip()
                out.append({'game_id': gid, 'player_name': cur, 'sweater': sweater,
                            'period': per, 'shift_number': int(v0),
                            'start_time': st, 'end_time': en,
                            'start_sec': mmss(st), 'end_sec': mmss(en),
                            'duration': str(row[4]).strip(), 'duration_sec': mmss(row[4]),
                            'source': 'html'})
    return out
if __name__ == '__main__':
    log = pd.read_csv(f'{B}/fetch_log.csv'); empty = log[log.total == 0].game_id.tolist()
    allrows = []
    for gid in empty:
        num = str(gid)[4:]
        for t in ('TH','TV'):
            allrows += parse_file(f'{B}/raw_html/{t}{num}.HTM', gid)
    df = pd.DataFrame(allrows).drop_duplicates(subset=['game_id','player_name','period','shift_number','start_time','end_time'])
    df.to_parquet(f'{B}/shifts_html.parquet', index=False)
    print('html shift rows:', len(df), '| games:', df.game_id.nunique())
    print(df.groupby('game_id').size().describe().to_string())
