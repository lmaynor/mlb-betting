#!/usr/bin/env python3
"""V2_2: state-space ratings + margin-damped luck-stripped xPPP
(RUL-20261202-F Top-Tier #2), built on the V2_1 config-A HCA layer (uniform
h_0, neutral zero; conf delta and team EB were killed in V2_1 and are not
resurrected).

Sequential sub-ablations, each vs the previous surviving config:
  S1 state-space solver (dynamic prior weight + recency decay, ridge)
  S2 + Huber margin damping (knot 20)
  S3 + xPPP luck-stripping (alpha blend, s3 shrink)
  S4 + pace asymmetry (w_slow)
Hyperparameters are tuned per fold on the LAST fit-window season only
(seasons < fold season), by frozen-link ML LL (+ total density LL where the
total is the target). A killed sub-component drops out of the chain.

Ship bar (final vs V2_1-A): ML gain >= +0.0060, spread >= +0.0120, total
>= +0.0080 (each >= 3 SE); spread slope >= +0.35; total slope >= +0.35;
ML ECE < 0.022; ML slope in [0.85, 1.15]. Also reported vs V2_0.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).parent))
import common as C  # noqa: E402
import engine_b  # noqa: E402
import grade as G  # noqa: E402
import hca as H  # noqa: E402

FOLDS = [2025, 2026]
CACHE = C.OUT / "engineB"
CACHE.mkdir(exist_ok=True)
BASE_CFG = {"k_prior": 11.0, "half_life": 16.0, "lam": 50.0,
            "sd": None, "alpha": 0.0, "s3": 0.78, "w_slow": 0.5}

GAMES = None
PRIORS = None
LG = None


def cfg_key(cfg):
    return (f"k{cfg['k_prior']}_h{cfg['half_life']}_l{cfg['lam']}_"
            f"d{cfg['sd']}_a{cfg['alpha']}_s{cfg['s3']}_w{cfg['w_slow']}")


def run_pass(season, cfg):
    f = CACHE / f"{season}__{cfg_key(cfg)}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    sg = GAMES[GAMES.season == season]
    out = engine_b.walkforward_b(sg, PRIORS, LG, cfg)
    out[["game_id", "pred_margin_raw", "pred_total_raw", "gp_h", "gp_a"]].to_parquet(f, index=False)
    return out[["game_id", "pred_margin_raw", "pred_total_raw", "gp_h", "gp_a"]]


def season_frame(season, cfg):
    """Games frame for one season with the pass's raw preds merged on."""
    raw = run_pass(season, cfg)
    d = GAMES[GAMES.season == season].merge(raw, on="game_id", how="left")
    return d


def tuning_scores(season, cfg):
    """Tuning-season scores: ML LL with an in-window h_0 (converged-subset
    fit on the tuning season's own walk-forward residuals; identical
    procedure for every candidate) + total density LL at the frozen sigma."""
    d = season_frame(season, cfg)
    conv = d[(~d.neutral) & (np.minimum(d.gp_h, d.gp_a) >= H.GP_MIN)]
    h0 = float((conv.margin - conv.pred_margin_raw).mean())
    g = d[d.graded]
    p = C.wp(g.pred_margin_raw.values + h0 * (~g.neutral.values))
    ml_ll = float(C.ll_of(p, g.home_win.values).mean())
    tot_ll = float(-np.mean(stats.norm.logpdf(g.total.values - g.pred_total_raw.values,
                                              scale=C.SIG_T)))
    return {"ml_ll": ml_ll, "total_ll": tot_ll, "h0_tuning": h0}


def tune_fold(fold):
    tune_season = fold - 1
    log = {"tune_season": tune_season}
    # step 1: (k_prior, half_life) at lam=50, then lam
    best = None
    grid1 = {}
    for k in [8.0, 11.0, 14.0]:
        for hl in [12.0, 16.0, 20.0]:
            cfg = {**BASE_CFG, "k_prior": k, "half_life": hl}
            sc = tuning_scores(tune_season, cfg)
            grid1[f"k{k}_h{hl}"] = sc["ml_ll"]
            if best is None or sc["ml_ll"] < best[0]:
                best = (sc["ml_ll"], cfg)
    cfg = best[1]
    grid_lam = {}
    for lam in [0.0, 50.0, 200.0]:
        c2 = {**cfg, "lam": lam}
        sc = tuning_scores(tune_season, c2)
        grid_lam[str(lam)] = sc["ml_ll"]
        if sc["ml_ll"] < best[0]:
            best = (sc["ml_ll"], c2)
            cfg = c2
    log["step1"] = {"grid": grid1, "lam_grid": grid_lam, "cfg": dict(cfg)}
    print(f"fold {fold} step1 (state-space): {cfg} tune ML LL {best[0]:.4f}", flush=True)
    # step 2: damping slope
    base_sc = tuning_scores(tune_season, cfg)
    grid2 = {"off": base_sc["ml_ll"]}
    best2 = (base_sc["ml_ll"], cfg)
    for sd in [0.0, 0.25, 0.5]:
        c2 = {**cfg, "sd": sd}
        sc = tuning_scores(tune_season, c2)
        grid2[str(sd)] = sc["ml_ll"]
        if sc["ml_ll"] < best2[0]:
            best2 = (sc["ml_ll"], c2)
    cfg_damped = best2[1]
    log["step2"] = {"grid": grid2, "cfg": dict(cfg_damped)}
    print(f"fold {fold} step2 (damping): sd={cfg_damped['sd']} tune ML LL {best2[0]:.4f}", flush=True)
    # step 3: alpha at s3=0.78, then s3 (metric: mean of ML and total density LL)
    def sc3(c):
        s = tuning_scores(tune_season, c)
        return (s["ml_ll"] + s["total_ll"]) / 2.0, s
    base3, _ = sc3(cfg_damped)
    grid3 = {"alpha0": base3}
    best3 = (base3, cfg_damped)
    for a in [0.3, 0.5, 0.7]:
        c2 = {**cfg_damped, "alpha": a, "s3": 0.78}
        v, _ = sc3(c2)
        grid3[f"a{a}"] = v
        if v < best3[0]:
            best3 = (v, c2)
    cfg_x = best3[1]
    if cfg_x["alpha"] > 0:
        for s3 in [0.70, 0.85]:
            c2 = {**cfg_x, "s3": s3}
            v, _ = sc3(c2)
            grid3[f"s{s3}"] = v
            if v < best3[0]:
                best3 = (v, c2)
                cfg_x = c2
    log["step3"] = {"grid": grid3, "cfg": dict(cfg_x)}
    print(f"fold {fold} step3 (xPPP): alpha={cfg_x['alpha']} s3={cfg_x['s3']} tune score {best3[0]:.4f}", flush=True)
    # step 4: w_slow on total density LL
    base4 = tuning_scores(tune_season, cfg_x)["total_ll"]
    grid4 = {"0.5": base4}
    best4 = (base4, cfg_x)
    for w in [0.65, 0.8, 1.0]:
        c2 = {**cfg_x, "w_slow": w}
        v = tuning_scores(tune_season, c2)["total_ll"]
        grid4[str(w)] = v
        if v < best4[0]:
            best4 = (v, c2)
    cfg_w = best4[1]
    log["step4"] = {"grid": grid4, "cfg": dict(cfg_w)}
    print(f"fold {fold} step4 (pace): w_slow={cfg_w['w_slow']} tune total LL {best4[0]:.4f}", flush=True)
    return {"s1": log["step1"]["cfg"], "s2": cfg_damped, "s3": cfg_x, "s4": cfg_w,
            "log": log}


def config_preds(cfg_by_fold):
    """Fold predictions for one config: HCA (uniform h_0 protocol) refit on
    the config's own window-season residuals; fold preds = raw + h_0."""
    parts, h0s = [], {}
    for s in FOLDS:
        window = [x for x in range(2022, s)]
        cfg = cfg_by_fold[s]
        win_frames = [season_frame(x, cfg) for x in window]
        win = pd.concat(win_frames, ignore_index=True)
        h0 = H.fit_h0(win)["h0"]
        h0s[s] = h0
        d = season_frame(s, cfg)
        d["pred_margin"] = d.pred_margin_raw + h0 * (~d.neutral)
        d["pred_total"] = d.pred_total_raw
        parts.append(d)
    out = pd.concat(parts, ignore_index=True)
    return out, h0s


def sub_pass(cmp_res, targets):
    """Ruling sub-bar: >= +0.0010 paired LL at >= 2 SE on a target market,
    no significant harm (<= -0.0010 at z <= -2) on another target, and ML
    ECE degradation <= 0.0010."""
    clears = any(cmp_res[m]["gain"] >= 0.0010 and cmp_res[m]["z"] >= 2.0 for m in targets)
    harm = any(cmp_res[m]["gain"] <= -0.0010 and cmp_res[m]["z"] <= -2.0
               for m in targets)
    ece_deg = cmp_res["new"]["ml_ece"] - cmp_res["old"]["ml_ece"]
    return bool(clears and not harm and ece_deg <= 0.0010), {"clears": clears,
                                                             "harm": harm,
                                                             "ece_deg": ece_deg}


def main():
    global GAMES, PRIORS, LG
    games = C.load_games_x()
    espn_teams = pd.read_parquet(C.DATA / "team_game_logs.parquet",
                                 columns=["team_id", "team_name"], engine="pyarrow")
    PRIORS, _ = C.v1.build_crosswalk(espn_teams)
    LG = C.league_constants()
    games["graded"] = C.graded_mask(games, PRIORS)
    confs = C.conf_map(PRIORS)
    games = C.add_conf_games(games, confs)
    GAMES = games
    panels = C.build_panels()

    v21a = pd.read_parquet(C.OUT / "preds_v21a.parquet")
    v20 = pd.read_parquet(C.OUT / "preds_v20.parquet")
    v20 = v20[v20.season.isin(FOLDS)]

    tuned = {s: tune_fold(s) for s in FOLDS}
    res = {"tuning": {str(s): tuned[s]["log"] for s in FOLDS}}

    # chain: each step's config only advances if the previous step survived
    chain_cfgs = {"s1": {s: tuned[s]["s1"] for s in FOLDS}}
    preds_by_step, h0_by_step = {}, {}
    preds_by_step["s1"], h0_by_step["s1"] = config_preds(chain_cfgs["s1"])
    res["h0"] = {"s1": {str(s): h0_by_step["s1"][s] for s in FOLDS}}
    prev_name, prev_preds = "v21a", v21a
    verdicts = {}
    steps = [("s1", "state_space", ["ml", "spread"]),
             ("s2", "margin_damping", ["ml", "spread"]),
             ("s3", "xppp", ["ml", "spread", "total"]),
             ("s4", "pace_asymmetry", ["total"])]
    cur_cfgs = chain_cfgs["s1"]
    for name, label, targets in steps:
        if name != "s1":
            cand = {s: tuned[s][name] for s in FOLDS}
            # candidate config builds on the SURVIVING chain: start from the
            # surviving config and apply this step's tuned component values
            merged = {}
            for s in FOLDS:
                m = dict(cur_cfgs[s])
                if name == "s2":
                    m["sd"] = cand[s]["sd"]
                elif name == "s3":
                    m["alpha"] = cand[s]["alpha"]
                    m["s3"] = cand[s]["s3"]
                elif name == "s4":
                    m["w_slow"] = cand[s]["w_slow"]
                merged[s] = m
            preds_c, h0_c = config_preds(merged)
            res["h0"][name] = {str(s): h0_c[s] for s in FOLDS}
        else:
            merged = cur_cfgs
            preds_c = preds_by_step["s1"]
        cmp_res = G.compare_configs(preds_c, prev_preds, panels)
        ok, detail = sub_pass(cmp_res, targets)
        verdicts[name] = {"label": label, "survives": ok, **detail,
                          "ml_gain": cmp_res["ml"]["gain"], "ml_z": cmp_res["ml"]["z"],
                          "spread_gain": cmp_res["spread"]["gain"], "spread_z": cmp_res["spread"]["z"],
                          "total_gain": cmp_res["total"]["gain"], "total_z": cmp_res["total"]["z"]}
        print(f"{name} ({label}) vs {prev_name}: ML {cmp_res['ml']['gain']:+.4f} (z {cmp_res['ml']['z']:.2f}), "
              f"spread {cmp_res['spread']['gain']:+.4f} (z {cmp_res['spread']['z']:.2f}), "
              f"total {cmp_res['total']['gain']:+.4f} (z {cmp_res['total']['z']:.2f}) -> survives: {ok}", flush=True)
        res[f"cmp_{name}"] = cmp_res
        if ok:
            cur_cfgs = merged
            prev_name, prev_preds = name, preds_c
            preds_by_step[name] = preds_c
        else:
            preds_by_step[name] = None
            if name == "s1":
                print("state-space core killed; V2_2 chain stops.", flush=True)
                break
    res["verdicts"] = verdicts
    res["final_cfgs"] = {str(s): cur_cfgs[s] for s in FOLDS}
    res["final_step"] = prev_name

    final = prev_preds
    cols = ["game_id", "season", "date", "home_id", "away_id", "margin", "total",
            "home_win", "neutral", "season_type", "graded", "conf_game", "gp_h", "gp_a"]
    final[cols + ["pred_margin", "pred_total"]].to_parquet(
        C.OUT / "preds_v22_final.parquet", index=False)
    for name, p in preds_by_step.items():
        if p is not None:
            p[cols + ["pred_margin", "pred_total"]].to_parquet(
                C.OUT / f"preds_v22_{name}.parquet", index=False)

    if prev_name != "v21a":
        cmp_ship = G.compare_configs(final, v21a, panels)
        cmp_v20 = G.compare_configs(final, v20, panels)
        res["ship_vs_v21a"] = cmp_ship
        res["vs_v20"] = cmp_v20
        ship = {
            "ml_gain_bar": bool(cmp_ship["ml"]["gain"] >= 0.0060 and cmp_ship["ml"]["z"] >= 3.0),
            "spread_gain_bar": bool(cmp_ship["spread"]["gain"] >= 0.0120 and cmp_ship["spread"]["z"] >= 3.0),
            "total_gain_bar": bool(cmp_ship["total"]["gain"] >= 0.0080 and cmp_ship["total"]["z"] >= 3.0),
            "spread_slope_bar": bool(cmp_ship["new"]["spread_slope"] >= 0.35),
            "total_slope_bar": bool(cmp_ship["new"]["total_slope"] >= 0.35),
            "ml_ece_bar": bool(cmp_ship["new"]["ml_ece"] < 0.022),
            "ml_slope_bar": bool(0.85 <= cmp_ship["new"]["ml_slope"] <= 1.15),
        }
        ship["ship"] = bool(all(ship.values()))
        res["ship_bar"] = ship
        print("V2_2 ship bar vs V2_1-A:", ship, flush=True)
        print(f"final vs V2_0: ML {cmp_v20['ml']['gain']:+.4f}, spread {cmp_v20['spread']['gain']:+.4f}, "
              f"total {cmp_v20['total']['gain']:+.4f}", flush=True)
    (C.OUT / "v22.json").write_text(json.dumps(res, indent=1, default=float))
    print("wrote preds_v22_final.parquet + v22.json", flush=True)


if __name__ == "__main__":
    main()
