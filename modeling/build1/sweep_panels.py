"""Generalized open/close panel builder, structure/panel classifier, and walk-forward runner for the 152-series sweep."""
from __future__ import annotations

import math
from typing import Iterable

import numpy as np
import pandas as pd

from mlb_core.eval.garble import garble_columns, prediction_diff, summarize as garble_summarize
from mlb_core.odds.utils import american_to_decimal, american_to_implied_prob
from modeling.build1.audits import (
    audit_a1_intraday_leakage,
    audit_a2_calib_control,
    audit_a3_stratification,
    audit_a4_points_slope,
    audit_a5_rebounds_ece,
    compute_recalibrated_gate_grid,
)
from modeling.build1.book_dedup import apply_parent_book_map
from modeling.build1.crosswalks import PREGAME_GRACE_MIN
from modeling.build1.datasets import (
    CLIP,
    _mad,
    _shin_fair_over_vec,
    assert_open_asof_discipline,
    logit_arr,
)
from modeling.build1.library_io import MAX_TWO_WAY_HOLD, PLACEHOLDER_HIGH, PLACEHOLDER_LOW
from modeling.build1.models import (
    GLM_GRID,
    HALF_LIFE_GRID,
    LGB_ROUNDS_GRID,
    DesignPreprocessor,
    WeightedOffsetGLM,
    _add_open_kind_flags,
    _fit_calibration_only,
    _fit_lgb_model,
    _predict_lgb,
    assert_strictly_chronological,
    attach_close_target,
    build_fold2_export_frame,
    compute_sample_weights,
    cross_entropy_vec,
    fit_line_shift_scale,
    grade_bet_rule,
    grade_close_predictions,
)

PANEL_ONLY_FEATURES = [
    "z_open",
    "open_hold",
    "open_lead_hours",
    "open_is_dfs",
    "open_is_exchange",
]

# Explicit novelty market patterns that are NOT 2-way line+price markets (still verified empirically)
NOVELTY_TOKENS = (
    "first-basket",
    "most-points",
    "first-touchdown-scored",
    "last-touchdown-scored",
    "touchdown-scored",
    "first-challenge",
    "first-field-goal",
    "first-score",
    "first-timeout",
    "first-team-to-score",
    "team-to-score-first",
    "team-first-touchdown",
    "last-score",
    "longest-field-goal",
    "first-to-",
    "result-after-",
    "three-way-score",
    "method-of-victory",
)

SPREAD_TOKENS = (
    "spread",
    "puck-line",
)


def infer_market_kind(series: str, df: pd.DataFrame) -> dict:
    """Classify a series structurally (Step 1) from its market name and actual row schema.

    Returns dict with:
      compatible: bool
      market_kind: 'ou' | 'team_ou' | 'yesno' | 'spread' | 'moneyline' | 'novelty'
      reason: str
      side_counts: dict
    """
    if len(df) == 0:
        return {"compatible": False, "market_kind": "empty", "reason": "empty series (0 rows)", "side_counts": {}}

    side_s = df["side"].astype(str).str.strip().str.lower()
    vc = side_s.value_counts(dropna=False)
    top_sides = {str(k): int(v) for k, v in vc.head(10).items()}
    n_total = len(df)
    mkt = series.split("/")[-1]

    # Multi-way player/outcome sides (e.g. first-basket, TD scorer, most-points)
    if len(vc) > 10:
        return {
            "compatible": False,
            "market_kind": "novelty",
            "reason": f"novelty structure (multi-way sides: {len(vc)} distinct outcomes)",
            "side_counts": top_sides,
        }

    # Explicit 3-way or inherently non-2-way novelty markets (check draw / colliding line=1 prices)
    if any(tok in mkt for tok in NOVELTY_TOKENS):
        # Check whether it actually has clean 2-way over/under or yes/no, otherwise classify novelty
        ou_share = float(side_s.isin(["over", "under"]).mean())
        if ou_share >= 0.95 and df["line"].notna().mean() >= 0.95:
            return {"compatible": True, "market_kind": "ou", "reason": "ok", "side_counts": top_sides}
        return {
            "compatible": False,
            "market_kind": "novelty",
            "reason": f"novelty structure (non-line/multi-way/3-way market '{mkt}', top_sides={list(top_sides.keys())[:5]})",
            "side_counts": top_sides,
        }

    ou_share = float(side_s.isin(["over", "under"]).mean())
    team_ou_share = float(side_s.isin(["away_over", "away_under", "home_over", "home_under"]).mean())
    yesno_share = float(side_s.isin(["yes", "no"]).mean())
    ha_share = float(side_s.isin(["home", "away"]).mean())

    if team_ou_share >= 0.90:
        return {"compatible": True, "market_kind": "team_ou", "reason": "ok", "side_counts": top_sides}
    if ou_share >= 0.90:
        return {"compatible": True, "market_kind": "ou", "reason": "ok", "side_counts": top_sides}
    if yesno_share >= 0.90:
        return {"compatible": True, "market_kind": "yesno", "reason": "ok", "side_counts": top_sides}
    if ha_share >= 0.90:
        if any(tok in mkt for tok in SPREAD_TOKENS):
            return {"compatible": True, "market_kind": "spread", "reason": "ok", "side_counts": top_sides}
        if mkt == "moneyline":
            return {"compatible": True, "market_kind": "moneyline", "reason": "ok", "side_counts": top_sides}
        return {
            "compatible": False,
            "market_kind": "novelty",
            "reason": f"novelty structure (home/away market '{mkt}' without spread/ML structure)",
            "side_counts": top_sides,
        }

    return {
        "compatible": False,
        "market_kind": "novelty",
        "reason": f"novelty structure (unrecognized sides {list(top_sides.keys())[:5]})",
        "side_counts": top_sides,
    }


def _dec_to_american(d: float) -> float:
    if not np.isfinite(d) or d <= 1.0:
        return float("nan")
    if d >= 2.0:
        return round((d - 1.0) * 100.0, 2)
    return round(-100.0 / (d - 1.0), 2)


def build_generic_open_close_panels(
    df: pd.DataFrame,
    dedup_table: pd.DataFrame,
    market_kind: str,
    is_prop: bool,
    grace_min: float = PREGAME_GRACE_MIN,
) -> tuple[pd.DataFrame, dict]:
    """Extract clean two-sided open quotes paired with parent-book-deduplicated closing consensus.

    Canonicalizes every compatible market onto `(side_a, side_b)` and `line_key`:
      - ou:      side_a='over',  side_b='under', line_key=line
      - team_ou: item_id='away'|'home', side_a='over', side_b='under', line_key=line
      - yesno:   side_a='yes',   side_b='no',    line_key=line
      - spread:  side_a='home',  side_b='away',  line_key=-home_line = np.where(side=='home', -line, line)
                 (so side_a wins iff (home_score - away_score) > line_key, identical sign to O/U!)
      - moneyline: side_a='home', side_b='away', line_key=0.0 (line ignored per manifest rule)
    """
    assert "team" not in df.columns, "BettingPros team column must be dropped on read"
    counts = {"raw_rows": int(len(df)), "market_kind": market_kind}

    d = df.copy()
    if "season_type" in d.columns:
        pre_mask = d["season_type"].astype(str).str.upper() == "PRE"
        counts["dropped_preseason_rows"] = int(pre_mask.sum())
        d = d[~pre_mask]
    else:
        counts["dropped_preseason_rows"] = 0

    d["odds"] = pd.to_numeric(d["odds"], errors="coerce")
    if market_kind == "moneyline":
        d["line"] = 0.0
    else:
        d["line"] = pd.to_numeric(d["line"], errors="coerce")

    valid_price = (
        d["odds"].notna()
        & d["line"].notna()
        & (d["odds"] > PLACEHOLDER_LOW)
        & (d["odds"] < PLACEHOLDER_HIGH)
        & (d["odds"].abs() >= 100)
    )
    counts["dropped_invalid_or_placeholder_odds"] = int((~valid_price).sum())
    d = d[valid_price].copy()
    if len(d) == 0:
        counts.update({
            "dropped_late_postgame_rows": 0, "dropped_open_broken_hold": 0,
            "dropped_close_broken_hold": 0, "paired_open_close_rows": 0,
            "same_line_rows": 0, "passes_train_depth_rows": 0, "passes_eval_depth_rows": 0,
        })
        return pd.DataFrame(), counts

    d["sched_utc"] = pd.to_datetime(d["scheduled"], utc=True, errors="coerce", format="mixed")
    d["upd_utc"] = pd.to_datetime(d["updated"], utc=True, errors="coerce", format="mixed")
    late = d["upd_utc"].notna() & d["sched_utc"].notna() & (
        ((d["upd_utc"] - d["sched_utc"]).dt.total_seconds() / 60.0) > grace_min
    )
    counts["dropped_late_postgame_rows"] = int(late.sum())
    d = d[~late].copy()

    s_raw = d["side"].astype(str).str.strip().str.lower()
    if market_kind == "ou":
        d = d[s_raw.isin(["over", "under"])].copy()
        d["canon_side"] = np.where(s_raw.loc[d.index] == "over", "a", "b")
        d["line_key"] = d["line"].astype(float)
    elif market_kind == "team_ou":
        d = d[s_raw.isin(["away_over", "away_under", "home_over", "home_under"])].copy()
        sr = s_raw.loc[d.index]
        d["team_side"] = np.where(sr.str.startswith("home_"), "home", "away")
        d["canon_side"] = np.where(sr.str.endswith("_over"), "a", "b")
        d["line_key"] = d["line"].astype(float)
    elif market_kind == "yesno":
        d = d[s_raw.isin(["yes", "no"])].copy()
        d["canon_side"] = np.where(s_raw.loc[d.index] == "yes", "a", "b")
        d["line_key"] = d["line"].astype(float)
    elif market_kind == "spread":
        d = d[s_raw.isin(["home", "away"])].copy()
        sr = s_raw.loc[d.index]
        d["canon_side"] = np.where(sr == "home", "a", "b")
        # home -3.5 and away +3.5 both map to line_key = +3.5 (required home margin)
        d["line_key"] = np.where(sr == "home", -d["line"].astype(float), d["line"].astype(float))
    elif market_kind == "moneyline":
        d = d[s_raw.isin(["home", "away"])].copy()
        d["canon_side"] = np.where(s_raw.loc[d.index] == "home", "a", "b")
        d["line_key"] = 0.0
    else:
        raise ValueError(f"Unsupported market_kind: {market_kind}")

    if is_prop:
        d["item_id"] = pd.to_numeric(d["player_id"], errors="coerce").astype("Int64")
        d = d[d["item_id"].notna()].copy()
        d["item_id"] = d["item_id"].astype(int).astype(str)
        d["bp_player_id"] = d["item_id"].astype(int)
    elif market_kind == "team_ou":
        d["item_id"] = d["team_side"].astype(str)
        d["bp_player_id"] = np.where(d["item_id"] == "home", 1, 0)
    else:
        d["item_id"] = "game"
        d["bp_player_id"] = 0

    if len(d) == 0:
        counts.update({
            "dropped_open_broken_hold": 0, "dropped_close_broken_hold": 0,
            "paired_open_close_rows": 0, "same_line_rows": 0,
            "passes_train_depth_rows": 0, "passes_eval_depth_rows": 0,
        })
        return pd.DataFrame(), counts

    d = apply_parent_book_map(d, dedup_table)

    # --- 1. Opening Panel (is_open == True) ---
    is_open = d["is_open"].fillna(False).astype(bool)
    op = d[is_open].sort_values("upd_utc", kind="mergesort").copy()
    op = op.drop_duplicates(["event_id", "item_id", "line_key", "canon_side"], keep="first")

    op_a = op[op["canon_side"] == "a"][
        ["event_id", "item_id", "bp_player_id", "line_key", "odds", "book_id", "parent_book_id", "parent_book_name",
         "upd_utc", "sched_utc", "date", "away", "home", "season_type"]
    ].rename(columns={
        "odds": "open_over_odds", "book_id": "open_book_id",
        "parent_book_id": "open_parent_book_id", "parent_book_name": "open_parent_book_name",
        "upd_utc": "open_upd_utc",
    })
    op_b = op[op["canon_side"] == "b"][
        ["event_id", "item_id", "line_key", "odds", "upd_utc"]
    ].rename(columns={"odds": "open_under_odds", "upd_utc": "open_upd_utc_b"})
    op_2way = op_a.merge(op_b, on=["event_id", "item_id", "line_key"], how="inner")
    if len(op_2way):
        op_2way["open_upd_utc"] = op_2way[["open_upd_utc", "open_upd_utc_b"]].max(axis=1)
        op_2way = op_2way.drop(columns=["open_upd_utc_b"])

    if len(op_2way) == 0:
        counts.update({
            "dropped_open_broken_hold": 0, "dropped_close_broken_hold": 0,
            "paired_open_close_rows": 0, "same_line_rows": 0,
            "passes_train_depth_rows": 0, "passes_eval_depth_rows": 0,
        })
        return pd.DataFrame(), counts

    op_fair, op_hold = _shin_fair_over_vec(op_2way["open_over_odds"], op_2way["open_under_odds"])
    op_2way["p_open"] = op_fair
    op_2way["open_hold"] = op_hold
    bad_op_hold = (op_2way["open_hold"] > MAX_TWO_WAY_HOLD) | (op_2way["open_hold"] < -0.05) | op_2way["p_open"].isna()
    counts["dropped_open_broken_hold"] = int(bad_op_hold.sum())
    op_2way = op_2way[~bad_op_hold].copy()
    op_2way = op_2way.sort_values(["event_id", "item_id", "open_hold"]).drop_duplicates(
        ["event_id", "item_id"], keep="first"
    )
    op_2way = op_2way.rename(columns={"line_key": "open_line"})

    if len(op_2way) == 0:
        counts.update({
            "dropped_close_broken_hold": 0, "paired_open_close_rows": 0,
            "same_line_rows": 0, "passes_train_depth_rows": 0, "passes_eval_depth_rows": 0,
        })
        return pd.DataFrame(), counts

    kind_lookup = dedup_table.set_index("book_id")["book_kind"].to_dict()
    op_2way["open_source_kind"] = op_2way["open_book_id"].map(kind_lookup).fillna("book")
    op_2way["open_lead_hours"] = np.clip(
        (op_2way["sched_utc"] - op_2way["open_upd_utc"]).dt.total_seconds() / 3600.0,
        0.0,
        72.0,
    ).fillna(12.0)
    op_2way["dec_open_over"] = op_2way["open_over_odds"].map(american_to_decimal)
    op_2way["dec_open_under"] = op_2way["open_under_odds"].map(american_to_decimal)
    op_2way["imp_open_over"] = op_2way["open_over_odds"].map(american_to_implied_prob)
    op_2way["imp_open_under"] = op_2way["open_under_odds"].map(american_to_implied_prob)
    op_2way["z_open"] = logit_arr(op_2way["p_open"])

    # --- 2. Closing Panel (is_open == False, deduplicated reference parent books) ---
    cl = d[(~is_open) & d["is_reference_book"]].copy()
    cl["is_canon_parent"] = (cl["book_id"].astype(int) == cl["parent_book_id"].astype(int)).astype(int)
    cl = cl.sort_values(["is_canon_parent", "upd_utc"], kind="mergesort")
    cl = cl.drop_duplicates(["event_id", "item_id", "line_key", "parent_book_id", "canon_side"], keep="last")

    cl_a = cl[cl["canon_side"] == "a"][
        ["event_id", "item_id", "line_key", "parent_book_id", "odds"]
    ].rename(columns={"odds": "cl_over"})
    cl_b = cl[cl["canon_side"] == "b"][
        ["event_id", "item_id", "line_key", "parent_book_id", "odds"]
    ].rename(columns={"odds": "cl_under"})
    cl_2way = cl_a.merge(cl_b, on=["event_id", "item_id", "line_key", "parent_book_id"], how="inner")

    if len(cl_2way) == 0:
        counts.update({
            "dropped_close_broken_hold": 0, "paired_open_close_rows": 0,
            "same_line_rows": 0, "passes_train_depth_rows": 0, "passes_eval_depth_rows": 0,
        })
        return pd.DataFrame(), counts

    cl_fair, cl_hold = _shin_fair_over_vec(cl_2way["cl_over"], cl_2way["cl_under"])
    cl_2way["fair_over"] = cl_fair
    cl_2way["hold"] = cl_hold
    bad_cl_hold = (cl_2way["hold"] > MAX_TWO_WAY_HOLD) | (cl_2way["hold"] < -0.05) | cl_2way["fair_over"].isna()
    counts["dropped_close_broken_hold"] = int(bad_cl_hold.sum())
    cl_2way = cl_2way[~bad_cl_hold].copy()

    if len(cl_2way) == 0:
        counts.update({
            "paired_open_close_rows": 0, "same_line_rows": 0,
            "passes_train_depth_rows": 0, "passes_eval_depth_rows": 0,
        })
        return pd.DataFrame(), counts

    cl_2way["dec_over"] = cl_2way["cl_over"].map(american_to_decimal)
    cl_2way["dec_under"] = cl_2way["cl_under"].map(american_to_decimal)

    agg_line = (
        cl_2way.groupby(["event_id", "item_id", "line_key"], sort=False)
        .agg(
            n_close_books=("parent_book_id", "nunique"),
            p_close_med=("fair_over", "median"),
            close_disp=("fair_over", lambda s: _mad(s.to_numpy(dtype=float))),
            close_med_hold=("hold", "median"),
            med_close_dec_over=("dec_over", "median"),
            med_close_dec_under=("dec_under", "median"),
            best_close_over=("cl_over", "max"),
            best_close_under=("cl_under", "max"),
        )
        .reset_index()
    )
    agg_line["med_close_over"] = agg_line["med_close_dec_over"].map(_dec_to_american)
    agg_line["med_close_under"] = agg_line["med_close_dec_under"].map(_dec_to_american)
    agg_line["dist_half"] = (agg_line["p_close_med"] - 0.5).abs()
    modal = (
        agg_line.sort_values(
            ["event_id", "item_id", "n_close_books", "dist_half", "line_key"],
            ascending=[True, True, False, True, True],
            kind="mergesort",
        )
        .drop_duplicates(["event_id", "item_id"], keep="first")
        .rename(
            columns={
                "line_key": "close_modal_line",
                "n_close_books": "n_close_parent_books",
                "p_close_med": "p_close_modal",
            }
        )
        .drop(columns=["dist_half"])
    )

    at_open = agg_line[
        ["event_id", "item_id", "line_key", "n_close_books", "p_close_med", "close_disp",
         "med_close_over", "med_close_under"]
    ].rename(
        columns={
            "line_key": "open_line",
            "n_close_books": "n_close_at_open",
            "p_close_med": "p_close_at_open",
            "close_disp": "close_disp_at_open",
            "med_close_over": "med_close_over_at_open",
            "med_close_under": "med_close_under_at_open",
        }
    )

    panel = op_2way.merge(modal, on=["event_id", "item_id"], how="inner")
    panel = panel.merge(at_open, on=["event_id", "item_id", "open_line"], how="left")
    panel["n_close_at_open"] = panel["n_close_at_open"].fillna(0).astype(int)
    panel["is_same_line"] = panel["open_line"] == panel["close_modal_line"]
    panel["line_move"] = panel["close_modal_line"] - panel["open_line"]

    n_b = panel["n_close_parent_books"]
    disp = panel["close_disp"]
    panel["passes_train_depth"] = n_b >= 2
    panel["passes_eval_depth"] = (n_b >= 4) & (((n_b == 4) & (disp <= 0.045)) | ((n_b >= 5) & (disp <= 0.060)))
    panel["is_thin_3book_era"] = n_b == 3

    counts["paired_open_close_rows"] = int(len(panel))
    counts["same_line_rows"] = int(panel["is_same_line"].sum())
    counts["passes_train_depth_rows"] = int(panel["passes_train_depth"].sum())
    counts["passes_eval_depth_rows"] = int(panel["passes_eval_depth"].sum())
    counts["n_books_ge4_rows"] = int((n_b >= 4).sum())
    return panel.reset_index(drop=True), counts


def check_panel_adequacy(panel: pd.DataFrame, counts: dict, min_paired: int = 200, min_eval_depth: int = 100) -> tuple[bool, str]:
    """Step 2 (PANEL): verify is_open rows at scale and closing panel depth (n_books >= 4 on meaningful share)."""
    n_paired = int(counts.get("paired_open_close_rows", 0))
    n_eval = int(counts.get("passes_eval_depth_rows", 0))
    n_ge4 = int(counts.get("n_books_ge4_rows", 0))
    share_ge4 = n_ge4 / max(n_paired, 1)
    if n_paired < min_paired or n_eval < min_eval_depth or share_ge4 < 0.05:
        return False, (
            f"panel too thin (paired_open_close={n_paired}, n_books_ge4={n_ge4} [{share_ge4:.1%}], "
            f"eval_depth={n_eval})"
        )
    return True, "ok"


def attach_panel_only_stub_features(panel: pd.DataFrame) -> pd.DataFrame:
    """Attach zeroed outside/as-of columns when a family runs panel-only (no outside features)."""
    n = len(panel)
    return pd.DataFrame(
        {
            "has_form": np.zeros(n, dtype=float),
            "inj_covered": np.zeros(n, dtype=float),
            "own_inj_listed": np.zeros(n, dtype=float),
            "own_inj_q_or_worse": np.zeros(n, dtype=float),
            "team_out_count": np.zeros(n, dtype=float),
            "team_q_count": np.zeros(n, dtype=float),
            "team_missing_min_l10": np.zeros(n, dtype=float),
            "inj_report_id": pd.Series([None] * n, index=panel.index, dtype="object"),
            "inj_asof_utc": pd.Series(pd.NaT, index=panel.index, dtype="datetime64[ns, UTC]"),
            "inj_min_asof_utc": pd.Series(pd.NaT, index=panel.index, dtype="datetime64[ns, UTC]"),
            "prior_boxscore_last_date": pd.Series([None] * n, index=panel.index, dtype="object"),
            "prior_boxscore_tip_utc": pd.Series(pd.NaT, index=panel.index, dtype="datetime64[ns, UTC]"),
            "prior_boxscore_end_utc": pd.Series(pd.NaT, index=panel.index, dtype="datetime64[ns, UTC]"),
        },
        index=panel.index,
    )


def fit_predict_walkforward_generic(
    df: pd.DataFrame,
    series: str,
    feat_cols: list[str],
    fit_end_date: str,
    val_start_date: str,
    grade_start_date: str,
    grade_end_date: str,
    fold_name: str,
    min_train_inner: int = 100,
    min_val_inner: int = 50,
    min_grade_eval: int = 50,
) -> tuple[pd.DataFrame, dict]:
    """Chronological expanding-window walk-forward fold for any feature set, enforcing open-as-of."""
    d = _add_open_kind_flags(df)
    dates = d["date"].astype(str).str[:10]

    train_full = d[(dates <= fit_end_date) & d["passes_train_depth"]].copy()
    tr_inner = train_full[dates.loc[train_full.index] < val_start_date].copy()
    va_inner = train_full[(dates.loc[train_full.index] >= val_start_date) & d.loc[train_full.index, "passes_eval_depth"]].copy()
    # Fallback if val_start_date had too few eval-depth rows (e.g. thin early season): allow train_depth in val
    if len(va_inner) < min_val_inner:
        va_inner = train_full[dates.loc[train_full.index] >= val_start_date].copy()

    grade_all = d[(dates >= grade_start_date) & (dates <= grade_end_date)].copy()
    grade_eval = grade_all[grade_all["passes_eval_depth"]].copy()
    grade_thin3 = grade_all[grade_all["is_thin_3book_era"]].copy()

    if len(tr_inner) < min_train_inner or len(va_inner) < min_val_inner or len(grade_eval) < min_grade_eval:
        raise ValueError(
            f"INSUFFICIENT_HISTORY ({series}:{fold_name}): "
            f"tr_inner={len(tr_inner)}, va_inner={len(va_inner)}, grade_eval={len(grade_eval)}"
        )

    assert_strictly_chronological(tr_inner, va_inner, f"{series}:{fold_name}_inner")
    assert_strictly_chronological(train_full, grade_eval, f"{series}:{fold_name}_outer")
    assert_open_asof_discipline(train_full, label=f"{series}:{fold_name}:train")
    asof_audit = assert_open_asof_discipline(grade_eval, label=f"{series}:{fold_name}:eval")

    beta_in = fit_line_shift_scale(tr_inner)
    y_tr_in = attach_close_target(tr_inner, beta_in).to_numpy(dtype=float)
    y_va_in = attach_close_target(va_inner, beta_in).to_numpy(dtype=float)
    prep_in = DesignPreprocessor.fit(tr_inner, feat_cols)
    X_tr_glm, is_bk = prep_in.transform_glm(tr_inner)
    X_va_glm, _ = prep_in.transform_glm(va_inner)
    off_tr_in = tr_inner["z_open"].to_numpy(dtype=float)
    off_va_in = va_inner["z_open"].to_numpy(dtype=float)

    X_tr_lgb, mono = prep_in.transform_lgb(tr_inner)
    X_va_lgb, _ = prep_in.transform_lgb(va_inner)

    best_glm_loss = float("inf")
    best_glm_hp = (HALF_LIFE_GRID[1], GLM_GRID[2][0], GLM_GRID[2][1])
    best_lgb_loss = float("inf")
    best_lgb_hp = (HALF_LIFE_GRID[1], LGB_ROUNDS_GRID[1])

    val_ref_date = str(tr_inner["date"].max())
    for hl in HALF_LIFE_GRID:
        w_in = compute_sample_weights(tr_inner, val_ref_date, hl)
        for lam_m, lam_b in GLM_GRID:
            pen = np.where(is_bk, lam_b, lam_m)
            mdl = WeightedOffsetGLM(pen).fit(X_tr_glm, y_tr_in, off_tr_in, w_in)
            p_va = mdl.predict(X_va_glm, off_va_in)
            ll = float(np.mean(cross_entropy_vec(y_va_in, p_va)))
            if ll < best_glm_loss:
                best_glm_loss = ll
                best_glm_hp = (hl, lam_m, lam_b)

        for n_rnd in LGB_ROUNDS_GRID:
            bst = _fit_lgb_model(X_tr_lgb, y_tr_in, off_tr_in, w_in, mono, n_rnd)
            p_va = _predict_lgb(bst, X_va_lgb, off_va_in)
            ll = float(np.mean(cross_entropy_vec(y_va_in, p_va)))
            if ll < best_lgb_loss:
                best_lgb_loss = ll
                best_lgb_hp = (hl, n_rnd)

    beta_full = fit_line_shift_scale(train_full)
    y_tr_full = attach_close_target(train_full, beta_full).to_numpy(dtype=float)
    prep_full = DesignPreprocessor.fit(train_full, feat_cols)
    X_tr_f_glm, is_bk_f = prep_full.transform_glm(train_full)
    X_te_f_glm, _ = prep_full.transform_glm(grade_eval)
    off_tr_f = train_full["z_open"].to_numpy(dtype=float)
    off_te_f = grade_eval["z_open"].to_numpy(dtype=float)

    hl_glm, lam_m, lam_b = best_glm_hp
    w_glm = compute_sample_weights(train_full, fit_end_date, hl_glm)
    pen_f = np.where(is_bk_f, lam_b, lam_m)
    glm_full = WeightedOffsetGLM(pen_f).fit(X_tr_f_glm, y_tr_full, off_tr_f, w_glm)
    cal_full = _fit_calibration_only(train_full, y_tr_full, w_glm)

    hl_lgb, n_rnd = best_lgb_hp
    w_lgb = compute_sample_weights(train_full, fit_end_date, hl_lgb)
    X_tr_f_lgb, mono_f = prep_full.transform_lgb(train_full)
    X_te_f_lgb, _ = prep_full.transform_lgb(grade_eval)
    lgb_full = _fit_lgb_model(X_tr_f_lgb, y_tr_full, off_tr_f, w_lgb, mono_f, n_rnd)

    out = grade_eval.copy()
    out["p_close_target"] = attach_close_target(grade_eval, beta_full).to_numpy(dtype=float)
    out["p_open_ctrl"] = np.clip(grade_eval["p_open"].to_numpy(dtype=float), *CLIP)
    out["p_calib"] = cal_full.predict(grade_eval[["z_open"]].to_numpy(dtype=float), off_te_f)
    out["p_glm"] = glm_full.predict(X_te_f_glm, off_te_f)
    out["p_lgb"] = _predict_lgb(lgb_full, X_te_f_lgb, off_te_f)

    coef_names = ["intercept"] + prep_full.feature_cols + [f"open_bk_{b}" for b in prep_full.book_ids]
    coefs = {nm: round(float(val), 5) for nm, val in zip(coef_names, glm_full.w)}

    meta = {
        "fold": fold_name,
        "series": series,
        "feature_cols": list(feat_cols),
        "fit_end_date": fit_end_date,
        "val_start_date": val_start_date,
        "grade_start_date": grade_start_date,
        "grade_end_date": grade_end_date,
        "max_train_date": str(train_full["date"].max()),
        "min_grade_date": str(grade_eval["date"].min()),
        "max_grade_date": str(grade_eval["date"].max()),
        "n_train_full": int(len(train_full)),
        "n_train_inner": int(len(tr_inner)),
        "n_val_inner": int(len(va_inner)),
        "n_grade_eval": int(len(grade_eval)),
        "n_grade_thin3": int(len(grade_thin3)),
        "G_grade_eval": int(grade_eval["date"].nunique()),
        "line_shift_beta": round(float(beta_full), 4),
        "tuned_glm_hp": {"half_life": hl_glm, "lam_main": lam_m, "lam_book": lam_b, "val_ce": round(best_glm_loss, 6)},
        "tuned_lgb_hp": {"half_life": hl_lgb, "num_boost_round": n_rnd, "val_ce": round(best_lgb_loss, 6)},
        "glm_top_coefs": dict(sorted(coefs.items(), key=lambda kv: -abs(kv[1]))[:12]),
        "open_asof_audit": asof_audit,
    }
    return out, meta


def grade_and_gate_fold(
    scored_f2: pd.DataFrame,
    dedup: pd.DataFrame,
    max_edge: float = 0.08,
) -> dict:
    """Run global grades, 1pp/2pp bet rules (with 8pp ceiling), Audits A1-A5, and 7-layer gate grid."""
    export_f2 = build_fold2_export_frame(scored_f2, max_edge=max_edge)
    f2_grades = {m: grade_close_predictions(scored_f2, m) for m in ("p_open_ctrl", "p_calib", "p_glm", "p_lgb")}
    f2_bets = {f"{m}_1pp": grade_bet_rule(scored_f2, m, 0.01, max_edge=max_edge) for m in ("p_glm", "p_lgb", "p_calib")}
    f2_bets.update({f"{m}_2pp": grade_bet_rule(scored_f2, m, 0.02, max_edge=max_edge) for m in ("p_glm", "p_lgb", "p_calib")})

    a1 = audit_a1_intraday_leakage(export_f2)
    a2 = audit_a2_calib_control(export_f2, max_edge=max_edge)
    a3 = audit_a3_stratification(export_f2, dedup)
    a4 = audit_a4_points_slope(export_f2)
    a5 = audit_a5_rebounds_ece(export_f2)
    gates = compute_recalibrated_gate_grid(export_f2, a1, a2, a4, a5)
    return {
        "fold2_grades": f2_grades,
        "fold2_bets": f2_bets,
        "A1": a1,
        "A2": a2,
        "A3": a3,
        "A4": a4,
        "A5": a5,
        "recalibrated_gate_grid": gates,
    }
