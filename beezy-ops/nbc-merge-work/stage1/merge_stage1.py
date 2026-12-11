"""Stage-1 NBC corpus merge (Luc direction 2026-11-12: "beginning of the merge
now, and then backfill").

Merges a SNAPSHOT of the pull ledgers + the GCS-banked parsed/mentions files
for exactly the players banked in the snapshot progress files. Reads only
snapshot copies and the GCS export; never writes to any live pull file.

Outputs (in this dir):
  merged_ledger.json     CorpusLedger.to_jsonable format; the backfill stage
                         swaps this in as the shared ledger_checkpoint.json
                         once the pull completes.
  corpus/parsed/*.jsonl  one file per merged player, records verbatim,
                         deduped by corpus key under the merged ledger's
                         ownership (seen[key] = banked-under player id).
  corpus/mentions/*.jsonl per-player mention references, verbatim, deduped.
  corpus/nbc_player_map.csv  copy of the snapshot player map (loader input).
  mention_refs_index.json  banked-under id -> [{page_player_id, corpus_key}]
  manifest.json            full accounting (see bottom).
"""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SNAP = HERE / "snapshot"
EXPORT = HERE / "gcs_export"
CORPUS = HERE / "corpus"

SOURCES = [("checkpoint", "ledger_checkpoint.json", "nbc_pull_progress.jsonl")] + [
    (f"shard{i}", f"shard{i}_ledger.json", f"shard{i}_progress.jsonl") for i in range(1, 6)
]


def norm_key(k):
    """Loader identity (_corpus_key_nbc): (float ts, str headline, str|None subj)."""
    return (float(k[0]), str(k[1]), None if k[2] is None else str(k[2]))


def rec_key(rec):
    return norm_key((rec["published_ts"], rec["headline"], rec.get("subject_nbc_id")))


# ---------------------------------------------------------------- banked set
pmap = {}
with open(SNAP / "nbc_player_map.csv") as fh:
    for row in csv.DictReader(fh):
        pmap[row["player"]] = str(row["nbc_id"])
resolved_ids = set(pmap.values())

banked = {}  # player -> dict(source, nbc_id, records, mentions)
per_source_banked = {}
for src, _led, prog in SOURCES:
    last = {}
    for line in open(SNAP / prog):
        r = json.loads(line)
        last[r["player"]] = r
    b = {p: r for p, r in last.items() if r.get("status") == "banked"}
    per_source_banked[src] = len(b)
    for p, r in b.items():
        assert p not in banked, f"player banked by two sources: {p}"
        banked[p] = {
            "source": src,
            "nbc_id": str(r.get("nbc_id") or pmap[p]),
            "records_progress": r["records"],
            "mentions_progress": r.get("mentions", 0),
        }
banked_ids = {v["nbc_id"]: p for p, v in banked.items()}

# ---------------------------------------------------------------- ledgers
seen = {}            # norm_key -> owner id (str); first writer wins
player_seen = defaultdict(set)
contrib = {}         # source -> new keys contributed
dupe_keys = 0
conflicts = []
counters = {}
base_counters = None
for src, led_fn, _prog in SOURCES:
    d = json.load(open(SNAP / led_fn))
    counters[src] = {k: d[k] for k in ("level1_stops", "level2_dupes", "level3_mentions")}
    if base_counters is None:
        base_counters = counters[src]
    new = 0
    for raw_k, owner in d["seen"]:
        k = norm_key(raw_k)
        o = str(owner)
        if k in seen:
            dupe_keys += 1
            if seen[k] != o and len(conflicts) < 25:
                conflicts.append({"key": [k[0], k[1][:80], k[2]],
                                  "kept_owner": seen[k], "other_owner": o, "in": src})
            continue
        seen[k] = o
        new += 1
    contrib[src] = new
    for pid, keys in d["player_seen"].items():
        player_seen[str(pid)].update(norm_key(k) for k in keys)

merged_counters = {
    k: base_counters[k] + sum(counters[s][k] - base_counters[k] for s, _, _ in SOURCES[1:])
    for k in base_counters
}
seen_before = counters and len(json.load(open(SNAP / "ledger_checkpoint.json"))["seen"])

# ---------------------------------------------------------------- parsed files
parsed_export = {p.stem: p for p in (EXPORT / "parsed").glob("*.jsonl")}
mentions_export = {p.stem: p for p in (EXPORT / "mentions").glob("*.jsonl")}
extra_export_files = sorted(set(parsed_export) - set(banked_ids))

# pass 1: read every snapshot-banked player's file
file_rows = {}       # id -> [(key, raw_line)]
missing_files = []
for pid in sorted(banked_ids):
    path = parsed_export.get(pid)
    if path is None:
        missing_files.append({"player": banked_ids[pid], "nbc_id": pid})
        continue
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append((rec_key(json.loads(line)), line))
    file_rows[pid] = rows

# key -> set of files containing it
key_files = defaultdict(set)
for pid, rows in file_rows.items():
    for k, _ in rows:
        key_files[k].add(pid)

# pass 2: ownership assignment. Seen-owner wins if its file holds the key;
# otherwise the first (id-sorted) holding file adopts it.
orphans_adopted = 0
owner_file_lacked = 0
assigned = {}        # key -> pid
for k, files in key_files.items():
    owner = seen.get(k)
    if owner is not None and owner in files:
        assigned[k] = owner
    elif owner is not None:
        assigned[k] = sorted(files)[0]
        owner_file_lacked += 1
        seen[k] = assigned[k]
        player_seen[assigned[k]].add(k)
    else:
        assigned[k] = sorted(files)[0]
        orphans_adopted += 1
        seen[k] = assigned[k]
        player_seen[assigned[k]].add(k)

merged_players = {}
total_rows_in = 0
total_rows_out = 0
dupes_removed = 0
for pid, rows in file_rows.items():
    total_rows_in += len(rows)
    kept, kept_keys = [], set()
    for k, line in rows:
        if assigned[k] != pid:
            dupes_removed += 1
            continue
        if k in kept_keys:
            dupes_removed += 1
            continue
        kept_keys.add(k)
        kept.append(line)
    total_rows_out += len(kept)
    out = CORPUS / "parsed" / f"{pid}.jsonl"
    out.write_text("".join(l + "\n" for l in kept), encoding="utf-8")
    merged_players[banked_ids[pid]] = {
        "nbc_id": pid,
        "source": banked[banked_ids[pid]]["source"],
        "records_progress": banked[banked_ids[pid]]["records_progress"],
        "rows_in_file": len(rows),
        "rows_merged": len(kept),
    }

# ---------------------------------------------------------------- mentions
mention_rows_total = 0
mention_rows_merged = 0
mention_resolvable = 0
mention_pending = 0
refs_index = defaultdict(list)
players_with_mentions = 0
for pid in sorted(file_rows):
    path = mentions_export.get(pid)
    if path is None:
        continue
    kept, seen_lines = [], set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        mention_rows_total += 1
        rec = json.loads(line)
        dedupe_sig = json.dumps(rec["corpus_key"], sort_keys=True) + "|" + str(rec.get("banked_under_nbc_id"))
        if dedupe_sig in seen_lines:
            continue
        seen_lines.add(dedupe_sig)
        kept.append(line)
        under = str(rec.get("banked_under_nbc_id"))
        refs_index[under].append({"page_player_id": pid,
                                  "corpus_key": rec["corpus_key"]})
        if under in file_rows:
            mention_resolvable += 1
        else:
            mention_pending += 1
    if kept:
        players_with_mentions += 1
        (CORPUS / "mentions" / f"{pid}.jsonl").write_text(
            "".join(l + "\n" for l in kept), encoding="utf-8")
        mention_rows_merged += len(kept)

(HERE / "mention_refs_index.json").write_text(json.dumps(
    {k: refs_index[k] for k in sorted(refs_index)}, indent=1), encoding="utf-8")

# ---------------------------------------------------------------- merged ledger
merged_ledger = {
    "seen": [[[k[0], k[1], k[2]], seen[k]] for k in sorted(seen, key=lambda k: (k[0], k[1]))],
    "player_seen": {pid: [[k[0], k[1], k[2]] for k in sorted(keys, key=lambda k: (k[0], k[1]))]
                    for pid, keys in sorted(player_seen.items())},
    **merged_counters,
}
(HERE / "merged_ledger.json").write_text(json.dumps(merged_ledger), encoding="utf-8")
with open(SNAP / "nbc_player_map.csv") as fh:
    (CORPUS / "nbc_player_map.csv").write_text(fh.read(), encoding="utf-8")

# ---------------------------------------------------------------- manifest
snapshot_started = (SNAP / "SNAPSHOT_STARTED_UTC.txt").read_text().strip()
snapshot_finished = (SNAP / "SNAPSHOT_FINISHED_UTC.txt").read_text().strip()
manifest = {
    "stage": 1,
    "snapshot_started_utc": snapshot_started,
    "snapshot_finished_utc": snapshot_finished,
    "dedupe_rule": ("corpus key = (float published_ts, str headline, "
                    "str|None subject_nbc_id) — the loader's _corpus_key_nbc; "
                    "ledger precedence checkpoint > shard1..shard5 (earliest "
                    "banking wins ownership); a record is written only into "
                    "its owner player's merged parsed file"),
    "players_merged_count": len(merged_players),
    "players_merged": merged_players,
    "players_banked_per_source_progress": per_source_banked,
    "players_excluded_inflight": missing_files,
    "corpus_items_seen_before_checkpoint": seen_before,
    "corpus_items_seen_merged": len(seen),
    "ledger_contrib_new_keys": contrib,
    "ledger_dupe_key_instances": dupe_keys,
    "ledger_owner_conflicts_sample": conflicts,
    "ledger_counters_merged": merged_counters,
    "ledger_counters_note": ("checkpoint counters + sum of per-shard deltas "
                             "over the checkpoint seed (each shard ledger was "
                             "seeded from the checkpoint, counters included)"),
    "parsed_rows_in": total_rows_in,
    "parsed_rows_merged": total_rows_out,
    "parsed_dupes_removed": dupes_removed,
    "parsed_orphan_keys_adopted": orphans_adopted,
    "parsed_keys_owner_file_lacked": owner_file_lacked,
    "mention_rows_in": mention_rows_total,
    "mention_rows_merged": mention_rows_merged,
    "mention_refs_resolvable_now": mention_resolvable,
    "mention_refs_pending_backfill": mention_pending,
    "players_with_mentions_files": players_with_mentions,
    "gcs_export_files_total": len(parsed_export),
    "gcs_export_files_beyond_snapshot": extra_export_files,
    "resolved_players_total": len(resolved_ids),
}
(HERE / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in manifest.items() if k != "players_merged"}, indent=1))
print("players merged:", len(merged_players))
