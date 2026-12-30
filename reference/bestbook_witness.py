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
  book_ts    the exchange's own timestamp, ms — THE staleness field
             for exchanges. BestBook's `since` is documented
             approximate on exchanges and is deliberately NOT carried
             in book_ts (must never be used as exchange book_ts;
             joins use book_ts plus our receive time t/ts).
  quote_ts   book_ts if present, else BestBook's `since` (ms epoch),
             else null. For sportsbooks (where book_ts is null), this
             carries BestBook's `since` stamp — the only quote
             timestamp the source provides for them (documented
             approximate).
  quote_ts_src  "book_ts" when quote_ts came from book_ts, "since"
             when it came from `since`, else null
  ingest_ts  our UTC receive time in epoch seconds (same value as t)
  depth_unverified  true when size is null (e.g. sportsbooks), else false
  is_placeholder_cap  true when prob is not null and (prob >= 0.999
             or prob <= 0.001), marking pinned venue grid cap quotes
             rather than real offers, else false
  is_one_sided  true when, for this row's book, only one side is
             currently quoted on this line (sides on the line for
             this book unioned with this row's side), else false
  removed    true only on removal rows

Emission rule: a row is emitted when a book-side's price identity
(american, decimal, prob, fee) changes, when it is removed, or when
a resync flushes state (removal rows for everything held, then the
rebuilt snapshot re-emits as new). Size is carried on each row as of
emission but never triggers one by itself (unchanged) — exchange sizes
wobble constantly without the price moving, and this is a price-state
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

Also refreshes bestbook_mapping.json (via
bestbook_query.build_mapping, on a daemon thread so the harvest
never blocks consumption — see refresh_mapping) when it is missing
or older than ~3h and BESTBOOK_KEY is in the environment, so the
persisted mapping stays slate-fresh. State persists to bestbook_witness_state.json — the
fleet watchdog's freshness proof, rewritten at least every 10s.
Board line definitions persist alongside it to
bestbook_state_cache.json (OPS-140, at most every 15 min): the board
used to live only in memory, so a restart after a VM reboot resumed
from a saved stream position with an empty board and silently dropped
every price for a line it no longer held (Dec 8, 2026: 3.5h frozen
while the process looked healthy). The cache carries the
BoardState.save_cache() file shape from bestbook_query and is
reloaded at startup; any doubt about it falls back to the old
behaviour. Since OPS-188 the witness's own saves dump that shape
from a daemon thread (see maybe_save_board_cache): the synchronous
dump blocked the consume loop ~31 s per save.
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
# OPS-219 follow-up (Dec 20, 2026): the rebuild trigger was 20h,
# but INV-11 judges the mapping stale at 6h and a slate's events
# turn over far faster than either: the 18:42Z build was still
# "fresh" by this constant at 02:15Z while the guard paged on its
# age and the desk's no-witness share climbed. 3h leaves headroom
# for a slow, 429-paced build to land before the 6h trip.
MAPPING_MAX_AGE_S = 3 * 3600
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


def _dump_board_cache(payload, result):
    """OPS-188: worker for the board-cache save, run on a daemon
    thread by Witness.maybe_save_board_cache. Writes exactly the
    BoardState.save_cache() file shape (tmp + os.replace on
    bq.CACHE_PATH); the outcome lands in `result` ({"done_ts",
    "error"}) for the main thread to reap — the worker itself
    prints nothing and raises nothing."""
    try:
        tmp = bq.CACHE_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(payload, f)
        os.replace(tmp, bq.CACHE_PATH)
        result["done_ts"] = time.time()
    except Exception as e:  # noqa: BLE001 - reaped by the caller
        result["error"] = e


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


class _BatchWriter:
    """Per-record output accumulator (Dec 22, 2026 speed repair):
    emit_price writes one string per row (~2k rows per record);
    routing those through this sink and joining cuts the per-row
    TextIOWrapper.write calls to one write per chunk. It flushes
    through to the real file every _LIMIT rows so a board-wide
    resync flush (~950k removal rows) never holds a whole slate
    of output in memory. The bytes written are exactly the rows,
    in the same order — only the write granularity differs, the
    same bargain the 1 MB output buffers already made."""

    __slots__ = ("real", "parts")

    _LIMIT = 20000

    def __init__(self, real):
        self.real = real
        self.parts = []

    def write(self, s):
        self.parts.append(s)
        if len(self.parts) >= self._LIMIT:
            self.flush()

    def flush(self):
        if self.parts:
            self.real.write("".join(self.parts))
            self.parts.clear()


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
        # OPS-188: in-flight board-cache save (daemon thread +
        # its result box), reaped by maybe_save_board_cache.
        self._board_save_thread = None
        self._board_save_result = None
        # In-flight mapping build (daemon thread + result box),
        # reaped by refresh_mapping.
        self._mapping_thread = None
        self._mapping_result = None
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
    def _run_mapping_build(self, result):
        """Worker for the mapping build, run on a daemon thread by
        refresh_mapping (OPS-188 pattern: the outcome lands in
        `result` for the main thread to reap; the worker itself
        prints nothing and raises nothing)."""
        try:
            bq.build_mapping()
            result["done_ts"] = time.time()
        except Exception as e:  # noqa: BLE001 - reaped by the caller
            result["error"] = e

    def _reload_mapping(self):
        self.by_bb = bq.load_mapping().get("by_bb_event") or {}
        self._tk_cache.clear()
        self._parse_cache.clear()

    def refresh_mapping(self, force=False):
        """Reload the BestBook<->Kalshi mapping, rebuilding it when
        missing or older than MAPPING_MAX_AGE_S.

        The build now runs on a daemon thread. build_mapping's
        Kalshi catalog harvest issues hundreds of paced calls, and
        under the 429 pressure seen since Dec 16, 2026 a single
        build blocks for minutes to hours. It used to run
        synchronously here — at startup (force=True in __init__)
        and in the consume loop — so after every VM reboot (~2h
        cadence) the witness spent its whole life inside the build:
        no records consumed, no state file written (the fleet proof
        went stale and the watchdog's restart attempts bounced off
        the supervisor's flock: "failed to recover after restart"),
        and the desk's witness panel read hours-old prices (the
        Dec 20, 2026 INV-06 no-witness blowout). Now the witness
        loads the persisted mapping immediately and consumes; a
        build is launched in the background when one is due and its
        result is reaped and reloaded on a later pass. A startup
        whose on-disk mapping is still fresh no longer builds at
        all."""
        # Reap a finished build first (also when not due: the
        # reload must happen on the main thread, where by_bb is
        # read).
        t = getattr(self, "_mapping_thread", None)
        if t is not None and not t.is_alive():
            res = getattr(self, "_mapping_result", None) or {}
            self._mapping_thread = None
            self._mapping_result = None
            if res.get("error") is not None:
                print(f"[witness] mapping build failed: "
                      f"{res['error']}", flush=True)
            elif res.get("done_ts") is not None:
                try:
                    self._reload_mapping()
                except Exception as e:  # noqa: BLE001 - keep old
                    print(f"[witness] mapping reload failed: {e}",
                          flush=True)
        now = time.time()
        if not force and now - self.last_mapping_check < 3600:
            return
        self.last_mapping_check = now
        age = None
        if os.path.exists(bq.MAPPING_PATH):
            age = now - os.path.getmtime(bq.MAPPING_PATH)
        if (age is None or age > MAPPING_MAX_AGE_S) \
                and os.environ.get("BESTBOOK_KEY") \
                and getattr(self, "_mapping_thread", None) is None:
            result: dict = {}
            t = threading.Thread(target=self._run_mapping_build,
                                 args=(result,), daemon=True)
            self._mapping_result = result
            self._mapping_thread = t
            t.start()
        # Pick up the persisted mapping (at startup, and hourly in
        # the loop: rebuilds landed by the mapping guard or a manual
        # bbq build-mapping are picked up the same way). A torn read
        # keeps the previous table instead of crashing the loop.
        try:
            self._reload_mapping()
        except Exception as e:  # noqa: BLE001 - never fatal
            print(f"[witness] mapping reload failed: {e}", flush=True)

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
        # Reap/launch the board cache save BEFORE the state file,
        # so the stamp below reports the last completed save. The
        # cache pos still never runs ahead of the flushed tape: the
        # flush above already happened, and the save reuses the
        # same self.pos.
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
        the board holds lines. The dump is atomic (tmp + os.replace
        on the cache path); a failure is logged and never breaks the
        witness loop — the next save retries, and the worst case is
        the old behaviour (empty board on restart, replay from the
        saved position). The cache pos never runs ahead of the
        flushed tape: write_state flushes the tapes before calling
        this, and the save reuses the same self.pos.

        OPS-188 (Dec 10, 2026): the dump itself now runs on a
        daemon thread. Measured live, serializing the ~131k-line
        board (~204 MB of JSON) synchronously blocked this consume
        loop for ~31 s at every 15-minute save — a hard lag spike
        and a stale fleet-proof state file each time, on a process
        that already consumes slower than the stream arrives. The
        main thread snapshots the payload (a shallow copy of the
        lines dict: line dicts are never key-mutated after creation
        and their prices lists are swapped wholesale by apply, so
        the dump reads a state every line genuinely held; anything
        it misses is replayed from the payload's own pos on load,
        and any doubt at load time already falls back to the old
        behaviour). The file shape is BoardState.save_cache()'s,
        unchanged. A save still in flight at the next mark is left
        to finish; the mark after it retries."""
        # Reap the previous save, if any (also when not due: the
        # stamp and the retry clock advance only on completion,
        # exactly as when the dump was synchronous).
        t = getattr(self, "_board_save_thread", None)
        if t is not None:
            if t.is_alive():
                return
            res = getattr(self, "_board_save_result", None) or {}
            self._board_save_thread = None
            self._board_save_result = None
            if res.get("error") is not None:
                print(f"[witness] board cache save failed: "
                      f"{res['error']}", flush=True)
                self.last_board_save = 0.0  # retry at the next write
            elif res.get("done_ts") is not None:
                self.last_board_save = res["done_ts"]
                self.board_cache_saved_utc = iso(self.last_board_save)
        if not self.state.lines:
            return
        if time.time() - self.last_board_save < BOARD_CACHE_SAVE_S:
            return
        self.state.pos = self.pos
        payload = {"pos": self.state.pos, "live": self.state.live,
                   "seq": self.state.seq, "built_utc": iso(time.time()),
                   "lines": dict(self.state.lines)}
        result: dict = {}
        t = threading.Thread(target=_dump_board_cache,
                             args=(payload, result), daemon=True)
        self._board_save_result = result
        self._board_save_thread = t
        t.start()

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
        # OPS-64 (L5): the first 21 keys stay field-for-field identical
        # and in the old order; OPS-217 appends six capture-integrity
        # keys after book_ts and before any removed key.
        lget = line.get
        pget = p.get
        pl = lget("player")
        book = pget("book")
        side = pget("side")
        prob = pget("prob")
        size = pget("size")
        book_ts = pget("book_ts")
        if book_ts is not None:
            quote_ts = book_ts
            quote_ts_src = "book_ts"
        else:
            since = pget("since")
            if since is not None:
                quote_ts = since
                quote_ts_src = "since"
            else:
                quote_ts = None
                quote_ts_src = None
        sides = {side}
        # Dec 22, 2026 speed repair: the same-book side scan below
        # walks the line's whole prices list with two dict gets per
        # price, on every emit (~2k emits per record). When the
        # passed line IS the board's current line object, the
        # BoardState price index holds exactly the list's
        # (book, side) keys, so the scan reads those instead. When
        # it is not (a removal row stamped from a replaced line
        # object), the original list scan runs verbatim — the two
        # paths compute the same set.
        idx = None
        st = getattr(self, "state", None)
        lid_self = lget("id")
        if st is not None and lid_self is not None \
                and st.lines.get(lid_self) is line:
            idx = st.price_index(lid_self)
        if idx is not None:
            for b, s in idx:
                if b == book and s is not None:
                    sides.add(s)
                    if len(sides) == 2:
                        break
        else:
            prices = lget("prices")
            if prices:
                for q in prices:
                    if q.get("book") == book:
                        qs = q.get("side")
                        if qs is not None:
                            sides.add(qs)
                            # is_one_sided only distinguishes 1 vs
                            # more; stop once a second side is seen.
                            if len(sides) == 2:
                                break
        row = {
            "t": rec_t, "ts": rec_utc, "source": "bestbook",
            "game": game,
            "ev": e.get("kalshi_event"),
            "tk": self.resolve_tk(line, side),
            "bb_event": ev_id, "bb_line": lget("id"),
            "book": book, "market": lget("type"),
            "period": lget("period"), "team": lget("team"),
            "player": pl.get("id") if pl else None,
            "line": lget("line"), "side": side,
            "prob": prob, "american": pget("american"),
            "decimal": pget("decimal"), "size": size,
            "fee": pget("fee"), "book_ts": book_ts,
            "quote_ts": quote_ts,
            "quote_ts_src": quote_ts_src,
            "ingest_ts": rec_t,
            "depth_unverified": size is None,
            "is_placeholder_cap": (
                prob is not None and (prob >= 0.999 or prob <= 0.001)
            ),
            "is_one_sided": len(sides) == 1,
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
        # Batch this record's rows through _BatchWriter sinks and
        # flush them to the real outputs before returning, so
        # write_state's flush-before-pos in the run loop still
        # persists a position whose rows are already in the files.
        # If the record dies mid-process, chunks already flushed
        # through stay written and the unflushed remainder is
        # dropped — the same partial-record exposure the old
        # per-row writes had.
        real_all, real_nba = self.out_all, self.out_nba
        batch_all = _BatchWriter(real_all)
        batch_nba = _BatchWriter(real_nba)
        self.out_all, self.out_nba = batch_all, batch_nba
        try:
            self._process(rec)
        finally:
            self.out_all, self.out_nba = real_all, real_nba
        batch_all.flush()
        batch_nba.flush()

    def _process(self, rec):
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
        # The same two passes also build, per line, the keys this
        # record's prices apply (in last-application order) and the
        # keys its removed_prices name; both are filtered to
        # candidate (non-full) lines once `full` is known below.
        applied_all = {}
        for p in msg.get("prices") or []:
            lid = p.get("line")
            if lid:
                if lid not in seen:
                    seen_add(lid)
                    affected_append(lid)
                d = applied_all.get(lid)
                if d is None:
                    d = applied_all[lid] = {}
                k = (p.get("book"), p.get("side"))
                if k in d:
                    del d[k]
                d[k] = None
        rp_all = {}
        for p in msg.get("removed_prices") or []:
            lid = p.get("line")
            if lid:
                if lid not in seen:
                    seen_add(lid)
                    affected_append(lid)
                rp_all.setdefault(lid, set()).add(
                    (p.get("book"), p.get("side")))
        for lid in msg.get("removed") or []:
            if lid not in seen:
                seen_add(lid)
                affected_append(lid)
        # OPS-219 follow-up (Dec 20, 2026): the diff used to
        # snapshot and re-compare EVERY held price of every
        # affected line (~45k prices per record) although a record
        # can only change the prices it names. apply() mutates a
        # line's held prices only through this record's own prices
        # / removed_prices entries — except lines the record
        # replaces wholesale (msg "lines") or drops (msg
        # "removed"), whose whole price list is in play. So the
        # comparison set is: every price of a full line, plus the
        # named (book, side) keys of a price-touched line. A
        # non-candidate held price is untouched by apply, so it
        # cannot emit and cannot be a removal; restricting old /
        # new_keys to the candidates leaves the emitted rows
        # byte-identical (verified by replay diff) and cuts the
        # per-record diff ~6x — at 624 ms/record the witness was
        # consuming at about the stream's own arrival rate and
        # fell ~48 min behind on the Dec 20 evening slate.
        full = set()
        for line in msg.get("lines") or []:
            full.add(line["id"])
        for lid in msg.get("removed") or []:
            full.add(lid)
        cand = {}
        applied = {}
        rp_keys = {}
        for lid, d in applied_all.items():
            if lid not in full:
                applied[lid] = d
                cand[lid] = set(d)
        for lid, s in rp_all.items():
            if lid not in full:
                rp_keys[lid] = s
                if lid in cand:
                    cand[lid] |= s
                else:
                    cand[lid] = set(s)
        # Dec 22, 2026 speed repair: per candidate line, the keys
        # this record's prices apply, in last-application order
        # (the `applied` map above), and the keys its
        # removed_prices name (`rp_keys`). apply() processes
        # prices in msg order (each application moves its key to
        # the end of the line's list) and removed_prices after
        # prices, so post-apply a candidate line's changed keys
        # sit at the end of its list in exactly last-application
        # order, and a key named by both is gone. The new-side
        # scan below can therefore visit only the applied keys —
        # in this order — instead of every held price of every
        # affected line (~36k price visits per record at the
        # 212k-line board), with emits in the same order the list
        # scan produced.
        lines_get = self.state.lines.get
        # BoardState's price index mirrors each line's prices list
        # (same keys, same order); the scans below read it instead
        # of re-walking the lists. A line whose list holds
        # duplicate (book, side) keys has no index (None) and takes
        # the original list scans verbatim.
        pidx = self.state.price_index
        old = {}
        for lid in affected:
            line = lines_get(lid)
            if line:
                if lid in full:
                    idx = pidx(lid)
                    if idx is None:
                        for p in line.get("prices") or []:
                            pget = p.get
                            old[(lid, pget("book"),
                                 pget("side"))] = (line, p)
                    else:
                        for k, p in idx.items():
                            old[(lid,) + k] = (line, p)
                else:
                    keys = cand.get(lid)
                    if keys:
                        idx = pidx(lid)
                        if idx is None:
                            for p in line.get("prices") or []:
                                pget = p.get
                                if (pget("book"), pget("side")) in keys:
                                    old[(lid, pget("book"),
                                         pget("side"))] = (line, p)
                        else:
                            for k, p in idx.items():
                                if k in keys:
                                    old[(lid,) + k] = (line, p)
        self.state.apply(msg)
        rec_t, rec_utc = rec.get("recv_t"), rec.get("recv_utc")
        new_keys = set()
        new_add = new_keys.add
        emit = self.emit_price
        for lid in affected:
            line = lines_get(lid)
            if line is None:
                continue
            if lid in full:
                idx = pidx(lid)
                if idx is None:
                    for p in line.get("prices") or []:
                        pget = p.get
                        k = (lid, pget("book"), pget("side"))
                        new_add(k)
                        prev = old.get(k)
                        if prev is None:
                            emit(rec_t, rec_utc, line, p)
                        else:
                            pp = prev[1]
                            ppget = pp.get
                            if (ppget("american"), ppget("decimal"),
                                    ppget("prob"), ppget("fee")) != \
                                    (pget("american"), pget("decimal"),
                                     pget("prob"), pget("fee")):
                                emit(rec_t, rec_utc, line, p)
                    continue
                for k, p in idx.items():
                    kk = (lid,) + k
                    new_add(kk)
                    prev = old.get(kk)
                    if prev is None:
                        emit(rec_t, rec_utc, line, p)
                    else:
                        # price_identity(prev) != price_identity(p),
                        # inlined: same tuples, same comparison.
                        pp = prev[1]
                        ppget = pp.get
                        pget = p.get
                        if (ppget("american"), ppget("decimal"),
                                ppget("prob"), ppget("fee")) != \
                                (pget("american"), pget("decimal"),
                                 pget("prob"), pget("fee")):
                            emit(rec_t, rec_utc, line, p)
                continue
            keys = cand.get(lid)
            if not keys:
                continue
            idx = pidx(lid)
            if idx is None:
                for p in line.get("prices") or []:
                    pget = p.get
                    if (pget("book"), pget("side")) not in keys:
                        continue
                    k = (lid, pget("book"), pget("side"))
                    new_add(k)
                    prev = old.get(k)
                    if prev is None:
                        emit(rec_t, rec_utc, line, p)
                    else:
                        pp = prev[1]
                        ppget = pp.get
                        if (ppget("american"), ppget("decimal"),
                                ppget("prob"), ppget("fee")) != \
                                (pget("american"), pget("decimal"),
                                 pget("prob"), pget("fee")):
                            emit(rec_t, rec_utc, line, p)
                continue
            # Presence bookkeeping for the removal loop: every
            # candidate key still held post-apply joins new_keys
            # (unchanged keys emit nothing; they only suppress a
            # removal row, exactly as the list scan's new_add did).
            for k in keys:
                if k in idx:
                    new_add((lid,) + k)
            # Emits: only keys this record's prices applied can
            # have changed, visited in last-application order —
            # their post-apply list order (see the note above).
            # Keys also named by removed_prices are gone post-apply
            # (removal rows come from the old loop below).
            app = applied.get(lid)
            if app:
                rpk = rp_keys.get(lid)
                for k in app:
                    if rpk and k in rpk:
                        continue
                    p = idx.get(k)
                    if p is None:
                        continue
                    prev = old.get((lid,) + k)
                    if prev is None:
                        emit(rec_t, rec_utc, line, p)
                    else:
                        pp = prev[1]
                        ppget = pp.get
                        pget = p.get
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
