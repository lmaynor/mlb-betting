"""
mlb_core.odds.bestbook_adapter -- convert BestBook API lines payloads
into The-Odds-API-shaped events.

The snapshot runners already have two consumers of that shape:
mlb_core.odds.parlay_adapter (ParlayAPI -> SGO events, the MLB path) and
nba.odds.extract (NBA flattening). BestBook's line types are named with
the same convention both maps key on (player_points, player_rebounds,
player_home_runs, ...), so this adapter emits market keys verbatim and
the existing maps decide what is consumed -- no new market registry, and
the day BestBook adds a market (or a league) the runners pick it up with
no adapter change.

One event's lines payload -> (game_lines_event, props_event), each the
usual {id, home_team, away_team, commence_time, bookmakers: [{key,
markets: [{key, outcomes}]}]}:

  - moneyline (one line; yes = away win, no = home win) -> "h2h"
    outcomes named by full team name (parlay_adapter matches on it).
  - spread (one line per rung, listed under the team laying the points)
    -> "spreads": yes = that team at `line`, no = the other team at
    `-line`, outcomes named by full team name.
  - total -> "totals": yes = Over, no = Under, point = line.
  - player lines -> props_event markets keyed by the BestBook type;
    outcomes {name: Over/Under/Yes/No (normalized from the payload's
    outcome name), description: player name, price, point}.
  - Only period == "full" lines are adapted. Both runners price
    full-game markets only; period lines (1q/1h/...) are dropped, not
    silently folded into the full-game book.
  - team_total and any unrecognized type are skipped: neither runner
    consumes them today (same posture as parlay_adapter's map).

Book codes are translated to the The-Odds-API-style keys the rest of
the stack canonicalizes (sgo.BOOK_CANONICAL keys: dk -> draftkings,
fd -> fanduel, ...). Unknown codes pass through unchanged -- BestBook
adds books without notice, and parlay_adapter's _canon_book already
decides inclusion by its offshore denylist.

Pure transforms only (no network, no I/O): unit-testable offline
against captured payloads, matching parlay_adapter.py / kalshi.py.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# BestBook venue code -> The-Odds-API-style book key. Only the names
# that DIFFER need an entry; everything else passes through unchanged.
BOOK_KEY_MAP = {
    "dk": "draftkings",
    "dkp": "dkpredictions",
    "fd": "fanduel",
    "mgm": "betmgm",
    "pin": "pinnacle",
    "hr": "hardrock",
    "brs": "betrivers",
    "bally": "ballybet",
    "fan": "fanatics",
    "tsb": "thescore",
    "bwy": "betway",
    "b365": "bet365",
    "pb": "pointsbet",
    "bov": "bovada",
    "bol": "betonline",
    "parx": "betparx",
    "ub": "unibet",
    "s888": "888sport",
    "px": "prophetx",
    "novigp": "novigprotected",
}

_GAME_MARKET_ORDER = ("h2h", "spreads", "totals")


def book_key(code: str) -> str:
    return BOOK_KEY_MAP.get(code or "", code or "")


def _side_word(line: dict, side: str) -> str | None:
    """Normalize a player line's outcome name for `side` to the word the
    consumers match on: 'Over' / 'Under' / 'Yes' / 'No'. BestBook outcome
    names carry the line ('Over 224.5'); parlay_adapter._side_of matches
    on the prefix and nba.odds.extract on the exact word, so the word is
    the safe common form. None if the outcome is absent/unrecognized."""
    for o in line.get("outcomes") or []:
        if o.get("side") != side:
            continue
        name = (o.get("name") or "").strip()
        for word in ("Over", "Under", "Yes", "No"):
            if name.startswith(word):
                return word
        return None
    return None


def _add(books: dict, code: str, market: str, outcome: dict) -> None:
    bk = book_key(code)
    if not bk:
        return
    books.setdefault(bk, {}).setdefault(market, []).append(outcome)


def _bookmakers(books: dict, market_order=()) -> list:
    out = []
    for bk in sorted(books):
        markets = books[bk]
        keys = [k for k in market_order if k in markets]
        keys += sorted(k for k in markets if k not in market_order)
        out.append({"key": bk,
                    "markets": [{"key": k, "outcomes": markets[k]} for k in keys]})
    return out


def lines_payload_to_events(payload: dict) -> tuple[dict, dict]:
    """One BestBook /v1/events/{id}/lines payload -> (game_lines_event,
    props_event) in The-Odds-API shape. Both events carry the same id /
    teams / commence_time; either may have an empty bookmakers list."""
    ev = (payload or {}).get("event") or {}
    away = (ev.get("away") or {}).get("name") or ""
    home = (ev.get("home") or {}).get("name") or ""
    team_name = {(ev.get("away") or {}).get("id"): away,
                 (ev.get("home") or {}).get("id"): home}
    meta = {"id": ev.get("id"), "home_team": home, "away_team": away,
            "commence_time": ev.get("start")}

    game_books: dict = {}
    prop_books: dict = {}
    for line in (payload or {}).get("lines") or []:
        if line.get("period") != "full":
            continue
        ltype = line.get("type")
        prices = [p for p in line.get("prices") or []
                  if p.get("american") is not None]
        if not prices:
            continue
        if ltype == "moneyline":
            for p in prices:
                name = away if p.get("side") == "yes" else home
                _add(game_books, p.get("book"), "h2h",
                     {"name": name, "price": p["american"]})
        elif ltype == "spread":
            team = team_name.get(line.get("team"))
            other = home if team == away else away
            point = line.get("line")
            if team is None or point is None:
                continue
            for p in prices:
                if p.get("side") == "yes":
                    _add(game_books, p.get("book"), "spreads",
                         {"name": team, "price": p["american"], "point": point})
                else:
                    _add(game_books, p.get("book"), "spreads",
                         {"name": other, "price": p["american"], "point": -point})
        elif ltype == "total":
            point = line.get("line")
            if point is None:
                continue
            for p in prices:
                name = "Over" if p.get("side") == "yes" else "Under"
                _add(game_books, p.get("book"), "totals",
                     {"name": name, "price": p["american"], "point": point})
        elif line.get("player"):
            player = (line.get("player") or {}).get("name")
            point = line.get("line")
            if not player or point is None:
                continue
            for p in prices:
                word = _side_word(line, p.get("side"))
                if not word:
                    continue
                _add(prop_books, p.get("book"), ltype,
                     {"name": word, "description": player,
                      "price": p["american"], "point": point})
        # team_total + anything unrecognized: not consumed by the
        # runners; skipped deliberately (see module docstring).

    game_event = {**meta, "bookmakers": _bookmakers(game_books, _GAME_MARKET_ORDER)}
    props_event = {**meta, "bookmakers": _bookmakers(prop_books)}
    return game_event, props_event
