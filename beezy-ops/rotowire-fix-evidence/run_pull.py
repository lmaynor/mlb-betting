"""Historic RotoWire prose pull driver (Luc-authorized 2026-11-11).

Phase 1: resolve every gap-case player with the FIXED resolver (PR #240 branch code),
2.6s pacing, progress checkpointed to resolution.jsonl (resume-safe). Any exception
(non-200 / block signal) aborts the whole run before a single archive request.
Phase 2: per player, call the module's own gated rw.run_historic_pull (env flag +
execute), delay 2.6s + jitter 0.5, banking via mlb_core.storage to
NBA/news/rotowire_archive/. Each player's result is appended to pull_progress.jsonl;
already-banked players are skipped on resume. Any exception aborts the run (the
failing player is recorded in pull_abort.json) -- partial banking stays banked.
"""
import csv
import json
import os
import sys
import time
import traceback

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rotowire-fix")

import requests

from nba.data import rotowire_archive as rw

EV = "/home/hatch/workspace/beezy/rotowire-fix-evidence"
PACE_S = 2.6

assert os.environ.get("ROTOWIRE_PULL_ENABLED") == "1", "env gate not set"
assert os.environ.get("GCS_BUCKET") == "concrete-crow-445205-m4-mlb-data", "bucket env wrong"

cases = [rw.ReturnCase(**{k: v for k, v in row.items()}) for row in json.load(open(f"{EV}/cases_gap.json"))]
players_sorted = sorted({c.player for c in cases})
print(f"cases={len(cases)} players={len(players_sorted)}", flush=True)

# ---------------- phase 1: resolution ----------------
res_path = f"{EV}/resolution.jsonl"
done = {}
if os.path.exists(res_path):
    for line in open(res_path):
        rec = json.loads(line)
        done[rec["player"]] = rec
session = requests.Session()
for i, name in enumerate(players_sorted):
    if name in done:
        continue
    if i:
        time.sleep(PACE_S)
    try:
        ref = rw.resolve_player(session, name)
    except Exception:
        with open(f"{EV}/resolution_abort.json", "w") as fh:
            json.dump({"player": name, "traceback": traceback.format_exc()}, fh, indent=1)
        print(f"RESOLUTION ABORT at {name}", flush=True)
        sys.exit(3)
    rec = {"player": name, "resolved": None if ref is None else
           {"rotowire_id": ref.rotowire_id, "slug": ref.slug}}
    with open(res_path, "a") as fh:
        fh.write(json.dumps(rec) + "\n")
    done[name] = rec
    if (i + 1) % 50 == 0:
        print(f"resolved {i + 1}/{len(players_sorted)}", flush=True)

refs = {}
for name, rec in done.items():
    if rec["resolved"]:
        refs[name] = rw.PlayerRef(player=name, rotowire_id=rec["resolved"]["rotowire_id"],
                                  slug=rec["resolved"]["slug"])
unresolved = [n for n in players_sorted if n not in refs]
with open(f"{EV}/player_map.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["player", "rotowire_id", "slug"])
    for name in sorted(refs):
        w.writerow([name, refs[name].rotowire_id, refs[name].slug])
print(f"phase 1 done: resolved={len(refs)} unresolved={len(unresolved)}", flush=True)
print("unresolved:", unresolved, flush=True)

# ---------------- phase 2: pull ----------------
by_player = {}
for c in cases:
    by_player.setdefault(c.player, []).append(c)
prog_path = f"{EV}/pull_progress.jsonl"
banked_done = set()
if os.path.exists(prog_path):
    for line in open(prog_path):
        rec = json.loads(line)
        if rec.get("status") == "banked":
            banked_done.add(rec["player"])
total_requests = 0
for i, name in enumerate(sorted(refs)):
    if name in banked_done:
        continue
    try:
        res = rw.run_historic_pull([refs[name]], by_player[name], execute=True,
                                   delay=PACE_S, jitter=0.5, store=rw.storage)
    except Exception:
        with open(f"{EV}/pull_abort.json", "w") as fh:
            json.dump({"player": name, "traceback": traceback.format_exc()}, fh, indent=1)
        print(f"PULL ABORT at {name}", flush=True)
        sys.exit(4)
    if res.get("status") != "done":
        with open(f"{EV}/pull_abort.json", "w") as fh:
            json.dump({"player": name, "unexpected_status": res.get("status")}, fh, indent=1)
        print(f"PULL ABORT at {name}: status={res.get('status')}", flush=True)
        sys.exit(5)
    rec = res["players"][0] if res.get("players") else {"player": name, "status": "no_result"}
    rec = {"player": name, **rec}
    with open(prog_path, "a") as fh:
        fh.write(json.dumps(rec, default=str) + "\n")
    total_requests += rec.get("requests", 0)
    if (i + 1) % 25 == 0:
        print(f"pulled {i + 1}/{len(refs)} requests_so_far={total_requests}", flush=True)

print(f"PULL COMPLETE players={len(refs)} requests_this_process={total_requests}", flush=True)
