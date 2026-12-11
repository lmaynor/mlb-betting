"""NBC Sports prose pull driver -- SHARD 3 of 5 (Luc-authorized parallel split,
2026-11-12). Copy of run_pull_nbc.py parameterized for one shard:

- Phase 1 (resolution) is REMOVED: the shard file shards/shard3.json carries
  player / nbc_id / slug for this shard's 70 players, already resolved.
- Phase 2 (fetch + bank, window stop, clamp termination, subject/mention
  marking, three-level dedupe, failure policy) is the original driver's code,
  unchanged; only the player set and the state-file locations differ.
- State isolation: progress -> shards/shard3_progress.jsonl, ledger
  checkpoints -> shards/shard3_ledger.json. The dedupe seen-set is SEEDED at
  startup from the shared ledger_checkpoint.json, which is opened READ-ONLY;
  this driver never writes the shared nbc_pull_progress.jsonl or
  ledger_checkpoint.json. Banking goes to the same GCS prefix
  NBA/news/nbcsports_archive/ (per-player keys are unique per player id).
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
SHARDS = f"{EV}/shards"
RW_EV = "/home/hatch/workspace/beezy/rotowire-fix-evidence"
PACE_S = 2.6

assert os.environ.get("NBCSPORTS_PULL_ENABLED") == "1", "env gate not set"
assert os.environ.get("GCS_BUCKET") == "concrete-crow-445205-m4-mlb-data", "bucket env wrong"

cases = json.load(open(f"{RW_EV}/cases_gap.json"))
for c in cases:
    c["window_start"] = (date.fromisoformat(c["return_date"]) - timedelta(days=10)).isoformat()
print(f"cases={len(cases)}", flush=True)

shard = json.load(open(f"{SHARDS}/shard3.json"))
refs = {r["player"]: nb.PlayerRef(player=r["player"], nbc_id=r["nbc_id"], slug=r["slug"])
        for r in shard}
print(f"shard3: {len(refs)} players from shard file", flush=True)

# ---------------- phase 2: pull (original driver logic, shard-scoped) ----------------
by_player = {}
for c in cases:
    by_player.setdefault(c["player"], []).append(c)
cutoffs = nb.oldest_cutoff_by_player(cases)
missing_cutoffs = [n for n in refs if n not in cutoffs]
assert not missing_cutoffs, f"shard players missing from case cutoffs: {missing_cutoffs}"

# Seed the dedupe ledger from the SHARED checkpoint, read-only. All checkpoint
# writes below go to this shard's own ledger file.
shared_ledger_path = f"{EV}/ledger_checkpoint.json"
ledger_path = f"{SHARDS}/shard3_ledger.json"
ledger = nb.CorpusLedger()
if os.path.exists(ledger_path):
    ledger = nb.CorpusLedger.from_jsonable(json.load(open(ledger_path)))
    print(f"shard ledger loaded: {len(ledger.seen)} corpus items, "
          f"L1={ledger.level1_stops} L2={ledger.level2_dupes} L3={ledger.level3_mentions}",
          flush=True)
elif os.path.exists(shared_ledger_path):
    ledger = nb.CorpusLedger.from_jsonable(json.load(open(shared_ledger_path)))
    print(f"ledger seeded from shared checkpoint: {len(ledger.seen)} corpus items, "
          f"L1={ledger.level1_stops} L2={ledger.level2_dupes} L3={ledger.level3_mentions}",
          flush=True)

prog_path = f"{SHARDS}/shard3_progress.jsonl"
banked_done = set()
if os.path.exists(prog_path):
    for line in open(prog_path):
        rec = json.loads(line)
        if rec.get("status") == "banked":
            banked_done.add(rec["player"])
# Belt-and-braces: never re-pull a player the main driver already banked
# (shared progress read read-only; expected empty for this shard).
shared_prog = f"{EV}/nbc_pull_progress.jsonl"
if os.path.exists(shared_prog):
    for line in open(shared_prog):
        rec = json.loads(line)
        if rec.get("status") == "banked":
            banked_done.add(rec["player"])
print(f"phase 2 (shard3): {len(banked_done & set(refs))} of {len(refs)} already banked",
      flush=True)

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

print(f"SHARD3 PULL COMPLETE players={len(refs)} requests_this_process={total_requests} "
      f"corpus_items={len(ledger.seen)} L1={ledger.level1_stops} "
      f"L2={ledger.level2_dupes} L3={ledger.level3_mentions}", flush=True)
