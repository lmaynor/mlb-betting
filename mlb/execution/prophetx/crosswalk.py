"""mlb.execution.prophetx.crosswalk -- ProphetX <-> BestBook canonical crosswalk.

Bridges ProphetX venue events/markets to the governed BestBook canonical
events (`bestbook_mapping_<date>.json`: canonical code, bb_event_id, team
ids AND full team names, start times) and to BestBook line ids of the form
`{bb_event}/{type}/full/{team}/{strike}`.

Matching rules (misses are counted with reasons, never string-guessed):
- Event: ProphetX event names are "Away at Home". Both team names must
  match a canonical entry's full away/home names after normalization
  (case/punctuation/whitespace), AND the ProphetX scheduled start must
  sit within `start_tolerance_s` of the canonical start. Name match with
  a start outside tolerance is a `start_mismatch` miss; two canonical
  entries satisfying both tests is an `ambiguous` miss.
- Market (main-rung Game Lines views only, the quoter's scope):
  moneyline maps to `{bb_event}/moneyline/full/-/-`; totals map by
  exact strike value among the event's banked total lines; spreads map
  by absolute strike value among the event's banked spread lines (a
  ProphetX spread market's two outcomes are the two teams' cover lines,
  which BestBook banks as one line per team at the same |strike|; both
  line ids are recorded).

This module is pure: no network, no orders. The live read-only pull that
feeds it lives in scripts/prophetx_crosswalk.py.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

GAME_LINE_TYPES = ("moneyline", "spread", "total")
START_TOLERANCE_S = 3 * 3600.0


def normalize_name(name: str) -> str:
    """Lowercase, drop punctuation, collapse whitespace."""
    text = re.sub(r"[^a-z0-9 ]+", " ", str(name).lower())
    return re.sub(r"\s+", " ", text).strip()


def split_event_name(name: str) -> tuple[str, str] | None:
    """Split a ProphetX "Away at Home" event name; None if unparseable."""
    parts = str(name).rsplit(" at ", 1)
    if len(parts) != 2:
        return None
    away, home = parts[0].strip(), parts[1].strip()
    if not away or not home:
        return None
    return away, home


@dataclass(frozen=True)
class CanonicalEvent:
    code: str
    bb_event_id: str
    league: str
    date: str
    start_ts: float | None
    away_name: str
    home_name: str
    away_id: str
    home_id: str


def _parse_iso(text: Any) -> float | None:
    if not text:
        return None
    t = str(text).strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(t)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def load_canonical_events(mapping_paths: Iterable[str | Path]) -> list[CanonicalEvent]:
    """Load canonical events from bestbook_mapping_<date>.json files (deduped)."""
    out: dict[str, CanonicalEvent] = {}
    for path in mapping_paths:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        for entry in (raw.get("by_our_code") or {}).values():
            if not isinstance(entry, dict):
                continue
            bb_event = entry.get("bb_event_id")
            away = entry.get("away") or {}
            home = entry.get("home") or {}
            if not bb_event or not away.get("name") or not home.get("name"):
                continue
            out[str(bb_event)] = CanonicalEvent(
                code=str(entry.get("our_code") or ""),
                bb_event_id=str(bb_event),
                league=str(entry.get("league") or ""),
                date=str(entry.get("date") or ""),
                start_ts=_parse_iso(entry.get("start")),
                away_name=str(away.get("name")),
                home_name=str(home.get("name")),
                away_id=str(away.get("id") or ""),
                home_id=str(home.get("id") or ""),
            )
    return list(out.values())


@dataclass(frozen=True)
class EventMatch:
    status: str            # "matched" | "missed"
    reason: str            # "" when matched
    canonical: CanonicalEvent | None


def match_px_event(
    px_name: str,
    px_scheduled_ts: float | None,
    canonical: Iterable[CanonicalEvent],
    *,
    start_tolerance_s: float = START_TOLERANCE_S,
) -> EventMatch:
    """Match one ProphetX event to the canonical pool (see module rules)."""
    split = split_event_name(px_name)
    if split is None:
        return EventMatch("missed", "unparseable_name", None)
    away_n, home_n = normalize_name(split[0]), normalize_name(split[1])
    name_hits = [
        c for c in canonical
        if normalize_name(c.away_name) == away_n and normalize_name(c.home_name) == home_n
    ]
    if not name_hits:
        return EventMatch("missed", "no_canonical_entry", None)
    if px_scheduled_ts is None:
        return EventMatch("missed", "px_start_unknown", None)
    in_tol = [
        c for c in name_hits
        if c.start_ts is not None and abs(c.start_ts - px_scheduled_ts) <= start_tolerance_s
    ]
    if not in_tol:
        return EventMatch("missed", "start_mismatch", None)
    if len(in_tol) > 1:
        return EventMatch("missed", "ambiguous", None)
    return EventMatch("matched", "", in_tol[0])


def parse_bb_line_id(line_id: str) -> dict[str, Any] | None:
    """Parse `{bb_event}/{type}/{period}/{team}/{strike}` (event has no '/')."""
    parts = str(line_id).split("/")
    if len(parts) != 5:
        return None
    event, mtype, period, team, strike = parts
    try:
        strike_val = None if strike == "-" else float(strike)
    except ValueError:
        strike_val = None
    return {"event": event, "type": mtype, "period": period, "team": team,
            "strike": strike, "strike_val": strike_val}


def match_market_line(
    market_type: str,
    line: Any,
    event_line_ids: Iterable[str],
) -> tuple[list[str], str]:
    """Map one ProphetX main-rung market to BestBook line ids for its event.

    Returns (matched_line_ids, reason); reason is "" on a match.
    """
    pairs = [(lid, parse_bb_line_id(lid)) for lid in event_line_ids]
    pairs = [(lid, p) for lid, p in pairs if p is not None]
    if market_type == "moneyline":
        hits = [lid for lid, p in pairs if p["type"] == "moneyline" and p["period"] == "full"]
        return (hits[:1], "") if hits else ([], "no_bb_moneyline_line")
    if line is None:
        return ([], "px_line_missing")
    try:
        px_val = float(line)
    except (TypeError, ValueError):
        return ([], "px_line_unparseable")
    if market_type == "total":
        hits = [lid for lid, p in pairs
                if p["type"] == "total" and p["period"] == "full"
                and p["strike_val"] is not None and abs(p["strike_val"] - px_val) < 1e-9]
        return (hits, "") if hits else ([], "no_bb_total_at_strike")
    if market_type == "spread":
        hits = [lid for lid, p in pairs
                if p["type"] == "spread" and p["period"] == "full"
                and p["strike_val"] is not None and abs(abs(p["strike_val"]) - abs(px_val)) < 1e-9]
        return (hits, "") if hits else ([], "no_bb_spread_at_strike")
    return ([], f"unsupported_type:{market_type}")
