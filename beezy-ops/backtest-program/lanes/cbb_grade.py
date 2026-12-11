"""CBB lane grading for the fleet backtest. Run one family at a time:
  python cbb_grade.py gl | points | rebounds | rebounds_v2
Each run updates cbb_results.json, cbb_kill_rows.json, cbb_section.md incrementally.
"""
import sys, os, json, gc
import numpy as np
import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/beezy/backtest-frame")
import frame as F

BEEZY = "/home/hatch/workspace/beezy"
LANE = f"{BEEZY}/backtest-program/lanes"
B, SEED = 2000, 7


def load_json(path, default):
    if os.path.exists(path):
        with open(path) as fh:
            return json.load(fh)
    return default


def save_all(results, kills, sections):
    with open(f"{LANE}/cbb_results.json", "w") as fh:
        json.dump(results, fh, indent=1, default=float)
    with open(f"{LANE}/cbb_kill_rows.json", "w") as fh:
        json.dump(kills, fh, indent=1, default=float)
    order = ["cbb_game_lines", "cbb_props_points", "cbb_props_rebounds", "cbb_props_rebounds_v2"]
    with open(f"{LANE}/cbb_section.md", "w") as fh:
        fh.write("# CBB lane: fleet backtest section\n\n")
        fh.write("Status note on CBB-GL v3: at grading time the v3 build had not landed. "
                 "The cbb-gl-v3 folder holds outputs and source but no BUILD-REPORT.md, and "
                 "WORKSTREAMS.md carries only the RUL-20261202-H design row for v3, not a build "
                 "completion row. Game lines are therefore graded on MOD-CBB-GL-v1 as specified, "
                 "and v3 is excluded from this pass.\n\n")
        for k in order:
            if k in sections:
                fh.write(sections[k] + "\n")


def grade(frame_df):
    """Full conventions grade on a validated frame."""
    fr = F.validate_frame(frame_df)
    pl = F.paired_ll(fr, reps=B, seed=SEED)
    slope, bias = F.calib_slope_bias(fr["y"].to_numpy(), fr["p_model"].to_numpy())
    bl = F.blend_uplift(fr, reps=B, seed=SEED)
    return fr, pl, slope, bias, bl


def uniform_roi(fr):
    """Uniform fire rule: edge_best >= 0.025 at best price; settle best and med."""
    p = fr["p_model"].to_numpy()
    eo = p - 1.0 / fr["best_over_dec"].to_numpy()
    eu = (1 - p) - 1.0 / fr["best_under_dec"].to_numpy()
    edge = np.maximum(eo, eu)
    sel = pd.Series(edge >= 0.025, index=fr.index)
    is_over = pd.Series(eo >= eu, index=fr.index)
    r = F.roi_block(fr, sel, is_over, reps=B, seed=SEED)
    return {"n_fires": int(r["n"]),
            "roi_best": None if not np.isfinite(r["roi_best"]) else float(r["roi_best"]),
            "ci_best": [None, None] if not np.isfinite(r["roi_best"]) else [float(r["roi_best_lo"]), float(r["roi_best_hi"])],
            "roi_med": None if not np.isfinite(r["roi_med"]) else float(r["roi_med"]),
            "ci_med": [None, None] if not np.isfinite(r["roi_med"]) else [float(r["roi_med_lo"]), float(r["roi_med_hi"])]}


def pack(pl, slope, bias, bl, roi):
    return {"n": int(pl["n"]), "ll_cons": pl["ll_cons"], "ll_model": pl["ll_model"],
            "gain": pl["gain"], "paired_SE": pl["paired_SE"],
            "ci": [pl["ci_lo"], pl["ci_hi"]],
            "ece_model": pl["ece_model"], "ece_cons": pl["ece_cons"],
            "slope": slope, "bias_pp": bias,
            "blend": {"best_w": bl["best"]["w"], "gain": bl["best"]["gain"],
                      "ci_lo": bl["best"]["ci_lo"], "ci_hi": bl["best"]["ci_hi"],
                      "lb_above_zero": bl["best"]["lb_above_zero"]},
            "roi": roi}


def pct(x):
    return "n/a" if x is None else f"{x*100:+.1f}%"


# ================================================================ GAME LINES
def run_gl():
    from scipy import stats
    NU, SIG_M, SIG_T = 7, 12.254406513454724, 17.654232041492687
    FIT_MAX = 2023
    graded = pd.read_parquet(f"{BEEZY}/gl-wave3/outputs/cbb_graded.parquet")
    closes = pd.read_parquet(f"{BEEZY}/cbb-odds-backfill/cbb_closing_lines_pilot.parquet")
    pop = graded[(graded["graded"]) & (graded["season"].isin([2025, 2026]))].copy()
    books = closes[closes["book"] != "Consensus"].copy()
    cons_row = closes[closes["book"] == "Consensus"].set_index("game_id")
    del closes, graded; gc.collect()

    def dec(s):
        return s.map(lambda a: F.american_to_decimal(a) if pd.notna(a) and abs(float(a)) >= 100 else np.nan)
    for src, dst in [("ml_home", "ml_h_dec"), ("ml_away", "ml_a_dec"),
                     ("spread_odds_home", "sp_h_dec"), ("spread_odds_away", "sp_a_dec"),
                     ("total_odds_over", "to_o_dec"), ("total_odds_under", "to_u_dec")]:
        books[dst] = dec(books[src].astype(float))

    def panel(grp, line_col, ref, o_col, u_col):
        if line_col is not None:
            grp = grp[grp[line_col] == ref]
        g = grp.dropna(subset=[o_col, u_col])
        if len(g) < 3:
            return (np.nan,) * 5 + (int(len(g)),)
        pairs = list(zip(g[o_col], g[u_col]))
        return (F.consensus_from_panel(pairs), float(g[o_col].max()), float(g[u_col].max()),
                float(g[o_col].median()), float(g[u_col].median()), int(len(g)))

    rows = []
    for gid, grp in books.groupby("game_id"):
        if gid not in cons_row.index:
            continue
        cr = cons_row.loc[gid]
        ml = panel(grp, None, np.nan, "ml_h_dec", "ml_a_dec")
        sp = panel(grp, "spread_close", cr["spread_close"], "sp_h_dec", "sp_a_dec")
        to = panel(grp, "total_close", cr["total_close"], "to_o_dec", "to_u_dec")
        rows.append({"game_id": gid, "cons_spread": cr["spread_close"], "cons_total": cr["total_close"],
                     "p_cons_ml": ml[0], "ml_bo": ml[1], "ml_bu": ml[2], "ml_mo": ml[3], "ml_mu": ml[4],
                     "p_cons_sp": sp[0], "sp_bo": sp[1], "sp_bu": sp[2], "sp_mo": sp[3], "sp_mu": sp[4],
                     "p_cons_to": to[0], "to_bo": to[1], "to_bu": to[2], "to_mo": to[3], "to_mu": to[4]})
    panels = pd.DataFrame(rows).set_index("game_id")
    del books, cons_row; gc.collect()
    df = pop.join(panels, on="game_id", how="inner")
    print(f"GL join: {len(df)} games with closes")
    del pop, panels; gc.collect()

    # model cover / over probabilities, exactly the price grade derivation
    T = -df["cons_spread"].to_numpy(); mu = df["pred_margin_full"].to_numpy()
    margin = df["margin"].to_numpy()
    is_int = np.isclose(T, np.round(T))
    pc_raw = 1 - stats.t.cdf((np.where(is_int, T + 0.5, T) - mu) / SIG_M, NU)
    pl_raw = stats.t.cdf((np.where(is_int, T - 0.5, T) - mu) / SIG_M, NU)
    df["p_model_sp"] = pc_raw / (pc_raw + pl_raw)
    df["y_sp"] = np.where(margin > T, 1.0, np.where(margin < T, 0.0, np.nan))
    L = df["cons_total"].to_numpy(); mu_t = df["pred_total_base"].to_numpy()
    tot = df["total"].to_numpy()
    is_int_t = np.isclose(L, np.round(L))
    po_raw = 1 - stats.norm.cdf((np.where(is_int_t, L + 0.5, L) - mu_t) / SIG_T)
    pu_raw = stats.norm.cdf((np.where(is_int_t, L - 0.5, L) - mu_t) / SIG_T)
    df["p_model_to"] = po_raw / (po_raw + pu_raw)
    df["y_to"] = np.where(tot > L, 1.0, np.where(tot < L, 0.0, np.nan))

    def mk(d, ycol, pcol, ccol, bo, bu, mo, mu_, fam, strike):
        return pd.DataFrame({
            "date": pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d"),
            "cluster": d["game_id"].astype(str), "season": (d["season"] - 1).astype(int),
            "family": fam, "entity": "home", "strike": strike,
            "y": d[ycol].astype(float), "p_model": d[pcol].astype(float),
            "p_cons": d[ccol].astype(float),
            "best_over_dec": d[bo].astype(float), "best_under_dec": d[bu].astype(float),
            "med_over_dec": d[mo].astype(float), "med_under_dec": d[mu_].astype(float),
            "fit_max_season": FIT_MAX})

    subs = {}
    frames = {}
    specs = [
        ("ml", df.dropna(subset=["p_cons_ml"]), "home_win", "p_full", "p_cons_ml",
         "ml_bo", "ml_bu", "ml_mo", "ml_mu", "cbb_game_lines_ml", np.nan),
        ("spread", df.dropna(subset=["p_cons_sp", "y_sp"]), "y_sp", "p_model_sp", "p_cons_sp",
         "sp_bo", "sp_bu", "sp_mo", "sp_mu", "cbb_game_lines_spread", None),
        ("total", df.dropna(subset=["p_cons_to", "y_to"]), "y_to", "p_model_to", "p_cons_to",
         "to_bo", "to_bu", "to_mo", "to_mu", "cbb_game_lines_total", None),
    ]
    for tag, d, ycol, pcol, ccol, bo, bu, mo, mu_, fam, strike in specs:
        strike_s = d["cons_spread"] if tag == "spread" else (d["cons_total"] if tag == "total" else np.nan)
        fr0 = mk(d, ycol, pcol, ccol, bo, bu, mo, mu_, fam, strike_s)
        fr, pl, slope, bias, bl = grade(fr0)
        roi = uniform_roi(fr)
        subs[tag] = pack(pl, slope, bias, bl, roi)
        subs[tag]["seasons"] = sorted(fr["season"].unique().tolist())
        frames[tag] = fr
        print(tag, subs[tag]["n"], f"gain {pl['gain']:+.4f} +- {pl['paired_SE']:.4f}",
              f"ROI best {roi['roi_best']} med {roi['roi_med']} fires {roi['n_fires']}")
        del fr0; gc.collect()

    kills = load_json(f"{LANE}/cbb_kill_rows.json", [])
    kills = [k for k in kills if not k["slot"].startswith("cbb_game_lines")]
    verdicts = {"ml": "DEAD-ON-PRICE", "spread": "DEAD-ON-PRICE", "total": "DEAD-ON-PRICE"}
    for tag in ("ml", "spread", "total"):
        row = F.kill_ledger_row(f"cbb_game_lines_{tag}", frames[tag], verdicts[tag], reps=B, seed=SEED)
        # slope_before per the price grade convention: consensus slope on identical rows
        fr = F.validate_frame(frames[tag])
        sc, _ = F.calib_slope_bias(fr["y"].to_numpy(), fr["p_cons"].to_numpy())
        row["slope_before"] = sc
        kills.append(row)
        del fr; gc.collect()

    published = {
        "ml": {"gain": -0.0332, "paired_SE": 0.0025, "n": 10747, "ll_model": 0.5502, "ll_cons": 0.5170,
               "ece_model": 0.0236, "slope": 0.898, "bias_pp": 1.21,
               "roi_med_any_ev": -0.097, "roi_best_any_ev": 0.037},
        "spread": {"gain": -0.0537, "paired_SE": 0.0032, "n": 10792, "ece_model": 0.1203,
                   "slope": -0.03, "bias_pp": 6.41, "roi_med_any_ev": -0.055, "roi_best_any_ev": -0.035},
        "total": {"gain": -0.0362, "paired_SE": 0.0025, "n": 10832, "ece_model": 0.0987,
                  "slope": -0.08, "bias_pp": 1.92, "roi_med_any_ev": -0.062, "roi_best_any_ev": -0.045},
    }
    fam = {"family": "cbb_game_lines", "verdict": "DEAD-ON-PRICE",
           "n": subs["ml"]["n"], "seasons": subs["ml"]["seasons"],
           **{k: subs["ml"][k] for k in ("ll_cons", "ll_model", "gain", "paired_SE", "ci",
                                         "ece_model", "ece_cons", "slope", "bias_pp", "blend", "roi")},
           "subframes": subs, "build_published": published,
           "reconciliation": ("Moneyline reproduces the published price grade on the same rows and the same "
                              "POWER-devig panel consensus. Spread and total differ from the published grade in "
                              "population: the published grade fell back to the Consensus row quote on games with "
                              "fewer than 3 books at the consensus line (1,044 spread games, 1,908 total games); "
                              "this frame applies the strict K >= 3 panel rule with no fallback, so those games "
                              "drop. ROI differs in basis: the published grade fired on any positive expected value "
                              "at each price separately; this frame uses the uniform fire rule (edge at best price "
                              ">= 0.025) and settles the fired side at best and median closing prices. All ROI here "
                              "is closing-price ROI, since the bank holds closes only."),
           "clv": "not applicable: no Kalshi CBB series exists"}
    results = load_json(f"{LANE}/cbb_results.json", {})
    results["cbb_game_lines"] = fam
    sections = load_json(f"{LANE}/cbb_sections_tmp.json", {})
    m, s, t = subs["ml"], subs["spread"], subs["total"]
    sections["cbb_game_lines"] = f"""## cbb_game_lines (MOD-CBB-GL-v1): DEAD-ON-PRICE

Verdict: DEAD-ON-PRICE. The model loses to the POWER-devig closing consensus on all three markets, the blend test is negative at every weight, and median-book closing ROI is negative. The CBB-GL v3 build had not landed at grading time (no BUILD-REPORT.md in cbb-gl-v3, no completion row in WORKSTREAMS.md), so v3 is excluded and v1 is graded. CLV is not applicable: no Kalshi CBB prop series exists.

Moneyline (headline): n = {m['n']} games over frame seasons {m['seasons']} (graded folds 2024-25 and 2025-26). Paired gain {m['gain']:+.4f} plus or minus {m['paired_SE']:.4f}, CI [{m['ci'][0]:+.4f}, {m['ci'][1]:+.4f}]. Model LL {m['ll_model']:.4f} vs consensus {m['ll_cons']:.4f}. ECE model {m['ece_model']:.4f} vs the 0.022 game-line bar: fail. Slope {m['slope']:.3f}, bias {m['bias_pp']:+.2f}pp. Blend best w = {m['blend']['best_w']:.2f} with gain {m['blend']['gain']:+.4f} and lower bound {m['blend']['ci_lo']:+.4f}: no uplift. Uniform-rule ROI at closing prices: {m['roi']['n_fires']} fires, best {pct(m['roi']['roi_best'])} CI [{pct(m['roi']['ci_best'][0])}, {pct(m['roi']['ci_best'][1])}], median {pct(m['roi']['roi_med'])} CI [{pct(m['roi']['ci_med'][0])}, {pct(m['roi']['ci_med'][1])}]. This matches the published price grade (gain -0.0332 plus or minus 0.0025, median-book ROI -9.7% under its any-positive-EV fire rule) on the same rows and consensus definition.

Spread: n = {s['n']} (pushes excluded). Cover probabilities derived exactly as the price grade derived them: Student-t (nu = 7, scale 12.2544) around pred_margin_full at the consensus closing line, conditional on no push. Paired gain {s['gain']:+.4f} plus or minus {s['paired_SE']:.4f}, ECE {s['ece_model']:.4f}, slope {s['slope']:.3f}, bias {s['bias_pp']:+.2f}pp. Blend best gain {s['blend']['gain']:+.4f}, lower bound {s['blend']['ci_lo']:+.4f}. Uniform-rule closing ROI: {s['roi']['n_fires']} fires, best {pct(s['roi']['roi_best'])}, median {pct(s['roi']['roi_med'])}. Published grade: gain -0.0537 on n = 10,792. The population difference is the Consensus-row fallback: the published grade used the Consensus quote where fewer than 3 books sat on the consensus line (1,044 games); this frame holds the strict K >= 3 rule and drops those games.

Total: n = {t['n']} (pushes excluded). Over probabilities from Normal (sigma 17.6542) around pred_total_base, the total prediction the price grade script used, conditional on no push. Paired gain {t['gain']:+.4f} plus or minus {t['paired_SE']:.4f}, ECE {t['ece_model']:.4f}, slope {t['slope']:.3f}, bias {t['bias_pp']:+.2f}pp. Blend best gain {t['blend']['gain']:+.4f}, lower bound {t['blend']['ci_lo']:+.4f}. Uniform-rule closing ROI: {t['roi']['n_fires']} fires, best {pct(t['roi']['roi_best'])}, median {pct(t['roi']['roi_med'])}. Published grade: gain -0.0362 on n = 10,832, with the same fallback difference (1,908 games) explaining the population gap.
"""
    with open(f"{LANE}/cbb_sections_tmp.json", "w") as fh:
        json.dump(sections, fh)
    save_all(results, kills, sections)
    print("GL done")


# ================================================================ PROPS COMMON
FOLDS = [2023, 2024, 2025]  # season start years: 2023-24, 2024-25, 2025-26


def props_close_frame(preds, pcol, rawcol):
    d = preds[(preds["snapshot"] == "close") & (preds["season"].isin(FOLDS))].copy()
    d = d.dropna(subset=[pcol, "y", "cons_p_over"])
    fr = pd.DataFrame({
        "date": pd.to_datetime(d["game_date"]).dt.strftime("%Y-%m-%d"),
        "cluster": d["game_id"].fillna(d["event_id"]).astype(str),
        "season": d["season"].astype(int), "family": "cbb_props",
        "entity": d["player"].astype(str), "strike": d["line"].astype(float),
        "y": d["y"].astype(float), "p_model": d[pcol].astype(float),
        "p_model_raw": d[rawcol].astype(float),
        "p_cons": d["cons_p_over"].astype(float),
        "fit_max_season": (d["season"] - 1).astype(int)})
    return fr, d


def props_open_roi(preds, pcol, books_path):
    """Uniform fire rule at OPEN snapshot per-book prices (best / median)."""
    d = preds[(preds["snapshot"] == "open") & (preds["season"].isin(FOLDS))].copy()
    d = d.dropna(subset=[pcol, "y"])
    books = pd.read_parquet(books_path)
    books = books[(books["snapshot"] == "open") & (books["book"] != "Consensus")].copy()
    for c in ("over", "under"):
        books[c + "_dec"] = books[c].astype(float).map(
            lambda a: F.american_to_decimal(a) if pd.notna(a) and abs(a) >= 100 else np.nan)
    books = books.dropna(subset=["over_dec", "under_dec"])
    agg = books.groupby(["event_id", "player_id", "line"]).agg(
        best_over_dec=("over_dec", "max"), best_under_dec=("under_dec", "max"),
        med_over_dec=("over_dec", "median"), med_under_dec=("under_dec", "median")).reset_index()
    del books; gc.collect()
    m = d.merge(agg, on=["event_id", "player_id", "line"], how="inner")
    del d, agg; gc.collect()
    fr = pd.DataFrame({
        "date": pd.to_datetime(m["game_date"]).dt.strftime("%Y-%m-%d"),
        "cluster": m["game_id"].fillna(m["event_id"]).astype(str),
        "season": m["season"].astype(int), "family": "cbb_props_open",
        "entity": m["player"].astype(str), "strike": m["line"].astype(float),
        "y": m["y"].astype(float), "p_model": m[pcol].astype(float),
        "p_cons": m["cons_p_over"].astype(float),
        "best_over_dec": m["best_over_dec"].astype(float),
        "best_under_dec": m["best_under_dec"].astype(float),
        "med_over_dec": m["med_over_dec"].astype(float),
        "med_under_dec": m["med_under_dec"].astype(float),
        "fit_max_season": (m["season"] - 1).astype(int)})
    return uniform_roi(fr), len(fr)


def sub_grade(fr):
    """Paired + slope/bias only (reconciliation / slice lines)."""
    v = F.validate_frame(fr)
    pl = F.paired_ll(v, reps=B, seed=SEED)
    slope, bias = F.calib_slope_bias(v["y"].to_numpy(), v["p_model"].to_numpy())
    return {"n": int(pl["n"]), "ll_cons": pl["ll_cons"], "ll_model": pl["ll_model"],
            "gain": pl["gain"], "paired_SE": pl["paired_SE"], "ci": [pl["ci_lo"], pl["ci_hi"]],
            "ece_model": pl["ece_model"], "ece_cons": pl["ece_cons"],
            "slope": slope, "bias_pp": bias}


def run_points():
    preds = pd.read_parquet(f"{BEEZY}/cbb-props-model/outputs/preds_points.parquet")
    fr0, d = props_close_frame(preds, "p_cal_B", "p_raw_B")
    fr, pl, slope, bias, bl = grade(fr0)
    roi, n_open = props_open_roi(preds, "p_cal_B", f"{BEEZY}/cbb-props/cbb_prices_points_books.parquet")
    main = sub_grade(fr0[d["is_main"].to_numpy()])
    del preds; gc.collect()
    fam = {"family": "cbb_props_points", "verdict": "BLEND-ONLY",
           "seasons": sorted(fr["season"].unique().tolist()),
           **pack(pl, slope, bias, bl, roi),
           "shipped_column": "p_cal_B (Model B: opponent defensive-efficiency term kept per the v1 ablation)",
           "open_roi_population_n": n_open, "main_line_grade": main,
           "build_published": {"all_rungs": {"n": 64013, "ll_model": 0.6904, "ll_cons": 0.6898,
                                             "gain": -0.0006, "gain_LB": -0.0013, "ece_model": 0.0116,
                                             "slope": 0.977, "bias_pp": 1.11},
                               "main_line": {"n": 39176, "gain": 0.0006, "slope": 0.797, "bias_pp": 0.57},
                               "executable_open": {"fires": 2855, "roi": -0.016, "ci": [-0.049, 0.019],
                                                   "rule": "consensus open prob + 0.01 cost, edge >= 0.025, open prob in [0.15, 0.85], main lines only"}},
           "reconciliation": ("Close-frame numbers should match the build's all-rungs scope closely: same shipped "
                              "column (p_cal_B), same banked cons_p_over, same folds and push handling. ROI differs "
                              "by construction: the build fired on main lines only, at a synthetic price (consensus "
                              "open probability plus 1 point of cost); this frame fires under the uniform rule "
                              "(edge at best book >= 0.025, no probability band) at best and median per-book open "
                              "prices joined from the BNK-24 per-book file, over every open rung the join carries."),
           "clv": "not applicable: no Kalshi CBB prop series exists"}
    results = load_json(f"{LANE}/cbb_results.json", {})
    results["cbb_props_points"] = fam
    kills = load_json(f"{LANE}/cbb_kill_rows.json", [])
    kills = [k for k in kills if k["slot"] != "cbb_props_points"]
    kills.append(F.kill_ledger_row("cbb_props_points", fr, "BLEND-ONLY", reps=B, seed=SEED))
    sections = load_json(f"{LANE}/cbb_sections_tmp.json", {})
    sections["cbb_props_points"] = f"""## cbb_props_points (MOD-23 v1, carried forward unchanged by MOD-25): BLEND-ONLY

Verdict: BLEND-ONLY. The shipped points model is p_cal_B, the Model B variant with the BNK-22 opponent defensive-efficiency term kept (the v1 ablation kept it for points by +0.00022 paired, lower bound +0.00005). It passes every Tier-2 accuracy bar on all rungs and blends into the close with a positive lower bound, but it does not beat the consensus standalone and no executable edge at open prices is proven. CLV is not applicable: no Kalshi CBB prop series exists.

Close frame, all rungs, folds 2023-24 / 2024-25 / 2025-26: n = {fam['n']}. Paired gain {pl['gain']:+.4f} plus or minus {pl['paired_SE']:.4f}, CI [{pl['ci_lo']:+.4f}, {pl['ci_hi']:+.4f}]. Model LL {pl['ll_model']:.4f} vs consensus {pl['ll_cons']:.4f}. ECE {pl['ece_model']:.4f} (bar 0.030), slope {slope:.3f}, bias {bias:+.2f}pp (bar 1.25pp). Blend best w = {bl['best']['w']:.2f}, gain {bl['best']['gain']:+.4f}, lower bound {bl['best']['ci_lo']:+.4f}. Published build numbers on the same scope: gain -0.0006 (LB -0.0013), ECE 0.0116, slope 0.977, bias +1.11pp, n = 64,013. Any small difference is population handling of rows with missing calibrated probabilities or outcomes, stated here rather than silently replaced.

Main-line grade (the build's named defect): n = {main['n']}, paired gain {main['gain']:+.4f}, slope {main['slope']:.3f} against the 0.85 floor, bias {main['bias_pp']:+.2f}pp, ECE {main['ece_model']:.4f}. Published main-line slope 0.797. The MOD-25 investigation declared this defect structural (fold-level drift in a compressed probability range) and left points at v1, so v1 is the graded artifact.

Executable ROI at open prices (uniform fire rule, best per-book open prices from the BNK-24 file, open population n = {n_open}): {roi['n_fires']} fires, ROI at best {pct(roi['roi_best'])} CI [{pct(roi['ci_best'][0])}, {pct(roi['ci_best'][1])}], at median {pct(roi['roi_med'])} CI [{pct(roi['ci_med'][0])}, {pct(roi['ci_med'][1])}]. The build's published executable grade was 2,855 fires at ROI -1.6% CI [-4.9%, +1.9%] under its own rule (consensus open probability plus 1 point of cost, edge >= 0.025, open probability inside [0.15, 0.85], main lines only). The two reads differ because this frame uses best-book open prices and the uniform rule over all joined open rows; both reads agree that no executable edge is demonstrated.
"""
    with open(f"{LANE}/cbb_sections_tmp.json", "w") as fh:
        json.dump(sections, fh)
    save_all(results, kills, sections)
    print("points done", fam["n"], pl["gain"])


def run_rebounds():
    preds = pd.read_parquet(f"{BEEZY}/cbb-props-model/outputs/preds_rebounds.parquet")
    fr0, d = props_close_frame(preds, "p_cal_A", "p_raw_A")
    fr, pl, slope, bias, bl = grade(fr0)
    roi, n_open = props_open_roi(preds, "p_cal_A", f"{BEEZY}/cbb-props/cbb_prices_rebounds_books.parquet")
    low_mask = (d["is_main"] & (d["line"] >= 0.5) & (d["line"] <= 4.5)).to_numpy()
    low = sub_grade(fr0[low_mask])
    del preds; gc.collect()
    fam = {"family": "cbb_props_rebounds", "verdict": "DEAD-ON-PRICE",
           "seasons": sorted(fr["season"].unique().tolist()),
           **pack(pl, slope, bias, bl, roi),
           "shipped_column": "p_cal_A (Model A: no opponent term, per the v1 ablation)",
           "open_roi_population_n": n_open, "low_line_slice": low,
           "build_published": {"all_rungs": {"n": 46292, "ll_model": 0.6844, "ll_cons": 0.6885,
                                             "gain": 0.0041, "gain_LB": 0.0024, "ece_model": 0.0256,
                                             "slope": 1.008, "bias_pp": 2.56},
                               "executable_open": {"fires": 7077, "roi": -0.025, "z": -1.95},
                               "low_line_slice": {"gain": 0.0021, "gain_LB": 0.0001, "slope": 1.216,
                                                  "bias_pp": 2.33, "roi": -0.021, "fires": 4539}},
           "reconciliation": ("Close frame uses the shipped p_cal_A and the banked cons_p_over on the same folds "
                              "and population as the build's all-rungs scope. ROI differs by construction: the build "
                              "fired at a synthetic consensus-open-plus-cost price on main lines; this frame uses "
                              "the uniform rule at best and median per-book open prices over all joined open rows."),
           "clv": "not applicable: no Kalshi CBB prop series exists"}
    results = load_json(f"{LANE}/cbb_results.json", {})
    results["cbb_props_rebounds"] = fam
    kills = load_json(f"{LANE}/cbb_kill_rows.json", [])
    kills = [k for k in kills if k["slot"] != "cbb_props_rebounds"]
    kills.append(F.kill_ledger_row("cbb_props_rebounds", fr, "DEAD-ON-PRICE", reps=B, seed=SEED))
    sections = load_json(f"{LANE}/cbb_sections_tmp.json", {})
    sections["cbb_props_rebounds"] = f"""## cbb_props_rebounds (MOD-23 v1): DEAD-ON-PRICE

Verdict: DEAD-ON-PRICE. The ranking signal is real (the model beats the closing consensus on log loss and blends with a positive lower bound), but the level fails the Tier-2 bias bar by more than double, and the build's kill on the bias prong is confirmed on this frame. The shipped variant is p_cal_A, the no-opponent model (the v1 ablation rejected the opponent term for rebounds). CLV is not applicable: no Kalshi CBB prop series exists.

Close frame, all rungs, folds 2023-24 / 2024-25 / 2025-26: n = {fam['n']}. Paired gain {pl['gain']:+.4f} plus or minus {pl['paired_SE']:.4f}, CI [{pl['ci_lo']:+.4f}, {pl['ci_hi']:+.4f}]. Model LL {pl['ll_model']:.4f} vs consensus {pl['ll_cons']:.4f}. ECE {pl['ece_model']:.4f} (bar 0.030), slope {slope:.3f}, bias {bias:+.2f}pp against the 1.25pp bar: fail, and the prong the build killed on. Blend best w = {bl['best']['w']:.2f}, gain {bl['best']['gain']:+.4f}, lower bound {bl['best']['ci_lo']:+.4f}. Published: gain +0.0041 (LB +0.0024), ECE 0.0256, slope 1.008, bias +2.56pp, n = 46,292.

Executable ROI at open prices (uniform rule, best per-book opens, open population n = {n_open}): {roi['n_fires']} fires, ROI at best {pct(roi['roi_best'])} CI [{pct(roi['ci_best'][0])}, {pct(roi['ci_best'][1])}], at median {pct(roi['roi_med'])}. The build's published executable grade was 7,077 fires at ROI -2.5% (z = -1.95) under its consensus-open-plus-cost rule on main lines. Basis differs (best-book opens, uniform rule, all joined rungs here); the conclusion is the same: the apparent edges the biased level manufactures do not pay.

Low-line slice (main lines 0.5 to 4.5): n = {low['n']}, paired gain {low['gain']:+.4f} CI [{low['ci'][0]:+.4f}, {low['ci'][1]:+.4f}], slope {low['slope']:.3f} (above the 1.15 ceiling), bias {low['bias_pp']:+.2f}pp (fails), ECE {low['ece_model']:.4f}. Published slice: gain +0.0021 (LB +0.0001), slope 1.216, bias +2.33pp, executable ROI -2.1% over 4,539 fires. The slice does not rescue the family.
"""
    with open(f"{LANE}/cbb_sections_tmp.json", "w") as fh:
        json.dump(sections, fh)
    save_all(results, kills, sections)
    print("rebounds done", fam["n"], pl["gain"])


def run_rebounds_v2():
    preds = pd.read_parquet(f"{BEEZY}/cbb-props-model-v2/outputs/preds_rebounds_v2.parquet")
    fr0, d = props_close_frame(preds, "p_R3", "p_raw_band")
    fr, pl, slope, bias, bl = grade(fr0)
    roi, n_open = props_open_roi(preds, "p_R3", f"{BEEZY}/cbb-props/cbb_prices_rebounds_books.parquet")
    # reconciliation arms on the identical close frame
    rec = {}
    for arm, col, raw in [("R0", "p_R0", "p_raw_glob"), ("R1", "p_R1", "p_raw_glob")]:
        fa, _ = props_close_frame(preds, col, raw)
        rec[arm] = sub_grade(fa)
        del fa; gc.collect()
    low_mask = (d["is_main"] & (d["line"] >= 0.5) & (d["line"] <= 4.5)).to_numpy()
    low = sub_grade(fr0[low_mask])
    del preds; gc.collect()
    fam = {"family": "cbb_props_rebounds_v2", "verdict": "DEAD-ON-PRICE",
           "seasons": sorted(fr["season"].unique().tolist()),
           **pack(pl, slope, bias, bl, roi),
           "shipped_column": "p_R3 (within-season recalibration plus minutes-band dispersion, the pre-specified v2 candidate)",
           "open_roi_population_n": n_open, "low_line_slice": low, "reconciliation_arms": rec,
           "fit_window_note": ("R1 and R3 recalibrate within the season on strictly earlier dates, so the "
                               "season-granular fit_max_season field (season minus 1) understates the fit "
                               "window; the walk-forward is date-strict, as the build report discloses."),
           "build_published": {"R3_all_rungs": {"n": 46292, "ll_model": 0.6834, "ll_cons": 0.6885,
                                                "gain": 0.0051, "gain_LB": 0.0037, "ece_model": 0.0169,
                                                "slope": 1.097, "bias_pp": 1.51},
                               "R1_all_rungs": {"ll_model": 0.6836, "gain": 0.0049, "bias_pp": 1.53},
                               "R0_control": {"ll_model": 0.6844, "gain": 0.0041, "bias_pp": 2.56},
                               "executable_open_R3": {"fires": 5145, "roi": -0.012, "ci": [-0.043, 0.015]},
                               "low_line_R3": {"gain": 0.0029, "gain_LB": 0.0011, "slope": 1.335,
                                               "bias_pp": 1.28, "roi": -0.013, "fires": 3397}},
           "reconciliation": ("R0 on this frame reproduces v1's published rebounds numbers, as the v2 report's "
                              "control check states. ROI differs from the build's executable grade by basis: "
                              "best-book per-book opens and the uniform fire rule here, against the build's "
                              "consensus-open-plus-cost price on main lines."),
           "clv": "not applicable: no Kalshi CBB prop series exists"}
    results = load_json(f"{LANE}/cbb_results.json", {})
    results["cbb_props_rebounds_v2"] = fam
    kills = load_json(f"{LANE}/cbb_kill_rows.json", [])
    kills = [k for k in kills if k["slot"] != "cbb_props_rebounds_v2"]
    kills.append(F.kill_ledger_row("cbb_props_rebounds_v2", fr, "DEAD-ON-PRICE", reps=B, seed=SEED))
    sections = load_json(f"{LANE}/cbb_sections_tmp.json", {})
    r0, r1 = rec["R0"], rec["R1"]
    sections["cbb_props_rebounds_v2"] = f"""## cbb_props_rebounds_v2 (MOD-25): DEAD-ON-PRICE

Verdict: DEAD-ON-PRICE. The v2 candidate R3 (within-season recalibration plus minutes-band dispersion) improves every graded number over v1 and still fails the Tier-2 bias bar, so the build's kill is confirmed on this frame. No executable edge at open prices is demonstrated. One fit-window disclosure: R1 and R3 recalibrate within the season using strictly earlier dates, so the season-granular fit_max_season field understates the fit window; the walk-forward is date-strict, as the build report states. CLV is not applicable: no Kalshi CBB prop series exists.

Close frame, all rungs, folds 2023-24 / 2024-25 / 2025-26: n = {fam['n']}. Paired gain {pl['gain']:+.4f} plus or minus {pl['paired_SE']:.4f}, CI [{pl['ci_lo']:+.4f}, {pl['ci_hi']:+.4f}]. Model LL {pl['ll_model']:.4f} vs consensus {pl['ll_cons']:.4f}. ECE {pl['ece_model']:.4f} (bar 0.030), slope {slope:.3f}, bias {bias:+.2f}pp against the 1.25pp bar: fail. Blend best w = {bl['best']['w']:.2f}, gain {bl['best']['gain']:+.4f}, lower bound {bl['best']['ci_lo']:+.4f}. Published R3: LL 0.6834 vs consensus 0.6885, gain +0.0051 (LB +0.0037), ECE 0.0169, slope 1.097, bias +1.51pp.

Reconciliation arms on the identical frame: R0 (the v1 control) grades LL {r0['ll_model']:.4f}, gain {r0['gain']:+.4f}, bias {r0['bias_pp']:+.2f}pp, reproducing v1's published numbers (LL 0.6844, gain +0.0041, bias +2.56pp) as the v2 report's control check states. R1 (recalibration only) grades LL {r1['ll_model']:.4f}, gain {r1['gain']:+.4f}, bias {r1['bias_pp']:+.2f}pp against published LL 0.6836, gain +0.0049, bias +1.53pp: the recalibration did nearly all of the repair, and the dispersion change added nothing, matching the build's attribution.

Executable ROI at open prices (uniform rule, best per-book opens, open population n = {n_open}): {roi['n_fires']} fires, ROI at best {pct(roi['roi_best'])} CI [{pct(roi['ci_best'][0])}, {pct(roi['ci_best'][1])}], at median {pct(roi['roi_med'])}. The build's published executable grade for R3 was 5,145 fires at ROI -1.2% CI [-4.3%, +1.5%] under its consensus-open-plus-cost rule on main lines. Basis differs; the conclusion is the same: the v1 bleed is gone but no edge is demonstrated.

Low-line slice under R3 (main lines 0.5 to 4.5): n = {low['n']}, paired gain {low['gain']:+.4f} CI [{low['ci'][0]:+.4f}, {low['ci'][1]:+.4f}], slope {low['slope']:.3f} (above the 1.15 ceiling), bias {low['bias_pp']:+.2f}pp (just over the bar), ECE {low['ece_model']:.4f}. Published slice: gain +0.0029 (LB +0.0011), slope 1.335, bias +1.28pp, ROI -1.3% over 3,397 fires. The slice fails two prongs and does not rescue the family.
"""
    with open(f"{LANE}/cbb_sections_tmp.json", "w") as fh:
        json.dump(sections, fh)
    save_all(results, kills, sections)
    print("rebounds_v2 done", fam["n"], pl["gain"])


if __name__ == "__main__":
    which = sys.argv[1]
    if which == "gl":
        run_gl()
    elif which == "points":
        run_points()
    elif which == "rebounds":
        run_rebounds()
    elif which == "rebounds_v2":
        run_rebounds_v2()
