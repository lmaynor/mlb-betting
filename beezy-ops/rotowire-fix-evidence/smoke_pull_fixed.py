"""Two-player smoke for the FIXED puller (Luc-authorized 2026-11-11): Banchero 5700
(overwrites the corrupt parsed file wholesale) and Embiid 3572 (deepest archive,
~900 updates). Runs through the module's own gated run_historic_pull from the PR #240
branch worktree, delay 2.6s + jitter 0.5, banking via mlb_core.storage.
Any exception aborts loudly; verification happens separately from banked files.
"""
import json
import os
import sys

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rotowire-fix")

from nba.data import rotowire_archive as rw

EV = "/home/hatch/workspace/beezy/rotowire-fix-evidence"
assert os.environ.get("ROTOWIRE_PULL_ENABLED") == "1", "env gate not set"
assert os.environ.get("GCS_BUCKET") == "concrete-crow-445205-m4-mlb-data", "bucket env wrong"

cases = [rw.ReturnCase(**row) for row in json.load(open(f"{EV}/cases_gap.json"))]
by_player = {}
for c in cases:
    by_player.setdefault(c.player, []).append(c)

SMOKE = [rw.PlayerRef(player="Paolo Banchero", rotowire_id=5700, slug="paolo-banchero"),
         rw.PlayerRef(player="Joel Embiid", rotowire_id=3572, slug="joel-embiid")]

results = {}
for ref in SMOKE:
    res = rw.run_historic_pull([ref], by_player[ref.player], execute=True,
                               delay=2.6, jitter=0.5, store=rw.storage)
    assert res["status"] == "done", res
    results[ref.player] = res["players"][0]
    print(f"SMOKE {ref.player}: {json.dumps(res['players'][0], default=str)}", flush=True)

with open(f"{EV}/smoke_fixed_results.json", "w") as fh:
    json.dump(results, fh, indent=1, default=str)
print("SMOKE COMPLETE", flush=True)
