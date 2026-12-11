"""Decision engine for the NBA executor.

The state tracking, signal gate, entry test, fill grading, and exit
logic mirror nba_paper_desk.py decision-for-decision (the replay test
in replay.py proves the parity). What the desk does NOT have, this
adds — all behind ExecutorConfig, all disabled in parity mode:

  - an adverse stop (-8c, live-session ruling) alongside the 120s
    time stop;
  - canary sizing (3 contracts) for the first live entry;
  - per-day entry cap and daily-loss halt;
  - a kill switch (KILL file) and a reconcile halt, checked before
    every entry;
  - a geo-block cooldown after a venue geo-403;
  - an immediate-execution backend (live orders) alongside the desk's
    tape-graded backend (shadow / replay).

The engine is fair-agnostic (see fair.py) and backend-agnostic: it
owns WHEN to trade; the backend owns HOW a trade is executed and what
the venue says actually filled.
"""
import time
from datetime import datetime, timezone

import fees as fees_mod
from fair import PlayContext


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def parse_clock(c):
    if c is None:
        return None
    c = str(c)
    if ":" in c:
        m, s = c.split(":", 1)
        return int(m) * 60 + float(s)
    try:
        return float(c)
    except ValueError:
        return None


def book_touch(ob):
    """(best_yes_bid, best_yes_ask, ask_rung_contracts, bid_rung_contracts).
    Desk/audit convention: YES ask = 1 - best NO bid; ask rung size =
    size at the best NO bid rung (contracts)."""
    if not ob:
        return None
    yes = [(float(p), float(s)) for p, s in ob.get("yes_dollars", [])]
    no = [(float(p), float(s)) for p, s in ob.get("no_dollars", [])]
    if not yes or not no:
        return None
    yb = max(yes)
    nb = max(no)
    return yb[0], round(1.0 - nb[0], 4), nb[1], yb[1]


class GameState:
    """Desk GameState minus anchors (the fair source owns anchors)."""

    def __init__(self, gid, meta):
        self.gid = gid
        self.meta = meta
        self.state = "pre"           # pre | in | post
        self.tip_t = None
        self.final_hs = None
        self.final_as = None
        self.team_side = {}          # espn team_id -> home/away
        self.poss = 0
        self.prev = None
        self.seen = set()
        self.last_seq = -1
        self.entries = 0
        self.signals = 0

    def to_json(self):
        return {"state": self.state, "tip_t": self.tip_t,
                "final_hs": self.final_hs, "final_as": self.final_as,
                "team_side": self.team_side, "poss": self.poss,
                "prev": self.prev, "seen": sorted(self.seen),
                "last_seq": self.last_seq, "entries": self.entries,
                "signals": self.signals}

    @classmethod
    def from_json(cls, gid, meta, d):
        g = cls(gid, meta)
        g.state = d["state"]; g.tip_t = d["tip_t"]
        g.final_hs = d["final_hs"]; g.final_as = d["final_as"]
        g.team_side = d["team_side"]; g.poss = d["poss"]
        g.prev = d["prev"]; g.seen = set(d["seen"])
        g.last_seq = d["last_seq"]; g.entries = d["entries"]
        g.signals = d["signals"]
        return g


class Engine:
    def __init__(self, games, fair, config, backend, record, log,
                 now_fn=time.time, session_start=None, kill_check=None,
                 witness=None):
        """games: {gid: {code, ev, home, away}} (desk GAMES schema).
        record(kind, row): output sink for signal/trade/order rows.
        now_fn: clock for live (time.time) or replay (row time).
        witness: optional BestBook witness (witness.py). Inert unless
        config.shadow_witness is set; never consulted by live mode's
        backend (venue truth) or by fills/depth grading."""
        self.games_meta = games
        self.fair = fair
        self.cfg = config
        self.backend = backend
        self.record = record
        self.log = log
        self.witness = witness
        self.now_fn = now_fn
        self.session_start = session_start if session_start is not None \
            else now_fn()
        self.kill_check = kill_check or (lambda: False)
        self.ticker_game = {}
        for gid, g in games.items():
            self.ticker_game[g["ev"] + "-" + g["home"]] = (gid, "home")
            self.ticker_game[g["ev"] + "-" + g["away"]] = (gid, "away")
        self.games = {gid: GameState(gid, g) for gid, g in games.items()}
        self.snaps = {}
        self.positions = {}          # gid -> position dict
        self.pending = []            # tape-backend pending fills
        self.counters = {"signals": 0, "taken": 0, "skips": {},
                         "fills": 0, "no_fill_converged": 0,
                         "no_fill_depth": 0, "no_fill_venue": 0,
                         "trades_closed": 0, "exits_time_stop": 0,
                         "exits_adverse_stop": 0, "exits_settlement": 0,
                         "net_pnl": 0.0, "fees_paid": 0.0}
        self.day = None              # UTC date string for day caps
        self.entries_today = 0
        self.realized_today = 0.0
        self.canary_done = False
        self.halted = False
        self.halt_reason = None
        self.geo_cooldown_until = 0.0

    # ---------- halts ----------
    def halt(self, reason):
        if not self.halted:
            self.halted = True
            self.halt_reason = reason
            self.log(f"HALT {reason}: new entries stopped "
                     f"(exits/settlement continue)")

    def skip_reason(self, row, reason):
        row["decision"] = "SKIP"
        row["reason"] = reason
        self.counters["skips"][reason] = \
            self.counters["skips"].get(reason, 0) + 1
        self.record("signal", row)

    # ---------- books ----------
    def ingest_book_row(self, r):
        if r.get("series") != "KXNBAGAME":
            return
        tk = r.get("tk")
        if tk not in self.ticker_game:
            return
        bt = book_touch(r.get("ob") or {})
        if bt is None:
            return
        snap = {"t": r["t"], "bid": bt[0], "ask": bt[1],
                "ask_sz": bt[2], "bid_sz": bt[3]}
        lst = self.snaps.setdefault(tk, [])
        lst.append(snap)
        if len(lst) > 1500:
            del lst[:500]
        gid, side = self.ticker_game[tk]
        g = self.games[gid]
        self.fair.on_book(gid, side, bt[0], bt[1], snap["t"], g.state,
                          g.tip_t)
        self.check_exit(gid, tk, snap)
        self.check_pending_fill(tk, snap)

    def last_snap_le(self, tk, t):
        lst = self.snaps.get(tk) or []
        for s in reversed(lst):
            if s["t"] <= t:
                return s
        return None

    # ---------- BestBook witness (shadow only) ----------
    def ingest_witness_row(self, r):
        if self.witness is None:
            return
        ingest = getattr(self.witness, "ingest_row", None) or \
            getattr(self.witness, "ingest_record")
        ingest(r)

    def _witness_view(self, tk, sig_t, fair_post, snap, depth_usd):
        """Evaluate the entry test with the witness's fresher Kalshi
        price substituted for the tape touch ask. Depth ALWAYS comes
        from our own Kalshi tape (BestBook size semantics are
        unverified and never gate). Returns None when the witness has
        nothing fresher than the tape touch."""
        if self.witness is None or not self.cfg.shadow_witness:
            return None
        w = self.witness.at(tk, sig_t)
        if w is None:
            return {"available": False}
        w_price, w_recv, w_book_ts = w
        if snap is None:
            return {"available": True, "fresher": False,
                    "note": "no tape book; depth unknowable, "
                            "witness view not evaluable",
                    "ask_c": round(w_price * 100, 2),
                    "t_recv": w_recv, "book_ts": w_book_ts}
        if w_recv <= snap["t"]:
            return {"available": True, "fresher": False,
                    "ask_c": round(w_price * 100, 2),
                    "t_recv": w_recv, "book_ts": w_book_ts}
        reason = self._price_gate_reason(w_price, depth_usd, fair_post)
        return {"available": True, "fresher": True,
                "ask_c": round(w_price * 100, 2),
                "t_recv": w_recv, "book_ts": w_book_ts,
                "stale_c": round((fair_post - w_price) * 100.0, 2),
                "decision": "TAKEN" if reason is None else "SKIP",
                "reason": reason}

    def _witness_fields(self, tk, t):
        """Informational witness snapshot for fill/exit rows."""
        if self.witness is None or not self.cfg.shadow_witness:
            return {}
        w = self.witness.at(tk, t)
        if w is None:
            return {}
        price, t_recv, book_ts = w
        out = {"bb_ask_c": round(price * 100, 2), "bb_t_recv": t_recv}
        if book_ts:
            out["bb_exch_age_s"] = round(t - book_ts, 2)
        return out

    # ---------- ESPN ----------
    def ingest_espn_row(self, r):
        gid = r.get("gid")
        if gid not in self.games:
            return
        g = self.games[gid]
        if r.get("kind") == "scoreboard":
            st = r.get("state")
            if st == "in" and g.state == "pre":
                g.state = "in"
                g.tip_t = r["t"]
            elif st == "post" and g.state != "post":
                g.state = "post"
                try:
                    g.final_hs = int(r.get("hs"))
                except (TypeError, ValueError):
                    g.final_hs = None
                try:
                    g.final_as = int(r.get("as"))
                except (TypeError, ValueError):
                    g.final_as = None
                self.settle_game(gid)
            return
        if r.get("kind") == "play":
            self.process_play(g, r)

    def process_play(self, g, p):
        pid = p.get("play_id")
        if pid in g.seen:
            return
        g.seen.add(pid)
        try:
            seq = int(p.get("seq") or 0)
        except ValueError:
            seq = 0
        g.last_seq = max(g.last_seq, seq)
        prev = g.prev
        if prev is not None and p.get("scoring"):
            dh = (p.get("hs") or 0) - (prev.get("hs") or 0)
            da = (p.get("as") or 0) - (prev.get("as") or 0)
            tid = p.get("team_id")
            if tid and dh > 0 and da == 0:
                g.team_side[tid] = "home"
            elif tid and da > 0 and dh == 0:
                g.team_side[tid] = "away"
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
            t_rem = clk            # OT: current-period clock (desk approx)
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
            elif "Defensive Rebound" in ptype or \
                    "Offensive Rebound" in ptype:
                p_post = sgn
        g.poss = p_post
        g.prev = {"hs": hs, "as": as_}
        # ---- signal gate: Q3/Q4+, scoring or turnover (desk) ----
        if (is_score or is_to) and t_rem is not None and period >= 3:
            ctx = PlayContext(gid=g.gid, play=p, period=period,
                              d_pre=d_pre, d_post=d_post, t_rem=t_rem,
                              p_pre=p_pre, p_post=p_post,
                              is_score=is_score, is_to=is_to)
            quote = self.fair.evaluate(ctx)
            if quote is not None and p["t"] >= self.session_start:
                self.on_signal(g, p, period, quote)

    # ---------- signals / entries ----------
    def _roll_day(self, t):
        d = datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")
        if self.day != d:
            self.day = d
            self.entries_today = 0
            self.realized_today = 0.0

    def on_signal(self, g, p, period, quote):
        side = quote.side
        tk = g.meta["ev"] + "-" + g.meta[side]
        sig_t = p["t"]
        fair_post = quote.fair
        anchor = self.fair.anchor_of(g.gid, side)
        row = {"kind": "signal", "ts_utc": now_iso(), "t": sig_t,
               "gid": g.gid, "code": g.meta["code"], "ev": g.meta["ev"],
               "play_id": p.get("play_id"), "period": period,
               "clock": p.get("clock"), "type": p.get("type"),
               "text": p.get("text"), "side": side, "ticker": tk,
               "dwp_c": quote.dwp_c,
               "wp_pre": round(quote.wp_pre, 4),
               "wp_post": round(quote.wp_post, 4),
               "anchor_mid_c": round(anchor * 100, 2) if anchor is not None else None,
               "fair_post_c": round(fair_post * 100, 2) if fair_post is not None else None}
        g.signals += 1
        self.counters["signals"] += 1

        if fair_post is None:
            return self.skip_reason(row, "NO_ANCHOR")
        if g.gid in self.positions:
            return self.skip_reason(row, "POSITION_OPEN")
        if g.entries >= self.cfg.max_entries_per_game:
            return self.skip_reason(row, "MAX_PER_GAME")
        if any(x["gid"] == g.gid for x in self.pending):
            return self.skip_reason(row, "FILL_PENDING")
        # ---- live-only gates (all inert in parity config) ----
        self._roll_day(sig_t)
        if self.halted:
            return self.skip_reason(row, "HALTED")
        if self.kill_check():
            return self.skip_reason(row, "KILL_SWITCH")
        if self.entries_today >= self.cfg.max_entries_per_day:
            return self.skip_reason(row, "DAY_CAP")
        if self.realized_today <= -self.cfg.daily_loss_halt_usd:
            return self.skip_reason(row, "DAY_LOSS_HALT")
        if self.now_fn() < self.geo_cooldown_until:
            return self.skip_reason(row, "GEO_COOLDOWN")
        snap = self.last_snap_le(tk, sig_t)
        if snap is None:
            # The witness cannot rescue a missing tape book: depth
            # and fill grading are Kalshi-tape truth.
            wv = self._witness_view(tk, sig_t, fair_post, None, 0.0)
            if wv is not None:
                self._record_witness_view(row, "SKIP", "NO_BOOK", None,
                                          None, wv, "tape")
            return self.skip_reason(row, "NO_BOOK")
        ask = snap["ask"]
        depth_usd = ask * snap["ask_sz"]
        rt_fee_c = fees_mod.roundtrip_fee_c(ask)
        stale_c = (fair_post - ask) * 100.0
        row.update({"touch_ask_c": round(ask * 100, 2),
                    "touch_bid_c": round(snap["bid"] * 100, 2),
                    "touch_t": snap["t"],
                    "touch_age_s": round(sig_t - snap["t"], 1),
                    "depth_usd": round(depth_usd, 2),
                    "rt_fee_c": round(rt_fee_c, 2),
                    "stale_c": round(stale_c, 2)})
        tape_reason = self._price_gate_reason(ask, depth_usd, fair_post)
        # ---- BestBook witness view (shadow only; inert otherwise) ----
        wv = self._witness_view(tk, sig_t, fair_post, snap, depth_usd)
        governing = "tape"
        eff_reason = tape_reason
        if wv is not None:
            if wv.get("fresher"):
                governing = "witness"
                eff_reason = wv["reason"]
            self._record_witness_view(
                row,
                "TAKEN" if tape_reason is None else "SKIP", tape_reason,
                round(ask * 100, 2), round(stale_c, 2), wv, governing)
        if eff_reason is not None:
            if governing == "witness" and tape_reason is None:
                row["tape_decision"] = "TAKEN"
                return self.skip_reason(row, "WITNESS_VETO")
            return self.skip_reason(row, eff_reason)
        if governing == "witness":
            row["governing"] = "witness"
        # ---- sizing (desk formula; canary applies to live only) ----
        contracts = fees_mod.contracts_for(
            self.cfg.notional_usd, ask, depth_usd,
            contracts_cap=self.cfg.per_trade_contracts_cap)
        if self.backend.immediate and self.cfg.canary_enabled \
                and not self.canary_done:
            contracts = min(contracts, self.cfg.canary_contracts)
        if contracts < 1:
            return self.skip_reason(row, "SIZE_ZERO")
        row["decision"] = "TAKEN"
        row["contracts_intended"] = contracts
        self.counters["taken"] += 1
        self.record("signal", row)
        intent = {"gid": g.gid, "code": g.meta["code"], "side": side,
                  "ticker": tk, "sig_t": sig_t, "fair_post": fair_post,
                  "play_id": p.get("play_id"), "ask": ask,
                  "depth_usd": depth_usd, "contracts": contracts}
        if self.backend.immediate:
            self.backend.execute_entry(self, intent)
        else:
            self.pending.append(intent)
            self.log(f"SIGNAL TAKEN {g.meta['code']} {side} "
                     f"dwp={row['dwp_c']}c fair={row['fair_post_c']}c "
                     f"ask={row['touch_ask_c']}c (pending tape fill)")

    def _price_gate_reason(self, ask, depth_usd, fair_post):
        """The desk's price gates for one candidate touch ask, in
        desk order. Depth is always our own tape's depth."""
        if not (self.cfg.price_min <= ask <= self.cfg.price_max):
            return "PRICE_BAND"
        if depth_usd < self.cfg.depth_min_usd:
            return "DEPTH"
        stale_c = (fair_post - ask) * 100.0
        if stale_c < fees_mod.roundtrip_fee_c(ask) \
                + self.cfg.entry_buffer_c:
            return "NOT_STALE"
        return None

    def _record_witness_view(self, sig_row, tape_decision, tape_reason,
                             tape_ask_c, tape_stale_c, wv, governing):
        changed = False
        if wv.get("fresher"):
            changed = (tape_decision != wv["decision"]
                       or tape_reason != wv["reason"])
            self.counters["witness_changed"] = \
                self.counters.get("witness_changed", 0) + (1 if changed else 0)
            if changed and tape_decision == "TAKEN":
                self.counters["witness_vetoes"] = \
                    self.counters.get("witness_vetoes", 0) + 1
            if changed and tape_decision == "SKIP" \
                    and wv["decision"] == "TAKEN":
                self.counters["witness_promotes"] = \
                    self.counters.get("witness_promotes", 0) + 1
        self.counters["witness_views"] = \
            self.counters.get("witness_views", 0) + 1
        self.record("signal", {
            "kind": "witness_view", "ts_utc": now_iso(),
            "t": sig_row["t"], "gid": sig_row["gid"],
            "play_id": sig_row["play_id"], "ticker": sig_row["ticker"],
            "tape": {"decision": tape_decision, "reason": tape_reason,
                     "ask_c": tape_ask_c, "stale_c": tape_stale_c},
            "witness": wv, "changed": changed, "governing": governing})

    # ---------- tape-backend fill grading (desk semantics) ----------
    def check_pending_fill(self, tk, snap):
        if self.backend.immediate:
            return
        for pend in list(self.pending):
            if pend["ticker"] != tk:
                continue
            if snap["t"] < pend["sig_t"] + self.cfg.fill_delay_s:
                continue
            self.pending.remove(pend)
            ask = snap["ask"]
            entry_fee_1 = fees_mod.fee_total(1, ask)
            res = {"kind": "fill_result", "ts_utc": now_iso(),
                   "gid": pend["gid"], "play_id": pend["play_id"],
                   "ticker": tk, "fill_snap_t": snap["t"],
                   "fill_ask_c": round(ask * 100, 2),
                   "fair_post_c": round(pend["fair_post"] * 100, 2)}
            res.update(self._witness_fields(tk, snap["t"]))
            if ask >= pend["fair_post"] - entry_fee_1:
                res["outcome"] = "NO_FILL_CONVERGED"
                self.counters["no_fill_converged"] += 1
                self.record("signal", res)
                continue
            depth_usd = ask * snap["ask_sz"]
            contracts = fees_mod.contracts_for(self.cfg.notional_usd,
                                               ask, depth_usd)
            if contracts < 1:
                res["outcome"] = "NO_FILL_DEPTH"
                self.counters["no_fill_depth"] += 1
                self.record("signal", res)
                continue
            e_fee = fees_mod.fee_total(contracts, ask)
            pos = {"gid": pend["gid"], "side": pend["side"],
                   "ticker": tk, "contracts": contracts,
                   "entry_price": ask, "entry_fee": e_fee,
                   "fill_t": snap["t"], "fair_post": pend["fair_post"],
                   "play_id": pend["play_id"], "sig_t": pend["sig_t"]}
            self.positions[pend["gid"]] = pos
            self.games[pend["gid"]].entries += 1
            self.entries_today += 1
            self.counters["fills"] += 1
            res.update({"outcome": "FILLED", "contracts": contracts,
                        "entry_fee": e_fee,
                        "notional_usd": round(contracts * ask, 2)})
            self.record("signal", res)
            self.log(f"FILLED {tk} {contracts}x @ {res['fill_ask_c']}c")

    def sweep_stale_pending(self, now):
        """Desk rule: a pending fill with no snapshot for 900s dies."""
        if self.backend.immediate:
            return
        for pend in list(self.pending):
            if now - pend["sig_t"] > 900:
                self.pending.remove(pend)
                self.counters["no_fill_no_snapshot"] = \
                    self.counters.get("no_fill_no_snapshot", 0) + 1
                self.record("signal", {
                    "kind": "fill_result", "ts_utc": now_iso(),
                    "gid": pend["gid"], "play_id": pend["play_id"],
                    "ticker": pend["ticker"],
                    "outcome": "NO_FILL_NO_SNAPSHOT"})

    # ---------- exits ----------
    def check_exit(self, gid, tk, snap):
        pos = self.positions.get(gid)
        if not pos or pos["ticker"] != tk:
            return
        bid = snap["bid"]
        if bid is None or bid <= 0:
            return     # no bid to sell into; wait (desk rule)
        # adverse stop first (live-only rule; disabled in parity mode)
        if self.cfg.adverse_stop_enabled and \
                bid <= pos["entry_price"] - self.cfg.adverse_stop_c / 100.0:
            self.exit_position(gid, bid, snap["t"], "ADVERSE_STOP")
            return
        if snap["t"] >= pos["fill_t"] + self.cfg.time_stop_s:
            self.exit_position(gid, bid, snap["t"], "TIME_STOP")

    def exit_position(self, gid, ref_bid, t, kind):
        pos = self.positions[gid]
        if self.backend.immediate:
            out = self.backend.execute_exit(self, pos, ref_bid, kind)
            if out is None:
                return          # backend logged the failure; stay open
            if out[0] == "partial":
                _, vwap, x_fee, filled = out
                self.close_partial(gid, filled, vwap, x_fee, kind, t)
                return
            _, exit_price, exit_fee = out
        else:
            exit_price = ref_bid
            exit_fee = fees_mod.fee_total(pos["contracts"], exit_price)
        self.close_position(gid, exit_price=exit_price, exit_t=t,
                            kind=kind, exit_fee=exit_fee)

    def close_partial(self, gid, contracts, exit_price, exit_fee, kind,
                      exit_t):
        """Book a partial close (live backend sold part of the
        position): the closed slice carries a proportional share of
        the entry fee; the residual stays open with the rest."""
        pos = self.positions[gid]
        total = float(pos["contracts"])
        share = float(contracts) / total
        entry_fee_part = round(pos["entry_fee"] * share, 4)
        pnl = contracts * (exit_price - pos["entry_price"]) \
            - entry_fee_part - exit_fee
        pos["contracts"] = total - float(contracts)
        pos["entry_fee"] = round(pos["entry_fee"] - entry_fee_part, 4)
        self.counters["trades_closed"] += 1
        self.counters["net_pnl"] = round(self.counters["net_pnl"] + pnl, 4)
        self.counters["fees_paid"] = round(
            self.counters["fees_paid"] + entry_fee_part + exit_fee, 4)
        self._roll_day(exit_t)
        self.realized_today = round(self.realized_today + pnl, 4)
        g = self.games[gid]
        self.record("trade", {
            "ts_utc": now_iso(), "gid": gid, "code": g.meta["code"],
            "side": pos["side"], "ticker": pos["ticker"],
            "play_id": pos["play_id"], "contracts": contracts,
            "partial": True,
            "entry_price_c": round(pos["entry_price"] * 100, 2),
            "entry_fee": entry_fee_part, "entry_t": pos["fill_t"],
            "fair_post_c": round(pos["fair_post"] * 100, 2),
            "exit_kind": kind, "exit_price_c": round(exit_price * 100, 2),
            "exit_fee": exit_fee, "exit_t": exit_t,
            "hold_s": round(exit_t - pos["fill_t"], 1),
            "pnl_usd": round(pnl, 4)})
        self.log(f"PARTIAL CLOSE {g.meta['code']} {contracts}x {kind} "
                 f"pnl=${pnl:.2f}; residual {pos['contracts']} open")

    def settle_game(self, gid):
        pos = self.positions.get(gid)
        if not pos:
            return
        g = self.games[gid]
        if g.final_hs is None or g.final_as is None:
            return
        home_won = g.final_hs > g.final_as
        won = (pos["side"] == "home") == home_won
        self.close_position(gid, exit_price=1.0 if won else 0.0,
                            exit_t=self.now_fn(), kind="SETTLEMENT",
                            exit_fee=0.0)

    def close_position(self, gid, exit_price, exit_t, kind, exit_fee):
        pos = self.positions.pop(gid)
        c = pos["contracts"]
        pnl = c * (exit_price - pos["entry_price"]) \
            - pos["entry_fee"] - exit_fee
        self.counters["trades_closed"] += 1
        self.counters["net_pnl"] = round(self.counters["net_pnl"] + pnl, 4)
        self.counters["fees_paid"] = round(
            self.counters["fees_paid"] + pos["entry_fee"] + exit_fee, 4)
        self._roll_day(exit_t)
        self.realized_today = round(self.realized_today + pnl, 4)
        if kind == "TIME_STOP":
            self.counters["exits_time_stop"] += 1
        elif kind == "ADVERSE_STOP":
            self.counters["exits_adverse_stop"] += 1
        else:
            self.counters["exits_settlement"] += 1
        g = self.games[gid]
        self.record("trade", {
            "ts_utc": now_iso(), "gid": gid, "code": g.meta["code"],
            "side": pos["side"], "ticker": pos["ticker"],
            "play_id": pos["play_id"], "contracts": c,
            "entry_price_c": round(pos["entry_price"] * 100, 2),
            "entry_fee": pos["entry_fee"], "entry_t": pos["fill_t"],
            "fair_post_c": round(pos["fair_post"] * 100, 2),
            "exit_kind": kind, "exit_price_c": round(exit_price * 100, 2),
            "exit_fee": exit_fee, "exit_t": exit_t,
            "hold_s": round(exit_t - pos["fill_t"], 1),
            "pnl_usd": round(pnl, 4),
            **self._witness_fields(pos["ticker"], exit_t)})
        self.log(f"CLOSED {g.meta['code']} {pos['side']} {kind} "
                 f"pnl=${pnl:.2f}")
        if self.realized_today <= -self.cfg.daily_loss_halt_usd \
                and not self.cfg.parity_mode:
            self.halt(f"DAY_LOSS_HALT realized_today="
                      f"{self.realized_today:.2f}")

    # ---------- state ----------
    def to_json(self):
        return {"session_start": self.session_start,
                "games": {gid: g.to_json() for gid, g in self.games.items()},
                "positions": self.positions, "pending": self.pending,
                "counters": self.counters, "day": self.day,
                "entries_today": self.entries_today,
                "realized_today": self.realized_today,
                "canary_done": self.canary_done,
                "halted": self.halted, "halt_reason": self.halt_reason}

    def load_json(self, s):
        self.session_start = s["session_start"]
        for gid, d in s["games"].items():
            if gid in self.games:
                self.games[gid] = GameState.from_json(
                    gid, self.games_meta[gid], d)
        self.positions = s["positions"]
        self.pending = s["pending"]
        self.counters = s["counters"]
        self.day = s.get("day")
        self.entries_today = s.get("entries_today", 0)
        self.realized_today = s.get("realized_today", 0.0)
        self.canary_done = s.get("canary_done", False)
        self.halted = s.get("halted", False)
        self.halt_reason = s.get("halt_reason")

    def all_done(self):
        return (all(g.state == "post" for g in self.games.values())
                and not self.positions and not self.pending)
