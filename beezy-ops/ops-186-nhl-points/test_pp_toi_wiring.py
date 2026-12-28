import sys, pandas as pd, numpy as np
sys.path.insert(0, "/home/hatch/workspace/ops186-stage/beezy-ops/ops-186-nhl-points")
from pp_toi_features import add_pp_toi_features
pp = pd.DataFrame({"player_id":[1,1,1], "game_id":[10,11,12],
  "game_date":pd.to_datetime(["2025-10-01","2025-10-03","2025-10-05"]),
  "pp_toi_sec":[100,200,300], "pk_toi_sec":[0,0,0], "toi_sec":[1000,1000,1000], "season":["2025-26"]*3})
f = pd.DataFrame({"player_id":[1,1], "game_date":pd.to_datetime(["2025-10-03","2025-10-05"])})
out = add_pp_toi_features(f, pp)
assert np.isnan(out.loc[0,"pp_toi_t20"]) or out.loc[0,"pp_toi_t20"]==100  # only prior game visible
assert out.loc[1,"pp_toi_t20"]==150  # mean of 100,200; own 300 excluded (causal)
print("pp-toi wiring causality test pass")
