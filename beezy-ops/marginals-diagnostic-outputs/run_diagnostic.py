"""Marginals diagnostic per RUL-20261119 (Neon): Q2 protocol + Q3 mixture test
on the RES-15 calibration frame (12,818 NBA player-games, frozen Form A).

Population/frame reproduction follows breadth-exam-outputs/ddtd/ddtd_reprice.py
verbatim. Tail function copied verbatim from the production pop screen
(scripts/distribution_pop_screen.py, exceedance_prob):
  negbin: 1 - F_disc(t-1)   (repo convention var = mu + alpha*mu^2; alpha<=0 -> Poisson)
  normal: 1 - Phi((t - 0.5 - mu)/sd)

Conventions (stated, pre-analysis):
- Trailing windows use the player's prior PLAYED games (minutes > 0), matching the
  engine's own history treatment (hierarchical._played / ewm_minutes).
- SD of the last-10 minutes vector is the sample SD (ddof=1); skewness is the
  bias-corrected Fisher-Pearson coefficient (scipy.stats.skew, bias=False).
- Projected minutes = the engine's own minutes expectation, replicated:
  ewm_minutes (EWM halflife 8.0 over the last 20 prior played games, >= 4 games).
- Oracle = rate rescaling: mu_or = mu * (min_real / min_proj); negbin alpha held
  (var follows mu); normal sd scaled by the same ratio (engine builds sd ~ cv*mu).
- Role-prior mean for cause (e) = player's mean of the stat over his last 10
  prior played games (derived from the box-score master; DATA ASK 2 fallback).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

SEED = 20261119
rng = np.random.default_rng(SEED)
OUT = Path(__file__).parent
W10 = Path("/home/hatch/workspace/res10-work")
MAW = Path("/home/hatch/workspace/milestone-arm-work")
MASTER = Path("/home/hatch/workspace/beezy/nba05-work/player_boxscores_master.csv")
STATS = ("points", "rebounds", "assists")
SHORT = {"points": "P", "rebounds": "R", "assists": "A"}

# ---------------------------------------------------------------- tail (verbatim)
def _negbin_cdf(k, mu, alpha):
    mu = np.asarray(mu, dtype=float); alpha = np.asarray(alpha, dtype=float)
    pois = stats.poisson.cdf(k, mu)
    a = np.where(alpha > 0, alpha, 1.0)
    n = 1.0 / a
    nb = stats.nbinom.cdf(k, n, n / (n + mu))
    return np.where(alpha > 0, nb, pois)

def tail_prob(mu, disp, family, t):
    mu = np.asarray(mu, dtype=float); disp = np.asarray(disp, dtype=float)
    if family == "negbin":
        return 1.0 - _negbin_cdf(np.asarray(t, dtype=float) - 1.0, mu, disp)
    return 1.0 - stats.norm.cdf((np.asarray(t, dtype=float) - 0.5 - mu) / np.maximum(disp, 1e-9))

def model_var(mu, disp, family):
    mu = np.asarray(mu, dtype=float); disp = np.asarray(disp, dtype=float)
    if family == "negbin":
        return mu + np.where(disp > 0, disp, 0.0) * mu * mu
    return disp * disp

# ---------------------------------------------------------------- frame (ddtd pivot, verbatim logic)
d = pd.read_parquet(W10 / "dists.parquet")
d = d[(d.league == "nba") & (d.source == "nba05_form_a") & (d.stat.isin(list(STATS)))]
piv = {}
for stat in STATS:
    s = d[d.stat == stat].set_index(["date", "name_key"])
    piv[stat] = s[["mu", "disp", "family", "y"]].add_suffix(f"_{stat}")
pg = piv["points"].join(piv["rebounds"], how="inner").join(piv["assists"], how="inner")
pg = pg.dropna(subset=["y_points", "y_rebounds", "y_assists"]).reset_index()
assert len(pg) == 12818, len(pg)

for stat in STATS:
    sh = SHORT[stat]
    pg[f"p{sh}"] = tail_prob(pg[f"mu_{stat}"], pg[f"disp_{stat}"], pg[f"family_{stat}"].iloc[0], 10.0)
    pg[f"hit{sh}"] = (pg[f"y_{stat}"] >= 10).astype(float)

validation = {"n_player_games": int(len(pg)), "marginals": {}}
for stat in STATS:
    sh = SHORT[stat]
    validation["marginals"][stat] = dict(mean_fair=float(pg[f"p{sh}"].mean()),
                                         realized=float(pg[f"hit{sh}"].mean()))
print(json.dumps(validation, indent=1))

# DD deciles from the RES-15 run (copula population, measured correlations)
dd = pd.read_parquet(W10.parent / "beezy/breadth-exam-outputs/ddtd/ddtd_rows.parquet",
                     columns=["date", "name_key", "dd_measured", "dd_y", "decile"])
pg = pg.merge(dd, on=["date", "name_key"], how="left")
print("rows with DD decile:", int(pg.decile.notna().sum()))

# ---------------------------------------------------------------- dist_frame extras (pid, line, consensus)
dfm = pd.read_parquet(MAW / "dist_frame.parquet",
                      columns=["date", "player", "stat", "master_pid", "line", "p_over_cons"])
# stage_dists.py overwrote dist_frame's own name_key with its norm(player); replicate it exactly
import re as _re, unicodedata as _ud
def _norm(s):
    if not isinstance(s, str):
        return ""
    s = _ud.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = _re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return _re.sub(r"\s+", " ", s).strip()
dfm["name_key"] = dfm["player"].map(_norm)
dfm = dfm.drop(columns=["player"])
dfm = dfm[dfm.stat.isin(list(STATS))]
assert not dfm.duplicated(["date", "name_key", "stat"]).any()
pid_map = (dfm.drop_duplicates(["date", "name_key"]).set_index(["date", "name_key"])["master_pid"])
pg = pg.join(pid_map.rename("master_pid"), on=["date", "name_key"])
for stat in STATS:
    s = (dfm[dfm.stat == stat].set_index(["date", "name_key"])[["line", "p_over_cons"]]
         .rename(columns={"line": f"line_{stat}", "p_over_cons": f"pcons_{stat}"}))
    pg = pg.join(s, on=["date", "name_key"])
print("pid coverage:", float(pg.master_pid.notna().mean()))
print("line coverage:", {s: float(pg[f"line_{s}"].notna().mean()) for s in STATS})

# ---------------------------------------------------------------- box-score master: minutes + history
m = pd.read_csv(MASTER, usecols=["date", "player_id", "starter", "played", "minutes",
                                 "points", "rebounds", "assists"], low_memory=False)
m = m[m.date >= "2024-10-01"].copy()
def parse_min(x):
    if isinstance(x, str) and ":" in x:
        a, b = x.split(":", 1)
        try:
            return float(a) + float(b) / 60.0
        except ValueError:
            return 0.0
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0
m["min_f"] = m["minutes"].map(parse_min)
m["starter_b"] = m["starter"].astype(str).str.lower().isin(["true", "1", "1.0"])
m = m.sort_values(["player_id", "date"]).reset_index(drop=True)

# validate the minutes join on the frame's own outcomes
game = m.drop_duplicates(["player_id", "date"]).set_index(["player_id", "date"])
pg["min_real"] = [game["min_f"].get((p, dt), np.nan) for p, dt in zip(pg.master_pid, pg.date)]
pg["starter"] = [game["starter_b"].get((p, dt), np.nan) for p, dt in zip(pg.master_pid, pg.date)]
val = {}
for stat in STATS:
    gm = [game[stat].get((p, dt), np.nan) for p, dt in zip(pg.master_pid, pg.date)]
    gm = np.asarray(gm, dtype=float)
    ok = ~np.isnan(gm)
    val[stat] = dict(master_match_rate_among_matched=float(np.mean(gm[ok] == pg[f"y_{stat}"].to_numpy()[ok])),
                     master_missing=int(np.isnan(gm).sum()))
val["minutes_missing"] = int(pg.min_real.isna().sum())
val["minutes_zero_rows"] = int((pg.min_real == 0).sum())
print(json.dumps(val, indent=1))
(OUT / "minutes_join_validation.json").write_text(json.dumps(val, indent=1))

# ---------------------------------------------------------------- trailing history features (prior played games)
played = m[m.min_f > 0].copy()
hist = {pid: g for pid, g in played.groupby("player_id")}
def ewm(vals, halflife=8.0):
    v = np.asarray(vals, dtype=float); n = len(v)
    w = 0.5 ** ((n - 1 - np.arange(n)) / halflife)
    return float(np.sum(w * v) / np.sum(w))

feats = []
for pid, dt in zip(pg.master_pid, pg.date):
    g = hist.get(pid)
    if g is None:
        feats.append((np.nan,) * 8); continue
    dates = g["date"].to_numpy()
    k = int(np.searchsorted(dates, dt))          # rows strictly before the target date
    prior = g.iloc[:k]
    mins = prior["min_f"].to_numpy()
    if len(mins) >= 10:
        l10 = mins[-10:]
        sd10 = float(np.std(l10, ddof=1)); trend = float(l10[-3:].mean() - l10.mean())
        sk10 = float(stats.skew(l10, bias=False))
    else:
        sd10 = trend = sk10 = np.nan
    min_proj = ewm(mins[-20:], 8.0) if len(mins) >= 4 else np.nan
    role = tuple(float(prior[s].to_numpy()[-10:].mean()) if len(mins) >= 1 else np.nan for s in STATS)
    feats.append((sd10, trend, sk10, min_proj) + role + (float(len(mins)),))
pg[["sd10", "trend", "skew10", "min_proj", "role_points", "role_rebounds", "role_assists",
    "n_prior_played"]] = pd.DataFrame(feats, index=pg.index)

pg["stable"] = (pg.sd10 < 3.5) & (pg.trend.abs() <= 2.5)
pg["shrinking"] = pg.trend <= -3.0
pg["expanding"] = pg.trend >= 3.0
pg["highvol"] = pg.sd10 >= 5.0
pg["skew_stratum"] = (pg.skew10 < -0.5) & (pg.trend.abs() <= 2.5)
pg["stable_starter"] = pg.stable & (pg.starter == True)  # noqa: E712
pg.to_parquet(OUT / "analysis_frame.parquet", index=False)
print("strata sizes:", {c: int(pg[c].sum()) for c in
      ["stable", "shrinking", "expanding", "highvol", "skew_stratum", "stable_starter"]})
print("min_proj coverage:", float(pg.min_proj.notna().mean()))

# ================================================================ diagnostics
def boot_ci(delta, reps=2000):
    delta = np.asarray(delta, dtype=float); delta = delta[~np.isnan(delta)]
    n = len(delta)
    if n == 0:
        return (np.nan, np.nan, 0)
    means = []
    for i in range(0, reps, 500):
        idx = rng.integers(0, n, size=(min(500, reps - i), n))
        means.append(delta[idx].mean(axis=1))
    b = np.concatenate(means)
    return (float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5)), n)

def gap_row(frame, stat, label):
    sh = SHORT[stat]
    dd_ = frame[f"p{sh}"].to_numpy() - frame[f"hit{sh}"].to_numpy()
    lo, hi, n = boot_ci(dd_)
    k = int(frame[f"hit{sh}"].sum()); nn = int(frame[f"hit{sh}"].count())
    bt = stats.binomtest(k, nn, float(frame[f"p{sh}"].mean())) if nn else None
    return dict(stratum=label, stat=stat, n=nn, mean_fair=float(frame[f"p{sh}"].mean()),
                realized=float(frame[f"hit{sh}"].mean()), delta_pp=float(dd_.mean() * 100),
                ci_lo_pp=lo * 100, ci_hi_pp=hi * 100,
                binom_p=float(bt.pvalue) if bt else np.nan)

rows = []
for stat in STATS:
    rows.append(gap_row(pg, stat, "full_sample"))
full = pd.DataFrame(rows)
full.to_csv(OUT / "full_sample_gaps.csv", index=False)
print(full.to_string())

STRATA = ["stable", "shrinking", "expanding", "highvol", "skew_stratum", "stable_starter"]
srows = []
for c in STRATA:
    sub = pg[pg[c] == True]  # noqa: E712
    for stat in STATS:
        srows.append(gap_row(sub, stat, c))
# projected-minutes bands + starter/bench (Q2(c) additional stratifications)
pg["minband"] = pd.cut(pg.min_proj, [0, 15, 25, 32, 200], labels=["<15", "[15,25)", "[25,32)", ">=32"])
for band in ["<15", "[15,25)", "[25,32)", ">=32"]:
    sub = pg[pg.minband == band]
    for stat in STATS:
        srows.append(gap_row(sub, stat, f"minband_{band}"))
for lab, sub in [("starter", pg[pg.starter == True]), ("bench", pg[pg.starter == False])]:  # noqa: E712
    for stat in STATS:
        srows.append(gap_row(sub, stat, lab))
strata = pd.DataFrame(srows)
strata.to_csv(OUT / "strata_gaps.csv", index=False)
print(strata.to_string())

def delta_of(frame, stat):
    sh = SHORT[stat]
    return float((frame[f"p{sh}"] - frame[f"hit{sh}"]).mean() * 100)

# ---- oracle (realized minutes substituted for projected, rate rescaling) ----
pg["min_ratio"] = pg.min_real / pg.min_proj
for stat in STATS:
    sh = SHORT[stat]
    fam = pg[f"family_{stat}"].iloc[0]
    mu_or = pg[f"mu_{stat}"] * pg.min_ratio
    disp_or = pg[f"disp_{stat}"] if fam == "negbin" else pg[f"disp_{stat}"] * pg.min_ratio
    pg[f"por{sh}"] = tail_prob(mu_or, disp_or, fam, 10.0)
orows = []
for stat in STATS:
    sh = SHORT[stat]
    sub = pg[pg[f"por{sh}"].notna()]
    dd_ = sub[f"por{sh}"].to_numpy() - sub[f"hit{sh}"].to_numpy()
    lo, hi, n = boot_ci(dd_)
    orows.append(dict(stat=stat, n=n, oracle_delta_pp=float(dd_.mean() * 100),
                      ci_lo_pp=lo * 100, ci_hi_pp=hi * 100,
                      model_delta_same_rows_pp=float((sub[f"p{sh}"] - sub[f"hit{sh}"]).mean() * 100)))
oracle = pd.DataFrame(orows)
oracle.to_csv(OUT / "oracle_gaps.csv", index=False)
print(oracle.to_string())

# oracle + model gaps by DD decile (copula subset)
dec_rows = []
cop = pg[pg.decile.notna()].copy()
for dec in range(10):
    sub = cop[cop.decile == dec]
    r = dict(decile=dec, n=len(sub), dd_fair=float(sub.dd_measured.mean()),
             dd_realized=float(sub.dd_y.mean()), dd_gap_pp=float((sub.dd_measured - sub.dd_y).mean() * 100))
    for stat in STATS:
        sh = SHORT[stat]
        r[f"model_delta_{stat}_pp"] = float((sub[f"p{sh}"] - sub[f"hit{sh}"]).mean() * 100)
        s2 = sub[sub[f"por{sh}"].notna()]
        r[f"oracle_delta_{stat}_pp"] = float((s2[f"por{sh}"] - s2[f"hit{sh}"]).mean() * 100) if len(s2) else np.nan
    dec_rows.append(r)
deciles = pd.DataFrame(dec_rows)
deciles.to_csv(OUT / "oracle_by_decile.csv", index=False)
print(deciles.to_string())

# (c) indict rule 3: D0 underprediction excluding minutes jumps > +6 over projected
d0 = cop[cop.decile == 0]
d0_under = float((d0.dd_y - d0.dd_measured).mean() * 100)
d0x = d0[~((d0.min_real - d0.min_proj) > 6)]
d0x_under = float((d0x.dd_y - d0x.dd_measured).mean() * 100) if len(d0x) else np.nan
c_rule3 = dict(d0_underprediction_pp=d0_under, d0_n=int(len(d0)),
               d0_excl_jumps_underprediction_pp=d0x_under, d0_excl_n=int(len(d0x)),
               reduction_pct=float(100 * (d0_under - d0x_under) / d0_under) if d0_under else np.nan)
print(json.dumps(c_rule3, indent=1))

# ---- cause (b): dispersion ratio in the stable subset ----
stable = pg[pg.stable == True]  # noqa: E712
b_rows = []
for stat in STATS:
    fam = pg[f"family_{stat}"].iloc[0]
    resid = stable[f"y_{stat}"].to_numpy() - stable[f"mu_{stat}"].to_numpy()
    mv = model_var(stable[f"mu_{stat}"], stable[f"disp_{stat}"], fam)
    b_rows.append(dict(stat=stat, n=len(stable), mean_bias_mu=float(resid.mean()),
                       r_var_var_over_meanvar=float(np.var(resid, ddof=1) / mv.mean()),
                       r_var_mse_over_meanvar=float(np.mean(resid ** 2) / mv.mean())))
b_rvar = pd.DataFrame(b_rows)
b_rvar.to_csv(OUT / "b_dispersion_ratio.csv", index=False)
print(b_rvar.to_string())

# (b) iso-quantile cross-stat test: Points at 25+ / 30+
iso = {}
for thr, lab in ((25.0, "points_25plus"), (30.0, "points_30plus")):
    p = tail_prob(pg.mu_points, pg.disp_points, "normal", thr)
    hit = (pg.y_points >= thr).astype(float)
    iso[lab] = dict(n=len(pg), mean_fair=float(p.mean()), realized=float(hit.mean()),
                    delta_pp=float((p - hit).mean() * 100))
print(json.dumps(iso, indent=1))
(OUT / "b_iso_quantile.json").write_text(json.dumps(iso, indent=1))

# (b) z10 bins + integer-rung exceedance (full population)
zbins = [(-np.inf, 0.0), (0.0, 0.75), (0.75, 1.5), (1.5, 2.25), (2.25, np.inf)]
zlab = ["<0", "[0,0.75)", "[0.75,1.5)", "[1.5,2.25)", ">=2.25"]
zrows, rrows = [], []
for stat in STATS:
    fam = pg[f"family_{stat}"].iloc[0]
    sd = np.sqrt(model_var(pg[f"mu_{stat}"], pg[f"disp_{stat}"], fam))
    z10 = (9.5 - pg[f"mu_{stat}"]) / sd
    for (a, b), lab in zip(zbins, zlab):
        m = (z10 >= a) & (z10 < b)
        if m.sum():
            zrows.append(dict(stat=stat, z10_bin=lab, n=int(m.sum()),
                              delta_pp=float((pg.loc[m, f"p{SHORT[stat]}"] - pg.loc[m, f"hit{SHORT[stat]}"]).mean() * 100)))
    for k in range(4, 13):
        pk = tail_prob(pg[f"mu_{stat}"], pg[f"disp_{stat}"], fam, float(k))
        hitk = (pg[f"y_{stat}"] >= k).astype(float)
        rrows.append(dict(stat=stat, rung=k, mean_fair=float(pk.mean()), realized=float(hitk.mean()),
                          delta_pp=float((pk - hitk).mean() * 100)))
zdf = pd.DataFrame(zrows); zdf.to_csv(OUT / "b_z10_bins.csv", index=False)
rdf = pd.DataFrame(rrows); rdf.to_csv(OUT / "b_rungs.csv", index=False)
print(zdf.to_string()); print(rdf.to_string())

# ---- cause (e): calibration slope + shrunk-mean recomputation ----
def calib_slope(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
    x = np.log(p / (1 - p)); y = np.asarray(y, dtype=float)
    X = np.column_stack([np.ones_like(x), x])
    beta = np.zeros(2)
    for _ in range(50):
        eta = X @ beta; mu = 1 / (1 + np.exp(-eta))
        W = mu * (1 - mu)
        g = X.T @ (y - mu); H = X.T @ (X * W[:, None])
        step = np.linalg.solve(H + 1e-9 * np.eye(2), g)
        beta = beta + step
        if np.max(np.abs(step)) < 1e-10:
            break
    return float(beta[1])

e_rows = []
for stat in STATS:
    sh = SHORT[stat]
    e_rows.append(dict(stat=stat, beta_hat=calib_slope(pg[f"p{sh}"], pg[f"hit{sh}"])))
e_cal = pd.DataFrame(e_rows)
e_cal.to_csv(OUT / "e_calibration_slopes.csv", index=False)
print(e_cal.to_string())

sh_rows = []
for w in (0.7, 0.8, 0.9):
    for stat in STATS:
        sh = SHORT[stat]; fam = pg[f"family_{stat}"].iloc[0]
        mu_sh = w * pg[f"mu_{stat}"] + (1 - w) * pg[f"role_{stat}"]
        p_sh = tail_prob(mu_sh, pg[f"disp_{stat}"], fam, 10.0)
        base = delta_of(pg, stat)
        d_new = float((p_sh - pg[f"hit{sh}"]).mean() * 100)
        r = dict(w=w, stat=stat, delta_pp=d_new, base_delta_pp=base,
                 reduction_pct=float(100 * (base - d_new) / base) if base else np.nan)
        sh_rows.append(r)
shrunk = pd.DataFrame(sh_rows)
shrunk.to_csv(OUT / "e_shrunk_gaps.csv", index=False)
print(shrunk.to_string())

# shrunk decile profile (D0, D6-8) on the copula subset, per w
prof = []
for w in (0.7, 0.8, 0.9):
    for stat in STATS:
        sh = SHORT[stat]; fam = pg[f"family_{stat}"].iloc[0]
        mu_sh = w * pg[f"mu_{stat}"] + (1 - w) * pg[f"role_{stat}"]
        pg[f"psh{sh}"] = tail_prob(mu_sh, pg[f"disp_{stat}"], fam, 10.0)
    copx = pg[pg.decile.notna()]
    for dec in (0, 6, 7, 8):
        sub = copx[copx.decile == dec]
        r = dict(w=w, decile=dec, n=len(sub))
        for stat in STATS:
            sh = SHORT[stat]
            r[f"base_{stat}_pp"] = float((sub[f"p{sh}"] - sub[f"hit{sh}"]).mean() * 100)
            r[f"shrunk_{stat}_pp"] = float((sub[f"psh{sh}"] - sub[f"hit{sh}"]).mean() * 100)
        prof.append(r)
prof = pd.DataFrame(prof)
prof.to_csv(OUT / "e_shrunk_decile_profile.csv", index=False)
print(prof.to_string())

# ---- cause (a): market-only distribution by inversion from (line, p_over_cons, disp) ----
def invert_mu(disp, family, line, p_target):
    lo = np.full(len(disp), 1e-4); hi = np.full(len(disp), 200.0)
    pt = np.clip(np.asarray(p_target, dtype=float), 1e-6, 1 - 1e-6)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        pm = tail_prob(mid, disp, family, np.asarray(line, dtype=float) + 0.5)
        gt = pm > pt
        hi = np.where(gt, mid, hi); lo = np.where(gt, lo, mid)
    return 0.5 * (lo + hi)

a_rows = []
for stat in STATS:
    sh = SHORT[stat]; fam = pg[f"family_{stat}"].iloc[0]
    sub = pg[pg[f"pcons_{stat}"].notna()].copy()
    mu_mkt = invert_mu(sub[f"disp_{stat}"].to_numpy(), fam, sub[f"line_{stat}"].to_numpy(),
                       sub[f"pcons_{stat}"].to_numpy())
    p_mkt = tail_prob(mu_mkt, sub[f"disp_{stat}"], fam, 10.0)
    a_rows.append(dict(stat=stat, n=len(sub),
                       delta_model_pp=float((sub[f"p{sh}"] - sub[f"hit{sh}"]).mean() * 100),
                       delta_market_pp=float((p_mkt - sub[f"hit{sh}"]).mean() * 100),
                       mean_p_model=float(sub[f"p{sh}"].mean()), mean_p_market=float(p_mkt.mean()),
                       realized=float(sub[f"hit{sh}"].mean())))
    pg.loc[sub.index, f"pmkt{sh}"] = p_mkt
a_df = pd.DataFrame(a_rows)
a_df.to_csv(OUT / "a_market_inversion.csv", index=False)
print(a_df.to_string())

# ---- cause (d): quoted vs unquoted within DD deciles (AN milestone subset) ----
pr = pd.read_parquet(W10 / "out/priced.parquet",
                     columns=["league", "stat", "surface", "date", "game_date", "name_key", "threshold"])
ms = pr[(pr.league == "nba") & (pr.surface == "milestone") & (pr.threshold == 10)]
qset = set(zip(ms.game_date.astype(str), ms.name_key, ms.stat))
d_rows = []
for stat in STATS:
    sh = SHORT[stat]
    q = np.array([(dt, nk, stat) in qset for dt, nk in zip(pg.date, pg.name_key)])
    for lab, mask in (("quoted", q), ("unquoted", ~q)):
        sub = pg[mask]
        d_rows.append(dict(stat=stat, group=lab, n=int(mask.sum()),
                           delta_pp=float((sub[f"p{sh}"] - sub[f"hit{sh}"]).mean() * 100)))
    copq = pg[q & pg.decile.notna()]; copu = pg[(~q) & pg.decile.notna()]
    for dec in range(10):
        sq, su = copq[copq.decile == dec], copu[copu.decile == dec]
        if len(sq) and len(su):
            d_rows.append(dict(stat=stat, group=f"decile{dec}", n=int(len(sq)),
                               delta_pp=float((sq[f"p{sh}"] - sq[f"hit{sh}"]).mean() * 100),
                               unquoted_delta_pp=float((su[f"p{sh}"] - su[f"hit{sh}"]).mean() * 100),
                               diff_pp=float((sq[f"p{sh}"] - sq[f"hit{sh}"]).mean() * 100
                                             - (su[f"p{sh}"] - su[f"hit{sh}"]).mean() * 100)))
d_df = pd.DataFrame(d_rows)
d_df.to_csv(OUT / "d_quoted_unquoted.csv", index=False)
print(d_df.to_string())
pg.to_parquet(OUT / "analysis_frame_full.parquet", index=False)
print("DONE part 3")
