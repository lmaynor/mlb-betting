#!/usr/bin/env python3
"""Bank the OPS-20 walk-forward table for one family (pattern-setter: NHL saves).

Sources are banked as-served records only -- nothing is re-priced:
  * trained series: NHL paper track settled + snapshot files (GCS via
    mlb_core.storage; needs the storage env: MLB_GCS_BUCKET,
    GOOGLE_CLOUD_PROJECT, GOOGLE_APPLICATION_CREDENTIALS).
  * board series: the MOD-03 all-rows backfill (local parquet root) joined to
    the source archives' `updated_at` stamps. Board rows whose archive stamp
    is not strictly before the game's commence fail the PIT screen and are
    counted in the coverage record, never backdated.

Usage:
    python scripts/bank_walkforward.py --family nhl_saves \
        --out ~/workspace/ops20-wf-bank --from 2026-11-02 --to 2026-11-27
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from ev import walkforward_bank as WB  # noqa: E402


def _iter_days(from_day: str, to_day: str) -> list[str]:
    start, end = date.fromisoformat(from_day), date.fromisoformat(to_day)
    days, cur = [], start
    while cur <= end:
        days.append(cur.isoformat())
        cur += timedelta(days=1)
    return days


def _git_sha() -> str:
    out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=_REPO_ROOT,
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()


def build_nhl_saves(args) -> dict:
    from nhl.props import paper_track as PT

    days = _iter_days(args.from_day, args.to_day)
    settled_by_day: dict[str, list] = {}
    snapshots_by_day: dict[str, list] = {}
    for day in days:
        settled = PT.read_jsonl(PT.SETTLED_KEY.format(day=day))
        if settled:
            settled_by_day[day] = settled
        snaps = PT.read_jsonl(PT.SNAP_KEY.format(day=day))
        if snaps:
            snapshots_by_day[day] = snaps

    banked_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
    records, sidecars, cov_trained = WB.trained_records_from_paper_track(
        settled_by_day, snapshots_by_day, banked_at=banked_at)

    # settled actuals for the board outcome join: (game_key, player_norm) -> actual saves
    from mlb_core.data.cockpit_form import norm_name

    settled_actuals: dict[tuple[str, str], float] = {}
    for day, rows in settled_by_day.items():
        for r in rows:
            if r.get("stat") == "saves" and r.get("actual") is not None:
                settled_actuals[(r["game_key"], norm_name(r.get("player", "")))] = float(r["actual"])

    cov_board = {"rows_in": 0, "rows_banked": 0, "excluded": {}}
    if not args.no_board:
        import pandas as pd

        from ev.all_rows_store import read_records

        board = read_records(args.all_rows_root, sport="nhl")
        board = board[(board["family"] == "saves") & (board["day"] >= args.from_day)
                      & (board["day"] <= args.to_day)]
        archive_updated_at: dict[str, str] = {}
        if len(board):
            from mlb_core import storage

            for day in sorted(board["day"].unique()):
                payload = json.loads(storage.read_bytes(f"EVSweep/nhl_props/archive/{day}.json"))
                archive_updated_at[day] = payload.get("updated_at")
        b_records, b_sidecars, cov_board = WB.board_records_from_all_rows(
            board, archive_updated_at, settled_actuals, banked_at=banked_at)
        records += b_records
        sidecars += b_sidecars

    # PIT screen: the writer asserts on everything it is handed, so candidates
    # that cannot prove pre-event production are excluded here and counted.
    kept, kept_side, excluded_pit = [], [], {}
    side_by_id = {s["prediction_id"]: s for s in sidecars}
    for rec in records:
        if WB.pit_passes(rec):
            kept.append(rec)
            kept_side.append(side_by_id[rec["prediction_id"]])
        else:
            key = f"{rec['series']}:{WB.PIT_EXCLUSION}"
            excluded_pit[key] = excluded_pit.get(key, 0) + 1

    features = WB.nhl_saves_trained_features()
    schema_hash = WB.feature_schema_hash(trained_features=features)
    code_sha = _git_sha()
    coverage = {
        "trained": cov_trained,
        "board": cov_board,
        "excluded_pit": excluded_pit,
        "rows_banked_total": len(kept),
        "by_series": {s: sum(1 for r in kept if r["series"] == s) for s in ("trained", "board")},
        "graded_by_series": {s: sum(1 for r in kept if r["series"] == s and r["graded"])
                             for s in ("trained", "board")},
    }
    manifest_extra = {
        "source_days_settled": sorted(settled_by_day),
        "source_days_snapshots": sorted(snapshots_by_day),
        "all_rows_root": str(args.all_rows_root),
        "coverage": coverage,
        "builder": "scripts/bank_walkforward.py",
    }
    pdir = WB.write_partition(kept, kept_side, args.out, "nhl_saves", code_sha,
                              schema_hash, manifest_extra=manifest_extra, force=args.force)
    return {"partition": str(pdir), "code_git_sha": code_sha,
            "feature_schema_hash": schema_hash, "coverage": coverage}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bank an OPS-20 walk-forward table.")
    parser.add_argument("--family", default="nhl_saves", choices=["nhl_saves"])
    parser.add_argument("--out", required=True, help="Bank root directory")
    parser.add_argument("--from", dest="from_day", default="2026-11-02")
    parser.add_argument("--to", dest="to_day", default="2026-11-27")
    parser.add_argument("--all-rows-root", default="~/workspace/mod03-allrows-backfill")
    parser.add_argument("--no-board", action="store_true")
    parser.add_argument("--force", action="store_true", help="Rebuild an existing partition in place")
    args = parser.parse_args(argv)
    result = build_nhl_saves(args)
    print(json.dumps(result, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
