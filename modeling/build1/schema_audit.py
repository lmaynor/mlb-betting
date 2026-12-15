"""Deliverable 1: Schema audit on BettingPros opening vs closing rows with full empirical evidence."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from modeling.build1.library_io import BUILD1_SERIES, load_series


def audit_series_schema(df: pd.DataFrame, series: str) -> dict:
    """Measure opening-row schema properties and snapshot distributions for one series."""
    if len(df) == 0:
        return {"series": series, "total_rows": 0}

    is_open = df["is_open"].fillna(False).astype(bool) if "is_open" in df.columns else pd.Series(False, index=df.index)
    bk = df["book_kind"].astype(str) if "book_kind" in df.columns else pd.Series("", index=df.index)

    op = df[is_open]
    cl_all = df[~is_open]
    cl_books = cl_all[~bk.loc[cl_all.index].isin(["consensus", "open"])]

    # Dates per event_id
    dates_per_ev = df.groupby("event_id")["date"].nunique()
    # Snapshots (rows) per event
    rows_per_ev = df.groupby("event_id").size()
    # Open books per (event_id, player_id)
    op_books_per_ep = op.groupby(["event_id", "player_id"])["book_id"].nunique() if len(op) else pd.Series(dtype=int)
    op_rows_per_ep = op.groupby(["event_id", "player_id"]).size() if len(op) else pd.Series(dtype=int)
    # Close books per (event_id, player_id)
    cl_books_per_ep = cl_books.groupby(["event_id", "player_id"])["book_id"].nunique() if len(cl_books) else pd.Series(dtype=int)
    # Lines per (event_id, player_id, book_id, side) in close
    lines_per_epbs = cl_books.groupby(["event_id", "player_id", "book_id", "side"]).size() if len(cl_books) else pd.Series(dtype=int)

    # Timestamp gaps: updated - scheduled (minutes)
    sched = pd.to_datetime(df["scheduled"], utc=True, errors="coerce", format="mixed")
    upd = pd.to_datetime(df["updated"], utc=True, errors="coerce", format="mixed")
    diff_min = (upd - sched).dt.total_seconds() / 60.0

    op_diff = diff_min[is_open].dropna()
    cl_diff = diff_min[~is_open & ~bk.isin(["consensus", "open"])].dropna()

    # Exact parity check: is_open == (book_kind == 'open')
    open_kind_match = bool((is_open == (bk == "open")).all())

    # Open book_kind distribution (what book_id appears on open rows?)
    # Map book_id -> original book_kind seen on non-open rows
    non_open_kind_map = (
        cl_books.drop_duplicates("book_id").set_index("book_id")["book_kind"].to_dict()
        if len(cl_books)
        else {}
    )
    op_source_kinds = op["book_id"].map(non_open_kind_map).fillna("unknown").value_counts().to_dict()

    # Era breakdown (season start year inferred from date: month >= 8 -> year, else year - 1)
    dt = pd.to_datetime(df["date"].astype(str).str[:10])
    season = np.where(dt.dt.month >= 8, dt.dt.year, dt.dt.year - 1)
    era_stats = {}
    for s_yr, g in df.groupby(season):
        g_op = g[g["is_open"].fillna(False).astype(bool)]
        g_cl = g[~g["is_open"].fillna(False).astype(bool) & ~g["book_kind"].isin(["consensus", "open"])]
        g_op_bk = g_op.groupby(["event_id", "player_id"])["book_id"].nunique() if len(g_op) else pd.Series(dtype=int)
        g_cl_bk = g_cl.groupby(["event_id", "player_id"])["book_id"].nunique() if len(g_cl) else pd.Series(dtype=int)
        g_sched = pd.to_datetime(g_cl["scheduled"], utc=True, errors="coerce", format="mixed")
        g_upd = pd.to_datetime(g_cl["updated"], utc=True, errors="coerce", format="mixed")
        g_diff = ((g_upd - g_sched).dt.total_seconds() / 60.0).dropna()
        era_stats[f"{int(s_yr)}-{str(int(s_yr) + 1)[-2:]}"] = {
            "rows": int(len(g)),
            "events": int(g["event_id"].nunique()),
            "open_rows": int(len(g_op)),
            "open_books_per_player_max": int(g_op_bk.max()) if len(g_op_bk) else 0,
            "close_books_per_player_median": float(g_cl_bk.median()) if len(g_cl_bk) else 0.0,
            "close_books_per_player_max": int(g_cl_bk.max()) if len(g_cl_bk) else 0,
            "close_pct_after_sched": float((g_diff > 0).mean()) if len(g_diff) else 0.0,
            "close_pct_gt_5m_after_sched": float((g_diff > 5.0).mean()) if len(g_diff) else 0.0,
        }

    return {
        "series": series,
        "columns": list(df.columns),
        "team_dropped_on_read": "team" not in df.columns,
        "date_min": str(df["date"].min()),
        "date_max": str(df["date"].max()),
        "n_dates": int(df["date"].nunique()),
        "n_events": int(df["event_id"].nunique()),
        "total_rows": int(len(df)),
        "book_kind_counts": {str(k): int(v) for k, v in bk.value_counts(dropna=False).items()},
        "is_open_counts": {str(k): int(v) for k, v in is_open.value_counts(dropna=False).items()},
        "is_open_equals_book_kind_open": open_kind_match,
        "open_is_main_null_rate": float(op["is_main"].isna().mean()) if len(op) else None,
        "open_is_best_null_rate": float(op["is_best"].isna().mean()) if len(op) else None,
        "dates_per_event_dist": {int(k): int(v) for k, v in dates_per_ev.value_counts().items()},
        "rows_per_event_quantiles": {
            str(q): float(v) for q, v in rows_per_ev.quantile([0.0, 0.25, 0.5, 0.75, 0.95, 1.0]).items()
        },
        "open_books_per_player_dist": {
            int(k): int(v) for k, v in op_books_per_ep.value_counts().items()
        },
        "open_rows_per_player_dist": {
            int(k): int(v) for k, v in op_rows_per_ep.value_counts().items()
        },
        "open_source_book_kinds": {str(k): int(v) for k, v in op_source_kinds.items()},
        "close_books_per_player_quantiles": {
            str(q): float(v) for q, v in cl_books_per_ep.quantile([0.0, 0.1, 0.5, 0.9, 1.0]).items()
        },
        "close_lines_per_book_side_dist": {
            int(k): int(v) for k, v in lines_per_epbs.value_counts().items()
        },
        "open_upd_minus_sched_min_quantiles": {
            str(q): round(float(v), 2) for q, v in op_diff.quantile([0.0, 0.1, 0.5, 0.9, 0.99, 1.0]).items()
        } if len(op_diff) else {},
        "close_upd_minus_sched_min_quantiles": {
            str(q): round(float(v), 2) for q, v in cl_diff.quantile([0.0, 0.1, 0.5, 0.9, 0.99, 1.0]).items()
        } if len(cl_diff) else {},
        "close_pct_gt_5m_after_sched": float((cl_diff > 5.0).mean()) if len(cl_diff) else 0.0,
        "by_era": era_stats,
    }


def run_schema_audit(
    series_list: tuple[str, ...] = BUILD1_SERIES,
    out_path: Path | None = None,
    cache_dir: Path | None = None,
) -> dict:
    results = {}
    for s in series_list:
        df = load_series(s, cache_dir=cache_dir)
        results[s] = audit_series_schema(df, s)
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return results
