"""NBC Sports prose pull driver -- SHARD 2 of 5 (Luc's parallel split, 2026-11-12).

Parameterized copy of ../run_pull_nbc.py. Phase-2 logic (window stop, clamp
termination, subject/mention marking, three-level dedupe, banking, failure
policy) is reused EXACTLY as in the original. Changes are only:
  - WHICH players: the 70 resolved players in shard2.json (resolution is done;
    phase 1 does not exist here and is never run).
  - WHERE state lives: progress -> shards/shard2_progress.jsonl, ledger
    checkpoint -> shards/shard2_ledger.json. The shared
    ../ledger_checkpoint.json is loaded READ-ONLY at startup to seed the
    dedupe seen-set; the shared nbc_pull_progress.jsonl and
    ledger_checkpoint.json are NEVER written by this process.
Banking target is unchanged: GCS prefix NBA/news/nbcsports_archive/ via the
module (per-player keys are unique per player id, so shards cannot collide).
Failure policy (unchanged): HTTP 403/429 aborts immediately as a block;
one retry on transient Timeout/ConnectionError; 5 consecutive player
failures abort as systematic; failed players are recorded, not banked.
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

# case population: identical to the original driver (window cutoffs derive from it)
cases = json.load(open(f"{RW_EV}/cases_gap.json"))
for c in cases:
    c["window_start"] = (date.fromisoformat(c["return_date"]) - timedelta(days=10)).isoformat()
cutoffs = nb.oldest_cutoff_by_player(cases)

# this shard's resolved players (resolution is DONE; never re-resolve)
shard = json.load(open(f"{SH}/shard2.json"))
refs = {rec["player"]: nb.PlayerRef(player=rec["player"], nbc_id=rec["nbc_id"],
                                    slug=rec["slug"])
        for rec in shard}
print(f"shard2: {len(refs)} players", flush=True)
missing_cutoffs = [n for n in refs if n not in cutoffs]
assert not missing_cutoffs, f"shard players without case cutoffs: {missing_cutoffs}"

# ---------------- phase 2: pull (original logic) ----------------
# Ledger: resume from MY checkpoint if it exists (it already embeds the seed);
# otherwise seed READ-ONLY from the shared checkpoint.
ledger_path = f"{SH}/shard2_ledger.json"
shared_ledger_path = f"{EV}/ledger_checkpoint.json"
ledger = nb.CorpusLedger()
if os.path.exists(ledger_path):
    ledger = nb.CorpusLedger.from_jsonable(json.load(open(ledger_path)))
    print(f"ledger resumed from shard checkpoint: {len(ledger.seen)} corpus items, "
          f"L1={ledger.level1_stops} L2={ledger.level2_dupes} L3={ledger.level3_mentions}",
          flush=True)
elif os.path.exists(shared_ledger_path):
    ledger = nb.CorpusLedger.from_jsonable(json.load(open(shared_ledger_path)))
    print(f"ledger seeded from shared checkpoint (read-only): {len(ledger.seen)} corpus items, "
          f"L1={ledger.level1_stops} L2={ledger.level2_dupes} L3={ledger.level3_mentions}",
          flush=True)

prog_path = f"{SH}/shard2_progress.jsonl"
banked_done = set()
if os.path.exists(prog_path):
    for line in open(prog_path):
        rec = json.loads(line)
        if rec.get("status") == "banked":
            banked_done.add(rec["player"])
print(f"phase 2: {len(banked_done)} already banked in this shard", flush=True)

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

print(f"SHARD2 PULL COMPLETE players={len(refs)} requests_this_process={total_requests} "
      f"corpus_items={len(ledger.seen)} L1={ledger.level1_stops} "
      f"L2={ledger.level2_dupes} L3={ledger.level3_mentions}", flush=True)
