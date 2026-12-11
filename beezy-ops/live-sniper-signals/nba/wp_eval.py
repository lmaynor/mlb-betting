#!/usr/bin/env python3
"""WP backtest evaluation harness (WP-only; no market prices).

Grades three win-probability models on identical 2025-26 out-of-sample
states built from the assembled play-by-play data:

  stern    -- Stage 0 audit Stern margin/time function (replicated).
  anchor   -- pregame-prior-only logistic from pretip fundamentals.
  learned  -- LightGBM state model, isotonic-calibrated on a held-out
              slice of the fit window (see wp_model.LearnedWP).

Usage:
  python wp_eval.py [--fit] [--out WP-BACKTEST.json]

--fit retrains the learned model and rewrites wp_model_artifact.joblib;
without it, an existing artifact is loaded. Grading always runs fresh
on the OOS split. Reusable: import grade()/decile_table() and feed any
per-state prediction vector aligned with build_states() output.
"""
import argparse
import json
import os
import time

import numpy as np
import pandas as pd

import wp_model
from wp_model import FEATURES, LearnedWP, PregameAnchor, build_states, stern_wp

HERE = os.path.dirname(os.path.abspath(__file__))
EPS = 1e-6


# ---------------------------------------------------------------- metrics

def logloss(y, p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(y, p):
    return float(np.mean((np.asarray(p, dtype=float) - np.asarray(y, dtype=float)) ** 2))


def decile_table(y, p, bins=10):
    """Equal-width bins on [0,1]; returns rows + ECE (weighted |gap|)."""
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    rows, ece = [], 0.0
    for b in range(bins):
        m = idx == b
        n = int(m.sum())
        if n == 0:
            rows.append({"bin": b, "lo": float(edges[b]), "hi": float(edges[b + 1]),
                         "n": 0, "mean_pred": None, "realized": None, "gap": None})
            continue
        mp, rl = float(p[m].mean()), float(y[m].mean())
        rows.append({"bin": b, "lo": float(edges[b]), "hi": float(edges[b + 1]),
                     "n": n, "mean_pred": round(mp, 4), "realized": round(rl, 4),
                     "gap": round(abs(mp - rl), 4)})
        ece += (n / len(y)) * abs(mp - rl)
    return rows, float(ece)


def grade(y, p):
    rows, ece = decile_table(y, p)
    return {"n": int(len(y)), "logloss": round(logloss(y, p), 4),
            "brier": round(brier(y, p), 4), "ece": round(ece, 4),
            "deciles": rows}


def grade_all(df, preds):
    """preds: {model_name: prediction array aligned with df}."""
    return {name: grade(df["y"].to_numpy(), p) for name, p in preds.items()}


def slim(g):
    return {k: v for k, v in g.items() if k != "deciles"}


# ---------------------------------------------------------------- jumps

JUMP_END_REASONS = {"FG_MAKE", "FG_MAKE_AND1", "FT_MAKE", "TURNOVER"}


def build_jumps(oos, learned):
    """Possession-resolution events in Q3/Q4 (OOS): pre/post states at a
    fixed clock (the possession's end clock), per the Stage 0 audit's
    event definition (scoring play or turnover).

    pre  = margin/possession just before the resolution, end clock.
    post = next possession's start snapshot (margin, possession), same
           clock for Stern; the learned model grades the genuine next
           state (its own start snapshot).
    Returns a DataFrame with per-model dWP and post-play WP.
    """
    o = oos.sort_values(["game_id", "poss_seq"]).reset_index(drop=True)
    nxt = o.shift(-1)
    same_game = nxt["game_id"] == o["game_id"]
    valid = (same_game
             & o["end_reason"].isin(JUMP_END_REASONS)
             & o["end_period"].isin([3, 4])
             & (o["period"] == o["end_period"])
             & (nxt["period"] == o["end_period"]))
    idx = np.where(valid.to_numpy())[0]
    if len(idx) == 0:
        return pd.DataFrame()
    cur = o.iloc[idx]
    fol = o.iloc[idx + 1]

    end_t = np.where(cur["end_period"].to_numpy() <= 4,
                     (4 - cur["end_period"].to_numpy()) * 720.0
                     + cur["end_clock_sec"].to_numpy(),
                     cur["end_clock_sec"].to_numpy())
    stern_pre = stern_wp(cur["margin"], end_t, cur["p_home"])
    stern_post = stern_wp(fol["margin"], end_t, fol["p_home"])

    pre = cur[FEATURES].copy()
    pre["clock_sec"] = cur["end_clock_sec"].to_numpy()
    pre["sec_rem_reg"] = np.where(
        cur["end_period"].to_numpy() <= 4,
        (4 - cur["end_period"].to_numpy()) * 720.0 + cur["end_clock_sec"].to_numpy(),
        0.0)
    pre["start_abs"] = (cur["start_abs"] + cur["duration_seconds"]).to_numpy()
    pre["stern_wp"] = stern_pre
    learned_pre = learned.predict(pre)
    learned_post = learned.predict(fol)

    out = pd.DataFrame({
        "game_id": cur["game_id"].to_numpy(),
        "period": cur["end_period"].to_numpy(),
        "y": fol["y"].to_numpy(),
        "stern_dwp": stern_post - stern_pre,
        "learned_dwp": learned_post - learned_pre,
        "stern_post": stern_post,
        "learned_post": learned_post,
    })
    return out


def grade_jumps(jumps, thresh=0.05):
    res = {}
    sets = {
        "stern_qualifying": np.abs(jumps["stern_dwp"]) >= thresh,
        "learned_qualifying": np.abs(jumps["learned_dwp"]) >= thresh,
    }
    sets["union"] = sets["stern_qualifying"] | sets["learned_qualifying"]
    for sname, mask in sets.items():
        sub = jumps[mask]
        entry = {"n": int(len(sub))}
        for model in ["stern", "learned"]:
            p = sub[f"{model}_post"].to_numpy()
            y = sub["y"].to_numpy()
            entry[model] = {
                "post_logloss": round(logloss(y, p), 4),
                "post_brier": round(brier(y, p), 4),
                "mean_pred": round(float(p.mean()), 4) if len(p) else None,
                "realized": round(float(y.mean()), 4) if len(y) else None,
                "mean_abs_dwp": round(float(np.abs(sub[f"{model}_dwp"]).mean()), 4) if len(sub) else None,
            }
        res[sname] = entry
    return res


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fit", action="store_true",
                    help="retrain learned model + rewrite artifact")
    ap.add_argument("--out", default=os.path.join(HERE, "WP-BACKTEST.json"))
    args = ap.parse_args()

    t0 = time.time()
    states = build_states()
    build_s = time.time() - t0

    # pregame anchor: fit on train games, predict all games, attach per state
    anchor = PregameAnchor().fit(states)
    game_frame = states.drop_duplicates("game_id")[
        ["game_id"] + PregameAnchor.GAME_FEATURES]
    anchor_by_game = pd.Series(
        anchor.predict_games(game_frame),
        index=game_frame["game_id"].to_numpy())
    states["anchor_wp"] = states["game_id"].map(anchor_by_game)

    meta = {"built_states": int(len(states)), "build_seconds": round(build_s, 1)}
    if args.fit or not os.path.exists(wp_model.ARTIFACT_PATH):
        t1 = time.time()
        learned = LearnedWP().fit(states)
        meta["learned_fit_seconds"] = round(time.time() - t1, 1)
        meta["learned_fit_counts"] = learned.fit_counts_
        meta["learned_best_iter"] = learned.best_iter_
        wp_model.save_artifact(wp_model.ARTIFACT_PATH, anchor, learned, meta)
    else:
        art = wp_model.load_artifact()
        learned, anchor = art["learned"], art["anchor"]
        anchor_by_game = pd.Series(
            anchor.predict_games(game_frame),
            index=game_frame["game_id"].to_numpy())
        states["anchor_wp"] = states["game_id"].map(anchor_by_game)
        meta["artifact_meta"] = art["meta"]

    oos = states[states["split"] == "oos"].copy()
    preds = {
        "stern": oos["stern_wp"].to_numpy(),
        "anchor": oos["anchor_wp"].to_numpy(),
        "learned": learned.predict(oos),
        "learned_raw": learned.predict_raw(oos),
    }

    results = {"meta": meta}
    results["meta"].update({
        "oos_states": int(len(oos)),
        "oos_games": int(oos["game_id"].nunique()),
        "fit_states": int((states["split"] == "train").sum()),
        "threshold_note": "tradeable band = WP in [0.15, 0.85]",
    })

    # headline slices
    results["overall"] = grade_all(oos, preds)
    reg = oos[oos["period"] <= 4]
    results["regulation_only"] = grade_all(
        reg, {k: v[oos["period"].to_numpy() <= 4] for k, v in preds.items()})
    q34 = oos[oos["period"].isin([3, 4])]
    results["q3q4"] = grade_all(
        q34, {k: v[oos["period"].isin([3, 4]).to_numpy()] for k, v in preds.items()})

    # tradeable band: each model on its own in-band states + common (stern) set
    band_own, band_common = {}, {}
    stern_band = (preds["stern"] >= 0.15) & (preds["stern"] <= 0.85)
    for name, p in preds.items():
        own = (p >= 0.15) & (p <= 0.85)
        band_own[name] = slim(grade(oos["y"].to_numpy()[own], p[own]))
        band_common[name] = slim(grade(oos["y"].to_numpy()[stern_band],
                                       p[stern_band]))
    results["band_own"] = band_own
    results["band_common_stern"] = band_common

    # calibration detail for headline models
    results["calibration"] = {
        "overall": {k: {"ece": results["overall"][k]["ece"],
                        "deciles": results["overall"][k]["deciles"]}
                    for k in ["stern", "anchor", "learned"]},
        "q3q4": {k: {"ece": results["q3q4"][k]["ece"],
                     "deciles": results["q3q4"][k]["deciles"]}
                 for k in ["stern", "learned"]},
        "band_own": {},
    }
    for name in ["stern", "learned"]:
        p = preds[name]
        own = (p >= 0.15) & (p <= 0.85)
        rows, ece = decile_table(oos["y"].to_numpy()[own], p[own])
        results["calibration"]["band_own"][name] = {"ece": round(ece, 4),
                                                    "deciles": rows}

    # live checkpoints: one state per game per checkpoint
    ck = {}
    oos_sorted = oos.sort_values(["game_id", "poss_seq"])
    ck_defs = {
        "end_q1": oos_sorted[oos_sorted["period"] == 2],
        "halftime": oos_sorted[oos_sorted["period"] == 3],
        "end_q3": oos_sorted[oos_sorted["period"] == 4],
        "q4_6min": oos_sorted[(oos_sorted["period"] == 4)
                              & (oos_sorted["clock_sec"] <= 360)],
    }
    pos_in_oos = {id_: i for i, id_ in enumerate(oos.index)}
    for name, sub in ck_defs.items():
        first = sub.groupby("game_id").head(1)
        rows_idx = [pos_in_oos[i] for i in first.index]
        entry = {"games": int(len(first))}
        for mname, p in preds.items():
            pp = p[rows_idx]
            entry[mname] = {"logloss": round(logloss(first["y"], pp), 4),
                            "brier": round(brier(first["y"], pp), 4),
                            "mean_pred": round(float(pp.mean()), 4),
                            "realized": round(float(first["y"].mean()), 4)}
        ck[name] = entry
    results["checkpoints"] = ck

    # stress slices
    stress = {}
    masks = {
        "close_late_q4_margin_le5": ((oos["period"] == 4)
                                     & (oos["margin"].abs() <= 5)).to_numpy(),
        "bonus_heavy": ((oos["off_in_bonus"] == 1)
                        | (oos["def_in_bonus"] == 1)).to_numpy(),
        "foul_pressure_q4_last2": ((oos["period"] == 4)
                                   & (oos["clock_sec"] <= 120)
                                   & ((oos["pen2_off"] >= 1)
                                      | (oos["pen2_def"] >= 1))).to_numpy(),
    }
    for name, m in masks.items():
        stress[name] = {k: slim(grade(oos["y"].to_numpy()[m], v[m]))
                        for k, v in preds.items()}
    results["stress"] = stress

    # event-jump quality
    jumps = build_jumps(oos, learned)
    results["jumps"] = grade_jumps(jumps)
    results["jumps"]["n_events"] = int(len(jumps))

    with open(args.out, "w") as f:
        json.dump(results, f, indent=1)

    # console summary
    def show(title, table):
        print(f"\n== {title} ==")
        for m, g in table.items():
            if isinstance(g, dict) and "logloss" in g:
                print(f"  {m:12s} n={g['n']:>7d}  logloss={g['logloss']:.4f}  "
                      f"brier={g['brier']:.4f}  ece={g.get('ece', float('nan')):.4f}")

    show("OVERALL OOS", results["overall"])
    show("Q3+Q4", results["q3q4"])
    show("BAND (own)", {k: v for k, v in band_own.items()})
    print("\n== CHECKPOINTS ==")
    for name, entry in ck.items():
        print(f"  {name} (games={entry['games']}): " + "  ".join(
            f"{m} LL={entry[m]['logloss']:.4f}" for m in ["stern", "anchor", "learned"]))
    print("\n== JUMPS ==")
    for sname, entry in results["jumps"].items():
        if sname == "n_events":
            continue
        print(f"  {sname}: n={entry['n']}  " + "  ".join(
            f"{m} postLL={entry[m]['post_logloss']:.4f}" for m in ["stern", "learned"]))
    print(f"\nwrote {args.out}  (total {time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
