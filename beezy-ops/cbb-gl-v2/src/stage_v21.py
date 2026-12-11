#!/usr/bin/env python3
"""V2_1: neutral-site zeroing + true base & shrunk team HCA (RUL-20261202-F
Top-Tier #1), on the engine-A scaffold.

Sequential ablations, each vs the previous config, hyperparameters fit
strictly on seasons < fold season:
  A  uniform h_0 (converged-subset fit), HCA = 0.0 exactly on neutral courts
  B  A + h_conf_delta (conference vs non-conference true-home delta)
  C  (surviving predecessor) + empirical-Bayes shrunk team venue HCA

Ship bar (A vs V2_0): paired ML LL gain >= +0.0050 (>= 3 SE), paired spread
LL gain >= +0.0100 (>= 3 SE), |spread bias| <= 2.0pp, neutral-site mean
residual within +/-0.50 pts, monthly home-residual span <= 4.8 pts (graded
holdout convention; V2_0 measures 1.63 there — see BUILD-REPORT note on the
ruling's 8.0 figure, which traces to training-window residuals).
Sub-bars (B, C): >= +0.0010 paired ML or spread LL at >= 2 SE over the
predecessor, without increasing priced-population ML ECE.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import common as C  # noqa: E402
import grade as G  # noqa: E402
import hca as H  # noqa: E402

FOLDS = [2025, 2026]
GP_GRID = [3.0, 6.0, 10.0]


def select_g0(games, window):
    """v1 stage-1 procedure restricted to the window: per G0, closed-form
    HCA on window residuals, pick min margin RMSE."""
    best = None
    for g0 in GP_GRID:
        raw = pd.read_parquet(C.OUT / f"scaffold_raw_g{int(g0)}.parquet")
        d = games.merge(raw, on="game_id", how="left")
        w = d[d.season.isin(window)]
        hn = (~w.neutral).astype(float).values
        resid = (w.margin - w.pred_margin_raw).values
        h = float(hn @ resid / (hn @ hn))
        rmse = float(np.sqrt(np.mean((resid - h * hn) ** 2)))
        if best is None or rmse < best[0]:
            best = (rmse, g0)
    return best[1]


def fold_frame(games, season, g0):
    raw = pd.read_parquet(C.OUT / f"scaffold_raw_g{int(g0)}.parquet")
    d = games.merge(raw, on="game_id", how="left")
    return d[d.season == season].copy(), d


def main():
    games = C.load_games_x()
    espn_teams = pd.read_parquet(C.DATA / "team_game_logs.parquet",
                                 columns=["team_id", "team_name"], engine="pyarrow")
    priors, _ = C.v1.build_crosswalk(espn_teams)
    games["graded"] = C.graded_mask(games, priors)
    confs = C.conf_map(priors)
    games = C.add_conf_games(games, confs)
    panels = C.build_panels()

    v20 = pd.read_parquet(C.OUT / "preds_v20.parquet")
    old = v20[v20.season.isin(FOLDS)].copy()
    old["pred_margin"] = old.pred_margin  # v2_0 final
    old["pred_total"] = old.pred_total

    fits, preds = {}, {}
    for s in FOLDS:
        window = [x for x in range(2022, s)]
        g0 = select_g0(games, window)
        fold, allw = fold_frame(games, s, g0)
        win = allw[allw.season.isin(window)]
        h0 = H.fit_h0(win)
        cd = H.fit_conf_delta(win, h0["h0"])
        print(f"fold {s}: window {window}, G0={g0}, h0={h0['h0']:.3f} "
              f"(all-games closed form {h0['h0_allgames_closedform']:.3f}, "
              f"n_conv={h0['n_conv']}), conf_delta={cd['conf_delta']:+.3f}")
        fits[s] = {"window": window, "g0": g0, **h0, **cd}
        preds[s] = fold

    def build(conf_on, team_on, k_by_fold=None, devs_by_fold=None):
        parts = []
        for s in FOLDS:
            f = preds[s].copy()
            cd = fits[s]["conf_delta"] if conf_on else 0.0
            devs = devs_by_fold[s] if team_on else None
            k = k_by_fold[s] if team_on else None
            f["pred_margin"] = f.pred_margin_raw + H.apply_hca(f, fits[s]["h0"], cd, devs, k)
            f["pred_total"] = f.pred_total_raw
            parts.append(f)
        return pd.concat(parts, ignore_index=True)

    cfgA = build(False, False)
    cfgB = build(True, False)

    res = {"fits": {str(s): fits[s] for s in FOLDS}}
    cmpA = G.compare_configs(cfgA, old, panels)
    res["A_vs_V20"] = cmpA
    print(f"A vs V2_0: ML gain {cmpA['ml']['gain']:+.4f} (SE {cmpA['ml']['se']:.4f}, "
          f"z {cmpA['ml']['z']:.2f}); spread gain {cmpA['spread']['gain']:+.4f} "
          f"(SE {cmpA['spread']['se']:.4f}, z {cmpA['spread']['z']:.2f}); "
          f"A spread bias {cmpA['new']['spread_bias_pp']:+.2f}pp")
    diagA = G.diagnostics(cfgA[cfgA.graded])
    res["A_diagnostics"] = diagA
    print("A diagnostics:", json.dumps(diagA, default=float))

    cmpB = G.compare_configs(cfgB, cfgA, panels)
    res["B_vs_A"] = cmpB
    print(f"B vs A: ML gain {cmpB['ml']['gain']:+.4f} (z {cmpB['ml']['z']:.2f}); "
          f"spread gain {cmpB['spread']['gain']:+.4f} (z {cmpB['spread']['z']:.2f}); "
          f"ECE {cmpB['old']['ml_ece']:.4f} -> {cmpB['new']['ml_ece']:.4f}")

    def sub_pass(cmp_res):
        ml_ok = cmp_res["ml"]["gain"] >= 0.0010 and cmp_res["ml"]["z"] >= 2.0
        sp_ok = cmp_res["spread"]["gain"] >= 0.0010 and cmp_res["spread"]["z"] >= 2.0
        ece_ok = cmp_res["new"]["ml_ece"] <= cmp_res["old"]["ml_ece"] + 1e-12
        return bool((ml_ok or sp_ok) and ece_ok)

    conf_survives = sub_pass(cmpB)
    res["conf_survives"] = conf_survives
    print(f"h_conf_delta survives: {conf_survives}")

    # --- C: team venue HCA on top of the surviving predecessor
    base_conf_on = conf_survives
    devs_by_fold, k_by_fold, tune = {}, {}, {}
    for s in FOLDS:
        window = [x for x in range(2022, s)]
        _, allw = fold_frame(games, s, fits[s]["g0"])
        win = allw[allw.season.isin(window)]
        cd = fits[s]["conf_delta"] if base_conf_on else 0.0
        devs_by_fold[s] = H._team_devs(win, fits[s]["h0"], cd)
        tk = H.tune_k_hca(win, window, window[-1], conf_delta_on=base_conf_on)
        k_by_fold[s] = tk["k"]
        tune[s] = tk
        print(f"fold {s}: tuned k_hca={tk['k']} val LLs={tk['val_ll_by_k']}")
    res["k_hca"] = {str(s): k_by_fold[s] for s in FOLDS}
    res["k_tuning"] = {str(s): tune[s] for s in FOLDS}

    pred_base = cfgB if base_conf_on else cfgA
    cfgC = build(base_conf_on, True, k_by_fold, devs_by_fold)
    cmpC = G.compare_configs(cfgC, pred_base, panels)
    res["C_vs_base"] = cmpC
    print(f"C vs base: ML gain {cmpC['ml']['gain']:+.4f} (z {cmpC['ml']['z']:.2f}); "
          f"spread gain {cmpC['spread']['gain']:+.4f} (z {cmpC['spread']['z']:.2f}); "
          f"ECE {cmpC['old']['ml_ece']:.4f} -> {cmpC['new']['ml_ece']:.4f}")
    team_survives = sub_pass(cmpC)
    res["team_survives"] = team_survives
    print(f"h_team survives: {team_survives}")

    final = cfgC if team_survives else pred_base
    res["final_config"] = ("A+conf+team" if (conf_survives and team_survives) else
                           "A+team" if team_survives else
                           "A+conf" if conf_survives else "A")
    diagF = G.diagnostics(final[final.graded])
    res["final_diagnostics"] = diagF
    print("final config:", res["final_config"], "diagnostics:",
          json.dumps(diagF, default=float))

    # ship bar for A (base + neutral) vs V2_0
    ship = {
        "ml_gain_bar": bool(cmpA["ml"]["gain"] >= 0.0050 and cmpA["ml"]["z"] >= 3.0),
        "spread_gain_bar": bool(cmpA["spread"]["gain"] >= 0.0100 and cmpA["spread"]["z"] >= 3.0),
        "spread_bias_bar": bool(abs(cmpA["new"]["spread_bias_pp"]) <= 2.0),
        "neutral_resid_bar": bool(abs(diagA["neutral_resid_mean"]) <= 0.50),
        "monthly_span_bar": bool(diagA["monthly_span"] <= 4.8),
    }
    ship["ship"] = bool(all(ship.values()))
    res["ship_bar_A"] = ship
    print("V2_1 ship bar (A vs V2_0):", ship)

    cols = ["game_id", "season", "date", "home_id", "away_id", "margin", "total",
            "home_win", "neutral", "season_type", "graded", "conf_game", "gp_h", "gp_a"]
    for tag, cfg in [("v21a", cfgA), ("v21b", cfgB), ("v21c", cfgC), ("v21_final", final)]:
        cfg[cols + ["pred_margin", "pred_total"]].to_parquet(
            C.OUT / f"preds_{tag}.parquet", index=False)
    (C.OUT / "v21.json").write_text(json.dumps(res, indent=1, default=float))
    print("wrote preds_v21{a,b,c,final}.parquet + v21.json")


if __name__ == "__main__":
    main()
