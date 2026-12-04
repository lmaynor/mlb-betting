import json, glob, collections, re
from datetime import datetime, timezone

BASE="/home/hatch/workspace/beezy/thanksgiving-flow-2026-11-26/hour-2215/tape"
files=sorted(glob.glob(BASE+"/*.jsonl"))
# chunk seq and filename time
def seq_of(fn):
    return int(fn.rsplit("_",1)[-1].split(".")[0])
def ftime(fn):
    name=fn.rsplit("/",1)[-1]
    hhmmss=name.split("_")[0]
    return int(hhmmss[:2])*3600+int(hhmmss[2:4])*60+int(hhmmss[4:6])

seqs=[seq_of(f) for f in files]
print("downloaded seq", min(seqs), max(seqs), len(files), "missing in span", [s for s in range(min(seqs), max(seqs)+1) if s not in set(seqs)][:20])
# inter-chunk intervals using filename times (all Nov27, no rollover in span)
times=[ftime(f) for f in files]
gaps=[times[i+1]-times[i] for i in range(len(times)-1)]
print("max filename gap sec", max(gaps) if gaps else None, "gaps>60", sum(1 for g in gaps if g>60))

start=datetime(2026,11,27,3,15,49,tzinfo=timezone.utc).timestamp()
end=datetime(2026,11,27,4,15,49,tzinfo=timezone.utc).timestamp()
print("window", start, end)

recs=[]
parse_err=0
for fn in files:
    for line in open(fn):
        line=line.strip()
        if not line: continue
        try:
            recs.append((seq_of(fn), json.loads(line)))
        except Exception as e:
            parse_err+=1

rfqs=[r for s,r in recs if r.get('kind')=='rfq' and start <= r.get('ts',0) < end]
# also check inclusive end like prior? prior used last hour exactly; use [start,end)
print("parse_err downloaded", parse_err)
print("rfqs in window", len(rfqs))
seq_in=sorted(set(s for s,r in recs if r.get('kind')=='rfq' and start <= r.get('ts',0) < end))
if seq_in:
    print("seq range in window", seq_in[0], seq_in[-1], "missing", [s for s in range(seq_in[0], seq_in[-1]+1) if s not in set(seq_in)][:20])
    # gaps within those seq files by filename time
    fmap={seq_of(f):ftime(f) for f in files}
    wgaps=[fmap[seq_in[i+1]]-fmap[seq_in[i]] for i in range(len(seq_in)-1) if seq_in[i+1]==seq_in[i]+1]
    print("max gap in window seq files", max(wgaps) if wgaps else None)

print("primary_class", collections.Counter(r.get('primary_class') for r in rfqs))
print("disposition", collections.Counter(r.get('disposition') for r in rfqs))
print("disposition denom only", collections.Counter(r.get('disposition') for r in rfqs if r.get('in_denominator')))
print("fire_tier denom fire", collections.Counter(r.get('fire_tier') for r in rfqs if r.get('in_denominator') and r.get('is_fire')))
print("tier field", collections.Counter(r.get('tier') for r in rfqs if r.get('in_denominator')))
print("bounded denom fire", collections.Counter(r.get('bounded') for r in rfqs if r.get('in_denominator') and r.get('is_fire')))
print("tape_schema", collections.Counter(r.get('tape_schema') for r in rfqs))
print("creator_flagged", sum(1 for r in rfqs if r.get('creator_flagged')))
print("spam primary", sum(1 for r in rfqs if r.get('primary_class')=='EX_SPAM_CREATOR'))
# 10-min buckets
buckets=collections.Counter()
for r in rfqs:
    b=int((r['ts']-start)//600)
    buckets[b]+=1
print("10min buckets", [buckets.get(i,0) for i in range(6)])
# leg quotes coverage: records with unmapped legs
# definitions explored: unmapped_class not None/'none', or flag UNMAPPED_ANY, or notes legs_status REJ_UNMAPPED
def unmapped_tickers(r):
    ls=(r.get('notes') or {}).get('legs_status') or []
    return [x['ticker'] for x in ls if x.get('status')=='REJ_UNMAPPED_TICKER']
rec_unmapped=[r for r in rfqs if unmapped_tickers(r)]
total_tickers=sum(len(unmapped_tickers(r)) for r in rec_unmapped)
covered_rec=0; covered_tick=0
for r in rec_unmapped:
    ticks=unmapped_tickers(r)
    lq=r.get('leg_quotes') or {}
    ct=sum(1 for t in ticks if t in lq)
    covered_tick+=ct
    if ct==len(ticks):
        covered_rec+=1
print(f"leg_quotes unmapped: records {covered_rec}/{len(rec_unmapped)} tickers {covered_tick}/{total_tickers}")
# alternative unmapped_class
print("unmapped_class", collections.Counter(r.get('unmapped_class') for r in rfqs))
rec2=[r for r in rfqs if r.get('unmapped_class') not in (None,'none')]
print("records unmapped_class != none", len(rec2))
# fires summary
denom=[r for r in rfqs if r.get('primary_class')=='DENOMINATOR']
print("denom count primary", len(denom), "in_denominator flag", sum(1 for r in rfqs if r.get('in_denominator')))
adm=[r for r in denom if r.get('disposition')=='ADMITTED_FIRE']
print("admitted", len(adm), collections.Counter(r.get('fire_tier') for r in adm), collections.Counter(r.get('tier') for r in adm), "bounded", collections.Counter(r.get('bounded') for r in adm))
over=[r for r in denom if r.get('disposition')=='FIRE_BOUNDED_OVER_CAP']
print("over_cap", len(over))
print("other denom dispositions", collections.Counter(r.get('disposition') for r in denom))
if denom:
    print(f"fire rate admitted {len(adm)/len(denom)*100:.1f}% incl over {(len(adm)+len(over))/len(denom)*100:.1f}%")

# extra diagnostics
print("max creator_count_10m", max((r.get('creator_count_10m') or 0) for r in rfqs) if rfqs else None)
print("reason denom top", collections.Counter(r.get('reason') for r in denom).most_common(5))
print("preview fires outside denom", sum(1 for r in rfqs if r.get('is_fire') and not r.get('in_denominator')), collections.Counter(r.get('disposition') for r in rfqs if r.get('is_fire') and not r.get('in_denominator')))
print("all is_fire", sum(1 for r in rfqs if r.get('is_fire')))
print("ts range", datetime.fromtimestamp(min(r['ts'] for r in rfqs), timezone.utc).isoformat() if rfqs else None, datetime.fromtimestamp(max(r['ts'] for r in rfqs), timezone.utc).isoformat() if rfqs else None)
