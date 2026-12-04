"""NHL-XG-01: shot-location / dangerous-chance feature layer + lift tests.

Sources:
  - Banked NHL PBP shot extracts (api-web derived): res07-work/data/nhlroot/NHL/shots/shots_{2023..2026}.csv
  - MoneyPuck per-season shot files (xGoal witness): nhl-danger/data/moneypuck/shots_{2023,2024,2025}.csv
  - RES-07 replay predictions of the goals/saves engines (mu/alpha per player-/goalie-game)
  - Box-score masters for actuals.

Outputs under nhl-danger/out/. See BUILD-REPORT.md for definitions.
"""
import numpy as np
import pandas as pd
from scipy import stats as sps
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss

ROOT = "/home/hatch/workspace/beezy"
NHLROOT = f"{ROOT}/res07-work/data/nhlroot/NHL"
OUT = f"{ROOT}/nhl-danger/out"
RNG = 20261201

# ----------------------------------------------------------------------------
# 1. Load our PBP shot extracts, engineer per-shot features
# ----------------------------------------------------------------------------
def load_pbp():
    frames = []
    for yr in (2023, 2024, 2025, 2026):
        d = pd.read_csv(f"{NHLROOT}/shots/shots_{yr}.csv")
        frames.append(d)
    df = pd.concat(frames, ignore_index=True)
    df = df[df.period_type != "SO"].copy()  # drop shootout attempts
    df["season"] = df.game_id // 1_000_000
    df["is_goal"] = (df.event == "goal").astype(int)
    df["unblocked"] = df.event.isin(["goal", "sog", "miss"])
    df["abs_sec"] = (df.period - 1) * 1200 + df.time_sec
    df = df.sort_values(["game_id", "abs_sec", "event_id"]).reset_index(drop=True)

    # previous attempt by same team (for rebound) and by anyone (for pace)
    g = df.groupby(["game_id", "team_id"], sort=False)
    df["prev_team_gap"] = df.abs_sec - g.abs_sec.shift(1)
    df["prev_team_event"] = g.event.shift(1)
    ga = df.groupby("game_id", sort=False)
    df["prev_any_gap"] = df.abs_sec - ga.abs_sec.shift(1)
    df["rebound"] = ((df.prev_team_gap <= 3) & (df.prev_team_gap >= 0)
                     & df.prev_team_event.isin(["sog", "goal"])).astype(int)
    df["log_gap_any"] = np.log1p(df.prev_any_gap.clip(0, 1200).fillna(1200))

    # high-danger: home-plate trapezoid oriented to the attacked net at |x| = 89.
    # dx = feet from the goal-line plane; lateral tolerance widens from 6 ft at
    # the crease to ~22.5 ft at dx = 30. Plus any shot within 10 ft of the net.
    dx = 89.0 - df.x.abs()
    lat_ok = df.y.abs() <= 6.0 + 0.55 * dx.clip(lower=0)
    df["high_danger"] = (((dx >= 0) & (dx <= 30) & lat_ok) | (df.dist_ft <= 10)).astype(int)
    df["man_diff"] = df.skaters_for - df.skaters_against
    return df

def calib_slope(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=200)
    lr.fit(np.log(p / (1 - p)).reshape(-1, 1), y)
    return float(lr.coef_[0][0]), float(lr.intercept_[0])

def grade(y, p, label):
    return {"model": label, "n": int(len(y)),
            "logloss": float(log_loss(y, np.clip(p, 1e-9, 1 - 1e-9), labels=[0, 1])),
            "slope": calib_slope(y, p)[0], "intercept": calib_slope(y, p)[1]}

# ----------------------------------------------------------------------------
# 2. Per-shot goal-probability models on our PBP extract
# ----------------------------------------------------------------------------
FEATS_NUM = ["dist_ft", "angle_deg", "rebound", "empty_net", "man_diff",
             "period", "log_gap_any", "is_home"]
def design(df, dist_only=False):
    if dist_only:
        return np.column_stack([df.dist_ft, df.dist_ft ** 2 / 100.0])
    X = df[FEATS_NUM].astype(float).copy()
    X["dist2"] = df.dist_ft ** 2 / 100.0
    X["angle2"] = df.angle_deg ** 2 / 100.0
    t = pd.get_dummies(df.shot_type.fillna("unknown"), prefix="st")
    return pd.concat([X.reset_index(drop=True), t.reset_index(drop=True)], axis=1)

def per_shot_models(df):
    u = df[df.unblocked & df.x.notna() & df.dist_ft.notna()].copy().reset_index(drop=True)
    Xall = design(u)                      # one design matrix, aligned columns
    Xdist = design(u, dist_only=True)
    results = []
    s_tr = u.season.isin([2023, 2024]).values
    s_te = (u.season == 2025).values
    s_26 = (u.season == 2026).values
    for name, X, kind in [("dist_only_logit", Xdist, "logit"),
                          ("full_logit", Xall, "logit"),
                          ("full_gbm", Xall, "gbm")]:
        if kind == "logit":
            m = LogisticRegression(C=1.0, max_iter=500)
        else:
            m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06,
                                               random_state=RNG)
        m.fit(X[s_tr], u.is_goal.values[s_tr])
        results.append(grade(u.is_goal.values[s_te], m.predict_proba(X[s_te])[:, 1], f"{name}@2025"))
        results.append(grade(u.is_goal.values[s_26], m.predict_proba(X[s_26])[:, 1], f"{name}@2026p"))
    # Feature model for aggregates: fit on 2023 ONLY (pre-dates graded window Oct 2024)
    s23 = (u.season == 2023).values
    xg23 = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06, random_state=RNG)
    xg23.fit(Xall[s23], u.is_goal.values[s23])
    df["xg_ours"] = np.nan
    mask = (df.unblocked & df.x.notna() & df.dist_ft.notna()).values
    pos = np.where(mask)[0]
    # u is df[mask] in original order (reset index aligns positionally)
    df.loc[mask, "xg_ours"] = xg23.predict_proba(Xall)[:, 1]
    assert len(pos) == len(Xall)
    return pd.DataFrame(results), df

# ----------------------------------------------------------------------------
# 3. MoneyPuck witness comparison (MP features -> MP xGoal benchmark)
# ----------------------------------------------------------------------------
def moneypuck_models():
    frames = []
    for yr in (2023, 2024, 2025):
        d = pd.read_csv(f"{ROOT}/nhl-danger/data/moneypuck/shots_{yr}.csv",
                        usecols=["game_id", "season", "goal", "xGoal", "shotRebound",
                                 "shotRush", "shotDistance", "shotAngle", "shotType",
                                 "shotOnEmptyNet", "shotWasOnGoal"])
        frames.append(d)
    mp = pd.concat(frames, ignore_index=True)
    mp["angle_abs"] = mp.shotAngle.abs()
    def dsgn(d, dist_only=False):
        if dist_only:
            return np.column_stack([d.shotDistance, d.shotDistance ** 2 / 100.0])
        X = d[["shotDistance", "angle_abs", "shotRebound", "shotRush", "shotOnEmptyNet"]].astype(float).copy()
        X["dist2"] = d.shotDistance ** 2 / 100.0
        t = pd.get_dummies(d.shotType.fillna("unknown"), prefix="st")
        return pd.concat([X.reset_index(drop=True), t.reset_index(drop=True)], axis=1)
    tr = mp[mp.season.isin([2023, 2024])]
    te = mp[mp.season == 2025]
    res = [grade(te.goal.values, te.xGoal.values, "moneypuck_xGoal@2025")]
    for name, dist_only, kind in [("mp_dist_only_logit", True, "logit"), ("mp_full_gbm", False, "gbm")]:
        if kind == "logit":
            m = LogisticRegression(C=1.0, max_iter=500)
        else:
            m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06, random_state=RNG)
        m.fit(dsgn(tr, dist_only), tr.goal)
        res.append(grade(te.goal.values, m.predict_proba(dsgn(te, dist_only))[:, 1], f"{name}@2025"))
    return pd.DataFrame(res), mp

# ----------------------------------------------------------------------------
# 4. Aggregates: player-game / team-game / goalie-game + trailing (pre-game safe)
# ----------------------------------------------------------------------------
def trailing(df, keys, cols, k, league_means):
    """Expanding mean over strictly prior games, shrunk toward league mean."""
    df = df.sort_values(keys + ["date"]).copy()
    for c in cols:
        cs = df.groupby(keys, sort=False)[c].cumsum() - df[c]
        n = df.groupby(keys, sort=False).cumcount()
        df[f"trail_{c}"] = (cs + k * league_means[c]) / (n + k)
        df[f"trail_n_{c}"] = n
    return df

def build_aggregates(df):
    gm = pd.read_csv(f"{NHLROOT}/games_master.csv",
                     usecols=["game_id", "date", "home_id", "away_id"])
    df = df.merge(gm, on="game_id", how="left")
    u = df[df.unblocked].copy()

    # player-game (universe: all played skater games)
    sk = pd.read_csv(f"{NHLROOT}/skater_boxscores_master.csv",
                     usecols=["game_id", "player_id", "team_id", "date", "goals", "sog"])
    pg_shots = (u.groupby(["game_id", "shooter_id"])
                  .agg(game_att=("is_goal", "size"), game_xg=("xg_ours", "sum"),
                       game_hd=("high_danger", "sum"), game_reb=("rebound", "sum"),
                       game_goals=("is_goal", "sum"))
                  .reset_index().rename(columns={"shooter_id": "player_id"}))
    pg = sk.merge(pg_shots, on=["game_id", "player_id"], how="left")
    for c in ["game_att", "game_xg", "game_hd", "game_reb", "game_goals"]:
        pg[c] = pg[c].fillna(0.0)
    home_map = gm.set_index("game_id").home_id
    away_map = gm.set_index("game_id").away_id
    pg["opp_team_id"] = np.where(pg.team_id == pg.game_id.map(home_map),
                                 pg.game_id.map(away_map), pg.game_id.map(home_map))
    lm = {c: pg[c].mean() for c in ["game_att", "game_xg", "game_hd", "game_reb"]}
    pg = trailing(pg, ["player_id"], ["game_att", "game_xg", "game_hd", "game_reb"], k=5, league_means=lm)

    # team-game (universe: both teams per game)
    tg_shots = (u.groupby(["game_id", "team_id"])
                  .agg(game_att_f=("is_goal", "size"), game_xg_f=("xg_ours", "sum"),
                       game_hd_f=("high_danger", "sum"), game_reb_f=("rebound", "sum"))
                  .reset_index())
    tg = gm.melt(id_vars=["game_id", "date"], value_vars=["home_id", "away_id"],
                 value_name="team_id").drop(columns="variable")
    tg = tg.merge(tg_shots, on=["game_id", "team_id"], how="left")
    opp = tg_shots.rename(columns={"team_id": "opp_team_id", "game_att_f": "game_att_a",
                                    "game_xg_f": "game_xg_a", "game_hd_f": "game_hd_a",
                                    "game_reb_f": "game_reb_a"})
    tg["opp_team_id"] = np.where(tg.team_id == tg.game_id.map(gm.set_index("game_id").home_id),
                                 tg.game_id.map(gm.set_index("game_id").away_id),
                                 tg.game_id.map(gm.set_index("game_id").home_id))
    tg = tg.merge(opp, on=["game_id", "opp_team_id"], how="left")
    for c in ["game_att_f", "game_xg_f", "game_hd_f", "game_reb_f",
              "game_att_a", "game_xg_a", "game_hd_a", "game_reb_a"]:
        tg[c] = tg[c].fillna(0.0)
    lm_t = {c: tg[c].mean() for c in ["game_att_f", "game_xg_f", "game_hd_f", "game_reb_f",
                                      "game_att_a", "game_xg_a", "game_hd_a", "game_reb_a"]}
    tg = trailing(tg, ["team_id"], ["game_att_f", "game_xg_f", "game_hd_f", "game_reb_f",
                                    "game_att_a", "game_xg_a", "game_hd_a", "game_reb_a"],
                  k=3, league_means=lm_t)

    # goalie-game (universe: all played goalie games; faced = unblocked attempts w/ goalie_id)
    gb = pd.read_csv(f"{NHLROOT}/goalie_boxscores_master.csv",
                     usecols=["game_id", "player_id", "team_id", "date", "saves",
                              "shots_against", "goals_against"])
    faced = (u[u.goalie_id.notna()].groupby(["game_id", "goalie_id"])
               .agg(game_att_faced=("is_goal", "size"), game_xg_faced=("xg_ours", "sum"),
                    game_hd_faced=("high_danger", "sum"), game_reb_faced=("rebound", "sum"))
               .reset_index().rename(columns={"goalie_id": "player_id"}))
    faced.player_id = faced.player_id.astype(int)
    gg = gb.merge(faced, on=["game_id", "player_id"], how="left")
    for c in ["game_att_faced", "game_xg_faced", "game_hd_faced", "game_reb_faced"]:
        gg[c] = gg[c].fillna(0.0)
    home_map = gm.set_index("game_id").home_id
    away_map = gm.set_index("game_id").away_id
    gg["opp_team_id"] = np.where(gg.team_id == gg.game_id.map(home_map),
                                 gg.game_id.map(away_map), gg.game_id.map(home_map))
    lm_g = {c: gg[c].mean() for c in ["game_att_faced", "game_xg_faced", "game_hd_faced", "game_reb_faced"]}
    gg = trailing(gg, ["player_id"], ["game_att_faced", "game_xg_faced", "game_hd_faced", "game_reb_faced"],
                  k=5, league_means=lm_g)
    return pg, tg, gg

# ----------------------------------------------------------------------------
# 5. Lift tests on the engines' graded rows (RES-07 replay predictions)
# ----------------------------------------------------------------------------
def nb_logloss(y, mu, alpha):
    n = 1.0 / alpha
    p = n / (n + mu)
    return float(-sps.nbinom.logpmf(y, n, p).mean())

def lift_tests(pg, tg, gg):
    out = {}
    tg_cols = ["trail_game_xg_f", "trail_game_hd_f", "trail_game_xg_a", "trail_game_hd_a",
               "trail_game_reb_f", "trail_game_att_f"]
    tg_small = tg[["game_id", "team_id"] + tg_cols].rename(columns={"team_id": "opp_team_id",
                  "trail_game_xg_f": "opp_trail_xg_f", "trail_game_hd_f": "opp_trail_hd_f",
                  "trail_game_xg_a": "opp_trail_xg_a", "trail_game_hd_a": "opp_trail_hd_a",
                  "trail_game_reb_f": "opp_trail_reb_f", "trail_game_att_f": "opp_trail_att_f"})
    tg_own = tg[["game_id", "team_id"] + tg_cols]

    # ---- GOALS: player-game
    pred = pd.read_parquet(f"{ROOT}/res07-work/out/nhl_trained/pred_goals_xg_exp.parquet")
    sk = pd.read_csv(f"{NHLROOT}/skater_boxscores_master.csv",
                     usecols=["game_id", "player_id", "team_id", "goals"])
    g = pred.merge(sk, on=["game_id", "player_id"], how="left")
    pg_small = pg[["game_id", "player_id", "opp_team_id", "trail_game_att", "trail_game_xg",
                   "trail_game_hd", "trail_game_reb"]]
    g = g.merge(pg_small, on=["game_id", "player_id"], how="left")
    g = g.merge(tg_own, on=["game_id", "team_id"], how="left")
    g = g.merge(tg_small, on=["game_id", "opp_team_id"], how="left")
    g["date"] = pd.to_datetime(g.date)
    g["log_mu"] = np.log(g.mu.clip(lower=1e-4))
    danger_feats = ["trail_game_att", "trail_game_xg", "trail_game_hd", "trail_game_reb",
                    "trail_game_xg_f", "trail_game_hd_f", "trail_game_xg_a", "trail_game_hd_a",
                    "opp_trail_xg_a", "opp_trail_hd_a"]
    for c in danger_feats:
        g[c] = g[c].fillna(g[c].median())
    fit = g[g.date < "2025-10-01"]
    hold = g[g.date >= "2025-10-01"]
    alpha_g = float(pred.alpha.iloc[0])
    res = {"n_fit": len(fit), "n_hold": len(hold), "alpha": alpha_g,
           "raw_nb_logloss": nb_logloss(hold.goals, hold.mu, alpha_g)}
    c = fit.goals.sum() / fit.mu.sum()
    res["recal_factor"] = float(c)
    res["recal_nb_logloss"] = nb_logloss(hold.goals, hold.mu * c, alpha_g)
    for label, feats in [("gbm_logmu_only", ["log_mu"]), ("gbm_logmu_danger", ["log_mu"] + danger_feats)]:
        m = HistGradientBoostingRegressor(loss="poisson", max_iter=300, learning_rate=0.05,
                                          random_state=RNG)
        m.fit(fit[feats], fit.goals)
        mu_hat = np.clip(m.predict(hold[feats]), 1e-4, None)
        res[f"{label}_nb_logloss"] = nb_logloss(hold.goals, mu_hat, alpha_g)
        res[f"{label}_mean_mu"] = float(mu_hat.mean())
    out["goals"] = res

    # ---- SAVES: goalie-game
    preds = pd.read_parquet(f"{ROOT}/res07-work/out/nhl_trained/pred_saves_xg.parquet")
    s = preds.merge(gg[["game_id", "player_id", "opp_team_id", "saves", "shots_against",
                        "trail_game_att_faced", "trail_game_xg_faced", "trail_game_hd_faced",
                        "trail_game_reb_faced"]],
                    on=["game_id", "player_id"], how="left")
    opp_danger = tg[["game_id", "team_id", "trail_game_xg_f", "trail_game_hd_f", "trail_game_reb_f"]] \
        .rename(columns={"team_id": "opp_team_id", "trail_game_xg_f": "opp_trail_xg_f",
                         "trail_game_hd_f": "opp_trail_hd_f", "trail_game_reb_f": "opp_trail_reb_f"})
    s = s.merge(opp_danger, on=["game_id", "opp_team_id"], how="left")
    s["date"] = pd.to_datetime(s.date)
    s["log_mu"] = np.log(s.mu.clip(lower=1e-3))
    sfeats = ["trail_game_xg_faced", "trail_game_hd_faced", "trail_game_reb_faced",
              "opp_trail_xg_f", "opp_trail_hd_f", "opp_trail_reb_f"]
    for cc in sfeats:
        s[cc] = s[cc].fillna(s[cc].median())
    sfit = s[s.date < "2025-10-01"]
    shold = s[s.date >= "2025-10-01"]
    alpha_s = float(preds.alpha.iloc[0])
    sres = {"n_fit": len(sfit), "n_hold": len(shold), "alpha": alpha_s,
            "raw_nb_logloss": nb_logloss(shold.saves, shold.mu, alpha_s),
            "fit_bias_mu_minus_y": float((sfit.mu - sfit.saves).mean()),
            "hold_bias_mu_minus_y": float((shold.mu - shold.saves).mean()),
            "hold_bias_pct": float((shold.mu - shold.saves).mean() / shold.saves.mean())}
    # residual vs danger correlation on fit window
    resid = sfit.saves - sfit.mu
    sres["resid_corr_opp_xg"] = float(np.corrcoef(resid, sfit.opp_trail_xg_f)[0, 1])
    sres["resid_corr_opp_hd"] = float(np.corrcoef(resid, sfit.opp_trail_hd_f)[0, 1])
    sres["resid_corr_faced_xg"] = float(np.corrcoef(resid, sfit.trail_game_xg_faced)[0, 1])
    for label, feats in [("gbm_logmu_only", ["log_mu"]), ("gbm_logmu_danger", ["log_mu"] + sfeats)]:
        m = HistGradientBoostingRegressor(loss="poisson", max_iter=300, learning_rate=0.05,
                                          random_state=RNG)
        m.fit(sfit[feats], sfit.saves)
        mu_hat = np.clip(m.predict(shold[feats]), 1e-3, None)
        sres[f"{label}_nb_logloss"] = nb_logloss(shold.saves, mu_hat, alpha_s)
        sres[f"{label}_hold_bias"] = float((mu_hat - shold.saves).mean())
    out["saves"] = sres
    return out

def main():
    df = load_pbp()
    cov = (df.groupby("season")
             .agg(shots=("event", "size"), games=("game_id", "nunique"),
                  unblocked=("unblocked", "sum"), goals=("is_goal", "sum"),
                  xy_rate=("x", lambda s: s.notna().mean()))
             .reset_index())
    cov.to_csv(f"{OUT}/pbp_coverage.csv", index=False)
    print(cov.to_string())

    grades, df = per_shot_models(df)
    grades.to_csv(f"{OUT}/per_shot_grades.csv", index=False)
    print(grades.to_string())

    mp_grades, _ = moneypuck_models()
    mp_grades.to_csv(f"{OUT}/moneypuck_grades.csv", index=False)
    print(mp_grades.to_string())

    pg, tg, gg = build_aggregates(df)
    pg.to_parquet(f"{OUT}/player_game_danger.parquet", index=False)
    tg.to_parquet(f"{OUT}/team_game_danger.parquet", index=False)
    gg.to_parquet(f"{OUT}/goalie_game_danger.parquet", index=False)
    print("aggregates:", pg.shape, tg.shape, gg.shape)

    lift = lift_tests(pg, tg, gg)
    pd.Series(lift["goals"]).to_csv(f"{OUT}/lift_goals.csv")
    pd.Series(lift["saves"]).to_csv(f"{OUT}/lift_saves.csv")
    print("GOALS LIFT:", lift["goals"])
    print("SAVES LIFT:", lift["saves"])

    # per-shot feature table (post-game grain) for downstream consumers
    keep = ["game_id", "season", "event_id", "period", "time_sec", "event", "team_id",
            "is_home", "shooter_id", "goalie_id", "x", "y", "dist_ft", "angle_deg",
            "shot_type", "rebound", "high_danger", "xg_ours", "is_goal", "empty_net",
            "man_diff"]
    df[keep].to_parquet(f"{OUT}/shot_features.parquet", index=False)
    print("shot_features:", df[keep].shape)

if __name__ == "__main__":
    main()
