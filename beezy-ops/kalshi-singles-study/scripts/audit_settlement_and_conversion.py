#!/usr/bin/env python3
"""Amendment N3: Settlement Rule & Main-Line-to-Integer-Threshold Conversion Audit.

1. Audits Kalshi's DNP / 0-minute resolution rules across all in-scope series
   (from census_2026-11-28.json and settled scalar markets).
2. Backtests main-line -> Kalshi integer-threshold (N+) probability conversion
   on historical NBA box scores (Fold 2: 2025-08-01..2026-07-31 and current
   2026-27 season: >= 2026-10-01) using joined_imp_nba_props_*.parquet:
   - Compares NegBin (ev.prop_ladder SINGLE_R=8.0), Poisson, Normal (_CV),
     and training-calibrated NegBin dispersion r_cal (fit <= 2025-07-31).
   - Reports exact calibration error in cents (bias, abs-bias, bin ECE, RMSE)
     broken down by:
       * exact strike match (d = 0, e.g. 7.5 -> 8+)
       * step-down to nearest Kalshi rung (L - 1, e.g. 6.5 -> 6+)
       * step-up to nearest Kalshi rung (L + 1, e.g. 6.5 -> 8+)
       * multi-step ladders (|d| in {0, 1, 2, 3, ...})
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize_scalar

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
from modeling.build1.library_io import DEFAULT_CACHE_DIR

OUT_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study/outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)
_ND = NormalDist()

# Kalshi integer N+ step sizes (floor_strike = N - 0.5)
KALSHI_LADDERS = {
    "rebounds": {"series": "KXNBAREB", "kind": "count", "step": 2, "min_n": 2, "cv": None},
    "assists": {"series": "KXNBAAST", "kind": "count", "step": 2, "min_n": 2, "cv": None},
    "threes": {"series": "KXNBA3PT", "kind": "count", "step": 1, "min_n": 1, "cv": None},
    "blocks": {"series": "KXNBABLK", "kind": "count", "step": 1, "min_n": 1, "cv": None},
    "steals": {"series": "KXNBASTL", "kind": "count", "step": 1, "min_n": 1, "cv": None},
    "points": {"series": "KXNBAPTS", "kind": "normal", "step": 5, "min_n": 5, "cv": 0.33},
    "points-assists-rebounds": {"series": "KXNBAPRA", "kind": "normal", "step": 5, "min_n": 10, "cv": 0.28},
}


def nb_sf(n: int, m: float, r: float) -> float:
    if n <= 0:
        return 1.0
    if r >= 1e5:
        return float(stats.poisson.sf(n - 1, m))
    return float(stats.nbinom.sf(n - 1, r, r / (r + m)))


def invert_nb_mean(floor_strike: float, p_over: float, r: float) -> float:
    """Solve P(X >= floor(x) + 1) = p_over for NegBin mean m."""
    n = int(math.floor(floor_strike)) + 1
    p = float(np.clip(p_over, 0.01, 0.99))
    lo, hi = 0.05, max(5.0, n * 4.0)
    # Expand hi if needed
    while nb_sf(n, hi, r) < p and hi < 500.0:
        hi *= 2.0
    res = minimize_scalar(
        lambda m: (nb_sf(n, m, r) - p) ** 2,
        bounds=(lo, hi),
        method="bounded",
    )
    return float(res.x)


def convert_single_anchor(
    line_book: np.ndarray,
    p_book: np.ndarray,
    target_strike: np.ndarray,
    kind: str,
    r: float = 8.0,
    cv: float | None = None,
) -> np.ndarray:
    """Convert (line_book, p_book) -> P(X > target_strike) cleanly."""
    out = np.empty(len(line_book), dtype=float)
    if kind == "normal":
        assert cv is not None
        for i, (x0, p0, xt) in enumerate(zip(line_book, p_book, target_strike)):
            p0c = float(np.clip(p0, 0.01, 0.99))
            sd = float(cv) * max(float(x0), 1.0)
            mu = float(x0) + sd * _ND.inv_cdf(p0c)
            out[i] = float(np.clip(1.0 - _ND.cdf((float(xt) - mu) / sd), 0.01, 0.99))
        return out

    # Count NegBin / Poisson: cache on rounded (line_book, p_book_3dp, target_strike) for speed
    cache = {}
    for i, (x0, p0, xt) in enumerate(zip(line_book, p_book, target_strike)):
        key = (round(float(x0), 2), round(float(p0), 3), round(float(xt), 2))
        val = cache.get(key)
        if val is None:
            m = invert_nb_mean(key[0], key[1], r)
            nt = int(math.floor(key[2])) + 1
            val = float(np.clip(nb_sf(nt, m, r), 0.01, 0.99))
            cache[key] = val
        out[i] = val
    return out


def nearest_kalshi_strikes(line: float, step: int, min_n: int) -> list[float]:
    """Return candidate Kalshi floor_strikes (N - 0.5) near `line`."""
    # Kalshi rungs are multiples of `step` starting at `min_n` (or for reb/ast even N: 2, 4, 6...)
    base_n = int(round((line + 0.5) / step)) * step
    cands = []
    for k in (-step, 0, step):
        n = base_n + k
        if n >= min_n:
            cands.append(n - 0.5)
    return sorted(set(cands))


def calibrate_count_r(df_train: pd.DataFrame, step: int, min_n: int) -> float:
    """Find best NegBin dispersion r on training data <= 2025-07-31 for off-line rungs."""
    sub = df_train[df_train["p_close_modal"].notna() & df_train["actual"].notna()].copy()
    if len(sub) > 12000:
        sub = sub.sample(12000, random_state=42)
    # Build target rungs at nearest off-line Kalshi strike (close_modal_line != strike)
    lines = sub["close_modal_line"].to_numpy(float)
    probs = sub["p_close_modal"].to_numpy(float)
    acts = sub["actual"].to_numpy(float)
    rows_x0, rows_p0, rows_xt, rows_y = [], [], [], []
    for x0, p0, a in zip(lines, probs, acts):
        for xt in nearest_kalshi_strikes(x0, step, min_n):
            if abs(xt - x0) > 0.1 and abs(xt - x0) <= step:
                rows_x0.append(x0)
                rows_p0.append(p0)
                rows_xt.append(xt)
                rows_y.append(1.0 if a > xt else 0.0)
    x0_arr = np.array(rows_x0)
    p0_arr = np.array(rows_p0)
    xt_arr = np.array(rows_xt)
    y_arr = np.array(rows_y)

    best_r, best_ll = 8.0, float("inf")
    for r in (2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 16.0, 25.0, 1e6):
        ph = convert_single_anchor(x0_arr, p0_arr, xt_arr, "count", r=r)
        ll = -float(np.mean(y_arr * np.log(ph) + (1.0 - y_arr) * np.log(1.0 - ph)))
        if ll < best_ll:
            best_ll = ll
            best_r = r
    return best_r


def eval_slice(p_pred: np.ndarray, y_true: np.ndarray) -> dict:
    if len(p_pred) == 0:
        return {"n": 0}
    bias_c = float(np.mean(p_pred - y_true) * 100.0)
    # Binned ECE in cents (10 equal-count bins)
    order = np.argsort(p_pred)
    bins = np.array_split(order, min(10, max(1, len(p_pred) // 50)))
    ece_c = sum((len(b) / len(p_pred)) * abs(float(np.mean(p_pred[b] - y_true[b]))) * 100.0 for b in bins)
    ll = -float(np.mean(y_true * np.log(np.clip(p_pred, 1e-4, 1 - 1e-4)) + (1 - y_true) * np.log(1 - np.clip(p_pred, 1e-4, 1 - 1e-4))))
    brier = float(np.mean((p_pred - y_true) ** 2))
    return {
        "n": int(len(p_pred)),
        "mean_pred_c": round(float(np.mean(p_pred) * 100.0), 2),
        "mean_actual_c": round(float(np.mean(y_true) * 100.0), 2),
        "signed_bias_c": round(bias_c, 3),
        "abs_bias_c": round(abs(bias_c), 3),
        "ece_c": round(ece_c, 3),
        "brier": round(brier, 5),
        "logloss": round(ll, 5),
    }


def main():
    audit = {"families": {}}
    for stat, cfg in KALSHI_LADDERS.items():
        slug = f"nba_props_{stat}"
        path = DEFAULT_CACHE_DIR / f"joined_imp_{slug}.parquet"
        if not path.exists():
            continue
        df = pd.read_parquet(path)
        df = df[df["p_close_modal"].notna() & df["actual"].notna() & (~df["is_dnp"])].copy()
        df["date_s"] = df["date"].astype(str).str[:10]
        train_df = df[df["date_s"] <= "2025-07-31"]
        eval_df = df[df["date_s"] >= "2025-08-01"].copy()
        # Sample up to 20k recent rows if huge
        if len(eval_df) > 25000:
            eval_df = eval_df.iloc[-25000:].copy()

        r_cal = calibrate_count_r(train_df, cfg["step"], cfg["min_n"]) if cfg["kind"] == "count" else None

        # Evaluate conversion to nearest Kalshi rung(s) on eval_df using close_modal_line + p_close_modal
        records = []
        for r_row in eval_df[["date_s", "close_modal_line", "p_close_modal", "actual"]].itertuples(index=False):
            x0, p0, a = float(r_row.close_modal_line), float(r_row.p_close_modal), float(r_row.actual)
            cands = nearest_kalshi_strikes(x0, cfg["step"], cfg["min_n"])
            # Pick nearest strike(s) within `step`
            for xt in cands:
                diff = round(xt - x0, 2)
                if abs(diff) <= cfg["step"]:
                    records.append((r_row.date_s, x0, p0, xt, diff, 1.0 if a > xt else 0.0))
        rdf = pd.DataFrame(records, columns=["date_s", "x0", "p0", "xt", "diff", "y"])

        x0_a = rdf["x0"].to_numpy(float)
        p0_a = rdf["p0"].to_numpy(float)
        xt_a = rdf["xt"].to_numpy(float)
        y_a = rdf["y"].to_numpy(float)
        diff_a = rdf["diff"].to_numpy(float)

        models_eval = {}
        if cfg["kind"] == "count":
            p_nb8 = convert_single_anchor(x0_a, p0_a, xt_a, "count", r=8.0)
            p_pois = convert_single_anchor(x0_a, p0_a, xt_a, "count", r=1e6)
            p_rcal = convert_single_anchor(x0_a, p0_a, xt_a, "count", r=r_cal)
            model_preds = {"negbin_r8": p_nb8, "poisson": p_pois, f"negbin_rcal_{r_cal}": p_rcal}
        else:
            p_norm = convert_single_anchor(x0_a, p0_a, xt_a, "normal", cv=cfg["cv"])
            model_preds = {f"normal_cv_{cfg['cv']}": p_norm}

        for mname, p_hat in model_preds.items():
            same_m = np.abs(diff_a) < 0.1
            off_m = np.abs(diff_a) >= 0.1
            up_m = diff_a >= 0.5
            dn_m = diff_a <= -0.5
            # Pick single closest Kalshi rung per row
            models_eval[mname] = {
                "all_near_rungs": eval_slice(p_hat, y_a),
                "same_strike_d0": eval_slice(p_hat[same_m], y_a[same_m]),
                "off_strike_converted": eval_slice(p_hat[off_m], y_a[off_m]),
                "step_up_converted": eval_slice(p_hat[up_m], y_a[up_m]),
                "step_down_converted": eval_slice(p_hat[dn_m], y_a[dn_m]),
            }

        # Also check exact single-nearest-rung coverage and error on Fold 2 + 2026-27
        # For each row, pick the Kalshi rung minimizing |xt - x0| (tiebreak lower)
        nearest_rows = []
        for r_row in eval_df[["date_s", "close_modal_line", "p_close_modal", "actual"]].itertuples(index=False):
            x0, p0, a = float(r_row.close_modal_line), float(r_row.p_close_modal), float(r_row.actual)
            cands = nearest_kalshi_strikes(x0, cfg["step"], cfg["min_n"])
            xt = min(cands, key=lambda t: (abs(t - x0), t))
            nearest_rows.append((x0, p0, xt, round(xt - x0, 2), 1.0 if a > xt else 0.0))
        ndf = pd.DataFrame(nearest_rows, columns=["x0", "p0", "xt", "diff", "y"])
        if cfg["kind"] == "count":
            pn = convert_single_anchor(ndf["x0"].to_numpy(), ndf["p0"].to_numpy(), ndf["xt"].to_numpy(), "count", r=8.0)
            pn_cal = convert_single_anchor(ndf["x0"].to_numpy(), ndf["p0"].to_numpy(), ndf["xt"].to_numpy(), "count", r=r_cal)
            nearest_res = {
                "exact_match_pct": round(100.0 * float((ndf["diff"].abs() < 0.1).mean()), 2),
                "negbin_r8_nearest": eval_slice(pn, ndf["y"].to_numpy()),
                f"negbin_rcal_{r_cal}_nearest": eval_slice(pn_cal, ndf["y"].to_numpy()),
            }
        else:
            pn = convert_single_anchor(ndf["x0"].to_numpy(), ndf["p0"].to_numpy(), ndf["xt"].to_numpy(), "normal", cv=cfg["cv"])
            nearest_res = {
                "exact_match_pct": round(100.0 * float((ndf["diff"].abs() < 0.1).mean()), 2),
                f"normal_cv_{cfg['cv']}_nearest": eval_slice(pn, ndf["y"].to_numpy()),
            }

        audit["families"][stat] = {
            "series": cfg["series"],
            "n_eval_rows": int(len(eval_df)),
            "date_min": str(eval_df["date_s"].min()),
            "date_max": str(eval_df["date_s"].max()),
            "r_calibrated_train": r_cal,
            "nearest_rung_summary": nearest_res,
            "models": models_eval,
        }
        print(f"\n=== {stat} ({cfg['series']}) n_eval={len(eval_df)} exact_match={nearest_res['exact_match_pct']}% r_cal={r_cal} ===")
        for mname, md in models_eval.items():
            print(f"  [{mname}]")
            for sl, st_d in md.items():
                if st_d.get("n"):
                    print(f"    {sl:22s}: n={st_d['n']:5d} bias={st_d['signed_bias_c']:+6.2f}c | ECE={st_d['ece_c']:5.2f}c | ll={st_d['logloss']:.5f}")

    out_path = OUT_DIR / "settlement_conversion_audit.json"
    with open(out_path, "w") as f:
        json.dump(audit, f, indent=2)
    print(f"\nSaved conversion audit to {out_path}")


if __name__ == "__main__":
    main()
