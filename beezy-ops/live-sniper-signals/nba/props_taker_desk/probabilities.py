#!/usr/bin/env python3
"""Probability provider for the Kalshi NBA prop singles TAKER desk (shadow).

This is the STACK+E serving path, reused — not reimplemented — from the
Stage 2 rebounds shadow (modeling/build1/rebounds_shadow.py):

  BettingPros daily rebounds panel for the date
    -> open-consensus panel + as-of-open PIT features (shadow functions)
    -> frozen STACK+E artifact (rebounds_shadow_model_20261128.json)
    -> p_glm = model P(rebounds > sportsbook open line), a CLOSE prediction
    -> per-strike probabilities via the shadow's own NegBin repricer
       (reprice_rebounds_nbinom: invert p_glm at the open line through the
       frozen phi table to an implied mu, then evaluate at any strike).

The desk consumes p_glm + open_line + phi_table and reprices onto Kalshi
KXNBAREB floor strikes (P(YES) = P(rebounds > floor_strike)) at decision
time, exactly as the shadow's Kalshi mapper (map_fires_to_kalshi) does.

Differences from the shadow runner, by design:
  - Emits probabilities for EVERY evaluated player-game, not only
    STACK+E fires. The fire rule is the sportsbook bet-selection rule;
    this desk's gate is our probability vs Kalshi's price, so it needs
    the whole probability surface.
  - No grading, no vetoes, no writes into the shadow's directories.
    Crosswalk/injury state is kept in this desk's own state/ cache/
    dirs, seeded read-only from the shadow's _state files.

DATA CADENCE (binding constraint, verified 2026-11-30): the BettingPros
daily file for date D lands in GCS at ~13:02Z on D+1 (the 2026-11-28
blob's updated stamp is 2026-11-29T13:02:36Z; no same-day blob exists).
So this provider can only score a slate the morning AFTER its games.
Pregame live use for a same-day slate is impossible from this source;
the desk handles that honestly (see desk.py / SINGLES-PROPS-DESK.md).

Usage:
  python probabilities.py --date 2026-11-28 [--out-dir DIR]
Writes probs/probabilities_<date>.jsonl and probs/panel_<date>.parquet
under the desk dir (or --out-dir).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq

MODEL_DIR = Path("/home/hatch/workspace/mlb-betting-modeling")
sys.path.insert(0, str(MODEL_DIR))

from modeling.build1 import rebounds_shadow as RS  # noqa: E402
from modeling.build1.consensus_open import build_open_consensus_features  # noqa: E402
from modeling.build1.datasets import (  # noqa: E402
    CLIP,
    assert_open_asof_discipline,
    build_nba_pit_features,
)
from modeling.build1.models import attach_close_target  # noqa: E402
from modeling.build1.sweep_crosswalks import (  # noqa: E402
    compute_nba_boxscore_stat,
    extend_nba_crosswalk,
)
from modeling.build1.sweep_panels import build_generic_open_close_panels  # noqa: E402
from nba.props import dist as Dd  # noqa: E402

DESK_DIR = Path(__file__).resolve().parent
BUILD1_OUT_DIR = MODEL_DIR / "docs/analysis/modeling_build1"
MODEL_PATH = BUILD1_OUT_DIR / "rebounds_shadow_model_20261128.json"
SHADOW_STATE = Path("/home/hatch/workspace/beezy/rebounds-shadow/_state")


def implied_mu(open_line: float, p_over: float, phi_table: dict) -> float:
    """Invert P(over open_line) to the NegBin mu, mirroring
    reprice_rebounds_nbinom's inversion exactly (same phi, same bracket)."""
    p_tgt = float(np.clip(p_over, 1e-4, 1.0 - 1e-4))
    phi_line = max(float(Dd.phi_from_table(max(float(open_line), 1.0), phi_table)), 1.05)

    def _p_at(line_val: float, mu: float) -> float:
        return float(Dd.p_over(line_val, mu, phi_line * mu, family="nbinom"))

    lo, hi = 0.05, max(40.0, float(open_line) * 4.0 + 10.0)
    if _p_at(open_line, lo) - p_tgt >= 0.0:
        return lo
    if _p_at(open_line, hi) - p_tgt <= 0.0:
        return hi
    return float(brentq(lambda m: _p_at(open_line, m) - p_tgt, lo, hi, xtol=1e-5))


def build_panel(target_date: str, refresh_assets: bool = True) -> pd.DataFrame:
    """Mirror score_shadow_day's prediction half (no grading / no fires /
    no shadow writes). Returns the evaluated panel with p_glm attached."""
    day = str(target_date)[:10]
    desk_cache = DESK_DIR / "cache"
    desk_state = DESK_DIR / "state"
    desk_state.mkdir(parents=True, exist_ok=True)
    inj_store = desk_cache / "injuries"

    dedup = pd.read_csv(BUILD1_OUT_DIR / "parent_book_dedup.csv")

    xw_state = desk_state / "crosswalk_nba.csv"
    gm_state = desk_state / "game_matches_nba.csv"
    if not xw_state.exists():
        seed = SHADOW_STATE / "crosswalk_nba.csv"
        src = seed if seed.exists() else (BUILD1_OUT_DIR / "crosswalk_nba.csv")
        pd.read_csv(src).to_csv(xw_state, index=False)
    if not gm_state.exists():
        seed = SHADOW_STATE / "game_matches_nba.csv"
        src = seed if seed.exists() else (BUILD1_OUT_DIR / "game_matches_nba.csv")
        pd.read_csv(src).to_csv(gm_state, index=False)
    existing_xw = pd.read_csv(xw_state)
    existing_gm = pd.read_csv(gm_state)
    # Repair (desk-local state only): game_matches rows persisted with a
    # NaN game_id — written when an extension ran before the day's
    # boxscores landed — are treated as "known" by extend_nba_crosswalk
    # and never rematched (keep-first dedup). Dropping them here lets
    # the matcher retry. This is exactly what poisoned the shadow's own
    # 2026-11-28 slate (its _state carries the same NaN rows; its
    # "0 fires" day was an empty panel, not a no-edge day).
    n_poisoned = int(existing_gm["game_id"].isna().sum())
    if n_poisoned:
        existing_gm = existing_gm[existing_gm["game_id"].notna()].copy()
        existing_gm.to_csv(gm_state, index=False)

    raw_day = RS.load_daily_bp_rebounds(day, shadow_cache_dir=desk_cache, refresh=False)
    if len(raw_day) == 0:
        return pd.DataFrame()

    assets = RS.load_fresh_nba_outside_assets(refresh_current_season=refresh_assets)
    nba_xw, nba_gm = extend_nba_crosswalk(raw_day, assets, existing_xw=existing_xw, existing_gm=existing_gm)
    nba_xw.to_csv(xw_state, index=False)
    nba_gm.to_csv(gm_state, index=False)

    panel, _counts = build_generic_open_close_panels(raw_day, dedup, market_kind="ou", is_prop=True)
    if len(panel) == 0:
        return pd.DataFrame()

    gm_ok = nba_gm[nba_gm["game_id"].notna()][["event_id", "game_id", "g_date"]].drop_duplicates("event_id")
    xw_ok = nba_xw[nba_xw["status"] == "ok"][["bp_player_id", "espn_id"]].rename(columns={"espn_id": "native_id"})
    player_names = (
        raw_day[["player_id", "player"]]
        .assign(bp_player_id=lambda x: pd.to_numeric(x["player_id"], errors="coerce"))
        .dropna(subset=["bp_player_id"])
        .assign(bp_player_id=lambda x: x["bp_player_id"].astype(int))
        .drop_duplicates("bp_player_id")[["bp_player_id", "player"]]
    )
    panel = (
        panel.merge(gm_ok, on="event_id", how="inner")
        .merge(xw_ok, on="bp_player_id", how="inner")
        .merge(player_names, on="bp_player_id", how="left")
    )
    if len(panel) == 0:
        return pd.DataFrame()
    panel["game_id"] = panel["game_id"].astype(int)
    panel["native_id"] = panel["native_id"].astype(int)
    panel["date"] = panel["date"].astype(str).str[:10]
    panel["g_date"] = panel["g_date"].astype(str).str[:10]
    panel["row_id"] = [f"{RS.SERIES_ID}:{e}:{p}" for e, p in zip(panel["event_id"], panel["bp_player_id"])]

    w_min = int(RS.STACK_E_CONFIG["consensus_window_min"])
    oc = build_open_consensus_features(raw_day, panel, dedup, window_min=w_min)
    for col in oc.columns:
        panel[col] = oc[col].to_numpy()
    del raw_day

    pb = assets["player_boxscores"]
    pb_real = pb[pb["season_type"].isin([2, 3, 5]) & pb["athlete_id"].notna() & pb["game_id"].notna()].copy()
    pb_real["athlete_id"] = pb_real["athlete_id"].astype(int)
    pb_real["game_id"] = pb_real["game_id"].astype(int)
    pb_real["_target_stat"] = compute_nba_boxscore_stat(pb_real, RS.SERIES_ID)

    out_box = pb_real[["game_id", "athlete_id", "did_not_play", "minutes", "_target_stat"]].rename(
        columns={"athlete_id": "native_id", "_target_stat": "actual"}
    )
    out_box["is_dnp"] = out_box["did_not_play"].fillna(False).astype(bool) | out_box["minutes"].isna()
    panel = panel.merge(out_box[["game_id", "native_id", "actual", "is_dnp"]], on=["game_id", "native_id"], how="left")
    panel["is_dnp"] = panel["is_dnp"].astype("boolean").fillna(True).astype(bool)
    panel["actual"] = pd.to_numeric(panel["actual"], errors="coerce")
    panel["is_push"] = (~panel["is_dnp"]) & panel["actual"].notna() & np.isclose(
        panel["actual"].to_numpy(dtype=float), panel["open_line"].to_numpy(dtype=float)
    )
    panel["y_open"] = np.where(
        (~panel["is_dnp"]) & panel["actual"].notna() & (~panel["is_push"]),
        (panel["actual"].to_numpy(dtype=float) > panel["open_line"].to_numpy(dtype=float)).astype(float),
        np.nan,
    )

    RS.sync_day_official_injuries(day, inj_store_dir=inj_store, refresh=refresh_assets)
    feat = build_nba_pit_features(panel, pb_real, "_target_stat", inj_store)
    panel = pd.concat([panel, feat], axis=1)

    assert_open_asof_discipline(panel, label=f"props_taker_desk:{day}")

    post_inj = RS.compute_post_open_pretip_injury_changes(panel, pb_real, inj_store, day)
    panel["post_open_inj_flag"] = post_inj["post_open_inj_flag"].to_numpy(dtype=bool)
    panel["post_open_inj_detail"] = post_inj["post_open_inj_detail"].to_numpy()

    art = RS.load_frozen_model_artifact(MODEL_PATH)
    p_glm, p_cal = RS.predict_with_frozen_model(panel, art)
    panel["p_glm"] = p_glm
    panel["p_calib"] = p_cal
    panel["p_open_ctrl"] = np.clip(panel["p_open"].to_numpy(dtype=float), *CLIP)
    try:
        panel["p_close_target"] = attach_close_target(
            panel, float(art["line_shift_beta"]), min_n_close_at_open=int(RS.STACK_E_CONFIG["min_n_close_at_open"])
        ).to_numpy(dtype=float)
    except Exception:
        panel["p_close_target"] = np.nan
    panel.attrs["phi_table"] = art["phi_table"]
    return panel


def panel_to_prob_rows(panel: pd.DataFrame, target_date: str, phi_table: dict) -> list[dict]:
    """One probability row per evaluated player-game. Strike probabilities
    are NOT precomputed for every strike: the row carries open_line +
    p_glm + the phi table reference values the desk's repricer needs
    (identical inputs to the shadow mapper's reprice call)."""
    rows = []
    for r in panel.itertuples(index=False):
        mu = implied_mu(float(r.open_line), float(r.p_glm), phi_table)
        phi_line = max(float(Dd.phi_from_table(max(float(r.open_line), 1.0), phi_table)), 1.05)
        ev_tk = RS._kalshi_event_ticker(str(r.g_date), str(r.away), str(r.home))
        rows.append({
            "date": str(target_date)[:10],
            "g_date": str(r.g_date)[:10],
            "event_id": int(r.event_id),
            "game_id": int(r.game_id),
            "kalshi_event": ev_tk,
            "away": str(r.away),
            "home": str(r.home),
            "scheduled_utc": str(getattr(r, "scheduled_utc", "")),
            "bp_player_id": int(r.bp_player_id),
            "native_id": int(r.native_id),
            "player": str(r.player),
            "open_line": float(r.open_line),
            "open_book_name": str(getattr(r, "open_book_name", "")),
            "open_upd_utc": str(getattr(r, "open_upd_utc", "")),
            "p_open": float(r.p_open),
            "p_glm": float(r.p_glm),
            "p_calib": float(r.p_calib),
            "p_close_target": (float(r.p_close_target) if pd.notna(r.p_close_target) else None),
            "implied_mu": round(mu, 4),
            "phi_at_open_line": round(phi_line, 4),
            "post_open_inj_flag": bool(r.post_open_inj_flag),
            "post_open_inj_detail": str(getattr(r, "post_open_inj_detail", "")),
            "stack_e_fired": bool(getattr(r, "fired_stack_e", False)) if hasattr(r, "fired_stack_e") else None,
        })
    return rows


def build_probabilities(target_date: str, out_dir: Path | None = None, refresh_assets: bool = True) -> dict:
    day = str(target_date)[:10]
    out_dir = Path(out_dir) if out_dir else (DESK_DIR / "probs")
    out_dir.mkdir(parents=True, exist_ok=True)
    panel = build_panel(day, refresh_assets=refresh_assets)
    if len(panel) == 0:
        return {"date": day, "n_rows": 0, "path": None}
    # STACK+E fire flags, computed with the shadow's own rule for reference
    try:
        fire_mask, _bet_over = RS.apply_side_aware_rule(
            panel, "p_glm",
            over_thr=float(RS.STACK_E_CONFIG["over_thr"]),
            under_thr=float(RS.STACK_E_CONFIG["under_thr"]),
            max_edge=float(RS.STACK_E_CONFIG["max_edge"]),
            excluded_books=RS.STACK_E_CONFIG["excluded_books"],
        ) if hasattr(RS, "apply_side_aware_rule") else (np.zeros(len(panel), dtype=bool), None)
        panel["fired_stack_e"] = fire_mask
    except Exception:
        panel["fired_stack_e"] = False
    rows = panel_to_prob_rows(panel, day, panel.attrs["phi_table"])
    path = out_dir / f"probabilities_{day}.jsonl"
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    panel.to_parquet(out_dir / f"panel_{day}.parquet", index=False)
    return {
        "date": day,
        "n_rows": len(rows),
        "n_fired_stack_e": int(sum(1 for r in rows if r.get("stack_e_fired"))),
        "path": str(path),
        "built_utc": datetime.now(timezone.utc).isoformat(),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--no-refresh", action="store_true")
    args = ap.parse_args()
    res = build_probabilities(args.date, out_dir=args.out_dir, refresh_assets=not args.no_refresh)
    print(json.dumps(res, indent=2))
    return 0 if res["n_rows"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
