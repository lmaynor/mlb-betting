"""MOD-TPS-v1 grading: simplex temperature on the fit fold only,
multiclass LL / Brier / pooled one-vs-rest ECE on the holdout."""
import json, os
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

ROOT = os.path.expanduser("~/workspace/beezy")
OUT = os.path.join(ROOT, "mod-tps-v1", "outputs")

fit = pd.read_parquet(os.path.join(OUT, "tps_rows_2023-24.parquet"))
ho = pd.concat([pd.read_parquet(os.path.join(OUT, "tps_rows_2024-25.parquet")),
                pd.read_parquet(os.path.join(OUT, "tps_rows_2025-26.parquet"))])
fit["game_date"] = pd.to_datetime(fit.game_date)
ho["game_date"] = pd.to_datetime(ho.game_date)
assert fit.game_date.max() < pd.Timestamp("2024-10-01"), "fit fold leaks"
assert ho.game_date.min() >= pd.Timestamp("2024-10-01"), "holdout violated"
print("fit games", fit.game_id.nunique(), "holdout games", ho.game_id.nunique(),
      "holdout rows", len(ho))


def temp_apply(p, T):
    lp = np.log(np.clip(p, 1e-12, None)) / T
    lp = lp - lp.max()
    e = np.exp(lp)
    return e / e.sum()


def fit_temperature(df, col):
    def nll(T):
        tot = 0.0
        for _, g in df.groupby("game_id"):
            p = temp_apply(g[col].to_numpy(), T)
            tot -= float(np.sum(g.y_tie.to_numpy() * np.log(np.clip(p, 1e-12, None))))
        return tot / df.game_id.nunique()
    r = minimize_scalar(nll, bounds=(0.2, 5.0), method="bounded")
    return float(r.x), float(r.fun)


def grade(df, col):
    lls, briers, arg_hit = [], [], 0
    ps, ys = [], []
    for _, g in df.groupby("game_id"):
        p = g[col].to_numpy(); y = g.y_tie.to_numpy()
        lls.append(-float(np.sum(y * np.log(np.clip(p, 1e-12, None)))))
        briers.append(float(np.sum((p - y) ** 2)))
        if y[np.argmax(p)] > 0:
            arg_hit += 1
        ps.append(p); ys.append(y)
    p_all = np.concatenate(ps); y_all = np.concatenate(ys)
    o = np.argsort(p_all); p_s, y_s = p_all[o], y_all[o]
    ece = float(np.mean([abs(p_s[b].mean() - y_s[b].mean()) * len(b) / len(p_s)
                         for b in np.array_split(np.arange(len(p_s)), 10) if len(b)]))
    return {"ll": float(np.mean(lls)), "brier": float(np.mean(briers)),
            "ece_pooled_ovr": ece, "argmax_hit": arg_hit / len(lls),
            "per_game_ll": lls}


T_model, _ = fit_temperature(fit, "p_tps_raw")
T_base, _ = fit_temperature(fit, "p_base_share")
print("temperatures: model", T_model, "baseline", T_base)

for df in (fit, ho):
    df["p_model"] = np.nan; df["p_base_t"] = np.nan
    for gid, idx in df.groupby("game_id").groups.items():
        df.loc[idx, "p_model"] = temp_apply(df.loc[idx, "p_tps_raw"].to_numpy(), T_model)
        df.loc[idx, "p_base_t"] = temp_apply(df.loc[idx, "p_base_share"].to_numpy(), T_base)

gm = grade(ho, "p_model"); gb = grade(ho, "p_base_share"); gbt = grade(ho, "p_base_t")
# paired bootstrap on per-game LL (model - baseline raw share)
rng = np.random.default_rng(7)
d = np.array(gm.pop("per_game_ll")) - np.array(gb.pop("per_game_ll"))
gbt.pop("per_game_ll")
boots = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]
res = {"fit_fold": "2023-24", "holdout": "games >= 2024-10-01 (2024-25 + 2025-26)",
       "n_holdout_games": int(ho.game_id.nunique()),
       "n_holdout_rows": int(len(ho)),
       "temperature_model": T_model, "temperature_baseline": T_base,
       "model": gm, "baseline_share": gb, "baseline_share_tempfit": gbt,
       "paired_ll_model_minus_baseline": {
           "mean": float(d.mean()), "se": float(np.std(boots)),
           "p_diff_lt_0": float(np.mean(np.array(boots) < 0))},
       "mc_se_argmax_median": float(np.median([
           np.sqrt(p * (1 - p) / 4000) for _, g in ho.groupby("game_id")
           for p in [g.p_tps_raw.max()]]))}
print(json.dumps(res, indent=1))
ho.to_parquet(os.path.join(OUT, "graded_rows.parquet"), index=False)
with open(os.path.join(OUT, "tps_metrics.json"), "w") as fh:
    json.dump(res, fh, indent=1)
