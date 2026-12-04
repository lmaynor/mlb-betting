#!/usr/bin/env python3
"""Kalshi shadow quoter -- PAPER ONLY (RUL-20261129 Q1/Q2 consumer).

Rests two-sided paper quotes on Kalshi NBA game lines (moneyline,
spread, total; full game) around the Kalshi-excluded panel fair from
~/workspace/beezy/panel-fair/panel_fair.py, at the MAK-01 ladder's
clean-rung offsets (1c / 2c / 3c, from
~/workspace/beezy/novig-offset-ladder/ladder.py rung_1c/rung_2c/
rung_3c), with the ruling's Q2 machinery wired in full:

  * toxic-edge hard cancel: net buffer B = fair - quote - maker fee
    (Kalshi sports maker fee 0.0175 * P * (1-P)) below +0.5c pregame
    / +1.0c in-play, or the fair touching/crossing the quote, cancels
    that side instantly;
  * leader-velocity anti-steam pull: a single Tier-1 peer exchange /
    FanDuel / Pinnacle devigged tick >= 2.5c pregame / >= 3.5c
    in-play against a resting side, or >= 2 panel books moving
    >= 1.5c the same direction inside 3.0s, pulls the exposed side;
    cooldown 5s pregame / 10s in-play, re-post only once dispersion
    is back <= 2.5c;
  * normal reprice hysteresis: |fair - fair_at_post| >= 1.0c
    pregame / 1.5c in-play, with a 2.0s minimum replace interval;
  * dark-feed rule: global panel silence pulls all in-play quotes
    at 5.0s and all pregame quotes at 15.0s; re-arm after 10.0s of
    continuous live messages (fair validity, >= 3 fresh books, is
    re-checked per market at post time);
  * per-game degradation: fresh non-self books 3 -> 2 widens the
    half-spread (+1.0c pregame / +2.0c in-play) for a hard 30s TTL,
    then pulls; < 2 books, or zero non-self updates on an active
    in-play game for 45s (halftime excepted, via the ESPN bank),
    pulls immediately. A fair that is invalid for any other reason
    (dispersion > 3.0c, stale books) also pulls resting quotes: a
    maker without a valid fair does not quote. This is stricter
    than the ruling's 4c/6c dispersion pull and is deliberate.

PAPER ONLY: no order-capable client is constructed anywhere in this
file. Inputs are the banked BestBook stream, our own Kalshi book
tapes, the screener's event mapping, and the ESPN events bank -- all
local files, all read-only.

FILL MODEL (conservative, stated): one contract per side per
posting. A resting YES bid at q fills when the real Kalshi book's
best YES ask trades strictly through q (< q) on a tape snapshot, or
rests exactly at q for two consecutive snapshots (queue position is
assumed last, so a single touch does not fill). Mirror for asks
against the best YES bid. Fill price is our quote price; fill time
is the snapshot time. Bias: understates fills versus a real queue
(touch volume that would reach us is ignored unless it persists or
trades through), and snapshot cadence (fastml ~seconds in-play, the
main tape slower) quantizes fill times. After a fill the side cools
down 60s before it may re-post.

GRADING per simulated fill: 60-second post-fill adverse selection
(mid at the first Kalshi snapshot >= fill+60s, signed so positive =
adverse), mark at market close (last snapshot mid), and settlement
from ESPN finals (moneyline / spread / total outcome of the mapped
Kalshi market), P&L per contract net of the maker fee above.

Modes:
  --replay --cutoff ISO --out DIR   fold tonight's bank, grade, exit
  (no args)                         live shadow under the flock
                                    supervisor (run_kalshi_shadow.sh)
"""
import bisect
import glob
import json
import math
import os
import sys
import time
from collections import deque
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
PF_DIR = os.path.dirname(BASE)
BB_DIR = os.path.expanduser("~/workspace/beezy/bestbook-eval")
SC_DIR = os.path.expanduser("~/workspace/beezy/kalshi-staleness")
NBA_DIR = os.path.expanduser("~/workspace/beezy/live-sniper-signals/nba")
for _d in (PF_DIR, BB_DIR, SC_DIR):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import bestbook_query as bq          # noqa: E402
import panel_fair as pf              # noqa: E402
import screener as sc                # noqa: E402  (Mapping only; unmodified)

VENUE = "kalshi"
GAME_LINES = {"moneyline", "spread", "total"}
RUNGS = ("rung_1c", "rung_2c", "rung_3c")
OFFSETS_C = {"rung_1c": 1.0, "rung_2c": 2.0, "rung_3c": 3.0}
LIVE_WINDOW_S = 4 * 3600
QUOTE_OPEN_S = 4 * 3600     # pregame quoting opens at T-4h (MAK-01's
                            # pregame window); earlier lines are not
                            # registered, later ones join on contact
FILL_COOLDOWN_S = 60.0
MIN_REPLACE_S = 2.0
# Q2 thresholds
TOXIC_BUFFER_C = {"pregame": 0.5, "inplay": 1.0}
STEAM_SINGLE_C = {"pregame": 2.5, "inplay": 3.5}
STEAM_BREADTH_C = 1.5
STEAM_WINDOW_S = 3.0
STEAM_COOLDOWN_S = {"pregame": 5.0, "inplay": 10.0}
REPRICE_BAND_C = {"pregame": 1.0, "inplay": 1.5}
REPOST_DISPERSION_MAX_C = 2.5
DARK_PULL_S = {"inplay": 5.0, "pregame": 15.0}
REARM_S = 10.0
DEGRADE_TTL_S = 30.0
DEGRADE_WIDEN_C = {"pregame": 1.0, "inplay": 2.0}
GAME_SILENT_S = 45.0

KALSHI_TAPES = [os.path.join(NBA_DIR, "nba_kalshi_books_fastml.jsonl"),
                os.path.join(NBA_DIR, "nba_kalshi_books.jsonl")]
ESPN_PATH = os.path.join(NBA_DIR, "nba_espn_events.jsonl")
STATE_PATH = os.path.join(BASE, "quoter_state.json")
LOG_DIR = os.path.join(BASE, "logs")


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def parse_iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def maker_fee_c(price_c):
    """Kalshi sports maker fee in cents per contract at price_c
    (ruling Q2: 0.0175 * P * (1-P), P the price as a probability)."""
    p = price_c / 100.0
    return 100.0 * 0.0175 * p * (1.0 - p)


def clean(obj):
    """Round floats for stable, byte-identical log output."""
    if isinstance(obj, float):
        return round(obj, 4)
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    return obj


def log_line(msg):
    line = f"[{iso(time.time())}] {msg}"
    print(line, flush=True)
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(os.path.join(LOG_DIR, "quoter.log"), "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


# ------------------------------------------------------------ kalshi book
def touch_from_ob(ob):
    """(yes_bid_c, yes_ask_c) from a tape order-book ladder."""
    if not ob:
        return (None, None)
    yb = na = None
    yd = ob.get("yes_dollars") or []
    nd = ob.get("no_dollars") or []
    if yd:
        yb = int(round(max(float(p) for p, _d in yd) * 100))
    if nd:
        na = int(round(max(float(p) for p, _d in nd) * 100))
    ya = (100 - na) if na is not None else None
    return (yb, ya)


class KalshiBook:
    """Our own Kalshi book tapes: per-ticker snapshot series plus a
    merged, time-ordered event stream for fill stepping."""

    def __init__(self):
        self.series = {}       # tk -> (times[], [(yb, ya), ...])
        self.latest = {}       # tk -> (t, yb, ya)
        self.events = []       # (t, tk, yb, ya) in arrival order
        self.offsets = {}      # live tailing offsets

    def add_row(self, r):
        tk = r.get("tk")
        t = r.get("t")
        if not tk or t is None:
            return
        yb, ya = touch_from_ob(r.get("ob"))
        self.latest[tk] = (t, yb, ya)
        ent = self.series.get(tk)
        if ent is None:
            ent = self.series[tk] = ([], [])
        ent[0].append(t)
        ent[1].append((yb, ya))
        self.events.append((t, tk, yb, ya))

    def preload(self, files, t_max):
        n = 0
        for path in files:
            if not os.path.exists(path):
                continue
            with open(path) as f:
                for line in f:
                    try:
                        r = json.loads(line)
                    except Exception:  # noqa: BLE001
                        continue
                    if r.get("t") is not None and r["t"] <= t_max:
                        self.add_row(r)
                        n += 1
        self.events.sort(key=lambda e: e[0])
        for tk, (times, vals) in self.series.items():
            order = sorted(range(len(times)), key=lambda i: times[i])
            self.series[tk] = ([times[i] for i in order],
                               [vals[i] for i in order])
        return n

    def touch(self, tk, t):
        ent = self.series.get(tk)
        if ent:
            times, vals = ent
            i = bisect.bisect_right(times, t) - 1
            if i >= 0:
                return vals[i]
        ent = self.latest.get(tk)
        if ent and ent[0] <= t:
            return (ent[1], ent[2])
        return (None, None)

    def tail_once(self, files):
        rows = []
        for path in files:
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            off = self.offsets.get(path, 0)
            if size < off:
                off = 0
            if size == off:
                self.offsets[path] = off
                continue
            with open(path) as f:
                f.seek(off)
                for line in f:
                    try:
                        r = json.loads(line)
                    except Exception:  # noqa: BLE001
                        continue
                    self.add_row(r)
                    rows.append(r)
                self.offsets[path] = f.tell()
        return rows


# ------------------------------------------------------------ espn bank
class EspnBank:
    """Scoreboard rows from our ESPN events bank: per game code, the
    time series of (t, state, detail, period, clock, away, home)."""

    def __init__(self):
        self.rows = {}         # code -> [(t, row), ...] sorted
        self.offset = 0

    def _add(self, r):
        if r.get("kind") != "scoreboard" or not r.get("code"):
            return
        self.rows.setdefault(r["code"], []).append((r.get("t") or 0, r))

    def preload(self, path):
        if not os.path.exists(path):
            return
        with open(path) as f:
            for line in f:
                try:
                    self._add(json.loads(line))
                except Exception:  # noqa: BLE001
                    continue
        for v in self.rows.values():
            v.sort(key=lambda x: x[0])

    def tail_once(self, path):
        try:
            size = os.path.getsize(path)
        except OSError:
            return
        off = self.offset
        if size < off:
            off = 0
        if size == off:
            self.offset = off
            return
        with open(path) as f:
            f.seek(off)
            for line in f:
                try:
                    self._add(json.loads(line))
                except Exception:  # noqa: BLE001
                    continue
            self.offset = f.tell()
        for v in self.rows.values():
            v.sort(key=lambda x: x[0])

    def at(self, code, t):
        rows = self.rows.get(code) or []
        out = None
        for rt, r in rows:
            if rt <= t:
                out = r
            else:
                break
        return out

    def final(self, code):
        rows = self.rows.get(code) or []
        fin = None
        for _rt, r in rows:
            if r.get("state") == "post":
                try:
                    fin = (int(r.get("as") or 0), int(r.get("hs") or 0))
                except (TypeError, ValueError):
                    fin = None
        return fin

    def is_halftime(self, code, t):
        r = self.at(code, t)
        if not r:
            return False
        return "halftime" in str(r.get("detail") or "").lower()


# ------------------------------------------------------------ grading
def market_outcome(meta, mapping_entry, final):
    """Settlement of the mapped Kalshi market (its YES side) from an
    ESPN final (away, home). 1.0 / 0.0 / 0.5 (push) / None."""
    if final is None or not mapping_entry:
        return None
    away, home = final
    mtype = meta["market"]
    if mtype == "moneyline":
        return 1.0 if away > home else 0.0
    if mtype == "total":
        if meta.get("line") is None:
            return None
        tot = away + home
        if tot > float(meta["line"]):
            return 1.0
        if tot < float(meta["line"]):
            return 0.0
        return 0.5
    if mtype == "spread":
        team = meta.get("team")
        if isinstance(team, dict):
            team = team.get("id")
        line = meta.get("line")
        if team is None or line is None:
            return None
        away_id = (mapping_entry.get("away") or {}).get("id")
        home_id = (mapping_entry.get("home") or {}).get("id")
        if team == away_id:
            margin = away - home
        elif team == home_id:
            margin = home - away
        else:
            return None
        return 1.0 if margin + float(line) > 0 else 0.0
    return None


def grade_fill(fill, kalshi, espn, mapping):
    """Attach as60 / mark_close / settlement / pnl to a fill dict.
    as60 and mark_close need the Kalshi tape; settlement needs the
    ESPN final. Missing inputs leave the fields None (never
    estimated)."""
    tk = fill["tk"]
    ent = kalshi.series.get(tk)
    mid60 = None
    if ent:
        times, vals = ent
        i = bisect.bisect_left(times, fill["t"] + 60.0)
        if i < len(times):
            yb, ya = vals[i]
            mid60 = _mid(yb, ya)
        # mark at market close: last snapshot mid
        if vals:
            yb, ya = vals[-1]
            fill["mark_close_c"] = _mark(fill, _mid(yb, ya))
    mark60 = _mark(fill, mid60)
    fill["mark60_c"] = mark60
    # adverse selection: positive = the market moved against us
    fill["as60_c"] = (-mark60) if mark60 is not None else None
    entry = mapping.entry(fill["bb_event"])
    code = entry.get("our_code")
    outcome = market_outcome(fill["meta"], entry,
                             espn.final(code) if code else None)
    fill["outcome_yes"] = outcome
    if outcome is not None:
        fee = maker_fee_c(fill["price_c"])
        if fill["side"] == "bid":       # we bought YES at price_c
            fill["pnl_c"] = outcome * 100.0 - fill["price_c"] - fee
        else:                           # we sold YES at price_c
            fill["pnl_c"] = fill["price_c"] - outcome * 100.0 - fee
    return fill


def _mid(yb, ya):
    if yb is not None and ya is not None:
        return (yb + ya) / 2.0
    if yb is not None:
        return float(yb)
    if ya is not None:
        return float(ya)
    return None


def _mark(fill, mid):
    """Signed mark in cents, P&L-style (positive = in our favor);
    adverse selection is the negative of this for as60 reporting."""
    if mid is None:
        return None
    if fill["side"] == "bid":
        return mid - fill["price_c"]
    return fill["price_c"] - mid


# ------------------------------------------------------------ quoter core
def _tracked(meta):
    return meta.get("league") == "nba" \
        and meta.get("market") in GAME_LINES \
        and meta.get("period") == "full"


class ShadowQuoter:
    def __init__(self, mapping, kalshi, espn, emit):
        self.mapping = mapping
        self.kalshi = kalshi
        self.espn = espn
        self.emit = emit
        self.svc = pf.FairService(line_filter=_tracked)
        self.markets = {}          # bb_line -> market state
        self.seen_events = {}      # bb_event -> start epoch (or None)
        self.by_tk = {}            # kalshi ticker -> [bb_line]
        self.fills = []
        self.last_msg_t = None
        self.dark_active = False
        self.dark_since = None
        self.resumed_t = None
        self._dark_pulled = set()
        self.event_last_update = {}
        self._snap_idx = 0
        self.stats = {"posts": 0, "pulls": {}, "reprices": 0,
                      "fills": 0, "widens": 0, "dark_pulls": 0,
                      "unresolvable_lines": 0, "markets_seen": 0}
        self.sync_starts()

    # ------------------------------------------------ setup
    def sync_starts(self):
        # by_bb plus supplement-only events (absent from by_bb;
        # Mapping.start_ts resolves both).
        keys = list(self.mapping.by_bb) \
            + list(getattr(self.mapping, "_supp", {}) or {})
        for ev in keys:
            self.svc.set_start(ev, self.mapping.start_ts(ev))

    def scan_register(self, t=None):
        if t is None:
            t = time.time()
        for lid in list(self.svc.state.lines):
            self._register(lid, t)

    def _register(self, lid, t):
        if lid in self.markets:
            return
        ls = self.svc.state.lines.get(lid)
        if ls is None:
            return
        meta = ls["meta"]
        entry = self.mapping.entry(meta["bb_event"])
        if not entry.get("kalshi_event"):
            return            # unmapped event: not a Kalshi market
        start = self.mapping.start_ts(meta["bb_event"])
        if start is None or t < start - QUOTE_OPEN_S \
                or t > start + LIVE_WINDOW_S:
            return            # outside the quoting window
        self.seen_events[meta["bb_event"]] = start
        tk, note = self.mapping.resolve_with_note(meta, "yes")
        if tk is None:
            self.stats["unresolvable_lines"] += 1
        self.markets[lid] = {
            "meta": meta, "tk": tk, "tk_note": note, "phase": "pregame",
            "quotes": {r: {"bid": None, "ask": None,
                           "cool": {}, "last_change": {"bid": -1e18, "ask": -1e18},
                           "touch": {"bid": 0, "ask": 0}}
                       for r in RUNGS},
            "prev_probs": {}, "move_events": deque(),
            "degraded_until": None, "widen_c": 0.0,
            "last_dispersion_c": None, "last_fair_c": None,
            "last_valid_t": None, "last_valid": False, "last_sig": None,
            "last_update_t": None, "last_eval_t": None,
        }
        if tk:
            self.by_tk.setdefault(tk, []).append(lid)
        self.stats["markets_seen"] += 1

    # ------------------------------------------------ emit helpers
    def _ev(self, rec):
        self.emit(clean(rec))

    def _pull_side(self, mk, rung, side, t, reason):
        qs = mk["quotes"][rung]
        q = qs[side]
        if q is None:
            return False
        qs[side] = None
        qs["last_change"][side] = t
        qs["touch"][side] = 0
        mk["last_sig"] = None     # state changed outside the fair:
        # the next evaluation must run in full (e.g. re-post after a
        # dark-feed pull, whose panel signature never changed)
        self.stats["pulls"][reason] = self.stats["pulls"].get(reason, 0) + 1
        self._ev({"type": "pull", "t": t, "ts": iso(t),
                  "bb_line": mk["meta"]["bb_line"],
                  "bb_event": mk["meta"]["bb_event"],
                  "market": mk["meta"]["market"], "rung": rung,
                  "side": side, "price_c": q["price_c"],
                  "fair_c": q["fair_c"], "reason": reason})
        return True

    def _pull_all(self, mk, t, reason):
        for rung in RUNGS:
            for side in ("bid", "ask"):
                self._pull_side(mk, rung, side, t, reason)

    def _pull_side_all_rungs(self, mk, side, t, reason, cooldown_s):
        for rung in RUNGS:
            self._pull_side(mk, rung, side, t, reason)
            mk["quotes"][rung]["cool"][side] = (t + cooldown_s, "steam")

    def _retire(self, lid, t, reason):
        mk = self.markets.pop(lid, None)
        if mk is None:
            return
        self._pull_all(mk, t, reason)
        if mk["tk"] and lid in self.by_tk.get(mk["tk"], []):
            self.by_tk[mk["tk"]].remove(lid)

    # ------------------------------------------------ feed entry points
    def on_record(self, rec):
        rt = rec.get("recv_t")
        if rt is None:
            return
        self.last_msg_t = rt
        if self.dark_active and self.resumed_t is None:
            self.resumed_t = rt
        affected = self.svc.apply_record(rec)
        for lid in affected:
            self._register(lid, rt)
            mk = self.markets.get(lid)
            if mk is not None:
                mk["last_update_t"] = rt
                self.event_last_update[mk["meta"]["bb_event"]] = rt
        for lid in list(self.markets):
            if lid not in self.svc.state.lines:
                self._retire(lid, rt, "line_removed")
        for lid in affected:
            if lid in self.markets:
                self.evaluate(lid, rt)
        self._advance_snapshots(rt)

    def _advance_snapshots(self, t):
        evs = self.kalshi.events
        while self._snap_idx < len(evs) and evs[self._snap_idx][0] <= t:
            st, tk, yb, ya = evs[self._snap_idx]
            self._snap_idx += 1
            self.on_snapshot(st, tk, yb, ya)

    def on_kalshi_row(self, r):
        """Live mode: one new tape row, processed in arrival order."""
        tk = r.get("tk")
        t = r.get("t")
        if not tk or t is None:
            return
        yb, ya = touch_from_ob(r.get("ob"))
        self.on_snapshot(t, tk, yb, ya)

    def on_snapshot(self, t, tk, yb, ya):
        for lid in list(self.by_tk.get(tk, [])):
            mk = self.markets.get(lid)
            if mk is None:
                continue
            for rung in RUNGS:
                qs = mk["quotes"][rung]
                for side in ("bid", "ask"):
                    q = qs[side]
                    if q is None or q["posted_t"] >= t:
                        continue
                    fill = False
                    if side == "bid":
                        if ya is not None and ya < q["price_c"]:
                            fill = True
                        elif ya is not None and ya == q["price_c"]:
                            qs["touch"]["bid"] += 1
                            fill = qs["touch"]["bid"] >= 2
                        else:
                            qs["touch"]["bid"] = 0
                    else:
                        if yb is not None and yb > q["price_c"]:
                            fill = True
                        elif yb is not None and yb == q["price_c"]:
                            qs["touch"]["ask"] += 1
                            fill = qs["touch"]["ask"] >= 2
                        else:
                            qs["touch"]["ask"] = 0
                    if fill:
                        self._fill(mk, rung, side, q, t)

    def _fill(self, mk, rung, side, q, t):
        qs = mk["quotes"][rung]
        qs[side] = None
        qs["last_change"][side] = t
        qs["touch"][side] = 0
        qs["cool"][side] = (t + FILL_COOLDOWN_S, "fill")
        mk["last_sig"] = None     # re-post decision needs a full pass
        meta = mk["meta"]
        fill = {"t": t, "ts": iso(t), "bb_line": meta["bb_line"],
                "bb_event": meta["bb_event"], "market": meta["market"],
                "tk": mk["tk"], "rung": rung, "side": side,
                "price_c": q["price_c"], "fair_c": q["fair_c"],
                "meta": {"market": meta["market"], "line": meta["line"],
                         "team": meta["team"]},
                "as60_c": None, "mark60_c": None, "mark_close_c": None,
                "outcome_yes": None, "pnl_c": None}
        self.fills.append(fill)
        self.stats["fills"] += 1
        self._ev({"type": "fill", **{k: fill[k] for k in
                                     ("t", "ts", "bb_line", "bb_event",
                                      "market", "tk", "rung", "side",
                                      "price_c", "fair_c")}})

    # ------------------------------------------------ steam
    def _steam_check(self, mk, books, t, phase):
        prev = mk["prev_probs"]
        single_books = (pf.TIER1 | {"fd"}) - pf.venue_self_codes(VENUE)
        pulled = set()
        for book in sorted(books):
            p = books[book].get("prob")
            if p is None:
                continue
            old = prev.get(book)
            if old is not None:
                d_c = (p - old) * 100.0
                if book in single_books \
                        and abs(d_c) >= STEAM_SINGLE_C[phase]:
                    side = "bid" if d_c < 0 else "ask"
                    if side not in pulled:
                        self._pull_side_all_rungs(
                            mk, side, t, "anti_steam_single",
                            STEAM_COOLDOWN_S[phase])
                        pulled.add(side)
                if abs(d_c) >= STEAM_BREADTH_C:
                    mk["move_events"].append(
                        (t, book, 1 if d_c > 0 else -1))
            prev[book] = p
        dq = mk["move_events"]
        while dq and dq[0][0] < t - STEAM_WINDOW_S:
            dq.popleft()
        for sign, side in ((-1, "bid"), (1, "ask")):
            bs = {b for (_et, b, s) in dq if s == sign}
            if len(bs) >= 2 and side not in pulled:
                self._pull_side_all_rungs(
                    mk, side, t, "anti_steam_breadth",
                    STEAM_COOLDOWN_S[phase])
                pulled.add(side)

    # ------------------------------------------------ evaluation
    def evaluate(self, lid, t, force=False):
        mk = self.markets.get(lid)
        if mk is None:
            return
        meta = mk["meta"]
        start = self.mapping.start_ts(meta["bb_event"])
        if start is not None and t > start + LIVE_WINDOW_S:
            self._retire(lid, t, "event_window_end")
            return
        phase = "pregame" if (start is None or t < start) else "inplay"
        mk["phase"] = phase
        if self.dark_active:
            return
        # cheap skip: nothing that can change the decision changed
        ls = self.svc.state.lines.get(lid)
        if ls is None:
            return
        sig = tuple(sorted(
            (b, s, round(p["prob"], 6))
            for (b, s), p in ls["prices"].items()
            if pf.tier_of(b) in (1, 2) and p.get("prob") is not None))
        pending = mk["degraded_until"] is not None or any(
            any(until > t for until, _k in qs["cool"].values())
            for qs in mk["quotes"].values())
        if sig == mk["last_sig"] and not pending and not force:
            # Nothing repriced. The only time-driven change is book
            # staleness: if quotes rest on a fair that was valid and
            # enough books are still fresh, the decision cannot have
            # changed -- skip the devig work. Otherwise fall through
            # to the full evaluation (invalid handling lives there).
            resting = any(mk["quotes"][r][s] is not None
                          for r in RUNGS for s in ("bid", "ask"))
            if not resting or not mk["last_valid"]:
                mk["last_eval_t"] = t
                return
            if self._cheap_n_active(ls, t, phase) >= pf.MIN_BOOKS:
                mk["last_eval_t"] = t
                return
        mk["last_sig"] = sig
        mk["last_eval_t"] = t
        books = self.svc.devigged_books(lid, VENUE, t, phase)
        self._steam_check(mk, books, t, phase)
        f = self.svc.fair(VENUE, meta["bb_event"], lid, as_of=t,
                          phase=phase)
        if f["dispersion_c"] is not None:
            mk["last_dispersion_c"] = f["dispersion_c"]
        age_lim = pf.AGE_LIMIT_S[phase]
        n_active = sum(1 for b in books.values()
                       if b.get("age_s") is not None
                       and b["age_s"] <= age_lim
                       and b.get("reason") != "one_sided")
        if not f["valid"]:
            mk["last_valid"] = False
            self._handle_invalid(mk, f, n_active, t, phase)
            return
        mk["last_valid"] = True
        mk["last_valid_t"] = t
        mk["last_fair_c"] = f["prob"] * 100.0
        if mk["degraded_until"] is not None:
            mk["degraded_until"] = None
            mk["widen_c"] = 0.0
            self._ev({"type": "unwiden", "t": t, "ts": iso(t),
                      "bb_line": lid, "market": meta["market"]})
        self._quote_logic(mk, f, t, phase)

    def _cheap_n_active(self, ls, t, phase):
        """Fresh non-self Tier 1/2 book count from raw quote ages
        only (no devig): the staleness sweep's fast path."""
        age_lim = pf.AGE_LIMIT_S[phase]
        self_codes = pf.venue_self_codes(VENUE)
        books = {}
        for (b, s), p in ls["prices"].items():
            if b in self_codes or pf.tier_of(b) not in (1, 2):
                continue
            age = self.svc._quote_age_s(p, t)
            if age is not None:
                books.setdefault(b, []).append(age)
        return sum(1 for ages in books.values()
                   if len(ages) >= 2 and max(ages) <= age_lim)

    def _handle_invalid(self, mk, f, n_active, t, phase):
        reason = f["reason"] or "unknown"
        if reason == "insufficient_fresh_books" and n_active == 2:
            if mk["degraded_until"] is None:
                if any(mk["quotes"][r][s] is not None
                       for r in RUNGS for s in ("bid", "ask")):
                    mk["degraded_until"] = t + DEGRADE_TTL_S
                    mk["widen_c"] = DEGRADE_WIDEN_C[phase]
                    self.stats["widens"] += 1
                    self._ev({"type": "widen", "t": t, "ts": iso(t),
                              "bb_line": mk["meta"]["bb_line"],
                              "market": mk["meta"]["market"],
                              "widen_c": mk["widen_c"],
                              "ttl_s": DEGRADE_TTL_S})
                    self._force_widen_reprice(mk, t, phase)
            elif t >= mk["degraded_until"]:
                mk["degraded_until"] = None
                mk["widen_c"] = 0.0
                self._pull_all(mk, t, "degrade_ttl_expired")
            return
        mk["degraded_until"] = None
        mk["widen_c"] = 0.0
        if reason == "insufficient_fresh_books" and n_active < 2:
            self._pull_all(mk, t, "panel_books_below_2")
        else:
            self._pull_all(mk, t, f"fair_invalid:{reason}")

    def _desired(self, mk, f_c, rung, t):
        off = OFFSETS_C[rung] + mk["widen_c"]
        bid_des = int(math.floor(f_c - off))
        ask_des = int(math.ceil(f_c + off))
        yb, ya = (None, None)
        if mk["tk"]:
            yb, ya = self.kalshi.touch(mk["tk"], t)
        if ya is not None:
            bid_des = min(bid_des, ya - 1)
        if yb is not None:
            ask_des = max(ask_des, yb + 1)
        ok = 1 <= bid_des <= 98 and 2 <= ask_des <= 99 \
            and bid_des < ask_des
        return bid_des, ask_des, ok

    def _force_widen_reprice(self, mk, t, phase):
        if mk["last_fair_c"] is None:
            return
        for rung in RUNGS:
            qs = mk["quotes"][rung]
            bid_des, ask_des, ok = self._desired(
                mk, mk["last_fair_c"], rung, t)
            if not ok:
                continue
            for side, newp in (("bid", bid_des), ("ask", ask_des)):
                q = qs[side]
                if q is not None and newp != q["price_c"]:
                    self._ev({"type": "reprice", "t": t, "ts": iso(t),
                              "bb_line": mk["meta"]["bb_line"],
                              "market": mk["meta"]["market"],
                              "rung": rung, "side": side,
                              "old_c": q["price_c"], "new_c": newp,
                              "fair_c": mk["last_fair_c"],
                              "reason": "degrade_widen"})
                    q["price_c"] = newp
                    qs["last_change"][side] = t
                    qs["touch"][side] = 0
                    self.stats["reprices"] += 1

    def _quote_logic(self, mk, f, t, phase):
        f_c = f["prob"] * 100.0
        meta = mk["meta"]
        for rung in RUNGS:
            qs = mk["quotes"][rung]
            bid_des, ask_des, des_ok = self._desired(mk, f_c, rung, t)
            for side in ("bid", "ask"):
                q = qs[side]
                if q is not None:
                    fee = maker_fee_c(q["price_c"])
                    if side == "bid":
                        buf = f_c - q["price_c"] - fee
                        crossed = f_c <= q["price_c"]
                    else:
                        buf = q["price_c"] - f_c - fee
                        crossed = f_c >= q["price_c"]
                    if crossed or buf < TOXIC_BUFFER_C[phase]:
                        self._pull_side(mk, rung, side, t,
                                        "fair_crossed" if crossed
                                        else "toxic_edge")
                        continue
                    if des_ok \
                            and abs(f_c - q["fair_c"]) \
                            >= REPRICE_BAND_C[phase] \
                            and t - qs["last_change"][side] >= MIN_REPLACE_S:
                        newp = bid_des if side == "bid" else ask_des
                        if newp != q["price_c"]:
                            self._ev({"type": "reprice", "t": t,
                                      "ts": iso(t),
                                      "bb_line": meta["bb_line"],
                                      "market": meta["market"],
                                      "rung": rung, "side": side,
                                      "old_c": q["price_c"],
                                      "new_c": newp, "fair_c": f_c,
                                      "reason": "hysteresis"})
                            q["price_c"] = newp
                            q["fair_c"] = f_c
                            q["posted_t"] = t
                            qs["last_change"][side] = t
                            qs["touch"][side] = 0
                            self.stats["reprices"] += 1
                    continue
                cool = qs["cool"].get(side)
                if cool is not None and t < cool[0]:
                    continue
                if cool is not None and cool[1] == "steam" \
                        and mk["last_dispersion_c"] is not None \
                        and mk["last_dispersion_c"] \
                        > REPOST_DISPERSION_MAX_C:
                    continue
                if cool is not None:
                    del qs["cool"][side]     # expired; clear it
                if t - qs["last_change"][side] < MIN_REPLACE_S:
                    continue
                if not des_ok:
                    continue
                price = bid_des if side == "bid" else ask_des
                qs[side] = {"price_c": price, "posted_t": t,
                            "fair_c": f_c}
                qs["last_change"][side] = t
                qs["touch"][side] = 0
                self.stats["posts"] += 1
                self._ev({"type": "post", "t": t, "ts": iso(t),
                          "bb_line": meta["bb_line"],
                          "bb_event": meta["bb_event"],
                          "market": meta["market"], "rung": rung,
                          "side": side, "price_c": price,
                          "fair_c": f_c,
                          "fair_prob": f["prob"],
                          "dispersion_c": f["dispersion_c"],
                          "n_books": f["n_fresh_books"],
                          "phase": phase})

    # ------------------------------------------------ tick (timers)
    def tick(self, t):
        # dark-feed rule (per-phase thresholds: in-play quotes pull
        # at 5s of silence, pregame quotes at 15s)
        if self.last_msg_t is not None:
            silence = t - self.last_msg_t
            if silence >= DARK_PULL_S["inplay"]:
                for phase in ("inplay", "pregame"):
                    if silence < DARK_PULL_S[phase]:
                        continue
                    if phase in self._dark_pulled:
                        continue
                    if not any(
                            mk["phase"] == phase
                            and any(mk["quotes"][r][s] is not None
                                    for r in RUNGS
                                    for s in ("bid", "ask"))
                            for mk in self.markets.values()):
                        continue
                    for mk in list(self.markets.values()):
                        if mk["phase"] == phase:
                            self._pull_all(mk, t, "dark_feed")
                    self._dark_pulled.add(phase)
                    self.dark_active = True
                    self.dark_since = t
                    self.stats["dark_pulls"] += 1
                    self._ev({"type": "dark_pull", "t": t,
                              "ts": iso(t), "phase": phase,
                              "silence_s": round(silence, 2)})
            if self.dark_active:
                if self.resumed_t is not None:
                    if t - self.last_msg_t > 3.0:
                        self.resumed_t = None
                    elif t - self.resumed_t >= REARM_S:
                        self.dark_active = False
                        self.resumed_t = None
                        self._dark_pulled = set()
                        self._ev({"type": "rearm", "t": t,
                                  "ts": iso(t)})
                        for lid in list(self.markets):
                            self.evaluate(lid, t)
        # per-game 45s silence (in-play), halftime excepted
        for ev, last_up in list(self.event_last_update.items()):
            start = self.mapping.start_ts(ev)
            if start is None or not (start <= t <= start + LIVE_WINDOW_S):
                continue
            if t - last_up < GAME_SILENT_S:
                continue
            code = self.mapping.entry(ev).get("our_code")
            if code and self.espn.is_halftime(code, t):
                continue
            hit = False
            for lid, mk in list(self.markets.items()):
                if mk["meta"]["bb_event"] == ev:
                    self._pull_all(mk, t, "game_silent_45s")
                    hit = True
            if hit:
                self.event_last_update[ev] = t
        # timed states: degradation expiry / cooldown reposts, and
        # a 5s staleness sweep for markets with resting quotes (a
        # quiet line gets no records, but its books still age out)
        for lid, mk in list(self.markets.items()):
            if mk["degraded_until"] is not None \
                    and t >= mk["degraded_until"]:
                self.evaluate(lid, t)
            elif any(qs["cool"] and any(
                    until <= t for until, _k in qs["cool"].values())
                    for qs in mk["quotes"].values()):
                self.evaluate(lid, t)
            elif any(mk["quotes"][r][s] is not None
                     for r in RUNGS for s in ("bid", "ask")) \
                    and (mk["last_eval_t"] is None
                         or t - mk["last_eval_t"] >= 5.0):
                self.evaluate(lid, t)

    def close_all(self, t, reason):
        for lid in list(self.markets):
            self._retire(lid, t, reason)

    def grade_all(self):
        for fill in self.fills:
            grade_fill(fill, self.kalshi, self.espn, self.mapping)
        return self.fills


# ------------------------------------------------------------ summaries
def summarize(quoter, window):
    per_market = {}
    for fill in quoter.fills:
        cell = per_market.setdefault(
            fill["market"],
            {"fills": 0, "as60": [], "pnl_c": 0.0, "settled": 0,
             "mark_close": []})
        cell["fills"] += 1
        if fill["as60_c"] is not None:
            cell["as60"].append(fill["as60_c"])
        if fill["mark_close_c"] is not None:
            cell["mark_close"].append(fill["mark_close_c"])
        if fill["pnl_c"] is not None:
            cell["pnl_c"] += fill["pnl_c"]
            cell["settled"] += 1
    out_markets = {}
    for m, cell in sorted(per_market.items()):
        out_markets[m] = {
            "fills": cell["fills"],
            "mean_as60_c": round(sum(cell["as60"]) / len(cell["as60"]), 3)
            if cell["as60"] else None,
            "mean_mark_close_c": round(
                sum(cell["mark_close"]) / len(cell["mark_close"]), 3)
            if cell["mark_close"] else None,
            "settled_fills": cell["settled"],
            "pnl_c_total": round(cell["pnl_c"], 2),
            "pnl_c_per_settled_contract": round(
                cell["pnl_c"] / cell["settled"], 3)
            if cell["settled"] else None,
        }
    return {"window": window, "stats": quoter.stats,
            "fills_total": len(quoter.fills), "per_market": out_markets}


# ------------------------------------------------------------ replay driver
def run_replay(cutoff, outdir):
    os.makedirs(outdir, exist_ok=True)
    mapping = sc.Mapping()
    kalshi = KalshiBook()
    n_k = kalshi.preload(KALSHI_TAPES, cutoff)
    espn = EspnBank()
    espn.preload(ESPN_PATH)
    log_path = os.path.join(outdir, "quoter_replay_log.jsonl")
    lf = open(log_path, "w")

    def emit(rec):
        lf.write(json.dumps(rec, sort_keys=True) + "\n")

    quoter = ShadowQuoter(mapping, kalshi, espn, emit)
    first_t = None
    next_tick = None
    n = 0
    for _pos, rec in bq.iter_records(None):
        rt = rec.get("recv_t")
        if rt is None:
            continue
        if rt > cutoff:
            break
        if first_t is None:
            first_t = rt
            next_tick = math.floor(rt) + 1.0
        while next_tick is not None and next_tick <= rt:
            quoter.tick(next_tick)
            next_tick += 1.0
        quoter.on_record(rec)
        n += 1
    end_t = cutoff
    while next_tick is not None and next_tick <= end_t:
        quoter.tick(next_tick)
        next_tick += 1.0
    quoter.close_all(end_t, "replay_end")
    quoter.grade_all()
    lf.close()
    with open(os.path.join(outdir, "fills.jsonl"), "w") as f:
        for fill in quoter.fills:
            f.write(json.dumps(clean(fill), sort_keys=True) + "\n")
    summary = summarize(quoter, {"from": iso(first_t) if first_t else None,
                                 "to": iso(end_t), "records": n,
                                 "kalshi_tape_rows": n_k})
    with open(os.path.join(outdir, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1, sort_keys=True)
    print(json.dumps(summary, indent=1, sort_keys=True))
    return summary


# ------------------------------------------------------------ live driver
def _load_state():
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH) as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            return {}
    return {}


def _save_state(pos, kalshi, espn):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"pos": pos, "kalshi_offsets": kalshi.offsets,
                   "espn_offset": espn.offset,
                   "saved_utc": iso(time.time())}, f)
    os.replace(tmp, STATE_PATH)


def run_live():
    os.makedirs(LOG_DIR, exist_ok=True)
    mapping = sc.Mapping()
    kalshi = KalshiBook()
    espn = EspnBank()
    saved = _load_state()
    now0 = time.time()
    n_k = kalshi.preload(KALSHI_TAPES, now0)   # touch/grading history
    kalshi.events = []        # live fills step on arrival, not pointer
    # tail from EOF: everything before now is already in the series
    kalshi.offsets = {p: (os.path.getsize(p) if os.path.exists(p) else 0)
                      for p in KALSHI_TAPES}
    espn.preload(ESPN_PATH)
    espn.offset = os.path.getsize(ESPN_PATH) if os.path.exists(ESPN_PATH) else 0

    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    log_path = os.path.join(LOG_DIR, f"quoter_{day}.jsonl")
    lf = open(log_path, "a")

    def emit(rec):
        lf.write(json.dumps(rec, sort_keys=True) + "\n")
        lf.flush()

    quoter = ShadowQuoter(mapping, kalshi, espn, emit)
    board = bq.BoardState.load(use_cache=True)
    now = time.time()
    for line in list(board.lines.values()):
        quoter.svc.state.set_line_state(line, now)
    quoter.sync_starts()
    quoter.scan_register()
    pos = board.pos or saved.get("pos")
    log_line(f"live start (PAPER): {len(quoter.markets)} markets "
             f"registered, {n_k} kalshi tape rows preloaded, "
             f"bank pos {pos}")
    end_bound = float(os.environ.get("QUOTER_END_EPOCH",
                                     now0 + 30 * 3600))
    last_persist = 0.0
    last_map_check = time.time()
    last_tick = time.time()
    while True:
        now = time.time()
        if now >= end_bound:
            log_line("end bound reached; stopping")
            break
        grew = False
        for pos, rec in bq.iter_records(pos):
            quoter.on_record(rec)
            grew = True
        for row in kalshi.tail_once(KALSHI_TAPES):
            quoter.on_kalshi_row(row)
            grew = True
        espn.tail_once(ESPN_PATH)
        if now - last_tick >= 1.0:
            quoter.tick(now)
            last_tick = now
        if now - last_map_check >= 60:
            mapping.reload()
            quoter.sync_starts()
            quoter.scan_register()
            last_map_check = now
            # exit when every event ever registered is finished
            starts = [s for s in quoter.seen_events.values()
                      if s is not None]
            if starts and all(now > s + LIVE_WINDOW_S for s in starts):
                log_line("all tracked events finished; stopping")
                break
        if grew or now - last_persist >= 10:
            _save_state(pos, kalshi, espn)
            last_persist = now
        if not grew:
            time.sleep(0.5)
    quoter.close_all(time.time(), "quoter_stop")
    quoter.grade_all()
    fills_path = os.path.join(LOG_DIR, f"fills_{day}.jsonl")
    with open(fills_path, "w") as f:
        for fill in quoter.fills:
            f.write(json.dumps(clean(fill), sort_keys=True) + "\n")
    summary = summarize(quoter, {"mode": "live", "day": day})
    with open(os.path.join(LOG_DIR, f"summary_{day}.json"), "w") as f:
        json.dump(summary, f, indent=1, sort_keys=True)
    lf.close()
    log_line(f"live stop: {json.dumps(summary['stats'])}")
    return 0


def main(argv):
    if "--replay" in argv:
        cutoff = None
        outdir = os.path.join(BASE, "replay_out")
        for i, a in enumerate(argv):
            if a == "--cutoff" and i + 1 < len(argv):
                cutoff = parse_iso(argv[i + 1])
            if a == "--out" and i + 1 < len(argv):
                outdir = argv[i + 1]
        if cutoff is None:
            cutoff = time.time()
        run_replay(cutoff, outdir)
        return 0
    return run_live()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
