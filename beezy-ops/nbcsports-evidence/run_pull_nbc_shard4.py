"""NBC Sports prose pull driver — SHARD 4 of 5 (parallel divide-and-conquer,
Luc's direction 2026-11-12).

Derived from run_pull_nbc.py (copied, never edited). Phase-2 logic is reused
exactly: window stop, clamp termination, subject/mention marking, three-level
dedupe, banking to NBA/news/nbcsports_archive/. Changes vs the original:
  - Phase 1 (resolution) is SKIPPED: shard membership + nbc_id/slug come from
    shards/shard4.json (resolution already done).
  - Only this shard's players are processed.
  - Progress goes to shards/shard4_progress.jsonl; the ledger checkpoint is
    shards/shard4_ledger.json. The shared ledger_checkpoint.json is loaded
    READ-ONLY at startup to seed the dedupe seen-set and is NEVER written.
    On restart, this shard's own ledger (seed + own progress) wins.
Failure policy (unchanged): HTTP 403/429 aborts IMMEDIATELY (block signal);
one retry on transient timeout/connection errors; 5 consecutive player
failures abort as systematic; other failures are recorded, not banked.
"""
import json
import os
import sys
import time
from datetime import date, timedelta

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-nbc")

import requests

from nba.data import nbcsports_archive as nb

EV = "/home/hatch/workspace/beezy/nbcsports-evidence"
SH = f"{EV}/shards"
RW_EV = "/home/hatch/workspace/beezy/rotowire-fix-evidence"
PACE_S = 2.6
SHARD_NO = 4

assert os.environ.get("NBCSPORTS_PULL_ENABLED") == "1", "env gate not set"
assert os.environ.get("GCS_BUCKET") == "concrete-crow-445205-m4-mlb-data", "bucket env wrong"

cases = json.load(open(f"{RW_EV}/cases_gap.json"))
for c in cases:
    c["window_start"] = (date.fromisoformat(c["return_date"]) - timedelta(days=10)).isoformat()
print(f"cases={len(cases)}", flush=True)

shard = json.load(open(f"{SH}/shard{SHARD_NO}.json"))
refs = {e["player"]: nb.PlayerRef(player=e["player"], nbc_id=e["nbc_id"], slug=e["slug"])
        for e in shard}
print(f"shard {SHARD_NO}: {len(refs)} players", flush=True)

cutoffs = nb.oldest_cutoff_by_player(cases)
missing_cutoffs = [n for n in refs if n not in cutoffs]
if missing_cutoffs:
    print(f"ABORT: shard players missing from case cutoffs: {missing_cutoffs}", flush=True)
    sys.exit(2)

# ---------------- ledger: seed read-only from shared, checkpoint to shard ----------------
shared_ledger_path = f"{EV}/ledger_checkpoint.json"
ledger_path = f"{SH}/shard{SHARD_NO}_ledger.json"
ledger = nb.CorpusLedger()
if os.path.exists(ledger_path):
    ledger = nb.CorpusLedger.from_jsonable(json.load(open(ledger_path)))
    print(f"ledger loaded (own shard checkpoint): {len(ledger.seen)} corpus items, "
          f"L1={ledger.level1_stops} L2={ledger.level2_dupes} L3={ledger.level3_mentions}",
          flush=True)
elif os.path.exists(shared_ledger_path):
    ledger = nb.CorpusLedger.from_jsonable(json.load(open(shared_ledger_path)))
    print(f"ledger seeded (shared, read-only): {len(ledger.seen)} corpus items, "
          f"L1={ledger.level1_stops} L2={ledger.level2_dupes} L3={ledger.level3_mentions}",
          flush=True)

prog_path = f"{SH}/shard{SHARD_NO}_progress.jsonl"
banked_done = set()
if os.path.exists(prog_path):
    for line in open(prog_path):
        rec = json.loads(line)
        if rec.get("status") == "banked":
            banked_done.add(rec["player"])
print(f"phase 2 (shard {SHARD_NO}): {len(banked_done)} already banked in this shard", flush=True)

session = requests.Session()
total_requests = 0
consecutive_failures = 0
for i, name in enumerate(sorted(refs)):
    if name in banked_done:
        continue
    ref = refs[name]
    try:
        for attempt in (1, 2):
            try:
                pull = nb.fetch_player_archive(session, ref, oldest_date=cutoffs[name],
                                               delay=PACE_S, jitter=0.5, ledger=ledger,
                                               timeout=60.0)
                banked = nb.bank_player_pull(ref, pull, store=nb.storage)
                break
            except Exception as exc2:
                transient = ("Timeout" in type(exc2).__name__
                             or "ConnectionError" in type(exc2).__name__)
                if attempt == 1 and transient:
                    print(f"RETRY {name}: {type(exc2).__name__} (transient)", flush=True)
                    time.sleep(15)
                    continue
                raise
        rec = {"player": name, "status": "banked", **banked}
        consecutive_failures = 0
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"
        with open(prog_path, "a") as fh:
            fh.write(json.dumps({"player": name, "status": "failed", "error": err}) + "\n")
        print(f"FAILED {name}: {err}", flush=True)
        if "HTTP 403" in err or "HTTP 429" in err:
            print("ABORT: block signal (403/429) -- posture rule", flush=True)
            sys.exit(6)
        consecutive_failures += 1
        if consecutive_failures >= 5:
            print("ABORT: 5 consecutive player failures -- systematic", flush=True)
            sys.exit(7)
        continue
    with open(prog_path, "a") as fh:
        fh.write(json.dumps(rec, default=str) + "\n")
    with open(ledger_path, "w") as fh:
        json.dump(ledger.to_jsonable(), fh)
    total_requests += rec.get("requests", 0)
    if (i + 1) % 25 == 0:
        print(f"pulled {i + 1}/{len(refs)} requests_so_far={total_requests} "
              f"corpus={len(ledger.seen)}", flush=True)

print(f"SHARD {SHARD_NO} PULL COMPLETE players={len(refs)} requests_this_process={total_requests} "
      f"corpus_items={len(ledger.seen)} L1={ledger.level1_stops} "
      f"L2={ledger.level2_dupes} L3={ledger.level3_mentions}", flush=True)
