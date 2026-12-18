"""Polymarket US market classification — pure functions over gateway
market records, shared by the recorder and the crosswalk.

Venue facts (measured Nov 30, 2026 against the live catalog):
  - Game markets carry gameStartTime and a sportsMarketType naming
    the full-game kind (basketball_team_full_game_winner,
    basketball_team_full_game_spread, basketball_team_full_game_total,
    football_* analogues).
  - marketType is one of moneyline / spreads / totals / props /
    futures / drawable_outcome for sports.
  - Every strike of a spread/total ladder is its own market:
    asc-nba-lal-hou-2026-11-30-neg-20pt5 (spread, away -20.5),
    tsc-nba-lal-hou-2026-11-30-205pt5 (total, 205.5), while the
    moneyline is aec-nba-lal-hou-2026-11-30. Prefixes: aec = ML,
    asc = spread, tsc = total, tec = futures.
  - Slug order is AWAY-HOME and the date is the venue-local (ET)
    game date. Moneyline/spread sides carry team objects with
    ordering home/away; TOTAL sides are Over/Under with no team
    object, so a total's teams come from its slug.
  - Team league is on marketSides[].team.league when present; the
    slug's league token is the fallback.
"""
import re

GAME_LEAGUES = ("nba", "nfl", "nhl", "cbb")
GAME_MARKET_TYPES = ("moneyline", "spreads", "totals")
PREFIXES = ("aec", "asc", "tsc", "tec")

NBA_PROP_TYPES = frozenset({
    "basketball_player_points",
    "basketball_player_rebounds",
    "basketball_player_assists",
    "basketball_player_threes",
    "basketball_player_points_rebounds_assists",
    "basketball_player_blocks",
    "basketball_player_steals",
    "basketball_player_double_double",
    "basketball_player_triple_double",
})
NHL_PROP_TYPES = frozenset({
    "hockey_player_points",
    "hockey_player_goals",
    "hockey_player_assists",
})
SOCCER_PROP_TYPES = frozenset({"soccer_player_goals"})

_SLUG_RE = re.compile(
    r"^(?P<prefix>aec|asc|tsc)-(?P<league>[a-z0-9]+)-(?P<away>[a-z0-9]+)"
    r"-(?P<home>[a-z0-9]+)-(?P<y>\d{4})-(?P<mo>\d{2})-(?P<d>\d{2})"
    r"(?:-(?P<rest>.+))?$")


def _strike_from_rest(rest):
    """'205pt5' -> 205.5 ; 'neg-20pt5' -> -20.5 ; 'pos-7pt5' -> 7.5 ;
    None / anything else -> None."""
    if not rest:
        return None
    sign = 1.0
    tok = rest
    if rest.startswith("neg-"):
        sign, tok = -1.0, rest[4:]
    elif rest.startswith("pos-"):
        tok = rest[4:]
    m = re.fullmatch(r"(\d+)pt(\d+)", tok)
    if m:
        return sign * (int(m.group(1)) + int(m.group(2)) / 10.0)
    m = re.fullmatch(r"(\d+)", tok)
    if m:
        return sign * float(m.group(1))
    return None


def parse_game_slug(slug):
    """Parse an aec/asc/tsc game slug into its identity parts, or
    None when the slug is not a game-market slug."""
    m = _SLUG_RE.match(slug or "")
    if not m:
        return None
    return {
        "prefix": m.group("prefix"),
        "league": m.group("league"),
        "away": m.group("away").upper(),
        "home": m.group("home").upper(),
        "date": f"{m.group('y')}-{m.group('mo')}-{m.group('d')}",
        "strike": _strike_from_rest(m.group("rest")),
    }


def market_league(m):
    for s in m.get("marketSides", []):
        t = s.get("team")
        if t and t.get("league"):
            return str(t["league"]).lower()
    parsed = parse_game_slug(m.get("slug", ""))
    if parsed:
        return parsed["league"]
    parts = (m.get("slug", "")).split("-")
    if len(parts) >= 2 and parts[0] in PREFIXES:
        return parts[1].lower()
    return None


def team_sides(m):
    """(away, home) team dicts from marketSides ordering, or
    (None, None) when the sides are not a home/away team pair
    (totals: Over/Under sides carry no team)."""
    away = home = None
    for s in m.get("marketSides", []):
        t = s.get("team")
        if not t:
            continue
        if t.get("ordering") == "away":
            away = t
        elif t.get("ordering") == "home":
            home = t
    return away, home


def game_teams(m):
    """(away, home) display abbreviations for a game market: from
    the sides when they carry teams, else from the slug."""
    away, home = team_sides(m)
    if away and home:
        return (away.get("displayAbbreviation"),
                home.get("displayAbbreviation"))
    parsed = parse_game_slug(m.get("slug", ""))
    if parsed:
        return parsed["away"], parsed["home"]
    return None, None


def is_game_market(m):
    smt = m.get("sportsMarketType") or ""
    if not (m.get("gameStartTime") and "full_game" in smt
            and m.get("marketType") in GAME_MARKET_TYPES
            and market_league(m) in GAME_LEAGUES):
        return False
    away, home = game_teams(m)
    return bool(away and home)


def is_futures_market(m):
    return m.get("marketType") == "futures" \
        and market_league(m) in GAME_LEAGUES


# Note: classify() intentionally does NOT return props yet; recorder
# wiring of props is a separate step.
def classify(m):
    """'game' | 'futures' | None (not tracked by the recorder)."""
    if is_game_market(m):
        return "game"
    if is_futures_market(m):
        return "futures"
    return None


def prop_scope(m):
    """'nba' | 'nhl' | 'nfl' | 'soccer' | None for player-prop markets.

    In-scope types (measured live Dec 17-18, 2026) require
    marketType == 'props', a matching sportsMarketType, and (when the
    slug parses as astatc-<league>-...) agreement with the slug league
    token (soccer_player_goals accepts any non-MLB competition token).

    Explicit exclusions (enforced by construction):
      - any sportsMarketType containing 'shots_on_goal' (no NHL SOG
        market exists on this venue; stays unmapped even if one appears)
      - any baseball market (slug league token 'mlb' or
        sportsMarketType starting 'baseball_')
      - non-player props sharing marketType 'props' (hockey_team_*,
        hockey_game_*, basketball_game_*, soccer_game_*, soccer_team_*)
    """
    if m.get("marketType") != "props":
        return None
    smt = m.get("sportsMarketType") or ""
    if "shots_on_goal" in smt or smt.startswith("baseball_"):
        return None

    slug = m.get("slug") or ""
    parts = slug.split("-")
    slug_league = (
        parts[1].lower()
        if len(parts) >= 2 and parts[0] == "astatc" and parts[1]
        else None
    )
    if slug_league == "mlb":
        return None

    if smt in NBA_PROP_TYPES:
        scope = "nba"
    elif smt in NHL_PROP_TYPES:
        scope = "nhl"
    elif smt.startswith("football_player_"):
        scope = "nfl"
    elif smt in SOCCER_PROP_TYPES:
        scope = "soccer"
    else:
        return None

    if scope != "soccer" and slug_league is not None and slug_league != scope:
        return None
    return scope


def event_key_of(m):
    """Our grouping key for a game market: league:date:AWAY-HOME,
    identical across the aec/asc/tsc strike ladder of one game.
    Grouping only — never an identifier across venues."""
    parsed = parse_game_slug(m.get("slug", ""))
    if parsed:
        return (f"{parsed['league']}:{parsed['date']}:"
                f"{parsed['away']}-{parsed['home']}")
    slug = m.get("slug", "")
    parts = slug.split("-", 1)
    if len(parts) == 2 and parts[0] in PREFIXES:
        return parts[1]
    return slug
