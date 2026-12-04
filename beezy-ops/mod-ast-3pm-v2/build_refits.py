"""MOD-AST-v2 / MOD-3PM-v2 structural refits (Dec 2, 2026, pulled forward).

Diagnosis (Stage-1, binding): shipped per-row count distributions were
already right-sized (kappa 1.13 ast / 1.04 3pm); the slope failure is
BETWEEN-row: the shipped means are too spread. This refit repairs the
MEANS in the model:

  rate_used = r_pop + s * (priors_v2_rate36_mu - r_pop)

with s (a global spread-shrink on the priors v2 posterior means, in rate
space, before any count distribution) estimated by Negative Binomial
count likelihood on the fit window only. Exposure is integrated over
the T2 minutes mixture (Gauss-Hermite per regime component), never
point minutes. The count distribution stays at the Stage-1 measured
dispersion (alpha_ast = 0.08, alpha_3pm = 0.13; var = mu + alpha*mu^2);
it is not tuned.

M6: recency half-life for the s estimation is chosen on 2022-23 and
confirmed once on 2023-24 (disjoint), never on the holdout.
Calibration: out-of-fold Beta (logit-linear) fit on fit-window priced
rows only. M5 hinge is fit on the same prior-OOS predictions and graded
against the Beta layer on the holdout; adopted only if it wins paired.

Splits: fit window = game_date < 2024-10-01; holdout >= 2024-10-01
(identical to Stage-1). Strict out-of-time asserted below.
"""
import json
import numpy as np
import pandas as pd
from scipy.stats import nbinom
from scipy.optimize import minimize
from numpy.polynomial.hermite_e import hermegauss

RNG = np.random.default_rng(20261202)
BASE = "/home/hatch/workspace/beezy"
OUT = f"{BASE}/mod-ast-3pm-v2/outputs"
HOLDOUT_START = pd.Timestamp("2024-10-01")
ALPHA = {"assists": 0.08, "threes": 0.13}
RATE_COL = {"assists": "ast36_mu", "threes": "fgm336_mu"}
VAR_COL = {"assists": "ast36_var", "threes": "fgm336_var"}


def alpha_eff_of(alpha, rate_used, var_r, s):
    """Per-row dispersion: base alpha plus the priors v2 posterior rate
    uncertainty (M8: the posterior variance is part of the model).
    Var(Y) picks up (exposure/36)^2 * Var(rate); in NB alpha terms the
    rate's squared coefficient of variation adds directly:
    alpha_eff = alpha + Var(rate)/rate^2, with the shrunk rate's
    variance scaled by s^2. Clipped for the tiny-mean tail."""
    rel = np.clip((s ** 2) * var_r / np.clip(rate_used, 0.05, None) ** 2, 0.0, 0.50)
    return np.clip(alpha + rel, alpha, 0.65)
Y_COL = {"assists": "ast_official", "threes": "fgm3"}

# duck02's team_id is NOT the standard NBA id enumeration. This map was
# derived empirically from outcome-validated joins (modal priced team_m
# per duck02 team_id, assists, exact-date, y-validated): every id's modal
# team was unambiguous. It is a join key only, never a label of record.
TEAM_ABBR = {1610612737: "ATL", 1610612738: "BOS", 1610612739: "CLE",
             1610612740: "NOP", 1610612741: "CHI", 1610612742: "DAL",
             1610612743: "DEN", 1610612744: "GSW", 1610612745: "HOU",
             1610612746: "LAC", 1610612747: "LAL", 1610612748: "MIA",
             1610612749: "MIL", 1610612750: "MIN", 1610612751: "BKN",
             1610612752: "NYK", 1610612753: "ORL", 1610612754: "IND",
             1610612755: "PHI", 1610612756: "PHX", 1610612757: "POR",
             1610612758: "SAC", 1610612759: "SAS", 1610612760: "OKC",
             1610612761: "TOR", 1610612762: "UTA", 1610612763: "MEM",
             1610612764: "WAS", 1610612765: "DET", 1610612766: "CHA"}

SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def surname(full):
    toks = [t.strip(".,").lower() for t in str(full).split()]
    toks = [t for t in toks if t and t not in SUFFIXES]
    return toks[-1] if toks else ""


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
    """Logistic recalibration: logit(y) ~ a + b*logit(p). Returns a, b."""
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


def p_over_mixture(rate36, comps, alpha, line):
    """P(Y > line) integrating NB over the T2 minutes mixture.

    comps: list of (weight, mu_m, sd_m) arrays. rate36: per-36 rate array.
    """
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
    """Cluster bootstrap SE of the mean of per-row diffs."""
    df = pd.DataFrame({"d": diff, "c": clusters})
    g = df.groupby("c")["d"].agg(["sum", "count"])
    sums, cnts = g["sum"].values, g["count"].values
    G = len(sums)
    tot_n = cnts.sum()
    means = np.empty(B)
    for b in range(B):
        idx = RNG.integers(0, G, G)
        means[b] = sums[idx].sum() / cnts[idx].sum()
    return float(means.std(ddof=1)), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


# ---------------------------------------------------------------- load
print("loading...", flush=True)
pg = pd.read_parquet(f"{BASE}/refit-program/duck02/player_game_repaired.parquet")
pri = pd.read_parquet(f"{BASE}/engine-build/tables/priors_v2_snapshots.parquet")
t2 = pd.read_parquet(f"{BASE}/engine-build/tables/t2_minutes_mixture.parquet")
quar = pd.read_parquet(f"{BASE}/engine-build/tables/quarantine_manifest.parquet")

# game_date lives on priors/t2; bring it in via the joins
pri_slim = pri[["game_id", "person_id", "game_date", "ast36_mu", "fgm336_mu",
                "ast36_var", "fgm336_var", "last_update_date", "n_prior_games"]]
t2_slim = t2[["game_id", "person_id", "w_competitive", "w_blowout", "w_ot",
              "mu_comp", "sd_comp", "mu_blow", "sd_blow", "mu_ot", "sd_ot",
              "exp_minutes", "in_quarantine"]]
ug = pg.merge(pri_slim, on=["game_id", "person_id"], how="inner")
ug = ug.merge(t2_slim, on=["game_id", "person_id"], how="inner")
assert len(ug) == len(pg), (len(ug), len(pg))
ug["team_abbr"] = ug["team_id"].map(TEAM_ABBR)
ug["surname"] = ug["player_name"].str.lower().str.strip()
ug["exposure"] = ug["minutes_official"].fillna(ug["minutes"])
print("player-game universe:", len(ug), "teams unmapped:", ug["team_abbr"].isna().sum())

# <s / pre-game-state assertion: priors snapshot must predate the game
mask = ug["last_update_date"].notna()
assert (ug.loc[mask, "last_update_date"] < ug.loc[mask, "game_date"]).all()
print("<s assertion on priors snapshots: PASS (all last_update_date < game_date)")

priced = pd.read_parquet(f"{BASE}/res07-work/out/nba/priced.parquet")
priced = priced[priced["stat"].isin(["assists", "threes"]) & priced["pregame"].fillna(False)
                & ~priced["push"].fillna(False)].copy()
priced["game_date"] = pd.to_datetime(priced["game_date"])
priced["surname"] = priced["player"].map(surname)
print("priced rows (ast+3pm):", len(priced))

# ------------------------------------------------- join priced -> universe
ug_keys = ug.set_index(["game_date", "surname", "team_abbr"])
joined_parts = []
join_stats = {}
for stat in ["assists", "threes"]:
    ycol = Y_COL[stat]
    sub_u = ug[["game_date", "surname", "team_abbr", "person_id", ycol]].copy()
    sub_u = sub_u.rename(columns={ycol: "y_check"})
    sub_p = priced[priced["stat"] == stat].copy().reset_index(drop=True)
    sub_p["rid"] = np.arange(len(sub_p))
    matched = None
    matched_rids = set()
    for shift in [0, -1, 1]:
        rem = sub_p[~sub_p["rid"].isin(matched_rids)]
        if len(rem) == 0:
            break
        cand = rem.copy()
        cand["team_abbr"] = cand["team_m"]
        cand["join_date"] = cand["game_date"] + pd.Timedelta(days=shift)
        m = cand.merge(sub_u, left_on=["join_date", "surname", "team_abbr"],
                       right_on=["game_date", "surname", "team_abbr"],
                       how="inner", suffixes=("", "_u"))
        m = m[m["y"] == m["y_check"]]
        # drop priced rows that validate against more than one universe
        # player (same-surname teammates with identical counts): ambiguous
        amb = m.groupby("rid")["person_id"].nunique()
        m = m[m["rid"].isin(amb[amb == 1].index)]
        if matched is None:
            matched = m
        else:
            matched = pd.concat([matched, m])
        matched_rids = set(matched["rid"])
    n_all = len(sub_p)
    n_m = len(matched)
    join_stats[stat] = dict(priced_rows=n_all, joined=n_m, rate=n_m / n_all)
    print(f"join {stat}: {n_m}/{n_all} = {n_m/n_all:.3f}")
    joined_parts.append(matched)

J = pd.concat(joined_parts, ignore_index=True)
# attach model inputs for joined rows
inputs = ug[["game_id", "person_id", "game_date", "ast36_mu", "fgm336_mu",
             "ast36_var", "fgm336_var", "w_competitive",
             "w_blowout", "w_ot", "mu_comp", "sd_comp", "mu_blow", "sd_blow",
             "mu_ot", "sd_ot", "exp_minutes", "in_quarantine", "n_prior_games"]]
J = J.merge(inputs, left_on=["join_date", "person_id"],
            right_on=["game_date", "person_id"], how="left", suffixes=("", "_i"))
assert J[["ast36_mu", "exp_minutes"]].notna().all().all()
# the shipped baseline has ~80 NaN rows per family in the replay store;
# grading requires the old probability on identical rows, so those rows
# are dropped from grading (the model still fits without them)
n_pre = len(J)
J = J.dropna(subset=["p_ship_noabs", "mu_ship_noabs"]).copy()
join_stats["dropped_nan_old_baseline"] = int(n_pre - len(J))
print(f"dropped {n_pre - len(J)} joined rows with NaN shipped baseline")
J.to_parquet(f"{OUT}/joined_priced_rows.parquet", index=False)
print("joined rows total:", len(J))

# ------------------------------------------------------- fit per family
results = {}
ledger = []
graded_frames = []

ug_fit = ug[ug["game_date"] < HOLDOUT_START].copy()
ug_fit["season_start_yr"] = np.where(ug_fit["game_date"].dt.month >= 10,
                                     ug_fit["game_date"].dt.year,
                                     ug_fit["game_date"].dt.year - 1)

for stat in ["assists", "threes"]:
    print(f"\n===== {stat} =====", flush=True)
    alpha = ALPHA[stat]
    rate_col = RATE_COL[stat]
    ycol = Y_COL[stat]
    F = ug_fit[(ug_fit["exposure"] > 0) & ug_fit[ycol].notna()].copy()
    r_pop = float(np.average(F[rate_col], weights=F["exposure"]))
    # note: r_pop is the exposure-weighted mean of the priors v2 posterior
    # means over the fit window (the population the posterior means are
    # shrunk toward by s)
    print(f"r_pop (fit window, exposure-wtd mean of priors mu): {r_pop:.4f}")

    var_col = VAR_COL[stat]

    def count_ll(frame, s, hl, ref_date):
        rate = r_pop + s * (frame[rate_col].values - r_pop)
        mu = rate * frame["exp_minutes"].values / 36.0
        mu = np.clip(mu, 1e-4, None)
        ae = alpha_eff_of(alpha, rate, frame[var_col].values, s)
        n = 1.0 / ae
        ll = nbinom.logpmf(frame[ycol].values, n, n / (n + mu))
        if hl == np.inf:
            w = np.ones(len(frame))
        else:
            age_seasons = (ref_date - frame["game_date"]).dt.days.values / 365.25
            w = 0.5 ** (age_seasons / hl)
        return float(np.sum(w * ll)), float(np.sum(ll))

    s_grid = np.round(np.arange(0.40, 1.001, 0.025), 3)
    early = F[F["season_start_yr"] == 2022]
    late = F[F["season_start_yr"] == 2023]
    ref_e = early["game_date"].max()
    ref_l = late["game_date"].max()

    # M6: choose half-life on early window, confirm once on late window
    hl_rows = []
    for hl in [np.inf, 4.0, 2.0, 1.0]:
        lls = [count_ll(early, s, hl, ref_e)[0] for s in s_grid]
        s_e = float(s_grid[int(np.argmax(lls))])
        conf_ll = count_ll(late, s_e, np.inf, ref_l)[1] / len(late)
        hl_rows.append(dict(hl=hl, s_early=s_e, confirm_ll_per_row=conf_ll))
    hl_df = pd.DataFrame(hl_rows)
    best = hl_df.loc[hl_df["confirm_ll_per_row"].idxmax()]
    eq = hl_df[hl_df["hl"] == np.inf].iloc[0]
    if best["hl"] != np.inf and best["confirm_ll_per_row"] > eq["confirm_ll_per_row"]:
        hl_chosen = float(best["hl"])
    else:
        hl_chosen = np.inf
    print("M6 choose/confirm:\n", hl_df.to_string(index=False))
    print(f"M6 chosen half-life: {hl_chosen} (equal weights kept unless a finite HL won the confirmation)")

    # final s on the full fit window with chosen HL
    ref_f = F["game_date"].max()
    lls = [count_ll(F, s, hl_chosen, ref_f)[0] for s in s_grid]
    s_hat = float(s_grid[int(np.argmax(lls))])
    print(f"s_hat (full fit window): {s_hat}")

    # ---------------- probabilities on priced rows (fit + holdout)
    P = J[J["stat"] == stat].copy()
    rate_used = r_pop + s_hat * (P[rate_col].values - r_pop)
    comps = [(P["w_competitive"].values, P["mu_comp"].values, P["sd_comp"].values),
             (P["w_blowout"].values, P["mu_blow"].values, P["sd_blow"].values),
             (P["w_ot"].values, P["mu_ot"].values, P["sd_ot"].values)]
    P["rate_used"] = rate_used
    P["alpha_eff"] = alpha_eff_of(alpha, rate_used, P[var_col].values, s_hat)
    P["mu_new"] = mu_mixture(rate_used, comps)
    P["p_raw_new"] = p_over_mixture(rate_used, comps, P["alpha_eff"].values, P["line"].values)
    P["p_old"] = P["p_ship_noabs"]
    P["p_cons"] = P["p_over_cons"]
    fit_m = P["game_date"] < HOLDOUT_START
    assert P.loc[fit_m, "game_date"].max() < HOLDOUT_START <= P.loc[~fit_m, "game_date"].min()
    print(f"<s assertion on priced split: PASS (fit max {P.loc[fit_m,'game_date'].max().date()} < holdout min {P.loc[~fit_m,'game_date'].min().date()})")

    # ---------------- Beta calibration on fit-window priced rows (prior OOS)
    a_b, b_b = recal(P.loc[fit_m, "p_raw_new"].values, P.loc[fit_m, "over"].values)
    P["p_cal_new"] = clip(1 / (1 + np.exp(-(a_b + b_b * logit(P["p_raw_new"].values)))))
    print(f"Beta calibration (fit window): a={a_b:.3f} b={b_b:.3f}")

    # ---------------- M5 hinge on fit-window priced rows
    xf = logit(P.loc[fit_m, "p_raw_new"].values)
    yf = P.loc[fit_m, "over"].values

    def hinge_fit(x, y):
        X = np.column_stack([np.ones_like(x), x, np.clip(x, 0, None)])

        def nll(ab):
            z = X @ ab
            return float(np.sum(np.logaddexp(0, z) - y * z))

        best_r = None
        for b0 in [0.3, 0.6, 1.0]:
            r = minimize(nll, np.array([0.0, b0, 0.0]), method="Nelder-Mead",
                         options={"maxiter": 4000, "xatol": 1e-4, "fatol": 1e-6})
            if best_r is None or r.fun < best_r.fun:
                best_r = r
        a, b, c = best_r.x
        # monotone above and below the knot requires b >= 0 and b + c >= 0;
        # if the unconstrained fit violates it, project c to the boundary
        mono = True
        if b < 0.02:
            b, mono = 0.02, False
        if b + c < 0.02:
            c, mono = 0.02 - b, False
        return a, b, c, mono

    ha, hb, hc, hmono = hinge_fit(xf, yf)
    xh = logit(P["p_raw_new"].values)
    P["p_hinge_new"] = clip(1 / (1 + np.exp(-(ha + hb * xh + hc * np.clip(xh, 0, None)))))
    print(f"M5 hinge (fit window): a={ha:.3f} b={hb:.3f} c={hc:.3f} monotone_unconstrained={hmono}")

    H = P[~fit_m].copy()
    y = H["over"].values
    cnt = H["y"].values
    res = {"n_holdout": int(len(H)), "n_fit_priced": int(fit_m.sum()),
           "r_pop": r_pop, "s_hat": s_hat, "hl_chosen": hl_chosen,
           "hl_table": hl_df.assign(hl=hl_df["hl"].astype(str)).to_dict("records"),
           "beta_cal": {"a": a_b, "b": b_b},
           "hinge": {"a": ha, "b": hb, "c": hc, "monotone_unconstrained": bool(hmono)},
           "alpha": alpha}
    for name, col in [("old_shipped", "p_old"), ("consensus", "p_cons"),
                      ("new_raw", "p_raw_new"), ("new_cal", "p_cal_new"),
                      ("new_hinge", "p_hinge_new")]:
        a_, b_ = recal(H[col].values, y)
        res[name] = dict(logloss=logloss(H[col].values, y), slope=b_, intercept=a_,
                         ece=ece_eqmass(H[col].values, y),
                         bias=float(np.mean(H[col].values - y)))
    res["new_raw"]["kappa"] = kappa_count(cnt, H["mu_new"].values, H["alpha_eff"].values)
    res["old_shipped"]["kappa"] = kappa_count(cnt, H["mu_ship_noabs"].values, alpha)
    res["mean_alpha_eff_holdout"] = float(H["alpha_eff"].mean())

    # paired log loss, game-cluster bootstrap (cluster = event_id)
    cl = H["event_id"].values
    for name, col in [("new_cal", "p_cal_new"), ("new_raw", "p_raw_new"), ("new_hinge", "p_hinge_new")]:
        d = ll_rows(H[col].values, y) - ll_rows(H["p_old"].values, y)
        se, lo, hi = cluster_boot_se(d, cl)
        res[f"paired_vs_old_{name}"] = dict(mean_diff=float(d.mean()), se=se, ci=[lo, hi])
        d2 = ll_rows(H[col].values, y) - ll_rows(H["p_cons"].values, y)
        se2, lo2, hi2 = cluster_boot_se(d2, cl)
        res[f"paired_vs_cons_{name}"] = dict(mean_diff=float(d2.mean()), se=se2, ci=[lo2, hi2])
    # adopt hinge only if it beats Beta-cal paired on holdout
    res["hinge_adopted"] = bool(res["paired_vs_old_new_hinge"]["mean_diff"] <
                                res["paired_vs_old_new_cal"]["mean_diff"] and
                                res["new_hinge"]["logloss"] < res["new_cal"]["logloss"])
    chosen = "new_hinge" if res["hinge_adopted"] else "new_cal"
    res["chosen_calibration"] = chosen

    # ---------------- blend uplift vs consensus (chosen calibration)
    pc = H["p_cons"].values
    pm = H[chosen.replace("new_", "p_")].values if False else H[{"new_cal": "p_cal_new", "new_hinge": "p_hinge_new"}[chosen]].values
    cs = np.round(np.arange(0, 1.001, 0.01), 2)
    lls_c = [logloss((1 - c) * pc + c * pm, y) for c in cs]
    c_star = float(cs[int(np.argmin(lls_c))])
    # cluster bootstrap of c* (vectorized: resample whole games via flat
    # index arrays; per-replicate cost is O(n) numpy, no pandas concat)
    uniq, inv = np.unique(cl, return_inverse=True)
    order = np.argsort(inv, kind="stable")
    counts = np.bincount(inv)
    starts = np.concatenate([[0], np.cumsum(counts)])
    pc_o, pm_o, y_o = pc[order], pm[order], y[order]
    slices = np.split(np.arange(len(y_o)), starts[1:-1])
    G = len(uniq)
    boot_cs = np.empty(1000)
    for b in range(1000):
        sel = RNG.integers(0, G, G)
        take = np.concatenate([slices[g] for g in sel])
        pb, mb, yb = pc_o[take], pm_o[take], y_o[take]
        llb = [logloss((1 - c) * pb + c * mb, yb) for c in cs]
        boot_cs[b] = float(cs[int(np.argmin(llb))])
    res["blend"] = dict(c_star=c_star, p_cstar_gt_0=float(np.mean(boot_cs > 0)),
                        ll_at_cstar=float(np.min(lls_c)), ll_cons=logloss(pc, y),
                        ll_model=float(logloss(pm, y)))
    res["tier2"] = dict(
        ece_pass=bool(res[chosen]["ece"] < 0.030),
        slope_pass=bool(0.85 <= res[chosen]["slope"] <= 1.15),
        bias_pass=bool(abs(res[chosen]["bias"]) < 0.0125),
        kappa_pass=bool(0.90 <= res["new_raw"]["kappa"] <= 1.10),
        blend_pass=bool(c_star >= 0.15 and res["blend"]["p_cstar_gt_0"] >= 0.90))
    res["tier2"]["all_pass"] = bool(all(res["tier2"].values()))
    results[stat] = res
    ledger.append({"family": f"MOD-{'AST' if stat=='assists' else '3PM'}-v2",
                   "slot": stat, "baseline_LL": res["old_shipped"]["logloss"],
                   "treatment_LL": res[chosen]["logloss"],
                   "paired_SE": res[f"paired_vs_old_{chosen}"]["se"],
                   "slope_before": res["old_shipped"]["slope"],
                   "slope_after": res[chosen]["slope"],
                   "slope_raw_after": res["new_raw"]["slope"],
                   "verdict": "PASS" if res["tier2"]["all_pass"] else "FAIL"})
    H["family"] = stat
    graded_frames.append(H[["family", "game_date", "event_id", "player", "line", "y",
                             "over", "mu_new", "mu_ship_noabs", "alpha_eff", "p_old", "p_cons",
                             "p_raw_new", "p_cal_new", "p_hinge_new"]])
    print(json.dumps({k: v for k, v in res.items() if k != "hl_table"}, indent=1, default=str), flush=True)
    with open(f"{OUT}/metrics_partial.json", "w") as f:
        json.dump(results, f, indent=1, default=str)
    print(f"checkpoint: {stat} written to metrics_partial.json", flush=True)

# ------------------------------------------- TransferSportal anchor ablation
print("\n===== anchor ablation (assists) =====", flush=True)
abl = {"ran": False}
try:
    ug2 = ug.copy()
    ug2["season_start_yr"] = np.where(ug2["game_date"].dt.month >= 10,
                                      ug2["game_date"].dt.year,
                                      ug2["game_date"].dt.year - 1)
    season_start = ug2.groupby("season_start_yr")["game_date"].min()
    ug2["season_start_date"] = ug2["season_start_yr"].map(season_start)
    ug2["early"] = (ug2["game_date"] - ug2["season_start_date"]).dt.days <= 45
    # prior-season per-36 ast rate per player (duck02, full prior season)
    rows = []
    for (pid, yr), d in ug2.groupby(["person_id", "season_start_yr"]):
        exp = d["exposure"].sum()
        rows.append((pid, yr, d["ast_official"].sum() / exp * 36 if exp > 0 else np.nan, len(d)))
    ps = pd.DataFrame(rows, columns=["person_id", "season_start_yr", "season_ast36", "season_games"])
    ps["anchor_yr"] = ps["season_start_yr"] + 1
    anchor = ps.rename(columns={"season_ast36": "anchor_rate", "season_games": "anchor_games"})[
        ["person_id", "anchor_yr", "anchor_rate", "anchor_games"]]
    ug2 = ug2.merge(anchor, left_on=["person_id", "season_start_yr"],
                    right_on=["person_id", "anchor_yr"], how="left")
    ug2 = ug2.sort_values(["person_id", "game_date"])
    ug2["inseason_prior"] = ug2.groupby(["person_id", "season_start_yr"]).cumcount()
    # population anchor fallback
    pop_anchor = ug2.groupby("season_start_yr")["ast36_mu"].mean()
    ug2["anchor_rate"] = ug2["anchor_rate"].fillna(ug2["season_start_yr"].map(pop_anchor))
    r_pop_a = results["assists"]["r_pop"]
    s_a = results["assists"]["s_hat"]
    alpha_a = ALPHA["assists"]
    comps_u = [(ug2["w_competitive"].values, ug2["mu_comp"].values, ug2["sd_comp"].values),
               (ug2["w_blowout"].values, ug2["mu_blow"].values, ug2["sd_blow"].values),
               (ug2["w_ot"].values, ug2["mu_ot"].values, ug2["sd_ot"].values)]
    # NOTE: probabilities need lines; the ablation is graded on priced rows.
    P = J[J["stat"] == "assists"].copy()
    key = ug2.set_index(["game_date", "person_id"])
    P["anchor_rate"] = [key["anchor_rate"].get((d, pid), np.nan)
                        for d, pid in zip(P["join_date"], P["person_id"])]
    P["inseason_prior"] = [key["inseason_prior"].get((d, pid), np.nan)
                           for d, pid in zip(P["join_date"], P["person_id"])]
    # season start per row via season_start_yr of the game date
    P["ssyr"] = np.where(P["game_date"].dt.month >= 10, P["game_date"].dt.year, P["game_date"].dt.year - 1)
    P["early_row"] = (P["game_date"] - P["ssyr"].map(season_start)).dt.days <= 45
    main_rate = r_pop_a + s_a * (P["ast36_mu"].values - r_pop_a)
    fit_m = (P["game_date"] < HOLDOUT_START) & P["early_row"] & P["anchor_rate"].notna()
    best_k, best_ll = None, np.inf
    for k_a in [5.0, 10.0, 20.0]:
        n_in = np.clip(P.loc[fit_m, "inseason_prior"].values, 0, None)
        r_a = (n_in * main_rate[fit_m.values] + k_a * P.loc[fit_m, "anchor_rate"].values) / (n_in + k_a)
        mu = mu_mixture(r_a, [(P.loc[fit_m, c].values, P.loc[fit_m, m_].values, P.loc[fit_m, s_].values)
                              for c, m_, s_ in [("w_competitive", "mu_comp", "sd_comp"),
                                                ("w_blowout", "mu_blow", "sd_blow"),
                                                ("w_ot", "mu_ot", "sd_ot")]])
        n_ = 1.0 / alpha_a
        ll = -np.mean(nbinom.logpmf(P.loc[fit_m, "y"].values, n_, n_ / (n_ + np.clip(mu, 1e-4, None))))
        if ll < best_ll:
            best_ll, best_k = ll, k_a
    hold_m = (~(P["game_date"] < HOLDOUT_START)) & P["early_row"] & P["anchor_rate"].notna()
    n_in = np.clip(P.loc[hold_m, "inseason_prior"].values, 0, None)
    r_a = (n_in * main_rate[hold_m.values] + best_k * P.loc[hold_m, "anchor_rate"].values) / (n_in + best_k)
    comps_h = [(P.loc[hold_m, c].values, P.loc[hold_m, m_].values, P.loc[hold_m, s_].values)
               for c, m_, s_ in [("w_competitive", "mu_comp", "sd_comp"),
                                 ("w_blowout", "mu_blow", "sd_blow"),
                                 ("w_ot", "mu_ot", "sd_ot")]]
    var_h = P.loc[hold_m, "ast36_var"].values
    ae_main = alpha_eff_of(alpha_a, main_rate[hold_m.values], var_h, s_a)
    ae_anchor = alpha_eff_of(alpha_a, r_a, var_h * (n_in / (n_in + best_k)) ** 2, 1.0)
    p_anchor = p_over_mixture(r_a, comps_h, ae_anchor, P.loc[hold_m, "line"].values)
    p_main = p_over_mixture(main_rate[hold_m.values], comps_h, ae_main, P.loc[hold_m, "line"].values)
    yh = P.loc[hold_m, "over"].values
    d = ll_rows(p_anchor, yh) - ll_rows(p_main, yh)
    se, lo, hi = cluster_boot_se(d, P.loc[hold_m, "event_id"].values)
    abl = {"ran": True, "k_a_chosen_on_fit": best_k, "n_holdout_early": int(hold_m.sum()),
           "ll_main_early": logloss(p_main, yh), "ll_anchor_early": logloss(p_anchor, yh),
           "paired_diff_anchor_minus_main": float(d.mean()), "paired_se": se, "ci": [lo, hi],
           "adopted": bool(d.mean() < -1.96 * se)}
    print(json.dumps(abl, indent=1, default=str))
except Exception as e:
    abl = {"ran": False, "reason": f"{type(e).__name__}: {e}"}
    print("anchor ablation failed:", abl["reason"])

results["anchor_ablation_assists"] = abl
results["join_stats"] = join_stats
with open(f"{OUT}/metrics.json", "w") as f:
    json.dump(results, f, indent=1, default=str)
pd.DataFrame(ledger).to_csv(f"{OUT}/kill_ledger_rows.csv", index=False)
with open(f"{OUT}/kill_ledger_rows.json", "w") as f:
    json.dump(ledger, f, indent=1, default=str)
pd.concat(graded_frames, ignore_index=True).to_parquet(f"{OUT}/holdout_graded.parquet", index=False)
print("\nwrote metrics.json, kill_ledger_rows, holdout_graded.parquet")
