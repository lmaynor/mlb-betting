import json, glob, os
from collections import Counter
from datetime import datetime, timezone

WINDOW_START = 1795665531.643106
WINDOW_END = WINDOW_START + 86400
SEG2_START = 1795704652.230187

def dt(ts): return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

files26 = sorted(glob.glob("/home/hatch/workspace/beezy/rfq-24h-verdict/tape26/2026-11-26/*.jsonl"))
files27 = sorted(glob.glob("/home/hatch/workspace/beezy/rfq-24h-verdict/tape27/*.jsonl"))

def file_seg(f):
    if "tape27" in f: return 2
    t = os.path.basename(f)[:6]
    return 1 if t <= "141543" else 2

stats = {}
for seg in (1,2):
    stats[seg] = {"kinds": Counter(), "in_denom": Counter(), "preview": Counter(), "excl": Counter(),
                  "primary": Counter(), "disposition": Counter(), "notdenom_class": Counter(),
                  "primary_present":0, "legq_present":0, "rfq":0, "fires":0, "admitted":0,
                  "ts_min":None, "ts_max":None, "flag_names":Counter(), "creator_flagged":Counter(),
                  "spam_flag_field": Counter()}
chunk_bounds = {1: [], 2: []}  # (seq, min_ts, max_ts, fname) for files with any record ts in window
run_headers=[]
gap_activity = {1: [], 2: []}  # all record ts in window per seg, for gap calc we use chunk bounds

for f in files26+files27:
    seg = file_seg(f)
    seq = int(os.path.basename(f).split("_")[1].split(".")[0])
    fmin=fmax=None
    with open(f) as fh:
        for line in fh:
            line=line.strip()
            if not line: continue
            rec=json.loads(line)
            ts=rec.get("ts")
            if rec.get("kind")=="run":
                run_headers.append((f, ts, rec.get("git_sha")))
            if ts is None: continue
            if fmin is None or ts<fmin: fmin=ts
            if fmax is None or ts>fmax: fmax=ts
            if not (WINDOW_START-1 <= ts <= WINDOW_END):
                continue
            st=stats[seg]
            st["kinds"][rec.get("kind")]+=1
            if st["ts_min"] is None or ts<st["ts_min"]: st["ts_min"]=ts
            if st["ts_max"] is None or ts>st["ts_max"]: st["ts_max"]=ts
            if rec.get("kind")=="rfq":
                st["rfq"]+=1
                st["in_denom"][rec.get("in_denominator")]+=1
                st["preview"][rec.get("preview_10")]+=1
                st["excl"][rec.get("excluded_series_class")]+=1
                st["creator_flagged"][rec.get("creator_flagged")]+=1
                if "primary_class" in rec:
                    st["primary_present"]+=1; st["primary"][rec.get("primary_class")]+=1
                if "leg_quotes" in rec: st["legq_present"]+=1
                if "disposition" in rec: st["disposition"][rec.get("disposition")]+=1
                for fn in rec.get("flag_names") or []: st["flag_names"][fn]+=1
                if rec.get("is_fire"): st["fires"]+=1
                if rec.get("disposition")=="ADMITTED_FIRE": st["admitted"]+=1
                if rec.get("in_denominator") is False:
                    # breakout by class, priority: preview, excluded series, spam/flagged, other
                    if rec.get("preview_10"): cls="preview_10"
                    elif rec.get("excluded_series_class") not in (None,"none"): cls=f"excluded_series:{rec.get('excluded_series_class')}"
                    elif rec.get("creator_flagged"): cls="spam_flagged"
                    else: cls="other_not_in_denom"
                    st["notdenom_class"][cls]+=1
    if fmin is not None and fmax is not None and fmin <= WINDOW_END and fmax >= WINDOW_START-1:
        chunk_bounds[seg].append((seq, fmin, fmax, os.path.basename(f)))

print("RUN HEADERS:", [(os.path.basename(f), dt(ts), g) for f,ts,g in run_headers])
for seg in (1,2):
    st=stats[seg]
    print(f"\n=== SEG{seg} ===")
    print("kinds", dict(st["kinds"]), "total", sum(st["kinds"].values()))
    print("ts range", dt(st["ts_min"]), "->", dt(st["ts_max"]))
    print("rfq", st["rfq"], "in_denom", dict(st["in_denom"]), "preview_10", dict(st["preview"]))
    print("excluded_series_class", dict(st["excl"]))
    print("not-in-denom breakout", dict(st["notdenom_class"]))
    print("primary_class", dict(st["primary"]), "primary_present", st["primary_present"], "leg_quotes_present", st["legq_present"])
    print("disposition", dict(st["disposition"]))
    print("creator_flagged", dict(st["creator_flagged"]), "fires(is_fire)", st["fires"], "admitted_fire_disp", st["admitted"])
    print("flag_names", st["flag_names"].most_common(12))
    cb=sorted(chunk_bounds[seg], key=lambda x: x[1])
    print("chunks touching window", len(cb), "seq range", cb[0][0], "-", cb[-1][0])
    gaps=[]
    for i in range(1,len(cb)):
        gap=cb[i][1]-cb[i-1][2]
        if gap>60: gaps.append((gap, cb[i-1], cb[i]))
    print(f"gaps >60s between chunk record-ts bounds: {len(gaps)}")
    for gap,a,b in sorted(gaps, reverse=True)[:25]:
        print(f"  {gap:.1f}s  after seq {a[0]} (max {dt(a[2])}, {a[3]}) -> seq {b[0]} (min {dt(b[1])}, {b[3]})")
