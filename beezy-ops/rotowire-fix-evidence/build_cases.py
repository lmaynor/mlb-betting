"""Build the design-population case set (defaults: missed >= 4, prior-8 baseline >= 18)
from the concatenated banked hoopR box scores, using the fixed worktree's module.
Saves cases JSON + stats as evidence; prints the distinct case-player list count."""
import json
import sys
from collections import Counter
from dataclasses import asdict

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rotowire-fix")

import pandas as pd

from nba.data import rotowire_archive as rw

frame = pd.read_parquet(
    "/home/hatch/workspace/beezy/rotowire-fix-evidence/boxscores/player_boxscores_2022_2026.parquet")
cases = rw.build_case_set(frame)  # DEFAULT_MIN_MISSED=4, DEFAULT_MIN_BASELINE=18.0
rows = [asdict(c) for c in cases]
players = sorted({c.player for c in cases})
stats = {
    "cases": len(cases),
    "distinct_players": len(players),
    "cases_by_season": dict(sorted(Counter(str(c.season) for c in cases).items())),
    "return_date_span": [min(c.return_date for c in cases), max(c.return_date for c in cases)],
    "missed_min": min(c.missed for c in cases), "baseline_min": min(c.baseline_minutes for c in cases),
    "seed_cases": {n: sum(1 for c in cases if c.player == n)
                   for n in ("Joel Embiid", "Kawhi Leonard", "Paolo Banchero")},
}
with open("/home/hatch/workspace/beezy/rotowire-fix-evidence/cases.json", "w") as fh:
    json.dump(rows, fh, indent=1, default=str)
with open("/home/hatch/workspace/beezy/rotowire-fix-evidence/case_players.json", "w") as fh:
    json.dump(players, fh, indent=1)
with open("/home/hatch/workspace/beezy/rotowire-fix-evidence/case_stats.json", "w") as fh:
    json.dump(stats, fh, indent=1)
print(json.dumps(stats, indent=1))
