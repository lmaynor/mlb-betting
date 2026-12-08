"""ParlayAPI gap-market capture (OPS-106, Dec 7, 2026).

WHY: the source hierarchy is BestBook primary, ParlayAPI second filling the gaps BestBook does
not carry, BettingPros third (historical). GAP_CAPTURE_MARKETS (nba/config.py) are the markets
ParlayAPI carries live (catalog read 2026-12-07) that the BestBook tape does NOT carry (OPS-104
crosswalk, OPS-105 tape census): NBA player_minutes; NHL player_hits and player_penalty_minutes;
NFL player_last_td, player_rush_tds, player_reception_tds. ParlayAPI
keeps no historical props, so every unbanked night is unrecoverable -- the same forward-only
argument that built DEC-08.

This module deliberately mirrors nba.odds.first_scorer (the DEC-08 accumulator) rather than the
props accumulator:
  * RAW-FIRST archiving: the full per-event payload is stored per snapshot BEFORE any flattening.
  * THREE snapshots per event: T-120, T-30, T-5 minutes (same windows as DEC-08; boards for these
    markets post late, so the near-tip snapshots are where complete boards exist).
  * COMPLETENESS GATES per shape: winner markets (one-sided Yes lists) price when a book lists
    >= GAP_CAPTURE_WINNER_MIN_OUTCOMES outcomes; O/U markets price when a book lists
    >= GAP_CAPTURE_OU_MIN_PLAYERS players with BOTH Over and Under at some line. Partial boards
    are banked but flagged priced=False.

Response keys: books return their own key spellings for a requested family (observed live
2026-12-07 on MIN @ NE: player_last_td requested, books returned player_last_touchdown /
player_last_touchdown_scorer;
one book prices a winner market as Over/Under pairs). The flattener therefore resolves every
response key through GAP_CAPTURE_KEY_VARIANTS and accepts BOTH outcome shapes for winner
families (Yes rows, and Over rows whose Under is a near-certain opposite).

Credit cost (measured 2026-12-07: 1 credit per (event x requested market), charged even when a
book board is empty; slate discovery 1 credit per run): NBA ~11 events x 1 market x 3 snapshots
~= 33/night; NHL ~10 x 2 x 3 ~= 60/night; NFL ~16 events/week x 3 markets x 3 ~= 144/week.
Spend is metered through nba.odds.credit_ledger under the sport's existing accumulator ledger
and cap (NBA/NHL caps are 34.4k/mo and pace ~20k; the NFL job must set
ODDS_BANK_BUDGET_AMERICANFOOTBALL_NFL, whose default is 0 -- see
deploy/setup_gap_capture_banking.sh). No budget numbers change here.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from mlb_core import storage
from nba.config import (GAP_CAPTURE_KEY_VARIANTS, GAP_CAPTURE_MARKETS, GAP_CAPTURE_OU_MIN_PLAYERS,
                        GAP_CAPTURE_WINNER_MIN_OUTCOMES, gap_capture_latest_key,
                        gap_capture_raw_key, gap_capture_summary_key)
from nba.odds import credit_ledger
from nba.odds.first_scorer import minutes_to_tip, snapshot_label
from nba.odds.parlay_extract import split_team_tail

logger = logging.getLogger(__name__)


def _specs(sport):
    return GAP_CAPTURE_MARKETS.get(sport, [])


def requested_markets(sport):
    """The catalog keys to request for `sport` (one credit each per event)."""
    return [s["key"] for s in _specs(sport)]


def _family_map(sport):
    """response key -> (requested key, shape) for every accepted spelling."""
    out = {}
    for spec in _specs(sport):
        keys = GAP_CAPTURE_KEY_VARIANTS.get(spec["key"], [spec["key"]])
        for k in [spec["key"], *keys]:
            out[k] = (spec["key"], spec["shape"])
    return out


def _player_of(outcome):
    """(player, team_hint) from an outcome's description/name, or (None, None) for junk rows."""
    player, team_hint = split_team_tail(outcome.get("description") or outcome.get("name") or "")
    if not player or "{" in player or "}" in player or " @ " in player:
        return None, None
    return player, team_hint


def flatten_gap_markets(event_obj, sport=""):
    """Single-event ParlayAPI object -> one row per priced outcome in the sport's gap markets.

    Winner rows: {player, team_hint, side: 'yes', price, point}.
    O/U rows:    {player, team_hint, side: 'over'|'under', price, point}.
    Every book's full outcome set is kept (no best-book collapse): the set itself is the data."""
    if not event_obj:
        return []
    fam = _family_map(sport)
    rows = []
    for book in event_obj.get("bookmakers", []) or []:
        bkey = book.get("key", "")
        for market in book.get("markets", []) or []:
            resolved = fam.get(market.get("key", ""))
            if resolved is None:
                continue
            mkey, shape = resolved
            seen = set()
            for o in market.get("outcomes", []) or []:
                name = (o.get("name") or "").strip()
                low = name.lower()
                if shape == "winner":
                    if low.startswith("under"):
                        continue  # Over/Under-priced winner market: the Over row is the Yes price
                    if low.startswith("over"):
                        side = "yes"
                    elif low in ("yes", "") or o.get("description") is not None:
                        side = "yes"
                    else:
                        continue
                else:
                    if low.startswith("over"):
                        side = "over"
                    elif low.startswith("under"):
                        side = "under"
                    else:
                        continue
                player, team_hint = _player_of(o)
                if not player or o.get("price") is None or (player, side) in seen:
                    continue
                seen.add((player, side))
                rows.append({
                    "event_id": event_obj.get("id"), "commence_time": event_obj.get("commence_time") or "",
                    "home_team": event_obj.get("home_team"), "away_team": event_obj.get("away_team"),
                    "book": bkey, "market": mkey, "response_key": market.get("key", ""),
                    "player": player, "team_hint": team_hint, "side": side,
                    "price": int(o["price"]), "point": o.get("point"),
                })
    return rows


def evaluate_completeness(event_obj, sport=""):
    """Per (book, market): board size and the priced gate for the market's shape.

    winner: outcomes = listed Yes outcomes; priced iff outcomes >= GAP_CAPTURE_WINNER_MIN_OUTCOMES.
    ou:     outcomes = listed rows; two_sided_players = players with both Over and Under;
            priced iff two_sided_players >= GAP_CAPTURE_OU_MIN_PLAYERS."""
    shapes = {s["key"]: s["shape"] for s in _specs(sport)}
    out = {}
    for row in flatten_gap_markets(event_obj, sport):
        key = (row["book"], row["market"])
        rec = out.setdefault(key, {"book": row["book"], "market": row["market"],
                                   "shape": shapes[row["market"]], "outcomes": 0,
                                   "players": [], "_sides": {}})
        rec["outcomes"] += 1
        if row["player"] not in rec["_sides"]:
            rec["players"].append(row["player"])
            rec["_sides"][row["player"]] = set()
        rec["_sides"][row["player"]].add(row["side"])
    recs = []
    for key in sorted(out):
        rec = out[key]
        sides = rec.pop("_sides")
        if rec["shape"] == "winner":
            rec["two_sided_players"] = 0
            rec["priced"] = rec["outcomes"] >= GAP_CAPTURE_WINNER_MIN_OUTCOMES
        else:
            rec["two_sided_players"] = sum(1 for s in sides.values() if {"over", "under"} <= s)
            rec["priced"] = rec["two_sided_players"] >= GAP_CAPTURE_OU_MIN_PLAYERS
        recs.append(rec)
    return recs


def game_is_priced(completeness):
    """A game counts as priced when ANY book clears the gate for ANY gap market."""
    return any(r["priced"] for r in completeness)


def _credits_of(client, default):
    try:
        v = int(getattr(client, "credits_last", None))
        return v if v >= 0 else default
    except (TypeError, ValueError):
        return default


def accumulate_gap(sport, snapshot=None, client=None, guard=True, now=None, max_credits=0):
    """One gap-capture pass for `sport`: buy the gap markets for events inside a snapshot window.

    Mirrors first_scorer.accumulate_micro: raw payloads are written FIRST, per event per
    snapshot; the summary (with completeness + priced flags) is written after. Returns the run
    summary dict (also written to the per-sport latest pointer)."""
    from nba.odds.parlayapi import ParlayApiClient
    client = client or ParlayApiClient()
    markets = requested_markets(sport)
    now = now or datetime.now(timezone.utc)
    date = now.date().isoformat()
    month = f"{now.year:04d}-{now.month:02d}"
    spent = 0
    if guard:
        a0 = credit_ledger.allowance(sport, 1, now.date(), client.credits_remaining)
        if not a0.ok:
            result = {"sport": sport, "kind": "gap_capture", "date": date, "skipped": True,
                      "reason": a0.reason, "credits_spent": 0}
            logger.warning("gap_capture SKIPPED: %s", a0.reason)
            return result
    slate = client.get_slate(sport)
    c = _credits_of(client, 1)
    spent += c
    if guard:
        credit_ledger.record(sport, month, c)
    targets = []
    for ev in slate or []:
        label = snapshot_label(minutes_to_tip(ev.get("commence_time"), now))
        if label is None:
            continue
        if snapshot is not None and label != snapshot:
            continue
        targets.append((label, ev))
    if guard and targets:
        a = credit_ledger.allowance(sport, len(targets) * len(markets), now.date(),
                                     client.credits_remaining, run_cap=max_credits)
        granted = (a.credits // len(markets)) if a.ok else 0
        if granted < len(targets):
            logger.warning("gap_capture: budget buys %d of %d events (%s)", granted, len(targets), a.reason)
        targets = targets[:granted]
    summaries, event_spend = [], 0
    try:
        for label, ev in targets:
            eid = ev.get("id")
            if not eid:
                continue
            obj = client.get_event_props(sport, eid, markets)
            event_spend += _credits_of(client, len(markets))
            if not obj:
                continue
            # RAW FIRST: the untouched per-event payload lands before any derived row exists.
            storage.write_bytes(json.dumps(obj).encode(), gap_capture_raw_key(sport, date, eid, label))
            completeness = evaluate_completeness(obj, sport)
            summaries.append({
                "event_id": eid, "commence_time": ev.get("commence_time"),
                "home_team": ev.get("home_team"), "away_team": ev.get("away_team"),
                "snapshot": label, "completeness": completeness, "priced": game_is_priced(completeness),
                "rows": flatten_gap_markets(obj, sport),
            })
    finally:
        if guard:
            credit_ledger.record(sport, month, event_spend)
        spent += event_spend
    if summaries:
        storage.write_bytes(json.dumps(summaries, default=str).encode(),
                            gap_capture_summary_key(sport, date, snapshot or "auto"))
    result = {"sport": sport, "kind": "gap_capture", "date": date, "snapshot": snapshot or "auto",
              "markets": markets, "events_targeted": len(targets), "events_banked": len(summaries),
              "games_priced": sum(1 for s in summaries if s["priced"]),
              "credits_spent": spent, "credits_remaining": client.credits_remaining,
              "timestamp": datetime.now(timezone.utc).isoformat()}
    storage.write_bytes(json.dumps(result, default=str).encode(), gap_capture_latest_key(sport))
    logger.info("gap_capture: %s", result)
    return result
