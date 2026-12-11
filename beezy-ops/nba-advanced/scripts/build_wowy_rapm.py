#!/usr/bin/env python3
"""BNK: NBA advanced layer, part 2. WOWY, RAPM/APM, quality of competition.

Inputs: tables/stints.parquet, tables/on_off.parquet (part 1 output).
Regular season only. All ratings are net points per 100 possessions unless
stated. RAPM spec (exact):
  one observation per stint; y = (home_pts - away_pts) / poss  (points per
  possession), poss = (n_home_poss + n_away_poss) / 2; design row has +1 for
  the five home players, -1 for the five away players, plus an unpenalized
  home-court intercept; weighted ridge with weights = poss, minimizing
  sum_i w_i (y_i - x_i b)^2 + lambda * sum_j b_j^2 over player coefficients.
  Lambda is picked by 5-fold cross-validation over games on 2024-25 and then
  held fixed for all seasons. APM is the same design at lambda = 0, solved by
  minimum-norm least squares. No garbage-time filter (v1 stated choice).
Outputs:
  tables/wowy.parquet            player x teammate splits (shared poss >= 100)
  tables/rapm.parquet            RAPM + APM per player-season
  tables/player_context.parquet  QoC / QoT (poss-weighted mean opponent /
                                 teammate RAPM faced)
Prints a JSON summary (CV table, sanity lists) to stdout.
"""
import json
from collections import defaultdict

import numpy as np
import pandas as pd
import scipy.sparse as sp

OUT = "/home/hatch/workspace/beezy/nba-advanced/tables"
MIN_SHARED_POSS = 100
MIN_WITHOUT_POSS = 50

stints = pd.read_parquet(f"{OUT}/stints.parquet")
stints = stints[stints["season_type"] == "regular_season"].copy()
stints["home_players"] = stints["home_players"].apply(lambda a: [int(x) for x in a])
stints["away_players"] = stints["away_players"].apply(lambda a: [int(x) for x in a])

# ---------------- stint-side accumulation: on totals and pairs ----------------
on_tot = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])       # (season, team, p) -> poss_f, poss_a, pts_f, pts_a
pair_tot = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0])  # (season, team, p, t) -> poss_f, poss_a, pts_f, pts_a, minutes

for r in stints.itertuples():
    dur_min = r.duration_seconds / 60.0
    for players, team, pf, pa, ptf, pta in (
        (r.home_players, r.home_team_id, r.n_home_poss, r.n_away_poss, r.home_pts, r.away_pts),
        (r.away_players, r.away_team_id, r.n_away_poss, r.n_home_poss, r.away_pts, r.home_pts),
    ):
        for p in players:
            acc = on_tot[(r.season, team, p)]
            acc[0] += pf; acc[1] += pa; acc[2] += ptf; acc[3] += pta
        for i in range(5):
            for j in range(i + 1, 5):
                for p, t in ((players[i], players[j]), (players[j], players[i])):
                    acc = pair_tot[(r.season, team, p, t)]
                    acc[0] += pf; acc[1] += pa; acc[2] += ptf; acc[3] += pta; acc[4] += dur_min

def net_rtg(pts_f, poss_f, pts_a, poss_a):
    if poss_f <= 0 or poss_a <= 0:
        return np.nan
    return 100 * pts_f / poss_f - 100 * pts_a / poss_a

wowy_rows = []
for (season, team, p, t), (pf, pa, ptf, pta, mins) in pair_tot.items():
    if pf < MIN_SHARED_POSS:
        continue
    onf, ona, onpf, onpa = on_tot[(season, team, p)]
    wf, wa, wpf, wpa = onf - pf, ona - pa, onpf - ptf, onpa - pta
    with_r = net_rtg(ptf, pf, pta, pa)
    without_r = net_rtg(wpf, wf, wpa, wa) if wf >= MIN_WITHOUT_POSS else np.nan
    wowy_rows.append(dict(
        season=season, team_id=team, person_id=p, teammate_id=t,
        shared_poss=pf, shared_minutes=mins,
        net_rtg_with=with_r, poss_without=wf,
        net_rtg_without=without_r,
        wowy_delta=with_r - without_r if not np.isnan(without_r) else np.nan))
wowy = pd.DataFrame(wowy_rows)
names = pd.read_parquet(f"{OUT}/on_off.parquet")[["person_id", "player_name"]].drop_duplicates()
wowy = wowy.merge(names, on="person_id", how="left").merge(
    names.rename(columns={"person_id": "teammate_id", "player_name": "teammate_name"}),
    on="teammate_id", how="left")
wowy.to_parquet(f"{OUT}/wowy.parquet", index=False)

# ---------------- RAPM ----------------
def build_design(df, players):
    idx = {p: i for i, p in enumerate(players)}
    n, m = len(df), len(players) + 1
    rows, cols, vals = [], [], []
    for k, r in enumerate(df.itertuples()):
        for p in r.home_players:
            rows.append(k); cols.append(idx[p]); vals.append(1.0)
        for p in r.away_players:
            rows.append(k); cols.append(idx[p]); vals.append(-1.0)
        rows.append(k); cols.append(m - 1); vals.append(1.0)  # home intercept
    X = sp.csr_matrix((vals, (rows, cols)), shape=(n, m))
    y = (df["home_pts"].to_numpy() - df["away_pts"].to_numpy()) / df["poss"].to_numpy()
    w = df["poss"].to_numpy()
    return X, y, w

def fit_ridge(X, y, w, lam):
    Xw = X.multiply(w[:, None]).tocsr()
    A = (X.T @ Xw).toarray()
    pen = np.eye(A.shape[0]) * lam
    pen[-1, -1] = 0.0  # intercept unpenalized
    A += pen
    b = X.T @ (w * y)
    return np.linalg.solve(A, b)

def fit_apm(X, y, w):
    sw = np.sqrt(w)
    Xd = X.multiply(sw[:, None]).toarray()
    beta, *_ = np.linalg.lstsq(Xd, y * sw, rcond=None)
    return beta

summary = {}
# lambda by 5-fold CV over games, 2024-25
d25 = stints[stints["season"] == "2024-25"]
players25 = sorted(set(p for a in d25["home_players"] for p in a) |
                   set(p for a in d25["away_players"] for p in a))
X25, y25, w25 = build_design(d25, players25)
games = d25["game_id"].to_numpy()
rng = np.random.default_rng(20261202)
uniq = rng.permutation(np.unique(games))
fold_of = {g: i % 5 for i, g in enumerate(uniq)}
folds = np.array([fold_of[g] for g in games])
cv = {}
for lam in (100.0, 500.0, 2500.0, 12500.0, 62500.0):
    errs = []
    for f in range(5):
        tr, te = folds != f, folds == f
        beta = fit_ridge(X25[tr], y25[tr], w25[tr], lam)
        pred = X25[te] @ beta
        errs.append(np.average((y25[te] - pred) ** 2, weights=w25[te]))
    cv[lam] = float(np.mean(errs))
LAM = min(cv, key=cv.get)
summary["rapm_lambda_cv_2024_25"] = {str(k): v for k, v in cv.items()}
summary["rapm_lambda_chosen"] = LAM

on_off = pd.read_parquet(f"{OUT}/on_off.parquet")
minutes = (on_off[on_off["row_type"] == "team"]
           .groupby(["person_id", "season"])["minutes_on"].sum()
           .rename("minutes_on").reset_index())

rapm_frames, context_frames = [], []
for season, d in stints.groupby("season"):
    players = sorted(set(p for a in d["home_players"] for p in a) |
                     set(p for a in d["away_players"] for p in a))
    X, y, w = build_design(d, players)
    beta_r = fit_ridge(X, y, w, LAM)
    beta_a = fit_apm(X, y, w)
    rapm_map = {p: beta_r[i] * 100 for i, p in enumerate(players)}
    frame = pd.DataFrame(dict(
        person_id=players, season=season,
        rapm_per100=[rapm_map[p] for p in players],
        apm_per100=[beta_a[i] * 100 for i, p in enumerate(players)],
        hca_per100=beta_r[-1] * 100))
    rapm_frames.append(frame)
    # QoC / QoT: poss-weighted mean RAPM of the other nine on court
    acc = defaultdict(lambda: [0.0, 0.0, 0.0])  # p -> opp_sum, tm_sum, poss
    for r in d.itertuples():
        for mine, theirs in ((r.home_players, r.away_players),
                             (r.away_players, r.home_players)):
            tm_mean = np.mean([rapm_map[p] for p in mine])
            opp_mean = np.mean([rapm_map[p] for p in theirs])
            for p in mine:
                a = acc[p]
                a[0] += opp_mean * r.poss
                a[1] += (tm_mean * 5 - rapm_map[p]) / 4 * r.poss
                a[2] += r.poss
    context_frames.append(pd.DataFrame(
        [dict(person_id=p, season=season, qoc_rapm=o / w_, qot_rapm=t / w_, poss_on=w_)
         for p, (o, t, w_) in acc.items()]))

rapm = pd.concat(rapm_frames).merge(minutes, on=["person_id", "season"], how="left")
rapm = rapm.merge(names, on="person_id", how="left")
rapm.to_parquet(f"{OUT}/rapm.parquet", index=False)
context = pd.concat(context_frames).merge(names, on="person_id", how="left")
context.to_parquet(f"{OUT}/player_context.parquet", index=False)

# sanity
tot = on_off[on_off["row_type"] == "tot"][["person_id", "season", "on_off_net"]]
chk = rapm.merge(tot, on=["person_id", "season"], how="inner")
summary["rapm_vs_raw_onoff_corr"] = float(chk["rapm_per100"].corr(chk["on_off_net"]))
top = (rapm[rapm["minutes_on"] >= 1000].sort_values("rapm_per100", ascending=False)
       .groupby("season").head(5))
summary["rapm_top5_per_season_min1000"] = [
    (r.season, r.player_name, round(float(r.rapm_per100), 2)) for r in top.itertuples()]
bot = (rapm[rapm["minutes_on"] >= 1000].sort_values("rapm_per100")
       .groupby("season").head(3))
summary["rapm_bottom3_per_season_min1000"] = [
    (r.season, r.player_name, round(float(r.rapm_per100), 2)) for r in bot.itertuples()]
summary["apm_absurdity_check_max_abs_min1000"] = float(
    rapm[rapm["minutes_on"] >= 1000]["apm_per100"].abs().max())
summary["rapm_range_min1000"] = [
    float(rapm[rapm["minutes_on"] >= 1000]["rapm_per100"].min()),
    float(rapm[rapm["minutes_on"] >= 1000]["rapm_per100"].max())]
summary["wowy_rows"] = len(wowy)
summary["rapm_rows"] = len(rapm)
with open(f"{OUT}/rapm_summary.json", "w") as fh:
    json.dump(summary, fh, indent=1, default=str)
print(json.dumps(summary, indent=1, default=str))
