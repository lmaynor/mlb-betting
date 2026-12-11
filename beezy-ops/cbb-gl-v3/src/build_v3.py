#!/usr/bin/env python3
"""MOD-CBB-GL-v3 build driver (RUL-20261202-H).

Stages:
  stage0  V3_0 (surviving v2 config) reproduced; graded at close
          (existing price_grade_v22 read, re-derived for shard reads)
          and AT OPEN (new paired control) + firing-rule population.
  tune1   Rank 1 (s3, w_ff) per fold on the last fit-window season.
  rank1   Rank 1 four-factor head graded paired vs V3_0, open + close.
Later stages append below as the stacking logic dictates.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BEEZY = Path.home() / "workspace/beezy"
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "outputs"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(BEEZY / "cbb-gl-v2" / "src"))
import common as C  # noqa: E402
import grade as G  # noqa: E402
import hca as H  # noqa: E402
import grade3 as G3  # noqa: E402
from predict_fast import batch_predict  # noqa: E402

FOLDS = [2025, 2026]
H0_FOLD = {2025: 2.8933561745820087, 2026: 2.9571722122470963}
S3_GRID = [0.75, 0.80, 0.85]
W_GRID = [0.0, 0.15, 0.25, 0.35, 0.45, 0.55]


def load_all():
    games = C.load_games_x()
    espn_teams = pd.read_parquet(C.DATA / "team_game_logs.parquet",
                                 columns=["team_id", "team_name"], engine="pyarrow")
    priors, _ = C.v1.build_crosswalk(espn_teams)
    games["graded"] = C.graded_mask(games, priors)
    confs = C.conf_map(priors)
    games = C.add_conf_games(games, confs)
    return games, priors


def spine_all(games):
    """Game-date spine predictions (ex-HCA) for seasons 2022-2026."""
    cache = OUT / "spine_all.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    g = games[games.season.isin([2022, 2023, 2024, 2025, 2026])].copy()
    p = batch_predict(g, g.date.values, g0=3.0, w_ff=0.0)
    g["pred_margin_raw"] = p.margin_spine.values
    g["pred_total_raw"] = p.total_spine.values
    g["gp_h"] = p.gp_h.values.astype(int)
    g["gp_a"] = p.gp_a.values.astype(int)
    g.to_parquet(cache, index=False)
    return g


def fit_h0_window(spine, window):
    win = spine[spine.season.isin(window)].copy()
    return H.fit_h0(win)


def fold_games(games):
    ref = pd.read_parquet(BEEZY / "cbb-gl-v2/outputs/preds_v21a.parquet")
    g = games[games.season.isin(FOLDS)].copy()
    assert set(g.game_id) == set(ref.game_id), "fold game set mismatch vs preds_v21a"
    return g.sort_values(["date", "game_id"]).reset_index(drop=True)


def add_hca(df, h0_by_season):
    h = df.season.map(h0_by_season).values
    return np.where(df.neutral.values.astype(bool), 0.0, h)


def config_preds(games, cutoffs, s3=0.80, w_ff=0.0, k_h=None, k_a=None):
    p = batch_predict(games, cutoffs, g0=3.0, k_h=k_h, k_a=k_a, s3=s3, w_ff=w_ff)
    out = games[["game_id", "season", "date", "home_id", "away_id", "margin", "total",
                 "home_win", "neutral", "conf_game"]].copy()
    out["pred_margin"] = p.margin_ex.values + add_hca(games, H0_FOLD)
    out["pred_total"] = p.total_ex.values
    out["gp_h"] = p.gp_h.values.astype(int)
    out["gp_a"] = p.gp_a.values.astype(int)
    return out, p


def open_cutoffs(opens, market, games):
    o = opens[(opens.market == market) & (opens.usable)]
    m = o.set_index("game_id")["t_open_et_date"]
    return games.game_id.map(m)


def grade_config(tag, games, panels, opens, s3=0.80, w_ff=0.0, kfun=None):
    """Full grade of one configuration: at-close reads + at-open reads +
    fires. kfun(games, cutoffs) -> (k_h, k_a) arrays or None."""
    res = {"tag": tag, "s3": s3, "w_ff": w_ff}
    kh = ka = None
    if kfun is not None:
        kh, ka = kfun(games, games.date.values)
    cp, _ = config_preds(games, games.date.values, s3=s3, w_ff=w_ff, k_h=kh, k_a=ka)
    cf = G3.close_frame(cp, panels)
    res["close"] = G3.market_reads(cf)
    cp.to_parquet(OUT / f"preds_{tag}_close.parquet", index=False)
    res["open"] = {}
    for market in ["moneyline", "spread", "total"]:
        cut = open_cutoffs(opens, market, games)
        sub = games[cut.notna()].copy()
        cvals = cut[cut.notna()].values
        kh2 = ka2 = None
        if kfun is not None:
            kh2, ka2 = kfun(sub, cvals)
        op_, _ = config_preds(sub, cvals, s3=s3, w_ff=w_ff, k_h=kh2, k_a=ka2)
        of = G3.open_frame(op_, opens, market, games)
        res["open"][market] = G3.open_reads(of)
        of.to_parquet(OUT / f"openframe_{tag}_{market}.parquet", index=False)
        if market == "moneyline":
            fr = G3.fires(of, panels)
            res["fires"] = G3.fire_reads(fr)
            fr.to_parquet(OUT / f"fires_{tag}.parquet", index=False)
    return res, cf


def stage0():
    games, priors = load_all()
    spine = spine_all(games)
    for s in FOLDS:
        h = fit_h0_window(spine, [x for x in range(2022, s)])
        print(f"fold {s}: recomputed h0 = {h['h0']:.4f} (v2 recorded {H0_FOLD[s]:.4f})")
    fg = fold_games(games)
    panels = C.build_panels()
    opens = G3.load_opens()
    # population counts
    pop = {}
    for market in ["moneyline", "spread", "total"]:
        o = opens[(opens.market == market)]
        ou = o[o.usable]
        joined = ou[ou.game_id.isin(fg.game_id)]
        pop[market] = {
            "fold_games": int(len(fg)),
            "games_with_open_rows": int(joined.game_id.nunique()),
            "games_usable_open": int(joined.game_id.nunique()),
            "per_fold_usable": {str(s): int(joined[joined.game_id.isin(
                fg[fg.season == s].game_id)].game_id.nunique()) for s in FOLDS},
            "books": {k: int(v) for k, v in joined.groupby("book").game_id.nunique().items()},
            "hrs_before_median": float(joined.hrs_before_tip.median()),
        }
    res, cf = grade_config("v30", fg, panels, opens, s3=0.80, w_ff=0.0)
    res["population"] = pop
    (OUT / "stage0_v30.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(pop, indent=1))
    print("V3_0 close ML:", res["close"]["ml"]["pooled"])
    print("V3_0 open ML:", res["open"]["moneyline"]["pooled"])
    print("V3_0 fires:", res["fires"])
    return res


def tune1():
    games, priors = load_all()
    spine = spine_all(games)
    out = {}
    for s in FOLDS:
        t = s - 1
        inner = fit_h0_window(spine, [x for x in range(2022, t)])
        gt = games[(games.season == t) & (games.graded)].copy()
        grid = {}
        for s3 in S3_GRID:
            p = batch_predict(gt, gt.date.values, g0=3.0, s3=s3, w_ff=0.0)
            hca = np.where(gt.neutral.values.astype(bool), 0.0, inner["h0"])
            for w in W_GRID:
                mu = (1 - w) * p.margin_spine.values + w * p.margin_ff.values + hca
                ll = float(C.ll_of(C.wp(mu), gt.home_win.values).mean())
                mu_t = (1 - w) * p.total_spine.values + w * p.total_ff.values
                llt = float(np.mean(0.5 * ((gt.total.values - mu_t) / C.SIG_T) ** 2
                                    + np.log(C.SIG_T)))
                grid[f"s3={s3},w={w}"] = {"ml_ll": ll, "total_nll": llt}
        best = min(grid.items(), key=lambda kv: kv[1]["ml_ll"])
        out[str(s)] = {"tuning_season": t, "inner_h0": inner["h0"], "grid": grid,
                       "best": best[0], "best_ml_ll": best[1]["ml_ll"]}
        print(f"fold {s}: tuning season {t}, inner h0 {inner['h0']:.3f}, best {best[0]} "
              f"ML LL {best[1]['ml_ll']:.4f} (w=0: {grid[f's3=0.8,w=0.0']['ml_ll']:.4f})")
    (OUT / "tune1.json").write_text(json.dumps(out, indent=1, default=float))
    return out


def pickem_read(preds_close, tag):
    """PICKEM (B1: |Torvik prior margin| <= 4.5) slope/ECE on the
    probability frame (graded games), the population the 0.756 baseline
    was measured on, plus pooled probability-frame ECE."""
    cg = pd.read_parquet(BEEZY / "gl-wave3/outputs/cbb_graded.parquet")
    cg = cg[cg.graded & cg.season.isin(FOLDS)][["game_id", "pred_margin_torvik"]]
    d = preds_close.set_index("game_id").join(cg.set_index("game_id"), how="inner")
    d["p"] = C.wp(d.pred_margin.values)
    y = d.home_win.values.astype(float)
    out = {"n_prob_frame": int(len(d)),
           "pooled_ece": float(G3.F.ece(y, d.p.values)),
           "pooled_slope": float(G3.F.calib_slope_bias(y, d.p.values)[0])}
    pk = d[d.pred_margin_torvik.abs() <= 4.5]
    out["pickem"] = {"n": int(len(pk)),
                     "slope": float(G3.F.calib_slope_bias(pk.home_win.values.astype(float),
                                                          G3.C.wp(pk.pred_margin.values))[0]),
                     "ece": float(G3.F.ece(pk.home_win.values.astype(float),
                                           G3.C.wp(pk.pred_margin.values)))}
    d3 = np.minimum(d.gp_h, d.gp_a)
    mid = d[(d3 >= 12) & (d3 <= 25)]
    out["mid_conf_prob"] = {"n": int(len(mid)),
                            "ece": float(G3.F.ece(mid.home_win.values.astype(float),
                                                  G3.C.wp(mid.pred_margin.values))),
                            "bias_pp": float((G3.C.wp(mid.pred_margin.values).mean()
                                              - mid.home_win.mean()) * 100)}
    return out


def rank1_params():
    tune = json.loads((OUT / "tune1.json").read_text())
    params = {}
    for s in FOLDS:
        b = tune[str(s)]["best"]  # "s3=0.8,w=0.35"
        params[s] = (float(b.split(",")[0].split("=")[1]),
                     float(b.split(",")[1].split("=")[1]))
    return params


def rank1_preds():
    games, priors = load_all()
    fg = fold_games(games)
    opens = G3.load_opens()
    params = rank1_params()
    print("rank1 params by fold:", params, flush=True)
    parts_close, parts_open = [], {m: [] for m in ["moneyline", "spread", "total"]}
    for s in FOLDS:
        s3, w = params[s]
        g = fg[fg.season == s]
        cp, _ = config_preds(g, g.date.values, s3=s3, w_ff=w)
        parts_close.append(cp)
        for market in parts_open:
            cut = open_cutoffs(opens, market, g)
            sub = g[cut.notna()].copy()
            op_, _ = config_preds(sub, cut[cut.notna()].values, s3=s3, w_ff=w)
            parts_open[market].append(op_)
        print(f"fold {s} preds done", flush=True)
    cp = pd.concat(parts_close, ignore_index=True)
    cp.to_parquet(OUT / "preds_rank1_close_src.parquet", index=False)
    for market in parts_open:
        op_ = pd.concat(parts_open[market], ignore_index=True)
        of = G3.open_frame(op_, opens, market, fg)
        of.to_parquet(OUT / f"openframe_rank1_{market}.parquet", index=False)
    print("rank1 preds saved", flush=True)


def rank1():
    games, priors = load_all()
    fg = fold_games(games)
    panels = C.build_panels()
    opens = G3.load_opens()
    params = rank1_params()
    cp = pd.read_parquet(OUT / "preds_rank1_close_src.parquet")
    cf = G3.close_frame(cp, panels)
    res = {"params_by_fold": {str(s): params[s] for s in FOLDS},
           "close": G3.market_reads(cf)}
    cp.to_parquet(OUT / "preds_rank1_close.parquet", index=False)
    # paired vs V3_0 at close
    v30 = pd.read_parquet(OUT / "preds_v30_close.parquet")
    vcf = G3.close_frame(v30, panels)
    res["paired_close_vs_v30"] = {}
    for name, ycol, pn, po in [("ml", "home_win", "p_model_ml", "p_model_ml"),
                               ("spread", "y_sp", "p_model_sp", "p_model_sp"),
                               ("total", "y_to", "p_model_to", "p_model_to")]:
        ccol = {"ml": "p_cons_ml", "spread": "p_cons_sp", "total": "p_cons_to"}[name]
        r, d = G3.paired_configs(cf, vcf, ycol, pn, po, [ccol])
        res["paired_close_vs_v30"][name] = r
        for s in FOLDS:
            ds = d[d.season == s] if "season" in d else None
        # per-fold paired
        res["paired_close_vs_v30"][name + "_by_fold"] = {}
        mrg = cf[["game_id", pn]].merge(vcf[["game_id", po]], on="game_id", suffixes=("_n", "_o"))
        base = cf.set_index("game_id")
        mrg["y"] = base[ycol][mrg.game_id.values].values
        mrg["season"] = base.season[mrg.game_id.values].values
        mrg["ccol"] = base[ccol][mrg.game_id.values].values
        for s in FOLDS:
            ds = mrg[(mrg.season == s)].dropna(subset=["y", "ccol"])
            diff = C.ll_of(ds[f"{po}_o"], ds.y) - C.ll_of(ds[f"{pn}_n"], ds.y)
            mean, se, lo, hi = C.paired(np.asarray(diff), ds.game_id.values)
            res["paired_close_vs_v30"][name + "_by_fold"][str(s)] = {
                "n": int(len(ds)), "gain": mean, "se": se, "z": float(mean / se) if se > 0 else np.nan}
    res["open"] = {}
    res["paired_open_vs_v30"] = {}
    for market in ["moneyline", "spread", "total"]:
        of = pd.read_parquet(OUT / f"openframe_rank1_{market}.parquet")
        res["open"][market] = G3.open_reads(of)
        vof = pd.read_parquet(OUT / f"openframe_v30_{market}.parquet")
        r, d = G3.paired_configs(of, vof, "y", "p_model", "p_model", ["p_open"])
        res["paired_open_vs_v30"][market] = r
        res["paired_open_vs_v30"][market + "_by_fold"] = {}
        mrg = of[["game_id", "p_model"]].merge(vof[["game_id", "p_model"]], on="game_id",
                                               suffixes=("_n", "_o"))
        base = of.set_index("game_id")
        mrg["y"] = base.y[mrg.game_id.values].values
        mrg["season"] = base.season[mrg.game_id.values].values
        for s in FOLDS:
            ds = mrg[mrg.season == s].dropna(subset=["y"])
            diff = C.ll_of(ds.p_model_o, ds.y) - C.ll_of(ds.p_model_n, ds.y)
            mean, se, lo, hi = C.paired(np.asarray(diff), ds.game_id.values)
            res["paired_open_vs_v30"][market + "_by_fold"][str(s)] = {
                "n": int(len(ds)), "gain": mean, "se": se, "z": float(mean / se) if se > 0 else np.nan}
        if market == "moneyline":
            fr = G3.fires(of, panels)
            res["fires"] = G3.fire_reads(fr)
            fr.to_parquet(OUT / "fires_rank1.parquet", index=False)
    res["pickem_v30"] = pickem_read(v30, "v30")
    res["pickem_rank1"] = pickem_read(cp, "rank1")
    (OUT / "rank1.json").write_text(json.dumps(res, indent=1, default=float))
    print("rank1 close paired:", {k: (round(v["gain"], 4), round(v["z"], 2))
                                  for k, v in res["paired_close_vs_v30"].items() if isinstance(v, dict) and "gain" in v})
    print("rank1 open paired:", {k: (round(v["gain"], 4), round(v["z"], 2))
                                 for k, v in res["paired_open_vs_v30"].items() if isinstance(v, dict) and "gain" in v})
    print("pickem v30:", res["pickem_v30"]["pickem"], " rank1:", res["pickem_rank1"]["pickem"])
    return res


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stage0"
    if cmd == "stage0":
        stage0()
    elif cmd == "tune1":
        tune1()
    elif cmd == "rank1preds":
        rank1_preds()
    elif cmd == "rank1":
        rank1()
