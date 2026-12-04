"""MOD-CBB-PROPS-v1: first CBB player props model (points + rebounds).

Bottom-up per-player count distributions:
  expected minutes (shrunk trailing, prior-season baseline)
  x per-minute rate (shrunk trailing, prior-season baseline)
  x game pace (both teams' trailing poss/40 vs prior-season league)
  x opponent factor (model B only; paired ablation vs model A decides)
Count distribution: Negative Binomial, dispersion fit on training seasons,
plus a trailing DNP zero-mass. Raw probabilities are never consumed:
a Platt layer on the logit, fit on prior seasons' walk-forward predictions,
is applied per test fold.

Grading: walk-forward season folds 2023-24 / 2024-25 / 2025-26 vs the
POWER-devig consensus CLOSE on Tier-2 bars, and vs the OPEN snapshot under
the executable-line standard (stated cost: consensus open prob + 0.01).
"""
import json
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression

RNG = np.random.default_rng(20261202)
BASE = "/home/hatch/workspace/beezy"
TEST_SEASONS = ["2023-24", "2024-25", "2025-26"]
TRAIN_SEASONS = ["2021-22", "2022-23"]

# ---------------------------------------------------------------- outcomes
out = pd.read_parquet(f"{BASE}/cbb-props/cbb_player_outcomes.parquet")
out["played"] = (~out.did_not_play) & (out.minutes.fillna(0) > 0)
out = out.sort_values(["athlete_id", "game_date", "game_id"]).reset_index(drop=True)

# prior-season per-athlete baselines (mean minutes, pts/min, reb/min)
ps = (out[out.played].groupby(["athlete_id", "season_label"])
      .agg(min_pg=("minutes", "mean"), ppm=("pts", lambda s: 0), rpm=("reb", lambda s: 0),
           sum_min=("minutes", "sum"), sum_pts=("pts", "sum"), sum_reb=("reb", "sum"),
           n_played=("minutes", "size")).reset_index())
ps["ppm"] = ps.sum_pts / ps.sum_min
ps["rpm"] = ps.sum_reb / ps.sum_min
season_order = sorted(out.season_label.unique())
prev_label = {s: season_order[i - 1] for i, s in enumerate(season_order) if i > 0}
ps["season_label"] = ps.season_label.map(lambda s: next((k for k, v in prev_label.items() if v == s), None))
prev_base = ps.dropna(subset=["season_label"]).set_index(["athlete_id", "season_label"])[
    ["min_pg", "ppm", "rpm"]].rename(columns={"min_pg": "prev_min", "ppm": "prev_ppm", "rpm": "prev_rpm"})

# strictly-prior cumulative features within athlete-season
g = out.groupby(["athlete_id", "season_label"], sort=False)
out["n_prior_rows"] = g.cumcount()
out["dnp_prior"] = g.did_not_play.cumsum() - out.did_not_play
played = out.where(out.played)
for col in ["minutes", "pts", "reb"]:
    out[f"sum_{col}_prior"] = played.groupby([out.athlete_id, out.season_label])[col].cumsum() - played[col].fillna(0)
out["n_played_prior"] = out.groupby([out.athlete_id, out.season_label])["played"].cumsum() - out.played

out = out.join(prev_base, on=["athlete_id", "season_label"])
LG_MIN, LG_PPM, LG_RPM = 16.0, 0.36, 0.145
base_min = out.prev_min.fillna(LG_MIN)
base_ppm = out.prev_ppm.fillna(LG_PPM)
base_rpm = out.prev_rpm.fillna(LG_RPM)
out["exp_min"] = (out.sum_minutes_prior + 4 * base_min) / (out.n_played_prior + 4)
out["ppm"] = (out.sum_pts_prior + 120 * base_ppm) / (out.sum_minutes_prior + 120)
out["rpm"] = (out.sum_reb_prior + 120 * base_rpm) / (out.sum_minutes_prior + 120)
out["dnp_prob"] = (out.dnp_prior + 0.5) / (out.n_prior_rows + 25)

# ---------------------------------------------------------------- team factors
tg = pd.read_parquet(f"{BASE}/cbb-advanced/tables/team_game_factors.parquet")
tg = tg[tg.season_label >= "2020-21"].copy()
tg["poss40"] = tg.poss / (tg.game_minutes / 40.0)
tg["def_ppp"] = tg.opp_pts / tg.opp_poss.replace(0, np.nan)
tg["reb_per_poss"] = (tg.orb + tg.drb + tg.opp_orb + tg.opp_drb) / tg.poss.replace(0, np.nan)
tg = tg.sort_values(["team_id", "game_date", "game_id"]).reset_index(drop=True)

lg = tg.groupby("season_label").agg(lg_poss40=("poss40", "mean"), lg_ppp=("def_ppp", "mean"),
                                    lg_reb=("reb_per_poss", "mean")).reset_index()
lg_prev = {r.season_label: lg.iloc[i - 1] for i, r in lg.iterrows() if i > 0}
team_prev = (tg.groupby(["team_id", "season_label"])
             .agg(p_poss40=("poss40", "mean"), p_ppp=("def_ppp", "mean"), p_reb=("reb_per_poss", "mean"))
             .reset_index())
team_prev["season_label"] = team_prev.season_label.map(lambda s: next((k for k, v in
                                     {x: season_order[i - 1] for i, x in enumerate(sorted(tg.season_label.unique())) if i > 0}.items() if v == s), None))
team_prev = team_prev.dropna(subset=["season_label"]).set_index(["team_id", "season_label"])

gt = tg.groupby(["team_id", "season_label"], sort=False)
tg["n_tprior"] = gt.cumcount()
for col in ["poss40", "def_ppp", "reb_per_poss"]:
    tg[f"sum_{col}_prior"] = tg.groupby([tg.team_id, tg.season_label])[col].cumsum() - tg[col]
tg = tg.join(team_prev, on=["team_id", "season_label"])
lgp = tg.season_label.map(lambda s: lg_prev.get(s))
tg["lg_poss40"] = [x.lg_poss40 if x is not None else np.nan for x in lgp]
tg["lg_ppp"] = [x.lg_ppp if x is not None else np.nan for x in lgp]
tg["lg_reb"] = [x.lg_reb if x is not None else np.nan for x in lgp]
tg["pace_rel"] = ((tg.sum_poss40_prior + 4 * tg.p_poss40.fillna(tg.lg_poss40)) / (tg.n_tprior + 4)) / tg.lg_poss40
tg["defppp_rel"] = ((tg.sum_def_ppp_prior + 4 * tg.p_ppp.fillna(tg.lg_ppp)) / (tg.n_tprior + 4)) / tg.lg_ppp
tg["rebavail_rel"] = ((tg.sum_reb_per_poss_prior + 4 * tg.p_reb.fillna(tg.lg_reb)) / (tg.n_tprior + 4)) / tg.lg_reb

tgk = tg[["game_id", "team_id", "pace_rel", "defppp_rel", "rebavail_rel"]].drop_duplicates(["game_id", "team_id"])

# attach team context to outcome rows (own team + opponent rows of same game)
out = out.merge(tgk.rename(columns={"pace_rel": "t_pace", "defppp_rel": "t_def", "rebavail_rel": "t_reb"}),
                on=["game_id", "team_id"], how="left")
out = out.merge(tgk.rename(columns={"team_id": "opp_id", "pace_rel": "o_pace", "defppp_rel": "o_def",
                                      "rebavail_rel": "o_reb"}),
                on=["game_id", "opp_id"], how="left")
out["game_pace_rel"] = (out.t_pace.fillna(1.0) + out.o_pace.fillna(1.0)) / 2.0
out["mu_pts_A"] = out.exp_min * out.ppm * out.game_pace_rel
out["mu_reb_A"] = out.exp_min * out.rpm * out.game_pace_rel
out["mu_pts_B"] = out.mu_pts_A * out.o_def.fillna(1.0)
out["mu_reb_B"] = out.mu_reb_A * out.o_reb.fillna(1.0)

# dispersion per market on training seasons (played games, method of moments)
def fit_r(df, mu_col, y_col):
    d = df[(df.season_label.isin(TRAIN_SEASONS)) & (df.played) & (df[mu_col] > 0.5)]
    mu, y = d[mu_col].to_numpy(), d[y_col].to_numpy()
    denom = np.sum((y - mu) ** 2 - mu)
    r = np.sum(mu ** 2) / denom if denom > 0 else 5.0
    return float(np.clip(r, 1.0, 200.0))

R_PTS = fit_r(out, "mu_pts_A", "pts")
R_REB = fit_r(out, "mu_reb_A", "reb")
print(f"dispersion: pts r={R_PTS:.2f}  reb r={R_REB:.2f}")

def p_over(mu, r, dnp, line):
    mu = np.asarray(mu, float)
    k = np.floor(np.asarray(line, float))
    sf = stats.nbinom.sf(k, r, r / (r + np.maximum(mu, 1e-9)))
    return (1.0 - dnp) * sf

feat = out.set_index(["athlete_id", "game_id"])[["exp_min", "mu_pts_A", "mu_pts_B", "mu_reb_A", "mu_reb_B", "dnp_prob"]]

# ---------------------------------------------------------------- predictions
def build_preds(market):
    pr = pd.read_parquet(f"{BASE}/cbb-props/cbb_prices_{market}.parquet")
    pr = pr[pr.season_label.isin(season_order[:6])].copy()
    pr = pr.join(feat, on=["athlete_id", "game_id"])
    y_col = "pts" if market == "points" else "reb"
    r = R_PTS if market == "points" else R_REB
    for variant in ["A", "B"]:
        pr[f"p_raw_{variant}"] = p_over(pr[f"mu_{'pts' if market=='points' else 'reb'}_{variant}"], r,
                                        pr.dnp_prob.fillna(0.02), pr.line)
    pr["y"] = np.where(pr.realized > pr.line, 1.0, np.where(pr.realized < pr.line, 0.0, np.nan))
    # main line: rung with most books within (event, player, snapshot)
    idx = pr.sort_values("n_books").groupby(["event_id", "player_id", "snapshot"]).tail(1).index
    pr["is_main"] = pr.index.isin(idx)
    return pr

def platt_fit(p, y):
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))).reshape(-1, 1)
    m = LogisticRegression(C=1e6, solver="lbfgs").fit(z, y)
    return float(m.coef_[0][0]), float(m.intercept_[0])

def platt_apply(p, a, b):
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    return 1.0 / (1.0 + np.exp(-(a * z + b)))

def ll(p, y):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def slope_of(p, y):
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))).reshape(-1, 1)
    m = LogisticRegression(C=1e6, solver="lbfgs").fit(z, y)
    return float(m.coef_[0][0])

def ece(p, y, bins=10):
    q = np.quantile(p, np.linspace(0, 1, bins + 1))
    q[0], q[-1] = -np.inf, np.inf
    idx = np.digitize(p, q[1:-1])
    tot = 0.0
    for b in range(bins):
        m = idx == b
        if m.sum() > 0:
            tot += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(tot)

def cluster_boot(diff, dates, B=400):
    """mean of per-row diff with date-cluster bootstrap SE / LB."""
    df = pd.DataFrame({"d": diff, "dt": dates}).groupby("dt").d.agg(["sum", "size"])
    sums, sizes = df["sum"].to_numpy(), df["size"].to_numpy()
    n = len(df)
    est = sums.sum() / sizes.sum()
    boots = []
    for _ in range(B):
        ix = RNG.integers(0, n, n)
        boots.append(sums[ix].sum() / sizes[ix].sum())
    boots = np.array(boots)
    return float(est), float(boots.std()), float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))

results = {}
for market in ["points", "rebounds"]:
    pr = build_preds(market)
    close = pr[(pr.snapshot == "close") & pr.y.notna() & pr.p_raw_A.notna()].copy()
    open_ = pr[(pr.snapshot == "open") & pr.y.notna() & pr.p_raw_A.notna()].copy()
    # calibration per fold from all prior seasons' close predictions
    for variant in ["A", "B"]:
        close[f"p_cal_{variant}"] = np.nan
        open_[f"p_cal_{variant}"] = np.nan
        for s in TEST_SEASONS:
            cal_src = close[close.season_label < s]
            a, b = platt_fit(cal_src[f"p_raw_{variant}"].to_numpy(), cal_src.y.to_numpy())
            for df_ in (close, open_):
                m = df_.season_label == s
                df_.loc[m, f"p_cal_{variant}"] = platt_apply(df_.loc[m, f"p_raw_{variant}"].to_numpy(), a, b)
    test = close[close.season_label.isin(TEST_SEASONS)].copy()
    test_o = open_[open_.season_label.isin(TEST_SEASONS)].copy()
    # ablation: pooled paired LL on main-line close rows, calibrated
    abl = {}
    for variant in ["A", "B"]:
        d = test[test.is_main]
        abl[variant] = float(ll(d[f"p_cal_{variant}"], d.y).mean())
    winner = "B" if abl["B"] < abl["A"] else "A"
    abl_gain, abl_se, abl_lb, abl_ub = cluster_boot(
        ll(test[test.is_main][f"p_cal_{'A' if winner=='B' else 'B'}"], test[test.is_main].y)
        - ll(test[test.is_main][f"p_cal_{winner}"], test[test.is_main].y),
        test[test.is_main].game_date)
    P = f"p_cal_{winner}"
    mres = {"ablation_LL": abl, "ablation_winner": winner,
            "ablation_paired_gain": abl_gain, "ablation_gain_LB": abl_lb}
    for scope_name, d in [("all_rungs", test), ("main", test[test.is_main]),
                          ("main_k3", test[test.is_main & test.k3])]:
        y, pm, pc = d.y.to_numpy(), d[P].to_numpy(), d.cons_p_over.to_numpy()
        gain, se, lb, ub = cluster_boot(ll(pc, y) - ll(pm, y), d.game_date)
        blends = {}
        for w in [0.15, 0.20, 0.25, 0.30, 0.35, 0.40]:
            pb = w * pm + (1 - w) * pc
            g2, s2, l2, u2 = cluster_boot(ll(pc, y) - ll(pb, y), d.game_date, B=200)
            blends[str(w)] = {"gain": g2, "LB": l2}
        mres[scope_name] = {
            "n": int(len(d)), "model_LL": float(ll(pm, y).mean()), "cons_LL": float(ll(pc, y).mean()),
            "paired_gain": gain, "paired_SE": se, "paired_LB": lb, "paired_UB": ub,
            "ECE": ece(pm, y), "slope": slope_of(pm, y), "cons_slope": slope_of(pc, y),
            "bias_pp": float((pm.mean() - y.mean()) * 100), "blends": blends,
            "per_fold_gain": {s: float((ll(d[d.season_label == s].cons_p_over, d[d.season_label == s].y)
                                         - ll(d[d.season_label == s][P], d[d.season_label == s].y)).mean())
                              for s in TEST_SEASONS if (d.season_label == s).any()}}
    # executable side vs open (main lines), cost = open prob + 0.01
    def executable(d):
        price = d.cons_p_over.to_numpy() + 0.01
        edge = d[P].to_numpy() - price
        fire = (edge >= 0.025) & (d.cons_p_over.to_numpy() >= 0.15) & (d.cons_p_over.to_numpy() <= 0.85) & (price <= 0.97)
        out_d = {"fires": int(fire.sum())}
        if fire.sum() >= 30:
            y = d.y.to_numpy()[fire]
            pr_ = price[fire]
            pnl = np.where(y == 1, (1 - pr_) / pr_, -1.0)
            out_d["ROI"] = float(pnl.mean())
            g_, s_, l_, u_ = cluster_boot(pnl, d.game_date.to_numpy()[fire], B=400)
            out_d["ROI_cluster_mean"] = g_
            out_d["ROI_LB"] = l_
            out_d["ROI_UB"] = u_
            out_d["z"] = float(pnl.mean() / (pnl.std(ddof=1) / np.sqrt(len(pnl)))) if len(pnl) > 2 else None
            f = 0.25 * np.clip((d[P].to_numpy()[fire] - pr_) / (1 - pr_), 0, None)
            out_d["qk_log_growth"] = float(np.mean(y * np.log(1 + f * (1 - pr_) / pr_) + (1 - y) * np.log(1 - f)))
            out_d["mean_open_price"] = float(pr_.mean())
        return out_d
    mres["executable_open_main"] = executable(test_o[test_o.is_main])
    mres["executable_open_all_rungs"] = executable(test_o)
    if market == "rebounds":
        low = test[(test.is_main) & (test.line >= 0.5) & (test.line <= 4.5)]
        y, pm, pc = low.y.to_numpy(), low[P].to_numpy(), low.cons_p_over.to_numpy()
        gain, se, lb, ub = cluster_boot(ll(pc, y) - ll(pm, y), low.game_date)
        mres["low_line_close"] = {"n": int(len(low)), "model_LL": float(ll(pm, y).mean()),
                                  "cons_LL": float(ll(pc, y).mean()), "paired_gain": gain, "paired_LB": lb,
                                  "ECE": ece(pm, y), "slope": slope_of(pm, y),
                                  "bias_pp": float((pm.mean() - y.mean()) * 100)}
        low_o = test_o[(test_o.is_main) & (test_o.line >= 0.5) & (test_o.line <= 4.5)]
        mres["low_line_executable_open"] = executable(low_o)
        mres["low_line_share_of_main_folds"] = float(len(low) / max(len(test[test.is_main]), 1))
    if market == "points":
        low = test[(test.is_main) & (test.line >= 0.5) & (test.line <= 4.5)]
        mres["low_line_points_main_rows_folds"] = int(len(low))
    mres["push_rows_dropped_close"] = int((pr[(pr.snapshot == "close")].y.isna() & pr[(pr.snapshot == "close")].realized.notna()).sum())
    results[market] = mres
    for variant in ["A", "B"]:
        pr[f"p_cal_{variant}"] = np.nan
        pr.loc[close.index, f"p_cal_{variant}"] = close[f"p_cal_{variant}"]
        pr.loc[open_.index, f"p_cal_{variant}"] = open_[f"p_cal_{variant}"]
    pr.to_parquet(f"{BASE}/cbb-props-model/outputs/preds_{market}.parquet")
    print(market, json.dumps({k: v for k, v in mres.items() if k in
          ("ablation_winner", "ablation_paired_gain", "ablation_gain_LB")}, indent=1))

with open(f"{BASE}/cbb-props-model/outputs/metrics.json", "w") as f:
    json.dump({"dispersion": {"points_r": R_PTS, "rebounds_r": R_REB}, "markets": results}, f, indent=1)
print("DONE")
