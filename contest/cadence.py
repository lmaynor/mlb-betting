"""Adaptive cadence for the contest's scheduled passes (OPS-216, policy per the Astra ruling of Dec 19, 2026).

The contest's burn problem (GCP-BURN-ITEMIZATION-2026-12-14): the mlb-betting service's billable instance time went 25x when
the contest arrived, driven by the every-minute scheduler pass fetching ESPN and re-syncing the slate around the clock, game
or no game. This module decides, on each scheduler tick, whether the expensive pass actually runs, from the slate state the
sync already maintains (contest_game rows: stored ESPN state and kickoff times, never the network).

The policy (CONTEST-CADENCE-ASTRA-2026-12-19, adopted by the owner the same day) runs TWO clocks on independent tier
schedules: the minute pass (scores, state sync, settlement, live prices) and the full refresh (the 17-day ESPN window plus
the BestBook pregame and ParlayAPI seed price passes). The tier is recomputed from the stored slate on every tick, in this
order (settlement exceptions first, then):

  * LIVE (a game in progress AND live betting enabled): minute pass 60 s, full refresh 1,200 s. The minute pass polls
    ESPN yesterday/today, syncs and settles, and pulls live prices (Kalshi, BestBook live) for the live games.
  * IMMINENT (a kickoff within 15 minutes, or a kickoff that has passed with the start still unconfirmed): minute pass
    60 s (ESPN and sync; live price pulls begin in the same pass that discovers a live game), full refresh 1,200 s.
  * SLEEP (2-8 AM Pacific, with no live game, imminent kickoff, or settlement exception): no pass runs at all; the gate
    holds every tick, so a sleeping service does no fetch or sync work. Leaving the window makes both clocks due, and
    that wake run counts as the period's scheduled refresh.
  * GAME_DAY (games scheduled today, America/Chicago, or an unfinished game remains while live betting is closed):
    minute pass 300 s (ESPN, sync, settlement; no routine live-market pulls), full refresh 3,600 s.
  * IDLE (none of the above): minute pass 1,800 s (ESPN, sync, settlement), full refresh 21,600 s.

The tiers are purely game-state-driven: no Saturday/Sunday or CFP-date overrides (a dense weekend sits in LIVE on its
own; a Monday-night championship gets the same treatment).

The 60-second tiers gate on NOMINAL MINUTE SLOTS, one execution per slot, not on elapsed time between pass starts: with
a start-to-start comparison, a tick landing just under 60 s after the previous start is skipped and the gap stretches to
~120 s, which the 90-second live-quote rule (contest.slips, live_quote_max_age_s) cannot feed. The ruling's freshness
arithmetic (60 s tick phase + 5 s dispatch + 15 s processing/write = an 80 s worst-case stored-quote age) is conditional
on a production timing budget that has NOT been measured yet; this module implements the slot gate, and contest.slips
enforces the 80 s availability cutoff at request time, but the 80 s bound itself is not claimed as established anywhere.

The organiser switch `engine_armed` is NOT a cadence input: it controls organiser operations, not polling. (It used to
force the IDLE tier, which is what starved live quotes on Dec 19, 2026 -- five live placements refused QUOTE_STALE with
stored quotes 337-386 s old while the board showed live prices; PR #497 first stopped the override from demoting the
LIVE tier, and this policy completes the removal.)

Settlement correctness outranks the savings: a pass that runs settles every final it sees (contest.sync), and two
stored-state guards force a pass even when the tier says wait -- a final game still holding pending bets, and a game
more than six hours past kickoff that was never marked final. A guard-forced pass runs NARROWED (decision scope
"settlement"): ESPN, state sync, and settlement only. Pending bets never force price pulls (no Kalshi or BestBook live
pulls in the minute pass, no BestBook pregame or ParlayAPI seed passes behind a guard-forced refresh).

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
PT = ZoneInfo("America/Los_Angeles")

LIVE, IMMINENT, GAME_DAY, IDLE, SLEEP = "live", "imminent", "game_day", "idle", "sleep"
# The two clocks, per tier (seconds between executed passes; None = the pass never runs on this tier).
MINUTE_INTERVAL_S = {LIVE: 60, IMMINENT: 60, GAME_DAY: 300, IDLE: 1800, SLEEP: None}
REFRESH_INTERVAL_S = {LIVE: 1200, IMMINENT: 1200, GAME_DAY: 3600, IDLE: 21600, SLEEP: None}
IMMINENT_S = 900                 # a game starting within 15 minutes puts the slate on the imminent tier
OVERDUE_S = 6 * 3600             # a game this far past kickoff and still not final forces a pass (settlement guard)
SLEEP_START_H, SLEEP_END_H = 2, 8   # the overnight window, Pacific: 2 AM (inclusive) to 8 AM (exclusive)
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


def _in_sleep_window(now: datetime) -> bool:
    return SLEEP_START_H <= now.astimezone(PT).hour < SLEEP_END_H


def _sleep_until(now: datetime) -> datetime:
    """The end of the current sleep window (8 AM Pacific today; `now` is inside the window when this is called)."""
    return now.astimezone(PT).replace(hour=SLEEP_END_H, minute=0, second=0, microsecond=0)


def _minute_slot(dt: datetime) -> datetime:
    """The nominal minute slot a timestamp belongs to (the LIVE/IMMINENT gate: one execution per slot)."""
    return dt.replace(second=0, microsecond=0)


def slate_tier(games: list[dict], now: datetime, live_enabled: bool) -> tuple[str, str]:
    """(tier, reason) from the stored slate alone. Pure: no engine, no network. Priority: LIVE, IMMINENT, SLEEP,
    GAME_DAY, IDLE (the settlement guards are evaluated separately, ahead of the tier, in decide())."""
    today_ct = now.astimezone(CT).date()
    imminent: str | None = None
    game_day: str | None = None
    any_live = False
    for g in games:
        if g["status"] in ("final", "void"):
            continue
        if _is_live(g):
            if live_enabled:
                return LIVE, "game_in_progress"
            # an unfinished game while live betting is closed holds the game-day tier, whatever the date;
            # a game in progress also blocks the SLEEP tier (its entry condition is "no game in progress")
            any_live = True
            game_day = game_day or "unfinished_game_live_betting_closed"
            continue
        commence = parse_ts(g["commence_time"])
        delta = (commence - now).total_seconds()
        if 0 <= delta <= IMMINENT_S:
            imminent = imminent or "game_starts_within_15m"
        elif delta < 0:
            # kickoff has passed and ESPN still reports the game unstarted: the start is unconfirmed, and the
            # tier stays imminent (the ruling) rather than dropping back to game-day polling
            imminent = imminent or "kickoff_passed_unconfirmed"
        if commence.astimezone(CT).date() == today_ct:
            game_day = game_day or "games_today"
    if imminent:
        return IMMINENT, imminent
    if not any_live and _in_sleep_window(now):
        return SLEEP, "overnight_sleep_window"
    if game_day:
        return GAME_DAY, game_day
    return IDLE, "no_games_today"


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

    Returns {tier, reason, interval_s, due, scope, last_run_at, next_due_at, tier_changed, settlement_guard,
    woke_from_sleep}. `interval_s` is THIS pass kind's interval on the tier (the two clocks run independently; None
    on the SLEEP tier, where nothing runs). `scope` is "settlement" when the pass is due only because a settlement
    guard forced it: the pass then does ESPN/state/settlement work only, never price pulls. The organiser switch
    `engine_armed` is not consulted: it is not a cadence input."""
    games = store.games_of(engine, contest["id"])
    tier, reason = slate_tier(games, now, live_enabled=bool(contest["rules"].live_enabled))
    interval = (MINUTE_INTERVAL_S if pass_kind == PASS_MINUTE else REFRESH_INTERVAL_S)[tier]
    prev = store.pass_state(engine, contest["id"], pass_kind)
    last = parse_ts(prev["last_run_at"]) if prev and prev.get("last_run_at") else None
    guard = _settlement_guard(engine, contest, games, now)
    woke = bool(prev and prev.get("tier") == SLEEP and tier != SLEEP)
    if interval is None:
        tier_due = False
    elif pass_kind == PASS_MINUTE and interval == 60:
        # one execution per nominal minute slot: a tick in a new slot is due even if it lands just under
        # 60 s after the previous pass start (the elapsed-time comparison skipped exactly that tick)
        tier_due = last is None or _minute_slot(last) < _minute_slot(now)
    else:
        tier_due = last is None or (now - last).total_seconds() >= interval
    if woke:
        tier_due = True                     # the wake run counts as the new period's scheduled pass, both clocks
    due = guard is not None or tier_due
    if due:
        next_due = store.iso(now)
    elif tier == SLEEP:
        next_due = store.iso(_sleep_until(now))
    elif pass_kind == PASS_MINUTE and interval == 60:
        next_due = store.iso(_minute_slot(now) + timedelta(seconds=60))
    else:
        next_due = store.iso(last + timedelta(seconds=interval))
    changed = bool(prev and prev.get("tier") and prev["tier"] != tier)
    decision = {"tier": tier, "reason": guard or reason, "interval_s": interval, "due": due,
                "scope": "settlement" if (due and not tier_due) else "full",
                "last_run_at": prev["last_run_at"] if prev else None,
                "next_due_at": next_due,
                "tier_changed": changed, "settlement_guard": guard, "woke_from_sleep": woke}
    if changed:
        logger.info("contest cadence tier change contest=%s pass=%s tier=%s reason=%s interval_s=%s next_due=%s",
                    contest["id"], pass_kind, tier, decision["reason"], interval, decision["next_due_at"])
    return decision


def gate(engine, contest: dict, now: datetime, pass_kind: str) -> dict:
    """decide() plus bookkeeping: a due tick records the run (the passes are idempotent and the scheduler retries
    on the next tick, so a pass that dies mid-run is simply due again by the clock)."""
    decision = decide(engine, contest, now, pass_kind)
    if decision["due"]:
        store.record_pass(engine, contest["id"], pass_kind, decision["tier"], now)
    return decision
