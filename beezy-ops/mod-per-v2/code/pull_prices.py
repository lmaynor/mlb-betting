"""Bounded, read-only BettingPros pull for the MOD-PER-v2 price witness.

Same series and window as v1's pull_prices.py (2024-25 regular season), via
the repo's own library reader (beezy-ops/bettingpros-library-v1/reader.py).
Banks to PERV2_PRICES (scratch), never to the repo or the bucket.
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "bettingpros-library-v1"))
from reader import load  # noqa: E402

OUT = Path(os.environ.get("PERV2_PRICES", "/private/tmp/claude-501/s/162721301004/scratchpad/perv2/prices"))
OUT.mkdir(parents=True, exist_ok=True)
SERIES = ["nba/games/q1-spread", "nba/games/q1-over-under",
          "nba/games/first-half-spread", "nba/games/first-half-over-under"]
START, END = "2024-10-20", "2025-04-15"
for s in SERIES:
    name = s.split("/")[-1]
    dest = OUT / f"{name}.parquet"
    if dest.exists():
        print(f"skip {name}", flush=True)
        continue
    df = load(s, START, END)
    df.to_parquet(dest)
    print(f"{name}: {len(df)} rows -> {dest}", flush=True)
print("done")
