#!/usr/bin/env python3
"""Interim read of the Kalshi RFQ production tape, 2026-11-26 prefix snapshot.
Read-only analysis. All figures interim (Wed-night window)."""
import json, glob, re, statistics as st
from collections import Counter, defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

CT = ZoneInfo("America/Chicago")
files = sorted(glob.glob("*.jsonl"))
seqs = []
for f in files:
    m = re.search(r"_(\d+)\.jsonl$", f)
    seqs.append(int(m.group(1)) if m else None)
missing_seqs = [s for s in range(1, max(seqs) + 1) if s not in set(seqs)]

recs, parse_errors = [], 0
for f in files:
    for line in open(f):
        line = line.strip()
        if not line:
            continue
        try:
            recs.append(json.loads(line))
        except Exception:
            parse_errors += 1

kinds = Counter(r["kind"] for r in recs)
rfqs = [r for r in recs if r["kind"] == "rfq"]
fus = [r for r in recs if r["kind"] == "followup"]
runs = [r for r in recs if r["kind"] == "run"]
ts_all = [r["ts"] for r in recs]
t0, t1 = min(ts_all), max(ts_all)
print(f"CHUNKS: {len(files)} files, seq {min(seqs)}..{max(seqs)}, missing seqs: {missing_seqs}")
print(f"RECORDS: {len(recs)} total, parse errors {parse_errors}, kinds {dict(kinds)}")
print(f"WINDOW: {datetime.fromtimestamp(t0, timezone.utc)} .. {datetime.fromtimestamp(t1, timezone.utc)} "
      f"({(t1-t0)/60:.1f} min)")

# ---------- reconciliation ----------
obs = len(rfqs)
ids = Counter(r["rfq_id"] for r in rfqs)
dup_ids = {k: v for k, v in ids.items() if v > 1}
prev = sum(1 for r in rfqs if r["preview_10"])
excl = Counter(r["excluded_series_class"] for r in rfqs if r["excluded_series_class"] != "none")
inden = sum(1 for r in rfqs if r["in_denominator"])
flag_mismatch = sum(1 for r in rfqs if r["in_denominator"] != (not r["preview_10"] and r["excluded_series_class"] == "none"))
both = sum(1 for r in rfqs if r["preview_10"] and r["excluded_series_class"] != "none")
prev_only = sum(1 for r in rfqs if r["preview_10"] and r["excluded_series_class"] == "none")
excl_only = sum(1 for r in rfqs if not r["preview_10"] and r["excluded_series_class"] != "none")
print(f"\nOBSERVED RFQs: {obs}; unique rfq_ids {len(ids)}; duplicate ids {len(dup_ids)}")
print(f"in_denominator {inden}; not {obs-inden} = preview_only {prev_only} + excluded_only {excl_only} + both {both}")
print(f"preview_10 total {prev} ({prev/obs:.1%}); excluded classes {dict(excl)}; flag mismatches {flag_mismatch}")
print(f"recon check: {inden} + {prev_only} + {excl_only} + {both} = {inden+prev_only+excl_only+both} vs observed {obs}")

fires_all = [r for r in rfqs if r["is_fire"]]
fires = [r for r in rfqs if r["is_fire"] and r["in_denominator"]]
fires_outside = [r for r in rfqs if r["is_fire"] and not r["in_denominator"]]
print(f"\nFIRES: is_fire {len(fires_all)}; admitted (fire & in-denominator) {len(fires)}; fires outside denominator {len(fires_outside)}")
print(f"fire rate: {len(fires_all)/obs:.2%} of observed; admitted {len(fires)/inden:.2%} of in-denominator, {len(fires)/obs:.2%} of observed")

# ---------- league derivation ----------
def league_of_ticker(t):
    for pfx, lg in (("KXNFL", "NFL"), ("KXNBA", "NBA"), ("KXNHL", "NHL"), ("KXNCAAF", "NCAAF"),
                    ("KXMLB", "MLB"), ("KXNCAAB", "NCAAB"), ("KXWNBA", "WNBA"), ("KXATP", "ATP"), ("KXWTA", "WTA")):
        if t.startswith(pfx):
            return lg
    return "OTHER:" + (t[:12] or "?")

def rfq_leagues(r):
    raw = (r["rfq"].get("mve_selected_legs") or r["rfq"].get("legs") or [])
    tks = [str(l.get("market_ticker") or "") for l in raw if isinstance(l, dict)]
    if not tks:
        tks = [str(r["rfq"].get("market_ticker") or "")]
    return {league_of_ticker(t) for t in tks}

def league_label(lgs):
    return next(iter(lgs)) if len(lgs) == 1 else "MIXED"

obs_league = Counter(league_label(rfq_leagues(r)) for r in rfqs)
print(f"\nOBSERVED by league (ticker-derived): {dict(obs_league.most_common())}")
series_obs = Counter()
for r in rfqs:
    raw = (r["rfq"].get("mve_selected_legs") or r["rfq"].get("legs") or [])
    for l in raw:
        tk = str(l.get("market_ticker") or "")
        series_obs[tk.split("-")[0]] += 1
    if not raw:
        series_obs[str(r["rfq"].get("market_ticker") or "").split("-")[0]] += 1
print(f"OBSERVED leg-ticker series top12: {dict(series_obs.most_common(12))}")
print(f"combo share of observed: {sum(1 for r in rfqs if r['is_combo'])/obs:.1%}; singles {sum(1 for r in rfqs if not r['is_combo'])}")
prev_by_league = Counter(league_label(rfq_leagues(r)) for r in rfqs if r["preview_10"])
print(f"preview_10 by league: {dict(prev_by_league.most_common())}")
reasons = Counter(r["reason"] for r in rfqs)
print(f"reasons: {dict(reasons.most_common())}")
unval_by_league = Counter(league_label(rfq_leagues(r)) for r in rfqs if r["reason"] == "REJ_COMBO_LEG_UNVALIDATED")
print(f"REJ_COMBO_LEG_UNVALIDATED by league: {dict(unval_by_league.most_common())}")
whys = Counter()
for r in rfqs:
    for ls in ((r.get("notes") or {}).get("legs_status") or []):
        whys[ls.get("why")] += 1
print(f"leg reject whys: {dict(whys.most_common())}")

# ---------- fires detail ----------
def fire_league(r):
    sp = {l.get("sport") for l in r["legs"] if l.get("sport")}
    if not sp:
        return league_label(rfq_leagues(r))
    return next(iter(sp)).upper() if len(sp) == 1 else "MIXED"

fire_league_c = Counter(fire_league(r) for r in fires)
fire_family_c = Counter(r["family"] for r in fires)
fire_series_c = Counter()
for r in fires:
    for l in r["legs"]:
        fire_series_c[l.get("series")] += 1
print(f"\nADMITTED FIRES by league (leg sport): {dict(fire_league_c.most_common())}")
print(f"ADMITTED FIRES by family label: {dict(fire_family_c.most_common())}")
print(f"ADMITTED FIRE legs by series: {dict(fire_series_c.most_common())}")
print(f"fires n_legs: {dict(Counter(r['n_legs'] for r in fires).most_common())}")
print(f"fires bounded: {Counter(r['bounded'] for r in fires)}")

def spec_edge_c(r):
    if r["p_yes_true"] is None or r["no_bid"] is None or r["taker_fee_per_contract"] is None:
        return None
    return (1 - r["p_yes_true"]) * 100 - r["no_bid"] * 100 - r["taker_fee_per_contract"] * 100

edges, uncomputable = {}, []
for r in fires:
    e = spec_edge_c(r)
    if e is None:
        uncomputable.append(r["rfq_id"])
    else:
        edges[r["rfq_id"]] = e
evs = list(edges.values())
print(f"\nEDGE (spec formula, cents): n={len(evs)} uncomputable={len(uncomputable)}")
if evs:
    print(f"  pooled mean {st.mean(evs):+.2f}c median {st.median(evs):+.2f}c min {min(evs):+.2f} max {max(evs):+.2f}")
    by_league = defaultdict(list)
    for r in fires:
        if r["rfq_id"] in edges:
            by_league[fire_league(r)].append(edges[r["rfq_id"]])
    for lg, v in sorted(by_league.items()):
        print(f"  {lg}: n={len(v)} mean {st.mean(v):+.2f}c median {st.median(v):+.2f}c")
    # cross-check vs banked ev minus fee
    diffs = []
    for r in fires:
        if r["rfq_id"] in edges and r["ev_per_contract"] is not None and r["taker_fee_per_contract"] is not None:
            diffs.append(abs(edges[r["rfq_id"]] - (r["ev_per_contract"] * 100 - r["taker_fee_per_contract"] * 100)))
    if diffs:
        print(f"  cross-check |spec_edge - (banked ev - fee)|: max {max(diffs):.4f}c mean {st.mean(diffs):.4f}c over {len(diffs)} fires")
neg = sum(1 for e in evs if e < 0)
print(f"  fires with negative spec edge: {neg}")

# staleness
maxages, qages = [], []
for r in fires:
    ages = [l["age_sec"] for l in r["legs"] if l.get("age_sec") is not None]
    if ages:
        maxages.append(max(ages))
    for l in r["legs"]:
        if l.get("q_kalshi_ts"):
            qages.append(r["ts"] - l["q_kalshi_ts"])
if maxages:
    print(f"\nSTALENESS: fires with leg age data {len(maxages)}; median max-leg age {st.median(maxages):.0f}s; "
          f"fires with any leg age>180s: {sum(1 for a in maxages if a > 180)} ({sum(1 for a in maxages if a > 180)/len(maxages):.1%}); max {max(maxages):.0f}s")
if qages:
    print(f"Kalshi leg-quote capture age: median {st.median(qages):.1f}s over {len(qages)} legs")

# fire economics / sizes
cfp = [r["contracts_fp_num"] for r in fires if r["contracts_fp_num"] is not None]
print(f"\nFIRE contracts_fp_num: n={len(cfp)} zeros={sum(1 for x in cfp if x == 0)} median={st.median(cfp) if cfp else None} max={max(cfp) if cfp else None}")
tcd = [r["target_cost_dollars_num"] for r in fires if r["target_cost_dollars_num"] is not None]
print(f"FIRE target_cost_dollars: n={len(tcd)} median={st.median(tcd) if tcd else None} max={max(tcd) if tcd else None}")

# ---------- creators / spam ----------
cre = Counter(r["creator_id"] for r in rfqs if r["creator_id"])
print(f"\nCREATORS: {len(cre)} unique; top5 {cre.most_common(5)}")
top_share = sum(v for _, v in cre.most_common(5)) / obs
print(f"top5 creator share of observed: {top_share:.1%}; top1 share {cre.most_common(1)[0][1]/obs:.1%}")
c10 = [r["creator_count_10m"] for r in rfqs if r["creator_count_10m"] is not None]
print(f"creator_count_10m: max {max(c10)}; records >=30: {sum(1 for x in c10 if x >= 30)}; >=60: {sum(1 for x in c10 if x >= 60)}")
print(f"creator_flagged records: {sum(1 for r in rfqs if r['creator_flagged'])}; distinct flagged creators: "
      f"{len({r['creator_id'] for r in rfqs if r['creator_flagged']})}")

# ---------- time of day (CT) ----------
def ct_hour(ts):
    return datetime.fromtimestamp(ts, CT).strftime("%H:00")
rfq_hour = Counter(ct_hour(r["ts"]) for r in rfqs)
fire_hour = Counter(ct_hour(r["ts"]) for r in fires)
print(f"\nRFQs by CT hour: {dict(sorted(rfq_hour.items()))}")
print(f"FIRES by CT hour: {dict(sorted(fire_hour.items()))}")
if fires:
    peak = max(fire_hour.values())
    print(f"peak-hour share of admitted fires: {peak/len(fires):.1%} (window spans <2h; indicative only)")

# ---------- followup join / competitiveness ----------
rfq_ids = set(ids)
fu_by_id = defaultdict(list)
orphans = 0
for fu in fus:
    if fu["rfq_id"] in rfq_ids:
        fu_by_id[fu["rfq_id"]].append(fu)
    else:
        orphans += 1
no_fu = [r for r in rfqs if r["rfq_id"] not in fu_by_id]
no_fu_late = sum(1 for r in no_fu if r["ts"] > t1 - 120)
print(f"\nFOLLOWUPS: {len(fus)}; orphans (no matching rfq) {orphans}; rfqs with no followup {len(no_fu)} "
      f"(of which in last 120s of snapshot: {no_fu_late}); followups with trades>0: {sum(1 for fu in fus if fu.get('trades'))}")
multi_fu = sum(1 for v in fu_by_id.values() if len(v) > 1)
print(f"rfqs with >1 followup: {multi_fu}")
fire_prints = 0
comp_first, comp_any = 0, 0
for r in fires:
    for fu in fu_by_id.get(r["rfq_id"], []):
        trs = fu.get("trades") or []
        if trs:
            fire_prints += 1
            nps = [float(t["no_price_dollars"]) for t in trs if t.get("no_price_dollars") is not None]
            if nps:
                if r["no_bid"] >= nps[0]:
                    comp_first += 1
                if r["no_bid"] >= min(nps):
                    comp_any += 1
            break
print(f"ADMITTED FIRES with >=1 followup trade print: {fire_prints} of {len(fires)}")
if fire_prints:
    print(f"  competitive vs first print no_price: {comp_first} ({comp_first/fire_prints:.1%}); vs best (min) print: {comp_any} ({comp_any/fire_prints:.1%})")

# ---------- data quality ----------
def nullrate(key, rows):
    return sum(1 for r in rows if r.get(key) is None)
print(f"\nNULLS among rfq records: created_ts {nullrate('created_ts', rfqs)}, creator_id {nullrate('creator_id', rfqs)}, "
      f"target_cost {nullrate('target_cost_dollars_num', rfqs)}, contracts_fp {nullrate('contracts_fp_num', rfqs)}")
print(f"NULLS among fires: p_yes_true {nullrate('p_yes_true', fires)}, ev_per_contract {nullrate('ev_per_contract', fires)}, "
      f"no_bid zero {sum(1 for r in fires if not r['no_bid'])}")
assumed = sum(1 for r in fires for l in r["legs"] if l.get("assumed_leg"))
print(f"fire legs with assumed_leg=true: {assumed}; fire legs pricing_source: "
      f"{dict(Counter(l.get('pricing_source') for r in fires for l in r['legs']))}")
print(f"run headers: {len(runs)}; run feed: {runs[0].get('feed') if runs else None}; book_build {runs[0].get('book_build_id') if runs else None}")

# ---------- settlement status (by leg game date) ----------
game_dates = Counter()
settle_keys = set()
for r in fires:
    ds = set()
    for l in r["legs"]:
        gk = l.get("game_key") or ""
        parts = gk.split(":")
        if len(parts) >= 2:
            ds.add(parts[1])
        if l.get("settle_key"):
            settle_keys.add(l["settle_key"])
    for d in ds:
        game_dates[d] += 1
print(f"\nFIRES by leg game_key date (a fire counts once per distinct date): {dict(sorted(game_dates.items()))}")
print(f"distinct settle_keys across fire legs: {len(settle_keys)}")
print(f"tape carries settlement outcome fields: {'result' in json.dumps(fires[0]) if fires else 'n/a'} (checked keys: "
      f"{sorted(set(fires[0].keys()) - set()) if fires else []})")
