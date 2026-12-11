#!/usr/bin/env python3
"""
RUL-20261202-G Section 3A — NHL goalie-inversion archive diagnostic.
HISTORICAL_DIAGNOSIS_ONLY. Read-only on banked predictions and banks.
No refitting of the engine, nothing served, no new data pulls.

Tests (as pre-registered in the ruling):
  Test 1 (H3 confound): re-grade the CONFIRMED_STARTER slice after removing
    the +3.69pp home-ice level bias and adding the clean B2B shift.
    H3 supported if adjusted gain shrinks past -0.003 with |z| < 1.0.
  Test 2 (H1 market prices goalies better): within both-primaries games,
    regress (logit(p_close) - logit(p_engine)) on strictly-prior shrunk
    GSAx_diff. H1 confirmed if slope t >= 3.0 AND injecting the fitted
    GSAx term cuts the -0.0113 shortfall by >= 50% AND lifts the engine
    calibration slope from 0.688 to >= 0.85.
  Test 3 (H2 market overreacts to backups): within BACKUP_STARTING games,
    H2 confirmed if consensus calibration slope < 0.85 AND the
    market-minus-engine logit gap predicts realized reversion back toward
    the engine (negative slope, |t| >= 2.0).

A1 labels replicate shard-diagnosis-2026-12-02/run_shard_diagnosis.py exactly
(verified below against its published table before any test is run).
"""
import json
import os
import numpy as np
import pandas as pd
from scipy import stats

EPS = 1e-12
GL = "/home/hatch/workspace/beezy/gl-wave3/outputs"
GG_PATH = "/home/hatch/workspace/beezy/nhl-danger/out/goalie_game_danger.parquet"
SF_PATH = "/home/hatch/workspace/beezy/nhl-danger/out/shot_features.parquet"
OUT = "/home/hatch/workspace/beezy/goalie-diagnostic"

# ------------------------------------------------------------------ metrics
def logloss(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def ece(p, y, n_bins=10):
    p = np.asarray(p, float); y = np.asarray(y, float)
    n = len(p)
    if n == 0:
        return np.nan
    if n < 400:
        n_bins = 5
    qs = np.quantile(p, np.linspace(0, 1, n_bins + 1))
    qs[0], qs[-1] = -np.inf, np.inf
    idx = np.clip(np.searchsorted(qs, p, side="right") - 1, 0, n_bins - 1)
    tot = 0.0
    for b in range(n_bins):
        m = idx == b
        if m.sum() == 0:
            continue
        tot += (m.sum() / n) * abs(p[m].mean() - y[m].mean())
    return float(tot)

def calib_slope(p, y):
    """Logistic calibration slope: y ~ a + b*logit(p), IRLS (shard-identical)."""
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    x = np.log(p / (1 - p))
    X = np.column_stack([np.ones_like(x), x])
    beta = np.zeros(2)
    for _ in range(100):
        eta = X @ beta
        mu = 1 / (1 + np.exp(-eta))
        W = np.clip(mu * (1 - mu), 1e-10, None)
        z = eta + (y - mu) / W
        XtW = X.T * W
        try:
            beta_new = np.linalg.solve(XtW @ X, XtW @ z)
        except np.linalg.LinAlgError:
            return np.nan
        if np.max(np.abs(beta_new - beta)) < 1e-10:
            beta = beta_new
            break
        beta = beta_new
    return float(beta[1])

def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))

def sigmoid(x):
    return 1 / (1 + np.exp(-x))

def paired_gain(p_model, p_base, y):
    d = logloss(p_base, y) - logloss(p_model, y)
    n = len(d)
    gain = float(d.mean())
    se = float(d.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
    return gain, se, (gain / se if se and se > 0 else np.nan)

def slice_stats(df, p_model="engine_p_ml", p_base="mkt_p_ml"):
    y = df["y"].to_numpy(float)
    pm = df[p_model].to_numpy(float)
    pb = df[p_base].to_numpy(float)
    gain, se, z = paired_gain(pm, pb, y)
    bias = pm - y
    return {
        "n": int(len(df)),
        "ll_model": float(logloss(pm, y).mean()),
        "ll_base": float(logloss(pb, y).mean()),
        "gain": gain, "se": se, "z": float(z),
        "ece": ece(pm, y),
        "slope": calib_slope(pm, y) if len(df) > 20 else np.nan,
        "slope_consensus": calib_slope(pb, y) if len(df) > 20 else np.nan,
        "bias_pp": float(bias.mean() * 100),
        "bias_se_pp": float(bias.std(ddof=1) / np.sqrt(len(df)) * 100) if len(df) > 1 else np.nan,
    }

def ols_hc1(X, y):
    """OLS with classical and HC1 robust SEs. X includes intercept column."""
    X = np.asarray(X, float); y = np.asarray(y, float)
    n, k = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    resid = y - X @ beta
    dof = n - k
    s2 = float(resid @ resid) / dof
    cov_class = s2 * XtX_inv
    meat = X.T @ (X * (resid ** 2)[:, None])
    cov_hc1 = (n / dof) * (XtX_inv @ meat @ XtX_inv)
    out = []
    for j in range(k):
        se_c = float(np.sqrt(cov_class[j, j]))
        se_r = float(np.sqrt(cov_hc1[j, j]))
        out.append({
            "coef": float(beta[j]),
            "se_classical": se_c, "t_classical": float(beta[j] / se_c),
            "se_hc1": se_r, "t_hc1": float(beta[j] / se_r),
            "p_hc1": float(2 * (1 - stats.t.cdf(abs(beta[j] / se_r), dof))),
        })
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - float(resid @ resid) / ss_tot if ss_tot > 0 else np.nan
    return out, float(r2), resid

R = {"meta": {
    "ruling": "RUL-20261202-G Section 3A",
    "run_type": "HISTORICAL_DIAGNOSIS_ONLY",
    "family": "MOD-NHL-GL-v1 goals-engine rates baseline (engine_p_ml) vs closing consensus (mkt_p_ml)",
}}

# ---------------------------------------------------------------- frame build
nhl = pd.read_parquet(f"{GL}/nhl_graded.parquet").copy()
nhl["y"] = nhl["home_win"]
nhl["date"] = pd.to_datetime(nhl["date"])

gg_all = pd.read_parquet(GG_PATH)
gg_all["date"] = pd.to_datetime(gg_all["date"])

# --- A1 diagnosis form: verbatim replication of the shard-diagnosis lane ---
gg = gg_all[gg_all["game_id"].isin(nhl["game_id"])].copy()
gg = gg.sort_values(["game_id", "team_id", "shots_against", "saves"],
                    ascending=[True, True, False, False])
game_goalie = gg.drop_duplicates(["game_id", "team_id"], keep="first")[
    ["game_id", "date", "team_id", "player_id", "shots_against"]]
game_goalie = game_goalie.sort_values(["date", "game_id"]).reset_index(drop=True)
starts, cum_sa = {}, {}
prim_flag = []
for _, r in game_goalie.iterrows():
    t = r["team_id"]
    prior = {p: c for (tt, p), c in starts.items() if tt == t}
    if not prior:
        prim_flag.append("UNCONFIRMED")
    else:
        mx = max(prior.values())
        cands = [p for p, c in prior.items() if c == mx]
        if len(cands) > 1:
            sa = {p: cum_sa.get((t, p), 0) for p in cands}
            mxsa = max(sa.values())
            cands = [p for p in cands if sa[p] == mxsa]
        if len(cands) != 1:
            prim_flag.append("UNCONFIRMED")
        elif cands[0] == r["player_id"]:
            prim_flag.append("PRIMARY")
        else:
            prim_flag.append("BACKUP")
    starts[(t, r["player_id"])] = starts.get((t, r["player_id"]), 0) + 1
    cum_sa[(t, r["player_id"])] = cum_sa.get((t, r["player_id"]), 0) + r["shots_against"]
game_goalie["starter_class"] = prim_flag
piv = game_goalie.pivot_table(index="game_id", columns="starter_class",
                              values="team_id", aggfunc="count", fill_value=0)
def a1_game(gid):
    if gid not in piv.index:
        return "UNCONFIRMED"
    row = piv.loc[gid]
    if row.get("UNCONFIRMED", 0) > 0 or row.sum() < 2:
        return "UNCONFIRMED"
    if row.get("BACKUP", 0) > 0:
        return "BACKUP_STARTING"
    return "CONFIRMED_STARTER"
nhl["A1"] = nhl["game_id"].map(a1_game)

# starter player_id per (game, team) for the GSAx test
starter_map = {(r.game_id, r.team_id): r.player_id for r in game_goalie.itertuples()}

# --- home team per game from the shot bank (is_home), 100% coverage verified --
sf = pd.read_parquet(SF_PATH, columns=["game_id", "team_id", "is_home"])
home_map = (sf[sf["is_home"]].drop_duplicates(["game_id", "team_id"])
            .set_index("game_id")["team_id"].to_dict())
nhl["home_team"] = nhl["game_id"].map(home_map)
sched = (gg_all[gg_all["game_id"].isin(nhl["game_id"])]
         .drop_duplicates(["game_id", "team_id"])[["game_id", "team_id", "opp_team_id"]])
away_map = {}
for r in sched.itertuples():
    if home_map.get(r.game_id) == r.team_id:
        away_map[r.game_id] = r.opp_team_id
nhl["away_team"] = nhl["game_id"].map(away_map)
assert nhl["home_team"].notna().all() and nhl["away_team"].notna().all()

# --- rest / B2B from the full 2025-26 window schedule in the goalie bank ---
win = gg_all[(gg_all["date"] >= "2025-09-01") & (gg_all["date"] <= "2026-06-30")]
team_dates = (win.drop_duplicates(["game_id", "team_id"])[["team_id", "date"]]
              .sort_values(["team_id", "date"]).reset_index(drop=True))
prev_date = {}
last_seen = {}
for r in team_dates.itertuples():
    prev_date[(r.team_id, r.date)] = last_seen.get(r.team_id)
    last_seen[r.team_id] = r.date
def rest_days(team, date):
    pd_ = prev_date.get((team, date))
    if pd_ is None or pd_.year < 2025 or (pd_.month < 9 and pd_.year == 2025):
        return np.nan
    return (date - pd_).days
nhl["home_rest"] = [rest_days(t, d) for t, d in zip(nhl["home_team"], nhl["date"])]
nhl["away_rest"] = [rest_days(t, d) for t, d in zip(nhl["away_team"], nhl["date"])]
nhl["home_b2b"] = (nhl["home_rest"] == 1)
nhl["away_b2b"] = (nhl["away_rest"] == 1)

# ------------------------------------------------------------- verification
pooled = slice_stats(nhl)
conf = slice_stats(nhl[nhl["A1"] == "CONFIRMED_STARTER"])
back = slice_stats(nhl[nhl["A1"] == "BACKUP_STARTING"])
unc = nhl[nhl["A1"] == "UNCONFIRMED"]
R["verification"] = {
    "pooled": pooled,
    "confirmed_starter": conf,
    "backup_starting": back,
    "unconfirmed_n": int(len(unc)),
    "shard_published": {
        "pooled": {"ll_engine": 0.6812, "ll_close": 0.6808, "gain": -0.0004},
        "confirmed_starter": {"n": 427, "gain": -0.0113, "z": -2.12, "slope": 0.688,
                              "slope_consensus": 1.119, "bias_pp": 3.69},
        "backup_starting": {"n": 947, "gain": 0.0040, "z": 1.14,
                            "slope_consensus": 0.788, "bias_pp": -1.10},
        "unconfirmed_n": 20,
    },
}
print("VERIFICATION pooled:", {k: round(v, 4) if isinstance(v, float) else v for k, v in pooled.items()})
print("VERIFICATION confirmed:", {k: round(v, 4) if isinstance(v, float) else v for k, v in conf.items()})
print("VERIFICATION backup:", {k: round(v, 4) if isinstance(v, float) else v for k, v in back.items()})
print("VERIFICATION unconfirmed n:", len(unc))

# =================================================================== TEST 1
# H3 confound control on CONFIRMED_STARTER.
cs = nhl[nhl["A1"] == "CONFIRMED_STARTER"].copy()
y = cs["y"].to_numpy(float)
p_close = cs["mkt_p_ml"].to_numpy(float)

def rest_config(df):
    hb, ab = df["home_b2b"].to_numpy(bool), df["away_b2b"].to_numpy(bool)
    out = np.where(hb & ab, "BOTH_B2B", np.where(hb, "HOME_ONLY_B2B",
                 np.where(ab, "AWAY_ONLY_B2B", "NEITHER_B2B")))
    return out
cs["rest_config"] = rest_config(cs)
bs = nhl[nhl["A1"] == "BACKUP_STARTING"].copy()
bs["rest_config"] = rest_config(bs)

strata = {}
for name, frame in (("CONFIRMED_STARTER", cs), ("BACKUP_STARTING", bs)):
    strata[name] = {}
    for cfg, sub in frame.groupby("rest_config"):
        if len(sub) >= 10:
            strata[name][cfg] = slice_stats(sub)
        else:
            strata[name][cfg] = {"n": int(len(sub)), "note": "too thin to grade"}
    strata[name]["ANY_B2B"] = slice_stats(frame[frame["home_b2b"] | frame["away_b2b"]]) \
        if (frame["home_b2b"] | frame["away_b2b"]).sum() >= 10 else {"n": int((frame["home_b2b"] | frame["away_b2b"]).sum())}
    strata[name]["NO_B2B"] = slice_stats(frame[~frame["home_b2b"] & ~frame["away_b2b"]])

# staged adjustment: (a) remove +3.69pp home level bias in probability space,
# (b) add the clean B2B shift in logit space. B2B logit penalty per tired team
# derived from the ruling's v1 rate ranges at league-average scoring
# (lambda = 3.05/team): midpoint attack -0.095 / opp +0.045 -> -0.417 goals of
# margin -> ~5.3pp at pick'em -> logit 0.21. Sensitivity at the range ends.
B2B_LOGIT = {"low": 0.11, "mid": 0.21, "high": 0.31}
stage = {}
p_raw = cs["engine_p_ml"].to_numpy(float)
g0, s0, z0 = paired_gain(p_raw, p_close, y)
stage["raw"] = {"gain": g0, "se": s0, "z": float(z0)}
p_debias = np.clip(p_raw - 0.0369, 0.01, 0.99)
g1, s1, z1 = paired_gain(p_debias, p_close, y)
stage["debiased_only"] = {"gain": g1, "se": s1, "z": float(z1),
                          "bias_pp_after": float((p_debias - y).mean() * 100),
                          "slope_after": calib_slope(p_debias, y)}
stage["debiased_plus_b2b"] = {}
for tag, dlogit in B2B_LOGIT.items():
    adj = sigmoid(logit(p_debias) + dlogit * (cs["away_b2b"].to_numpy(float)
                                              - cs["home_b2b"].to_numpy(float)))
    gg_, ss_, zz_ = paired_gain(adj, p_close, y)
    stage["debiased_plus_b2b"][tag] = {"b2b_logit": dlogit, "gain": gg_, "se": ss_,
                                       "z": float(zz_),
                                       "bias_pp_after": float((adj - y).mean() * 100),
                                       "slope_after": calib_slope(adj, y)}
mid = stage["debiased_plus_b2b"]["mid"]
R["test1_confound_control"] = {
    "strata": strata,
    "staged_adjustment": stage,
    "h3_bar": "adjusted gain > -0.003 AND |z| < 1.0",
    "h3_clears_at_mid": bool(mid["gain"] > -0.003 and abs(mid["z"]) < 1.0),
    "n_confirmed": int(len(cs)),
    "n_confirmed_any_b2b": int((cs["home_b2b"] | cs["away_b2b"]).sum()),
    "notes": [
        "De-bias removes exactly the +3.69pp slice bias named in the ruling (probability space).",
        "B2B shift applied in logit space, penalty per tired team; both-B2B games cancel.",
        "Rest computed from the goalie bank schedule over the 2025-26 window (preseason included); a team's first window game has no prior and is treated as rested.",
    ],
}
print("TEST1 staged:", json.dumps(stage, default=float)[:600])

# =================================================================== TEST 2
# H1: strictly-prior shrunk GSAx_diff within both-primaries games.
played = gg_all[(gg_all["shots_against"] > 0) & (gg_all["game_att_faced"] > 0)].copy()
played["gsax_game"] = played["game_xg_faced"] - played["goals_against"]
played = played.sort_values(["date", "game_id"]).reset_index(drop=True)
# snapshot priors strictly before each date
prior_rows = {}   # (game_id, team_id) -> (cum_gsax, cum_sa) of that team's starter
cum = {}          # player_id -> [gsax, sa]
for date, day in played.groupby("date", sort=True):
    day_starters = day.sort_values(["game_id", "team_id", "shots_against"],
                                   ascending=[True, True, False]).drop_duplicates(
                                       ["game_id", "team_id"])
    for r in day_starters.itertuples():
        c = cum.get(r.player_id, [0.0, 0.0])
        prior_rows[(r.game_id, r.team_id)] = (c[0], c[1])
    for r in day.itertuples():
        c = cum.setdefault(r.player_id, [0.0, 0.0])
        c[0] += r.gsax_game
        c[1] += r.shots_against

SHOTS_PER_GAME = 30.0
def gsax_diff_for(df, k_shrink):
    out = []
    thin = 0
    for r in df.itertuples():
        hs = starter_map.get((r.game_id, r.home_team))
        as_ = starter_map.get((r.game_id, r.away_team))
        ch = prior_rows.get((r.game_id, r.home_team))
        ca = prior_rows.get((r.game_id, r.away_team))
        if hs is None or as_ is None or ch is None or ca is None:
            out.append(np.nan); continue
        # prior_rows keyed by the day-starter (most shots) = same game goalie
        rh = ch[0] / (ch[1] + k_shrink)
        ra = ca[0] / (ca[1] + k_shrink)
        if ch[1] < 100 or ca[1] < 100:
            thin += 1
        out.append((rh - ra) * SHOTS_PER_GAME)
    return np.array(out), thin

t2 = {}
for k in (1200, 1500, 1800):
    diff, thin = gsax_diff_for(cs, k)
    ok = np.isfinite(diff)
    d = logit(cs["mkt_p_ml"].to_numpy(float)[ok]) - logit(cs["engine_p_ml"].to_numpy(float)[ok])
    X = np.column_stack([np.ones(ok.sum()), diff[ok]])
    coefs, r2, _ = ols_hc1(X, d)
    entry = {"k_shrink": k, "n": int(ok.sum()), "thin_prior_games": int(thin),
             "gsax_diff_sd_goals": float(np.nanstd(diff)),
             "intercept": coefs[0], "slope": coefs[1], "r2": r2}
    if k == 1500:
        b = coefs[1]["coef"]
        p_adj = sigmoid(logit(cs["engine_p_ml"].to_numpy(float)) + b * np.nan_to_num(diff))
        ga, sa_, za = paired_gain(p_adj, cs["mkt_p_ml"].to_numpy(float), y)
        entry["injection"] = {
            "beta_used": float(b),
            "gain_after": ga, "se_after": sa_, "z_after": float(za),
            "shortfall_cut_frac": float(1 - abs(ga) / abs(g0)) if ga < 0 else 1.0,
            "slope_after": calib_slope(p_adj, y),
            "ece_after": ece(p_adj, y),
            "bias_pp_after": float((p_adj - y).mean() * 100),
        }
    t2[f"k{k}"] = entry
main2 = t2["k1500"]
inj = main2["injection"]
R["test2_gsax_residual"] = {
    "by_shrinkage": t2,
    "h1_bars": {"t_slope": ">= 3.0 (HC1)", "shortfall_cut": ">= 50%",
                "slope_after": ">= 0.85"},
    "h1_prongs": {
        "t_clears": bool(main2["slope"]["t_hc1"] >= 3.0),
        "cut_clears": bool(inj["shortfall_cut_frac"] >= 0.50),
        "slope_clears": bool(inj["slope_after"] >= 0.85),
    },
    "go_condition_bar_t": 2.5,
    "go_bar_clears": bool(main2["slope"]["t_hc1"] >= 2.5),
    "notes": [
        "GSAx from the goalie bank: per goalie-game (game_xg_faced - goals_against), accumulated strictly before game date across all banked seasons (2019 onward); only appearances with shots faced and tracked attempts count.",
        "Shrinkage: rate = cum GSAx / (cum shots against + k), k = 1,500 shots (ruling range 1,200-1,800; sensitivity reported). GSAx_diff scaled to goals per game at 30 shots faced.",
        "Injection uses the residual regression's own fitted coefficient, per the ruling's procedure; the injection grade is therefore partly in-sample and is reported as such.",
    ],
}
R["test2_gsax_residual"]["h1_confirmed"] = all(R["test2_gsax_residual"]["h1_prongs"].values())
print("TEST2 k1500 slope:", main2["slope"], "injection:", inj)

# =================================================================== TEST 3
# H2: backup consensus slope + reversion regression.
def reversion(frame):
    d = logit(frame["mkt_p_ml"].to_numpy(float)) - logit(frame["engine_p_ml"].to_numpy(float))
    resid = frame["y"].to_numpy(float) - frame["mkt_p_ml"].to_numpy(float)
    X = np.column_stack([np.ones(len(frame)), d])
    coefs, r2, _ = ols_hc1(X, resid)
    return {"n": int(len(frame)), "intercept": coefs[0], "slope": coefs[1], "r2": r2}
rev_back = reversion(bs)
rev_conf = reversion(cs)
# descriptive: paired LL of close vs logit-blends toward the engine, backup slice
blend_desc = {}
yb = bs["y"].to_numpy(float)
for w in (0.10, 0.15, 0.20, 0.25):
    pbl = sigmoid((1 - w) * logit(bs["mkt_p_ml"].to_numpy(float))
                  + w * logit(bs["engine_p_ml"].to_numpy(float)))
    gg_, ss_, zz_ = paired_gain(pbl, bs["mkt_p_ml"].to_numpy(float), yb)
    blend_desc[f"w{w:.2f}"] = {"uplift": gg_, "se": ss_, "z": float(zz_)}
R["test3_backup_overreaction"] = {
    "backup_consensus_slope": back["slope_consensus"],
    "backup_consensus_slope_bar": "< 0.85",
    "slope_prong_clears": bool(back["slope_consensus"] < 0.85),
    "reversion_backup": rev_back,
    "reversion_confirmed_mirror": rev_conf,
    "reversion_bar": "slope < 0 with |t_hc1| >= 2.0",
    "reversion_prong_clears": bool(rev_back["slope"]["coef"] < 0 and abs(rev_back["slope"]["t_hc1"]) >= 2.0),
    "blend_toward_engine_backup_descriptive": blend_desc,
    "notes": [
        "Reversion regression: realized residual (y - p_close) on the market-minus-engine logit gap. A negative slope means games where the market moved away from the engine landed back toward the engine.",
        "Mirror regression on CONFIRMED_STARTER reported for contrast; under H1 it should be zero or positive (outcomes follow the market's goalie pricing).",
    ],
}
R["test3_backup_overreaction"]["h2_confirmed"] = bool(
    R["test3_backup_overreaction"]["slope_prong_clears"]
    and R["test3_backup_overreaction"]["reversion_prong_clears"])
print("TEST3 backup cons slope:", back["slope_consensus"], "reversion:", rev_back["slope"])
print("TEST3 confirmed mirror reversion:", rev_conf["slope"])

# --------------------------------------- Test 2 supplementary interpretation
# Outcome-side GSAx coefficients on the same confirmed-starter rows, to size
# the market's GSAx tilt against what outcomes actually paid for.
diff_main, _ = gsax_diff_for(cs, 1500)
okm = np.isfinite(diff_main)
yc = y[okm]
supp = {}
for target_name, resid in (
        ("y_minus_p_close", yc - cs["mkt_p_ml"].to_numpy(float)[okm]),
        ("y_minus_p_engine", yc - cs["engine_p_ml"].to_numpy(float)[okm])):
    Xs = np.column_stack([np.ones(okm.sum()), diff_main[okm]])
    coefs_s, r2_s, _ = ols_hc1(Xs, resid)
    supp[target_name] = {"intercept": coefs_s[0], "slope_on_gsax_diff": coefs_s[1], "r2": r2_s}
# Outcome-fit injection (labeled in-sample sensitivity): logistic fit of y on
# logit(p_engine) and GSAx_diff inside the slice, then re-grade.
def fit_logistic_multi(X, yv, iters=200):
    beta = np.zeros(X.shape[1])
    for _ in range(iters):
        eta = X @ beta
        mu = 1 / (1 + np.exp(-eta))
        W = np.clip(mu * (1 - mu), 1e-10, None)
        z = eta + (yv - mu) / W
        XtW = X.T * W
        try:
            bn = np.linalg.solve(XtW @ X, XtW @ z)
        except np.linalg.LinAlgError:
            return beta
        if np.max(np.abs(bn - beta)) < 1e-10:
            beta = bn
            break
        beta = bn
    return beta
Xo = np.column_stack([np.ones(okm.sum()), logit(cs["engine_p_ml"].to_numpy(float)[okm]),
                      diff_main[okm]])
bo = fit_logistic_multi(Xo, yc)
p_adj_outcome = sigmoid(Xo @ bo)
gao, sao, zao = paired_gain(p_adj_outcome, cs["mkt_p_ml"].to_numpy(float)[okm], yc)
supp["outcome_fit_injection"] = {
    "coefs": {"intercept": float(bo[0]), "logit_engine": float(bo[1]), "gsax_diff": float(bo[2])},
    "gain_after": gao, "se_after": sao, "z_after": float(zao),
    "shortfall_cut_frac": float(1 - abs(gao) / abs(g0)) if gao < 0 else 1.0,
    "slope_after": calib_slope(p_adj_outcome, yc),
    "note": "In-sample sensitivity only: coefficients fit on the graded slice itself. Included to show whether ANY GSAx injection size could have met the ruling's injection prongs on this archive.",
}
R["test2_gsax_residual"]["supplementary_outcome_side"] = supp
print("TEST2 supplementary:", json.dumps(supp, default=float)[:500])

# ------------------------------------------------- confirmation archive slice
arch_dir = "/home/hatch/workspace/beezy/nhl-goalie-archive"
bank_dir = os.path.join(arch_dir, "bank")
bank_files = sorted(os.listdir(bank_dir)) if os.path.isdir(bank_dir) else []
R["confirmation_archive"] = {
    "banked_archive_landed": False,
    "bank_dir_files_present_unread": bank_files,
    "status": ("NOT run as a secondary slice. A bank/ directory exists holding "
               "goalie_board.csv and lineup_lines.csv, but the banking lane's own "
               "report (nhl-goalie-archive/BANK-REPORT.md) states the normalized "
               "bank is HELD pending an explicit go-ahead and that no verified "
               "bank exists, so those files' provenance is unsettled; they were "
               "not read or used here, and the underlying clone sits under an "
               "execution-risk hold whose contents were not processed. "
               "Independently, the archive covers Sep 30, 2026 forward (the "
               "2026-27 season), which does not overlap this diagnostic's graded "
               "2025-26 archive in any case. The diagnostic runs on realized "
               "starter identity alone."),
}

# ------------------------------------------------------------------- verdict
t1, t3 = R["test1_confound_control"], R["test3_backup_overreaction"]
fallback_noise = (abs(main2["slope"]["t_hc1"]) < 1.5
                  and abs(rev_back["slope"]["t_hc1"]) < 1.5
                  and abs(conf["slope_consensus"] - 1.0) < 0.15
                  and abs(back["slope_consensus"] - 1.0) < 0.15)
R["verdict"] = {
    "h1_confirmed": R["test2_gsax_residual"]["h1_confirmed"],
    "h2_confirmed": t3["h2_confirmed"],
    "h3_confound_clears_test1": t1["h3_clears_at_mid"],
    "h3_fallback_noise_pattern": bool(fallback_noise),
    "go_condition_mechanism_proof": {
        "h1_route_t>=2.5": R["test2_gsax_residual"]["go_bar_clears"],
        "h2_route_backup_slope<0.85": t3["slope_prong_clears"],
        "note": "RUL-20261202-G Section 4B mechanism proof clears on GSAx t >= 2.5 OR backup slope_consensus < 0.85 OR corrected-engine positive blend uplift. This is reported for the record; it does not reopen anything by itself (all four Go Conditions are required, and Month 1 must close first).",
    },
}

with open(os.path.join(OUT, "diagnostic_results.json"), "w") as f:
    json.dump(R, f, indent=2, default=float)
print("VERDICT:", json.dumps(R["verdict"], default=float))
print("DONE")
