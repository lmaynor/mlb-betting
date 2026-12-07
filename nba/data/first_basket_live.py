"""Per-game NBA first-basket outcomes from that game's own ESPN play-by-play (OPS-94).

WHY THIS EXISTS: the DEC-08 outcomes derivation (nba.data.first_basket_outcomes) reads the
hoopR season play-by-play MIRROR (NBA/hoopr/pbp). The mirror went stale -- banked through
Nov 10, 2026 -- so every DEC-08 priced game after that date (the 14 games of Nov 14-15,
2026, and everything priced since) sits unsettled and the DEC-09 accrual toward n=300 is
frozen. This module is a PARALLEL settlement path: it derives the same outcome row, in the
same schema (first_basket_outcomes.OUTCOME_COLUMNS), from ONE game's own play-by-play,
fetched per game. It never reads a season mirror file. The mirror path stays in place and
authoritative for the games it has settled; rows from this path are banked separately
(FirstScorer/outcomes_live/) and merged only where the mirror bank has no row.

SOURCE CHOICE (measured, Dec 7, 2026): the design reference (OPS-93 comb) settles per game
from cdn.nba.com liveData with ESPN as the cross-check. From this network cdn.nba.com is
unreachable -- FEED-SOURCES.md records 290 attempts / 0 successes on Nov 30, 2026 (egress
timeouts, Akamai 403s), and a fresh probe on Dec 7, 2026 timed out again (HTTP 000). ESPN's
per-game summary endpoint is the same underlying play-by-play the hoopR mirror mirrors
(hoopR is an ESPN scrape), is reachable, and is the reference design's own primary source
(ESPN via sportsdataverse). This module therefore fetches ESPN per game. If cdn.nba.com
ever becomes reachable, the derivation below is source-shaped the same way: an ordered
play list with scorer, team, period, score value, and play type per play.

SETTLEMENT VARIANTS (identical definitions to the mirror path, DEC-08 D2):
  first_point_*   the first scoring play of the game, free throws included (FanDuel grades
                  first points this way)
  first_fg_*      the first made field goal: a scoring play that is not a free throw and
                  carries score_value >= 2 (DraftKings grades first field goal this way)

NEVER-GUESS RULE: a game whose play-by-play yields no scoring play, or whose first
scorer cannot be resolved to a named player from the same game's box score, produces NO
row -- it settles as nothing, never as a guess. A game whose only scores are free throws
gets a first_point row and null first_fg fields, exactly as the mirror path does.

ESPN ACCESS RULE (AGENTS.md): site.api.espn.com 403s any User-Agent containing an email
address, so requests use the plain named UA below, never the declared Beezy UA.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from nba.data.first_basket_outcomes import OUTCOME_COLUMNS, classify_method

logger = logging.getLogger(__name__)

ET = ZoneInfo("America/New_York")
ESPN_UA = "bayesratings-models/0.1 Beezy Research"   # no email: site.api.espn.com rule
SUMMARY_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary"
SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"

LIVE_OUTCOME_PREFIX = "FirstScorer/outcomes_live/basketball_nba"

# ESPN's own abbreviations vs the hoopR bank's, where they differ (measured against the
# banked outcomes, Dec 7, 2026): the bank writes Utah as UTAH, ESPN writes UTA. Rows this
# module emits use the BANK's convention so they join and compare like-for-like.
ESPN_TO_BANK_ABBREV = {"UTA": "UTAH"}


def live_outcome_key(season: int) -> str:
    return f"{LIVE_OUTCOME_PREFIX}/first_basket_{season}.parquet"


# ---------------------------------------------------------------------------
# fetching (the only network in the module; everything below it is pure)
# ---------------------------------------------------------------------------

def _get_json(url: str, params: dict, timeout: float = 30.0) -> dict:
    resp = requests.get(url, params=params, headers={"User-Agent": ESPN_UA}, timeout=timeout)
    resp.raise_for_status()
    return resp.json()


def fetch_game_summary(game_id: str, session=None) -> dict:
    """ESPN summary payload for one game (header + boxscore + the full play list)."""
    get = session.get if session is not None else requests.get
    resp = get(SUMMARY_URL, params={"event": str(game_id)},
               headers={"User-Agent": ESPN_UA}, timeout=30.0)
    resp.raise_for_status()
    return resp.json()


def fetch_scoreboard(date_yyyymmdd: str) -> list[dict]:
    """ESPN scoreboard events for one ET date: [{game_id, date, home, away, state}]."""
    payload = _get_json(SCOREBOARD_URL, {"dates": date_yyyymmdd})
    out = []
    for e in payload.get("events", []) or []:
        comps = (e.get("competitions") or [{}])[0]
        teams = {}
        for c in comps.get("competitors", []) or []:
            teams[c.get("homeAway")] = (c.get("team") or {}).get("abbreviation")
        out.append({"game_id": str(e.get("id")), "date": e.get("date"),
                    "home": teams.get("home"), "away": teams.get("away"),
                    "state": ((e.get("status") or {}).get("type") or {}).get("state")})
    return out


# ---------------------------------------------------------------------------
# derivation (pure: summary payload in, outcome row out)
# ---------------------------------------------------------------------------

def _is_free_throw(play: dict) -> bool:
    t = f"{(play.get('type') or {}).get('text', '')} {play.get('text', '')}".lower()
    return "free throw" in t


def _is_field_goal(play: dict) -> bool:
    """Mirror of first_basket_outcomes._is_field_goal on the ESPN summary play shape."""
    if _is_free_throw(play):
        return False
    sv = play.get("scoreValue")
    if sv is not None:
        try:
            return float(sv) >= 2
        except (TypeError, ValueError):
            pass
    return bool(play.get("shootingPlay"))


def _seq(play: dict) -> int:
    try:
        return int(play.get("sequenceNumber"))
    except (TypeError, ValueError):
        return 1 << 30      # unsequenced plays sort last; they are never first scorers


def derive_game_outcome(summary: dict) -> dict | None:
    """One ESPN summary payload -> one OUTCOME_COLUMNS row, or None (never-guess).

    Returns None when the game has no plays, no scoring play, or the first scorer of a
    variant cannot be named from the game's own box score."""
    header = summary.get("header") or {}
    game_id = str(header.get("id") or "")
    comps = (header.get("competitions") or [{}])[0]
    team_by_id: dict[str, str] = {}
    home_abbrev = away_abbrev = None
    for c in comps.get("competitors", []) or []:
        team = c.get("team") or {}
        ab = ESPN_TO_BANK_ABBREV.get(team.get("abbreviation"), team.get("abbreviation"))
        if team.get("id") is not None:
            team_by_id[str(team["id"])] = ab
        if c.get("homeAway") == "home":
            home_abbrev = ab
        elif c.get("homeAway") == "away":
            away_abbrev = ab
    if not game_id or home_abbrev is None or away_abbrev is None:
        return None

    # athlete id -> display name, from this game's own box score
    names: dict[str, str] = {}
    for group in (summary.get("boxscore") or {}).get("players", []) or []:
        for stats in group.get("statistics", []) or []:
            for entry in stats.get("athletes", []) or []:
                ath = entry.get("athlete") or {}
                if ath.get("id") is not None and ath.get("displayName"):
                    names[str(ath["id"])] = ath["displayName"]

    plays = sorted(summary.get("plays", []) or [], key=_seq)
    scoring = [p for p in plays if p.get("scoringPlay")]
    if not scoring:
        return None                     # unplayed / corrupt: omit, never invent

    def scorer_of(play: dict):
        """(player_id, player_name, team_abbrev) for a scoring play, or None."""
        parts = play.get("participants") or []
        if not parts:
            return None
        ath = (parts[0] or {}).get("athlete") or {}
        pid = ath.get("id")
        name = names.get(str(pid)) if pid is not None else None
        team_id = str((play.get("team") or {}).get("id", ""))
        return (int(pid) if pid is not None else None, name, team_by_id.get(team_id))

    def fields(play: dict, prefix: str) -> dict | None:
        s = scorer_of(play)
        if s is None or s[1] is None:
            return None                 # a scorer we cannot name settles nothing
        pid, name, team = s
        return {
            f"{prefix}_player_id": pid,
            f"{prefix}_player": name,
            f"{prefix}_team": team,
            f"{prefix}_method": classify_method(str(play.get("text", "")),
                                                str((play.get("type") or {}).get("text", ""))),
            f"{prefix}_period": (play.get("period") or {}).get("number"),
            f"{prefix}_text": play.get("text"),
        }

    first = scoring[0]
    point_fields = fields(first, "first_point")
    if point_fields is None:
        return None
    season = header.get("season") or {}
    commence = comps.get("date") or header.get("date") or ""
    try:
        dt = datetime.fromisoformat(str(commence).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        game_date = dt.astimezone(ET).date().isoformat()
    except ValueError:
        game_date = str(commence)[:10]
    rec = {
        "game_id": game_id,
        "season": season.get("year"),
        "season_type": season.get("type"),
        "game_date": game_date,
        "home_team": home_abbrev,
        "away_team": away_abbrev,
    }
    rec.update(point_fields)
    fg_rows = [p for p in scoring if _is_field_goal(p)]
    if fg_rows:
        fg_fields = fields(fg_rows[0], "first_fg")
        if fg_fields is None:
            return None
        rec.update(fg_fields)
    else:   # only free throws scored: FG variant stays null, as the mirror path leaves it
        for c in OUTCOME_COLUMNS:
            if c.startswith("first_fg_"):
                rec[c] = None
    # per-team first scorers, both variants (same convention as the mirror path)
    for side, abbrev in (("home", home_abbrev), ("away", away_abbrev)):
        team_plays = [p for p in scoring
                      if team_by_id.get(str((p.get("team") or {}).get("id", ""))) == abbrev]
        s = scorer_of(team_plays[0]) if team_plays else None
        rec[f"first_team_point_{side}_player"] = s[1] if s else None
        team_fg = [p for p in team_plays if _is_field_goal(p)]
        s = scorer_of(team_fg[0]) if team_fg else None
        rec[f"first_team_fg_{side}_player"] = s[1] if s else None
    return {c: rec.get(c) for c in OUTCOME_COLUMNS}


def build_outcomes_live(game_ids, session=None) -> pd.DataFrame:
    """Fetch + derive for many games. Games that yield no row are omitted (never-guess)."""
    rows = []
    for gid in game_ids:
        try:
            summary = fetch_game_summary(gid, session=session)
        except Exception as exc:  # noqa: BLE001 -- one bad fetch must not kill the batch
            logger.warning("game %s: fetch failed (%s); omitted", gid, exc)
            continue
        rec = derive_game_outcome(summary)
        if rec is None:
            logger.warning("game %s: no derivable first basket; omitted", gid)
            continue
        rows.append(rec)
    return pd.DataFrame(rows, columns=OUTCOME_COLUMNS)
