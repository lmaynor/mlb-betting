"""Job 2: Capability-mask Stage-3 damper threshold fitting.

Replays the Stage-3 damper formula against settled board outcomes, validates
against banked census decisions, grid-searches 5 threshold parameters on the
fit window (<= 2026-11-03), and evaluates the selected combination out-of-sample
on the validation window (>= 2026-11-04).

Citations:
  - damper: ev/capability_mask.py (apply_winners_curse_damper)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from blend_math import PROD_DAMPER, damper, log_loss

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RESULTS_DIR = ROOT_DIR / "results"


def score_damper_combo(
    df: pd.DataFrame,
    veto_cap: float,
    knee: float,
    slope: float,
    peer_gap: float,
    corrob_cap: float,
) -> Tuple[int, float, float]:
    """Run damper on dataframe and compute (n_passed, ll, roi)."""
    n_rows = len(df)
    if n_rows == 0:
        return 0, float("nan"), float("nan")

    p_model = df["p_model"].to_numpy(dtype=float)
    q_book = df["q_book"].to_numpy(dtype=float)
    p_peer_med = df["p_peer_med"].to_numpy(dtype=float)
    n_peer_books = df["n_peer_books"].to_numpy(dtype=float)
    has_sharp_peer = df["has_sharp_peer"].to_numpy(dtype=bool)
    sharp_ref_book = df["sharp_ref_book"].to_numpy()
    outcome = df["outcome"].to_numpy(dtype=float)
    best_over_dec = df["best_over_dec"].to_numpy(dtype=float)

    passed, p_effective, _ = damper(
        p_model=p_model,
        q_book=q_book,
        p_peer_med=p_peer_med,
        n_peer_books=n_peer_books,
        has_sharp_peer=has_sharp_peer,
        sharp_ref_book=sharp_ref_book,
        veto_cap=veto_cap,
        knee=knee,
        slope=slope,
        peer_gap=peer_gap,
        corrob_cap=corrob_cap,
    )

    n_passed = int(np.sum(passed))
    if n_passed == 0:
        return 0, float("nan"), float("nan")

    p_eff_passed = p_effective[passed]
    out_passed = outcome[passed]
    dec_passed = best_over_dec[passed]

    ll = log_loss(p_eff_passed, out_passed)
    # ROI = mean((best_over_dec - 1) where outcome==1 else -1)
    roi_arr = np.where(out_passed == 1.0, dec_passed - 1.0, -1.0)
    roi = float(np.mean(roi_arr))

    return n_passed, ll, roi


def main() -> None:
    parser = argparse.ArgumentParser(description="RES-14 Job 2 Mask Threshold Fit")
    parser.add_argument("--smoke", action="store_true", help="Run smoke test with reduced grid and dates")
    args = parser.parse_args()
    smoke = args.smoke

    board_csv = DATA_DIR / "board_panel.csv"
    if not board_csv.is_file():
        print(f"Error: Missing input data in {DATA_DIR}", file=sys.stderr)
        sys.exit(1)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    df_board = pd.read_csv(board_csv, low_memory=False)

    # Filter to stage 3 rows with outcome not NaN
    stage3_settled = df_board[
        df_board["stage"].isin(["stage3_veto", "stage3_damped_pass"])
        & df_board["outcome"].notna()
    ].copy()

    # NFL excluded per pre-registration
    n_nfl_excluded = int((stage3_settled["sport"] == "nfl").sum())
    print(f"Excluded {n_nfl_excluded} NFL stage-3 settled rows per pre-registration.")

    # Target population: sport in {nba, nhl}
    pop = stage3_settled[stage3_settled["sport"].isin(["nba", "nhl"])].copy()
    pop = pop.reset_index(drop=True)

    # Correctness gate FIRST: run damper() at PROD_DAMPER over population
    gate_passed, _, gate_reason = damper(
        p_model=pop["p_model"].to_numpy(dtype=float),
        q_book=pop["q_book"].to_numpy(dtype=float),
        p_peer_med=pop["p_peer_med"].to_numpy(dtype=float),
        n_peer_books=pop["n_peer_books"].to_numpy(dtype=float),
        has_sharp_peer=pop["has_sharp_peer"].to_numpy(dtype=bool),
        sharp_ref_book=pop["sharp_ref_book"].to_numpy(),
        veto_cap=PROD_DAMPER["veto_cap"],
        knee=PROD_DAMPER["knee"],
        slope=PROD_DAMPER["slope"],
        peer_gap=PROD_DAMPER["peer_gap"],
        corrob_cap=PROD_DAMPER["corrob_cap"],
    )

    passed_expected = (pop["reason_code"] == "DAMPER_PASSED").to_numpy(dtype=bool)
    gate_agreement = float(np.mean(gate_passed == passed_expected))

    # Also compare veto reason where both veto
    both_veto_mask = (~gate_passed) & (~passed_expected)
    if np.any(both_veto_mask):
        expected_reason = pop["reason_code"].to_numpy()
        veto_reason_agree = float(np.mean(gate_reason[both_veto_mask] == expected_reason[both_veto_mask]))
    else:
        veto_reason_agree = 1.0

    print(f"Gate Agreement Rate: {gate_agreement:.6f} (veto reason agreement: {veto_reason_agree:.6f})")
    if gate_agreement < 0.995:
        print(
            f"WARNING: Correctness gate failed! Agreement rate {gate_agreement:.4f} is below 0.995!",
            file=sys.stderr,
        )

    # Smoke mode uses the reduced grid below on the FULL population, so both the
    # fit window and the validation window are exercised end to end.

    n_population = len(pop)

    # Windows
    fit_df = pop[pop["day"] <= "2026-11-03"].copy()
    val_df = pop[pop["day"] >= "2026-11-04"].copy()

    n_fit = len(fit_df)
    n_validation = len(val_df)

    # Grid definition
    if smoke:
        veto_caps = [0.11, 0.12, 0.14]
        knees = [0.065, 0.08, 0.095]
        slopes = [0.50]
        peer_gaps = [0.0075, 0.015, 0.0225]
        corrob_caps = [0.05, 0.06, 0.08]
        min_passed_select = 100
    else:
        veto_caps = [0.09, 0.10, 0.11, 0.12, 0.14, 0.16, 9.99]
        knees = [0.05, 0.065, 0.08, 0.095, 0.11]
        slopes = [0.25, 0.50, 0.75, 1.00]
        peer_gaps = [0.0, 0.0075, 0.015, 0.0225, 0.03]
        corrob_caps = [0.04, 0.05, 0.06, 0.08, 0.10]
        min_passed_select = 500

    surface_records: List[Dict[str, Any]] = []

    for vc in veto_caps:
        for k in knees:
            for s in slopes:
                for pg in peer_gaps:
                    for cc in corrob_caps:
                        is_prod = bool(
                            np.isclose(vc, PROD_DAMPER["veto_cap"])
                            and np.isclose(k, PROD_DAMPER["knee"])
                            and np.isclose(s, PROD_DAMPER["slope"])
                            and np.isclose(pg, PROD_DAMPER["peer_gap"])
                            and np.isclose(cc, PROD_DAMPER["corrob_cap"])
                        )

                        n_passed, ll_fit, roi_fit = score_damper_combo(
                            fit_df, vc, k, s, pg, cc
                        )

                        surface_records.append({
                            "veto_cap": vc,
                            "knee": k,
                            "slope": s,
                            "peer_gap": pg,
                            "corrob_cap": cc,
                            "n_passed": n_passed,
                            "ll_fit": ll_fit,
                            "roi_fit": roi_fit,
                            "is_production": is_prod,
                        })

    # In-sample selection: among combos with n_passed >= min_passed_select, argmin ll_fit
    qual_combos = [
        r for r in surface_records
        if r["n_passed"] >= min_passed_select and not np.isnan(r["ll_fit"])
    ]
    if qual_combos:
        selected_record = min(qual_combos, key=lambda x: x["ll_fit"])
    else:
        # Fallback to minimum LL if none meet the volume threshold
        valid_ll_combos = [r for r in surface_records if not np.isnan(r["ll_fit"])]
        selected_record = min(valid_ll_combos, key=lambda x: x["ll_fit"]) if valid_ll_combos else surface_records[0]

    # Find production record in surface
    prod_surface_matches = [r for r in surface_records if r["is_production"]]
    prod_record = prod_surface_matches[0] if prod_surface_matches else None

    # Score on validation window
    # Selected combo on validation
    sel_n_val, sel_ll_val, sel_roi_val = score_damper_combo(
        val_df,
        selected_record["veto_cap"],
        selected_record["knee"],
        selected_record["slope"],
        selected_record["peer_gap"],
        selected_record["corrob_cap"],
    )

    # Production combo on validation
    prod_n_val, prod_ll_val, prod_roi_val = score_damper_combo(
        val_df,
        PROD_DAMPER["veto_cap"],
        PROD_DAMPER["knee"],
        PROD_DAMPER["slope"],
        PROD_DAMPER["peer_gap"],
        PROD_DAMPER["corrob_cap"],
    )

    if not np.isnan(prod_ll_val) and not np.isnan(sel_ll_val):
        delta_ll_val = float(prod_ll_val - sel_ll_val)
    else:
        delta_ll_val = float("nan")

    # Write results/job2_surface.csv
    df_surface = pd.DataFrame(surface_records)
    df_surface = df_surface.sort_values(
        by=["veto_cap", "knee", "slope", "peer_gap", "corrob_cap"],
    )
    out_surface_csv = RESULTS_DIR / "job2_surface.csv"
    df_surface.to_csv(out_surface_csv, index=False)

    # Summary data structure
    prod_params = {
        "veto_cap": PROD_DAMPER["veto_cap"],
        "knee": PROD_DAMPER["knee"],
        "slope": PROD_DAMPER["slope"],
        "peer_gap": PROD_DAMPER["peer_gap"],
        "corrob_cap": PROD_DAMPER["corrob_cap"],
    }
    sel_params = {
        "veto_cap": selected_record["veto_cap"],
        "knee": selected_record["knee"],
        "slope": selected_record["slope"],
        "peer_gap": selected_record["peer_gap"],
        "corrob_cap": selected_record["corrob_cap"],
    }

    summary_data = {
        "gate_agreement": gate_agreement,
        "n_population": n_population,
        "n_fit": n_fit,
        "n_validation": n_validation,
        "production": {
            "params": prod_params,
            "ll_fit": prod_record["ll_fit"] if prod_record else float("nan"),
            "roi_fit": prod_record["roi_fit"] if prod_record else float("nan"),
            "n_passed_fit": prod_record["n_passed"] if prod_record else 0,
            "ll_val": prod_ll_val,
            "roi_val": prod_roi_val,
            "n_passed_val": prod_n_val,
        },
        "selected": {
            "params": sel_params,
            "ll_fit": selected_record["ll_fit"],
            "roi_fit": selected_record["roi_fit"],
            "n_passed_fit": selected_record["n_passed"],
            "ll_val": sel_ll_val,
            "roi_val": sel_roi_val,
            "n_passed_val": sel_n_val,
        },
        "delta_ll_val": delta_ll_val,
    }

    out_summary_json = RESULTS_DIR / "job2_summary.json"
    with open(out_summary_json, "w") as f:
        json.dump(summary_data, f, indent=2)

    # Console summary
    print("=== Job 2 Mask Threshold Fit Summary ===")
    print(f"Correctness Gate Agreement: {gate_agreement:.6f}")
    print(f"Population: {n_population} rows | Fit: {n_fit} rows | Validation: {n_validation} rows")
    print("Production Combo:")
    print(
        f"  Fit: n_passed={summary_data['production']['n_passed_fit']}, "
        f"LL={summary_data['production']['ll_fit']:.6f}, "
        f"ROI={summary_data['production']['roi_fit']:.4f}"
    )
    print(
        f"  Val: n_passed={summary_data['production']['n_passed_val']}, "
        f"LL={summary_data['production']['ll_val']:.6f}, "
        f"ROI={summary_data['production']['roi_val']:.4f}"
    )
    print("Selected Combo:")
    print(f"  Params: {sel_params}")
    print(
        f"  Fit: n_passed={summary_data['selected']['n_passed_fit']}, "
        f"LL={summary_data['selected']['ll_fit']:.6f}, "
        f"ROI={summary_data['selected']['roi_fit']:.4f}"
    )
    print(
        f"  Val: n_passed={summary_data['selected']['n_passed_val']}, "
        f"LL={summary_data['selected']['ll_val']:.6f}, "
        f"ROI={summary_data['selected']['roi_val']:.4f}"
    )
    print(f"Out-of-sample Delta LL (Prod - Selected): {delta_ll_val:.6f}")


if __name__ == "__main__":
    main()
