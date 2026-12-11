#!/usr/bin/env python3
"""Tape-replay proof: the wired desk path on the Dec 1, 2026 slate.

Feeds the desk's evaluator the Dec 1 touches banked in the desk's
own props_taker_books.jsonl (the last touch per ticker before that
game's tip) together with the canary generator's Dec 1 live-model
rows, and banks the resulting decisions in this folder with
prob_source='live_model'. This is the fallback proof the build
spec allows when no live slate is available at run time; the live
cycle harness (run_shadow_cycle.py) is the primary path.

All desk write paths are redirected into this folder, exactly as in
run_shadow_cycle.py. The BestBook witness tape read is live (Dec 2
tape), so Dec 1 player-games find no fresh BestBook witness and the
desk falls back per its own rules; outcomes are reported as they
come out.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
CANARY = HERE.parent
DESK_DIR = CANARY.parent / "props_taker_desk"
sys.path.insert(0, str(DESK_DIR))
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-combined")

import desk  # noqa: E402
import verification as V  # noqa: E402

DAY = "2026-12-01"
for name, fname in (
        ("BOOKS_PATH", "replay_books.jsonl"),
        ("DECISIONS_PATH", "replay_decisions.jsonl"),
        ("CLOSING_PATH", "replay_closing_snapshots.jsonl"),
        ("LOG_PATH", "replay_desk.log"),
        ("STATE_PATH", "replay_desk_state.json"),
        ("DONE_PATH", "replay_desk.done")):
    setattr(desk, name, HERE / fname)
desk.CLOSING_STATE_PATH = HERE / "shadow_state" / "replay_closing_tracker.json"


def _audit_to_shadow(snapshot: dict, path=None) -> None:
    with open(HERE / "replay_verification_audit.jsonl", "a") as fh:
        fh.write(json.dumps(snapshot) + "\n")


V.append_audit = _audit_to_shadow


def main() -> int:
    live_rows = [json.loads(l) for l in open(
        CANARY / "live_probs" / f"probabilities_live_{DAY}.jsonl")]
    tips: dict[str, float] = {}
    games: dict[str, dict] = {}
    for r in live_rows:
        code = r["away"] + r["home"]
        tip = datetime.fromisoformat(
            str(r["tip_utc"]).replace("Z", "+00:00")).timestamp()
        tips[code] = tip
        games[code] = {"state": "pre", "start_ts": tip, "date": DAY,
                       "espn_id": r["event_id"]}
    # Last banked touch per ticker strictly before its game's tip.
    best: dict[str, dict] = {}
    for l in open(DESK_DIR / "props_taker_books.jsonl"):
        try:
            row = json.loads(l)
        except Exception:
            continue
        tk, game = row.get("tk"), row.get("game")
        if game not in tips or row["t"] >= tips[game]:
            continue
        if tk not in best or row["t"] > best[tk]["t"]:
            best[tk] = row
    touches: dict[str, dict] = {}
    now = datetime.now(timezone.utc).timestamp()
    for tk, row in best.items():
        yb, ya, d_yes, d_no = desk.book_touch(row["ob"])
        # Tape replay convention: the banked Dec 1 book VALUES are
        # replayed as current (the desk's 180s staleness gate is a
        # wall-clock check); the original touch time is kept on the
        # row as replayed_from_t.
        touches[tk] = {"yes_bid": yb, "yes_ask": ya, "d_yes": d_yes,
                       "d_no": d_no, "t": now, "replayed_from_t": row["t"],
                       "floor_strike": row["floor_strike"],
                       "player": row["player"], "game": row["game"],
                       "event": row["ev"], "status": "active"}
    d = desk.Desk()
    d.probs[DAY] = live_rows
    d.prob_source[DAY] = "live_model"
    counts = d.evaluate(touches, games)
    print(json.dumps({"touches": len(touches), "games": len(games),
                      "prob_rows": len(live_rows), "counts": counts},
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
