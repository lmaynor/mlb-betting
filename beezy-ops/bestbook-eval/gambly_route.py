#!/usr/bin/env python3
"""Gambly best-price routing — the read path (consumer cutover,
Nov 30, 2026; see CUTOVER.md).

Gambly surfaces need, per game line, the best taker price per side
across every book we can see, fee-adjusted where the venue charges a
taker fee. This module is that read, nothing more: it never places,
holds, or submits anything.

Source hierarchy (owner direction, Nov 29, 2026):
  PRIMARY  BestBook, through bestbook_query's BoardState over the
           banked stream (the same state `bbq game` serves), ranked
           by bestbook_query.best_per_side (fee-adjusted decimal for
           exchanges: decimal x (1 - fee)).
  FALLBACK ParlayAPI's banked odds (live-sniper-signals/
           parlay_odds.jsonl), engaged automatically when BestBook
           cannot serve: stream bank dark (no append within
           FEED_DARK_S), game not on BestBook's board, or no game
           lines in state. ParlayAPI rows carry no taker-fee field,
           so fee_adj_decimal is null there and the source is named
           on every route row.

BestBook `size` is passed through in the primary output for display
only; it must not gate anything (semantics unproven).

Usage:
  gambly_route.py <our game code | bb event id> [--market moneyline|spread|total|all]
Output: one JSON object; top-level "source" names what served.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bestbook_query as bq  # noqa: E402

BB_STREAM = os.path.join(HERE, "bestbook_stream.jsonl")
FEED_DARK_S = 1800
GAME_LINE_TYPES = ("moneyline", "spread", "total")
PARLAY_BANK = os.path.expanduser(
    "~/workspace/beezy/live-sniper-signals/parlay_odds.jsonl")
PARLAY_MARKET = {"moneyline": "h2h", "spread": "spreads", "total": "totals"}
PARLAY_TAIL_BYTES = 16 * 1024 * 1024


def bestbook_routes(ref: str, markets: tuple[str, ...]) -> dict | None:
    entry = bq.resolve_game(ref)
    if not entry:
        return None
    st = bq.BoardState.load()
    evid = entry["bb_event_id"]
    lines = [ln for ln in st.lines.values()
             if ln.get("event") == evid
             and ln.get("type") in markets
             and ln.get("period") in ("full", None)]
    routes = []
    for ln in sorted(lines, key=lambda x: x["id"]):
        routes.append({
            "market": ln.get("type"), "line_id": ln["id"],
            "line": ln.get("line"), "team": ln.get("team"),
            "player": ln.get("player"), "source": "bestbook",
            "best": bq.best_per_side(ln),
        })
    return {"game": entry.get("our_code") or ref, "bb_event_id": evid,
            "kalshi_event": entry.get("kalshi_event"),
            "source": "bestbook", "routes": routes}


def _american_to_decimal(a: float) -> float:
    a = float(a)
    return 1.0 + (100.0 / abs(a) if a < 0 else a / 100.0)


def parlay_routes(game_code: str, markets: tuple[str, ...]) -> dict:
    """Best price per outcome from the ParlayAPI bank (game lines
    only; the bank carries h2h/spreads/totals, no props). Latest row
    per (market, outcome, point) wins; best = highest decimal."""
    want = {PARLAY_MARKET[m] for m in markets}
    latest: dict[tuple, dict] = {}
    if os.path.exists(PARLAY_BANK):
        size = os.path.getsize(PARLAY_BANK)
        with open(PARLAY_BANK, "rb") as f:
            f.seek(max(0, size - PARLAY_TAIL_BYTES))
            chunk = f.read().decode("utf-8", "ignore")
        for line in chunk.splitlines():
            if '"parlayapi"' not in line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("game") != game_code or r.get("market") not in want:
                continue
            key = (r["market"], r.get("outcome"), r.get("point"))
            prev = latest.get(key)
            if prev is None or r["t"] >= prev["t"]:
                latest[key] = r
    grouped: dict[tuple, dict] = {}
    for (market, outcome, point), r in latest.items():
        g = grouped.setdefault((market, point),
                               {"market": market, "point": point,
                                "source": "parlayapi_fallback",
                                "best": {}})
        dec = _american_to_decimal(r["price_raw"])
        cur = g["best"].get(outcome)
        if cur is None or dec > cur["decimal"]:
            g["best"][outcome] = {
                "book": r.get("book"), "american": r.get("price_raw"),
                "decimal": round(dec, 4), "fee": None,
                "fee_adj_decimal": None, "book_ts": r.get("book_last_update"),
            }
    return {"game": game_code, "source": "parlayapi_fallback",
            "routes": [grouped[k] for k in sorted(grouped, key=str)]}


def route(ref: str, markets: tuple[str, ...]) -> dict:
    dark = (not os.path.exists(BB_STREAM)
            or time.time() - os.path.getmtime(BB_STREAM) > FEED_DARK_S)
    if not dark:
        out = bestbook_routes(ref, markets)
        if out and out["routes"]:
            return out
        reason = ("game not on BestBook board" if out is None
                  else "no game lines in BestBook state")
    else:
        reason = "bestbook stream dark"
    out = parlay_routes(ref, markets)
    out["fallback_reason"] = reason
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ref", help="our game code (LVCLE) or BestBook event id")
    ap.add_argument("--market", default="all",
                    choices=("all",) + GAME_LINE_TYPES)
    a = ap.parse_args(argv)
    markets = GAME_LINE_TYPES if a.market == "all" else (a.market,)
    print(json.dumps(route(a.ref, markets), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
