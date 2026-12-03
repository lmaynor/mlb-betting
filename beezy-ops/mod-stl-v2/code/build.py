"""MOD-STL-v2 (MOD-28) — NBA steals refit, Dec 3, 2026.

Registry: MOD-28. Parent: MOD-14 / mod-stl-v1 (PARTIAL, Dec 2, 2026).
Same holdout (game_date >= 2024-10-01), same five pre-registered bars,
same machinery (T2 minutes mixture, NB count family, opponent-TOV
context, per-line OOF Beta calibration, K>=3 blend witness). Exactly
two repairs, aimed at v1's two failed bars and nothing else:

REPAIR 1 (bias -1.65pp vs the 1.25pp cap; a stable era level drift
present in the raw model in both holdout seasons): a causal
walk-forward level recalibration layered on the shipped static
probabilities. The holdout is processed in calendar-month blocks; for
each block and each line, a single logit intercept delta is fit on
STRICTLY PRIOR holdout player-games only (their static shipped
probabilities vs realized outcomes), shrunk toward zero by
n/(n + 2000), clipped to [-0.6, 0.6]. The first block has no prior
holdout data and gets delta = 0. No holdout outcome is ever used to
predict its own or an earlier game; this is the causal form of v1's
named fix ("roll the fit window forward"), and it is how the model
would actually run live. Static (v1-form) grades are computed and
reported alongside for every bar.

REPAIR 2 (dispersion audit IQR 0.134 at line 0.5 vs the 0.14 floor;
v1's global spread shrink s = 0.50, fit by count likelihood over ALL
fit rows, compresses the well-measured regulars the audit grades):
the scalar shrink becomes a per-player shrink driven by the amount
of evidence behind each prior,
    s_i = s_max * n_prior_i / (n_prior_i + k),
with (s_max, k) fit by the SAME Negative Binomial count likelihood on
the SAME fit window (all exposure > 0 rows), jointly with alpha. The
constant-shrink case is nested in the grid (k = 0 gives s_i = s_max
for every row), so the fit window itself decides whether the
differentiation earns anything. Well-measured players (large
n_prior) keep more of their spread; thin priors shrink harder.

Everything else is v1, unchanged: data, splits, leak rules, opponent
context form and adoption rule, Beta calibration procedure, priced
join, blend witness procedure, bar thresholds.
"""
import json
import resource
import numpy as np
import pandas as pd
from scipy.stats import nbinom
from scipy.optimize import minimize, minimize_scalar
from numpy.polynomial.hermite_e import hermegauss

RNG = np.random.default_rng(20261202)
BASE = "/home/hatch/workspace/beezy"
OUT = f"{BASE}/mod-stl-v2/outputs"
V1OUT = f"{BASE}/mod-stl-v1/outputs"
HOLDOUT_START = pd.Timestamp("2024-10-01")
LINES = [0.5, 1.5, 2.5]
WF_K_SHRINK = 2000.0     # pre-declared: walk-forward delta shrinkage
WF_CLIP = 0.6            # pre-declared: |delta| cap on the logit scale


def alpha_eff_of(alpha, rate_used, var_r, s):
    rel = np.clip((np.asarray(s) ** 2) * var_r / np.clip(rate_used, 0.05, None) ** 2, 0.0, 0.50)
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
    return total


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


def shrink_of(n_prior, s_max, k):
    """Per-player shrink. k = 0 nests v1's constant shrink exactly."""
    n = np.asarray(n_prior, float)
    if k == 0:
        return np.full(len(n), float(s_max))
    return float(s_max) * n / (n + float(k))


# ------------------------------------------------------------------ load
print("loading...", flush=True)
pg = pd.read_parquet(f"{BASE}/refit-program/duck02/player_game_repaired.parquet",
                     columns=["game_id", "person_id", "team_id", "opp_team_id",
                              "stl", "tov", "minutes", "minutes_official",
                              "opp_poss_on_floor"])
pri = pd.read_parquet(f"{BASE}/engine-build/tables/priors_v2_snapshots.parquet",
                      columns=["game_id", "person_id", "game_date", "stl36_mu",
                               "stl36_var", "last_update_date", "n_prior_games"])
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

# --------------------------------------- opponent TOV proneness (leak-safe, v1 form)
tt = pg.groupby(["game_id", "team_id"], as_index=False)["tov"].sum()
tt = tt.merge(tg, on=["game_id", "team_id"], how="inner")
tt = tt.sort_values(["team_id", "game_date", "game_id"]).reset_index(drop=True)
fit_tt = tt[tt["game_date"] < HOLDOUT_START]
league_rate_fit = float(fit_tt["tov"].sum() / fit_tt["poss"].sum())
print(f"fit-window league TOV rate per possession: {league_rate_fit:.4f}")
K_SHRINK = 1500.0
tt["cum_tov"] = tt.groupby("team_id")["tov"].cumsum() - tt["tov"]
tt["cum_poss"] = tt.groupby("team_id")["poss"].cumsum() - tt["poss"]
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
F = ug_fit[(ug_fit["exposure"] > 0) & ug_fit["stl"].notna()].copy()
r_pop = float(np.average(F["stl36_mu"], weights=F["exposure"]))
print(f"r_pop (fit window, exposure-wtd mean of priors stl36_mu): {r_pop:.4f}")
y_fit = F["stl"].values.astype(float)
mu36_fit = F["stl36_mu"].values
var_fit = F["stl36_var"].values
exp_fit = F["exposure"].values
z_fit = F["opp_z"].values
npr_fit = F["n_prior_games"].values.astype(float)


def count_ll_rows(y, mu36, varr, expo, r_pop_l, s_arr, alpha, gamma=0.0, z=None):
    rate = r_pop_l + s_arr * (mu36 - r_pop_l)
    if gamma != 0.0:
        rate = rate * np.exp(gamma * z)
    mu = np.clip(rate * expo / 36.0, 1e-4, None)
    ae = alpha_eff_of(alpha, rate, varr, s_arr)
    n = 1.0 / ae
    return float(np.sum(nbinom.logpmf(y, n, n / (n + mu))))


def fit_shrink_alpha(y, mu36, varr, expo, npr, r_pop_l, allow_k=True):
    """Joint (s_max, k, alpha) by NB count LL. allow_k=False forces the
    v1 constant shrink (k = 0). Two-stage grid + local refine, v1 style."""
    def ll_of(s_max, k, alpha):
        return count_ll_rows(y, mu36, varr, expo, r_pop_l,
                             shrink_of(npr, s_max, k), alpha)

    ks = [0.0, 10.0, 20.0, 40.0, 80.0, 160.0, 320.0] if allow_k else [0.0]
    sm_grid = np.round(np.arange(0.40, 1.201, 0.05), 3)
    a_grid = np.round(np.arange(0.02, 0.401, 0.02), 3)
    per_k = {}
    for k in ks:
        bk = (-np.inf, None, None)
        for a in a_grid:
            v = ll_of(0.6, k, float(a))
            if v > bk[0]:
                bk = (v, 0.6, float(a))
        for s in sm_grid:
            v = ll_of(float(s), k, bk[2])
            if v > bk[0]:
                bk = (v, float(s), bk[2])
        # local refine around this k's own coarse best
        _, s0, a0 = bk
        for a in np.round(np.arange(max(0.005, a0 - 0.02), a0 + 0.0201, 0.005), 3):
            for s in np.round(np.arange(max(0.05, s0 - 0.05), s0 + 0.0501, 0.005), 3):
                v = ll_of(float(s), k, float(a))
                if v > bk[0]:
                    bk = (v, float(s), float(a))
        per_k[k] = bk
    k0 = max(per_k, key=lambda kk: per_k[kk][0])
    v, s0, a0 = per_k[k0]
    return s0, k0, a0, v


def fit_gamma_rows(y, mu36, varr, expo, z, npr, r_pop_l, s_max, k, alpha):
    s_arr = shrink_of(npr, s_max, k)

    def ll_g(g):
        return count_ll_rows(y, mu36, varr, expo, r_pop_l, s_arr, alpha, g, z)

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


print("fitting v2 (s_max, k, alpha) on fit window...", flush=True)
smax_hat, k_hat, alpha_hat, ll_hat = fit_shrink_alpha(y_fit, mu36_fit, var_fit,
                                                      exp_fit, npr_fit, r_pop)
s_fit_arr = shrink_of(npr_fit, smax_hat, k_hat)
print(f"s_max={smax_hat}  k={k_hat}  alpha_base={alpha_hat}  fit LL={ll_hat:.1f}")
print(f"  implied shrink on fit rows: mean {s_fit_arr.mean():.3f}; "
      f"exp>=20 rows mean {shrink_of(F.loc[F['exp_minutes'] >= 20, 'n_prior_games'].values, smax_hat, k_hat).mean():.3f}")

print("fitting v1-form (constant shrink) on fit window for reproduction...", flush=True)
s_v1, _, alpha_v1, ll_v1 = fit_shrink_alpha(y_fit, mu36_fit, var_fit, exp_fit,
                                            npr_fit, r_pop, allow_k=False)
print(f"v1-form refit: s={s_v1}  alpha={alpha_v1}  fit LL={ll_v1:.1f} "
      f"(v1 published: s=0.500, alpha=0.025)")

gamma_hat, gamma_ll_gain = fit_gamma_rows(y_fit, mu36_fit, var_fit, exp_fit, z_fit,
                                          npr_fit, r_pop, smax_hat, k_hat, alpha_hat)
print(f"gamma_hat (opp TOV multiplier, v2 shrink): {gamma_hat}  LL gain vs gamma=0: {gamma_ll_gain:.1f}")
gamma_v1, gamma_v1_gain = fit_gamma_rows(y_fit, mu36_fit, var_fit, exp_fit, z_fit,
                                         npr_fit, r_pop, s_v1, 0.0, alpha_v1)
print(f"gamma_hat (v1-form): {gamma_v1}  LL gain: {gamma_v1_gain:.1f} (v1 published: 0.76)")

# ------------------------------------------------- OOF Beta calibration (v2 form)
print("OOF calibration (5 game folds, per line, v2 shrink form)...", flush=True)
pop_fit = ug_fit[ug_fit["exp_minutes"] >= 20].copy().reset_index(drop=True)
games = pop_fit["game_id"].unique()
RNG.shuffle(games)
fold_of = {g: i % 5 for i, g in enumerate(games)}
pop_fit["fold"] = pop_fit["game_id"].map(fold_of)
F_all = ug_fit[(ug_fit["exposure"] > 0) & ug_fit["stl"].notna()].copy()
F_all["fold"] = F_all["game_id"].map({g: i % 5 for i, g in enumerate(games)}).fillna(0).astype(int)
oof = {L: np.full(len(pop_fit), np.nan) for L in LINES}
oof_g = {L: np.full(len(pop_fit), np.nan) for L in LINES}
fold_fits = []
for kk in range(5):
    tr = F_all[F_all["fold"] != kk]
    r_pop_k = float(np.average(tr["stl36_mu"], weights=tr["exposure"]))
    sm_k, k_k, a_k, _ = fit_shrink_alpha(tr["stl"].values.astype(float), tr["stl36_mu"].values,
                                         tr["stl36_var"].values, tr["exposure"].values,
                                         tr["n_prior_games"].values.astype(float), r_pop_k)
    g_k, _ = fit_gamma_rows(tr["stl"].values.astype(float), tr["stl36_mu"].values,
                            tr["stl36_var"].values, tr["exposure"].values,
                            tr["opp_z"].values, tr["n_prior_games"].values.astype(float),
                            r_pop_k, sm_k, k_k, a_k)
    fold_fits.append(dict(fold=kk, s_max=sm_k, k=k_k, alpha=a_k, gamma=g_k))
    te = pop_fit[pop_fit["fold"] == kk]
    s_te = shrink_of(te["n_prior_games"].values, sm_k, k_k)
    rate = r_pop_k + s_te * (te["stl36_mu"].values - r_pop_k)
    ae = alpha_eff_of(a_k, rate, te["stl36_var"].values, s_te)
    rate_g = rate * np.exp(g_k * te["opp_z"].values)
    ae_g = alpha_eff_of(a_k, rate_g, te["stl36_var"].values, s_te)
    comps = comps_of(te)
    pos = pop_fit.index.get_indexer(te.index.values)
    for L in LINES:
        oof[L][pos] = p_over_mixture(rate, comps, ae, L)
        oof_g[L][pos] = p_over_mixture(rate_g, comps, ae_g, L)
    print(f"  fold {kk}: s_max={sm_k} k={k_k} alpha={a_k} gamma={g_k} rows={len(te)}", flush=True)
beta = {"main": {}, "gamma": {}}
for L in LINES:
    yv = (pop_fit["stl"].values > L).astype(float)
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
    return 2.5


# v1 published Betas, for the in-run v1 reproduction check only
with open(f"{V1OUT}/fitted_params.json") as f:
    v1_params = json.load(f)
v1_beta_gamma = {float(k): v for k, v in v1_params["beta_cal"]["gamma"].items()}


def apply_beta_v1(p, L):
    bb = v1_beta_gamma[L]
    return clip(1 / (1 + np.exp(-(bb["a"] + bb["b"] * logit(p)))))


# ------------------------------------------- holdout population grading
print("grading holdout population...", flush=True)
H = ug_hold[ug_hold["exp_minutes"] >= 20].copy().reset_index(drop=True)
comps_h = comps_of(H)
y_cnt = H["stl"].values.astype(float)
npr_h = H["n_prior_games"].values.astype(float)

# v2 rates
s_h = shrink_of(npr_h, smax_hat, k_hat)
rate_h = r_pop + s_h * (H["stl36_mu"].values - r_pop)
ae_h = alpha_eff_of(alpha_hat, rate_h, H["stl36_var"].values, s_h)
mu_h = mu_mixture(rate_h, comps_h)
rate_h_g = rate_h * np.exp(gamma_hat * H["opp_z"].values)
ae_h_g = alpha_eff_of(alpha_hat, rate_h_g, H["stl36_var"].values, s_h)

# v1-form rates (constant shrink refit + v1 published gamma Betas) for the
# in-run reproduction of v1's shipped numbers
s_h_v1 = np.full(len(H), s_v1)
rate_h_v1 = r_pop + s_v1 * (H["stl36_mu"].values - r_pop)
rate_h_v1g = rate_h_v1 * np.exp(gamma_v1 * H["opp_z"].values)
ae_h_v1g = alpha_eff_of(alpha_v1, rate_h_v1g, H["stl36_var"].values, s_h_v1)

pop_rows = []
pop_grade = {}
for L in LINES:
    yv = (y_cnt > L).astype(float)
    p_raw = p_over_mixture(rate_h, comps_h, ae_h, L)
    p_cal = apply_beta(p_raw, L)
    p_g = p_over_mixture(rate_h_g, comps_h, ae_h_g, L)
    p_g_cal = apply_beta(p_g, L, variant="gamma")
    p_v1_ship = apply_beta_v1(p_over_mixture(rate_h_v1g, comps_h, ae_h_v1g, L), L)
    pop_grade[str(L)] = {"raw": grade_block(p_raw, yv), "cal": grade_block(p_cal, yv),
                         "abl_gamma_cal": grade_block(p_g_cal, yv),
                         "v1_repro_ship": grade_block(p_v1_ship, yv)}
    d = ll_rows(p_g_cal, yv) - ll_rows(p_cal, yv)
    se, lo, hi = cluster_boot_se(d, H["game_id"].values)
    pop_grade[str(L)]["abl_paired"] = dict(mean_diff=float(d.mean()), se=se, ci=[lo, hi])
    part = pd.DataFrame({"game_id": H["game_id"].values, "person_id": H["person_id"].values,
                         "game_date": H["game_date"].values, "line": L, "stl": y_cnt,
                         "y_over": yv, "mu": mu_h, "alpha_eff": ae_h,
                         "p_raw": p_raw, "p_cal": p_cal, "p_cal_gamma": p_g_cal,
                         "p_v1_ship": p_v1_ship, "opp_z": H["opp_z"].values,
                         "s_i": s_h, "n_prior_games": npr_h})
    pop_rows.append(part)
    print(f"  line {L}: cal LL {pop_grade[str(L)]['cal']['logloss']:.4f} "
          f"gamma-cal LL {pop_grade[str(L)]['abl_gamma_cal']['logloss']:.4f} "
          f"v1-repro bias {100 * pop_grade[str(L)]['v1_repro_ship']['bias']:+.2f}pp", flush=True)

graded = pd.concat(pop_rows, ignore_index=True)
pooled_cal = grade_block(graded["p_cal"].values, graded["y_over"].values)
pooled_raw = grade_block(graded["p_raw"].values, graded["y_over"].values)
pooled_g = grade_block(graded["p_cal_gamma"].values, graded["y_over"].values)
pooled_v1 = grade_block(graded["p_v1_ship"].values, graded["y_over"].values)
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
print("opponent-TOV ablation (v2):", json.dumps(ablation, default=str))
ship_static_col = "p_cal_gamma" if ablation["adopted"] else "p_cal"
graded["p_static"] = graded[ship_static_col]
pooled_static = grade_block(graded["p_static"].values, graded["y_over"].values)

# ------------------------------------------- REPAIR 1: walk-forward level
# Monthly blocks over the holdout. For each block and line, one logit
# intercept delta fit on strictly prior holdout rows (static shipped
# probs vs outcomes), shrunk by n/(n + WF_K_SHRINK), clipped. First
# block: no prior holdout rows, delta = 0 by construction.
print("walk-forward level recalibration...", flush=True)
graded["month"] = graded["game_date"].dt.to_period("M")
months = sorted(graded["month"].unique())
delta_table = {}   # (month_str, line) -> delta applied to that month
delta_diag = {}
for m in months:
    prior = graded[graded["month"] < m]
    # n for the shrinkage weight is prior holdout PLAYER-GAMES (the
    # pre-declared unit), not unique games: one graded row exists per
    # player-game per line, so count distinct (game_id, person_id).
    n_prior_pg = int(prior.drop_duplicates(["game_id", "person_id"]).shape[0]) if len(prior) else 0
    shrink_w = n_prior_pg / (n_prior_pg + WF_K_SHRINK) if n_prior_pg else 0.0
    for L in LINES:
        key = (str(m), L)
        if len(prior) == 0:
            delta_table[key] = 0.0
            delta_diag[key] = dict(n_prior_pg=0, delta_raw=0.0, delta=0.0)
            continue
        pr = prior[prior["line"] == L]
        x = logit(pr["p_static"].values)
        yv = pr["y_over"].values

        def nll(delta, x=x, yv=yv):
            z = x + delta
            return float(np.sum(np.logaddexp(0, z) - yv * z))

        r = minimize_scalar(nll, bounds=(-1.5, 1.5), method="bounded")
        d_raw = float(r.x)
        d_app = float(np.clip(d_raw * shrink_w, -WF_CLIP, WF_CLIP))
        delta_table[key] = d_app
        delta_diag[key] = dict(n_prior_pg=n_prior_pg, delta_raw=d_raw, delta=d_app)
    print(f"  block {m}: prior player-games {n_prior_pg}, shrink weight {shrink_w:.2f}, "
          f"deltas " + ", ".join(f"L{L}={delta_table[(str(m), L)]:+.3f}" for L in LINES), flush=True)

graded["delta"] = [delta_table[(str(m), L)] for m, L in zip(graded["month"], graded["line"])]
graded["p_ship"] = clip(1 / (1 + np.exp(-(logit(graded["p_static"].values) + graded["delta"].values))))
pooled_ship = grade_block(graded["p_ship"].values, graded["y_over"].values)

graded["season_start_yr"] = np.where(graded["game_date"].dt.month >= 10,
                                     graded["game_date"].dt.year,
                                     graded["game_date"].dt.year - 1)
def bias_by_season_of(col):
    return {str(int(k)): float(v) for k, v in
            (graded[col] - graded["y_over"]).groupby(graded["season_start_yr"]).mean().items()}

_g05s = graded[graded["line"] == 0.5]
iqr_variants = {c: float(np.percentile(_g05s[c], 75) - np.percentile(_g05s[c], 25))
                for c in ["p_raw", "p_cal", "p_cal_gamma", "p_static", "p_ship", "p_v1_ship"]}
kap = kappa_count(y_cnt, mu_h, ae_h)
iqr_05 = iqr_variants["p_ship"]
print(f"kappa={kap:.3f}  IQR variants @0.5: {iqr_variants}")
print(f"pooled grades: v1-repro bias {100 * pooled_v1['bias']:+.2f}pp | "
      f"v2 static bias {100 * pooled_static['bias']:+.2f}pp | "
      f"v2 shipped (WF) bias {100 * pooled_ship['bias']:+.2f}pp, ECE {pooled_ship['ece']:.4f}, "
      f"slope {pooled_ship['slope']:.3f}, LL {pooled_ship['logloss']:.4f}")
print("bias by season (pp): static", {k: round(100 * v, 2) for k, v in bias_by_season_of('p_static').items()},
      "| shipped", {k: round(100 * v, 2) for k, v in bias_by_season_of('p_ship').items()})


# ------------------------------------------------------------- priced join
print("priced join...", flush=True)
priced = pd.read_parquet(f"{BASE}/backtest-frame/nba_prices_steals.parquet")
n_priced_all = len(priced)
priced = priced[priced["duck_person_id"].notna() & priced["realized"].notna()].copy()
priced["duck_person_id"] = priced["duck_person_id"].astype(int)
priced["et_date"] = pd.to_datetime(priced["et_date"])
n_priced_elig = len(priced)
uni = ug[["person_id", "game_date", "game_id", "stl"]].copy()
uni = uni.rename(columns={"stl": "stl_check"})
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
    m = m[m["realized"] == m["stl_check"]]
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
for col in ["stl36_mu", "stl36_var", "n_prior_games", "w_competitive", "w_blowout", "w_ot",
            "mu_comp", "sd_comp", "mu_blow", "sd_blow", "mu_ot", "sd_ot",
            "p_foul", "mu_foul", "sd_foul", "exp_minutes", "opp_z"]:
    J[col] = inputs[col].reindex(keys).values
assert J["stl36_mu"].notna().all()
J["over"] = (J["realized"].values > J["line"].values).astype(float)
s_j = shrink_of(J["n_prior_games"].values, smax_hat, k_hat)
rate_j = r_pop + s_j * (J["stl36_mu"].values - r_pop)
ae_j = alpha_eff_of(alpha_hat, rate_j, J["stl36_var"].values, s_j)
comps_j = comps_of(J)
J["p_raw"] = p_over_mixture(rate_j, comps_j, ae_j, J["line"].values)
if ablation["adopted"]:
    rate_jg = rate_j * np.exp(gamma_hat * J["opp_z"].values)
    ae_jg = alpha_eff_of(alpha_hat, rate_jg, J["stl36_var"].values, s_j)
    J["p_raw"] = p_over_mixture(rate_jg, comps_j, ae_jg, J["line"].values)
ship_variant = "gamma" if ablation["adopted"] else "main"
J["p_cal"] = np.array([apply_beta(p, cal_line_for(l), variant=ship_variant)
                       for p, l in zip(J["p_raw"].values, J["line"].values)])
# walk-forward delta for priced rows: same monthly table, keyed on the
# row's game month and its event-equivalent calibration line
J["month"] = J["game_date"].dt.to_period("M").astype(str)
J["delta"] = np.array([delta_table.get((m, cal_line_for(l)), 0.0)
                       for m, l in zip(J["month"].values, J["line"].values)])
J["p_ship"] = clip(1 / (1 + np.exp(-(logit(J["p_cal"].values) + J["delta"].values))))
# flat-prior baseline (v1 form): everyone's rate = r_pop
rate_flat = np.full(len(J), r_pop)
ae_flat = alpha_eff_of(alpha_hat, rate_flat, J["stl36_var"].values, 0.0)
J["p_flat"] = p_over_mixture(rate_flat, comps_j, ae_flat, J["line"].values)
J.to_parquet(f"{OUT}/joined_priced_rows.parquet", index=False)

JH = J[J["game_date"] >= HOLDOUT_START].copy()
print(f"priced holdout rows: {len(JH)} (k3: {int(JH['k3'].sum())})")
y_j = JH["over"].values
priced_grade = {"all": {"model_raw": grade_block(JH["p_raw"].values, y_j),
                        "model_cal": grade_block(JH["p_cal"].values, y_j),
                        "model_ship_wf": grade_block(JH["p_ship"].values, y_j),
                        "consensus": grade_block(JH["cons_p_over"].values, y_j),
                        "flat_prior": grade_block(JH["p_flat"].values, y_j),
                        "n": int(len(JH))}}

# ---------------------------------------------------------- blend witness
def blend_witness(K, model_col):
    y_k = K["over"].values
    pc, pm = K["cons_p_over"].values, K[model_col].values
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
    return {"n_k3_holdout": int(len(K)), "c_star": c_star,
            "p_cstar_gt_0": float(np.mean(boot_cs > 0)),
            "boot_cstar_mean": float(boot_cs.mean()),
            "ll_at_cstar": float(np.min(lls_c)), "ll_cons": logloss(pc, y_k),
            "ll_model": logloss(pm, y_k)}


K = JH[JH["k3"]].copy()
blend = blend_witness(K, "p_ship")
blend_static = blend_witness(K, "p_cal")
priced_grade["k3"] = {"model_ship_wf": grade_block(K["p_ship"].values, K["over"].values),
                      "model_cal": grade_block(K["p_cal"].values, K["over"].values),
                      "consensus": grade_block(K["cons_p_over"].values, K["over"].values),
                      "n": int(len(K))}
print("blend witness (shipped WF):", json.dumps(blend, default=str))
print("blend witness (static):", json.dumps(blend_static, default=str))

d_led = ll_rows(K["p_ship"].values, K["over"].values) - ll_rows(K["p_flat"].values, K["over"].values)
se_l, lo_l, hi_l = cluster_boot_se(d_led, K["event_id"].values)
slope_flat = recal(K["p_flat"].values, K["over"].values)[1]
slope_ship = recal(K["p_ship"].values, K["over"].values)[1]

# ------------------------------------------------------------------- bars
def bars_of(pooled, iqr, bl):
    return {
        "ece": {"threshold": "< 0.028", "value": pooled["ece"],
                "pass": bool(pooled["ece"] < 0.028)},
        "slope": {"threshold": "[0.85, 1.15]", "value": pooled["slope"],
                  "pass": bool(0.85 <= pooled["slope"] <= 1.15)},
        "bias": {"threshold": "|bias| < 1.25pp", "value": pooled["bias"],
                 "pass": bool(abs(pooled["bias"]) < 0.0125)},
        "dispersion_iqr_05": {"threshold": ">= 0.14", "value": iqr,
                              "pass": bool(iqr >= 0.14)},
        "blend": {"threshold": "c* >= 0.15, P(c*>0) >= 0.90, n >= 600",
                  "c_star": bl["c_star"], "p_gt_0": bl["p_cstar_gt_0"],
                  "n": bl["n_k3_holdout"],
                  "pass": bool(bl["c_star"] >= 0.15 and bl["p_cstar_gt_0"] >= 0.90
                               and bl["n_k3_holdout"] >= 600)},
    }


bars = bars_of(pooled_ship, iqr_05, blend)
iqr_static = iqr_variants["p_static"]
bars_static = bars_of(pooled_static, iqr_static, blend_static)
prob_pass = all(bars[k]["pass"] for k in ["ece", "slope", "bias", "dispersion_iqr_05"])
if prob_pass and bars["blend"]["pass"]:
    verdict = "PASS"
elif prob_pass or bars["blend"]["pass"]:
    verdict = "PARTIAL"
else:
    verdict = "KILL"
print("bars (shipped):", json.dumps(bars, default=str))
print("verdict:", verdict)

# ---------------------------------------------------------------- outputs
fitted = {"family": "MOD-STL-v2", "registry_id": "MOD-28", "parent": "MOD-14 (mod-stl-v1)",
          "r_pop": r_pop, "s_max": smax_hat, "k_shrink": k_hat, "alpha_base": alpha_hat,
          "fit_ll": ll_hat,
          "v1_form_refit": {"s": s_v1, "alpha": alpha_v1, "fit_ll": ll_v1, "gamma": gamma_v1},
          "mean_s_fit_rows": float(s_fit_arr.mean()),
          "beta_cal": {var: {str(k): v for k, v in d.items()} for var, d in beta.items()},
          "fold_fits": fold_fits,
          "gamma_opp_tov": gamma_hat, "gamma_adopted": ablation["adopted"],
          "league_tov_rate_fit": league_rate_fit, "k_shrink_poss": K_SHRINK,
          "wf": {"k_shrink": WF_K_SHRINK, "clip": WF_CLIP,
                 "delta_table": {f"{m}|{L}": delta_table[(m, L)] for (m, L) in delta_table},
                 "delta_diag": {f"{m}|{L}": delta_diag[(m, L)] for (m, L) in delta_diag}},
          "fit_window": "game_date < 2024-10-01", "holdout": "game_date >= 2024-10-01",
          "n_fit_rows": int(len(F)), "n_holdout_pop": int(len(H))}
with open(f"{OUT}/fitted_params.json", "w") as f:
    json.dump(fitted, f, indent=1, default=str)

metrics = {"fitted": fitted, "population_grade": pop_grade,
           "population_pooled": {"raw": pooled_raw, "cal_main": pooled_cal,
                                 "static_ship": pooled_static, "ship_wf": pooled_ship,
                                 "v1_repro_ship": pooled_v1,
                                 "ship_variant": ship_static_col,
                                 "kappa": kap, "iqr_variants_L05": iqr_variants,
                                 "bias_by_season_static_pp": {k: 100 * v for k, v in bias_by_season_of('p_static').items()},
                                 "bias_by_season_ship_pp": {k: 100 * v for k, v in bias_by_season_of('p_ship').items()},
                                 "n_player_games": int(len(H)),
                                 "n_rows_pooled": int(len(graded))},
           "ablation_opp_tov": ablation,
           "join": {"frame_rows": n_priced_all, "eligible_rows": n_priced_elig,
                    "joined": int(len(matched)), "join_rate": join_rate,
                    "by_shift": join_by_shift},
           "priced_grade": priced_grade, "blend_witness": blend,
           "blend_witness_static": blend_static,
           "ledger_paired": {"mean_diff_ship_minus_flat": float(d_led.mean()),
                             "se": se_l, "ci": [lo_l, hi_l]},
           "bars": bars, "bars_static_form": bars_static, "verdict": verdict,
           "universe": {"rows_pre_filter": int(n_universe_raw),
                        "quarantine_excluded": n_quar, "leak_dropped": n_leak,
                        "rows": int(len(ug))}}
with open(f"{OUT}/metrics.json", "w") as f:
    json.dump(metrics, f, indent=1, default=str)

ledger = {"slot": "steals", "baseline_LL": float(logloss(K["p_flat"].values, K["over"].values)),
          "treatment_LL": float(logloss(K["p_ship"].values, K["over"].values)),
          "paired_SE": se_l, "slope_before": float(slope_flat),
          "slope_after": float(slope_ship), "verdict": verdict}
with open(f"{OUT}/kill_ledger_row.json", "w") as f:
    json.dump(ledger, f, indent=1, default=str)

graded_out = graded.drop(columns=["month"])
graded_out.to_parquet(f"{OUT}/graded_rows.parquet", index=False)
print("wrote metrics.json, fitted_params.json, kill_ledger_row.json, graded_rows.parquet, joined_priced_rows.parquet")
print(f"peak RSS MB: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f}")
