"""BestBook prices for a contest: the price-only companion to contest.refresh.

ESPN (contest.refresh / contest.sync) owns the slate: which games exist, the teams, the kickoff, the live state, and the
grading. This pass owns nothing but prices. For every game the contest already has, still scheduled and not yet kicked
off, it pulls the game's full-game spread / total / moneyline from BestBook's multi-book board, takes the best price
across books for each side of the main line, and stores the quotes through the same store path the ESPN pass uses
(store.write_quotes) with source "bestbook".

Board semantics (store.write_quotes): one quote per (game, market, side), so a BestBook pass replaces the ESPN quote on
every market it covers and leaves the ESPN quote standing on any market it does not. The main line is the ladder rung
whose cross-book median prices de-vig closest to a coin flip; the stored price per side is the best (highest)
American price any book posts at that rung. Only full-game markets feed the board; period markets and team totals
are ignored.

Matching is conservative by design: a BestBook event joins a contest game only when the date and BOTH team names agree
after canonicalization (contest.teamnames, the layer the ParlayAPI seed has always used: ESPN's shortDisplayName
abbreviations like "UConn" / "FAU" expand to BestBook's spelled-out "Connecticut" / "Florida Atlantic"). Anything
else is logged, reported in the result's `unmatched`, and skipped; a match is never
guessed. Dates are compared in both conventions (UTC and America/New_York), because an evening kickoff in the US falls
on the next UTC date while BestBook dates its events by the US day. Home/away orientation is NOT part of the match and
never taken from BestBook: the two feeds disagree on it for neutral-site games (for Army-Navy, Dec 12 2026, ESPN lists
Army as the home team and BestBook lists Navy). Orientation comes from the contest's own record, which is ESPN's, and
each BestBook price is mapped to a contest side through the team it was quoted for.

The API key comes from the BESTBOOK_KEY environment variable only (the same name the BestBook recorder's supervisor
uses); it travels as an Authorization header, never in a URL, never logged. A missing key or a dead feed makes the pass
a no-op with the reason in the result, mirroring the ESPN pass's discipline that a failed fetch is skipped, not fatal.
"""
from __future__ import annotations

import json
import logging
import os
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Callable
from zoneinfo import ZoneInfo

from contest import store
from contest.altlines import prob_to_american
from contest.odds import american_to_decimal
from contest.pricing import compose_pair
from contest.slips import Quote, parse_ts
from contest.teamnames import names_match

log = logging.getLogger("contest.bestbook")

API = "https://api.bestbook.app"
UA = "beezy-contest/1.0 (private play-money contest)"
LEAGUES = {"ncaaf": "cfb", "ncaab": "cbb"}   # contest sport -> BestBook league board
_ET = ZoneInfo("America/New_York")


# ------------------------------------------------------------------------------------------------------------ fetch

def _default_http(api_key: str) -> Callable[[str], object]:
    """GET a BestBook API path as parsed JSON, with the key as a header. Retries twice, like the ESPN pass."""
    def http(path: str):
        req = urllib.request.Request(API + path, headers={"User-Agent": UA, "Authorization": f"Bearer {api_key}"})
        for i in range(3):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return json.load(r)
            except (urllib.error.HTTPError, urllib.error.URLError):
                if i == 2:
                    raise
                time.sleep(2 ** (i + 1))
        raise RuntimeError("unreachable")
    return http


def fetch_events(league: str, http: Callable) -> list[dict]:
    d = http(f"/v2/events?league={urllib.parse.quote(league)}")
    if isinstance(d, list):
        return d
    return d.get("events") or d.get("data") or []


def fetch_lines(event_id: str, http: Callable) -> list[dict]:
    d = http(f"/v2/events/{urllib.parse.quote(event_id, safe='')}/lines")
    if isinstance(d, list):
        return d
    return d.get("lines") or d.get("data") or []


# ------------------------------------------------------------------------------------------------------------ matching
# Team-name agreement is the shared canonicalization layer (contest.teamnames, imported above as `names_match`):
# this matcher used to carry a private token-prefix rule with no alias table, which is why ESPN's "UConn" / "FAU"
# never matched BestBook's "Connecticut" / "Florida Atlantic" (the Dec 18, 2026 FAU game). The pair + date +
# start-window + uniqueness guards below are unchanged, so the wider name rule still cannot guess.

def _game_dates(commence: datetime) -> set[str]:
    return {commence.astimezone(timezone.utc).date().isoformat(),
            commence.astimezone(_ET).date().isoformat()}


def _event_date(ev: dict) -> str | None:
    if ev.get("date"):
        return str(ev["date"])[:10]
    if ev.get("start"):
        return str(ev["start"])[:10]
    parts = str(ev.get("id") or "").split(":")
    return parts[1] if len(parts) > 1 else None


def match_event(game: dict, events: list[dict]) -> dict | None:
    """The one BestBook event for a contest game, or None. The pair of team names (in either orientation) and the date
    must agree, and when the event carries a start time it must sit within 90 minutes of the contest kickoff (two
    games between the same teams on one day are told apart by their starts, never by a guess). Zero or 2+ candidates
    both mean no match."""
    commence = game["commence_time"]
    if isinstance(commence, str):
        commence = parse_ts(commence)
    dates = _game_dates(commence)
    pair = [game.get("away_team") or "", game.get("home_team") or ""]
    out = []
    for ev in events:
        if _event_date(ev) not in dates:
            continue
        names = [(ev.get("away") or {}).get("name") or "", (ev.get("home") or {}).get("name") or ""]
        if not all(any(names_match(p, n) for n in names) for p in pair):
            continue
        if ev.get("start"):
            try:
                start = parse_ts(str(ev["start"]))
            except ValueError:
                start = None
            if start is not None and abs((start - commence).total_seconds()) > 90 * 60:
                continue
        out.append(ev)
    return out[0] if len(out) == 1 else None


def team_sides(game: dict, ev: dict) -> dict[str, str] | None:
    """{BestBook team id: contest side} for a matched event, oriented by the CONTEST game's home/away names. None if a
    BestBook team matches neither contest team (cannot happen after match_event, and stays a skip if it ever did)."""
    out = {}
    for slot in ("away", "home"):
        team = ev.get(slot) or {}
        tid, name = team.get("id"), team.get("name") or ""
        if names_match(name, game.get("home_team") or ""):
            out[tid] = "home"
        elif names_match(name, game.get("away_team") or ""):
            out[tid] = "away"
        else:
            return None
    return out if len(out) == 2 else None


# ------------------------------------------------------------------------------------------------------------ pricing

def _with_american(prices: list[dict]) -> list[dict]:
    """The price list with `american` filled in wherever the feed omits it. BestBook v2 sends `american` only on
    sportsbook prices; exchange prices (Kalshi, ProphetX, Polymarket, Novig) carry `prob` alone, and every filter
    below keys on `american`, so an underived exchange price would silently drop out of the rung medians, the
    best-price picks, and the overround floor's pair pool. The derivation is the house one
    (contest.altlines.prob_to_american, nearest 5). A price that already carries `american` passes through
    untouched, so a v1-shaped payload behaves exactly as it did before v2."""
    out = []
    for p in prices:
        if p.get("american") is None and p.get("prob") is not None:
            prob = float(p["prob"])
            if 0.0 < prob < 1.0:
                p = {**p, "american": prob_to_american(prob)}
        out.append(p)
    return out


def _valid(prices: list[dict], side: str) -> list[int]:
    return [int(p["american"]) for p in prices
            if p.get("side") == side and p.get("american") is not None and abs(int(p["american"])) >= 100]


def _best(prices: list[dict], side: str) -> int | None:
    """The best price for the bettor: the highest decimal return among the books quoting this side."""
    vals = _valid(prices, side)
    return max(vals, key=lambda a: american_to_decimal(a)) if vals else None


def _main_rung(rows: list[dict]) -> dict | None:
    """The main line: the ladder rung whose cross-book median prices de-vig to the fairest coin flip. A rung counts
    only when BOTH sides carry a valid median price in coin-flip range (a rung priced like a near-certainty on both
    sides is a stale ladder artifact, not a market). Ties go to the rung with more prices."""
    best, best_key = None, None
    for r in rows:
        prices = r.get("prices") or []
        med = {}
        for side in ("yes", "no"):
            probs = [1 / float(american_to_decimal(a)) for a in _valid(prices, side)]
            med[side] = statistics.median(probs) if probs else None
        if med["yes"] is None or med["no"] is None:
            continue
        if not (0.25 <= med["yes"] <= 0.75 and 0.25 <= med["no"] <= 0.75):
            continue
        fair = med["yes"] / (med["yes"] + med["no"])
        key = (abs(fair - 0.5), -len(prices))
        if best_key is None or key < best_key:
            best, best_key = r, key
    return best


def _book_pairs(prices: list[dict]) -> list[tuple[int, int]]:
    """Every book's own (yes, no) pair among `prices`: the overround floor's fallback pool (contest.pricing)."""
    by_book: dict[object, dict[str, int]] = {}
    for p in prices:
        side, a = p.get("side"), p.get("american")
        if side not in ("yes", "no") or a is None or abs(int(a)) < 100:
            continue
        by_book.setdefault(p.get("book"), {})[side] = int(a)
    return [(v["yes"], v["no"]) for v in by_book.values() if "yes" in v and "no" in v]


def quotes_from_lines_marked(lines: list[dict], sides: dict[str, str], fetched_at: datetime) -> tuple[dict[tuple, Quote], set[tuple]]:
    """{(market, side): Quote} in the board's convention (see contest.sync.quotes_from_odds), from BestBook full-game
    lines for one event, plus the (market, side) keys the overround floor repaired (contest.pricing: the composed
    best-of-both pair is replaced by a single book's pair or a shade whenever it sums under the floor, so the board
    never posts a negative-overround pair). `sides` maps each BestBook team id to its CONTEST side ("home" / "away"),
    so every price lands on the side the contest means regardless of BestBook's own orientation. A market with no
    usable rung or a side with no valid price is simply absent."""
    out: dict[tuple, Quote] = {}
    adjusted: set[tuple] = set()
    full = [{**l, "prices": _with_american(l.get("prices") or [])}
            for l in lines if l.get("period") == "full"]
    other = {"home": "away", "away": "home"}

    def put(market: str, side_a: str, quote_a: Quote, side_b: str, quote_b: Quote) -> None:
        a, b, adj = compose_pair(quote_a.price, quote_b.price, _book_pairs_for(market))
        out[(market, side_a)] = Quote(quote_a.line, a, fetched_at)
        out[(market, side_b)] = Quote(quote_b.line, b, fetched_at)
        if adj:
            adjusted.update({(market, side_a), (market, side_b)})

    pair_prices: dict[str, list[dict]] = {}
    def _book_pairs_for(market: str) -> list[tuple[int, int]]:
        return _book_pairs(pair_prices.get(market) or [])

    spreads = [l for l in full if l.get("type") == "spread" and l.get("team") in sides]
    rung = _main_rung(spreads)
    if rung is not None:
        prices = rung.get("prices") or []
        yes, no = _best(prices, "yes"), _best(prices, "no")
        if yes is not None and no is not None:
            pair_prices["spread"] = prices
            side = sides[rung["team"]]
            line = float(rung["line"])
            put("spread", side, Quote(line, yes, fetched_at), other[side], Quote(-line, no, fetched_at))

    totals = [l for l in full if l.get("type") == "total"]
    rung = _main_rung(totals)
    if rung is not None:
        prices = rung.get("prices") or []
        over, under = _best(prices, "yes"), _best(prices, "no")
        if over is not None and under is not None:
            pair_prices["total"] = prices
            line = float(rung["line"])
            put("total", "over", Quote(line, over, fetched_at), "under", Quote(line, under, fetched_at))

    for l in full:
        if l.get("type") != "moneyline":
            continue
        yes_team = next((o.get("name") for o in l.get("outcomes") or [] if o.get("side") == "yes"), None)
        prices = l.get("prices") or []
        yes, no = _best(prices, "yes"), _best(prices, "no")
        if yes is None or no is None or yes_team not in sides:
            continue
        pair_prices["ml"] = prices
        side = sides[yes_team]
        put("ml", side, Quote(None, yes, fetched_at), other[side], Quote(None, no, fetched_at))
    return out, adjusted


def quotes_from_lines(lines: list[dict], sides: dict[str, str], fetched_at: datetime) -> dict[tuple, Quote]:
    return quotes_from_lines_marked(lines, sides, fetched_at)[0]


def _write_marked(engine, game_id: int, quotes: dict[tuple, Quote], adjusted: set[tuple], now: datetime, source: str) -> int:
    """Write one game's composed quotes, stamping the floor-repaired ones "<source>+floored" (contest.pricing).
    Returns how many quotes were repaired."""
    plain = {k: v for k, v in quotes.items() if k not in adjusted}
    floored = {k: v for k, v in quotes.items() if k in adjusted}
    if plain:
        store.write_quotes(engine, game_id, plain, now, source=source)
    if floored:
        store.write_quotes(engine, game_id, floored, now, source=f"{source}+floored")
    return len(floored)


# ------------------------------------------------------------------------------------------------------------ the pass

def bestbook_pass(engine, contest_id: int, now: datetime, http: Callable | None = None,
                  api_key: str | None = None) -> dict:
    """One BestBook price pass over a contest's scheduled games. Returns counts, unmatched games, and per-game errors;
    one broken game never stops the pass."""
    res = {"games": 0, "quotes": 0, "floored": 0, "unmatched": [], "errors": []}
    contest = store.contest_by_slug_id(engine, contest_id)
    league = LEAGUES.get(contest["rules"].sport)
    if league is None:
        res["errors"].append({"error": f"no BestBook league for sport {contest['rules'].sport!r}"})
        return res
    if http is None:
        key = api_key if api_key is not None else os.environ.get("BESTBOOK_KEY")
        if not key:
            res["errors"].append({"error": "BESTBOOK_KEY not set"})
            return res
        http = _default_http(key)
    try:
        events = fetch_events(league, http)
    except Exception as exc:                                     # noqa: BLE001 - a dead feed skips the pass
        res["errors"].append({"error": f"events fetch: {type(exc).__name__}: {exc}"})
        return res
    for game in store.games_of(engine, contest_id):
        if game.get("status") != "scheduled":
            continue
        commence = game["commence_time"]
        if isinstance(commence, str):
            commence = parse_ts(commence)
        if commence <= now:
            continue                                             # pre-game only, like the ESPN quote rule
        try:
            ev = match_event(game, events)
            if ev is None:
                res["unmatched"].append({"game_id": game["id"], "away": game.get("away_team"), "home": game.get("home_team")})
                log.info("bestbook: no event matched contest game %s (%s at %s)", game["id"], game.get("away_team"), game.get("home_team"))
                continue
            sides = team_sides(game, ev)
            if sides is None:
                res["errors"].append({"game_id": game["id"], "error": "matched event's teams do not orient to the contest game"})
                continue
            lines = fetch_lines(str(ev["id"]), http)
            q, adjusted = quotes_from_lines_marked(lines, sides, now)
            if q:
                res["floored"] += _write_marked(engine, game["id"], q, adjusted, now, "bestbook")
                res["games"] += 1
                res["quotes"] += len(q)
        except Exception as exc:                                 # noqa: BLE001 - one bad game must not stop the pass
            res["errors"].append({"game_id": game.get("id"), "error": f"{type(exc).__name__}: {exc}"})
    return res


def bestbook_live_pass(engine, contest_id: int, events: list[dict], now: datetime,
                       http: Callable | None = None, api_key: str | None = None) -> dict:
    """One BestBook LIVE price pass (OPS-124): the pregame pass's sibling for games ESPN marks live. `events` is the
    ESPN parsed-event list the every-minute refresh already fetched; each live event joins its contest game by ESPN
    id, and the game's BestBook prices are written with source "bestbook-live" AFTER the Kalshi live pass has run, so
    BestBook overwrites exactly the markets it covers and the Kalshi quote stands on the rest. NO margin is added:
    these are real two-sided book prices with the books' margin already inside (rules.live_margin_bp prices only the
    Kalshi-mid fallback). The 2:00 close is NOT enforced here: it stays governed by the placement and cash-out
    checks, exactly as for the Kalshi pass. A missing key or a dead feed makes the pass a no-op with the reason in
    the result."""
    res = {"games": 0, "quotes": 0, "floored": 0, "unmatched": [], "errors": []}
    contest = store.contest_by_slug_id(engine, contest_id)
    rules = contest["rules"]
    if not rules.live_enabled:
        return res
    league = LEAGUES.get(rules.sport)
    if league is None:
        res["errors"].append({"error": f"no BestBook league for sport {rules.sport!r}"})
        return res
    if http is None:
        key = api_key if api_key is not None else os.environ.get("BESTBOOK_KEY")
        if not key:
            res["errors"].append({"error": "BESTBOOK_KEY not set"})
            return res
        http = _default_http(key)
    try:
        bb_events = fetch_events(league, http)
    except Exception as exc:                                     # noqa: BLE001 - a dead feed skips the pass
        res["errors"].append({"error": f"events fetch: {type(exc).__name__}: {exc}"})
        return res
    by_espn = {g["espn_event_id"]: g for g in store.games_of(engine, contest_id)}
    for ev in events:
        if ev.get("status") != "live":
            continue
        game = by_espn.get(ev.get("espn_id"))
        if game is None or game["status"] != "scheduled":
            continue
        try:
            bb = match_event(game, bb_events)
            if bb is None:
                res["unmatched"].append({"game_id": game["id"], "away": game.get("away_team"), "home": game.get("home_team")})
                log.info("bestbook-live: no event matched contest game %s (%s at %s)", game["id"], game.get("away_team"), game.get("home_team"))
                continue
            sides = team_sides(game, bb)
            if sides is None:
                res["errors"].append({"game_id": game["id"], "error": "matched event's teams do not orient to the contest game"})
                continue
            lines = fetch_lines(str(bb["id"]), http)
            q, adjusted = quotes_from_lines_marked(lines, sides, now)
            if q:
                res["floored"] += _write_marked(engine, game["id"], q, adjusted, now, "bestbook-live")
                res["games"] += 1
                res["quotes"] += len(q)
        except Exception as exc:                                 # noqa: BLE001 - one bad game must not stop the pass
            res["errors"].append({"game_id": game["id"], "error": f"{type(exc).__name__}: {exc}"})
    return res


def bestbook_refresh(engine, slug: str, now: datetime, http: Callable | None = None,
                     api_key: str | None = None) -> dict:
    """The scheduled-pass entry point, mirroring contest.refresh.refresh: resolve the contest by slug, run one pass."""
    c = store.contest_by_slug(engine, slug)
    if c is None:
        raise ValueError(f"no contest {slug!r}")
    return bestbook_pass(engine, c["id"], now, http=http, api_key=api_key)
