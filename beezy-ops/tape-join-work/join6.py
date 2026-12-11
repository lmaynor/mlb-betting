import json, glob, collections, statistics, datetime
def iso2ep(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
W0 = datetime.datetime(2026,11,28,6,58,tzinfo=datetime.timezone.utc).timestamp()
W1 = datetime.datetime(2026,11,29,6,58,tzinfo=datetime.timezone.utc).timestamp()
rfq_legset, legset_traded, trades = {}, collections.defaultdict(set), {}
followups_by_rfq = collections.defaultdict(list)
fires = []
nfu = 0
for fn in sorted(glob.glob('tape2/*/*.jsonl')):
    for l in open(fn):
        try: r = json.loads(l)
        except Exception: continue
        k = r.get('kind')
        if k == 'rfq':
            rid = r.get('rfq_id'); legs = (r.get('rfq') or {}).get('mve_selected_legs') or []
            if rid and legs: rfq_legset[rid] = frozenset((str(x.get('market_ticker')), str(x.get('side'))) for x in legs)
            if r.get('disposition')=='ADMITTED_FIRE' and isinstance(r.get('no_bid'),(int,float)) and r['no_bid']>0 and W0 <= (r.get('ts') or 0) < W1:
                fires.append(r)
        elif k == 'followup':
            nfu += 1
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
print(f'clean-window fires: {len(fires)} | followup records scanned: {nfu} | unique trades: {len(trades)}')
by_ticker = collections.defaultdict(list)
for tid,(tk,ep,np_) in trades.items(): by_ticker[tk].append((ep,np_,tid))
for tk in by_ticker: by_ticker[tk].sort()
def trades_in(tickers,t0,t1):
    out=[]
    for tk in tickers:
        for ep,np_,tid in by_ticker.get(tk,[]):
            if t0<=ep<=t1: out.append((ep,np_,tid,tk))
    out.sort(); return out
rows=[]
for f in fires:
    ls = rfq_legset.get(f.get('rfq_id'))
    if not ls: continue
    tk = legset_traded.get(ls,set())
    w = trades_in(tk, f['ts'], f["ts"]+120.0) if tk else []
    own = sorted([trades[t] for t in followups_by_rfq.get(f.get('rfq_id'),[]) if t in trades], key=lambda x: x[1])
    own_in = [o for o in own if f['ts']-1 <= o[1] <= f["ts"]+120.0]
    rows.append({'tier': f.get('fire_tier'), 'no_bid': f['no_bid'], 'resolved': len(tk)>0,
                 'executed': len(w)>0, 'ticker': w[0][3] if w else None,
                 'diff': (w[0][1]*100 - f['no_bid']*100) if w else None,
                 'own_exec': len(own_in)>0})
def rep(name, rs):
    res=[r for r in rs if r['resolved']]; ex=[r for r in res if r['executed']]
    alln = len(rs); own_n = sum(1 for r in rs if r['own_exec'])
    print(f'{name}: fires={alln} resolved={len(res)} executed={len(ex)} rate_resolved={len(ex)/len(res)*100 if res else float("nan"):.1f}% rate_floor_all={len(ex)/alln*100 if alln else float("nan"):.1f}% own_fu_exec_rate={own_n/alln*100 if alln else float("nan"):.1f}%')
    if ex:
        ds = sorted(r['diff'] for r in ex)
        print(f'   diff vs bar: median {statistics.median(ds):+.2f}c p25 {ds[len(ds)//4]:+.1f} p75 {ds[3*len(ds)//4]:+.1f} share>+2c {sum(1 for d in ds if d>2)/len(ds)*100:.0f}% share<=+1c {sum(1 for d in ds if d<=1)/len(ds)*100:.0f}%')
    return ex
ex = rep('CLEAN ALL', rows)
rep('CLEAN Tier A', [r for r in rows if r['tier']=='A'])
rep('CLEAN Tier B', [r for r in rows if r['tier']=='B'])
cnt = collections.Counter(r['ticker'] for r in ex)
print('executed concentration: distinct tickers', len(cnt), '| top5:', [(t[:40], n) for t,n in cnt.most_common(5)])
top2 = {t for t,_ in cnt.most_common(2)}
ex_rest = [r for r in ex if r['ticker'] not in top2]
if ex_rest:
    ds = sorted(r['diff'] for r in ex_rest)
    print(f'excluding top-2 tickers: executed={len(ex_rest)} median diff {statistics.median(ds):+.2f}c share>+2c {sum(1 for d in ds if d>2)/len(ds)*100:.0f}%')
json.dump(rows, open('proxy_rows_clean120.json','w'))
