"""Stage C(3): ARCHR dead-zone slice test (METHODS-02 adoption).

Hypothesis under test: model-vs-market disagreements carry no signal
when the model's mean sits within ~0.35 SD of the line (the dead
zone); outside it, the model should grade better against the panel.
Test on the Stage A graded holdout (2023-24 + 2024-25 points rows):
distance = |line - model mean| / model SD; slices <= 0.35 SD and
> 0.35 SD; per slice, model (calibrated) vs panel paired log loss
with game-clustered bootstrap SEs (B = 2,000), plus the preferred-side
hit rate (the side the model prices above 50%).
"""
import json, os
import numpy as np
import pandas as pd

OUT = os.path.expanduser("~/workspace/beezy/mod03e/outputs")
ho = pd.read_parquet(os.path.join(OUT, "graded_pts_holdout.parquet"))
ho["dist_sd"] = (ho.line - ho.mean_pts).abs() / ho.sd_pts
ho["y"] = ho.y_over

def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def boot(df, B=2000, seed=7):
    d = df.assign(gain=ll(df.p_panel, df.y) - ll(df.p_cal, df.y))
    sums = d.groupby("game_id")["gain"].agg(["sum", "count"])
    rng = np.random.default_rng(seed)
    sv, cv = sums["sum"].to_numpy(), sums["count"].to_numpy()
    boots = np.array([sv[i].sum() / cv[i].sum()
                      for i in rng.integers(0, len(sv), (B, len(sv)))])
    return float(d.gain.mean()), float(boots.std())

def block(df):
    gain, se = boot(df)
    pick_over = df.p_cal > 0.5
    hit = (pick_over == (df.y == 1))
    return {"n": int(len(df)), "games": int(df.game_id.nunique()),
            "ll_model": float(np.mean(ll(df.p_cal, df.y))),
            "ll_panel": float(np.mean(ll(df.p_panel, df.y))),
            "gain_model_minus_panel": gain, "se": se,
            "z": gain / se if se > 0 else float("nan"),
            "preferred_side_hit_rate": float(hit.mean()),
            "mean_abs_edge_pp": float(100 * (df.p_cal - df.p_panel).abs().mean())}

res = {"all": block(ho),
       "dead_zone_le_0.35sd": block(ho[ho.dist_sd <= 0.35]),
       "outside_gt_0.35sd": block(ho[ho.dist_sd > 0.35]),
       "far_gt_0.70sd": block(ho[ho.dist_sd > 0.70])}
dz, out = res["dead_zone_le_0.35sd"], res["outside_gt_0.35sd"]
res["verdict"] = (
    "DEAD ZONE CONFIRMED (model adds nothing inside 0.35 SD)"
    if dz["gain_model_minus_panel"] < 2 * dz["se"] and out["gain_model_minus_panel"] >= 2 * out["se"]
    else ("MODEL BEATS PANEL IN BOTH SLICES (no dead zone)"
          if dz["gain_model_minus_panel"] >= 2 * dz["se"]
          else "INCONCLUSIVE / MODEL DOES NOT BEAT PANEL OUTSIDE EITHER"))
with open(os.path.join(OUT, "archr_deadzone.json"), "w") as fh:
    json.dump(res, fh, indent=1, default=float)
print(json.dumps(res, indent=1, default=float))
