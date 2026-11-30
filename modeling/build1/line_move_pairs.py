"""Change B: Pair opening prices with closing prices quoted at the opening line across line moves."""
from __future__ import annotations

import numpy as np
import pandas as pd

from modeling.build1.models import (
    attach_close_target,
    clustered_student_t,
    clv_pct_from_prices,
    grade_bet_rule,
    grade_close_predictions,
)

LINE_MOVE_MIN_BOOKS_GRID = (1, 2, 3)
LINE_MOVE_TRAIN_SCOPE_GRID = ("all", "direct_1", "same_only")


def pair_counts_summary(df: pd.DataFrame) -> dict:
    """Count same-line pairs and line-move pairs directly priced at `open_line` by book depth."""
    n_total = int(len(df))
    same = df["is_same_line"].to_numpy(dtype=bool)
    n_at_open = df["n_close_at_open"].fillna(0).to_numpy(dtype=int)
    p_at_open = df["p_close_at_open"].to_numpy(dtype=float)
    has_p = np.isfinite(p_at_open)

    lm = ~same
    n_same = int(same.sum())
    n_lm_total = int(lm.sum())
    n_lm_ge1 = int((lm & (n_at_open >= 1) & has_p).sum())
    n_lm_ge2 = int((lm & (n_at_open >= 2) & has_p).sum())
    n_lm_ge3 = int((lm & (n_at_open >= 3) & has_p).sum())

    return {
        "n_total": n_total,
        "n_same_line": n_same,
        "n_line_move_total": n_lm_total,
        "n_line_move_ge1": n_lm_ge1,
        "n_line_move_ge2": n_lm_ge2,
        "n_line_move_ge3": n_lm_ge3,
        "n_direct_1": n_same + n_lm_ge1,
        "n_direct_2": n_same + n_lm_ge2,
        "n_direct_3": n_same + n_lm_ge3,
        "pairs_added_ge1_vs_ge3": n_lm_ge1 - n_lm_ge3,
        "pairs_added_ge2_vs_ge3": n_lm_ge2 - n_lm_ge3,
        "direct_coverage_ge1_pct": round(100.0 * (n_same + n_lm_ge1) / max(n_total, 1), 2),
        "direct_coverage_ge3_pct": round(100.0 * (n_same + n_lm_ge3) / max(n_total, 1), 2),
    }


def build_line_move_train_mask(df: pd.DataFrame, scope: str = "all") -> np.ndarray:
    """Return boolean training-row mask for `all`, `direct_1` (same-line or n_close_at_open>=1), or `same_only`."""
    n = len(df)
    if scope == "all":
        return np.ones(n, dtype=bool)
    same = df["is_same_line"].to_numpy(dtype=bool)
    if scope == "same_only":
        return same
    if scope == "direct_1":
        n_at_open = df["n_close_at_open"].fillna(0).to_numpy(dtype=int)
        p_at_open = df["p_close_at_open"].to_numpy(dtype=float)
        return same | ((n_at_open >= 1) & np.isfinite(p_at_open))
    raise ValueError(f"Unknown line-move training scope: {scope!r}")


def attach_paired_close_target(
    df: pd.DataFrame,
    line_shift_beta: float,
    min_n_close_at_open: int = 1,
) -> pd.Series:
    """Wrapper around `attach_close_target` defaulting to min_n_close_at_open=1."""
    return attach_close_target(df, line_shift_beta, min_n_close_at_open=min_n_close_at_open)


def grade_line_move_price_clv(
    scored_df: pd.DataFrame,
    fire_mask: np.ndarray,
    bet_over: np.ndarray,
) -> dict:
    """Compute direct open-line closing price CLV on fired line-move rows that closed with an open-line quote."""
    fire = np.asarray(fire_mask, dtype=bool)
    lm_fire = fire & (~scored_df["is_same_line"].to_numpy(dtype=bool))
    n_lm_fire = int(lm_fire.sum())
    if n_lm_fire == 0:
        return {"n_lm_fires": 0, "n_lm_priced_at_open": 0, "lm_price_clv_at_open_pct": None}

    sel_over = np.asarray(bet_over, dtype=bool)[lm_fire]
    open_am = np.where(
        sel_over,
        scored_df["open_over_odds"].to_numpy(dtype=float)[lm_fire],
        scored_df["open_under_odds"].to_numpy(dtype=float)[lm_fire],
    )
    cl_am = np.where(
        sel_over,
        scored_df["med_close_over_at_open"].to_numpy(dtype=float)[lm_fire],
        scored_df["med_close_under_at_open"].to_numpy(dtype=float)[lm_fire],
    )
    ok = np.isfinite(open_am) & np.isfinite(cl_am) & (np.abs(open_am) >= 100.0) & (np.abs(cl_am) >= 100.0)
    n_ok = int(ok.sum())
    if n_ok == 0:
        return {"n_lm_fires": n_lm_fire, "n_lm_priced_at_open": 0, "lm_price_clv_at_open_pct": None}

    vals = np.array([clv_pct_from_prices(o, c) for o, c in zip(open_am[ok], cl_am[ok])], dtype=float)
    dates = scored_df["date"].to_numpy()[lm_fire][ok]
    return {
        "n_lm_fires": n_lm_fire,
        "n_lm_priced_at_open": n_ok,
        "lm_price_clv_at_open_pct": clustered_student_t(vals, dates),
    }


def score_same_line_side_by_side(
    scored_df: pd.DataFrame,
    model_col: str,
    threshold: float = 0.01,
    max_edge: float | None = 0.08,
) -> dict:
    """Report same-line close-prediction & bet-rule metrics alongside all-rows results."""
    same_df = scored_df[scored_df["is_same_line"].to_numpy(dtype=bool)].copy()
    if len(same_df) == 0:
        return {"n_same_line": 0}
    close_stats = grade_close_predictions(same_df, model_col=model_col)
    bet_stats = grade_bet_rule(
        same_df,
        model_col=model_col,
        threshold=threshold,
        max_edge=max_edge,
        include_line_move_at_open=False,
    )
    return {
        "n_same_line": int(len(same_df)),
        "close_eval": close_stats,
        "bet_rule": bet_stats,
    }
