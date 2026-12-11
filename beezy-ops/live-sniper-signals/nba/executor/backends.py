"""Execution backends.

TapeBackend (immediate=False): the paper desk's semantics — entries
pend and are graded against the book tape at signal+2.5s; exits execute
at the tape bid. Used by the replay test and by the live-loop SHADOW
mode (in shadow mode the main program additionally logs a SHADOW_ORDER
record for every decision, and the engine's trade log is the
hypothetical result).

LiveBackend (immediate=True): real orders through KalshiVenue.
Fill truth rule: positions are booked ONLY from venue fills (parsed by
fills.py), and every submission is reconciled against the venue
before its outcome is logged. Before every entry the venue position
for the ticker must read flat and agree with local state; any
unexplained mismatch halts entries (HALT_RECONCILE).
"""
import time
import uuid


class TapeBackend:
    immediate = False
    name = "tape"


class LiveBackend:
    immediate = True
    name = "live"

    def __init__(self, venue, config, log):
        self.venue = venue
        self.cfg = config
        self.log = log

    # ---------- reconciliation ----------
    def reconcile(self, engine, context):
        """Compare venue positions against local state for every
        covered ticker. Returns True when they agree. On any
        unexplained mismatch: halt entries and log HALT_RECONCILE."""
        try:
            venue_pos = self.venue.positions()
        except Exception as e:
            engine.halt(f"HALT_RECONCILE {context}: venue positions "
                        f"unreadable ({e})")
            engine.record("order", {"kind": "HALT_RECONCILE",
                                    "context": context, "error": str(e)})
            return False
        problems = []
        for tk, (gid, side) in engine.ticker_game.items():
            v = venue_pos.get(tk, 0.0)
            local = engine.positions.get(gid)
            l = float(local["contracts"]) if local and \
                local["ticker"] == tk else 0.0
            if abs(v - l) > 1e-9:
                problems.append(f"{tk}: venue {v} != local {l}")
        if problems:
            engine.halt("HALT_RECONCILE " + context + ": "
                        + "; ".join(problems))
            engine.record("order", {"kind": "HALT_RECONCILE",
                                    "context": context,
                                    "problems": problems})
            return False
        return True

    def pre_entry_check(self, engine, intent):
        """Before every entry: venue must be flat on this ticker and
        agree with local state (requirement: reconcile before entry)."""
        try:
            v = self.venue.position_of(intent["ticker"])
        except Exception as e:
            engine.halt(f"HALT_RECONCILE pre-entry: position read "
                        f"failed ({e})")
            return False
        if abs(v) > 1e-9:
            engine.halt(f"HALT_RECONCILE pre-entry: venue holds {v} "
                        f"on {intent['ticker']} but local state is flat")
            engine.record("order", {"kind": "HALT_RECONCILE",
                                    "context": "pre-entry",
                                    "ticker": intent["ticker"],
                                    "venue_contracts": v})
            return False
        return True

    # ---------- entries ----------
    def _coid(self, intent):
        base = f"nbx-{intent['gid'][-6:]}-{str(intent['play_id'])[-8:]}" \
               f"-{intent['side'][0]}"
        return base[:64]

    def execute_entry(self, engine, intent):
        if not self.pre_entry_check(engine, intent):
            engine.record("signal", {"kind": "fill_result",
                                     "gid": intent["gid"],
                                     "play_id": intent["play_id"],
                                     "ticker": intent["ticker"],
                                     "outcome": "NO_ENTRY_HALTED"})
            return
        coid = self._coid(intent)
        res = self.venue.submit(ticker=intent["ticker"], coid=coid,
                                book_side="bid",
                                count=intent["contracts"],
                                price=intent["ask"])
        engine.record("order", {
            "kind": "ORDER_RESULT", "stage": "entry",
            "ticker": intent["ticker"], "client_order_id": coid,
            "status": res.status, "contracts": res.contracts,
            "vwap_c": round(res.vwap * 100, 2) if res.vwap else None,
            "fees": res.fees, "order_id": res.order_id,
            "geo_blocks": res.geo_blocks, "notes": res.notes})
        if res.geo_blocks:
            engine.counters["geo_blocks"] = \
                engine.counters.get("geo_blocks", 0) + res.geo_blocks
            engine.geo_cooldown_until = engine.now_fn() \
                + self.cfg.geo_block_cooldown_s
        if res.status in ("GEO_BLOCKED", "UNKNOWN"):
            engine.halt(f"entry {res.status.lower()} on "
                        f"{intent['ticker']} — manual review before "
                        f"further entries")
            return
        if res.contracts <= 0:
            engine.counters["no_fill_venue"] += 1
            engine.record("signal", {"kind": "fill_result",
                                     "gid": intent["gid"],
                                     "play_id": intent["play_id"],
                                     "ticker": intent["ticker"],
                                     "outcome": "NO_FILL_VENUE",
                                     "venue_status": res.status})
            return
        pos = {"gid": intent["gid"], "side": intent["side"],
               "ticker": intent["ticker"],
               "contracts": int(res.contracts) if float(res.contracts).is_integer()
                            else res.contracts,
               "entry_price": res.vwap, "entry_fee": res.fees,
               "fill_t": engine.now_fn(),
               "fair_post": intent["fair_post"],
               "play_id": intent["play_id"], "sig_t": intent["sig_t"],
               "entry_order_id": res.order_id, "coid": coid}
        engine.positions[intent["gid"]] = pos
        engine.games[intent["gid"]].entries += 1
        engine.entries_today += 1
        engine.counters["fills"] += 1
        if self.cfg.canary_enabled:
            engine.canary_done = True
        engine.record("signal", {"kind": "fill_result",
                                 "gid": intent["gid"],
                                 "play_id": intent["play_id"],
                                 "ticker": intent["ticker"],
                                 "outcome": "FILLED",
                                 "contracts": pos["contracts"],
                                 "entry_fee": res.fees,
                                 "venue_vwap_c": round(res.vwap * 100, 2)})
        self.log(f"LIVE FILLED {intent['ticker']} {pos['contracts']}x "
                 f"@ {res.vwap * 100:.1f}c (venue fills)")

    # ---------- exits ----------
    def execute_exit(self, engine, pos, ref_bid, kind):
        """Sell the venue's actual contracts at the venue's current
        bid, IOC. Returns (exit_vwap, exit_fees) from venue fills, or
        None to keep the position open (failure already logged)."""
        ticker = pos["ticker"]
        try:
            held = self.venue.position_of(ticker)
        except Exception as e:
            self.log(f"EXIT {ticker}: venue position read failed ({e}); "
                     f"keeping position open")
            return None
        if held <= 0:
            self.log(f"EXIT {ticker}: venue already flat — position "
                     f"resolved outside the executor; halting entries "
                     f"for manual review")
            engine.halt("HALT_RECONCILE exit: venue flat, local open")
            engine.record("order", {"kind": "HALT_RECONCILE",
                                    "context": "exit",
                                    "ticker": ticker})
            return None
        try:
            book = self.venue.client().get_orderbook(ticker)
            bid = book.best_bid("yes")
        except Exception as e:
            self.log(f"EXIT {ticker}: book read failed ({e}); "
                     f"keeping position open")
            return None
        if bid is None or bid <= 0:
            return None
        coid = f"nbx-x-{str(pos['play_id'])[-8:]}-{uuid.uuid4().hex[:6]}"
        res = self.venue.submit(ticker=ticker, coid=coid,
                                book_side="ask", count=held, price=bid)
        engine.record("order", {
            "kind": "ORDER_RESULT", "stage": "exit", "exit_kind": kind,
            "ticker": ticker, "client_order_id": coid,
            "status": res.status, "contracts": res.contracts,
            "vwap_c": round(res.vwap * 100, 2) if res.vwap else None,
            "fees": res.fees, "order_id": res.order_id,
            "geo_blocks": res.geo_blocks, "notes": res.notes})
        if res.geo_blocks:
            engine.counters["geo_blocks"] = \
                engine.counters.get("geo_blocks", 0) + res.geo_blocks
        if res.contracts <= 0:
            self.log(f"EXIT {ticker}: no exit fills (status "
                     f"{res.status}); keeping position open")
            return None
        # verify flatness; a residual means the exit only partly
        # filled — book the filled slice as a partial close (engine
        # carries the residual with its remaining cost basis) and halt
        # entries for human review.
        try:
            residual = self.venue.position_of(ticker)
        except Exception:
            residual = None
        if residual and residual > 0:
            self.log(f"EXIT {ticker}: partial exit; residual "
                     f"{residual} contracts remain open")
            engine.halt("HALT_RECONCILE exit: partial exit residual")
            return ("partial", res.vwap, res.fees, res.contracts)
        return ("full", res.vwap, res.fees)
