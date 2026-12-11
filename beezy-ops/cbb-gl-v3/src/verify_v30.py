import sys
sys.path.insert(0, "/home/hatch/workspace/beezy/cbb-gl-v3/src")
sys.path.insert(0, "/home/hatch/workspace/beezy/cbb-gl-v2/src")
import numpy as np
import pandas as pd
import predict as P

H0 = {2025: 2.8933561745820087, 2026: 2.9571722122470963}
ref = pd.read_parquet("/home/hatch/workspace/beezy/cbb-gl-v2/outputs/preds_v21a.parquet")
games = ref[["game_id", "season", "date", "home_id", "away_id", "neutral"]].copy()
preds = P.predict_frame(games, games["date"].values, g0=3.0, w_ff=0.0)
pm = preds["margin_ex"].values + np.where(games["neutral"].astype(bool), 0.0,
                                          games["season"].map(H0).values)
pt = preds["total_ex"].values
dm = np.abs(pm - ref["pred_margin"].values)
dt = np.abs(pt - ref["pred_total"].values)
print("n:", len(games), "margin max|diff|:", dm.max(), "mean:", dm.mean())
print("total  max|diff|:", dt.max(), "mean:", dt.mean())
print("gp_h match:", float((preds["gp_h"].values == ref["gp_h"].values).mean()))
