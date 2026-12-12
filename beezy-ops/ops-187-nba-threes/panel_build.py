"""Build features + grading panel into outputs/ (data never enters git).
Light by design: column-pruned reads, one season file at a time."""
from __future__ import annotations
from pathlib import Path
import pandas as pd
import config, features, panel as P

OUT = Path(__file__).parent / "outputs"

def main():
    OUT.mkdir(exist_ok=True)
    # hoopR outcomes + features assembled by the lane's data step; see README.
    raise SystemExit("panel_build: run the lane data assembly first "
                     "(hoopR box scores -> features.parquet, BP library -> panel_threes.parquet). "
                     "Panel rules are implemented in panel.py and frozen in PREREG.md.")
