"""Fetch an NBA odds snapshot and land it in GCS.

Manual / CLI only -- NO scheduler yet. Odds are only useful in-season alongside a
model, so we do not burn a metered API on an offseason cron. Wire a scheduler
when an NBA model goes live.

Provider (env NBA_ODDS_PROVIDER or --provider; default "bestbook"):
  - "bestbook":   BestBook API (mlb_core.odds.bestbook_api), adapted to The
                  Odds API shape (mlb_core.odds.bestbook_adapter) so the
                  extract/flatten path below is unchanged. Flat subscription,
                  no credits. BestBook's NBA catalog was verified live
                  2026-11-30 for every market this tool serves (moneyline /
                  spread / total + the five ODDS_PROP_MARKETS player types).
  - "theoddsapi": legacy The Odds API client. Kept selectable as a fallback
                  only -- the owner ruled The Odds API off the table
                  2026-11-27, and its free tier is 500 requests/month. Its
                  result rows carry credits_remaining; BestBook rows carry
                  credits_remaining=None (there is no credit pool).

Writes (identical for both providers):
  NBA/odds/raw/{date}/{kind}_{HHMM}.json   raw API payloads (game_lines | props)
  NBA/odds/{date}/{kind}_{HHMM}.csv        flattened rows (best-book for props)
  NBA/odds/latest.json                     pointer to the most recent snapshot

Run (from Cloud Run / anywhere the API is reachable):
    BESTBOOK_API_KEY=... \
        python3 -m nba.odds.snapshot --kind game_lines
    BESTBOOK_API_KEY=... \
        python3 -m nba.odds.snapshot --kind props --max-events 6
    # legacy fallback:
    THE_ODDS_API_KEY=... \
        python3 -m nba.odds.snapshot --kind game_lines --provider theoddsapi
"""
import argparse
import json
import logging
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from mlb_core import storage
from nba.config import (ODDS_LATEST, ODDS_PROP_MARKETS, TIMEZONE,
                        odds_csv_key, odds_raw_key)
from nba.odds import extract
from nba.odds.theoddsapi import OddsApiClient

logger = logging.getLogger(__name__)

_BESTBOOK_GAME_TYPES = ["moneyline", "spread", "total"]


def _resolve_provider(provider: str = None, client=None) -> str:
    """An explicitly-passed OddsApiClient always means the legacy path
    (existing callers/tests); otherwise the provider argument, then
    NBA_ODDS_PROVIDER, then the default "bestbook"."""
    if client is not None:
        return "theoddsapi"
    return (provider or os.environ.get("NBA_ODDS_PROVIDER")
            or "bestbook").lower()


def _bestbook_fetch(kind: str, max_events: int = None):
    """BestBook board -> (The-Odds-API-shaped objects, raw payloads).

    game_lines: one adapted game event per board event. props: one
    adapted props object per board event (capped at max_events). Raw
    payloads are the API's own lines responses, banked verbatim."""
    from mlb_core.odds import bestbook_adapter as BA
    from mlb_core.odds.bestbook_api import BestBookApiClient

    types = _BESTBOOK_GAME_TYPES if kind == "game_lines" else list(ODDS_PROP_MARKETS)
    client = BestBookApiClient()
    board = client.events("nba")
    if max_events:
        board = board[:max_events]
    objects, raw = [], []
    for ev in board or []:
        payload = client.event_lines(ev["id"], types=types)
        raw.append(payload)
        game_ev, props_ev = BA.lines_payload_to_events(payload)
        objects.append(game_ev if kind == "game_lines" else props_ev)
    return objects, raw


def _now():
    et = datetime.now(ZoneInfo(TIMEZONE))
    return et.date().isoformat(), et.strftime("%H%M")


def _write_latest(payload: dict):
    payload = dict(payload)
    payload["timestamp"] = datetime.now(timezone.utc).isoformat()
    storage.write_bytes(json.dumps(payload, default=str).encode(), ODDS_LATEST)


def snapshot_game_lines(client: OddsApiClient = None, provider: str = None) -> dict:
    provider = _resolve_provider(provider, client)
    date, hhmm = _now()
    if provider == "bestbook":
        events, raw = _bestbook_fetch("game_lines")
        storage.write_bytes(json.dumps(raw).encode(), odds_raw_key(date, "game_lines", hhmm))
        credits = None
    else:
        client = client or OddsApiClient()
        events = client.get_game_lines()
        storage.write_bytes(json.dumps(events).encode(), odds_raw_key(date, "game_lines", hhmm))
        credits = client.credits_remaining
    rows = extract.flatten_game_lines(events)
    if rows:
        storage.write_csv(pd.DataFrame(rows), odds_csv_key(date, "game_lines", hhmm))
    result = {"kind": "game_lines", "date": date, "hhmm": hhmm,
              "events": len(events), "rows": len(rows),
              "credits_remaining": credits, "provider": provider}
    _write_latest(result)
    logger.info("game_lines snapshot: %s", result)
    return result


def snapshot_props(client: OddsApiClient = None, max_events: int = None,
                   provider: str = None) -> dict:
    provider = _resolve_provider(provider, client)
    date, hhmm = _now()
    if provider == "bestbook":
        raw_objs, raw = _bestbook_fetch("props", max_events=max_events)
        all_rows = []
        for obj in raw_objs:
            all_rows.extend(extract.flatten_player_props(obj))
        storage.write_bytes(json.dumps(raw).encode(), odds_raw_key(date, "props", hhmm))
        credits = None
    else:
        client = client or OddsApiClient()
        events = client.get_events()
        if max_events:
            events = events[:max_events]
        raw_objs, all_rows = [], []
        for ev in events:
            obj = client.get_event_player_props(ev["id"])
            if not obj:
                continue
            raw_objs.append(obj)
            all_rows.extend(extract.flatten_player_props(obj))
        storage.write_bytes(json.dumps(raw_objs).encode(), odds_raw_key(date, "props", hhmm))
        credits = client.credits_remaining
    best = extract.best_book_props(all_rows)
    if best:
        storage.write_csv(pd.DataFrame(best), odds_csv_key(date, "props", hhmm))
    result = {"kind": "props", "date": date, "hhmm": hhmm,
              "events_priced": len(raw_objs), "prop_rows": len(all_rows),
              "best_book_rows": len(best), "credits_remaining": credits,
              "provider": provider}
    _write_latest(result)
    logger.info("props snapshot: %s", result)
    return result


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["game_lines", "props"], default="game_lines")
    ap.add_argument("--max-events", type=int, default=None,
                    help="cap props events (each costs 1 credit on the legacy provider)")
    ap.add_argument("--provider", choices=["bestbook", "theoddsapi"], default=None,
                    help="default: NBA_ODDS_PROVIDER env, else bestbook")
    args = ap.parse_args()
    if args.kind == "game_lines":
        snapshot_game_lines(provider=args.provider)
    else:
        snapshot_props(max_events=args.max_events, provider=args.provider)


if __name__ == "__main__":
    main()
