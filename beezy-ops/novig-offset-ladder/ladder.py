"""ladder -- MAK-01 Novig offset ladder: preregistration constants + pure decision helpers.

Spec: ~/workspace/beezy/novig-offset-ladder-preregistration-DRAFT-2026-11-24.md (RATIFIED Nov 24, 2026).
Built literally from the draft; every interpretation of an ambiguous clause is recorded in
~/workspace/beezy/novig-offset-ladder-note.md.

Rung assignment reuses the repo's own MAK-01 encoding in ev.novig.live_maker
(assign_rung / LiveMakerConfig), so the paper ladder and the dark live lane can never
drift apart on assignment.

AMENDMENT (RUL-20261129, Nov 29, 2026): clean-rung prices are NOT computed with the
repo's ev.novig.maker.quote_bid. That function's best_bid + 1c cap and behind-book
refusal collapsed the 1c/2c/3c rungs onto identical prices (Neon conformity review).
Clean prices are computed locally by clean_price() below: the literal fixed offset
floor(consensus - rung_offset) on Novig's 0.005 grid, with only a post-only ceiling
(price at most best_ask - 0.005, never cross). A clean quote may rest at or behind
the current best bid. Control still runs ev.novig.maker.decide() untouched.
"""

from __future__ import annotations

import hashlib
import math
from datetime import datetime

# ---------------------------------------------------------------- preregistration constants
QUOTE_LIABILITY_USD = 10.0          # section 3: $10 notional liability per quote
MIN_LONO_BOOKS = 4                  # section 3: clean arms require >= 4 LONO books
CLEAN_DISP_MAX = 0.02               # section 3: clean arms pause above 2.0pp LONO dispersion
T_START_MIN = 240.0                 # section 3: pregame only, T-4h ...
T_STOP_MIN = 15.0                   # section 3: ... to T-15m hard stop
POLL_SEC = 90                       # section 5: consensus heartbeat poll 60-120s (hard max 3 min)
BAND_PP_DEFAULT = 0.005             # section 5: refreshed consensus within +/-0.5c of anchor
BAND_PP_RUNG_1C = 0.003             # section 5: +/-0.3c on the 1c rung
FAVORABLE_MOVE_PP = 0.010           # section 5: >1.0c move in our favor -> cancel/reprice
MAX_QUOTE_AGE_SEC = 3600            # section 5: quote life up to 60 min while band holds
# Shock guard (section 5), as amended by RUL-20261129 (Nov 29, 2026). The preregistered
# rule is a 5-minute rule (">=2 books move >=1.5pp within 5 minutes"); the free consensus
# snapshots only arrive ~every 30 minutes, so the cross-snapshot check drift-scales its
# 1.5pp thresholds by sqrt(30/5) ~= 2.45 -> 3.7pp, and a fast LOCAL proxy on the runner's
# own 90-second Novig book polls carries the literal 1.5pp / 5-minute rule (runner.py).
SNAPSHOT_SHOCK_DISP_JUMP_PP = 0.037  # cross-snapshot: dispersion jump > +3.7pp (drift-scaled)
SNAPSHOT_SHOCK_BOOK_MOVE_PP = 0.037  # cross-snapshot: >=2 books move >=3.7pp same direction
LOCAL_SHOCK_MOVE_PP = 0.015          # local proxy: Novig mid/touch moves >=1.5pp ...
LOCAL_SHOCK_WINDOW_SEC = 300         # ... within 5 minutes on the 90s poll
LOCAL_SHOCK_HISTORY_SEC = 600        # local proxy sample retention
SHOCK_BOOKS_MIN = 2
SHOCK_COOLDOWN_SEC = 300            # section 5: 5-minute cooldown after a shock cancel
BURST_FILLS = 3                     # section 7: >=3 fills in same game within 60s ...
BURST_WINDOW_SEC = 60
BURST_COOLDOWN_SEC = 600            # ... cancels that game's quotes for 10 minutes
PEAK_WIDEN_PP = 0.010               # section 5: sub-3c quotes widen +1.0c in peak windows
PEAK_1C_DISP_MAX = 0.015            # section 5: 1c quoting resumes when dispersion <= 1.5pp
PER_MARKET_NET_CAP_USD = 20.0       # section 7: per-market net <= 2x quote size
PER_GAME_NET_CAP_USD = 40.0         # section 7: per-game correlated net <= 4x quote size
UNKNOWN_HALT_RATE = 0.02            # section 7: UNKNOWN > 2.0% halts the lane
UNKNOWN_HALT_MIN_N = 20
API_ERROR_HALT_CYCLES = 3           # section 7: 3 consecutive API errors halt the lane
DRIFT_BREAKER_PP = 1.50             # section 7: rolling 30-fill mean drift > +1.50pp halts rung/family
DRIFT_BREAKER_N = 30
NCM_BREAKER_N = 50                  # section 7: rolling 50-fill NCM < 0 halts rung/family
SETTLE_FIRST_PASS_H = 2.0           # section 6: T+2h reconciliation
SETTLE_SECOND_PASS_H = 24.0         # section 6: T+24h reconciliation
FILLS_PER_RUNG_TARGET = 160         # section 6: judging sample
MIN_GAME_DAYS = 14                  # section 6: over at least 14 game-days

# Freshness gates for NEW quoting, per league (NOV-03 assembly practice; the upstream
# snapshots republish roughly every 30 min, so these are publication-cadence gates,
# not the section-5 heartbeat, which is our own 90s poll).
FRESHNESS_GATE_MIN = {"NFL": 25.0, "NHL": 45.0, "NBA": 45.0}
STALE_CYCLES_KILL = 2               # 2 consecutive FAILED fetch cycles per league -> cancel its quotes
STALE_KILL_AGE_MIN = 65.0           # section 5 stale-feed kill, keyed to the upstream heartbeat:
                                    # snapshots publish ~every 30 min, so 2 consecutive missed
                                    # heartbeats = no new snapshot for ~60+ min -> cancel its quotes.
                                    # (The freshness gates above govern NEW placements only.)

# Strata (section 3). NHL SOG splits by Novig spread; everything else needs spread >= 5c.
NHL_SOG_STRATUM1_MIN_SPREAD = 0.08
STRATUM_MIN_SPREAD = 0.05
LADDER_STATS = {
    "NHL": {"sog"},
    "NBA": {"points", "rebounds", "threes"},
    "NFL": {"rec_yds", "rush_yds", "receptions"},
}

# Peak lineup/news windows (section 5), minutes before commence.
PEAK_WINDOWS_MIN = {"NBA": (35.0, 20.0), "NHL": (30.0, 15.0)}


def stratum_for(league: str, stat: str, novig_spread: float | None) -> int | None:
    """-> stratum 1/2/3 or None when the market is outside the study population."""
    if stat not in LADDER_STATS.get(league, set()):
        return None
    if novig_spread is None:
        return None
    if league == "NHL":  # sog only
        if novig_spread >= NHL_SOG_STRATUM1_MIN_SPREAD:
            return 1
        if novig_spread >= STRATUM_MIN_SPREAD:
            return 2
        return None
    return 3 if novig_spread >= STRATUM_MIN_SPREAD else None


def cluster_key(game_key: str, league: str, stat: str) -> str:
    return f"{game_key}|{league}|{stat}"


def band_pp(rung: str) -> float:
    return BAND_PP_RUNG_1C if rung == "rung_1c" else BAND_PP_DEFAULT


def in_peak_window(league: str, mins_to_start: float) -> bool:
    w = PEAK_WINDOWS_MIN.get(league)
    if w is None:
        return False
    hi, lo = w
    return lo <= mins_to_start <= hi


def effective_offset_c(rung: str, league: str, mins_to_start: float, disp: float) -> tuple[float | None, str]:
    """Offset (cents) a clean rung posts at right now, or (None, reason) when paused.

    Peak-window rule (section 5): inside the league's lineup window, sub-3c quotes widen
    +1.0c; the 1c rung instead pauses unless dispersion has settled to <= 1.5pp.
    """
    base = {"rung_1c": 1.0, "rung_2c": 2.0, "rung_3c": 3.0}.get(rung)
    if base is None:
        return None, "NOT_A_CLEAN_RUNG"
    if in_peak_window(league, mins_to_start) and base < 3.0:
        if rung == "rung_1c":
            if disp > PEAK_1C_DISP_MAX:
                return None, "PEAK_WINDOW_1C_PAUSED"
            return base, ""
        return base + PEAK_WIDEN_PP * 100.0, ""
    return base, ""


PRICE_GRID = 0.005                  # Novig's 0.5c tick grid


def _floor_grid(x: float) -> float:
    """Floor to the 0.005 grid, mirroring ev.novig.maker._floor_005 exactly."""
    return math.floor(x / PRICE_GRID + 1e-9) * PRICE_GRID


def clean_price(p_side: float | None, offset: float, ask_side: float | None) -> float | None:
    """Literal fixed-offset clean-rung price (RUL-20261129 amendment, replacing the
    repo quote_bid encoding): floor(consensus - offset) to the 0.5c grid, with ONLY a
    post-only ceiling -- the price is at most best_ask - 0.5c so a quote never crosses.
    There is NO best_bid + 1c cap and NO inside-book gate: the quote may rest at or
    behind the current best bid. Returns None only when no positive price exists."""
    if p_side is None:
        return None
    bid = _floor_grid(p_side - offset)
    if ask_side is not None:
        bid = min(bid, _floor_grid(ask_side - PRICE_GRID))
    if bid <= 0.0:
        return None
    return round(bid, 4)


def side_view(p_cons_over: float, bid_over: float | None, ask_over: float | None, side: str):
    """(p_cons_side, novig_bid_side, novig_ask_side) for side 'yes' (Over) or 'no' (Under)."""
    if side == "yes":
        return p_cons_over, bid_over, ask_over
    return (1.0 - p_cons_over,
            None if ask_over is None else 1.0 - ask_over,
            None if bid_over is None else 1.0 - bid_over)


def tie_break_side(tie_key: str) -> str:
    """Deterministic 50/50 hash tie-break (RUL-20261129 amendment, replacing the
    deterministic ties-to-Over rule): sha256 over the tie key
    (game, league, stat, market_id); even first byte -> 'yes' (Over), odd -> 'no'."""
    digest = hashlib.sha256(tie_key.encode("ascii", "replace")).digest()
    return "yes" if digest[0] % 2 == 0 else "no"


def pick_clean_side(p_cons_over: float, bid_over: float | None, ask_over: float | None,
                    bid_for_side, tie_key: str = "") -> tuple[str | None, float | None, str]:
    """Opportunistic one-sided choice (section 3): post whichever side sits further from
    consensus with genuine edge. A side is quotable when bid_for_side returns a price
    (clean_price never crosses by construction; the ask check below is a safety net).
    Among quotable sides we take the one whose existing best bid sits furthest below
    that side's consensus (largest gap = furthest from consensus). Exact gap ties are
    broken by the deterministic 50/50 hash tie-break on tie_key (RUL-20261129).
    bid_for_side(side, p_cons_side, bid_side, ask_side) -> (bid, reason).
    """
    options: list[tuple[float, str, float]] = []  # (gap, side, bid)
    reasons = []
    for side in ("yes", "no"):
        p_side, bid_side, ask_side = side_view(p_cons_over, bid_over, ask_over, side)
        bid, reason = bid_for_side(side, p_side, bid_side, ask_side)
        if bid is None:
            reasons.append(f"{side}:{reason}")
            continue
        if ask_side is not None and bid >= ask_side:
            reasons.append(f"{side}:CROSSES_ASK")
            continue
        gap = (p_side - bid_side) if bid_side is not None else 1.0
        options.append((gap, side, bid))
    if not options:
        return None, None, ";".join(reasons)
    if len(options) == 1:
        return options[0][1], options[0][2], ""
    (g1, s1, b1), (g2, s2, b2) = options
    if abs(g1 - g2) > 1e-9:
        win = options[0] if g1 > g2 else options[1]
        return win[1], win[2], ""
    chosen = tie_break_side(tie_key)
    win = options[0] if options[0][1] == chosen else options[1]
    return win[1], win[2], ""


def shock_between(old_fairs: dict, new_fairs: dict, old_lo: dict | None, new_lo: dict | None) -> str | None:
    """News/lineup shock guard (section 5) between two consecutive snapshots of one market.
    old/new_fairs: {book: fair P(over)}; old/new_lo: leave_out dicts (disp, n_books).
    Returns a reason string or None."""
    if old_lo is not None and new_lo is not None:
        if float(new_lo["disp"]) - float(old_lo["disp"]) > SNAPSHOT_SHOCK_DISP_JUMP_PP:
            return "SHOCK_DISPERSION_JUMP"
        if int(old_lo["n_books"]) >= MIN_LONO_BOOKS and int(new_lo["n_books"]) < MIN_LONO_BOOKS:
            return "SHOCK_BOOKS_PULLED"
    moves = []
    for b, v in new_fairs.items():
        if b in old_fairs:
            moves.append(float(v) - float(old_fairs[b]))
    up = sum(1 for m in moves if m >= SNAPSHOT_SHOCK_BOOK_MOVE_PP)
    down = sum(1 for m in moves if m <= -SNAPSHOT_SHOCK_BOOK_MOVE_PP)
    if up >= SHOCK_BOOKS_MIN or down >= SHOCK_BOOKS_MIN:
        return "SHOCK_BOOKS_MOVED_TOGETHER"
    return None
