"""MOD-NHL-BLK-v2 (MOD-30): NHL skater blocked shots, intercept-transfer refit.

Design: RUL-20261201-B Market 12. Bottom-up count model:
  mu = rate60_used * E[TOI]/60 * PK-share factor * opp-context factor (ablation)
  rate60: player EB-shrunken blocks/60 (600 prior minutes at the trailing
  position rate), spread-shrunk toward the position prior by s.
  PK factor: prior-SEASON PK TOI share (BNK-18 player_strength_toi) with a
  fitted PK-vs-EV rate multiplier m, normalized by the position mean share.
  Distribution: Negative Binomial, alpha measured on the fit window;
  probabilities integrate the NB survival over a 7-point Gauss-Hermite
  quadrature on expected TOI (TOI quadrature x NB, per the ruling).
Calibration: v1's out-of-fold Beta (logit-linear) per line is REMOVED
(RUL-20261203 section 1.4). The only post-hoc transform is one bounded
temperature per variant (gamma in [0.85, 1.15], logit intercept locked at
0.0), fit on that variant's out-of-fold raw probabilities from 5 date folds
of the fit window with (s, alpha, m, gamma) refit per fold. The v1-style
Betas are fit as a diagnostic record only and never applied. Two causal
environment normalizers sit inside the generative rate, computed strictly
before game date: a rolling 30-day league blocked-shot rate ratio
(recent / fit-window train rate) and an arena (home-team) scorekeeper
offset shrunk toward 1.0 with k = 30 home games.
Fit window: games before 2025-10-01. Holdout: on/after 2025-10-01
(2025-26 season plus partial 2026-27). Price frame is 2026 only, entirely
after the fit window: a genuine forward holdout.
Regular season only (game_type == 2). Strictly-prior features throughout;
asserted by construction (expanding aggregates shifted by game) and by a
spot recomputation check.
"""
import json
import resource
import numpy as np
import pandas as pd
from scipy.stats import nbinom
from scipy.optimize import minimize
from numpy.polynomial.hermite_e import hermegauss

RNG = np.random.default_rng(20261202)
BASE = "/home/hatch/workspace/beezy"
OUT = f"{BASE}/mod-nhl-blk-v2/outputs"
FIT_END = pd.Timestamp("2025-10-01")
LINES = [0.5, 1.5, 2.5]
K_PRIOR_MIN = 600.0      # EB prior strength for block rate (ruling k0)
K_TOI_GAMES = 8.0        # EB prior strength for expected TOI (games)
K_SD_GAMES = 20.0        # shrinkage for TOI sd
K_OPP_GAMES = 20.0       # shrinkage for opponent attempt volume

GH_X, GH_W = hermegauss(7)
GH_W = GH_W / GH_W.sum()


def clip(p, lo=1e-6, hi=1 - 1e-6):
    return np.clip(p, lo, hi)


def logit(p):
    p = clip(p)
    return np.log(p / (1 - p))


def logloss(p, y):
    p = clip(p)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ll_rows(p, y):
    p = clip(p)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def recal(p, y):
    x = logit(p)
    X = np.column_stack([np.ones_like(x), x])

    def nll(ab):
        z = X @ ab
        return float(np.sum(np.logaddexp(0, z) - y * z))

    r = minimize(nll, np.array([0.0, 1.0]), method="BFGS")
    return float(r.x[0]), float(r.x[1])


def fit_beta(p, y):
    return recal(p, y)


def apply_beta(p, a, b):
    return clip(1.0 / (1.0 + np.exp(-(a + b * logit(p)))))


def ece_eqmass(p, y, bins=10):
    order = np.argsort(p)
    ps, ys = np.asarray(p)[order], np.asarray(y)[order]
    n = len(ps)
    edges = np.linspace(0, n, bins + 1).astype(int)
    e = 0.0
    for i in range(bins):
        s, t = edges[i], edges[i + 1]
        if t > s:
            e += (t - s) / n * abs(ps[s:t].mean() - ys[s:t].mean())
    return float(e)


def grade_block(p, y):
    a, b = recal(p, y)
    return dict(logloss=logloss(p, y), slope=b, intercept=a,
                ece=ece_eqmass(p, y), bias=float(np.mean(p - y)),
                base_rate=float(np.mean(y)))


def kappa_count(y, mu, alpha):
    sd = np.sqrt(mu + alpha * mu ** 2)
    return float(np.mean(((y - mu) / sd) ** 2))


def nb_sf(mu, alpha, line):
    n = 1.0 / alpha
    return nbinom.sf(np.floor(line), n, n / (n + mu))


def alpha_eff_of(alpha, rate_used, var_r, s):
    rel = np.clip((s ** 2) * var_r / np.clip(rate_used, 0.05, None) ** 2, 0.0, 0.50)
    return np.clip(alpha + rel, alpha, 0.65)


def p_over_quad(rate60, exp_toi, sd_toi, ae, line):
    """NB survival integrated over TOI quadrature. rate60 per 60 min."""
    line = np.asarray(line, float)
    acc = np.zeros(len(rate60))
    for x, gw in zip(GH_X, GH_W):
        toi = np.clip(exp_toi + sd_toi * x, 2.0, 48.0)
        acc += gw * nb_sf(rate60 * toi / 60.0, ae, line)
    return acc


def count_loglik_quad(y, rate60, exp_toi, sd_toi, ae):
    ll = np.zeros(len(y))
    for x, gw in zip(GH_X, GH_W):
        toi = np.clip(exp_toi + sd_toi * x, 2.0, 48.0)
        mu = np.clip(rate60 * toi / 60.0, 1e-4, None)
        n = 1.0 / ae
        ll += gw * nbinom.logpmf(y, n, n / (n + mu))
    return float(np.sum(ll))


def cluster_boot(diff_sum_by_cluster, cnt_by_cluster, B=1000):
    sums, cnts = diff_sum_by_cluster, cnt_by_cluster
    G = len(sums)
    means = np.empty(B)
    for b in range(B):
        idx = RNG.integers(0, G, G)
        means[b] = sums[idx].sum() / cnts[idx].sum()
    return means


# ------------------------------------------------------------------ load
print("loading box master...", flush=True)
box = pd.read_csv(
    f"{BASE}/res07-work/data/nhlroot/NHL/skater_boxscores_master.csv",
    usecols=["game_id", "season_year", "game_type", "date", "team_id",
             "team_abbr", "is_home", "player_id", "name", "position",
             "toi_sec", "played", "blocked_shots"],
    dtype={"date": str})
box["date"] = pd.to_datetime(box["date"])
n_raw = len(box)
box = box[(box["game_type"] == 2) & (box["played"] == True) &
          (box["toi_sec"] > 0) & (box["position"] != "G")].copy()
print(f"universe: {n_raw} raw rows -> {len(box)} regular-season played skater rows")
box["pos_group"] = np.where(box["position"] == "D", "D", "F")
box["toi_min"] = box["toi_sec"] / 60.0
box["blk"] = box["blocked_shots"].astype(float)
box = box.sort_values(["date", "game_id", "player_id"]).reset_index(drop=True)

# opponent attempt-volume proxy per team-game: opponent SOG + own blocks
tm = pd.read_csv(
    f"{BASE}/res07-work/data/nhlroot/NHL/team_boxscores_master.csv",
    usecols=["game_id", "game_type", "date", "team_id", "sog",
             "shots_against", "blocked_shots"], dtype={"date": str})
tm["date"] = pd.to_datetime(tm["date"])
tm = tm[tm["game_type"] == 2].copy()
tm["att_against"] = tm["shots_against"] + tm["blocked_shots"]
tm = tm.sort_values(["date", "game_id", "team_id"]).reset_index(drop=True)

# ---- trailing team attempt-against (strictly prior games, by game date)
tm["cum_att"] = tm.groupby("team_id")["att_against"].cumsum() - tm["att_against"]
tm["cum_n"] = tm.groupby("team_id").cumcount()
day = tm.groupby("date")["att_against"].agg(["sum", "count"]).reset_index()
day["lg_cum_att"] = day["sum"].cumsum() - day["sum"]
day["lg_cum_n"] = day["count"].cumsum() - day["count"]
day["lg_att_trail"] = day["lg_cum_att"] / day["lg_cum_n"].clip(lower=1)
tm = tm.merge(day[["date", "lg_att_trail"]], on="date", how="left")
tm["att_trail"] = ((tm["cum_att"] + K_OPP_GAMES * tm["lg_att_trail"]) /
                   (tm["cum_n"] + K_OPP_GAMES))
tm["opp_z"] = np.log(tm["att_trail"] / tm["lg_att_trail"])
opp_map = tm.set_index(["game_id", "team_id"])["opp_z"]
box["opp_z"] = [opp_map.get((g, t), 0.0) for g, t in zip(box["game_id"], box["team_id"])]
del tm, day

# ---- trailing position priors (strictly prior games, by game date)
box["blk_min_num"] = box["blk"]  # per-row
pos_day = box.groupby(["date", "pos_group"]).agg(
    toi_sum=("toi_min", "sum"), blk_sum=("blk", "sum"),
    toi_mean_sum=("toi_min", "sum"), n=("toi_min", "size")).reset_index()
# position trailing rate/60 and mean TOI per game, as of before this date
for c in ["toi_sum", "blk_sum", "n"]:
    pos_day[f"cum_{c}"] = (pos_day.groupby("pos_group")[c].cumsum() - pos_day[c])
pos_day["pos_rate60_trail"] = 60.0 * pos_day["cum_blk_sum"] / pos_day["cum_toi_sum"].clip(lower=1)
pos_day["pos_toi_trail"] = pos_day["cum_toi_sum"] / pos_day["cum_n"].clip(lower=1)
box = box.merge(pos_day[["date", "pos_group", "pos_rate60_trail", "pos_toi_trail"]],
                on=["date", "pos_group"], how="left")
del pos_day
# early rows with no history: fill with global early means (first days only)
box["pos_rate60_trail"] = box["pos_rate60_trail"].fillna(1.0)
box["pos_toi_trail"] = box["pos_toi_trail"].fillna(13.0)

# ---- per-player expanding prior aggregates (strictly prior games)
g = box.groupby("player_id", sort=False)
box["prior_n"] = g.cumcount()
box["prior_toi"] = g["toi_min"].cumsum() - box["toi_min"]
box["prior_blk"] = g["blk"].cumsum() - box["blk"]
box["toi_min_sq"] = box["toi_min"] ** 2
box["prior_toi2"] = g["toi_min_sq"].cumsum() - box["toi_min_sq"]
box = box.drop(columns=["toi_min_sq"])

box["exp_toi"] = ((box["prior_toi"] + K_TOI_GAMES * box["pos_toi_trail"]) /
                  (box["prior_n"] + K_TOI_GAMES))
mean_toi_prior = box["prior_toi"] / box["prior_n"].clip(lower=1)
var_toi_prior = (box["prior_toi2"] / box["prior_n"].clip(lower=1) -
                 mean_toi_prior ** 2).clip(lower=0)
box["sd_toi"] = np.sqrt((box["prior_n"] * var_toi_prior + K_SD_GAMES * 16.0) /
                        (box["prior_n"] + K_SD_GAMES))
box.loc[box["prior_n"] == 0, "sd_toi"] = 4.0

E_hours = (box["prior_toi"] + K_PRIOR_MIN) / 60.0
box["rate60_eb"] = (box["prior_blk"] + box["pos_rate60_trail"] * (K_PRIOR_MIN / 60.0)) / E_hours
box["var_rate60"] = box["rate60_eb"] / E_hours  # Gamma posterior approx

# ---- prior-season PK share (BNK-18), leak-safe by construction
st = pd.read_csv(f"{BASE}/nhl-advanced/player_strength_toi.csv",
                 usecols=["player_id", "season_start", "position", "pk_share"])
st["pos_group"] = np.where(st["position"] == "D", "D", "F")
pos_pk = st.groupby(["season_start", "pos_group"])["pk_share"].mean().rename("pos_pk_share")
st = st.merge(pos_pk, on=["season_start", "pos_group"], how="left")
pk_map = st.set_index(["player_id", "season_start"])["pk_share"]
pospk_map = pos_pk.to_dict()
box["season_start"] = box["season_year"]  # box season_year = season start year
box["pk_share_prior"] = [pk_map.get((p, s - 1), np.nan)
                         for p, s in zip(box["player_id"], box["season_start"])]
box["pos_pk_share"] = [pospk_map.get((s - 1, pg), 0.06)
                       for s, pg in zip(box["season_start"], box["pos_group"])]
n_pk_covered = int(box["pk_share_prior"].notna().sum())
box["pk_share_used"] = box["pk_share_prior"].fillna(box["pos_pk_share"])
print(f"PK prior-season share coverage: {n_pk_covered}/{len(box)} rows "
      f"({n_pk_covered / len(box):.1%}); rest use prior-season position mean")

# leak spot-check: recompute prior aggregates for 200 random rows from raw
chk = box.sample(200, random_state=7)
ok = True
for _, r in chk.iterrows():
    prev = box[(box["player_id"] == r["player_id"]) & (box["date"] < r["date"])]
    if len(prev) != r["prior_n"] or abs(prev["blk"].sum() - r["prior_blk"]) > 1e-9:
        ok = False
        break
assert ok, "leak spot-check failed"
print("leak spot-check (200 rows, prior aggregates recomputed): PASS")


# ---- causal environment normalizers (RUL-20261203 section 1.4): inside the
# generative rate, computed strictly before game date
K_ARENA_GAMES = 30.0
lg_day = box.groupby("date").agg(blk_d=("blk", "sum"),
                                 toi_d=("toi_min", "sum")).reset_index()
_fw = lg_day["date"] < FIT_END
LG_RATE60_TRAIN = float(60.0 * lg_day.loc[_fw, "blk_d"].sum() /
                        lg_day.loc[_fw, "toi_d"].sum())
dates_arr = lg_day["date"].values
_cb = np.concatenate([[0.0], np.cumsum(lg_day["blk_d"].values)])
_ct = np.concatenate([[0.0], np.cumsum(lg_day["toi_d"].values)])
_ratios = np.empty(len(lg_day))
for i, d in enumerate(dates_arr):
    lo = int(np.searchsorted(dates_arr, d - np.timedelta64(30, "D")))
    blk_w, toi_w = _cb[i] - _cb[lo], _ct[i] - _ct[lo]
    if toi_w > 0:
        recent = 60.0 * blk_w / toi_w
    elif _ct[i] > 0:
        recent = 60.0 * _cb[i] / _ct[i]
    else:
        recent = LG_RATE60_TRAIN
    _ratios[i] = recent / LG_RATE60_TRAIN
lg_day["lg_ratio"] = _ratios
box = box.merge(lg_day[["date", "lg_ratio"]], on="date", how="left")
del lg_day, _fw, dates_arr, _cb, _ct, _ratios

# arena scorekeeper offset: blocks recorded per TOI in games at the arena
# (home team as arena proxy), strictly prior dates, shrunk to 1.0, k = 30 games
gm = box.groupby(["game_id", "date", "team_id", "is_home"],
                 as_index=False).agg(blk_g=("blk", "sum"),
                                     toi_g=("toi_min", "sum"))
home = gm[gm["is_home"] == True][["game_id", "team_id"]].rename(
    columns={"team_id": "home_team"})
game_tab = gm.groupby("game_id", as_index=False).agg(
    blk_g=("blk_g", "sum"), toi_g=("toi_g", "sum"))
game_tab = game_tab.merge(
    gm[gm["is_home"] == True][["game_id", "date", "team_id"]].rename(
        columns={"team_id": "home_team"}), on="game_id", how="left")
arena_day = game_tab.groupby(["home_team", "date"], as_index=False).agg(
    blk_a=("blk_g", "sum"), toi_a=("toi_g", "sum"), n_a=("game_id", "nunique"))
arena_day = arena_day.sort_values(["home_team", "date"]).reset_index(drop=True)
for c in ["blk_a", "toi_a", "n_a"]:
    arena_day[f"prior_{c}"] = (arena_day.groupby("home_team")[c].cumsum() -
                               arena_day[c])
all_day = game_tab.groupby("date", as_index=False).agg(
    blk_t=("blk_g", "sum"), toi_t=("toi_g", "sum"))
all_day = all_day.sort_values("date").reset_index(drop=True)
all_day["prior_blk_t"] = all_day["blk_t"].cumsum() - all_day["blk_t"]
all_day["prior_toi_t"] = all_day["toi_t"].cumsum() - all_day["toi_t"]
arena_day = arena_day.merge(all_day[["date", "prior_blk_t", "prior_toi_t"]],
                            on="date", how="left")
_lg_prior = arena_day["prior_blk_t"] / arena_day["prior_toi_t"].clip(lower=1)
_a_rate = arena_day["prior_blk_a"] / arena_day["prior_toi_a"].clip(lower=1)
_ratio_a = (_a_rate / _lg_prior).where(arena_day["prior_n_a"] > 0, 1.0)
arena_day["arena_offset"] = ((arena_day["prior_n_a"] * _ratio_a +
                              K_ARENA_GAMES) /
                             (arena_day["prior_n_a"] + K_ARENA_GAMES))
game_tab = game_tab.merge(arena_day[["home_team", "date", "arena_offset"]],
                          on=["home_team", "date"], how="left")
_off = game_tab.set_index("game_id")["arena_offset"]
box["arena_offset"] = box["game_id"].map(_off).fillna(1.0)
# causality spot-check: recompute offsets for 100 games from raw game rows
_chk = game_tab.sample(100, random_state=3)
_ok = True
for _, r in _chk.iterrows():
    prev = game_tab[(game_tab["home_team"] == r["home_team"]) &
                    (game_tab["date"] < r["date"])]
    prev_all = game_tab[game_tab["date"] < r["date"]]
    if len(prev) == 0:
        exp_off = 1.0
    else:
        ra = (prev["blk_g"].sum() / prev["toi_g"].sum()) / \
             (prev_all["blk_g"].sum() / prev_all["toi_g"].sum())
        exp_off = (len(prev) * ra + K_ARENA_GAMES) / (len(prev) + K_ARENA_GAMES)
    if abs(exp_off - r["arena_offset"]) > 1e-9:
        _ok = False
        break
assert _ok, "arena offset causality spot-check failed"
print("arena offset causality spot-check (100 games recomputed): PASS")
print(f"normalizers: lg train rate60 = {LG_RATE60_TRAIN:.3f}; lg_ratio range "
      f"[{box['lg_ratio'].min():.3f}, {box['lg_ratio'].max():.3f}]; "
      f"arena offset range [{box['arena_offset'].min():.3f}, "
      f"{box['arena_offset'].max():.3f}]")
del gm, home, game_tab, arena_day, all_day, _off, _chk, _lg_prior, _a_rate, _ratio_a

box["is_fit"] = box["date"] < FIT_END
print("fit rows:", int(box["is_fit"].sum()), "holdout rows:", int((~box["is_fit"]).sum()),
      "fit max date:", box.loc[box["is_fit"], "date"].max().date(),
      "holdout min date:", box.loc[~box["is_fit"], "date"].min().date())


# ------------------------------------------------------------------ fitting
def rates_for(df, s, m, gamma):
    rate = df["pos_rate60_trail"].values + s * (df["rate60_eb"].values -
                                                df["pos_rate60_trail"].values)
    rate = np.clip(rate, 0.02, None)
    pk = df["pk_share_used"].values
    ppk = df["pos_pk_share"].values
    pk_f = ((1 - pk) + m * pk) / ((1 - ppk) + m * ppk)
    return (rate * pk_f * np.exp(gamma * df["opp_z"].values) *
            df["lg_ratio"].values * df["arena_offset"].values), rate


def fit_params(df, with_gamma):
    """Sequential profile fit on a subsample: (s, alpha) grid, then m, then gamma."""
    d = df[(df["exp_toi"] >= 8) & (df["prior_n"] >= 3)]
    if len(d) > 70000:
        d = d.sample(70000, random_state=11)
    y = d["blk"].values
    et, sd = d["exp_toi"].values, d["sd_toi"].values
    vr, pos = d["var_rate60"].values, d["pos_rate60_trail"].values

    def total_ll(s, alpha, m, gamma):
        r, _ = rates_for(d, s, m, gamma)
        ae = alpha_eff_of(alpha, r, vr, s)
        return count_loglik_quad(y, r, et, sd, ae)

    best = (-np.inf, 1.0, 0.15)
    for s in [0.7, 0.85, 1.0]:
        for alpha in [0.05, 0.10, 0.15, 0.18, 0.25, 0.35]:
            v = total_ll(s, alpha, 1.0, 0.0)
            if v > best[0]:
                best = (v, s, alpha)
    _, s_hat, alpha_hat = best
    best_m = (total_ll(s_hat, alpha_hat, 1.0, 0.0), 1.0)
    for m in [1.5, 2.0, 2.6, 3.1, 3.6]:
        v = total_ll(s_hat, alpha_hat, m, 0.0)
        if v > best_m[0]:
            best_m = (v, m)
    m_hat = best_m[1]
    gamma_hat = 0.0
    if with_gamma:
        best_g = (total_ll(s_hat, alpha_hat, m_hat, 0.0), 0.0)
        for gm in [-3.0, -1.5, -0.75, 0.75, 1.5, 3.0]:
            v = total_ll(s_hat, alpha_hat, m_hat, gm)
            if v > best_g[0]:
                best_g = (v, gm)
        gamma_hat = best_g[1]
    return dict(s=s_hat, alpha=alpha_hat, m=m_hat, gamma=gamma_hat,
                fit_ll=float(total_ll(s_hat, alpha_hat, m_hat, gamma_hat)),
                n_fit_sub=int(len(d)))


def raw_probs(df, params, variant):
    gamma = params["gamma"] if variant == "ctx" else 0.0
    r, _ = rates_for(df, params["s"], params["m"], gamma)
    ae = alpha_eff_of(params["alpha"], r, df["var_rate60"].values, params["s"])
    out = {}
    for L in LINES:
        out[L] = p_over_quad(r, df["exp_toi"].values, df["sd_toi"].values, ae, L)
    mu = r * df["exp_toi"].values / 60.0
    return out, mu, ae


print("fitting main params on fit window...", flush=True)
fit_df = box[box["is_fit"]]
params_main_full = fit_params(fit_df, with_gamma=False)
params_ctx_full = fit_params(fit_df, with_gamma=True)
print("main:", params_main_full)
print("ctx :", params_ctx_full)

# ------------------------------------------------------------------ OOF calibration
fit_rows = box[box["is_fit"] & (box["exp_toi"] >= 12)].copy()
fit_rows = fit_rows.sort_values("date").reset_index(drop=True)
fold_id = np.minimum((np.arange(len(fit_rows)) * 5) // len(fit_rows), 4)
# folds by date order (rows sorted by date): contiguous date blocks
fit_rows["fold"] = fold_id
oof = {"main": {L: np.full(len(fit_rows), np.nan) for L in LINES},
       "ctx": {L: np.full(len(fit_rows), np.nan) for L in LINES}}
fold_params = {"main": [], "ctx": []}
for f in range(5):
    tr = fit_rows[fit_rows["fold"] != f]
    te = fit_rows[fit_rows["fold"] == f]
    tr_full = box[box["is_fit"] & box["date"].isin(tr["date"].unique())] \
        if False else fit_df[~fit_df["date"].isin(te["date"].unique())]
    pm = fit_params(tr_full, with_gamma=False)
    pc = fit_params(tr_full, with_gamma=True)
    fold_params["main"].append(pm)
    fold_params["ctx"].append(pc)
    idx = fit_rows.index[fit_rows["fold"] == f]
    pm_probs, _, _ = raw_probs(te, pm, "main")
    pc_probs, _, _ = raw_probs(te, pc, "ctx")
    pos = fit_rows.index.get_indexer(idx)
    for L in LINES:
        oof["main"][L][pos] = pm_probs[L]
        oof["ctx"][L][pos] = pc_probs[L]
    print(f"fold {f}: n_te={len(te)} s={pm['s']} alpha={pm['alpha']} m={pm['m']} "
          f"gamma_ctx={pc['gamma']}", flush=True)

# v2 (RUL-20261203 section 1.4): the post-hoc Beta calibration is REMOVED.
# The only post-hoc transform is one bounded temperature per variant, fit on
# that variant's OOF raw probabilities with the logit intercept locked at 0.0.
# The v1-style OOF Betas are still fit below as a diagnostic record only
# (betas_diag); they are never applied to any shipped probability.
def fit_temperature(p, y):
    x = logit(p)

    def nll(g):
        z = g[0] * x
        return float(np.sum(np.logaddexp(0, z) - y * z))

    r = minimize(nll, np.array([1.0]), method="L-BFGS-B",
                 bounds=[(0.85, 1.15)])
    return float(r.x[0])


def apply_temp(p, g):
    return clip(1.0 / (1.0 + np.exp(-(g * logit(p)))))


y_all_pre = {L: (fit_rows["blk"].values > L).astype(float) for L in LINES}
gammas = {}
for variant in ["main", "ctx"]:
    pp = np.concatenate([oof[variant][L] for L in LINES])
    yy = np.concatenate([y_all_pre[L] for L in LINES])
    gammas[variant] = fit_temperature(pp, yy)
print("temperatures (intercept locked 0.0):", gammas)
betas_diag = {"main": {}, "ctx": {}}
for variant in ["main", "ctx"]:
    for L in LINES:
        a, b = fit_beta(oof[variant][L], y_all_pre[L])
        betas_diag[variant][L] = (a, b)
print("diagnostic OOF betas (NOT applied):",
      {v: {L: [round(a, 3), round(b, 3)] for L, (a, b) in betas_diag[v].items()}
       for v in betas_diag})
betas = betas_diag  # name retained for the diagnostic record in fitted_params

# context adoption: paired OOF, calibrated vs calibrated, game-cluster bootstrap
y_all = {L: (fit_rows["blk"].values > L).astype(float) for L in LINES}
diffs, clusters = [], fit_rows["game_id"].values
for L in LINES:
    pm_cal = apply_temp(oof["main"][L], gammas["main"])
    pc_cal = apply_temp(oof["ctx"][L], gammas["ctx"])
    diffs.append(ll_rows(pm_cal, y_all[L]) - ll_rows(pc_cal, y_all[L]))
diff = np.concatenate(diffs)
cl = np.tile(clusters, len(LINES))
cdf = pd.DataFrame({"d": diff, "c": cl}).groupby("c")["d"].agg(["sum", "count"])
boot = cluster_boot(cdf["sum"].values, cdf["count"].values, B=1000)
ctx_gain = float(diff.mean())
ctx_se = float(boot.std(ddof=1))
ctx_adopted = bool(ctx_gain > 1.96 * ctx_se)
print(f"OOF ctx gain (main LL - ctx LL): {ctx_gain:+.5f} +- {ctx_se:.5f}; "
      f"adopted={ctx_adopted}")
shipped = "ctx" if ctx_adopted else "main"
params_shipped = params_ctx_full if ctx_adopted else params_main_full

# flat-prior variant (kill-ledger baseline): global trailing rate, no player info
# global trailing rate/60 as of each date (strictly prior games)
gd = box.groupby("date").agg(bs=("blk", "sum"), ts=("toi_min", "sum")).reset_index()
gd["cum_bs"] = gd["bs"].cumsum() - gd["bs"]
gd["cum_ts"] = gd["ts"].cumsum() - gd["ts"]
gd["flat_rate60"] = 60.0 * gd["cum_bs"] / gd["cum_ts"].clip(lower=1)
box = box.merge(gd[["date", "flat_rate60"]], on="date", how="left")
box["flat_rate60"] = box["flat_rate60"].fillna(1.2)


def flat_probs(df, alpha):
    ae = np.full(len(df), alpha)
    return {L: p_over_quad(df["flat_rate60"].values, df["exp_toi"].values,
                           df["sd_toi"].values, ae, L) for L in LINES}


# ------------------------------------------------------------------ holdout grade
ho = box[(~box["is_fit"]) & (box["exp_toi"] >= 12)].copy().reset_index(drop=True)
probs_raw, mu_ho, ae_ho = raw_probs(ho, params_shipped, shipped)
probs_cal = {L: apply_temp(probs_raw[L], gammas[shipped]) for L in LINES}
graded = ho[["game_id", "date", "season_year", "player_id", "name", "pos_group",
             "team_abbr", "exp_toi", "blk"]].copy()
graded["mu"] = mu_ho
graded["alpha_eff"] = ae_ho
graded["lg_ratio"] = ho["lg_ratio"].values
graded["arena_offset"] = ho["arena_offset"].values
metrics_lines = {}
for L in LINES:
    y = (ho["blk"].values > L).astype(float)
    graded[f"y_{L}"] = y
    graded[f"p_raw_{L}"] = probs_raw[L]
    graded[f"p_ship_{L}"] = probs_cal[L]
    graded[f"p_cal_{L}"] = probs_cal[L]  # alias of shipped (v2 has no Beta)
    metrics_lines[str(L)] = dict(raw=grade_block(probs_raw[L], y),
                                 cal=grade_block(probs_cal[L], y))
p_pool = np.concatenate([probs_cal[L] for L in LINES])
y_pool = np.concatenate([(ho["blk"].values > L).astype(float) for L in LINES])
pooled = grade_block(p_pool, y_pool)
p_pool_raw = np.concatenate([probs_raw[L] for L in LINES])
pooled_raw = grade_block(p_pool_raw, y_pool)
kappa = kappa_count(ho["blk"].values, mu_ho, ae_ho)
iqr15 = float(np.percentile(probs_cal[1.5], 75) - np.percentile(probs_cal[1.5], 25))
season_bias = {}
split_grade = {}
for sy in sorted(ho["season_year"].unique()):
    ii = np.where(ho["season_year"].values == sy)[0]
    yy = np.concatenate([(ho["blk"].values[ii] > L).astype(float) for L in LINES])
    pp = np.concatenate([probs_cal[L][ii] for L in LINES])
    pr = np.concatenate([probs_raw[L][ii] for L in LINES])
    season_bias[str(int(sy))] = dict(n=int(len(ii)), bias=float(np.mean(pp - yy)),
                                     logloss=logloss(pp, yy))
    split_grade[str(int(sy))] = dict(n=int(len(ii)), ship=grade_block(pp, yy),
                                     raw=grade_block(pr, yy))
_sy = sorted(split_grade.keys())
split_bias_drift = float(abs(split_grade[_sy[1]]["ship"]["bias"] -
                             split_grade[_sy[0]]["ship"]["bias"]))
print("split grade (ship):", {k: dict(bias=round(v["ship"]["bias"], 4),
                                      intercept=round(v["ship"]["intercept"], 3),
                                      slope=round(v["ship"]["slope"], 3))
                              for k, v in split_grade.items()},
      "drift pp:", round(split_bias_drift * 100, 2))
graded.to_parquet(f"{OUT}/graded_rows.parquet", index=False)
print("holdout pooled:", pooled, "kappa:", round(kappa, 3), "IQR@1.5:", round(iqr15, 3))
print("season bias:", season_bias)

# ------------------------------------------------------------------ price grade
frame = pd.read_parquet(f"{BASE}/backtest-frame/nhl_prices_blocked_shots.parquet")
frame["et_date"] = pd.to_datetime(frame["et_date"])
games = pd.read_csv(f"{BASE}/res07-work/data/nhlroot/NHL/games_master.csv",
                    usecols=["game_id", "date", "away_abbr", "home_abbr"],
                    dtype={"date": str})
games["date"] = pd.to_datetime(games["date"])
box26 = box[box["date"] >= "2026-01-01"].copy()


def norm_name(s):
    s = s.lower().replace(".", " ").replace("'", "").replace("-", " ")
    s = " ".join(s.split())
    for suf in [" jr", " sr", " ii", " iii", " iv"]:
        if s.endswith(suf):
            s = s[: -len(suf)]
    return s.strip()


ABBR_ALIAS = {"TBL": "TB", "LAK": "LA", "NJD": "NJ", "SJS": "SJ"}
box26["nname"] = box26["name"].map(norm_name)
box26["team_frame"] = box26["team_abbr"].map(lambda t: ABBR_ALIAS.get(t, t))
frame["nname"] = frame["player"].map(norm_name)
lookup = {}
for (nn, dt), grp in box26.groupby(["nname", "date"]):
    lookup[(nn, dt)] = grp
dates_with_games = set(box26["date"].unique())
box_max_date = box["date"].max()
joined_rows = []
n_ambig = 0
n_team_resolved = 0
n_alias_resolved = 0
miss_cat = {"after_box_coverage": 0, "no_regular_game_on_date": 0,
            "did_not_play": 0, "team_mismatch": 0}
for _, fr in frame.iterrows():
    grp = lookup.get((fr["nname"], fr["et_date"]))
    if grp is None:
        joined_rows.append(None)
        if fr["et_date"] > box_max_date:
            miss_cat["after_box_coverage"] += 1
        elif fr["et_date"] not in dates_with_games:
            miss_cat["no_regular_game_on_date"] += 1
        else:
            miss_cat["did_not_play"] += 1
        continue
    cand = grp[grp["team_frame"].isin([fr["away"], fr["home"]])]
    if len(cand) == 1:
        if len(grp) > 1:
            n_team_resolved += 1
        if cand.iloc[0]["team_abbr"] != cand.iloc[0]["team_frame"]:
            n_alias_resolved += 1
        joined_rows.append(cand.iloc[0])
    elif len(cand) > 1:
        n_ambig += 1
        joined_rows.append(None)
    else:
        miss_cat["team_mismatch"] += 1
        joined_rows.append(None)
frame["match"] = joined_rows
n_matched = int(frame["match"].notna().sum())
print(f"price join: {n_matched}/{len(frame)} matched "
      f"({n_matched / len(frame):.1%}); team-resolved collisions: {n_team_resolved}; "
      f"abbr-alias resolved: {n_alias_resolved}; ambiguous dropped: {n_ambig}; "
      f"miss categories: {miss_cat}")
mj = frame[frame["match"].notna()].copy().reset_index(drop=True)
mdf = pd.DataFrame(list(mj["match"].values)).reset_index(drop=True)
for c in mdf.columns:
    if c not in mj.columns:
        mj[c] = mdf[c].values
mj["game_id_box"] = mdf["game_id"].values
mj["player_id_box"] = mdf["player_id"].values
mj["blk_box"] = mdf["blk"].values
mj["date_box"] = mdf["date"].values
assert (mj["date_box"] == mj["et_date"]).all()
pr_probs, pr_mu, pr_ae = raw_probs(mj, params_shipped, shipped)
fp = flat_probs(mj, params_shipped["alpha"])
mj["mu"] = pr_mu
mj["y_over"] = (mj["blk_box"] > mj["line"]).astype(float)
line_key = mj["line"].map(lambda L: 2.5 if L == 2.0 else float(L))
mj["p_model_raw"] = [pr_probs[float(k)][i] for i, k in enumerate(line_key)]
mj["p_model_ship"] = [apply_temp(np.array([pr_probs[float(k)][i]]),
                                 gammas[shipped])[0]
                      for i, k in enumerate(line_key)]
mj["p_model_cal"] = mj["p_model_ship"]  # alias: v2 ships temperature, no Beta
mj["p_flat"] = [fp[float(k)][i] for i, k in enumerate(line_key)]
mj["p_cons"] = mj["cons_p_over"]
mj = mj.drop(columns=["match"])
mj.to_parquet(f"{OUT}/joined_priced_rows.parquet", index=False)

k3 = mj[mj["k3"] == True].copy()
price_grade = {}
for nm, pp in [("model_cal", k3["p_model_cal"].values),
               ("model_raw", k3["p_model_raw"].values),
               ("consensus", k3["p_cons"].values),
               ("flat", k3["p_flat"].values)]:
    price_grade[nm] = grade_block(pp, k3["y_over"].values)
print("K>=3 price grade:", {k: dict(LL=round(v["logloss"], 4), slope=round(v["slope"], 3))
                            for k, v in price_grade.items()})

# blend witness on K>=3
y = k3["y_over"].values
pm_, pc_ = k3["p_model_cal"].values, k3["p_cons"].values
grid = np.arange(0.0, 1.001, 0.01)
lls = [logloss((1 - c) * pc_ + c * pm_, y) for c in grid]
c_star = float(grid[int(np.argmin(lls))])
ll_c = float(np.min(lls))
cl_id = k3["event_id"].values
uniq, inv = np.unique(cl_id, return_inverse=True)
cl_lists = [np.where(inv == i)[0] for i in range(len(uniq))]
grid_b = np.arange(0.0, 1.001, 0.02)
boot_c = []
for b in range(1000):
    pick = RNG.integers(0, len(uniq), len(uniq))
    idx = np.concatenate([cl_lists[i] for i in pick])
    yy, pmm, pcc = y[idx], pm_[idx], pc_[idx]
    bl = [logloss((1 - c) * pcc + c * pmm, yy) for c in grid_b]
    boot_c.append(float(grid_b[int(np.argmin(bl))]))
boot_c = np.array(boot_c)
p_c_pos = float(np.mean(boot_c > 0))
c_lb95 = float(np.percentile(boot_c, 2.5))
print(f"blend witness: c*={c_star:.2f} P(c*>0)={p_c_pos:.3f} n={len(k3)} "
      f"LL(c*)={ll_c:.5f} vs cons {logloss(pc_, y):.5f}")

# executable ROI at takeable lines: the frame carries consensus fair
# probabilities only, so bets are struck at consensus fair odds (no vig, no
# fee in frame; the Dec 15 liquidity gate remains the venue check). One unit
# on the side the probability favors, every K>=3 line.
def exec_roi(p_use):
    pc_c = clip(pc_)
    over = p_use > pc_c
    profit = np.where(over, y / pc_c - 1.0, (1.0 - y) / (1.0 - pc_c) - 1.0)
    lg = float(np.mean(np.log1p(0.02 * profit)))  # log growth at 2% staking
    return dict(roi=float(np.mean(profit)), log_growth_2pct=lg,
                n_bets=int(len(profit)), frac_over=float(np.mean(over)))


p_blend = (1 - c_star) * pc_ + c_star * pm_
roi_blend = exec_roi(p_blend)
roi_model = exec_roi(pm_)
print("executable ROI (consensus fair odds): blend", roi_blend, "model", roi_model)

# kill-ledger paired diff: flat (baseline) vs shipped calibrated (treatment), K>=3
d = ll_rows(k3["p_flat"].values, y) - ll_rows(k3["p_model_cal"].values, y)
cdf3 = pd.DataFrame({"d": d, "c": cl_id}).groupby("c")["d"].agg(["sum", "count"])
boot3 = cluster_boot(cdf3["sum"].values, cdf3["count"].values, B=1000)
paired_se = float(boot3.std(ddof=1))

ship_splits = [split_grade[k]["ship"] for k in _sy]
transfer_pass = bool(
    all(abs(s["intercept"]) <= 0.08 for s in ship_splits) and
    all(abs(s["bias"]) <= 0.0125 for s in ship_splits) and
    split_bias_drift <= 0.0100)
bars = dict(
    intercept_transfer=dict(
        threshold="|cal_intercept| <= 0.08 logits, both splits",
        values=[s["intercept"] for s in ship_splits],
        passed=bool(all(abs(s["intercept"]) <= 0.08 for s in ship_splits))),
    split_bias=dict(threshold="|bias| <= 1.25pp, both splits",
                    values=[s["bias"] for s in ship_splits],
                    passed=bool(all(abs(s["bias"]) <= 0.0125
                                    for s in ship_splits))),
    split_bias_drift=dict(threshold="<= 1.00pp", value=split_bias_drift,
                          passed=bool(split_bias_drift <= 0.0100)),
    ece=dict(threshold="< 0.022", value=pooled["ece"],
             passed=bool(pooled["ece"] < 0.022)),
    slope=dict(threshold="[0.88, 1.12]", value=pooled["slope"],
               passed=bool(0.88 <= pooled["slope"] <= 1.12)),
    blend=dict(threshold="c* >= 0.20 and 95% LB > 0", c_star=c_star,
               lb95=c_lb95, p=p_c_pos, n=int(len(k3)),
               passed=bool(c_star >= 0.20 and c_lb95 > 0)),
    exec_roi=dict(threshold="> 0 (blend, consensus fair odds)",
                  value=roi_blend["roi"], passed=bool(roi_blend["roi"] > 0)),
    dispersion_iqr_15=dict(threshold=">= 0.15 (v1 continuity, not a ruling bar)",
                           value=iqr15, passed=bool(iqr15 >= 0.15)),
)
kill = bool(split_bias_drift > 0.0150 or abs(pooled["bias"]) > 0.0150 or
            c_star < 0.15)
promote = bool(transfer_pass and bars["ece"]["passed"] and
               bars["slope"]["passed"] and bars["blend"]["passed"] and
               bars["exec_roi"]["passed"])
if promote:
    verdict = "PROMOTE"
elif kill:
    verdict = "KILL"
else:
    verdict = "PARTIAL"

metrics = dict(
    family="MOD-NHL-BLK-v2", registry_id="MOD-30", verdict=verdict,
    fit_window="date < 2025-10-01", holdout="date >= 2025-10-01",
    filter="regular season (game_type==2), played, toi_sec>0, skaters only",
    shipped_variant=shipped, ctx_adopted=ctx_adopted,
    ctx_oof_gain=ctx_gain, ctx_oof_se=ctx_se,
    n_fit_rows=int(len(fit_rows)), n_holdout=int(len(ho)),
    holdout_by_line=metrics_lines, holdout_pooled=pooled,
    holdout_pooled_raw=pooled_raw, kappa=kappa, iqr_p_15=iqr15,
    season_bias=season_bias, bars=bars,
    split_grade=split_grade, split_bias_drift=split_bias_drift,
    transfer_pass=transfer_pass, gammas=gammas,
    normalizers=dict(lg_rate60_train=LG_RATE60_TRAIN, k_arena_games=K_ARENA_GAMES,
                     lg_ratio_holdout_mean=float(ho["lg_ratio"].mean()),
                     arena_offset_holdout_mean=float(ho["arena_offset"].mean())),
    exec_roi=dict(blend=roi_blend, model=roi_model),
    price_join=dict(frame_rows=int(len(frame)), matched=n_matched,
                    match_rate=float(n_matched / len(frame)),
                    team_resolved_collisions=n_team_resolved,
                    abbr_alias_resolved=n_alias_resolved,
                    ambiguous_dropped=n_ambig, miss_categories=miss_cat,
                    frame_rows_after_box_coverage=int((frame["et_date"] > box["date"].max()).sum()),
                    box_max_date=str(box["date"].max().date())),
    price_grade_k3={k: v for k, v in price_grade.items()},
    priced_slope_k3=price_grade["model_cal"]["slope"],
    population_slope=pooled["slope"],
    blend=dict(c_star=c_star, lb95=c_lb95, p_c_gt_0=p_c_pos, n=int(len(k3)),
               ll_at_c=ll_c, ll_cons=float(logloss(pc_, y)),
               ll_model=float(logloss(pm_, y)),
               boot_mean=float(boot_c.mean())),
    peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0,
)
with open(f"{OUT}/metrics.json", "w") as fh:
    json.dump(metrics, fh, indent=1, default=float)
ledger = dict(slot="nhl_blocked_shots", baseline_LL=price_grade["flat"]["logloss"],
              treatment_LL=price_grade["model_cal"]["logloss"], paired_SE=paired_se,
              slope_before=price_grade["flat"]["slope"],
              slope_after=price_grade["model_cal"]["slope"], verdict=verdict)
with open(f"{OUT}/kill_ledger_row.json", "w") as fh:
    json.dump(ledger, fh, indent=1)
fitted = dict(family="MOD-NHL-BLK-v2", registry_id="MOD-30",
              params_main=params_main_full, params_ctx=params_ctx_full,
              shipped_variant=shipped,
              gammas=gammas,
              betas_diag_not_applied={v: {str(L): dict(a=a, b=b)
                                          for L, (a, b) in betas_diag[v].items()}
                                      for v in betas_diag},
              normalizers=dict(lg_rate60_train=LG_RATE60_TRAIN,
                               k_arena_games=K_ARENA_GAMES),
              fold_params=fold_params,
              constants=dict(K_PRIOR_MIN=K_PRIOR_MIN, K_TOI_GAMES=K_TOI_GAMES,
                             K_SD_GAMES=K_SD_GAMES, K_OPP_GAMES=K_OPP_GAMES),
              pk_prior_coverage=float(n_pk_covered / len(box)),
              fit_window="date < 2025-10-01", holdout="date >= 2025-10-01")
with open(f"{OUT}/fitted_params.json", "w") as fh:
    json.dump(fitted, fh, indent=1, default=float)
print("VERDICT:", verdict)
print("peak RSS MB:", metrics["peak_rss_mb"])
print("kill ledger:", ledger)
