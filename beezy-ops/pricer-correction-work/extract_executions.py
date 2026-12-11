#!/usr/bin/env python3
"""Extract executed admitted fires from the clean-24h tape (tape2/) with full
pricer internals: per-leg probabilities, joint estimates, bar NO price, and the
first captured trade NO price on the same combo market within 300s.
Read-only over ~/workspace/beezy/tape-join-work/tape2. Output: executions.jsonl
(one row per executed fire) + fires_summary.json (all fires, for denominators).
"""
import json, glob, collections, datetime, math, os

SRC = os.path.expanduser('~/workspace/beezy/tape-join-work/tape2')
OUT = os.path.dirname(os.path.abspath(__file__))
W0 = datetime.datetime(2026, 11, 28, 6, 58, tzinfo=datetime.timezone.utc).timestamp()
W1 = datetime.datetime(2026, 11, 29, 6, 58, tzinfo=datetime.timezone.utc).timestamp()

def iso2ep(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()

rfq_legset, legset_traded, trades = {}, collections.defaultdict(set), {}
followups_by_rfq = collections.defaultdict(list)
fires = []
for fn in sorted(glob.glob(os.path.join(SRC, '*/*.jsonl'))):
    for line in open(fn):
        try:
            r = json.loads(line)
        except Exception:
            continue
        k = r.get('kind')
        if k == 'rfq':
            rid = r.get('rfq_id')
            legs = (r.get('rfq') or {}).get('mve_selected_legs') or []
            if rid and legs:
                rfq_legset[rid] = frozenset((str(x.get('market_ticker')), str(x.get('side'))) for x in legs)
            if r.get('disposition') == 'ADMITTED_FIRE' and isinstance(r.get('no_bid'), (int, float)) \
                    and r['no_bid'] > 0 and W0 <= (r.get('ts') or 0) < W1:
                fires.append(r)
        elif k == 'followup':
            rid = r.get('rfq_id')
            for tr in r.get('trades') or []:
                tid = tr.get('trade_id')
                if not tid or 'no_price_dollars' not in tr:
                    continue
                if tid not in trades:
                    try:
                        trades[tid] = (tr.get('ticker'), iso2ep(tr['created_time']), float(tr['no_price_dollars']))
                    except Exception:
                        continue
                followups_by_rfq[rid].append(tid)
                ls = rfq_legset.get(rid)
                if ls:
                    legset_traded[ls].add(tr.get('ticker'))

by_ticker = collections.defaultdict(list)
for tid, (tk, ep, np_) in trades.items():
    by_ticker[tk].append((ep, np_, tid))
for tk in by_ticker:
    by_ticker[tk].sort()

def trades_in(tickers, t0, t1):
    out = []
    for tk in tickers:
        for ep, np_, tid in by_ticker.get(tk, []):
            if t0 <= ep <= t1:
                out.append((ep, np_, tid, tk))
    out.sort()
    return out

rows = []
n_resolved = 0
for f in fires:
    ls = rfq_legset.get(f.get('rfq_id'))
    if not ls:
        continue
    tk = legset_traded.get(ls, set())
    if tk:
        n_resolved += 1
    w = trades_in(tk, f['ts'], f['ts'] + 300.0) if tk else []
    if not w:
        continue
    legs = f.get('legs') or []
    prod_leg = 1.0
    prod_max = 1.0
    fam_count = collections.Counter()
    sports = collections.Counter()
    games = set()
    for lg in legs:
        p = lg.get('p_leg')
        if isinstance(p, (int, float)) and p > 0:
            prod_leg *= p
        pm = lg.get('p_max')
        if isinstance(pm, (int, float)) and pm > 0:
            prod_max *= pm
        fam_count[lg.get('family') or 'UNKNOWN'] += 1
        sports[lg.get('sport') or 'unknown'] += 1
        if lg.get('game_key'):
            games.add(lg['game_key'])
    notes = f.get('notes') or {}
    rows.append({
        'rfq_id': f.get('rfq_id'),
        'ts': f['ts'],
        'tier': f.get('fire_tier'),
        'family': f.get('family'),
        'ticker': w[0][3],
        'exec_no': w[0][1],
        'exec_delay_sec': w[0][0] - f['ts'],
        'n_trades_window': len(w),
        'no_bid': f['no_bid'],
        'p_yes_cons': f.get('p_yes_cons'),
        'p_yes_true': f.get('p_yes_true'),
        'prod_leg': prod_leg,
        'prod_max': prod_max,
        'n_legs': f.get('n_legs') or len(ls),
        'n_priced': notes.get('n_priced'),
        'n_unpriced': notes.get('n_unpriced'),
        'same_game': bool(notes.get('same_game')),
        'n_games': len(games),
        'leg_families': dict(fam_count),
        'leg_sports': dict(sports),
        'ev_per_contract': f.get('ev_per_contract'),
        'legs': [{'p_leg': lg.get('p_leg'), 'family': lg.get('family'), 'sport': lg.get('sport'),
                  'stat': lg.get('stat'), 'side': lg.get('side'), 'game_key': lg.get('game_key'),
                  'assumed_leg': lg.get('assumed_leg'), 'pricing_source': lg.get('pricing_source')}
                 for lg in legs],
    })

with open(os.path.join(OUT, 'executions.jsonl'), 'w') as fh:
    for r in rows:
        fh.write(json.dumps(r) + '\n')
json.dump({'fires': len(fires), 'resolved': n_resolved, 'executed': len(rows)},
          open(os.path.join(OUT, 'fires_summary.json'), 'w'), indent=2)
print('fires', len(fires), 'resolved', n_resolved, 'executed rows', len(rows))
print('tickers', len({r['ticker'] for r in rows}))
