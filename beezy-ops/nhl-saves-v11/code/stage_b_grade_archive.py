"""Stage B: grade the mixture vs the current single NegBin on the RES-07
archive replay (5,329 priced rows).

Two protocols, both strict out-of-time:
  SPLIT: fit on labeled goalie-games dated <= 2025-09-30, grade priced rows
         dated >= 2025-10-01 (mirrors the NHL-XG-01 split).
  WF   : walk-forward; for each month, fit on labeled goalie-games before
         the month, grade that month's priced rows. Grading starts 2025-01.

Baseline: each row's banked p_model (NegBin(mu, row alpha); reproduction
verified exact in exploration). Cells: realized exclusive labels.
"""
import json
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/beezy/nhl-saves-v11/code")
from mixture import fit_mixture, mixture_p_over, nb_p_over

B = "/home/hatch/workspace/beezy"
OUT = f"{B}/nhl-saves-v11/out"

labels = pd.read_parquet(f"{OUT}/goalie_game_labels.parquet")
props = pd.read_parquet(f"{B}/res07-work/out/nhl_trained/props_saves_noxg.parquet")
props["game_date"] = pd.to_datetime(props.game_date)
props = props.merge(
    labels[["game_id", "player_id", "label", "game_type",
            "n_team40", "k_pull40", "k_hook40", "k_ot40", "k_so40",
            "n_goalie30", "k_ghook30"]],
    on=["game_id", "player_id"], how="left")
assert props.label.notna().all()
props["y"] = props.won_over.astype(float)
props["p_base"] = props.p_model

EPS = 1e-6

def logloss(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def calib_slope(p, y):
    """Logistic calibration slope: IRLS fit of y ~ a + b*logit(p); returns b."""
    x = np.log(np.clip(p, EPS, 1 - EPS) / (1 - np.clip(p, EPS, 1 - EPS)))
    X = np.column_stack([np.ones_like(x), x])
    beta = np.zeros(2)
    for _ in range(100):
        eta = X @ beta
        mu = 1 / (1 + np.exp(-eta))
        W = np.clip(mu * (1 - mu), 1e-9, None)
        z = eta + (y - mu) / W
        XtWX = X.T @ (X * W[:, None])
        XtWz = X.T @ (W * z)
        new = np.linalg.solve(XtWX, XtWz)
        if np.max(np.abs(new - beta)) < 1e-10:
            beta = new
            break
        beta = new
    return float(beta[1])

def grade_frame(df, p_col):
    ll = logloss(df[p_col].values, df.y.values)
    return {
        "n": int(len(df)),
        "logloss": float(ll.mean()),
        "brier": float(np.mean((df[p_col] - df.y) ** 2)),
        "bias_pp": float((df[p_col].mean() - df.y.mean()) * 100),
        "slope": calib_slope(df[p_col].values, df.y.values),
    }

def cell_table(df):
    rows = []
    for cell, g in df.groupby("label"):
        d = {"cell": cell}
        for tag, col in [("base", "p_base"), ("mix", "p_mix")]:
            d[f"n_{tag}"] = int(len(g))
            d[f"ll_{tag}"] = float(logloss(g[col].values, g.y.values).mean())
            d[f"bias_{tag}_pp"] = float((g[col].mean() - g.y.mean()) * 100)
        d["paired_ll_diff"] = d["ll_mix"] - d["ll_base"]
        rows.append(d)
    return pd.DataFrame(rows).sort_values("cell")

def paired_se(df):
    """Mean paired LL diff (mix - base) with game-clustered SE."""
    d = logloss(df.p_mix.values, df.y.values) - logloss(df.p_base.values, df.y.values)
    N = len(d)
    tmp = pd.DataFrame({"g": df.game_id.values, "d": d})
    grp = tmp.groupby("g")["d"].agg(["sum", "count"])
    G = len(grp)
    resid = grp["sum"] - grp["count"] * d.mean()
    var = (G / (G - 1)) * float((resid ** 2).sum()) / (N ** 2)
    return float(d.mean()), float(np.sqrt(var))

results = {}

# ---------- SPLIT protocol ----------
fit_rows = labels[labels.date <= "2025-09-30"]
params_split = fit_mixture(fit_rows)
g = props[props.game_date >= "2025-10-01"].copy()
g["p_mix"], W = mixture_p_over(g, params_split)
g["protocol"] = "split"
results["split"] = {
    "fit_n": int(len(fit_rows)),
    "params": params_split,
    "base": grade_frame(g, "p_base"),
    "mix": grade_frame(g, "p_mix"),
    "paired_ll_diff_mean_se": paired_se(g),
}
cell_table(g).to_csv(f"{OUT}/cell_table_split.csv", index=False)
g.to_parquet(f"{OUT}/grades_split.parquet", index=False)
print("SPLIT base:", results["split"]["base"])
print("SPLIT mix :", results["split"]["mix"])
print("SPLIT paired LL diff (mix-base):", results["split"]["paired_ll_diff_mean_se"])
print(cell_table(g).to_string())

# ---------- WF protocol ----------
props["month"] = props.game_date.dt.to_period("M")
graded = []
wf_params_log = {}
for m in sorted(props.month.unique()):
    if m < pd.Period("2025-01", "M"):
        continue
    fit = labels[labels.date < m.start_time]
    if len(fit) < 500:
        continue
    params = fit_mixture(fit)
    wf_params_log[str(m)] = params
    gm = props[props.month == m].copy()
    gm["p_mix"], _ = mixture_p_over(gm, params)
    gm["protocol"] = "wf"
    graded.append(gm)
wf = pd.concat(graded, ignore_index=True)
results["wf"] = {
    "base": grade_frame(wf, "p_base"),
    "mix": grade_frame(wf, "p_mix"),
    "paired_ll_diff_mean_se": paired_se(wf),
    "n_distinct_starts": int(wf.duplicated(subset=["game_id", "player_id"]).sum() == 0 and len(wf)),
}
cell_table(wf).to_csv(f"{OUT}/cell_table_wf.csv", index=False)
wf.to_parquet(f"{OUT}/grades_wf.parquet", index=False)
print("\nWF base:", results["wf"]["base"])
print("WF mix :", results["wf"]["mix"])
print("WF paired LL diff (mix-base):", results["wf"]["paired_ll_diff_mean_se"])
print(cell_table(wf).to_string())

with open(f"{OUT}/archive_results.json", "w") as f:
    json.dump(results, f, indent=2, default=str)
with open(f"{OUT}/component_params_split.json", "w") as f:
    json.dump(params_split, f, indent=2)
print("\nsaved archive_results.json")
