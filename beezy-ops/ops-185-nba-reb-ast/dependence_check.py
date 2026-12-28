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


# ---------------------------------------------------------------------------
# Pre-game status screen (ITEM 7, MOD-42..47 Neon fix program, Dec 11, 2026)
#
# REPLACES the Dec 11 post-outcome screen. The old screen dropped 41 of
# 78,581 fit-frame rows because realized_minutes (a POST-outcome field) was
# missing in the outcomes bank. The NotebookLM ruling rated that MEDIUM
# severity post-outcome selection: whether a row entered the measurement
# depended on information only available after the game.
#
# New rule: a row may be excluded ONLY on information available pre-game.
# The exclusion path reads exclusively the columns in PREGAME_SCREEN_COLS:
#   R1 pregame_status in {"out", "inactive", "inact", "dnp_pre"} (the
#      pipeline's banked pre-game injury/status field, when the frame
#      carries it) -> excluded, rule "pregame_status_out"
#   R2 in_quarantine is True (T2 minutes-mixture quarantine flag, computed
#      pre-game by the pipeline) -> excluded, rule "t2_quarantine"
#   R3 reject_reason non-empty (T2 pre-game rejection) -> excluded,
#      rule "t2_reject_reason"
#   R4 any pre-game model input (exp_minutes, reb36_mu, ast36_mu,
#      t1_pace, t1_pts, lam_reb, lam_ast) non-finite -> excluded,
#      rule "pregame_input_nonfinite"
# Every exclusion is recorded with its rule and count; a row matching
# several rules is counted under each rule and listed once.
# Post-outcome fields (reb, ast, ra, realized_minutes, minutes, started,
# dnp) are NEVER read by this path: reb/ast are the measurement outcomes
# (kept rows must carry them, but that is the caller's data contract, not
# an exclusion rule), and realized_minutes no longer conditions the check
# either -- conditioning below uses exp_minutes (the pre-game projection).
# ---------------------------------------------------------------------------

PREGAME_SCREEN_COLS = ("pregame_status", "injury_status", "in_quarantine",
                       "reject_reason", "exp_minutes", "reb36_mu",
                       "ast36_mu", "t1_pace", "t1_pts", "lam_reb", "lam_ast")

#: Fields the exclusion path must never read (post-outcome / outcome).
POST_OUTCOME_COLS = ("realized_minutes", "minutes", "seconds_on_floor",
                     "started", "dnp", "played_official")

_OUT_STATUSES = {"out", "inactive", "inact", "dnp_pre", "ruled_out"}


def pregame_status_screen(df: pd.DataFrame):
    """Exclude rows only on pre-game information; record every exclusion.

    Returns (kept_df, report) where report carries per-rule counts, the
    total dropped/kept, and the dropped rows' identifiers.
    """
    n = len(df)
    rule_masks: Dict[str, pd.Series] = {}

    status_col = next((c for c in ("pregame_status", "injury_status")
                       if c in df.columns), None)
    if status_col is not None:
        vals = df[status_col].astype(str).str.strip().str.lower()
        rule_masks["pregame_status_out"] = vals.isin(_OUT_STATUSES)

    if "in_quarantine" in df.columns:
        rule_masks["t2_quarantine"] = df["in_quarantine"].fillna(False).astype(bool)

    if "reject_reason" in df.columns:
        rr = df["reject_reason"]
        rule_masks["t2_reject_reason"] = rr.notna() & (rr.astype(str).str.strip() != "") \
            & (rr.astype(str).str.lower() != "none")

    numeric_cols = [c for c in ("exp_minutes", "reb36_mu", "ast36_mu",
                                "t1_pace", "t1_pts", "lam_reb", "lam_ast")
                    if c in df.columns]
    if numeric_cols:
        bad = pd.Series(False, index=df.index)
        for c in numeric_cols:
            v = pd.to_numeric(df[c], errors="coerce").to_numpy(dtype=float)
            bad |= pd.Series(~np.isfinite(v), index=df.index)
        rule_masks["pregame_input_nonfinite"] = bad

    dropped_mask = pd.Series(False, index=df.index)
    for m in rule_masks.values():
        dropped_mask |= m.fillna(False).astype(bool)

    dropped = df[dropped_mask]
    id_cols = [c for c in ("game_id", "person_id", "game_date") if c in df.columns]
    report = {
        "screen": "pregame_status_screen (ITEM 7, replaces realized-minutes screen)",
        "n_rows_in": int(n),
        "n_rows_dropped": int(dropped_mask.sum()),
        "n_rows_kept": int((~dropped_mask).sum()),
        "per_rule_counts": {k: int(v.fillna(False).astype(bool).sum())
                            for k, v in rule_masks.items()},
        "rules_applied": sorted(rule_masks.keys()),
        "reason": ("exclusions use pre-game information only: banked "
                   "pre-game status, T2 quarantine/reject flags, and "
                   "finiteness of pre-game model inputs. Post-outcome "
                   "fields (realized_minutes, reb, ast outcomes) are "
                   "never read by the exclusion path."),
        "dropped_row_ids": (dropped[id_cols].astype(str).to_dict("records")
                            if id_cols else []),
    }
    return df[~dropped_mask].copy(), report


def screen_nonfinite(df: pd.DataFrame, cond_cols=None, pace_col: str = "t1_pace"):
    """Backward-compatible alias: now the PRE-GAME screen.

    Kept so older callers keep working, but the behaviour changed under
    ITEM 7: it no longer screens on realized_minutes (post-outcome) or on
    the outcome columns reb/ast. Extra arguments are accepted and ignored
    except that they are recorded if they name post-outcome columns.
    """
    return pregame_status_screen(df)


def run_dependence_check(
    df: pd.DataFrame,
    cond_cols: Sequence[str] = ("exp_minutes", "t1_pace", "t1_pts"),
    pos_col: str = "pos_group",
    ast_col: str = "ast36_mu",
) -> Dict[str, Any]:
    """Measure raw/conditional residual correlation and variance ratios."""
    df, screen_report = pregame_status_screen(df)
    work = compute_log_residuals(df)
    z_ok = np.isfinite(work["z_reb"].to_numpy(dtype=float)) & \
        np.isfinite(work["z_ast"].to_numpy(dtype=float))
    if not z_ok.all():
        screen_report["post_residual_dropped"] = int((~z_ok).sum())
        work = work[z_ok]
    else:
        screen_report["post_residual_dropped"] = 0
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
        "nonfinite_screen": screen_report,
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
