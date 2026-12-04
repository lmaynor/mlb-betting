#!/usr/bin/env python3
"""BestBook NORMALIZED witness tape (OPS-21, integration lane).

Tails the standing recorder's banked raw stream (bestbook_stream.jsonl
+ rolled bestbook_stream_segNNN.jsonl[.gz], via
bestbook_query.iter_records) and emits a normalized tape in OUR book
-tape conventions — the same field names and semantics as the Kalshi
book tapes (kalshi_books.jsonl / kalshi_snapshots.jsonl) our joins
already read — to:

  ~/workspace/beezy/live-odds-measurement/bestbook_books.jsonl  (all leagues)
  ~/workspace/beezy/live-sniper-signals/nba/bestbook_books.jsonl (NBA only)

The raw stream stays banked verbatim as evidence; this tape is the
derived, join-ready form. One row per book-side price state:

  t, ts      OUR UTC receive time (epoch + ISO), from the raw record
  source     "bestbook"
  game       our game code (LVCLE, MINSAC) or null if unmapped
  ev, tk     our Kalshi event / market tickers where the mapping
             resolves them (moneyline always; totals when the strike
             matches exactly; spreads null — Kalshi's spread series
             is a margin ladder with no 1:1 main-spread market)
  bb_event, bb_line   BestBook's ids (resolve via the bidirectional
             mapping file, bestbook_mapping.json)
  book       venue id (dk, fd, kalshi, novig, px, ...)
  market     market type (moneyline, spread, total, player_points…)
  period, team, player, line
  side       "yes" | "no"
  prob, american, decimal    the price, three ways (prob is pre-fee)
  size       contracts available at the price (exchanges), else null
  fee        fee per $1 of payout (exchanges), else null
  book_ts    the exchange's own timestamp, ms — THE staleness field.
             BestBook's `since` is documented approximate on
             exchanges and is deliberately NOT carried here and must
             never be used for staleness math; joins use book_ts
             plus our receive time (t/ts).
  removed    true only on removal rows

Emission rule: a row is emitted when a book-side's price identity
(american, decimal, prob, fee) changes, when it is removed, or when
a resync flushes state (removal rows for everything held, then the
rebuilt snapshot re-emits as new). Size is carried on each row as of
emission but never triggers one by itself — exchange sizes wobble
constantly without the price moving, and this is a price-state
tape; depth history lives in the raw bank and the venue-direct
Kalshi book tapes. Consumers reconstruct state by
taking the latest row per (bb_line, book, side) at or before a
timestamp — the same read pattern as our other tapes, no per-consumer
glue. seq resets (feed restarts) cannot corrupt or double-count the
tape: emission diffs against held state, never against seq; a
regression is only counted in the state file for diagnostics.

Source hierarchy: BestBook is the PRIMARY witness source; ParlayAPI
tapes remain the secondary filler where BestBook is thin or during
live:false episodes (owner direction, Nov 29 2026). Witness data
only — never a model input.

Also refreshes bestbook_mapping.json (in-process, via
bestbook_query.build_mapping) at startup and every ~20h when
BESTBOOK_KEY is in the environment, so the persisted mapping stays
daily-fresh. State persists to bestbook_witness_state.json — the
fleet watchdog's freshness proof, rewritten at least every 10s.
"""
import gzip
import json
import os
import shutil
import sys
import threading
import time
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import bestbook_query as bq  # noqa: E402

STATE_PATH = os.path.join(BASE, "bestbook_witness_state.json")
OUT_ALL = os.path.expanduser(
    "~/workspace/beezy/live-odds-measurement/bestbook_books.jsonl")
OUT_NBA = os.path.expanduser(
    "~/workspace/beezy/live-sniper-signals/nba/bestbook_books.jsonl")
MAPPING_MAX_AGE_S = 20 * 3600
POLL_S = 2.0
ROLL_BYTES = 512 * 1024 * 1024   # roll + gzip an output at this size


def _gzip_file(path):
    gz = path + ".gz"
    with open(path, "rb") as fin, gzip.open(gz, "wb", compresslevel=6) as fout:
        shutil.copyfileobj(fin, fout, length=1024 * 1024)
    os.remove(path)


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def price_identity(p):
    return (p.get("american"), p.get("decimal"), p.get("prob"),
            p.get("fee"))


class Witness:
    def __init__(self):
        self.state = bq.BoardState()
        self.pos = None
        self.emitted = 0
        self.emitted_nba = 0
        self.seq_resets = 0
        self.resyncs = 0
        self.last_seq = None
        self.started = time.time()
        self.last_state_write = 0.0
        self.last_mapping_check = 0.0
        self.by_bb = {}
        self.load_persisted()
        self.refresh_mapping(force=True)
        self.out_all = open(OUT_ALL, "a", buffering=1)
        self.out_nba = open(OUT_NBA, "a", buffering=1)

    # ---------------------------------------------------------- mapping
    def refresh_mapping(self, force=False):
        now = time.time()
        if not force and now - self.last_mapping_check < 3600:
            return
        self.last_mapping_check = now
        age = None
        if os.path.exists(bq.MAPPING_PATH):
            age = now - os.path.getmtime(bq.MAPPING_PATH)
        if (force or age is None or age > MAPPING_MAX_AGE_S) \
                and os.environ.get("BESTBOOK_KEY"):
            try:
                bq.build_mapping()
            except Exception as e:  # noqa: BLE001 - never fatal
                print(f"[witness] mapping build failed: {e}", flush=True)
        self.by_bb = bq.load_mapping().get("by_bb_event") or {}

    def entry(self, bb_event):
        return self.by_bb.get(bb_event) or {}

    def resolve_tk(self, line, side):
        """Our Kalshi market ticker for a BestBook line+side, or None.
        Moneyline: the game event's ticker for the winning team
        (yes = away, no = home). Totals: the TOTAL-series ticker
        whose floor_strike equals the line exactly. Else None."""
        e = self.entry(line.get("event"))
        if not e or not e.get("kalshi_event"):
            return None
        tbe = e.get("kalshi_tickers_by_event") or {}
        mtype = line.get("type")
        if mtype == "moneyline":
            team = (e.get("away") if side == "yes" else e.get("home")) or {}
            want = bq._norm(e.get("league"), team.get("id"))
            for tk in tbe.get(e["kalshi_event"], []):
                suffix = tk.rsplit("-", 1)[-1]
                if bq._norm(e.get("league"), suffix) == want:
                    return tk
            return None
        if mtype == "total":
            strikes = e.get("kalshi_strikes") or {}
            for ev, tks in tbe.items():
                if "TOTAL" not in ev:
                    continue
                for tk in tks:
                    if strikes.get(tk) is not None \
                            and float(strikes[tk]) == float(line.get("line")):
                        return tk
            return None
        return None

    # ---------------------------------------------------------- state io
    def load_persisted(self):
        if os.path.exists(STATE_PATH):
            try:
                with open(STATE_PATH) as f:
                    s = json.load(f)
                self.pos = s.get("pos")
                self.emitted = s.get("emitted") or 0
                self.emitted_nba = s.get("emitted_nba") or 0
                self.seq_resets = s.get("seq_resets") or 0
                self.resyncs = s.get("resyncs") or 0
            except Exception:
                pass

    def maybe_roll(self):
        """Roll an output past ROLL_BYTES to <name>.<UTC stamp>.jsonl
        and gzip it in the background (the recorder's segment pattern
        applied to the normalized tapes)."""
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        for attr, path in (("out_all", OUT_ALL), ("out_nba", OUT_NBA)):
            try:
                if os.path.getsize(path) < ROLL_BYTES:
                    continue
            except OSError:
                continue
            f = getattr(self, attr)
            f.close()
            rolled = f"{path}.{stamp}.jsonl"
            os.replace(path, rolled)
            threading.Thread(target=_gzip_file, args=(rolled,),
                             daemon=True).start()
            setattr(self, attr, open(path, "a", buffering=1))
            print(f"[witness] rolled {path} -> {rolled}", flush=True)

    def write_state(self):
        self.maybe_roll()
        tmp = STATE_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"ts": iso(time.time()), "pos": self.pos,
                       "emitted": self.emitted,
                       "emitted_nba": self.emitted_nba,
                       "seq_resets": self.seq_resets,
                       "resyncs": self.resyncs,
                       "lines_in_state": len(self.state.lines),
                       "live": self.state.live,
                       "started_utc": iso(self.started)}, f, indent=1)
        os.replace(tmp, STATE_PATH)
        self.last_state_write = time.time()

    # ---------------------------------------------------------- emit
    def emit_price(self, rec_t, rec_utc, line, p, removed=False):
        e = self.entry(line.get("event"))
        row = {
            "t": rec_t, "ts": rec_utc, "source": "bestbook",
            "game": e.get("our_code"),
            "ev": e.get("kalshi_event"),
            "tk": self.resolve_tk(line, p.get("side")),
            "bb_event": line.get("event"), "bb_line": line.get("id"),
            "book": p.get("book"), "market": line.get("type"),
            "period": line.get("period"), "team": line.get("team"),
            "player": (line.get("player") or {}).get("id")
            if line.get("player") else None,
            "line": line.get("line"), "side": p.get("side"),
            "prob": p.get("prob"), "american": p.get("american"),
            "decimal": p.get("decimal"), "size": p.get("size"),
            "fee": p.get("fee"), "book_ts": p.get("book_ts"),
        }
        if removed:
            row["removed"] = True
        s = json.dumps(row)
        self.out_all.write(s + "\n")
        self.emitted += 1
        if (line.get("event") or "").startswith("nba:"):
            self.out_nba.write(s + "\n")
            self.emitted_nba += 1

    def flush_all(self, rec):
        """Resync: every held price is gone until the rebuild lands.
        Emit removals so state reconstruction never reads stale
        prices across a resync boundary."""
        rec_t, rec_utc = rec.get("recv_t"), rec.get("recv_utc")
        for line in list(self.state.lines.values()):
            for p in line.get("prices") or []:
                self.emit_price(rec_t, rec_utc, line, p, removed=True)

    def process(self, rec):
        msg = rec.get("msg") or {}
        seq = msg.get("seq")
        if seq is not None:
            if self.last_seq is not None and seq < self.last_seq:
                self.seq_resets += 1     # feed restart; state diffs
            self.last_seq = seq        # keep the tape correct anyway
        t = msg.get("type")
        if t == "resync":
            self.resyncs += 1
            self.flush_all(rec)
            self.state.apply(msg)
            return
        if t not in ("snapshot", "update"):
            self.state.apply(msg)
            return
        affected, seen = [], set()
        for line in msg.get("lines") or []:
            if line["id"] not in seen:
                seen.add(line["id"])
                affected.append(line["id"])
        for p in (msg.get("prices") or []) + (msg.get("removed_prices")
                                              or []):
            lid = p.get("line")
            if lid and lid not in seen:
                seen.add(lid)
                affected.append(lid)
        for lid in msg.get("removed") or []:
            if lid not in seen:
                seen.add(lid)
                affected.append(lid)
        old = {}
        for lid in affected:
            line = self.state.lines.get(lid)
            if line:
                for p in line.get("prices") or []:
                    old[(lid, p.get("book"), p.get("side"))] = (line, p)
        self.state.apply(msg)
        rec_t, rec_utc = rec.get("recv_t"), rec.get("recv_utc")
        new_keys = set()
        for lid in affected:
            line = self.state.lines.get(lid)
            if line is None:
                continue
            for p in line.get("prices") or []:
                k = (lid, p.get("book"), p.get("side"))
                new_keys.add(k)
                prev = old.get(k)
                if prev is None \
                        or price_identity(prev[1]) != price_identity(p):
                    self.emit_price(rec_t, rec_utc, line, p)
        for k, (line, p) in old.items():
            if k not in new_keys:
                self.emit_price(rec_t, rec_utc, line, p, removed=True)

    # ---------------------------------------------------------- loop
    def run(self):
        print(f"[witness] start pos={self.pos}", flush=True)
        self.write_state()
        while True:
            grew = False
            n = 0
            for pos, rec in bq.iter_records(self.pos):
                self.pos = pos
                grew = True
                n += 1
                self.process(rec)
                # tape records are few but huge (MB-scale snapshots,
                # ~2k prices per update): persist position by count
                # AND by clock so a mid-pass kill loses little and
                # the fleet proof stays fresh during catch-up.
                if n % 100 == 0 \
                        or time.time() - self.last_state_write >= 10:
                    self.write_state()
            if grew or time.time() - self.last_state_write >= 10:
                self.write_state()
            self.refresh_mapping()
            time.sleep(POLL_S)


def main():
    w = Witness()
    try:
        w.run()
    except KeyboardInterrupt:
        w.write_state()
        return 0


if __name__ == "__main__":
    sys.exit(main())
