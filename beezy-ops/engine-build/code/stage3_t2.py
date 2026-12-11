"""ENGINE-01 stage 3: T2 joint minutes allocator (trunk_nba_minutes_v2).

Per RUL-20261201-B as corrected by RUL-20261202(c):
  * team MACRO regime (competitive / blowout / OT) with probabilities
    from T1, composed with an INDEPENDENT player-level foul-truncation
    component (never merged into one regime);
  * regime-conditional exact sums: each regime's team means are
    normalized to 240 (regulation regimes) or the T1 OT regime total
    (240 + 25 * E[OT periods | OT]);
  * base means are the priors-v2 sequential state (M8), shrunk by
    construction; role (starter/bench) is a PRE-GAME EWM of started
    share, never the realized flag, in both fitting and prediction;
  * hook deltas and foul parameters are fitted on the fit window only
    (game_date < 2024-10-01); quarantine games are excluded from every
    stint-derived fit (they sit in the holdout era regardless) and are
    flagged on output rows.
Grading on the holdout: mixture log score and CRPS of realized official
minutes vs two baselines (priors-v2 normal; EWM8 normal), plus
P(min >= 20 / 30) log loss, slope, ECE.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from scipy.stats import norm

import common as C

C.verify_receipts()
con = C.duck_con()
PG = f"{C.DUCK02}/player_game_repaired.parquet"

pg = con.execute(f"""
SELECT p.game_id, p.season, p.season_type, p.person_id, p.player_name,
       p.team_id, p.is_home, p.started, p.pf,
       coalesce(p.minutes_official, p.minutes) AS exposure,
       t.game_date, t.q3_margin, t.n_periods, t.in_quarantine
FROM '{PG}' p
JOIN '{C.TABLES}/team_game.parquet' t
  ON t.game_id = p.game_id AND t.team_id = p.team_id
ORDER BY t.game_date, p.game_id, p.person_id
""").fetchdf()
pg["game_date"] = pd.to_datetime(pg["game_date"])
snap = pd.read_parquet(f"{C.TABLES}/priors_v2_snapshots.parquet",
                       columns=["game_id", "person_id", "min_mu", "min_var",
                                "min_ewm", "pf36_mu", "n_prior_games",
                                "last_update_date"])
pg = pg.merge(snap, on=["game_id", "person_id"], how="left", validate="one_to_one")
t1 = pd.read_parquet(f"{C.TABLES}/t1_game_priors.parquet",
                     columns=["game_id", "team_id", "w_competitive",
                              "w_blowout", "w_ot", "ot_regime_total",
                              "p_2ot_given_ot"])
pg = pg.merge(t1, on=["game_id", "team_id"], how="left", validate="many_to_one")
assert pg["min_mu"].notna().all(), "snapshot join incomplete"
assert pg["w_ot"].notna().all(), "T1 join incomplete"

# pre-game starter-role EWM (halflife 8 games), shifted: strictly prior games
pg = pg.sort_values(["person_id", "game_date", "game_id"]).reset_index(drop=True)
ewm_started = (pg.groupby("person_id")["started"]
               .transform(lambda s: s.astype(float).ewm(halflife=8).mean()))
pg["started_ewm_pre"] = ewm_started.groupby(pg["person_id"]).shift(1)
pg = pg.sort_values(["game_date", "game_id", "person_id"]).reset_index(drop=True)
pg["role_starter"] = np.where(pg["started_ewm_pre"].notna(),
                              pg["started_ewm_pre"] >= 0.5,
                              pg["min_mu"] >= 22.0)
pg["blowout_game"] = pg["q3_margin"].abs() >= 18  # team-perspective already
pg["ot_game"] = pg["n_periods"] >= 5
# closing five: top-5 priors-v2 minutes mean on the team
pg["mu_rank"] = pg.groupby(["game_id", "team_id"])["min_mu"].rank(
    ascending=False, method="first")
pg["closing_five"] = pg["mu_rank"] <= 5

# ------------------------------------------------------------------- fits
fw = pg[(pg["game_date"] < C.FIT_CUTOFF) & (~pg["in_quarantine"])
        & (pg["min_mu"] >= 3)].copy()
fw["delta"] = fw["exposure"] - fw["min_mu"]
fitres = {}
blow = fw[fw["blowout_game"] & ~fw["ot_game"]]
fitres["delta_blow_starter"] = float(blow[blow["role_starter"]]["delta"].mean())
fitres["delta_blow_bench"] = float(blow[~blow["role_starter"]]["delta"].mean())
fitres["n_blow"] = int(len(blow))
otg = fw[fw["ot_game"]]
fitres["delta_ot_closing"] = float(otg[otg["closing_five"]]["delta"].mean())
fitres["delta_ot_other"] = float(otg[~otg["closing_five"]]["delta"].mean())
fitres["n_ot"] = int(len(otg))
comp = fw[~fw["blowout_game"] & ~fw["ot_game"]]
fitres["sd_comp_starter"] = float(comp[comp["role_starter"]]["delta"].std())
fitres["sd_comp_bench"] = float(comp[~comp["role_starter"]]["delta"].std())
fitres["sd_blow_scale"] = float(blow["delta"].std()
                                / comp["delta"].std())
fitres["sd_ot_scale"] = float(otg["delta"].std() / comp["delta"].std())
band = pd.cut(fw["min_mu"], [0, 15, 25, 32, 100],
              labels=["<15", "15-25", "25-32", "32+"])
fw["band"] = band
band_sd = fw[~fw["blowout_game"] & ~fw["ot_game"]].groupby(
    "band", observed=True)["delta"].std().to_dict()
fitres["band_sd_comp"] = {k: float(v) for k, v in band_sd.items()}
foul_rows = fw[fw["pf"] >= 5]
fitres["delta_foul"] = float(foul_rows["delta"].mean())
fitres["sd_foul"] = float(foul_rows["delta"].std())
fitres["n_foul5"] = int(len(foul_rows))
from sklearn.linear_model import LogisticRegression
Xf = np.column_stack([fw["pf36_mu"], fw["min_mu"]])
yf = (fw["pf"] >= 5).astype(int)
foul_lr = LogisticRegression(max_iter=1000, C=1.0)
foul_lr.fit(Xf, yf)
fitres["foul_lr_coef"] = foul_lr.coef_[0].tolist()
fitres["foul_lr_intercept"] = float(foul_lr.intercept_[0])
fitres["foul_base_rate_fit"] = float(yf.mean())
print(fitres)

# -------------------------------------------------------------- prediction
pg["delta_blow"] = np.where(pg["role_starter"],
                            fitres["delta_blow_starter"],
                            fitres["delta_blow_bench"])
pg["delta_ot"] = np.where(pg["closing_five"], fitres["delta_ot_closing"],
                          fitres["delta_ot_other"])
pg["mu_comp_raw"] = pg["min_mu"]
pg["mu_blow_raw"] = np.maximum(pg["min_mu"] + pg["delta_blow"], 0.0)
pg["mu_ot_raw"] = np.maximum(pg["min_mu"] + pg["delta_ot"], 0.0)
pg["band"] = pd.cut(pg["min_mu"], [0, 15, 25, 32, 100],
                    labels=["<15", "15-25", "25-32", "32+"]).astype(str)
pooled_sd = float(comp["delta"].std())
pg["sd_comp"] = pg["band"].map(fitres["band_sd_comp"]).fillna(pooled_sd)
pg["sd_blow"] = pg["sd_comp"] * fitres["sd_blow_scale"]
pg["sd_ot"] = pg["sd_comp"] * fitres["sd_ot_scale"]
pg["p_foul"] = foul_lr.predict_proba(
    np.column_stack([pg["pf36_mu"], pg["min_mu"]]))[:, 1]
pg["mu_foul_raw"] = np.maximum(pg["min_mu"] + fitres["delta_foul"], 0.0)
pg["sd_foul"] = fitres["sd_foul"]

# regime-conditional team normalization (exact sums, two passes w/ cap)
CAP = 58.0
for r, tot_col in (("comp", None), ("blow", None), ("ot", "ot_regime_total")):
    raw = pg[f"mu_{r}_raw"].copy()
    tgt = pg[tot_col] if tot_col else 240.0
    if tot_col is None:
        tgt = pd.Series(240.0, index=pg.index)
    s = raw.groupby([pg["game_id"], pg["team_id"]]).transform("sum")
    scaled = raw * (tgt / s.replace(0, np.nan))
    scaled = scaled.clip(upper=CAP)
    s2 = scaled.groupby([pg["game_id"], pg["team_id"]]).transform("sum")
    scaled = scaled * (tgt / s2.replace(0, np.nan))
    pg[f"mu_{r}"] = scaled.fillna(0.0)
sf = pg["mu_foul_raw"].groupby([pg["game_id"], pg["team_id"]]).transform("sum")
tgt240 = pd.Series(240.0, index=pg.index)
pg["mu_foul"] = (pg["mu_foul_raw"] * (tgt240 / sf.replace(0, np.nan))).fillna(0.0)
pg["exp_minutes"] = (1 - pg["p_foul"]) * (
    pg["w_competitive"] * pg["mu_comp"] + pg["w_blowout"] * pg["mu_blow"]
    + pg["w_ot"] * pg["mu_ot"]) + pg["p_foul"] * pg["mu_foul"]
pg["reject_reason"] = np.where(pg["min_mu"].isna(), "NO_PRIORS_STATE", None)

out_cols = ["game_id", "person_id", "player_name", "team_id", "game_date",
            "season", "season_type", "in_quarantine", "w_competitive",
            "w_blowout", "w_ot", "ot_regime_total", "p_2ot_given_ot",
            "mu_comp", "sd_comp", "mu_blow", "sd_blow", "mu_ot", "sd_ot",
            "p_foul", "mu_foul", "sd_foul", "exp_minutes", "closing_five",
            "role_starter", "last_update_date", "reject_reason"]
T2 = pg[out_cols].copy()
T2.to_parquet(f"{C.TABLES}/t2_minutes_mixture.parquet", index=False)
print("t2 rows:", len(T2))

# ----------------------------------------------------------------- grading
ho = pg[(pg["game_date"] >= C.FIT_CUTOFF) & pg["exposure"].notna()].copy()
x = ho["exposure"].to_numpy(dtype=float)


def mixture_pdf_cdf(df, x):
    pdf = np.zeros(len(df))
    cdf = np.zeros(len(df))
    wcol = {"comp": "w_competitive", "blow": "w_blowout", "ot": "w_ot"}
    for r in ("comp", "blow", "ot"):
        mu = df[f"mu_{r}"].to_numpy(dtype=float)
        sd = np.maximum(df[f"sd_{r}"].to_numpy(dtype=float), 0.5)
        wgt = df[wcol[r]].to_numpy(dtype=float)
        pdf += wgt * (1 - df["p_foul"].to_numpy()) * norm.pdf(x, mu, sd)
        cdf += wgt * (1 - df["p_foul"].to_numpy()) * norm.cdf(x, mu, sd)
    muf = df["mu_foul"].to_numpy(dtype=float)
    sdf = np.maximum(df["sd_foul"].to_numpy(dtype=float), 0.5)
    pdf += df["p_foul"].to_numpy() * norm.pdf(x, muf, sdf)
    cdf += df["p_foul"].to_numpy() * norm.cdf(x, muf, sdf)
    return pdf, cdf


pdf, _ = mixture_pdf_cdf(ho, x)
mix_logscore = float(np.mean(np.log(np.maximum(pdf, 1e-12))))
pop_min_var = float(pg[(pg["game_date"] < C.FIT_CUTOFF)
                       & (pg["exposure"] > 0)]["exposure"].var())
a_min = 50.6  # from stage 1 (winsorized-mean estimator, fit window)
base1 = C.normal_logscore(x, ho["min_mu"],
                          np.sqrt(ho["min_var"] + a_min))
ok = ho["min_ewm"].notna()
base2 = C.normal_logscore(x[ok], ho.loc[ok, "min_ewm"],
                          np.sqrt(pop_min_var + a_min))
# CRPS via deterministic mixture sampling (fixed seed, chunked)
rng = np.random.default_rng(20261201)
crps_num, crps_den = 0.0, 0
NS = 128
def draw_mixture(d, rng, ns):
    wts = np.column_stack([
        d["w_competitive"] * (1 - d["p_foul"]), d["w_blowout"] * (1 - d["p_foul"]),
        d["w_ot"] * (1 - d["p_foul"]), d["p_foul"]])
    wts = wts / wts.sum(axis=1, keepdims=True)
    mus = np.column_stack([d["mu_comp"], d["mu_blow"], d["mu_ot"], d["mu_foul"]])
    sds = np.column_stack([d["sd_comp"], d["sd_blow"], d["sd_ot"], d["sd_foul"]])
    u = rng.random((len(d), ns))
    comp_idx = (u[..., None] > np.cumsum(wts, axis=1)[:, None, :]).sum(axis=2)
    comp_idx = np.minimum(comp_idx, 3)
    z = rng.standard_normal((len(d), ns))
    samp = np.take_along_axis(mus, comp_idx, axis=1) \
        + np.take_along_axis(sds, comp_idx, axis=1) * z
    return np.maximum(samp, 0.0)


for i in range(0, len(ho), 4096):
    d = ho.iloc[i:i + 4096]
    samp = draw_mixture(d, rng, NS)
    samp2 = draw_mixture(d, rng, NS)
    xi = d["exposure"].to_numpy()[:, None]
    term = np.mean(np.abs(samp - xi), axis=1) \
        - 0.5 * np.mean(np.abs(samp - samp2), axis=1)
    crps_num += float(term.sum())
    crps_den += len(d)
mix_crps = crps_num / crps_den
res = {"fit": fitres, "n_holdout": int(len(ho)),
       "mixture_logscore": mix_logscore, "baseline_priors_v2_logscore": base1,
       "baseline_ewm8_logscore": base2, "mixture_crps_sampled": mix_crps}
for thr in (20.0, 30.0):
    _, cdf = mixture_pdf_cdf(ho, np.full(len(ho), thr))
    p_ge = 1 - cdf
    y = (x >= thr).astype(int)
    res[f"p_ge_{int(thr)}"] = {
        "logloss": C.bernoulli_logloss(p_ge, y),
        "slope": C.calib_slope_intercept(p_ge, y)[0],
        "ece": C.ece_equal_mass(p_ge, y), "base_rate": float(y.mean())}
# team-sum bias on holdout
ts = ho.groupby(["game_id", "team_id"]).agg(
    pred=("exp_minutes", "sum"), nper=("n_periods", "first")).reset_index()
ts["target"] = 240.0 + 25.0 * (ts["nper"] - 4)
res["team_sum_bias_mean"] = float(np.mean(ts["pred"] - ts["target"]))
res["team_sum_mae"] = float(np.mean(np.abs(ts["pred"] - ts["target"])))
C.save_json(res, "t2_metrics.json")
print(res)
print("stage3 done")
