"""SHARD 5 of 5 of the historic NBC Sports prose pull (parallel split, 2026-11-12).
Parameterized copy of run_pull_nbc.py: phase 2 reused exactly; phase 1
(resolution) replaced by the pre-resolved shards/shard5.json player list;
progress + ledger state are shard-owned files under shards/.

Original header: Full historic NBC Sports prose pull driver (Luc-authorized 2026-11-11 redirect).
v2 (2026-11-12): resolution generalized after the first run exposed NBC's two
player-id forms and per-query search gaps.

Phase 1a: search resolution via the module resolver, checkpointed to
nbc_resolution.jsonl (only non-null resolutions count as done; nulls retry).
Phase 1b: sitemap harvest for the still-unresolved: walk the site's published
sitemap index newest-first, extract player links (both id forms), checkpointed
to nbc_sitemap_harvest.json after every file; stops when every pending name has
a candidate or files run out. Multi-id candidates are disambiguated by probing
each candidate's /news page 1 (the live feed wins). A final search retry sweeps
any remainder. Any exception in phase 1 aborts before archive requests.
Phase 2: per player, fetch + bank through the module with the SHARED corpus
ledger (streaming three-level dedupe), delay 2.6s + jitter 0.5, banking to
NBA/news/nbcsports_archive/. Ledger checkpointed after every player; progress
to nbc_pull_progress.jsonl. Failure policy: HTTP 403/429 aborts IMMEDIATELY;
5 consecutive player failures abort as systematic; other failures recorded.
"""
import csv
import json
import os
import re
import sys
import time
import traceback
from datetime import date, timedelta

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-nbc")

import requests

from nba.data import nbcsports_archive as nb

EV = "/home/hatch/workspace/beezy/nbcsports-evidence"
RW_EV = "/home/hatch/workspace/beezy/rotowire-fix-evidence"
PACE_S = 2.6

assert os.environ.get("NBCSPORTS_PULL_ENABLED") == "1", "env gate not set"
assert os.environ.get("GCS_BUCKET") == "concrete-crow-445205-m4-mlb-data", "bucket env wrong"

cases = json.load(open(f"{RW_EV}/cases_gap.json"))
for c in cases:
    c["window_start"] = (date.fromisoformat(c["return_date"]) - timedelta(days=10)).isoformat()
players_sorted = sorted({c["player"] for c in cases})
print(f"cases={len(cases)} players={len(players_sorted)}", flush=True)

# ---------------- shard 5: refs from the pre-resolved shard file ----------------
# Resolution is DONE upstream (the 386 resolved players were split across 5
# shards by the parent). This driver never re-resolves anyone, never writes
# nbc_resolution.jsonl / nbc_player_map.csv / the shared progress file / the
# shared ledger. Its own state lives under shards/ (shard5_progress.jsonl,
# shard5_ledger.json); the shared ledger_checkpoint.json is read ONLY as the
# dedupe seen-set seed.
SHARD_DIR = f"{EV}/shards"
shard = json.load(open(f"{SHARD_DIR}/shard5.json"))
refs = {s["player"]: nb.PlayerRef(player=s["player"], nbc_id=s["nbc_id"], slug=s["slug"])
        for s in shard}
print(f"shard 5: {len(refs)} players from shard5.json", flush=True)

# ---------------- phase 2: pull ----------------
by_player = {}
for c in cases:
    by_player.setdefault(c["player"], []).append(c)
cutoffs = nb.oldest_cutoff_by_player(cases)

ledger_path = f"{SHARD_DIR}/shard5_ledger.json"
seed_path = ledger_path if os.path.exists(ledger_path) else f"{EV}/ledger_checkpoint.json"
ledger = nb.CorpusLedger()
if os.path.exists(seed_path):
    ledger = nb.CorpusLedger.from_jsonable(json.load(open(seed_path)))
    print(f"ledger seeded from {seed_path}: {len(ledger.seen)} corpus items, "
          f"L1={ledger.level1_stops} L2={ledger.level2_dupes} L3={ledger.level3_mentions}",
          flush=True)

prog_path = f"{SHARD_DIR}/shard5_progress.jsonl"
banked_done = set()
if os.path.exists(prog_path):
    for line in open(prog_path):
        rec = json.loads(line)
        if rec.get("status") == "banked":
            banked_done.add(rec["player"])
print(f"phase 2: {len(banked_done)} already banked", flush=True)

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

print(f"SHARD5 PULL COMPLETE players={len(refs)} requests_this_process={total_requests} "
      f"corpus_items={len(ledger.seen)} L1={ledger.level1_stops} "
      f"L2={ledger.level2_dupes} L3={ledger.level3_mentions}", flush=True)
