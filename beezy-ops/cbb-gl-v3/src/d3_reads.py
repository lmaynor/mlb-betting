import sys
sys.path.insert(0, "/home/hatch/workspace/beezy/cbb-gl-v3/src")
sys.path.insert(0, "/home/hatch/workspace/beezy/cbb-gl-v2/src")
import numpy as np
import pandas as pd
import common as C
import grade3 as G3

panels = C.build_panels()
frames = {}
for tag in ["v30", "rank1"]:
    preds = pd.read_parquet(f"/home/hatch/workspace/beezy/cbb-gl-v3/outputs/preds_{tag}_close.parquet")
    frames[tag] = G3.close_frame(preds, panels)

def d3(gp):
    return np.where(gp <= 11, "EARLY_NONCONF", np.where(gp <= 25, "MID_CONF", "LATE_TOURNEY"))

for tag, cf in frames.items():
    cf["d3"] = d3(np.minimum(cf.gp_h, cf.gp_a))
    print(f"== {tag} priced ML by D3 ==")
    for b, sub in cf.groupby("d3"):
        d = sub.dropna(subset=["p_cons_ml"])
        diff = C.ll_of(d.p_cons_ml, d.home_win) - C.ll_of(d.p_model_ml, d.home_win)
        mean, se, lo, hi = C.paired(np.asarray(diff), d.game_id.values)
        slope, _ = G3.F.calib_slope_bias(d.home_win.values.astype(float), d.p_model_ml.values)
        print(f"  {b}: n={len(d)} gain_vs_close {mean:+.4f} (z {mean/se:+.2f}) "
              f"ECE {G3.F.ece(d.home_win.values.astype(float), d.p_model_ml.values):.4f} "
              f"slope {slope:.3f} bias {(d.p_model_ml.mean()-d.home_win.mean())*100:+.2f}pp")
# paired rank1 vs v30 within D3
a, b = frames["rank1"], frames["v30"]
m = a[["game_id", "p_model_ml", "d3"]].merge(b[["game_id", "p_model_ml"]], on="game_id", suffixes=("_n", "_o"))
base = a.set_index("game_id")
m["y"] = base.home_win[m.game_id.values].values
m["cc"] = base.p_cons_ml[m.game_id.values].values
print("== paired rank1 vs v30 ML by D3 (priced) ==")
for bk, sub in m.groupby("d3"):
    d = sub.dropna(subset=["y", "cc"])
    diff = C.ll_of(d.p_model_ml_o, d.y) - C.ll_of(d.p_model_ml_n, d.y)
    mean, se, lo, hi = C.paired(np.asarray(diff), d.game_id.values)
    print(f"  {bk}: n={len(d)} gain {mean:+.4f} (z {mean/se:+.2f})")
