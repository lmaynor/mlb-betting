"""Stage 1 retest, step 2: the hard verification gate (RUL-20261129 follow-up, point 3).

Builds (and caches) the ML feature frame for 2020-2024 with the PBP-context pace block available,
then asserts, BEFORE any grading:
  * ML stack: the unpurged feature list really contains the market columns (purge is non-vacuous);
    after purge_frame, ZERO market columns and ZERO post-kickoff columns survive (assert_market_free);
    no 2025-2026 rows anywhere (assert_era). The retained feature list is written out in full.
  * Hierarchical stack: the env table the replay will consume is stripped (assert_env_stripped)
    and the unstripped table fails the same assertion (non-vacuous); price_row's use_weather
    default is False and replay_hierarchical injects no weather / LiveContext.

Writes verification_report.json; exits non-zero if any assertion fails (the run does not count).
"""
from __future__ import annotations

import argparse
import inspect
import json
from pathlib import Path

import pandas as pd

from nfl.features.props_features import build_player_week_features, feature_columns
from nfl.models import hierarchical_live as HL
from nfl.props import engine_eval as EE
from nfl.props import env_adjust as EA
from nfl.stage1 import purge

SEASONS = [2020, 2021, 2022, 2023, 2024]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(Path.home() / "workspace/beezy/stage1-retest-data"))
    a = ap.parse_args()
    data = Path(a.data)
    data.mkdir(parents=True, exist_ok=True)
    report: dict = {}

    cache = data / "ml_features_2020_2024.parquet"
    if cache.exists():
        feats = pd.read_parquet(cache)
        report["features_source"] = f"cache {cache.name} ({len(feats):,} rows)"
    else:
        feats = build_player_week_features(SEASONS, include_upcoming=False, use_pbp_ctx=True)
        feats.to_parquet(cache, index=False)
        report["features_source"] = f"built build_player_week_features({SEASONS}, use_pbp_ctx=True): {len(feats):,} rows"

    # ---- ML stack assertions
    raw_features = feature_columns(feats, include_pbp_ctx=True)
    pre = purge.scan_columns(raw_features)
    assert pre["explicit_banned_present"], "purge would be vacuous: no market columns in the raw feature list"
    report["ml_raw_feature_count"] = len(raw_features)
    report["ml_purged_columns"] = [c for c in purge.PURGE_COLUMNS if c in feats.columns]
    purged = purge.purge_frame(feats)
    kept = feature_columns(purged, include_pbp_ctx=True)
    rep = purge.assert_market_free(kept, "ml features (purged, pace on)")
    era = purge.assert_era(purged, "ml features")
    report["ml_kept_feature_count"] = len(kept)
    report["ml_kept_features"] = kept
    report["ml_pace_columns"] = [c for c in kept if c.startswith("pc_")]
    report["ml_injury_columns"] = [c for c in kept if "inj" in c or "missing" in c]
    report["ml_scan"] = rep
    report["ml_era"] = era
    print(f"[verify] ML: {len(raw_features)} raw features -> {len(kept)} kept after purge; "
          f"pace cols {len(report['ml_pace_columns'])}; injury cols {report['ml_injury_columns']}")

    # ---- hierarchical stack assertions
    from nfl.data.read import load
    env_tbl = EA.game_env_table(load("schedules"))
    try:
        purge.assert_env_stripped(env_tbl, "hierarchical env (unstripped)")
        raise SystemExit("unstripped env unexpectedly passed: gate is vacuous")
    except AssertionError:
        report["hier_unstripped_env_fails_gate"] = True
    stripped = purge.strip_env(env_tbl)
    report["hier_env"] = purge.assert_env_stripped(stripped)
    sig = inspect.signature(HL.price_row)
    assert sig.parameters["use_weather"].default is False, "price_row use_weather default changed"
    src = inspect.getsource(EE.replay_hierarchical)
    assert "use_weather" not in src and "LiveContext" not in src, "replay injects weather/context"
    report["hier_price_path"] = {"use_weather_default": False, "replay_live_context": None,
                                 "note": "replay passes live=None; price_row weather dict empty; env stripped"}
    print("[verify] hierarchical: env stripped and asserted; price path weather-free")

    (data / "verification_report.json").write_text(json.dumps(report, indent=1, default=str))
    print(f"[verify] GATE PASSED; wrote {data / 'verification_report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
