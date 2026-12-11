#!/usr/bin/env python3
"""Kalshi staleness screener — paper desk v2 (PAPER ONLY, no orders, ever).

Retrofit of the v1 desk (PAPER-DESK-V1.md) to the mandatory fixes in
Neon ruling RUL-20261129 (Q4). Until these fixes landed, no slate counted
toward the arming criteria; the 7-slate clock starts with the first
live slate graded under this grader.

WHAT CHANGED vs v1 (ruling Q4, mandatory):
  1. POSITION DEDUPLICATION: max 1 entry per (game, market_type, strike,
     side) per 15-minute cooldown; max 1 concurrent open position per
     (game, market_type). Re-fires inside a cooldown / while a position
     is open are counted as suppressed, never traded.
  2. ENTRY BOUNDS: entries restricted to 20c..80c inclusive (blocks the
     26c tail traps). POWER DEVIG (v2.1): the screener now banks a
     power-devigged peak figure (gap_devig_power_peak_c, from the
     two-sided peak_panel; live episodes from 2026-11-30T06:21Z onward).
     The tradeable cut consumes the POWER figure for any episode that
     carries one; episodes without it (the Nov 29 replay bank) keep the
     banked multiplicative figure. Every graded row records the method
     that governed it: devig_method="banked_power" or
     "banked_multiplicative". See PAPER-DESK-V2.md (v2.1 note).
  3. TRIPLE EXIT GRADING, each net of exact Kalshi taker fees (executor
     fees.fee_total, imported verbatim) PLUS 1.0c slippage per contract
     per round trip:
       (a) active exit: passive take-profit at the entry devigged fair
           (entry + banked devigged open gap; disabled when that gap is
           <= 0 or unbanked) / 60-second time stop / -6c adverse stop,
           graded from our own Kalshi book tapes at tape observations;
       (b) mark-to-episode-close: exit at the best bid for our side on
           the first usable tape row at/after episode close, searching
           up to +5 minutes past close;
       (c) hold-to-settlement (the v1 read; a v1-identical column
           without slippage is kept alongside for exact comparability).
  4. STRICT STRATIFICATION: all results per (market_type x leader_class)
     cell. Pooled figures appear only as a labeled diagnostic.
  5. ARMING SCORECARD (live-origin v2 rows only): per cell, the ruling's
     six criteria with met/failed state and counts. See scorecard().

ENTRY RULE (paper, unchanged from v1 where the ruling is silent): at
episode flag time take Kalshi's side at the banked takeable price
(kalshi_price_open_c). Size = min($10, depth_usd_at_flag) notional,
whole contracts. TRADEABLE CUT (unchanged): gap_devig_peak_c >= 4.5,
duration_s >= 3.0, depth >= $250 (tier 1; >= $500 flagged tier 2).

SURFACE: NBA live only (pregame excluded per the v1 devig finding).

Usage:
  paper_desk.py --replay     re-grade origin=replay bank (diagnostic
                             baseline; does NOT count toward arming)
  paper_desk.py --daily      grade origin=live episodes not yet graded,
                             then print the arming scorecard
  paper_desk.py --scorecard  print the arming scorecard from the ledger
Ledger: paper_ledger.jsonl (append-only; v2 rows carry
grader_version=2 and are deduped by (episode_id, grader_version), so
the v1 rows remain untouched and readable).
"""
import argparse
import bisect
import glob
import importlib.util
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
NBA_DIR = os.path.expanduser("~/workspace/beezy/live-sniper-signals/nba")
LEDGER = os.path.join(HERE, "paper_ledger.jsonl")
FEES_PATH = os.path.join(NBA_DIR, "executor", "fees.py")
TAPE_FILES = [os.path.join(NBA_DIR, "nba_kalshi_books_fastml.jsonl"),
              os.path.join(NBA_DIR, "nba_kalshi_books.jsonl")]

_spec = importlib.util.spec_from_file_location("executor_fees", FEES_PATH)
fees = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fees)

GRADER_VERSION = 2
DEVIG_MIN_C = 4.5
DUR_MIN_S = 3.0
TIER1_DEPTH = 250.0
TIER2_DEPTH = 500.0
NOTIONAL_CAP = 10.0
ENTRY_MIN_C = 20.0
ENTRY_MAX_C = 80.0
COOLDOWN_S = 900.0          # 15 minutes, ruling Q4
TIME_STOP_S = 60.0          # active exit time stop
ADVERSE_STOP_C = 6.0        # active exit adverse stop
SLIPPAGE_C = 1.0            # per contract per round trip
MARK_SEARCH_S = 300.0       # +5 min search past episode close for (b)
BOOTSTRAP_N = 2000
BOOTSTRAP_SEED = 20261129

MTYPE = {"moneyline": "ML", "spread": "Spread", "total": "Total"}
LEADER_CLASSES = ("pinnacle", "fanduel", "other_book", "exchange_led", "none")
MARKET_TYPES = ("ML", "Spread", "Total")

ESPN_ABBR = {"GSW": "GS", "NYK": "NY"}


def now_iso():
    return datetime.now(timezone.utc).isoformat()


# ---------------- episode / ledger loading ----------------

def load_episodes(origin):
    rows = []
    pat = re.compile(r"episodes_nba_live_(\d{4}-\d{2}-\d{2})\.jsonl$")
    for path in sorted(glob.glob(os.path.join(HERE, "episodes_nba_live_*.jsonl"))):
        m = pat.search(path)
        slate = m.group(1) if m else None
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                if r.get("surface") == "nba_live" and r.get("origin") == origin:
                    r["_slate_date"] = slate
                    rows.append(r)
    return rows


def load_ledger(version=None, origin=None):
    out = []
    if os.path.exists(LEDGER):
        with open(LEDGER) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                if version is not None and r.get("grader_version") != version:
                    continue
                if origin is not None and r.get("origin") != origin:
                    continue
                out.append(r)
    return out


# ---------------- finals resolution (our banks only; v1 verbatim) ----------------

def finals_from_espn_events():
    out = {}
    path = os.path.join(NBA_DIR, "nba_espn_events.jsonl")
    if not os.path.exists(path):
        return out
    with open(path) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("kind") == "scoreboard" and r.get("state") == "post" \
                    and r.get("hs") is not None and r.get("as") is not None:
                out[r["code"]] = (int(r["hs"]), int(r["as"]))
    return out


def finals_from_paper_summary():
    out = {}
    path = os.path.join(NBA_DIR, "nba_paper_summary.json")
    if not os.path.exists(path):
        return out
    try:
        s = json.load(open(path))
    except Exception:
        return out
    for code, g in (s.get("games") or {}).items():
        fin = g.get("final")
        if fin and "-" in fin:
            hs, as_ = fin.split("-", 1)
            try:
                out[code] = (int(hs), int(as_))
            except ValueError:
                pass
    return out


def resolve_final(ep, espn, summary):
    bb = ep["bb_event"].split("-")[-2:]
    if len(bb) != 2:
        return None, None, None
    away, home = bb
    forms = {
        away + home,
        ESPN_ABBR.get(away, away) + ESPN_ABBR.get(home, home),
        away + ESPN_ABBR.get(home, home),
        ESPN_ABBR.get(away, away) + home,
    }
    for code in forms:
        if code in espn:
            hs, as_ = espn[code]
            return hs, as_, "espn_events"
    for code in forms:
        if code in summary:
            hs, as_ = summary[code]
            return hs, as_, "paper_summary"
    return None, None, None


def settle(ep, hs, as_):
    """(won, reason) — v1 logic verbatim."""
    mkt = ep["market"]
    side = ep["side"]
    if mkt == "moneyline":
        tk = ep.get("tk") or ""
        team = tk.rsplit("-", 1)[-1] if "-" in tk else None
        bb = ep["bb_event"].split("-")[-2:]
        if team not in bb:
            return None, "ml_team_unresolved"
        team_score = hs if team == bb[1] else as_
        opp_score = as_ if team == bb[1] else hs
        yes_won = team_score > opp_score
        return (yes_won if side == "yes" else not yes_won), ""
    if mkt == "total":
        line = ep.get("line")
        if line is None:
            return None, "no_line"
        combined = hs + as_
        if combined == line:
            return None, "integer_line_no_kalshi_equivalent"
        yes_won = combined > line
        return (yes_won if side == "yes" else not yes_won), ""
    if mkt == "spread":
        team, line = ep.get("team"), ep.get("line")
        bb = ep["bb_event"].split("-")[-2:]
        if team not in bb or line is None:
            return None, "spread_team_unresolved"
        margin = (hs - as_) if team == bb[1] else (as_ - hs)
        if margin + line == 0:
            return None, "spread_push"
        yes_won = (margin + line) > 0
        return (yes_won if side == "yes" else not yes_won), ""
    return None, f"unknown_market_{mkt}"


# ---------------- our Kalshi book tapes (marks for exits a/b, dir60) ----------------

def _best_bid(levels):
    """Best (highest) bid price in dollars among levels with size > 0."""
    best = None
    for lv in levels or []:
        try:
            p, d = float(lv[0]), float(lv[1])
        except Exception:
            continue
        if d > 0 and (best is None or p > best):
            best = p
    return best


def load_tape_series(tickers, t_max):
    """tk -> (times[], [(bid_yes, bid_no), ...]) from our book tapes only.
    Only rows for the wanted tickers at t <= t_max are kept."""
    want = set(tickers)
    series = {tk: [] for tk in want}
    if not want:
        return {tk: ([], []) for tk in want}
    pat = re.compile(r'"tk": "(' + "|".join(re.escape(t) for t in want) + r')"')
    for path in TAPE_FILES:
        if not os.path.exists(path):
            continue
        with open(path) as f:
            for line in f:
                if '"tk"' not in line or not pat.search(line[:300]):
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                tk, t = r.get("tk"), r.get("t")
                if tk not in want or t is None or t > t_max:
                    continue
                ob = r.get("ob") or {}
                series[tk].append((t, _best_bid(ob.get("yes_dollars")),
                                    _best_bid(ob.get("no_dollars"))))
    out = {}
    for tk, rows_ in series.items():
        rows_.sort(key=lambda x: x[0])
        times, vals, seen = [], [], set()
        for t, by, bn in rows_:
            if t in seen:
                continue
            seen.add(t)
            times.append(t)
            vals.append((by, bn))
        out[tk] = (times, vals)
    return out


def _bid_at_or_before(ent, side, t):
    """(t_row, bid) of the last row <= t with a usable bid for side."""
    times, vals = ent
    i = bisect.bisect_right(times, t) - 1
    while i >= 0:
        by, bn = vals[i]
        bid = by if side == "yes" else bn
        if bid is not None:
            return times[i], bid
        i -= 1
    return None, None


def _mid_at_or_before(ent, side, t):
    """(t_row, mid) of the last row <= t where both bids exist."""
    times, vals = ent
    i = bisect.bisect_right(times, t) - 1
    while i >= 0:
        by, bn = vals[i]
        if by is not None and bn is not None:
            bid_s = by if side == "yes" else bn
            ask_s = 1.0 - (bn if side == "yes" else by)
            return times[i], (bid_s + ask_s) / 2.0
        i -= 1
    return None, None


def grade_active_exit(ent, side, t0, entry_c, tp_c):
    """(exit_price_c, exit_t, reason) or (None, None, ungradable_reason).
    Triggers are evaluated at tape observations inside (t0, t0+60s]."""
    times, vals = ent
    lo = bisect.bisect_right(times, t0)
    hi = bisect.bisect_right(times, t0 + TIME_STOP_S)
    window = []
    for i in range(lo, hi):
        by, bn = vals[i]
        bid = by if side == "yes" else bn
        if bid is not None:
            window.append((times[i], bid))
    if not window:
        near = bisect.bisect_right(times, t0 + 360.0) - bisect.bisect_left(times, t0 - 360.0)
        return None, None, ("no_tape_coverage" if near == 0
                            else "no_usable_rows_in_60s_window")
    for t, bid in window:
        bid_c = bid * 100.0
        if tp_c is not None and bid_c >= tp_c:
            return tp_c, t, "take_profit"
        if bid_c <= entry_c - ADVERSE_STOP_C:
            return bid_c, t, "adverse_stop"
    t, bid = window[-1]
    return bid * 100.0, t, "time_stop"


def grade_mark_close(ent, side, close_t):
    """(mark_price_c, mark_t) at the first usable bid row at/after the
    episode close, searching up to +MARK_SEARCH_S past close."""
    if close_t is None:
        return None, None, "no_close_t"
    times, vals = ent
    i = bisect.bisect_left(times, close_t)
    while i < len(times) and times[i] <= close_t + MARK_SEARCH_S:
        by, bn = vals[i]
        bid = by if side == "yes" else bn
        if bid is not None:
            return bid * 100.0, times[i], ""
        i += 1
    return None, None, "no_tape_row_within_5min_of_close"


def grade_dir60(ent, side, t0):
    """(correct|None, reason): Kalshi mid for our side at entry vs the
    last mid at/before entry+60s; predicted direction is up (the panel
    said our side was underpriced)."""
    t_e, m_e = _mid_at_or_before(ent, side, t0)
    if m_e is None:
        return None, "no_mid_at_entry"
    t_6, m_6 = _mid_at_or_before(ent, side, t0 + TIME_STOP_S)
    if m_6 is None or t_6 <= t_e:
        return None, "no_mid_move_sample"
    return (m_6 > m_e), ""


# ---------------- position identity ----------------

def market_type(ep):
    return MTYPE.get(ep.get("market"), ep.get("market"))


def strike_key(ep):
    if ep.get("market") == "moneyline":
        tk = ep.get("tk") or ""
        if "-" in tk:
            return tk.rsplit("-", 1)[-1]
        return ep.get("team")
    return ep.get("line")


def position_key(ep):
    return (ep.get("game"), market_type(ep), strike_key(ep), ep.get("side"))


# ---------------- funnel + dedup selection ----------------

def devig_cut_value(r):
    """The devigged peak governing the tradeable cut: the banked POWER
    figure when the episode carries one, else the banked multiplicative
    figure (v2.1; ruling Q4 mandates power devig for the arming read)."""
    p = r.get("gap_devig_power_peak_c")
    if p is not None:
        return p
    return r.get("gap_devig_peak_c") or 0


def devig_method_of(r):
    return ("banked_power" if r.get("gap_devig_power_peak_c") is not None
            else "banked_multiplicative")


def funnel(rows):
    """Sequential remainder funnel over the v2 entry rules."""
    f = {"total": len(rows)}
    has_depth = [r for r in rows if r.get("depth_usd_at_flag") is not None]
    f["depth_missing"] = len(rows) - len(has_depth)
    f["depth_missing_notes"] = dict(Counter(
        r.get("depth_note") for r in rows if r.get("depth_usd_at_flag") is None))
    d250 = [r for r in has_depth if r["depth_usd_at_flag"] >= TIER1_DEPTH]
    f["depth_below_250"] = len(has_depth) - len(d250)
    dev = [r for r in d250 if devig_cut_value(r) >= DEVIG_MIN_C]
    f["devig_below_4_5"] = len(d250) - len(dev)
    f["devig_governed_by"] = dict(Counter(devig_method_of(r) for r in d250))
    dur = [r for r in dev if (r.get("duration_s") or 0) >= DUR_MIN_S]
    f["duration_below_3s"] = len(dev) - len(dur)
    inb = [r for r in dur if ENTRY_MIN_C <= (r.get("kalshi_price_open_c") or -1) <= ENTRY_MAX_C]
    f["entry_below_20c"] = sum(1 for r in dur
                               if (r.get("kalshi_price_open_c") or -1) < ENTRY_MIN_C)
    f["entry_above_80c"] = sum(1 for r in dur
                               if (r.get("kalshi_price_open_c") or -1) > ENTRY_MAX_C)
    f["candidates_after_bounds"] = len(inb)
    f["tradeable_tier2_among_candidates"] = sum(
        1 for r in inb if r["depth_usd_at_flag"] >= TIER2_DEPTH)
    return f, inb


# ---------------- trade grading ----------------

def grade_trade(ep, ent, espn, summary):
    """Grade one dedup-selected episode under all three exit modes.
    Returns (row, '') or (None, pending_reason). Settlement is the gate:
    without a banked final the episode pends whole (v1 discipline)."""
    hs, as_, src = resolve_final(ep, espn, summary)
    if hs is None:
        return None, "final_not_found"
    won, reason = settle(ep, hs, as_)
    if won is None:
        return None, reason
    price_c = float(ep.get("kalshi_price_open_c") or 0)
    price = price_c / 100.0
    depth = ep.get("depth_usd_at_flag") or 0.0
    notional = min(NOTIONAL_CAP, depth)
    contracts = int(notional // price) if price > 0 else 0
    if contracts <= 0:
        return None, "zero_contracts"
    stake = contracts * price
    entry_fee = fees.fee_total(contracts, price)
    slip = SLIPPAGE_C / 100.0 * contracts
    t0 = ep.get("open_t")
    side = ep.get("side")

    # (c) hold-to-settlement: ruled (fees + slippage) and v1-identical
    settle_v1 = contracts * ((1.0 - price) if won else -price) - entry_fee
    settle_ruled = settle_v1 - slip

    # take-profit level: the entry devigged fair (banked devig, flagged)
    gap_open = ep.get("gap_devig_open_c")
    tp_c = None
    if gap_open is not None and gap_open > 0:
        tp_c = min(99.0, round(price_c + gap_open))

    # (a) active exit from our tapes
    a_price, a_t, a_how = grade_active_exit(ent, side, t0, price_c, tp_c)
    a_pnl = None
    if a_price is not None:
        ap = a_price / 100.0
        a_pnl = contracts * (ap - price) - entry_fee \
            - fees.fee_total(contracts, ap) - slip

    # (b) mark-to-episode-close (+5 min tape search past close)
    b_price, b_t, b_reason = grade_mark_close(ent, side, ep.get("close_t"))
    b_pnl = None
    if b_price is not None:
        bp = b_price / 100.0
        b_pnl = contracts * (bp - price) - entry_fee \
            - fees.fee_total(contracts, bp) - slip

    # v1 diagnostic mark (banked close price, v1 formula, no slippage)
    close_c = ep.get("kalshi_price_close_c")
    mark_v1 = None
    if close_c:
        cp = close_c / 100.0
        mark_v1 = contracts * (cp - price) - entry_fee - fees.fee_total(contracts, cp)

    # directional accuracy at 60s (mid-based, from tape)
    d60, d60_reason = grade_dir60(ent, side, t0)

    # settlement Brier inputs: panel fair (banked devig) vs entry ask
    brier_fair = brier_ask = None
    if gap_open is not None:
        fair_p = min(0.999, max(0.001, (price_c + gap_open) / 100.0))
        outcome = 1.0 if won else 0.0
        brier_fair = (fair_p - outcome) ** 2
        brier_ask = (price - outcome) ** 2

    row = {
        "episode_id": ep["episode_id"],
        "grader_version": GRADER_VERSION,
        "origin": ep.get("origin"),
        "slate_date": ep.get("_slate_date"),
        "game": ep.get("game"),
        "bb_event": ep.get("bb_event"),
        "market": ep.get("market"),
        "market_type": market_type(ep),
        "side": side,
        "team": ep.get("team"),
        "line": ep.get("line"),
        "strike_key": strike_key(ep),
        "position_key": list(position_key(ep)),
        "tk": ep.get("tk"),
        "open_utc": ep.get("open_utc"),
        "open_t": t0,
        "close_t": ep.get("close_t"),
        "entry_price_c": price_c,
        "close_price_c": close_c,
        "contracts": contracts,
        "stake_usd": round(stake, 4),
        "entry_fee_usd": round(entry_fee, 4),
        "slippage_usd": round(slip, 4),
        "leader_class": ep.get("leader_class"),
        "leader_book": ep.get("leader_book"),
        "steam": bool(ep.get("steam")),
        "gap_devig_peak_c": ep.get("gap_devig_peak_c"),
        "gap_devig_power_peak_c": ep.get("gap_devig_power_peak_c"),
        "gap_devig_open_c": gap_open,
        "gap_peak_c": ep.get("gap_peak_c"),
        "devig_method": devig_method_of(ep),
        "devig_flag": ("power_devig_banked_from_peak_panel"
                       if ep.get("gap_devig_power_peak_c") is not None
                       else "power_devig_not_recomputable_from_banked_episodes"),
        "duration_s": ep.get("duration_s"),
        "depth_usd": depth,
        "tier1_250": depth >= TIER1_DEPTH,
        "tier2_500": depth >= TIER2_DEPTH,
        "final_home": hs,
        "final_away": as_,
        "final_source": src,
        "won": won,
        "settle_pnl_usd": round(settle_ruled, 4),
        "settle_pnl_v1_usd": round(settle_v1, 4),
        "mark_close_v1_usd": (round(mark_v1, 4) if mark_v1 is not None else None),
        "tp_price_c": tp_c,
        "active_exit_price_c": a_price,
        "active_exit_t": a_t,
        "active_exit_how": a_how if a_price is not None else None,
        "active_ungradable_reason": ("" if a_price is not None else a_how),
        "active_pnl_usd": (round(a_pnl, 4) if a_pnl is not None else None),
        "mark_exit_price_c": b_price,
        "mark_exit_t": b_t,
        "mark_ungradable_reason": b_reason,
        "mark_pnl_usd": (round(b_pnl, 4) if b_pnl is not None else None),
        "dir60_correct": d60,
        "dir60_reason": d60_reason,
        "brier_fair": brier_fair,
        "brier_ask": brier_ask,
        "graded_utc": now_iso(),
    }
    return row, ""


def select_and_grade(candidates, tape, espn, summary, seed_rows):
    """Chronological dedup simulation. seed_rows are already-graded v2
    rows (their entries and occupancy are honored). Returns
    (new_rows, suppressed Counter, pending Counter)."""
    last_entry = {}
    open_pos = {}
    for r in seed_rows:
        pk = tuple(r["position_key"])
        last_entry[pk] = max(last_entry.get(pk, -1e18), r["open_t"])
        gm = (r["game"], r["market_type"])
        exit_t = r.get("active_exit_t") or r.get("close_t") or r["open_t"]
        open_pos[gm] = max(open_pos.get(gm, -1e18), exit_t)
    new_rows, suppressed, pending = [], Counter(), Counter()
    for ep in sorted(candidates, key=lambda e: e.get("open_t") or 0):
        pk = position_key(ep)
        gm = (ep.get("game"), market_type(ep))
        t0 = ep.get("open_t") or 0
        if pk in last_entry and t0 - last_entry[pk] < COOLDOWN_S:
            suppressed["cooldown_15m"] += 1
            continue
        if gm in open_pos and open_pos[gm] > t0:
            suppressed["concurrent_position"] += 1
            continue
        ent = tape.get(ep.get("tk"), ([], []))
        rec, reason = grade_trade(ep, ent, espn, summary)
        if rec is None:
            pending[reason] += 1
            continue
        new_rows.append(rec)
        last_entry[pk] = t0
        open_pos[gm] = rec.get("active_exit_t") or rec.get("close_t") or t0
    return new_rows, suppressed, pending


# ---------------- per-cell stats + arming scorecard ----------------

def _mode_stats(rows, pnl_key):
    graded = [r for r in rows if r.get(pnl_key) is not None]
    pnl = sum(r[pnl_key] for r in graded)
    cons = sum(r["contracts"] for r in graded)
    return {
        "n": len(graded),
        "ungradable": len(rows) - len(graded),
        "pnl_usd": round(pnl, 2),
        "c_per_contract": (round(100.0 * pnl / cons, 3) if cons else None),
    }


def cell_stats(rows):
    """All reads for one (market_type x leader_class) cell."""
    st = {
        "trades": len(rows),
        "contracts": sum(r["contracts"] for r in rows),
        "staked_usd": round(sum(r["stake_usd"] for r in rows), 2),
        "slates": sorted(set(r["slate_date"] for r in rows if r.get("slate_date"))),
        "games": sorted(set(r["game"] for r in rows)),
        "clusters": sorted(set((r["game"], r["market_type"]) for r in rows)),
        "active": _mode_stats(rows, "active_pnl_usd"),
        "mark": _mode_stats(rows, "mark_pnl_usd"),
        "settle": _mode_stats(rows, "settle_pnl_usd"),
        "wins": sum(1 for r in rows if r["won"]),
    }
    st["win_rate"] = round(st["wins"] / len(rows), 4) if rows else None
    st["settle_roi"] = (round(st["settle"]["pnl_usd"] / st["staked_usd"], 4)
                        if st["staked_usd"] else None)
    # steam split on the primary (active-exit) series
    for name, sub in (("steam", [r for r in rows if r["steam"]]),
                      ("non_steam", [r for r in rows if not r["steam"]])):
        st[name] = _mode_stats(sub, "active_pnl_usd")
    # per-slate active-exit c/contract (criterion 3 slate consistency)
    per_slate = {}
    for s in st["slates"]:
        sub = [r for r in rows if r.get("slate_date") == s]
        per_slate[s] = _mode_stats(sub, "active_pnl_usd")
    st["per_slate_active"] = per_slate
    # Brier means (settlement sanity gate)
    bf = [r["brier_fair"] for r in rows if r.get("brier_fair") is not None]
    ba = [r["brier_ask"] for r in rows if r.get("brier_ask") is not None]
    st["brier_fair"] = round(sum(bf) / len(bf), 5) if bf else None
    st["brier_ask"] = round(sum(ba) / len(ba), 5) if ba else None
    st["brier_n"] = len(bf)
    # directional accuracy per distinct cluster (first trade per cluster)
    by_cluster = {}
    for r in sorted(rows, key=lambda r: r["open_t"] or 0):
        by_cluster.setdefault((r["game"], r["market_type"]), r)
    dvals = [r["dir60_correct"] for r in by_cluster.values()
             if r.get("dir60_correct") is not None]
    st["dir_clusters_graded"] = len(dvals)
    st["dir_clusters_total"] = len(by_cluster)
    st["dir_accuracy"] = (round(sum(1 for v in dvals if v) / len(dvals), 4)
                          if dvals else None)
    # game concentration (criterion 2)
    if rows:
        tg = Counter(r["game"] for r in rows)
        st["max_game_trade_share"] = round(max(tg.values()) / len(rows), 4)
        gp = defaultdict(float)
        for r in rows:
            if r.get("active_pnl_usd") is not None:
                gp[r["game"]] += abs(r["active_pnl_usd"])
        tot = sum(gp.values())
        st["max_game_pnl_share"] = (round(max(gp.values()) / tot, 4)
                                    if tot > 0 else None)
    else:
        st["max_game_trade_share"] = None
        st["max_game_pnl_share"] = None
    st["bootstrap_active_lb_c"] = bootstrap_lb(rows)
    return st


def bootstrap_lb(rows, n_boot=BOOTSTRAP_N, seed=BOOTSTRAP_SEED):
    """Game-clustered bootstrap 90% lower bound of active-exit
    c/contract. Resamples games with replacement; statistic is the
    contract-weighted mean. Returns None when not computable."""
    by_game = defaultdict(lambda: [0.0, 0])
    for r in rows:
        if r.get("active_pnl_usd") is not None:
            by_game[r["game"]][0] += r["active_pnl_usd"]
            by_game[r["game"]][1] += r["contracts"]
    games = list(by_game.items())
    if len(games) < 2:
        return None
    rng = random.Random(seed)
    stats = []
    for _ in range(n_boot):
        pnl = cons = 0.0
        for _ in range(len(games)):
            _, (p, c) = games[rng.randrange(len(games))]
            pnl += p
            cons += c
        if cons:
            stats.append(100.0 * pnl / cons)
    if not stats:
        return None
    stats.sort()
    return round(stats[int(0.05 * len(stats))], 3)


def power_governed_slates(rows):
    """Slates in which EVERY graded trade was governed by the banked
    power devig (v2.1 slate-counting rule). Mixed or multiplicative
    slates are diagnostic and never count toward the 7-slate clock."""
    by_slate = {}
    for r in rows:
        s = r.get("slate_date")
        if s:
            by_slate.setdefault(s, []).append(r)
    return sorted(s for s, rs in by_slate.items()
                  if all(x.get("devig_method") == "banked_power" for x in rs))


def scorecard(live_rows):
    """The ruling's six per-cell arming criteria over live-origin v2
    rows. A cell is ARMED only if all six are met. Criterion 1 counts
    only power-governed slates (v2.1)."""
    cells = {}
    for mt in MARKET_TYPES:
        for lc in LEADER_CLASSES:
            rows = [r for r in live_rows
                    if r["market_type"] == mt and r["leader_class"] == lc]
            st = cell_stats(rows)
            crit = {}
            pslates = power_governed_slates(rows)
            crit["1_slates_ge_7"] = {
                "met": len(pslates) >= 7,
                "detail": (f"{len(pslates)} power-governed slates count toward "
                           f"the clock (need >= 7); {len(st['slates'])} slates "
                           f"graded in this cell, the rest diagnostic under "
                           f"the v2.1 slate-counting rule")}
            c2 = (len(st["clusters"]) >= 40 and st["trades"] >= 60
                  and len(st["games"]) >= 20
                  and (st["max_game_trade_share"] or 1) <= 0.20
                  and (st["max_game_pnl_share"] is not None
                       and st["max_game_pnl_share"] <= 0.35))
            crit["2_clustered_sample"] = {
                "met": bool(c2),
                "detail": (f"{len(st['clusters'])} clusters (need >= 40), "
                           f"{st['trades']} trades (need >= 60), "
                           f"{len(st['games'])} games (need >= 20), "
                           f"max game trade share {st['max_game_trade_share']} (<= 0.20), "
                           f"max game |active PnL| share {st['max_game_pnl_share']} (<= 0.35)")}
            pos_slates = sum(1 for s in st["per_slate_active"].values()
                             if (s["c_per_contract"] or -1e9) > 0)
            a_c = st["active"]["c_per_contract"]
            m_c = st["mark"]["c_per_contract"]
            lb = st["bootstrap_active_lb_c"]
            c3 = (a_c is not None and a_c >= 1.5
                  and m_c is not None and m_c >= 1.5
                  and pos_slates >= 5
                  and lb is not None and lb > 0)
            crit["3_primary_gate"] = {
                "met": bool(c3),
                "detail": (f"active {a_c} c/contract and mark {m_c} c/contract "
                           f"(both need >= +1.5), positive active slates "
                           f"{pos_slates} (need >= 5), bootstrap 90% LB "
                           f"{lb} c (need > 0)")}
            s_c = st["settle"]["c_per_contract"]
            c4 = ((s_c is not None and s_c >= 1.0)
                  or (st["settle_roi"] is not None and st["settle_roi"] >= 0.02)) \
                and st["brier_fair"] is not None and st["brier_ask"] is not None \
                and st["brier_fair"] < st["brier_ask"]
            crit["4_settlement_sanity"] = {
                "met": bool(c4),
                "detail": (f"settle {s_c} c/contract (need >= +1.0) or ROI "
                           f"{st['settle_roi']} (need >= +2.0%); Brier fair "
                           f"{st['brier_fair']} vs ask {st['brier_ask']} "
                           f"(fair must be strictly better, n={st['brier_n']})")}
            crit["5_directional_60s"] = {
                "met": (st["dir_accuracy"] is not None
                        and st["dir_accuracy"] >= 0.60),
                "detail": (f"directional accuracy {st['dir_accuracy']} over "
                           f"{st['dir_clusters_graded']} of "
                           f"{st['dir_clusters_total']} clusters (need >= 0.60)")}
            s_a = st["steam"]["c_per_contract"]
            n_a = st["non_steam"]["c_per_contract"]
            c6 = (st["steam"]["n"] >= 1 and st["non_steam"]["n"] >= 1
                  and s_a is not None and n_a is not None and s_a >= n_a)
            crit["6_no_steam_inversion"] = {
                "met": bool(c6),
                "detail": (f"steam active {s_a} c/contract (n={st['steam']['n']}) "
                           f"vs non-steam {n_a} c/contract "
                           f"(n={st['non_steam']['n']}); steam must be >= "
                           f"non-steam with both populated, else BANNED")}
            cells[f"{mt} x {lc}"] = {
                "stats": st,
                "criteria": crit,
                "armed": all(c["met"] for c in crit.values()),
            }
    all_slates = sorted(set(r["slate_date"] for r in live_rows
                            if r.get("slate_date")))
    counted = power_governed_slates(live_rows)
    return {
        "basis": "live-origin grader_version=2 rows only; replay re-grade is a diagnostic baseline and never counts; v2.1: a slate counts toward the 7-slate clock only if every graded trade in it was governed by banked_power",
        "slates_counted": counted,
        "slates_diagnostic": [s for s in all_slates if s not in counted],
        "slates_seen": all_slates,
        "devig_method_rows": dict(Counter(r.get("devig_method") for r in live_rows)),
        "cells": cells,
        "armed_cells": [k for k, v in cells.items() if v["armed"]],
    }


def cells_table(rows):
    """Per-cell stats for an arbitrary row set (diagnostics)."""
    out = {}
    for mt in MARKET_TYPES:
        for lc in LEADER_CLASSES:
            sub = [r for r in rows
                   if r["market_type"] == mt and r["leader_class"] == lc]
            out[f"{mt} x {lc}"] = cell_stats(sub)
    return out


def diagnostic_pooled(rows):
    """Pooled figures, labeled diagnostic only (never a headline)."""
    return {
        "trades": len(rows),
        "active": _mode_stats(rows, "active_pnl_usd"),
        "mark": _mode_stats(rows, "mark_pnl_usd"),
        "settle": _mode_stats(rows, "settle_pnl_usd"),
        "settle_v1_comparable_pnl_usd": round(
            sum(r["settle_pnl_v1_usd"] for r in rows), 2),
    }


# ---------------- run ----------------

def run(origin):
    rows = load_episodes(origin)
    f, candidates = funnel(rows)
    existing = load_ledger(version=GRADER_VERSION, origin=origin)
    done_ids = set(r["episode_id"] for r in existing)
    new_candidates = [e for e in candidates if e["episode_id"] not in done_ids]
    t_max = 0.0
    for e in new_candidates:
        t_max = max(t_max, (e.get("close_t") or 0) + MARK_SEARCH_S,
                    (e.get("open_t") or 0) + TIME_STOP_S)
    tape = load_tape_series([e.get("tk") for e in new_candidates if e.get("tk")],
                            t_max)
    espn, summary = finals_from_espn_events(), finals_from_paper_summary()
    new_rows, suppressed, pending = select_and_grade(
        new_candidates, tape, espn, summary, existing)
    if new_rows:
        with open(LEDGER, "a") as fh:
            for r in new_rows:
                fh.write(json.dumps(r) + "\n")
    all_v2 = existing + new_rows
    out = {
        "origin": origin,
        "grader_version": GRADER_VERSION,
        "funnel": f,
        "suppressed_refires": dict(suppressed),
        "new_graded": len(new_rows),
        "devig_method_rows": dict(Counter(r.get("devig_method") for r in all_v2)),
        "pending": dict(pending),
        "cells": cells_table(all_v2),
        "diagnostic_pooled": diagnostic_pooled(all_v2),
    }
    if origin == "live":
        out["scorecard"] = scorecard(all_v2)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--daily", action="store_true")
    ap.add_argument("--scorecard", action="store_true")
    a = ap.parse_args()
    if a.scorecard:
        live = load_ledger(version=GRADER_VERSION, origin="live")
        print(json.dumps(scorecard(live), indent=1))
        sys.exit(0)
    origin = "replay" if a.replay else "live"
    res = run(origin)
    print(json.dumps(res, indent=1))
    with open(os.path.join(HERE, "paper_desk.log"), "a") as fh:
        fh.write(f"{now_iso()} v2 origin={origin} new_graded={res['new_graded']} "
                 f"suppressed={res['suppressed_refires']} pending={res['pending']} "
                 f"diag_settle_pnl={res['diagnostic_pooled']['settle']['pnl_usd']} "
                 f"diag_trades={res['diagnostic_pooled']['trades']}\n")
