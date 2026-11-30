"""Job 1a: Blend weights refitting on screen and board panels.

Fits linear logit blend parameter c per (sport, stat) cell, with Nelder-Mead
joint (a,b,c) secondary fit, and walk-forward out-of-sample evaluation.

Citations:
  - blend_p, logit, sigmoid: ev/daily_projections.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from blend_math import blend_p, fit_c_grid, log_loss, production_c

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RESULTS_DIR = ROOT_DIR / "results"


def run_cell_joint_fit(
    p_model: np.ndarray,
    p_mkt: np.ndarray,
    outcome: np.ndarray,
    fitted_c: float,
) -> tuple[float, float, float, float]:
    """Joint Nelder-Mead fit of a, b, c parameters."""
    def obj(params: np.ndarray) -> float:
        a_val, b_val, c_val = params
        p_blended = blend_p(p_model, p_mkt, c=c_val, a=a_val, b=b_val)
        return log_loss(p_blended, outcome)

    res = minimize(
        obj,
        x0=np.array([0.0, 1.0, fitted_c], dtype=float),
        method="Nelder-Mead",
        options={"maxiter": 2000},
    )
    if res.success or res.x is not None:
        a_fit, b_fit, c_fit = res.x
        return float(a_fit), float(b_fit), float(c_fit), float(res.fun)
    return float("nan"), float("nan"), float("nan"), float("nan")


def main() -> None:
    parser = argparse.ArgumentParser(description="RES-14 Job 1a Blend Weights Refit")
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
        grid = np.round(np.arange(-0.30, 1.2001, 0.05), 2)
    else:
        grid = np.round(np.arange(-0.30, 1.2001, 0.01), 2)

    fitted_records: List[Dict[str, Any]] = []
    wf_date_records: List[Dict[str, Any]] = []
    summary_data: Dict[str, Any] = {}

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

    min_train_rows = 100 if smoke else 200

    for panel_cfg in panels:
        p_name = panel_cfg["name"]
        df = pd.read_csv(panel_cfg["path"], low_memory=False)

        # Filter dropped rows
        if p_name == "board":
            df = df[df["outcome"].notna() & df["p_peer_med"].notna()].copy()
        else:
            df = df[df["outcome"].notna()].copy()

        # Date restriction in smoke mode (first 60% of unique sorted dates)
        sorted_unique_dates = sorted(df[panel_cfg["date_col"]].dropna().unique())
        if smoke:
            cutoff = int(len(sorted_unique_dates) * 0.6)
            smoke_dates = set(sorted_unique_dates[:cutoff])
            df = df[df[panel_cfg["date_col"]].isin(smoke_dates)].copy()

        rows_used = len(df)

        # Identify cells with settled n >= 100
        cell_counts = df.groupby(["sport", panel_cfg["stat_col"]]).size()
        qual_cells = cell_counts[cell_counts >= 100].index.tolist()
        qual_cells.sort()

        cells_fitted = len(qual_cells)

        for sport, stat in qual_cells:
            cell_df = df[(df["sport"] == sport) & (df[panel_cfg["stat_col"]] == stat)].copy()
            n = len(cell_df)
            unique_dates = sorted(cell_df[panel_cfg["date_col"]].dropna().unique())
            n_dates = len(unique_dates)
            date_min = str(unique_dates[0]) if unique_dates else ""
            date_max = str(unique_dates[-1]) if unique_dates else ""

            p_model = cell_df["p_model"].to_numpy(dtype=float)
            p_mkt = cell_df[panel_cfg["mkt_col"]].to_numpy(dtype=float)
            y = cell_df["outcome"].to_numpy(dtype=float)

            # Full sample fit
            fitted_c, _ = fit_c_grid(p_model, p_mkt, y, grid)
            ll_full_fitted = log_loss(blend_p(p_model, p_mkt, fitted_c), y)

            prod_c = production_c(sport, stat, trained=False)
            ll_full_prod = log_loss(blend_p(p_model, p_mkt, prod_c), y)

            if p_name == "board" and sport == "nhl":
                prod_c_trained = production_c(sport, stat, trained=True)
                ll_full_prod_trained: Any = log_loss(blend_p(p_model, p_mkt, prod_c_trained), y)
            else:
                ll_full_prod_trained = ""

            ll_full_zero = log_loss(blend_p(p_model, p_mkt, 0.0), y)

            # Joint (a,b,c) fit
            if smoke:
                joint_a, joint_b, joint_c, joint_ll = (
                    float("nan"),
                    float("nan"),
                    float("nan"),
                    float("nan"),
                )
            else:
                joint_a, joint_b, joint_c, joint_ll = run_cell_joint_fit(
                    p_model, p_mkt, y, fitted_c
                )

            # Walk-forward
            pooled_test_p_chosen: List[float] = []
            pooled_test_p_prod: List[float] = []
            pooled_test_p_zero: List[float] = []
            pooled_test_y: List[float] = []
            wf_dates_count = 0

            for d in unique_dates:
                train_mask = cell_df[panel_cfg["date_col"]] < d
                train_sub = cell_df[train_mask]
                prior_dates_count = train_sub[panel_cfg["date_col"]].nunique()

                if len(train_sub) >= min_train_rows and prior_dates_count >= panel_cfg["min_prior_dates"]:
                    # Valid test date
                    tr_p_mod = train_sub["p_model"].to_numpy(dtype=float)
                    tr_p_mkt = train_sub[panel_cfg["mkt_col"]].to_numpy(dtype=float)
                    tr_y = train_sub["outcome"].to_numpy(dtype=float)

                    c_chosen, _ = fit_c_grid(tr_p_mod, tr_p_mkt, tr_y, grid)

                    test_sub = cell_df[cell_df[panel_cfg["date_col"]] == d]
                    n_test = len(test_sub)
                    te_p_mod = test_sub["p_model"].to_numpy(dtype=float)
                    te_p_mkt = test_sub[panel_cfg["mkt_col"]].to_numpy(dtype=float)
                    te_y = test_sub["outcome"].to_numpy(dtype=float)

                    p_te_chosen = blend_p(te_p_mod, te_p_mkt, c_chosen)
                    p_te_prod = blend_p(te_p_mod, te_p_mkt, prod_c)
                    p_te_zero = blend_p(te_p_mod, te_p_mkt, 0.0)

                    ll_chosen = log_loss(p_te_chosen, te_y)
                    ll_prod = log_loss(p_te_prod, te_y)
                    ll_zero = log_loss(p_te_zero, te_y)

                    wf_date_records.append({
                        "panel": p_name,
                        "sport": sport,
                        "stat": stat,
                        "date": d,
                        "n_test": n_test,
                        "c_chosen": c_chosen,
                        "ll_chosen": ll_chosen,
                        "ll_prod": ll_prod,
                        "ll_zero": ll_zero,
                    })

                    pooled_test_p_chosen.extend(np.atleast_1d(p_te_chosen).tolist())
                    pooled_test_p_prod.extend(np.atleast_1d(p_te_prod).tolist())
                    pooled_test_p_zero.extend(np.atleast_1d(p_te_zero).tolist())
                    pooled_test_y.extend(np.atleast_1d(te_y).tolist())
                    wf_dates_count += 1

            wf_n = len(pooled_test_y)
            wf_dates = wf_dates_count
            if wf_n > 0:
                wf_ll_chosen = log_loss(pooled_test_p_chosen, pooled_test_y)
                wf_ll_prod = log_loss(pooled_test_p_prod, pooled_test_y)
                wf_ll_zero = log_loss(pooled_test_p_zero, pooled_test_y)
            else:
                wf_ll_chosen = float("nan")
                wf_ll_prod = float("nan")
                wf_ll_zero = float("nan")

            fitted_records.append({
                "panel": p_name,
                "sport": sport,
                "stat": stat,
                "n": n,
                "n_dates": n_dates,
                "date_min": date_min,
                "date_max": date_max,
                "fitted_c": fitted_c,
                "ll_full_fitted": ll_full_fitted,
                "ll_full_prod": ll_full_prod,
                "ll_full_prod_trained": ll_full_prod_trained,
                "ll_full_zero": ll_full_zero,
                "joint_a": joint_a,
                "joint_b": joint_b,
                "joint_c": joint_c,
                "joint_ll": joint_ll,
                "wf_n": wf_n,
                "wf_dates": wf_dates,
                "wf_ll_chosen": wf_ll_chosen,
                "wf_ll_prod": wf_ll_prod,
                "wf_ll_zero": wf_ll_zero,
                "prod_c": prod_c,
            })

        summary_data[p_name] = {
            "rows_used": rows_used,
            "cells_fitted": cells_fitted,
        }

        # NHL board sub-read
        if p_name == "board":
            nhl_sub: Dict[str, Any] = {}
            for nhl_stat in ["sog", "saves"]:
                nhl_sub[nhl_stat] = {}
                stat_df = df[(df["sport"] == "nhl") & (df[panel_cfg["stat_col"]] == nhl_stat)]
                pops = {
                    "all": stat_df,
                    "non-trained": stat_df[stat_df["model_src"] != "trained_v1"],
                }
                for pop_label, pop_df in pops.items():
                    n_pop = len(pop_df)
                    if n_pop == 0:
                        nhl_sub[nhl_stat][pop_label] = {
                            "fitted_c": float("nan"),
                            "n": 0,
                            "n_dates_used": 0,
                            "mean_daily_gain": float("nan"),
                            "t_stat": float("nan"),
                            "floor_test_pass": False,
                        }
                        continue

                    p_mod_sub = pop_df["p_model"].to_numpy(dtype=float)
                    p_mkt_sub = pop_df[panel_cfg["mkt_col"]].to_numpy(dtype=float)
                    y_sub = pop_df["outcome"].to_numpy(dtype=float)

                    sub_fitted_c, _ = fit_c_grid(p_mod_sub, p_mkt_sub, y_sub, grid)

                    daily_gains: List[float] = []
                    for _, day_grp in pop_df.groupby(panel_cfg["date_col"]):
                        if len(day_grp) >= 10:
                            g_mod = day_grp["p_model"].to_numpy(dtype=float)
                            g_mkt = day_grp[panel_cfg["mkt_col"]].to_numpy(dtype=float)
                            g_y = day_grp["outcome"].to_numpy(dtype=float)

                            p_0 = blend_p(g_mod, g_mkt, 0.0)
                            p_c = blend_p(g_mod, g_mkt, sub_fitted_c)
                            gain = log_loss(p_0, g_y) - log_loss(p_c, g_y)
                            daily_gains.append(gain)

                    n_dates_used = len(daily_gains)
                    if n_dates_used > 0:
                        mean_daily_gain = float(np.mean(daily_gains))
                    else:
                        mean_daily_gain = 0.0

                    if n_dates_used > 1:
                        std_gain = float(np.std(daily_gains, ddof=1))
                        t_stat = float(mean_daily_gain / (std_gain / np.sqrt(n_dates_used))) if std_gain > 0 else 0.0
                    else:
                        t_stat = 0.0

                    floor_test_pass = bool(sub_fitted_c >= 0.15 and t_stat >= 2.5)

                    nhl_sub[nhl_stat][pop_label] = {
                        "fitted_c": sub_fitted_c,
                        "n": n_pop,
                        "n_dates_used": n_dates_used,
                        "mean_daily_gain": mean_daily_gain,
                        "t_stat": t_stat,
                        "floor_test_pass": floor_test_pass,
                    }
            summary_data[p_name]["nhl_subread"] = nhl_sub

    # Write results/job1a_fitted_weights.csv
    df_fitted = pd.DataFrame(fitted_records)
    # Sort stably
    df_fitted = df_fitted.sort_values(by=["panel", "sport", "stat"])
    out_fitted_csv = RESULTS_DIR / "job1a_fitted_weights.csv"
    df_fitted.to_csv(out_fitted_csv, index=False)

    # Write results/job1a_wf_by_date.csv
    df_wf = pd.DataFrame(wf_date_records)
    if not df_wf.empty:
        df_wf = df_wf.sort_values(by=["panel", "sport", "stat", "date"])
    out_wf_csv = RESULTS_DIR / "job1a_wf_by_date.csv"
    df_wf.to_csv(out_wf_csv, index=False)

    # Write results/job1a_summary.json
    out_summary_json = RESULTS_DIR / "job1a_summary.json"
    with open(out_summary_json, "w") as f:
        json.dump(summary_data, f, indent=2)

    # Console summary
    print("=== Job 1a Blend Refit Summary ===")
    for p_name, p_sum in summary_data.items():
        print(f"Panel: {p_name} | Rows used: {p_sum['rows_used']} | Cells fitted: {p_sum['cells_fitted']}")
        if "nhl_subread" in p_sum:
            print("  NHL Sub-read:")
            for s_name, pops in p_sum["nhl_subread"].items():
                for pop_label, p_res in pops.items():
                    print(
                        f"    ({s_name}, {pop_label}): n={p_res['n']}, fitted_c={p_res['fitted_c']:.3f}, "
                        f"dates_used={p_res['n_dates_used']}, mean_gain={p_res['mean_daily_gain']:.6f}, "
                        f"t_stat={p_res['t_stat']:.3f}, floor_pass={p_res['floor_test_pass']}"
                    )


if __name__ == "__main__":
    main()
