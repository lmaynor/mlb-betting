"""Post-pull verification from BANKED ARTIFACTS ONLY (no live re-fetch).

Reads the GCS prefix listing + every parsed JSONL + the driver's checkpoint files and
emits verify_pull_results.json: prefix object/row counts, banked date span, the three
seeds' case-window coverage, dedupe sanity across the whole corpus, and spot-parses of
the two depth-check cases (Embiid Apr 2024 return; Kawhi Dec 29 2024 - Jan 5 2025,
whose six blurbs must include the contradictory 'Ruled out for Saturday').
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rotowire-fix")

from google.cloud import storage

from nba.data import rotowire_archive as rw

EV = "/home/hatch/workspace/beezy/rotowire-fix-evidence"
BUCKET = "concrete-crow-445205-m4-mlb-data"
PREFIX = "NBA/news/rotowire_archive/"

client = storage.Client(project="concrete-crow-445205-m4")
bucket = client.bucket(BUCKET)
blobs = list(bucket.list_blobs(prefix=PREFIX))
kinds = Counter()
bytes_by_kind = Counter()
for b in blobs:
    rest = b.name[len(PREFIX):]
    kind = rest.split("/")[0]
    kinds[kind] += 1
    bytes_by_kind[kind] += b.size or 0

cases = [rw.ReturnCase(**row) for row in json.load(open(f"{EV}/cases_gap.json"))]
windows = {}
for c in cases:
    windows.setdefault(c.player, []).append(c)

player_map = {}
for line in open(f"{EV}/resolution.jsonl"):
    rec = json.loads(line)
    if rec["resolved"]:
        player_map[rec["player"]] = rec["resolved"]["rotowire_id"]

total_rows = 0
all_dates = []
dup_keys = 0
concat_suspects = 0
seed_windows = {}
corpora = {}
for name, rid in sorted(player_map.items()):
    recs = rw.load_parsed_corpus(rid, store=rw.storage)
    corpora[rid] = recs
    total_rows += len(recs)
    all_dates.extend(r["published_date"] for r in recs)
    keys = [(r["rotowire_id"], r["published_ts"], r["headline"]) for r in recs]
    dup_keys += len(keys) - len(set(keys))
    heads = {r["headline"] for r in recs}
    for r in recs:
        if any(h != r["headline"] and h in r["body"] for h in heads):
            concat_suspects += 1
            break
    if name in ("Joel Embiid", "Kawhi Leonard", "Paolo Banchero"):
        covered = 0
        for c in windows[name]:
            n = len(rw.slice_window(
                [rw.BlurbRecord(player=name, rotowire_id=rid, fetched_at="",
                                source="banked", injury_tag=None, **{
                                    k: r[k] for k in ("published_date", "published_ts",
                                                      "headline", "body")})
                 for r in recs], c.return_date))
            covered += 1 if n else 0
        seed_windows[name] = {"cases": len(windows[name]), "cases_with_blurbs": covered,
                              "records": len(recs)}

embiid = corpora.get(3572, [])
embiid_window = sorted(
    (r for r in embiid if "2024-03-27" <= r["published_date"] <= "2024-04-02"),
    key=lambda r: (r["published_date"], r["headline"]))
kawhi = corpora.get(3195, [])
kawhi_window = sorted(
    (r for r in kawhi if "2024-12-29" <= r["published_date"] <= "2025-01-05"),
    key=lambda r: (r["published_date"], r["headline"]))

progress = [json.loads(l) for l in open(f"{EV}/pull_progress_full.jsonl")]
prog_counts = Counter(r.get("status") for r in progress)
failures = [r for r in progress if r.get("status") == "failed"]
resolution = [json.loads(l) for l in open(f"{EV}/resolution.jsonl")]

out = {
    "prefix_objects": dict(kinds),
    "prefix_bytes": dict(bytes_by_kind),
    "total_objects": len(blobs),
    "players_resolved": len(player_map),
    "players_unresolved": len(resolution) - len(player_map),
    "unresolved_names": [r["player"] for r in resolution if not r["resolved"]],
    "progress_status_counts": dict(prog_counts),
    "failures": failures,
    "total_requests_progress": sum(r.get("requests", 0) for r in progress),
    "total_parsed_rows": total_rows,
    "banked_date_span": [min(all_dates), max(all_dates)] if all_dates else None,
    "duplicate_dedupe_keys": dup_keys,
    "players_with_concat_suspect": concat_suspects,
    "seed_windows": seed_windows,
    "embiid_apr2024_spot": [{"date": r["published_date"], "headline": r["headline"],
                             "body": r["body"]} for r in embiid_window],
    "kawhi_jan2025_spot": [{"date": r["published_date"], "headline": r["headline"],
                            "body": r["body"]} for r in kawhi_window],
}
with open(f"{EV}/verify_pull_results.json", "w") as fh:
    json.dump(out, fh, indent=1)
print(json.dumps({k: v for k, v in out.items()
                  if k not in ("embiid_apr2024_spot", "kawhi_jan2025_spot")}, indent=1))
print("EMBIID SPOT:", [(r["date"], r["headline"]) for r in out["embiid_apr2024_spot"]])
print("KAWHI SPOT:", [(r["date"], r["headline"]) for r in out["kawhi_jan2025_spot"]])
