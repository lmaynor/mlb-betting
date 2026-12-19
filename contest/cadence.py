"""Adaptive cadence for the contest's scheduled passes (OPS-216).

The contest's burn problem (GCP-BURN-ITEMIZATION-2026-12-14): the mlb-betting service's billable instance time went 25x when
the contest arrived, driven by the every-minute scheduler pass fetching ESPN and re-syncing the slate around the clock, game
or no game. This module decides, on each scheduler tick, whether the expensive pass actually runs, from the slate state the
sync already maintains (contest_game rows: stored ESPN state and kickoff times, never the network):

  * LIVE tier (60 s, the historical every-minute cadence, unchanged): a game is in progress on the stored state, or one
    starts within 15 minutes. Live quotes and the 90-second live-quote rule depend on this tempo.
  * GAME-DAY tier (300 s): games are scheduled today (America/Chicago) but none is live or imminent.
  * IDLE tier (600 s): no games today.

The organiser switch `engine_armed` (ContestRules, default OFF) forces the IDLE tier whatever the slate says: the dormant
posture. Placement does not depend on the pass tempo (placement re-verifies a stale pregame quote against a fresh pull,
OPS-110), so a 5/10-minute board stays safe to bet against while dormant. One exception, learned the hard way: while a
game is in progress (or imminent) AND live betting is enabled, the switch does NOT demote the slate's LIVE tier. Live
placement has no re-verify path: it enforces a 90-second quote age (contest.slips, live_quote_max_age_s) that a
600-second pass cannot feed, so holding the tier refused every live bet as QUOTE_STALE while the board still showed
live prices (Dec 19, 2026: five straight refusals on a live alt, stored quote 337-386 s old at placement;
CONTEST-LIVE-ALT-TENN-INCIDENT-2026-12-19.md). The dormant savings are untouched whenever nothing is live or live
betting is closed.

Settlement correctness outranks the savings: a pass that runs settles every final it sees (contest.sync), and two stored-state
guards force a pass even when the tier says wait -- a final game still holding pending bets, and a game more than six hours
past kickoff that was never marked final. A final is therefore graded at the first executed pass after it ends.

Tier changes are logged (tier, reason, next interval) on the `contest.cadence` logger and reported in every pass response.
Pass timing state lives in contest_pass_state (one row per contest and pass kind), so a service restart never resets it.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from contest import store
from contest.slips import parse_ts

logger = logging.getLogger("contest.cadence")

CT = ZoneInfo("America/Chicago")

LIVE, GAME_DAY, IDLE = "live", "game_day", "idle"
INTERVAL_S = {LIVE: 60, GAME_DAY: 300, IDLE: 600}
IMMINENT_S = 900                 # a game starting within 15 minutes puts the slate on the live tier
OVERDUE_S = 6 * 3600             # a game this far past kickoff and still not final forces a pass (settlement guard)
PASS_MINUTE, PASS_REFRESH = "minute", "refresh"


def _is_live(g: dict) -> bool:
    """In progress on the stored state: ESPN has reported a state carrying scores (the same test service._game_status uses)."""
    if g["status"] in ("final", "void"):
        return False
    raw = g.get("state_json")
    if not raw:
        return False
    try:
        st = json.loads(raw)
    except (TypeError, ValueError):
        return False
    return isinstance(st, dict) and "home_score" in st


def slate_tier(games: list[dict], now: datetime) -> tuple[str, str]:
    """(tier, reason) from the stored slate alone. Pure: no engine, no network."""
    today_ct = now.astimezone(CT).date()
    game_day = False
    for g in games:
        if g["status"] in ("final", "void"):
            continue
        if _is_live(g):
            return LIVE, "game_in_progress"
        commence = parse_ts(g["commence_time"])
        if timedelta(0) <= commence - now <= timedelta(seconds=IMMINENT_S):
            return LIVE, "game_starts_within_15m"
        if commence.astimezone(CT).date() == today_ct:
            game_day = True
    return (GAME_DAY, "games_today") if game_day else (IDLE, "no_games_today")


def _settlement_guard(engine, contest: dict, games: list[dict], now: datetime) -> str | None:
    """A stored-state reason a pass must run now whatever the tier says, or None."""
    if store.has_pending_bets_on_final_games(engine, contest["id"]):
        return "final_game_has_pending_bets"
    horizon = now - timedelta(seconds=OVERDUE_S)
    for g in games:
        if g["status"] not in ("final", "void") and parse_ts(g["commence_time"]) < horizon:
            return "game_overdue_unfinaled"
    return None


def decide(engine, contest: dict, now: datetime, pass_kind: str) -> dict:
    """The cadence decision for one scheduler tick. `contest` is a store.contest_by_slug row (carries the parsed rules).

    Returns {tier, reason, interval_s, due, last_run_at, next_due_at, tier_changed, settlement_guard}. The tier the slate
    earns is reported even when the engine switch overrides it (reason `engine_off`); a settlement guard overrides both the
    tier wait and the switch (reason is the guard's)."""
    games = store.games_of(engine, contest["id"])
    tier, reason = slate_tier(games, now)
    if not contest["rules"].engine_armed and not (tier == LIVE and contest["rules"].live_enabled):
        # The dormant override yields only while live betting is open on a live (or imminent) game: the live
        # placement path enforces a 90 s quote age with no re-verify, so a 600 s pass would refuse every live
        # bet as QUOTE_STALE (see the module docstring). With live betting closed, dormant holds as before.
        tier, reason = IDLE, "engine_off"
    interval = INTERVAL_S[tier]
    prev = store.pass_state(engine, contest["id"], pass_kind)
    last = parse_ts(prev["last_run_at"]) if prev and prev.get("last_run_at") else None
    guard = _settlement_guard(engine, contest, games, now)
    due = guard is not None or last is None or (now - last).total_seconds() >= interval
    changed = bool(prev and prev.get("tier") and prev["tier"] != tier)
    decision = {"tier": tier, "reason": guard or reason, "interval_s": interval, "due": due,
                "last_run_at": prev["last_run_at"] if prev else None,
                "next_due_at": store.iso(last + timedelta(seconds=interval)) if (last and not due) else store.iso(now),
                "tier_changed": changed, "settlement_guard": guard}
    if changed:
        logger.info("contest cadence tier change contest=%s pass=%s tier=%s reason=%s interval_s=%s next_due=%s",
                    contest["id"], pass_kind, tier, decision["reason"], interval, decision["next_due_at"])
    return decision


def gate(engine, contest: dict, now: datetime, pass_kind: str) -> dict:
    """decide() plus bookkeeping: a due tick records the run (the interval is measured between pass starts; the passes are
    idempotent and the scheduler retries on the next tick, so a pass that dies mid-run is simply due again by the clock)."""
    decision = decide(engine, contest, now, pass_kind)
    if decision["due"]:
        store.record_pass(engine, contest["id"], pass_kind, decision["tier"], now)
    return decision
