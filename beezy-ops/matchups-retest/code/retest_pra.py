"""Secondary extension: the same matchup delta applied to combos (PRA).

MOD-03e Stage C2 tested points only. This mirrors its grading machinery
exactly for PRA: M0 = MOD-03e Stage B independence-form calibrated
probabilities (graded_pra_ind), M1 = the identical per-season Beta map
applied to the delta-shifted raw probability from the sim PRA CDF
(P(PRA > line - delta) on PRA_GRID). Pooled 2023-24 + 2024-25 holdout,
game-clustered paired bootstrap SEs (B = 2,000, seed 11), plus the C2
high-usage starter slice (exp minutes >= 28, prior-season usage >= 22%,
usage recomputed exactly as step3_matchups.py did).
Writes outputs/retest_pra.json.
"""
import json, os
import numpy as np
import pandas as pd

ROOT = os.path.expanduser("~/workspace/beezy")
SRC = os.path.join(ROOT, "mod03e", "outputs")
OUT = os.path.join(ROOT, "matchups-retest", "outputs")
PRA_GRID = np.arange(0.5, 95.5, 1.0)
SEASONS = ["2023-24", "2024-25"]


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def slope_intercept(p, y):
    from sklearn.linear_model import LogisticRegression
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    x = np.log(p / (1 - p)).reshape(-1, 1)
    if len(np.unique(y)) < 2:
        return float("nan"), float("nan")
    m = LogisticRegression(max_iter=1000, C=1e6).fit(x, np.asarray(y, int))
    return float(m.coef_[0][0]), float(m.intercept_[0])


def boot_gain(df, B=2000, seed=11):
    d = df.copy()
    for c in ("p_m0", "p_m1"):
        d[f"ll_{c}"] = -(d.y * np.log(np.clip(d[c], 1e-7, 1 - 1e-7)) +
                         (1 - d.y) * np.log(np.clip(1 - d[c], 1e-7, 1)))
    d["gain"] = d.ll_p_m0 - d.ll_p_m1
    sums = d.groupby("game_id")["gain"].agg(["sum", "count"])
    rng = np.random.default_rng(seed)
    sv, cv = sums["sum"].to_numpy(), sums["count"].to_numpy()
    boots = np.array([sv[idx].sum() / cv[idx].sum()
                      for idx in rng.integers(0, len(sv), (B, len(sv)))])
    return float(d.gain.mean()), float(boots.std())


def prob_at(cdf, line):
    return float(np.interp(line, PRA_GRID, cdf, left=cdf[0], right=cdf[-1]))


def apply_cal(p, ab):
    a, b = ab
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    z = a * np.log(p / (1 - p)) + b
    return 1 / (1 + np.exp(-z))


# prior-season usage, recomputed exactly as step3_matchups.py
pgf = pd.read_parquet(os.path.join(ROOT, "refit-program", "duck02",
                                   "player_game_repaired.parquet"),
                      columns=["game_id", "person_id", "season", "season_type",
                               "fga", "fta", "tov", "team_poss_on_floor"])
pgf = pgf[pgf.season_type == "regular_season"]
pgf["usg"] = 100.0 * (pgf.fga + 0.44 * pgf.fta + pgf.tov) / pgf.team_poss_on_floor.replace(0, np.nan)
usg_by_season = pgf.groupby(["season", "person_id"])["usg"].mean()
PRIOR = {"2023-24": "2022-23", "2024-25": "2023-24"}

graded = pd.read_parquet(os.path.join(SRC, "graded_pra_ind.parquet"))
frames, dropped = [], {}
for season in SEASONS:
    sim = pd.read_parquet(os.path.join(SRC, f"sim_{season}.parquet"),
                          columns=["game_id", "person_id", "pra_cdf_ind"])
    deltas = pd.read_parquet(os.path.join(OUT, f"matchup_deltas_{season}.parquet"),
                             columns=["game_id", "person_id", "delta_matchup"])
    g = graded[graded.season == season].copy()
    n0 = len(g)
    g = g.merge(sim, on=["game_id", "person_id"], how="inner")
    g = g[g.pra_cdf_ind.notna()]
    g = g.merge(deltas, on=["game_id", "person_id"], how="left")
    g["delta_matchup"] = g.delta_matchup.fillna(0.0)
    dropped[season] = {"graded_rows": int(n0), "with_cdf_and_delta_frame": int(len(g))}
    v = g.cal_ab.iloc[0]
    ab = (float(v[0]), float(v[1]))
    g["p_raw_m1"] = [prob_at(c, l - dv) for c, l, dv in
                     zip(g.pra_cdf_ind, g.line, g.delta_matchup)]
    g["p_m0"] = g.p_cal
    g["p_m1"] = apply_cal(g.p_raw_m1, ab)
    g["y"] = g.y_over
    g["usg_prior"] = [usg_by_season.get((PRIOR[season], p), np.nan) for p in g.person_id]
    frames.append(g)

ho = pd.concat(frames)
res = {"dropped": dropped, "n_rows": int(len(ho))}
g_all, se_all = boot_gain(ho)
res["overall"] = {"ll_m0": logloss(ho.p_m0, ho.y), "ll_m1": logloss(ho.p_m1, ho.y),
                  "gain": g_all, "se": se_all}
sl = ho[(ho.exp_minutes >= 28) & (ho.usg_prior >= 22)]
g_sl, se_sl = boot_gain(sl) if len(sl) > 50 else (float("nan"), float("nan"))
res["starter_slice"] = {"n": int(len(sl)), "gain": g_sl, "se": se_sl}
res["slope_m0"] = slope_intercept(ho.p_m0, ho.y)[0]
res["slope_m1"] = slope_intercept(ho.p_m1, ho.y)[0]
res["bias_pp_m0"] = float(100 * (ho.p_m0.mean() - ho.y.mean()))
res["bias_pp_m1"] = float(100 * (ho.p_m1.mean() - ho.y.mean()))
res["note"] = ("Secondary extension only: the RUL-20261202-B Q2 4-part bar "
               "was written for points. PRA read against bar-1 magnitudes "
               "descriptively; no verdict taken from this table alone.")
with open(os.path.join(OUT, "retest_pra.json"), "w") as fh:
    json.dump(res, fh, indent=1, default=float)
print(json.dumps(res, indent=1, default=float))
