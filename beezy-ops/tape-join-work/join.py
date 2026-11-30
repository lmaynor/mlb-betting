import json, glob, collections, statistics, datetime

def iso2ep(s):
    return datetime.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()

quotes = json.load(open('quotes.json'))
q_by_rfq = {q['rfq_id']: q for q in quotes}

rfq_legset = {}      # rfq_id -> frozenset((ticker, side))
rfq_mticker = {}     # rfq_id -> rfq payload market_ticker
legset_traded = collections.defaultdict(set)  # legset -> traded tickers (learned from followup trades)
trades = {}          # trade_id -> (ticker, epoch, no_price)
followups_by_rfq = collections.defaultdict(list)  # rfq_id -> [trade_id]
n_rfq_rec = n_fu_rec = 0

for fn in sorted(glob.glob('tape/*/*.jsonl')):
    for l in open(fn):
        try: r = json.loads(l)
        except Exception: continue
        k = r.get('kind')
        if k == 'rfq':
            n_rfq_rec += 1
            rid = r.get('rfq_id'); payload = r.get('rfq') or {}
            legs = payload.get('mve_selected_legs') or []
            if rid and legs:
                rfq_legset[rid] = frozenset((str(x.get('market_ticker')), str(x.get('side'))) for x in legs)
                rfq_mticker[rid] = payload.get('market_ticker')
        elif k == 'followup':
            n_fu_rec += 1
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

print(f'tape records scanned: rfq={n_rfq_rec} followup={n_fu_rec} unique_trades={len(trades)}')

# index trades by ticker
by_ticker = collections.defaultdict(list)
for tid,(tk,ep,np_) in trades.items():
    by_ticker[tk].append((ep, np_, tid))
for tk in by_ticker: by_ticker[tk].sort()

def in_window(tickers, t0, t1):
    out = []
    for tk in tickers:
        for ep, np_, tid in by_ticker.get(tk, []):
            if t0 <= ep <= t1: out.append((ep, np_, tid, tk))
    out.sort()
    return out

results = []
for q in quotes:
    rid = q['rfq_id']
    row = dict(q)
    ls = rfq_legset.get(rid)
    row['in_tape'] = ls is not None
    row['own_followup'] = rid in followups_by_rfq
    tickers = legset_traded.get(ls, set()) if ls else set()
    row['n_traded_tickers'] = len(tickers)
    w = in_window(tickers, q['ts'], q['window_end']) if tickers else []
    row['exec_trades'] = w
    row['executed'] = len(w) > 0
    if w:
        row['first_diff_c'] = w[0][1]*100 - q['price_cents']
        row['median_diff_c'] = statistics.median([x[1]*100 - q['price_cents'] for x in w])
    results.append(row)

json.dump([{k:v for k,v in r.items() if k!='exec_trades'} | {'exec_trades': r['exec_trades']} for r in results], open('join_results.json','w'), indent=1)

def report(name, rows):
    n = len(rows)
    in_tape = [r for r in rows if r['in_tape']]
    res = [r for r in in_tape if r['n_traded_tickers']>0]
    ex = [r for r in res if r['executed']]
    rate = (len(ex)/len(res)*100) if res else float('nan')
    print(f'\n== {name}: quotes={n} in_tape={len(in_tape)} combo_resolved={len(res)} executed={len(ex)} rate={rate:.1f}%')
    print(f'   own-followup attach: {sum(1 for r in rows if r["own_followup"])}/{n}')
    if ex:
        print(f'   first-trade diff median: {statistics.median([r["first_diff_c"] for r in ex]):+.2f}c | per-quote median-diff median: {statistics.median([r["median_diff_c"] for r in ex]):+.2f}c')
        print(f'   first-trade diffs: {[round(r["first_diff_c"],1) for r in ex]}')

report('ALL', results)
report('Tier A (0 unpriced)', [r for r in results if r['tier']=='A'])
report('Tier B (>=1 unpriced)', [r for r in results if r['tier']=='B'])
W0 = datetime.datetime(2026,11,28,6,58,tzinfo=datetime.timezone.utc).timestamp()
W1 = datetime.datetime(2026,11,29,6,58,tzinfo=datetime.timezone.utc).timestamp()
report('In clean v5 window', [r for r in results if W0 <= r['ts'] < W1])
report('Pre-window (v4 tape)', [r for r in results if r['ts'] < W0])
# rest durations
rests = [r['window_end']-r['ts'] for r in results]
print('\nquote live-window sec: median', round(statistics.median(rests),1))
