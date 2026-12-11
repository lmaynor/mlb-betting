"""NBA-05 stage 2: join cached consensus to the master and price ship_noabs (serial, memory-bounded).
Output: work_hist/priced_raw.parquet + price_meta.json"""
import os, sys, json, time, logging
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-nba05")
os.chdir("/home/hatch/workspace/mlb-betting-nba05")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
import pandas as pd
import scripts.nba_engine_vs_market as EVM

EVM.SLUG = {"pts": "points", "reb": "rebounds", "threes": "threes"}
EVM.VARIANTS = {"ship_noabs": ("new", False, True)}
B = "/home/hatch/workspace/beezy/nba05-work"
W = f"{B}/work_hist"
t0 = time.time()
cons = pd.concat([pd.read_parquet(f"{W}/cons_{s}.parquet") for s in ("pts", "reb", "threes")], ignore_index=True)
extras = pd.concat([pd.read_parquet(f"{W}/extras_{s}.parquet") for s in ("pts", "reb", "threes")], ignore_index=True)
print("cons", len(cons), "extras", len(extras), flush=True)
index, dnp = EVM.load_master(f"{B}/player_boxscores_master.csv")
props, cov = EVM.join_props(cons, index, dnp)
print("joined", cov["matched"], "of", cov["consensus_rows"], "dropped", cov["dropped"], flush=True)
props.to_parquet(f"{W}/props_joined.parquet", index=False)
F, rstats = EVM.replay_props(props, index, dnp, workers=1, sample_every=1)
print("replay", rstats, flush=True)
F = EVM.attach_prices(F, extras)
F.to_parquet(f"{W}/priced_raw.parquet", index=False)
json.dump({"coverage": cov, "replay": rstats, "seconds": time.time() - t0},
          open(f"{W}/price_meta.json", "w"), indent=1, default=str)
print("done", len(F), "rows in %.0fs" % (time.time() - t0), flush=True)
