"""RES-07 driver: assemble per-candidate row frames from the harness outputs and
run the uniform frame (frame.py) per candidate x window. Writes out/results.json.

Windows: primary = 2025-26 season (season start-year 2025), secondary = 2024-25,
pooled = all scored seasons in the run.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-main")
sys.path.insert(0, "/home/hatch/workspace/beezy/res07-work")
import frame as F  # noqa: E402
from mlb_core.odds import bettingpros_loader as L  # noqa: E402

W = "/home/hatch/workspace/beezy/res07-work"
OUT = os.path.join(W, "out")
RESULTS = {}


def dec_to_am(dec: float) -> float:
    dec = float(dec)
    return (dec - 1.0) * 100.0 if dec >= 2.0 else -100.0 / (dec - 1.0)


def run_candidate(name: str, rows: pd.DataFrame, c_live: float, blend_override=None):
    rows = rows.copy()
    rows["season"] = F.season_of(rows["date"])
    for tag, sub in (("primary_2025", rows[rows["season"] == 2025]),
                     ("season_2024", rows[rows["season"] == 2024]),
                     ("pooled", rows)):
        if len(sub) < 30:
            continue
        ov = None
        if blend_override is not None:
            ov = blend_override[sub.index] if isinstance(blend_override, pd.Series) else blend_override
        RESULTS[f"{name}|{tag}"] = F.frame_metrics(sub, c_live, f"{name}|{tag}", blend_override=ov)
        r = RESULTS[f"{name}|{tag}"]
        print(f"{name}|{tag}: n={r['n']} LLgain {r['ll_gain_blend']:+.4f} ECE {r['ece_blend']:.4f} "
              f"c {r['c_refit']} task5 n={r['task5']['n']} ROIbest {r['task5']['roi_best']:+.3f} "
              f"ROImed {r['task5']['roi_med']:+.3f} res01med {r['res01_5']['roi_med']:+.3f}")


def nba():
    priced = pd.read_parquet(os.path.join(OUT, "nba", "priced.parquet"))
    extras = pd.read_parquet(os.path.join(OUT, "nba", "extras.parquet"))
    print("priced cols:", list(priced.columns))
    print("extras cols:", list(extras.columns))
    priced.to_parquet(os.path.join(OUT, "nba_priced_snapshot.parquet"), index=False)
    return priced, extras


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "nba"):
        nba()
    path = os.path.join(OUT, "results.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    old.update(RESULTS)
    json.dump(old, open(path, "w"), indent=1, default=float)
    print("results ->", path, len(old))
