"""MOD-NHL-SOG-v2 — bottom-up skater shots-on-goal, strict out-of-time.

Structure (priors-style, no market input anywhere):
  mu = E[TOI]/60min * att_rate60 * on_net_share * opp_suppression_factor
with every rate an exponentially-decayed, shrunk trailing aggregate over
STRICTLY PRIOR games (a player plays at most one game per date, so game
order == date order; the <s check below verifies prior-date counts on a
sample). p(over line) from NegBin(mu, alpha); alpha and the level
correction are fit per training window only.

Position priors and shrinkage constants are fit on 2023-24 ONLY and held
fixed for the 2024-25 / 2025-26 grading folds. Shot TYPE is never a
feature (tip-in era relabeling therefore cannot enter the model); the era
check below reports attempt/SOG volume stability across the boundary.
"""
import json
import numpy as np
import pandas as pd
from scipy import stats, optimize, signal

ROOT = "/home/hatch/workspace/beezy"
NHL = f"{ROOT}/res07-work/data/nhlroot/NHL"
OUT = f"{ROOT}/nhl-wave3/outputs"

# ---------------------------------------------------------------- data
box = pd.read_csv(f"{NHL}/skater_boxscores_master.csv",
                  usecols=["game_id", "season_year", "game_type", "date", "team_id",
                           "team_abbr", "is_home", "player_id", "position", "toi_sec",
                           "played", "goals", "sog"])
box = box[(box.game_type == 2) & (box.played == True) & (box.position != "G")].copy()
box["date"] = pd.to_datetime(box.date)
box = box[box.season_year >= 2023]

games = pd.read_csv(f"{NHL}/games_master.csv",
                    usecols=["game_id", "season_year", "date", "away_id", "home_id"])
games["date"] = pd.to_datetime(games.date)
opp_map = {}
for r in games.itertuples(index=False):
    opp_map[(r.game_id, r.away_id)] = r.home_id
    opp_map[(r.game_id, r.home_id)] = r.away_id
box["opp_id"] = [opp_map.get((g, t)) for g, t in zip(box.game_id, box.team_id)]
box = box.dropna(subset=["opp_id"])
box["opp_id"] = box.opp_id.astype(int)

shots = []
for yr in (2023, 2024, 2025, 2026):
    s = pd.read_csv(f"{NHL}/shots/shots_{yr}.csv",
                    usecols=["game_id", "event", "team_id", "shooter_id", "shot_type"])
    shots.append(s)
shots = pd.concat(shots, ignore_index=True)
season_map = dict(zip(games.game_id, games.season_year))
shots["season"] = shots.game_id.map(season_map)
shots["on_net"] = shots.event.isin(["sog", "goal"]).astype(int)
shots["is_att"] = 1

# era / volume table
unblocked = shots[shots.event.isin(["goal", "sog", "miss"])]
era = unblocked.groupby("season").agg(
    unblocked=("is_att", "sum"),
    tip_share=("shot_type", lambda s: (s == "tip-in").mean()))
vol = shots.groupby("season").agg(att=("is_att", "sum"))
vol["games"] = games.groupby("season_year").game_id.nunique()
vol["att_per_game"] = vol.att / vol.games
sog_pg = box.groupby("season_year").apply(
    lambda d: d.groupby(["game_id", "team_id"]).sog.sum().mean(), include_groups=False)
era_out = {int(k): {"unblocked": int(v.unblocked), "tip_share_pct": round(float(v.tip_share) * 100, 2)}
           for k, v in era.iterrows()}
vol_out = {int(k): {"att_per_game": float(v.att_per_game),
                    "sog_per_team_game": float(sog_pg.loc[k])} for k, v in vol.iterrows()}

# per player-game attempts / on-net from the extract
pa = shots.groupby(["game_id", "shooter_id"]).agg(att=("is_att", "sum"),
                                                  onnet=("on_net", "sum")).reset_index()
pa = pa.rename(columns={"shooter_id": "player_id"})
box = box.merge(pa, on=["game_id", "player_id"], how="left")
box["att"] = box.att.fillna(0.0)
box["onnet"] = box.onnet.fillna(0.0)

# team SOG-against per game (opponent suppression target)
tsa = box.groupby(["game_id", "opp_id"]).sog.sum().rename("sog_against").reset_index()
tsa = tsa.rename(columns={"opp_id": "team_id"})
team_games = box[["game_id", "date", "team_id"]].drop_duplicates().merge(
    tsa, on=["game_id", "team_id"]).sort_values(["team_id", "date", "game_id"]).reset_index(drop=True)

# ------------------------------------------------------- decayed trailing sums
def ew_prior(x, halflife):
    """EW sum over strictly prior rows: S_i = sum_{j<i} lam^(i-1-j) x_j."""
    lam = 0.5 ** (1.0 / halflife)
    s = signal.lfilter([1.0], [1.0, -lam], x)
    return np.concatenate([[0.0], s[:-1]])

def add_ew(df, group, cols_halflives):
    df = df.copy()
    for col, hl in cols_halflives.items():
        df[f"ew_{col}"] = df.groupby(group)[col].transform(lambda s: ew_prior(s.values, hl))
    return df

box = box.sort_values(["player_id", "date", "game_id"]).reset_index(drop=True)
box["toi60"] = box.toi_sec / 3600.0
box = add_ew(box, "player_id", {"att": 20, "onnet": 20, "toi60": 20, "toi_sec": 6})
box["ew_gp"] = box.groupby("player_id").cumcount().astype(float)  # prior games count
# effective prior mass for halflife h at row i: sum lam^k ~ (1-lam^i)/(1-lam); use cap
def eff_mass(n, halflife):
    lam = 0.5 ** (1.0 / halflife)
    return (1 - lam ** np.maximum(n, 0)) / (1 - lam)
box["mass20"] = eff_mass(box.ew_gp.values, 20)
box["mass6"] = eff_mass(box.ew_gp.values, 6)

team_games = add_ew(team_games, "team_id", {"sog_against": 20})
team_games["tg_gp"] = team_games.groupby("team_id").cumcount().astype(float)
team_games["mass20"] = eff_mass(team_games.tg_gp.values, 20)
opp_feat = team_games[["game_id", "team_id", "ew_sog_against", "mass20"]].rename(
    columns={"team_id": "opp_id", "ew_sog_against": "opp_ew_sa", "mass20": "opp_mass20"})
box = box.merge(opp_feat, on=["game_id", "opp_id"], how="left")

# ------------------------------------------------------- priors (2023-24 only)
pos_of = box.groupby("player_id").position.agg(lambda s: s.mode().iloc[0])
box["pos_group"] = np.where(pos_of[box.player_id].values == "D", "D", "F")
tr = box[box.season_year == 2023]
tr_pg = tr.pos_group
priors = {}
for pg in ("F", "D"):
    d = tr[tr_pg == pg]
    priors[pg] = {"att60": float(d.att.sum() / d.toi60.sum()),
                  "onnet": float(d.onnet.sum() / max(d.att.sum(), 1)),
                  "toi": float(d.toi_sec.mean())}
league_sa_pg = float(team_games[team_games.game_id.isin(set(tr.game_id))].sog_against.mean())

K_ATT = 5.0     # prior hours of TOI for attempt rate (300 min, public-model convention)
K_ONNET = 150.0  # prior attempts for on-net share
K_TOI = 3.0     # prior effective games for TOI expectation
K_OPP = 10.0    # prior effective games for opponent suppression

box["att60"] = (box.ew_att + K_ATT * box.pos_group.map(lambda p: priors[p]["att60"])) / \
               (box.ew_toi60 + K_ATT)
box["onnet_sh"] = (box.ew_onnet + K_ONNET * box.pos_group.map(lambda p: priors[p]["onnet"])) / \
                  (box.ew_att + K_ONNET)
# TOI expectation: EW mean (hl 6) blended with shrunk position prior
box["toi_ew_mean"] = np.where(box.mass6 > 0, box.ew_toi_sec / np.maximum(box.mass6, 1e-9), np.nan)
box["toi_hat"] = np.where(
    box.mass6 > 0,
    (box.mass6 * box.toi_ew_mean + K_TOI * box.pos_group.map(lambda p: priors[p]["toi"])) /
    (box.mass6 + K_TOI),
    box.pos_group.map(lambda p: priors[p]["toi"]))
box["opp_sa_rate"] = (box.opp_ew_sa + K_OPP * league_sa_pg) / (box.opp_mass20 + K_OPP)
box["opp_factor"] = box.opp_sa_rate / league_sa_pg
box["mu_raw"] = box.toi_hat / 3600.0 * box.att60 * box.onnet_sh * box.opp_factor


# ------------------------------------------------------- stage-2 ratio correction
# Poisson GLM on log-ratio with offset log(mu_raw); fit per training window
# only (mirrors the verified public model's stage 2; no market input).
CORR_FEATS = ["log_mu", "toi_min", "att60", "onnet_sh", "opp_factor", "is_home", "posD", "log_gp"]
box["log_mu"] = np.log(np.maximum(box.mu_raw, 1e-3))
box["toi_min"] = box.toi_hat / 60.0
box["posD"] = (box.pos_group == "D").astype(float)
box["log_gp"] = np.log1p(np.minimum(box.ew_gp, 82))

def fit_corr(trn):
    X = trn[CORR_FEATS].values.astype(float)
    mu0 = np.maximum(trn.mu_raw.values, 1e-3)
    y = trn.sog.values.astype(float)
    ctr, scl = X.mean(0), X.std(0) + 1e-9
    Z = (X - ctr) / scl
    def nll(beta):
        eta = np.log(mu0) + beta[0] + Z @ beta[1:]
        eta = np.clip(eta, -8, 8)
        lam = np.exp(eta)
        return float(np.sum(lam - y * eta) + 1e-3 * np.sum(beta[1:] ** 2))
    r = optimize.minimize(nll, np.zeros(Z.shape[1] + 1), method="L-BFGS-B")
    return {"beta": r.x, "ctr": ctr, "scl": scl}

def apply_corr(model, df):
    X = df[CORR_FEATS].values.astype(float)
    Z = (X - model["ctr"]) / model["scl"]
    eta = model["beta"][0] + Z @ model["beta"][1:]
    return df.mu_raw.values * np.exp(np.clip(eta, -1.5, 1.5))

# ------------------------------------------------------- NegBin helpers
def nb_alpha_mle(mu, y):
    mu = np.asarray(mu, float); y = np.asarray(y, float)
    def nll(loga):
        a = np.exp(loga); r = 1.0 / a
        return -np.sum(stats.nbinom.logpmf(y, r, r / (r + mu)))
    res = optimize.minimize_scalar(nll, bounds=(-6, 1), method="bounded")
    return float(np.exp(res.x))

def nb_p_over(mu, alpha, line):
    r = 1.0 / alpha
    return 1.0 - stats.nbinom.cdf(int(np.floor(line)), r, r / (r + mu))

def nb_logscore(mu, alpha, y):
    r = 1.0 / alpha
    return -stats.nbinom.logpmf(y, r, r / (r + mu))

def calib_stats(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); y = np.asarray(y, float)
    ll = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
    bins = np.quantile(p, np.linspace(0, 1, 11)); bins[0], bins[-1] = -np.inf, np.inf
    idx = np.digitize(p, bins[1:-1])
    ece = 0.0
    for b in range(10):
        m = idx == b
        if m.sum() > 0:
            ece += m.mean() * abs(p[m].mean() - y[m].mean())
    logit = np.log(p / (1 - p))
    def nll(ab):
        a, b = ab; z = np.clip(a + b * logit, -30, 30)
        return -np.sum(y * z - np.logaddexp(0, z))
    r = optimize.minimize(nll, x0=[0.0, 1.0], method="Nelder-Mead")
    return {"ll": float(ll), "ece": float(ece), "slope": float(r.x[1]),
            "intercept": float(r.x[0]), "bias_pp": float((p.mean() - y.mean()) * 100)}

results = {"era_tip_share": era_out, "era_volume": vol_out, "priors": priors,
           "league_sa_pg": league_sa_pg}

# ------------------------------------------------------- count folds
folds = {}
for season, train_seasons in ((2024, (2023,)), (2025, (2023, 2024))):
    trn = box[box.season_year.isin(train_seasons)]
    tst = box[(box.season_year == season) & (box.ew_gp >= 1)]
    cm = fit_corr(trn)
    trn_mu = apply_corr(cm, trn)
    level = float(trn.sog.sum() / trn_mu.sum())
    alpha = nb_alpha_mle(trn_mu * level, trn.sog.values)
    mu = apply_corr(cm, tst) * level
    y = tst.sog.values.astype(float)
    var_model = mu + alpha * mu ** 2
    folds[str(season)] = {
        "n": int(len(tst)), "level_corr": level, "alpha": alpha,
        "nb_logscore": float(np.mean(nb_logscore(mu, alpha, y))),
        "bias_count": float(np.mean(mu - y)),
        "kappa_pearson": float(np.mean((y - mu) ** 2 / var_model)),
        "mean_mu": float(np.mean(mu)), "mean_y": float(np.mean(y))}
    tst_out = tst[["game_id", "date", "player_id", "team_id", "opp_id", "sog", "mu_raw"]].copy()
    tst_out["mu_corr_raw"] = apply_corr(cm, tst)
    tst_out["mu"] = mu
    tst_out.to_parquet(f"{OUT}/sog_count_fold_{season}.parquet", index=False)
results["count_folds"] = folds

# alpha + level for the outside set: fit on everything before 2025-10-01
pre = box[box.date < "2025-10-01"]
cm_out = fit_corr(pre)
pre_mu = apply_corr(cm_out, pre)
level_out = float(pre.sog.sum() / pre_mu.sum())
alpha_out = nb_alpha_mle(pre_mu * level_out, pre.sog.values)
results["outside_fit"] = {"level_corr": level_out, "alpha": alpha_out,
                          "n_fit": int(len(pre)), "fit_before": "2025-10-01"}

# ------------------------------------------------------- outside set (BP consensus, 2025-26)
sr = pd.read_parquet(f"{ROOT}/res07-work/out/sog_rows.parquet")
sr["date"] = pd.to_datetime(sr.date)
players = pd.read_csv(f"{NHL}/players_master.csv", usecols=["player_id", "name_norm"])
name2id = dict(zip(players.name_norm, players.player_id))
sr["player_id"] = sr.key.map(name2id)
n_unmapped = int(sr.player_id.isna().sum())
feat = box[["date", "player_id", "mu_raw", "ew_gp"] + CORR_FEATS].drop_duplicates(["date", "player_id"])
m = sr.merge(feat, on=["date", "player_id"], how="inner")
m = m[m.ew_gp >= 1]
m["mu"] = apply_corr(cm_out, m) * level_out
m["p_model"] = [nb_p_over(mu, alpha_out, ln) for mu, ln in zip(m.mu, m.line)]
m["y_over"] = (m.shots > m.line).astype(int)
assert (m.date >= pd.Timestamp("2025-10-01")).all()
sample = m.head(200)
for r in sample.itertuples(index=False):
    n_prior = int((box[(box.player_id == r.player_id) & (box.date < r.date)]).shape[0])
    assert n_prior == int(r.ew_gp), "leak"
results["leak_assert_sample"] = "PASS (200 rows)"

results["outside"] = {"n": int(len(m)), "n_unmapped_names": n_unmapped,
                      "model": calib_stats(m.p_model, m.y_over),
                      "consensus": calib_stats(m.cons_fair, m.y_over),
                      "public_v2": calib_stats(m.p_v2, m.y_over)}

rng = np.random.default_rng(20261202)
days = m.date.dt.strftime("%Y-%m-%d").values
def ll_of(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))
ll_c = ll_of(m.cons_fair.values, m.y_over.values)
blend = {}
for w in (0.15, 0.20, 0.25, 0.30, 0.33, 0.35, 0.40):
    pb = w * m.p_model.values + (1 - w) * m.cons_fair.values
    gain = ll_c - ll_of(pb, m.y_over.values)
    day_gain = pd.Series(gain).groupby(days).sum()
    day_n = pd.Series(gain).groupby(days).size()
    dg, dn = day_gain.values, day_n.values
    boots = np.array([dg[idx].sum() / dn[idx].sum()
                      for idx in (rng.integers(0, len(dg), len(dg)) for _ in range(2000))])
    blend[str(w)] = {"mean_gain": float(gain.mean()),
                     "lb95": float(np.quantile(boots, 0.025)),
                     "ub95": float(np.quantile(boots, 0.975))}
results["blend_vs_consensus"] = blend
m.to_parquet(f"{OUT}/sog_outside_graded.parquet", index=False)

with open(f"{OUT}/sog_metrics.json", "w") as f:
    json.dump(results, f, indent=1, default=str)
print(json.dumps(results, indent=1, default=str))
