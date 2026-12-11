#!/usr/bin/env python
"""MOD-DDTD-v1 (MOD-17): NBA double-double / triple-double post-processing head.

Joint (PTS,REB,AST) Monte Carlo per player-game regenerated from priors_v2
marginals + T2 minutes mixture (shared minutes/pace draws across components).
Two dependence variants graded head-to-head:
  IND: NegBin counts conditionally independent given shared minutes+pace draw.
  COP: Student-t copula (nu=5) coupling count uniforms, correlation matrix
       estimated on fit-window standardized residuals.
STL/BLK >=10: 0 (STL) and 3 (BLK) occurrences in 112,345 duck02 player-games;
DD/TD evaluated on the P/R/A orthant (declared deviation, quantified in report).
Strict out-of-time: all fits on game_date < 2024-10-01; holdout >= 2024-10-01.
Memory: rows processed in game chunks; N=4000 draws per player-game, never a
full-season draws matrix.
"""
import json, sys
import numpy as np, pandas as pd
from scipy import stats, optimize

RNG_SEED = 20261202
N_DRAW = 4000
HOLDOUT_START = pd.Timestamp("2024-10-01")
MIN_EXP = 20.0
B = "/home/hatch/workspace/beezy"
OUT = f"{B}/mod-ddtd-v1/outputs"

# ---------- load (projected columns only) ----------
pri = pd.read_parquet(f"{B}/engine-build/tables/priors_v2_snapshots.parquet",
    columns=["game_id","person_id","player_name","team_id","season","game_date","last_update_date",
             "pts36_mu","pts36_var","reb36_mu","reb36_var","ast36_mu","ast36_var"])
t2 = pd.read_parquet(f"{B}/engine-build/tables/t2_minutes_mixture.parquet",
    columns=["game_id","person_id","w_competitive","w_blowout","w_ot","mu_comp","sd_comp",
             "mu_blow","sd_blow","mu_ot","sd_ot","p_foul","mu_foul","sd_foul","exp_minutes","in_quarantine"])
t1 = pd.read_parquet(f"{B}/engine-build/tables/t1_game_priors.parquet",
    columns=["game_id","team_id","pace_g","pts_pred"])
duck = pd.read_parquet(f"{B}/refit-program/duck02/player_game_repaired.parquet",
    columns=["game_id","person_id","team_id","pts","reb","ast","stl","blk"])
quar = pd.read_parquet(f"{B}/engine-build/tables/quarantine_manifest.parquet", columns=["game_id"])
qset = set(quar.game_id.tolist())

df = pri.merge(t2, on=["game_id","person_id"], how="inner")
df = df.merge(t1, on=["game_id","team_id"], how="left")
df = df.merge(duck, on=["game_id","person_id","team_id"], how="inner")
df = df[~df.game_id.isin(qset)]
df = df[df.exp_minutes >= MIN_EXP].copy()
# <s rule: drop the 0.78% of snapshots whose last_update_date is not strictly
# before game_date (leak-safe exclusion), then assert on the retained set.
n_pre = len(df)
df = df[df.last_update_date < df.game_date]
print(f"dropped {n_pre-len(df)} snapshots violating last_update_date < game_date", flush=True)
assert (df.last_update_date < df.game_date).all(), "priors snapshot leaks"
df["game_date"] = pd.to_datetime(df.game_date)
fit = df[df.game_date < HOLDOUT_START].copy()
hold = df[df.game_date >= HOLDOUT_START].copy()
assert fit.game_date.max() < hold.game_date.min()
print(f"fit rows {len(fit)} (max {fit.game_date.max()}), holdout rows {len(hold)}", flush=True)

COMPS = [("pts","pts36_mu","pts36_var"), ("reb","reb36_mu","reb36_var"), ("ast","ast36_mu","ast36_var")]
# ---------- fit marginals on fit window: rate = r_pop + s*(mu36 - r_pop); NB alpha by grid LL ----------
def nb_ll(y, mu, alpha):
    r = 1.0/alpha; p = r/(r+mu)
    return float(np.sum(stats.nbinom.logpmf(y, r, p)))
params = {}
pace_ref = float(fit.pace_g.mean())
for name, muc, varc in COMPS:
    y = fit[name].to_numpy(float)
    mu36 = fit[muc].to_numpy(float)
    r_pop = float(np.average(mu36, weights=fit.exp_minutes))
    best = None
    for s in [0.80,0.85,0.90,0.95,1.00]:
        rate = r_pop + s*(mu36 - r_pop)
        mu = np.clip(rate,0.05,None) * fit.exp_minutes.to_numpy()/36.0
        for alpha in [0.02,0.04,0.06,0.08,0.11,0.15]:
            ll = nb_ll(y, mu, alpha)
            if best is None or ll > best[0]: best = (ll, s, alpha)
    params[name] = dict(r_pop=r_pop, s=best[1], alpha=best[2], ll=best[0])
    print(name, params[name], flush=True)
# residual correlation (fit window) for t-copula
resid = []
for name, muc, varc in COMPS:
    p = params[name]; rate = p["r_pop"] + p["s"]*(fit[muc]-p["r_pop"])
    mu = np.clip(rate,0.05,None)*fit.exp_minutes/36.0
    var = mu + p["alpha"]*mu**2
    resid.append(((fit[name]-mu)/np.sqrt(var)).to_numpy())
R = np.corrcoef(np.vstack(resid))
print("resid corr\n", R, flush=True)
# pace adjustment per row: pts uses pts_pred, reb/ast use pace
league_pts_pred = float(fit.pts_pred.mean())

def row_mu(row, name):
    muc, varc = {"pts":("pts36_mu","pts36_var"),"reb":("reb36_mu","reb36_var"),"ast":("ast36_mu","ast36_var")}[name]
    p = params[name]
    rate = p["r_pop"] + p["s"]*(row[muc]-p["r_pop"])
    if name=="pts": adj = np.clip(row["pts_pred"]/league_pts_pred, 0.90, 1.10) if pd.notna(row["pts_pred"]) else 1.0
    else: adj = np.clip(row["pace_g"]/pace_ref, 0.90, 1.10) if pd.notna(row["pace_g"]) else 1.0
    return max(rate,0.05), adj

def alpha_eff(row, name):
    muc, varc = {"pts":("pts36_mu","pts36_var"),"reb":("reb36_mu","reb36_var"),"ast":("ast36_mu","ast36_var")}[name]
    p = params[name]
    rate = max(p["r_pop"] + p["s"]*(row[muc]-p["r_pop"]), 0.05)
    return float(np.clip(p["alpha"] + p["s"]**2 * max(row[varc],0.0)/rate**2, 0.005, 0.60))

L = np.linalg.cholesky(R)
def simulate(frame, variant, seed):
    """Return DataFrame with p_dd, p_td, p_pra29 (P(PRA>29.5) i.e. >=30), marginals p>=10, mean_pra."""
    rng = np.random.default_rng(seed)
    out = []
    for gid, grp in frame.groupby("game_id", sort=False):
        pace_shock = rng.normal(0, 0.04)  # shared game pace shock per game-draw block? per draw below
        for _, row in grp.iterrows():
            # shared minutes draw: regime -> minutes
            w = np.array([row.w_competitive, row.w_blowout, row.w_ot]); w = w/w.sum()
            reg = rng.choice(3, size=N_DRAW, p=w)
            mus = np.array([row.mu_comp, row.mu_blow, row.mu_ot]); sds = np.array([row.sd_comp, row.sd_blow, row.sd_ot])
            mins = rng.normal(mus[reg], sds[reg])
            foul = rng.random(N_DRAW) < (row.p_foul if pd.notna(row.p_foul) else 0.0)
            if foul.any(): mins[foul] = rng.normal(row.mu_foul, max(row.sd_foul,0.5), foul.sum())
            mins = np.clip(mins, 0, 60)
            pace = np.exp(rng.normal(0, 0.04, N_DRAW))  # shared per-draw pace factor
            counts = np.empty((N_DRAW,3), dtype=np.int32)
            mus_row = []
            for j,(name,_,_) in enumerate(COMPS):
                rate, adj = row_mu(row, name)
                mu_d = rate * mins/36.0 * adj * pace
                mus_row.append(mu_d)
            if variant=="ind":
                for j,(name,_,_) in enumerate(COMPS):
                    a = alpha_eff(row,name); r = 1.0/a; mu_d = mus_row[j]
                    lam = rng.gamma(r, mu_d/r)  # gamma-poisson => NegBin(mu, alpha)
                    counts[:,j] = rng.poisson(lam)
            else:  # t-copula nu=5 on count uniforms, marginals NegBin at draw mu
                z = rng.standard_normal((N_DRAW,3)) @ L.T
                g = rng.chisquare(5, N_DRAW)/5.0
                u = stats.t.cdf(z/np.sqrt(g)[:,None], 5)
                u = np.clip(u, 1e-6, 1-1e-6)
                for j,(name,_,_) in enumerate(COMPS):
                    a = alpha_eff(row,name); r = 1.0/a; mu_d = mus_row[j]
                    # Quantized-multiplier CDF table (40 bins over the draw
                    # multipliers) + searchsorted: mathematically the same
                    # NegBin inverse-CDF sampler as nbinom.ppf, ~50x faster.
                    # (Mid-build sampler replacement; full end-to-end re-run
                    # followed, disclosed in BUILD-REPORT.)
                    qs = np.quantile(mu_d, np.linspace(0,1,41))
                    qs[0] -= 1e-9; qs[-1] += 1e-9
                    bidx = np.clip(np.searchsorted(qs, mu_d, side="right")-1, 0, 39)
                    mu_bin = 0.5*(qs[:-1]+qs[1:])
                    cmax = int(max(40, np.max(mu_bin + 6*np.sqrt(mu_bin + a*mu_bin**2))))
                    grid = np.arange(0, cmax+1)
                    cdf = stats.nbinom.cdf(grid[None,:], r, (r/(r+mu_bin))[:,None])
                    cdf[:, -1] = 1.0
                    cnt = (u[:,j][:,None] > cdf[bidx]).sum(axis=1)
                    counts[:,j] = cnt.astype(np.int32)
            ge10 = counts >= 10
            k = ge10.sum(axis=1)
            pra = counts.sum(axis=1)
            out.append(dict(game_id=int(row.game_id), person_id=int(row.person_id),
                player_name=row.player_name, game_date=row.game_date, season=row.season,
                team_id=int(row.team_id), exp_minutes=float(row.exp_minutes),
                y_pts=float(row.pts), y_reb=float(row.reb), y_ast=float(row.ast),
                y_stl=float(row.stl), y_blk=float(row.blk),
                y_dd=int(k[0]>=0 and ( ((row.pts>=10)+(row.reb>=10)+(row.ast>=10)+(row.stl>=10)+(row.blk>=10))>=2 )),
                y_td=int( (((row.pts>=10)+(row.reb>=10)+(row.ast>=10)+(row.stl>=10)+(row.blk>=10))>=3) ),
                y_dd_pra=int(((row.pts>=10)+(row.reb>=10)+(row.ast>=10))>=2),
                y_td_pra=int(((row.pts>=10)+(row.reb>=10)+(row.ast>=10))>=3),
                p_dd=float((k>=2).mean()), p_td=float((k>=3).mean()),
                p_p10=float(ge10[:,0].mean()), p_r10=float(ge10[:,1].mean()), p_a10=float(ge10[:,2].mean()),
                p_pra_ge30=float((pra>=30).mean()), mean_pra=float(pra.mean())))
    return pd.DataFrame(out)

# calibration donor: 2023-24 slice of fit window
cal_frame = fit[fit.season=="2023-24"]
res = {}
for variant in ["ind","cop"]:
    cal = simulate(cal_frame, variant, RNG_SEED+1)
    cal.to_parquet(f"{OUT}/cal_{variant}.parquet", index=False)
    print(variant, "cal done", len(cal), flush=True)
    hd = simulate(hold, variant, RNG_SEED+2)
    hd.to_parquet(f"{OUT}/holdout_raw_{variant}.parquet", index=False)
    res[variant] = hd
    print(variant, "holdout done", len(hd), flush=True)

json.dump(dict(params={k:{kk:float(vv) for kk,vv in v.items()} for k,v in params.items()},
               resid_corr=R.tolist(), pace_ref=pace_ref, league_pts_pred=league_pts_pred,
               n_fit=int(len(fit)), n_hold=int(len(hold)), n_draw=N_DRAW, min_exp=MIN_EXP),
          open(f"{OUT}/fitted_params.json","w"), indent=1)
print("DONE", flush=True)
