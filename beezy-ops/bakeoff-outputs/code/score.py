"""RES-16 bake-off: assemble predictions, walk-forward blends, metrics, verdicts.

Primary: production served vs learned-blended vs market, identical rows,
blocks after the calibration seed. Blend weight fit per block on earlier
blocks only (grid 0.00-1.00 step 0.01, minimize log-loss) — the RES-14
procedure. Secondary: raw legs head-to-head on all blocks. Variant (b)
reported descriptively on the rows where it exists.
"""
import json
import numpy as np
import pandas as pd
from pathlib import Path

B = Path('/home/hatch/workspace/beezy')
FR = B / 'bakeoff-outputs/frames'
PRED = B / 'bakeoff-outputs/predictions'
PRED_B = B / 'bakeoff-outputs/predictions_b'
OUT = B / 'bakeoff-outputs'

def ll(p, y):
    p = np.clip(p, 0.001, 0.999)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def ece(p, y, bins=10):
    p = np.asarray(p); y = np.asarray(y)
    edges = np.linspace(0, 1, bins + 1)
    tot = 0.0
    for i in range(bins):
        m = (p >= edges[i]) & (p < edges[i + 1] if i < bins - 1 else p <= edges[i + 1])
        if m.sum():
            tot += m.mean() * abs(y[m].mean() - p[m].mean())
    return tot

def clustered_ci(df, diff_col, date_col='et_date'):
    g = df.groupby(date_col)[diff_col].mean()
    T = len(g)
    if T < 2:
        return float(g.mean()) if T == 1 else np.nan, np.nan, np.nan, T
    se = g.std(ddof=1) / np.sqrt(T)
    return float(g.mean()), float(g.mean() - 1.96 * se), float(g.mean() + 1.96 * se), T

def verdict(lo, hi):
    if pd.isna(lo): return 'UNDETERMINED'
    if lo > 0: return 'LEARNED WINS'
    if hi < 0: return 'PRODUCTION WINS'
    return 'TIE'

def fit_c(p_learned, p_market, y):
    best_c, best_v = 0.0, np.inf
    for c in np.arange(0, 1.001, 0.01):
        v = ll(c * p_learned + (1 - c) * p_market, y).mean()
        if v < best_v: best_v, best_c = v, c
    return best_c

def load_preds(folder, colname):
    parts = []
    for f in sorted(folder.glob('*.parquet')):
        parts.append(pd.read_parquet(f))
    if not parts: return None
    d = pd.concat(parts, ignore_index=True)
    return d.rename(columns={d.columns[-1]: colname}) if colname not in d else d

def score_cell(df, seed_block):
    df = df.sort_values(['block', 'et_date']).copy()
    df['ll_prod'] = ll(df['p_prod'], df['outcome'])
    df['ll_mkt'] = ll(df['p_market'], df['outcome'])
    df['ll_raw_prod'] = ll(df['p_model'], df['outcome'])
    df['ll_raw_learned'] = ll(df['p_learned'], df['outcome'])
    # raw head-to-head, all blocks
    df['d_raw'] = df['ll_raw_prod'] - df['ll_raw_learned']
    m_raw, lo_raw, hi_raw, T_raw = clustered_ci(df, 'd_raw')
    # primary: walk-forward blend, scored blocks after seed
    df['p_learned_blend'] = np.nan; df['c_used'] = np.nan
    blocks = sorted(df['block'].unique())
    for blk in blocks:
        if blk == seed_block: continue
        fit_rows = df[df['block'] < blk]
        c = fit_c(fit_rows['p_learned'].to_numpy(), fit_rows['p_market'].to_numpy(),
                  fit_rows['outcome'].to_numpy())
        m = df['block'] == blk
        df.loc[m, 'p_learned_blend'] = c * df.loc[m, 'p_learned'] + (1 - c) * df.loc[m, 'p_market']
        df.loc[m, 'c_used'] = c
    prim = df[df['p_learned_blend'].notna()].copy()
    prim['ll_learned_blend'] = ll(prim['p_learned_blend'], prim['outcome'])
    prim['d_prim'] = prim['ll_prod'] - prim['ll_learned_blend']
    m_p, lo_p, hi_p, T_p = clustered_ci(prim, 'd_prim')
    r = {
        'n_primary': len(prim), 'dates_primary': T_p,
        'll_prod': prim['ll_prod'].mean(), 'll_learned_blend': prim['ll_learned_blend'].mean(),
        'll_market': prim['ll_mkt'].mean(),
        'ece_prod': ece(prim['p_prod'], prim['outcome']),
        'ece_learned_blend': ece(prim['p_learned_blend'], prim['outcome']),
        'ece_market': ece(prim['p_market'], prim['outcome']),
        'delta_ll': m_p, 'ci_lo': lo_p, 'ci_hi': hi_p, 'verdict': verdict(lo_p, hi_p),
        'c_by_block': {int(k): float(v) for k, v in prim.groupby('block')['c_used'].first().items()},
        'n_raw': len(df), 'll_raw_prod': df['ll_raw_prod'].mean(),
        'll_raw_learned': df['ll_raw_learned'].mean(),
        'ece_raw_prod': ece(df['p_model'], df['outcome']),
        'ece_raw_learned': ece(df['p_learned'], df['outcome']),
        'delta_raw': m_raw, 'ci_raw_lo': lo_raw, 'ci_raw_hi': hi_raw,
        'verdict_raw': verdict(lo_raw, hi_raw),
    }
    if 'p_learned_b' in df and df['p_learned_b'].notna().any():
        b = df[df['p_learned_b'].notna()]
        r['n_b'] = len(b)
        r['ll_b'] = ll(b['p_learned_b'], b['outcome']).mean()
        r['ll_prod_on_b'] = b['ll_prod'].mean()
        r['ll_market_on_b'] = b['ll_mkt'].mean()
        r['ece_b'] = ece(b['p_learned_b'], b['outcome'])
    return r

def main():
    panel = pd.read_parquet(FR / 'panel_scored.parquet')
    ms = pd.read_parquet(FR / 'milestone_scored.parquet')
    scored = pd.concat([panel, ms], ignore_index=True)
    pa = load_preds(PRED, 'p_learned')
    pb = load_preds(PRED_B, 'p_learned_b')
    key = ['sport', 'stat', 'et_date', 'name_key', 'line', 'block']
    d = scored.merge(pa, on=key, how='inner') if pa is not None else scored.iloc[0:0]
    if pb is not None:
        d = d.merge(pb, on=key, how='left')
    rows = []
    for (sport, stat), g in d.groupby(['sport', 'stat']):
        seed = 1
        r = score_cell(g, seed)
        r.update({'sport': sport, 'stat': stat})
        rows.append(r)
        print(sport, stat, r['verdict'], f"n={r['n_primary']}",
              f"dLL={r['delta_ll']:+.4f} [{r['ci_lo']:+.4f},{r['ci_hi']:+.4f}]",
              f"raw={r['verdict_raw']}", flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(OUT / 'results.csv', index=False)
    with open(OUT / 'results.json', 'w') as f:
        json.dump(rows, f, indent=1, default=str)
    print(res['verdict'].value_counts().to_dict())

if __name__ == '__main__':
    main()
