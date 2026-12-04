"""Build the RES-12 Run 3 screen input from the RES-09 lineage.

Lineage (RES-09, scripts/discovery_screen.py, first scan Nov 16 2026):
  odds    : Action Network backfill parquet, bucket Odds/actionnetwork_{league}/{market}/
            -- read here from the local cache ~/workspace/beezy/p8-screen-cache/an
            (identical partitions, downloaded by the RES-09 run; no GCS writes).
  outcomes: banked masters in the same cache (NBA/NHL box-score masters,
            nflverse player_stats + schedules, MLB Statcast PA master +
            SB box-score master), via discovery_screen.py's own adapters.
  panel   : discovery_screen.build_panel (real books only, two-sided at the
            modal line, >= 4 books), settle (fail-closed), trailing_features,
            walk_forward (expanding window; p_sig is the out-of-sample model
            probability, p_mkt the proportional devig of the median book).

RES-12 input row = one RES-09 out-of-sample row:
  p_cons  = p_mkt as supplied (the fixed screen re-devigs it from the raw
            median-book decimal prices carried on the same row),
  p_model = p_sig (RES-09 walk-forward model probability),
  outcome = settled over indicator,
  roi_model_cons / roi_cons_only: per-row best-price returns (NaN = no bet)
            for the blend-disagreement selection (>= 5pp, as in RES-09's
            best_price_rois) and the no-model line-shopping control on the
            same row; roi_lambda_t0 = roi_model_cons (AN boards are closing
            snapshots with no intraday path, so no separate first-passage
            ROI exists on this panel),
  p4_roi  = the cell's RES-09 control best-price ROI (constant per cell;
            0.0 when the control placed no bets, counted in diagnostics).
"""
import json
import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.expanduser("~/workspace/mlb-betting-fixes")
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "scripts"))
import discovery_screen as DS  # noqa: E402

CACHE = os.path.expanduser("~/workspace/beezy/p8-screen-cache")
OUT_DIR = os.path.expanduser("~/workspace/beezy/res12-run-outputs/run3")
BEST_GAP = DS.BEST_GAP


def load_frames(league: str, market: str) -> list[pd.DataFrame]:
    dst = os.path.join(CACHE, "an", league, market)
    frames = []
    for f in sorted(os.listdir(dst)):
        if f.endswith(".parquet"):
            frames.append(pd.read_parquet(os.path.join(dst, f), columns=DS.PANEL_COLS))
    return frames


def row_rois(oos: pd.DataFrame) -> pd.DataFrame:
    oos = oos.copy()
    p_b = oos["p_blend"].to_numpy()
    p_m = oos["p_mkt"].to_numpy()
    y = oos["y"].to_numpy()
    bo = oos["best_over_dec"].to_numpy()
    bu = oos["best_under_dec"].to_numpy()
    diff = p_b - p_m
    gap_o = p_m - 1.0 / bo
    gap_u = (1 - p_m) - 1.0 / bu

    def ret(sel, win, dec):
        return np.where(sel, np.where(win, dec - 1.0, -1.0), np.nan)

    oos["roi_model_cons"] = ret(diff >= BEST_GAP, y == 1, bo)
    oos["roi_model_cons"] = oos["roi_model_cons"].where(
        diff >= BEST_GAP, ret(diff <= -BEST_GAP, y == 0, bu))
    oos["roi_cons_only"] = ret(gap_o >= BEST_GAP, y == 1, bo)
    oos["roi_cons_only"] = oos["roi_cons_only"].where(
        gap_o >= BEST_GAP, ret(gap_u >= BEST_GAP, y == 0, bu))
    oos["roi_lambda_t0"] = oos["roi_model_cons"]
    return oos


def main() -> None:
    all_rows = []
    diagnostics = []
    for league in ["nba", "nhl", "nfl", "mlb"]:
        adapter = DS.ADAPTERS[league](CACHE)
        actuals = adapter["actuals"]
        # market list from the cache (same universe as the bucket listing)
        markets = sorted(
            d for d in os.listdir(os.path.join(CACHE, "an", league))
            if os.path.isdir(os.path.join(CACHE, "an", league, d)))
        markets = [m for m in markets if DS.is_main_market(m)]
        for market in markets:
            rec = {"league": league, "stat": market}
            if market not in actuals.columns:
                rec["stage"] = "no_outcome_mapping"
                diagnostics.append(rec)
                continue
            frames = load_frames(league, market)
            panel, counts = DS.build_panel(
                frames, min_books=DS.MIN_BOOKS,
                date_mode=DS.DATE_MODE.get(league, "slate"))
            rec["panel_counts"] = counts
            settled, scounts = DS.settle(
                panel, actuals, market, game_map=adapter["game_map"],
                alias=adapter["alias"])
            rec["settle_counts"] = scounts
            settled = settled[settled["y"].notna()].copy()
            rec["settled_rows"] = int(len(settled))
            if settled.empty:
                rec["stage"] = "zero_settled"
                diagnostics.append(rec)
                continue
            settled = DS.trailing_features(actuals, market, settled, adapter["ambiguous"])
            oos = DS.walk_forward(settled)
            rec["oos_rows"] = int(len(oos))
            rec["oos_dates"] = int(oos["date"].nunique()) if len(oos) else 0
            if oos.empty:
                rec["stage"] = "zero_oos"
                diagnostics.append(rec)
                continue
            m = DS.score_cell(oos)
            rec["res09_metrics"] = {
                k: (None if isinstance(v, float) and not np.isfinite(v) else v)
                for k, v in m.items()}
            p4 = m["control_best_roi"]
            rec["p4_roi_used"] = float(p4) if np.isfinite(p4) else 0.0
            rec["control_best_n"] = int(m["control_best_n"])
            oos = row_rois(oos)
            part = pd.DataFrame({
                "league": league,
                "stat": market,
                "game_date": oos["date"],
                "player": oos["player_name"],
                "line": oos["line"],
                "p_cons": oos["p_mkt"],
                "p_model": oos["p_sig"],
                "n_books": oos["n_books"],
                "dispersion": oos["dispersion"],
                "med_over_dec": oos["med_over_dec"],
                "med_under_dec": oos["med_under_dec"],
                "outcome": oos["y"].astype(int),
                "roi_model_cons": oos["roi_model_cons"],
                "roi_cons_only": oos["roi_cons_only"],
                "roi_lambda_t0": oos["roi_lambda_t0"],
                "p4_roi": rec["p4_roi_used"],
            })
            all_rows.append(part)
            rec["stage"] = "input_rows"
            rec["input_rows"] = int(len(part))
            diagnostics.append(rec)
            print(f"{league}/{market}: settled={rec['settled_rows']} oos={rec['oos_rows']}",
                  flush=True)

    df = pd.concat(all_rows, ignore_index=True) if all_rows else pd.DataFrame()
    df.to_csv(os.path.join(OUT_DIR, "res12_input.csv"), index=False)
    with open(os.path.join(OUT_DIR, "build_diagnostics.json"), "w") as fh:
        json.dump(diagnostics, fh, indent=1, default=str)
    print(f"INPUT: {len(df)} rows, "
          f"dates {df['game_date'].min()}..{df['game_date'].max() if len(df) else 'n/a'}, "
          f"cells {df.groupby(['league', 'stat']).ngroups if len(df) else 0}")


if __name__ == "__main__":
    main()
