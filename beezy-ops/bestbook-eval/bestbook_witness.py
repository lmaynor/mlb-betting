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
  game       the desk-dialect game code (ESPN form, e.g. WSHMIA):
             the mapping entry's desk_code when the mapping resolves
             the event, else the code parsed from the bb_event id
             itself (OPS-61 part 2), else null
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
Board line definitions persist alongside it to
bestbook_state_cache.json (OPS-140, at most every 15 min): the board
used to live only in memory, so a restart after a VM reboot resumed
from a saved stream position with an empty board and silently dropped
every price for a line it no longer held (Dec 8, 2026: 3.5h frozen
while the process looked healthy). The cache is written by
BoardState.save_cache() in bestbook_query and reloaded at startup;
any doubt about it falls back to the old behaviour.
"""
import gzip
import json
import os
import re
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
# OPS-140: persist the board at most this often, and never trust a
# board cache older than this. A save interval bounds the replay a
# restart re-runs to re-acquire prices (Dec 8's manual fix replayed
# one whole segment, ~18 min; a 15-min cache bounds it to ~15 min).
BOARD_CACHE_SAVE_S = 900
BOARD_CACHE_MAX_AGE_S = 3600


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


_dumps = json.dumps


_BB_EVENT_RE = re.compile(
    r"^([a-z]+):(\d{4}-\d{2}-\d{2})-([A-Za-z0-9]+)-([A-Za-z0-9]+)$")


def parse_game_code(bb_event):
    """Desk game code parsed straight from a BestBook event id
    (league:YYYY-MM-DD-AWAY-HOME -> desk(norm(AWAY)) +
    desk(norm(HOME))), with team codes normalized through
    bestbook_query's ALIASES then DESK_ALIASES — the exact convention
    the props desk's read-time resolver (OPS-61 part 1) uses, so a
    writer stamp and a reader resolution agree by construction.
    Returns None when the id does not have exactly that shape."""
    if not bb_event:
        return None
    m = _BB_EVENT_RE.match(bb_event.strip())
    if not m:
        return None
    league = m.group(1)
    return (bq._desk(league, bq._norm(league, m.group(3)))
            + bq._desk(league, bq._norm(league, m.group(4))))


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
        self.last_board_save = self.started
        self.board_cache_saved_utc = None
        self.last_mapping_check = 0.0
        self.by_bb = {}
        self._tk_cache = {}
        self._parse_cache = {}
        self._tmpl_cache = {}
        self.stamp_parse_misses = 0
        self.load_persisted()
        self.load_board_cache()
        self.refresh_mapping(force=True)
        # Large buffered writes, flushed in write_state before the
        # position is persisted (flush-before-pos keeps the tapes and
        # the saved position consistent across a crash, exactly as
        # the old line-buffered writes did). Contents are unchanged;
        # only the write granularity differs.
        self.out_all = open(OUT_ALL, "a", buffering=1024 * 1024)
        self.out_nba = open(OUT_NBA, "a", buffering=1024 * 1024)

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
        self._tk_cache.clear()
        self._parse_cache.clear()

    def entry(self, bb_event):
        return self.by_bb.get(bb_event) or {}

    def stamp_game(self, e, bb_event):
        """The row's game stamp. The mapping's stamp (desk_code, else
        the canonical our_code) always wins and is never overridden;
        the bb_event parse (parse_game_code) only fills a stamp the
        mapping leaves empty, so rows for mapped events stay
        byte-identical and rows for unmapped events now carry the
        same code the desk's read-time resolver derives for them.
        Parse results are cached per event (cleared with the mapping
        reload); a distinct unparseable event is counted once in
        stamp_parse_misses instead of crashing or spamming."""
        g = e.get("desk_code") or e.get("our_code")
        if g:
            return g
        if bb_event in self._parse_cache:
            return self._parse_cache[bb_event]
        g = parse_game_code(bb_event)
        if g is None and bb_event:
            self.stamp_parse_misses += 1
        self._parse_cache[bb_event] = g
        return g

    def resolve_tk(self, line, side):
        """Cached wrapper: resolution depends only on the line's
        identity (event/type/strike via its id) and side, plus the
        mapping table; the table is reloaded at most hourly and
        clears this cache (see refresh_mapping)."""
        lid = line.get("id")
        if lid is None:
            return self._resolve_tk(line, side)
        key = (lid, side)
        try:
            return self._tk_cache[key]
        except KeyError:
            tk = self._resolve_tk(line, side)
            self._tk_cache[key] = tk
            return tk

    def _resolve_tk(self, line, side):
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

    def load_board_cache(self):
        """OPS-140: restore the board from the last persisted cache.

        The board (line definitions) used to live only in memory, so
        a restart after a VM reboot resumed from a saved stream
        position with an empty board and silently dropped every price
        for a line it no longer held (Dec 8, 2026: board 12,143 lines
        vs a full 72,363; BOSATL rebounds frozen for ~3.5h while the
        process and its state file looked healthy). The cache is the
        BoardState.save_cache() file in bestbook_query, written by
        maybe_save_board_cache() below at most every
        BOARD_CACHE_SAVE_S. Loading it restores the definitions and
        rewinds the position to the cache's own position, so the
        witness replays at most one save interval of stream — the same
        replay the Dec 8 manual fix ran, at small scale, with rows
        re-emitted byte-identical to the first pass (same record
        timestamps, same values; tape readers take latest-per-key).

        Any doubt about the cache (missing, unparseable, stale, or
        its segment rotated away) falls back to the old behaviour:
        empty board, resume from the saved witness position. A stale
        or partial board is never trusted over a clean replay.
        """
        path = bq.CACHE_PATH
        try:
            age = time.time() - os.path.getmtime(path)
        except OSError:
            return
        if age > BOARD_CACHE_MAX_AGE_S:
            print(f"[witness] board cache ignored: {age:.0f}s old",
                  flush=True)
            return
        try:
            with open(path) as f:
                c = json.load(f)
            lines = c.get("lines") or {}
            pos = c.get("pos") or {}
            if not isinstance(lines, dict) or not isinstance(pos, dict) \
                    or "key" not in pos:
                raise ValueError("cache missing lines/pos")
            if pos["key"] != "LIVE":
                keys = [k for k, _, _ in bq.tape_files()]
                if pos["key"] not in keys:
                    raise ValueError(
                        f"cache segment {pos['key']} rotated away")
        except Exception as e:  # noqa: BLE001 - fall back to empty board
            print(f"[witness] board cache ignored: {e}", flush=True)
            return
        self.state.lines = lines
        self.pos = pos
        print(f"[witness] board cache loaded: {len(lines)} lines, "
              f"pos={pos}", flush=True)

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
            setattr(self, attr, open(path, "a", buffering=1024 * 1024))
            print(f"[witness] rolled {path} -> {rolled}", flush=True)

    def write_state(self):
        # Flush the tapes BEFORE persisting the position that says
        # their records were consumed (and before maybe_roll sizes
        # the files): the saved pos must never run ahead of the rows
        # on disk.
        self.out_all.flush()
        self.out_nba.flush()
        self.maybe_roll()
        # Save the board cache BEFORE the state file, so the stamp
        # below reports this save, not the previous one. The cache pos
        # still never runs ahead of the flushed tape: the flush above
        # already happened, and the save reuses the same self.pos.
        self.maybe_save_board_cache()
        tmp = STATE_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"ts": iso(time.time()), "pos": self.pos,
                       "emitted": self.emitted,
                       "emitted_nba": self.emitted_nba,
                       "seq_resets": self.seq_resets,
                       "resyncs": self.resyncs,
                       "stamp_parse_misses": self.stamp_parse_misses,
                       "lines_in_state": len(self.state.lines),
                       "live": self.state.live,
                       "board_cache_saved_utc": self.board_cache_saved_utc,
                       "started_utc": iso(self.started)}, f, indent=1)
        os.replace(tmp, STATE_PATH)
        self.last_state_write = time.time()

    def maybe_save_board_cache(self):
        """OPS-140: persist the board (line definitions) alongside
        the position, at most every BOARD_CACHE_SAVE_S and only once
        the board holds lines. The dump is synchronous and atomic
        (tmp + os.replace inside BoardState.save_cache); a failure is
        logged and never breaks the witness loop — the next save
        retries, and the worst case is the old behaviour (empty board
        on restart, replay from the saved position). The cache pos
        never runs ahead of the flushed tape: write_state flushes the
        tapes before calling this, and the save reuses the same
        self.pos."""
        if not self.state.lines:
            return
        if time.time() - self.last_board_save < BOARD_CACHE_SAVE_S:
            return
        try:
            self.state.pos = self.pos
            self.state.save_cache()
            self.last_board_save = time.time()
            self.board_cache_saved_utc = iso(self.last_board_save)
        except Exception as e:  # noqa: BLE001 - never fatal
            print(f"[witness] board cache save failed: {e}", flush=True)

    # ---------------------------------------------------------- emit
    def emit_price(self, rec_t, rec_utc, line, p, removed=False):
        ev_id = line.get("event")
        e = self.entry(ev_id)
        # Stamped in the DESK's dialect (ESPN codes, e.g. WSHMIA),
        # not the Kalshi-canonical our_code: the desk asks the
        # panel in the codes its probability rows carry, and the
        # join is a plain equality (Dec 3, 2026 repair). When the
        # mapping has no stamp for the event, stamp_game falls
        # back to the code parsed from the event id (OPS-61
        # part 2); ev/tk still come only from the mapping.
        game = self.stamp_game(e, ev_id)
        # OPS-64 (L5): the row dict is the old one, field for field
        # and in the old order (json.dumps output byte-identical);
        # the only change is bound .get methods and the player id
        # resolved once instead of twice.
        lget = line.get
        pget = p.get
        pl = lget("player")
        row = {
            "t": rec_t, "ts": rec_utc, "source": "bestbook",
            "game": game,
            "ev": e.get("kalshi_event"),
            "tk": self.resolve_tk(line, pget("side")),
            "bb_event": ev_id, "bb_line": lget("id"),
            "book": pget("book"), "market": lget("type"),
            "period": lget("period"), "team": lget("team"),
            "player": pl.get("id") if pl else None,
            "line": lget("line"), "side": pget("side"),
            "prob": pget("prob"), "american": pget("american"),
            "decimal": pget("decimal"), "size": pget("size"),
            "fee": pget("fee"), "book_ts": pget("book_ts"),
        }
        if removed:
            row["removed"] = True
        s = _dumps(row) + "\n"
        self.out_all.write(s)
        self.emitted += 1
        if (ev_id or "").startswith("nba:"):
            self.out_nba.write(s)
            self.emitted_nba += 1

    def flush_all(self, rec):
        """Resync: every held price is gone until the rebuild lands.
        Emit removals so state reconstruction never reads stale
        prices across a resync boundary."""
        rec_t, rec_utc = rec.get("recv_t"), rec.get("recv_utc")
        for line in list(self.state.lines.values()):
            for p in line.get("prices") or []:
                self.emit_price(rec_t, rec_utc, line, p, removed=True)
        # The resync that follows drops every held line; the emit
        # templates keyed to those line objects go with them.
        tc = self.__dict__.get("_tmpl_cache")
        if tc is not None:
            tc.clear()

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
        seen_add = seen.add
        affected_append = affected.append
        for line in msg.get("lines") or []:
            lid = line["id"]
            if lid not in seen:
                seen_add(lid)
                affected_append(lid)
        for prices in (msg.get("prices"), msg.get("removed_prices")):
            for p in prices or []:
                lid = p.get("line")
                if lid and lid not in seen:
                    seen_add(lid)
                    affected_append(lid)
        for lid in msg.get("removed") or []:
            if lid not in seen:
                seen_add(lid)
                affected_append(lid)
        lines_get = self.state.lines.get
        old = {}
        for lid in affected:
            line = lines_get(lid)
            if line:
                for p in line.get("prices") or []:
                    pget = p.get
                    old[(lid, pget("book"), pget("side"))] = (line, p)
        self.state.apply(msg)
        rec_t, rec_utc = rec.get("recv_t"), rec.get("recv_utc")
        new_keys = set()
        new_add = new_keys.add
        emit = self.emit_price
        for lid in affected:
            line = lines_get(lid)
            if line is None:
                continue
            for p in line.get("prices") or []:
                pget = p.get
                k = (lid, pget("book"), pget("side"))
                new_add(k)
                prev = old.get(k)
                if prev is None:
                    emit(rec_t, rec_utc, line, p)
                else:
                    # price_identity(prev) != price_identity(p),
                    # inlined: same tuples, same comparison.
                    pp = prev[1]
                    ppget = pp.get
                    if (ppget("american"), ppget("decimal"),
                            ppget("prob"), ppget("fee")) != \
                            (pget("american"), pget("decimal"),
                             pget("prob"), pget("fee")):
                        emit(rec_t, rec_utc, line, p)
        for k, (line, p) in old.items():
            if k not in new_keys:
                emit(rec_t, rec_utc, line, p, removed=True)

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
