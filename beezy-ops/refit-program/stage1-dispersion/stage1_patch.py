"""Stage-1 dispersion patch for NBA Assists and Threes (RUL-20261201-B, Pull-Forward 1).

Inputs (all on disk, nothing fabricated):
  * Graded model rows: res07-work/out/nba/priced.parquet -- the serving engine
    (empirical_ewm_v2 / hier_v1 family) replayed walk-forward over historical
    BettingPros consensus lines. Per row: mu_ship_noabs (model mean),
    p_ship_noabs (model P(over) at the market line), the actual stat value and
    the over outcome. Variant used: ship_noabs (shipped engine, no oracle
    absence leak).
  * Minutes: nba05-work/player_boxscores_master.csv (actual minutes per
    player-game). Predicted minutes are reconstructed exactly the way the
    engine forms them: EWM (halflife 8 games) over the player's last <=20
    prior played games, minimum 4 prior games.

Method:
  1. Invert the NegBin dispersion (alpha) implied by each priced (mu, p, line)
     triple on a sample -> the effective dispersion the shipped probabilities
     actually carried.
  2. Empirical minutes-error relative variance v_emp from EWM residuals,
     estimated on the FIT window only.
  3. Convolution variants (law of total variance: minutes noise adds relative
     variance on top of the count NegBin, i.e. alpha grows):
       conv_full  : alpha + v_emp            (the ruling's literal patch)
       conv_short : alpha + shortfall, where shortfall is the fit-window gap
                    between the total dispersion the counts actually show
                    against the pregame mu and the alpha already shipped
                    (double-count-controlled sensitivity).
  4. Two-parameter Platt layer on logit(p), fit on the FIT window only,
     applied to the holdout (plus a raw+Platt ablation).
  5. Grade every variant on the SAME holdout rows: calibration slope and
     intercept (logistic recalibration, IRLS, the Nov 24 audit's method),
     ECE in 10 equal-mass bins, log loss, Brier, and the count dispersion
     ratio kappa = mean(((y - mu)/sd_model)^2).

Windows (strict out-of-time): FIT = date < 2024-10-01; HOLDOUT = date >= 2024-10-01.
"""
import json, math, os, sys, unicodedata
import numpy as np
import pandas as pd
from scipy.stats import nbinom
from scipy.optimize import brentq

BEEZY = "/home/hatch/workspace/beezy"
OUT = os.path.join(BEEZY, "refit-program/stage1-dispersion/outputs")
os.makedirs(OUT, exist_ok=True)
FIT_END = "2024-10-01"
STATS = ["assists", "threes"]
RNG = np.random.default_rng(20261201)


def norm(name):
    if name is None:
        return ""
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", " ").replace("'", " ").replace("-", " ")
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv")]
    return " ".join(toks)


def clip(p, lo=1e-6, hi=1 - 1e-6):
    return np.clip(np.asarray(p, float), lo, hi)


def nb_sf(mu, alpha, line):
    """P(Y > line) for NegBin with var = mu + alpha*mu^2 (scipy nbinom param)."""
    mu = np.asarray(mu, float)
    n = 1.0 / alpha
    return nbinom.sf(np.floor(np.asarray(line, float)), n, n / (n + mu))


# ---------------------------------------------------------------- metrics
def logit(p):
    p = clip(p)
    return np.log(p / (1 - p))


def recal_slope(p, y):
    """Logistic recalibration y ~ a + b*logit(p) by IRLS (audit-identical)."""
    p = np.asarray(p, float); y = np.asarray(y, float); n = len(y)
    x = logit(p); X = np.column_stack([np.ones(n), x])
    beta = np.zeros(2)
    XtWX = None
    for _ in range(50):
        eta = X @ beta; mu = 1 / (1 + np.exp(-eta))
        w = np.maximum(mu * (1 - mu), 1e-9)
        z = eta + (y - mu) / w
        XtWX = X.T @ (X * w[:, None]); XtWz = X.T @ (w * z)
        try:
            nb = np.linalg.solve(XtWX, XtWz)
        except np.linalg.LinAlgError:
            nb = beta
        if np.max(np.abs(nb - beta)) < 1e-8:
            beta = nb; break
        beta = nb
    try:
        cov = np.linalg.inv(XtWX); se = np.sqrt(np.diag(cov))
    except Exception:
        se = [np.nan, np.nan]
    return float(beta[0]), float(beta[1]), float(se[1])


def ece_equal_mass(p, y, bins=10):
    p = np.asarray(p, float); y = np.asarray(y, float); n = len(y)
    order = np.argsort(p)
    edges = np.linspace(0, n, bins + 1).astype(int)
    out = 0.0
    for b in range(bins):
        idx = order[edges[b]:edges[b + 1]]
        if len(idx):
            out += (len(idx) / n) * abs(y[idx].mean() - p[idx].mean())
    return float(out)


def logloss(p, y):
    p = clip(p); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def grade(p, y, counts, mu, alpha):
    a, b, bse = recal_slope(p, y)
    sd = np.sqrt(mu + alpha * mu * mu)
    kappa = float(np.mean(((counts - mu) / sd) ** 2))
    return dict(n=int(len(y)), slope=b, slope_se=bse, intercept=a,
                ece_eqmass=ece_equal_mass(p, y), logloss=logloss(p, y),
                brier=float(np.mean((np.asarray(p, float) - y) ** 2)),
                kappa_count=kappa)


# ---------------------------------------------------------------- data
print("loading priced rows ...", flush=True)
P = pd.read_parquet(
    os.path.join(BEEZY, "res07-work/out/nba/priced.parquet"),
    columns=["date", "season", "player", "name_key", "team_m", "stat", "line",
             "y", "over", "push", "mu_ship_noabs", "p_ship_noabs", "p_over_cons"])
P = P[P["stat"].isin(STATS)].copy()
P = P[P["mu_ship_noabs"].notna() & P["p_ship_noabs"].notna() & P["y"].notna()]
P = P[(P["mu_ship_noabs"] > 0) & (~P["push"].fillna(False))]
P["date"] = P["date"].astype(str)
P = P.rename(columns={"mu_ship_noabs": "mu", "p_ship_noabs": "p_raw",
                      "y": "count", "over": "ybin"})
print("priced rows:", len(P), P.groupby("stat").size().to_dict(), flush=True)

print("loading master minutes ...", flush=True)
M = pd.read_csv(os.path.join(BEEZY, "nba05-work/player_boxscores_master.csv"),
                usecols=["date", "name", "team_abbr", "played", "minutes"])
mm = M["minutes"].astype(str).str.split(":")
M["mins"] = mm.str[0].astype(float) + mm.str[1].fillna("0").astype(float) / 60.0
M["pnorm"] = M["name"].map(norm)
M = M[(M["played"] == True) & (M["mins"] > 0)].copy()
M = M.sort_values(["pnorm", "date"]).reset_index(drop=True)

# EWM minutes prediction (halflife 8, last <=20 prior played games, >=4 prior)
def ewm_pred(mins_hist):
    v = np.asarray(mins_hist[-20:], float)
    n = len(v)
    w = 0.5 ** ((n - 1 - np.arange(n)) / 8.0)
    return float(np.sum(w * v) / np.sum(w))

preds = np.full(len(M), np.nan)
pos = {idx: k for k, idx in enumerate(M.index)}
for _, g in M.groupby("pnorm", sort=False):
    idxs = list(g.index); vals = g["mins"].to_numpy()
    hist = []
    for k, gi in enumerate(idxs):
        if len(hist) >= 4:
            preds[pos[gi]] = ewm_pred(hist)
        hist.append(vals[k])
M["pred_min"] = preds
RES = M[M["pred_min"].notna()][["pnorm", "team_abbr", "date", "mins", "pred_min"]].copy()
RES["rel_err"] = (RES["mins"] - RES["pred_min"]) / RES["pred_min"]
print("minutes residuals:", len(RES), flush=True)
RES.to_parquet(os.path.join(OUT, "minutes_residuals.parquet"), index=False)

# join residuals onto priced rows (player, team, date)
P["pnorm"] = P["name_key"].map(norm)
P = P.merge(RES, left_on=["pnorm", "team_m", "date"],
            right_on=["pnorm", "team_abbr", "date"], how="left", suffixes=("", "_r"))
match_rate = float(P["pred_min"].notna().mean())
print("priced rows with a minutes residual:", round(match_rate, 4), flush=True)

fit_mask = P["date"] < FIT_END
hold_mask = ~fit_mask

# ------------------------------------------- 1) implied alpha (sampled)
def implied_alpha(mu, p, line):
    f = lambda a: nb_sf(mu, a, line) - p
    try:
        if f(1e-4) > 0:  # even the tightest NB is too wide -> alpha below grid
            return np.nan
        if f(5.0) < 0:
            return np.nan
        return brentq(f, 1e-4, 5.0, xtol=1e-4)
    except Exception:
        return np.nan

alpha0 = {}
alpha0_inv = {}
for stat in STATS:
    sub = P[(P["stat"] == stat) & fit_mask]
    samp = sub.sample(min(6000, len(sub)), random_state=7)
    vals = [implied_alpha(r.mu, r.p_raw, r.line) for r in samp.itertuples()]
    vals = np.array([v for v in vals if v == v])
    alpha0_inv[stat] = dict(median=float(np.median(vals)) if len(vals) else None,
                            n_invertible=int(len(vals)), n_sampled=int(len(samp)))
    # robust base dispersion: alpha minimizing squared distance between the
    # NegBin(mu, alpha) tail and the shipped probability on fit rows
    gs = sub.sample(min(20000, len(sub)), random_state=11)
    grid = np.array([0.02, 0.04, 0.06, 0.08, 0.10, 0.13, 0.16, 0.20, 0.25, 0.30,
                     0.40, 0.55, 0.75, 1.0])
    errs = [float(np.mean((nb_sf(gs["mu"], a, gs["line"]) - gs["p_raw"]) ** 2)) for a in grid]
    alpha0[stat] = float(grid[int(np.argmin(errs))])
    print(f"alpha {stat}: grid-fit {alpha0[stat]:.3f} (mse {min(errs):.5f}); "
          f"inversion median {alpha0_inv[stat]['median']} on "
          f"{alpha0_inv[stat]['n_invertible']}/{alpha0_inv[stat]['n_sampled']} invertible rows", flush=True)

# ------------------------------------------- 2) empirical minutes variance (fit window)
res_fit = RES[RES["date"] < FIT_END]
v_emp_second = float(np.mean(res_fit["rel_err"] ** 2))
v_emp_centered = float(np.var(res_fit["rel_err"]))
print(f"v_emp (fit window): second-moment {v_emp_second:.4f}, centered {v_emp_centered:.4f}, "
      f"bias {res_fit['rel_err'].mean():+.4f}, n={len(res_fit)}", flush=True)
band_rows = []
for lo, hi in [(0, 15), (15, 25), (25, 32), (32, 60)]:
    b = res_fit[(res_fit["pred_min"] >= lo) & (res_fit["pred_min"] < hi)]
    if len(b) > 200:
        band_rows.append(dict(band=f"{lo}-{hi}", n=int(len(b)),
                              v_second=float(np.mean(b["rel_err"] ** 2)),
                              v_centered=float(np.var(b["rel_err"]))))
pd.DataFrame(band_rows).to_csv(os.path.join(OUT, "minutes_variance_by_band.csv"), index=False)

# band-specific minutes variance (fit window), for the band-aware convolution
BANDS = [(0, 15), (15, 25), (25, 32), (32, 60)]
band_v = {}
for lo, hi in BANDS:
    b = res_fit[(res_fit["pred_min"] >= lo) & (res_fit["pred_min"] < hi)]
    band_v[(lo, hi)] = float(np.mean(b["rel_err"] ** 2)) if len(b) > 200 else v_emp_second

def row_band_v(pred_min):
    out = np.full(len(pred_min), v_emp_second)
    pm = np.asarray(pred_min, float)
    for (lo, hi), v in band_v.items():
        m = (pm >= lo) & (pm < hi)
        out[m] = v
    return out

# ------------------------------------------- 3) fit-window total-dispersion shortfall
shortfall = {}
for stat in STATS:
    sub = P[(P["stat"] == stat) & fit_mask]
    v_tot = (np.mean((sub["count"] - sub["mu"]) ** 2) - np.mean(sub["mu"])) / np.mean(sub["mu"] ** 2)
    shortfall[stat] = float(max(v_tot - alpha0[stat], 0.0))
    print(f"{stat}: fit-window total dispersion vs mu {v_tot:.4f}; shipped alpha {alpha0[stat]:.4f}; "
          f"shortfall {shortfall[stat]:.4f}", flush=True)

# ------------------------------------------- 4) Platt layer (fit window only)
def fit_platt(p, y):
    from sklearn.linear_model import LogisticRegression
    X = logit(p).reshape(-1, 1)
    lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
    lr.fit(X, np.asarray(y, int))
    return float(lr.intercept_[0]), float(lr.coef_[0][0])

def apply_platt(p, a, b):
    return 1 / (1 + np.exp(-(a + b * logit(p))))

# ------------------------------------------- 5) build variants + grade holdout
results = {}
graded_frames = []
for stat in STATS:
    F = P[(P["stat"] == stat) & fit_mask]
    H = P[(P["stat"] == stat) & hold_mask].copy()
    a0 = alpha0[stat]
    H["p_conv_full"] = nb_sf(H["mu"], a0 + v_emp_second, H["line"])
    H["p_conv_short"] = nb_sf(H["mu"], a0 + shortfall[stat], H["line"])
    H["alpha_band"] = a0 + row_band_v(H["pred_min"])
    H["p_conv_band"] = nbinom.sf(np.floor(H["line"]), 1.0 / H["alpha_band"],
                                 (1.0 / H["alpha_band"]) / ((1.0 / H["alpha_band"]) + H["mu"]))
    F_conv_full = nb_sf(F["mu"], a0 + v_emp_second, F["line"])
    F_conv_short = nb_sf(F["mu"], a0 + shortfall[stat], F["line"])
    F_alpha_band = a0 + row_band_v(F["pred_min"])
    F_conv_band = nbinom.sf(np.floor(F["line"]), 1.0 / F_alpha_band,
                            (1.0 / F_alpha_band) / ((1.0 / F_alpha_band) + F["mu"]))
    platt = {}
    for name, pf, ph in [("raw", F["p_raw"], H["p_raw"]),
                         ("conv_full", F_conv_full, H["p_conv_full"]),
                         ("conv_short", F_conv_short, H["p_conv_short"]),
                         ("conv_band", F_conv_band, H["p_conv_band"])]:
        a, b = fit_platt(pf, F["ybin"])
        platt[name] = (a, b)
        H[f"p_{name}_cal"] = apply_platt(ph, a, b)
    res = {}
    res["raw"] = grade(H["p_raw"], H["ybin"], H["count"], H["mu"], a0)
    res["conv_full"] = grade(H["p_conv_full"], H["ybin"], H["count"], H["mu"], a0 + v_emp_second)
    res["conv_short"] = grade(H["p_conv_short"], H["ybin"], H["count"], H["mu"], a0 + shortfall[stat])
    res["conv_band"] = grade(H["p_conv_band"], H["ybin"], H["count"], H["mu"],
                             float(np.mean(H["alpha_band"])))
    # per-row kappa for conv_band, computed exactly
    sd_band = np.sqrt(H["mu"] + H["alpha_band"] * H["mu"] ** 2)
    res["conv_band"]["kappa_count"] = float(np.mean(((H["count"] - H["mu"]) / sd_band) ** 2))
    for name in ["raw", "conv_full", "conv_short", "conv_band"]:
        # kappa for calibrated rows uses the same count dispersion as its base variant
        base_alpha = {"raw": a0, "conv_full": a0 + v_emp_second,
                      "conv_short": a0 + shortfall[stat],
                      "conv_band": float(np.mean(H["alpha_band"]))}[name]
        res[f"{name}_cal"] = grade(H[f"p_{name}_cal"], H["ybin"], H["count"], H["mu"], base_alpha)
        if name == "conv_band":
            res[f"{name}_cal"]["kappa_count"] = res["conv_band"]["kappa_count"]
    results[stat] = dict(alpha0=a0, alpha0_inversion=alpha0_inv[stat],
                         shortfall=shortfall[stat],
                         platt={k: dict(a=v[0], b=v[1]) for k, v in platt.items()},
                         variants=res, holdout_n=int(len(H)), fit_n=int(len(F)))
    graded_frames.append(H[["date", "season", "player", "stat", "line", "count", "ybin",
                            "mu", "p_raw", "p_conv_full", "p_conv_short", "p_conv_band",
                            "p_raw_cal", "p_conv_full_cal", "p_conv_short_cal",
                            "p_conv_band_cal", "alpha_band",
                            "pred_min", "mins"]])
    print(f"== {stat} graded (holdout n={len(H)})", flush=True)

G = pd.concat(graded_frames, ignore_index=True)
G.to_parquet(os.path.join(OUT, "holdout_graded.parquet"), index=False)

summary = dict(
    inputs=dict(priced="res07-work/out/nba/priced.parquet (ship_noabs)",
                master="nba05-work/player_boxscores_master.csv",
                fit_window=f"date < {FIT_END}", holdout=f"date >= {FIT_END}",
                minutes_match_rate=match_rate),
    v_emp=dict(second_moment=v_emp_second, centered=v_emp_centered,
               fit_n=int(len(res_fit)),
               by_band={f"{lo}-{hi}": band_v[(lo, hi)] for lo, hi in BANDS}),
    alpha0=alpha0, shortfall=shortfall, results=results)
with open(os.path.join(OUT, "metrics.json"), "w") as f:
    json.dump(summary, f, indent=1, default=str)
print(json.dumps({s: {v: round(m["slope"], 3) for v, m in results[s]["variants"].items()}
                  for s in STATS}, indent=1))
print("DONE")
