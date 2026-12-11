#!/usr/bin/env python3
"""PAPER-ONLY live NBA trading desk — Nov 29, 2026 slate remainder.

NO real orders, NO account actions. Hypothetical fills graded against the
Stage 0 captured tape (ESPN plays + Kalshi moneyline books, fast lane
preferred). Built at the owner's request (Nov 29, 6:55 PM CT) as a
measurement exercise while the production possession engine is still a
Dec 2-4 build. THIS IS NOT THAT ENGINE.

FAIR MODEL (deliberately simple, per the desk brief):
  - Anchor: the game's pregame Kalshi moneyline mid (last mid before tip
    from the captured books), one per team market.
  - State model: the Stage 0 audit's measuring stick, reused verbatim
    (stage0_audit.py, Stern-style margin/time + possession):
        WP(D,t,p) = Phi( (D + 0.57*p_home) / (13.5 * sqrt(t/2880)) )
    D = home margin, t = seconds left (regulation; OT: current period
    clock), p_home = +1/-1/0 possession from the audit's tracker.
  - Anchored fair (Layer 2 construction, RUL-20261129-nba-live-port-design):
        fair_now(side) = anchor_mid(side) + (WP_side(now) - 0.5)
    The market's level never re-enters except as the pre-tip anchor;
    only the state model's WP change since tip moves the fair.

SIGNALS (EVENT class only, the Gate 0 population):
  A captured ESPN scoring/turnover play in Q3/Q4 (incl. OT) whose state
  model WP jump is >= 5.0c. Moneyline only. Signal time = the play's
  feed-receive timestamp in the capture file (when our feed printed it;
  that is the earliest moment a real desk could act).

ENTRY TEST (at signal time, touch = freshest book snapshot <= signal_t
across the fast-ML and standard tapes):
  stale_c = (fair_post - ask) * 100 >= round-trip taker fee + 2.0c
  0.15 <= ask <= 0.88; resting depth at the ask rung >= $250
  (depth_usd = ask * contracts at the rung, the audit's convention).
  One open paper position per game; max 3 entries per game.

FILL GRADING: fill at the ask of the first snapshot >= signal_t + 2.5s.
  If that ask has already converged to >= fair_post - entry fee:
  NO_FILL_CONVERGED (the Gate A lesson; counted). Size =
  min($10 notional, resting depth at the fill snapshot).

EXIT: 120s time stop at the then-current YES bid (exit taker fee
  charged), or game-end settlement at 1.00/0.00 (no exit fee).

FEES: Kalshi taker fee per order = ceil(0.07 * C * P * (1-P) * 100)/100
  dollars (round up to the cent), C = contracts.

State persists to nba_paper_state.json (atomic rename) so the flock
supervisor / watchdog can relaunch after a VM reboot and resume:
file offsets, anchors, per-game play-processor state, open positions,
pending fills, counters. Outputs: nba_paper_signals.jsonl,
nba_paper_trades.jsonl, nba_paper_summary.json.
"""
import json, math, os, sys, time
from datetime import datetime, timezone

NBA_DIR = os.path.dirname(os.path.abspath(__file__))
ESPN_F = os.path.join(NBA_DIR, "nba_espn_events.jsonl")
FASTML_F = os.path.join(NBA_DIR, "nba_kalshi_books_fastml.jsonl")
BOOKS_F = os.path.join(NBA_DIR, "nba_kalshi_books.jsonl")
STATE_F = os.path.join(NBA_DIR, "nba_paper_state.json")
SIGNALS_F = os.path.join(NBA_DIR, "nba_paper_signals.jsonl")
TRADES_F = os.path.join(NBA_DIR, "nba_paper_trades.jsonl")
SUMMARY_F = os.path.join(NBA_DIR, "nba_paper_summary.json")
LOCK_F = os.path.join(NBA_DIR, ".nba_paper_desk.lock")

HARD_STOP_EPOCH = 1796017200.0  # 2026-11-30T05:40:00Z backstop

# ---- covered games: tonight's Nov 29 slate, not final at desk start ----
GAMES = {
    "401910055": {"code": "ORLDET", "ev": "KXNBAGAME-26NOV29ORLDET", "home": "DET", "away": "ORL"},
    "401910056": {"code": "ATLNY",  "ev": "KXNBAGAME-26NOV29ATLNYK", "home": "NYK", "away": "ATL"},
    "401910057": {"code": "DENTOR", "ev": "KXNBAGAME-26NOV29DENTOR", "home": "TOR", "away": "DEN"},
    "401910058": {"code": "NOPOR",  "ev": "KXNBAGAME-26NOV29NOPPOR", "home": "POR", "away": "NOP"},
    "401910059": {"code": "LACGS",  "ev": "KXNBAGAME-26NOV29LACGSW", "home": "GSW", "away": "LAC"},
    "401910060": {"code": "MINSAC", "ev": "KXNBAGAME-26NOV29MINSAC", "home": "SAC", "away": "MIN"},
}
TICKER_GAME = {}   # ticker -> (gid, side)
for _gid, _g in GAMES.items():
    TICKER_GAME[_g["ev"] + "-" + _g["home"]] = (_gid, "home")
    TICKER_GAME[_g["ev"] + "-" + _g["away"]] = (_gid, "away")

# ---- signal / fill parameters (desk brief) ----
QUAL_DWP = 0.05          # >= 5c WP jump
ENTRY_BUFFER_C = 2.0     # stale must exceed round-trip fee + 2.0c
PRICE_MIN, PRICE_MAX = 0.15, 0.88
DEPTH_MIN_USD = 250.0
NOTIONAL_USD = 10.0
FILL_DELAY_S = 2.5
TIME_STOP_S = 120.0
MAX_ENTRIES_PER_GAME = 3
POSS_PTS = 0.57
SIGMA48 = 13.5


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def wp(D, t, p_home):
    """Stage 0 audit measuring stick, verbatim (stage0_audit.py)."""
    if t <= 5:
        if D > 0: return 1.0
        if D < 0: return 0.0
        return 0.5
    return phi((D + POSS_PTS * p_home) / (SIGMA48 * math.sqrt(t / 2880.0)))


def parse_clock(c):
    if c is None: return None
    c = str(c)
    if ":" in c:
        m, s = c.split(":", 1)
        return int(m) * 60 + float(s)
    try: return float(c)
    except ValueError: return None


def fee_total(contracts, price):
    """Kalshi taker fee for one order, rounded up to the cent."""
    if contracts <= 0 or price <= 0 or price >= 1: return 0.0
    return math.ceil(0.07 * contracts * price * (1.0 - price) * 100.0) / 100.0


def book_touch(ob):
    """(best_yes_bid, best_yes_ask, ask_rung_contracts, bid_rung_contracts).
    Audit convention: YES ask = 1 - best NO bid; ask rung size = size at
    the best NO bid rung (contracts)."""
    if not ob: return None
    yes = [(float(p), float(s)) for p, s in ob.get("yes_dollars", [])]
    no = [(float(p), float(s)) for p, s in ob.get("no_dollars", [])]
    if not yes or not no: return None
    yb = max(yes)
    nb = max(no)
    return yb[0], round(1.0 - nb[0], 4), nb[1], yb[1]


def append_jsonl(path, row):
    with open(path, "a") as f:
        f.write(json.dumps(row) + "\n")


class Tail:
    """Incremental JSONL reader with a persisted byte offset."""
    def __init__(self, path, offset=0):
        self.path = path
        self.offset = offset

    def read_new(self):
        out = []
        try:
            size = os.path.getsize(self.path)
        except OSError:
            return out
        if size < self.offset:      # truncated/rotated: start over
            self.offset = 0
        if size == self.offset:
            return out
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            data = f.read()
        # only consume up to the last complete line
        last_nl = data.rfind(b"\n")
        if last_nl < 0:
            return out
        chunk = data[:last_nl + 1]
        self.offset += len(chunk)
        for ln in chunk.decode("utf-8", "replace").splitlines():
            ln = ln.strip()
            if ln:
                try: out.append(json.loads(ln))
                except json.JSONDecodeError: pass
        return out


class GameState:
    def __init__(self, gid):
        self.gid = gid
        self.meta = GAMES[gid]
        self.state = "pre"           # pre | in | post
        self.tip_t = None
        self.final_hs = None
        self.final_as = None
        self.anchor = {"home": None, "away": None}   # pregame mid per side
        self.team_side = {}          # espn team_id -> home/away
        self.poss = 0                # possession, home perspective
        self.prev = None             # prev play essentials (dict)
        self.seen = set()            # play_ids processed
        self.last_seq = -1
        self.entries = 0
        self.signals = 0

    def to_json(self):
        return {"state": self.state, "tip_t": self.tip_t,
                "final_hs": self.final_hs, "final_as": self.final_as,
                "anchor": self.anchor, "team_side": self.team_side,
                "poss": self.poss, "prev": self.prev,
                "seen": sorted(self.seen), "last_seq": self.last_seq,
                "entries": self.entries, "signals": self.signals}

    @classmethod
    def from_json(cls, gid, d):
        g = cls(gid)
        g.state = d["state"]; g.tip_t = d["tip_t"]
        g.final_hs = d["final_hs"]; g.final_as = d["final_as"]
        g.anchor = d["anchor"]; g.team_side = d["team_side"]
        g.poss = d["poss"]; g.prev = d["prev"]
        g.seen = set(d["seen"]); g.last_seq = d["last_seq"]
        g.entries = d["entries"]; g.signals = d["signals"]
        return g


class Desk:
    def __init__(self):
        self.live_start = time.time()
        self.games = {gid: GameState(gid) for gid in GAMES}
        self.snaps = {}              # ticker -> list of snap dicts (arrival order)
        self.positions = {}          # gid -> open position dict
        self.pending = []            # pending fills (signal dicts)
        self.counters = {"signals": 0, "taken": 0, "skips": {},
                         "fills": 0, "no_fill_converged": 0, "no_fill_depth": 0,
                         "trades_closed": 0, "exits_time_stop": 0,
                         "exits_settlement": 0, "net_pnl": 0.0, "fees_paid": 0.0}
        self.tails = {}
        self.done = False
        self.load_state()

    # ---------- persistence ----------
    def load_state(self):
        if not os.path.exists(STATE_F):
            self.tails = {"espn": Tail(ESPN_F, 0), "fastml": Tail(FASTML_F, 0),
                          "books": Tail(BOOKS_F, 0)}
            return
        with open(STATE_F) as f:
            s = json.load(f)
        self.live_start = s["live_start"]
        for gid, d in s["games"].items():
            if gid in self.games:
                self.games[gid] = GameState.from_json(gid, d)
        self.positions = s["positions"]
        self.pending = s["pending"]
        self.counters = s["counters"]
        off = s["offsets"]
        self.tails = {"espn": Tail(ESPN_F, off["espn"]),
                      "fastml": Tail(FASTML_F, off["fastml"]),
                      "books": Tail(BOOKS_F, off["books"])}
        print(f"[{now_iso()}] desk resumed from state "
              f"(live_start={self.live_start})", flush=True)

    def save_state(self):
        s = {"live_start": self.live_start,
             "games": {gid: g.to_json() for gid, g in self.games.items()},
             "positions": self.positions, "pending": self.pending,
             "counters": self.counters,
             "offsets": {k: t.offset for k, t in self.tails.items()}}
        tmp = STATE_F + ".tmp"
        with open(tmp, "w") as f:
            json.dump(s, f)
        os.replace(tmp, STATE_F)

    # ---------- books ----------
    def ingest_book_row(self, r):
        if r.get("series") != "KXNBAGAME": return
        tk = r.get("tk")
        if tk not in TICKER_GAME: return
        bt = book_touch(r.get("ob") or {})
        if bt is None: return
        snap = {"t": r["t"], "bid": bt[0], "ask": bt[1],
                "ask_sz": bt[2], "bid_sz": bt[3]}
        lst = self.snaps.setdefault(tk, [])
        lst.append(snap)
        if len(lst) > 1500: del lst[:500]
        gid, side = TICKER_GAME[tk]
        g = self.games[gid]
        # anchor bootstrap: any pre-tip snapshot is a candidate (last one
        # before tip wins); covers both the first full-history pass over
        # already-tipped games and live pre-game updating.
        if (g.tip_t is not None and snap["t"] < g.tip_t) or \
           (g.tip_t is None and g.state == "pre"):
            g.anchor[side] = round((bt[0] + bt[1]) / 2.0, 4)
        self.check_exit(gid, tk, snap)
        self.check_pending_fill(tk, snap)

    def last_snap_le(self, tk, t):
        lst = self.snaps.get(tk) or []
        for s in reversed(lst):
            if s["t"] <= t: return s
        return None

    # ---------- ESPN ----------
    def ingest_espn_row(self, r):
        gid = r.get("gid")
        if gid not in self.games: return
        g = self.games[gid]
        if r.get("kind") == "scoreboard":
            st = r.get("state")
            if st == "in" and g.state == "pre":
                g.state = "in"
                g.tip_t = r["t"]
            elif st == "post" and g.state != "post":
                g.state = "post"
                try: g.final_hs = int(r.get("hs"))
                except (TypeError, ValueError): g.final_hs = None
                try: g.final_as = int(r.get("as"))
                except (TypeError, ValueError): g.final_as = None
                self.settle_game(gid)
            return
        if r.get("kind") == "play":
            self.process_play(g, r)

    def process_play(self, g, p):
        pid = p.get("play_id")
        if pid in g.seen: return
        g.seen.add(pid)
        try: seq = int(p.get("seq") or 0)
        except ValueError: seq = 0
        g.last_seq = max(g.last_seq, seq)
        prev = g.prev
        # team_side inference (audit pass 1, streaming form)
        if prev is not None and p.get("scoring"):
            dh = (p.get("hs") or 0) - (prev.get("hs") or 0)
            da = (p.get("as") or 0) - (prev.get("as") or 0)
            tid = p.get("team_id")
            if tid and dh > 0 and da == 0: g.team_side[tid] = "home"
            elif tid and da > 0 and dh == 0: g.team_side[tid] = "away"
        period = p.get("period") or 0
        clk = parse_clock(p.get("clock"))
        hs, as_ = p.get("hs"), p.get("as")
        if hs is None or as_ is None or clk is None:
            g.prev = {"hs": hs, "as": as_}
            return
        side = g.team_side.get(p.get("team_id"))
        sv = p.get("score_value") or 0
        if prev is not None and prev.get("hs") is not None:
            d_pre = (prev.get("hs") or 0) - (prev.get("as") or 0)
        elif side and p.get("scoring"):
            d_pre = (hs - as_) - (sv if side == "home" else -sv)
        else:
            d_pre = hs - as_
        d_post = hs - as_
        if 1 <= period <= 4:
            t_rem = (4 - period) * 720 + clk
        elif period >= 5:
            t_rem = clk            # OT: current-period clock (documented approx)
        else:
            t_rem = None
        ptype = (p.get("type") or "")
        is_to = "Turnover" in ptype
        is_score = bool(p.get("scoring")) and sv > 0
        poss = g.poss
        p_pre, p_post = poss, poss
        if side:
            sgn = 1 if side == "home" else -1
            if p.get("shooting") or is_to or is_score:
                p_pre = sgn
            if is_score or is_to:
                p_post = -sgn
            elif "Defensive Rebound" in ptype or "Offensive Rebound" in ptype:
                p_post = sgn
        g.poss = p_post
        g.prev = {"hs": hs, "as": as_}
        # ---- signal gate: Q3/Q4+, scoring or turnover, |dWP| >= 5c ----
        if (is_score or is_to) and t_rem is not None and period >= 3:
            wpre = wp(d_pre, t_rem, p_pre)
            wpost = wp(d_post, t_rem, p_post)
            dwp = wpost - wpre
            if abs(dwp) >= QUAL_DWP and p["t"] >= self.live_start:
                self.on_signal(g, p, period, dwp, wpre, wpost)

    # ---------- signals / fills / exits ----------
    def fair_now(self, g, side, wp_home):
        wp_side = wp_home if side == "home" else 1.0 - wp_home
        anchor = g.anchor[side]
        if anchor is None: return None
        return max(0.01, min(0.99, anchor + (wp_side - 0.5)))

    def on_signal(self, g, p, period, dwp, wpre, wpost):
        side = "home" if dwp > 0 else "away"
        tk = g.meta["ev"] + "-" + g.meta[side]
        sig_t = p["t"]
        fair_post = self.fair_now(g, side, wpost)
        row = {"kind": "signal", "ts_utc": now_iso(), "t": sig_t,
               "gid": g.gid, "code": g.meta["code"], "ev": g.meta["ev"],
               "play_id": p.get("play_id"), "period": period,
               "clock": p.get("clock"), "type": p.get("type"),
               "text": p.get("text"), "side": side, "ticker": tk,
               "dwp_c": round(dwp * 100, 2),
               "wp_pre": round(wpre, 4), "wp_post": round(wpost, 4),
               "anchor_mid_c": round(g.anchor[side] * 100, 2) if g.anchor[side] is not None else None,
               "fair_post_c": round(fair_post * 100, 2) if fair_post is not None else None}
        g.signals += 1
        self.counters["signals"] += 1

        def skip(reason):
            row["decision"] = "SKIP"
            row["reason"] = reason
            self.counters["skips"][reason] = self.counters["skips"].get(reason, 0) + 1
            append_jsonl(SIGNALS_F, row)

        if fair_post is None:
            return skip("NO_ANCHOR")
        if g.gid in self.positions:
            return skip("POSITION_OPEN")
        if g.entries >= MAX_ENTRIES_PER_GAME:
            return skip("MAX_PER_GAME")
        if any(x["gid"] == g.gid for x in self.pending):
            return skip("FILL_PENDING")
        snap = self.last_snap_le(tk, sig_t)
        if snap is None:
            return skip("NO_BOOK")
        ask = snap["ask"]
        depth_usd = ask * snap["ask_sz"]
        rt_fee_c = 100.0 * (fee_total(1, ask) + fee_total(1, ask))
        stale_c = (fair_post - ask) * 100.0
        row.update({"touch_ask_c": round(ask * 100, 2),
                    "touch_bid_c": round(snap["bid"] * 100, 2),
                    "touch_t": snap["t"], "touch_age_s": round(sig_t - snap["t"], 1),
                    "depth_usd": round(depth_usd, 2),
                    "rt_fee_c": round(rt_fee_c, 2),
                    "stale_c": round(stale_c, 2)})
        if not (PRICE_MIN <= ask <= PRICE_MAX):
            return skip("PRICE_BAND")
        if depth_usd < DEPTH_MIN_USD:
            return skip("DEPTH")
        if stale_c < rt_fee_c + ENTRY_BUFFER_C:
            return skip("NOT_STALE")
        row["decision"] = "TAKEN"
        self.counters["taken"] += 1
        append_jsonl(SIGNALS_F, row)
        self.pending.append({"gid": g.gid, "side": side, "ticker": tk,
                             "sig_t": sig_t, "fair_post": fair_post,
                             "play_id": p.get("play_id"),
                             "signal_row_t": sig_t})
        print(f"[{now_iso()}] SIGNAL TAKEN {g.meta['code']} {side} "
              f"dwp={row['dwp_c']}c fair={row['fair_post_c']}c ask={row['touch_ask_c']}c", flush=True)

    def check_pending_fill(self, tk, snap):
        for pend in list(self.pending):
            if pend["ticker"] != tk: continue
            if snap["t"] < pend["sig_t"] + FILL_DELAY_S: continue
            self.pending.remove(pend)
            ask = snap["ask"]
            entry_fee_1 = fee_total(1, ask)
            res = {"kind": "fill_result", "ts_utc": now_iso(),
                   "gid": pend["gid"], "play_id": pend["play_id"],
                   "ticker": tk, "fill_snap_t": snap["t"],
                   "fill_ask_c": round(ask * 100, 2),
                   "fair_post_c": round(pend["fair_post"] * 100, 2)}
            if ask >= pend["fair_post"] - entry_fee_1:
                res["outcome"] = "NO_FILL_CONVERGED"
                self.counters["no_fill_converged"] += 1
                append_jsonl(SIGNALS_F, res)
                print(f"[{now_iso()}] NO_FILL_CONVERGED {tk} ask={res['fill_ask_c']}c", flush=True)
                continue
            depth_usd = ask * snap["ask_sz"]
            contracts = min(int(NOTIONAL_USD // ask), int(depth_usd // ask))
            if contracts < 1:
                res["outcome"] = "NO_FILL_DEPTH"
                self.counters["no_fill_depth"] += 1
                append_jsonl(SIGNALS_F, res)
                continue
            e_fee = fee_total(contracts, ask)
            pos = {"gid": pend["gid"], "side": pend["side"], "ticker": tk,
                   "contracts": contracts, "entry_price": ask,
                   "entry_fee": e_fee, "fill_t": snap["t"],
                   "fair_post": pend["fair_post"], "play_id": pend["play_id"],
                   "sig_t": pend["sig_t"]}
            self.positions[pend["gid"]] = pos
            self.games[pend["gid"]].entries += 1
            self.counters["fills"] += 1
            res.update({"outcome": "FILLED", "contracts": contracts,
                        "entry_fee": e_fee, "notional_usd": round(contracts * ask, 2)})
            append_jsonl(SIGNALS_F, res)
            print(f"[{now_iso()}] FILLED {tk} {contracts}x @ {res['fill_ask_c']}c", flush=True)

    def check_exit(self, gid, tk, snap):
        pos = self.positions.get(gid)
        if not pos or pos["ticker"] != tk: return
        if snap["t"] < pos["fill_t"] + TIME_STOP_S: return
        bid = snap["bid"]
        if bid is None or bid <= 0: return     # no bid to sell into; wait
        self.close_position(gid, exit_price=bid, exit_t=snap["t"],
                            kind="TIME_STOP")

    def settle_game(self, gid):
        pos = self.positions.get(gid)
        if not pos: return
        g = self.games[gid]
        if g.final_hs is None or g.final_as is None: return
        home_won = g.final_hs > g.final_as
        won = (pos["side"] == "home") == home_won
        self.close_position(gid, exit_price=1.0 if won else 0.0,
                            exit_t=time.time(), kind="SETTLEMENT")

    def close_position(self, gid, exit_price, exit_t, kind):
        pos = self.positions.pop(gid)
        c = pos["contracts"]
        x_fee = fee_total(c, exit_price) if kind == "TIME_STOP" else 0.0
        pnl = c * (exit_price - pos["entry_price"]) - pos["entry_fee"] - x_fee
        self.counters["trades_closed"] += 1
        self.counters["net_pnl"] = round(self.counters["net_pnl"] + pnl, 4)
        self.counters["fees_paid"] = round(self.counters["fees_paid"] + pos["entry_fee"] + x_fee, 4)
        if kind == "TIME_STOP": self.counters["exits_time_stop"] += 1
        else: self.counters["exits_settlement"] += 1
        g = self.games[gid]
        append_jsonl(TRADES_F, {
            "ts_utc": now_iso(), "gid": gid, "code": g.meta["code"],
            "side": pos["side"], "ticker": pos["ticker"],
            "play_id": pos["play_id"], "contracts": c,
            "entry_price_c": round(pos["entry_price"] * 100, 2),
            "entry_fee": pos["entry_fee"], "entry_t": pos["fill_t"],
            "fair_post_c": round(pos["fair_post"] * 100, 2),
            "exit_kind": kind, "exit_price_c": round(exit_price * 100, 2),
            "exit_fee": x_fee, "exit_t": exit_t,
            "hold_s": round(exit_t - pos["fill_t"], 1),
            "pnl_usd": round(pnl, 4)})
        print(f"[{now_iso()}] CLOSED {g.meta['code']} {pos['side']} "
              f"{kind} pnl=${pnl:.2f}", flush=True)

    # ---------- summary / main loop ----------
    def write_summary(self, final):
        games = {}
        for gid, g in self.games.items():
            games[g.meta["code"]] = {
                "gid": gid, "state": g.state,
                "anchor_mid_home_c": round(g.anchor["home"] * 100, 2) if g.anchor["home"] is not None else None,
                "anchor_mid_away_c": round(g.anchor["away"] * 100, 2) if g.anchor["away"] is not None else None,
                "final": (f"{g.final_hs}-{g.final_as}" if g.final_hs is not None else None),
                "signals": g.signals, "entries": g.entries}
        out = {"generated_utc": now_iso(), "final": final, "paper_only": True,
               "model": "SIMPLE anchored fair: pregame Kalshi ML mid anchor + "
                        "Stage-0-audit Stern WP delta since tip (NOT the Dec 2-4 engine)",
               "games": games, "counters": self.counters,
               "open_positions": list(self.positions.values()),
               "pending_fills": len(self.pending)}
        tmp = SUMMARY_F + ".tmp"
        with open(tmp, "w") as f:
            json.dump(out, f, indent=1)
        os.replace(tmp, SUMMARY_F)

    def all_done(self):
        return (all(g.state == "post" for g in self.games.values())
                and not self.positions and not self.pending)

    def run(self):
        print(f"[{now_iso()}] paper desk starting (live_start={self.live_start}); "
              f"covered: {[g.meta['code'] for g in self.games.values()]}", flush=True)
        last_save = 0.0
        while True:
            # books before ESPN each pass: after a relaunch the book
            # buffer is fully rebuilt before catch-up plays are graded.
            for key in ("fastml", "books", "espn"):
                for r in self.tails[key].read_new():
                    if key == "espn": self.ingest_espn_row(r)
                    else: self.ingest_book_row(r)
            # pending fills whose ticker stopped updating: resolve stale
            now = time.time()
            for pend in list(self.pending):
                if now - pend["sig_t"] > 900:
                    self.pending.remove(pend)
                    self.counters["no_fill_no_snapshot"] = \
                        self.counters.get("no_fill_no_snapshot", 0) + 1
                    append_jsonl(SIGNALS_F, {
                        "kind": "fill_result", "ts_utc": now_iso(),
                        "gid": pend["gid"], "play_id": pend["play_id"],
                        "ticker": pend["ticker"], "outcome": "NO_FILL_NO_SNAPSHOT"})
            if now - last_save > 5:
                self.save_state()
                self.write_summary(final=False)
                last_save = now
            if self.all_done():
                self.save_state()
                self.write_summary(final=True)
                print(f"[{now_iso()}] all covered games final; desk done. "
                      f"counters={self.counters}", flush=True)
                return 0
            if now > HARD_STOP_EPOCH:
                for gid in list(self.positions):
                    pass  # leave open positions marked in summary
                self.save_state()
                self.write_summary(final=True)
                print(f"[{now_iso()}] hard stop reached; desk exiting.", flush=True)
                return 0
            time.sleep(1.0)


def main():
    # single-instance guard (belt and braces over the supervisor flock)
    import fcntl
    lf = open(LOCK_F, "w")
    try:
        fcntl.flock(lf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("another paper desk instance holds the lock; exiting", flush=True)
        return 0
    return Desk().run()


if __name__ == "__main__":
    sys.exit(main())
