import json, glob, collections, statistics, datetime
def iso2ep(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
rfq_legset, legset_traded, trades = {}, collections.defaultdict(set), {}
followups_by_rfq = collections.defaultdict(list)
groups = collections.defaultdict(list)
for fn in sorted(glob.glob('tape/*/*.jsonl')):
    for l in open(fn):
        try: r = json.loads(l)
        except Exception: continue
        k = r.get('kind')
        if k == 'rfq':
            rid = r.get('rfq_id'); legs = (r.get('rfq') or {}).get('mve_selected_legs') or []
            if rid and legs: rfq_legset[rid] = frozenset((str(x.get('market_ticker')), str(x.get('side'))) for x in legs)
            if isinstance(r.get('no_bid'),(int,float)) and r['no_bid']>0 and isinstance(r.get('ts'),(int,float)):
                groups[r.get('disposition')].append(r)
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
by_ticker = collections.defaultdict(list)
for tid,(tk,ep,np_) in trades.items(): by_ticker[tk].append((ep,np_,tid))
for tk in by_ticker: by_ticker[tk].sort()
def trades_in(tickers,t0,t1):
    out=[]
    for tk in tickers:
        for ep,np_,tid in by_ticker.get(tk,[]):
            if t0<=ep<=t1: out.append((ep,np_,tid,tk))
    out.sort(); return out
def analyze(name, recs):
    res=ex=0; diffs=[]; first_offsets=[]; own_diffs=[]
    for r in recs:
        ls = rfq_legset.get(r.get('rfq_id'))
        if not ls: continue
        tk = legset_traded.get(ls,set())
        if not tk: continue
        res+=1; t0=r['ts']
        w = trades_in(tk,t0,t0+300.0)
        if w:
            ex+=1; diffs.append(w[0][1]*100 - r['no_bid']*100); first_offsets.append(w[0][0]-t0)
        own = [trades[t] for t in followups_by_rfq.get(r.get('rfq_id'),[]) if t in trades]
        own_in = [o for o in own if t0-1 <= o[1] <= t0+300.0]
        if own_in: own_diffs.append(own_in[0][1]*100 - r['no_bid']*100)
    print(f'{name}: priced={len(recs)} resolved={res} executed={ex} rate={ex/res*100 if res else float("nan"):.1f}%')
    if diffs:
        ds=sorted(diffs)
        print(f'   first-trade diff vs bar: median {statistics.median(ds):+.2f}c p25 {ds[len(ds)//4]:+.1f} p75 {ds[3*len(ds)//4]:+.1f} | share >+2c: {sum(1 for d in ds if d>2)/len(ds)*100:.0f}% | share <=0: {sum(1 for d in ds if d<=0)/len(ds)*100:.0f}%')
        print(f'   first-trade offset sec: median {statistics.median(first_offsets):.1f} p25 {sorted(first_offsets)[len(first_offsets)//4]:.1f} p75 {sorted(first_offsets)[3*len(first_offsets)//4]:.1f}')
    if own_diffs: print(f'   own-followup first-trade diff: median {statistics.median(own_diffs):+.2f}c (n={len(own_diffs)})')
for disp, recs in sorted(groups.items(), key=lambda kv:-len(kv[1])):
    analyze(f'{disp}', recs)
