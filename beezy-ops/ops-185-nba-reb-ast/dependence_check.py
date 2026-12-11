"""Preregistered pre-fit dependence measurement for OPS-185.

Decision rule (v1):
    Use shared-draw-only dependence for v1. Add a residual Gaussian copula only
    if the conditional variance ratio Var(R+A|.) / [Var(R|.) + Var(A|.)] falls
    outside [0.95, 1.05] overall or deviates >10% in a major role stratum AND
    improves dev RA log-loss by >0.001 with LB95 > 0.
"""

import argparse
from typing import Any, Dict, Sequence

import numpy as np
import pandas as pd


def compute_log_residuals(
    df: pd.DataFrame,
    pace_col: str = "t1_pace",
    pace_ref: float = 100.0,
) -> pd.DataFrame:
    """Compute pregame lambdas (rate36 * exp_minutes/36 * pace_adj) and log residuals."""
    out = df.copy()
    pace_adj = (
        out[pace_col].astype(float) / pace_ref
        if pace_col in out.columns
        else 1.0
    )
    min_factor = out["exp_minutes"].astype(float) / 36.0

    lam_reb = (
        out["lam_reb"].astype(float)
        if "lam_reb" in out.columns
        else out["reb36_mu"].astype(float) * min_factor * pace_adj
    )
    lam_ast = (
        out["lam_ast"].astype(float)
        if "lam_ast" in out.columns
        else out["ast36_mu"].astype(float) * min_factor * pace_adj
    )

    out["lam_reb"] = np.clip(lam_reb, 1e-6, None)
    out["lam_ast"] = np.clip(lam_ast, 1e-6, None)
    out["z_reb"] = np.log1p(out["reb"].astype(float)) - np.log1p(out["lam_reb"])
    out["z_ast"] = np.log1p(out["ast"].astype(float)) - np.log1p(out["lam_ast"])
    return out


def _ols_residuals(y: np.ndarray, X: np.ndarray) -> np.ndarray:
    """Return OLS residuals of y regressed on [1, X]."""
    design = np.column_stack([np.ones(len(y)), X]) if X.size else np.ones((len(y), 1))
    beta, _, _, _ = np.linalg.lstsq(design, y, rcond=None)
    return y - design @ beta


def _design_matrix(df: pd.DataFrame, cond_cols: Sequence[str]) -> np.ndarray:
    """Build numeric conditioning matrix from available columns."""
    cols = [c for c in cond_cols if c in df.columns]
    if not cols:
        return np.empty((len(df), 0), dtype=float)
    return df[cols].astype(float).to_numpy()


def _variance_ratio(r: np.ndarray, a: np.ndarray, X: np.ndarray) -> float:
    """Compute Var(R+A|X) / [Var(R|X) + Var(A|X)] using OLS residuals."""
    if len(r) < 3:
        return float("nan")
    res_r = _ols_residuals(r, X)
    res_a = _ols_residuals(a, X)
    res_ra = _ols_residuals(r + a, X)
    denom = float(np.var(res_r, ddof=1) + np.var(res_a, ddof=1))
    if denom <= 0.0:
        return float("nan")
    return float(np.var(res_ra, ddof=1) / denom)


def run_dependence_check(
    df: pd.DataFrame,
    cond_cols: Sequence[str] = ("realized_minutes", "t1_pace", "t1_pts"),
    pos_col: str = "pos_group",
    ast_col: str = "ast36_mu",
) -> Dict[str, Any]:
    """Measure raw/conditional residual correlation and variance ratios."""
    work = compute_log_residuals(df)
    z_r = work["z_reb"].to_numpy(dtype=float)
    z_a = work["z_ast"].to_numpy(dtype=float)

    raw_corr = float(np.corrcoef(z_r, z_a)[0, 1]) if len(work) > 1 else float("nan")

    X = _design_matrix(work, cond_cols)
    cz_r = _ols_residuals(z_r, X)
    cz_a = _ols_residuals(z_a, X)
    cond_corr = float(np.corrcoef(cz_r, cz_a)[0, 1]) if len(work) > 2 else float("nan")

    r_vals = work["reb"].to_numpy(dtype=float)
    a_vals = work["ast"].to_numpy(dtype=float)
    vr_overall = _variance_ratio(r_vals, a_vals, X)

    vr_by_pos: Dict[str, float] = {}
    if pos_col in work.columns:
        for group, grp_df in work.groupby(pos_col, observed=True):
            X_g = _design_matrix(grp_df, cond_cols)
            vr_by_pos[str(group)] = _variance_ratio(
                grp_df["reb"].to_numpy(dtype=float),
                grp_df["ast"].to_numpy(dtype=float),
                X_g,
            )

    vr_by_ast_tercile: Dict[str, float] = {}
    if ast_col in work.columns and len(work) >= 3:
        ast_vals = work[ast_col].astype(float)
        labels = ["T1_low", "T2_mid", "T3_high"]
        try:
            terciles = pd.qcut(ast_vals, 3, labels=labels)
        except ValueError:
            terciles = pd.qcut(ast_vals.rank(method="first"), 3, labels=labels)
        for tercile, grp_df in work.assign(_ast_tercile=terciles).groupby("_ast_tercile", observed=True):
            X_t = _design_matrix(grp_df, cond_cols)
            vr_by_ast_tercile[str(tercile)] = _variance_ratio(
                grp_df["reb"].to_numpy(dtype=float),
                grp_df["ast"].to_numpy(dtype=float),
                X_t,
            )

    return {
        "n": int(len(work)),
        "raw_corr": raw_corr,
        "cond_corr": cond_corr,
        "variance_ratio_overall": vr_overall,
        "variance_ratio_by_pos": vr_by_pos,
        "variance_ratio_by_ast_tercile": vr_by_ast_tercile,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run preregistered pre-fit dependence check for OPS-185."
    )
    parser.add_argument(
        "--run",
        action="store_true",
        help="Explicit flag required to execute the dependence check.",
    )
    parser.add_argument(
        "--frame",
        default=None,
        help="Path to MOD-36 frame parquet (defaults to fit.build_fit_frame() 2022-25 bank).",
    )
    parser.add_argument(
        "--outcomes",
        default=None,
        help="Path to outcomes parquet (used only when --frame is given).",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Optional JSON output path.",
    )
    args = parser.parse_args()

    if not args.run:
        raise SystemExit("Refusing to run without explicit --run flag.")

    import json

    if args.frame is None:
        import fit

        joined = fit.build_fit_frame()
    else:
        import config
        import data_assembly

        frame = data_assembly.load_frame(args.frame)
        outcomes = data_assembly.load_outcomes(args.outcomes or config.OUTCOMES_PATH)
        joined = frame.merge(outcomes, on=["game_id", "person_id"], how="inner")

    results = run_dependence_check(joined)
    if args.out:
        with open(args.out, "w") as fh:
            json.dump(results, fh, indent=2)
    print(results)


if __name__ == "__main__":
    main()
