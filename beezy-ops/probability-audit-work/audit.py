import json, glob, math, unicodedata, re, collections
import numpy as np, pandas as pd

W = '/tmp/proqaudit/'
ARCH = '/tmp/novigcut/arch/'

def norm(name):
    if name is None: return ''
    s = unicodedata.normalize('NFKD', str(name)).encode('ascii', 'ignore').decode()
    s = s.lower().replace('.', ' ').replace("'", ' ').replace('-', ' ')
    toks = [t for t in s.split() if t not in ('jr', 'sr', 'ii', 'iii', 'iv')]
    return ' '.join(toks)

def clip(p): return np.clip(p, 1e-6, 1 - 1e-6)

def metrics(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float); n = len(y)
    if n == 0: return {}
    pc = clip(p)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))
    # ECE, 10 equal-width bins
    ece = 0.0
    for lo in np.arange(0, 1.0, 0.1):
        m = (p >= lo) & (p < lo + 0.1 + (1e-9 if lo >= 0.9 else 0))
        if m.sum() > 0: ece += (m.sum() / n) * abs(y[m].mean() - p[m].mean())
    bias = float((p.mean() - y.mean()) * 100)
    # logistic recalibration y ~ a + b*logit(p), IRLS
    x = np.log(pc / (1 - pc)); X = np.column_stack([np.ones(n), x])
    beta = np.zeros(2)
    for _ in range(50):
        eta = X @ beta; mu = 1 / (1 + np.exp(-eta))
        w = np.maximum(mu * (1 - mu), 1e-9)
        z = eta + (y - mu) / w
        XtWX = X.T @ (X * w[:, None]); XtWz = X.T @ (w * z)
        try: nb = np.linalg.solve(XtWX, XtWz)
        except np.linalg.LinAlgError: nb = beta
        if np.max(np.abs(nb - beta)) < 1e-8: beta = nb; break
        beta = nb
    try:
        cov = np.linalg.inv(XtWX); se = np.sqrt(np.diag(cov))
    except Exception: se = [np.nan, np.nan]
    return dict(n=n, brier=brier, logloss=ll, ece=float(ece), bias_pp=bias,
                slope=float(beta[1]), slope_se=float(se[1]), intercept=float(beta[0]))

def paired_diff(pa, pb, y, kind):
    pa = clip(np.asarray(pa, float)); pb = clip(np.asarray(pb, float)); y = np.asarray(y, float)
    if kind == 'brier': d = (pa - y) ** 2 - (pb - y) ** 2
    else: d = -(y * np.log(pa) + (1 - y) * np.log(1 - pa)) + (y * np.log(pb) + (1 - y) * np.log(1 - pb))
    n = len(y); m = d.mean(); se = d.std(ddof=1) / math.sqrt(n) if n > 1 else np.nan
    return float(m), float(se), float(m / se) if se and se > 0 else np.nan

# ---------------- boards ----------------
boards = {}
for sp in ['nba', 'nhl', 'nfl']:
    for f in sorted(glob.glob(f'{ARCH}{sp}_props/*.json')):
        d = json.load(open(f))
        for key, r in d['rows'].items():
            if not r.get('has_line') or r.get('line') is None or r.get('p_over_model') is None: continue
            boards[(sp, d['day'], key)] = dict(
                sport=sp, day=d['day'], row_key=key, stat=r['stat'], player=r['player'],
                pnorm=norm(r['player']), team=r.get('team'), opp=r.get('opp'), line=float(r['line']),
                side=r.get('side'), p_model=r['p_over_model'], p_blend=r.get('p_over_blend'),
                p_market=r.get('p_over_market'), engine=r.get('engine'))
B = pd.DataFrame(boards.values())
print('board rows usable:', len(B), B.groupby('sport').size().to_dict())
dup = B.duplicated(subset=['sport', 'day', 'pnorm', 'stat', 'line'], keep=False)
print('dup (day,player,stat,line) rows:', int(dup.sum()))
if dup.sum():
    print(B[dup].groupby(['sport', 'stat']).size().to_dict())
    # keep over-side row of each duplicate set
    B = B.sort_values('side').drop_duplicates(subset=['sport', 'day', 'pnorm', 'stat', 'line'], keep='first')
    print('after dedupe:', len(B))

# ---------------- masters ----------------
def opp_map(df):
    g = df.groupby('game_id')['team_abbr'].unique()
    m = {}
    for gid, teams in g.items():
        if len(teams) == 2:
            m[(gid, teams[0])] = teams[1]; m[(gid, teams[1])] = teams[0]
    return m

nba = pd.read_csv(W + 'player_boxscores_master.csv',
                  usecols=['game_id', 'date', 'team_abbr', 'name', 'played', 'minutes', 'points',
                           'rebounds', 'assists', 'three_points_made', 'steals', 'blocks', 'turnovers'])
nba = nba[nba['date'] >= '2026-10-28'].copy()
nba['pnorm'] = nba['name'].map(norm)
om = opp_map(nba); nba['opp_abbr'] = [om.get((g, t)) for g, t in zip(nba['game_id'], nba['team_abbr'])]
nba['mins_num'] = nba['minutes'].astype(str).str.split(':').str[0].astype(float)
nba['played_ok'] = (nba['played'] == True) & (nba['mins_num'] > 0)
nba['pra'] = nba['points'] + nba['rebounds'] + nba['assists']
nba['pr'] = nba['points'] + nba['rebounds']; nba['pa'] = nba['points'] + nba['assists']
nba['ra'] = nba['rebounds'] + nba['assists']
NBA_STAT = {'points': 'points', 'rebounds': 'rebounds', 'assists': 'assists', 'threes': 'three_points_made',
            'steals': 'steals', 'blocks': 'blocks', 'pra': 'pra', 'pr': 'pr', 'pa': 'pa', 'ra': 'ra'}

sk = pd.read_csv(W + 'skater_boxscores_master.csv',
                 usecols=['game_id', 'date', 'team_abbr', 'name', 'played', 'toi_sec', 'goals', 'assists', 'points', 'sog', 'blocked_shots'])
sk = sk[sk['date'] >= '2026-10-28'].copy(); sk['pnorm'] = sk['name'].map(norm)
om = opp_map(sk); sk['opp_abbr'] = [om.get((g, t)) for g, t in zip(sk['game_id'], sk['team_abbr'])]
sk['played_ok'] = (sk['played'] == True) & (sk['toi_sec'] > 0)
gk = pd.read_csv(W + 'goalie_boxscores_master.csv',
                 usecols=['game_id', 'date', 'team_abbr', 'name', 'played', 'toi_sec', 'saves'])
gk = gk[gk['date'] >= '2026-10-28'].copy(); gk['pnorm'] = gk['name'].map(norm)
om = opp_map(gk); gk['opp_abbr'] = [om.get((g, t)) for g, t in zip(gk['game_id'], gk['team_abbr'])]
gk['played_ok'] = (gk['played'] == True) & (gk['toi_sec'] > 0)
NHL_STAT = {'sog': ('sk', 'sog'), 'goals': ('sk', 'goals'), 'assists': ('sk', 'assists'),
            'points': ('sk', 'points'), 'blocked_shots': ('sk', 'blocked_shots'), 'saves': ('gk', 'saves')}

nfl = pd.read_parquet(W + 'player_stats_2026.parquet')
nfl = nfl[nfl['season_type'] == 'REG'].copy(); nfl['pnorm'] = nfl['player_display_name'].map(norm)
nfl['anytd'] = (nfl['rushing_tds'].fillna(0) + nfl['receiving_tds'].fillna(0)).astype(float)
NFL_STAT = {'pass_yds': 'passing_yards', 'pass_attempts': 'attempts', 'pass_completions': 'completions',
            'pass_tds': 'passing_tds', 'interceptions': 'passing_interceptions', 'rush_yds': 'rushing_yards',
            'rush_attempts': 'carries', 'rec_yds': 'receiving_yards', 'receptions': 'receptions', 'anytime_td': 'anytd'}
def nfl_week(day):
    for lo, hi, wk in [('2026-10-29', '2026-11-02', 9), ('2026-11-05', '2026-11-09', 10),
                       ('2026-11-12', '2026-11-16', 11), ('2026-11-19', '2026-11-23', 12),
                       ('2026-11-26', '2026-11-30', 13)]:
        if lo <= day <= hi: return wk
    return None

# ---------------- grading ----------------
def grade_box(Bsub, master, statcol):
    idx = {}
    for rec in master.itertuples(index=False):
        idx.setdefault((rec.pnorm, rec.team_abbr, rec.date), rec)
    out = []
    offs = collections.Counter()
    for r in Bsub.itertuples(index=False):
        cands = []
        for off in (0, 1, -1):
            dt = (pd.Timestamp(r.day) + pd.Timedelta(days=off)).strftime('%Y-%m-%d')
            rec = idx.get((r.pnorm, r.team, dt))
            if rec is not None: cands.append((off, rec))
        if not cands: out.append((np.nan, 'nomatch')); continue
        pick = cands[0]
        if len(cands) > 1:
            for off, rec in cands:
                if getattr(rec, 'opp_abbr', None) == r.opp: pick = (off, rec); break
        off, rec = pick; offs[off] += 1
        if not rec.played_ok: out.append((np.nan, 'dnp')); continue
        actual = getattr(rec, statcol)
        if actual is None or (isinstance(actual, float) and math.isnan(actual)): out.append((np.nan, 'noact')); continue
        if actual > r.line: out.append((1.0, 'ok'))
        elif actual < r.line: out.append((0.0, 'ok'))
        else: out.append((np.nan, 'push'))
    return out, offs

results = {}
diag = {}
for sp, statmap, masters in [('nba', NBA_STAT, {'nba': nba}), ('nhl', None, {'sk': sk, 'gk': gk})]:
    for stat in sorted(B[B.sport == sp]['stat'].unique()):
        sub = B[(B.sport == sp) & (B.stat == stat)].copy()
        if sp == 'nba':
            if stat not in statmap: continue
            graded, offs = grade_box(sub, nba, statmap[stat])
        else:
            if stat not in NHL_STAT: continue
            src, col = NHL_STAT[stat]
            graded, offs = grade_box(sub, masters[src], col)
        sub['y'] = [g[0] for g in graded]; sub['gstat'] = [g[1] for g in graded]
        diag[(sp, stat)] = dict(rows=len(sub), status=dict(collections.Counter(sub["gstat"])), offsets=dict(offs))
        results[(sp, stat)] = sub[sub['gstat'] == 'ok'].copy()

# NFL grading by week
nfl_idx = {}
for rec in nfl.itertuples(index=False):
    nfl_idx[(rec.pnorm, rec.week)] = rec
for stat in sorted(B[B.sport == 'nfl']['stat'].unique()):
    if stat not in NFL_STAT: continue
    sub = B[(B.sport == 'nfl') & (B.stat == stat)].copy()
    ys, gs = [], []
    for r in sub.itertuples(index=False):
        wk = nfl_week(r.day); rec = nfl_idx.get((r.pnorm, wk)) if wk else None
        if rec is None: ys.append(np.nan); gs.append('nomatch'); continue
        actual = getattr(rec, NFL_STAT[stat])
        if actual is None or (isinstance(actual, float) and math.isnan(actual)): ys.append(np.nan); gs.append('noact'); continue
        ys.append(1.0 if actual > r.line else (0.0 if actual < r.line else np.nan))
        gs.append('ok' if actual != r.line else 'push')
    sub['y'] = ys; sub['gstat'] = gs
    diag[('nfl', stat)] = dict(rows=len(sub), status=dict(collections.Counter(sub["gstat"])), offsets={})
    results[('nfl', stat)] = sub[sub['gstat'] == 'ok'].copy()

print(json.dumps({f'{k[0]}:{k[1]}': v for k, v in diag.items()}, indent=0))

# ---------------- family metrics ----------------
fam = {}
for (sp, stat), sub in sorted(results.items()):
    h2h = sub[sub['p_market'].notna()].copy()
    row = dict(sport=sp, stat=stat, n_graded=len(sub), n_h2h=len(h2h),
               engines=collections.Counter(sub['engine']).most_common(2))
    if len(sub) >= 30:
        row['model_all'] = metrics(sub['p_model'], sub['y'])
        if sub['p_blend'].notna().sum() >= 30:
            bb = sub[sub['p_blend'].notna()]
            row['blend_all'] = metrics(bb['p_blend'], bb['y'])
    if len(h2h) >= 30:
        row['model'] = metrics(h2h['p_model'], h2h['y'])
        row['market'] = metrics(h2h['p_market'], h2h['y'])
        if h2h['p_blend'].notna().sum() >= 30:
            bb = h2h[h2h['p_blend'].notna()]
            row['blend'] = metrics(bb['p_blend'], bb['y'])
        for kind in ('brier', 'logloss'):
            row[f'd_{kind}'] = paired_diff(h2h['p_model'], h2h['p_market'], h2h['y'], kind)
    fam[f'{sp}:{stat}'] = row

# ---------------- selection bias ----------------
picks = {}
for sp in ['nba', 'nhl', 'nfl']:
    for r in json.load(open(f'/tmp/novigcut/props_{sp}.json')):
        if r.get('result') not in ('win', 'loss'): continue
        try: n = json.loads(r['notes'])
        except Exception: continue
        picks[n.get('row_key')] = dict(sp=sp, side=n.get('side'), model_prob=r['model_prob'],
                                       hit=1 if r['result'] == 'win' else 0, stat=n.get('stat'))
sel = {}
for (sp, stat) in [('nhl', 'sog'), ('nba', 'points'), ('nba', 'rebounds')]:
    sub = results[(sp, stat)]
    s = sub[sub['row_key'].isin(picks.keys())].copy()
    s['taken_p'] = [picks[k]['model_prob'] for k in s['row_key']]
    s['taken_side'] = [picks[k]['side'] for k in s['row_key']]
    s['taken_y'] = np.where(s['taken_side'] == 'over', s['y'], 1 - s['y'])
    sel[f'{sp}:{stat}'] = dict(
        n_full=len(sub), n_sel=len(s),
        full=metrics(sub['p_model'], sub['y']), full_mkt=metrics(sub[sub['p_market'].notna()]['p_market'], sub[sub['p_market'].notna()]['y']),
        sel_overevent=metrics(s['p_model'], s['y']) if len(s) else {},
        sel_taken=metrics(s['taken_p'], s['taken_y']) if len(s) else {})

# ---------------- MLB ledger ----------------
mlb = json.load(open('/tmp/novigcut/mlb_all.json'))
mrows = []
for r in mlb:
    if r.get('result') not in ('win', 'loss'): continue
    if r.get('model_prob') is None or r.get('market_prob') is None: continue
    bt = r['bet_type']
    famname = re.sub(r'_(over|under)_[\d.]+.*$', '', bt, flags=re.I)
    famname = re.sub(r'_[a-z]+$', '', famname) if famname.endswith(tuple(['_betmgm'])) else famname
    mrows.append(dict(fam=bt, model=r['model_prob'], market=r['market_prob'], y=1 if r['result'] == 'win' else 0))
M = pd.DataFrame(mrows)
mlb_out = {}
for bt, g in M.groupby('fam'):
    if len(g) < 100: continue
    mlb_out[bt] = dict(n=len(g), model=metrics(g['model'], g['y']), market=metrics(g['market'], g['y']),
                       d_brier=paired_diff(g['model'], g['market'], g['y'], 'brier'),
                       d_logloss=paired_diff(g['model'], g['market'], g['y'], 'logloss'))
mlb_pool = dict(n=len(M), model=metrics(M['model'], M['y']), market=metrics(M['market'], M['y']),
                d_brier=paired_diff(M['model'], M['market'], M['y'], 'brier'),
                d_logloss=paired_diff(M['model'], M['market'], M['y'], 'logloss'))

json.dump(dict(families=fam, selection=sel, mlb=mlb_out, mlb_pool=mlb_pool,
               diag={f'{k[0]}:{k[1]}': v for k, v in diag.items()}),
          open(W + 'audit_results.json', 'w'), indent=1, default=str)
print('DONE')
for k, v in fam.items():
    if 'model' in v:
        print(k, 'n_h2h', v['n_h2h'], 'modelLL %.4f mktLL %.4f | modelB %.4f mktB %.4f | slope %.2f (se %.2f) | ECE %.3f mktECE %.3f | bias %+.1fpp mktbias %+.1fpp' % (
            v['model']['logloss'], v['market']['logloss'], v['model']['brier'], v['market']['brier'],
            v['model']['slope'], v['model']['slope_se'], v['model']['ece'], v['market']['ece'], v['model']['bias_pp'], v['market']['bias_pp']))
    else:
        print(k, 'n_graded', v['n_graded'], 'n_h2h', v['n_h2h'], '(no h2h metrics)')
print('MLB pooled', mlb_pool['n'], 'modelLL %.4f mktLL %.4f' % (mlb_pool['model']['logloss'], mlb_pool['market']['logloss']))
