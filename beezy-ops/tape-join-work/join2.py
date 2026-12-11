import json, glob, collections, statistics, datetime

def iso2ep(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()

quotes = json.load(open('quotes.json'))
uplift = [q['price_cents']-q['bar_price_cents'] for q in quotes if q['price_cents'] is not None and q['bar_price_cents'] is not None]
print(f'thin uplift (submitted-bar) from {len(uplift)} banked quotes: median {statistics.median(uplift):+.1f}c mean {statistics.mean(uplift):+.2f}c range {min(uplift):+.0f}..{max(uplift):+.0f}')

rfq_legset, rfq_rec = {}, {}
legset_traded = collections.defaultdict(set)
trades = {}
followups_by_rfq = collections.defaultdict(list)
fires = []
for fn in sorted(glob.glob('tape/*/*.jsonl')):
    for l in open(fn):
        try: r = json.loads(l)
        except Exception: continue
        k = r.get('kind')
        if k == 'rfq':
            rid = r.get('rfq_id'); payload = r.get('rfq') or {}
            legs = payload.get('mve_selected_legs') or []
            if rid and legs:
                ls = frozenset((str(x.get('market_ticker')), str(x.get('side'))) for x in legs)
                rfq_legset[rid] = ls
            if rid: rfq_rec[rid] = r
            if r.get('disposition') == 'ADMITTED_FIRE':
                fires.append(r)
        elif k == 'followup':
            rid = r.get('rfq_id')
            for tr in r.get('trades') or []:
                tid = tr.get('trade_id')
                if not tid or 'no_price_dollars' not in tr: continue
                if tid not in trades:
                    try: trades[tid] = (tr.get('ticker'), iso2ep(tr['created_time']), float(tr['no_price_dollars']))
                    except Exception: continue
                followups_by_rfq[rid].append(tid)
                ls = rfq_legset.get(rid)
                if ls: legset_traded[ls].add(tr.get('ticker'))
print(f'ADMITTED_FIRE records in spans: {len(fires)}')
print('fire fields check:', {k: fires[0].get(k) for k in ('tier','fire_tier','no_bid','ts','created_ts','in_denominator')} if fires else None)
print('fire tier dist:', collections.Counter((f.get('tier'), f.get('fire_tier')) for f in fires).most_common(6))
nb = [f['no_bid'] for f in fires if isinstance(f.get('no_bid'), (int,float)) and f['no_bid']>0]
print(f'fires with no_bid>0: {len(nb)}/{len(fires)}')

by_ticker = collections.defaultdict(list)
for tid,(tk,ep,np_) in trades.items(): by_ticker[tk].append((ep,np_,tid))
for tk in by_ticker: by_ticker[tk].sort()

def trades_in(tickers, t0, t1):
    out=[]
    for tk in tickers:
        for ep,np_,tid in by_ticker.get(tk,[]):
            if t0 <= ep <= t1: out.append((ep,np_,tid,tk))
    out.sort(); return out

# ---- Direct join for the ONE matched quote ----
q = [x for x in quotes if x['rfq_id']=='bf8e265f-2f6d-463e-8162-669037df8bf5'][0]
ls = rfq_legset.get(q['rfq_id'])
tk = legset_traded.get(ls,set()) if ls else set()
w = trades_in(tk, q['ts'], q['window_end'])
print(f"\nDIRECT n=1: quote {q['quote_id'][:8]} tier {q['tier']} our NO {q['price_cents']}c window {q['window_end']-q['ts']:.0f}s traded_tickers={sorted(tk)}")
print(f"  own followup present: {q['rfq_id'] in followups_by_rfq} | trades on combo in live window: {len(w)}", [(round(x[1]*100,1), x[3][:30]) for x in w])

# ---- Proxy: recorder ADMITTED_FIRE RFQs ----
rows=[]
for f in fires:
    rid = f.get('rfq_id'); ls = rfq_legset.get(rid)
    if not ls: continue
    t0 = f.get('ts')
    if not isinstance(t0,(int,float)): continue
    tickers = legset_traded.get(ls,set())
    w = trades_in(tickers, t0, t0+300.0) if tickers else []
    own = [trades[t] for t in followups_by_rfq.get(rid,[]) if t in trades]
    rows.append({'rid': rid, 'tier': f.get('tier') or f.get('fire_tier'), 'no_bid': f.get('no_bid'),
                 'resolved': len(tickers)>0, 'executed': len(w)>0, 'n_trades': len(w),
                 'first_diff': (w[0][1]*100 - f['no_bid']*100) if (w and isinstance(f.get('no_bid'),(int,float)) and f['no_bid']>0) else None,
                 'own_fu_exec': len(own)>0})
print(f'\nproxy rows (fires with leg set): {len(rows)}')
def rep(name, rs):
    res=[r for r in rs if r['resolved']]; ex=[r for r in res if r['executed']]
    rate = len(ex)/len(res)*100 if res else float('nan')
    fd = [r['first_diff'] for r in ex if r['first_diff'] is not None]
    print(f'{name}: n={len(rs)} resolved={len(res)} executed={len(ex)} rate={rate:.1f}% own_fu_exec={sum(1 for r in rs if r["own_fu_exec"])}' + (f' | median first-trade diff vs bar: {statistics.median(fd):+.2f}c (n={len(fd)})' if fd else ''))
rep('PROXY ALL', rows)
rep('PROXY Tier A', [r for r in rows if r['tier']=='A'])
rep('PROXY Tier B', [r for r in rows if r['tier']=='B'])
json.dump(rows, open('proxy_rows.json','w'))
