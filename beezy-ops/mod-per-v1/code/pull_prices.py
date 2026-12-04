"""Bounded BettingPros price pull for MOD-PER-v1 witness check.

Pulls the four NBA sub-period series (q1-spread, q1-over-under,
first-half-spread, first-half-over-under) for the 2024-25 regular season
window (the first holdout season) from the GCS BettingPros library via the
library reader, and banks them locally. Witness use only; not a bar.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "workspace/beezy/bettingpros-library-v1"))
from reader import load  # noqa: E402

OUT = Path.home() / "workspace/beezy/mod-per-v1/data/prices"
SERIES = ["nba/games/q1-spread", "nba/games/q1-over-under",
          "nba/games/first-half-spread", "nba/games/first-half-over-under"]
START, END = "2024-10-20", "2025-04-15"

for s in SERIES:
    name = s.split("/")[-1]
    dest = OUT / f"{name}.parquet"
    if dest.exists():
        print(f"skip {name} (exists)", flush=True)
        continue
    df = load(s, START, END)
    df.to_parquet(dest)
    print(f"{name}: {len(df)} rows -> {dest}", flush=True)
print("done")
