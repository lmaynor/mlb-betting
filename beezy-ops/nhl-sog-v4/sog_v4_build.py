"""MOD-NHL-SOG-v4 — role-drift iteration on v2, strict out-of-time.

Base: v2's architecture and population, replicated exactly (config A0 must
reproduce v2's published outside grades before any ablation is read).

One controlled change family, ablated in a pre-registered order:
  A0  v2 as published (control).
  A1  A0 + two role-trend features in the stage-2 correction:
      toi_trend (fast/slow trailing TOI ratio - 1) and att_trend
      (halflife-8 vs halflife-20 shrunk attempt-rate ratio - 1).
  A2  A1 + stage-1 attempt/on-net rates use a minutes-scaled window:
      blend of halflife-8 and halflife-20 shrunk rates, weight on the
      fast window = clip(1 - E[TOI]/position-prior TOI, 0, 1), so
      low-minute players adapt faster and full-minute players keep v2.
  A3  A2 + trend-scaled shrinkage: prior mass K_ATT / K_ONNET scaled by
      (1 - 0.5 * clip(toi_trend, 0, 1)), so players whose ice time is
      rising get up to half the prior pull and their own recent rates
      dominate sooner.

All new aggregates are strictly-prior-game exponentials, same <s
discipline as v2. Priors and constants fit on 2023-24 only. Shot type
is never a feature. Strength TOI (v3's bank) is used ONLY for the
trailing PP-share diagnosis slice, never as a model input.
"""
import json
import numpy as np
import pandas as pd
from scipy import stats, optimize, signal

ROOT = "/home/hatch/workspace/beezy"
NHL = f"{ROOT}/res07-work/data/nhlroot/NHL"
OUT = f"{ROOT}/nhl-sog-v4/outputs"
V2GRADED = f"{ROOT}/nhl-wave3/outputs/sog_outside_graded.parquet"

# ---------------------------------------------------------------- data
# (identical to v2's sog_build.py data section)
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

pa = shots.groupby(["game_id", "shooter_id"]).agg(att=("is_att", "sum"),
                                                  onnet=("on_net", "sum")).reset_index()
pa = pa.rename(columns={"shooter_id": "player_id"})
box = box.merge(pa, on=["game_id", "player_id"], how="left")
box["att"] = box.att.fillna(0.0)
box["onnet"] = box.onnet.fillna(0.0)

tsa = box.groupby(["game_id", "opp_id"]).sog.sum().rename("sog_against").reset_index()
tsa = tsa.rename(columns={"opp_id": "team_id"})
team_games = box[["game_id", "date", "team_id"]].drop_duplicates().merge(
    tsa, on=["game_id", "team_id"]).sort_values(["team_id", "date", "game_id"]).reset_index(drop=True)

# strength TOI (v3 bank) merged for the PP-share diagnosis slice only
st = pd.read_parquet(f"{ROOT}/nhl-sog-v3/outputs/strength_toi_game.parquet")
st["tot_s"] = st.toi_ev_s + st.toi_pp_s + st.toi_pk_s + st.toi_oth_s
box = box.merge(st[["game_id", "player_id", "toi_pp_s", "tot_s"]],
                on=["game_id", "player_id"], how="left")
strength_coverage = float(box.toi_pp_s.notna().mean())
box["pp_s"] = box.toi_pp_s.fillna(0.0)
box["tot_s"] = box.tot_s.fillna(0.0)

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
# v4 additions: halflife-8 rate windows, halflife-20 TOI seconds, PP-share trail
box["att8"] = box.att; box["onnet8"] = box.onnet; box["toi60_8"] = box.toi60
box["toi_sec20"] = box.toi_sec
box = add_ew(box, "player_id", {"att8": 8, "onnet8": 8, "toi60_8": 8,
                                "toi_sec20": 20, "pp_s": 20, "tot_s": 20})
box = box.drop(columns=["att8", "onnet8", "toi60_8", "toi_sec20"])
box["ew_gp"] = box.groupby("player_id").cumcount().astype(float)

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

K_ATT = 5.0      # prior hours of TOI for attempt rate (300 min)
K_ONNET = 150.0  # prior attempts for on-net share
K_TOI = 3.0      # prior effective games for TOI expectation
K_OPP = 10.0     # prior effective games for opponent suppression

prior_att60 = box.pos_group.map(lambda p: priors[p]["att60"]).values
prior_onnet = box.pos_group.map(lambda p: priors[p]["onnet"]).values
prior_toi = box.pos_group.map(lambda p: priors[p]["toi"]).values

def shrunk_rate(ew_num, ew_den, k, prior):
    return (ew_num + k * prior) / (ew_den + k)

# v2 rates (halflife 20)
box["att60_20"] = shrunk_rate(box.ew_att.values, box.ew_toi60.values, K_ATT, prior_att60)
box["onnet_20"] = shrunk_rate(box.ew_onnet.values, box.ew_att.values, K_ONNET, prior_onnet)
# halflife-8 rates, same shrinkage
box["att60_8"] = shrunk_rate(box.ew_att8.values, box.ew_toi60_8.values, K_ATT, prior_att60)
box["onnet_8"] = shrunk_rate(box.ew_onnet8.values, box.ew_att8.values, K_ONNET, prior_onnet)

# TOI expectation: v2's, unchanged in every config
box["toi_ew_mean"] = np.where(box.mass6 > 0, box.ew_toi_sec / np.maximum(box.mass6, 1e-9), np.nan)
box["toi_hat"] = np.where(
    box.mass6 > 0,
    (box.mass6 * box.toi_ew_mean + K_TOI * prior_toi) / (box.mass6 + K_TOI),
    prior_toi)
box["toi_mean20"] = np.where(box.mass20 > 0, box.ew_toi_sec20 / np.maximum(box.mass20, 1e-9), np.nan)

# role-trend features (strictly prior aggregates only)
toi_ratio = np.where(box.mass20 > 0, box.toi_ew_mean / np.maximum(box.toi_mean20, 1e-9), 1.0)
box["toi_trend_raw"] = toi_ratio - 1.0
box["toi_trend"] = np.clip(box.toi_trend_raw.values, -0.6, 1.0)
att_ratio = np.where(box.att60_20 > 0, box.att60_8 / np.maximum(box.att60_20, 1e-9), 1.0)
box["att_trend"] = np.clip(att_ratio - 1.0, -0.75, 2.0)

# minutes-scaled fast-window weight (A2/A3)
box["w_fast"] = np.clip(1.0 - box.toi_hat.values / prior_toi, 0.0, 1.0)

# opponent factor: v2's, unchanged
box["opp_sa_rate"] = (box.opp_ew_sa + K_OPP * league_sa_pg) / (box.opp_mass20 + K_OPP)
box["opp_factor"] = box.opp_sa_rate / league_sa_pg

# trailing PP share (diagnosis slice only)
box["pp_share_trail"] = np.where(box.ew_tot_s > 0,
                                 box.ew_pp_s / np.maximum(box.ew_tot_s, 1e-9), 0.0)

box["toi_min_base"] = box.toi_hat / 60.0
box["posD"] = (box.pos_group == "D").astype(float)
box["log_gp"] = np.log1p(np.minimum(box.ew_gp, 82))

# ------------------------------------------------------- stage-2 machinery (v2's)
def fit_corr(trn, feats):
    X = trn[feats].values.astype(float)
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
    return {"beta": r.x, "ctr": ctr, "scl": scl, "feats": feats}

def apply_corr(model, df):
    X = df[model["feats"]].values.astype(float)
    Z = (X - model["ctr"]) / model["scl"]
    eta = model["beta"][0] + Z @ model["beta"][1:]
    return df.mu_raw.values * np.exp(np.clip(eta, -1.5, 1.5))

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

def ll_rows(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def day_bootstrap_gain(gain_rows, days, seed, B=2000):
    """Day-clustered bootstrap of a per-row gain (mean), v2's pattern."""
    rng = np.random.default_rng(seed)
    gs = pd.Series(gain_rows).groupby(days)
    dg, dn = gs.sum().values, gs.size().values
    boots = np.array([dg[idx].sum() / dn[idx].sum()
                      for idx in (rng.integers(0, len(dg), len(dg)) for _ in range(B))])
    return {"mean": float(np.mean(gain_rows)), "lb95": float(np.quantile(boots, 0.025)),
            "ub95": float(np.quantile(boots, 0.975))}

BASE_FEATS = ["log_mu", "toi_min", "att60", "onnet_sh", "opp_factor", "is_home", "posD", "log_gp"]
TREND_FEATS = BASE_FEATS + ["toi_trend", "att_trend"]

def slices(m):
    """Diagnosis slices on a graded outside frame (bias in pp)."""
    out = {}
    def bias(mask):
        d = m[mask]
        return {"n": int(len(d)),
                "bias_pp": float((d.p_model.mean() - d.y_over.mean()) * 100) if len(d) else None}
    for ln in (1.5, 2.5, 3.5, 4.5):
        out[f"line_{ln}"] = bias(m.line == ln)
    for pg, lab in ((0.0, "F"), (1.0, "D")):
        sel = m.posD == pg
        out[f"pos_{lab}"] = bias(sel)
        out[f"pos_{lab}_line15"] = bias(sel & (m.line == 1.5))
    med = m.mu.median()
    out["mu_below_median"] = bias(m.mu <= med)
    out["mu_above_median"] = bias(m.mu > med)
    for mon, d in m.groupby(m.date.dt.month):
        out[f"month_{int(mon)}"] = {"n": int(len(d)),
                                    "bias_pp": float((d.p_model.mean() - d.y_over.mean()) * 100)}
    q1, q2 = m.pp_share_trail.quantile([1 / 3, 2 / 3])
    out["pp_share_low_third"] = bias(m.pp_share_trail <= q1)
    out["pp_share_mid_third"] = bias((m.pp_share_trail > q1) & (m.pp_share_trail <= q2))
    out["pp_share_high_third"] = bias(m.pp_share_trail > q2)
    return out

# ------------------------------------------------------- outside source rows
sr = pd.read_parquet(f"{ROOT}/res07-work/out/sog_rows.parquet")
sr["date"] = pd.to_datetime(sr.date)
players = pd.read_csv(f"{NHL}/players_master.csv", usecols=["player_id", "name_norm"])
name2id = dict(zip(players.name_norm, players.player_id))
sr["player_id"] = sr.key.map(name2id)

v2g = pd.read_parquet(V2GRADED)[["date", "player_id", "line", "p_model"]].rename(
    columns={"p_model": "p_v2ours"})
v2g["date"] = pd.to_datetime(v2g.date)

# ------------------------------------------------------- config runner
def run_config(name, att60, onnet, feats):
    box["att60"] = att60
    box["onnet_sh"] = onnet
    box["mu_raw"] = box.toi_hat / 3600.0 * box.att60 * box.onnet_sh * box.opp_factor
    box["log_mu"] = np.log(np.maximum(box.mu_raw, 1e-3))
    box["toi_min"] = box.toi_min_base
    res = {"feats": feats}
    # count folds
    folds = {}
    for season, train_seasons in ((2024, (2023,)), (2025, (2023, 2024))):
        trn = box[box.season_year.isin(train_seasons)]
        tst = box[(box.season_year == season) & (box.ew_gp >= 1)]
        cm = fit_corr(trn, feats)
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
            "kappa_pearson": float(np.mean((y - mu) ** 2 / var_model))}
    res["count_folds"] = folds
    # outside fit on everything before 2025-10-01
    pre = box[box.date < "2025-10-01"]
    cm_out = fit_corr(pre, feats)
    pre_mu = apply_corr(cm_out, pre)
    level_out = float(pre.sog.sum() / pre_mu.sum())
    alpha_out = nb_alpha_mle(pre_mu * level_out, pre.sog.values)
    res["outside_fit"] = {"level_corr": level_out, "alpha": alpha_out, "n_fit": int(len(pre))}
    res["corr_beta_outside"] = {f: float(b) for f, b in zip(["intercept"] + feats, cm_out["beta"])}
    # stage-1-only read on the outside population (for the ledger's before numbers)
    feat_cols = ["date", "player_id", "mu_raw", "ew_gp", "pp_share_trail"] + feats
    feat = box[feat_cols].drop_duplicates(["date", "player_id"])
    m = sr.merge(feat, on=["date", "player_id"], how="inner")
    m = m[m.ew_gp >= 1].copy()
    m["mu"] = apply_corr(cm_out, m) * level_out
    m["p_model"] = [nb_p_over(mu, alpha_out, ln) for mu, ln in zip(m.mu, m.line)]
    m["y_over"] = (m.shots > m.line).astype(int)
    assert (m.date >= pd.Timestamp("2025-10-01")).all()
    if name == "A0":
        sample = m.head(200)
        for r in sample.itertuples(index=False):
            n_prior = int((box[(box.player_id == r.player_id) & (box.date < r.date)]).shape[0])
            assert n_prior == int(r.ew_gp), "leak"
        res["leak_assert_sample"] = "PASS (200 rows)"
    p1 = [nb_p_over(mu, alpha_out, ln) for mu, ln in zip(m.mu_raw, m.line)]
    res["stage1_only"] = calib_stats(p1, m.y_over)
    res["outside"] = {"n": int(len(m)),
                      "model": calib_stats(m.p_model, m.y_over),
                      "consensus": calib_stats(m.cons_fair, m.y_over),
                      "public_v2": calib_stats(m.p_v2, m.y_over)}
    # blend grid vs consensus (v2's exact bootstrap pattern)
    rng = np.random.default_rng(20261202)
    days = m.date.dt.strftime("%Y-%m-%d").values
    ll_c = ll_rows(m.cons_fair.values, m.y_over.values)
    blend = {}
    for w in (0.15, 0.20, 0.25, 0.30, 0.33, 0.35, 0.40):
        pb = w * m.p_model.values + (1 - w) * m.cons_fair.values
        gain = ll_c - ll_rows(pb, m.y_over.values)
        dg = pd.Series(gain).groupby(days).sum().values
        dn = pd.Series(gain).groupby(days).size().values
        boots = np.array([dg[idx].sum() / dn[idx].sum()
                          for idx in (rng.integers(0, len(dg), len(dg)) for _ in range(2000))])
        blend[str(w)] = {"mean_gain": float(gain.mean()),
                         "lb95": float(np.quantile(boots, 0.025)),
                         "ub95": float(np.quantile(boots, 0.975))}
    res["blend_vs_consensus"] = blend
    # paired vs consensus and vs our v2, identical rows
    ll_m = ll_rows(m.p_model.values, m.y_over.values)
    gain_c = ll_c - ll_m
    res["paired_vs_consensus"] = {"gain": float(gain_c.mean()),
                                  "se": float(gain_c.std(ddof=1) / np.sqrt(len(gain_c)))}
    mm = m.merge(v2g, on=["date", "player_id", "line"], how="inner")
    assert len(mm) == len(m), f"paired join lost rows: {len(mm)} vs {len(m)}"
    gain_v2 = ll_rows(mm.p_v2ours.values, mm.y_over.values) - ll_rows(mm.p_model.values, mm.y_over.values)
    boot = day_bootstrap_gain(gain_v2, mm.date.dt.strftime("%Y-%m-%d").values, 20261203)
    res["paired_vs_v2"] = {"n": int(len(mm)), "gain": float(gain_v2.mean()),
                           "se": float(gain_v2.std(ddof=1) / np.sqrt(len(gain_v2))),
                           "dayboot_lb95": boot["lb95"], "dayboot_ub95": boot["ub95"]}
    res["slices"] = slices(m)
    m.to_parquet(f"{OUT}/sog_outside_graded_{name}.parquet", index=False)
    print(f"== {name}: LL {res['outside']['model']['ll']:.4f} bias {res['outside']['model']['bias_pp']:+.2f}pp "
          f"ECE {res['outside']['model']['ece']:.4f} slope {res['outside']['model']['slope']:.3f} "
          f"paired_vs_v2 {res['paired_vs_v2']['gain']:+.5f} (se {res['paired_vs_v2']['se']:.5f})", flush=True)
    return res

results = {"priors": priors, "league_sa_pg": league_sa_pg,
           "strength_toi_coverage": strength_coverage, "configs": {}}

# A0: v2 control
results["configs"]["A0"] = run_config("A0", box.att60_20.values, box.onnet_20.values, BASE_FEATS)
# A1: + trend features in stage 2
results["configs"]["A1"] = run_config("A1", box.att60_20.values, box.onnet_20.values, TREND_FEATS)
# A2: + minutes-scaled window blend in stage 1
att60_a2 = (1 - box.w_fast) * box.att60_20 + box.w_fast * box.att60_8
onnet_a2 = (1 - box.w_fast) * box.onnet_20 + box.w_fast * box.onnet_8
results["configs"]["A2"] = run_config("A2", att60_a2.values, onnet_a2.values, TREND_FEATS)
# A3: + trend-scaled shrinkage in both windows, then the A2 blend
trend_pos = np.clip(box.toi_trend_raw.values, 0.0, 1.0)
k_att_row = K_ATT * (1 - 0.5 * trend_pos)
k_onn_row = K_ONNET * (1 - 0.5 * trend_pos)
att60_20_a3 = shrunk_rate(box.ew_att.values, box.ew_toi60.values, k_att_row, prior_att60)
att60_8_a3 = shrunk_rate(box.ew_att8.values, box.ew_toi60_8.values, k_att_row, prior_att60)
onnet_20_a3 = shrunk_rate(box.ew_onnet.values, box.ew_att.values, k_onn_row, prior_onnet)
onnet_8_a3 = shrunk_rate(box.ew_onnet8.values, box.ew_att8.values, k_onn_row, prior_onnet)
att60_a3 = (1 - box.w_fast) * att60_20_a3 + box.w_fast * att60_8_a3
onnet_a3 = (1 - box.w_fast) * onnet_20_a3 + box.w_fast * onnet_8_a3
results["configs"]["A3"] = run_config("A3", att60_a3.values, onnet_a3.values, TREND_FEATS)

with open(f"{OUT}/sog_metrics.json", "w") as f:
    json.dump(results, f, indent=1, default=str)
print("DONE")
