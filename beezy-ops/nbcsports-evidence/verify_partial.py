"""Partial verification of the NBC corpus from BANKED artifacts only (run while
the full pull continues): prefix inventory, totals, spans, dedupe sanity,
per-level catch counters from the ledger checkpoint, and the Embiid Apr 2024
spot-parse from banked NBC rows. Kawhi's banked spot-parse stays pending until
phase 2 banks him (his gate probe evidence is separate)."""
import json
import sys
from collections import Counter

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-nbc")
from google.cloud import storage

from nba.data import nbcsports_archive as nb

EV = "/home/hatch/workspace/beezy/nbcsports-evidence"
client = storage.Client(project="concrete-crow-445205-m4")
bucket = client.bucket("concrete-crow-445205-m4-mlb-data")
blobs = list(bucket.list_blobs(prefix=nb.PREFIX + "/"))
by_kind = Counter()
sizes = Counter()
for b in blobs:
    kind = b.name[len(nb.PREFIX) + 1:].split("/")[0]
    by_kind[kind] += 1
    sizes[kind] += b.size
print(f"prefix objects: {len(blobs)} total, {sum(sizes.values())} bytes; by kind: {dict(by_kind)}")

prog = [json.loads(l) for l in open(f"{EV}/nbc_pull_progress.jsonl")]
banked = [r for r in prog if r.get("status") == "banked"]
failed = [r for r in prog if r.get("status") == "failed"]
print(f"progress: banked={len(banked)} failed_attempts={len(failed)} "
      f"pull_requests={sum(r.get('requests', 0) for r in banked)} "
      f"records={sum(r.get('records', 0) for r in banked)} "
      f"mentions={sum(r.get('mentions', 0) for r in banked)}")
print("stopped reasons:", dict(Counter(r.get("stopped") for r in banked)))
print("failures by type:", dict(Counter(r["error"].split(":")[0] for r in failed)))

ledger = nb.CorpusLedger.from_jsonable(json.load(open(f"{EV}/ledger_checkpoint.json")))
print(f"ledger: corpus_items={len(ledger.seen)} level1_stops={ledger.level1_stops} "
      f"level2_dupes={ledger.level2_dupes} level3_mentions={ledger.level3_mentions}")

# dedupe sanity + span across all banked parsed files for banked players
res = {}
for line in open(f"{EV}/nbc_resolution.jsonl"):
    rec = json.loads(line)
    if rec.get("resolved"):
        res[rec["player"]] = rec["resolved"]
all_keys = []
dates = []
dup_keys = 0
for r in banked:
    nid = res[r["player"]]["nbc_id"]
    rows = nb.load_parsed_corpus(nid, store=nb.storage)
    for row in rows:
        k = row["corpus_key"]
        all_keys.append((k[0], k[1], None if k[2] is None else str(k[2])))
        dates.append(row["published_date"])
seen_once = set()
for k in all_keys:
    if k in seen_once:
        dup_keys += 1
    seen_once.add(k)
print(f"banked full rows across {len(banked)} players: {len(all_keys)}, "
      f"duplicate corpus keys: {dup_keys}, span {min(dates)}..{max(dates)}")

# Embiid Apr 2024 spot-parse from banked NBC rows
rows = nb.load_parsed_corpus(res["Joel Embiid"]["nbc_id"], store=nb.storage)
win = [r for r in rows if "2024-03-23" <= r["published_date"] <= "2024-04-02"]
win.sort(key=lambda r: r["published_ts"])
print(f"\nEmbiid window 2024-03-23..2024-04-02: {len(win)} banked items "
      f"({sum(1 for r in win if r['is_subject'])} subject)")
for r in win:
    print(f"  {r['published_date']} subj={r['is_subject']} type={r['item_type']} "
          f"src={r['source_line']}\n    {r['headline']}")
