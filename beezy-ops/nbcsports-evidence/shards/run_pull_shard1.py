"""SHARD 1 of 5 -- parallel NBC Sports prose pull (Luc's divide-and-conquer,
Nov 12, 2026). Parameterized copy of run_pull_nbc.py phase 2 ONLY:

- Player set: shards/shard1.json (resolution already done; no phase 1 here).
- Progress file: shards/shard1_progress.jsonl (own file; the shared
  nbc_pull_progress.jsonl is never written).
- Ledger: seeded READ-ONLY from the shared ledger_checkpoint.json on first
  start; checkpointed after every player to shards/shard1_ledger.json (the
  shared ledger_checkpoint.json is never written).
- Everything else -- window stop via oldest_cutoff_by_player on the same
  case set, clamp termination, subject/mention marking, three-level dedupe,
  banking via nb.bank_player_pull, 2.6s + jitter 0.5 pacing, one transient
  retry, HTTP 403/429 abort, 5-consecutive-failure abort -- is the original
  driver's logic, unchanged.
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

assert os.environ.get("NBCSPORTS_PULL_ENABLED") == "1", "env gate not set"
assert os.environ.get("GCS_BUCKET") == "concrete-crow-445205-m4-mlb-data", "bucket env wrong"

cases = json.load(open(f"{RW_EV}/cases_gap.json"))
for c in cases:
    c["window_start"] = (date.fromisoformat(c["return_date"]) - timedelta(days=10)).isoformat()
cutoffs = nb.oldest_cutoff_by_player(cases)

shard = json.load(open(f"{SH}/shard1.json"))
refs = {e["player"]: nb.PlayerRef(player=e["player"], nbc_id=e["nbc_id"], slug=e["slug"])
        for e in shard}
print(f"shard1: cases={len(cases)} shard_players={len(refs)}", flush=True)

ledger_path = f"{SH}/shard1_ledger.json"
seed_path = f"{EV}/ledger_checkpoint.json"
ledger = nb.CorpusLedger()
if os.path.exists(ledger_path):
    ledger = nb.CorpusLedger.from_jsonable(json.load(open(ledger_path)))
    print(f"ledger loaded (own checkpoint): {len(ledger.seen)} corpus items, "
          f"L1={ledger.level1_stops} L2={ledger.level2_dupes} L3={ledger.level3_mentions}",
          flush=True)
elif os.path.exists(seed_path):
    ledger = nb.CorpusLedger.from_jsonable(json.load(open(seed_path)))
    print(f"ledger seeded from shared checkpoint (read-only): {len(ledger.seen)} corpus items, "
          f"L1={ledger.level1_stops} L2={ledger.level2_dupes} L3={ledger.level3_mentions}",
          flush=True)

prog_path = f"{SH}/shard1_progress.jsonl"
banked_done = set()
if os.path.exists(prog_path):
    for line in open(prog_path):
        rec = json.loads(line)
        if rec.get("status") == "banked":
            banked_done.add(rec["player"])
print(f"shard1 phase 2: {len(banked_done)} already banked in this shard", flush=True)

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
        print(f"shard1 pulled {i + 1}/{len(refs)} requests_so_far={total_requests} "
              f"corpus={len(ledger.seen)}", flush=True)

print(f"SHARD1 PULL COMPLETE players={len(refs)} requests_this_process={total_requests} "
      f"corpus_items={len(ledger.seen)} L1={ledger.level1_stops} "
      f"L2={ledger.level2_dupes} L3={ledger.level3_mentions}", flush=True)
