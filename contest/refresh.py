"""The scheduled pass: fetch ESPN's scoreboard for a window of days and apply it to a contest (contest.sync). This is the only place
the contest talks to ESPN. One polite request per day in the window, each cached for nothing (the scheduler spaces the passes).

ESPN is an unofficial, undocumented feed (CONTEXT.md section 28 records the terms question): this is a private, invite-only,
play-money contest, requests identify themselves, and a failed day is skipped rather than retried hard.
"""
from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from typing import Callable

from contest import cadence, store
from contest.espn import parse_event
from contest.sync import sync_events

log = logging.getLogger("contest.refresh")

ESPN = "https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard"
PATHS = {"ncaaf": ("football/college-football", "80"), "ncaab": ("basketball/mens-college-basketball", "50")}
UA = "beezy-contest/1.0 (private play-money contest)"


def http_json(url: str, params: dict | None = None, attempts: int = 3) -> dict:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for i in range(attempts):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30))
        except (urllib.error.HTTPError, urllib.error.URLError):
            if i == attempts - 1:
                raise
            time.sleep(2 ** (i + 1))
    raise RuntimeError("unreachable")


def fetch_events(sport: str, start: datetime, end: datetime, http: Callable = http_json) -> list[dict]:
    """Every scoreboard event from `start` to `end` (UTC dates, inclusive), parsed. A day ESPN will not serve is skipped."""
    path, groups = PATHS[sport]
    out: dict[str, dict] = {}
    day = start.date()
    while day <= end.date():
        try:
            for e in (http(ESPN.format(path=path), {"dates": day.strftime("%Y%m%d"), "groups": groups, "limit": 400}).get("events") or []):
                ev = parse_event(e)
                if ev:
                    out[ev["espn_id"]] = ev
        except Exception:                                          # noqa: BLE001 - one dead day must not stop the pass
            pass
        day += timedelta(days=1)
    return list(out.values())


def _skipped(decision: dict) -> dict:
    """The pass result when the cadence gate holds this tick: no fetch, no sync, the decision reported in place of counts."""
    return {"games": 0, "quotes": 0, "settled_bets": 0, "voided_games": 0, "finals": 0, "errors": [],
            "fetched": 0, "skipped": True, "cadence": decision}


def refresh(engine, slug: str, now: datetime, include: str | None = None, days_back: int = 2, days_ahead: int = 14, http: Callable = http_json) -> dict:
    """Fetch the window [now - days_back, now + days_ahead] and sync it. `include` is an optional regex on the round label
    (e.g. "Bowl|Playoff|Championship") that keeps the contest to the games that belong in it."""
    c = store.contest_by_slug(engine, slug)
    if c is None:
        raise ValueError(f"no contest {slug!r}")
    decision = cadence.gate(engine, c, now, cadence.PASS_REFRESH)
    if not decision["due"]:
        return _skipped(decision)
    events = fetch_events(c["rules"].sport, now - timedelta(days=days_back), now + timedelta(days=days_ahead), http)
    rx = re.compile(include, re.I) if include else None
    res = sync_events(engine, c["id"], events, now, include=(lambda e: bool(rx.search(e["round"]))) if rx else (lambda e: True))
    res["fetched"] = len(events)
    res["cadence"] = decision
    return res


def halftime_refresh(engine, slug: str, now: datetime, include: str | None = None, http: Callable = http_json) -> dict:
    """The once-a-minute pass while games are on: re-read today's scoreboard (state, finals), and for any game at halftime fetch Kalshi,
    write its quotes and move its window (contest/halftime.py). Does nothing about halftime unless the contest's rule AND the
    CONTEST_HALFTIME_ENABLED environment switch are both on. Kalshi is only requested while some game is at halftime."""
    import os
    from contest import halftime
    c = store.contest_by_slug(engine, slug)
    if c is None:
        raise ValueError(f"no contest {slug!r}")
    decision = cadence.gate(engine, c, now, cadence.PASS_MINUTE)
    if not decision["due"]:
        return _skipped(decision)
    sport = c["rules"].sport
    events = fetch_events(sport, now - timedelta(days=1), now, http)
    rx = re.compile(include, re.I) if include else None
    events = [e for e in events if not rx or rx.search(e["round"])]
    res = sync_events(engine, c["id"], events, now)
    res["fetched"] = len(events)
    res["cadence"] = decision
    if decision["scope"] == "settlement":
        # A guard-forced pass (contest.cadence) does ESPN/state/settlement work only: pending bets never force
        # price pulls, so the Kalshi fetch, the halftime window, and both live price passes are skipped whole.
        res["prices"] = {"skipped": "settlement_scope"}
        return res
    on = (os.environ.get("CONTEST_HALFTIME_ENABLED") or "").strip().lower() not in ("", "0", "false", "off", "no")
    ht_on = on and c["rules"].halftime_enabled and sport in halftime.SERIES
    live_on = c["rules"].live_enabled and sport in halftime.SERIES
    at_half = [e for e in events if e.get("halftime")] if ht_on else []
    live_events = [e for e in events if e["status"] == "live"] if live_on else []
    kalshi = None
    if (ht_on and at_half) or (live_on and live_events):
        try:
            kalshi = halftime.fetch_kalshi(sport, http)
        except Exception:                                          # noqa: BLE001 - no Kalshi means no fresh quote, so a window closes by itself
            # Log-only rider (Dec 18, 2026): this swallow used to be silent, which is why the FAU game's missing
            # Kalshi spread/total quotes could not be attributed from the logs. The behavior is unchanged.
            log.exception("halftime_refresh: Kalshi fetch failed for %s (%s); Kalshi live/halftime quotes skipped this pass", slug, sport)
            kalshi = None
    if ht_on:
        res["halftime"] = {str(k): v for k, v in halftime.halftime_pass(engine, c["id"], events, kalshi, now).items()}
    if live_on and live_events and kalshi is not None:
        from contest import live
        res["live"] = live.live_pass(engine, c["id"], events, kalshi, now)
    if live_on and live_events:
        from contest import bestbook
        res["bestbook_live"] = bestbook.bestbook_live_pass(engine, c["id"], events, now)
    return res
