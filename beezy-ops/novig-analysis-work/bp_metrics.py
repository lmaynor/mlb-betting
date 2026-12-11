import pandas as pd, glob, numpy as np, sys, os

def imp(o):
    o = np.asarray(o, dtype=float)
    return np.where(o > 0, 100 / (o + 100), -o / (-o + 100))

def load(folder, lo, hi):
    frames = []
    for f in sorted(glob.glob(os.path.join(folder, '*.parquet'))):
        name = os.path.basename(f)[:10]
        if name < lo or name > hi:
            continue
        d = pd.read_parquet(f, columns=['date', 'player', 'line', 'side', 'book', 'book_kind', 'odds', 'is_main', 'scheduled', 'updated'])
        frames.append(d)
    df = pd.concat(frames, ignore_index=True)
    df['date'] = df['date'].astype(str).str[:10]
    df = df[(df['date'] >= lo) & (df['date'] <= hi)]
    return df

def metrics(df, label):
    df = df[df['book_kind'].isin(['book', 'exchange'])].copy()
    df['odds'] = pd.to_numeric(df['odds'], errors='coerce')
    df = df.dropna(subset=['odds'])
    main = df[df['is_main'] == True]
    if not set(main['side'].unique()) <= {'over', 'under', 'yes', 'no'}:
        # multi-outcome market (e.g. anytime TD): presence only
        days = main.groupby(['date'])['book'].agg(lambda s: 'Novig' in set(s))
        return {'label': label, 'multi_outcome': True, 'event_days': int(len(days)),
                'novig_present_share_events': round(float(days.mean()), 4)}
    key = ['date', 'player', 'line']
    piv = main.pivot_table(index=key + ['book'], columns='side', values='odds', aggfunc='first').reset_index()
    side_cols = [c for c in ['over', 'under', 'yes', 'no'] if c in piv.columns]
    s1, s2 = side_cols[0], side_cols[1]
    piv['two'] = piv[s1].notna() & piv[s2].notna()
    piv['hold'] = np.where(piv['two'], imp(piv[s1].fillna(0)) + imp(piv[s2].fillna(0)) - 1, np.nan)
    tot = int(piv.groupby(key)['two'].any().sum())
    nov = piv[piv['book'] == 'Novig']; nov_two = nov[nov['two']]
    out = {'label': label, 'prop_days': tot,
           'novig_cov': round(len(nov_two) / tot, 4) if tot else None,
           'novig_n': int(len(nov_two)),
           'novig_hold_med': round(float(nov_two['hold'].median()), 4) if len(nov_two) else None}
    for b in ['FanDuel', 'DraftKings']:
        sub = piv[(piv['book'] == b) & (piv['two'])]
        out[b + '_cov'] = round(len(sub) / tot, 3) if tot else None
        out[b + '_hold'] = round(float(sub['hold'].median()), 4) if len(sub) else None
    # best-or-tied share per side-market
    n = pres = besta = 0
    for k, grp in main.groupby(key + ['side']):
        mx = grp['odds'].max()
        n += 1
        books = set(grp['book'])
        if 'Novig' in books:
            pres += 1
            if 'Novig' in set(grp.loc[grp['odds'] == mx, 'book']):
                besta += 1
    out['side_markets'] = n
    out['novig_present_share'] = round(pres / n, 4) if n else None
    out['novig_besttied_all'] = round(besta / n, 4) if n else None
    out['novig_besttied_present'] = round(besta / pres, 4) if pres else None
    # alt-line depth: distinct lines per player-day, all rows
    al = df.groupby(['date', 'player', 'book'])['line'].nunique()
    try:
        out['novig_lines_med'] = float(al.xs('Novig', level='book').median())
        out['novig_lines_p90'] = float(al.xs('Novig', level='book').quantile(0.9))
    except KeyError:
        out['novig_lines_med'] = None
    # staleness proxy: hours between last 'updated' and scheduled start, game-day rows only
    g = df.copy()
    g['sched'] = pd.to_datetime(g['scheduled'], errors='coerce')
    g['upd'] = pd.to_datetime(g['updated'], errors='coerce')
    g['lead_h'] = (g['sched'] - g['upd']).dt.total_seconds() / 3600
    g = g[(g['lead_h'] >= -1) & (g['lead_h'] <= 24 * 7)]
    for b in ['Novig', 'FanDuel', 'DraftKings']:
        sub = g[g['book'] == b]
        out[b + '_lead_h_med'] = round(float(sub['lead_h'].median()), 2) if len(sub) else None
    return out

if __name__ == '__main__':
    sport = sys.argv[1]
    results = []
    if sport == 'nfl':
        windows = [('2025-09-01', '2026-02-28'), ('2026-09-01', '2026-10-13')]
        stats = ['receptions', 'receiving-yards', 'rushing-yards', 'passing-yards', 'passing-touchdowns',
                 'rushing-attempts', 'passing-attempts', 'passing-completions', 'interceptions',
                 'touchdown-scored', 'rushing-receiving-yards']
        for s in stats:
            for i, (lo, hi) in enumerate(windows):
                df = load(f'/tmp/novig-analysis/bp_nfl/{s}', lo, hi)
                if len(df): results.append(metrics(df, f'NFL {s} {"2025" if i == 0 else "2026"}'))
    elif sport == 'nba':
        for s in ['points', 'rebounds', 'assists', 'threes', 'points-assists-rebounds']:
            df = load(f'/tmp/novig-analysis/bp_nba/{s}', '2025-10-01', '2026-04-30')
            if len(df): results.append(metrics(df, f'NBA {s} 2025-26'))
    elif sport == 'nhl':
        for s in ['saves', 'goals', 'points', 'assists', 'blocked-shots']:
            df = load(f'/tmp/novig-analysis/bp_nhl/{s}', '2025-10-01', '2026-04-30')
            if len(df): results.append(metrics(df, f'NHL {s} 2025-26'))
    for r in results:
        print(r)
    pd.DataFrame(results).to_csv(f'/tmp/novig-analysis/bp_metrics_{sport}.csv', index=False)
