"""NBA-05 historical analysis: forms A (production) and B (decay-blend challenger) on the
walk-forward BettingPros panel, PRD-04 Tier-1 gate (sharp check stripped: the panel carries
no sharp book). Outputs work_hist/hist_results.json, scored_hist.parquet, and the pooled
decay fit for the forward Form B (work_fwd/decay_fit.json)."""
import os, sys, json, math
sys.path.insert(0, "/home/hatch/workspace/beezy/nba05-work")
import numpy as np
import pandas as pd
from common import (fit_blend_w, ece, ll, paired_dll, roi_stats, gate, blend_vec)
from ev import daily_projections as DP
from mlb_core.odds.utils import american_to_decimal
from nhl.props import market as M

B = "/home/hatch/workspace/beezy/nba05-work"
W = f"{B}/work_hist"
F = pd.read_parquet(f"{W}/priced_raw.parquet")
print("priced_raw cols:", list(F.columns), flush=True)
print("rows:", len(F), "| seasons:", sorted(F.season.unique()), flush=True)

g = F[(F["p_ship_noabs"].notna()) & (F["p_over_cons"].notna())].copy()
g = g[g.season.between(2021, 2025)]                     # 2026 rows belong to the forward window; never fitted on
g["date"] = pd.to_datetime(g["date"])
g["date_str"] = g["date"].dt.strftime("%Y-%m-%d")
g["p_model"] = g["p_ship_noabs"].astype(float)
g["p_mkt"] = g["p_over_cons"].astype(float)
g["y"] = g["over"].astype(float)
g["dec_best_o"] = [american_to_decimal(x) for x in g["best_over_odds"]]
g["dec_best_u"] = [american_to_decimal(x) for x in g["best_under_odds"]]
g["dec_med_o"] = [american_to_decimal(x) for x in g["med_o_am"]]
g["dec_med_u"] = [american_to_decimal(x) for x in g["med_u_am"]]
g["best_over"] = [("bp", d, int(a)) for d, a in zip(g.dec_best_o, g.best_over_odds)]
g["best_under"] = [("bp", d, int(a)) for d, a in zip(g.dec_best_u, g.best_under_odds)]
g["player"] = g["name"] if "name" in g.columns else g["player_id"].astype(str)
g["game_key"] = g["event_id"].astype(str)
g["commence"] = None
g["mins_to_start"] = None
g["p_sharp_ref_over"] = None
if "n_books" not in g.columns:
    raise SystemExit("n_books column missing from consensus frame")

def vec_edge_score(df):
    pm, pk = df.p_model.to_numpy(), df.p_mkt.to_numpy()
    nb = df.n_books.to_numpy(dtype=float)
    side_over = pm >= pk
    pms = np.where(side_over, pm, 1 - pm); pks = np.where(side_over, pk, 1 - pk)
    dec_side = np.where(side_over, df.dec_best_o.to_numpy(), df.dec_best_u.to_numpy())
    model_edge = pms - pks
    market_ev = pks * dec_side - 1.0
    capped = (model_edge > 0.15) | (market_ev > 0.15)
    conf = (model_edge > 0) & (market_ev > 0) & (~capped) & (nb >= 3)
    edge_in = np.where(capped | ((model_edge <= 0) & (market_ev <= 0)), 0.0,
                       np.where(conf, np.minimum(model_edge, market_ev),
                                0.5 * np.maximum(model_edge, market_ev)))
    e_pct = edge_in * 100.0
    ee = np.minimum(e_pct * 4.0, 60.0)
    cons_raw = 20.0 * np.clip((nb - 3) / 9.0, 0, 1)
    hit_raw = 20.0 * np.clip((pms - 0.15) / 0.35, 0, 1)
    scale = np.minimum(e_pct / 2.0, 1.0)
    score = np.where(edge_in > 0, np.round(np.clip(ee + (cons_raw + hit_raw) * scale, 0, 100)), 0.0)
    return side_over, model_edge, market_ev, score

g["side_over"], g["model_edge"], g["market_ev"], g["score_vec"] = vec_edge_score(g)
am_side = np.where(g.side_over, g.best_over_odds.to_numpy(dtype=float), g.best_under_odds.to_numpy(dtype=float))
g["am_side"] = am_side
screen = ((g.n_books >= 4) & (g.market_ev >= 0.029) & (g.market_ev <= 0.101)
          & (g.model_edge >= 0.0145) & (g.am_side <= 501) & (g.score_vec >= 39.5))
print("screen survivors:", int(screen.sum()), "of", len(g), flush=True)

STATS = ["points", "rebounds", "threes"]
SCORED = [2022, 2023, 2024, 2025]
results = {"fits": {}, "pooled_decay_fit_2026_10_16": {}}

blendB = np.full(len(g), np.nan)
g = g.reset_index(drop=True)
for stat in STATS:
    gs = g[g.stat == stat]
    results["fits"][stat] = {}
    for S in SCORED:
        tr = gs[gs.season < S]
        te_mask = (g.stat == stat) & (g.season == S)
        _fit = M.blend_regression(tr["y"].to_numpy(), tr["p_mkt"].to_numpy(), tr["p_model"].to_numpy(), tr["date_str"].to_numpy())
        a, b, c, se, t = _fit["a"], _fit["b"], _fit["c"], _fit["se_c"], _fit["t_c"]
        anchor = pd.Timestamp(year=S, month=10, day=1)
        age = (anchor - tr["date"]).dt.days.to_numpy(dtype=float)
        w = 0.5 ** (age / 180.0)
        ad, bd, cd = fit_blend_w(tr["y"].to_numpy(), tr["p_mkt"].to_numpy(), tr["p_model"].to_numpy(), w)
        results["fits"][stat][str(S)] = {"plain": {"a": a, "b": b, "c": c, "se_c": se, "t_c": t, "n_train": int(len(tr))},
                                         "decay": {"a": ad, "b": bd, "c": cd}}
        idx = g.index[te_mask]
        blendB[idx] = blend_vec(g.loc[idx, "p_model"].to_numpy(), g.loc[idx, "p_mkt"].to_numpy(),
                                ad, bd, cd, clamp=True)
    tr = gs[gs.season <= 2025]
    age = (pd.Timestamp("2026-10-16") - tr["date"]).dt.days.to_numpy(dtype=float)
    w = 0.5 ** (age / 180.0)
    ad, bd, cd = fit_blend_w(tr["y"].to_numpy(), tr["p_mkt"].to_numpy(), tr["p_model"].to_numpy(), w)
    _fit = M.blend_regression(tr["y"].to_numpy(), tr["p_mkt"].to_numpy(), tr["p_model"].to_numpy(), tr["date_str"].to_numpy())
    a, b, c, se, t = _fit["a"], _fit["b"], _fit["c"], _fit["se_c"], _fit["t_c"]
    results["pooled_decay_fit_2026_10_16"][stat] = {"a": ad, "b": bd, "c": cd}
    results["fits"][stat]["pooled_plain_all"] = {"a": a, "b": b, "c": c, "se_c": se, "t_c": t, "n": int(len(tr))}
    print(stat, "fits done", flush=True)
g["p_blend_B"] = blendB
g["p_blend_A"] = np.nan
for stat in STATS:
    m = g.stat == stat
    c_live = DP.blend_c("nba", stat)
    results.setdefault("live_blend_c", {})[stat] = c_live
    g.loc[m, "p_blend_A"] = blend_vec(g.loc[m, "p_model"].to_numpy(), g.loc[m, "p_mkt"].to_numpy(),
                                      0.0, 1.0, c_live, clamp=False)

cols = ["player", "stat", "line", "n_books", "p_model", "p_mkt", "best_over", "best_under",
        "game_key", "commence", "mins_to_start", "p_sharp_ref_over"]
for form, col in (("A", "p_blend_A"), ("B", "p_blend_B")):
    sel = pd.Series(False, index=g.index)
    surv = g[screen & (g.season >= 2022) & g[col].notna()]
    if len(surv):
        passed, _reasons = gate(surv[cols], surv[col].to_numpy(), "strip")
        sel.loc[surv.index] = passed
    g[f"sel_{form}"] = sel
    print("form", form, "selections:", int(sel.sum()), flush=True)

def metrics(df, blend_col, sel_col):
    d = df[df.season >= 2022]
    out = {"n_priced": int(len(d))}
    out["ll_blend"] = ll(d["y"], d[blend_col]); out["ll_mkt"] = ll(d["y"], d["p_mkt"])
    m_, se_ = paired_dll(d["y"], d[blend_col], d["p_mkt"], d["date_str"])
    out["dll_blend_minus_mkt"] = m_; out["dll_se"] = se_
    out["ece_blend"] = ece(d["y"], d[blend_col]); out["ece_mkt"] = ece(d["y"], d["p_mkt"])
    s = d[d[sel_col]]
    out["n_selected"] = int(len(s)); out["sel_rate"] = float(len(s) / max(len(d), 1))
    win = (s["y"].to_numpy() == 1.0) == s["side_over"].to_numpy()
    dec_b = np.where(s.side_over, s.dec_best_o, s.dec_best_u).astype(float)
    dec_m = np.where(s.side_over, s.dec_med_o, s.dec_med_u).astype(float)
    out["roi_best"] = roi_stats(np.where(win, dec_b - 1, -1.0), s["date_str"])
    out["roi_median"] = roi_stats(np.where(win, dec_m - 1, -1.0), s["date_str"])
    per = {}
    for S in SCORED:
        ss = s[s.season == S]
        if len(ss):
            w_ = (ss["y"].to_numpy() == 1.0) == ss["side_over"].to_numpy()
            db = np.where(ss.side_over, ss.dec_best_o, ss.dec_best_u).astype(float)
            dm = np.where(ss.side_over, ss.dec_med_o, ss.dec_med_u).astype(float)
            per[str(S)] = {"n": int(len(ss)),
                           "roi_best": roi_stats(np.where(w_, db - 1, -1.0), ss["date_str"], 300),
                           "roi_median": roi_stats(np.where(w_, dm - 1, -1.0), ss["date_str"], 300)}
    out["per_season"] = per
    return out

for stat in STATS:
    gs = g[g.stat == stat]
    results.setdefault("markets", {})[stat] = {f: metrics(gs, f"p_blend_{f}", f"sel_{f}") for f in ("A", "B")}
results["pooled"] = {f: metrics(g, f"p_blend_{f}", f"sel_{f}") for f in ("A", "B")}
json.dump(results, open(f"{W}/hist_results.json", "w"), indent=1, default=float)
json.dump(results["pooled_decay_fit_2026_10_16"], open(f"{B}/work_fwd/decay_fit.json", "w"), indent=1)
g_save = g.drop(columns=["best_over", "best_under"]).copy()
g_save["best_over"] = [str(x) for x in g["best_over"]]
g_save["best_under"] = [str(x) for x in g["best_under"]]
g_save.to_parquet(f"{W}/scored_hist.parquet", index=False)
print("HIST DONE", flush=True)
for stat in STATS:
    for f in ("A", "B"):
        mm = results["markets"][stat][f]
        print(stat, f, "n_priced", mm["n_priced"], "n_sel", mm["n_selected"],
              "ll", round(mm["ll_blend"], 4), "vs", round(mm["ll_mkt"], 4),
              "roi_best", mm["roi_best"], "roi_med", mm["roi_median"], flush=True)
