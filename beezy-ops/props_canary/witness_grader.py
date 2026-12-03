#!/usr/bin/env python3
"""Witness grader: live-model rows vs the validated panel.

Luc's Dec 2, 2026 decision: the desk's live probability source is
our own model; the validated next-day panel is demoted to a graded
witness, never a gate. This grader is that witness. For each slate,
once the validated panel lands (next morning), it joins the live
rows the desk actually consumed against the panel rows on
(kalshi_event, player) and compares probabilities at the live rows'
own listed strikes: the live side reads its stored strike_probs
curve; the panel side is repriced with the desk's own repricer
(desk_core.p_over_at_strike), exactly as the desk would price the
panel row at that strike.

Output: one JSON line per slate appended to witness_log.jsonl in
this folder (coverage both directions, mean and max absolute
probability delta, the largest disagreements named). It REPORTS
ONLY. Nothing in this file blocks, disables, gates, or feeds back
into the desk, the generator, or any sizing.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DESK_DIR = HERE.parent / "props_taker_desk"
sys.path.insert(0, str(DESK_DIR))
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")

import desk_core  # noqa: E402
from mlb_core.data.player_names import norm_name  # noqa: E402
from modeling.build1 import rebounds_shadow as RS  # noqa: E402

PHI_TABLE = RS.load_frozen_model_artifact(
    "/home/hatch/workspace/mlb-betting-modeling/docs/analysis/"
    "modeling_build1/rebounds_shadow_model_20261128.json")["phi_table"]


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def default_panel_path(day: str) -> Path:
    p = DESK_DIR / "probs" / f"probabilities_{day}.jsonl"
    if p.exists():
        return p
    return DESK_DIR / "bridge" / "validated_tmp" / f"probabilities_{day}.jsonl"


def grade(day: str, live_path: Path, panel_path: Path) -> dict:
    live = _read(live_path)
    panel = _read(panel_path)
    panel_idx = {(r.get("kalshi_event"), norm_name(str(r.get("player") or ""))): r
                 for r in panel}
    live_keys = {(r.get("kalshi_event"), norm_name(str(r.get("player") or "")))
                 for r in live}
    deltas: list[tuple[float, str, float]] = []
    n_points = 0
    for r in live:
        key = (r.get("kalshi_event"), norm_name(str(r.get("player") or "")))
        prow = panel_idx.get(key)
        if prow is None:
            continue
        for s_str, p_live in (r.get("strike_probs") or {}).items():
            strike = float(s_str)
            p_panel = desk_core.p_over_at_strike(prow, strike, PHI_TABLE)
            deltas.append((abs(float(p_live) - p_panel),
                           f"{r.get('player')}@{key[0]}", strike))
            n_points += 1
    deltas.sort(reverse=True)
    absd = [d[0] for d in deltas]
    return {
        "date": day,
        "graded_utc": datetime.now(timezone.utc).isoformat(),
        "live_rows": len(live),
        "panel_rows": len(panel),
        "matched_player_games": sum(
            1 for r in live
            if (r.get("kalshi_event"),
                norm_name(str(r.get("player") or ""))) in panel_idx),
        "live_only_player_games": sum(
            1 for r in live
            if (r.get("kalshi_event"),
                norm_name(str(r.get("player") or ""))) not in panel_idx),
        "panel_only_player_games": sum(
            1 for k in panel_idx if k not in live_keys),
        "strike_points_compared": n_points,
        "mean_abs_dp": round(sum(absd) / len(absd), 6) if absd else None,
        "max_abs_dp": round(absd[0], 6) if absd else None,
        "largest": [{"player_game": name, "strike": s,
                     "abs_dp": round(d, 4)}
                    for d, name, s in deltas[:5]],
        "live_path": str(live_path),
        "panel_path": str(panel_path),
        "note": "witness only; never a gate",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Live-model witness grader.")
    ap.add_argument("--date", required=True)
    ap.add_argument("--live-path", type=Path, default=None)
    ap.add_argument("--panel-path", type=Path, default=None)
    ap.add_argument("--log", type=Path, default=HERE / "witness_log.jsonl")
    args = ap.parse_args(argv)
    live_path = args.live_path or (HERE / "live_probs"
                                   / f"probabilities_live_{args.date}.jsonl")
    panel_path = args.panel_path or default_panel_path(args.date)
    result = grade(args.date, live_path, panel_path)
    with args.log.open("a") as fh:
        fh.write(json.dumps(result) + "\n")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
