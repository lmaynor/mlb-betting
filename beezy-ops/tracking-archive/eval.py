import pandas as pd, numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss

df = pd.read_parquet('shot_features.parquet')
df['date'] = pd.to_datetime(df['date'])
dates = np.sort(df['date'].unique())
cut = dates[int(len(dates) * 0.6)]
tr_all = df[df['date'] <= cut]; te_all = df[df['date'] > cut]
tr = tr_all.dropna(subset=['def_dist']); te = te_all.dropna(subset=['def_dist'])
print(f'split cut {pd.Timestamp(cut).date()}: train games {tr_all.game.nunique()} test games {te_all.game.nunique()}')
print(f'matched shots: train {len(tr)} test {len(te)} (all test shots {len(te_all)})')

zones = sorted(df['zone'].unique())
# baseline: smoothed zone make% from ALL train shots (zone prior does not need tracking)
prior = tr_all.groupby('zone')['made'].agg(['mean', 'count'])
gm = tr_all['made'].mean()
def zone_pred(d):
    return d['zone'].map(lambda z: (prior.loc[z, 'mean'] * prior.loc[z, 'count'] + gm * 50) / (prior.loc[z, 'count'] + 50) if z in prior.index else gm)
p_base_all = zone_pred(te_all)
p_base = zone_pred(te)

def calib_slope(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    X = np.log(p / (1 - p)).reshape(-1, 1)
    m = LogisticRegression(C=1e6, solver='lbfgs').fit(X, y)
    return float(m.coef_[0][0]), float(m.intercept_[0])

def report(tag, y, p):
    y = np.asarray(y, dtype=float); p = np.asarray(p, dtype=float)
    print(f'{tag}: n={len(y)} logloss={log_loss(y, p):.4f} slope={calib_slope(y, p)[0]:.3f} brier={np.mean((y-p)**2):.4f}')

report('zone-only | matched test', te['made'], p_base)
report('zone-only | ALL test', te_all['made'], p_base_all)

# augmented: zone dummies + defender distance (+ sq, + interaction with 3pt)
def feats(d):
    Z = np.zeros((len(d), len(zones)))
    for i, z in enumerate(zones): Z[d['zone'] == z, i] = 1
    dd = d['def_dist'].to_numpy()
    return np.column_stack([Z, dd, dd**2, dd * d['three'].to_numpy()])
Xtr, Xte = feats(tr), feats(te)
m = LogisticRegression(C=1.0, max_iter=1000).fit(Xtr, tr['made'])
p_aug = m.predict_proba(Xte)[:, 1]
report('zone+defdist | matched test', te['made'], p_aug)
print('defdist coef:', m.coef_[0][-3:], '(dd, dd^2, dd x three)')
# def_dist descriptive: make% by distance band (test)
te2 = te.assign(band=pd.cut(te['def_dist'], [0, 2, 4, 6, 10, 30]))
print(te2.groupby('band', observed=True)['made'].agg(['mean', 'count']))
