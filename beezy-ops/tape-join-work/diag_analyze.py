import json, math, statistics, collections

def med(xs):
    return statistics.median(xs) if xs else None

def q(xs, p):
    if not xs:
        return None
    xs = sorted(xs)
    i = min(len(xs) - 1, max(0, int(round(p * (len(xs) - 1)))))
    return xs[i]

def enrich(r):
    legs = r['legs']
    prod_true = 1.0
    prod_cons = 1.0
    ok = True
    for lg in legs:
        if lg['p_leg'] is None or lg['p_cons_yes'] is None:
            ok = False
            break
        prod_true *= lg['p_leg']
        pc = lg['p_cons_yes'] if lg['side'] == 'yes' else 1.0 - lg['p_cons_yes']
        prod_cons *= pc
    r['prod_true'] = prod_true if ok else None
    r['prod_cons'] = prod_cons if ok else None
    r['k_priced'] = len(legs)
    sports = collections.Counter(lg['sport'] for lg in legs)
    r['sport_mix'] = '+'.join(sorted(sports)) if sports else '?'
    r['dominant_sport'] = sports.most_common(1)[0][0] if sports else '?'
    r['n_games'] = len(set(lg['game_key'] for lg in legs if lg['game_key']))
    r['n_assumed'] = sum(1 for lg in legs if lg['assumed'])
    if r['executed'] and r['exec_no'] is not None:
        r['gap_bar'] = (r['exec_no'] - r['no_bid']) * 100.0
        r['gap_sub'] = r['gap_bar'] - 4.0
        r['q_mkt'] = 1.0 - r['exec_no']
    return r

def summarize(rows, label):
    ex = [r for r in rows if r['executed'] and r.get('prod_true')]
    print(f'\n##### {label}: fires={len(rows)} executed_with_legs={len(ex)}')
    if not ex:
        return
    gaps = [r['gap_bar'] for r in ex]
    print(f'gap vs bar (c): median {med(gaps):.2f} p25 {q(gaps,0.25):.2f} p75 {q(gaps,0.75):.2f}')

    def table(keyfn, name, minn=8):
        groups = collections.defaultdict(list)
        for r in ex:
            groups[keyfn(r)].append(r)
        print(f'-- by {name} --')
        for k in sorted(groups, key=lambda x: str(x)):
            g = groups[k]
            if len(g) < minn:
                print(f'  {k}: n={len(g)} (below min, skipped)')
                continue
            gb = [r['gap_bar'] for r in g]
            print(f'  {k}: n={len(g)} gap_bar med {med(gb):+.2f}c p25 {q(gb,0.25):+.2f} p75 {q(gb,0.75):+.2f}')

    table(lambda r: r['k_priced'] if r['k_priced'] <= 5 else (6 if r['k_priced'] <= 7 else (8 if r['k_priced'] <= 9 else 10)), 'priced leg count (binned: <=5 exact, 6-7, 8-9, 10+)')
    table(lambda r: r['dominant_sport'], 'dominant sport')
    table(lambda r: r['family'], 'combo family')
    table(lambda r: r['tier'], 'tier')
    table(lambda r: bool(r['same_game']), 'same_game')
    table(lambda r: r['n_unpriced'] or 0, 'n_unpriced')

    # probability space
    print('-- probability space (executed, Tier A only for clean read) --')
    for tier in ('A', 'B'):
        g = [r for r in ex if r['tier'] == tier and r['q_mkt'] > 0 and r['p_yes_true'] and r['p_yes_true'] > 0]
        if len(g) < 8:
            print(f'  tier {tier}: n={len(g)} too small')
            continue
        ratios = [r['q_mkt'] / r['p_yes_true'] for r in g]
        perleg = [ (r['q_mkt'] / r['p_yes_true']) ** (1.0 / r['k_priced']) for r in g]
        print(f'  tier {tier}: n={len(g)} market/model joint ratio med {med(ratios):.3f} p25 {q(ratios,0.25):.3f} p75 {q(ratios,0.75):.3f} | implied per-leg factor med {med(perleg):.3f} p25 {q(perleg,0.25):.3f} p75 {q(perleg,0.75):.3f}')

    # per-leg factor by leg count (Tier A)
    print('-- implied per-leg factor by priced leg count (Tier A) --')
    gA = [r for r in ex if r['tier'] == 'A' and r['q_mkt'] > 0 and r['p_yes_true'] and r['p_yes_true'] > 0]
    byk = collections.defaultdict(list)
    for r in gA:
        byk[r['k_priced']].append(r)
    for k in sorted(byk):
        g = byk[k]
        if len(g) < 8:
            print(f'  k={k}: n={len(g)} (below min)')
            continue
        pl = [(r['q_mkt'] / r['p_yes_true']) ** (1.0 / k) for r in g]
        jr = [r['q_mkt'] / r['p_yes_true'] for r in g]
        print(f'  k={k}: n={len(g)} per-leg factor med {med(pl):.3f} | joint ratio med {med(jr):.3f} | model joint med {med([r["p_yes_true"] for r in g]):.4f} | mkt joint med {med([r["q_mkt"] for r in g]):.4f}')

    # log decomposition (Tier A): log q = log prod_cons + leg_adj + copula + residual
    print('-- log decomposition, Tier A executed --')
    g = [r for r in gA if r['prod_cons'] and r['prod_cons'] > 0]
    if len(g) >= 8:
        leg_adj = [math.log(r['prod_true'] / r['prod_cons']) for r in g]
        cop = [math.log(r['p_yes_true'] / r['prod_true']) for r in g]
        res = [math.log(r['q_mkt'] / r['p_yes_true']) for r in g]
        tot = [math.log(r['q_mkt'] / r['prod_cons']) for r in g]
        print(f'  n={len(g)}')
        print(f'  total log(mkt/cons-product): med {med(tot):+.3f}')
        print(f'  leg adj (true vs cons product): med {med(leg_adj):+.3f}  [per-leg med {med([a/r["k_priced"] for a,r in zip(leg_adj,g)]):+.4f}]')
        print(f'  copula/bound (p_yes_true vs true product): med {med(cop):+.3f}')
        print(f'  residual (mkt vs p_yes_true): med {med(res):+.3f}')
        # shares using medians of components on same rows, signed
        print(f'  check: components sum med {med(leg_adj)+med(cop)+med(res):+.3f} vs total med {med(tot):+.3f} (medians need not add exactly)')

    # copula adjustment by leg count and same_game (all Tier A fires, not just executed)
    print('-- pricer correlation adjustment log(p_yes_true/prod_true), Tier A ALL fires --')
    allA = [r for r in rows if r['tier'] == 'A' and r.get('prod_true') and r['p_yes_true'] and r['prod_true'] > 0]
    byk = collections.defaultdict(list)
    for r in allA:
        byk[r['k_priced']].append(math.log(r['p_yes_true'] / r['prod_true']))
    for k in sorted(byk):
        v = byk[k]
        if len(v) < 8:
            print(f'  k={k}: n={len(v)} (below min)')
            continue
        print(f'  k={k}: n={len(v)} med log-adj {med(v):+.3f} (x{math.exp(med(v)):.2f}) p25 {q(v,0.25):+.3f} p75 {q(v,0.75):+.3f}')
    sg = collections.defaultdict(list)
    for r in allA:
        sg[bool(r['same_game'])].append(math.log(r['p_yes_true'] / r['prod_true']))
    for k in sorted(sg):
        v = sg[k]
        print(f'  same_game={k}: n={len(v)} med log-adj {med(v):+.3f} (x{math.exp(med(v)):.2f})')

    # leg-level: p_true vs p_cons per leg, by family/stat
    print('-- leg level: log(p_true_side / p_cons_side) per leg, Tier A fires --')
    legrows = []
    for r in rows:
        if r['tier'] != 'A':
            continue
        for lg in r['legs']:
            if lg['p_cons_yes'] is None or lg['p_leg'] is None:
                continue
            pc = lg['p_cons_yes'] if lg['side'] == 'yes' else 1.0 - lg['p_cons_yes']
            if pc > 0 and lg['p_leg'] > 0:
                legrows.append((math.log(lg['p_leg'] / pc), lg, r))
    vals = [x[0] for x in legrows]
    print(f'  legs n={len(vals)} med log ratio {med(vals):+.4f} (x{math.exp(med(vals)):.4f}) p25 {q(vals,0.25):+.4f} p75 {q(vals,0.75):+.4f}')
    bystat = collections.defaultdict(list)
    for v, lg, r in legrows:
        bystat[(lg['sport'], lg['stat'])].append(v)
    for k in sorted(bystat, key=lambda x: -len(bystat[x])):
        v = bystat[k]
        if len(v) < 30:
            continue
        print(f'  {k}: n={len(v)} med {med(v):+.4f} (x{math.exp(med(v)):.4f})')

for path, label in (('diag_rows_clean.json', 'CLEAN 24H'), ('diag_rows_overnight.json', 'OVERNIGHT SPANS')):
    try:
        rows = [enrich(r) for r in json.load(open(path))]
    except FileNotFoundError:
        print(f'{path} missing')
        continue
    summarize(rows, label)
