"""Change E: Inner-fold Rebounds hardening (side-aware thresholds and book-exclusion test).

Strict anti-overfit discipline:
  - Both side-aware thresholds and any book-exclusion hypothesis are tested ONLY on
    inner out-of-sample predictions (`<= 2025-07-31`).
  - Only changes that earn their keep on inner folds are frozen and read once on Fold 2
    next to the frozen original `1pp` rule.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from modeling.build1.models import grade_bet_rule

SIDE_THRESHOLD_GRID: tuple[tuple[float, float], ...] = (
    (0.010, 0.010),
    (0.0075, 0.010),
    (0.0075, 0.015),
    (0.0075, 0.020),
    (0.010, 0.015),
    (0.010, 0.020),
)

CANDIDATE_EXCLUDED_BOOK = "betmgm"


def _excluded_book_mask(df: pd.DataFrame, excluded_books: tuple[str, ...] | list[str]) -> np.ndarray:
    """Return boolean mask of rows matching any excluded book substring (case-insensitive)."""
    if not excluded_books or len(df) == 0:
        return np.zeros(len(df), dtype=bool)
    ex = tuple(str(b).strip().lower() for b in excluded_books if str(b).strip())
    if not ex:
        return np.zeros(len(df), dtype=bool)
    col = (
        df["open_parent_book_name"].astype(str).str.lower()
        if "open_parent_book_name" in df.columns
        else df["open_book_name"].astype(str).str.lower()
    )
    mask = np.zeros(len(df), dtype=bool)
    for pat in ex:
        mask |= col.str.contains(pat, na=False).to_numpy(dtype=bool)
    return mask


def apply_side_aware_rule(
    scored_df: pd.DataFrame,
    model_col: str,
    over_thr: float = 0.0075,
    under_thr: float = 0.020,
    max_edge: float | None = 0.08,
    excluded_books: tuple[str, ...] | list[str] = (),
    extra_keep_mask: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (fire_mask, bet_over_mask) using side-aware open edge thresholds."""
    p_hat = scored_df[model_col].to_numpy(dtype=float)
    imp_o = scored_df["imp_open_over"].to_numpy(dtype=float)
    imp_u = scored_df["imp_open_under"].to_numpy(dtype=float)

    edge_o = p_hat - imp_o
    edge_u = (1.0 - p_hat) - imp_u
    bet_over = edge_o >= edge_u
    best_edge = np.where(bet_over, edge_o, edge_u)
    req_thr = np.where(bet_over, float(over_thr), float(under_thr))

    cap = float(max_edge) if max_edge is not None else float("inf")
    fire = (best_edge >= req_thr) & (best_edge <= cap)
    if excluded_books:
        fire &= ~_excluded_book_mask(scored_df, excluded_books)
    if extra_keep_mask is not None:
        fire &= np.asarray(extra_keep_mask, dtype=bool)
    return fire, bet_over


def grade_side_aware_rule(
    scored_df: pd.DataFrame,
    model_col: str,
    over_thr: float = 0.0075,
    under_thr: float = 0.020,
    max_edge: float | None = 0.08,
    excluded_books: tuple[str, ...] | list[str] = (),
    extra_keep_mask: np.ndarray | None = None,
    include_line_move_at_open: bool = False,
) -> dict:
    """Grade a side-aware threshold bet rule using canonical clustered inference."""
    fire, bet_over = apply_side_aware_rule(
        scored_df,
        model_col=model_col,
        over_thr=over_thr,
        under_thr=under_thr,
        max_edge=max_edge,
        excluded_books=excluded_books,
        extra_keep_mask=extra_keep_mask,
    )
    n_fire = int(fire.sum())
    dates_all = pd.to_datetime(scored_df["date"].astype(str).str[:10])
    weeks = (max(int((dates_all.max() - dates_all.min()).days) + 1, 1) if len(dates_all) else 1) / 7.0

    if n_fire == 0:
        bm = grade_bet_rule(
            scored_df.iloc[:0].copy(),
            model_col,
            threshold=min(over_thr, under_thr),
            max_edge=max_edge,
            include_line_move_at_open=include_line_move_at_open,
        )
    else:
        bm = grade_bet_rule(
            scored_df.loc[fire].copy(),
            model_col,
            threshold=-1.0,
            max_edge=None,
            include_line_move_at_open=include_line_move_at_open,
        )
        bm["fire_rate_per_week"] = round(int(bm["n_bets"]) / max(weeks, 1e-6), 2)

    bm["over_thr"] = float(over_thr)
    bm["under_thr"] = float(under_thr)
    bm["excluded_books"] = list(excluded_books)

    # Side breakdown
    over_df = scored_df.loc[fire & bet_over]
    under_df = scored_df.loc[fire & (~bet_over)]
    bm["n_over"] = int(len(over_df))
    bm["n_under"] = int(len(under_df))
    if len(over_df) > 0:
        bm["over_metrics"] = grade_bet_rule(
            over_df.copy(), model_col, threshold=-1.0, max_edge=None, include_line_move_at_open=include_line_move_at_open
        )
    if len(under_df) > 0:
        bm["under_metrics"] = grade_bet_rule(
            under_df.copy(), model_col, threshold=-1.0, max_edge=None, include_line_move_at_open=include_line_move_at_open
        )
    return bm


def select_rebounds_hardening_inner(
    inner_scored_df: pd.DataFrame,
    model_col: str = "p_glm",
    max_edge: float = 0.08,
    min_inner_bets: int = 10,
) -> dict:
    """Evaluate side-aware thresholds & BetMGM exclusion strictly on inner OOS predictions (`<= 2025-07-31`)."""
    p_hat = inner_scored_df[model_col].to_numpy(dtype=float)
    imp_o = inner_scored_df["imp_open_over"].to_numpy(dtype=float)
    imp_u = inner_scored_df["imp_open_under"].to_numpy(dtype=float)
    edge_o = p_hat - imp_o
    edge_u = (1.0 - p_hat) - imp_u
    bet_over = edge_o >= edge_u
    best_edge = np.where(bet_over, edge_o, edge_u)

    # Inspect marginal & side buckets cleanly
    bucket_rows = []
    for side_label, side_ok in (("over", bet_over), ("under", ~bet_over)):
        for lo, hi in ((0.005, 0.0075), (0.0075, 0.010), (0.010, 0.020), (0.020, max_edge)):
            m = side_ok & (best_edge >= lo) & (best_edge < hi)
            if int(m.sum()) > 0:
                gm = grade_bet_rule(inner_scored_df.loc[m].copy(), model_col, threshold=-1.0, max_edge=None)
                ev = gm.get("mean_ev_at_close_pct", {}).get("mean")
                roi = gm.get("roi_pct", {}).get("mean")
            else:
                ev, roi = None, None
            bucket_rows.append(
                {
                    "side": side_label,
                    "lo": lo,
                    "hi": hi,
                    "n": int(m.sum()),
                    "ev_at_close_pct": ev,
                    "roi_pct": roi,
                }
            )

    # BetMGM exclusion test on inner OOS at 1pp and 0.5pp
    betmgm_mask = _excluded_book_mask(inner_scored_df, [CANDIDATE_EXCLUDED_BOOK])
    bm_1pp_all = grade_side_aware_rule(inner_scored_df, model_col, 0.01, 0.01, max_edge=max_edge)
    bm_1pp_no_mgm = grade_side_aware_rule(
        inner_scored_df, model_col, 0.01, 0.01, max_edge=max_edge, excluded_books=[CANDIDATE_EXCLUDED_BOOK]
    )
    bm_05_mgm_only = (
        grade_side_aware_rule(
            inner_scored_df.loc[betmgm_mask].copy(), model_col, 0.005, 0.005, max_edge=max_edge
        )
        if int(betmgm_mask.sum()) > 0
        else {"n_bets": 0}
    )

    mgm_1pp_n = int((betmgm_mask & (best_edge >= 0.01) & (best_edge <= max_edge)).sum())
    mgm_05_ev = bm_05_mgm_only.get("mean_ev_at_close_pct", {}).get("mean")
    # Exclude BetMGM only if inner folds have sufficient BetMGM fires showing strictly negative inner EV
    exclude_betmgm = bool(mgm_1pp_n >= 3 and (bm_1pp_no_mgm.get("mean_ev_at_close_pct", {}).get("mean") or -999) > (bm_1pp_all.get("mean_ev_at_close_pct", {}).get("mean") or -999) + 0.5)
    chosen_excluded = [CANDIDATE_EXCLUDED_BOOK] if exclude_betmgm else []

    # Score candidate threshold pairs on inner OOS (requiring >= min_inner_bets)
    candidates = []
    for o_thr, u_thr in SIDE_THRESHOLD_GRID:
        st = grade_side_aware_rule(
            inner_scored_df,
            model_col,
            over_thr=o_thr,
            under_thr=u_thr,
            max_edge=max_edge,
            excluded_books=chosen_excluded,
        )
        ev = float((st.get("mean_ev_at_close_pct") or {}).get("mean") or -999.0)
        candidates.append(
            {
                "over_thr": o_thr,
                "under_thr": u_thr,
                "n_bets": int(st["n_bets"]),
                "n_over": int(st["n_over"]),
                "n_under": int(st["n_under"]),
                "ev_at_close_pct": ev if int(st["n_bets"]) > 0 else None,
                "roi_pct": (st.get("roi_pct") or {}).get("mean"),
            }
        )

    feasible = [c for c in candidates if c["n_bets"] >= int(min_inner_bets) and c["ev_at_close_pct"] is not None]
    best = max(feasible, key=lambda c: c["ev_at_close_pct"]) if feasible else candidates[0]
    base_1pp = candidates[0]

    use_hardened = bool(
        best["ev_at_close_pct"] is not None
        and base_1pp["ev_at_close_pct"] is not None
        and best["ev_at_close_pct"] > base_1pp["ev_at_close_pct"] + 0.5
    )
    selected_over = float(best["over_thr"]) if use_hardened else 0.010
    selected_under = float(best["under_thr"]) if use_hardened else 0.010

    return {
        "selected_over_thr": selected_over,
        "selected_under_thr": selected_under,
        "selected_excluded_books": chosen_excluded,
        "inner_improved_vs_base": use_hardened or exclude_betmgm,
        "betmgm_exclusion_test": {
            "mgm_fires_at_1pp": mgm_1pp_n,
            "mgm_fires_at_05pp": int(bm_05_mgm_only.get("n_bets", 0)),
            "mgm_05pp_ev_pct": mgm_05_ev,
            "excluded": exclude_betmgm,
            "reason": (
                f"Inner OOS had {mgm_1pp_n} BetMGM fires at 1pp and {bm_05_mgm_only.get('n_bets', 0)} at 0.5pp "
                f"(EV={mgm_05_ev}%): insufficient evidence to exclude BetMGM"
                if not exclude_betmgm
                else "BetMGM excluded after failing inner-fold check"
            ),
        },
        "side_edge_buckets": bucket_rows,
        "threshold_grid": candidates,
    }
