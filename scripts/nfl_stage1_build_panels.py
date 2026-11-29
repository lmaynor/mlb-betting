"""Stage 1 retest, step 1: BettingPros open/close panels + coverage audit.

Run with the MODELING worktree on PYTHONPATH (Build 1's own environment), e.g.:
  cd ~/workspace/mlb-betting-modeling && PYTHONPATH=. ~/.build1-venv/bin/python \
      ~/workspace/mlb-betting-combined/scripts/nfl_stage1_build_panels.py --out ~/workspace/beezy/stage1-retest-data

Reuses Build 1's verified machinery unchanged: library_io.load_series (library v1 reader over the
local cache), sweep_panels.build_generic_open_close_panels (Shin de-vig, parent-book dedup),
sweep_nfl.build_nfl_crosswalk (fail-closed bp_player_id -> gsis_id) and its game matches.
Panel semantics: p_open = the is_open two-sided quote's Shin fair P(over) at open_line;
p_close_at_open = the closing consensus (median Shin fair across deduplicated reference parent
books) at that SAME open_line; p_close_modal / close_modal_line = the closing consensus at the
modal closing line. Nothing is written to GCS; outputs are local parquets + audit JSON.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from modeling.build1.book_dedup import apply_parent_book_map
from modeling.build1.library_io import DEFAULT_CACHE_DIR, load_series
from modeling.build1.sweep_nfl import build_nfl_crosswalk, load_nfl_outside_assets
from modeling.build1.sweep_panels import build_generic_open_close_panels, infer_market_kind

SERIES_TO_STAT = {
    "nfl/props/receiving-yards": "rec_yds",
    "nfl/props/receptions": "receptions",
    "nfl/props/rushing-yards": "rush_yds",
    "nfl/props/passing-touchdowns": "pass_tds",
    "nfl/props/passing-yards": "pass_yds",
    "nfl/props/passing-attempts": "pass_attempts",
    "nfl/props/passing-completions": "pass_completions",
    "nfl/props/rushing-attempts": "rush_attempts",
    "nfl/props/interceptions": "interceptions",
    "nfl/props/rushing-receiving-yards": "rush_rec_yds",   # no engine stat; audit only
}
RAW_COLS = ["date", "event_id", "scheduled", "season_type", "away", "home", "player_id", "player",
            "line", "side", "book_id", "book", "book_kind", "odds", "is_main", "is_open", "updated"]
PANEL_KEEP = ["event_id", "game_id", "season", "week", "g_date", "date", "bp_player_id", "gsis_id",
              "open_line", "p_open", "open_upd_utc", "open_lead_hours", "open_book_id",
              "open_parent_book_name", "open_source_kind", "close_modal_line", "p_close_modal",
              "n_close_parent_books", "p_close_at_open", "n_close_at_open", "close_disp_at_open",
              "is_same_line", "passes_eval_depth"]


def _q(s: pd.Series, qs=(0.05, 0.25, 0.5, 0.75, 0.95)) -> dict:
    s = pd.Series(s).dropna()
    if s.empty:
        return {}
    return {f"p{int(q * 100)}": float(s.quantile(q)) for q in qs}


def close_timestamp_quality(raw: pd.DataFrame, dedup: pd.DataFrame) -> dict:
    """How fresh is the BettingPros 'close'? Per (event, player): the LAST reference-book close
    quote's `updated` stamp vs the scheduled start (minutes before kick). BettingPros keeps one
    last-quote snapshot per (market, day); `updated` is that quote's last-change stamp."""
    d = raw.copy()
    d = d[d["season_type"].astype(str).str.upper() != "PRE"] if "season_type" in d else d
    d["upd"] = pd.to_datetime(d["updated"], utc=True, errors="coerce", format="mixed")
    d["sched"] = pd.to_datetime(d["scheduled"], utc=True, errors="coerce", format="mixed")
    d = apply_parent_book_map(d, dedup)
    is_open = d["is_open"].fillna(False).astype(bool)
    cl = d[(~is_open) & d["is_reference_book"] & d["upd"].notna() & d["sched"].notna()]
    if cl.empty:
        return {"n_event_players": 0}
    last = cl.groupby(["event_id", "player_id"])["upd"].max().reset_index()
    sched = cl.groupby(["event_id", "player_id"])["sched"].first().reset_index()
    m = last.merge(sched, on=["event_id", "player_id"])
    gap_min = (m["sched"] - m["upd"]).dt.total_seconds() / 60.0
    return {"n_event_players": int(len(m)), "gap_min_quantiles": _q(gap_min),
            "share_within_60min_of_kick": float((gap_min <= 60).mean()),
            "share_within_6h_of_kick": float((gap_min <= 360).mean()),
            "share_after_kick": float((gap_min < 0).mean())}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path.home() / "workspace/beezy/stage1-retest-data"))
    ap.add_argument("--cache-dir", default=str(DEFAULT_CACHE_DIR))
    ap.add_argument("--dedup", default=str(Path.home() / "workspace/mlb-betting-modeling/docs/analysis/modeling_build1/parent_book_dedup.csv"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(a.cache_dir)
    dedup = pd.read_csv(a.dedup)

    raws = {}
    for series in SERIES_TO_STAT:
        raws[series] = load_series(series, cache_dir=cache_dir, columns=RAW_COLS)
        print(f"[panels] loaded {series}: {len(raws[series]):,} rows", flush=True)

    assets = load_nfl_outside_assets(cache_dir=cache_dir)
    xw, gm = build_nfl_crosswalk(list(raws.values()), assets)
    xw.to_csv(out / "crosswalk_nfl_stage1.csv", index=False)
    gm.to_csv(out / "game_matches_nfl_stage1.csv", index=False)
    gm_ok = gm[gm["game_id"].notna()][["event_id", "game_id", "g_date"]].drop_duplicates("event_id")
    xw_ok = xw[xw["status"] == "ok"][["bp_player_id", "gsis_id"]].rename(columns={"gsis_id": "gsis_id"})
    sched = assets["schedules"][["game_id", "season", "week"]].drop_duplicates("game_id")

    audit: dict = {"crosswalk": {"bp_players": int(len(xw)), "ok": int((xw["status"] == "ok").sum()),
                                 "unresolved": int((xw["status"] == "unresolved").sum()),
                                 "ambiguous": int((xw["status"] != "ok").sum() - (xw["status"] == "unresolved").sum())},
                   "game_matches": {"events": int(len(gm)), "matched": int(gm["game_id"].notna().sum())},
                   "series": {}}
    for series, stat in SERIES_TO_STAT.items():
        raw = raws[series]
        struct = infer_market_kind(series, raw)
        entry: dict = {"stat": stat, "raw_rows": int(len(raw)), "market_kind": struct}
        if not struct["compatible"]:
            entry["status"] = "STRUCTURE_INCOMPATIBLE"
            audit["series"][series] = entry
            continue
        panel, counts = build_generic_open_close_panels(raw, dedup, market_kind=struct["market_kind"], is_prop=True)
        entry["panel_counts"] = {k: (int(v) if isinstance(v, (int, np.integer)) else v) for k, v in counts.items()}
        entry["panel_rows_pre_join"] = int(len(panel))
        panel = panel.merge(gm_ok, on="event_id", how="inner")
        entry["dropped_no_game_match"] = int(entry["panel_rows_pre_join"] - len(panel))
        n_before_xw = len(panel)
        panel = panel.merge(xw_ok, on="bp_player_id", how="inner")
        entry["dropped_no_crosswalk"] = int(n_before_xw - len(panel))
        panel["game_id"] = panel["game_id"].astype(str)
        panel["gsis_id"] = panel["gsis_id"].astype(str)
        panel = panel.merge(sched, on="game_id", how="left")
        panel["date"] = panel["date"].astype(str).str[:10]
        panel["g_date"] = panel["g_date"].astype(str).str[:10]
        panel["stat"] = stat
        panel["series"] = series
        keep = [c for c in PANEL_KEEP if c in panel.columns] + ["stat", "series"]
        panel[keep].to_parquet(out / f"panel_{stat}.parquet", index=False)

        per_season = {}
        for season, g in panel.groupby(panel["season"].fillna(-1).astype(int)):
            with_close = g[g["p_close_at_open"].notna()]
            per_season[int(season)] = {
                "panel_rows": int(len(g)),
                "with_close_at_open": int(len(with_close)),
                "close_books_ge1": int((with_close["n_close_at_open"] >= 1).sum()),
                "close_books_ge2": int((with_close["n_close_at_open"] >= 2).sum()),
                "close_books_ge3": int((with_close["n_close_at_open"] >= 3).sum()),
                "passes_eval_depth_modal": int(g["passes_eval_depth"].sum()) if "passes_eval_depth" in g else 0,
                "weeks": int(g["week"].nunique()), "games": int(g["game_id"].nunique()),
                "same_line_share": float(g["is_same_line"].mean()) if len(g) else None,
            }
        entry["per_season"] = per_season
        entry["open_ts"] = {"upd_parse_rate": float(pd.to_datetime(panel["open_upd_utc"], utc=True, errors="coerce").notna().mean()),
                            "lead_hours_quantiles": _q(pd.to_numeric(panel["open_lead_hours"], errors="coerce"))}
        entry["close_ts"] = close_timestamp_quality(raw, dedup)
        entry["status"] = "OK"
        audit["series"][series] = entry
        print(f"[panels] {series}: panel={len(panel):,} rows; per-season close coverage in audit", flush=True)

    (out / "coverage_audit.json").write_text(json.dumps(audit, indent=1, default=str))
    print(f"[panels] wrote panels + coverage_audit.json to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
