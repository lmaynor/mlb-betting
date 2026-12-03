"""MOD-TOV-v1 (MOD-16) - NBA player turnovers, from-scratch dedicated model.

Design: RUL-20261201-C Market 15. Turnovers decomposed conceptually into
bad-pass + lost-ball + offensive-foul/other; the channel split is NOT
built (declared deviation: PBP lives under ESPN ids with zero overlap
against duck02 ids, and priors_v2 carries no channel split, per the
steals lane verified finding). Shipped machinery is the program's proven
count-family form (MOD-STL-v1 / MOD-BLK-v1):

  rate_used = r_pop + s * (tov36_mu - r_pop)

with (s, alpha_base) estimated by Negative Binomial count likelihood on
the fit window ONLY (fit: game_date < 2024-10-01; holdout >= 2024-10-01).
Per-row alpha_eff adds the priors v2 posterior rate variance exactly as
in the siblings. Exposure is integrated over the full T2 minutes mixture
(competitive / blowout / OT regimes plus the foul branch, regime weights
scaled by 1 - p_foul) via Gauss-Hermite quadrature per component, never
point minutes.

Calibration: genuine out-of-fold Beta (logit-linear) per line per
variant, fit-window folds refitting all free parameters (s, alpha,
gamma); each variant graded with its own calibration layer.

Context ablation (at most one term): leak-safe opponent defensive
disruption, the opponent team's forced turnovers per opponent
possession over strictly prior games (duck02 only), shrunk toward the
fit-window league rate, entering as exp(gamma * z). Adopted only on a
paired fit-window (out-of-fold) win beyond 1.96 SE; reported either way.

GRADING IS ACCURACY-ONLY: no historical price source exists for
turnovers anywhere in the banked data (no turnovers price frame in
backtest-frame/), so the ruling's c* >= 0.15 blend bar vs a BestBook
TOV panel is UNGRADEABLE-ON-PRICE. No panel is fabricated. The kill
ledger baseline is the flat-prior artifact on the same holdout
population, as the sibling lanes computed it (on their priced sets;
here on the population set, the only set that exists).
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
OUT = f"{BASE}/mod-tov-v1/outputs"
HOLDOUT_START = pd.Timestamp("2024-10-01")
LINES = [0.5, 1.5, 2.5, 3.5, 4.5]
GRADE_LINES = [0.5, 1.5, 2.5, 3.5]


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


# ------------------------------------------------------------------ load
print("loading...", flush=True)
pg = pd.read_parquet(f"{BASE}/refit-program/duck02/player_game_repaired.parquet",
                     columns=["game_id", "person_id", "team_id", "opp_team_id",
                              "tov", "minutes", "minutes_official",
                              "opp_poss_on_floor"])
pri = pd.read_parquet(f"{BASE}/engine-build/tables/priors_v2_snapshots.parquet",
                      columns=["game_id", "person_id", "game_date", "tov36_mu",
                               "tov36_var", "ast36_mu", "last_update_date",
                               "n_prior_games"])
t2 = pd.read_parquet(f"{BASE}/engine-build/tables/t2_minutes_mixture.parquet",
                     columns=["game_id", "person_id", "w_competitive", "w_blowout",
                              "w_ot", "mu_comp", "sd_comp", "mu_blow", "sd_blow",
                              "mu_ot", "sd_ot", "p_foul", "mu_foul", "sd_foul",
                              "exp_minutes", "in_quarantine"])
tg = pd.read_parquet(f"{BASE}/engine-build/tables/team_game.parquet",
                     columns=["game_id", "team_id", "game_date", "poss", "opp_poss"])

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
print(f"priors snapshots dropped (last_update_date >= game_date): {n_leak}; strict out-of-time assertion on retained: PASS")

ug["exposure"] = ug["minutes_official"].fillna(ug["minutes"])
ug = ug.sort_values(["game_date", "game_id", "person_id"]).reset_index(drop=True)
print("universe after filters:", len(ug),
      "dates:", ug["game_date"].min().date(), "to", ug["game_date"].max().date())

# ------------------------- opponent defensive disruption (leak-safe)
# Forced turnovers for defending team X in a game = turnovers committed
# by players whose opp_team_id is X. Denominator: X's opp_poss from
# team_game (opponent possessions against X). Strictly prior games only
# via cumsum-minus-current per team in date order. Shrunk toward the
# fit-window league rate with a 1,500 possession prior.
forced = pg.groupby(["game_id", "opp_team_id"], as_index=False)["tov"].sum()
forced = forced.rename(columns={"opp_team_id": "team_id", "tov": "forced_tov"})
tt = forced.merge(tg, on=["game_id", "team_id"], how="inner")
tt = tt.sort_values(["team_id", "game_date", "game_id"]).reset_index(drop=True)
fit_tt = tt[tt["game_date"] < HOLDOUT_START]
league_rate_fit = float(fit_tt["forced_tov"].sum() / fit_tt["opp_poss"].sum())
print(f"fit-window league forced-TOV rate per opp possession: {league_rate_fit:.4f}")
K_SHRINK = 1500.0
tt["cum_forced"] = tt.groupby("team_id")["forced_tov"].cumsum() - tt["forced_tov"]
tt["cum_poss"] = tt.groupby("team_id")["opp_poss"].cumsum() - tt["opp_poss"]
tt["def_rate_shrunk"] = (tt["cum_forced"] + K_SHRINK * league_rate_fit) / (tt["cum_poss"] + K_SHRINK)
oppkey = tt.set_index(["game_id", "team_id"])["def_rate_shrunk"]
ug["opp_def_rate"] = [oppkey.get((g, t), league_rate_fit)
                      for g, t in zip(ug["game_id"].values, ug["opp_team_id"].values)]
ug["opp_z"] = np.log(ug["opp_def_rate"].values / league_rate_fit)
opp_z_desc = pd.Series(ug["opp_z"]).describe().round(4).to_dict()
print("opp_z describe:", opp_z_desc)
print(f"opp_z std (variance check before fitting): {float(ug['opp_z'].std()):.4f}")

# -------------------------------------------------------------------- fit
ug_fit = ug[ug["game_date"] < HOLDOUT_START].copy()
ug_hold = ug[ug["game_date"] >= HOLDOUT_START].copy()
assert ug_fit["game_date"].max() < HOLDOUT_START <= ug_hold["game_date"].min()
print(f"split assertion: PASS (fit max {ug_fit['game_date'].max().date()} < "
      f"holdout min {ug_hold['game_date'].min().date()})")
F = ug_fit[(ug_fit["exposure"] > 0) & ug_fit["tov"].notna()].copy()
r_pop = float(np.average(F["tov36_mu"], weights=F["exposure"]))
print(f"r_pop (fit window, exposure-wtd mean of priors tov36_mu): {r_pop:.4f}")
y_fit = F["tov"].values.astype(float)
mu36_fit = F["tov36_mu"].values
var_fit = F["tov36_var"].values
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
    _, s0, a0 = best
    for a in np.round(np.arange(max(0.005, a0 - 0.02), a0 + 0.0201, 0.005), 3):
        for s in np.round(np.arange(max(0.05, s0 - 0.025), s0 + 0.0251, 0.005), 3):
            v = ll_of(float(s), float(a))
            if v > best[0]:
                best = (v, float(s), float(a))
    return best[1], best[2], best[0]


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


print("fitting (s, alpha) on fit window...", flush=True)
s_hat, alpha_hat, ll_hat = fit_s_alpha_xy(y_fit, mu36_fit, var_fit, exp_fit, r_pop)
print(f"s_hat={s_hat}  alpha_base={alpha_hat}  fit LL={ll_hat:.1f}  (ruling prior guess for alpha was ~0.11, prior only)")

gamma_hat, gamma_ll_gain = fit_gamma_xy(y_fit, mu36_fit, var_fit, exp_fit, z_fit,
                                        r_pop, s_hat, alpha_hat)
print(f"gamma_hat (opp defensive disruption multiplier, fit window): {gamma_hat}  "
      f"LL gain vs gamma=0: {gamma_ll_gain:.1f}")
alpha_profile = {str(a): count_ll(s_hat, a, 0.0)
                 for a in [0.005, 0.01, 0.025, 0.05, 0.08, 0.11, 0.14, 0.20, 0.30]}
print("alpha profile at s_hat (fit LL):", {k: round(v, 1) for k, v in alpha_profile.items()})

# ------------------------------------------------- OOF Beta calibration
print("OOF calibration (5 game folds, per line, per variant)...", flush=True)
pop_fit = ug_fit[ug_fit["exp_minutes"] >= 20].copy().reset_index(drop=True)
games = pop_fit["game_id"].unique()
RNG.shuffle(games)
fold_of = {g: i % 5 for i, g in enumerate(games)}
pop_fit["fold"] = pop_fit["game_id"].map(fold_of)
F_all = ug_fit[(ug_fit["exposure"] > 0) & ug_fit["tov"].notna()].copy()
F_all["fold"] = F_all["game_id"].map(fold_of).fillna(0).astype(int)
oof = {L: np.full(len(pop_fit), np.nan) for L in LINES}
oof_g = {L: np.full(len(pop_fit), np.nan) for L in LINES}
fold_params = []
for k in range(5):
    tr = F_all[F_all["fold"] != k]
    r_pop_k = float(np.average(tr["tov36_mu"], weights=tr["exposure"]))
    s_k, a_k, _ = fit_s_alpha_xy(tr["tov"].values.astype(float), tr["tov36_mu"].values,
                                 tr["tov36_var"].values, tr["exposure"].values, r_pop_k)
    g_k, _ = fit_gamma_xy(tr["tov"].values.astype(float), tr["tov36_mu"].values,
                          tr["tov36_var"].values, tr["exposure"].values,
                          tr["opp_z"].values, r_pop_k, s_k, a_k)
    fold_params.append({"fold": k, "s": s_k, "alpha": a_k, "gamma": g_k, "r_pop": r_pop_k})
    te = pop_fit[pop_fit["fold"] == k]
    rate = r_pop_k + s_k * (te["tov36_mu"].values - r_pop_k)
    ae = alpha_eff_of(a_k, rate, te["tov36_var"].values, s_k)
    rate_g = rate * np.exp(g_k * te["opp_z"].values)
    ae_g = alpha_eff_of(a_k, rate_g, te["tov36_var"].values, s_k)
    comps = comps_of(te)
    pos = pop_fit.index.get_indexer(te.index.values)
    for L in LINES:
        oof[L][pos] = p_over_mixture(rate, comps, ae, L)
        oof_g[L][pos] = p_over_mixture(rate_g, comps, ae_g, L)
    print(f"  fold {k}: s={s_k} alpha={a_k} gamma={g_k} rows={len(te)}", flush=True)

beta = {"main": {}, "gamma": {}}
for L in LINES:
    yv = (pop_fit["tov"].values > L).astype(float)
    for var, src in [("main", oof), ("gamma", oof_g)]:
        a_b, b_b = recal(src[L], yv)
        beta[var][L] = {"a": a_b, "b": b_b}
    print(f"  Beta cal line {L}: main a={beta['main'][L]['a']:.3f} b={beta['main'][L]['b']:.3f} | "
          f"gamma a={beta['gamma'][L]['a']:.3f} b={beta['gamma'][L]['b']:.3f}")


def apply_beta(p, L, variant="main"):
    bb = beta[variant][L]
    return clip(1 / (1 + np.exp(-(bb["a"] + bb["b"] * logit(p)))))


# Context adoption: paired FIT-WINDOW win on the OOF predictions
# themselves (calibrated vs calibrated, pooled over grade lines,
# game-cluster bootstrap). This is the pre-set rule for this lane.
oof_rows = []
for L in GRADE_LINES:
    yv = (pop_fit["tov"].values > L).astype(float)
    oof_rows.append(pd.DataFrame({
        "game_id": pop_fit["game_id"].values, "y": yv,
        "p_main": apply_beta(oof[L], L, "main"),
        "p_gamma": apply_beta(oof_g[L], L, "gamma")}))
oof_all = pd.concat(oof_rows, ignore_index=True)
d_oof = ll_rows(oof_all["p_gamma"].values, oof_all["y"].values) - \
        ll_rows(oof_all["p_main"].values, oof_all["y"].values)
se_oof, lo_oof, hi_oof = cluster_boot_se(d_oof, oof_all["game_id"].values)
gamma_adopted = bool(d_oof.mean() < -1.96 * se_oof)
ablation_fit = {"gamma_hat": gamma_hat, "fit_ll_gain": float(gamma_ll_gain),
                "oof_pooled_ll_main": logloss(oof_all["p_main"].values, oof_all["y"].values),
                "oof_pooled_ll_gamma": logloss(oof_all["p_gamma"].values, oof_all["y"].values),
                "paired_diff_gamma_minus_main": float(d_oof.mean()),
                "paired_se": se_oof, "ci": [lo_oof, hi_oof],
                "adopted": gamma_adopted,
                "rule": "adopt only if OOF fit-window paired diff < -1.96 * SE"}
print("opponent-disruption ablation (fit-window OOF):", json.dumps(ablation_fit, default=str))

# ------------------------------------------- holdout population grading
print("grading holdout population...", flush=True)
H = ug_hold[ug_hold["exp_minutes"] >= 20].copy().reset_index(drop=True)
rate_h = r_pop + s_hat * (H["tov36_mu"].values - r_pop)
ae_h = alpha_eff_of(alpha_hat, rate_h, H["tov36_var"].values, s_hat)
comps_h = comps_of(H)
mu_h = mu_mixture(rate_h, comps_h)
rate_h_g = rate_h * np.exp(gamma_hat * H["opp_z"].values)
ae_h_g = alpha_eff_of(alpha_hat, rate_h_g, H["tov36_var"].values, s_hat)
# flat-prior baseline: every player's rate set to r_pop through the same
# minutes mixture and dispersion machinery (the artifact this lane
# replaces), uncalibrated, exactly as the sibling lanes computed it.
rate_flat = np.full(len(H), r_pop)
ae_flat = alpha_eff_of(alpha_hat, rate_flat, H["tov36_var"].values, 0.0)
y_cnt = H["tov"].values.astype(float)
ship_variant = "gamma" if gamma_adopted else "main"

pop_rows = []
pop_grade = {}
for L in LINES:
    yv = (y_cnt > L).astype(float)
    p_raw = p_over_mixture(rate_h, comps_h, ae_h, L)
    p_cal = apply_beta(p_raw, L, "main")
    p_g = p_over_mixture(rate_h_g, comps_h, ae_h_g, L)
    p_g_cal = apply_beta(p_g, L, "gamma")
    p_flat = p_over_mixture(rate_flat, comps_h, ae_flat, L)
    p_ship = p_g_cal if gamma_adopted else p_cal
    pop_grade[str(L)] = {"raw": grade_block(p_raw, yv), "cal": grade_block(p_cal, yv),
                         "abl_gamma_cal": grade_block(p_g_cal, yv),
                         "ship": grade_block(p_ship, yv),
                         "flat_prior": grade_block(p_flat, yv)}
    d = ll_rows(p_g_cal, yv) - ll_rows(p_cal, yv)
    se, lo, hi = cluster_boot_se(d, H["game_id"].values)
    pop_grade[str(L)]["abl_paired_holdout"] = dict(mean_diff=float(d.mean()), se=se, ci=[lo, hi])
    pop_rows.append(pd.DataFrame({
        "game_id": H["game_id"].values, "person_id": H["person_id"].values,
        "game_date": H["game_date"].values, "line": L, "tov": y_cnt,
        "y_over": yv, "mu": mu_h, "alpha_eff": ae_h,
        "p_raw": p_raw, "p_cal": p_cal, "p_cal_gamma": p_g_cal,
        "p_flat": p_flat, "p_ship": p_ship, "opp_z": H["opp_z"].values}))
    print(f"  line {L}: raw LL {pop_grade[str(L)]['raw']['logloss']:.4f} "
          f"ship LL {pop_grade[str(L)]['ship']['logloss']:.4f} "
          f"ship ECE {pop_grade[str(L)]['ship']['ece']:.4f} "
          f"ship slope {pop_grade[str(L)]['ship']['slope']:.3f}", flush=True)

graded_all = pd.concat(pop_rows, ignore_index=True)
graded = graded_all[graded_all["line"].isin(GRADE_LINES)].copy().reset_index(drop=True)
pooled_ship = grade_block(graded["p_ship"].values, graded["y_over"].values)
pooled_raw = grade_block(graded["p_raw"].values, graded["y_over"].values)
pooled_cal_main = grade_block(graded["p_cal"].values, graded["y_over"].values)
pooled_flat = grade_block(graded["p_flat"].values, graded["y_over"].values)
d_pool_g = ll_rows(graded["p_cal_gamma"].values, graded["y_over"].values) - \
           ll_rows(graded["p_cal"].values, graded["y_over"].values)
se_pg, lo_pg, hi_pg = cluster_boot_se(d_pool_g, graded["game_id"].values)
ablation_holdout = {"paired_diff_gamma_minus_main": float(d_pool_g.mean()),
                    "paired_se": se_pg, "ci": [lo_pg, hi_pg]}

_g25 = graded[graded["line"] == 2.5]
iqr_variants_25 = {c: float(np.percentile(_g25[c], 75) - np.percentile(_g25[c], 25))
                   for c in ["p_raw", "p_cal", "p_cal_gamma", "p_ship", "p_flat"]}
_g05 = graded[graded["line"] == 0.5]
iqr_05_ship = float(np.percentile(_g05["p_ship"], 75) - np.percentile(_g05["p_ship"], 25))
graded["season_start_yr"] = np.where(graded["game_date"].dt.month >= 10,
                                     graded["game_date"].dt.year,
                                     graded["game_date"].dt.year - 1)
bias_by_season = {str(int(k)): float(v)
                  for k, v in (graded["p_ship"] - graded["y_over"]).groupby(
                      graded["season_start_yr"]).mean().items()}
bias_by_season_line = {}
for L in GRADE_LINES:
    sub = graded[graded["line"] == L]
    bias_by_season_line[str(L)] = {
        str(int(k)): float(v) for k, v in
        (sub["p_ship"] - sub["y_over"]).groupby(sub["season_start_yr"]).mean().items()}
kap = kappa_count(y_cnt, mu_h, ae_h)
iqr_25 = iqr_variants_25["p_ship"]
print(f"kappa={kap:.3f}  IQR(p_ship @2.5)={iqr_25:.3f}  IQR(p_ship @0.5)={iqr_05_ship:.3f}")
print("IQR variants @2.5:", iqr_variants_25, "| ship bias by season (pp):",
      {k: round(100 * v, 2) for k, v in bias_by_season.items()})
print("pooled ship grade:", pooled_ship)

# ------------------------------------------------- kill ledger (population)
d_led = ll_rows(graded["p_ship"].values, graded["y_over"].values) - \
        ll_rows(graded["p_flat"].values, graded["y_over"].values)
se_l, lo_l, hi_l = cluster_boot_se(d_led, graded["game_id"].values)
slope_flat = recal(graded["p_flat"].values, graded["y_over"].values)[1]
slope_ship = recal(graded["p_ship"].values, graded["y_over"].values)[1]
ledger_paired = {"mean_diff_ship_minus_flat": float(d_led.mean()),
                 "se": se_l, "ci": [lo_l, hi_l],
                 "beats_flat_beyond_1.96se": bool(d_led.mean() < -1.96 * se_l)}
print("ledger paired (ship vs flat, population pooled grade lines):",
      json.dumps(ledger_paired, default=str))

# ------------------------------------------------------------------- bars
bars = {
    "ece": {"threshold": "< 0.028", "value": pooled_ship["ece"],
            "pass": bool(pooled_ship["ece"] < 0.028)},
    "slope": {"threshold": "[0.85, 1.15]", "value": pooled_ship["slope"],
              "pass": bool(0.85 <= pooled_ship["slope"] <= 1.15)},
    "bias": {"threshold": "|bias| < 1.25pp", "value": pooled_ship["bias"],
             "pass": bool(abs(pooled_ship["bias"]) < 0.0125)},
    "dispersion_iqr_25": {"threshold": ">= 0.14 at L=2.5", "value": iqr_25,
                          "pass": bool(iqr_25 >= 0.14)},
    "blend": {"threshold": "c* >= 0.15 vs BestBook TOV panel",
              "value": None, "pass": None,
              "status": "UNGRADEABLE-ON-PRICE: no turnovers price frame exists in the banked data"},
}
prob_pass = all(bars[k]["pass"] for k in ["ece", "slope", "bias", "dispersion_iqr_25"])
if prob_pass and ledger_paired["beats_flat_beyond_1.96se"]:
    verdict = "PASS"
elif ledger_paired["beats_flat_beyond_1.96se"] or prob_pass:
    verdict = "PARTIAL"
else:
    verdict = "KILL"
print("bars:", json.dumps(bars, default=str))
print("verdict:", verdict)

# ---------------------------------------------------------------- outputs
fitted = {"family": "MOD-TOV-v1", "registry_id": "MOD-16",
          "r_pop": r_pop, "s_hat": s_hat, "alpha_base": alpha_hat,
          "alpha_profile_fit_ll": alpha_profile,
          "alpha_ruling_prior_guess": 0.11,
          "mean_alpha_eff_holdout": float(ae_h_g.mean() if gamma_adopted else ae_h.mean()),
          "beta_cal": {var: {str(k): v for k, v in d.items()} for var, d in beta.items()},
          "gamma_opp_def_disruption": gamma_hat, "gamma_adopted": gamma_adopted,
          "league_forced_tov_rate_fit": league_rate_fit, "k_shrink_poss": K_SHRINK,
          "opp_z_std": float(ug["opp_z"].std()), "opp_z_describe": opp_z_desc,
          "fold_params": fold_params,
          "fit_window": "game_date < 2024-10-01", "holdout": "game_date >= 2024-10-01",
          "n_fit_rows": int(len(F)), "n_holdout_pop": int(len(H)),
          "lines_priced": LINES, "grade_lines": GRADE_LINES,
          "grading_mode": "ACCURACY-ONLY (no TOV price panel exists; blend witness UNGRADEABLE-ON-PRICE)"}
with open(f"{OUT}/fitted_params.json", "w") as f:
    json.dump(fitted, f, indent=1, default=str)

metrics = {"fitted": fitted, "population_grade": pop_grade,
           "population_pooled": {"raw": pooled_raw, "cal_main": pooled_cal_main,
                                 "ship": pooled_ship, "ship_variant": ship_variant,
                                 "flat_prior": pooled_flat,
                                 "kappa": kap, "iqr_p_ship_L25": iqr_25,
                                 "iqr_p_ship_L05": iqr_05_ship,
                                 "iqr_variants_L25": iqr_variants_25,
                                 "bias_by_season_ship_pp": {k: 100 * v for k, v in bias_by_season.items()},
                                 "bias_by_season_by_line_ship_pp": {
                                     L: {k: 100 * v for k, v in d.items()}
                                     for L, d in bias_by_season_line.items()},
                                 "n_player_games": int(len(H)),
                                 "n_rows_pooled": int(len(graded))},
           "ablation_opp_def_disruption_fit_window_oof": ablation_fit,
           "ablation_opp_def_disruption_holdout": ablation_holdout,
           "blend_witness": {"status": "UNGRADEABLE-ON-PRICE",
                             "reason": "no turnovers price frame in backtest-frame/ and no other banked historical TOV price source"},
           "ledger_paired": ledger_paired,
           "bars": bars, "verdict": verdict,
           "universe": {"rows_pre_filter": int(n_universe_raw),
                        "quarantine_excluded": n_quar, "leak_dropped": n_leak,
                        "rows": int(len(ug))}}
with open(f"{OUT}/metrics.json", "w") as f:
    json.dump(metrics, f, indent=1, default=str)

ledger = {"slot": "turnovers", "baseline_LL": float(pooled_flat["logloss"]),
          "treatment_LL": float(pooled_ship["logloss"]),
          "paired_SE": se_l, "slope_before": float(slope_flat),
          "slope_after": float(slope_ship), "verdict": verdict}
with open(f"{OUT}/kill_ledger_row.json", "w") as f:
    json.dump(ledger, f, indent=1, default=str)

graded_all.to_parquet(f"{OUT}/graded_rows.parquet", index=False)
print("wrote metrics.json, fitted_params.json, kill_ledger_row.json, graded_rows.parquet")
print(f"peak RSS MB: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f}")
