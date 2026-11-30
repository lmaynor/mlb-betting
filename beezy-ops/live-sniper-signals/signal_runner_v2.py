#!/usr/bin/env python3
"""Spread/total extension of the paper signal layer (MAK-05 v2).

Same rules as the moneyline layer (signal_runner.py), applied to
KXNFLSPREAD and KXNFLTOTAL markets, with fairs from the committed
model's margin/total distributions (LiveFair.prob_margin_over /
prob_total_over). PAPER ONLY. No orders, ever.

This module is a SEPARATE process with SEPARATE state and output:
  state   -> v2_state.json          (never runner_state.json)
  signals -> spread_total_signals.jsonl (never signals.jsonl)
It reuses the committed model and the v1 layer's preview / injury /
event machinery by importing signal_runner read-only; it does not
edit or restart the running v1 runner or the measurement poller.

Fair definitions (YES side of each market):
  spread, home team, floor f : P(final home margin > f)
  spread, away team, floor f : P(final home margin < -f)
  total, floor f             : P(final total > f)

Eligibility (near-the-money at signal time; deep alt strikes are
excluded by design): a spread market is eligible when its home-margin
threshold is within 6 points of the current live margin OR of the
model's live projected final margin; a total market when its floor is
within 6 points of the current live total OR of the model's live
projected final total. Positions, once open, are managed to exit or
settlement regardless of later eligibility.

Entry cutoff (owner rule, Nov 29, made mid-slate and applied here
identically to v1): no new entries when seconds remaining in
regulation <= 300 (ENTRY_CUTOFF_SEC); exits are unaffected.

Classes and bars: identical to v1. EVENT graded at the book as of
T_event + 2.7s (fresh print in [T+2.7, T+14.7], else the last print
when our knowledge of the book is <= 15s old at the grading instant);
VALUE on a >= 10s sustained gap; bar = taker fee (0.07*P*(1-P)) +
1.0c; SELL when the held side's remaining edge at the bid falls
below 0.5c; open positions settle at the final whistle.

Depth: when the auxiliary books capture (spread_total_books.jsonl)
has the ticker, depth_at_touch is the executable dollar depth from
gate_a._book_depth_dollars and depth_proxy=false. For tape periods
without books, depth is the snapshot touch size valued at the trade
price and depth_proxy=true; grading must keep the two separate.

Injuries: the v1 state machine, unchanged (freeze on suspicion,
preview edit on confirmed exit, injuries never trigger a signal).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

OUTDIR = "/home/hatch/workspace/beezy/live-sniper-signals"
MEAS = "/home/hatch/workspace/beezy/live-odds-measurement"
SIGNALS_PATH = os.environ.get(
    "V2_SIGNALS_PATH", f"{OUTDIR}/spread_total_signals.jsonl")
STATE_PATH = os.environ.get("V2_STATE_PATH", f"{OUTDIR}/v2_state.json")
AUX_BOOKS_PATH = f"{OUTDIR}/spread_total_books.jsonl"

sys.path.insert(0, OUTDIR)
import signal_runner as sr  # noqa: E402  (v1 layer; read-only reuse)

from nfl.live_sniper.gate_a import _book_depth_dollars, fee  # noqa: E402
from nfl.live_sniper.live_fair import LiveFair  # noqa: E402

CT = ZoneInfo("America/Chicago")
LATENCY_S = sr.LATENCY_S
EVENT_WINDOW_S = sr.EVENT_WINDOW_S
GRADE_SLACK_S = sr.GRADE_SLACK_S
BAR_EXTRA = sr.BAR_EXTRA
SELL_EDGE = sr.SELL_EDGE
SUSTAIN_S = sr.SUSTAIN_S
MAX_SPREAD = sr.MAX_SPREAD
HARD_STOP_EPOCH = sr.HARD_STOP_EPOCH
ENTRY_CUTOFF_SEC = 300   # owner rule (Nov 29, mid-slate): no new entries
                         # in the final 5:00 of regulation; a position
                         # opened that late can only ride to settlement.
                         # Identical to the guard live in v1's try_buy.
NEAR_PTS = 6.0
KALSHI2NFL = sr.KALSHI2NFL


def log(msg: str):
    print(f"[{datetime.now(timezone.utc).isoformat()}] {msg}", flush=True)


def iso_ct(t: float) -> str:
    return datetime.fromtimestamp(t, CT).isoformat()


def iso_utc(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


# ---------------------------------------------------------------- state
def load_state() -> dict:
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH) as f:
            return json.load(f)
    return {"offsets": {}, "games": {}}


def save_state(st: dict):
    clean = {"offsets": st["offsets"], "games": {}}
    for c, g in st["games"].items():
        gg = {k: v for k, v in g.items()
              if k not in ("books", "aux_books", "_guard", "_lf",
                           "_fair_cache")}
        gg["books"] = {}
        gg["aux_books"] = {}
        clean["games"][c] = gg
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(clean, f)
    os.replace(tmp, STATE_PATH)


def fresh_game(code: str) -> dict:
    g = sr.fresh_game(code)
    g["st_tickers"] = {}   # tk -> {series, floor, threshold_home, team...}
    g["aux_books"] = {}    # tk -> [aux book rows]
    g["eval_mark"] = {}    # tk -> (yb, ya, nb, na, sd, sec, cur) last evaluated
    return g


# ------------------------------------------------------------- discovery
def discover_st_tickers(g: dict):
    """Fill g['st_tickers'] from market meta for this game's event."""
    import re
    meta = [json.loads(l) for l in open(f"{MEAS}/kalshi_market_meta.jsonl")]
    pv = g["preview"]
    home_nfl, away_nfl = pv["home"], pv["away"]
    for series in ("KXNFLSPREAD", "KXNFLTOTAL"):
        ev = f"{series}-26NOV29{g['code']}"
        for m in meta:
            if m.get("series") != series or m.get("ev") != ev:
                continue
            tk = m["tk"]
            floor = float(m["floor_strike"])
            entry = {"series": series, "floor": floor}
            if series == "KXNFLSPREAD":
                suffix = tk.rsplit("-", 1)[-1]
                mm = re.match(r"^([A-Z]+?)(\d+)$", suffix)
                team_k = mm.group(1)
                team_nfl = KALSHI2NFL.get(team_k, team_k)
                entry["team_nfl"] = team_nfl
                entry["is_home"] = team_nfl == home_nfl
                entry["threshold_home"] = floor if entry["is_home"] else -floor
            g["st_tickers"][tk] = entry
    log(f"{g['code']}: {len(g['st_tickers'])} spread/total tickers "
        f"({home_nfl} home, {away_nfl} away)")


# ---------------------------------------------------------------- fairs
def live_fair_obj(g: dict) -> LiveFair | None:
    p = sr.current_preview_obj(g)
    if p is None:
        return None
    key = (p.off_h, p.defa_h, p.off_a, p.defa_a, len(p.edits))
    cached = g.get("_lf")
    if cached is None or cached[0] != key:
        g["_lf"] = (key, LiveFair(sr.models(), p))
    return g["_lf"][1]


def fair_yes_st(g: dict, tk: str, sd: float, sec: float,
                cur_total: float):
    """Model live fair for one spread/total ticker's YES, memoized."""
    info = g["st_tickers"].get(tk)
    if info is None:
        return None
    cache = g.setdefault("_fair_cache", {})
    key = (tk, sd, round(sec, 1), cur_total)
    if key in cache:
        return cache[key]
    lf = live_fair_obj(g)
    if lf is None:
        return None
    if info["series"] == "KXNFLTOTAL":
        v = lf.prob_total_over(sd, sec, cur_total, info["floor"])
    elif info["is_home"]:
        v = lf.prob_margin_over(sd, sec, info["floor"])
    else:
        v = 1.0 - lf.prob_margin_over(sd, sec, -info["floor"])
    v = float(min(max(v, 0.001), 0.999))
    cache[key] = v
    if len(cache) > 20000:
        cache.clear()
    return v


def projected(g: dict, sd: float, sec: float, cur_total: float):
    """Model's live projected (final margin, final total)."""
    lf = live_fair_obj(g)
    if lf is None:
        return None, None
    lv = lf.live_fair(sd, sec, cur_total)
    return lv["margin_home"], lv["total"]


def eligible(g: dict, tk: str, sd: float, sec: float,
             cur_total: float) -> bool:
    info = g["st_tickers"].get(tk)
    if info is None:
        return False
    pm, pt = projected(g, sd, sec, cur_total)
    if info["series"] == "KXNFLSPREAD":
        T = info["threshold_home"]
        if abs(T - sd) <= NEAR_PTS:
            return True
        return pm is not None and abs(T - pm) <= NEAR_PTS
    f = info["floor"]
    if abs(f - cur_total) <= NEAR_PTS:
        return True
    return pt is not None and abs(f - pt) <= NEAR_PTS


# ---------------------------------------------------------------- depth
def buy_depth_st(g: dict, tk: str, t_ref: float, side: str,
                 price: float, row: dict):
    """(depth_dollars, depth_proxy). Aux books when available."""
    rows = g["aux_books"].get(tk, [])
    if rows:
        d = _book_depth_dollars(rows, tk, t_ref, side, price)
        if d is not None:
            return d, False
    # snapshot touch-size proxy, valued at the trade price
    try:
        size = float(row.get("yas") if side == "yes" else row.get("nas"))
    except (TypeError, ValueError):
        return None, True
    return round(size * price, 2), True


def sell_depth_st(g: dict, tk: str, t_ref: float, side: str,
                  price: float, row: dict):
    rows = g["aux_books"].get(tk, [])
    if rows:
        cand = [b for b in rows if b.get("t", 0) <= t_ref + 15]
        if cand:
            ob = cand[-1].get("ob") or {}
            levels = ob.get("yes_dollars") if side == "YES" \
                else ob.get("no_dollars")
            if levels:
                tot, hit = 0.0, False
                for p, s in levels:
                    if abs(float(p) - price) < 1e-9:
                        tot += float(s) * price
                        hit = True
                return (round(tot, 2) if hit else 0.0), False
    try:
        size = float(row.get("ybs") if side == "YES" else row.get("nbs"))
    except (TypeError, ValueError):
        return None, True
    return round(size * price, 2), True


# -------------------------------------------------------------- signals
def emit(g: dict, sig: dict, backfill: bool):
    sig["backfill"] = backfill
    info = g["st_tickers"].get(sig["market_ticker"], {})
    sig["market_type"] = "spread" if info.get("series") == "KXNFLSPREAD" \
        else "total"
    sig["strike"] = info.get("floor")
    with open(SIGNALS_PATH, "a") as f:
        f.write(json.dumps(sig) + "\n")
    g["stats"]["signals"] += 1
    log(f"SIGNAL {sig['game']} {sig['market_type']} {sig['class']} "
        f"{sig['action']} {sig['market_ticker']} @ {sig['price']} "
        f"fair {sig['fair']} gap {sig['gap_c']}c proxy={sig['depth_proxy']} "
        f"backfill={backfill}")


def try_buy(g: dict, tk: str, row: dict, fair: float, cls: str,
            backfill: bool, extra: dict, sec: float | None = None):
    if sec is not None and sec <= ENTRY_CUTOFF_SEC:
        return  # final 5:00 of regulation: entries blocked, exits unaffected
    if tk in g["positions"]:
        return
    if not sr.guard_of(g).firing_allowed(g["code"]):
        return
    if row.get("status") != "active":
        return
    try:
        yb, ya = float(row["yb"]), float(row["ya"])
        nb, na = float(row["nb"]), float(row["na"])
    except (TypeError, ValueError, KeyError):
        return
    if ya - yb > MAX_SPREAD:
        return
    t = float(row["t"])
    cands = []
    gap_yes = fair - ya
    if gap_yes > fee(ya) + BAR_EXTRA:
        cands.append(("BUY_YES", "YES", ya, gap_yes))
    gap_no = yb - fair
    if gap_no > fee(na) + BAR_EXTRA:
        cands.append(("BUY_NO", "NO", na, gap_no))
    if not cands:
        return
    action, side, price, gap = max(cands, key=lambda c: c[3])
    fair_side = fair if side == "YES" else 1.0 - fair
    depth, proxy = buy_depth_st(g, tk, t, "yes" if side == "YES" else "no",
                                price, row)
    g["positions"][tk] = {
        "side": side, "entry_price": price, "entry_t": t,
        "entry_class": cls, "entry_fair_yes": fair, "game": g["code"],
    }
    sig = {
        "ts_utc": iso_utc(t), "ts_ct": iso_ct(t), "game": g["code"],
        "market_ticker": tk, "class": cls, "action": action,
        "price": round(price, 4), "fair": round(fair_side, 4),
        "fair_yes": round(fair, 4), "gap_c": round(gap * 100, 2),
        "depth_at_touch": depth, "depth_proxy": proxy,
    }
    sig.update(extra)
    emit(g, sig, backfill)


def try_sell(g: dict, tk: str, row: dict, fair: float, backfill: bool):
    pos = g["positions"].get(tk)
    if pos is None or float(row["t"]) <= pos["entry_t"]:
        return
    if row.get("status") != "active":
        return
    try:
        yb = float(row["yb"])
        nb = float(row["nb"])
    except (TypeError, ValueError, KeyError):
        return
    t = float(row["t"])
    if pos["side"] == "YES":
        exit_price, edge = yb, fair - yb
    else:
        exit_price, edge = nb, (1.0 - fair) - nb
    if edge >= SELL_EDGE:
        return
    pnl = exit_price - pos["entry_price"]
    depth, proxy = sell_depth_st(g, tk, t, pos["side"], exit_price, row)
    sig = {
        "ts_utc": iso_utc(t), "ts_ct": iso_ct(t), "game": g["code"],
        "market_ticker": tk, "class": pos["entry_class"], "action": "SELL",
        "price": round(exit_price, 4),
        "fair": round(fair if pos["side"] == "YES" else 1.0 - fair, 4),
        "fair_yes": round(fair, 4), "gap_c": round(edge * 100, 2),
        "depth_at_touch": depth, "depth_proxy": proxy,
        "entry_price": pos["entry_price"], "entry_class": pos["entry_class"],
        "pnl_per_contract": round(pnl, 4), "pnl_c": round(pnl * 100, 2),
        "exit_reason": "edge_below_0.5c",
    }
    del g["positions"][tk]
    emit(g, sig, backfill)


def settle_game(g: dict, backfill: bool):
    sb = g["sb"]
    hs, as_ = int(sb["hs"]), int(sb["as"])
    t = float(sb["t"])
    final_margin = hs - as_
    final_total = hs + as_
    for tk, pos in list(g["positions"].items()):
        info = g["st_tickers"].get(tk, {})
        if info.get("series") == "KXNFLTOTAL":
            yes_pays = 1.0 if final_total > info["floor"] else 0.0
        elif info.get("is_home"):
            yes_pays = 1.0 if final_margin > info["floor"] else 0.0
        else:
            yes_pays = 1.0 if -final_margin > info["floor"] else 0.0
        settle_price = yes_pays if pos["side"] == "YES" else 1.0 - yes_pays
        pnl = settle_price - pos["entry_price"]
        sig = {
            "ts_utc": iso_utc(t), "ts_ct": iso_ct(t), "game": g["code"],
            "market_ticker": tk, "class": pos["entry_class"],
            "action": "SELL", "price": settle_price,
            "fair": settle_price, "fair_yes": yes_pays,
            "gap_c": 0.0, "depth_at_touch": None, "depth_proxy": True,
            "entry_price": pos["entry_price"],
            "entry_class": pos["entry_class"],
            "pnl_per_contract": round(pnl, 4), "pnl_c": round(pnl * 100, 2),
            "exit_reason": "settlement",
            "final_score": f"{g['preview']['away'] if g['preview'] else ''} "
                           f"{as_} @ {g['preview']['home'] if g['preview'] else ''} {hs}",
        }
        del g["positions"][tk]
        emit(g, sig, backfill)
    g["final"] = True


# ---------------------------------------------------------------- stream
class StreamV2:
    def __init__(self, state: dict, codes: list[str], backfill: bool):
        self.state = state
        self.backfill = backfill
        for c in codes:
            if c not in state["games"]:
                state["games"][c] = fresh_game(c)
            else:
                g = state["games"][c]
                g.setdefault("st_tickers", {})
                g.setdefault("aux_books", {})
                g.setdefault("eval_mark", {})
        self.games = {c: state["games"][c] for c in codes}
        for g in self.games.values():
            g.pop("_guard", None)
            g.pop("_lf", None)
            g.pop("_fair_cache", None)

    def ensure_tickers(self, g: dict):
        if g["preview"] is not None and not g["st_tickers"]:
            discover_st_tickers(g)

    def on_scoreboard(self, g: dict, row: dict):
        g["sb"] = {k: row.get(k) for k in
                   ("t", "state", "detail", "qtr", "clock", "hs", "as")}
        if row.get("state") == "in" and g["preview"] is None \
                and g["preview_error"] is None:
            sr.build_preview_for(g)
            self.ensure_tickers(g)
        if row.get("state") == "post" and not g["final"] \
                and g["positions"]:
            settle_game(g, self.backfill)
        elif row.get("state") == "post":
            g["final"] = True

    def on_event(self, g: dict, row: dict):
        kind = row.get("kind")
        if kind == "injury_blob_change":
            sr.process_injury_blob(g, row)
            return
        if kind == "status" and row.get("to") == "in" \
                and g["preview"] is None and g["preview_error"] is None:
            sr.build_preview_for(g)
            self.ensure_tickers(g)
            return
        label = sr.is_verified_event(row)
        if label is None:
            return
        pid = row.get("play_id")
        if pid is not None:
            if pid in g["seen_plays"]:
                return
            g["seen_plays"].append(pid)
        g["stats"]["events_seen"] += 1
        st = sr.event_state(g, row)
        g["pending_events"].append({
            "T": float(row["t"]), "label": label,
            "text": (row.get("text") or row.get("type") or "")[:120],
            "state": st, "graded_tks": [],
        })

    def on_aux_book(self, g: dict, row: dict):
        tk = row.get("tk")
        lst = g["aux_books"].setdefault(tk, [])
        lst.append(row)
        if len(lst) > 400:
            del lst[: len(lst) - 400]

    def on_snapshot(self, g: dict, row: dict):
        tk = row.get("tk")
        if tk not in g["st_tickers"]:
            return
        t = float(row["t"])
        # 1) grade pending EVENT checks (same convention as v1)
        for pe in list(g["pending_events"]):
            T = pe["T"]
            if tk in pe["graded_tks"] or t < T + LATENCY_S:
                continue
            grade_row, basis = None, None
            if t <= T + LATENCY_S + GRADE_SLACK_S:
                grade_row, basis = row, "fresh_print"
            else:
                ls = g["last_snap"].get(tk)
                if ls is not None and (T + LATENCY_S) - ls["t"] <= 15.0:
                    grade_row = dict(ls)
                    grade_row["t"] = T + LATENCY_S
                    basis = "last_print_at_latency_point"
                else:
                    pe["graded_tks"].append(tk)
                    continue
            pe["graded_tks"].append(tk)
            if pe["state"] is None:
                continue
            sd, sec, cur = pe["state"]
            if not eligible(g, tk, sd, sec, cur):
                continue
            fair = fair_yes_st(g, tk, sd, sec, cur)
            if fair is None:
                continue
            g["stats"]["events_graded"] += 1
            try_buy(g, tk, grade_row, fair, "EVENT", self.backfill,
                    {"event": pe["label"], "event_text": pe["text"],
                     "event_t_utc": iso_utc(T), "grade_basis": basis},
                    sec=sec)
        g["last_snap"][tk] = {k: row.get(k) for k in
                              ("t", "yb", "ya", "nb", "na", "status")}
        g["pending_events"] = [
            pe for pe in g["pending_events"]
            if not (len(pe["graded_tks"]) >= max(1, len(g["st_tickers"]))
                    or t > pe["T"] + EVENT_WINDOW_S)]
        # cheap skip: unchanged quotes under an unchanged state
        sss = sr.state_sd_sec(g)
        if sss is None:
            return
        mark = (row.get("yb"), row.get("ya"), row.get("nb"), row.get("na"),
                sss[0], sss[1], sss[2])
        if g["eval_mark"].get(tk) == mark:
            return
        g["eval_mark"][tk] = mark
        # 2) SELL check
        if tk in g["positions"]:
            fair = fair_yes_st(g, tk, *sss)
            if fair is not None:
                try_sell(g, tk, row, fair, self.backfill)
        # 3) VALUE sustain check (near-the-money only)
        if tk not in g["positions"] \
                and sr.guard_of(g).firing_allowed(g["code"]) \
                and eligible(g, tk, *sss):
            fair = fair_yes_st(g, tk, *sss)
            if fair is not None:
                self.value_check(g, tk, row, fair, sec=sss[1])

    def value_check(self, g: dict, tk: str, row: dict, fair: float,
                    sec: float | None = None):
        if row.get("status") != "active":
            g["sustain"] = {k: v for k, v in g["sustain"].items()
                            if not k.startswith(tk + "|")}
            return
        try:
            yb, ya = float(row["yb"]), float(row["ya"])
            na = float(row["na"])
        except (TypeError, ValueError, KeyError):
            return
        t = float(row["t"])
        if ya - yb > MAX_SPREAD:
            g["sustain"] = {k: v for k, v in g["sustain"].items()
                            if not k.startswith(tk + "|")}
            return
        conds = {}
        if fair - ya > fee(ya) + BAR_EXTRA:
            conds["YES"] = True
        if yb - fair > fee(na) + BAR_EXTRA:
            conds["NO"] = True
        for side in ("YES", "NO"):
            key = f"{tk}|{side}"
            if side not in conds:
                g["sustain"].pop(key, None)
                continue
            since = g["sustain"].get(key)
            if since is None:
                g["sustain"][key] = t
            elif t - since >= SUSTAIN_S:
                sb = g["sb"] or {}
                extra = {"state_desc":
                         f"Q{sb.get('qtr')} {sb.get('clock')} "
                         f"{g['preview']['away'] if g['preview'] else ''} "
                         f"{sb.get('as')} @ "
                         f"{g['preview']['home'] if g['preview'] else ''} "
                         f"{sb.get('hs')}"}
                try_buy(g, tk, row, fair, "VALUE", self.backfill, extra,
                        sec=sec)
                g["sustain"].pop(key, None)

    def process(self, rows: list[dict]):
        rows.sort(key=lambda r: r.get("t", 0))
        for row in rows:
            src = row.get("_src")
            if src == "snap":
                ev = row.get("ev", "")
                code = None
                for s in ("KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME"):
                    if ev.startswith(s + "-26NOV29"):
                        code = ev.replace(s + "-26NOV29", "")
                        break
            elif src in ("book", "auxbook"):
                tk = row.get("tk", "")
                code = row.get("code")
                if not code:
                    code = tk.replace("KXNFLSPREAD-26NOV29", "") \
                             .replace("KXNFLTOTAL-26NOV29", "") \
                             .rsplit("-", 1)[0] if tk else None
            else:
                code = row.get("code")
            g = self.games.get(code or "")
            if g is None:
                continue
            if src == "sb":
                self.on_scoreboard(g, row)
            elif src == "ev":
                self.on_event(g, row)
            elif src == "auxbook":
                self.on_aux_book(g, row)
            elif src == "snap":
                if row.get("series") in ("KXNFLSPREAD", "KXNFLTOTAL"):
                    self.on_snapshot(g, row)
        for g in self.games.values():
            sr.sync_guard(g)
            g.pop("_guard", None)


# ---------------------------------------------------------------- io
FILES = {"snap": ("kalshi_snapshots.jsonl", MEAS),
         "ev": ("espn_events.jsonl", MEAS),
         "sb": ("espn_scoreboard.jsonl", MEAS),
         "auxbook": ("spread_total_books.jsonl", OUTDIR)}


def read_new(state: dict, src: str) -> list[dict]:
    name, base = FILES[src]
    path = f"{base}/{name}"
    if not os.path.exists(path):
        return []
    off = state["offsets"].get(src, 0)
    size = os.path.getsize(path)
    if size < off:
        off = 0
    if size == off:
        return []
    with open(path, "rb") as f:
        f.seek(off)
        data = f.read()
    end = data.rfind(b"\n")
    if end < 0:
        return []
    chunk = data[: end + 1]
    state["offsets"][src] = off + len(chunk)
    rows = []
    for line in chunk.decode("utf-8", "replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        r["_src"] = src
        rows.append(r)
    return rows


def collect(state: dict) -> list[dict]:
    rows = []
    for src in FILES:
        rows.extend(read_new(state, src))
    return rows


# ---------------------------------------------------------------- modes
def run_once(codes: list[str], backfill: bool):
    state = load_state()
    stream = StreamV2(state, codes, backfill=backfill)
    rows = collect(state)
    stream.process(rows)
    save_state(state)
    for c in codes:
        g = state["games"][c]
        log(f"v2 {'backfill' if backfill else 'pass'} {c}: "
            f"stats={g['stats']} open={list(g['positions'])} "
            f"final={g['final']} preview_error={g['preview_error']}")


def run_follow(codes: list[str]):
    state = load_state()
    stream = StreamV2(state, codes, backfill=False)
    log(f"v2 follow start: {codes}")
    while True:
        rows = collect(state)
        if rows:
            stream.process(rows)
            save_state(state)
        if all(state["games"][c]["final"] for c in codes):
            log("v2: all followed games final; exiting clean")
            return 0
        if time.time() > HARD_STOP_EPOCH:
            log("v2: hard stop reached; exiting")
            return 0
        time.sleep(5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backfill", nargs="+", metavar="CODE")
    ap.add_argument("--follow", nargs="+", metavar="CODE")
    a = ap.parse_args()
    if a.backfill:
        run_once(a.backfill, backfill=True)
        return 0
    if a.follow:
        return run_follow(a.follow)
    ap.error("one of --backfill / --follow is required")


if __name__ == "__main__":
    sys.exit(main())
