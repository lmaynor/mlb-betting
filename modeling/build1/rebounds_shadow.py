"""Stage 2 paper shadow runner for NBA Rebounds STACK+E (RUL-20261128 + rebounds-shadow-spec-2026-11-28.md).

Paper only. No orders, no stakes, no serving changes.

Frozen rule from Modeling Build 1 improvements (commit 0301ba9):
  - Change A: W=15m contemporaneous peer consensus-at-open features, guard_tau=None
  - Change B: min3_direct_1 training (all same-line + line-move rows with >=1 open-line close quote)
  - Change E: side-aware open edge thresholds: Over >= 0.75pp, Under >= 2.00pp, 8.00pp ceiling,
    no book exclusions
  - Clean as-of-open pipeline (assert_open_asof_discipline on every row)
"""
from __future__ import annotations

import argparse
import dataclasses
import gc
import json
import math
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests
from scipy.optimize import brentq

from ev.kalshi_props import kalshi_player_codes, parse_prop_ticker
from ev.sizing import PAPER_BANKROLL_USD, pnl_usd, size_side
from mlb.execution.kalshi.fees import taker_fee
from mlb_core.data.player_names import norm_name
from mlb_core.odds.utils import american_to_decimal, american_to_implied_prob, clv_pct_from_prices
from modeling.build1.audits import (
    _score_subset_bets,
    audit_a1_intraday_leakage,
    audit_a2_calib_control,
    audit_a4_points_slope,
    audit_a5_rebounds_ece,
)
from modeling.build1.consensus_open import OPEN_CONSENSUS_FEATURES, build_open_consensus_features
from modeling.build1.crosswalks import canon_nba_team
from modeling.build1.datasets import (
    BOXSCORE_DURATION_HOURS,
    CLIP,
    assert_open_asof_discipline,
    build_nba_pit_features,
    logit_arr,
    sigmoid_arr,
)
from modeling.build1.library_io import (
    DEFAULT_CACHE_DIR,
    NBA_HOOPR_SEASONS,
    _gcs_bucket,
    cache_gcs_blob,
    clean_bettingpros_frame,
    load_manifest,
    load_nba_outside_assets,
    manifest_sha256,
)
from modeling.build1.line_move_pairs import build_line_move_train_mask
from modeling.build1.models import (
    NBA_OUTSIDE_FEATURES,
    SHARED_OPEN_FEATURES,
    DesignPreprocessor,
    WeightedOffsetGLM,
    _add_open_kind_flags,
    _fit_calibration_only,
    attach_close_target,
    build_fold2_export_frame,
    calibration_slope_and_ece,
    clustered_student_t,
    compute_sample_weights,
    cross_entropy_vec,
    fit_line_shift_scale,
)
from modeling.build1.nba_dataset_builder import assemble_nba_prop_dataset, select_open_consensus_window
from modeling.build1.rebounds_hardening import apply_side_aware_rule, grade_side_aware_rule
from modeling.build1.sweep_crosswalks import compute_nba_boxscore_stat, extend_nba_crosswalk
from modeling.build1.sweep_panels import build_generic_open_close_panels
from nba.props import dist as Dd
from nba.props import official_availability as OA

SERIES_ID = "nba/props/rebounds"
BUILD1_OUT_DIR = Path("docs/analysis/modeling_build1")
DEFAULT_MODEL_PATH = BUILD1_OUT_DIR / "rebounds_shadow_model_20261128.json"
DEFAULT_SHADOW_DIR = Path("/home/hatch/workspace/beezy/rebounds-shadow")
DEFAULT_FORWARD_CAPTURE_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study")
DEFAULT_FROZEN_FIT_END_DATE = "2026-11-25"
SHADOW_START_DATE = "2026-11-28"
SHADOW_MIN_READ_DATE = "2026-12-12"

KALSHI_PUBLIC_BASE = "https://api.elections.kalshi.com/trade-api/v2"
KALSHI_USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"
KALSHI_SERIES = "KXNBAREB"
KALSHI_FEE_MULTIPLIER = 1.0

STACK_E_CONFIG: dict[str, Any] = {
    "rule_name": "STACK+E",
    "source_commit": "0301ba9",
    "series": SERIES_ID,
    "consensus_window_min": 15,
    "train_scope": "direct_1",
    "min_n_close_at_open": 3,
    "half_life": 180.0,
    "lam_main": 30.0,
    "lam_book": 100.0,
    "guard_tau": None,
    "over_thr": 0.0075,
    "under_thr": 0.0200,
    "max_edge": 0.0800,
    "excluded_books": [],
}

STACK_E_FEATURES: list[str] = SHARED_OPEN_FEATURES + NBA_OUTSIDE_FEATURES + OPEN_CONSENSUS_FEATURES

PER_FIRE_COLUMNS: list[str] = [
    "fire_id",
    "date",
    "g_date",
    "is_smoke",
    "event_id",
    "game_id",
    "away",
    "home",
    "scheduled_utc",
    "bp_player_id",
    "native_id",
    "player",
    "open_book_id",
    "open_parent_book_id",
    "open_book_name",
    "open_source_kind",
    "open_upd_utc",
    "open_line",
    "side",
    "open_over_odds",
    "open_under_odds",
    "taken_odds",
    "taken_dec",
    "taken_prob",
    "p_open",
    "p_calib",
    "p_glm",
    "pred_close_side",
    "edge_pp",
    "close_modal_line",
    "n_close_parent_books",
    "n_close_at_open",
    "is_same_line",
    "p_close_modal",
    "p_close_at_open",
    "p_close_target",
    "close_prob_side",
    "med_close_over_at_open",
    "med_close_under_at_open",
    "actual_rebounds",
    "is_dnp",
    "is_push",
    "passes_eval_depth",
    "y_open",
    "won",
    "prob_clv_pp",
    "ev_at_close_pct",
    "price_clv_vs_med_pct",
    "roi_pct",
    "fair_probability",
    "best_price",
    "blended_probability",
    "kelly_stake_usd",
    "kelly_pnl_usd",
    "inj_covered",
    "inj_report_id",
    "inj_asof_utc",
    "own_inj_listed",
    "own_inj_q_or_worse",
    "post_open_inj_flag",
    "post_open_inj_detail",
    "injury_veto",
    "injury_veto_reason",
    "grade_status",
    "kalshi_mapped",
    "kalshi_unmapped_reason",
    "kalshi_ticker",
    "kalshi_n",
    "kalshi_strike",
    "kalshi_strike_diff",
    "kalshi_open_time",
    "kalshi_quote_source",
    "kalshi_quote_ts",
    "kalshi_yes_bid",
    "kalshi_yes_ask",
    "kalshi_no_ask",
    "kalshi_side",
    "kalshi_ask_side",
    "kalshi_p_repriced",
    "kalshi_p_repriced_side",
    "kalshi_p_close_repriced_side",
    "kalshi_edge_vs_ask_pp",
    "kalshi_taker_fee",
    "kalshi_net_edge_vs_ask_pp",
    "kalshi_result",
    "kalshi_settlement_value",
    "kalshi_won",
    "kalshi_prob_clv_pp",
    "kalshi_ev_at_close_pct",
    "kalshi_ev_net_pct",
    "kalshi_roi_gross_pct",
    "kalshi_roi_net_pct",
    "kalshi_grade_status",
]


def _git_head_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"


def _json_safe(obj: Any) -> Any:
    """Convert numpy/pandas scalars and NaNs into clean JSON-safe primitives."""
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return None if not math.isfinite(v) else v
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if pd.isna(obj) if not isinstance(obj, (str, bytes)) else False:
        return None
    return obj


def _clustered_stats_safe(vals: np.ndarray, clusters: np.ndarray) -> dict:
    """Wrapper around `clustered_student_t` returning None-safe stats even for n < 2 or G < 2."""
    arr = np.asarray(vals, dtype=float)
    ok = np.isfinite(arr)
    n = int(ok.sum())
    if n == 0:
        return {"n": 0, "G": 0, "mean": None, "se": None, "z": None, "ci_lo": None, "ci_hi": None}
    cl = np.asarray(clusters)[ok]
    G = int(pd.Series(cl).nunique())
    if n == 1:
        return {"n": 1, "G": G, "mean": float(arr[ok][0]), "se": None, "z": None, "ci_lo": None, "ci_hi": None}
    res = clustered_student_t(arr, clusters)
    return _json_safe(res)


# ---------------------------------------------------------------------------
# Frozen model artifact: fit once, serialize cleanly, predict deterministically
# ---------------------------------------------------------------------------
def fit_rebounds_phi_table(
    player_boxscores: pd.DataFrame,
    fit_end_date: str = DEFAULT_FROZEN_FIT_END_DATE,
) -> dict:
    """Fit NegBin dispersion phi(mu) = Var(rebounds | mu) / mu strictly on boxscores <= fit_end_date."""
    pb = player_boxscores[
        player_boxscores["season_type"].isin([2, 3, 5])
        & (~player_boxscores["did_not_play"].fillna(False).astype(bool))
        & player_boxscores["minutes"].notna()
        & player_boxscores["rebounds"].notna()
    ].copy()
    pb["g_date"] = pb["game_date"].astype(str).str[:10]
    pb = pb[pb["g_date"] <= str(fit_end_date)[:10]].sort_values(["athlete_id", "g_date", "game_id"], kind="mergesort")
    pb["reb_num"] = pd.to_numeric(pb["rebounds"], errors="coerce")
    pb["l10"] = pb.groupby("athlete_id", sort=False)["reb_num"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=5).mean()
    )
    sub = pb[pb["l10"].notna() & (pb["l10"] > 0.5) & pb["reb_num"].notna()]
    if len(sub) < 500:
        return {"log_mu": [float(np.log(5.0))], "phi": [1.50]}
    tbl = Dd.fit_phi_table(sub["l10"].to_numpy(dtype=float), sub["reb_num"].to_numpy(dtype=float), bins=8, min_per_bin=500)
    return {
        "log_mu": [round(float(x), 6) for x in tbl["log_mu"]],
        "phi": [round(float(x), 6) for x in tbl["phi"]],
    }


def fit_frozen_stack_e_artifact(
    fit_end_date: str = DEFAULT_FROZEN_FIT_END_DATE,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    out_dir: Path = BUILD1_OUT_DIR,
    df_rebounds: pd.DataFrame | None = None,
    phi_table: dict | None = None,
) -> dict:
    """Fit the frozen STACK+E WeightedOffsetGLM + calibration control strictly on date <= fit_end_date."""
    if df_rebounds is None:
        imp_path = Path(cache_dir) / "joined_imp_nba_props_rebounds.parquet"
        if imp_path.exists():
            df_rebounds = pd.read_parquet(imp_path)
        else:
            dedup = pd.read_csv(out_dir / "parent_book_dedup.csv")
            nba_xw = pd.read_csv(out_dir / "crosswalk_nba.csv")
            nba_gm = pd.read_csv(out_dir / "game_matches_nba.csv")
            df_rebounds, _ = assemble_nba_prop_dataset(SERIES_ID, dedup, nba_xw, nba_gm, cache_dir=cache_dir)

    w_min = int(STACK_E_CONFIG["consensus_window_min"])
    d = _add_open_kind_flags(select_open_consensus_window(df_rebounds, w_min))
    dates = d["date"].astype(str).str[:10]
    train_full = d[(dates <= str(fit_end_date)[:10]) & d["passes_train_depth"]].copy()
    if len(train_full) == 0:
        raise ValueError(f"No training rows found <= {fit_end_date}")
    assert_open_asof_discipline(train_full, label=f"rebounds_shadow_fit:{fit_end_date}")

    tr_mask = build_line_move_train_mask(train_full, STACK_E_CONFIG["train_scope"])
    tr_fit = train_full.loc[tr_mask].copy()

    beta_full = fit_line_shift_scale(tr_fit)
    y_tr_full = attach_close_target(
        tr_fit, beta_full, min_n_close_at_open=int(STACK_E_CONFIG["min_n_close_at_open"])
    ).to_numpy(dtype=float)

    prep = DesignPreprocessor.fit(tr_fit, STACK_E_FEATURES)
    w_glm = compute_sample_weights(tr_fit, fit_end_date, float(STACK_E_CONFIG["half_life"]))
    off_tr = tr_fit["z_open"].to_numpy(dtype=float)

    X_tr, is_bk = prep.transform_glm(tr_fit)
    pen = np.where(is_bk, float(STACK_E_CONFIG["lam_book"]), float(STACK_E_CONFIG["lam_main"]))
    mdl = WeightedOffsetGLM(pen).fit(X_tr, y_tr_full, off_tr, w_glm)
    cal = _fit_calibration_only(tr_fit, y_tr_full, w_glm)

    if phi_table is None:
        assets = load_nba_outside_assets(cache_dir=cache_dir)
        phi_table = fit_rebounds_phi_table(assets["player_boxscores"], fit_end_date=fit_end_date)

    coef_names = ["intercept"] + prep.feature_cols + [f"open_bk_{b}" for b in prep.book_ids]
    return {
        "artifact_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "code_sha_at_fit": _git_head_sha(),
        "manifest_sha256": manifest_sha256(),
        "rule": STACK_E_CONFIG,
        "fit_end_date": str(fit_end_date)[:10],
        "train_summary": {
            "n_train_full": int(len(train_full)),
            "n_train_fit": int(len(tr_fit)),
            "train_date_min": str(tr_fit["date"].min())[:10],
            "train_date_max": str(tr_fit["date"].max())[:10],
            "line_shift_beta": float(beta_full),
        },
        "feature_cols": list(prep.feature_cols),
        "medians": {k: float(v) for k, v in prep.medians.items()},
        "book_ids": [int(b) for b in prep.book_ids],
        "line_shift_beta": float(beta_full),
        "glm": {
            "coef_names": coef_names,
            "w": [float(x) for x in mdl.w],
            "mu": [float(x) for x in mdl.mu],
            "sd": [float(x) for x in mdl.sd],
            "pen": [float(x) for x in mdl.pen],
        },
        "calib": {
            "w": [float(x) for x in cal.w],
            "mu": [float(x) for x in cal.mu],
            "sd": [float(x) for x in cal.sd],
            "pen": [float(x) for x in cal.pen],
        },
        "phi_table": phi_table,
    }


def save_frozen_model_artifact(artifact: dict, path: Path = DEFAULT_MODEL_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8")
    return path


def load_frozen_model_artifact(path: Path = DEFAULT_MODEL_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _reconstruct_glm(blob: dict) -> WeightedOffsetGLM:
    pen = np.asarray(blob["pen"], dtype=float)
    mdl = WeightedOffsetGLM(pen[1:])
    mdl.pen = pen
    mdl.w = np.asarray(blob["w"], dtype=float)
    mdl.mu = np.asarray(blob["mu"], dtype=float)
    mdl.sd = np.asarray(blob["sd"], dtype=float)
    return mdl


def predict_with_frozen_model(df: pd.DataFrame, model_art: dict) -> tuple[np.ndarray, np.ndarray]:
    """Score `df` using the serialized frozen STACK+E GLM + calibration-only control."""
    d = _add_open_kind_flags(df)
    prep = DesignPreprocessor(
        feature_cols=list(model_art["feature_cols"]),
        medians={k: float(v) for k, v in model_art["medians"].items()},
        book_ids=[int(b) for b in model_art["book_ids"]],
    )
    X_glm, _ = prep.transform_glm(d)
    off = d["z_open"].to_numpy(dtype=float)
    mdl = _reconstruct_glm(model_art["glm"])
    cal = _reconstruct_glm(model_art["calib"])
    p_glm = mdl.predict(X_glm, off)
    p_cal = cal.predict(d[["z_open"]].to_numpy(dtype=float), off)
    return p_glm, p_cal


def verify_fold2_parity(
    cache_dir: Path = DEFAULT_CACHE_DIR,
    out_dir: Path = BUILD1_OUT_DIR,
) -> dict:
    """Verify frozen STACK+E fit/serialize/predict reproduces Fold 2 results (commit 0301ba9) exactly."""
    imp = json.loads((out_dir / "improvement_results.json").read_text(encoding="utf-8"))
    frozen_f2 = imp["fold2_results"][SERIES_ID]["STACK"]["rebounds_change_E_fold2"]
    df_raw = pd.read_parquet(Path(cache_dir) / "joined_imp_nba_props_rebounds.parquet")
    art = fit_frozen_stack_e_artifact(fit_end_date="2025-07-31", cache_dir=cache_dir, out_dir=out_dir, df_rebounds=df_raw)

    d = _add_open_kind_flags(select_open_consensus_window(df_raw, 15))
    dates = d["date"].astype(str).str[:10]
    grade_eval = d[(dates >= "2025-08-01") & (dates <= "2026-07-31") & d["passes_eval_depth"]].copy()
    p_glm, p_cal = predict_with_frozen_model(grade_eval, art)

    scored = grade_eval.copy()
    scored["p_close_target"] = attach_close_target(
        grade_eval, float(art["line_shift_beta"]), min_n_close_at_open=3
    ).to_numpy(dtype=float)
    scored["p_open_ctrl"] = np.clip(grade_eval["p_open"].to_numpy(dtype=float), *CLIP)
    scored["p_calib"] = p_cal
    scored["p_glm"] = p_glm

    bm = grade_side_aware_rule(
        scored,
        "p_glm",
        over_thr=float(STACK_E_CONFIG["over_thr"]),
        under_thr=float(STACK_E_CONFIG["under_thr"]),
        max_edge=float(STACK_E_CONFIG["max_edge"]),
        excluded_books=STACK_E_CONFIG["excluded_books"],
        include_line_move_at_open=True,
    )
    f_bm = frozen_f2["bet_metrics"]
    match = (
        int(bm["n_bets"]) == int(f_bm["n_bets"])
        and int(bm["G"]) == int(f_bm["G"])
        and abs(bm["mean_ev_at_close_pct"]["mean"] - f_bm["mean_ev_at_close_pct"]["mean"]) < 1e-6
        and abs(bm["mean_prob_clv_pp"]["mean"] - f_bm["mean_prob_clv_pp"]["mean"]) < 1e-6
        and abs(bm["roi_pct"]["mean"] - f_bm["roi_pct"]["mean"]) < 1e-6
    )
    return {
        "exact_match": bool(match),
        "reproduced_n_bets": int(bm["n_bets"]),
        "frozen_n_bets": int(f_bm["n_bets"]),
        "reproduced_ev_pct": round(float(bm["mean_ev_at_close_pct"]["mean"]), 4),
        "frozen_ev_pct": round(float(f_bm["mean_ev_at_close_pct"]["mean"]), 4),
        "reproduced_roi_pct": round(float(bm["roi_pct"]["mean"]), 4),
        "frozen_roi_pct": round(float(f_bm["roi_pct"]["mean"]), 4),
    }


# ---------------------------------------------------------------------------
# Daily-lag BettingPros + outside asset ingestion (bypassing stale caches)
# ---------------------------------------------------------------------------
def load_daily_bp_rebounds(
    target_date: str,
    shadow_cache_dir: Path,
    refresh: bool = False,
) -> pd.DataFrame:
    """Load and clean one day's BettingPros NBA rebounds parquet from GCS (or local cache)."""
    day = str(target_date)[:10]
    local_bp = Path(shadow_cache_dir) / "bp_daily" / f"{day}.parquet"
    if not local_bp.exists() or refresh:
        bucket = _gcs_bucket()
        blob = bucket.blob(f"Odds/bettingpros_nba/rebounds/{day}.parquet")
        if not blob.exists():
            raise FileNotFoundError(f"GCS blob Odds/bettingpros_nba/rebounds/{day}.parquet not found")
        local_bp.parent.mkdir(parents=True, exist_ok=True)
        local_bp.write_bytes(blob.download_as_bytes())

    raw = pd.read_parquet(local_bp)
    manifest = load_manifest()
    entry = next(s for s in manifest["series"] if s["id"] == SERIES_ID)
    cleaned = clean_bettingpros_frame(raw, entry=entry)
    wanted_cols = [
        "date", "event_id", "scheduled", "season_type", "away", "home", "player_id", "player",
        "line", "side", "book_id", "book", "book_kind", "odds", "is_main", "is_open", "updated",
    ]
    keep = [c for c in wanted_cols if c in cleaned.columns]
    return cleaned[keep].copy() if len(cleaned) else pd.DataFrame(columns=keep)


def load_fresh_nba_outside_assets(
    cache_dir: Path = DEFAULT_CACHE_DIR,
    refresh_current_season: bool = True,
) -> dict[str, pd.DataFrame]:
    """Load NBA hoopR boxscores, schedules, and players_xwalk; refresh 2027 season & xwalk when live."""
    pb_frames = []
    sched_frames = []
    latest_season = max(NBA_HOOPR_SEASONS)
    for s in NBA_HOOPR_SEASONS:
        fr = bool(refresh_current_season and s == latest_season)
        p_pb = cache_gcs_blob(f"NBA/hoopr/player_boxscores/player_box_{s}.parquet", cache_dir, force_refresh=fr)
        p_sc = cache_gcs_blob(f"NBA/hoopr/schedules/nba_schedule_{s}.parquet", cache_dir, force_refresh=fr)
        pb_frames.append(pd.read_parquet(p_pb))
        sched_frames.append(pd.read_parquet(p_sc))
    xw_path = cache_gcs_blob("NBA/players_xwalk.csv", cache_dir, force_refresh=refresh_current_season)
    return {
        "player_boxscores": pd.concat(pb_frames, ignore_index=True),
        "schedules": pd.concat(sched_frames, ignore_index=True),
        "players_xwalk": pd.read_csv(xw_path),
    }


def sync_day_official_injuries(
    target_date: str,
    inj_store_dir: Path,
    refresh: bool = True,
) -> Path:
    """Sync NBA/injuries/official/{day-1, day}/report_*.csv and stage into {day}/ for PIT lookup.

    NBA publishes next-day official injury reports starting the afternoon/evening prior (e.g.
    reports in folder `2026-11-26/` carry `game_date == 2026-11-27`). Staging both `day - 1`
    and `day` CSVs under `inj_store_dir/NBA/injuries/official/{day}/` ensures `build_nba_pit_features`
    captures pre-open reports published the day before tip without reading stale cached parquets.
    """
    day = str(target_date)[:10]
    prev_day = (pd.Timestamp(day) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    raw_root = Path(inj_store_dir) / "_raw"
    stage_dir = Path(inj_store_dir) / "NBA" / "injuries" / "official" / day
    stage_dir.mkdir(parents=True, exist_ok=True)

    if not refresh and any(stage_dir.glob("report_*.csv")):
        return inj_store_dir

    bucket = _gcs_bucket()
    for src_day in (prev_day, day):
        src_cache = raw_root / src_day
        src_cache.mkdir(parents=True, exist_ok=True)
        blobs = [
            bl for bl in bucket.list_blobs(prefix=f"NBA/injuries/official/{src_day}/")
            if bl.name.endswith(".csv")
        ]
        for bl in blobs:
            fname = Path(bl.name).name
            dst_raw = src_cache / fname
            if refresh or not dst_raw.exists():
                dst_raw.write_bytes(bl.download_as_bytes())
            # Stage under target `day` with unique report_{src_day}_{hhmm}.csv name
            stem_suffix = fname[len("report_"):] if fname.startswith("report_") else fname
            dst_stage = stage_dir / f"report_{src_day}_{stem_suffix}"
            if dst_stage.exists() or dst_stage.is_symlink():
                dst_stage.unlink()
            dst_stage.symlink_to(dst_raw.resolve())
    return inj_store_dir


def compute_post_open_pretip_injury_changes(
    panel_df: pd.DataFrame,
    pb_real: pd.DataFrame,
    inj_store_dir: Path,
    target_date: str,
) -> pd.DataFrame:
    """Compare pre-open official injury status vs latest pre-tip official report for live veto review."""
    n_rows = len(panel_df)
    empty = pd.DataFrame(
        {
            "post_open_inj_flag": np.zeros(n_rows, dtype=bool),
            "post_open_inj_detail": [""] * n_rows,
        },
        index=panel_df.index,
    )
    if n_rows == 0:
        return empty

    day = str(target_date)[:10]
    day_dir = Path(inj_store_dir) / "NBA" / "injuries" / "official" / day
    csvs = sorted(day_dir.glob("report_*.csv")) if day_dir.exists() else []
    if not csvs:
        return empty

    frames = []
    for f in csvs:
        df_r = pd.read_csv(f)
        df_r["report_id"] = f"{day}/{f.stem}"
        frames.append(df_r)
    reports = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if len(reports) == 0:
        return empty

    reports["ts_utc"] = pd.to_datetime(reports["report_ts_et"], utc=True, errors="coerce")
    mt = reports["matchup"].astype(str).str.split("@", n=1, expand=True)
    reports["m_a"] = mt[0].map(canon_nba_team)
    reports["m_b"] = mt[1].map(canon_nba_team) if mt.shape[1] > 1 else None
    reports["game_date"] = pd.to_datetime(reports["game_date"])

    rows_for_res = pb_real[
        ["game_id", "game_date_time", "athlete_id", "athlete_display_name", "team_abbreviation"]
    ].dropna().copy()
    rows_for_res["player_id"] = rows_for_res["athlete_id"].astype(int)
    rows_for_res["name"] = rows_for_res["athlete_display_name"].astype(str)
    rows_for_res["team"] = rows_for_res["team_abbreviation"].map(canon_nba_team)
    rows_for_res["tip_sort"] = pd.to_datetime(rows_for_res["game_date_time"], utc=True, errors="coerce")
    rows_for_res = rows_for_res[["game_id", "tip_sort", "player_id", "name", "team"]].dropna(subset=["team"])
    reports_res, _ = OA.resolve(reports, rows_for_res)
    reports_res["gd_str"] = pd.to_datetime(reports_res["game_date"]).dt.strftime("%Y-%m-%d")
    reports_res = reports_res[reports_res["gd_str"] == day].copy()
    if len(reports_res) == 0:
        return empty

    pt_map = (
        pb_real[["game_id", "athlete_id", "team_abbreviation"]]
        .drop_duplicates(["game_id", "athlete_id"])
        .assign(team_c=lambda x: x["team_abbreviation"].map(canon_nba_team))
        .set_index(["game_id", "athlete_id"])["team_c"]
        .to_dict()
    )

    flags = np.zeros(n_rows, dtype=bool)
    details: list[str] = [""] * n_rows

    for i, r in enumerate(panel_df.itertuples(index=False)):
        gid = int(r.game_id)
        eid = int(r.native_id)
        tm = pt_map.get((gid, eid)) or canon_nba_team(str(getattr(r, "home", "")))
        op_ts = pd.to_datetime(r.open_upd_utc, utc=True)
        sc_ts = pd.to_datetime(r.sched_utc, utc=True) if pd.notna(r.sched_utc) else op_ts + pd.Timedelta(hours=24)

        sub_t = reports_res[(reports_res["team_code"] == tm) & (reports_res["ts_utc"] <= sc_ts)].copy()
        if len(sub_t) == 0:
            continue
        post = sub_t[sub_t["ts_utc"] > op_ts]
        if len(post) == 0:
            continue

        pre = sub_t[sub_t["ts_utc"] <= op_ts]
        latest_post_ts = post["ts_utc"].max()
        post_latest = post[post["ts_utc"] == latest_post_ts]
        pre_latest = pre[pre["ts_utc"] == pre["ts_utc"].max()] if len(pre) else pre.iloc[:0]

        def _snap_map(df_s: pd.DataFrame) -> dict[int, str]:
            out_m: dict[int, str] = {}
            for rr in df_s.itertuples(index=False):
                if pd.notna(rr.espn_id) and str(rr.status) in OA.LISTED_STATUSES:
                    out_m[int(rr.espn_id)] = str(rr.status)
            return out_m

        m_pre = _snap_map(pre_latest)
        m_post = _snap_map(post_latest)

        changes: list[str] = []
        own_pre = m_pre.get(eid, "Unlisted")
        own_post = m_post.get(eid, "Unlisted")
        if own_pre != own_post:
            changes.append(f"own:{own_pre}->{own_post}")

        # Track teammates becoming Out or Doubtful after open
        for pid_t, st_post in m_post.items():
            if pid_t == eid:
                continue
            st_pre = m_pre.get(pid_t, "Unlisted")
            if st_post in ("Out", "Doubtful") and st_pre not in ("Out", "Doubtful"):
                nm_series = post_latest.loc[post_latest["espn_id"] == pid_t, "player"]
                nm = str(nm_series.iloc[0]) if len(nm_series) else str(pid_t)
                changes.append(f"tm({nm}):{st_pre}->{st_post}")

        if changes:
            flags[i] = True
            details[i] = "; ".join(changes[:5])

    return pd.DataFrame({"post_open_inj_flag": flags, "post_open_inj_detail": details}, index=panel_df.index)


# ---------------------------------------------------------------------------
# Kalshi KXNBAREB mapping, NegBin repricing, and bid/ask lookup (read-only)
# ---------------------------------------------------------------------------
def reprice_rebounds_nbinom(
    open_line: float,
    p_open_over: float,
    target_strike: float,
    phi_table: dict,
) -> float:
    """Reprice P(rebounds > open_line) onto target_strike via NegBin inversion using phi(open_line)."""
    if abs(float(target_strike) - float(open_line)) < 1e-6:
        return float(np.clip(p_open_over, *CLIP))

    p_tgt = float(np.clip(p_open_over, 1e-4, 1.0 - 1e-4))
    phi_line = max(float(Dd.phi_from_table(max(float(open_line), 1.0), phi_table)), 1.05)

    def _p_at(line_val: float, mu: float) -> float:
        return float(Dd.p_over(line_val, mu, phi_line * mu, family="nbinom"))

    lo, hi = 0.05, max(40.0, float(open_line) * 4.0 + 10.0)
    f_lo = _p_at(open_line, lo) - p_tgt
    f_hi = _p_at(open_line, hi) - p_tgt
    if f_lo >= 0.0:
        mu_hat = lo
    elif f_hi <= 0.0:
        mu_hat = hi
    else:
        mu_hat = float(brentq(lambda m: _p_at(open_line, m) - p_tgt, lo, hi, xtol=1e-5))

    return float(np.clip(_p_at(target_strike, mu_hat), *CLIP))


def _kalshi_event_ticker(game_date: str, away: str, home: str) -> str:
    dt = pd.Timestamp(str(game_date)[:10])
    mon = dt.strftime("%b").upper()
    yy = dt.strftime("%y")
    dd = dt.strftime("%d")
    a = canon_nba_team(away) or str(away).upper()
    h = canon_nba_team(home) or str(home).upper()
    return f"{KALSHI_SERIES}-{yy}{mon}{dd}{a}{h}"


def _parse_dollars(val: Any) -> float:
    if val is None or (isinstance(val, float) and not math.isfinite(val)):
        return float("nan")
    try:
        v = float(val)
        return v if 0.0 < v < 1.0 else float("nan")
    except (TypeError, ValueError):
        return float("nan")


def _parse_cents_or_dollars(mk: dict, key_dollars: str, key_cents: str) -> float:
    v = _parse_dollars(mk.get(key_dollars))
    if math.isfinite(v):
        return v
    raw_c = mk.get(key_cents)
    if raw_c is None:
        return float("nan")
    try:
        c = float(raw_c)
        return c / 100.0 if 0.0 < c < 100.0 else float("nan")
    except (TypeError, ValueError):
        return float("nan")


def _load_forward_capture_quotes(
    forward_capture_dir: Path,
    tickers: set[str],
) -> dict[str, list[tuple[int, float, float, str]]]:
    """Read any forward capture snapshots under kalshi-singles-study for `tickers`."""
    out: dict[str, list[tuple[int, float, float, str]]] = {}
    root = Path(forward_capture_dir)
    if not tickers or not root.exists():
        return out

    def _add_row(tk: Any, ts_val: Any, yb: Any, ya: Any, src: str) -> None:
        tk_s = str(tk or "")
        if tk_s not in tickers:
            return
        ts = pd.to_datetime(ts_val, utc=True, errors="coerce")
        if pd.isna(ts):
            return
        yb_f = _parse_dollars(yb) if yb is not None and float(yb) <= 1.0 else (float(yb) / 100.0 if yb else float("nan"))
        ya_f = _parse_dollars(ya) if ya is not None and float(ya) <= 1.0 else (float(ya) / 100.0 if ya else float("nan"))
        if math.isfinite(yb_f) and math.isfinite(ya_f) and 0.0 < yb_f <= ya_f < 1.0:
            out.setdefault(tk_s, []).append((int(ts.timestamp()), yb_f, ya_f, src))

    for p in sorted(root.rglob("*.parquet")):
        try:
            df_q = pd.read_parquet(p)
        except Exception:
            continue
        t_col = next((c for c in ("ticker", "market_ticker") if c in df_q.columns), None)
        ts_col = next((c for c in ("ts_utc", "captured_at", "timestamp", "ts") if c in df_q.columns), None)
        if not t_col or not ts_col:
            continue
        sub = df_q[df_q[t_col].astype(str).isin(tickers)]
        if len(sub) == 0:
            continue
        yb_col = next((c for c in ("yes_bid_dollars", "yes_bid") if c in sub.columns), None)
        ya_col = next((c for c in ("yes_ask_dollars", "yes_ask") if c in sub.columns), None)
        if not yb_col or not ya_col:
            continue
        for r in sub.itertuples(index=False):
            _add_row(getattr(r, t_col), getattr(r, ts_col), getattr(r, yb_col), getattr(r, ya_col), p.name)

    for p in list(root.rglob("*.jsonl")) + list(root.rglob("*.json")):
        try:
            text = p.read_text(encoding="utf-8").strip()
            if not text:
                continue
            if p.suffix == ".jsonl":
                objs = [json.loads(line) for line in text.splitlines() if line.strip()]
            else:
                parsed = json.loads(text)
                objs = parsed if isinstance(parsed, list) else parsed.get("snapshots", parsed.get("markets", [parsed]))
        except Exception:
            continue
        for obj in objs:
            if not isinstance(obj, dict):
                continue
            tk = obj.get("ticker") or obj.get("market_ticker")
            ts_v = obj.get("ts_utc") or obj.get("captured_at") or obj.get("timestamp") or obj.get("ts")
            yb = obj.get("yes_bid_dollars") if obj.get("yes_bid_dollars") is not None else obj.get("yes_bid")
            ya = obj.get("yes_ask_dollars") if obj.get("yes_ask_dollars") is not None else obj.get("yes_ask")
            _add_row(tk, ts_v, yb, ya, p.name)

    for tk_s in out:
        out[tk_s].sort(key=lambda tup: tup[0])
    return out


class KalshiPublicClient:
    """Read-only Kalshi public market-data client (never authenticated, never places orders)."""

    def __init__(self, base_url: str = KALSHI_PUBLIC_BASE, user_agent: str = KALSHI_USER_AGENT):
        self.base_url = base_url.rstrip("/")
        self.sess = requests.Session()
        self.sess.headers["User-Agent"] = user_agent

    def get_event_markets(self, event_ticker: str) -> list[dict]:
        markets: list[dict] = []
        cursor = None
        for _ in range(20):
            params: dict[str, Any] = {"event_ticker": event_ticker, "limit": 200}
            if cursor:
                params["cursor"] = cursor
            r = self.sess.get(f"{self.base_url}/markets", params=params, timeout=15)
            if r.status_code == 404:
                return []
            r.raise_for_status()
            payload = r.json()
            markets.extend(payload.get("markets", []))
            cursor = payload.get("cursor")
            if not cursor:
                break
        return markets

    def get_candlesticks(self, ticker: str, start_ts: int, end_ts: int, period_interval: int = 1) -> list[dict]:
        r = self.sess.get(
            f"{self.base_url}/series/{KALSHI_SERIES}/markets/{ticker}/candlesticks",
            params={"start_ts": int(start_ts), "end_ts": int(end_ts), "period_interval": int(period_interval)},
            timeout=15,
        )
        if r.status_code == 404:
            return []
        r.raise_for_status()
        return r.json().get("candlesticks", [])


def _match_player_markets(player_name: str, event_markets: list[dict]) -> list[dict]:
    """Deterministically match a fire's player to KXNBAREB markets for the same event."""
    p_norm = norm_name(player_name)
    codes = kalshi_player_codes(p_norm, display=player_name)
    matched: list[dict] = []
    for mk in event_markets:
        tk = str(mk.get("ticker") or "")
        parsed = parse_prop_ticker(tk)
        if not dataclasses.is_dataclass(parsed):
            continue
        title = str(mk.get("title") or "")
        title_player = title.split(":", 1)[0].strip() if ":" in title else ""
        t_norm = norm_name(title_player)
        if (t_norm and t_norm == p_norm) or (parsed.player_code in codes):
            matched.append(mk)
    return matched


def _lookup_kalshi_quote_at_fire(
    mk: dict,
    open_upd_utc: pd.Timestamp,
    fwd_quotes: dict[str, list[tuple[int, float, float, str]]],
    client: KalshiPublicClient | None,
) -> dict:
    """Look up Kalshi yes_bid / yes_ask at fire time (`open_upd_utc`), never fabricating quotes."""
    tk = str(mk.get("ticker") or "")
    open_time_s = mk.get("open_time")
    close_time_s = mk.get("close_time")
    open_ts = int(open_upd_utc.timestamp())

    # Tier 1: Study's forward capture (strictly at/before fire time, or within +-10m if captured right after)
    q_list = fwd_quotes.get(tk, [])
    if q_list:
        pre = [q for q in q_list if q[0] <= open_ts]
        chosen = pre[-1] if pre else min(q_list, key=lambda q: abs(q[0] - open_ts))
        if abs(chosen[0] - open_ts) <= 3600:
            return {
                "quote_source": f"forward_capture:{chosen[3]}",
                "quote_ts": datetime.fromtimestamp(chosen[0], tz=timezone.utc).isoformat(),
                "yes_bid": chosen[1],
                "yes_ask": chosen[2],
            }

    mkt_open_dt = pd.to_datetime(open_time_s, utc=True, errors="coerce")
    if pd.notna(mkt_open_dt) and open_upd_utc < mkt_open_dt:
        return {
            "quote_source": "not_open_at_fire_time",
            "quote_ts": None,
            "yes_bid": float("nan"),
            "yes_ask": float("nan"),
        }

    # Tier 2: Kalshi public candlesticks up to fire time (if market was already open)
    if client is not None and pd.notna(mkt_open_dt):
        ts_start = int(mkt_open_dt.timestamp())
        ts_end = min(open_ts + 60, int(pd.to_datetime(close_time_s, utc=True).timestamp())) if close_time_s else open_ts + 60
        for interval in (1, 60):
            try:
                candles = client.get_candlesticks(tk, start_ts=max(ts_start, open_ts - 6 * 3600), end_ts=ts_end, period_interval=interval)
            except Exception:
                candles = []
            best_c = None
            for c in candles:
                end_p = int(c.get("end_period_ts") or 0)
                if end_p <= open_ts:
                    yb = _parse_dollars((c.get("yes_bid") or {}).get("close_dollars"))
                    ya = _parse_dollars((c.get("yes_ask") or {}).get("close_dollars"))
                    if math.isfinite(yb) and math.isfinite(ya) and yb <= ya:
                        best_c = (end_p, yb, ya)
            if best_c is not None:
                return {
                    "quote_source": f"candlestick_{interval}m_at_open",
                    "quote_ts": datetime.fromtimestamp(best_c[0], tz=timezone.utc).isoformat(),
                    "yes_bid": best_c[1],
                    "yes_ask": best_c[2],
                }

    return {
        "quote_source": "no_quote_at_fire_time",
        "quote_ts": None,
        "yes_bid": float("nan"),
        "yes_ask": float("nan"),
    }


def map_fires_to_kalshi(
    fires_df: pd.DataFrame,
    phi_table: dict,
    forward_capture_dir: Path = DEFAULT_FORWARD_CAPTURE_DIR,
    client: KalshiPublicClient | None = None,
    use_api: bool = True,
) -> pd.DataFrame:
    """Attach read-only Kalshi KXNBAREB nearest-strike mapping, quote at fire, repricing, and settlement."""
    if len(fires_df) == 0:
        return fires_df

    out = fires_df.copy()
    for col_s in (
        "kalshi_unmapped_reason", "kalshi_ticker", "kalshi_open_time",
        "kalshi_quote_source", "kalshi_quote_ts", "kalshi_side",
        "kalshi_result", "kalshi_grade_status",
    ):
        out[col_s] = pd.Series([""] * len(out), index=out.index, dtype="object")
    for col_b in ("kalshi_mapped", "kalshi_won"):
        out[col_b] = pd.Series([pd.NA] * len(out), index=out.index, dtype="object")
    if client is None and use_api:
        client = KalshiPublicClient()

    # Fetch all events needed for fires on this slate
    event_cache: dict[str, list[dict]] = {}
    if client is not None:
        unique_events = sorted({
            _kalshi_event_ticker(str(r.g_date), str(r.away), str(r.home))
            for r in out.itertuples(index=False)
        })
        for ev_tk in unique_events:
            try:
                event_cache[ev_tk] = client.get_event_markets(ev_tk)
            except Exception:
                event_cache[ev_tk] = []

    matched_markets: list[dict | None] = []
    candidate_tickers: set[str] = set()
    for r in out.itertuples(index=False):
        ev_tk = _kalshi_event_ticker(str(r.g_date), str(r.away), str(r.home))
        ev_mks = event_cache.get(ev_tk, [])
        if not ev_mks:
            matched_markets.append(None)
            continue
        p_mks = _match_player_markets(str(r.player), ev_mks)
        if not p_mks:
            matched_markets.append(None)
            continue
        # Select threshold closest to sportsbook open_line
        open_ln = float(r.open_line)
        chosen = min(
            p_mks,
            key=lambda m: (abs(float(m.get("floor_strike") or 999.0) - open_ln), float(m.get("floor_strike") or 999.0)),
        )
        matched_markets.append(chosen)
        if chosen.get("ticker"):
            candidate_tickers.add(str(chosen["ticker"]))

    fwd_quotes = _load_forward_capture_quotes(forward_capture_dir, candidate_tickers)

    for idx, (r, mk) in enumerate(zip(out.itertuples(index=False), matched_markets)):
        row_i = out.index[idx]
        ev_tk = _kalshi_event_ticker(str(r.g_date), str(r.away), str(r.home))
        if mk is None:
            out.loc[row_i, "kalshi_mapped"] = False
            out.loc[row_i, "kalshi_unmapped_reason"] = (
                "no_kalshi_event" if not event_cache.get(ev_tk) else "no_kalshi_player_market"
            )
            out.loc[row_i, "kalshi_grade_status"] = "unmapped"
            continue

        tk = str(mk.get("ticker") or "")
        parsed = parse_prop_ticker(tk)
        strike = float(mk.get("floor_strike"))
        n_int = int(parsed.n) if dataclasses.is_dataclass(parsed) else int(round(strike + 0.5))
        open_dt = pd.to_datetime(r.open_upd_utc, utc=True)

        q_info = _lookup_kalshi_quote_at_fire(mk, open_dt, fwd_quotes, client)
        yb = float(q_info["yes_bid"])
        ya = float(q_info["yes_ask"])
        no_ask = (1.0 - yb) if math.isfinite(yb) else float("nan")

        p_rep_over = reprice_rebounds_nbinom(float(r.open_line), float(r.p_glm), strike, phi_table)
        p_close_rep_over = reprice_rebounds_nbinom(float(r.open_line), float(r.p_close_target), strike, phi_table)
        side = str(r.side)
        k_side = "yes" if side == "over" else "no"
        ask_side = ya if k_side == "yes" else no_ask
        p_rep_side = p_rep_over if k_side == "yes" else (1.0 - p_rep_over)
        p_close_rep_side = p_close_rep_over if k_side == "yes" else (1.0 - p_close_rep_over)

        res_str = str(mk.get("result") or "").strip().lower()
        settle_val = _parse_dollars(mk.get("settlement_value_dollars"))
        has_quote = math.isfinite(ask_side) and 0.0 < ask_side < 1.0

        out.loc[row_i, "kalshi_mapped"] = True
        out.loc[row_i, "kalshi_unmapped_reason"] = ""
        out.loc[row_i, "kalshi_ticker"] = tk
        out.loc[row_i, "kalshi_n"] = n_int
        out.loc[row_i, "kalshi_strike"] = strike
        out.loc[row_i, "kalshi_strike_diff"] = round(strike - float(r.open_line), 3)
        out.loc[row_i, "kalshi_open_time"] = mk.get("open_time")
        out.loc[row_i, "kalshi_quote_source"] = q_info["quote_source"]
        out.loc[row_i, "kalshi_quote_ts"] = q_info["quote_ts"]
        out.loc[row_i, "kalshi_yes_bid"] = round(yb, 4) if math.isfinite(yb) else np.nan
        out.loc[row_i, "kalshi_yes_ask"] = round(ya, 4) if math.isfinite(ya) else np.nan
        out.loc[row_i, "kalshi_no_ask"] = round(no_ask, 4) if math.isfinite(no_ask) else np.nan
        out.loc[row_i, "kalshi_side"] = k_side
        out.loc[row_i, "kalshi_ask_side"] = round(ask_side, 4) if has_quote else np.nan
        out.loc[row_i, "kalshi_p_repriced"] = round(p_rep_over, 6)
        out.loc[row_i, "kalshi_p_repriced_side"] = round(p_rep_side, 6)
        out.loc[row_i, "kalshi_p_close_repriced_side"] = round(p_close_rep_side, 6)
        out.loc[row_i, "kalshi_result"] = res_str
        out.loc[row_i, "kalshi_settlement_value"] = settle_val if math.isfinite(settle_val) else np.nan

        if has_quote:
            fee_1 = taker_fee(ask_side, 1.0, multiplier=KALSHI_FEE_MULTIPLIER)
            edge_gross = (p_rep_side - ask_side) * 100.0
            edge_net = (p_rep_side - ask_side - fee_1) * 100.0
            prob_clv_k = (p_close_rep_side - ask_side) * 100.0
            ev_gross = ((p_close_rep_side / ask_side) - 1.0) * 100.0
            ev_net = ((p_close_rep_side / (ask_side + fee_1)) - 1.0) * 100.0
            out.loc[row_i, "kalshi_edge_vs_ask_pp"] = round(edge_gross, 3)
            out.loc[row_i, "kalshi_taker_fee"] = round(fee_1, 4)
            out.loc[row_i, "kalshi_net_edge_vs_ask_pp"] = round(edge_net, 3)
            out.loc[row_i, "kalshi_prob_clv_pp"] = round(prob_clv_k, 3)
            out.loc[row_i, "kalshi_ev_at_close_pct"] = round(ev_gross, 3)
            out.loc[row_i, "kalshi_ev_net_pct"] = round(ev_net, 3)
        else:
            fee_1 = float("nan")

        # Settlement / ROI when contract is resolved and not voided
        sb_status = str(out.loc[row_i, "grade_status"])
        if sb_status == "void_injury_veto":
            out.loc[row_i, "kalshi_grade_status"] = "void_injury_veto"
        elif bool(out.loc[row_i, "is_dnp"]):
            out.loc[row_i, "kalshi_grade_status"] = "void_dnp"
        elif res_str in ("yes", "no"):
            won_k = (res_str == k_side)
            out.loc[row_i, "kalshi_won"] = bool(won_k)
            if has_quote:
                payoff = 1.0 if won_k else 0.0
                roi_g = ((payoff - ask_side) / ask_side) * 100.0
                roi_n = ((payoff - ask_side - fee_1) / (ask_side + fee_1)) * 100.0
                out.loc[row_i, "kalshi_roi_gross_pct"] = round(roi_g, 3)
                out.loc[row_i, "kalshi_roi_net_pct"] = round(roi_n, 3)
                out.loc[row_i, "kalshi_grade_status"] = "graded"
            else:
                out.loc[row_i, "kalshi_grade_status"] = f"settled_{q_info['quote_source']}"
        else:
            out.loc[row_i, "kalshi_grade_status"] = "pending_settlement"

    return out


# ---------------------------------------------------------------------------
# Vetoes, daily scoring, and cumulative RUL-20261128 forward-shadow grading
# ---------------------------------------------------------------------------
def load_veto_map(shadow_dir: Path) -> dict[str, str]:
    """Load persisted manual injury-veto overrides keyed by fire_id."""
    vpath = Path(shadow_dir) / "vetoes.csv"
    if not vpath.exists():
        return {}
    df = pd.read_csv(vpath)
    if len(df) == 0 or "fire_id" not in df.columns:
        return {}
    return {
        str(r.fire_id): str(getattr(r, "reason", "manual_unparsed_injury_veto") or "manual_unparsed_injury_veto")
        for r in df.itertuples(index=False)
    }


def record_veto(shadow_dir: Path, fire_id: str, reason: str) -> Path:
    """Append/update a fire_id veto in vetoes.csv (marks void_injury_veto, never deletes from log)."""
    vpath = Path(shadow_dir) / "vetoes.csv"
    vpath.parent.mkdir(parents=True, exist_ok=True)
    cur = load_veto_map(shadow_dir)
    cur[str(fire_id)] = str(reason)
    df = pd.DataFrame([{"fire_id": k, "reason": v} for k, v in sorted(cur.items())])
    df.to_csv(vpath, index=False)
    return vpath


def _apply_vetoes_to_fires(fires_df: pd.DataFrame, veto_map: dict[str, str]) -> pd.DataFrame:
    if len(fires_df) == 0 or not veto_map:
        return fires_df
    out = fires_df.copy()
    for idx, r in enumerate(out.itertuples(index=False)):
        fid = str(r.fire_id)
        if fid in veto_map:
            row_i = out.index[idx]
            out.loc[row_i, "injury_veto"] = True
            out.loc[row_i, "injury_veto_reason"] = veto_map[fid]
            out.loc[row_i, "grade_status"] = "void_injury_veto"
            if bool(out.loc[row_i, "kalshi_mapped"]):
                out.loc[row_i, "kalshi_grade_status"] = "void_injury_veto"
    return out


def score_shadow_day(
    target_date: str,
    model_art: dict,
    shadow_dir: Path = DEFAULT_SHADOW_DIR,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    out_dir: Path = BUILD1_OUT_DIR,
    forward_capture_dir: Path = DEFAULT_FORWARD_CAPTURE_DIR,
    is_smoke: bool = False,
    refresh_assets: bool = True,
    use_kalshi_api: bool = True,
) -> dict:
    """Ingest one day's BettingPros file, score with frozen STACK+E, map Kalshi, and return day artifacts."""
    day = str(target_date)[:10]
    run_root = Path(shadow_dir) / ("smoke" if is_smoke else "")
    shadow_cache = Path(shadow_dir) / "_cache"
    inj_store = shadow_cache / "injuries"
    state_dir = Path(shadow_dir) / "_state"
    state_dir.mkdir(parents=True, exist_ok=True)

    dedup = pd.read_csv(out_dir / "parent_book_dedup.csv")
    book_name_map = dedup.set_index("book_id")["book"].to_dict()

    xw_state = state_dir / "crosswalk_nba.csv"
    gm_state = state_dir / "game_matches_nba.csv"
    existing_xw = pd.read_csv(xw_state if xw_state.exists() else (out_dir / "crosswalk_nba.csv"))
    existing_gm = pd.read_csv(gm_state if gm_state.exists() else (out_dir / "game_matches_nba.csv"))

    raw_day = load_daily_bp_rebounds(day, shadow_cache_dir=shadow_cache, refresh=refresh_assets)
    if len(raw_day) == 0:
        return {
            "date": day,
            "is_smoke": bool(is_smoke),
            "empty_slate": True,
            "n_raw_rows": 0,
            "n_panel_rows": 0,
            "n_eval_rows": 0,
            "fires_df": pd.DataFrame(columns=PER_FIRE_COLUMNS),
            "eval_panel_df": pd.DataFrame(),
            "asof_audit": None,
            "run_root": str(run_root),
        }

    assets = load_fresh_nba_outside_assets(cache_dir=cache_dir, refresh_current_season=refresh_assets)
    nba_xw, nba_gm = extend_nba_crosswalk(raw_day, assets, existing_xw=existing_xw, existing_gm=existing_gm)
    nba_xw.to_csv(xw_state, index=False)
    nba_gm.to_csv(gm_state, index=False)

    panel, panel_counts = build_generic_open_close_panels(raw_day, dedup, market_kind="ou", is_prop=True)
    if len(panel) == 0:
        return {
            "date": day,
            "is_smoke": bool(is_smoke),
            "empty_slate": True,
            "n_raw_rows": int(len(raw_day)),
            "n_panel_rows": 0,
            "n_eval_rows": 0,
            "fires_df": pd.DataFrame(columns=PER_FIRE_COLUMNS),
            "eval_panel_df": pd.DataFrame(),
            "asof_audit": None,
            "run_root": str(run_root),
        }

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
        return {
            "date": day,
            "is_smoke": bool(is_smoke),
            "empty_slate": True,
            "n_raw_rows": int(len(raw_day)),
            "n_panel_rows": 0,
            "n_eval_rows": 0,
            "fires_df": pd.DataFrame(columns=PER_FIRE_COLUMNS),
            "eval_panel_df": pd.DataFrame(),
            "asof_audit": None,
            "run_root": str(run_root),
        }

    panel["game_id"] = panel["game_id"].astype(int)
    panel["native_id"] = panel["native_id"].astype(int)
    panel["date"] = panel["date"].astype(str).str[:10]
    panel["g_date"] = panel["g_date"].astype(str).str[:10]
    panel["row_id"] = [f"{SERIES_ID}:{e}:{p}" for e, p in zip(panel["event_id"], panel["bp_player_id"])]

    # Change A: W=15m open consensus features strictly <= open_upd_utc
    w_min = int(STACK_E_CONFIG["consensus_window_min"])
    oc = build_open_consensus_features(raw_day, panel, dedup, window_min=w_min)
    for col in oc.columns:
        panel[col] = oc[col].to_numpy()
    del raw_day
    gc.collect()

    pb = assets["player_boxscores"]
    pb_real = pb[pb["season_type"].isin([2, 3, 5]) & pb["athlete_id"].notna() & pb["game_id"].notna()].copy()
    pb_real["athlete_id"] = pb_real["athlete_id"].astype(int)
    pb_real["game_id"] = pb_real["game_id"].astype(int)
    pb_real["_target_stat"] = compute_nba_boxscore_stat(pb_real, SERIES_ID)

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

    # Strictly open-as-of PIT features + fresh daily official injuries
    sync_day_official_injuries(day, inj_store_dir=inj_store, refresh=refresh_assets)
    feat = build_nba_pit_features(panel, pb_real, "_target_stat", inj_store)
    panel = pd.concat([panel, feat], axis=1)

    asof_audit = assert_open_asof_discipline(panel, label=f"rebounds_shadow:{day}")

    post_inj = compute_post_open_pretip_injury_changes(panel, pb_real, inj_store, day)
    panel["post_open_inj_flag"] = post_inj["post_open_inj_flag"].to_numpy(dtype=bool)
    panel["post_open_inj_detail"] = post_inj["post_open_inj_detail"].to_numpy()

    # Score ALL rows with frozen STACK+E artifact
    p_glm, p_cal = predict_with_frozen_model(panel, model_art)
    panel["p_glm"] = p_glm
    panel["p_calib"] = p_cal
    panel["p_open_ctrl"] = np.clip(panel["p_open"].to_numpy(dtype=float), *CLIP)
    panel["p_close_target"] = attach_close_target(
        panel, float(model_art["line_shift_beta"]), min_n_close_at_open=int(STACK_E_CONFIG["min_n_close_at_open"])
    ).to_numpy(dtype=float)

    fire_mask, bet_over = apply_side_aware_rule(
        panel,
        "p_glm",
        over_thr=float(STACK_E_CONFIG["over_thr"]),
        under_thr=float(STACK_E_CONFIG["under_thr"]),
        max_edge=float(STACK_E_CONFIG["max_edge"]),
        excluded_books=STACK_E_CONFIG["excluded_books"],
    )
    panel["fired_stack_e"] = fire_mask
    panel["bet_over"] = bet_over

    # Build per-fire log for every fired row (graded, dnp, push, or ungraded_depth)
    veto_map = load_veto_map(run_root)
    fire_indices = np.flatnonzero(fire_mask)
    fire_rows: list[dict] = []
    for pos in fire_indices:
        row = panel.iloc[pos]
        is_o = bool(bet_over[pos])
        side = "over" if is_o else "under"
        taken_odds = float(row["open_over_odds"] if is_o else row["open_under_odds"])
        taken_dec = float(row["dec_open_over"] if is_o else row["dec_open_under"])
        taken_imp = float(row["imp_open_over"] if is_o else row["imp_open_under"])
        p_hat = float(row["p_glm"])
        pred_close_side = p_hat if is_o else (1.0 - p_hat)
        edge_pp = (pred_close_side - taken_imp) * 100.0
        p_cl = float(row["p_close_target"])
        close_prob_side = p_cl if is_o else (1.0 - p_cl)
        prob_clv_pp = (close_prob_side - taken_imp) * 100.0
        ev_pct = (taken_dec * close_prob_side - 1.0) * 100.0

        med_cl = float(row["med_close_over_at_open"] if is_o else row["med_close_under_at_open"])
        price_clv = (
            clv_pct_from_prices(taken_odds, med_cl)
            if (np.isfinite(med_cl) and abs(med_cl) >= 100.0 and abs(taken_odds) >= 100.0)
            else np.nan
        )

        is_dnp = bool(row["is_dnp"])
        is_push = bool(row["is_push"])
        passes_depth = bool(row["passes_eval_depth"])
        fid = f"{day}:{int(row['event_id'])}:{int(row['bp_player_id'])}:{side}"
        vetoed = fid in veto_map

        if vetoed:
            g_status = "void_injury_veto"
            won_val = np.nan
            roi_val = np.nan
        elif is_dnp:
            g_status = "void_dnp"
            won_val = np.nan
            roi_val = np.nan
        elif is_push:
            g_status = "push"
            won_val = np.nan
            roi_val = 0.0
        elif not passes_depth:
            g_status = "ungraded_depth"
            won_val = np.nan
            roi_val = np.nan
        else:
            y_val = float(row["y_open"])
            won_b = (y_val == 1.0) if is_o else (y_val == 0.0)
            won_val = bool(won_b)
            roi_val = ((taken_dec - 1.0) if won_b else -1.0) * 100.0
            g_status = "graded"

        # Kelly sizing annotation (ev.sizing): blend of the open market fair (p_open) and the model
        # (p_glm) under the repo blend doctrine, sized at the fire's taken open price. Annotation
        # only -- the STACK+E fire set above is unchanged; a fire whose taken price does not beat
        # the blend simply sizes to $0 and settles at $0 P&L.
        sizing = size_side(
            float(row["p_glm"]),
            float(row["p_open"]),
            side,
            taken_odds,
            sport="nba",
            stat="rebounds",
        )
        stake_usd = float(sizing["kelly_stake_usd"])
        if g_status == "graded":
            pnl_val = pnl_usd(stake_usd, taken_dec, bool(won_val))
        elif g_status == "push":
            pnl_val = pnl_usd(stake_usd, taken_dec, True, is_push=True)
        else:
            pnl_val = None

        fire_rows.append(
            {
                "fire_id": fid,
                "date": day,
                "g_date": str(row["g_date"]),
                "is_smoke": bool(is_smoke),
                "event_id": int(row["event_id"]),
                "game_id": int(row["game_id"]),
                "away": str(row["away"]),
                "home": str(row["home"]),
                "scheduled_utc": row["sched_utc"].isoformat() if pd.notna(row["sched_utc"]) else None,
                "bp_player_id": int(row["bp_player_id"]),
                "native_id": int(row["native_id"]),
                "player": str(row.get("player") or row["bp_player_id"]),
                "open_book_id": int(row["open_book_id"]),
                "open_parent_book_id": int(row["open_parent_book_id"]),
                "open_book_name": str(book_name_map.get(int(row["open_book_id"]), row["open_parent_book_name"])),
                "open_source_kind": str(row["open_source_kind"]),
                "open_upd_utc": row["open_upd_utc"].isoformat(),
                "open_line": float(row["open_line"]),
                "side": side,
                "open_over_odds": float(row["open_over_odds"]),
                "open_under_odds": float(row["open_under_odds"]),
                "taken_odds": taken_odds,
                "taken_dec": round(taken_dec, 6),
                "taken_prob": round(taken_imp, 6),
                "p_open": round(float(row["p_open"]), 6),
                "p_calib": round(float(row["p_calib"]), 6),
                "p_glm": round(p_hat, 6),
                "pred_close_side": round(pred_close_side, 6),
                "edge_pp": round(edge_pp, 3),
                "close_modal_line": float(row["close_modal_line"]),
                "n_close_parent_books": int(row["n_close_parent_books"]),
                "n_close_at_open": int(row["n_close_at_open"]),
                "is_same_line": bool(row["is_same_line"]),
                "p_close_modal": round(float(row["p_close_modal"]), 6),
                "p_close_at_open": round(float(row["p_close_at_open"]), 6) if pd.notna(row["p_close_at_open"]) else np.nan,
                "p_close_target": round(p_cl, 6),
                "close_prob_side": round(close_prob_side, 6),
                "med_close_over_at_open": float(row["med_close_over_at_open"]) if pd.notna(row["med_close_over_at_open"]) else np.nan,
                "med_close_under_at_open": float(row["med_close_under_at_open"]) if pd.notna(row["med_close_under_at_open"]) else np.nan,
                "actual_rebounds": float(row["actual"]) if pd.notna(row["actual"]) else np.nan,
                "is_dnp": is_dnp,
                "is_push": is_push,
                "passes_eval_depth": passes_depth,
                "y_open": float(row["y_open"]) if pd.notna(row["y_open"]) else np.nan,
                "won": won_val,
                "prob_clv_pp": round(prob_clv_pp, 3),
                "ev_at_close_pct": round(ev_pct, 3),
                "price_clv_vs_med_pct": round(float(price_clv), 3) if np.isfinite(price_clv) else np.nan,
                "roi_pct": round(float(roi_val), 3) if pd.notna(roi_val) else np.nan,
                "fair_probability": round(float(sizing["fair_probability"]), 6) if sizing["fair_probability"] is not None else np.nan,
                "best_price": int(taken_odds),
                "blended_probability": round(float(sizing["blended_probability"]), 6) if sizing["blended_probability"] is not None else np.nan,
                "kelly_stake_usd": stake_usd,
                "kelly_pnl_usd": float(pnl_val) if pnl_val is not None else np.nan,
                "inj_covered": bool(float(row["inj_covered"]) == 1.0),
                "inj_report_id": row["inj_report_id"],
                "inj_asof_utc": row["inj_asof_utc"].isoformat() if pd.notna(row["inj_asof_utc"]) else None,
                "own_inj_listed": bool(float(row["own_inj_listed"]) == 1.0),
                "own_inj_q_or_worse": bool(float(row["own_inj_q_or_worse"]) == 1.0),
                "post_open_inj_flag": bool(row["post_open_inj_flag"]),
                "post_open_inj_detail": str(row["post_open_inj_detail"]),
                "injury_veto": vetoed,
                "injury_veto_reason": veto_map.get(fid, ""),
                "grade_status": g_status,
            }
        )

    fires_df = pd.DataFrame(fire_rows)
    for c in PER_FIRE_COLUMNS:
        if c not in fires_df.columns:
            fires_df[c] = np.nan
    fires_df = fires_df[PER_FIRE_COLUMNS]
    if len(fires_df):
        fires_df = map_fires_to_kalshi(
            fires_df,
            phi_table=model_art["phi_table"],
            forward_capture_dir=forward_capture_dir,
            use_api=use_kalshi_api,
        )

    # Standard eval panel for RUL-20261128 7-layer grid (non-DNP, non-push, passes_eval_depth)
    eval_panel = panel[(~panel["is_dnp"]) & (~panel["is_push"]) & panel["y_open"].notna() & panel["passes_eval_depth"]].copy()
    if len(eval_panel):
        eval_panel["is_smoke"] = bool(is_smoke)
        eval_panel["injury_veto"] = [
            f"{day}:{int(r.event_id)}:{int(r.bp_player_id)}:{'over' if r.bet_over else 'under'}" in veto_map
            for r in eval_panel.itertuples(index=False)
        ]

    return {
        "date": day,
        "is_smoke": bool(is_smoke),
        "empty_slate": False,
        "n_raw_rows": int(panel_counts.get("raw_rows", 0)),
        "n_panel_rows": int(len(panel)),
        "n_eval_rows": int(len(eval_panel)),
        "fires_df": fires_df,
        "eval_panel_df": eval_panel,
        "asof_audit": asof_audit,
        "run_root": str(run_root),
    }


def compute_forward_shadow_gate_grid(
    eval_panel_all: pd.DataFrame,
    fires_all: pd.DataFrame,
) -> dict:
    """Evaluate cumulative Stage 2 shadow against RUL-20261128 forward-shadow 7-layer bars."""
    if len(eval_panel_all) == 0:
        return {
            "status": "NO_EVAL_ROWS",
            "n_eval_rows": 0,
            "G_eval_days": 0,
            "overall_forward_shadow_pass": False,
        }

    # Exclude explicitly voided injury-veto fires from fired eval
    vetoed_ids = set(
        fires_all.loc[fires_all["injury_veto"].fillna(False).astype(bool), "fire_id"].astype(str)
    ) if len(fires_all) else set()

    df = eval_panel_all.copy()
    fids = [
        f"{str(r.date)[:10]}:{int(r.event_id)}:{int(r.bp_player_id)}:{'over' if r.bet_over else 'under'}"
        for r in df.itertuples(index=False)
    ]
    df["_fire_id"] = fids
    df["injury_veto"] = df["_fire_id"].isin(vetoed_ids)

    # Standard Fold-export columns for A1/A2/A4/A5 helpers
    export = build_fold2_export_frame(df, max_edge=float(STACK_E_CONFIG["max_edge"]))
    fire_mask, bet_over = apply_side_aware_rule(
        df,
        "p_glm",
        over_thr=float(STACK_E_CONFIG["over_thr"]),
        under_thr=float(STACK_E_CONFIG["under_thr"]),
        max_edge=float(STACK_E_CONFIG["max_edge"]),
        excluded_books=STACK_E_CONFIG["excluded_books"],
    )
    active_fire_mask = fire_mask & (~df["injury_veto"].to_numpy(dtype=bool))

    export["fired_glm_1pp"] = active_fire_mask
    export["side"] = np.where(bet_over, "over", "under")
    export["taken_odds"] = np.where(bet_over, df["open_over_odds"].to_numpy(float), df["open_under_odds"].to_numpy(float))
    export["taken_dec"] = np.where(bet_over, df["dec_open_over"].to_numpy(float), df["dec_open_under"].to_numpy(float))
    export["taken_prob"] = np.where(bet_over, df["imp_open_over"].to_numpy(float), df["imp_open_under"].to_numpy(float))
    export["outcome_taken"] = np.where(
        bet_over,
        df["y_open"].to_numpy(float) == 1.0,
        df["y_open"].to_numpy(float) == 0.0,
    ).astype(float)

    a1 = audit_a1_intraday_leakage(export)
    a2 = audit_a2_calib_control(export, max_edge=float(STACK_E_CONFIG["max_edge"]))
    a4 = audit_a4_points_slope(export)
    a5 = audit_a5_rebounds_ece(export)

    y_close = export["p_close_target"].to_numpy(dtype=float)
    p_op = export["p_open_ctrl"].to_numpy(dtype=float)
    p_cal = export["p_calib"].to_numpy(dtype=float)
    p_glm = export["p_glm"].to_numpy(dtype=float)
    dates = export["date"].to_numpy()

    ll_op = cross_entropy_vec(y_close, p_op)
    ll_cal = cross_entropy_vec(y_close, p_cal)
    ll_glm = cross_entropy_vec(y_close, p_glm)
    ll_oracle = cross_entropy_vec(y_close, y_close)

    gain_open = _clustered_stats_safe(ll_op - ll_glm, dates)
    gain_cal = _clustered_stats_safe(ll_cal - ll_glm, dates)
    oracle_kl = float(np.mean(ll_op - ll_oracle))
    kl_capture_pct = (100.0 * gain_open["mean"] / oracle_kl) if (gain_open["mean"] is not None and oracle_kl > 0) else 0.0
    cal_close = calibration_slope_and_ece(y_close, p_glm)

    # Fired bet metrics (graded panel fires, excluding injury vetoes)
    fired_sub = export.loc[active_fire_mask]
    n_bets = int(len(fired_sub))
    G_bets = int(fired_sub["date"].nunique()) if n_bets else 0
    f_slice = _score_subset_bets(fired_sub)

    if n_bets > 0:
        sel_o = (fired_sub["side"].astype(str) == "over").to_numpy(dtype=bool)
        t_dec = fired_sub["taken_dec"].to_numpy(dtype=float)
        t_imp = fired_sub["taken_prob"].to_numpy(dtype=float)
        t_odds = fired_sub["taken_odds"].to_numpy(dtype=float)
        pc_arr = fired_sub["p_close_target"].to_numpy(dtype=float)
        yb_arr = fired_sub["y_open"].to_numpy(dtype=float)
        f_dates = fired_sub["date"].to_numpy()
        c_prob = np.where(sel_o, pc_arr, 1.0 - pc_arr)
        won_arr = np.where(sel_o, yb_arr == 1.0, yb_arr == 0.0)
        ret_arr = np.where(won_arr, t_dec - 1.0, -1.0) * 100.0
        ev_arr = (t_dec * c_prob - 1.0) * 100.0
        pclv_arr = (c_prob - t_imp) * 100.0
        med_cl = np.where(
            sel_o,
            fired_sub["med_close_over_at_open"].to_numpy(dtype=float),
            fired_sub["med_close_under_at_open"].to_numpy(dtype=float),
        )
        sm_ok = (
            fired_sub["is_same_line"].to_numpy(dtype=bool)
            & np.isfinite(med_cl) & (np.abs(med_cl) >= 100.0) & (np.abs(t_odds) >= 100.0)
        )
        price_arr = np.array(
            [clv_pct_from_prices(o, c) if ok else np.nan for o, c, ok in zip(t_odds, med_cl, sm_ok)],
            dtype=float,
        )
        ev_d = _clustered_stats_safe(ev_arr, f_dates)
        prob_d = _clustered_stats_safe(pclv_arr, f_dates)
        roi_d = _clustered_stats_safe(ret_arr, f_dates)
        price_d = _clustered_stats_safe(price_arr, f_dates)
    else:
        ev_d = _clustered_stats_safe(np.array([], dtype=float), np.array([]))
        prob_d = ev_d
        roi_d = ev_d
        price_d = ev_d

    ev_mean = ev_d.get("mean")
    ev_lo = ev_d.get("ci_lo")
    prob_mean = prob_d.get("mean")
    prob_lo = prob_d.get("ci_lo")
    roi_mean = roi_d.get("mean")
    roi_lo = roi_d.get("ci_lo")
    roi_hi = roi_d.get("ci_hi")

    dates_all = pd.to_datetime(export["date"].astype(str).str[:10])
    span_days = max(int((dates_all.max() - dates_all.min()).days) + 1, 1)
    fire_wk = round(n_bets / max(span_days / 7.0, 1e-6), 2)

    # Layer 5 control attribution vs p_calib 1pp
    cal_1 = a2["threshold_1pp"]["p_calib"]
    ev_cal = (cal_1.get("mean_ev_at_close_pct") or {}).get("mean")
    n_cal = int(cal_1.get("n_bets", 0))
    f_cal = export["fired_calib_1pp"].to_numpy(dtype=bool)
    rule_only_slice = _score_subset_bets(export.loc[active_fire_mask & (~f_cal)])
    rule_only_ev = (rule_only_slice.get("mean_ev_at_close_pct") or {}).get("mean")
    ev_diff = (ev_mean - ev_cal) if (ev_mean is not None and ev_cal is not None) else None

    y_minus_pc = f_slice.get("y_bar_minus_p_close_bar_pp")
    excess_ece = a5["excess_ece_glm_over_pclose"]
    roi_kill = bool(n_bets >= 100 and roi_hi is not None and roi_hi < 0.0)

    # RUL-20261128 Forward-Shadow column bars
    g1_pass = bool(
        gain_open["mean"] is not None
        and gain_open["z"] is not None
        and gain_open["mean"] >= 0.00020
        and gain_open["z"] >= 2.0
    )
    g2_pass = bool(
        gain_cal["mean"] is not None
        and gain_cal["z"] is not None
        and gain_cal["mean"] > 0.00000
        and gain_cal["z"] >= 1.65
    )
    g3_pass = bool(
        math.isfinite(cal_close["slope"])
        and math.isfinite(cal_close["ece"])
        and (0.80 <= cal_close["slope"] <= 1.25)
        and (cal_close["ece"] <= 0.010)
    )
    g4_pass = bool(
        n_bets >= 2
        and ev_mean is not None and ev_mean >= 2.00
        and ev_lo is not None and ev_lo > 0.25
        and prob_mean is not None and prob_mean >= 1.00
    )
    g5_pass = bool(
        (ev_diff is not None and ev_diff >= 0.50)
        or (n_bets > n_cal and rule_only_ev is not None and rule_only_ev >= 2.0)
    )
    g6_pass = bool(
        (y_minus_pc is not None and y_minus_pc >= -3.0)
        and (not roi_kill)
        and (excess_ece <= 0.005)
    )
    g7_pass = bool(n_bets >= 50 and G_bets >= 25)
    a1_pass = bool(
        a1["fired_1pp"]["n_inj_leaked"] == 0
        and a1["fired_1pp"]["n_pb_leaked"] == 0
        and a1["eval_panel"]["pct_inj_covered_leaked"] == 0.0
        and a1["eval_panel"]["n_pb_end_leaked_gt_open"] == 0
    )

    overall = bool(g1_pass and g2_pass and g3_pass and g4_pass and g5_pass and g6_pass and g7_pass and a1_pass)

    # Also summarize ALL logged fires (including DNP/push/veto/ungraded_depth) + Kalshi mapping
    n_logged_fires = int(len(fires_all))
    status_counts = fires_all["grade_status"].value_counts().to_dict() if len(fires_all) else {}
    n_over = int((fires_all["side"] == "over").sum()) if len(fires_all) else 0
    n_under = int((fires_all["side"] == "under").sum()) if len(fires_all) else 0

    kalshi_summary: dict[str, Any] = {"n_mapped": 0, "n_quoted_at_fire": 0, "n_graded": 0}
    if len(fires_all) and "kalshi_mapped" in fires_all.columns:
        k_map = fires_all[fires_all["kalshi_mapped"].fillna(False).astype(bool)]
        k_q = k_map[k_map["kalshi_ask_side"].notna()]
        k_gr = k_map[k_map["kalshi_grade_status"] == "graded"]
        kalshi_summary = {
            "n_mapped": int(len(k_map)),
            "n_unmapped": int(len(fires_all) - len(k_map)),
            "n_quoted_at_fire": int(len(k_q)),
            "n_graded": int(len(k_gr)),
            "quote_sources": k_map["kalshi_quote_source"].value_counts(dropna=False).to_dict(),
            "ev_at_close_gross_pct": _clustered_stats_safe(
                k_q["kalshi_ev_at_close_pct"].to_numpy(float), k_q["date"].to_numpy()
            ) if len(k_q) else None,
            "ev_at_close_net_pct": _clustered_stats_safe(
                k_q["kalshi_ev_net_pct"].to_numpy(float), k_q["date"].to_numpy()
            ) if len(k_q) else None,
            "prob_clv_pp": _clustered_stats_safe(
                k_q["kalshi_prob_clv_pp"].to_numpy(float), k_q["date"].to_numpy()
            ) if len(k_q) else None,
            "roi_gross_pct": _clustered_stats_safe(
                k_gr["kalshi_roi_gross_pct"].to_numpy(float), k_gr["date"].to_numpy()
            ) if len(k_gr) else None,
            "roi_net_pct": _clustered_stats_safe(
                k_gr["kalshi_roi_net_pct"].to_numpy(float), k_gr["date"].to_numpy()
            ) if len(k_gr) else None,
            "win_rate": round(float(k_gr["kalshi_won"].astype(float).mean()), 4) if len(k_gr) else None,
        }

    # Kelly dollar accounting over the logged fires (ev.sizing stakes; graded fires only --
    # vetoes have already been re-marked void in fires_all by the caller, so they drop out).
    kelly_block: dict[str, Any] = {
        "bankroll_usd": PAPER_BANKROLL_USD,
        "n_bets_staked": 0,
        "total_staked_usd": 0.0,
        "total_pnl_usd": 0.0,
        "roi_on_stakes_pct": None,
    }
    if len(fires_all) and "kelly_stake_usd" in fires_all.columns and "kelly_pnl_usd" in fires_all.columns:
        graded_f = fires_all[fires_all["grade_status"] == "graded"]
        stakes_s = pd.to_numeric(graded_f["kelly_stake_usd"], errors="coerce").fillna(0.0)
        pnls_s = pd.to_numeric(graded_f["kelly_pnl_usd"], errors="coerce")
        ok_m = pnls_s.notna()
        tot_stake = float(stakes_s[ok_m].sum())
        tot_pnl = float(pnls_s[ok_m].sum())
        kelly_block.update(
            {
                "n_bets_staked": int((stakes_s[ok_m] > 0).sum()),
                "total_staked_usd": round(tot_stake, 2),
                "total_pnl_usd": round(tot_pnl, 2),
                "roi_on_stakes_pct": round(100.0 * tot_pnl / tot_stake, 3) if tot_stake > 0 else None,
            }
        )

    return _json_safe(
        {
            "benchmark_standard": "RUL-20261128_forward_shadow",
            "n_eval_rows": int(len(export)),
            "G_eval_days": int(export["date"].nunique()),
            "span_days": int(span_days),
            "shadow_horizon": {
                "start_date": SHADOW_START_DATE,
                "min_read_date": SHADOW_MIN_READ_DATE,
                "early_read_allowed": bool(n_bets > 50),
            },
            "fire_counts": {
                "logged_total": n_logged_fires,
                "graded": n_bets,
                "n_over": n_over,
                "n_under": n_under,
                "status_breakdown": status_counts,
                "post_open_inj_flagged": int(fires_all["post_open_inj_flag"].fillna(False).sum()) if len(fires_all) else 0,
                "vetoed": int(len(vetoed_ids)),
            },
            "sportsbook_metrics": {
                "n_bets": n_bets,
                "G_bets": G_bets,
                "fire_rate_per_week": fire_wk,
                "win_rate": f_slice.get("win_rate"),
                "ev_at_close_pct": ev_d,
                "prob_clv_pp": prob_d,
                "price_clv_vs_med_pct": price_d,
                "roi_pct": roi_d,
            },
            "kalshi_mapped_metrics": kalshi_summary,
            "kelly_sizing_usd": kelly_block,
            "forward_shadow_gate_grid": {
                "layer_1_global_close_accuracy": {
                    "bar": "delta_ll_open >= +0.00020, z >= 2.0",
                    "delta_ll_open": round(float(gain_open["mean"]), 6) if gain_open["mean"] is not None else None,
                    "z_vs_open": round(float(gain_open["z"]), 3) if gain_open["z"] is not None else None,
                    "oracle_kl_capture_pct": round(float(kl_capture_pct), 2),
                    "pass": g1_pass,
                },
                "layer_2_feature_value_add": {
                    "bar": "delta_ll_calib > 0.00000, z >= 1.65",
                    "delta_ll_calib": round(float(gain_cal["mean"]), 6) if gain_cal["mean"] is not None else None,
                    "z_vs_calib": round(float(gain_cal["z"]), 3) if gain_cal["z"] is not None else None,
                    "pass": g2_pass,
                },
                "layer_3_close_target_calibration": {
                    "bar": "slope in [0.80, 1.25], ece_close <= 0.010",
                    "slope_close": round(float(cal_close["slope"]), 4) if math.isfinite(cal_close["slope"]) else None,
                    "ece_close": round(float(cal_close["ece"]), 6) if math.isfinite(cal_close["ece"]) else None,
                    "pass": g3_pass,
                },
                "layer_4_primary_economic_clv": {
                    "bar": "EV-at-close >= +2.00% (95% lo CI > +0.25%), Prob CLV >= +1.00pp",
                    "ev_at_close_pct": round(float(ev_mean), 3) if ev_mean is not None else None,
                    "ev_ci_lo_pct": round(float(ev_lo), 3) if ev_lo is not None else None,
                    "prob_clv_pp": round(float(prob_mean), 3) if prob_mean is not None else None,
                    "prob_clv_ci_lo_pp": round(float(prob_lo), 3) if prob_lo is not None else None,
                    "pass": g4_pass,
                },
                "layer_5_control_attribution": {
                    "bar": "beats calib-only by >= +0.50% OR adds volume with marginal EV >= +2.0%",
                    "calib_1pp_n": n_cal,
                    "calib_1pp_ev_pct": round(float(ev_cal), 3) if ev_cal is not None else None,
                    "ev_diff_pp": round(float(ev_diff), 4) if ev_diff is not None else None,
                    "glm_only_marginal_n": int(rule_only_slice.get("n_bets", 0)),
                    "glm_only_marginal_ev_pct": round(float(rule_only_ev), 3) if rule_only_ev is not None else None,
                    "pass": g5_pass,
                },
                "layer_6_outcome_consistency": {
                    "bar": "y_bar - p_close_bar >= -3.0pp, not (n>=100 and ROI hi < 0), excess_ece <= +0.005",
                    "y_bar_minus_p_close_bar_pp": y_minus_pc,
                    "roi_pct": round(float(roi_mean), 2) if roi_mean is not None else None,
                    "roi_ci_lo_pct": round(float(roi_lo), 2) if roi_lo is not None else None,
                    "roi_ci_hi_pct": round(float(roi_hi), 2) if roi_hi is not None else None,
                    "excess_ece_over_p_close": excess_ece,
                    "roi_100_kill": roi_kill,
                    "pass": g6_pass,
                },
                "layer_7_sample_and_fire_rate": {
                    "bar": "n_bets >= 50 across G_bets >= 25 days",
                    "n_bets": n_bets,
                    "G_bets": G_bets,
                    "fire_per_week": fire_wk,
                    "early_read_allowed": bool(n_bets > 50),
                    "pass": g7_pass,
                },
                "audit_a1_leakage_free": {
                    "bar": "0 leaked eval rows, 0 leaked fired rows",
                    "eval_inj_leaked_pct": a1["eval_panel"]["pct_inj_covered_leaked"],
                    "eval_pb_leaked": a1["eval_panel"]["n_pb_end_leaked_gt_open"],
                    "fired_inj_leaked": a1["fired_1pp"]["n_inj_leaked"],
                    "fired_pb_leaked": a1["fired_1pp"]["n_pb_leaked"],
                    "pass": a1_pass,
                },
            },
            "overall_forward_shadow_pass": overall,
        }
    )


def _fmt_num(v: Any, fmt: str = "+.2f", suffix: str = "") -> str:
    if v is None:
        return "n/a"
    return f"{float(v):{fmt}}{suffix}"


def _format_plain_summary(day: str, is_smoke: bool, day_fires: pd.DataFrame, grade: dict) -> str:
    tag = "[SMOKE TEST] " if is_smoke else ""
    sb = grade.get("sportsbook_metrics", {})
    ev = sb.get("ev_at_close_pct") or {}
    clv = sb.get("prob_clv_pp") or {}
    roi = sb.get("roi_pct") or {}
    k = grade.get("kalshi_mapped_metrics", {})
    gg = grade.get("forward_shadow_gate_grid", {})

    day_n = int(len(day_fires))
    day_gr = int((day_fires["grade_status"] == "graded").sum()) if day_n else 0
    day_veto = int((day_fires["grade_status"] == "void_injury_veto").sum()) if day_n else 0
    day_post_inj = int(day_fires["post_open_inj_flag"].fillna(False).sum()) if day_n else 0

    lines = [
        f"{tag}NBA Rebounds STACK+E Shadow — {day}",
        f"Day: {day_n} fire(s), {day_gr} graded (vetoed={day_veto}, post-open injury review flags={day_post_inj}).",
        (
            f"Running cumulative ({sb.get('n_bets', 0)} graded across {sb.get('G_bets', 0)} days): "
            f"EV-at-close {_fmt_num(ev.get('mean'), '+.2f', '%')} "
            f"[95% CI {_fmt_num(ev.get('ci_lo'), '+.2f', '%')}..{_fmt_num(ev.get('ci_hi'), '+.2f', '%')}], "
            f"prob CLV {_fmt_num(clv.get('mean'), '+.2f', 'pp')}, "
            f"ROI {_fmt_num(roi.get('mean'), '+.2f', '%')}."
        ),
    ]
    kly = grade.get("kelly_sizing_usd") or {}
    if kly:
        lines.append(
            f"Kelly sizing (${PAPER_BANKROLL_USD:,.0f} paper bankroll, quarter Kelly on the blend): "
            f"{kly.get('n_bets_staked', 0)} staked bet(s), ${kly.get('total_staked_usd', 0.0):.2f} staked, "
            f"dollar P&L ${kly.get('total_pnl_usd', 0.0):+.2f}."
        )
    if k.get("n_mapped", 0) > 0:
        kev = k.get("ev_at_close_net_pct") or {}
        kclv = k.get("prob_clv_pp") or {}
        kroi = k.get("roi_net_pct") or {}
        lines.append(
            f"Kalshi KXNBAREB mapped: {k.get('n_mapped')}/{grade.get('fire_counts', {}).get('logged_total', 0)} mapped, "
            f"{k.get('n_quoted_at_fire', 0)} quoted at fire time, {k.get('n_graded', 0)} graded "
            f"(net EV {_fmt_num(kev.get('mean'), '+.2f', '%')}, prob CLV {_fmt_num(kclv.get('mean'), '+.2f', 'pp')}, "
            f"net ROI {_fmt_num(kroi.get('mean'), '+.2f', '%')})."
        )
    else:
        lines.append("Kalshi KXNBAREB mapped: 0 mapped fires.")

    if gg:
        gate_str = " ".join(
            f"{lbl}={'PASS' if gg[key]['pass'] else 'FAIL'}"
            for lbl, key in (
                ("L1", "layer_1_global_close_accuracy"),
                ("L2", "layer_2_feature_value_add"),
                ("L3", "layer_3_close_target_calibration"),
                ("L4", "layer_4_primary_economic_clv"),
                ("L5", "layer_5_control_attribution"),
                ("L6", "layer_6_outcome_consistency"),
                ("L7", "layer_7_sample_and_fire_rate"),
                ("A1", "audit_a1_leakage_free"),
            )
        )
        lines.append(f"RUL-20261128 forward-shadow grid: {gate_str}")

    if day_n > 0:
        lines.append("Today's fires:")
        for r in day_fires.itertuples(index=False):
            k_part = (
                f" | Kalshi {r.kalshi_ticker} ({r.kalshi_quote_source}, ask={r.kalshi_ask_side}, res={r.kalshi_result})"
                if bool(r.kalshi_mapped)
                else f" | Kalshi unmapped ({r.kalshi_unmapped_reason})"
            )
            inj_part = f" [POST-OPEN INJ: {r.post_open_inj_detail}]" if bool(r.post_open_inj_flag) else ""
            lines.append(
                f"  - {r.player} ({r.away}@{r.home}) {r.side.upper()} {r.open_line} @ {int(r.taken_odds):+d} ({r.open_book_name}), "
                f"edge={r.edge_pp:+.2f}pp, EV={r.ev_at_close_pct:+.2f}%, actual={r.actual_rebounds}, status={r.grade_status}"
                f"{k_part}{inj_part}"
            )
    return "\n".join(lines)


def write_shadow_outputs(
    day_result: dict,
    shadow_dir: Path = DEFAULT_SHADOW_DIR,
) -> dict:
    """Persist per-fire CSV, panel parquet, daily log line, cumulative gate grid, and chat summary."""
    day = day_result["date"]
    is_smoke = bool(day_result["is_smoke"])
    run_root = Path(day_result["run_root"])
    fires_dir = run_root / "fires"
    panels_dir = run_root / "panels"
    summaries_dir = run_root / "summaries"
    fires_dir.mkdir(parents=True, exist_ok=True)
    panels_dir.mkdir(parents=True, exist_ok=True)
    summaries_dir.mkdir(parents=True, exist_ok=True)

    day_fires: pd.DataFrame = day_result["fires_df"]
    day_eval: pd.DataFrame = day_result["eval_panel_df"]

    per_fire_csv = fires_dir / f"fires_{day}.csv"
    day_fires.to_csv(per_fire_csv, index=False)

    panel_parquet = panels_dir / f"panel_{day}.parquet"
    if len(day_eval):
        day_eval.to_parquet(panel_parquet, index=False)
    elif panel_parquet.exists():
        panel_parquet.unlink()

    # Load all persisted panels & fires across run_root (smoke isolated in smoke/)
    veto_map = load_veto_map(run_root)
    fire_frames = []
    for p in sorted(fires_dir.glob("fires_*.csv")):
        df_f = pd.read_csv(p)
        if len(df_f):
            fire_frames.append(_apply_vetoes_to_fires(df_f, veto_map))
    fires_all = pd.concat(fire_frames, ignore_index=True) if fire_frames else pd.DataFrame(columns=PER_FIRE_COLUMNS)
    fires_all_csv = run_root / "fires_all.csv"
    fires_all.to_csv(fires_all_csv, index=False)

    panel_frames = [pd.read_parquet(p) for p in sorted(panels_dir.glob("panel_*.parquet"))]
    eval_panel_all = pd.concat(panel_frames, ignore_index=True) if panel_frames else pd.DataFrame()

    grade = compute_forward_shadow_gate_grid(eval_panel_all, fires_all)
    grade["last_updated_date"] = day
    grade["is_smoke"] = is_smoke
    grade_json_path = run_root / "cumulative_grade.json"
    grade_json_path.write_text(json.dumps(grade, indent=2) + "\n", encoding="utf-8")

    # Append/update one-line-per-day shadow log
    sb = grade.get("sportsbook_metrics", {})
    ev_d = sb.get("ev_at_close_pct") or {}
    clv_d = sb.get("prob_clv_pp") or {}
    roi_d = sb.get("roi_pct") or {}
    km = grade.get("kalshi_mapped_metrics", {})
    kev_d = km.get("ev_at_close_net_pct") or {}
    kroi_d = km.get("roi_net_pct") or {}
    gg = grade.get("forward_shadow_gate_grid", {})

    def _kelly_sums(df_f: pd.DataFrame) -> tuple[float, float]:
        """(staked $, P&L $) over graded fires of a fires frame; (0, 0) when unsized."""
        if not len(df_f) or "kelly_pnl_usd" not in df_f.columns:
            return 0.0, 0.0
        g = df_f[df_f["grade_status"] == "graded"]
        st = pd.to_numeric(g["kelly_stake_usd"], errors="coerce").fillna(0.0)
        pn = pd.to_numeric(g["kelly_pnl_usd"], errors="coerce")
        okm = pn.notna()
        return float(st[okm].sum()), float(pn[okm].sum())

    day_staked_usd, day_pnl_usd = _kelly_sums(day_fires)
    run_staked_usd, run_pnl_usd = _kelly_sums(fires_all)

    day_row = {
        "date": day,
        "is_smoke": is_smoke,
        "n_eval_rows": int(day_result["n_eval_rows"]),
        "day_fires": int(len(day_fires)),
        "day_graded": int((day_fires["grade_status"] == "graded").sum()) if len(day_fires) else 0,
        "day_vetoed": int((day_fires["grade_status"] == "void_injury_veto").sum()) if len(day_fires) else 0,
        "running_fires_total": int(len(fires_all)),
        "running_graded": int(sb.get("n_bets", 0)),
        "running_G_bets": int(sb.get("G_bets", 0)),
        "running_ev_at_close_pct": ev_d.get("mean"),
        "running_ev_ci_lo_pct": ev_d.get("ci_lo"),
        "running_ev_ci_hi_pct": ev_d.get("ci_hi"),
        "running_prob_clv_pp": clv_d.get("mean"),
        "running_roi_pct": roi_d.get("mean"),
        "day_kelly_staked_usd": round(day_staked_usd, 2),
        "day_kelly_pnl_usd": round(day_pnl_usd, 2),
        "running_kelly_staked_usd": round(run_staked_usd, 2),
        "running_kelly_pnl_usd": round(run_pnl_usd, 2),
        "kalshi_mapped": km.get("n_mapped", 0),
        "kalshi_quoted": km.get("n_quoted_at_fire", 0),
        "kalshi_net_ev_pct": kev_d.get("mean"),
        "kalshi_net_roi_pct": kroi_d.get("mean"),
        "gates_pass": (
            "".join(
                str(i) if (gg.get(k, {}).get("pass") is True) else "."
                for i, k in (
                    (1, "layer_1_global_close_accuracy"),
                    (2, "layer_2_feature_value_add"),
                    (3, "layer_3_close_target_calibration"),
                    (4, "layer_4_primary_economic_clv"),
                    (5, "layer_5_control_attribution"),
                    (6, "layer_6_outcome_consistency"),
                    (7, "layer_7_sample_and_fire_rate"),
                    ("A", "audit_a1_leakage_free"),
                )
            )
            if gg
            else ""
        ),
    }

    log_csv = run_root / "shadow_daily_log.csv"
    if log_csv.exists():
        log_df = pd.read_csv(log_csv)
        log_df = log_df[log_df["date"].astype(str) != day]
        log_df = pd.concat([log_df, pd.DataFrame([day_row])], ignore_index=True)
    else:
        log_df = pd.DataFrame([day_row])
    log_df = log_df.sort_values("date").reset_index(drop=True)
    log_df.to_csv(log_csv, index=False)

    log_md = run_root / "shadow_daily_log.md"
    md_header = (
        f"# NBA Rebounds STACK+E Stage 2 Paper Shadow Log"
        f"{' (SMOKE TEST — NOT SHADOW DATA)' if is_smoke else ''}\n\n"
        "| date | smoke | day_fires | day_graded | run_graded | G | run_EV% [95% CI] | run_pCLV | run_ROI% | Kalshi_map/q (netEV / netROI) | gates |\n"
        "|---|---:|---:|---:|---:|---:|---|---:|---:|---|---|\n"
    )
    md_rows = []
    for r in log_df.itertuples(index=False):
        ev_str = (
            f"{_fmt_num(r.running_ev_at_close_pct, '+.2f', '%')} "
            f"[{_fmt_num(r.running_ev_ci_lo_pct, '+.2f', '%')}, {_fmt_num(r.running_ev_ci_hi_pct, '+.2f', '%')}]"
        )
        k_str = f"{int(r.kalshi_mapped)}/{int(r.kalshi_quoted)} ({_fmt_num(r.kalshi_net_ev_pct, '+.2f', '%')} / {_fmt_num(r.kalshi_net_roi_pct, '+.2f', '%')})"
        md_rows.append(
            f"| {r.date} | {bool(r.is_smoke)} | {int(r.day_fires)} | {int(r.day_graded)} | "
            f"{int(r.running_graded)} | {int(r.running_G_bets)} | {ev_str} | "
            f"{_fmt_num(r.running_prob_clv_pp, '+.2f', 'pp')} | {_fmt_num(r.running_roi_pct, '+.2f', '%')} | "
            f"{k_str} | `{r.gates_pass}` |"
        )
    log_md.write_text(md_header + "\n".join(md_rows) + "\n", encoding="utf-8")

    summary_txt = _format_plain_summary(day, is_smoke=is_smoke, day_fires=day_fires, grade=grade)
    summary_path = summaries_dir / f"summary_{day}.txt"
    summary_path.write_text(summary_txt + "\n", encoding="utf-8")

    return {
        "date": day,
        "is_smoke": is_smoke,
        "per_fire_csv": str(per_fire_csv),
        "fires_all_csv": str(fires_all_csv),
        "panel_parquet": str(panel_parquet) if panel_parquet.exists() else None,
        "shadow_daily_log_csv": str(log_csv),
        "shadow_daily_log_md": str(log_md),
        "cumulative_grade_json": str(grade_json_path),
        "summary_path": str(summary_path),
        "summary_text": summary_txt,
        "grade": grade,
    }


def run_shadow_day(
    target_date: str,
    model_path: Path = DEFAULT_MODEL_PATH,
    shadow_dir: Path = DEFAULT_SHADOW_DIR,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    out_dir: Path = BUILD1_OUT_DIR,
    forward_capture_dir: Path = DEFAULT_FORWARD_CAPTURE_DIR,
    is_smoke: bool = False,
    refresh_assets: bool = True,
    use_kalshi_api: bool = True,
) -> dict:
    """Run one complete daily-lag paper shadow pass for `target_date`."""
    if not Path(model_path).exists():
        art = fit_frozen_stack_e_artifact(
            fit_end_date=DEFAULT_FROZEN_FIT_END_DATE,
            cache_dir=cache_dir,
            out_dir=out_dir,
        )
        save_frozen_model_artifact(art, model_path)
    else:
        art = load_frozen_model_artifact(model_path)

    day_res = score_shadow_day(
        target_date=target_date,
        model_art=art,
        shadow_dir=shadow_dir,
        cache_dir=cache_dir,
        out_dir=out_dir,
        forward_capture_dir=forward_capture_dir,
        is_smoke=is_smoke,
        refresh_assets=refresh_assets,
        use_kalshi_api=use_kalshi_api,
    )
    return write_shadow_outputs(day_res, shadow_dir=shadow_dir)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Stage 2 paper shadow runner for NBA Rebounds STACK+E")
    ap.add_argument("--date", default=None, help="Target game date YYYY-MM-DD (default: yesterday UTC)")
    ap.add_argument("--smoke", action="store_true", help="Mark as smoke test and isolate outputs under shadow_dir/smoke/")
    ap.add_argument("--shadow-dir", type=Path, default=DEFAULT_SHADOW_DIR)
    ap.add_argument("--model-path", type=Path, default=DEFAULT_MODEL_PATH)
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--forward-capture-dir", type=Path, default=DEFAULT_FORWARD_CAPTURE_DIR)
    ap.add_argument("--no-refresh", action="store_true", help="Use cached daily files without hitting GCS")
    ap.add_argument("--no-kalshi-api", action="store_true", help="Skip live Kalshi public REST lookup")
    ap.add_argument("--fit-frozen-model", action="store_true", help="Fit & write the frozen STACK+E artifact and exit")
    ap.add_argument("--verify-fold2-parity", action="store_true", help="Verify Fold 2 STACK+E parity against improvement_results.json")
    ap.add_argument("--veto-fire-id", default=None, help="Record manual unparsed-injury veto for a fire_id")
    ap.add_argument("--veto-reason", default="manual_unparsed_injury_veto", help="Reason for --veto-fire-id")
    args = ap.parse_args(argv)

    if args.verify_fold2_parity:
        res = verify_fold2_parity(cache_dir=args.cache_dir, out_dir=BUILD1_OUT_DIR)
        print(json.dumps(res, indent=2))
        return 0 if res["exact_match"] else 1

    if args.fit_frozen_model:
        art = fit_frozen_stack_e_artifact(
            fit_end_date=DEFAULT_FROZEN_FIT_END_DATE,
            cache_dir=args.cache_dir,
            out_dir=BUILD1_OUT_DIR,
        )
        p = save_frozen_model_artifact(art, args.model_path)
        print(f"Saved frozen STACK+E artifact -> {p} (n_train_fit={art['train_summary']['n_train_fit']}, beta={art['line_shift_beta']:.4f})")
        return 0

    if args.veto_fire_id:
        run_root = Path(args.shadow_dir) / ("smoke" if args.smoke else "")
        vp = record_veto(run_root, args.veto_fire_id, args.veto_reason)
        print(f"Recorded veto for {args.veto_fire_id} -> {vp}")
        if not args.date:
            return 0

    target_date = args.date
    if not target_date:
        target_date = (datetime.now(timezone.utc) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")

    out = run_shadow_day(
        target_date=target_date,
        model_path=args.model_path,
        shadow_dir=args.shadow_dir,
        cache_dir=args.cache_dir,
        out_dir=BUILD1_OUT_DIR,
        forward_capture_dir=args.forward_capture_dir,
        is_smoke=args.smoke,
        refresh_assets=not args.no_refresh,
        use_kalshi_api=not args.no_kalshi_api,
    )
    print(out["summary_text"])
    print(f"\n[Outputs] per_fire_csv={out['per_fire_csv']}")
    print(f"[Outputs] daily_log_csv={out['shadow_daily_log_csv']}")
    print(f"[Outputs] cumulative_grade_json={out['cumulative_grade_json']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
