"""Smoke: pull ONE seed player (Banchero, real cases) through the gated module entry point,
record the result into pull_progress.jsonl in the driver's format, print banked keys."""
import json
import os
import sys

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rotowire-fix")
from nba.data import rotowire_archive as rw

EV = "/home/hatch/workspace/beezy/rotowire-fix-evidence"
assert os.environ.get("ROTOWIRE_PULL_ENABLED") == "1"
cases = [rw.ReturnCase(**r) for r in json.load(open(f"{EV}/cases_gap.json"))
         if r["player"] == "Paolo Banchero"]
ref = rw.PlayerRef(player="Paolo Banchero", rotowire_id=5700, slug="paolo-banchero")
print("cases:", len(cases), "earliest window:", min(c.window_start for c in cases), flush=True)
res = rw.run_historic_pull([ref], cases, execute=True, delay=2.6, jitter=0.5, store=rw.storage)
print(json.dumps(res, indent=1, default=str)[:1500], flush=True)
rec = {"player": "Paolo Banchero", **res["players"][0]}
with open(f"{EV}/pull_progress.jsonl", "a") as fh:
    fh.write(json.dumps(rec, default=str) + "\n")
print("recorded to pull_progress.jsonl", flush=True)
