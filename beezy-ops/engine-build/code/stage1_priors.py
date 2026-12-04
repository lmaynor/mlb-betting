"""ENGINE-01 stage 1: priors v2 (M8) — sequential per-player state.

Closed-form diagonal Kalman state per player for the per-36-minute rates
our models consume (pts, ast, reb, 3pm, stl, blk, tov, pf) plus a minutes
state. State = (mean, variance); variance grows with layoff length
(process noise per day, capped at the population variance — an offseason
can restore full prior uncertainty but never exceed it). Snapshots are
PRE-GAME: the row for (player, game) is the state before that game's
update, so consumers never see the future.

Consumes DUCK-02 player_game_repaired only (+ team_game dates from
stage 0). ast uses ast_official where present (authoritative totals),
else the reconstructed credit column.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd

import common as C

C.verify_receipts()
con = C.duck_con()
PG = f"{C.DUCK02}/player_game_repaired.parquet"
TG = f"{C.TABLES}/team_game.parquet"

pg = con.execute(f"""
SELECT p.game_id, p.season, p.season_type, p.person_id, p.player_name,
       p.team_id, p.is_home, p.started, p.pts,
       coalesce(p.ast_official, p.ast) AS ast, p.reb, p.fgm3, p.stl,
       p.blk, p.tov, p.pf,
       coalesce(p.minutes_official, p.minutes) AS exposure,
       t.game_date
FROM '{PG}' p
JOIN (SELECT DISTINCT game_id, game_date FROM '{TG}') t
  ON t.game_id = p.game_id
ORDER BY t.game_date, p.game_id, p.person_id
""").fetchdf()
pg["game_date"] = pd.to_datetime(pg["game_date"])
print("player-game rows:", len(pg))

STATS = ["pts", "ast", "reb", "fgm3", "stl", "blk", "tov", "pf"]
fit = pg[(pg["game_date"] < C.FIT_CUTOFF) & (pg["exposure"] >= 10)].copy()

# ------------------------------------------------ population priors + noise
pop = {}
for s in STATS:
    r = 36.0 * fit[s] / fit["exposure"]
    w = fit["exposure"]
    mu = float(np.average(r, weights=w))
    var = float(np.average((r - mu) ** 2, weights=w))
    pop[s] = (mu, var)
min_fit = pg[(pg["game_date"] < C.FIT_CUTOFF) & (pg["exposure"] > 0)]["exposure"]
pop_min = (float(min_fit.mean()), float(min_fit.var()))

# observation-noise scale a_s: winsorized MEAN over fit rows of
# resid^2 * exposure, resid vs the player's own fit-window mean rate
# (players with >= 10 games). NOTE: the median of resid^2*m is a biased
# variance estimator (median of a chi2_1-scaled variable is ~0.455x its
# mean); the first run used the median, understated a_s ~2.2x, and the
# Kalman gain chased noise. Winsorized mean is the corrected estimator.
def _wmean_a(vals):
    v = np.asarray(vals, dtype=float)
    v = v[np.isfinite(v)]
    cap = np.quantile(v, 0.99)
    return float(np.mean(np.minimum(v, cap)))

a_stat = {}
for s in STATS:
    f = fit.copy()
    f["r"] = 36.0 * f[s] / f["exposure"]
    g = f.groupby("person_id")["r"]
    f["pmean"] = g.transform("mean")
    cnt = g.transform("count")
    f = f[cnt >= 10]
    a_stat[s] = _wmean_a((f["r"] - f["pmean"]) ** 2 * f["exposure"])
fm = min_fit.to_frame()
gm = pg[(pg["game_date"] < C.FIT_CUTOFF) & (pg["exposure"] > 0)].copy()
gm["pmean"] = gm.groupby("person_id")["exposure"].transform("mean")
gcnt = gm.groupby("person_id")["exposure"].transform("count")
gsel = gm[gcnt >= 10]
a_min = _wmean_a((gsel["exposure"] - gsel["pmean"]) ** 2)
print("pop priors:", {s: (round(pop[s][0], 2), round(pop[s][1], 1)) for s in STATS})
print("a_stat:", {s: round(a_stat[s], 1) for s in STATS}, "a_min:", round(a_min, 1))

# ------------------------------------------------ static-prior season totals
season_tot = (pg.groupby(["person_id", "season"])
              .agg({**{s: "sum" for s in STATS}, "exposure": "sum"})
              .reset_index())
seasons_sorted = sorted(pg["season"].unique())
season_rank = {s: i for i, s in enumerate(seasons_sorted)}
season_tot["srank"] = season_tot["season"].map(season_rank)
static_lookup = {}
for pid, grp in season_tot.groupby("person_id"):
    arr = grp.sort_values("srank")
    cum_c = {s: 0.0 for s in STATS}
    cum_e = 0.0
    cum_min_n = 0
    for _, row in arr.iterrows():
        static_lookup[(pid, row["season"])] = (dict(cum_c), cum_e)
        for s in STATS:
            cum_c[s] += row[s]
        cum_e += row["exposure"]

M0 = 200.0  # static-prior shrinkage: minutes-equivalent of population prior

# ------------------------------------------------ sequential Kalman pass
state = {}   # person_id -> dict(mu={s:}, var={s:}, min_mu, min_var, n, last_date)
rows = []
for rec in pg.itertuples(index=False):
    pid = rec.person_id
    st = state.get(pid)
    if st is None:
        st = {"mu": {s: pop[s][0] for s in STATS},
              "var": {s: pop[s][1] for s in STATS},
              "min_mu": pop_min[0], "min_var": pop_min[1],
              "n": 0, "last_date": None, "ewm": {s: None for s in STATS},
              "ewm_min": None}
        state[pid] = st
    gap_days = None
    if st["last_date"] is not None:
        gap_days = (rec.game_date - st["last_date"]).days
        if gap_days > 0:
            for s in STATS:
                st["var"][s] = min(pop[s][1],
                                   st["var"][s] + pop[s][1] / 365.0 * gap_days)
            st["min_var"] = min(pop_min[1],
                                st["min_var"] + pop_min[1] / 365.0 * gap_days)
    row = {"game_id": rec.game_id, "person_id": pid,
           "player_name": rec.player_name, "team_id": rec.team_id,
           "season": rec.season, "game_date": rec.game_date,
           "n_prior_games": st["n"], "days_since_last": gap_days,
           "last_update_date": st["last_date"],
           "min_mu": st["min_mu"], "min_var": st["min_var"]}
    for s in STATS:
        row[f"{s}36_mu"] = st["mu"][s]
        row[f"{s}36_var"] = st["var"][s]
        row[f"{s}36_ewm"] = st["ewm"][s]
    row["min_ewm"] = st["ewm_min"]
    # static (frozen at season start, shrunk to population)
    cum_c, cum_e = static_lookup.get((pid, rec.season), ({s: 0.0 for s in STATS}, 0.0))
    for s in STATS:
        row[f"{s}36_static"] = (36.0 * cum_c[s] + M0 * pop[s][0]) / (cum_e + M0) \
            if cum_e > 0 else pop[s][0]
    row["min_static"] = (cum_e * 0 + 0)  # placeholder, minutes static below
    rows.append(row)
    # ---- update with this game
    m = rec.exposure
    if m is not None and not np.isnan(m) and m > 0:
        for s in STATS:
            r = 36.0 * getattr(rec, s) / m
            ov = a_stat[s] / m
            K = st["var"][s] / (st["var"][s] + ov)
            st["mu"][s] += K * (r - st["mu"][s])
            st["var"][s] = (1 - K) * st["var"][s]
            if m >= 5:
                a = 1 - 0.5 ** (1 / 8.0)
                st["ewm"][s] = r if st["ewm"][s] is None else \
                    a * r + (1 - a) * st["ewm"][s]
        K = st["min_var"] / (st["min_var"] + a_min)
        st["min_mu"] += K * (m - st["min_mu"])
        st["min_var"] = (1 - K) * st["min_var"]
        a = 1 - 0.5 ** (1 / 8.0)
        st["ewm_min"] = m if st["ewm_min"] is None else a * m + (1 - a) * st["ewm_min"]
        st["n"] += 1
        st["last_date"] = rec.game_date

snap = pd.DataFrame(rows)
# minutes static: prior-season mean minutes shrunk by prior games (recompute
# from season totals of exposure / games) -- use exposure-weighted season
# means: static_min = (prior seasons' total exposure / games + M0g*pop) /
# (games + M0g) with M0g = 10 games.
games_per_season = (pg[pg["exposure"] > 0].groupby(["person_id", "season"])
                    .size().rename("gp").reset_index())
games_per_season["srank"] = games_per_season["season"].map(season_rank)
min_static_lookup = {}
exp_tot = season_tot.set_index(["person_id", "season"])["exposure"].to_dict()
for pid, grp in games_per_season.groupby("person_id"):
    cum_e, cum_g = 0.0, 0
    for _, r in grp.sort_values("srank").iterrows():
        min_static_lookup[(pid, r["season"])] = \
            (cum_e + 10 * pop_min[0]) / (cum_g + 10) if cum_g > 0 else pop_min[0]
        cum_e += exp_tot.get((pid, r["season"]), 0.0)
        cum_g += int(r["gp"])
snap["min_static"] = [min_static_lookup.get((p, s), pop_min[0])
                      for p, s in zip(snap["person_id"], snap["season"])]
snap.to_parquet(f"{C.TABLES}/priors_v2_snapshots.parquet", index=False)

final = pd.DataFrame([{"person_id": pid, "player_name": None,
                       "n_games": st["n"], "last_date": st["last_date"],
                       "min_mu": st["min_mu"], "min_var": st["min_var"],
                       **{f"{s}36_mu": st["mu"][s] for s in STATS},
                       **{f"{s}36_var": st["var"][s] for s in STATS}}
                      for pid, st in state.items()])
names = pg.drop_duplicates("person_id").set_index("person_id")["player_name"]
final["player_name"] = final["person_id"].map(names)
final.to_parquet(f"{C.TABLES}/priors_v2_final.parquet", index=False)
print("snapshots:", len(snap), "players:", len(final))

# ------------------------------------------------ grading on the holdout
obs = pg.set_index(["game_id", "person_id"])
snap_i = snap.set_index(["game_id", "person_id"])
j = snap.join(obs[["exposure"] + STATS], on=["game_id", "person_id"],
              rsuffix="_real")
j = j.reset_index()
ho = j[(j["game_date"] >= C.FIT_CUTOFF) & (j["n_prior_games"] >= 1)].copy()
res = {"n_holdout_rows_graded": int(len(ho)), "per_stat": {}}
for s in STATS:
    g = ho[ho["exposure"] >= 10].copy()
    realized = 36.0 * g[s] / g["exposure"]
    ov = a_stat[s] / g["exposure"]
    out = {}
    for name, mu, var in [
            ("priors_v2", g[f"{s}36_mu"], g[f"{s}36_var"] + ov),
            ("static", g[f"{s}36_static"], pop[s][1] + ov),
            ("ewm8", g[f"{s}36_ewm"], pop[s][1] + ov)]:
        ok = mu.notna()
        out[name] = C.normal_logscore(realized[ok], mu[ok],
                                      np.sqrt(var[ok]))
    out["n"] = int(ok.sum())
    res["per_stat"][s] = out
g = ho[ho["exposure"] > 0].copy()
out = {}
for name, mu, var in [("priors_v2", g["min_mu"], g["min_var"] + a_min),
                      ("static", g["min_static"], pop_min[1] + a_min),
                      ("ewm8", g["min_ewm"], pop_min[1] + a_min)]:
    ok = mu.notna()
    var_full = np.broadcast_to(np.asarray(var, dtype=float), (len(g),))
    out[name] = C.normal_logscore(g["exposure"][ok], mu[ok],
                                  np.sqrt(var_full[np.asarray(ok)]))
out["n"] = int(ok.sum())
res["minutes"] = out
C.save_json(res, "priors_v2_metrics.json")
print(res)
print("stage1 done")
