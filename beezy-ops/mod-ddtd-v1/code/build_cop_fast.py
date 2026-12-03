#!/usr/bin/env python
"""COP-only regeneration with fast C primitives (stdtr / betainc).
Same design, same seeds (RNG_SEED+1 cal, +2 holdout), same fitted params as
build.py. IND outputs from the build.py run are reused untouched.
NegBin CDF identity: P(N <= k) = I_{p}(r, k+1) (regularized incomplete beta),
p = r/(r+mu). Student-t CDF via scipy.special.stdtr.
"""
import json
import numpy as np, pandas as pd
from scipy import special

RNG_SEED = 20261202; N_DRAW = 4000; MIN_EXP = 20.0
HOLDOUT_START = pd.Timestamp("2024-10-01")
B = "/home/hatch/workspace/beezy"; OUT = f"{B}/mod-ddtd-v1/outputs"
# fitted_params.json was never written (build.py writes it last; both runs were
# killed during COP). Parameters recovered verbatim from outputs/build.log of
# the completed fit stage; pace refs recomputed identically below.
params = {"pts": dict(r_pop=18.020130825182907, s=0.9, alpha=0.15),
          "reb": dict(r_pop=6.433677090104895, s=0.9, alpha=0.06),
          "ast": dict(r_pop=4.076504926845049, s=0.9, alpha=0.06)}
R = np.array([[1.0,0.26293956,0.15467155],[0.26293956,1.0,0.18770952],[0.15467155,0.18770952,1.0]])
L = np.linalg.cholesky(R)
pace_ref = None; league_pts_pred = None  # set after fit frame is built

pri = pd.read_parquet(f"{B}/engine-build/tables/priors_v2_snapshots.parquet",
    columns=["game_id","person_id","player_name","team_id","season","game_date","last_update_date",
             "pts36_mu","pts36_var","reb36_mu","reb36_var","ast36_mu","ast36_var"])
t2 = pd.read_parquet(f"{B}/engine-build/tables/t2_minutes_mixture.parquet",
    columns=["game_id","person_id","w_competitive","w_blowout","w_ot","mu_comp","sd_comp",
             "mu_blow","sd_blow","mu_ot","sd_ot","p_foul","mu_foul","sd_foul","exp_minutes"])
t1 = pd.read_parquet(f"{B}/engine-build/tables/t1_game_priors.parquet", columns=["game_id","team_id","pace_g","pts_pred"])
duck = pd.read_parquet(f"{B}/refit-program/duck02/player_game_repaired.parquet",
    columns=["game_id","person_id","team_id","pts","reb","ast","stl","blk"])
quar = pd.read_parquet(f"{B}/engine-build/tables/quarantine_manifest.parquet", columns=["game_id"])
df = pri.merge(t2, on=["game_id","person_id"], how="inner").merge(t1, on=["game_id","team_id"], how="left") \
        .merge(duck, on=["game_id","person_id","team_id"], how="inner")
df = df[~df.game_id.isin(set(quar.game_id.tolist()))]
df = df[df.exp_minutes >= MIN_EXP]
df = df[df.last_update_date < df.game_date]
df["game_date"] = pd.to_datetime(df.game_date)
assert (df.last_update_date < df.game_date).all()
fit = df[df.game_date < HOLDOUT_START]; hold = df[df.game_date >= HOLDOUT_START]
pace_ref = float(fit.pace_g.mean()); league_pts_pred = float(fit.pts_pred.mean())
json.dump(dict(params=params, resid_corr=R.tolist(), pace_ref=pace_ref, league_pts_pred=league_pts_pred),
          open(f"{OUT}/fitted_params.json","w"), indent=1)
cal_frame = fit[fit.season=="2023-24"]
print(f"cal {len(cal_frame)} hold {len(hold)}", flush=True)

SPEC = {"pts":("pts36_mu","pts36_var"),"reb":("reb36_mu","reb36_var"),"ast":("ast36_mu","ast36_var")}
def simulate(frame, seed):
    rng = np.random.default_rng(seed); out = []
    for gi,(gid, grp) in enumerate(frame.groupby("game_id", sort=False)):
        if gi % 200 == 0: print(f"  game {gi} rows {len(out)}", flush=True)
        for _, row in grp.iterrows():
            w = np.array([row.w_competitive, row.w_blowout, row.w_ot]); w = w/w.sum()
            reg = rng.choice(3, size=N_DRAW, p=w)
            mus = np.array([row.mu_comp, row.mu_blow, row.mu_ot]); sds = np.array([row.sd_comp, row.sd_blow, row.sd_ot])
            mins = rng.normal(mus[reg], sds[reg])
            foul = rng.random(N_DRAW) < (row.p_foul if pd.notna(row.p_foul) else 0.0)
            if foul.any(): mins[foul] = rng.normal(row.mu_foul, max(row.sd_foul,0.5), foul.sum())
            mins = np.clip(mins, 0, 60)
            pace = np.exp(rng.normal(0, 0.04, N_DRAW))
            z = rng.standard_normal((N_DRAW,3)) @ L.T
            g = rng.chisquare(5, N_DRAW)/5.0
            u = np.clip(special.stdtr(5, z/np.sqrt(g)[:,None]), 1e-6, 1-1e-6)
            counts = np.empty((N_DRAW,3), dtype=np.int32)
            for j,name in enumerate(["pts","reb","ast"]):
                muc, varc = SPEC[name]; p = params[name]
                rate = max(p["r_pop"] + p["s"]*(row[muc]-p["r_pop"]), 0.05)
                adj = np.clip(row["pts_pred"]/league_pts_pred,0.90,1.10) if name=="pts" and pd.notna(row["pts_pred"]) \
                      else (np.clip(row["pace_g"]/pace_ref,0.90,1.10) if pd.notna(row["pace_g"]) else 1.0)
                mu_d = rate * mins/36.0 * adj * pace
                a = float(np.clip(p["alpha"] + p["s"]**2 * max(row[varc],0.0)/rate**2, 0.005, 0.60)); r = 1.0/a
                qs = np.quantile(mu_d, np.linspace(0,1,41)); qs[0]-=1e-9; qs[-1]+=1e-9
                bidx = np.clip(np.searchsorted(qs, mu_d, side="right")-1, 0, 39)
                mu_bin = 0.5*(qs[:-1]+qs[1:])
                cmax = int(max(40, np.max(mu_bin + 6*np.sqrt(mu_bin + a*mu_bin**2))))
                grid = np.arange(0, cmax+1)
                cdf = special.betainc(r, grid[None,:]+1, (r/(r+mu_bin))[:,None])
                cdf[:,-1] = 1.0
                # by-bin searchsorted (profiled 38x faster than the
                # broadcast-compare form: 0.002s vs 0.077s per component-row)
                cnt = np.zeros(N_DRAW, dtype=np.int32)
                uj = u[:,j]
                for b in range(40):
                    m = bidx==b
                    if m.any(): cnt[m] = np.searchsorted(cdf[b], uj[m])
                counts[:,j] = cnt
            ge10 = counts >= 10; k = ge10.sum(axis=1); pra = counts.sum(axis=1)
            c2 = ((row.pts>=10)+(row.reb>=10)+(row.ast>=10)+(row.stl>=10)+(row.blk>=10))
            out.append(dict(game_id=int(row.game_id), person_id=int(row.person_id), player_name=row.player_name,
                game_date=row.game_date, season=row.season, team_id=int(row.team_id), exp_minutes=float(row.exp_minutes),
                y_pts=float(row.pts), y_reb=float(row.reb), y_ast=float(row.ast), y_stl=float(row.stl), y_blk=float(row.blk),
                y_dd=int(c2>=2), y_td=int(c2>=3),
                y_dd_pra=int(((row.pts>=10)+(row.reb>=10)+(row.ast>=10))>=2), y_td_pra=int(((row.pts>=10)+(row.reb>=10)+(row.ast>=10))>=3),
                p_dd=float((k>=2).mean()), p_td=float((k>=3).mean()),
                p_p10=float(ge10[:,0].mean()), p_r10=float(ge10[:,1].mean()), p_a10=float(ge10[:,2].mean()),
                p_pra_ge30=float((pra>=30).mean()), mean_pra=float(pra.mean())))
    return pd.DataFrame(out)

simulate(cal_frame, RNG_SEED+1).to_parquet(f"{OUT}/cal_cop.parquet", index=False)
print("cop cal done", flush=True)
simulate(hold, RNG_SEED+2).to_parquet(f"{OUT}/holdout_raw_cop.parquet", index=False)
print("cop holdout done", flush=True)
