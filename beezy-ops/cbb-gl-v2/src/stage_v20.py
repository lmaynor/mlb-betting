#!/usr/bin/env python3
"""V2_0: pruned v1 (RUL-20261202-F section 4). Ratings scaffold + single HCA;
rest term, postseason indicator, M17 availability delta and the global
intercept are all dropped (intercept enforced at exactly zero).

Reproduction contract: with v1's own stage-1 selection (G0 grid {3,6,10} by
training margin RMSE, closed-form HCA on 2022-2024) and the v1 ablation's
per-config dispersion (train-resid std x sqrt((nu-2)/nu), nu=7), the pooled
2025+2026 graded-population ML LL must reproduce ~0.5339. The frozen-link LL
(t7 / 12.2544) is also reported: it is the link every later stage comparison
uses.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import common as C  # noqa: E402
import engine_a  # noqa: E402
import grade as G  # noqa: E402

TRAIN = [2022, 2023, 2024]
FOLDS = [2025, 2026]


def closed_form_hca(df):
    """v1 stage-1: HCA from walk-forward residuals on non-neutral games."""
    hn = (~df.neutral).astype(float).values
    resid = (df.margin - df.pred_margin_raw).values
    return float(hn @ resid / (hn @ hn))


def main():
    games = C.load_games_x()
    espn_teams = pd.read_parquet(C.DATA / "team_game_logs.parquet",
                                 columns=["team_id", "team_name"], engine="pyarrow")
    priors, xwalk = C.v1.build_crosswalk(espn_teams)
    lg = C.league_constants()
    games["graded"] = C.graded_mask(games, priors)

    # --- v1 stage-1 selection on TRAIN seasons (identical procedure)
    best = None
    passes = {}
    for G0 in [3.0, 6.0, 10.0]:
        gp = engine_a.walkforward_a(games[games.season.isin(TRAIN)], priors, G0, lg)
        hca = closed_form_hca(gp)
        resid = (gp.margin - gp.pred_margin_raw - hca * (~gp.neutral)).values
        sse = float(np.mean(resid ** 2))
        passes[G0] = (hca, np.sqrt(sse))
        print(f"G0={G0}: train HCA={hca:.4f} RMSE={np.sqrt(sse):.4f}")
        if best is None or sse < best[0]:
            best = (sse, G0, hca)
    _, G0, HCA = best
    print(f"selected G0={G0}, HCA={HCA:.4f} (v1 recorded G0=3.0, HCA=6.0859)")

    # --- full pass at the selected G0; also bank raw passes at every G0 for
    # the per-fold V2_1 selections.
    raw_bank = {}
    for g0 in [3.0, 6.0, 10.0]:
        full = engine_a.walkforward_a(games, priors, g0, lg)
        raw_bank[g0] = full[["game_id", "pred_margin_raw", "pred_total_raw",
                             "gp_h", "gp_a"]].copy()
        raw_bank[g0].to_parquet(C.OUT / f"scaffold_raw_g{int(g0)}.parquet", index=False)
    full = engine_a.walkforward_a(games, priors, G0, lg)
    full["pred_margin"] = full.pred_margin_raw + HCA * (~full.neutral)
    full["pred_total"] = full.pred_total_raw

    train = full[full.season.isin(TRAIN)]
    resid_std = float(np.std((train.margin - train.pred_margin).values, ddof=1))
    abl_scale = resid_std * np.sqrt((C.NU - 2) / C.NU)
    print(f"V2_0 train resid std={resid_std:.4f} (v1 ablation: {C.ABL_SIGMA_RESID:.4f}); "
          f"ablation t-scale={abl_scale:.4f} (expect ~{C.ABL_SCALE:.4f})")

    out = {"G0": G0, "hca": HCA, "train_resid_std": resid_std,
           "abl_scale": abl_scale, "folds": {}}
    pooled = full[full.season.isin(FOLDS) & full.graded]
    for tag, d in [("pooled", pooled)] + [(str(s), full[(full.season == s) & full.graded])
                                          for s in FOLDS]:
        p_abl = C.wp(d.pred_margin.values, scale=abl_scale)
        m = G.prob_metrics(d)
        out["folds"][tag] = {
            "n": int(len(d)),
            "ll_ablation_link": float(C.ll_of(p_abl, d.home_win.values).mean()),
            "ll_frozen_link": m["ll"], "ece_frozen": m["ece"],
            "slope_frozen": m["slope"], "bias_pp_frozen": m["bias_pp"]}
        print(f"{tag}: n={len(d)} LL(ablation link)={out['folds'][tag]['ll_ablation_link']:.4f} "
              f"LL(frozen)={m['ll']:.4f} ECE={m['ece']:.4f} slope={m['slope']:.3f} "
              f"bias={m['bias_pp']:+.2f}pp")
    rep = out["folds"]["pooled"]["ll_ablation_link"]
    print(f"REPRODUCTION CHECK: pooled LL(ablation link) = {rep:.4f} vs v1 recorded 0.5339 "
          f"(diff {rep - 0.5339:+.4f})")
    out["reproduction_diff"] = float(rep - 0.5339)
    out["diagnostics"] = G.diagnostics(pooled.assign(pred_margin=pooled.pred_margin))
    print("diagnostics:", json.dumps(out["diagnostics"], indent=1, default=float))

    full[["game_id", "season", "date", "home_id", "away_id", "margin", "total",
          "home_win", "neutral", "season_type", "graded", "gp_h", "gp_a",
          "pred_margin_raw", "pred_total_raw", "pred_margin", "pred_total"]].to_parquet(
        C.OUT / "preds_v20.parquet", index=False)
    (C.OUT / "v20.json").write_text(json.dumps(out, indent=1, default=float))
    print("wrote preds_v20.parquet + v20.json")


if __name__ == "__main__":
    main()
