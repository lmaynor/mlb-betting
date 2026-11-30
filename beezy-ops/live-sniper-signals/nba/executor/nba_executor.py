#!/usr/bin/env python3
"""NBA live executor — main program (DARK by default).

Modes:
  shadow (default): TapeBackend. Reads the same Kalshi/ESPN tapes as
    the paper desk, plus the BestBook witness (normalized tape;
    raw-stream fallback). Computes would-be orders and logs them as
    SHADOW_ORDER records; hypothetical fills/exits grade against our
    own Kalshi tape (execution truth). Every entry decision logs both
    views — tape-alone vs BestBook-witness — and the witness view
    governs shadow decisions when it is fresher. If production keys
    are reachable, a READ-ONLY client (the Kalshi client refuses
    non-GETs at the request layer) reads the real balance/positions
    for display and reconcile notes. Shadow can never submit an order:
    no order-capable client is constructed.
  live: requires the full arm (config.live_armed(): NBA_EXEC_LIVE=1,
    KALSHI_PROD_QUOTES_ARMED=1, LIVE.LOCK removed by the owner). Uses
    LiveBackend over the production Kalshi client. Startup
    reconciliation against the venue is mandatory; a mismatch halts
    entries before the first signal.

Usage:
  python3 nba_executor.py --games-file games_2026-11-30.json \
      [--mode shadow|live] [--no-witness] [--hard-stop EPOCH]

The games file uses the paper desk's GAMES schema:
  {gid: {"code": ..., "ev": ..., "home": ..., "away": ...}}
A hand-checked games file is a safety feature for a live executor:
a wrong home/away mapping would flip sides, so slates are never
auto-discovered into live trading.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
NBA_DIR = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-combined")

import config as cfg_mod
from config import ExecutorConfig
from engine import Engine, now_iso
from fair import AnchoredSternFair
from backends import TapeBackend, LiveBackend

ESPN_F = os.path.join(NBA_DIR, "nba_espn_events.jsonl")
FASTML_F = os.path.join(NBA_DIR, "nba_kalshi_books_fastml.jsonl")
BOOKS_F = os.path.join(NBA_DIR, "nba_kalshi_books.jsonl")
SIGNALS_F = os.path.join(HERE, "nba_exec_signals.jsonl")
TRADES_F = os.path.join(HERE, "nba_exec_trades.jsonl")
ORDERS_F = os.path.join(HERE, "nba_exec_orders.jsonl")
SUMMARY_F = os.path.join(HERE, "nba_exec_summary.json")
LOCK_F = os.path.join(HERE, ".nba_executor.lock")


def append_jsonl(path, row):
    with open(path, "a") as f:
        f.write(json.dumps(row) + "\n")


class Tail:
    """Incremental JSONL reader with a persisted byte offset
    (paper desk's, verbatim)."""

    def __init__(self, path, offset=0):
        self.path = path
        self.offset = offset

    def read_new(self):
        out = []
        try:
            size = os.path.getsize(self.path)
        except OSError:
            return out
        if size < self.offset:
            self.offset = 0
        if size == self.offset:
            return out
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            data = f.read()
        last_nl = data.rfind(b"\n")
        if last_nl < 0:
            return out
        chunk = data[:last_nl + 1]
        self.offset += len(chunk)
        for ln in chunk.decode("utf-8", "replace").splitlines():
            ln = ln.strip()
            if ln:
                try:
                    out.append(json.loads(ln))
                except json.JSONDecodeError:
                    pass
        return out


class Executor:
    def __init__(self, games, mode, use_witness, hard_stop):
        self.mode = mode
        self.hard_stop = hard_stop
        self.cfg = ExecutorConfig.load()
        self.tails = {}
        self.witness = None
        self.witness_source = None

        def record(kind, row):
            if kind == "signal":
                append_jsonl(SIGNALS_F, row)
                if mode == "shadow" and row.get("decision") == "TAKEN":
                    append_jsonl(ORDERS_F, {
                        "kind": "SHADOW_ORDER", "stage": "entry",
                        "ts_utc": now_iso(), "ticker": row["ticker"],
                        "side": "buy YES", "book_side": "bid",
                        "count": row.get("contracts_intended"),
                        "price_c": row.get("touch_ask_c"),
                        "play_id": row.get("play_id"),
                        "governing": row.get("governing", "tape")})
            elif kind == "trade":
                append_jsonl(TRADES_F, row)
                if mode == "shadow":
                    append_jsonl(ORDERS_F, {
                        "kind": "SHADOW_ORDER", "stage": "exit",
                        "exit_kind": row["exit_kind"],
                        "ts_utc": now_iso(), "ticker": row["ticker"],
                        "side": "sell YES", "book_side": "ask",
                        "count": row["contracts"],
                        "price_c": row["exit_price_c"],
                        "play_id": row.get("play_id")})
            elif kind == "order":
                append_jsonl(ORDERS_F, row)

        def log(msg):
            print(f"[{now_iso()}] {msg}", flush=True)

        self.log = log
        fair = AnchoredSternFair(qual_dwp_c=self.cfg.qual_dwp_c)

        if mode == "live":
            import venue as venue_mod
            from mlb.execution.kalshi.client import PROD_QUOTES_ENV
            factory = lambda rebuild=False: venue_mod.build_client(
                PROD_QUOTES_ENV)
            ven = venue_mod.KalshiVenue(factory, self.cfg, log)
            backend = LiveBackend(ven, self.cfg, log)
        else:
            backend = TapeBackend()
            if use_witness:
                import witness as witness_mod
                self.witness, self.witness_source, wpath = \
                    witness_mod.open_witness()
                self.cfg.shadow_witness = True
                self.tails["witness"] = Tail(wpath, 0)
                log(f"BestBook witness attached: {self.witness_source} "
                    f"({wpath})")

        self.engine = Engine(
            games, fair, self.cfg, backend, record, log,
            session_start=time.time(),
            kill_check=lambda: cfg_mod.kill_switch_active(),
            witness=self.witness)
        self.backend = backend
        self.load_state()
        if "espn" not in self.tails:
            self.tails["espn"] = Tail(ESPN_F, 0)
            self.tails["fastml"] = Tail(FASTML_F, 0)
            self.tails["books"] = Tail(BOOKS_F, 0)

    # ---------- persistence ----------
    def load_state(self):
        p = cfg_mod.STATE_PATH
        if not os.path.exists(p):
            return
        with open(p) as f:
            s = json.load(f)
        self.engine.load_json(s["engine"])
        for k, off in s["offsets"].items():
            path = {"espn": ESPN_F, "fastml": FASTML_F,
                    "books": BOOKS_F}.get(k)
            if path:
                self.tails[k] = Tail(path, off)
        if "witness" in s["offsets"] and "witness" in self.tails:
            self.tails["witness"].offset = s["offsets"]["witness"]
        self.log(f"executor resumed from state "
                 f"(session_start={self.engine.session_start})")

    def save_state(self):
        s = {"engine": self.engine.to_json(),
             "offsets": {k: t.offset for k, t in self.tails.items()},
             "mode": self.mode, "witness_source": self.witness_source}
        tmp = cfg_mod.STATE_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(s, f)
        os.replace(tmp, cfg_mod.STATE_PATH)

    def write_summary(self, final):
        e = self.engine
        games = {}
        for gid, g in e.games.items():
            games[g.meta["code"]] = {
                "gid": gid, "state": g.state,
                "anchor_mid_home_c": round(e.fair.anchor_of(gid, "home") * 100, 2)
                    if e.fair.anchor_of(gid, "home") is not None else None,
                "anchor_mid_away_c": round(e.fair.anchor_of(gid, "away") * 100, 2)
                    if e.fair.anchor_of(gid, "away") is not None else None,
                "final": (f"{g.final_hs}-{g.final_as}"
                          if g.final_hs is not None else None),
                "signals": g.signals, "entries": g.entries}
        out = {"generated_utc": now_iso(), "final": final,
               "mode": self.mode,
               "live_armed": cfg_mod.live_armed(),
               "witness_source": self.witness_source,
               "fair": e.fair.name, "games": games,
               "counters": e.counters,
               "halted": e.halted, "halt_reason": e.halt_reason,
               "open_positions": list(e.positions.values()),
               "pending_fills": len(e.pending)}
        tmp = SUMMARY_F + ".tmp"
        with open(tmp, "w") as f:
            json.dump(out, f, indent=1)
        os.replace(tmp, SUMMARY_F)

    # ---------- startup reconciliation ----------
    def startup_reconcile(self):
        if self.mode == "live":
            ok = self.backend.reconcile(self.engine, "startup")
            bal = None
            try:
                bal = self.backend.venue.balance_usd()
            except Exception as ex:
                self.log(f"balance read failed: {ex}")
            self.log(f"startup reconcile: {'OK' if ok else 'HALTED'}; "
                     f"balance=${bal}")
            return ok
        # shadow: advisory account read via the READ-ONLY client
        try:
            import venue as venue_mod
            from mlb.execution.kalshi.client import PROD_READONLY_ENV
            ven = venue_mod.KalshiVenue(
                lambda rebuild=False: venue_mod.build_client(
                    PROD_READONLY_ENV), self.cfg, self.log)
            pos = ven.positions()
            bal = ven.balance_usd()
            ours = {tk: p for tk, p in pos.items()
                    if tk in self.engine.ticker_game and p}
            self.log(f"shadow account read (read-only): balance=${bal}; "
                     f"venue positions on covered tickers: {ours or 'none'}")
        except Exception as ex:
            self.log(f"shadow account read skipped ({ex}); "
                     f"shadow continues on tapes alone")
        return True

    # ---------- main loop ----------
    def run(self):
        e = self.engine
        self.log(f"executor starting mode={self.mode} "
                 f"armed={cfg_mod.live_armed()} "
                 f"fair={e.fair.name} backend={self.backend.name} "
                 f"witness={self.witness_source}")
        self.startup_reconcile()
        last_save = 0.0
        while True:
            for key in ("fastml", "books", "witness", "espn"):
                tail = self.tails.get(key)
                if tail is None:
                    continue
                for r in tail.read_new():
                    if key == "espn":
                        e.ingest_espn_row(r)
                    elif key == "witness":
                        e.ingest_witness_row(r)
                    else:
                        e.ingest_book_row(r)
            now = time.time()
            e.sweep_stale_pending(now)
            if now - last_save > 5:
                self.save_state()
                self.write_summary(final=False)
                last_save = now
            if e.all_done():
                self.save_state()
                self.write_summary(final=True)
                self.log(f"all covered games final; executor done. "
                         f"counters={e.counters}")
                return 0
            if self.hard_stop and now > self.hard_stop:
                self.save_state()
                self.write_summary(final=True)
                self.log("hard stop reached; executor exiting.")
                return 0
            time.sleep(1.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games-file", required=True)
    ap.add_argument("--mode", choices=["shadow", "live"],
                    default="shadow")
    ap.add_argument("--no-witness", action="store_true")
    ap.add_argument("--hard-stop", type=float, default=None)
    args = ap.parse_args()

    if args.mode == "live" and not cfg_mod.live_armed():
        print("REFUSED: live mode requested but the executor is not "
              "armed. Arming requires ALL of: NBA_EXEC_LIVE=1, "
              "KALSHI_PROD_QUOTES_ARMED=1, and LIVE.LOCK removed by "
              "the owner (see README). No client was constructed; "
              "nothing was submitted.", flush=True)
        return 2

    with open(args.games_file) as f:
        games = json.load(f)

    import fcntl
    lf = open(LOCK_F, "w")
    try:
        fcntl.flock(lf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("another executor instance holds the lock; exiting",
              flush=True)
        return 0
    return Executor(games, args.mode, not args.no_witness,
                    args.hard_stop).run()


if __name__ == "__main__":
    sys.exit(main())
