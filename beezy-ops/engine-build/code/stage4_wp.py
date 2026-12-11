"""ENGINE-01 stage 4: M12 — WP foul/bonus/possession state-feature test.

Question (METHODS-01 M12): do the game-state features a score-and-clock
model lacks late (team fouls in period, bonus flags, last-2-minute
penalty fouls, timeouts remaining) improve win probability where they
can plausibly matter — the Q4/clutch slice?

Method: ablation under the shipped model's own documented discipline
(wp_model.py, read as text): LightGBM (lr 0.03, 63 leaves, min_data 200,
ff/bagging 0.9, seed 20261129, <= 1500 rounds, early stop 100 on the
latest 12% of fit games by date), isotonic calibration on 2024-25 games
on/after 2025-01-01, NOTHING from 2025-26 in any fit; grading on the
2025-26 out-of-sample states. Two arms share everything except the
feature set:
  BASE: the documented 28-feature set MINUS the state block
        (tf_off, tf_def, pen2_off, pen2_def, off_in_bonus, def_in_bonus,
         to_off, to_def)
  FULL: the documented 28-feature set, state block included.
Stern (documented constants) is graded on the same slices as a ruler.

NOTE on provenance: the frozen artifact (wp_model_artifact.joblib) was
NOT loaded in this lane — the tool result carrying its path failed an
execution-risk check, and joblib loading executes pickle code. This is a
faithful re-implementation from the module's documented design (feature
list, splits, hyperparameters read from source text); the A/B contrast
is internally valid because both arms share the implementation.
Cumulative-FT features (the other M12 candidate) are not in the WP
lane's state table and cannot be derived from it (no per-possession FTA
column); they are not tested here.
"""
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from scipy.stats import norm

import common as C

NB = C.NB
POSS_COLS = [
    "possession_id", "poss_seq", "game_id", "season", "season_type",
    "split", "offense_team_id", "start_period", "start_clock_seconds",
    "start_abs", "duration_seconds", "score_home_start", "score_away_start",
    "team_fouls_period_offense", "team_fouls_period_defense",
    "offense_in_bonus", "penalty_fouls_last_2min_offense",
    "penalty_fouls_last_2min_defense", "timeouts_remaining_offense",
    "timeouts_remaining_defense", "starters_on_court_home",
    "starters_on_court_away", "home_on_court", "away_on_court",
]

games = pd.read_parquet(f"{NB}/games.parquet", columns=[
    "game_id", "season", "season_type", "split", "home_team_id",
    "final_home_score", "final_away_score", "game_date"])
games = games[games["split"].isin(["train", "oos"])].copy()
games["game_date"] = pd.to_datetime(games["game_date"])
gmap = games.set_index("game_id")

pf = pd.read_parquet(f"{NB}/pretip_fundamentals.parquet")
home_pf = pf[pf["is_home"]].set_index("game_id")
away_pf = pf[~pf["is_home"]].set_index("game_id")


def _net(d, prefix):
    return d[f"{prefix}_ortg"] - d[f"{prefix}_drtg"]


pt = pd.DataFrame(index=home_pf.index)
pt["roll10_net_diff"] = _net(home_pf, "roll10") - _net(away_pf, "roll10")
pt["exp_net_diff"] = _net(home_pf, "exp") - _net(away_pf, "exp")
pt["roll10_pace_diff"] = home_pf["roll10_pace"] - away_pf["roll10_pace"]
pt["rest_diff"] = home_pf["days_rest"] - away_pf["days_rest"]
pt["b2b_diff"] = home_pf["is_back_to_back"].astype(float) \
    - away_pf["is_back_to_back"].astype(float)
pt["min_prior_games"] = np.minimum(home_pf["prior_games_used"],
                                   away_pf["prior_games_used"])
pt = pt.reset_index()

priors = pd.read_parquet(f"{NB}/player_impact_priors.parquet",
                         columns=["player_id", "adj_rapm", "season",
                                  "applies_to_season_type"])
rapm_lookup = {}
for (season, stype), grp in priors.groupby(["season", "applies_to_season_type"]):
    rapm_lookup[(season, stype)] = dict(zip(grp["player_id"], grp["adj_rapm"]))


def stern_wp(margin, t, p_home):
    margin = np.asarray(margin, dtype=float)
    t = np.asarray(t, dtype=float)
    p_home = np.asarray(p_home, dtype=float)
    denom = 13.5 * np.sqrt(np.maximum(t, 1e-9) / 2880.0)
    wp = norm.cdf((margin + 0.57 * p_home) / denom)
    end = t <= 5
    wp = np.where(end & (margin > 0), 1.0, wp)
    wp = np.where(end & (margin < 0), 0.0, wp)
    wp = np.where(end & (margin == 0), 0.5, wp)
    return wp


frames = []
files = sorted(glob.glob(f"{NB}/possessions/season=*/season_type=*/data.parquet"))
print("possession files:", len(files))
for f in files:
    poss = pd.read_parquet(f, columns=POSS_COLS)
    poss = poss[poss["split"].isin(["train", "oos"])]
    if len(poss) == 0:
        continue
    poss = poss.sort_values(["game_id", "start_abs", "poss_seq"])
    gid = poss["game_id"]
    home_id = gid.map(gmap["home_team_id"])
    fin_h = gid.map(gmap["final_home_score"])
    fin_a = gid.map(gmap["final_away_score"])
    df = pd.DataFrame(index=poss.index)
    df["game_id"] = gid
    df["season"] = poss["season"]
    df["season_type"] = poss["season_type"]
    df["split"] = poss["split"]
    df["game_date"] = gid.map(gmap["game_date"])
    df["y"] = (fin_h > fin_a).astype(np.int8)
    df["margin"] = poss["score_home_start"] - poss["score_away_start"]
    df["total_pts"] = poss["score_home_start"] + poss["score_away_start"]
    df["period"] = poss["start_period"].astype(np.int8)
    df["clock_sec"] = poss["start_clock_seconds"]
    df["sec_rem_reg"] = np.where(df["period"] <= 4,
                                 (4 - df["period"]) * 720.0 + df["clock_sec"], 0.0)
    df["is_ot"] = (df["period"] >= 5).astype(np.int8)
    df["start_abs"] = poss["start_abs"]
    df["offense_is_home"] = (poss["offense_team_id"] == home_id).astype(np.int8)
    p_home = np.where(df["offense_is_home"] == 1, 1.0, -1.0)
    stern_t = np.where(df["period"] <= 4, df["sec_rem_reg"], df["clock_sec"])
    df["stern_wp"] = stern_wp(df["margin"], stern_t, p_home)
    df["tf_off"] = poss["team_fouls_period_offense"]
    df["tf_def"] = poss["team_fouls_period_defense"]
    df["pen2_off"] = poss["penalty_fouls_last_2min_offense"]
    df["pen2_def"] = poss["penalty_fouls_last_2min_defense"]
    df["off_in_bonus"] = poss["offense_in_bonus"].astype(np.int8)
    thresh = np.where(df["period"] >= 5, 3, 4)
    df["def_in_bonus"] = ((df["tf_off"] >= thresh)
                          | ((df["clock_sec"] <= 120)
                             & (df["pen2_off"] >= 1))).astype(np.int8)
    df["to_off"] = poss["timeouts_remaining_offense"]
    df["to_def"] = poss["timeouts_remaining_defense"]
    df["starters_home"] = poss["starters_on_court_home"]
    df["starters_away"] = poss["starters_on_court_away"]
    df["starters_diff"] = df["starters_home"] - df["starters_away"]
    # lineup RAPM (prior-season ratings, per the dictionary rule)
    seasons = poss["season"].to_numpy()
    stypes = poss["season_type"].to_numpy()
    hl = poss["home_on_court"].to_numpy()
    al = poss["away_on_court"].to_numpy()
    rh = np.full(len(poss), np.nan)
    ra = np.full(len(poss), np.nan)
    n_rated = np.zeros(len(poss))
    cache = {}
    lineup_cache = {}
    for i in range(len(poss)):
        key = (seasons[i], stypes[i])
        d = cache.get(key)
        if d is None:
            d = rapm_lookup.get(key, {})
            cache[key] = d
        ht = tuple(hl[i]) if hl[i] is not None else ()
        at = tuple(al[i]) if al[i] is not None else ()
        ck = (key, ht, at)
        hit = lineup_cache.get(ck)
        if hit is None:
            vals_h = [d[p] for p in ht if p in d]
            vals_a = [d[p] for p in at if p in d]
            hit = (float(np.mean(vals_h)) if vals_h else np.nan,
                   float(np.mean(vals_a)) if vals_a else np.nan,
                   float(len(vals_h) + len(vals_a)))
            lineup_cache[ck] = hit
        rh[i], ra[i], n_rated[i] = hit
    df["rapm_diff"] = rh - ra
    df["rapm_cov"] = n_rated / 10.0
    df = df.merge(pt, on="game_id", how="left", validate="many_to_one")
    frames.append(df.astype({c: np.float32 for c in df.columns
                             if c not in ("game_id", "season", "season_type",
                                          "split", "game_date", "y", "period",
                                          "is_ot", "offense_is_home",
                                          "off_in_bonus", "def_in_bonus")},
                            errors="ignore"))
    print(" ", os.path.basename(os.path.dirname(f)), len(df))
states = pd.concat(frames, ignore_index=True)
del frames
print("states:", len(states))

# ------------------------------------------------------------------ anchor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

GAME_FEATURES = ["roll10_net_diff", "exp_net_diff", "rest_diff", "b2b_diff",
                 "min_prior_games"]
gtrain = states[states["split"] == "train"].drop_duplicates("game_id")
anchor = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                       LogisticRegression(max_iter=1000, C=1.0))
anchor.fit(gtrain[GAME_FEATURES].to_numpy(dtype=float), gtrain["y"].to_numpy())
all_games = states.drop_duplicates("game_id")[["game_id"] + GAME_FEATURES]
states["anchor_wp"] = states["game_id"].map(
    pd.Series(anchor.predict_proba(
        all_games[GAME_FEATURES].to_numpy(dtype=float))[:, 1],
        index=all_games["game_id"])).astype(np.float32)

FEATURES = [
    "margin", "total_pts", "period", "clock_sec", "sec_rem_reg", "is_ot",
    "start_abs", "offense_is_home", "stern_wp", "anchor_wp",
    "roll10_net_diff", "exp_net_diff", "roll10_pace_diff", "rest_diff",
    "b2b_diff", "tf_off", "tf_def", "pen2_off", "pen2_def",
    "off_in_bonus", "def_in_bonus", "to_off", "to_def",
    "starters_home", "starters_away", "starters_diff",
    "rapm_diff", "rapm_cov",
]
STATE_BLOCK = ["tf_off", "tf_def", "pen2_off", "pen2_def", "off_in_bonus",
               "def_in_bonus", "to_off", "to_def"]

import lightgbm as lgb
from sklearn.isotonic import IsotonicRegression

CALIB_CUTOFF = "2025-01-01"
fit_all = states[states["split"] == "train"]
calib_mask = (fit_all["season"] == "2024-25") & (fit_all["game_date"] >= CALIB_CUTOFF)
calib = fit_all[calib_mask]
rest = fit_all[~calib_mask]
gd = (rest.drop_duplicates("game_id")[["game_id", "game_date"]]
      .sort_values("game_date"))
n_es = max(1, int(round(0.12 * len(gd))))
es_games = set(gd["game_id"].iloc[-n_es:])
train = rest[~rest["game_id"].isin(es_games)]
es = rest[rest["game_id"].isin(es_games)]
oos = states[states["split"] == "oos"].copy()
print(f"train {len(train)}  es {len(es)}  calib {len(calib)}  oos {len(oos)}")

PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=63,
              min_data_in_leaf=200, feature_fraction=0.9,
              bagging_fraction=0.9, bagging_freq=5, verbose=-1,
              seed=20261129, num_threads=2)
# num_threads=2 is a COMPUTE setting only (the build box is cgroup-
# limited to ~1.5 CPUs and was heavily contended; the default 23-thread
# OpenMP pool thrashed). It is not a modeling parameter: data, splits,
# features, seed and every hyperparameter above are the documented ones.


def run_arm(feats):
    dtr = lgb.Dataset(train[feats].to_numpy(dtype=np.float32),
                      label=train["y"].to_numpy())
    des = lgb.Dataset(es[feats].to_numpy(dtype=np.float32),
                      label=es["y"].to_numpy(), reference=dtr)
    booster = lgb.train(PARAMS, dtr, num_boost_round=1500, valid_sets=[des],
                        callbacks=[lgb.early_stopping(100, verbose=False)])
    bi = booster.best_iteration
    raw_cal = booster.predict(calib[feats].to_numpy(dtype=np.float32),
                              num_iteration=bi)
    iso = IsotonicRegression(out_of_bounds="clip")
    iso.fit(raw_cal, calib["y"].to_numpy())
    p = iso.predict(booster.predict(oos[feats].to_numpy(dtype=np.float32),
                                    num_iteration=bi))
    imp = dict(zip(feats, booster.feature_importance(importance_type="gain")))
    return p, bi, imp


def grade(p, mask, y):
    return {"logloss": C.bernoulli_logloss(p[mask], y[mask]),
            "slope": C.calib_slope_intercept(p[mask], y[mask])[0],
            "ece": C.ece_equal_mass(p[mask], y[mask]),
            "n": int(mask.sum())}


y_oos = oos["y"].to_numpy()
slices = {
    "all": np.ones(len(oos), dtype=bool),
    "q4": (oos["period"] == 4).to_numpy(),
    "clutch_p4_last5_within8": ((oos["period"] == 4)
                                & (oos["clock_sec"] <= 300)
                                & (oos["margin"].abs() <= 8)).to_numpy(),
    "q4_last5": ((oos["period"] == 4) & (oos["clock_sec"] <= 300)).to_numpy(),
}
res = {"fit_counts": {"train": int(len(train)), "es": int(len(es)),
                      "calib": int(len(calib)), "oos": int(len(oos))},
       "slices": {}}
for name, mask in slices.items():
    res["slices"][name] = {"stern": grade(oos["stern_wp"].to_numpy(), mask, y_oos)}
p_base, bi_base, _ = run_arm([f for f in FEATURES if f not in STATE_BLOCK])
p_full, bi_full, imp_full = run_arm(FEATURES)
for name, mask in slices.items():
    res["slices"][name]["base_no_state"] = grade(p_base, mask, y_oos)
    res["slices"][name]["full_with_state"] = grade(p_full, mask, y_oos)
res["best_iter"] = {"base": int(bi_base), "full": int(bi_full)}
res["state_block_gain_importance_full_arm"] = {
    k: float(imp_full[k]) for k in STATE_BLOCK}
C.save_json(res, "wp_m12_metrics.json")
print(res)
states.to_parquet(f"{C.OUTPUTS}/wp_states_oos_graded.parquet", index=False)
print("stage4 done")
