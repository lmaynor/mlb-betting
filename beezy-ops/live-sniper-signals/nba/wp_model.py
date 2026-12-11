#!/usr/bin/env python3
"""WP model definitions for the NBA live port (WP backtest lane, 2026-11-29).

WP ONLY -- no market prices anywhere in this module.

Contents:
  stern_wp          -- exact replication of the Stage 0 audit's Stern
                       margin/time measuring stick (stage0_audit.py),
                       plus a documented OT extension.
  build_states      -- play-level state table from the assembled
                       possessions/events parquet (one row per possession
                       start), zero-lookahead features only.
  PregameAnchor     -- logistic pregame prior from pretip fundamentals
                       (fit on fit-season games only; never updated in game).
  LearnedWP         -- LightGBM WP model + isotonic calibration on a
                       held-out slice of the fit window.
  save/load_artifact-- joblib artifact consumed by the Dec 2-4 engine
                       build and the later price-matching lane.

Stern replication (stage0_audit.py, verbatim constants):
  WP(D, t, p) = Phi( (D + 0.57*p) / (13.5 * sqrt(t/2880)) )
  D = home margin, t = seconds left in regulation, p = +1/-1/0 possession
  (home perspective). If t <= 5: WP = 1.0 / 0.0 / 0.5 for D > / < / = 0.
The audit only ever evaluates regulation (periods 1-4). OT EXTENSION
(ours, documented): for period >= 5, t = seconds left in the OT period,
i.e. each OT is treated as a fresh mini-game under the same formula.
"""
import glob
import os

import joblib
import numpy as np
import pandas as pd
from scipy.stats import norm

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
ARTIFACT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "wp_model_artifact.joblib")

POSS_PTS = 0.57
SIGMA48 = 13.5


def stern_wp(margin, t, p_home):
    """Exact Stage 0 audit Stern WP. margin/t/p_home are array-like.

    t = seconds remaining (regulation seconds for periods 1-4; seconds
    remaining in the OT period for period >= 5 -- OT extension).
    """
    margin = np.asarray(margin, dtype=float)
    t = np.asarray(t, dtype=float)
    p_home = np.asarray(p_home, dtype=float)
    denom = SIGMA48 * np.sqrt(np.maximum(t, 1e-9) / 2880.0)
    wp = norm.cdf((margin + POSS_PTS * p_home) / denom)
    endgame = t <= 5
    if np.any(endgame):
        wp = np.where(endgame & (margin > 0), 1.0, wp)
        wp = np.where(endgame & (margin < 0), 0.0, wp)
        wp = np.where(endgame & (margin == 0), 0.5, wp)
    return wp


def _sec_rem_reg(period, clock):
    """Seconds left in regulation; 0 in OT."""
    return np.where(period <= 4, (4 - period) * 720.0 + clock, 0.0)


def _stern_t(period, clock):
    """t argument for Stern: regulation seconds, or OT-period seconds."""
    return np.where(period <= 4, (4 - period) * 720.0 + clock, clock)


# ---------------------------------------------------------------- states

POSS_COLS = [
    "possession_id", "poss_seq", "game_id", "season", "season_type",
    "split", "offense_team_id", "defense_team_id", "start_period",
    "start_clock_seconds", "start_abs", "duration_seconds",
    "score_home_start", "score_away_start", "team_fouls_period_offense",
    "team_fouls_period_defense", "offense_in_bonus",
    "penalty_fouls_last_2min_offense", "penalty_fouls_last_2min_defense",
    "timeouts_remaining_offense", "timeouts_remaining_defense",
    "starters_on_court_home", "starters_on_court_away", "home_on_court",
    "away_on_court", "lineup_resolved", "end_period",
    "end_clock_seconds", "end_reason", "poss_points_exact",
]


def _load_possessions(data_dir=DATA_DIR):
    files = sorted(glob.glob(os.path.join(
        data_dir, "possessions", "season=*", "season_type=*", "data.parquet")))
    parts = [pd.read_parquet(f, columns=POSS_COLS) for f in files]
    df = pd.concat(parts, ignore_index=True)
    return df.sort_values(["game_id", "poss_seq"]).reset_index(drop=True)


def _load_games(data_dir=DATA_DIR):
    g = pd.read_parquet(os.path.join(data_dir, "games.parquet"), columns=[
        "game_id", "season", "season_type", "split", "home_team_id",
        "away_team_id", "final_home", "final_away", "final_home_score",
        "final_away_score", "game_date"])
    g = g[g["split"].isin(["train", "oos"])].copy()
    # DEFECT (found by this lane, 2026-11-29): on disk, final_home /
    # final_away are ALL NULL despite DATA_DICTIONARY calling them
    # canonical; final_home_score / final_away_score are the populated
    # columns (0 nulls, 100% agreement with espn_final_*). Coalesce.
    g["final_home"] = g["final_home_score"].fillna(g["final_home"])
    g["final_away"] = g["final_away_score"].fillna(g["final_away"])
    return g


def _pretip_game_frame(data_dir=DATA_DIR):
    """One row per game: home-minus-away pretip fundamental diffs."""
    pf = pd.read_parquet(os.path.join(data_dir, "pretip_fundamentals.parquet"))
    home = pf[pf["is_home"]].set_index("game_id")
    away = ~pf["is_home"]
    away = pf[away.values].set_index("game_id")

    def net(d, prefix):
        return d[f"{prefix}_ortg"] - d[f"{prefix}_drtg"]

    out = pd.DataFrame(index=home.index)
    out["roll10_net_diff"] = net(home, "roll10") - net(away, "roll10")
    out["exp_net_diff"] = net(home, "exp") - net(away, "exp")
    out["roll10_pace_diff"] = home["roll10_pace"] - away["roll10_pace"]
    out["rest_diff"] = home["days_rest"] - away["days_rest"]
    out["b2b_diff"] = (home["is_back_to_back"].astype(float)
                       - away["is_back_to_back"].astype(float))
    out["min_prior_games"] = np.minimum(home["prior_games_used"],
                                        away["prior_games_used"])
    return out.reset_index()


def _lineup_rapm(data_dir, poss):
    """Mean adj-RAPM of each on-court five (prior-season ratings only,
    joined per the dictionary rule) -> (rapm_home, rapm_away, coverage).

    Coverage = share of the 10 on-court players with a prior rating
    (rookies/returnees are absent by design). Unresolved lineups still
    carry lists; means are taken over whatever players are listed.
    """
    priors = pd.read_parquet(os.path.join(data_dir, "player_impact_priors.parquet"),
                             columns=["player_id", "adj_rapm", "season",
                                      "applies_to_season_type"])
    lookup = {}
    for (season, stype), grp in priors.groupby(["season", "applies_to_season_type"]):
        lookup[(season, stype)] = dict(zip(grp["player_id"], grp["adj_rapm"]))

    n = len(poss)
    rapm_home = np.full(n, np.nan)
    rapm_away = np.full(n, np.nan)
    n_rated = np.zeros(n, dtype=float)
    seasons = poss["season"].to_numpy()
    stypes = poss["season_type"].to_numpy()
    home_lists = poss["home_on_court"].to_numpy()
    away_lists = poss["away_on_court"].to_numpy()
    cache = {}
    for i in range(n):
        key = (seasons[i], stypes[i])
        d = cache.get(key)
        if d is None:
            d = lookup.get(key, {})
            cache[key] = d
        for lists, acc in ((home_lists, rapm_home), (away_lists, rapm_away)):
            players = lists[i]
            if players is None or len(players) == 0:
                continue
            vals = [d[p] for p in players if p in d]
            if vals:
                acc[i] = float(np.mean(vals))
                n_rated[i] += len(vals)
    coverage = n_rated / 10.0
    return rapm_home, rapm_away, coverage


def build_states(data_dir=DATA_DIR):
    """One row per possession start across all core games (train + oos).

    Every feature is knowable at the moment of the state. y = home win.
    """
    poss = _load_possessions(data_dir)
    games = _load_games(data_dir)
    poss = poss.merge(games[["game_id", "home_team_id", "final_home",
                             "final_away", "game_date"]],
                      on="game_id", how="left", validate="many_to_one")
    pt = _pretip_game_frame(data_dir)
    poss = poss.merge(pt, on="game_id", how="left", validate="many_to_one")

    df = pd.DataFrame(index=poss.index)
    df["game_id"] = poss["game_id"]
    df["poss_seq"] = poss["poss_seq"]
    df["season"] = poss["season"]
    df["season_type"] = poss["season_type"]
    df["split"] = poss["split"]
    df["game_date"] = poss["game_date"]
    df["y"] = (poss["final_home"] > poss["final_away"]).astype(int)

    df["margin"] = poss["score_home_start"] - poss["score_away_start"]
    df["total_pts"] = poss["score_home_start"] + poss["score_away_start"]
    df["period"] = poss["start_period"]
    df["clock_sec"] = poss["start_clock_seconds"]
    df["sec_rem_reg"] = _sec_rem_reg(df["period"].to_numpy(),
                                     df["clock_sec"].to_numpy())
    df["is_ot"] = (df["period"] >= 5).astype(int)
    df["start_abs"] = poss["start_abs"]
    df["duration_seconds"] = poss["duration_seconds"]
    df["offense_is_home"] = (
        poss["offense_team_id"] == poss["home_team_id"]).astype(int)
    p_home = np.where(df["offense_is_home"] == 1, 1.0, -1.0)
    df["p_home"] = p_home
    df["stern_t"] = _stern_t(df["period"].to_numpy(), df["clock_sec"].to_numpy())
    df["stern_wp"] = stern_wp(df["margin"], df["stern_t"], p_home)

    # pregame (per-game constants, leak-free by construction)
    for c in ["roll10_net_diff", "exp_net_diff", "roll10_pace_diff",
              "rest_diff", "b2b_diff", "min_prior_games"]:
        df[c] = poss[c]

    # foul / bonus / timeout state (offense perspective + derived mirror)
    df["tf_off"] = poss["team_fouls_period_offense"]
    df["tf_def"] = poss["team_fouls_period_defense"]
    df["pen2_off"] = poss["penalty_fouls_last_2min_offense"]
    df["pen2_def"] = poss["penalty_fouls_last_2min_defense"]
    df["off_in_bonus"] = poss["offense_in_bonus"].astype(int)
    ot = df["period"] >= 5
    thresh = np.where(ot, 3, 4)
    df["def_in_bonus"] = (
        (df["tf_off"] >= thresh)
        | ((df["clock_sec"] <= 120) & (df["pen2_off"] >= 1))).astype(int)
    df["to_off"] = poss["timeouts_remaining_offense"]
    df["to_def"] = poss["timeouts_remaining_defense"]

    df["starters_home"] = poss["starters_on_court_home"]
    df["starters_away"] = poss["starters_on_court_away"]
    df["starters_diff"] = df["starters_home"] - df["starters_away"]

    rh, ra, cov = _lineup_rapm(data_dir, poss)
    df["rapm_diff"] = rh - ra
    df["rapm_cov"] = cov

    # transition bookkeeping for event-jump grading (not model features)
    df["end_period"] = poss["end_period"]
    df["end_clock_sec"] = poss["end_clock_seconds"]
    df["end_reason"] = poss["end_reason"]
    df["poss_points_exact"] = poss["poss_points_exact"]
    return df


FEATURES = [
    "margin", "total_pts", "period", "clock_sec", "sec_rem_reg", "is_ot",
    "start_abs", "offense_is_home", "stern_wp", "anchor_wp",
    "roll10_net_diff", "exp_net_diff", "roll10_pace_diff", "rest_diff",
    "b2b_diff", "tf_off", "tf_def", "pen2_off", "pen2_def",
    "off_in_bonus", "def_in_bonus", "to_off", "to_def",
    "starters_home", "starters_away", "starters_diff",
    "rapm_diff", "rapm_cov",
]


# ---------------------------------------------------------------- anchor

class PregameAnchor:
    """Logistic pregame prior from pretip fundamentals. Fit on fit-season
    games only; the prediction for a game is constant across its states."""

    GAME_FEATURES = ["roll10_net_diff", "exp_net_diff", "rest_diff",
                     "b2b_diff", "min_prior_games"]

    def fit(self, states):
        from sklearn.impute import SimpleImputer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        games = (states[states["split"] == "train"]
                 .drop_duplicates("game_id"))
        X = games[self.GAME_FEATURES].to_numpy(dtype=float)
        y = games["y"].to_numpy()
        # pretip features carry NaNs where a team has no prior games in
        # the window (first games of 2022-23; days_rest for openers).
        # Median imputation fit on train games only.
        self.model_ = make_pipeline(
            SimpleImputer(strategy="median"), StandardScaler(),
            LogisticRegression(max_iter=1000, C=1.0))
        self.model_.fit(X, y)
        return self

    def predict_games(self, game_frame):
        X = game_frame[self.GAME_FEATURES].to_numpy(dtype=float)
        return self.model_.predict_proba(X)[:, 1]


# ---------------------------------------------------------------- learned

class LearnedWP:
    """LightGBM classifier on play-level states, isotonic-calibrated on
    a held-out slice of the fit window (2024-25 games on/after
    2025-01-01). Early stopping uses the latest 12% of the remaining
    fit games by date. Nothing from 2025-26 is touched in fit."""

    CALIB_CUTOFF = "2025-01-01"

    def fit(self, states):
        import lightgbm as lgb
        from sklearn.isotonic import IsotonicRegression

        fit = states[states["split"] == "train"].copy()
        calib_mask = (fit["season"] == "2024-25") & (
            fit["game_date"] >= self.CALIB_CUTOFF)
        calib = fit[calib_mask]
        rest = fit[~calib_mask]
        game_dates = (rest.drop_duplicates("game_id")
                      [["game_id", "game_date"]].sort_values("game_date"))
        n_es = max(1, int(round(0.12 * len(game_dates))))
        es_games = set(game_dates["game_id"].iloc[-n_es:])
        train = rest[~rest["game_id"].isin(es_games)]
        es = rest[rest["game_id"].isin(es_games)]

        params = dict(objective="binary", learning_rate=0.03,
                      num_leaves=63, min_data_in_leaf=200,
                      feature_fraction=0.9, bagging_fraction=0.9,
                      bagging_freq=5, verbose=-1, seed=20261129)
        dtrain = lgb.Dataset(train[FEATURES], label=train["y"])
        des = lgb.Dataset(es[FEATURES], label=es["y"], reference=dtrain)
        self.booster_ = lgb.train(
            params, dtrain, num_boost_round=1500, valid_sets=[des],
            callbacks=[lgb.early_stopping(100, verbose=False)])
        self.best_iter_ = self.booster_.best_iteration

        raw_cal = self.booster_.predict(calib[FEATURES],
                                        num_iteration=self.best_iter_)
        self.calibrator_ = IsotonicRegression(out_of_bounds="clip")
        self.calibrator_.fit(raw_cal, calib["y"].to_numpy())
        self.fit_counts_ = {"train_states": int(len(train)),
                            "early_stop_states": int(len(es)),
                            "calib_states": int(len(calib)),
                            "calib_games": int(calib["game_id"].nunique())}
        return self

    def predict_raw(self, states):
        return self.booster_.predict(states[FEATURES],
                                     num_iteration=self.best_iter_)

    def predict(self, states):
        return self.calibrator_.predict(self.predict_raw(states))


def save_artifact(path, anchor, learned, meta):
    joblib.dump({"anchor": anchor, "learned": learned,
                 "features": FEATURES, "meta": meta}, path)


def load_artifact(path=ARTIFACT_PATH):
    return joblib.load(path)
