import json, glob, collections, math, statistics
from datetime import datetime, timezone

BASE = '/home/hatch/workspace/beezy/rfq-overnight-data-2026-11-26/tape'
files = sorted(glob.glob(BASE + '/*.jsonl'))
recs = []
for fn in files:
    for line in open(fn):
        line = line.strip()
        if line:
            recs.append(json.loads(line))

rfqs = [r for r in recs if r.get('kind') == 'rfq']
fols = [r for r in recs if r.get('kind') == 'followup']
ts0 = min(r['ts'] for r in recs); ts1 = max(r['ts'] for r in recs)
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
print(f"SNAPSHOT chunks={len(files)} records={len(recs)} rfq={len(rfqs)} followup={len(fols)}")
print(f"WINDOW {iso(ts0)} -> {iso(ts1)}  ({(ts1-ts0)/60.0:.1f} min)")

# ---------- reconciliation ----------
obs = len(rfqs)
ind = sum(1 for r in rfqs if r.get('in_denominator'))
prev = [r for r in rfqs if r.get('preview_10')]
exc = [r for r in rfqs if (r.get('excluded_series_class') or 'none') != 'none']
notind = [r for r in rfqs if not r.get('in_denominator')]
p_only = sum(1 for r in notind if r.get('preview_10') and (r.get('excluded_series_class') or 'none') == 'none')
e_only = sum(1 for r in notind if not r.get('preview_10') and (r.get('excluded_series_class') or 'none') != 'none')
both = sum(1 for r in notind if r.get('preview_10') and (r.get('excluded_series_class') or 'none') != 'none')
print(f"RECON observed={obs} in_denom={ind} not={len(notind)} (preview_only={p_only} excl_only={e_only} both={both}) preview_total={len(prev)} excl_total={len(exc)} exact={ind + p_only + e_only + both == obs}")

# ---------- fires ----------
def edge_c(r):
    return ((1.0 - r['p_yes_true']) - r['no_bid'] - r['taker_fee_per_contract']) * 100.0

fires = [r for r in rfqs if r.get('is_fire')]
adm = [r for r in fires if r.get('in_denominator')]
# replication of interim subwindow (ts <= 05:29:16Z)
T_INTERIM = datetime(2026, 11, 26, 5, 29, 16, tzinfo=timezone.utc).timestamp()
adm_i = [r for r in adm if r['ts'] <= T_INTERIM]
print(f"FIRES total={len(fires)} admitted={len(adm)} | interim-window admitted={len(adm_i)} mean_edge={statistics.mean(edge_c(r) for r in adm_i):.2f}c (interim read: 177, +8.59c)")
mx = max(abs(edge_c(r) - (r['ev_per_contract'] - r['taker_fee_per_contract']) * 100.0) for r in adm)
print(f"edge formula vs banked ev-fee: max diff {mx:.4f}c")

def n_unpriced(r):
    n = (r.get('notes') or {}).get('n_unpriced')
    if n is None:
        n = sum(1 for s in (r.get('notes') or {}).get('legs_status', []) if s.get('status') != 'OK')
    return n

def worst_age_min(r):
    ages = [leg.get('age_sec') for leg in r.get('legs') or [] if leg.get('age_sec') is not None]
    if not ages:
        return None
    return max(ages) / 60.0

def taper_w(age_min):
    if age_min is None: return None
    if age_min < 15: return 1.00
    if age_min < 30: return 0.50
    if age_min < 45: return 0.25
    return 0.00

for r in adm:
    r['_e'] = edge_c(r); r['_nu'] = n_unpriced(r); r['_age'] = worst_age_min(r); r['_w'] = taper_w(r['_age'])
    r['_tier'] = 'A' if r['_nu'] == 0 else ('B' if r['_nu'] <= 3 else 'OC')

def wstats(rows):
    n = len(rows)
    if n == 0: return dict(n=0)
    sw = sum(r['_w'] for r in rows)
    et = sum(r['_w'] * r['_e'] for r in rows) / sw if sw > 0 else float('nan')
    return dict(n=n, mean=statistics.mean(r['_e'] for r in rows), median=statistics.median(r['_e'] for r in rows),
                e_taper=et, n_eff=sw)

print()
print("=== RE-GRADE (admitted fires, full snapshot) ===")
print('all admitted:', wstats(adm))
tA = [r for r in adm if r['_tier'] == 'A']; tB = [r for r in adm if r['_tier'] == 'B']; tOC = [r for r in adm if r['_tier'] == 'OC']
print('Tier A (0 unpriced):', wstats(tA))
print('Tier B (1-3 unpriced):', wstats(tB))
print('Over-cap (4+ unpriced):', wstats(tOC))
prim = tA + tB
print('PRIMARY (A+B):', wstats(prim))
print('families in admitted:', collections.Counter(r.get('family') for r in adm))
print('unpriced dist:', dict(sorted(collections.Counter(r['_nu'] for r in adm).items())))
print('age buckets (all admitted):', dict(sorted(collections.Counter(
    '0-15' if r['_age'] < 15 else '15-30' if r['_age'] < 30 else '30-45' if r['_age'] < 45 else '45+' for r in adm).items())))
print('age buckets (primary):', dict(sorted(collections.Counter(
    '0-15' if r['_age'] < 15 else '15-30' if r['_age'] < 30 else '30-45' if r['_age'] < 45 else '45+' for r in prim).items())))
print('worst-leg age min: median %.1f max %.1f' % (statistics.median(r['_age'] for r in adm), max(r['_age'] for r in adm)))
print('stale-zero fires (w=0) in admitted:', sum(1 for r in adm if r['_w'] == 0.0),
      ' in primary:', sum(1 for r in prim if r['_w'] == 0.0))

# dedup by (creator_id, combo_id), first by ts
def dedup(rows):
    seen = {}
    for r in sorted(rows, key=lambda x: x['ts']):
        seen.setdefault((r.get('creator_id'), r.get('combo_id')), r)
    return list(seen.values())
adm_d = dedup(adm); prim_d = dedup(prim)
print(f"DEDUP admitted: raw={len(adm)} unique={len(adm_d)} dup_copies={len(adm)-len(adm_d)}")
print('DEDUP admitted stats:', wstats(adm_d))
print(f"DEDUP primary: raw={len(prim)} unique={len(prim_d)} dup_copies={len(prim)-len(prim_d)}")
print('DEDUP primary stats:', wstats(prim_d))
print('Tier A dedup:', wstats(dedup(tA)))

# sensitivity: 45-60 at 0.10
def wstats_sens(rows):
    sw = se = 0.0
    for r in rows:
        w = 0.10 if (r['_age'] is not None and 45 <= r['_age'] < 60) else r['_w']
        sw += w; se += w * r['_e']
    return (se / sw if sw else float('nan')), sw
et_s, ne_s = wstats_sens(prim)
print(f"SENSITIVITY primary with 45-60 @0.10: e_taper={et_s:.2f}c N_eff={ne_s:.1f}")

# ---------- settlement inventory ----------
fire_dates = collections.Counter()
settle_keys = set(); fire_tickers = set()
for r in fires:
    for leg in r.get('legs') or []:
        if leg.get('settle_key'): settle_keys.add(leg['settle_key'])
        if leg.get('ticker'): fire_tickers.add(leg['ticker'])
        gk = leg.get('game_key') or ''
        parts = gk.split(':')
        if len(parts) >= 2: fire_dates[parts[1]] += 1
print()
print('=== SETTLEMENT INVENTORY ===')
print('fire game dates (leg appearances):', dict(sorted(fire_dates.items())))
print('distinct settle_keys (all fires):', len(settle_keys), ' distinct leg tickers:', len(fire_tickers))
adm_keys = set()
for r in adm:
    for leg in r.get('legs') or []:
        if leg.get('settle_key'): adm_keys.add(leg['settle_key'])
print('distinct settle_keys (admitted):', len(adm_keys))

# ---------- Part 3: shadow feasibility ----------
NONSPORTS_END = ('15M',)
NONSPORTS_SET = {'KXBTCD','KXETHD','KXSOLD','KXXRPD','KXDOGED'}
def series_of(t): return t.split('-')[0]
def is_nonsports_series(s): return s.endswith('15M') or s in NONSPORTS_SET

def sport_of_series(s):
    if s.startswith('KXNBA') and not s.startswith('KXNCAAMB'): return 'NBA'
    if s.startswith('KXNCAAMB'): return 'NCAAMB'
    if s.startswith('KXNCAAWB'): return 'NCAAWB'
    if s.startswith('KXNCAAF'): return 'NCAAF'
    if s.startswith('KXNFL'): return 'NFL'
    if s.startswith('KXNHL'): return 'NHL'
    if s.startswith('KXATP') or s.startswith('KXWTA'): return 'tennis'
    if any(k in s for k in ('LIGAMX','MLS','EPL','UCL','LALIGA','SERIEA','BUNDESLIGA','LIGUE1','CHAMPIONS','SOCCER','UEL','WORLDCUP','COPA','BRASILEIRAO','EREDIVISIE','PRIMEIRA')): return 'soccer'
    if s.startswith('KXCS2') or s.startswith('KXDOTA'): return 'esports'
    return 'other:' + s

# priced-ticker quote universe (any leg anywhere with a two-sided Kalshi quote)
quoted = {}
for r in rfqs:
    for leg in r.get('legs') or []:
        b, a = leg.get('q_kalshi_bid'), leg.get('q_kalshi_ask')
        if leg.get('ticker') and b is not None and a is not None and b > 0 and a < 1.0:
            quoted[leg['ticker']] = (b, a)
print()
print('=== SHADOW FEASIBILITY ===')
print('tickers with a banked two-sided Kalshi quote anywhere in tape:', len(quoted))

cohort = []
for r in rfqs:
    if r.get('reason') != 'REJ_COMBO_LEG_UNVALIDATED' or not r.get('is_combo'):
        continue
    sel = (r.get('rfq') or {}).get('mve_selected_legs') or []
    if not sel: continue
    series = [series_of(s.get('market_ticker', '')) for s in sel]
    if any(is_nonsports_series(s) for s in series):
        continue
    ls = (r.get('notes') or {}).get('legs_status') or []
    unmapped = [x for x in ls if x.get('status') == 'REJ_UNMAPPED_TICKER']
    if not unmapped:
        continue
    cohort.append((r, sel, unmapped))
print('cohort (sports-only combos, >=1 unmapped leg, unvalidated):', len(cohort),
      ' of which preview_10:', sum(1 for r, _, _ in cohort if r.get('preview_10')))
cohort_np = [(r, s, u) for r, s, u in cohort if not r.get('preview_10')]
print('cohort excluding previews:', len(cohort_np))

leg_sport = collections.Counter(); combo_sport = collections.Counter()
why_counter = collections.Counter()
unmapped_tickers = set()
covered_legs = 0; total_unmapped_legs = 0
fully_covered = []
for r, sel, unmapped in cohort_np:
    sports = set()
    for x in unmapped:
        t = x['ticker']; unmapped_tickers.add(t)
        sp = sport_of_series(series_of(t)); sports.add(sp)
        leg_sport[sp] += 1
        why_counter[x.get('why')] += 1
        total_unmapped_legs += 1
        if t in quoted: covered_legs += 1
    combo_sport['+'.join(sorted(sports)) if len(sports) > 1 else next(iter(sports))] += 1
    # fully covered = every selected leg either priced by engine (in legs dict via legs_status OK / priced) or has banked quote
    ls = (r.get('notes') or {}).get('legs_status') or []
    ok = True
    for x in ls:
        if x.get('status') == 'OK': continue
        if x.get('ticker') in quoted: continue
        ok = False; break
    if ok: fully_covered.append(r)
print('unmapped legs by sport:', dict(leg_sport.most_common()))
print('combos by unmapped-leg sport set:', dict(combo_sport.most_common()))
print('unmapped why:', dict(why_counter.most_common()))
print(f'unmapped leg instances: {total_unmapped_legs}; distinct unmapped tickers: {len(unmapped_tickers)}')
print(f'unmapped legs with a banked two-sided quote elsewhere in tape: {covered_legs}')
print(f'combos fully coverable from banked quotes: {len(fully_covered)}')

# ---------- Part 4: rates ----------
print()
print('=== RATES ===')
by_hour = collections.Counter(); fires_hour = collections.Counter()
for r in rfqs:
    h = datetime.fromtimestamp(r['ts'], timezone.utc).strftime('%H:00Z')
    by_hour[h] += 1
    if r.get('is_fire') and r.get('in_denominator'): fires_hour[h] += 1
print('rfq by UTC hour:', dict(sorted(by_hour.items())), ' admitted fires:', dict(sorted(fires_hour.items())))
mins = sorted(r['ts'] for r in rfqs)
import bisect
peak10 = 0
for t in mins:
    peak10 = max(peak10, bisect.bisect_right(mins, t + 600) - bisect.bisect_left(mins, t))
print(f'overall rate: {len(rfqs)/((ts1-ts0)/3600.0):.0f} rfq/h over {(ts1-ts0)/3600.0:.2f}h; peak rolling-10min rfq count: {peak10}')
tot_bytes = sum(len(open(fn,'rb').read()) for fn in files)
print(f'tape bytes: {tot_bytes/1e6:.1f} MB; bytes per rfq record-pair ~ {tot_bytes/len(rfqs):.0f}')
