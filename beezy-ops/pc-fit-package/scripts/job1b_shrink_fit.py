"""Job 1b: Winner's-curse shrink parameter fitting (knee, tau).

Evaluates the concave shrink factor exp(-max(0, |gap|-knee)/tau) on screen and
board panels across a grid of (knee, tau) using walk-forward out-of-sample log-loss
and full-sample calibration curve least-squares fit.

Citations:
  - blend_p, logit, sigmoid: ev/daily_projections.py
  - concave_shrink_factor: mlb_core/risk/calibration.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from blend_math import (
    PROD_KNEE,
    PROD_TAU,
    blend_p,
    concave_shrink_factor,
    fit_c_grid,
    log_loss,
    production_c,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RESULTS_DIR = ROOT_DIR / "results"


def main() -> None:
    parser = argparse.ArgumentParser(description="RES-14 Job 1b Shrink Fit")
    parser.add_argument("--smoke", action="store_true", help="Run smoke test with reduced grid and dates")
    args = parser.parse_args()
    smoke = args.smoke

    screen_csv = DATA_DIR / "screen_panel.csv"
    board_csv = DATA_DIR / "board_panel.csv"

    if not screen_csv.is_file() or not board_csv.is_file():
        print(f"Error: Missing input data in {DATA_DIR}", file=sys.stderr)
        sys.exit(1)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # Grid definition
    if smoke:
        knee_grid = np.round(np.arange(0.00, 0.1601, 0.02), 2)
        tau_grid = np.round(np.array([0.02, 0.04, 0.06, 0.08, 0.12]), 2)
        c_grid = np.round(np.arange(-0.30, 1.2001, 0.05), 2)
    else:
        knee_grid = np.round(np.arange(0.00, 0.1601, 0.01), 2)
        tau_grid = np.round(np.arange(0.01, 0.1201, 0.01), 2)
        c_grid = np.round(np.arange(-0.30, 1.2001, 0.01), 2)

    min_train_rows = 100 if smoke else 200

    panels = [
        {
            "name": "screen",
            "path": screen_csv,
            "date_col": "game_date",
            "stat_col": "stat",
            "mkt_col": "p_mkt",
            "min_prior_dates": 10 if smoke else 30,
        },
        {
            "name": "board",
            "path": board_csv,
            "date_col": "day",
            "stat_col": "stat_raw",
            "mkt_col": "p_peer_med",
            "min_prior_dates": 3 if smoke else 5,
        },
    ]

    shrink_records: List[Dict[str, Any]] = []
    calib_records: List[Dict[str, Any]] = []
    calib_claimed_records: List[Dict[str, Any]] = []
    summary_data: Dict[str, Any] = {}

    for panel_cfg in panels:
        p_name = panel_cfg["name"]
        df = pd.read_csv(panel_cfg["path"], low_memory=False)

        # Filter settled rows with non-NaN market prob
        if p_name == "board":
            df = df[df["outcome"].notna() & df["p_peer_med"].notna()].copy()
        else:
            df = df[df["outcome"].notna() & df["p_mkt"].notna()].copy()

        # Date restriction in smoke mode (first 60% of unique sorted dates)
        sorted_unique_dates = sorted(df[panel_cfg["date_col"]].dropna().unique())
        if smoke:
            cutoff = int(len(sorted_unique_dates) * 0.6)
            smoke_dates = set(sorted_unique_dates[:cutoff])
            df = df[df[panel_cfg["date_col"]].isin(smoke_dates)].copy()

        df = df.reset_index(drop=True)

        # Compute c_ref per row
        p_model = df["p_model"].to_numpy(dtype=float)
        p_mkt = df[panel_cfg["mkt_col"]].to_numpy(dtype=float)
        y = df["outcome"].to_numpy(dtype=float)

        if p_name == "board":
            c_ref = np.array([
                production_c(sport, stat)
                for sport, stat in zip(df["sport"], df[panel_cfg["stat_col"]])
            ], dtype=float)
        else:
            # Screen panel: cell full-sample fitted c from fit_c_grid if n >= 100 else production_c
            cell_fitted_c: Dict[tuple[str, str], float] = {}
            for (sport, stat), grp in df.groupby(["sport", panel_cfg["stat_col"]]):
                if len(grp) >= 100:
                    c_fit, _ = fit_c_grid(
                        grp["p_model"].to_numpy(dtype=float),
                        grp[panel_cfg["mkt_col"]].to_numpy(dtype=float),
                        grp["outcome"].to_numpy(dtype=float),
                        c_grid,
                    )
                    cell_fitted_c[(sport, stat)] = c_fit

            c_ref = np.array([
                cell_fitted_c.get((sport, stat), production_c(sport, stat))
                for sport, stat in zip(df["sport"], df[panel_cfg["stat_col"]])
            ], dtype=float)

        gap_raw = p_model - p_mkt
        edge_blend = blend_p(p_model, p_mkt, c_ref) - p_mkt

        # Walk-forward date identification
        valid_test_dates: set[str] = set()
        panel_dates = sorted(df[panel_cfg["date_col"]].dropna().unique())
        for d in panel_dates:
            train_sub = df[df[panel_cfg["date_col"]] < d]
            if len(train_sub) >= min_train_rows and train_sub[panel_cfg["date_col"]].nunique() >= panel_cfg["min_prior_dates"]:
                valid_test_dates.add(d)

        test_mask = df[panel_cfg["date_col"]].isin(valid_test_dates).to_numpy(dtype=bool)

        # Pre-slice arrays for walk-forward scoring
        p_mkt_test = p_mkt[test_mask]
        edge_blend_test = edge_blend[test_mask]
        gap_raw_test = gap_raw[test_mask]
        y_test = y[test_mask]

        panel_grid_results: List[Dict[str, Any]] = []

        for k in knee_grid:
            k_val = float(k)
            for t in tau_grid:
                t_val = float(t)
                is_prod = bool(np.isclose(k_val, PROD_KNEE) and np.isclose(t_val, PROD_TAU))

                # Full sample
                factor_full = concave_shrink_factor(gap_raw, k_val, t_val)
                p_adj_full = np.clip(p_mkt + edge_blend * factor_full, 0.001, 0.999)
                full_ll = log_loss(p_adj_full, y)

                # Walk-forward
                if len(y_test) > 0:
                    factor_test = concave_shrink_factor(gap_raw_test, k_val, t_val)
                    p_adj_test = np.clip(p_mkt_test + edge_blend_test * factor_test, 0.001, 0.999)
                    wf_ll = log_loss(p_adj_test, y_test)
                else:
                    wf_ll = float("nan")

                entry = {
                    "panel": p_name,
                    "knee": k_val,
                    "tau": t_val,
                    "wf_ll": wf_ll,
                    "full_ll": full_ll,
                    "is_production": is_prod,
                }
                shrink_records.append(entry)
                panel_grid_results.append(entry)

        # Calibration curve (full sample)
        abs_gap = np.abs(gap_raw)
        q_edges = np.unique(np.quantile(abs_gap, np.linspace(0.0, 1.0, 11)))
        bin_categories = pd.cut(abs_gap, bins=q_edges, include_lowest=True)

        panel_calib_bins: List[Dict[str, Any]] = []
        for bin_idx, (_, grp_indices) in enumerate(df.groupby(bin_categories, observed=False).groups.items()):
            idx_arr = grp_indices.to_numpy()
            n_bin = len(idx_arr)
            if n_bin == 0:
                continue
            mean_abs_gap = float(np.mean(abs_gap[idx_arr]))
            mean_claimed_edge = float(np.mean(edge_blend[idx_arr]))
            mean_realized_edge = float(np.mean(y[idx_arr]) - np.mean(p_mkt[idx_arr]))

            calib_entry = {
                "panel": p_name,
                "bin": bin_idx,
                "n": n_bin,
                "mean_abs_gap": mean_abs_gap,
                "mean_claimed_edge": mean_claimed_edge,
                "mean_realized_edge": mean_realized_edge,
            }
            calib_records.append(calib_entry)
            panel_calib_bins.append(calib_entry)

        # LS fit over bins with mean_claimed_edge > 0.01
        qual_bins = [b for b in panel_calib_bins if b["mean_claimed_edge"] > 0.01]
        best_ls_fit = None
        if len(qual_bins) > 0:
            best_sse = float("inf")
            qual_n = np.array([b["n"] for b in qual_bins], dtype=float)
            qual_abs_gap = np.array([b["mean_abs_gap"] for b in qual_bins], dtype=float)
            qual_claimed = np.array([b["mean_claimed_edge"] for b in qual_bins], dtype=float)
            qual_realized = np.array([b["mean_realized_edge"] for b in qual_bins], dtype=float)

            for k in knee_grid:
                k_val = float(k)
                for t in tau_grid:
                    t_val = float(t)
                    factors = concave_shrink_factor(qual_abs_gap, k_val, t_val)
                    resids = qual_realized - qual_claimed * factors
                    sse = float(np.sum(qual_n * (resids ** 2)))
                    if sse < best_sse:
                        best_sse = sse
                        best_ls_fit = [k_val, t_val]

        # Summary computation
        best_wf = min(panel_grid_results, key=lambda x: x["wf_ll"])
        prod_matches = [r for r in panel_grid_results if r["is_production"]]
        prod_wf = prod_matches[0] if prod_matches else None
        prod_wf_ll = prod_wf["wf_ll"] if prod_wf else float("nan")

        delta = float(prod_wf_ll - best_wf["wf_ll"]) if prod_wf else float("nan")

        # on_grid_boundary: knee or tau at a grid edge
        on_grid_boundary = bool(
            np.isclose(best_wf["knee"], knee_grid[0])
            or np.isclose(best_wf["knee"], knee_grid[-1])
            or np.isclose(best_wf["tau"], tau_grid[0])
            or np.isclose(best_wf["tau"], tau_grid[-1])
        )

        # Supplementary curve (added after the smoke test, labeled as such in the
        # README): the pre-registered curve above averages over all rows, where
        # mean claimed edges are negative in every bin, so its LS fit is
        # unidentified. The shrink in production only ever applies to rows where
        # the blend claims a positive edge, so the same curve is also computed on
        # that subset. The pre-registered primary read (walk-forward log-loss)
        # is unaffected.
        claimed_mask = edge_blend > 0
        n_claimed = int(np.sum(claimed_mask))
        claimed_calib: List[Dict[str, Any]] = []
        best_ls_claimed = None
        if n_claimed >= 200:
            cg_abs = np.abs(gap_raw[claimed_mask])
            cg_edges = np.unique(np.quantile(cg_abs, np.linspace(0.0, 1.0, 11)))
            cg_bins = np.clip(np.searchsorted(cg_edges, cg_abs, side="right") - 1, 0, len(cg_edges) - 2)
            for b_idx in range(len(cg_edges) - 1):
                sel = cg_bins == b_idx
                if not np.any(sel):
                    continue
                claimed_calib.append({
                    "panel": p_name,
                    "bin": int(b_idx),
                    "n": int(np.sum(sel)),
                    "mean_abs_gap": float(np.mean(cg_abs[sel])),
                    "mean_claimed_edge": float(np.mean(edge_blend[claimed_mask][sel])),
                    "mean_realized_edge": float(np.mean(y[claimed_mask][sel]) - np.mean(p_mkt[claimed_mask][sel])),
                })
            qual_c = [b for b in claimed_calib if b["mean_claimed_edge"] > 0.01]
            if qual_c:
                qn = np.array([b["n"] for b in qual_c], dtype=float)
                qg = np.array([b["mean_abs_gap"] for b in qual_c], dtype=float)
                qc = np.array([b["mean_claimed_edge"] for b in qual_c], dtype=float)
                qr = np.array([b["mean_realized_edge"] for b in qual_c], dtype=float)
                best_sse_c = float("inf")
                for k in knee_grid:
                    for t in tau_grid:
                        sse_c = float(np.sum(qn * (qr - qc * concave_shrink_factor(qg, float(k), float(t))) ** 2))
                        if sse_c < best_sse_c:
                            best_sse_c = sse_c
                            best_ls_claimed = [float(k), float(t)]
        for entry in claimed_calib:
            calib_claimed_records.append(entry)

        summary_data[p_name] = {
            "argmin": [best_wf["knee"], best_wf["tau"]],
            "wf_ll": best_wf["wf_ll"],
            "production_wf_ll": prod_wf_ll,
            "delta": delta,
            "on_grid_boundary": on_grid_boundary,
            "ls_fit": best_ls_fit,
            "n_claimed_rows": n_claimed,
            "ls_fit_claimed": best_ls_claimed,
        }

    # Write results/job1b_shrink_fit.csv
    df_shrink = pd.DataFrame(shrink_records)
    df_shrink = df_shrink.sort_values(by=["panel", "knee", "tau"])
    out_shrink_csv = RESULTS_DIR / "job1b_shrink_fit.csv"
    df_shrink.to_csv(out_shrink_csv, index=False)

    # Write results/job1b_calibration_curve.csv
    df_calib = pd.DataFrame(calib_records)
    df_calib = df_calib.sort_values(by=["panel", "bin"])
    out_calib_csv = RESULTS_DIR / "job1b_calibration_curve.csv"
    df_calib.to_csv(out_calib_csv, index=False)

    # Write results/job1b_calibration_curve_claimed.csv (supplementary)
    df_calib_claimed = pd.DataFrame(calib_claimed_records)
    if not df_calib_claimed.empty:
        df_calib_claimed = df_calib_claimed.sort_values(by=["panel", "bin"])
    out_calib_claimed_csv = RESULTS_DIR / "job1b_calibration_curve_claimed.csv"
    df_calib_claimed.to_csv(out_calib_claimed_csv, index=False)

    # Write results/job1b_summary.json
    out_summary_json = RESULTS_DIR / "job1b_summary.json"
    with open(out_summary_json, "w") as f:
        json.dump(summary_data, f, indent=2)

    # Console summary
    print("=== Job 1b Shrink Fit Summary ===")
    for p_name, p_sum in summary_data.items():
        print(
            f"Panel: {p_name} | Best (knee, tau): {p_sum['argmin']} | "
            f"WF LL: {p_sum['wf_ll']:.6f} | Prod WF LL: {p_sum['production_wf_ll']:.6f} | "
            f"Delta: {p_sum['delta']:.6f} | On boundary: {p_sum['on_grid_boundary']} | "
            f"LS fit: {p_sum['ls_fit']} | LS fit (claimed subset): {p_sum['ls_fit_claimed']}"
        )


if __name__ == "__main__":
    main()
