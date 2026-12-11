"""Full historic RotoWire prose pull (Luc-authorized 2026-11-11), fixed-puller variant
of run_pull.py, from the PR #240 branch worktree (fix stack commit 4a6e0f6).

Phase 1: resolve every gap-case player with the FIXED resolver, 2.6s pacing,
checkpointed to resolution.jsonl (resume-safe). Any exception (non-200 / block
signal) aborts the whole run before a single archive request.
Phase 2: per player, the module's own gated rw.run_historic_pull (env flag +
execute), delay 2.6s + jitter 0.5, banking via mlb_core.storage to
NBA/news/rotowire_archive/. Progress checkpointed to pull_progress_full.jsonl,
pre-seeded with the two verified smoke players (5700: 333 records, 3572: 906)
so they are skipped. Already-banked players are skipped on resume.
Failure policy: an HTTP 403/429 anywhere aborts the run IMMEDIATELY (posture
rule); 5 consecutive player failures abort as systematic; any other per-player
failure is recorded in the progress file and the run continues.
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

cases = [rw.ReturnCase(**row) for row in json.load(open(f"{EV}/cases_gap.json"))]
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
prog_path = f"{EV}/pull_progress_full.jsonl"
if not os.path.exists(prog_path):
    smoke = json.load(open(f"{EV}/smoke_fixed_results.json"))
    with open(prog_path, "w") as fh:
        for name, rec in smoke.items():
            fh.write(json.dumps({"player": name, "via": "smoke", **rec}) + "\n")
banked_done = set()
if os.path.exists(prog_path):
    for line in open(prog_path):
        rec = json.loads(line)
        if rec.get("status") == "banked":
            banked_done.add(rec["player"])
total_requests = 0
consecutive_failures = 0
for i, name in enumerate(sorted(refs)):
    if name in banked_done:
        continue
    try:
        res = rw.run_historic_pull([refs[name]], by_player[name], execute=True,
                                   delay=PACE_S, jitter=0.5, store=rw.storage)
        if res.get("status") != "done":
            raise RuntimeError(f"unexpected status {res.get('status')}")
        rec = res["players"][0] if res.get("players") else {"status": "no_result"}
        rec = {"player": name, **rec}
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
    total_requests += rec.get("requests", 0)
    if (i + 1) % 25 == 0:
        print(f"pulled {i + 1}/{len(refs)} requests_so_far={total_requests}", flush=True)

print(f"PULL COMPLETE players={len(refs)} requests_this_process={total_requests}", flush=True)
