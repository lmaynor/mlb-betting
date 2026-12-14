"""ParlayAPI seed prices for a contest: the gap-filler behind BestBook (OPS-110).

The price order on the board is BestBook first, ESPN's carried DraftKings line second, and this seed last. The seed
exists for one reason: early in bowl season BestBook's board does not carry the bowl games yet (the owner, Dec 7 2026:
seed the main lines from ParlayAPI now; BestBook picks the games up as the season starts). For every game the contest
already has, still scheduled and not yet kicked off, this pass pulls ParlayAPI's main lines (moneyline / spread /
total, one call for the whole sport) and writes quotes with source "parlayapi" ONLY where the stored quote for that
market is not already BestBook's. BestBook's own pass (contest/bestbook.py) runs before this one in the refresh cycle
and replaces quotes unconditionally, so the moment BestBook carries a game its prices supersede the seed with no
further work here; the seed never overwrites a BestBook quote, and an ESPN quote a later sync writes over a seed is
a real book line replacing a seed, which is the intended direction too.

One line per market: the line most books post (the modal line), with the best (highest) American price across the
books posting that line, per side. Matching keeps the BestBook pass's discipline (both team names, either
orientation, the start within 90 minutes when both feeds give one, zero or 2+ candidates both mean no match,
orientation always the contest's own) with a name rule widened for ParlayAPI's spelled-out school names; see
names_match below.

Spend: the odds call costs markets x regions = 3 credits and returns every event in the sport, so the pass fetches
only when a write is possible (some market on some game is not already BestBook's) and the stored seed is absent
or older than SEED_FRESH, and it reports the credits it used. The raw payload is archived before any quote is
written (MLB_GCS_BUCKET, contest/parlay-seeds/), best-effort: an archive failure never blocks the board.

The API key comes from the PARLAY_API_KEY environment variable only (already bound on the service); it travels as
an X-API-Key header, never in a URL, never logged. A missing key or a dead feed is a no-op with the reason reported.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Callable

from sqlalchemy import text

from contest import store
from contest.pricing import compose_pair
from contest.slips import Quote, parse_ts

log = logging.getLogger("contest.parlayseed")

API = "https://parlay-api.com"
UA = "beezy-contest/1.0 (private play-money contest)"
SPORTS = {"ncaaf": "americanfootball_ncaaf"}          # contest sport -> ParlayAPI sport key
MARKETS = ("h2h", "spreads", "totals")
CREDITS_PER_CALL = 3                                   # markets x regions, ParlayAPI's published table
SEED_FRESH = timedelta(hours=6)                        # seed quotes younger than this do not trigger a refetch
SOURCE = "parlayapi"


# ------------------------------------------------------------------------------------------------------------ fetch

def _default_http(api_key: str) -> Callable[[str], object]:
    def http(url: str):
        req = urllib.request.Request(url, headers={"X-API-Key": api_key, "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    return http


def fetch_odds(sport_key: str, http: Callable) -> list[dict]:
    q = urllib.parse.urlencode({"regions": "us", "markets": ",".join(MARKETS), "oddsFormat": "american"})
    d = http(f"{API}/v1/sports/{sport_key}/odds?{q}")
    return d if isinstance(d, list) else (d.get("events") or d.get("data") or [])


def _archive_raw(events: list[dict], now: datetime) -> None:
    """Raw-first: bank the payload untouched before it becomes quotes. Best-effort by design."""
    bucket = (os.environ.get("MLB_GCS_BUCKET") or "").strip()
    if not bucket:
        return
    try:
        from google.cloud import storage
        blob = storage.Client().bucket(bucket).blob(f"contest/parlay-seeds/{now.strftime('%Y-%m-%dT%H%M%SZ')}.json")
        blob.upload_from_string(json.dumps(events), content_type="application/json")
    except Exception:                                    # noqa: BLE001 - the archive must never block the board
        log.exception("parlayseed: raw archive failed")


# ------------------------------------------------------------------------------------------------------------ matching

# ParlayAPI spells schools out ("Boise State Broncos", "Appalachian State Mountaineers") where the contest's ESPN
# names abbreviate ("Boise St", "App State"), so the seed cannot reuse the BestBook token-prefix rule as-is. The
# rule here: normalise both names (abbreviation expansion + a small initialism table), then require a token-prefix
# match, or a single-token name whose token string-prefixes the other name's first token ("Pitt" / "Pittsburgh").
# Both teams must match AND the start must sit in the 90-minute window AND the candidate must be unique, so the
# looser name rule cannot guess: same-name schools (Miami OH / FL, Washington / Washington State) collide only
# inside one time window, where the pair + window + uniqueness checks refuse the match instead.
_EXPAND = {"st": "state", "univ": "university", "w": "western", "e": "eastern", "n": "northern", "s": "southern"}
_ALIAS = {"mtsu": ("middle", "tennessee"), "fau": ("florida", "atlantic"), "uconn": ("connecticut",),
          "jax": ("jacksonville",), "utsa": ("texas", "san", "antonio"), "uab": ("alabama", "birmingham"),
          "smu": ("southern", "methodist"), "tcu": ("texas", "christian"), "byu": ("brigham", "young"),
          "ucf": ("central", "florida"), "fiu": ("florida", "international"), "ecu": ("east", "carolina"),
          "ga": ("georgia",), "c": ("central",), "unlv": ("nevada", "las", "vegas"),
          "app": ("appalachian",)}


def _tokens(name: str) -> list[str]:
    raw = "".join(ch if ch.isalnum() else " " for ch in (name or "").lower()).split()
    out: list[str] = []
    for t in raw:
        out.extend(_ALIAS.get(t, (_EXPAND.get(t, t),)))
    return out


def names_match(a: str, b: str) -> bool:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    n = min(len(ta), len(tb))
    if ta[:n] == tb[:n]:
        return True
    short, long_ = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    return len(short) == 1 and long_[0].startswith(short[0])


def _start(ev: dict) -> datetime | None:
    raw = ev.get("commence_time")
    if not raw:
        return None
    try:
        return parse_ts(str(raw))
    except Exception:                                    # noqa: BLE001
        return None


def match_event(game: dict, events: list[dict]) -> dict | None:
    """The one ParlayAPI event for a contest game, or None. Both names must match (either orientation); the start,
    when both feeds give one, must sit within 90 minutes. Ambiguity is a skip, never a guess."""
    commence = game["commence_time"]
    if isinstance(commence, str):
        commence = parse_ts(commence)
    out = []
    for ev in events:
        h, a = ev.get("home_team") or "", ev.get("away_team") or ""
        straight = names_match(a, game.get("away_team") or "") and names_match(h, game.get("home_team") or "")
        flipped = names_match(a, game.get("home_team") or "") and names_match(h, game.get("away_team") or "")
        if not (straight or flipped):
            continue
        start = _start(ev)
        if start is not None and abs((start - commence).total_seconds()) > 90 * 60:
            continue
        out.append(ev)
    return out[0] if len(out) == 1 else None


def _side_of(game: dict, team_name: str) -> str | None:
    if names_match(team_name, game.get("home_team") or ""):
        return "home"
    if names_match(team_name, game.get("away_team") or ""):
        return "away"
    return None


def _best_at_line(rows: list[tuple[float | None, int]]) -> tuple[float | None, int] | None:
    """rows: (line, price) across books for ONE side. The modal line wins; the price is the best at that line."""
    if not rows:
        return None
    modal = Counter(ln for ln, _ in rows).most_common(1)[0][0]
    return modal, max(px for ln, px in rows if ln == modal)


def quotes_from_event_marked(game: dict, ev: dict, fetched_at: datetime) -> tuple[dict[tuple, Quote], set[tuple]]:
    """{(market, side): Quote} in the board's convention, from one ParlayAPI event's bookmakers, plus the
    (market, side) keys the overround floor repaired (contest.pricing: the seed composes best-per-side across
    books like the BestBook pass, so it gets the same floor, the same single-book fallback, and the same
    provenance stamp)."""
    per: dict[str, dict[str, list]] = {"h2h": {"home": [], "away": []},
                                       "spreads": {"home": [], "away": []},
                                       "totals": {"over": [], "under": []}}
    own: dict[str, dict[str, dict[str, tuple]]] = {}   # bookmaker -> market -> side -> (point, price): the floor's fallback pool
    for bi, bk in enumerate(ev.get("bookmakers") or []):
        bkey = str(bk.get("key") or bk.get("title") or bi)
        for mk in bk.get("markets") or []:
            key = mk.get("key")
            if key not in per:
                continue
            for oc in mk.get("outcomes") or []:
                price = oc.get("price")
                if not isinstance(price, int) or abs(price) < 100:
                    continue
                if key == "totals":
                    side = {"Over": "over", "Under": "under"}.get(str(oc.get("name") or ""))
                    if side:
                        per[key][side].append((oc.get("point"), price))
                        own.setdefault(bkey, {}).setdefault(key, {})[side] = (oc.get("point"), price)
                else:
                    side = _side_of(game, str(oc.get("name") or ""))
                    if side:
                        per[key][side].append((oc.get("point"), price))
                        own.setdefault(bkey, {}).setdefault(key, {})[side] = (oc.get("point"), price)

    def pairs(market: str, side_a: str, side_b: str, line_a, line_b) -> list[tuple[int, int]]:
        """One book's own two-sided pair at the chosen lines, per book that posts both sides there."""
        out = []
        for book in own.values():
            sides = book.get(market) or {}
            a, b = sides.get(side_a), sides.get(side_b)
            if a is None or b is None:
                continue
            if market == "spreads":
                if a[0] is None or b[0] is None or abs(a[0] + b[0]) >= 1e-9 or a[0] != line_a:
                    continue
            elif market == "totals":
                if a[0] is None or a[0] != line_a or b[0] != line_b:
                    continue
            out.append((a[1], b[1]))
        return out

    out: dict[tuple, Quote] = {}
    adjusted: set[tuple] = set()

    def put(market: str, side_a: str, quote_a: Quote, side_b: str, quote_b: Quote, cands: list[tuple[int, int]]) -> None:
        a, b, adj = compose_pair(quote_a.price, quote_b.price, cands)
        out[(market, side_a)] = Quote(quote_a.line, a, fetched_at)
        out[(market, side_b)] = Quote(quote_b.line, b, fetched_at)
        if adj:
            adjusted.update({(market, side_a), (market, side_b)})

    ml_h, ml_a = _best_at_line(per["h2h"]["home"]), _best_at_line(per["h2h"]["away"])
    if ml_h and ml_a:
        put("ml", "home", Quote(None, ml_h[1], fetched_at), "away", Quote(None, ml_a[1], fetched_at),
            pairs("h2h", "home", "away", None, None))
    sp_h, sp_a = _best_at_line(per["spreads"]["home"]), _best_at_line(per["spreads"]["away"])
    if sp_h and sp_a and sp_h[0] is not None and sp_a[0] is not None and abs(sp_h[0] + sp_a[0]) < 1e-9:
        put("spread", "home", Quote(float(sp_h[0]), sp_h[1], fetched_at), "away", Quote(float(sp_a[0]), sp_a[1], fetched_at),
            pairs("spreads", "home", "away", sp_h[0], sp_a[0]))
    to, tu = _best_at_line(per["totals"]["over"]), _best_at_line(per["totals"]["under"])
    if to and tu and to[0] is not None and to[0] == tu[0]:
        put("total", "over", Quote(float(to[0]), to[1], fetched_at), "under", Quote(float(tu[0]), tu[1], fetched_at),
            pairs("totals", "over", "under", to[0], tu[0]))
    return out, adjusted


def quotes_from_event(game: dict, ev: dict, fetched_at: datetime) -> dict[tuple, Quote]:
    return quotes_from_event_marked(game, ev, fetched_at)[0]


def _is_bestbook(source: str | None) -> bool:
    """BestBook's own quotes, including its overround-floor-repaired ones ("bestbook+floored", contest.pricing):
    the seed never overwrites either. ("bestbook-live" is a different, in-play quote and does not count here.)"""
    s = source or ""
    return s == "bestbook" or s.startswith("bestbook+")


# ------------------------------------------------------------------------------------------------------------ coverage

def _coverage(engine, contest_id: int) -> tuple[dict[tuple, str], datetime | None]:
    """{(game_id, market): source} for the stored board, plus the newest parlayapi fetch time in the contest."""
    with engine.connect() as c:
        rows = c.execute(text("""SELECT q.game_id, q.market, q.source, q.fetched_at FROM contest_quote q
                                 JOIN contest_game g ON g.id = q.game_id WHERE g.contest_id = :c"""),
                         {"c": contest_id}).all()
    cov: dict[tuple, str] = {}
    newest: datetime | None = None
    for gid, market, source, fetched in rows:
        cov[(gid, market)] = source or ""
        if source == SOURCE or (source or "").startswith(f"{SOURCE}+"):   # the seed's own quotes, floored ones included
            t = parse_ts(fetched) if isinstance(fetched, str) else fetched
            if newest is None or t > newest:
                newest = t
    return cov, newest


# ------------------------------------------------------------------------------------------------------------ the pass

def parlay_seed_pass(engine, contest_id: int, now: datetime, http: Callable | None = None,
                     api_key: str | None = None, force: bool = False) -> dict:
    """One seed pass over a contest's scheduled games. Returns counts, credits used, unmatched games, markets kept
    from BestBook, and per-game errors; one broken game never stops the pass."""
    res = {"games": 0, "quotes": 0, "credits": 0, "unmatched": [], "kept_bestbook": 0, "errors": []}
    contest = store.contest_by_slug_id(engine, contest_id)
    sport_key = SPORTS.get(contest["rules"].sport)
    if sport_key is None:
        res["errors"].append({"error": f"no ParlayAPI sport for {contest['rules'].sport!r}"})
        return res
    games = []
    for game in store.games_of(engine, contest_id):
        if game.get("status") != "scheduled":
            continue
        commence = game["commence_time"]
        if isinstance(commence, str):
            commence = parse_ts(commence)
        if commence > now:
            games.append(game)
    if not games:
        return res
    cov, newest_seed = _coverage(engine, contest_id)
    # The spend gate: fetch only when a write is possible (some market on some game is not already BestBook's) AND
    # the seed is absent or stale. Fresh seeds mean the last call already covered every game it could match.
    writable = any(not _is_bestbook(cov.get((g["id"], m))) for g in games for m in ("spread", "total", "ml"))
    fresh = newest_seed is not None and (now - newest_seed) <= SEED_FRESH
    if not force and (not writable or fresh):
        res["skipped"] = "board is all BestBook" if not writable else "seeds fresh"
        return res
    if http is None:
        key = api_key if api_key is not None else os.environ.get("PARLAY_API_KEY")
        if not key:
            res["errors"].append({"error": "PARLAY_API_KEY not set"})
            return res
        http = _default_http(key)
    try:
        events = fetch_odds(sport_key, http)
    except Exception as exc:                             # noqa: BLE001 - a dead feed skips the pass
        res["errors"].append({"error": f"odds fetch: {type(exc).__name__}: {exc}"})
        return res
    res["credits"] = CREDITS_PER_CALL
    _archive_raw(events, now)
    for game in games:
        try:
            ev = match_event(game, events)
            if ev is None:
                res["unmatched"].append({"game_id": game["id"], "away": game.get("away_team"), "home": game.get("home_team")})
                continue
            q, adjusted = quotes_from_event_marked(game, ev, now)
            write = {}
            for (market, side), quote in q.items():
                if _is_bestbook(cov.get((game["id"], market))):
                    res["kept_bestbook"] += 1
                    continue                             # BestBook supersedes the seed, always
                write[(market, side)] = quote
            if write:
                plain = {k: v for k, v in write.items() if k not in adjusted}
                floored = {k: v for k, v in write.items() if k in adjusted}
                if plain:
                    store.write_quotes(engine, game["id"], plain, now, source=SOURCE)
                if floored:
                    store.write_quotes(engine, game["id"], floored, now, source=f"{SOURCE}+floored")
                    res["floored"] = res.get("floored", 0) + len(floored)
                res["games"] += 1
                res["quotes"] += len(write)
        except Exception as exc:                         # noqa: BLE001 - one bad game must not stop the pass
            res["errors"].append({"game_id": game["id"], "error": f"{type(exc).__name__}: {exc}"})
    return res


def parlay_seed_refresh(engine, slug: str, now: datetime, http: Callable | None = None,
                        api_key: str | None = None, force: bool = False) -> dict:
    """The scheduled-pass entry point, mirroring contest.bestbook.bestbook_refresh."""
    c = store.contest_by_slug(engine, slug)
    if c is None:
        raise ValueError(f"no contest {slug!r}")
    return parlay_seed_pass(engine, c["id"], now, http=http, api_key=api_key, force=force)
