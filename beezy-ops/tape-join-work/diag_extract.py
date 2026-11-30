import json, glob, collections, sys, datetime

def iso2ep(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()

def run(pattern, windows, out_path):
    rfq_legset, legset_traded, trades = {}, collections.defaultdict(set), {}
    followups_by_rfq = collections.defaultdict(list)
    fires = []
    nfu = 0
    for fn in sorted(glob.glob(pattern)):
        for l in open(fn):
            if '"kind": "rfq"' not in l and '"kind": "followup"' not in l:
                continue
            try:
                r = json.loads(l)
            except Exception:
                continue
            k = r.get('kind')
            if k == 'rfq':
                rid = r.get('rfq_id')
                legs = (r.get('rfq') or {}).get('mve_selected_legs') or []
                if rid and legs:
                    rfq_legset[rid] = frozenset((str(x.get('market_ticker')), str(x.get('side'))) for x in legs)
                if r.get('disposition') == 'ADMITTED_FIRE' and isinstance(r.get('no_bid'), (int, float)) and r['no_bid'] > 0:
                    ts = r.get('ts') or 0
                    if any(a <= ts < b for a, b in windows):
                        fires.append(r)
            elif k == 'followup':
                nfu += 1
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
    print(f'fires: {len(fires)} | followups scanned: {nfu} | unique trades: {len(trades)}', flush=True)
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
    for f in fires:
        ls = rfq_legset.get(f.get('rfq_id'))
        if not ls:
            continue
        tk = legset_traded.get(ls, set())
        w = trades_in(tk, f['ts'], f['ts'] + 300.0) if tk else []
        notes = f.get('notes') or {}
        legs_out = []
        for lg in f.get('legs') or []:
            legs_out.append({
                'p_leg': lg.get('p_leg'), 'p_cons_yes': lg.get('p_cons_yes'),
                'p_true_yes': lg.get('p_true_yes'), 'p_max': lg.get('p_max'),
                'disp': lg.get('disp'), 'n_books': lg.get('n_books'),
                'assumed': lg.get('assumed_leg'), 'src': lg.get('pricing_source'),
                'sport': lg.get('sport'), 'family': lg.get('family'),
                'stat': lg.get('stat'), 'series': lg.get('series'),
                'side': lg.get('side'), 'game_key': lg.get('game_key'),
                'settle_key': lg.get('settle_key'), 'strike': lg.get('strike'),
                'age_sec': lg.get('age_sec'),
            })
        rows.append({
            'rfq_id': f.get('rfq_id'), 'ts': f.get('ts'), 'tier': f.get('fire_tier'),
            'family': f.get('family'), 'no_bid': f['no_bid'], 'ask_no': f.get('ask_no'),
            'p_yes_cons': f.get('p_yes_cons'), 'p_yes_true': f.get('p_yes_true'),
            'n_legs_total': f.get('n_legs'), 'n_priced': notes.get('n_priced'),
            'n_unpriced': notes.get('n_unpriced'), 'same_game': notes.get('same_game'),
            'strict_bound': f.get('strict_bound'), 'taper_weight': f.get('taper_weight'),
            'ev_per_contract': f.get('ev_per_contract'),
            'resolved': len(tk) > 0, 'executed': len(w) > 0,
            'exec_no': w[0][1] if w else None, 'exec_ticker': w[0][3] if w else None,
            'exec_delay_sec': (w[0][0] - f['ts']) if w else None,
            'n_trades_window': len(w),
            'legs': legs_out,
        })
    json.dump(rows, open(out_path, 'w'))
    print(f'wrote {len(rows)} rows to {out_path}; executed: {sum(1 for r in rows if r["executed"])}')

W0 = datetime.datetime(2026, 11, 28, 6, 58, tzinfo=datetime.timezone.utc).timestamp()
W1 = datetime.datetime(2026, 11, 29, 6, 58, tzinfo=datetime.timezone.utc).timestamp()
run('tape2/*/*.jsonl', [(W0, W1)], 'diag_rows_clean.json')

A0 = datetime.datetime(2026, 11, 27, 23, 48, tzinfo=datetime.timezone.utc).timestamp()
A1 = datetime.datetime(2026, 11, 28, 6, 45, tzinfo=datetime.timezone.utc).timestamp()
B0 = datetime.datetime(2026, 11, 29, 1, 0, tzinfo=datetime.timezone.utc).timestamp()
B1 = datetime.datetime(2026, 11, 29, 3, 0, tzinfo=datetime.timezone.utc).timestamp()
run('tape/*/*.jsonl', [(A0, A1), (B0, B1)], 'diag_rows_overnight.json')
