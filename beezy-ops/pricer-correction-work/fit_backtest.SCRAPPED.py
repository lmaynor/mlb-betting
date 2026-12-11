"""SCRAPPED per RUL-20261129 (fourth follow-up): this tape-fitted haircut
(gamma/lambda/sg fit to Kalshi combo prints) is circular and must not be
used, cited as validation, or revived. Kept for provenance only. The live
prototype is corrected_pricer.py + kill_screen.py.
"""
#!/usr/bin/env python3
"""Fit the corrected pricer on a train slice of tape executions and backtest
on a held-out slice. Split is by combo ticker (sha256 parity) so the same
combo market never appears in both slices.

Primary test bed: executions excluding the top-2 tickers (478 rows, 146
tickers) per the tape-join memo. The full 1,043 (incl. the two dominant
9-10 leg NBA SGP tickers) is run as a sensitivity.

Fit target: market-implied joint YES probability from the first captured
trade, p_mkt = 1 - exec_no. Model (linear in log space):
  log p_corr = sum_f gamma_f * (sum of log p_leg over legs of family f)
               + lam * ( -max(0, n_legs - 2) ) + sg_log * same_game
fitted by least squares on log p_mkt. gamma_f is the per-leg shrinkage
exponent for family f; lam is the per-extra-leg haircut; sg_log <= 0 is the
same-game haircut.

Backtest quote: corrected NO fair + thin shade (2c fair<86c, 1c 86-92c,
0c >=93c). A historical execution is "print-compatible" (won) if our quote
is at or below the executed NO price. This is an upper bound on fills, not a
fill probability: the live test got zero fills even where the old ask was
print-compatible, because an ambient market print is not a fill offered to
our RFQ. The corrected pricer's claim is margin capture at non-negative
expected value under the corrected fair, plus breaker refusals where the
model and the market still disagree by >3c.
"""
import json, hashlib, math, collections, statistics, os
import numpy as np
import corrected_pricer as cp

HERE = os.path.dirname(os.path.abspath(__file__))
rows = [json.loads(l) for l in open(os.path.join(HERE, 'executions.jsonl'))]

cnt = collections.Counter(r['ticker'] for r in rows)
top2 = {t for t, _ in cnt.most_common(2)}
print('total executions', len(rows), '| top2 tickers', {t: cnt[t] for t in top2})

def split(rows_):
    tr, va = [], []
    for r in rows_:
        h = int(hashlib.sha256(r['ticker'].encode()).hexdigest(), 16)
        (tr if h % 2 == 0 else va).append(r)
    return tr, va

def design(rows_):
    fams = sorted({f for r in rows_ for f in r['leg_families']})
    X, y = [], []
    for r in rows_:
        fam_logsums = collections.defaultdict(float)
        for lg in r['legs']:
            if lg['p_leg'] and lg['p_leg'] > 0:
                fam_logsums[lg['family']] += math.log(lg['p_leg'])
        X.append([fam_logsums.get(f, 0.0) for f in fams]
                 + [-max(0, r['n_legs'] - 2), 1.0 if r['same_game'] else 0.0])
        p_mkt = min(max(1.0 - r['exec_no'], 0.001), 0.999)
        y.append(math.log(p_mkt))
    return np.array(X), np.array(y), fams

def fit(rows_):
    X, y, fams = design(rows_)
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    params = {'gamma_by_family': {}, 'gamma_global': 1.0, 'lam': 0.0, 'sg_factor': 1.0}
    gs = []
    for f, c in zip(fams, coef):
        g = float(min(max(c, 0.3), 3.5))
        params['gamma_by_family'][f] = g
        gs.append(g)
    params['gamma_global'] = float(statistics.median(gs)) if gs else 1.0
    params['lam'] = float(min(max(coef[-2], 0.0), 1.0))
    params['sg_factor'] = float(min(max(math.exp(coef[-1]), 0.05), 1.0))
    return params, fams, coef

def fair_no(r, params):
    return cp.corrected_no_fair(r['legs'], r['same_game'], params)

def evaluate(rows_, params, label):
    errs = []
    for r in rows_:
        fn = fair_no(r, params)
        if fn is not None:
            errs.append((fn - r['exec_no']) * 100.0)
    errs.sort()
    med = statistics.median(errs)
    mae = statistics.mean(abs(e) for e in errs)
    within3 = sum(1 for e in errs if abs(e) <= 3.0) / len(errs) * 100
    print(f'{label}: n={len(errs)} median fair-minus-exec {med:+.2f}c MAE {mae:.2f}c within3c {within3:.0f}%')
    return {'n': len(errs), 'median_err_c': med, 'mae_c': mae, 'within3_pct': within3}

def backtest(rows_, params, label):
    out = {'label': label, 'n': len(rows_), 'quoted': 0, 'breaker_refused': 0,
           'won': 0, 'won_margin_fair': [], 'won_giveup': [], 'segments': collections.defaultdict(lambda: [0, 0])}
    for r in rows_:
        fn = fair_no(r, params)
        if fn is None:
            continue
        seg_keys = []
        if r['n_legs'] >= 8: seg_keys.append('legs>=8')
        if r['n_legs'] <= 3: seg_keys.append('legs<=3')
        if r['same_game']: seg_keys.append('same_game')
        if r['ticker'] in top2: seg_keys.append('top2_ticker')
        if r['tier'] == 'B': seg_keys.append('tierB')
        q = cp.quote_no(r['legs'], r['same_game'], params, market_no_fair=r['exec_no'])
        if q is None:
            out['breaker_refused'] += 1
            for s in seg_keys: out['segments'][s][1] += 1
            continue
        price, fn2 = q
        out['quoted'] += 1
        won = price <= r['exec_no'] + 1e-9
        for s in seg_keys:
            out['segments'][s][0] += 1
            if won: out['segments'][s][1] += 0  # placeholder, wins counted below separately
        if won:
            out['won'] += 1
            out['won_margin_fair'].append((price - fn2) * 100.0)
            out['won_giveup'].append((r['exec_no'] - price) * 100.0)
            for s in seg_keys: out['segments'][s][1] += 1 if False else 0
    seg_wins = collections.defaultdict(int); seg_tot = collections.defaultdict(int)
    for r in rows_:
        fn = fair_no(r, params)
        if fn is None: continue
        q = cp.quote_no(r['legs'], r['same_game'], params, market_no_fair=r['exec_no'])
        if q is None: continue
        price, _ = q
        keys = []
        if r['n_legs'] >= 8: keys.append('legs>=8')
        if r['n_legs'] <= 3: keys.append('legs<=3')
        if r['same_game']: keys.append('same_game')
        if r['ticker'] in top2: keys.append('top2_ticker')
        if r['tier'] == 'B': keys.append('tierB')
        for s in keys:
            seg_tot[s] += 1
            if price <= r['exec_no'] + 1e-9: seg_wins[s] += 1
    out['seg_wins'] = dict(seg_wins); out['seg_tot'] = dict(seg_tot)
    wm = out['won_margin_fair']; wg = out['won_giveup']
    print(f"{label}: quoted {out['quoted']}/{out['n']} (breaker refused {out['breaker_refused']}) "
          f"print-compatible {out['won']} = {out['won']/max(out['quoted'],1)*100:.0f}% of quoted")
    if wm:
        print(f"   won fills: margin vs corrected fair median {statistics.median(wm):+.2f}c mean {statistics.mean(wm):+.2f}c | "
              f"give-up vs exec print median {statistics.median(wg):.2f}c p90 {sorted(wg)[int(0.9*len(wg))]:.2f}c max {max(wg):.2f}c")
    for s in sorted(seg_tot):
        print(f"   segment {s}: {seg_wins[s]}/{seg_tot[s]} print-compatible")
    return out

def baseline(rows_, label):
    # Original pricer estimate: submitted = bar + 4.0c median thin uplift (tape memo).
    won = sum(1 for r in rows_ if r['no_bid'] * 100 + 4.0 <= r['exec_no'] * 100 + 1e-9)
    margins = [(r['exec_no'] * 100 - (r['no_bid'] * 100 + 4.0)) for r in rows_ if r['no_bid'] * 100 + 4.0 <= r['exec_no'] * 100 + 1e-9]
    print(f'{label} BASELINE (bar+4c): print-compatible {won}/{len(rows_)} = {won/len(rows_)*100:.0f}%, median give-up {statistics.median(margins):.2f}c')

results = {}
for name, pop in [('EX-TOP2 (primary)', [r for r in rows if r['ticker'] not in top2]),
                  ('ALL (sensitivity)', rows)]:
    tr, va = split(pop)
    params, fams, coef = fit(tr)
    print(f"\n=== {name}: train {len(tr)} / validation {len(va)} ===")
    print('gammas:', {f: round(g, 3) for f, g in params['gamma_by_family'].items()},
          '| global', round(params['gamma_global'], 3), '| lam', round(params['lam'], 4),
          '| sg_factor', round(params['sg_factor'], 3))
    evaluate(tr, params, f'{name} train fair-vs-exec')
    ev = evaluate(va, params, f'{name} validation fair-vs-exec')
    baseline(va, f'{name} validation')
    bt = backtest(va, params, f'{name} validation backtest (with breaker)')
    # no-breaker variant
    import copy
    nb = 0; nbw = 0
    for r in va:
        q = cp.quote_no(r['legs'], r['same_game'], params, market_no_fair=None)
        if q:
            nb += 1
            if q[0] <= r['exec_no'] + 1e-9: nbw += 1
    print(f'{name} validation backtest (NO breaker): quoted {nb}, print-compatible {nbw} = {nbw/max(nb,1)*100:.0f}%')
    results[name] = {'params': params, 'validation': ev,
                     'backtest': {k: v for k, v in bt.items() if k not in ('won_margin_fair', 'won_giveup', 'segments')}}
    if name.startswith('EX-TOP2'):
        json.dump(params, open(os.path.join(HERE, 'fitted_params_extop2.json'), 'w'), indent=2)

json.dump(results, open(os.path.join(HERE, 'fit_results.json'), 'w'), indent=2, default=str)
print('\nwrote fitted_params_extop2.json + fit_results.json')
