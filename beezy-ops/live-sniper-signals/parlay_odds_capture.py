#!/usr/bin/env python3
"""ParlayAPI ODDS capture for LVCLE (SNF, Nov 29 2026) — MAK-05 add-on.

Owner clarification (Nov 29, 6:44 PM CT): the ParlayAPI piece wanted
for this game is ODDS capture, not play-by-play (the PBP SSE stream
was already proven to deliver no per-play frames; not revisited).

Polls GET /v1/sports/americanfootball_nfl/odds for the single event
(Las Vegas Raiders @ Cleveland Browns) with markets=h2h,spreads,totals
and regions=us. Published credit cost (api.parlay-api.com/docs,
checked 2026-11-29): markets x regions = 3 credits per call. Cadence
60s -> ~3 credits/min -> projected ~615 credits for the full game,
against a Pro tier of 100,000 credits/mo (25 spent earlier today).

Every call is logged to parlay_usage.jsonl in the measurement dir, in
the same format parlay_capture.py uses. Odds rows are banked to
parlay_odds.jsonl in this dir, one row per book x market x outcome,
each stamped with our UTC receive time, so the tape joins tick-by-tick
against the Kalshi LVCLE book tape (kalshi_books.jsonl /
kalshi_snapshots.jsonl / spread_total_books.jsonl) for the post-game
staleness comparison. Prices are per-book (the /odds response carries
a bookmakers[] array); the raw American price is stored verbatim plus
its raw implied probability (not devigged).

The API key comes from the PARLAY_API_KEY environment variable
(populated from GCP Secret Manager by run_parlay_odds.sh); it is never
written to disk by this script. PAPER/MEASUREMENT ONLY: no orders.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone

import requests

BASE = "https://parlay-api.com"
SPORT = "americanfootball_nfl"
MEAS_DIR = "/home/hatch/workspace/beezy/live-odds-measurement"
OUT_PATH = "/home/hatch/workspace/beezy/live-sniper-signals/parlay_odds.jsonl"
UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}

GAME_CODE = "LVCLE"
KALSHI_EVENT = "KXNFLGAME-26NOV29LVCLE"
HOME = "Cleveland Browns"
AWAY = "Las Vegas Raiders"
MARKETS = "h2h,spreads,totals"
CREDITS_PER_CALL = 3          # markets(3) x regions(1), published table
CADENCE_S = 60.0
# Anchored on the runner's verified epoch: 1796025600 = 2026-11-30
# 08:00 UTC. Game should end ~04:45Z; hard stop 05:40Z.
HARD_STOP_EPOCH = 1796017200    # 2026-11-30 05:40 UTC
GAME_OVER_EPOCH = 1796012100    # 2026-11-30 04:15 UTC: empties after
                                # this count toward the game-over exit


def _now():
    t = time.time()
    return t, datetime.fromtimestamp(t, timezone.utc).isoformat()


def _credit_headers(resp) -> dict:
    return {k: v for k, v in resp.headers.items()
            if "credit" in k.lower() or "ratelimit" in k.lower()
            or "x-usage" in k.lower() or "x-requests" in k.lower()
            or "x-markets" in k.lower()}


def _log_usage(kind: str, credits: int, extra: dict | None = None):
    t, ts = _now()
    row = {"t": t, "ts": ts, "kind": kind, "credits": credits}
    if extra:
        row.update(extra)
    with open(f"{MEAS_DIR}/parlay_usage.jsonl", "a") as f:
        f.write(json.dumps(row) + "\n")


def _implied(price) -> float | None:
    try:
        p = float(price)
    except (TypeError, ValueError):
        return None
    if p < 0:
        return round((-p) / ((-p) + 100.0), 6)
    if p > 0:
        return round(100.0 / (p + 100.0), 6)
    return None


def find_event(key: str) -> dict | None:
    r = requests.get(f"{BASE}/v1/sports/{SPORT}/events",
                     headers={"X-API-Key": key, **UA}, timeout=20)
    _log_usage("events_list", 0, {"status": r.status_code,
                                  "headers": _credit_headers(r)})
    if r.status_code != 200:
        print(f"[parlay-odds] events HTTP {r.status_code}: "
              f"{r.text[:200]}", flush=True)
        return None
    for ev in r.json():
        if ev.get("home_team") == HOME and ev.get("away_team") == AWAY:
            return ev
    return None


def poll_odds(key: str, event_id: str) -> tuple[int, list[dict]]:
    t0, ts0 = _now()
    r = requests.get(
        f"{BASE}/v1/sports/{SPORT}/odds",
        headers={"X-API-Key": key, **UA},
        params={"regions": "us", "markets": MARKETS,
                "eventIds": event_id, "oddsFormat": "american"},
        timeout=25)
    _log_usage("odds_event", CREDITS_PER_CALL,
               {"status": r.status_code, "headers": _credit_headers(r)})
    if r.status_code != 200:
        print(f"[parlay-odds] odds HTTP {r.status_code}: "
              f"{r.text[:200]}", flush=True)
        return r.status_code, []
    t, ts = _now()
    rows = []
    for ev in r.json():
        if ev.get("id") != event_id:
            continue
        for bk in ev.get("bookmakers", []):
            for mk in bk.get("markets", []):
                for oc in mk.get("outcomes", []):
                    rows.append({
                        "t": t, "ts": ts, "source": "parlayapi",
                        "event_id": ev.get("id"),
                        "canonical_event_id": ev.get("canonical_event_id"),
                        "game": GAME_CODE, "kalshi_event": KALSHI_EVENT,
                        "home_team": ev.get("home_team"),
                        "away_team": ev.get("away_team"),
                        "commence_time": ev.get("commence_time"),
                        "book": bk.get("key"),
                        "book_title": bk.get("title"),
                        "book_last_update": bk.get("last_update"),
                        "book_last_update_ms": bk.get("last_update_ms"),
                        "book_stale_seconds": bk.get("stale_seconds"),
                        "book_topped_up": bk.get("topped_up"),
                        "market": mk.get("key"),
                        "market_last_update": mk.get("last_update"),
                        "outcome": oc.get("name"),
                        "point": oc.get("point"),
                        "price_raw": oc.get("price"),
                        "price_format": "american",
                        "prob_implied": _implied(oc.get("price")),
                    })
    return 200, rows


def main() -> int:
    key = os.environ.get("PARLAY_API_KEY", "").strip()
    if not key:
        print("[parlay-odds] PARLAY_API_KEY not set", flush=True)
        return 2
    ev = find_event(key)
    if ev is None:
        print("[parlay-odds] LVCLE event not found in events list",
              flush=True)
        return 1
    event_id = ev["id"]
    print(f"[parlay-odds] event {event_id} "
          f"{ev.get('away_team')} @ {ev.get('home_team')} "
          f"commence {ev.get('commence_time')}", flush=True)
    out = open(OUT_PATH, "a")
    empty_streak = 0
    polls = 0
    while time.time() < HARD_STOP_EPOCH:
        cycle_start = time.time()
        try:
            status, rows = poll_odds(key, event_id)
        except Exception as e:  # noqa: BLE001
            print(f"[parlay-odds] poll failed: {e}", flush=True)
            status, rows = -1, []
        polls += 1
        if rows:
            empty_streak = 0
            for row in rows:
                out.write(json.dumps(row) + "\n")
            out.flush()
            if polls == 1 or polls % 10 == 0:
                books = sorted({r["book"] for r in rows})
                print(f"[parlay-odds] poll {polls}: {len(rows)} rows, "
                      f"books={books}", flush=True)
        else:
            if status == 200:
                empty_streak += 1
                # Event gone from the board after 04:15Z = game over.
                if empty_streak >= 3 and time.time() > GAME_OVER_EPOCH:
                    print("[parlay-odds] event off the board 3x after "
                          "04:15Z; game over, exiting clean", flush=True)
                    out.close()
                    return 0
            else:
                # transient error: brief backoff, supervisor handles
                # persistent failure via restart window
                if polls > 3 and status in (401, 403):
                    print("[parlay-odds] auth failure; exiting for "
                          "supervisor", flush=True)
                    out.close()
                    return 1
        dt = CADENCE_S - (time.time() - cycle_start)
        if dt > 0:
            time.sleep(dt)
    print("[parlay-odds] hard stop reached; exiting clean", flush=True)
    out.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
