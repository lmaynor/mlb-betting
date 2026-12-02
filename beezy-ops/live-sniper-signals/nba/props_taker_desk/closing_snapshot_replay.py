#!/usr/bin/env python3
"""Offline design-check replay for closing_snapshot capture.

Question answered: had ClosingTracker been live in the desk for the
Nov 30 (Slate 1) and Dec 1 (Slate 2) slates, how many of the 36
known [0.40, 0.48) band candidates (BAND-CLV-2026-12-02.md) WOULD
have received a CLOSING snapshot?

Method (design check on logged data, NOT a claim of real captures):
  * Candidates are reconstructed from verification_audit.jsonl
    exactly as BAND-CLV did: EXCLUDED_OVER_BAND rows, p_blend_side
    in [0.40, 0.48), net edge = p_blend - ask - taker_fee(ask,1,1)
    >= +2.5c, best evaluation per ticker. The reconstruction is
    validated by its count (36; 13 + 23) before any tape is read.
  * Per-game scheduled tips come from the audit itself
    (ts + pre_tip_s, constant within a game; WASCHA from the ESPN
    scheduled start 2026-12-01T00:00Z, as in BAND-CLV).
  * The "would-be touch" is the desk's OWN banked book tape
    (props_taker_books.jsonl): the last banked row for the ticker
    at or before tip + GRACE_S, flagged by closing_snapshot.classify.
    Every banked row was polled while ESPN reported the game "pre"
    (the desk polls nothing else), so the grace basis holds in
    replay exactly as it would live.
  * Known replay bias: the live tracker uses the in-memory touch
    from the final pregame cycle (<= ~60s before tip), while the
    tape banks rows only on change or a 120s heartbeat. Replay
    therefore understates freshness, not coverage: a ticker whose
    last banked row is minutes pre-tip would live have had a
    fresher touch with the same CLOSING flag.

Output: closing_snapshot_replay_output.json + a printed table.
Read-only: this script writes nothing but its own output file.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

DESK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DESK_DIR))
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")

import closing_snapshot as CS  # noqa: E402
from mlb.execution.kalshi.fees import taker_fee  # noqa: E402

AUDIT_PATH = DESK_DIR / "verification_audit.jsonl"
TAPE_PATH = DESK_DIR / "props_taker_books.jsonl"
OUT_PATH = DESK_DIR / "closing_snapshot_replay_output.json"
# WASCHA had no pre_tip_s audit rows; BAND-CLV took its scheduled
# start from the ESPN events tape: Mon Nov 30, 7:00 PM EST = 00:00Z.
WASCHA_TIP_FALLBACK = datetime(2026, 12, 1, 0, 0,
                               tzinfo=timezone.utc).timestamp()


def book_touch(ob: dict):
    """Same semantics as desk.book_touch (kept local so the replay
    does not import the desk's heavy module graph)."""
    def best(levels):
        vals = [(float(p), float(q)) for p, q in (levels or []) if float(q) > 0]
        return max(vals) if vals else (float("nan"), 0.0)
    yb, yb_q = best(ob.get("yes_dollars"))
    nb, nb_q = best(ob.get("no_dollars"))
    yes_bid = yb if math.isfinite(yb) else float("nan")
    yes_ask = (1.0 - nb) if math.isfinite(nb) else float("nan")
    return yes_bid, yes_ask, nb_q, yb_q


def reconstruct_candidates() -> tuple[dict, dict]:
    """Returns ({ticker: candidate}, {game: tip_ts})."""
    tips: dict[str, list[float]] = {}
    best: dict[str, dict] = {}
    with open(AUDIT_PATH, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("pre_tip_s") is not None and r.get("game"):
                tips.setdefault(r["game"], []).append(
                    float(r["ts"]) + float(r["pre_tip_s"]))
            if r.get("outcome") != "EXCLUDED_OVER_BAND":
                continue
            p_blend = r.get("p_blend_side")
            ask = (r.get("candidate") or {}).get("ask_side")
            if p_blend is None or ask is None:
                continue
            if not (0.40 <= p_blend < 0.48):
                continue
            net = p_blend - ask - taker_fee(ask, 1, 1.0)
            if net < 0.025:
                continue
            tk = r["ticker"]
            cur = best.get(tk)
            if cur is None or net > cur["net_edge"]:
                best[tk] = {"ticker": tk, "game": r.get("game"),
                            "player": r.get("player"),
                            "strike": r.get("strike"),
                            "date": r.get("date"), "eval_ask": ask,
                            "net_edge": net,
                            "audit_id": r.get("audit_id")}
    tip_ts = {g: sorted(v)[len(v) // 2] for g, v in tips.items()}
    tip_ts.setdefault("WASCHA", WASCHA_TIP_FALLBACK)
    return best, tip_ts


def main() -> int:
    candidates, tip_ts = reconstruct_candidates()
    by_slate = {}
    for c in candidates.values():
        by_slate[c["date"]] = by_slate.get(c["date"], 0) + 1
    print(f"reconstructed candidates: {len(candidates)} "
          f"(by slate date: {by_slate})")
    assert len(candidates) == 36, "reconstruction must match BAND-CLV's 36"

    wanted = set(candidates)
    rows_by_tk: dict[str, list[dict]] = {tk: [] for tk in wanted}
    with open(TAPE_PATH, encoding="utf-8") as f:
        for line in f:
            # cheap substring pre-filter before json parsing
            if '"KXNBAREB' not in line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get("tk")
            if tk in wanted:
                rows_by_tk[tk].append(r)

    results = []
    counts = {CS.FLAG_CLOSING: 0, CS.FLAG_STALE: 0, CS.FLAG_NO_TOUCH: 0}
    for tk in sorted(candidates):
        c = candidates[tk]
        tip = tip_ts.get(c["game"])
        rows = sorted(rows_by_tk[tk], key=lambda r: r["t"])
        eligible = [r for r in rows if tip is not None
                    and r["t"] <= tip + CS.GRACE_S]
        if eligible:
            last = eligible[-1]
            flag, basis = CS.classify(last["t"], tip)
            yb, ya, d_yes, d_no = book_touch(last.get("ob") or {})
            snap = {"snapshot_ts": last["t"],
                    "snapshot_lag_s": round(last["t"] - tip, 1),
                    "yes_bid": yb if math.isfinite(yb) else None,
                    "yes_ask": ya if math.isfinite(ya) else None,
                    "depth_at_yes_ask_cts": d_yes,
                    "depth_at_no_ask_cts": d_no,
                    "n_tape_rows": len(rows),
                    "first_tape_lag_s": round(rows[0]["t"] - tip, 1)}
        else:
            flag, basis = (CS.FLAG_NO_TOUCH, "no_tape_row_at_or_before_tip+grace") \
                if not rows else (CS.FLAG_STALE, "first_tape_row_after_grace")
            snap = {"snapshot_ts": None, "snapshot_lag_s": None,
                    "yes_bid": None, "yes_ask": None,
                    "n_tape_rows": len(rows),
                    "first_tape_lag_s": (round(rows[0]["t"] - tip, 1)
                                         if rows and tip else None)}
        counts[flag] += 1
        results.append({**c, "net_edge_c": round(c["net_edge"] * 100, 1),
                        "tip_ts": tip, "flag": flag, "flag_basis": basis,
                        **snap})
        print(f"{c['date']} {c['player']:<28} {tk:<52} "
              f"edge {c['net_edge'] * 100:+5.1f}c  {flag:<12} "
              f"lag {snap['snapshot_lag_s']}")

    lags = sorted(-r["snapshot_lag_s"] for r in results
                  if r["snapshot_lag_s"] is not None)
    bands = {"<=5min": sum(1 for x in lags if x <= 300),
             "<=30min": sum(1 for x in lags if x <= 1800),
             "<=60min": sum(1 for x in lags if x <= 3600),
             ">60min": sum(1 for x in lags if x > 3600)}
    summary = {"candidates": len(candidates), "by_slate": by_slate,
               "counts": counts, "grace_s": CS.GRACE_S,
               "touch_age_at_tip_bands": bands,
               "median_touch_age_s": lags[len(lags) // 2] if lags else None,
               "results": results}
    OUT_PATH.write_text(json.dumps(summary, indent=1))
    print(f"\nWOULD-BE CLOSING: {counts[CS.FLAG_CLOSING]} / {len(candidates)} "
          f"(STALE_INPLAY {counts[CS.FLAG_STALE]}, "
          f"NO_TOUCH {counts[CS.FLAG_NO_TOUCH]})")
    print(f"touch age at tip (of CLOSING rows): {bands}, "
          f"median {summary['median_touch_age_s']}s")
    print(f"wrote {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
