#!/usr/bin/env python3
"""Reproduce the RAPM lambda CV (2024-25, 5-fold over games) and the
RAPM-vs-raw-on/off correlation from the banked tables. Standalone so the
report numbers can be re-derived without rerunning the full part-2 build."""
import json

import numpy as np
import pandas as pd
import scipy.sparse as sp

OUT = "/home/hatch/workspace/beezy/nba-advanced/tables"
stints = pd.read_parquet(f"{OUT}/stints.parquet")
stints = stints[(stints["season_type"] == "regular_season") &
                (stints["season"] == "2024-25")].copy()
stints["home_players"] = stints["home_players"].apply(lambda a: [int(x) for x in a])
stints["away_players"] = stints["away_players"].apply(lambda a: [int(x) for x in a])
players = sorted(set(p for a in stints["home_players"] for p in a) |
                 set(p for a in stints["away_players"] for p in a))
idx = {p: i for i, p in enumerate(players)}
rows, cols, vals = [], [], []
for k, r in enumerate(stints.itertuples()):
    for p in r.home_players:
        rows.append(k); cols.append(idx[p]); vals.append(1.0)
    for p in r.away_players:
        rows.append(k); cols.append(idx[p]); vals.append(-1.0)
    rows.append(k); cols.append(len(players)); vals.append(1.0)
X = sp.csr_matrix((vals, (rows, cols)), shape=(len(stints), len(players) + 1))
y = (stints["home_pts"].to_numpy() - stints["away_pts"].to_numpy()) / stints["poss"].to_numpy()
w = stints["poss"].to_numpy()
games = stints["game_id"].to_numpy()
rng = np.random.default_rng(20261202)
uniq = rng.permutation(np.unique(games))
fold_of = {g: i % 5 for i, g in enumerate(uniq)}
folds = np.array([fold_of[g] for g in games])

def fit_ridge(X, y, w, lam):
    A = (X.T @ X.multiply(w[:, None]).tocsr()).toarray()
    pen = np.eye(A.shape[0]) * lam
    pen[-1, -1] = 0.0
    return np.linalg.solve(A + pen, X.T @ (w * y))

cv = {}
for lam in (100.0, 500.0, 2500.0, 12500.0, 62500.0):
    errs = []
    for f in range(5):
        tr, te = folds != f, folds == f
        beta = fit_ridge(X[tr], y[tr], w[tr], lam)
        errs.append(np.average((y[te] - X[te] @ beta) ** 2, weights=w[te]))
    cv[lam] = float(np.mean(errs))

rapm = pd.read_parquet(f"{OUT}/rapm.parquet")
on_off = pd.read_parquet(f"{OUT}/on_off.parquet")
team = on_off[(on_off["row_type"] == "team") & (on_off["poss_for_on"] > 0)].copy()
team["w"] = team["poss_for_on"]
agg = team.groupby(["person_id", "season"]).apply(
    lambda d: np.average(d["on_off_net"], weights=d["w"]), include_groups=False
).rename("on_off_net_ps").reset_index()
m = rapm.merge(agg, on=["person_id", "season"], how="inner")
out = dict(cv_weighted_mse_per_poss={str(k): v for k, v in cv.items()},
           lambda_chosen=min(cv, key=cv.get),
           rapm_vs_onoff_corr=float(m["rapm_per100"].corr(m["on_off_net_ps"])),
           rapm_vs_onoff_n=int(len(m)))
print(json.dumps(out, indent=1))
with open(f"{OUT}/rapm_cv.json", "w") as fh:
    json.dump(out, fh, indent=1)
