import json, glob, os, re, math
from collections import Counter, defaultdict
from datetime import datetime, timezone

WINDOW_START = 1795665531.643106  # 2026-11-26T03:58:51.643Z seg1 run ts
WINDOW_END = WINDOW_START + 86400  # 2026-11-27T03:58:51.643Z
SEG1_END_FILE = "141543"  # last seg1 chunk time approx; will use run headers to segment records instead
# Segment records by book_build_id / git_sha: seg1 git 7a00c81 book f872..., seg2 dc41919 book be14...
# We'll segment by the run headers found, mapping book_build_id -> segment, fallback by ts < seg2 start
SEG2_START = 1795704652.230187

def seg_of(rec):
    bid = rec.get("book_build_id")
    if bid == "f872f2f2304ae575":
        return 1
    if bid == "be14d00b1cfe3158":
        return 2
    # run/followup may lack book_build_id
    ts = rec.get("ts")
    if ts is not None:
        return 1 if ts < SEG2_START else 2
    return 0

files26 = sorted(glob.glob("/home/hatch/workspace/beezy/rfq-24h-verdict/tape26/2026-11-26/*.jsonl"))
files27 = sorted(glob.glob("/home/hatch/workspace/beezy/rfq-24h-verdict/tape27/*.jsonl"))
all_files = files26 + files27
print(f"files26={len(files26)} files27={len(files27)}")

# filename sequence continuity per segment, using file time partition for 26 and all 27 as seg2 continuation
seq_seg1 = []
seq_seg2 = []
file_times = []  # (datetime epoch approx from filename, seq, path)
for f in files26:
    name = os.path.basename(f)
    hhmmss, seq = name.split("_"); seq = int(seq.split(".")[0])
    # seg1 files are those whose first record is seg1; peek first line kind run or book id - cheaper: use time: seg1 up to 14:15:59, seg2 from 14:51:07
    t = hhmmss
    if t <= "141559":
        seq_seg1.append(seq)
    elif t >= "145000":
        seq_seg2.append(seq)
    else:
        print("AMBIG file time", f)
for f in files27:
    name = os.path.basename(f)
    if "_" not in name: continue
    hhmmss, seq = name.split("_"); seq = int(seq.split(".")[0])
    seq_seg2.append(seq)

for label, seqs in [("seg1", seq_seg1), ("seg2", seq_seg2)]:
    s=set(seqs)
    missing=[i for i in range(min(s), max(s)+1) if i not in s]
    print(f"{label}: n={len(seqs)} unique={len(s)} min={min(s)} max={max(s)} missing={missing[:20]} missing_count={len(missing)} dup={len(seqs)-len(s)}")

stats = {
    1: {"kinds": Counter(), "primary_class": Counter(), "excluded_series_class": Counter(), "in_denom": Counter(),
        "preview": Counter(), "creator_flagged": Counter(), "spam_flag_names": Counter(), "disposition": Counter(),
        "primary_present": 0, "leg_quotes_present": 0, "rfq_total": 0,
        "ts_min": None, "ts_max": None, "settlement_fields": Counter(), "fires": 0,
        "nan_strings": 0, "auth_evidence": 0, "exchange_inactive": 0},
    2: {"kinds": Counter(), "primary_class": Counter(), "excluded_series_class": Counter(), "in_denom": Counter(),
        "preview": Counter(), "creator_flagged": Counter(), "spam_flag_names": Counter(), "disposition": Counter(),
        "primary_present": 0, "leg_quotes_present": 0, "rfq_total": 0,
        "ts_min": None, "ts_max": None, "settlement_fields": Counter(), "fires": 0,
        "nan_strings": 0, "auth_evidence": 0, "exchange_inactive": 0},
}
run_headers = []
all_ts_sorted = {1: [], 2: []}  # record ts per segment (for gap analysis, use chunk-level max ts? collect all rfq/followup ts)
followup_settlement_keys = Counter()
fire_records = []
parse_errors = 0
total_records_window = 0
records_outside_window = Counter()
kinds_all = Counter()
# For gap analysis we need heartbeat/activity timestamps: use every record ts, sorted per segment, compute max gap between consecutive distinct chunk file times AND record ts
chunk_times = {1: [], 2: []}  # per file: (seq, min_ts, max_ts, path)

for f in all_files:
    name = os.path.basename(f)
    day = "2026-11-26" if "tape26" in f else "2026-11-27"
    file_min, file_max, file_seg = None, None, None
    with open(f) as fh:
        for line in fh:
            line=line.strip()
            if not line: continue
            try:
                rec=json.loads(line)
            except Exception:
                parse_errors+=1; continue
            ts = rec.get("ts")
            # window filter: include records with ts in [WINDOW_START, WINDOW_END]; run headers at boundaries included
            if ts is not None:
                if file_min is None or ts<file_min: file_min=ts
                if file_max is None or ts>file_max: file_max=ts
            kind = rec.get("kind")
            if kind=="run":
                run_headers.append({"file": f, "ts": ts, "git_sha": rec.get("git_sha"), "book": rec.get("book_build_id"), "raw": rec})
            if ts is None or not (WINDOW_START-1 <= ts <= WINDOW_END+120):
                records_outside_window[kind]+=1
                # still count run headers outside? continue skipping main stats if clearly outside window end +120
                if ts is not None and ts > WINDOW_END+120:
                    continue
                if ts is not None and ts < WINDOW_START-1:
                    continue
            seg = seg_of(rec)
            if seg==0: seg = 1 if (ts and ts<SEG2_START) else 2
            file_seg = seg
            st = stats[seg]
            st["kinds"][kind]+=1
            kinds_all[kind]+=1
            total_records_window+=1
            if ts is not None:
                if st["ts_min"] is None or ts<st["ts_min"]: st["ts_min"]=ts
                if st["ts_max"] is None or ts>st["ts_max"]: st["ts_max"]=ts
            if kind=="rfq":
                st["rfq_total"]+=1
                st["in_denom"][str(rec.get("in_denominator"))]+=1
                st["preview"][str(rec.get("preview_10"))]+=1
                st["excluded_series_class"][str(rec.get("excluded_series_class"))]+=1
                st["creator_flagged"][str(rec.get("creator_flagged"))]+=1
                if "primary_class" in rec:
                    st["primary_present"]+=1
                    st["primary_class"][str(rec.get("primary_class"))]+=1
                if "leg_quotes" in rec:
                    st["leg_quotes_present"]+=1
                if "disposition" in rec:
                    st["disposition"][str(rec.get("disposition"))]+=1
                for fn in rec.get("flag_names") or []:
                    st["spam_flag_names"][fn]+=1
                if rec.get("is_fire"):
                    st["fires"]+=1
                    fire_records.append(rec)
                # NaN check: json.loads accepts NaN by default as float nan in values
                s=json.dumps(rec)
                if "NaN" in s: st["nan_strings"]+=1
            if kind=="followup":
                for k in rec.keys():
                    followup_settlement_keys[k]+=1
                # settlement-ish fields
                for k in ("settled","settlement","outcome","result","payout"):
                    if k in rec: st["settlement_fields"][k]+=1
            # auth / inactive evidence in any string values (cheap scan)
            low = line.lower()
            if "401" in low or "403" in low or "auth" in low and "fail" in low:
                st["auth_evidence"]+=1
            if "exchange_inactive" in low:
                st["exchange_inactive"]+=1
    if file_min is not None and file_seg is not None:
        # only include chunks whose max ts <= window end + small, and min >= window start - small
        chunk_times[file_seg].append((file_min, file_max, f))

print("parse_errors", parse_errors)
print("run_headers", [(r["ts"], r["git_sha"], r["file"].split("/")[-1]) for r in run_headers])
print("kinds_all_window", dict(kinds_all), "total_window", total_records_window)
print("outside_window", dict(records_outside_window))
for seg in (1,2):
    st=stats[seg]
    print(f"--- SEG{seg} ---")
    print(" kinds", dict(st["kinds"]))
    print(" ts range", st["ts_min"], st["ts_max"], datetime.fromtimestamp(st["ts_min"],timezone.utc).isoformat() if st["ts_min"] else None, datetime.fromtimestamp(st["ts_max"],timezone.utc).isoformat() if st["ts_max"] else None)
    print(" rfq_total", st["rfq_total"], "in_denom", dict(st["in_denom"]), "preview", dict(st["preview"]))
    print(" primary_class", dict(st["primary_class"]), "primary_present", st["primary_present"], "leg_quotes_present", st["leg_quotes_present"])
    print(" excluded_series_class", dict(st["excluded_series_class"]))
    print(" disposition", dict(st["disposition"]))
    print(" creator_flagged", dict(st["creator_flagged"]))
    print(" flag_names top", st["spam_flag_names"].most_common(15))
    print(" fires", st["fires"], "nan", st["nan_strings"], "auth_ev", st["auth_evidence"], "exchange_inactive", st["exchange_inactive"])
    # gaps between chunk max timestamps sorted
    ct=sorted(chunk_times[seg])
    gaps=[]
    for i in range(1,len(ct)):
        gap=ct[i][0]-ct[i-1][1]
        gaps.append((gap, ct[i-1][2], ct[i][2]))
    gaps.sort(reverse=True)
    print(" chunk count in window-ish", len(ct), "top gaps (sec, prevfile, nextfile):")
    for g,a,b in gaps[:10]:
        print(f"   {g:.1f}s  {os.path.basename(a)} -> {os.path.basename(b)}")
print("followup keys", followup_settlement_keys.most_common(30))
print("fire_records sample count", len(fire_records))
# settlement: look for any files elsewhere? print fire fields
if fire_records:
    print("fire keys sample", sorted(fire_records[0].keys()))
    sc=Counter()
    for r in fire_records:
        for k in r.keys():
            if "settl" in k.lower() or "outcome" in k.lower() or "payout" in k.lower(): sc[k]+=1
    print("fire settlement-ish keys", sc)
