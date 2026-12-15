"""Assemble and cache strictly open-as-of datasets for the 10 sweep-tested NBA prop families."""
from __future__ import annotations

import gc
from pathlib import Path

import numpy as np
import pandas as pd

from modeling.build1.consensus_open import OPEN_CONSENSUS_WINDOWS, build_open_consensus_features
from modeling.build1.datasets import _season_start_year, assert_open_asof_discipline, build_nba_pit_features
from modeling.build1.library_io import DEFAULT_CACHE_DIR, load_nba_outside_assets, load_series, sync_nba_official_injuries
from modeling.build1.sweep_crosswalks import compute_nba_boxscore_stat
from modeling.build1.sweep_panels import build_generic_open_close_panels, infer_market_kind

OUT_DIR = Path("docs/analysis/modeling_build1")

NBA_IMPROVEMENT_SERIES = (
    "nba/props/assists",
    "nba/props/blocks",
    "nba/props/points",
    "nba/props/points-assists",
    "nba/props/points-assists-rebounds",
    "nba/props/points-rebounds",
    "nba/props/rebounds",
    "nba/props/rebounds-assists",
    "nba/props/steals",
    "nba/props/threes",
)


def assemble_nba_prop_dataset(
    series: str,
    dedup: pd.DataFrame,
    nba_xw: pd.DataFrame,
    nba_gm: pd.DataFrame,
    nba_assets: dict[str, pd.DataFrame] | None = None,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    windows: tuple[int, ...] = OPEN_CONSENSUS_WINDOWS,
) -> tuple[pd.DataFrame, dict]:
    """Assemble full open-as-of dataset with open-consensus features for one NBA prop family."""
    cols = [
        "date", "event_id", "scheduled", "season_type", "away", "home", "player_id", "player",
        "line", "side", "book_id", "book", "book_kind", "odds", "is_main", "is_open", "updated",
    ]
    raw_df = load_series(series, cache_dir=cache_dir, columns=cols)
    struct = infer_market_kind(series, raw_df)
    if not struct["compatible"]:
        raise RuntimeError(f"Incompatible market structure for {series}: {struct['reason']}")

    panel, panel_counts = build_generic_open_close_panels(
        raw_df, dedup, market_kind=struct["market_kind"], is_prop=True
    )

    gm_ok = nba_gm[nba_gm["game_id"].notna()][["event_id", "game_id", "g_date"]].drop_duplicates("event_id")
    xw_ok = nba_xw[nba_xw["status"] == "ok"][["bp_player_id", "espn_id"]].rename(columns={"espn_id": "native_id"})
    panel = panel.merge(gm_ok, on="event_id", how="inner").merge(xw_ok, on="bp_player_id", how="inner")
    panel["game_id"] = panel["game_id"].astype(int)
    panel["native_id"] = panel["native_id"].astype(int)
    panel["date"] = panel["date"].astype(str).str[:10]
    panel["g_date"] = panel["g_date"].astype(str).str[:10]
    panel["season"] = _season_start_year(panel["g_date"])
    panel["family"] = series
    panel["stat"] = series.split("/")[-1]
    panel["row_id"] = [f"{series}:{e}:{p}" for e, p in zip(panel["event_id"], panel["bp_player_id"])]

    # Attach Change A open-consensus features for every candidate window in {15, 30, 60}
    for w in windows:
        oc = build_open_consensus_features(raw_df, panel, dedup, window_min=int(w))
        for col in oc.columns:
            panel[f"oc_w{w}_{col}"] = oc[col].to_numpy()
    del raw_df
    gc.collect()

    assets = nba_assets or load_nba_outside_assets(cache_dir=cache_dir)
    pb = assets["player_boxscores"]
    pb_real = pb[pb["season_type"].isin([2, 3, 5]) & pb["athlete_id"].notna() & pb["game_id"].notna()].copy()
    pb_real["athlete_id"] = pb_real["athlete_id"].astype(int)
    pb_real["game_id"] = pb_real["game_id"].astype(int)
    pb_real["_target_stat"] = compute_nba_boxscore_stat(pb_real, series)
    out_box = pb_real[["game_id", "athlete_id", "did_not_play", "minutes", "_target_stat"]].rename(
        columns={"athlete_id": "native_id", "_target_stat": "actual"}
    )
    out_box["is_dnp"] = out_box["did_not_play"].fillna(False).astype(bool) | out_box["minutes"].isna()
    panel = panel.merge(out_box[["game_id", "native_id", "actual", "is_dnp"]], on=["game_id", "native_id"], how="left")
    panel["is_dnp"] = panel["is_dnp"].astype("boolean").fillna(True).astype(bool)
    panel["actual"] = pd.to_numeric(panel["actual"], errors="coerce")

    sync_nba_official_injuries(panel["g_date"].unique(), cache_dir=cache_dir)
    feat = build_nba_pit_features(panel, pb_real, "_target_stat", cache_dir)
    panel = pd.concat([panel, feat], axis=1)

    graded = panel[~panel["is_dnp"] & panel["actual"].notna()].copy()
    is_push = np.isclose(graded["actual"].to_numpy(float), graded["open_line"].to_numpy(float))
    non_push = graded[~is_push].copy().reset_index(drop=True)
    non_push["y_open"] = (non_push["actual"].to_numpy(float) > non_push["open_line"].to_numpy(float)).astype(float)
    non_push["is_push_modal"] = np.isclose(non_push["actual"].to_numpy(float), non_push["close_modal_line"].to_numpy(float))
    non_push["y_modal"] = np.where(
        non_push["is_push_modal"],
        np.nan,
        (non_push["actual"].to_numpy(float) > non_push["close_modal_line"].to_numpy(float)).astype(float),
    )

    # Assert strict as-of discipline across all sources + every open-consensus window
    for w in windows:
        non_push["open_peer_max_upd_utc"] = non_push[f"oc_w{w}_open_peer_max_upd_utc"]
        assert_open_asof_discipline(non_push, label=f"{series}:w{w}")
    non_push = non_push.drop(columns=["open_peer_max_upd_utc"], errors="ignore")
    asof_audit = assert_open_asof_discipline(non_push, label=f"{series}:non_push")

    info = {
        "series": series,
        "panel_counts": panel_counts,
        "n_pushes_excluded": int(is_push.sum()),
        "n_non_push": int(len(non_push)),
        "asof_audit": asof_audit,
        "open_peer_coverage_by_window": {
            f"w{w}": {
                "n_matched": int((non_push[f"oc_w{w}_has_open_peer_cons"] == 1.0).sum()),
                "pct": round(100.0 * float((non_push[f"oc_w{w}_has_open_peer_cons"] == 1.0).mean()), 3),
            }
            for w in windows
        },
    }
    return non_push, info


def select_open_consensus_window(df: pd.DataFrame, window_min: int) -> pd.DataFrame:
    """Materialize canonical open-consensus columns for a chosen window `window_min`."""
    out = df.copy()
    for col in (
        "has_open_peer_cons",
        "open_peer_depth",
        "p_peer_cons_open",
        "open_cons_dist",
        "open_age_rank",
        "open_peer_max_upd_utc",
    ):
        src = f"oc_w{int(window_min)}_{col}"
        if src in out.columns:
            out[col] = out[src]
    return out


def load_or_build_all_nba(
    out_dir: Path = OUT_DIR,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    force_rebuild: bool = False,
) -> dict[str, dict]:
    """Build and cache `joined_imp_{slug}.parquet` for all 10 NBA prop families."""
    dedup = pd.read_csv(out_dir / "parent_book_dedup.csv")
    nba_xw = pd.read_csv(out_dir / "crosswalk_nba.csv")
    nba_gm = pd.read_csv(out_dir / "game_matches_nba.csv")
    assets = load_nba_outside_assets(cache_dir=cache_dir)

    summary = {}
    for ser in NBA_IMPROVEMENT_SERIES:
        slug = ser.replace("/", "_")
        p_cache = cache_dir / f"joined_imp_{slug}.parquet"
        if p_cache.exists() and not force_rebuild:
            df = pd.read_parquet(p_cache)
            summary[ser] = {
                "cached": True,
                "n_non_push": int(len(df)),
                "open_peer_coverage_by_window": {
                    f"w{w}": {
                        "n_matched": int((df[f"oc_w{w}_has_open_peer_cons"] == 1.0).sum()),
                        "pct": round(100.0 * float((df[f"oc_w{w}_has_open_peer_cons"] == 1.0).mean()), 3),
                    }
                    for w in OPEN_CONSENSUS_WINDOWS
                },
            }
            del df
            gc.collect()
            continue
        df, info = assemble_nba_prop_dataset(ser, dedup, nba_xw, nba_gm, nba_assets=assets, cache_dir=cache_dir)
        df.to_parquet(p_cache, index=False)
        summary[ser] = info
        print(f"[Built] {ser}: n={len(df)}, peer_cov={info['open_peer_coverage_by_window']}")
        del df
        gc.collect()
    return summary
