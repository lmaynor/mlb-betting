import json, glob, collections, statistics, datetime
def iso2ep(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
rfq_legset, legset_traded, trades = {}, collections.defaultdict(set), {}
followups_by_rfq = collections.defaultdict(list)
fires = []
for fn in sorted(glob.glob('tape/*/*.jsonl')):
    for l in open(fn):
        try: r = json.loads(l)
        except Exception: continue
        k = r.get('kind')
        if k == 'rfq':
            rid = r.get('rfq_id'); legs = (r.get('rfq') or {}).get('mve_selected_legs') or []
            if rid and legs: rfq_legset[rid] = frozenset((str(x.get('market_ticker')), str(x.get('side'))) for x in legs)
            if r.get('disposition')=='ADMITTED_FIRE' and isinstance(r.get('no_bid'),(int,float)) and r['no_bid']>0: fires.append(r)
        elif k == 'followup':
            rid = r.get('rfq_id')
            for tr in r.get('trades') or []:
                tid = tr.get('trade_id')
                if not tid or 'no_price_dollars' not in tr: continue
                if tid not in trades:
                    try: trades[tid] = (tr.get('ticker'), iso2ep(tr['created_time']), float(tr['no_price_dollars']), tr)
                    except Exception: continue
                followups_by_rfq[rid].append(tid)
                ls = rfq_legset.get(rid)
                if ls: legset_traded[ls].add(tr.get('ticker'))
by_ticker = collections.defaultdict(list)
for tid,(tk,ep,np_,raw) in trades.items(): by_ticker[tk].append((ep,np_,tid))
for tk in by_ticker: by_ticker[tk].sort()
def trades_in(tickers,t0,t1):
    out=[]
    for tk in tickers:
        for ep,np_,tid in by_ticker.get(tk,[]):
            if t0<=ep<=t1: out.append((ep,np_,tid,tk))
    out.sort(); return out

ex_rows=[]
for f in fires:
    ls = rfq_legset.get(f.get('rfq_id'))
    if not ls: continue
    tk = legset_traded.get(ls,set())
    if not tk: continue
    w = trades_in(tk, f['ts'], f['ts']+300.0)
    if w: ex_rows.append((f, ls, w))
print('executed fires:', len(ex_rows))
bycombo = collections.Counter(); byd = collections.defaultdict(list)
for f, ls, w in ex_rows:
    bycombo[w[0][3]] += 1; byd[w[0][3]].append(w[0][1]*100 - f['no_bid']*100)
print('distinct traded tickers among executed:', len(bycombo))
for tk, n in bycombo.most_common(8):
    print(f'  {tk[:64]} n={n} median diff {statistics.median(byd[tk]):+.2f}c')
print('distinct leg sets among executed:', len({ls for _,ls,_ in ex_rows}))
print('leg-count dist:', collections.Counter(len(ls) for _,ls,_ in ex_rows))
# raw examples
for f, ls, w in ex_rows[:3]:
    print('\nEXAMPLE fire:', f['rfq_id'][:8], 'no_bid', f['no_bid'], 'fire_tier', f.get('fire_tier'), 'legs', sorted(ls))
    print('  first trades:', [(round(x[1]*100,2), x[3][:44], round(x[0]-f['ts'],1)) for x in w[:3]])
# own-followup diffs, fixed indexing
own_diffs=[]
for f, ls, w in ex_rows:
    own = sorted([trades[t] for t in followups_by_rfq.get(f.get('rfq_id'),[]) if t in trades], key=lambda x: x[1])
    own_in = [o for o in own if f['ts']-1 <= o[1] <= f['ts']+300.0]
    if own_in: own_diffs.append(own_in[0][2]*100 - f['no_bid']*100)
if own_diffs: print(f'\nown-followup first-trade diff: median {statistics.median(own_diffs):+.2f}c n={len(own_diffs)} p25 {sorted(own_diffs)[len(own_diffs)//4]:+.1f} p75 {sorted(own_diffs)[3*len(own_diffs)//4]:+.1f}')
# diff vs price level
import math
buckets = collections.defaultdict(list)
for f, ls, w in ex_rows: buckets[int(f['no_bid']*10)].append(w[0][1]*100 - f['no_bid']*100)
print('\ndiff by no_bid bucket (0.1 steps):')
for b in sorted(buckets): print(f'  no_bid ~{b/10:.1f}: n={len(buckets[b])} median diff {statistics.median(buckets[b]):+.2f}c')
