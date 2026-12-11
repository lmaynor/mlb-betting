"""MOD-BLK-v1 (MOD-15) — NBA blocks, from-scratch dedicated model (Dec 2, 2026).

Design: RUL-20261201-B Market 7. Target: blocks per opponent shot attempts (rim vs jumper channels conceptually), operationalized through the program's proven
count-family machinery (MOD-AST-v2 / MOD-DDTD-v1 form):

  rate_used = r_pop + s * (blk36_mu - r_pop)

with (s, alpha_base) estimated by Negative Binomial count likelihood on
the fit window ONLY (fit: game_date < 2024-10-01; holdout >= 2024-10-01).
Per-row dispersion alpha_eff adds the priors v2 posterior rate variance
exactly as in mod-ast-3pm-v2's alpha_eff_of. Exposure is integrated over
the full T2 minutes mixture (competitive / blowout / OT regimes plus the
foul branch, weights (1 - p_foul) on the three regimes) via Gauss-
Hermite quadrature per regime component, never point minutes.

Calibration: out-of-fold Beta (logit-linear) per line, fit on
fit-window rows only (5 game folds; (s, alpha) refit per training fold
set for the OOF raw probabilities), applied to the holdout.

Opponent context ablation: leak-safe opponent team FGA volume
(duck02 team aggregates, strictly prior games, shrunk toward the
fit-window league rate), multiplier exp(gamma * z) with gamma fit on
the fit window. Adopted only on a paired fit-window / holdout win
per the sibling protocol; reported either way.

Rim/jumper channel split: NOT built. Declared deviation, see
BUILD-REPORT.md (PBP uses ESPN ids that do not bridge to duck02 ids,
per the steals lane verified finding; priors_v2 carries no channel split).
Zero-inflation: ZINB vs NB compared by fit-window likelihood; adopted
only if the likelihood supports it (see fitted_params zinb block).

Price grade: backtest-frame/nba_prices_blocks.parquet joined on
duck_person_id + date, validated on realized block counts (AST build's
validated-join precedent). Blend witness restricted to k3 rows.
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
OUT = f"{BASE}/mod-blk-v1/outputs"
HOLDOUT_START = pd.Timestamp("2024-10-01")
LINES = [0.5, 1.5, 2.5]


def alpha_eff_of(alpha, rate_used, var_r, s):
    rel = np.clip((s ** 2) * var_r / np.clip(rate_used, 0.05, None) ** 2, 0.0, 0.50)
    return np.clip(alpha + rel, alpha, 0.65)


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


def kappa_count(y, mu, alpha):
    sd = np.sqrt(mu + alpha * mu ** 2)
    return float(np.mean(((y - mu) / sd) ** 2))


def nb_sf(mu, alpha, line):
    n = 1.0 / alpha
    return nbinom.sf(np.floor(line), n, n / (n + mu))


PI_HAT = 0.0
PI_SCALE = 1.0

def zinb_profile_pi(y, mu, ae):
    """Profile extra-zero probability pi at fixed (mu, alpha_eff)."""
    from scipy.stats import nbinom as _nb
    n = 1.0 / ae
    lp = _nb.logpmf(y, n, n / (n + mu))
    best = (float(np.sum(lp)), 0.0)
    is0 = (y == 0)
    for pi in np.arange(0.01, 0.301, 0.01):
        ll0 = np.log(pi + (1 - pi) * np.exp(lp[is0]))
        ll1 = np.log(1 - pi) + lp[~is0]
        v = float(ll0.sum() + ll1.sum())
        if v > best[0]:
            best = (v, float(pi))
    return best[1], best[0] - float(np.sum(lp))

GH_X, GH_W = hermegauss(9)
GH_W = GH_W / GH_W.sum()


def comps_of(df):
    pf = df["p_foul"].fillna(0.0).values
    keep = 1.0 - pf
    return [(df["w_competitive"].values * keep, df["mu_comp"].values, df["sd_comp"].values),
            (df["w_blowout"].values * keep, df["mu_blow"].values, df["sd_blow"].values),
            (df["w_ot"].values * keep, df["mu_ot"].values, df["sd_ot"].values),
            (pf, df["mu_foul"].values, df["sd_foul"].fillna(1.0).values)]


def p_over_mixture(rate36, comps, alpha, line):
    line = np.asarray(line, float)
    total = np.zeros(len(rate36))
    for w, mm, ss in comps:
        w = np.asarray(w, float)
        if np.all(w == 0):
            continue
        acc = np.zeros(len(rate36))
        for x, gw in zip(GH_X, GH_W):
            mins = np.clip(mm + ss * x, 0.25, None)
            acc += gw * nb_sf(rate36 * mins / 36.0, alpha, line)
        total += w * acc
    return total * PI_SCALE


def mu_mixture(rate36, comps):
    m = np.zeros(len(rate36))
    for w, mm, ss in comps:
        m = m + np.asarray(w, float) * np.asarray(mm, float)
    return rate36 * m / 36.0


def cluster_boot_se(diff, clusters, B=2000):
    df = pd.DataFrame({"d": diff, "c": clusters})
    g = df.groupby("c")["d"].agg(["sum", "count"])
    sums, cnts = g["sum"].values, g["count"].values
    G = len(sums)
    means = np.empty(B)
    for b in range(B):
        idx = RNG.integers(0, G, G)
        means[b] = sums[idx].sum() / cnts[idx].sum()
    return float(means.std(ddof=1)), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def grade_block(p, y):
    a, b = recal(p, y)
    return dict(logloss=logloss(p, y), slope=b, intercept=a,
                ece=ece_eqmass(p, y), bias=float(np.mean(p - y)),
                base_rate=float(np.mean(y)))


# ------------------------------------------------------------------ load
print("loading...", flush=True)
pg = pd.read_parquet(f"{BASE}/refit-program/duck02/player_game_repaired.parquet",
                     columns=["game_id", "person_id", "team_id", "opp_team_id",
                              "blk", "fga", "minutes", "minutes_official",
                              "opp_poss_on_floor"])
pri = pd.read_parquet(f"{BASE}/engine-build/tables/priors_v2_snapshots.parquet",
                      columns=["game_id", "person_id", "game_date", "blk36_mu",
                               "blk36_var", "last_update_date", "n_prior_games"])
t2 = pd.read_parquet(f"{BASE}/engine-build/tables/t2_minutes_mixture.parquet",
                     columns=["game_id", "person_id", "w_competitive", "w_blowout",
                              "w_ot", "mu_comp", "sd_comp", "mu_blow", "sd_blow",
                              "mu_ot", "sd_ot", "p_foul", "mu_foul", "sd_foul",
                              "exp_minutes", "in_quarantine"])
tg = pd.read_parquet(f"{BASE}/engine-build/tables/team_game.parquet",
                     columns=["game_id", "team_id", "game_date", "poss"])

ug = pg.merge(pri, on=["game_id", "person_id"], how="inner")
ug = ug.merge(t2, on=["game_id", "person_id"], how="inner")
n_universe_raw = len(ug)
print("player-game universe (pre-filter):", n_universe_raw)

n_quar = int(ug["in_quarantine"].fillna(False).sum())
ug = ug[~ug["in_quarantine"].fillna(False)].copy()
print(f"quarantine rows excluded: {n_quar}")

# leak-safe priors handling (MOD-DDTD-v1 precedent): drop snapshots whose
# last_update_date is not strictly before game_date, then assert.
mask = ug["last_update_date"].notna()
n_leak = int((ug.loc[mask, "last_update_date"] >= ug.loc[mask, "game_date"]).sum())
ug = ug[~(mask & (ug["last_update_date"] >= ug["game_date"]))].copy()
mask = ug["last_update_date"].notna()
assert (ug.loc[mask, "last_update_date"] < ug.loc[mask, "game_date"]).all()
print(f"priors snapshots dropped (last_update_date >= game_date): {n_leak}; <s assertion on retained: PASS")

ug["exposure"] = ug["minutes_official"].fillna(ug["minutes"])
ug = ug.sort_values(["game_date", "game_id", "person_id"]).reset_index(drop=True)
print("universe after filters:", len(ug),
      "dates:", ug["game_date"].min().date(), "to", ug["game_date"].max().date())

# --------------------------------------- opponent FGA proneness (leak-safe)
# team-game turnovers from duck02 player rows; possessions from team_game.
tt = pg.groupby(["game_id", "team_id"], as_index=False)["fga"].sum()
tt = tt.merge(tg, on=["game_id", "team_id"], how="inner")
tt = tt.sort_values(["team_id", "game_date", "game_id"]).reset_index(drop=True)
fit_tt = tt[tt["game_date"] < HOLDOUT_START]
league_rate_fit = float(fit_tt["fga"].sum() / fit_tt["poss"].sum())
print(f"fit-window league FGA rate per possession: {league_rate_fit:.4f}")
K_SHRINK = 1500.0
tt["cum_tov"] = tt.groupby("team_id")["fga"].cumsum() - tt["fga"]
tt["cum_poss"] = tt.groupby("team_id")["poss"].cumsum() - tt["poss"]
# strictly-prior-games only: the cumsum-minus-current above is per team in
# date order, so it uses earlier games only (same-date other games of the
# same team cannot exist). Shrink toward the fit-window league rate.
tt["opp_rate_shrunk"] = (tt["cum_tov"] + K_SHRINK * league_rate_fit) / (tt["cum_poss"] + K_SHRINK)
oppkey = tt.set_index(["game_id", "team_id"])["opp_rate_shrunk"]
ug["opp_tov_rate"] = [oppkey.get((g, t), league_rate_fit)
                      for g, t in zip(ug["game_id"].values, ug["opp_team_id"].values)]
ug["opp_z"] = np.log(ug["opp_tov_rate"].values / league_rate_fit)
print("opp_z describe:", pd.Series(ug["opp_z"]).describe().round(4).to_dict())

# -------------------------------------------------------------------- fit
ug_fit = ug[ug["game_date"] < HOLDOUT_START].copy()
ug_hold = ug[ug["game_date"] >= HOLDOUT_START].copy()
assert ug_fit["game_date"].max() < HOLDOUT_START <= ug_hold["game_date"].min()
print(f"<s split assertion: PASS (fit max {ug_fit['game_date'].max().date()} < "
      f"holdout min {ug_hold['game_date'].min().date()})")
F = ug_fit[(ug_fit["exposure"] > 0) & ug_fit["blk"].notna()].copy()
r_pop = float(np.average(F["blk36_mu"], weights=F["exposure"]))
print(f"r_pop (fit window, exposure-wtd mean of priors blk36_mu): {r_pop:.4f}")
y_fit = F["blk"].values.astype(float)
mu36_fit = F["blk36_mu"].values
var_fit = F["blk36_var"].values
exp_fit = F["exposure"].values
z_fit = F["opp_z"].values


def count_ll(s, alpha, gamma=0.0):
    rate = r_pop + s * (mu36_fit - r_pop)
    rate = rate * np.exp(gamma * z_fit)
    mu = np.clip(rate * exp_fit / 36.0, 1e-4, None)
    ae = alpha_eff_of(alpha, rate, var_fit, s)
    n = 1.0 / ae
    return float(np.sum(nbinom.logpmf(y_fit, n, n / (n + mu))))


def fit_s_alpha_xy(y, mu36, varr, expo, r_pop_l):
    def ll_of(s, alpha):
        rate = r_pop_l + s * (mu36 - r_pop_l)
        mu = np.clip(rate * expo / 36.0, 1e-4, None)
        ae = alpha_eff_of(alpha, rate, varr, s)
        n = 1.0 / ae
        return float(np.sum(nbinom.logpmf(y, n, n / (n + mu))))

    s_grid = np.round(np.arange(0.20, 1.001, 0.025), 3)
    a_grid = np.round(np.arange(0.02, 0.401, 0.02), 3)
    best = (-np.inf, None, None)
    for a in a_grid:
        lls = [ll_of(s, a) for s in s_grid]
        i = int(np.argmax(lls))
        if lls[i] > best[0]:
            best = (lls[i], float(s_grid[i]), float(a))
    # local refine
    _, s0, a0 = best
    for a in np.round(np.arange(max(0.005, a0 - 0.02), a0 + 0.0201, 0.005), 3):
        for s in np.round(np.arange(max(0.05, s0 - 0.025), s0 + 0.0251, 0.005), 3):
            v = ll_of(float(s), float(a))
            if v > best[0]:
                best = (v, float(s), float(a))
    return best[1], best[2], best[0]


print("fitting (s, alpha) on fit window...", flush=True)
s_hat, alpha_hat, ll_hat = fit_s_alpha_xy(y_fit, mu36_fit, var_fit, exp_fit, r_pop)
print(f"s_hat={s_hat}  alpha_base={alpha_hat}  fit LL={ll_hat:.1f}  (ruling prior guess for alpha was ~0.14)")

# gamma for opponent FGA multiplier, fit on fit window with (s, alpha) fixed
def fit_gamma_xy(y, mu36, varr, expo, z, r_pop_l, s, alpha):
    def ll_g(g):
        rate = (r_pop_l + s * (mu36 - r_pop_l)) * np.exp(g * z)
        mu = np.clip(rate * expo / 36.0, 1e-4, None)
        ae = alpha_eff_of(alpha, rate, varr, s)
        n = 1.0 / ae
        return float(np.sum(nbinom.logpmf(y, n, n / (n + mu))))

    g_grid = np.round(np.arange(-1.5, 1.501, 0.1), 2)
    g_lls = [ll_g(g) for g in g_grid]
    g_hat = float(g_grid[int(np.argmax(g_lls))])
    best = max(g_lls)
    for g in np.round(np.arange(g_hat - 0.1, g_hat + 0.1001, 0.02), 2):
        v = ll_g(float(g))
        if v > best:
            best = v
            g_hat = float(g)
    return g_hat, best - ll_g(0.0)


gamma_hat, gamma_ll_gain = fit_gamma_xy(y_fit, mu36_fit, var_fit, exp_fit, z_fit,
                                        r_pop, s_hat, alpha_hat)
print(f"gamma_hat (opp FGA multiplier, fit window): {gamma_hat}  LL gain vs gamma=0: "
      f"{gamma_ll_gain:.1f}")
alpha_profile = {str(a): count_ll(s_hat, a, 0.0)
                 for a in [0.005, 0.01, 0.025, 0.05, 0.08, 0.11, 0.14, 0.20, 0.30]}
print("alpha profile at s_hat (fit LL):", {k: round(v, 1) for k, v in alpha_profile.items()})

# ------------------------------------------- zero-inflation decision
_rate_full = (r_pop + s_hat * (mu36_fit - r_pop)) * np.exp(gamma_hat * z_fit)
_mu_full = np.clip(_rate_full * exp_fit / 36.0, 1e-4, None)
_ae_full = alpha_eff_of(alpha_hat, _rate_full, var_fit, s_hat)
pi_hat, pi_gain = zinb_profile_pi(y_fit, _mu_full, _ae_full)
ZINB_ADOPTED = bool(pi_gain > 10.0)
if ZINB_ADOPTED:
    PI_HAT = pi_hat
    PI_SCALE = 1.0 - pi_hat
print(f"ZINB profile: pi_hat={pi_hat} fit LL gain vs NB={pi_gain:.1f} adopted={ZINB_ADOPTED} (rule: gain > 10)")

# ------------------------------------------------- OOF Beta calibration
print("OOF calibration (5 game folds, per line)...", flush=True)
pop_fit = ug_fit[ug_fit["exp_minutes"] >= 20].copy().reset_index(drop=True)
games = pop_fit["game_id"].unique()
RNG.shuffle(games)
fold_of = {g: i % 5 for i, g in enumerate(games)}
pop_fit["fold"] = pop_fit["game_id"].map(fold_of)
F_all = ug_fit[(ug_fit["exposure"] > 0) & ug_fit["blk"].notna()].copy()
F_all["fold"] = F_all["game_id"].map({g: i % 5 for i, g in enumerate(games)}).fillna(0).astype(int)
oof = {L: np.full(len(pop_fit), np.nan) for L in LINES}
oof_g = {L: np.full(len(pop_fit), np.nan) for L in LINES}
for k in range(5):
    tr = F_all[F_all["fold"] != k]
    r_pop_k = float(np.average(tr["blk36_mu"], weights=tr["exposure"]))
    s_k, a_k, _ = fit_s_alpha_xy(tr["blk"].values.astype(float), tr["blk36_mu"].values,
                                 tr["blk36_var"].values, tr["exposure"].values, r_pop_k)
    g_k, _ = fit_gamma_xy(tr["blk"].values.astype(float), tr["blk36_mu"].values,
                          tr["blk36_var"].values, tr["exposure"].values,
                          tr["opp_z"].values, r_pop_k, s_k, a_k)
    if ZINB_ADOPTED:
        _tr = tr
        _rt = (r_pop_k + s_k * (_tr["blk36_mu"].values - r_pop_k)) * np.exp(g_k * _tr["opp_z"].values)
        _mu_t = np.clip(_rt * _tr["exposure"].values / 36.0, 1e-4, None)
        _ae_t = alpha_eff_of(a_k, _rt, _tr["blk36_var"].values, s_k)
        _pi_k, _ = zinb_profile_pi(_tr["blk"].values.astype(float), _mu_t, _ae_t)
        globals()["PI_SCALE"] = 1.0 - _pi_k
    te = pop_fit[pop_fit["fold"] == k]
    rate = r_pop_k + s_k * (te["blk36_mu"].values - r_pop_k)
    ae = alpha_eff_of(a_k, rate, te["blk36_var"].values, s_k)
    rate_g = rate * np.exp(g_k * te["opp_z"].values)
    ae_g = alpha_eff_of(a_k, rate_g, te["blk36_var"].values, s_k)
    comps = comps_of(te)
    idx = te.index.values
    pos = pop_fit.index.get_indexer(idx)
    for L in LINES:
        oof[L][pos] = p_over_mixture(rate, comps, ae, L)
        oof_g[L][pos] = p_over_mixture(rate_g, comps, ae_g, L)
    print(f"  fold {k}: s={s_k} alpha={a_k} gamma={g_k} rows={len(te)}", flush=True)
# one Beta per line per variant: each shipped variant is graded with its
# own calibration, fit on its own OOF predictions (fit window only)
beta = {"main": {}, "gamma": {}}
for L in LINES:
    yv = (pop_fit["blk"].values > L).astype(float)
    for var, src in [("main", oof), ("gamma", oof_g)]:
        a_b, b_b = recal(src[L], yv)
        beta[var][L] = {"a": a_b, "b": b_b}
    print(f"  Beta cal line {L}: main a={beta['main'][L]['a']:.3f} b={beta['main'][L]['b']:.3f} | "
          f"gamma a={beta['gamma'][L]['a']:.3f} b={beta['gamma'][L]['b']:.3f}")


def apply_beta(p, L, variant="main"):
    bb = beta[variant][L]
    return clip(1 / (1 + np.exp(-(bb["a"] + bb["b"] * logit(p)))))


def cal_line_for(line):
    if line in LINES:
        return line
    if line == 0.0:
        return 0.5
    if line in (1.0, 2.0):
        return line + 0.5
    return 2.5  # 3.5 and anything higher: nearest fitted line (n tiny)


globals()["PI_SCALE"] = (1.0 - PI_HAT) if ZINB_ADOPTED else 1.0
PI_SCALE = globals()["PI_SCALE"]

# ------------------------------------------- holdout population grading
print("grading holdout population...", flush=True)
H = ug_hold[ug_hold["exp_minutes"] >= 20].copy().reset_index(drop=True)
rate_h = r_pop + s_hat * (H["blk36_mu"].values - r_pop)
ae_h = alpha_eff_of(alpha_hat, rate_h, H["blk36_var"].values, s_hat)
comps_h = comps_of(H)
mu_h = mu_mixture(rate_h, comps_h)
rate_h_g = rate_h * np.exp(gamma_hat * H["opp_z"].values)
ae_h_g = alpha_eff_of(alpha_hat, rate_h_g, H["blk36_var"].values, s_hat)
y_cnt = H["blk"].values.astype(float)

pop_rows = []
pop_grade = {}
for L in LINES:
    yv = (y_cnt > L).astype(float)
    p_raw = p_over_mixture(rate_h, comps_h, ae_h, L)
    p_cal = apply_beta(p_raw, L)
    p_g = p_over_mixture(rate_h_g, comps_h, ae_h_g, L)
    p_g_cal = apply_beta(p_g, L, variant="gamma")
    pop_grade[str(L)] = {"raw": grade_block(p_raw, yv), "cal": grade_block(p_cal, yv),
                         "abl_gamma_cal": grade_block(p_g_cal, yv)}
    d = ll_rows(p_g_cal, yv) - ll_rows(p_cal, yv)
    se, lo, hi = cluster_boot_se(d, H["game_id"].values)
    pop_grade[str(L)]["abl_paired"] = dict(mean_diff=float(d.mean()), se=se, ci=[lo, hi])
    part = pd.DataFrame({"game_id": H["game_id"].values, "person_id": H["person_id"].values,
                         "game_date": H["game_date"].values, "line": L, "blk": y_cnt,
                         "y_over": yv, "mu": mu_h, "alpha_eff": ae_h,
                         "p_raw": p_raw, "p_cal": p_cal, "p_cal_gamma": p_g_cal,
                         "opp_z": H["opp_z"].values})
    pop_rows.append(part)
    print(f"  line {L}: raw LL {pop_grade[str(L)]['raw']['logloss']:.4f} "
          f"cal LL {pop_grade[str(L)]['cal']['logloss']:.4f} "
          f"cal ECE {pop_grade[str(L)]['cal']['ece']:.4f} "
          f"cal slope {pop_grade[str(L)]['cal']['slope']:.3f}", flush=True)

graded = pd.concat(pop_rows, ignore_index=True)
pooled_cal = grade_block(graded["p_cal"].values, graded["y_over"].values)
pooled_raw = grade_block(graded["p_raw"].values, graded["y_over"].values)
pooled_g = grade_block(graded["p_cal_gamma"].values, graded["y_over"].values)
d_pool = ll_rows(graded["p_cal_gamma"].values, graded["y_over"].values) - \
         ll_rows(graded["p_cal"].values, graded["y_over"].values)
se_p, lo_p, hi_p = cluster_boot_se(d_pool, graded["game_id"].values)
ablation = {"gamma_hat": gamma_hat,
            "fit_ll_gain": float(gamma_ll_gain),
            "holdout_pooled_ll_main": pooled_cal["logloss"],
            "holdout_pooled_ll_gamma": pooled_g["logloss"],
            "paired_diff_gamma_minus_main": float(d_pool.mean()),
            "paired_se": se_p, "ci": [lo_p, hi_p],
            "adopted": bool(d_pool.mean() < -1.96 * se_p)}
print("opponent-FGA ablation:", json.dumps(ablation, default=str))
ship_col = "p_cal_gamma" if ablation["adopted"] else "p_cal"
graded["p_ship"] = graded[ship_col]
pooled_ship = grade_block(graded["p_ship"].values, graded["y_over"].values)
_g05 = graded[graded["line"] == 0.5]
iqr_variants = {c: float(np.percentile(_g05[c], 75) - np.percentile(_g05[c], 25))
                for c in ["p_raw", "p_cal", "p_cal_gamma"]}
graded["season_start_yr"] = np.where(graded["game_date"].dt.month >= 10,
                                     graded["game_date"].dt.year,
                                     graded["game_date"].dt.year - 1)
bias_by_season = {str(int(k)): float(v)
                  for k, v in (graded["p_ship"] - graded["y_over"]).groupby(
                      graded["season_start_yr"]).mean().items()}
print("IQR variants @0.5:", iqr_variants, "| ship bias by season:", bias_by_season)
kap = kappa_count(y_cnt, mu_h, ae_h)
iqr_05 = float(np.percentile(graded.loc[graded["line"] == 0.5, "p_ship"], 75) -
               np.percentile(graded.loc[graded["line"] == 0.5, "p_ship"], 25))
print(f"kappa={kap:.3f}  IQR(p_ship @0.5)={iqr_05:.3f}  pooled ship grade: {pooled_ship}")

# ------------------------------------------------------------- priced join
print("priced join...", flush=True)
priced = pd.read_parquet(f"{BASE}/backtest-frame/nba_prices_blocks.parquet")
n_priced_all = len(priced)
priced = priced[priced["duck_person_id"].notna() & priced["realized"].notna()].copy()
priced["duck_person_id"] = priced["duck_person_id"].astype(int)
priced["et_date"] = pd.to_datetime(priced["et_date"])
n_priced_elig = len(priced)
uni = ug[["person_id", "game_date", "game_id", "blk"]].copy()
uni = uni.rename(columns={"blk": "blk_check"})
priced["rid"] = np.arange(len(priced))
matched = None
matched_rids = set()
join_by_shift = {}
for shift in [0, -1, 1]:
    rem = priced[~priced["rid"].isin(matched_rids)]
    if len(rem) == 0:
        break
    cand = rem.copy()
    cand["join_date"] = cand["et_date"] + pd.Timedelta(days=shift)
    m = cand.merge(uni, left_on=["join_date", "duck_person_id"],
                   right_on=["game_date", "person_id"], how="inner",
                   suffixes=("", "_u"))
    m = m[m["realized"] == m["blk_check"]]
    amb = m.groupby("rid")["person_id"].nunique()
    m = m[m["rid"].isin(amb[amb == 1].index)]
    m["join_shift"] = shift
    join_by_shift[shift] = int(len(m))
    matched = m if matched is None else pd.concat([matched, m])
    matched_rids = set(matched["rid"])
join_rate = len(matched) / n_priced_elig
print(f"priced join: {len(matched)}/{n_priced_elig} eligible = {join_rate:.3f}; by shift {join_by_shift}; "
      f"frame total {n_priced_all}")

inputs = ug.set_index(["game_id", "person_id"])
J = matched.copy()
keys = list(zip(J["game_id"].values, J["person_id"].values))
for col in ["blk36_mu", "blk36_var", "w_competitive", "w_blowout", "w_ot",
            "mu_comp", "sd_comp", "mu_blow", "sd_blow", "mu_ot", "sd_ot",
            "p_foul", "mu_foul", "sd_foul", "exp_minutes", "opp_z"]:
    J[col] = inputs[col].reindex(keys).values
assert J["blk36_mu"].notna().all()
J["over"] = (J["realized"].values > J["line"].values).astype(float)
rate_j = r_pop + s_hat * (J["blk36_mu"].values - r_pop)
ae_j = alpha_eff_of(alpha_hat, rate_j, J["blk36_var"].values, s_hat)
comps_j = comps_of(J)
J["p_raw"] = p_over_mixture(rate_j, comps_j, ae_j, J["line"].values)
if ablation["adopted"]:
    rate_jg = rate_j * np.exp(gamma_hat * J["opp_z"].values)
    ae_jg = alpha_eff_of(alpha_hat, rate_jg, J["blk36_var"].values, s_hat)
    J["p_raw"] = p_over_mixture(rate_jg, comps_j, ae_jg, J["line"].values)
ship_variant = "gamma" if ablation["adopted"] else "main"
J["p_cal"] = np.array([apply_beta(p, cal_line_for(l), variant=ship_variant)
                       for p, l in zip(J["p_raw"].values, J["line"].values)])
# flat-prior baseline: everyone's rate = r_pop (the artifact this lane replaces)
rate_flat = np.full(len(J), r_pop)
ae_flat = alpha_eff_of(alpha_hat, rate_flat, J["blk36_var"].values, 0.0)
J["p_flat"] = p_over_mixture(rate_flat, comps_j, ae_flat, J["line"].values)
J.to_parquet(f"{OUT}/joined_priced_rows.parquet", index=False)

JH = J[J["game_date"] >= HOLDOUT_START].copy()
print(f"priced holdout rows: {len(JH)} (k3: {int(JH['k3'].sum())})")
y_j = JH["over"].values
priced_grade = {"all": {"model_raw": grade_block(JH["p_raw"].values, y_j),
                        "model_cal": grade_block(JH["p_cal"].values, y_j),
                        "consensus": grade_block(JH["cons_p_over"].values, y_j),
                        "flat_prior": grade_block(JH["p_flat"].values, y_j),
                        "n": int(len(JH))}}

# ---------------------------------------------------------- blend witness
K = JH[JH["k3"]].copy()
y_k = K["over"].values
pc, pm = K["cons_p_over"].values, K["p_cal"].values
cs = np.round(np.arange(0, 1.001, 0.01), 2)
lls_c = [logloss((1 - c) * pc + c * pm, y_k) for c in cs]
c_star = float(cs[int(np.argmin(lls_c))])
cl = K["event_id"].values
uniq, inv = np.unique(cl, return_inverse=True)
order = np.argsort(inv, kind="stable")
counts = np.bincount(inv)
starts = np.concatenate([[0], np.cumsum(counts)])
pc_o, pm_o, y_o = pc[order], pm[order], y_k[order]
slices = np.split(np.arange(len(y_o)), starts[1:-1])
G = len(uniq)
boot_cs = np.empty(1000)
for b in range(1000):
    sel = RNG.integers(0, G, G)
    take = np.concatenate([slices[g] for g in sel])
    pb, mb, yb = pc_o[take], pm_o[take], y_o[take]
    llb = [logloss((1 - c) * pb + c * mb, yb) for c in cs]
    boot_cs[b] = float(cs[int(np.argmin(llb))])
blend = {"n_k3_holdout": int(len(K)), "c_star": c_star,
         "p_cstar_gt_0": float(np.mean(boot_cs > 0)),
         "boot_cstar_mean": float(boot_cs.mean()),
         "ll_at_cstar": float(np.min(lls_c)), "ll_cons": logloss(pc, y_k),
         "ll_model_cal": logloss(pm, y_k)}
priced_grade["k3"] = {"model_cal": grade_block(pm, y_k),
                      "consensus": grade_block(pc, y_k), "n": int(len(K))}
print("blend witness:", json.dumps(blend, default=str))

# paired ledger numbers on the k3 holdout set: flat prior vs shipped model
d_led = ll_rows(K["p_cal"].values, y_k) - ll_rows(K["p_flat"].values, y_k)
se_l, lo_l, hi_l = cluster_boot_se(d_led, cl)
slope_flat = recal(K["p_flat"].values, y_k)[1]
slope_ship = recal(K["p_cal"].values, y_k)[1]

# ------------------------------------------------------------------- bars
bars = {
    "ece": {"threshold": "< 0.028", "value": pooled_ship["ece"],
            "pass": bool(pooled_ship["ece"] < 0.028)},
    "slope": {"threshold": "[0.85, 1.15]", "value": pooled_ship["slope"],
              "pass": bool(0.85 <= pooled_ship["slope"] <= 1.15)},
    "bias": {"threshold": "|bias| < 1.25pp", "value": pooled_ship["bias"],
             "pass": bool(abs(pooled_ship["bias"]) < 0.0125)},
    "dispersion_iqr_05": {"threshold": ">= 0.16", "value": iqr_05,
                          "pass": bool(iqr_05 >= 0.16)},
    "blend": {"threshold": "c* >= 0.15, P(c*>0) >= 0.90, n >= 500",
              "c_star": blend["c_star"], "p_gt_0": blend["p_cstar_gt_0"],
              "n": blend["n_k3_holdout"],
              "pass": bool(blend["c_star"] >= 0.15 and blend["p_cstar_gt_0"] >= 0.90
                           and blend["n_k3_holdout"] >= 500)},
}
prob_pass = all(bars[k]["pass"] for k in ["ece", "slope", "bias", "dispersion_iqr_05"])
if prob_pass and bars["blend"]["pass"]:
    verdict = "PASS"
elif prob_pass or bars["blend"]["pass"]:
    verdict = "PARTIAL"
else:
    verdict = "KILL"
print("bars:", json.dumps(bars, default=str))
print("verdict:", verdict)

# ---------------------------------------------------------------- outputs
fitted = {"family": "MOD-BLK-v1", "registry_id": "MOD-15",
          "r_pop": r_pop, "s_hat": s_hat, "alpha_base": alpha_hat,
          "alpha_profile_fit_ll": alpha_profile,
          "mean_alpha_eff_holdout": float(ae_h_g.mean() if ablation["adopted"] else ae_h.mean()),
          "beta_cal": {var: {str(k): v for k, v in d.items()} for var, d in beta.items()},
          "gamma_opp_fga": gamma_hat, "gamma_adopted": ablation["adopted"],
          "zinb": {"pi_hat": pi_hat, "fit_ll_gain_vs_nb": float(pi_gain), "adopted": ZINB_ADOPTED, "rule": "adopt if fit-window LL gain > 10 at NB optimum (s, alpha, gamma)"},
          "league_fga_rate_fit": league_rate_fit, "k_shrink_poss": K_SHRINK,
          "fit_window": "game_date < 2024-10-01", "holdout": "game_date >= 2024-10-01",
          "n_fit_rows": int(len(F)), "n_holdout_pop": int(len(H))}
with open(f"{OUT}/fitted_params.json", "w") as f:
    json.dump(fitted, f, indent=1, default=str)

metrics = {"fitted": fitted, "population_grade": pop_grade,
           "population_pooled": {"raw": pooled_raw, "cal": pooled_cal,
                                 "ship": pooled_ship, "ship_variant": ship_col,
                                 "kappa": kap, "iqr_p_ship_L05": iqr_05,
                                 "iqr_variants_L05": iqr_variants,
                                 "bias_by_season_ship_pp": {k: 100 * v for k, v in bias_by_season.items()},
                                 "n_player_games": int(len(H)),
                                 "n_rows_pooled": int(len(graded))},
           "ablation_opp_fga": ablation,
           "join": {"frame_rows": n_priced_all, "eligible_rows": n_priced_elig,
                    "joined": int(len(matched)), "join_rate": join_rate,
                    "by_shift": join_by_shift},
           "priced_grade": priced_grade, "blend_witness": blend,
           "ledger_paired": {"mean_diff_cal_minus_flat": float(d_led.mean()),
                             "se": se_l, "ci": [lo_l, hi_l]},
           "bars": bars, "verdict": verdict,
           "universe": {"rows_pre_filter": int(n_universe_raw),
                        "quarantine_excluded": n_quar, "leak_dropped": n_leak,
                        "rows": int(len(ug))}}
with open(f"{OUT}/metrics.json", "w") as f:
    json.dump(metrics, f, indent=1, default=str)

ledger = {"slot": "blocks", "baseline_LL": float(logloss(K["p_flat"].values, y_k)),
          "treatment_LL": float(logloss(K["p_cal"].values, y_k)),
          "paired_SE": se_l, "slope_before": float(slope_flat),
          "slope_after": float(slope_ship), "verdict": verdict}
with open(f"{OUT}/kill_ledger_row.json", "w") as f:
    json.dump(ledger, f, indent=1, default=str)

graded["p_ship"] = graded[ship_col]
graded.to_parquet(f"{OUT}/graded_rows.parquet", index=False)
print("wrote metrics.json, fitted_params.json, kill_ledger_row.json, graded_rows.parquet, joined_priced_rows.parquet")
print(f"peak RSS MB: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f}")
