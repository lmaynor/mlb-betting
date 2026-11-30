"""RES-16 bake-off: train gradient boosting per cell x block, predict scoring rows.

Variant (a): no market features, trained on box-score master games before the
block start (history from 2022-10-01). Variant (b): ceiling probe with the
market probability added, trained on earlier blocks' scoring rows only.
Predictions are written per cell-block and never recomputed (skip if exists).

Implementation note (pre-run, recorded in the results memo): the pre-reg's
early-stopping tail is replaced by a fixed 250 iterations, because sklearn's
internal early-stopping split is random rather than the latest training dates.
All fitting remains strictly on training dates.
"""
import sys, time, json
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.ensemble import HistGradientBoostingClassifier

B = Path('/home/hatch/workspace/beezy')
FR = B / 'bakeoff-outputs/frames'
PRED = B / 'bakeoff-outputs/predictions'
PRED_B = B / 'bakeoff-outputs/predictions_b'
LOG = B / 'bakeoff-outputs/logs/progress.log'

FEATS = ['ewm_t', 'm5_t', 'm10_t', 'ssn_t', 'sd20_t', 'ewm_min', 'm5_min',
         'games_played', 'rest_days', 'is_home', 'starter10', 'ewm_fga']
SD_FLOOR = {'points': 3.0, 'rebounds': 1.5, 'assists': 1.2, 'threes': 0.8,
            'goals': 0.5, 'sog': 1.2, 'saves': 4.0,
            'passing_yards': 60.0, 'completions': 5.0, 'attempts': 7.0,
            'passing_tds': 0.7, 'passing_interceptions': 0.5, 'receptions': 1.5,
            'receiving_yards': 25.0, 'rushing_yards': 20.0, 'carries': 4.0,
            'td_scored': 0.5}
NFL_COL = {'pass_yds': 'passing_yards', 'pass_comp': 'completions', 'pass_att': 'attempts',
           'pass_tds': 'passing_tds', 'interceptions': 'passing_interceptions',
           'receptions': 'receptions', 'rec_yds': 'receiving_yards',
           'rush_yds': 'rushing_yards', 'rush_att': 'carries', 'anytime_td': 'td_scored'}
PANEL_STARTS = {1: '2026-10-17', 2: '2026-10-25', 3: '2026-11-02', 4: '2026-11-10'}
MS_STARTS = {1: '2026-01-01', 2: '2026-02-01', 4: '2026-04-01', 5: '2026-05-01', 6: '2026-06-01'}

def log(msg):
    line = f"{pd.Timestamp.now()} {msg}"
    print(line, flush=True)
    with open(LOG, 'a') as f: f.write(line + '\n')

def gen_lines(mean_ref, sd_ref, floor_sd):
    if not np.isfinite(mean_ref):
        return []
    sd = sd_ref if np.isfinite(sd_ref) else floor_sd
    sd = max(sd, floor_sd)
    lo, hi = mean_ref - 1.25 * sd, mean_ref + 1.25 * sd
    start = np.floor(lo) + 0.5
    if start < 0.5: start = 0.5
    lines, v = [], start
    while v <= hi + 1e-9:
        lines.append(round(v, 1)); v += 1.0
    if not lines:
        lines = [max(0.5, np.floor(mean_ref) + 0.5)]
    if len(lines) > 5:
        idx = np.unique(np.linspace(0, len(lines) - 1, 5).round().astype(int))
        lines = [lines[i] for i in idx]
    return lines

def make_examples(feats, col, block_start, fixed_line=None):
    tr = feats[(feats['date'] >= '2022-10-01') & (feats['date'] < block_start)]
    ewm = tr[f'ewm_{col}'].to_numpy(); sd = tr[f'sd20_{col}'].to_numpy()
    y = tr[col].to_numpy(dtype=float)
    if fixed_line is not None:
        line_lists = [[fixed_line]] * len(tr)
    else:
        line_lists = [gen_lines(ewm[i], sd[i], SD_FLOOR[col]) for i in range(len(tr))]
    counts = np.array([len(l) for l in line_lists])
    idx = np.repeat(np.arange(len(tr)), counts)
    lines = np.concatenate([np.asarray(l, dtype=float) for l in line_lists if l]) \
        if counts.sum() else np.array([])
    data = {}
    for c in FEATS:
        src = {'ewm_t': f'ewm_{col}', 'm5_t': f'm5_{col}', 'm10_t': f'm10_{col}',
               'ssn_t': f'ssn_{col}', 'sd20_t': f'sd20_{col}'}.get(c, c)
        data[c] = tr[src].to_numpy()[idx] if src in tr else np.full(len(idx), np.nan)
    if 'pos_code' in tr:
        data['pos_code'] = tr['pos_code'].to_numpy()[idx]
    data['line'] = lines
    data['line_minus_ewm'] = lines - ewm[idx]
    data['target'] = (y[idx] > lines).astype(float)
    return pd.DataFrame(data)

def fit_model(X, seed=16, small=False):
    kw = dict(loss='log_loss', learning_rate=0.06, max_leaf_nodes=63,
              l2_regularization=1.0, early_stopping=False, random_state=seed)
    if small:
        kw.update(max_iter=200, min_samples_leaf=20)
    else:
        kw.update(max_iter=250, min_samples_leaf=100)
    Xf = X.drop(columns=['target'])
    drop_cols = [c for c in Xf.columns if Xf[c].isna().all()]
    if drop_cols:
        Xf = Xf.drop(columns=drop_cols)
    m = HistGradientBoostingClassifier(**kw)
    m.fit(Xf, X['target'])
    m._drop_cols = drop_cols
    return m

def score_X(df, use_pos=False):
    X = df[FEATS].copy()
    X['line'] = df['line']
    X['line_minus_ewm'] = df['line'] - df['ewm_t']
    if use_pos:
        X['pos_code'] = df['pos_code']
    return X

def run_cell(sport, stat, feats, col, scored, starts, fixed_line=None):
    cell = f"{sport}_{stat}"
    for blk in sorted(starts):
        out = PRED / f"{cell}__b{blk}.parquet"
        sub = scored[(scored['sport'] == sport) & (scored['stat'] == stat) & (scored['block'] == blk)]
        if len(sub) == 0:
            continue
        if not out.exists():
            t0 = time.time()
            X = make_examples(feats, col, starts[blk], fixed_line)
            assert len(X) > 1000, f'{cell} b{blk}: only {len(X)} training rows'
            m = fit_model(X)
            Xs = score_X(sub, 'pos_code' in X.columns).drop(columns=m._drop_cols, errors='ignore')
            Xs = Xs.reindex(columns=list(m.feature_names_in_))
            p = m.predict_proba(Xs)[:, 1]
            res = sub[['sport', 'stat', 'et_date', 'name_key', 'line', 'block']].copy()
            res['p_learned'] = p
            res.to_parquet(out)
            log(f"A {cell} b{blk}: train {len(X)} rows, scored {len(sub)}, {time.time()-t0:.0f}s")
        # variant b: train on earlier blocks' scored rows
        outb = PRED_B / f"{cell}__b{blk}.parquet"
        earlier = scored[(scored['sport'] == sport) & (scored['stat'] == stat) & (scored['block'] < blk)]
        if len(earlier) and not outb.exists():
            t0 = time.time()
            tr = earlier.copy()
            use_pos = 'pos_code' in tr and tr['pos_code'].notna().any()
            Xb = score_X(tr, use_pos); Xb['p_market'] = tr['p_market']
            mb = fit_model(Xb.assign(target=tr['outcome'].to_numpy()), small=True)
            Xs = score_X(sub, use_pos); Xs['p_market'] = sub['p_market']
            Xs = Xs.drop(columns=mb._drop_cols, errors='ignore')
            Xs = Xs.reindex(columns=list(mb.feature_names_in_))
            pb = mb.predict_proba(Xs)[:, 1]
            resb = sub[['sport', 'stat', 'et_date', 'name_key', 'line', 'block']].copy()
            resb['p_learned_b'] = pb
            resb.to_parquet(outb)
            log(f"B {cell} b{blk}: train {len(tr)} rows, scored {len(sub)}, {time.time()-t0:.0f}s")

def main():
    panel = pd.read_parquet(FR / 'panel_scored.parquet')
    ms = pd.read_parquet(FR / 'milestone_scored.parquet')
    nba = pd.read_parquet(FR / 'nba_features.parquet')
    skater = pd.read_parquet(FR / 'nhl_skater_features.parquet').rename(columns={'ewm_shifts': 'starter10'})
    goalie = pd.read_parquet(FR / 'nhl_goalie_features.parquet')
    nfl = pd.read_parquet(FR / 'nfl_features.parquet')

    plan = []
    for s in ['points', 'rebounds', 'assists', 'threes']:
        plan.append(('nba', s, nba, s, panel, PANEL_STARTS, None))
    for s in ['goals', 'points', 'sog', 'assists']:
        plan.append(('nhl', s, skater, s, panel, PANEL_STARTS, None))
    plan.append(('nhl', 'saves', goalie, 'saves', panel, PANEL_STARTS, None))
    for s in ['points', 'rebounds', 'assists']:
        plan.append(('nba_ms', f'{s}_10plus', nba, s, ms, MS_STARTS, None))
    for s in ['anytime_td', 'receptions', 'rec_yds', 'rush_yds', 'rush_att',
              'pass_yds', 'pass_comp', 'pass_att', 'pass_tds', 'interceptions']:
        plan.append(('nfl', s, nfl, NFL_COL[s], panel, PANEL_STARTS,
                     0.5 if s == 'anytime_td' else None))
    only = sys.argv[1] if len(sys.argv) > 1 else None
    for sport, stat, feats, col, scored, starts, fl in plan:
        if only and f"{sport}_{stat}" != only:
            continue
        run_cell(sport, stat, feats, col, scored, starts, fl)
    log('ALL DONE')

if __name__ == '__main__':
    main()
