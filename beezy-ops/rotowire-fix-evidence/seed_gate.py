"""Seed gate: run the FIXED resolve_player (from the rotowire-fix worktree) live for the
three verified seeds with the module's own anonymized headers. Requires EXACT id matches:
Embiid 3572, Kawhi 3195, Banchero 5700. Output JSON is the gate evidence."""
import json
import sys
import time

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rotowire-fix")

import requests

from nba.data import rotowire_archive as rw

EXPECT = {"Joel Embiid": 3572, "Kawhi Leonard": 3195, "Paolo Banchero": 5700}

session = requests.Session()
results = []
for i, (name, want_id) in enumerate(EXPECT.items()):
    if i:
        time.sleep(3.0)  # polite pacing between the three gate calls
    ref = rw.resolve_player(session, name)
    got = None if ref is None else {"player": ref.player, "rotowire_id": ref.rotowire_id, "slug": ref.slug}
    results.append({"name": name, "expected_id": want_id, "resolved": got,
                    "exact_match": bool(ref) and ref.rotowire_id == want_id})
    print(results[-1])

gate = {"gate": "seed_verification_live_fixed_resolver", "all_exact": all(r["exact_match"] for r in results),
        "results": results}
with open("/home/hatch/workspace/beezy/rotowire-fix-evidence/seed_gate.json", "w") as fh:
    json.dump(gate, fh, indent=1)
print("ALL EXACT:", gate["all_exact"])
