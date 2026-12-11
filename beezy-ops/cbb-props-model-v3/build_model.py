"""MOD-CBB-PROPS-v3: CBB player props, third version. REBOUNDS ONLY.

Points is settled and untouched: its v1 PASS (Tier-2 blend-only, shadow)
stands and v2 declared its main-line slope defect structural. This build
does not read, refit, or re-grade points.

DESIGN, stated before any v3 test-fold number was produced. Everything
not named below is inherited from v2 (and v1) unchanged: the BNK-24
frames, the sportsdataverse outcomes, the minutes-first bottom-up count
model with model A (no opponent term), band dispersion (R2's fitted
bands; a closed target, carried only because the control is R3), the
walk-forward folds 2023-24 / 2024-25 / 2025-26 against the POWER-devig
consensus close, the Tier-2 bars, and the executable grade against the
open at v1's cost rule (consensus open prob + 0.01, fire at edge >=
+0.025, open prob in [0.15, 0.85]). No fitting touches the test folds:
every calibration fit at game date d uses prior seasons' close rows
plus current-season close rows from dates strictly before d.

CONTROL: R3, v2's combined configuration (band dispersion + unweighted
within-season recalibration), recomputed by v2's own code path below.
It must reproduce v2's published numbers: all-rungs LL 0.6834, paired
gain +0.0051 (LB +0.0037), ECE 0.0169, slope 1.097, bias +1.51pp pooled,
per-fold bias +1.17 / +0.31 / +2.96.

v2's failure was concentrated, and v3 implements exactly the two leads
v2's report recorded, pre-specified here, nothing improvised:

CHANGE 1 (V3a): current-season-weighted recalibration. In v2's R1/R3
fit at date d of test season S, the pool is P prior-season close rows
plus I_d in-season close rows (dates strictly before d), all at weight
1, so the current season's share of the fit falls as the priced pool
expands across years (2025-26: about 36k prior rows against about 15k
in-season). Change 1 gives prior-season rows a sample weight w_d and
in-season rows weight 1, where, with I_MIN = 250,
    rho_d  = min(1, I_d / I_MIN)                 (ramp)
    w*_d   = min(1, I_d / P)                     (pool-share target)
    w_d    = (1 - rho_d) * 1 + rho_d * w*_d.
At I_d = 0 this is exactly v2 (w = 1). Once the ramp completes
(I_d >= 250) and I_d <= P, the in-season effective mass is
I_d / (I_d + w_d * P) = 1/2: the current season carries at least half
the effective fit mass. Once I_d > P, w_d = 1 and the in-season share
exceeds half on its own. Refit cadence unchanged from v2 (refit when
the pool grows). Everything else about the recalibration is v2's R1.

CHANGE 2 (V3b): high-line level term. v2 left main lines above 6.5 at
+3.19pp (6.5 to 8.5) and +3.30pp (above 8.5) of bias under R3. The
calibration fit gains a second feature: h = 1 for a main line with
line > 6.5, else 0, fit jointly with the usual Platt slope and
intercept on the same pool, same dates, same strictly-prior rule
(uniform weights in V3b). The fitted coefficient on h is the level
term; it is applied to each row by its own h. No other rows change.

STABILITY GATE for change 2, decided before V3b/V3c are graded: fit
the two-feature model once per test fold on that fold's prior-seasons-
only pool (the fit that would govern the fold's first date). The term
is SUPPORTED only if, for every fold: (i) the prior pool holds at
least 300 rows with h = 1; (ii) the three fold-start coefficients on
h share one sign; (iii) each is at least twice its standard error
(SE from the inverse observed Fisher information at the fit); and
(iv) each has absolute value at most 1.0. If the gate fails, change 2
is not built: V3b and V3c are dropped and the v3 candidate is V3a
alone, and the report says the prior data did not support a stable
term rather than forcing one.

COMBINED (V3c): band dispersion + weighted recalibration + the
high-line term in the same fit (change-1 weights, two features). V3c
is the pre-specified v3 candidate when the gate passes.

VERDICT RULE, fixed in advance: rebounds PASSES (Tier-2 blend-only,
shadow) iff the candidate clears every Tier-2 prong on the all-rungs
scope: |bias| < 1.25pp, ECE < 0.030, slope in [0.85, 1.15], paired
gain lower bound > 0, blend uplift lower bound > 0 at every w in
[0.15, 0.40]. A passing single ablation does not ship if the candidate
fails (picking the best configuration on the test folds would be
grading on the test set).

STOP RULE, fixed in advance: if the candidate fails the bias bar,
this recalibration line of attack is exhausted. No v4 of the same
shape will be proposed; the report must then state what is left
(a fundamentally different level model, or fresh-season forward
data) instead.
"""
import json
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression

RNG = np.random.default_rng(20261202)
BASE = "/home/hatch/workspace/beezy"
OUT_DIR = f"{BASE}/cbb-props-model-v3"
TEST_SEASONS = ["2023-24", "2024-25", "2025-26"]
TRAIN_SEASONS = ["2021-22", "2022-23"]
MIN_BANDS = [(0.0, 15.0), (15.0, 22.0), (22.0, 28.0), (28.0, np.inf)]
I_MIN = 250          # change 1: ramp length, in in-season pool rows
MIN_H_ROWS = 300     # change 2 gate: minimum h=1 rows per prior pool

# ---------------------------------------------------------------- outcomes
# (feature pipeline copied verbatim from v1/v2 build_model.py)
out = pd.read_parquet(f"{BASE}/cbb-props/cbb_player_outcomes.parquet")
out["played"] = (~out.did_not_play) & (out.minutes.fillna(0) > 0)
out = out.sort_values(["athlete_id", "game_date", "game_id"]).reset_index(drop=True)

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
out = out.merge(tgk.rename(columns={"pace_rel": "t_pace", "defppp_rel": "t_def", "rebavail_rel": "t_reb"}),
                on=["game_id", "team_id"], how="left")
out = out.merge(tgk.rename(columns={"team_id": "opp_id", "pace_rel": "o_pace", "defppp_rel": "o_def",
                                      "rebavail_rel": "o_reb"}),
                on=["game_id", "opp_id"], how="left")
out["game_pace_rel"] = (out.t_pace.fillna(1.0) + out.o_pace.fillna(1.0)) / 2.0
out["mu_reb_A"] = out.exp_min * out.rpm * out.game_pace_rel

# ---------------------------------------------------------------- dispersion (rebounds)
def fit_r_mom(df):
    mu, y = df["mu_reb_A"].to_numpy(), df["reb"].to_numpy()
    denom = np.sum((y - mu) ** 2 - mu)
    if denom <= 0:
        return None
    return float(np.clip(np.sum(mu ** 2) / denom, 1.0, 200.0))

train_rows = out[(out.season_label.isin(TRAIN_SEASONS)) & (out.played) & (out.mu_reb_A > 0.5)]
R_GLOBAL = fit_r_mom(train_rows)
band_info = {}
for lo, hi in MIN_BANDS:
    sub = train_rows[(train_rows.exp_min >= lo) & (train_rows.exp_min < hi)]
    r_band = fit_r_mom(sub) if len(sub) >= 500 else None
    band_info[f"[{lo:g},{hi:g})"] = {"n_train": int(len(sub)),
                                     "r": (r_band if r_band is not None else R_GLOBAL),
                                     "fallback_to_global": bool(r_band is None)}
print(f"rebounds dispersion: global r={R_GLOBAL:.2f}; bands={band_info}")


def band_r(exp_min):
    r = np.full(len(exp_min), R_GLOBAL)
    em = np.asarray(exp_min, float)
    for (lo, hi), info in zip(MIN_BANDS, band_info.values()):
        m = (em >= lo) & (em < hi)
        r[m] = info["r"]
    return r


def p_over_r(mu, r, dnp, line):
    mu = np.asarray(mu, float)
    k = np.floor(np.asarray(line, float))
    sf = stats.nbinom.sf(k, r, r / (r + np.maximum(mu, 1e-9)))
    return (1.0 - dnp) * sf


feat = out.set_index(["athlete_id", "game_id"])[["exp_min", "mu_reb_A", "dnp_prob"]]

# ---------------------------------------------------------------- rebounds predictions
pr = pd.read_parquet(f"{BASE}/cbb-props/cbb_prices_rebounds.parquet")
pr = pr[pr.season_label.isin(season_order[:6])].copy()
pr = pr.join(feat, on=["athlete_id", "game_id"])
pr["p_raw_glob"] = p_over_r(pr.mu_reb_A, R_GLOBAL, pr.dnp_prob.fillna(0.02), pr.line)
pr["p_raw_band"] = p_over_r(pr.mu_reb_A, band_r(pr.exp_min.fillna(16.0).to_numpy()),
                            pr.dnp_prob.fillna(0.02), pr.line)
pr["y"] = np.where(pr.realized > pr.line, 1.0, np.where(pr.realized < pr.line, 0.0, np.nan))
idx = pr.sort_values("n_books").groupby(["event_id", "player_id", "snapshot"]).tail(1).index
pr["is_main"] = pr.index.isin(idx)
pr["h"] = (pr.is_main & (pr.line > 6.5)).astype(float)

close = pr[(pr.snapshot == "close") & pr.y.notna() & pr.p_raw_glob.notna()].copy()
open_ = pr[(pr.snapshot == "open") & pr.y.notna() & pr.p_raw_glob.notna()].copy()


# ---------------------------------------------------------------- calibration helpers (v2, verbatim)
def platt_fit(p, y):
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))).reshape(-1, 1)
    m = LogisticRegression(C=1e6, solver="lbfgs").fit(z, y)
    return float(m.coef_[0][0]), float(m.intercept_[0])


def platt_apply(p, a, b):
    p = np.asarray(p, float)
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    return 1.0 / (1.0 + np.exp(-(a * z + b)))


def calibrate_prior(close_df, open_df, raw_col, out_col):
    """v1 scheme: one Platt per test fold fit on all prior seasons' close rows."""
    for df_ in (close_df, open_df):
        df_[out_col] = np.nan
    for s in TEST_SEASONS:
        cal_src = close_df[close_df.season_label < s]
        a, b = platt_fit(cal_src[raw_col].to_numpy(), cal_src.y.to_numpy())
        for df_ in (close_df, open_df):
            m = df_.season_label == s
            df_.loc[m, out_col] = platt_apply(df_.loc[m, raw_col].to_numpy(), a, b)


def calibrate_inseason(close_df, open_df, raw_col, out_col):
    """Refit per game date on prior seasons + strictly prior in-season close rows."""
    for df_ in (close_df, open_df):
        df_[out_col] = np.nan
    for s in TEST_SEASONS:
        pool = close_df[close_df.season_label < s][[raw_col, "y"]].copy()
        dates = sorted(set(close_df.loc[close_df.season_label == s, "game_date"])
                       | set(open_df.loc[open_df.season_label == s, "game_date"]))
        last_fit_n, last_ab = -1, None
        for d in dates:
            if len(pool) != last_fit_n:
                last_ab = platt_fit(pool[raw_col].to_numpy(), pool.y.to_numpy())
                last_fit_n = len(pool)
            a, b = last_ab
            for df_ in (close_df, open_df):
                m = (df_.season_label == s) & (df_.game_date == d)
                if m.any():
                    df_.loc[m, out_col] = platt_apply(df_.loc[m, raw_col].to_numpy(), a, b)
            add = close_df[(close_df.season_label == s) & (close_df.game_date == d)][[raw_col, "y"]]
            if len(add):
                pool = pd.concat([pool, add], ignore_index=True)


# config -> (raw column, calibration scheme, calibrated column)
CONFIGS = {
    "R0_control": ("p_raw_glob", "prior", "p_R0"),
    "R1_recal": ("p_raw_glob", "inseason", "p_R1"),
    "R2_banddisp": ("p_raw_band", "prior", "p_R2"),
    "R3_combined": ("p_raw_band", "inseason", "p_R3"),
}
for name, (raw_col, scheme, out_col) in CONFIGS.items():
    if scheme == "prior":
        calibrate_prior(close, open_, raw_col, out_col)
    else:
        calibrate_inseason(close, open_, raw_col, out_col)
    print(f"calibrated {name}")

# ---------------------------------------------------------------- v3 calibration machinery
def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit_platt2(z, y, h=None, w=None):
    """Platt fit on logit p, optionally with the high-line indicator h and
    sample weights w. Returns (coef array, intercept)."""
    X = z.reshape(-1, 1) if h is None else np.column_stack([z, np.asarray(h, float)])
    m = LogisticRegression(C=1e6, solver="lbfgs").fit(X, y, sample_weight=w)
    return m.coef_[0].astype(float), float(m.intercept_[0])


def apply_platt2(p, h, coef, b):
    eta = coef[0] * logit(p) + b
    if len(coef) > 1:
        eta = eta + coef[1] * np.asarray(h, float)
    return 1.0 / (1.0 + np.exp(-eta))


def coef_ses(z, y, h, coef, b, w=None):
    """Standard errors from the inverse observed Fisher information at the fit."""
    X = np.column_stack([np.ones(len(z)), z, np.asarray(h, float)])
    beta = np.concatenate([[b], coef])
    eta = X @ beta
    pv = 1.0 / (1.0 + np.exp(-eta))
    W = pv * (1 - pv) * (np.asarray(w, float) if w is not None else 1.0)
    H = X.T @ (X * W[:, None])
    cov = np.linalg.inv(H)
    return np.sqrt(np.diag(cov))


def prior_weight(I, P):
    """Change 1 weighting rule, exactly as stated in the module docstring."""
    if P <= 0:
        return 1.0
    rho = min(1.0, I / I_MIN)
    w_star = min(1.0, I / P)
    return (1 - rho) + rho * w_star


def calibrate_v3(close_df, open_df, raw_col, out_col, use_h, use_w, track=None):
    """In-season recalibration per date (v2 cadence and strictly-prior rule),
    with optional current-season weighting (change 1) and optional high-line
    term (change 2). If track is a list, per-refit diagnostics are appended."""
    for df_ in (close_df, open_df):
        df_[out_col] = np.nan
    for s in TEST_SEASONS:
        prior = close_df[close_df.season_label < s]
        pz, py = logit(prior[raw_col].to_numpy()), prior.y.to_numpy()
        ph = prior["h"].to_numpy() if use_h else None
        P = len(prior)
        cz, cy, ch = [], [], []
        I = 0
        dates = sorted(set(close_df.loc[close_df.season_label == s, "game_date"])
                       | set(open_df.loc[open_df.season_label == s, "game_date"]))
        last_fit_n, last_fit = -1, None
        for d in dates:
            if P + I != last_fit_n:
                z_all = np.concatenate([pz] + cz) if cz else pz
                y_all = np.concatenate([py] + cy) if cy else py
                h_all = (np.concatenate([ph] + ch) if ch else ph) if use_h else None
                if use_w:
                    w_all = (np.concatenate([np.full(P, prior_weight(I, P)), np.ones(I)])
                             if I > 0 else np.ones(P))
                else:
                    w_all = None
                last_fit = fit_platt2(z_all, y_all, h_all, w_all)
                last_fit_n = P + I
                if track is not None:
                    coef_t, _ = last_fit
                    track.append({"season": s, "date": str(d), "I": int(I), "P": int(P),
                                  "w_prior": float(prior_weight(I, P)) if use_w else 1.0,
                                  "inseason_share": float(I / (I + prior_weight(I, P) * P))
                                  if use_w and (I + prior_weight(I, P) * P) > 0 else None,
                                  "c_h": float(coef_t[1]) if (use_h and len(coef_t) > 1) else None})
            coef, b = last_fit
            for df_ in (close_df, open_df):
                m = (df_.season_label == s) & (df_.game_date == d)
                if m.any():
                    hh = df_.loc[m, "h"].to_numpy() if use_h else None
                    df_.loc[m, out_col] = apply_platt2(df_.loc[m, raw_col].to_numpy(), hh, coef, b)
            add = close_df[(close_df.season_label == s) & (close_df.game_date == d)]
            if len(add):
                cz.append(logit(add[raw_col].to_numpy()))
                cy.append(add.y.to_numpy())
                if use_h:
                    ch.append(add["h"].to_numpy())
                I += len(add)


# ---------------------------------------------------------------- change 2 stability gate
gate_rows = {}
for s in TEST_SEASONS:
    prior = close[close.season_label < s]
    z = logit(prior["p_raw_band"].to_numpy())
    yv = prior.y.to_numpy()
    hv = prior["h"].to_numpy()
    coef_g, b_g = fit_platt2(z, yv, hv)
    ses = coef_ses(z, yv, hv, coef_g, b_g)
    gate_rows[s] = {"pool_n": int(len(prior)), "h_rows": int(hv.sum()),
                    "c_h": float(coef_g[1]), "se_h": float(ses[2]),
                    "a_slope": float(coef_g[0]), "b_intercept": float(b_g)}
signs = {np.sign(v["c_h"]) for v in gate_rows.values()}
GATE_SUPPORTED = bool(
    all(v["h_rows"] >= MIN_H_ROWS for v in gate_rows.values())
    and len(signs) == 1 and 0.0 not in signs
    and all(abs(v["c_h"]) >= 2 * v["se_h"] for v in gate_rows.values())
    and all(abs(v["c_h"]) <= 1.0 for v in gate_rows.values()))
print(f"change-2 stability gate: supported={GATE_SUPPORTED}; fold-start fits={gate_rows}")

# v3 configs: name -> (use_h, use_w, calibrated column, refit track)
V3_CONFIGS = {"V3a_weighted": (False, True, "p_V3a", [])}
if GATE_SUPPORTED:
    V3_CONFIGS["V3b_highline"] = (True, False, "p_V3b", [])
    V3_CONFIGS["V3c_combined"] = (True, True, "p_V3c", [])
CANDIDATE = "V3c_combined" if GATE_SUPPORTED else "V3a_weighted"
for name, (use_h, use_w, out_col, track) in V3_CONFIGS.items():
    calibrate_v3(close, open_, "p_raw_band", out_col, use_h, use_w, track)
    print(f"calibrated {name}")
print(f"v3 candidate: {CANDIDATE}")


# ---------------------------------------------------------------- grading helpers (v2, verbatim)
def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def slope_of(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))).reshape(-1, 1)
    m = LogisticRegression(C=1e6, solver="lbfgs").fit(z, y)
    return float(m.coef_[0][0])


def ece(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    q = np.quantile(p, np.linspace(0, 1, bins + 1))
    q[0], q[-1] = -np.inf, np.inf
    idxb = np.digitize(p, q[1:-1])
    tot = 0.0
    for b in range(bins):
        m = idxb == b
        if m.sum() > 0:
            tot += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(tot)


def cluster_boot(diff, dates, B=400):
    df = pd.DataFrame({"d": np.asarray(diff, float), "dt": np.asarray(dates)}).groupby("dt").d.agg(["sum", "size"])
    sums, sizes = df["sum"].to_numpy(), df["size"].to_numpy()
    n = len(df)
    est = sums.sum() / sizes.sum()
    boots = []
    for _ in range(B):
        ix = RNG.integers(0, n, n)
        boots.append(sums[ix].sum() / sizes[ix].sum())
    boots = np.array(boots)
    return float(est), float(boots.std()), float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))


def grade_scope(d, P):
    y, pm, pc = d.y.to_numpy(), d[P].to_numpy(), d.cons_p_over.to_numpy()
    gain, se, lb, ub = cluster_boot(ll(pc, y) - ll(pm, y), d.game_date)
    blends = {}
    for w in [0.15, 0.20, 0.25, 0.30, 0.35, 0.40]:
        pb = w * pm + (1 - w) * pc
        g2, s2, l2, u2 = cluster_boot(ll(pc, y) - ll(pb, y), d.game_date, B=200)
        blends[str(w)] = {"gain": g2, "LB": l2}
    return {"n": int(len(d)), "model_LL": float(ll(pm, y).mean()), "cons_LL": float(ll(pc, y).mean()),
            "paired_gain": gain, "paired_SE": se, "paired_LB": lb, "paired_UB": ub,
            "ECE": ece(pm, y), "slope": slope_of(pm, y), "cons_slope": slope_of(pc, y),
            "bias_pp": float((pm.mean() - y.mean()) * 100), "cons_bias_pp": float((pc.mean() - y.mean()) * 100),
            "blends": blends,
            "per_fold_gain": {s: float((ll(d[d.season_label == s].cons_p_over, d[d.season_label == s].y)
                                         - ll(d[d.season_label == s][P], d[d.season_label == s].y)).mean())
                              for s in TEST_SEASONS if (d.season_label == s).any()},
            "per_fold_bias_pp": {s: float((d[d.season_label == s][P].mean() - d[d.season_label == s].y.mean()) * 100)
                                 for s in TEST_SEASONS if (d.season_label == s).any()}}


def executable(d, P):
    price = d.cons_p_over.to_numpy() + 0.01
    edge = d[P].to_numpy() - price
    fire = (edge >= 0.025) & (d.cons_p_over.to_numpy() >= 0.15) & (d.cons_p_over.to_numpy() <= 0.85) & (price <= 0.97)
    out_d = {"fires": int(fire.sum())}
    if fire.sum() >= 30:
        y = d.y.to_numpy()[fire]
        pr_ = price[fire]
        pnl = np.where(y == 1, (1 - pr_) / pr_, -1.0)
        out_d["mean_price_paid"] = float(pr_.mean())
        out_d["ROI"] = float(pnl.mean())
        g_, s_, l_, u_ = cluster_boot(pnl, d.game_date.to_numpy()[fire], B=400)
        out_d["ROI_LB"] = l_
        out_d["ROI_UB"] = u_
        out_d["z"] = float(pnl.mean() / (pnl.std(ddof=1) / np.sqrt(len(pnl)))) if len(pnl) > 2 else None
        f = 0.25 * np.clip((d[P].to_numpy()[fire] - pr_) / (1 - pr_), 0, None)
        out_d["qk_log_growth"] = float(np.mean(y * np.log(1 + f * (1 - pr_) / pr_) + (1 - y) * np.log(1 - f)))
    return out_d


test = close[close.season_label.isin(TEST_SEASONS)].copy()
test_o = open_[open_.season_label.isin(TEST_SEASONS)].copy()
LINE_BANDS = [("le_4.5", lambda x: x <= 4.5), ("4.5_6.5", lambda x: (x > 4.5) & (x <= 6.5)),
              ("6.5_8.5", lambda x: (x > 6.5) & (x <= 8.5)), ("gt_8.5", lambda x: x > 8.5)]

ALL_CONFIGS = {name: out_col for name, (_, _, out_col) in CONFIGS.items()}
ALL_CONFIGS.update({name: out_col for name, (_, _, out_col, _) in V3_CONFIGS.items()})

reb_results = {}
for name, P in ALL_CONFIGS.items():
    res = {}
    for scope_name, d in [("all_rungs", test), ("main", test[test.is_main]),
                          ("main_k3", test[test.is_main & test.k3])]:
        res[scope_name] = grade_scope(d, P)
    res["bias_by_line_band"] = {}
    for band_name, fn in LINE_BANDS:
        d = test[fn(test.line)]
        res["bias_by_line_band"][band_name] = {
            "n": int(len(d)), "bias_pp": float((d[P].mean() - d.y.mean()) * 100),
            "cons_bias_pp": float((d.cons_p_over.mean() - d.y.mean()) * 100)}
    res["executable_open_main"] = executable(test_o[test_o.is_main], P)
    low = test[(test.is_main) & (test.line >= 0.5) & (test.line <= 4.5)]
    y, pm, pc = low.y.to_numpy(), low[P].to_numpy(), low.cons_p_over.to_numpy()
    gain, se, lb, ub = cluster_boot(ll(pc, y) - ll(pm, y), low.game_date)
    res["low_line_close"] = {"n": int(len(low)), "model_LL": float(ll(pm, y).mean()),
                             "cons_LL": float(ll(pc, y).mean()), "paired_gain": gain, "paired_LB": lb,
                             "ECE": ece(pm, y), "slope": slope_of(pm, y),
                             "bias_pp": float((pm.mean() - y.mean()) * 100)}
    low_o = test_o[(test_o.is_main) & (test_o.line >= 0.5) & (test_o.line <= 4.5)]
    res["low_line_executable_open"] = executable(low_o, P)
    reb_results[name] = res
    a = res["all_rungs"]
    print(f"{name}: all-rungs LL {a['model_LL']:.4f} gain {a['paired_gain']:+.4f} LB {a['paired_LB']:+.4f} "
          f"ECE {a['ECE']:.4f} slope {a['slope']:.3f} bias {a['bias_pp']:+.2f}pp")

# ---------------------------------------------------------------- extra diagnostics (means only, no RNG)
main_test = test[test.is_main]
for name, P in ALL_CONFIGS.items():
    res = reb_results[name]
    bands_main = {}
    for band_name, fn in LINE_BANDS:
        d = main_test[fn(main_test.line)]
        bands_main[band_name] = {"n": int(len(d)),
                                 "bias_pp": float((d[P].mean() - d.y.mean()) * 100),
                                 "cons_bias_pp": float((d.cons_p_over.mean() - d.y.mean()) * 100)}
    res["bias_by_line_band_main"] = bands_main
    hi = main_test[main_test.line > 6.5]
    res["above_6.5_main"] = {
        "n": int(len(hi)), "bias_pp": float((hi[P].mean() - hi.y.mean()) * 100),
        "cons_bias_pp": float((hi.cons_p_over.mean() - hi.y.mean()) * 100),
        "per_fold_bias_pp": {s: float((hi[hi.season_label == s][P].mean()
                                       - hi[hi.season_label == s].y.mean()) * 100)
                             for s in TEST_SEASONS if (hi.season_label == s).any()}}
    monthly = {}
    t2 = test.copy()
    t2["month"] = pd.to_datetime(t2.game_date).dt.strftime("%Y-%m")
    for s in TEST_SEASONS:
        monthly[s] = {m: float((d[P].mean() - d.y.mean()) * 100)
                      for m, d in t2[t2.season_label == s].groupby("month")}
    res["monthly_bias_pp_all_rungs"] = monthly

# ---------------------------------------------------------------- write outputs
for P in ALL_CONFIGS.values():
    pr[P] = np.nan
    pr.loc[close.index, P] = close[P]
    pr.loc[open_.index, P] = open_[P]
pr.to_parquet(f"{OUT_DIR}/outputs/preds_rebounds_v3.parquet")

tracks = {name: track for name, (_, _, _, track) in V3_CONFIGS.items()}
with open(f"{OUT_DIR}/outputs/metrics.json", "w") as f:
    json.dump({"dispersion": {"global_r": R_GLOBAL, "bands": band_info},
               "change2_gate": {"supported": GATE_SUPPORTED, "fold_start_fits": gate_rows,
                                "rule": "h_rows >= 300 per fold-start prior pool; one shared sign; "
                                        "|c_h| >= 2*SE each fold; |c_h| <= 1.0 each fold"},
               "candidate": CANDIDATE,
               "rebounds_configs": reb_results,
               "v3_refit_tracks": tracks}, f, indent=1)
print("DONE")
