"""NBA-05 stage 1 (per stat, memory-bounded): BP long -> consensus + price extras, cached per stat.
Mirrors scripts/nba_engine_vs_market.load_consensus / load_extras exactly, one stat per process.
Usage: hist_stage1.py <pts|reb|threes>"""
import os, sys, glob
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-nba05")
os.chdir("/home/hatch/workspace/mlb-betting-nba05")
import pandas as pd
from mlb_core.odds import bettingpros_loader as L
from mlb_core.odds import bettingpros_props as bpp
from scripts import nba_bp_price_extras as X
import scripts.nba_engine_vs_market as EVM

B = "/home/hatch/workspace/beezy/nba05-work"
label = sys.argv[1]
slug = {"pts": "points", "reb": "rebounds", "threes": "threes"}[label]
files = sorted(glob.glob(f"{B}/bp/{slug}/*.parquet"))
ld = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
ld = ld.drop_duplicates(subset=bpp.DEDUP_KEY, keep="last")
c = L.consensus_from_long(ld, min_books=3, stat_map={slug: label}, sport="NBA",
                          grace_minutes=EVM.GRACE_MIN)
c.to_parquet(f"{B}/work_hist/cons_{label}.parquet", index=False)
print(label, "consensus rows", len(c), "from", len(ld), "quotes", flush=True)
del ld
ex = X.one_market(f"{B}/bp", label, slug, c[["event_id", "player_id", "stat", "line"]])
ex.to_parquet(f"{B}/work_hist/extras_{label}.parquet", index=False)
print(label, "extras rows", len(ex), flush=True)
