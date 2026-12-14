"""Placement-time price re-verification (OPS-110 arbitrage guards, Dec 14 2026, gap B).

Placement has always validated a slip against the STORED board with zero tolerance -- but the stored board is
assembled per market from different sources at different times (an ESPN/DraftKings base, a BestBook overwrite on
a 20-minute cadence, a ParlayAPI seed up to 6 hours old), and a pregame quote stayed acceptable for 30 minutes.
After a real-world move the contest kept selling the old line, and a player could bet the stale side here and
hedge it at a real book (the Dec 14 odds-source audit, gap B).

The guard: at placement, every PREGAME leg whose stored quote is older than FRESH_AGE_S (5 minutes) is
re-verified against a fresh pull of the pricing sources for that game, in the refresh cycle's own supersession
order -- ESPN base, then BestBook, then the ParlayAPI seed when the leg is still unverified -- with each pull
scoped to the one game. The pulls write through the same store path the scheduled passes use, so the board the
slip is then validated against IS the fresh pull: a moved price refuses with the existing PRICE_CHANGED (the
validation's exact match against the refreshed quote), an unchanged price is accepted at the stored price
(which the pull just re-posted), and a leg no pull could re-verify refuses with QUOTE_STALE rather than being
accepted stale. In-play legs are untouched: live-source quotes keep their 90-second rule in validate_slip.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta
from typing import Callable

from contest import bestbook, parlayseed, refresh as refresh_mod, store
from contest.slips import LIVE_QUOTE_SOURCES, SlipError, parse_ts

log = logging.getLogger("contest.freshness")

FRESH_AGE_S = 300        # a pregame quote older than 5 minutes at placement triggers a fresh pull


def stale_legs(legs, board, now: datetime) -> dict[int, list]:
    """{game_id: [legs]} for the legs whose stored quote is a pregame quote older than FRESH_AGE_S. A leg with
    no quote at all is not stale (validate_slip refuses it NO_QUOTE); a live-source quote is not stale (the
    in-play rules own it)."""
    out: dict[int, list] = {}
    for leg in legs:
        q = board.get((leg.game_id, leg.market, leg.side))
        if q is None or q.source in LIVE_QUOTE_SOURCES:
            continue
        if (now - q.fetched_at).total_seconds() > FRESH_AGE_S:
            out.setdefault(leg.game_id, []).append(leg)
    return out


def _espn_pull(engine, contest: dict, game: dict, now: datetime, http: Callable | None = None) -> None:
    """Fresh ESPN/DraftKings base quotes for ONE game (the game's own event only: no slate upserts, no settling).
    Best-effort like the passes: any failure leaves the stored quote standing and the caller's freshness check
    decides."""
    try:
        commence = game["commence_time"]
        if isinstance(commence, str):
            commence = parse_ts(commence)
        events = refresh_mod.fetch_events(contest["rules"].sport, commence - timedelta(days=1),
                                          commence + timedelta(days=1), http or refresh_mod.http_json)
        ev = next((e for e in events if e.get("espn_id") == str(game.get("espn_event_id"))), None)
        if ev is None or ev["status"] != "scheduled" or not ev.get("odds"):
            return
        from contest.sync import quotes_from_odds_marked
        q, adjusted = quotes_from_odds_marked(ev["odds"], now)
        if not q:
            return
        base = f"espn:{ev['odds'].get('provider') or 'unknown'}"
        plain = {k: v for k, v in q.items() if k not in adjusted}
        floored = {k: v for k, v in q.items() if k in adjusted}
        if plain:
            store.write_quotes(engine, game["id"], plain, now, source=base)
        if floored:
            store.write_quotes(engine, game["id"], floored, now, source=f"{base}+floored")
    except Exception:                                      # noqa: BLE001 - a dead feed leaves the stored quote
        log.exception("freshness: ESPN pull failed for game %s", game.get("id"))


def _bestbook_pull(engine, contest: dict, game: dict, now: datetime, events: list[dict] | None,
                   http: Callable | None = None, api_key: str | None = None) -> list[dict] | None:
    """Fresh BestBook quotes for ONE game. Returns the league events (fetched at most once per reverify call,
    threaded through by the caller), or the input when the pull could not run."""
    try:
        league = bestbook.LEAGUES.get(contest["rules"].sport)
        if league is None:
            return events
        if http is None:
            key = api_key if api_key is not None else os.environ.get("BESTBOOK_KEY")
            if not key:
                return events
            http = bestbook._default_http(key)
        if events is None:
            events = bestbook.fetch_events(league, http)
        ev = bestbook.match_event(game, events)
        if ev is None:
            return events                                  # the pull ran; BestBook does not carry this game
        sides = bestbook.team_sides(game, ev)
        if sides is None:
            return events
        lines = bestbook.fetch_lines(str(ev["id"]), http)
        q, adjusted = bestbook.quotes_from_lines_marked(lines, sides, now)
        if q:
            bestbook._write_marked(engine, game["id"], q, adjusted, now, "bestbook")
    except Exception:                                      # noqa: BLE001 - a dead feed leaves the stored quote
        log.exception("freshness: BestBook pull failed for game %s", game.get("id"))
    return events


def _seed_pull(engine, contest: dict, game: dict, now: datetime, events: list[dict] | None, board,
               http: Callable | None = None, api_key: str | None = None) -> list[dict] | None:
    """Fresh ParlayAPI seed quotes for ONE game, under the pass's own rule (never over a BestBook market).
    Returns the sport's events (fetched at most once per reverify call), or the input when it could not run."""
    try:
        sport_key = parlayseed.SPORTS.get(contest["rules"].sport)
        if sport_key is None:
            return events
        if http is None:
            key = api_key if api_key is not None else os.environ.get("PARLAY_API_KEY")
            if not key:
                return events
            http = parlayseed._default_http(key)
        if events is None:
            events = parlayseed.fetch_odds(sport_key, http)
        ev = parlayseed.match_event(game, events)
        if ev is None:
            return events                                  # the pull ran; the seed does not carry this game
        q, adjusted = parlayseed.quotes_from_event_marked(game, ev, now)
        write = {}
        for (market, side), quote in q.items():
            cur = board.get((game["id"], market, side))
            if cur is not None and parlayseed._is_bestbook(cur.source):
                continue                                   # BestBook supersedes the seed, always
            write[(market, side)] = quote
        if write:
            plain = {k: v for k, v in write.items() if k not in adjusted}
            floored = {k: v for k, v in write.items() if k in adjusted}
            if plain:
                store.write_quotes(engine, game["id"], plain, now, source=parlayseed.SOURCE)
            if floored:
                store.write_quotes(engine, game["id"], floored, now, source=f"{parlayseed.SOURCE}+floored")
    except Exception:                                      # noqa: BLE001 - a dead feed leaves the stored quote
        log.exception("freshness: ParlayAPI pull failed for game %s", game.get("id"))
    return events


def reverify(engine, contest: dict, legs, board, now: datetime, *, espn_http: Callable | None = None,
             bb_http: Callable | None = None, bb_api_key: str | None = None,
             seed_http: Callable | None = None, seed_api_key: str | None = None):
    """Re-verify every stale pregame leg's game against a fresh pull and return the board to validate against
    (the refreshed stored board). Raises SlipError QUOTE_STALE when a stale leg's quote is still not fresh after
    the pulls: a price that cannot be re-verified is refused, never accepted stale."""
    stale = stale_legs(legs, board, now)
    if not stale:
        return board
    games = {g["id"]: g for g in store.games_of(engine, contest["id"])}
    bb_events: list[dict] | None = None
    seed_events: list[dict] | None = None
    for gid, game_legs in stale.items():
        game = games.get(gid)
        if game is None:
            continue                                       # validate_slip refuses it NO_GAME
        _espn_pull(engine, contest, game, now, http=espn_http)
        bb_events = _bestbook_pull(engine, contest, game, now, bb_events, http=bb_http, api_key=bb_api_key)
        mid = store.load_board(engine, contest["id"])
        still_stale = [l for l in game_legs
                       if mid.get((gid, l.market, l.side)) is None
                       or (now - mid[(gid, l.market, l.side)].fetched_at).total_seconds() > FRESH_AGE_S]
        if still_stale:
            seed_events = _seed_pull(engine, contest, game, now, seed_events, mid, http=seed_http, api_key=seed_api_key)
    board = store.load_board(engine, contest["id"])
    for gid, game_legs in stale.items():
        for leg in game_legs:
            q = board.get((gid, leg.market, leg.side))
            if q is None or (now - q.fetched_at).total_seconds() > FRESH_AGE_S:
                raise SlipError("QUOTE_STALE", "the price could not be re-verified against a fresh pull; refresh the board")
    return board
