"""RES-16 bake-off: build scoring frames (panel main-line + NBA milestones).

Join rule (pre-registered): panel row -> player's master game by normalized
name + team, master date in {ET date, ET date + 1}; accepted only if exactly
one candidate's realized stat equals the panel actual_value.
"""
import numpy as np
import pandas as pd
from datetime import timedelta
from pathlib import Path
from scipy import stats as sps

B = Path('/home/hatch/workspace/beezy')
FR = B / 'bakeoff-outputs/frames'

NBA_STATS = ['points', 'rebounds', 'assists', 'threes']
NHL_SKATER = ['goals', 'assists', 'points', 'sog']
NFL_STATS = ['pass_yds', 'pass_comp', 'pass_att', 'pass_tds', 'interceptions',
             'receptions', 'rec_yds', 'rush_yds', 'rush_att', 'anytime_td']
NFL_COL = {'pass_yds': 'passing_yards', 'pass_comp': 'completions', 'pass_att': 'attempts',
           'pass_tds': 'passing_tds', 'interceptions': 'passing_interceptions',
           'receptions': 'receptions', 'rec_yds': 'receiving_yards',
           'rush_yds': 'rushing_yards', 'rush_att': 'carries', 'anytime_td': 'td_scored'}

FEATS_COMMON = ['ewm_min', 'm5_min', 'games_played', 'rest_days', 'is_home', 'starter10', 'ewm_fga']

def feat_cols(stat):
    return [f'ewm_{stat}', f'm5_{stat}', f'm10_{stat}', f'ssn_{stat}', f'sd20_{stat}'] + \
           [c for c in FEATS_COMMON]

def block_of(d):
    d = pd.Timestamp(d)
    if d <= pd.Timestamp('2026-10-24'): return 1
    if d <= pd.Timestamp('2026-11-01'): return 2
    if d <= pd.Timestamp('2026-11-09'): return 3
    return 4

def join_panel(panel, feats, stat_map, sport):
    """stat_map: panel stat -> master realized column."""
    out, counts = [], {'joined': 0, 'no_candidate': 0, 'no_stat_match': 0, 'ambiguous': 0}
    f = feats.copy()
    f['d0'] = f['date'].dt.date
    by_player = {k: g for k, g in f.groupby('name_key')}
    for _, r in panel.iterrows():
        g = by_player.get(r['player_norm'])
        if g is None:
            counts['no_candidate'] += 1; continue
        et = pd.Timestamp(r['et_date']).date()
        cand = g[g['team_abbr'] == r['team']]
        cand = cand[cand['d0'].isin([et, et + timedelta(days=1)])]
        if len(cand) == 0:
            counts['no_candidate'] += 1; continue
        col = stat_map[r['stat_census']]
        match = cand[np.isclose(cand[col].astype(float), float(r['actual_value']))]
        if len(match) == 0:
            counts['no_stat_match'] += 1; continue
        if len(match) > 1 and 'opp_abbr' in match:
            om = match[match['opp_abbr'] == r['opp']]
            if len(om) == 1:
                match = om
        if len(match) > 1:
            counts['ambiguous'] += 1; continue
        m = match.iloc[0]
        row = {'sport': sport, 'stat': r['stat_census'], 'et_date': r['et_date'],
               'name_key': r['player_norm'], 'team': r['team'], 'opp': r['opp'],
               'line': r['line'], 'p_model': r['p_model'], 'p_market': r['p_over_market'],
               'p_prod': r['p_over_blend'], 'outcome': r['outcome'],
               'actual': r['actual_value'], 'block': block_of(r['et_date'])}
        for c in feat_cols(col):
            row[c] = m[c] if c in m else np.nan
        # rename target-stat features to generic names
        for src, dst in [(f'ewm_{col}', 'ewm_t'), (f'm5_{col}', 'm5_t'), (f'm10_{col}', 'm10_t'),
                         (f'ssn_{col}', 'ssn_t'), (f'sd20_{col}', 'sd20_t')]:
            row[dst] = row.pop(src)
        out.append(row); counts['joined'] += 1
    print(sport, counts)
    return pd.DataFrame(out)

def main():
    panel = pd.read_csv(B / 'pc-fit-package/data/board_panel.csv', low_memory=False)
    panel = panel[panel['outcome'].notna()].copy()
    frames = []

    nba_f = pd.read_parquet(FR / 'nba_features.parquet')
    p = panel[(panel.sport == 'nba') & (panel.stat_census.isin(NBA_STATS))]
    frames.append(join_panel(p, nba_f, {s: s for s in NBA_STATS}, 'nba'))

    sk = pd.read_parquet(FR / 'nhl_skater_features.parquet')
    sk = sk.rename(columns={'ewm_shifts': 'starter10'})
    p = panel[(panel.sport == 'nhl') & (panel.stat_census.isin(NHL_SKATER))]
    frames.append(join_panel(p, sk, {s: s for s in NHL_SKATER}, 'nhl'))

    gl = pd.read_parquet(FR / 'nhl_goalie_features.parquet')
    p = panel[(panel.sport == 'nhl') & (panel.stat_census == 'saves')]
    frames.append(join_panel(p, gl, {'saves': 'saves'}, 'nhl'))

    nf = pd.read_parquet(FR / 'nfl_features.parquet')
    nf = nf.rename(columns={'team': 'team_abbr'})
    alias = {'LAR': 'LA', 'WSH': 'WAS', 'JAC': 'JAX', 'ARZ': 'ARI'}
    p = panel[(panel.sport == 'nfl') & (panel.stat_census.isin(NFL_STATS))].copy()
    p['team'] = p['team'].replace(alias)
    fr = join_panel(p, nf, NFL_COL, 'nfl')
    # NFL extras
    if len(fr):
        pos = nf.set_index(['name_key', 'game_id'])['pos_code']
        # pos_code/week re-join by name+date proximity is already encoded via features row; redo quickly:
        fr['pos_code'] = np.nan; fr['week'] = np.nan
        nf_by = {k: g for k, g in nf.groupby('name_key')}
        for i, r in fr.iterrows():
            g = nf_by.get(r['name_key'])
            if g is None: continue
            et = pd.Timestamp(r['et_date']).date()
            cand = g[(g['date'].dt.date >= et - pd.Timedelta(days=3)) & (g['date'].dt.date <= et + pd.Timedelta(days=3))]
            col = NFL_COL[r['stat']]
            cand = cand[np.isclose(cand[col].astype(float), float(r['actual']))]
            if len(cand) == 1:
                fr.at[i, 'pos_code'] = cand.iloc[0]['pos_code']
                fr.at[i, 'week'] = cand.iloc[0]['week']
    frames.append(fr)

    allf = pd.concat(frames, ignore_index=True)
    allf.to_parquet(FR / 'panel_scored.parquet')
    print(allf.groupby(['sport', 'stat']).size())
    print('total scored rows', len(allf))

# ---------------------------------------------------------------- milestones
def _negbin_cdf(k, mu, alpha):
    n = 1.0 / np.maximum(alpha, 1e-9)
    return sps.nbinom.cdf(k, n, n / (n + mu))

def tail_prob(mu, disp, family, t):
    if family == 'negbin':
        return 1.0 - _negbin_cdf(t - 1.0, mu, disp)
    return 1.0 - sps.norm.cdf((t - 0.5 - mu) / np.maximum(disp, 1e-9))

def milestones():
    W = Path('/home/hatch/workspace/res10-work')
    d = pd.read_parquet(W / 'dists.parquet')
    d = d[(d.league == 'nba') & (d.source == 'nba05_form_a') & (d.stat.isin(NBA_STATS[:3]))]
    d = d[(d.date >= '2026-01-01') & (d.date <= '2026-06-13')]
    pr = pd.read_parquet(W / 'out/priced.parquet',
                         columns=['league', 'surface', 'threshold', 'date', 'game_date', 'name_key', 'stat', 'implied'])
    ms = pr[(pr.league == 'nba') & (pr.surface == 'milestone') & (pr.threshold == 10)
            & (pr.game_date >= '2026-01-01') & (pr.game_date <= '2026-06-13')]
    mkt = ms.groupby(['game_date', 'name_key', 'stat'])['implied'].median().reset_index()
    mkt = mkt.rename(columns={'game_date': 'date'})
    m = d.merge(mkt, on=['date', 'name_key', 'stat'], how='inner')
    m['p_prod'] = [tail_prob(mu, dp, fam, 10) for mu, dp, fam in zip(m['mu'], m['disp'], m['family'])]
    m['outcome'] = (m['y'] >= 10).astype(float)
    m['p_market'] = m['implied']
    m['block'] = pd.to_datetime(m['date']).dt.month  # Jan=1 seed ... Jun=6
    # join features from nba master table (self-verifying on realized stat)
    f = pd.read_parquet(FR / 'nba_features.parquet')
    f['d0'] = f['date'].dt.date
    by_player = {k: g for k, g in f.groupby('name_key')}
    rows, counts = [], {'joined': 0, 'no_candidate': 0, 'no_stat_match': 0, 'ambiguous': 0}
    for _, r in m.iterrows():
        g = by_player.get(r['name_key'])
        if g is None: counts['no_candidate'] += 1; continue
        fd = pd.Timestamp(r['date']).date()
        cand = g[g['d0'].isin([fd, fd + timedelta(days=1)])]
        if len(cand) == 0: counts['no_candidate'] += 1; continue
        match = cand[np.isclose(cand[r['stat']].astype(float), float(r['y']))]
        if len(match) == 0: counts['no_stat_match'] += 1; continue
        if len(match) > 1: counts['ambiguous'] += 1; continue
        mm = match.iloc[0]
        row = {'sport': 'nba_ms', 'stat': r['stat'] + '_10plus', 'et_date': r['date'],
               'name_key': r['name_key'], 'team': mm['team_abbr'], 'opp': '',
               'line': 9.5, 'p_model': r['p_prod'], 'p_market': r['p_market'],
               'p_prod': r['p_prod'], 'outcome': r['outcome'], 'actual': r['y'],
               'block': int(r['block'])}
        for c in feat_cols(r['stat']):
            row[c] = mm[c] if c in mm else np.nan
        for src, dst in [(f'ewm_{r["stat"]}', 'ewm_t'), (f'm5_{r["stat"]}', 'm5_t'),
                         (f'm10_{r["stat"]}', 'm10_t'), (f'ssn_{r["stat"]}', 'ssn_t'),
                         (f'sd20_{r["stat"]}', 'sd20_t')]:
            row[dst] = row.pop(src)
        rows.append(row); counts['joined'] += 1
    print('milestones', counts)
    out = pd.DataFrame(rows)
    out.to_parquet(FR / 'milestone_scored.parquet')
    print(out.groupby(['stat', 'block']).size())

if __name__ == '__main__':
    main()
    milestones()
