#!/usr/bin/env python3
"""Cache banked GCS probe & Nov 22-23 odds locally for fast reproducible analysis."""
from __future__ import annotations

import gzip
import io
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
from modeling.build1.library_io import _gcs_bucket

DATA_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study/data")
DATA_DIR.mkdir(parents=True, exist_ok=True)


def main():
    b = _gcs_bucket()

    p_probe = DATA_DIR / "kalshi_probe_nov22_23.parquet"
    if not p_probe.exists():
        rows = []
        for bl in b.client.list_blobs(b, prefix="Kalshi/probe/"):
            for line in bl.download_as_text().splitlines():
                r = json.loads(line)
                if r.get("record_type") != "run_summary" and "ticker" in r:
                    rows.append(r)
        pd.DataFrame(rows).to_parquet(p_probe, index=False)
        print("Cached", p_probe, len(rows))

    p_saves = DATA_DIR / "kalshi_probe_saves_nov24_25.parquet"
    if not p_saves.exists():
        rows = []
        for bl in b.client.list_blobs(b, prefix="Kalshi/probe_saves/"):
            for line in bl.download_as_text().splitlines():
                r = json.loads(line)
                if r.get("record_type") == "book":
                    rows.append(r)
        pd.DataFrame(rows).to_parquet(p_saves, index=False)
        print("Cached", p_saves, len(rows))

    for stat in ("rebounds", "points", "threes", "assists", "blocks", "steals", "points-assists-rebounds"):
        for dt in ("2026-11-22", "2026-11-23", "2026-11-24", "2026-11-25"):
            out = DATA_DIR / f"bp_nba_{stat}_{dt}.parquet"
            if not out.exists():
                bl = b.blob(f"Odds/bettingpros_nba/{stat}/{dt}.parquet")
                if bl.exists():
                    out.write_bytes(bl.download_as_bytes())
                    print("Cached", out.name)

    p_sl = DATA_DIR / "autopilot_shadow_ledger_nov.parquet"
    if not p_sl.exists():
        raw = gzip.decompress(b.blob("Autopilot/shadow_ledger/latest.jsonl.gz").download_as_bytes()).decode()
        rows = [json.loads(l) for l in raw.splitlines()]
        df = pd.DataFrame(rows)
        df = df[df["game_day"].astype(str) >= "2026-11-15"].copy()
        df.to_parquet(p_sl, index=False)
        print("Cached", p_sl, len(df))


if __name__ == "__main__":
    main()
