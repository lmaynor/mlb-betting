"""CBB props extension model + grade (assists, threes made, steals, blocks).

Usage: python build_model.py <stat> [<stat> ...]     stat in ast fg3m stl blk
Env: CBBEXT_WORK (outputs of build_data.py), CBBEXT_OUT (where metrics/preds are written).

Design is frozen in PREREGISTRATION.md (committed before this file was ever run).
  skeleton: expected minutes x per-minute rate x game pace (v1 skeleton), NegBin + DNP zero mass
  variants: A = no opponent term, B = A x opponent context ratio (one term per stat)
  dev split: 2023-24 outcome-only rung grid decides A vs B (B only if paired gain LB > 0)
  calibration: Platt on logit, fit on the outcome-only rung grid of seasons strictly before the test season
  test folds: 2024-25, 2025-26, 2026-27 (YTD to 2026-12-22)
  priced grade (ast, fg3m only): Action Network consensus close main line vs Tier-2 bars + executable vs open
  probability-only grade (all four): outcome-only rung grid on the test folds vs flat-prior baseline
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model_lib  # noqa: E402
from model_lib import (bias_ci, cluster_boot, ece, fit_dispersion, ll, p_over, platt_apply, platt_fit,  # noqa: E402
                       probonly_verdict, rung_grid, slope_of, tier2_verdict)

WORK = os.environ["CBBEXT_WORK"]
OUT = os.environ.get("CBBEXT_OUT", WORK)
os.makedirs(OUT, exist_ok=True)

TRAIN_SEASONS = ["2021-22", "2022-23"]          # dispersion + league fallback
DEV_SEASON = "2023-24"
TEST_SEASONS = ["2024-25", "2025-26", "2026-27"]
GRID_MIN_EXP = 15.0                              # outcome-only grid population: exp_min >= 15
BLEND_W = [0.15, 0.20, 0.25, 0.30, 0.35, 0.40]
PRICED = {"ast": "ast", "fg3m": "fg3m"}          # stats with a historical price source
# MODE "reg": the registered design (DNP rows in the grid, y = 0). MODE "E1": the exploratory addendum
# (conditional on playing: played-only grid and priced rows, DNP mass dropped, LB at 0.4th percentile, 1,000 draws).
MODE = os.environ.get("CBBEXT_MODE", "reg")
COND = MODE == "E1"
if COND:
    model_lib.LB_PCT, model_lib.UB_PCT, model_lib.BOOT_B = 0.4, 99.6, 1000


def load():
    return pd.read_parquet(f"{WORK}/outcomes.parquet")


def add_mu(df, stat):
    df = df.copy()
    df["mu_A"] = df.exp_min * df[f"rate_{stat}"] * df.game_pace_rel
    df["mu_B"] = df.mu_A * df[f"ctx_{stat}"]
    return df


def raw_probs(df, stat, r, r_pop, variant, line):
    if variant == "flat":
        mu = df.exp_min.to_numpy() * r_pop * df.game_pace_rel.to_numpy()
    else:
        mu = df[f"mu_{variant}"].to_numpy()
    return p_over(mu, r, 0.0 if COND else df.dnp_prob.to_numpy(), line)


def make_grid(df, stat):
    g = df[df.exp_min >= GRID_MIN_EXP]
    if COND:
        g = g[g.played]
    g = g.reset_index(drop=True)
    ridx, lines = rung_grid(g.mu_A.to_numpy())
    gg = g.iloc[ridx].reset_index(drop=True)
    gg["line"] = lines
    gg["y"] = (gg[stat].to_numpy() > gg.line.to_numpy()).astype(float)   # half-lines: no pushes
    return gg


def fold_cal(grid_raw, seasons_before):
    src = grid_raw[grid_raw.season_label.isin(seasons_before)]
    return platt_fit(src.p_raw.to_numpy(), src.y.to_numpy())


def metrics_block(p, y, cluster):
    b, blo, bhi = bias_ci(p, y, cluster)
    return {"n": int(len(y)), "LL": float(ll(p, y).mean()), "ECE": ece(p, y), "slope": slope_of(p, y),
            "bias_pp": float(b), "bias_pp_CI95": [blo, bhi], "base_rate": float(np.mean(y))}


def run_stat(stat, df_all):
    seasons = sorted(df_all.season_label.unique())
    df = add_mu(df_all, stat)
    ytrain = df[df.season_label.isin(TRAIN_SEASONS) & df.played & (df.mu_A > 0.05)]
    r = fit_dispersion(ytrain.mu_A.to_numpy(), ytrain[stat].to_numpy())
    pl = df[df.season_label.isin(TRAIN_SEASONS) & df.played]
    r_pop = float(pl[stat].sum() / pl.minutes.sum())
    res = {"stat": stat, "dispersion_r": r, "flat_rate_per_min": r_pop, "grid_min_exp": GRID_MIN_EXP}
    grid = make_grid(df, stat)
    for v in ["A", "B", "flat"]:
        grid[f"praw_{v}"] = raw_probs(grid, stat, r, r_pop, v, grid.line.to_numpy())
    res["grid_rows"] = {s: int((grid.season_label == s).sum()) for s in seasons}

    def cal_col(variant, fold):
        gcol = grid[["season_label", "y"]].copy()
        gcol["p_raw"] = grid[f"praw_{variant}"]
        a, b = fold_cal(gcol, [s for s in seasons if s < fold])
        m = (grid.season_label == fold).to_numpy()
        return m, platt_apply(grid.loc[m, f"praw_{variant}"].to_numpy(), a, b), (a, b)

    # ---------------- dev: A vs B on the 2023-24 outcome-only grid
    dev = {}
    for v in ["A", "B"]:
        m, pc, ab = cal_col(v, DEV_SEASON)
        dev[v] = {"p": pc, "ab": ab}
    md = (grid.season_label == DEV_SEASON).to_numpy()
    yd = grid.loc[md, "y"].to_numpy()
    cl = grid.loc[md, "game_id"].to_numpy()
    d_ll = ll(dev["A"]["p"], yd) - ll(dev["B"]["p"], yd)
    gain, se, lb, ub = cluster_boot(d_ll, cl)
    winner = "B" if lb > 0 else "A"
    res["dev_AB"] = {"LL_A": float(ll(dev["A"]["p"], yd).mean()), "LL_B": float(ll(dev["B"]["p"], yd).mean()),
                     "paired_gain_B_over_A": gain, "LB": lb, "UB": ub, "winner": winner, "n": int(md.sum())}
    res["winner"] = winner

    # ---------------- test folds: calibrate on prior seasons, predict
    grid["p_cal"] = np.nan
    grid["p_cal_flat"] = np.nan
    cal_pars = {}
    for fold in TEST_SEASONS:
        m, pc, ab = cal_col(winner, fold)
        grid.loc[m, "p_cal"] = pc
        _, pf, abf = cal_col("flat", fold)
        grid.loc[m, "p_cal_flat"] = pf
        cal_pars[fold] = {"a": ab[0], "b": ab[1], "a_flat": abf[0], "b_flat": abf[1]}
    res["platt"] = cal_pars
    t = grid[grid.season_label.isin(TEST_SEASONS)].copy()
    # ---------------- probability-only grade on the outcome-only grid
    po = {"n": int(len(t)), "players_games": int(t.groupby(["game_id", "athlete_id"]).ngroups)}
    y, p, pf = t.y.to_numpy(), t.p_cal.to_numpy(), t.p_cal_flat.to_numpy()
    po["pooled"] = metrics_block(p, y, t.game_id.to_numpy())
    gain_f = cluster_boot(ll(pf, y) - ll(p, y), t.game_id.to_numpy())
    po["flat_prior"] = {"LL_flat": float(ll(pf, y).mean()), "LL_model": float(ll(p, y).mean()),
                        "paired_gain": gain_f[0], "SE": gain_f[1], "LB": gain_f[2], "UB": gain_f[3],
                        "slope_flat": slope_of(pf, y)}
    raw_t = t[f"praw_{winner}"].to_numpy()
    po["raw_uncalibrated"] = {"LL": float(ll(raw_t, y).mean()), "slope": slope_of(raw_t, y),
                              "ECE": ece(raw_t, y), "bias_pp": float((raw_t.mean() - y.mean()) * 100)}
    po["per_fold"] = {f: metrics_block(t[t.season_label == f].p_cal.to_numpy(), t[t.season_label == f].y.to_numpy(),
                                       t[t.season_label == f].game_id.to_numpy()) for f in TEST_SEASONS}
    po["per_line"] = {}
    for L in sorted(t.line.unique()):
        s = t[t.line == L]
        if len(s) >= 300:
            po["per_line"][str(L)] = {"n": int(len(s)), "base_rate": float(s.y.mean()), "LL": float(ll(s.p_cal, s.y).mean()),
                                      "slope": slope_of(s.p_cal, s.y), "ECE": ece(s.p_cal.to_numpy(), s.y.to_numpy()),
                                      "bias_pp": float((s.p_cal.mean() - s.y.mean()) * 100)}
    # dispersion audit: IQR of p at the line nearest each stat's median grid line
    med_line = float(t.line.median())
    s = t[t.line == med_line]
    po["dispersion_audit"] = {"line": med_line, "IQR_model": float(s.p_cal.quantile(.75) - s.p_cal.quantile(.25)),
                              "IQR_flat": float(s.p_cal_flat.quantile(.75) - s.p_cal_flat.quantile(.25))}
    po["verdict"] = probonly_verdict(po["pooled"]["ECE"], po["pooled"]["slope"], po["pooled"]["bias_pp"], po["flat_prior"]["LB"])
    res["probability_only"] = po
    # ---------------- priced grade
    if stat in PRICED:
        res["priced"] = grade_priced(stat, df, grid, r, r_pop, winner, seasons, cal_pars)
    return res


def grade_priced(stat, df, grid, r, r_pop, winner, seasons, cal_pars):
    an = pd.read_parquet(f"{WORK}/an_panel_{stat}.parquet")
    feat = df[["game_id", "athlete_id", "name", "exp_min", "dnp_prob", "game_pace_rel", "mu_A", "mu_B", "played", stat, "season_label"]]
    an = an.merge(feat.drop(columns=["season_label"]), on=["game_id", "athlete_id"], how="inner")
    out = {"panel_rows_joined": int(len(an))}
    # one main line per player-game and snapshot: the rung with fair p closest to 0.5
    an["dist"] = (an.p_over_fair - 0.5).abs()
    an = an.sort_values("dist").drop_duplicates(["game_id", "athlete_id", "snapshot"]).drop(columns="dist")
    an["y"] = np.where(an[stat] > an.line, 1.0, np.where(an[stat] < an.line, 0.0, np.nan))
    out["pushes_dropped_close"] = int(((an.snapshot == "close") & an.y.isna()).sum())
    if COND:
        an = an[an.played]
    an["p_raw"] = p_over(an[f"mu_{winner}"].to_numpy(), r, 0.0 if COND else an.dnp_prob.to_numpy(), an.line.to_numpy())
    an["p_cal"] = np.nan
    for fold in TEST_SEASONS:
        m = (an.season_label == fold).to_numpy()
        an.loc[m, "p_cal"] = platt_apply(an.loc[m, "p_raw"].to_numpy(), cal_pars[fold]["a"], cal_pars[fold]["b"])
    an = an[an.season_label.isin(TEST_SEASONS)]
    close = an[(an.snapshot == "close") & an.y.notna()].copy()
    open_ = an[(an.snapshot == "open") & an.y.notna()].copy()
    out["close_player_games"] = {f: int((close.season_label == f).sum()) for f in TEST_SEASONS}
    y, pm, pc = close.y.to_numpy(), close.p_cal.to_numpy(), close.p_over_fair.to_numpy()
    cl = close.game_date.to_numpy()
    blk = metrics_block(pm, y, cl)
    g = cluster_boot(ll(pc, y) - ll(pm, y), cl)
    blk.update({"cons_LL": float(ll(pc, y).mean()), "paired_gain": g[0], "paired_SE": g[1], "paired_LB": g[2], "paired_UB": g[3]})
    blk["consensus"] = {"slope": slope_of(pc, y), "ECE": ece(pc, y), "bias_pp": float((pc.mean() - y.mean()) * 100)}
    blends = {}
    for w in BLEND_W:
        pb = w * pm + (1 - w) * pc
        bg = cluster_boot(ll(pc, y) - ll(pb, y), cl, B=None)
        blends[str(w)] = {"gain": bg[0], "LB": bg[2]}
    blk["blends"] = blends
    blk["per_fold"] = {}
    for f in TEST_SEASONS:
        s = close[close.season_label == f]
        mf = metrics_block(s.p_cal.to_numpy(), s.y.to_numpy(), s.game_date.to_numpy())
        mf["cons_LL"] = float(ll(s.p_over_fair, s.y).mean())
        mf["paired_gain"] = float((ll(s.p_over_fair, s.y) - ll(s.p_cal, s.y)).mean())
        blk["per_fold"][f] = mf
    pl = close[close.played]
    blk["played_only"] = {"n": int(len(pl)), "model_bias_pp": float((pl.p_cal.mean() - pl.y.mean()) * 100),
                          "cons_bias_pp": float((pl.p_over_fair.mean() - pl.y.mean()) * 100)}
    # raw (pre-Platt) reference
    blk["raw_uncalibrated"] = {"LL": float(ll(close.p_raw, y).mean()), "bias_pp": float((close.p_raw.mean() - y.mean()) * 100),
                               "slope": slope_of(close.p_raw.to_numpy(), y)}
    blk["verdict"] = tier2_verdict(blk["ECE"], blk["slope"], blk["bias_pp"], [v["LB"] for v in blends.values()])
    out["tier2_close_main_line"] = blk
    # executable vs open (over and under, cost = open fair prob + 0.01, edge >= 0.025, open p in [0.15, 0.85])
    o = open_.copy()
    po_, pm_ = o.p_over_fair.to_numpy(), o.p_cal.to_numpy()
    yo = o.y.to_numpy()
    ex = {}
    for side in ["over", "under", "both"]:
        fires = []
        q_over, q_under = o.over.to_numpy(), o.under.to_numpy()   # QUOTED implied probs (vig included)
        if side in ("over", "both"):
            price = po_ + 0.01
            f = (pm_ - price >= 0.025) & (po_ >= 0.15) & (po_ <= 0.85) & (price <= 0.97)
            fires.append(pd.DataFrame({"pnl": np.where(yo[f] == 1, (1 - price[f]) / price[f], -1.0), "d": o.game_date.to_numpy()[f],
                                       "pnl_q": np.where(yo[f] == 1, (1 - q_over[f]) / q_over[f], -1.0)}))
        if side in ("under", "both"):
            price = (1 - po_) + 0.01
            f = ((1 - pm_) - price >= 0.025) & (po_ >= 0.15) & (po_ <= 0.85) & (price <= 0.97)
            fires.append(pd.DataFrame({"pnl": np.where(yo[f] == 0, (1 - price[f]) / price[f], -1.0), "d": o.game_date.to_numpy()[f],
                                       "pnl_q": np.where(yo[f] == 0, (1 - q_under[f]) / q_under[f], -1.0)}))
        fx = pd.concat(fires, ignore_index=True)
        e = {"fires": int(len(fx))}
        if len(fx) >= 30:
            cb = cluster_boot(fx.pnl.to_numpy(), fx.d.to_numpy(), B=None)
            e.update({"ROI": float(fx.pnl.mean()), "ROI_LB": cb[2], "ROI_UB": cb[3],
                      "z": float(fx.pnl.mean() / (fx.pnl.std(ddof=1) / np.sqrt(len(fx)))),
                      "ROI_at_quoted_price": float(fx.pnl_q.mean()),
                      "ROI_at_quoted_price_CI": list(cluster_boot(fx.pnl_q.to_numpy(), fx.d.to_numpy(), B=None)[2:])})
        ex[side] = e
    # descriptive baseline (not a model claim): bet EVERY under / every over at the open, open fair p in [0.15, 0.85]
    inb = (po_ >= 0.15) & (po_ <= 0.85)
    for side, win, qq, fair in [("all_under", yo == 0, o.under.to_numpy(), 1 - po_), ("all_over", yo == 1, o.over.to_numpy(), po_)]:
        pf, pq = fair + 0.01, qq
        pnl_f = np.where(win, (1 - pf) / pf, -1.0)[inb]
        pnl_q = np.where(win, (1 - pq) / pq, -1.0)[inb]
        ex[side] = {"n": int(inb.sum()), "ROI_fair_plus_1pp": float(pnl_f.mean()), "ROI_at_quoted_price": float(pnl_q.mean()),
                    "ROI_quoted_CI": list(cluster_boot(pnl_q, o.game_date.to_numpy()[inb], B=None)[2:])}
    out["executable_vs_open"] = ex
    out["open_main_rows"] = int(len(o))
    close.to_parquet(f"{OUT}/preds_priced_{stat}_close{'_E1' if COND else ''}.parquet", index=False)
    return out


if __name__ == "__main__":
    data = load()
    for stat in sys.argv[1:]:
        res = run_stat(stat, data)
        json.dump(res, open(f"{OUT}/metrics_{'E1_' if COND else ''}{stat}.json", "w"), indent=1, default=float)
        print(stat, "winner", res["winner"], "| prob-only:", res["probability_only"]["verdict"])
        if "priced" in res:
            print(stat, "tier2:", res["priced"]["tier2_close_main_line"]["verdict"])
