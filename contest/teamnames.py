"""Team-name canonicalization shared by every feed matcher in the contest (BestBook, ParlayAPI seed).

The contest's own team names are ESPN's `shortDisplayName` values, which abbreviate ("UConn", "FAU", "Boise St",
"App State"). The price feeds spell schools out ("Connecticut", "Florida Atlantic", "Boise State Broncos",
"Appalachian State Mountaineers"), so a matcher that only knows token-prefix equality silently refuses exactly
the games whose names ESPN shortens -- the Dec 18, 2026 FAU game, where BestBook carried the game live all game
and the BestBook matcher (which had no alias table, unlike the ParlayAPI seed's) matched nothing, pregame or live.

The rule here: normalise both names (abbreviation expansion + a small initialism table), then require a
token-prefix match, or a single-token name whose token string-prefixes the other name's first token ("Pitt" /
"Pittsburgh"). This layer only ever widens NAME agreement; every matcher keeps its own pair + date/window +
uniqueness guards on top, so a looser name rule cannot guess: same-name schools (Miami OH / FL, Washington /
Washington State) collide only inside one window, where the pair + window + uniqueness checks refuse the match.
"""
from __future__ import annotations

_EXPAND = {"st": "state", "univ": "university", "w": "western", "e": "eastern", "n": "northern", "s": "southern"}
_ALIAS = {"mtsu": ("middle", "tennessee"), "fau": ("florida", "atlantic"), "uconn": ("connecticut",),
          "jax": ("jacksonville",), "utsa": ("texas", "san", "antonio"), "uab": ("alabama", "birmingham"),
          "smu": ("southern", "methodist"), "tcu": ("texas", "christian"), "byu": ("brigham", "young"),
          "ucf": ("central", "florida"), "fiu": ("florida", "international"), "ecu": ("east", "carolina"),
          "ga": ("georgia",), "c": ("central",), "unlv": ("nevada", "las", "vegas"),
          "app": ("appalachian",)}


def tokens(name: str) -> list[str]:
    raw = "".join(ch if ch.isalnum() else " " for ch in (name or "").lower()).split()
    out: list[str] = []
    for t in raw:
        out.extend(_ALIAS.get(t, (_EXPAND.get(t, t),)))
    return out


def names_match(a: str, b: str) -> bool:
    """True when two feeds' names for one school agree after canonicalization (see the module docstring)."""
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return False
    n = min(len(ta), len(tb))
    if ta[:n] == tb[:n]:
        return True
    short, long_ = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    return len(short) == 1 and long_[0].startswith(short[0])
