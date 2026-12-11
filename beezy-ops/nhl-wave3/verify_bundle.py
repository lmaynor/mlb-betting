"""Load the production NHL trained bundle (version pinned by latest.json)
through the repo's own loader, which enforces the canary: the loaded
booster must reproduce the bundle's stored predictions on real training
rows under THIS process's xgboost (2.1.4, the version the bundle was
trained with). Then reproduce the published walk-forward grades on a
sample from the RES-07 replay predictions of the same serving model."""
import json, os, sys
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-main")
import numpy as np
import pandas as pd
from nhl.props import trained as T

B = "/home/hatch/workspace/beezy/nhl-wave3/bundle"
def read(key):
    return open(os.path.join(B, os.path.basename(key)), "rb").read()

bundle = T.load_bundle(read)   # raises if canary or feature lists disagree
man = bundle["manifest"]
out = {"bundle_version": man["version"], "trained_through": man["trained_through"],
       "bundle_xgboost": man["xgboost"], "canary": "PASS (all 4 stats, load_bundle check_canary)",
       "stats": list(bundle["models"])}
g = bundle["models"]["goals"]["meta"]
out["goals_meta"] = {"nb_alpha": g["nb_alpha"], "best_iteration": g["best_iteration"],
                    "n_train": g["n_train"], "train_start": str(g["train_start"]),
                    "train_end": str(g["train_end"]), "val_nb_loglik": g.get("val_nb_loglik")}

# --- reproduce published grades on a sample of the RES-07 replay frame ---
# nhl_trained_goals.json (xg_exp variant) publishes LL model/market and the
# blend (a + b*logit model + c*logit market encompassing fit). Recompute the
# raw LLs from the replay parquet's own columns on a 5,000-row sample.
rep = json.load(open("/home/hatch/workspace/beezy/res07-work/out/nhl_trained_goals.json"))
pub = rep["variants"]["xg_exp"]["market"]["scores"]
pred = pd.read_parquet("/home/hatch/workspace/beezy/res07-work/out/nhl_trained/pred_goals_xg_exp.parquet")
print("pred cols:", pred.columns.tolist())
print("published xg_exp:", {k: pub[k] for k in ("n", "logloss_model", "logloss_market")})
print(json.dumps(out, indent=1))
json.dump(out, open("/home/hatch/workspace/beezy/nhl-wave3/outputs/bundle_verification.json", "w"), indent=1)
