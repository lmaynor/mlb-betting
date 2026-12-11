#!/usr/bin/env python
"""MOD-DDTD-v1 grading: Beta calibration fit on 2023-24 cal rows only,
applied to holdout >= 2024-10-01. IND vs COP paired comparison, Tier bars,
T-BAR-1..4 on the paired PRA surface where evaluable."""
import json
import numpy as np, pandas as pd
from scipy import stats, optimize

OUT = "/home/hatch/workspace/beezy/mod-ddtd-v1/outputs"
rng = np.random.default_rng(7)

def logit(p): return np.log(np.clip(p,1e-6,1-1e-6)/(1-np.clip(p,1e-6,1-1e-6)))
def sig(x): return 1/(1+np.exp(-x))

def fit_beta(cal, pcol, ycol):
    x = logit(cal[pcol].to_numpy()); y = cal[ycol].to_numpy(float)
    def nll(ab):
        a,b = ab; z = a + b*x
        return -np.sum(y*z - np.logaddexp(0,z))
    r = optimize.minimize(nll, [0.0,1.0], method="Nelder-Mead")
    return float(r.x[0]), float(r.x[1])

def grade(p, y):
    p = np.clip(np.asarray(p,float),1e-6,1-1e-6); y = np.asarray(y,float)
    ll = -np.mean(y*np.log(p)+(1-y)*np.log(1-p))
    brier = np.mean((p-y)**2)
    # ECE 10 equal-mass bins
    o = np.argsort(p); ps, ys = p[o], y[o]; ece = 0.0
    for b in np.array_split(np.arange(len(p)),10):
        ece += len(b)/len(p)*abs(ps[b].mean()-ys[b].mean())
    # calibration slope/intercept: logit(y) ~ a + b*logit(p)
    x = logit(p)
    def nll(ab):
        a,b = ab; z = a+b*x; return -np.sum(y*z-np.logaddexp(0,z))
    r = optimize.minimize(nll, [0.0,1.0], method="Nelder-Mead")
    return dict(n=int(len(p)), base_rate=float(y.mean()), logloss=float(ll), brier=float(brier),
                ece=float(ece), slope=float(r.x[1]), intercept=float(r.x[0]),
                bias_pp=float((p.mean()-y.mean())*100))

def paired_ll(p1, p2, y, games, B=1000):
    p1=np.clip(p1,1e-6,1-1e-6); p2=np.clip(p2,1e-6,1-1e-6); y=np.asarray(y,float)
    d = -(y*np.log(p1)+(1-y)*np.log(1-p1)) + (y*np.log(p2)+(1-y)*np.log(1-p2))  # LL1-LL2 per row
    diff = float(d.mean())
    ug = np.unique(games); idx = {g:i for i,g in enumerate(ug)}
    gi = np.array([idx[g] for g in games])
    sums = np.bincount(gi, weights=d, minlength=len(ug)); cnts = np.bincount(gi, minlength=len(ug))
    boots = []
    for _ in range(B):
        s = rng.integers(0, len(ug), len(ug))
        boots.append(sums[s].sum()/cnts[s].sum())
    boots = np.array(boots)
    return diff, float(boots.std()), float(np.mean(boots<0))

results = {}
graded = {}
for variant in ["ind","cop"]:
    cal = pd.read_parquet(f"{OUT}/cal_{variant}.parquet")
    hd = pd.read_parquet(f"{OUT}/holdout_raw_{variant}.parquet")
    res = {}
    for tgt, pcol, ycol in [("DD","p_dd","y_dd_pra"),("TD","p_td","y_td_pra")]:
        a,b = fit_beta(cal, pcol, ycol)
        hd[f"{pcol}_cal"] = sig(a + b*logit(hd[pcol].to_numpy()))
        res[tgt] = dict(beta=[a,b], raw=grade(hd[pcol], hd[ycol]), cal=grade(hd[f"{pcol}_cal"], hd[ycol]))
    # PRA>=30 surface (uncalibrated + beta-cal on cal rows using stored p_pra_ge30; y from actuals)
    hd["y_pra30"] = ((hd.y_pts+hd.y_reb+hd.y_ast)>=30).astype(int)
    cal["y_pra30"] = ((cal.y_pts+cal.y_reb+cal.y_ast)>=30).astype(int)
    a,b = fit_beta(cal, "p_pra_ge30", "y_pra30")
    hd["p_pra_ge30_cal"] = sig(a+b*logit(hd["p_pra_ge30"].to_numpy()))
    res["PRA30"] = dict(beta=[a,b], raw=grade(hd["p_pra_ge30"], hd["y_pra30"]), cal=grade(hd["p_pra_ge30_cal"], hd["y_pra30"]))
    results[variant] = res; graded[variant] = hd
    print(variant, json.dumps(res, indent=1), flush=True)

# paired IND vs COP (identical rows: same universe & order? merge on keys)
m = graded["ind"].merge(graded["cop"], on=["game_id","person_id"], suffixes=("_ind","_cop"))
print("paired rows", len(m), flush=True)
paired = {}
for tgt, yc, pc in [("DD","y_dd_pra_ind","p_dd"),("TD","y_td_pra_ind","p_td")]:
    d_cal = paired_ll(m[f"{pc}_cal_cop"], m[f"{pc}_cal_ind"], m[yc], m.game_id)
    d_raw = paired_ll(m[f"{pc}_cop"], m[f"{pc}_ind"], m[yc], m.game_id)
    paired[tgt] = dict(cal_cop_minus_ind=dict(diff=d_cal[0], se=d_cal[1], p_cop_better=d_cal[2]),
                       raw_cop_minus_ind=dict(diff=d_raw[0], se=d_raw[1], p_cop_better=d_raw[2]))
print("PAIRED", json.dumps(paired, indent=1), flush=True)

# ---- T-BARs on the shipped variant (decided below) + paired PRA subset ----
ship = "cop" if (results["cop"]["DD"]["cal"]["logloss"]+results["cop"]["TD"]["cal"]["logloss"]) < \
                (results["ind"]["DD"]["cal"]["logloss"]+results["ind"]["TD"]["cal"]["logloss"]) else "ind"
hd = graded[ship].copy()
pra_panel = pd.read_parquet("/home/hatch/workspace/beezy/mod03e/outputs/graded_pra_holdout.parquet")
paired_pra = hd.merge(pra_panel, on=["game_id","person_id"], how="inner", suffixes=("","_panel"))
tbar = dict(ship_variant=ship, paired_pra_n=int(len(paired_pra)))
if len(paired_pra) >= 400:
    # T-BAR-1: B surface = our DD on paired subset; K surface = MOD-03e PRA (p_ind, shipped form)
    gB = grade(hd.set_index(["game_id","person_id"]).loc[paired_pra.set_index(["game_id","person_id"]).index, "p_dd_cal"].to_numpy()
               if False else paired_pra["p_dd_cal"], paired_pra["y_dd_pra"])
    gK = grade(paired_pra["p_ind"], paired_pra["y"])
    tbar["TBAR1"] = dict(B_DD=gB, K_PRA_MOD03e_ind=gK,
        pass_= bool(gB["ece"]<0.030 and gK["ece"]<0.030 and 0.85<=gB["slope"]<=1.15 and 0.85<=gK["slope"]<=1.15))
    # T-BAR-2: translation residual on PRA>=30 via TD: alpha_out from draws identity
    p_td = hd["p_td_cal"].to_numpy(); p_pra = hd["p_pra_ge30_cal"].to_numpy()
    # NOTE: alpha identity uses raw draw probs, not calibrated; compute on raw then translate, then compare
    pr_td = hd["p_td"].to_numpy(); pr_pra = hd["p_pra_ge30"].to_numpy()
    alpha_out = np.where(pr_td<1, (pr_pra-pr_td)/np.maximum(1-pr_td,1e-9), 0.0)
    alpha_out = np.clip(alpha_out,0,1)
    p_trans = alpha_out + pr_td*(1-alpha_out)  # == pr_pra by construction on raw draws
    # Non-trivial translation: use CALIBRATED p_td pushed through raw alpha_out
    p_trans_cal = alpha_out + p_td*(1-alpha_out)
    r_trans = hd["y_pra30"].to_numpy() - p_trans_cal
    qs = pd.qcut(pd.Series(pr_td), 4, labels=False, duplicates="drop")
    qbias = [float(np.abs(r_trans[qs==q].mean())) if (qs==q).any() else None for q in range(4)]
    arch = np.where(hd["p_a10"]-hd["p_r10"]>0.05,"Guard",np.where(hd["p_r10"]-hd["p_a10"]>0.05,"Big","Wing"))
    abias = {a: float(np.abs(r_trans[arch==a].mean())) for a in ["Guard","Wing","Big"]}
    tbar["TBAR2"] = dict(quartile_abs_bias=qbias, archetype_abs_bias=abias,
        pass_= bool(max([x for x in qbias if x is not None])<0.015 and max(abias.values())<0.015),
        note="archetype = pre-game rate-profile proxy (Guard/Wing/Big by p_a10 vs p_r10 gap); translation uses calibrated TD through draw-implied alpha_out")
    # T-BAR-3: with-proxy = 50/50 blend of own PRA prob and TD-translated PRA prob vs own PRA alone
    p_with = 0.5*p_pra + 0.5*p_trans_cal
    d3 = paired_ll(p_with, p_pra, hd["y_pra30"], hd.game_id)
    tbar["TBAR3"] = dict(deltaLL_with_minus_without=d3[0], se=d3[1], p_gain=d3[2],
        pass_= bool(d3[0] <= -0.0015 and d3[2] >= 0.90))
    # T-BAR-4 on full holdout raw probs
    viol = int(np.sum(hd["p_td"] > np.minimum(np.minimum(hd["p_p10"],hd["p_r10"]),hd["p_a10"]) + 1e-4)
             + np.sum(hd["p_td"] > hd["p_dd"] + 1e-4) + np.sum(hd["p_td"] > hd["p_pra_ge30"] + 1e-4)
             + np.sum(hd["p_dd"] > hd["p_p10"]+hd["p_r10"]+hd["p_a10"] + 1e-4))
    tbar["TBAR4"] = dict(violations=viol, n_rows=int(len(hd)), pass_= bool(viol==0))
else:
    tbar["note"] = "paired PRA subset < 400: T-BAR-1..3 not evaluable; T-BAR-4 still run below"
    viol = int(np.sum(hd["p_td"] > np.minimum(np.minimum(hd["p_p10"],hd["p_r10"]),hd["p_a10"]) + 1e-4)
             + np.sum(hd["p_td"] > hd["p_dd"] + 1e-4) + np.sum(hd["p_td"] > hd["p_pra_ge30"] + 1e-4))
    tbar["TBAR4"] = dict(violations=viol, n_rows=int(len(hd)), pass_= bool(viol==0))
print("TBAR", json.dumps(tbar, indent=1), flush=True)

out = dict(variants=results, paired_ind_vs_cop=paired, tbar=tbar, ship_variant=ship,
           blend_witness="ungradeable-on-price: priced.parquet carries no double_double/triple_double rows (bp_stat in {pts,reb,ast,threes,pra} only)")
json.dump(out, open(f"{OUT}/metrics.json","w"), indent=1, default=float)
# graded rows for shipped variant
g = graded[ship][["game_id","person_id","player_name","game_date","season","team_id","exp_minutes",
                  "y_pts","y_reb","y_ast","y_stl","y_blk","y_dd","y_td","y_dd_pra","y_td_pra","y_pra30",
                  "p_dd","p_dd_cal","p_td","p_td_cal","p_p10","p_r10","p_a10","p_pra_ge30","p_pra_ge30_cal","mean_pra"]].copy()
g["variant"] = ship
g.to_parquet(f"{OUT}/graded_rows.parquet", index=False)
print("WROTE metrics + graded_rows; ship =", ship, flush=True)
