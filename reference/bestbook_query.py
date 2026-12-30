#!/usr/bin/env python3
"""BestBook price query layer (OPS-21, integration lane, Nov 29 2026).

SOURCE HIERARCHY (owner-directed Nov 29, 2026):
  PRIMARY   BestBook API (this module) — the standing witness/execution
            price source for the beezy stack.
  SECONDARY ParlayAPI capture tapes — a FILLER source only, used where
            BestBook coverage is thin or during BestBook live:false
            episodes. Its tapes live at
            live-sniper-signals/parlay_odds.jsonl (NFL) and
            live-odds-measurement/parlay_points.jsonl. This module does
            not read them; consumers fall back to them explicitly.
BestBook prices are WITNESS / BENCHMARK / STALENESS / BEST-PRICE-ROUTING
data only. They are never a model input (modeling doctrine).

What this module answers, from the banked stream tape
(bestbook_stream.jsonl, maintained by bestbook_recorder.py) and the
REST API:
  (a) current price for a line across all books
  (b) best available price per side, with book, size and fee on
      exchange prices (fee-adjusted decimal shown alongside raw)
  (c) our-identifier mapping: our game codes (LVCLE, MINSAC) and
      Kalshi tickers <-> BestBook event / line ids
      (bestbook_mapping.json, built by `build-mapping`, refreshed
      daily by the witness daemon or on demand)

The API key is read from the BESTBOOK_KEY environment variable only
(REST calls). Tape queries need no key. The `bbq` wrapper pulls the
key from Secret Manager into the environment at launch; the key is
never written to disk or logged.

CLI:
  bbq state-info                 tape/state freshness + line counts
  bbq events [--league nba]      events on the board (REST)
  bbq game LVCLE                 all lines + prices for one of our games
  bbq game nba:2026-11-29-LV-CLE same, by BestBook event id
  bbq price <line_id>            every book's current price for a line
  bbq best <line_id>             best price per side (fee-aware)
  bbq lines <event_id>           a game's lines (REST, live)
  bbq build-mapping              rebuild bestbook_mapping.json
"""
import glob
import gzip
import json
import os
import random
import re
import sys
import time
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
STREAM_PATH = os.path.join(BASE, "bestbook_stream.jsonl")
CACHE_PATH = os.path.join(BASE, "bestbook_state_cache.json")
MAPPING_PATH = os.path.join(BASE, "bestbook_mapping.json")
API = "https://api.bestbook.app"
SNIPER = os.path.expanduser("~/workspace/beezy/live-sniper-signals")
MEASURE = os.path.expanduser("~/workspace/beezy/live-odds-measurement")
KALSHI_META_FILES = [
    os.path.join(MEASURE, "kalshi_market_meta.jsonl"),
    os.path.join(SNIPER, "nba", "nba_kalshi_market_meta.jsonl"),
    os.path.join(SNIPER, "kalshi_market_meta.jsonl"),
]
GAME_LINE_TYPES = ("moneyline", "spread", "total", "team_total")

# Team-abbreviation alias groups: canonical (Kalshi/ours) -> variants
# seen at BestBook or in our own desk codes. Matching normalizes both
# sides through this table; anything unlisted must match literally.
ALIASES = {
    "nfl": {"WAS": ["WSH"], "LV": ["OAK"], "LAR": ["LA"], "JAX": ["JAC"]},
    "nba": {"GSW": ["GS"], "NYK": ["NY"], "NOP": ["NO"], "SAS": ["SA"],
            "UTA": ["UTAH"], "WAS": ["WSH"]},
    # LA/NJ/SJ variants proven against the Kalshi catalog and the
    # Dec 3, 2026 BestBook board: BestBook writes LAK/NJD/SJS where
    # Kalshi writes LA/NJ/SJ, and the four NHL games those teams
    # played that day matched nothing until these landed.
    "nhl": {"UTA": ["ARI"], "LA": ["LAK"], "NJ": ["NJD"],
            "SJ": ["SJS"]},
}


def iso(ts=None):
    return datetime.fromtimestamp(
        ts if ts is not None else time.time(), timezone.utc).isoformat()


try:
    import orjson as _orjson
except Exception:  # noqa: BLE001 - stdlib fallback is the contract
    _orjson = None


def _loads(raw):
    """Parse one banked stream record. orjson (compiled) when
    available — several times faster than stdlib on these MB-scale
    records — with stdlib keeping the final say: any record the
    compiled parser rejects (non-standard tokens such as NaN /
    Infinity, oversized ints, non-UTF-8 bytes) is retried through
    json.loads, so the set of records read never changes."""
    if _orjson is not None:
        try:
            return _orjson.loads(raw)
        except Exception:  # noqa: BLE001 - fall through to stdlib
            pass
    return json.loads(raw)


# ---------------------------------------------------------------- tape
def _seg_index(key):
    """Integer segment index parsed from a segment key
    (bestbook_stream_segNNN.jsonl), or None when the key carries no
    segment number."""
    m = re.search(r"seg(\d+)", key)
    return int(m.group(1)) if m else None


def tape_files():
    """Ordered [(key, path, is_gz)] for the recorder's bank: rolled
    segments ascending (a segment may still be plain .jsonl while its
    gzip is pending, or .jsonl.gz after), then the live file under
    key "LIVE". Segment keys are the segment basenames sans .gz.

    Segments sort by INTEGER index, never lexicographically (OPS-62
    INV-01, Dec 6, 2026; dossier item I4): string order puts seg1000
    before seg999's successors and silently corrupts any
    order-sensitive replay past the seg1000 boundary. A misordered or
    unparseable segment set raises instead of returning a quietly
    wrong order."""
    segs = {}
    for p in glob.glob(os.path.join(BASE, "bestbook_stream_seg*.jsonl*")):
        name = os.path.basename(p)
        is_gz = name.endswith(".gz")
        key = name[:-3] if is_gz else name
        if key not in segs or not is_gz:   # prefer the plain form
            segs[key] = (p, is_gz)
    idx = {k: _seg_index(k) for k in segs}
    if any(v is None for v in idx.values()):
        raise ValueError(
            f"tape_files: segment key(s) without a parseable index: "
            f"{sorted(k for k, v in idx.items() if v is None)}")
    ordered = sorted(segs, key=lambda k: idx[k])
    nums = [idx[k] for k in ordered]
    if any(b <= a for a, b in zip(nums, nums[1:])):
        raise ValueError(
            f"tape_files: segment indices not strictly ascending: {nums}")
    out = [(k, segs[k][0], segs[k][1]) for k in ordered]
    if os.path.exists(STREAM_PATH):
        out.append(("LIVE", STREAM_PATH, False))
    return out


def _next_seg_key(files):
    """The segment key the CURRENT live file will carry once it
    rolls: the recorder assigns the next index after the highest
    segment on disk (its persisted high-water mark never reuses an
    index), and the key is the segment basename sans .gz. Returns
    None when the existing keys carry no parseable index to extend
    (callers then fall back to the legacy resume heuristic)."""
    idx = [v for v in (_seg_index(k) for k, _, _ in files
                       if k != "LIVE") if v is not None]
    if not idx:
        return None
    return f"bestbook_stream_seg{max(idx) + 1}.jsonl"


def iter_records(pos=None):
    """Yield (new_pos, record) for every tape record after `pos`.

    pos = {"key": segment key or "LIVE", "offset": bytes consumed in
    that file (uncompressed bytes for .gz), "records": total so far}.
    Handles the live file rolling into a new segment between calls.

    A pos taken in the live file also carries "live_seg": the
    segment key that generation of the live file takes when it
    rolls (see _next_seg_key). When that key is present in the
    current file list, the saved live content IS that segment, so
    reading resumes inside it at the saved offset and continues
    through every newer segment into the new live file — exact for
    any number of intervening rolls.

    The pre-fix heuristic (a saved LIVE offset beyond the live
    file's current size means "resume in the NEWEST segment at the
    same offset") silently skipped whole segments whenever two or
    more rolls elapsed between passes: the newest segment is not
    the rolled live file, and resuming at the old offset inside it
    jumps past every segment in between (Dec 20, 2026: seg5962's
    120 records — 81 s of stream — never read, surfacing as an
    INV-09 chain gap at the next output roll; the Dec 17/18 gaps of
    ~573-579 s are the same skip after longer stalls). Positions
    saved before live_seg existed keep the legacy heuristic.
    """
    files = tape_files()
    if not files:
        return
    start_key = (pos or {}).get("key")
    start_off = (pos or {}).get("offset", 0) or 0
    total = (pos or {}).get("records", 0) or 0
    keys = [f[0] for f in files]
    if start_key == "LIVE":
        live_seg = (pos or {}).get("live_seg")
        if live_seg and live_seg in keys:
            # The live generation we were reading has rolled; it is
            # exactly this segment (the key survives its gzip).
            start_key = live_seg
        else:
            live_size = (os.path.getsize(STREAM_PATH)
                         if os.path.exists(STREAM_PATH) else 0)
            seg_keys = [k for k in keys if k != "LIVE"]
            if live_size < start_off and seg_keys:
                start_key = seg_keys[-1]
            elif live_size < start_off:
                start_off = 0
    if start_key in keys:
        start_idx = keys.index(start_key)
    else:
        # saved segment rotated away entirely: rebuild from the
        # earliest available file (consumers re-apply idempotently;
        # snapshots re-establish state)
        start_idx, start_off = 0, 0
    live_seg = _next_seg_key(files)
    for i in range(start_idx, len(files)):
        key, path, is_gz = files[i]
        off = start_off if i == start_idx else 0
        try:
            f = gzip.open(path, "rb") if is_gz else open(path, "rb")
        except OSError:
            continue
        with f:
            if off:
                try:
                    f.seek(off)
                except Exception:
                    continue
            for raw in f:
                off += len(raw)
                total += 1
                try:
                    rec = _loads(raw)
                except Exception:
                    continue
                new_pos = {"key": key, "offset": off, "records": total}
                if key == "LIVE" and live_seg is not None:
                    new_pos["live_seg"] = live_seg
                yield new_pos, rec


# ---------------------------------------------------------------- state
class BoardState:
    """Current board built by replaying the banked stream tape.

    Applies the documented protocol order: resync clears; snapshot and
    update parts apply removed -> lines -> prices -> removed_prices.
    """

    def __init__(self, lazy_prices=False):
        self.lines = {}          # line_id -> line dict (with prices list)
        self.live = None
        self.seq = None
        self.pos = None          # tape position consumed (iter_records)
        self.built_utc = None
        # Price index (Dec 22, 2026 witness-speed repair): line_id
        # -> {(book, side): price}, insertion order mirroring the
        # line's prices list exactly (an apply moves the touched key
        # to the end of both). Maintained by every apply path below;
        # built lazily for lines assigned directly (cache loads).
        # A line whose prices list holds duplicate (book, side)
        # keys is marked legacy-only in _pidx_bad and always takes
        # the original list-filter paths, so indexed and legacy
        # handling can never diverge on the same board.
        self._pidx = {}
        self._pidx_bad = set()
        # Lazy prices (Dec 26, 2026 witness-speed round 2): with
        # lazy_prices on, _idx_set / _idx_remove maintain ONLY the
        # price index and mark the line dirty, skipping the per-
        # application linear scan + del + append on the prices
        # list (~5,900 per record). line["prices"] is folded back
        # from the index — whose order mirrors the list exactly —
        # by materialize_prices(), which runs before anything can
        # read the list: cache saves, resync flushes, and the
        # orphaning of a line object (replacement / removal in
        # apply). The fold ASSIGNS a fresh list, never mutates the
        # old one, so a snapshot already handed to a cache dump
        # keeps reading a stable list. Default off: every other
        # consumer (bbq, the test battery) keeps the eager list
        # maintenance it has always had.
        self._lazy_prices = lazy_prices
        self._dirty_lines = set()

    @property
    def msgs(self):
        return (self.pos or {}).get("records", 0)

    def _index_build(self, lid, line):
        """(Re)build lid's price index from its prices list.
        Returns the index, or None (marking the line legacy-only)
        when the list holds duplicate (book, side) keys."""
        idx = {}
        for p in line.get("prices") or []:
            k = (p.get("book"), p.get("side"))
            if k in idx:
                self._pidx.pop(lid, None)
                self._pidx_bad.add(lid)
                return None
            idx[k] = p
        self._pidx[lid] = idx
        return idx

    def price_index(self, lid):
        """The {(book, side): price} index for a line, its key
        order mirroring the line's prices list, or None when the
        line is unknown or legacy-only (duplicate keys)."""
        idx = self._pidx.get(lid)
        if idx is not None:
            return idx
        if lid in self._pidx_bad:
            return None
        line = self.lines.get(lid)
        if line is None:
            return None
        return self._index_build(lid, line)

    def _idx_set(self, lid, line, p):
        """Replace lid's held price for p's (book, side) with p via
        the index: the previous entry (at most one — the index
        guarantees it) is removed from the prices list and p is
        appended, exactly the legacy filter+append result. Returns
        False when the line is legacy-only or the index and list
        disagree; the caller then runs the legacy path."""
        idx = self.price_index(lid)
        if idx is None:
            return False
        key = (p.get("book"), p.get("side"))
        if self._lazy_prices:
            # Index-only maintenance: delete + reinsert keeps the
            # key at the end of the index, exactly where the eager
            # path puts it in the list.
            if key in idx:
                del idx[key]
            idx[key] = p
            self._dirty_lines.add(lid)
            return True
        old = idx.get(key)
        if old is not None:
            prices = line.get("prices") or []
            for i, x in enumerate(prices):
                if x is old:
                    del prices[i]
                    break
            else:
                # Index/list desync (external mutation): never
                # diverge — mark legacy-only and let the caller
                # redo this apply the legacy way.
                self._pidx.pop(lid, None)
                self._pidx_bad.add(lid)
                return False
            prices.append(p)
        else:
            prices = line.get("prices")
            if prices is None:
                line["prices"] = [p]
                idx[key] = p
                return True
            prices.append(p)
        # Move-to-end in the index as well: the legacy apply moves
        # the touched key to the end of the prices list, and the
        # index's insertion order must mirror the list exactly —
        # a plain assignment would keep the key's old position.
        if key in idx:
            del idx[key]
        idx[key] = p
        return True

    def _idx_remove(self, lid, line, key):
        """Remove lid's held price for (book, side) via the index.
        Returns False when legacy-only or desynced; the caller then
        runs the legacy filter (always correct)."""
        idx = self.price_index(lid)
        if idx is None:
            return False
        if self._lazy_prices:
            if idx.pop(key, None) is not None:
                self._dirty_lines.add(lid)
            return True
        old = idx.get(key)
        if old is None:
            return True    # not held; the list is already right
        prices = line.get("prices") or []
        for i, x in enumerate(prices):
            if x is old:
                del prices[i]
                idx.pop(key, None)
                return True
        self._pidx.pop(lid, None)
        self._pidx_bad.add(lid)
        return False

    def materialize_prices(self, lid=None):
        """Fold the price index back into line["prices"] for one
        line, or for every dirty line when lid is None. The index's
        insertion order mirrors the list exactly (an apply moves
        the touched key to the end of both), so the materialized
        list is the list eager maintenance would have built. The
        fold assigns a fresh list — it never mutates the old one —
        so a snapshot already handed to a cache dump keeps reading
        a stable list. No-op unless lazy_prices is on."""
        if not self._lazy_prices:
            return
        lids = (lid,) if lid is not None else list(self._dirty_lines)
        for l in lids:
            self._dirty_lines.discard(l)
            idx = self._pidx.get(l)
            line = self.lines.get(l)
            if idx is not None and line is not None:
                line["prices"] = list(idx.values())

    def _apply_line(self, line):
        lid = line["id"]
        old_line = self.lines.get(lid)
        if old_line is not None and old_line is not line:
            # The replaced object stays readable through the
            # witness's pre-apply snapshot until the record's
            # emissions finish; fold any lazy index state into it
            # before it is orphaned.
            self.materialize_prices(lid)
        self.lines[lid] = line
        self._pidx_bad.discard(lid)
        self._dirty_lines.discard(lid)
        self._index_build(lid, line)

    def _apply_price(self, p):
        line = self.lines.get(p.get("line"))
        if line is None:
            return
        if self._idx_set(p.get("line"), line, p):
            return
        prices = [x for x in line.get("prices", [])
                  if not (x.get("book") == p.get("book")
                          and x.get("side") == p.get("side"))]
        prices.append(p)
        line["prices"] = prices

    def apply(self, msg):
        t = msg.get("type")
        if t in ("snapshot", "update", "heartbeat", "resync"):
            if msg.get("live") is not None:
                self.live = msg.get("live")
            if msg.get("seq") is not None:
                self.seq = msg.get("seq")
        if t == "resync":
            self.lines = {}
            self._pidx = {}
            self._pidx_bad = set()
            return
        if t not in ("snapshot", "update"):
            return
        for lid in msg.get("removed") or []:
            # Same orphaning rule as _apply_line: the dropped
            # object is read by the in-flight record's removal
            # emissions, so fold lazy state into it first.
            self.materialize_prices(lid)
            self.lines.pop(lid, None)
            self._pidx.pop(lid, None)
            self._pidx_bad.discard(lid)
            self._dirty_lines.discard(lid)
        for line in msg.get("lines") or []:
            self._apply_line(line)
        for p in msg.get("prices") or []:
            self._apply_price(p)
        for p in msg.get("removed_prices") or []:
            line = self.lines.get(p.get("line"))
            if line is not None:
                if self._idx_remove(p.get("line"), line,
                                    (p.get("book"), p.get("side"))):
                    continue
                line["prices"] = [
                    x for x in line.get("prices", [])
                    if not (x.get("book") == p.get("book")
                            and x.get("side") == p.get("side"))]

    def save_cache(self):
        self.materialize_prices()
        tmp = CACHE_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"pos": self.pos, "live": self.live,
                       "seq": self.seq, "built_utc": iso(),
                       "lines": self.lines}, f)
        os.replace(tmp, CACHE_PATH)

    @classmethod
    def load(cls, use_cache=True):
        st = cls()
        if use_cache and os.path.exists(CACHE_PATH):
            try:
                with open(CACHE_PATH) as f:
                    c = json.load(f)
                st.lines = c.get("lines") or {}
                st.pos = c.get("pos")
                st.live = c.get("live")
                st.seq = c.get("seq")
            except Exception:
                st = cls()
        for pos, rec in iter_records(st.pos):
            st.pos = pos
            st.apply(rec.get("msg") or {})
        st.built_utc = iso()
        return st


# ---------------------------------------------------------------- REST
def api_get(path):
    """GET a REST path. Transport is curl with the Authorization header
    fed via stdin config (-K -), so the key never appears in argv, on
    disk, or in logs; urllib's chunked reads truncate through this
    VM's egress proxy (observed Nov 30), curl's do not."""
    key = os.environ.get("BESTBOOK_KEY")
    if not key:
        raise SystemExit("BESTBOOK_KEY not in environment (use the bbq "
                         "wrapper, which pulls it from Secret Manager)")
    import subprocess
    cfg = f'header = "Authorization: Bearer {key}"\n'
    out = subprocess.run(
        ["curl", "-s", "--fail", "--max-time", "60", "-K", "-",
         API + path],
        input=cfg, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"bestbook api_get {path}: curl rc="
                           f"{out.returncode} {out.stderr.strip()[:200]}")
    return json.loads(out.stdout)


# ---------------------------------------------------------------- mapping
def _norm(league, code):
    """Normalize a team code to its canonical (ours/Kalshi) form."""
    if not code:
        return code
    for canon, variants in ALIASES.get(league, {}).items():
        if code == canon or code in variants:
            return canon
    return code


# Desk-dialect (ESPN) forms of the canonical codes: the props desk
# and the live probability generator speak ESPN abbreviations, so
# the normalized witness tape is stamped in the desk's dialect and
# the panel join is a plain equality (repair of Dec 3, 2026: the
# mapping stamped Kalshi-canonical WASMIA while the desk asked for
# WSHMIA, and the six alias teams' games could never match).
# Canonical codes not listed here are identical in both dialects.
DESK_ALIASES = {
    "nba": {"GSW": "GS", "NYK": "NY", "NOP": "NO", "SAS": "SA",
            "UTA": "UTAH", "WAS": "WSH"},
    "nfl": {"WAS": "WSH"},
    "nhl": {},
}


def _desk(league, canon_code):
    """Canonical (Kalshi) team code -> the desk's (ESPN) form."""
    if not canon_code:
        return canon_code
    return DESK_ALIASES.get(league, {}).get(canon_code, canon_code)


def _games_from_rows(rows):
    """Group meta-shaped rows ({ev, tk, floor_strike}) into game
    entries keyed by (league, kalshi_date, code) — a pairing recurs
    across dates and leagues (WASMIA is an NBA game on Dec 3, 2026
    and was an NFL game in Nov 2025), so a bare code does not
    identify a game. The narrow rolling meta bank hid that; the
    full catalog listing exposes it, and build_mapping selects the
    candidate whose date matches the BestBook event."""
    games = {}
    for m in rows:
        ev = m.get("ev") or ""
        # KXNFLGAME-26NOV29LVCLE / KXNBAGAME-26NOV29MINSAC
        parts = ev.split("-")
        if len(parts) != 2 or len(parts[1]) < 7:
            continue
        date, code = parts[1][:7], parts[1][7:]
        league = ("nfl" if ev.startswith("KXNFL")
                  else "nba" if ev.startswith("KXNBA")
                  else "nhl" if ev.startswith("KXNHL") else None)
        if not league or not code:
            continue
        e = games.setdefault(
            (league, date, code),
            {"code": code, "kalshi_event": ev, "tickers": [],
             "tickers_by_event": {}, "strikes": {},
             "league": league, "kalshi_date": date})
        if ev.startswith(("KXNFLGAME", "KXNBAGAME", "KXNHLGAME")):
            e["kalshi_event"] = ev   # the game (moneyline) event
        if m.get("tk"):
            e["tickers"].append(m["tk"])
            e["tickers_by_event"].setdefault(ev, []).append(m["tk"])
            if m.get("floor_strike") is not None:
                e["strikes"][m["tk"]] = m["floor_strike"]
    return list(games.values())


def _canonical_code(game):
    """The game's code in canonical form, when it differs from the
    raw ticker code (e.g. NFL's PITJAC -> PITJAX): the two team
    codes are the GAME event's moneyline ticker suffixes, so their
    order and canonical forms are unambiguous. build_mapping looks
    up the canonical form; without this, alias-dialect tickers
    silently miss."""
    code = game.get("code") or ""
    gev = game.get("kalshi_event") or ""
    suffixes = sorted({tk.rsplit("-", 1)[-1]
                       for tk in (game.get("tickers_by_event") or {}
                                  ).get(gev, [])
                       if tk.startswith(gev + "-")})
    if len(suffixes) != 2:
        return code
    for first, second in ((suffixes[0], suffixes[1]),
                          (suffixes[1], suffixes[0])):
        if first + second == code:
            return (_norm(game["league"], first)
                    + _norm(game["league"], second))
    return code


def games_from_kalshi_meta():
    """Game entries harvested from the Kalshi market-meta files our
    own pollers bank.

    HISTORICAL BACKFILL ONLY (Dec 3, 2026): the poller fleet that
    banked these files is expired and the bank ends at Dec 2, 2026,
    so this source can never again name a new slate. It is retained
    solely so games from already-banked slates stay resolvable under
    the living harvest in our_codes_from_kalshi(); it is never the
    load-bearing source for a new mapping."""
    rows = []
    for path in KALSHI_META_FILES:
        if not os.path.exists(path):
            continue
        with open(path) as f:
            for raw in f:
                try:
                    rows.append(json.loads(raw))
                except Exception:
                    continue
    return _games_from_rows(rows)


# ------------------------------------------------- Kalshi catalog API
# The living source for the mapping's "ours" side (repair of Dec 3,
# 2026, following the OPS-29 pregrade pattern): the public Kalshi
# catalog, fetched per series, union-merged with an on-disk cache so
# the code set never shrinks when settled events leave the catalog.
KALSHI_API = "https://api.elections.kalshi.com/trade-api/v2"
KALSHI_UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
CATALOG_CACHE_PATH = os.path.join(BASE, "kalshi_catalog_cache.json")
# The game-line series the poller meta bank carried — the harvest
# scope is unchanged, only the source is alive now.
CATALOG_SERIES = {
    "nba": ("KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL"),
    "nfl": ("KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL"),
    "nhl": ("KXNHLGAME", "KXNHLSPREAD", "KXNHLTOTAL"),
}


def _kalshi_get(sess, path, params):
    """Public Kalshi GET with pacing + 429 backoff (the catalog
    endpoints rate-limit rapid callers; measured Dec 2, OPS-29)."""
    for attempt in range(6):
        r = sess.get(f"{KALSHI_API}{path}", params=params,
                     headers=KALSHI_UA, timeout=30)
        if r.status_code == 429:
            # OPS-201: jittered backoff. The fixed 20s grid let the
            # concurrent Kalshi callers on this box (the desk and
            # family shadow poll the same API family) retry in
            # lockstep against the same 429 wall.
            delay = 20 + random.uniform(0, 10)
            print(f"[bestbook_query] kalshi {path}: 429 "
                  f"(attempt {attempt + 1}), backing off "
                  f"{delay:.1f}s", flush=True)
            time.sleep(delay)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"kalshi {path}: persistent 429")


_MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5,
           "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10,
           "NOV": 11, "DEC": 12}


def _tag_to_date(tag):
    """Date of a 26DEC03-style Kalshi date tag, or None."""
    try:
        from datetime import date
        return date(2000 + int(tag[:2]), _MONTHS[tag[2:5]],
                    int(tag[5:7]))
    except Exception:
        return None


def _event_date(ev):
    """Date of a Kalshi event ticker's 26DEC03-style tag, or None."""
    parts = ev.split("-")
    if len(parts) != 2 or len(parts[1]) < 7:
        return None
    return _tag_to_date(parts[1][:7])


def _bb_date_to_tag(d):
    """BestBook's 2026-12-03 event date -> Kalshi's 26DEC03 tag."""
    try:
        y, m, dd = (d or "").split("-")
        mon = [k for k, v in _MONTHS.items() if v == int(m)][0]
        return f"{y[2:]}{mon}{dd}"
    except Exception:
        return None


def _select_game(cands, bb_date):
    """Pick the harvested game for a BestBook event from the
    candidates sharing its (league, code): the one whose Kalshi
    date tag matches the event's date, allowing one day of
    timezone slack. Several candidates with no date match is a
    guess — refuse it (the event goes unmatched) rather than
    stamp another game's tickers onto this game's rows."""
    if not cands:
        return None
    if len(cands) == 1:
        return cands[0]
    want = _tag_to_date(_bb_date_to_tag(bb_date) or "")

    def diff(g):
        d = _tag_to_date(g.get("kalshi_date") or "")
        return abs((d - want).days) if d and want else 999

    best = min(cands, key=lambda g: (diff(g), g.get("kalshi_date") or ""))
    return best if diff(best) <= 1 else None


def _event_game_keys(cands, bb_date):
    """Keys of the harvest games a listed BestBook event corresponds
    to, by _select_game's own date rule: the candidates at the
    minimum date distance from the event's date, when that distance
    is at most one day. This is the board's listing, judged
    independently of whether the matcher selected a game: a listed
    game the matcher refused still counts against the build
    (OPS-188 counting fix, owner ruling Dec 13, 2026)."""
    if not cands:
        return set()
    want = _tag_to_date(_bb_date_to_tag(bb_date) or "")

    def diff(g):
        d = _tag_to_date(g.get("kalshi_date") or "")
        return abs((d - want).days) if d and want else 999

    best = min(diff(g) for g in cands)
    if best > 1:
        return set()
    return {(g["league"], g["kalshi_date"], g["code"])
            for g in cands if diff(g) == best}


def _fetch_kalshi_catalog_rows():
    """Harvest the game-line series from the Kalshi catalog API.

    Returns (rows_by_ticker, code_rows). The series listings span
    the whole season (settled events included), so market rows are
    fetched only for events inside the harvest window (today-2d to
    today+14d — comfortably wider than any BestBook board); every
    listed event, in or out of window, also yields a code-only row
    so its game code registers in the harvest. Out-of-window codes
    acquire their tickers when a later build's window reaches them,
    and settled codes persist through the union cache. Same row
    shape the meta bank carried, so the grouping is shared."""
    import requests
    from datetime import timedelta
    today = datetime.now(timezone.utc).date()
    lo, hi = today - timedelta(days=2), today + timedelta(days=14)
    rows, code_rows = {}, []
    sess = requests.Session()
    failed_series: list[str] = []
    skipped_events = 0
    for _league, series_list in CATALOG_SERIES.items():
        for series in series_list:
            events = []
            cursor = None
            for _page in range(25):
                params = {"series_ticker": series, "limit": 200}
                if cursor:
                    params["cursor"] = cursor
                try:
                    data = _kalshi_get(sess, "/events", params)
                except Exception as e:  # noqa: BLE001
                    # OPS-201: one series' exhausted retries degrade
                    # the harvest to partial instead of failing the
                    # whole harvest into cache_only; the events
                    # already listed for this series are kept, and
                    # the cache union still covers known games.
                    failed_series.append(series)
                    print(f"[bestbook_query] WARNING: kalshi series "
                          f"{series} events failed ({e}); keeping "
                          f"{len(events)} events already listed",
                          flush=True)
                    break
                for e in data.get("events") or []:
                    ev = e.get("event_ticker") or ""
                    if ev:
                        events.append(ev)
                cursor = data.get("cursor")
                if not cursor:
                    break
                time.sleep(0.15)
            for ev in events:
                code_rows.append({"ev": ev, "tk": None,
                                  "floor_strike": None})
                d = _event_date(ev)
                if d is None or not (lo <= d <= hi):
                    continue
                cursor = None
                for _page in range(5):
                    params = {"event_ticker": ev, "limit": 1000}
                    if cursor:
                        params["cursor"] = cursor
                    try:
                        data = _kalshi_get(sess, "/markets", params)
                    except Exception as e:  # noqa: BLE001
                        # OPS-201: skip this event, keep harvesting
                        # the rest; counted and printed, never silent.
                        skipped_events += 1
                        print(f"[bestbook_query] WARNING: kalshi "
                              f"markets for {ev} failed ({e}); "
                              f"event skipped", flush=True)
                        break
                    for m in data.get("markets") or []:
                        tk = m.get("ticker")
                        if not tk:
                            continue
                        rows[tk] = {
                            "tk": tk,
                            "ev": m.get("event_ticker") or ev,
                            "floor_strike": m.get("floor_strike"),
                        }
                    cursor = data.get("cursor")
                    if not cursor:
                        break
                    time.sleep(0.15)
                # OPS-201: pace per-event calls the way the listing
                # pages already are (0.15s). The unpaced burst of
                # hundreds of /markets calls is what turned the
                # desk's own background Kalshi polling pressure into
                # a solid 429 wall for the harvest.
                time.sleep(0.15)
    if failed_series or skipped_events:
        print(f"[bestbook_query] kalshi harvest partial: "
              f"failed_series={failed_series} "
              f"skipped_events={skipped_events} rows={len(rows)}",
              flush=True)
    if not rows and not code_rows:
        # Total failure keeps today's behavior: raise, so the caller
        # degrades to cache_only with its loud warning.
        raise RuntimeError(
            f"kalshi harvest produced nothing "
            f"(failed_series={failed_series})")
    return rows, code_rows


def our_codes_from_kalshi():
    """The mapping's "ours" side, from the living Kalshi catalog.

    Fresh API fetch, union-merged with the on-disk cache (rewritten
    after every successful fetch) so the code set never shrinks
    between builds; the expired poller meta bank is unioned UNDER
    both as a historical backfill only (it ends Dec 2, 2026 and can
    add nothing newer). Returns (games, stats): game entries keyed
    by (league, kalshi_date, code) — see _games_from_rows.

    Degradation is LOUD, never a silent zero: if the API fetch fails
    and the harvest rides on cache/meta alone, a warning names the
    newest slate date the harvest can see; an empty harvest prints
    an error. (Dec 3, 2026: the meta-only harvest matched 0 of 65
    BestBook events and the witness panel silently read zero rows
    all day — that failure mode is what this replaces.)"""
    cache_rows = {}
    if os.path.exists(CATALOG_CACHE_PATH):
        try:
            with open(CATALOG_CACHE_PATH) as f:
                cache_rows = {r["tk"]: r for r in json.load(f)}
        except Exception:
            cache_rows = {}
    api_rows = None
    api_code_rows = []
    api_err = None
    try:
        api_rows, api_code_rows = _fetch_kalshi_catalog_rows()
    except Exception as e:  # noqa: BLE001
        api_err = e
    if api_rows is not None:
        merged = dict(cache_rows)
        merged.update(api_rows)
        tmp = CATALOG_CACHE_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(list(merged.values()), f)
        os.replace(tmp, CATALOG_CACHE_PATH)
        games = _games_from_rows(list(merged.values()) + api_code_rows)
        source = "kalshi_api+cache"
    else:
        games = _games_from_rows(cache_rows.values())
        source = "cache_only"
    backfilled = 0
    have = {(g["league"], g["kalshi_date"], g["code"]) for g in games}
    for g in games_from_kalshi_meta():
        key = (g["league"], g["kalshi_date"], g["code"])
        if key not in have:
            games.append(g)
            have.add(key)
            backfilled += 1
    dated = [(_tag_to_date(g.get("kalshi_date") or ""), g)
             for g in games]
    dated = [(d, g) for d, g in dated if d is not None]
    newest = (max(dated, key=lambda t: t[0])[1]["kalshi_date"]
              if dated else "")
    stats = {"source": source, "n_games": len(games),
             "newest_date": newest,
             "api_rows": len(api_rows) if api_rows is not None else 0,
             "api_events": len(api_code_rows),
             "cache_rows": len(cache_rows),
             "meta_backfilled_games": backfilled}
    if api_err is not None:
        print(f"[bestbook_query] WARNING: Kalshi catalog API harvest "
              f"failed ({api_err}); mapping 'ours' side degraded to "
              f"{source} ({len(games)} games, newest slate "
              f"{newest or 'none'}) — slates newer than that are "
              f"witness-blind until the API harvest recovers",
              flush=True)
    if not games:
        print("[bestbook_query] ERROR: Kalshi harvest produced ZERO "
              "games; the mapping will match nothing", flush=True)
    return games, stats


def build_mapping(leagues=("nba", "nfl", "nhl", "cbb")):
    """Build bestbook_mapping.json from the events endpoint + line
    structure + the Kalshi catalog harvest (our_codes_from_kalshi).
    The mapping is BIDIRECTIONAL
    (by_our_code and by_bb_event indexes over the same entries) and
    VERSIONED BY DATE: mapping_version is the build's US date, and a
    dated snapshot bestbook_mapping_<date>.json is written alongside
    the live file. Returns the mapping dict."""
    games, harvest = our_codes_from_kalshi()
    # Index the harvest by (league, code) — raw ticker code and its
    # canonical alias alike. A code names several games (across
    # dates and leagues); _select_game picks the date-matching one
    # per BestBook event, which also subsumes the old cross-league
    # collision guard (Nov 30, 2026): candidates are league-keyed.
    index = {}
    for g in games:
        index.setdefault((g["league"], g["code"]), []).append(g)
        canon = _canonical_code(g)
        if canon != g["code"]:
            index.setdefault((g["league"], canon), []).append(g)
    version = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    mapping = {"mapping_version": version, "built_utc": iso(),
               "source_hierarchy": {
                   "primary": "bestbook", "secondary_filler": "parlayapi"},
               "kalshi_harvest": harvest,
               "by_our_code": {}, "by_bb_event": {},
               "unmatched_bestbook": [], "unmatched_ours": []}
    matched_ours = set()
    listed_ours = set()
    n_events = 0
    for league in leagues:
        data = api_get(f"/v2/events?league={league}")
        for ev in data.get("events", []):
            n_events += 1
            away = (ev.get("away") or {}).get("id")
            home = (ev.get("home") or {}).get("id")
            away_c = _norm(league, away)
            home_c = _norm(league, home)
            cand = away_c + home_c
            cands = index.get((league, cand), [])
            listed_ours |= _event_game_keys(cands, ev.get("date"))
            ours_hit = _select_game(cands, ev.get("date"))
            entry = {
                "league": league, "date": ev.get("date"),
                "start": ev.get("start"), "bb_event_id": ev.get("id"),
                "away": ev.get("away"), "home": ev.get("home"),
                "our_code": cand if ours_hit else None,
                "desk_code": (_desk(league, away_c)
                              + _desk(league, home_c)) if ours_hit else None,
                "kalshi_event": ours_hit["kalshi_event"] if ours_hit else None,
                "kalshi_tickers": sorted(ours_hit["tickers"]) if ours_hit else [],
                "kalshi_tickers_by_event": ours_hit["tickers_by_event"] if ours_hit else {},
                "kalshi_strikes": ours_hit["strikes"] if ours_hit else {},
                "n_lines_reported": ev.get("lines"),
            }
            mapping["by_bb_event"][ev.get("id")] = entry
            if ours_hit:
                matched_ours.add((ours_hit["league"],
                                  ours_hit["kalshi_date"],
                                  ours_hit["code"]))
                # line structure: game-line ids in full, counts for all
                try:
                    ld = api_get(f"/v2/events/{ev['id']}/lines")
                    by_type = {}
                    for ln in ld.get("lines", []):
                        by_type.setdefault(ln.get("type"), []).append(ln["id"])
                    entry["line_counts_by_type"] = {
                        k: len(v) for k, v in sorted(by_type.items())}
                    entry["game_line_ids"] = sorted(
                        lid for t in GAME_LINE_TYPES
                        for lid in by_type.get(t, []))
                except Exception as e:  # noqa: BLE001
                    entry["line_structure_error"] = str(e)
                mapping["by_our_code"][cand] = entry
            else:
                mapping["unmatched_bestbook"].append(entry)
    for g in sorted(games, key=lambda g: (g["kalshi_date"],
                                          g["league"], g["code"])):
        key = (g["league"], g["kalshi_date"], g["code"])
        if key not in matched_ours:
            mapping["unmatched_ours"].append(
                {"our_code": g["code"], "league": g["league"],
                 "kalshi_event": g["kalshi_event"],
                 "kalshi_date": g["kalshi_date"]})
    if n_events and not mapping["by_our_code"]:
        # A build that sees a full BestBook board and matches NONE of
        # it is a broken harvest, not an empty day — say so loudly
        # wherever this runs (the Dec 3, 2026 build matched 0 of 65
        # in silence and the witness starved behind it).
        newest = harvest.get("newest_date") or "none"
        print(f"[bestbook_query] ERROR: mapping build matched ZERO "
              f"of {n_events} BestBook events (harvest: "
              f"{harvest.get('source')}, {harvest.get('n_games')} "
              f"games, newest slate {newest}); every consumer of "
              f"this mapping is blind until the harvest is fixed",
              flush=True)
    # --- INV-03 gate (OPS-62, Dec 6, 2026): match floor + canonical
    # dialect, with atomic keep-previous on failure. A build that
    # matches too little of today's priced NBA catalog, or stamps any
    # non-canonical (ESPN-dialect) team code, must not replace the
    # live mapping: the previous valid artifact stays in place and
    # downstream keeps running on read-time resolution.
    gate = _mapping_gate(games, matched_ours, mapping, listed_ours)
    _write_mapping_build_status(gate)
    if not gate["passed"]:
        print(f"[bestbook_query] ERROR: mapping build REFUSED by "
              f"INV-03 gate ({gate['reason']}); live mapping kept "
              f"from the previous valid build", flush=True)
        return load_mapping()
    for path in (MAPPING_PATH,
                 os.path.join(BASE, f"bestbook_mapping_{version}.json")):
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(mapping, f, indent=1)
        os.replace(tmp, path)
    return mapping


MAPPING_BUILD_STATUS_PATH = os.path.join(
    BASE, "bestbook_mapping_build_status.json")
MAPPING_MATCH_FLOOR = 0.85


def _dialect_forbidden(league):
    """Team tokens that are dialect variants (ESPN/BestBook forms)
    of a canonical code in THIS league's alias table and are not
    themselves canonical keys for the league. League-scoped on
    purpose: NO is a variant of NOP in the NBA table but is the
    canonical Kalshi token for the NFL Saints, and WSH is canonical
    for the NHL Capitals; a cross-league union flags both falsely
    (found live by the OPS-62 mapping guard, Dec 6, 2026)."""
    table = ALIASES.get(league, {})
    variants = {v for vs in table.values() for v in vs}
    return variants - set(table.keys())


_KALSHI_EVENT_CODE_RE = re.compile(r"^\d{2}[A-Z]{3}\d{2}(.+)$")


def _entry_dialect_violation(entry):
    """The entry's stamped our_code when it is neither the raw
    Kalshi code embedded in its kalshi_event nor that code's
    canonical form (per _canonical_code over the entry's own
    tickers): a stamped code the Kalshi side never produced, in any
    dialect, is the INV-03 leak. Returns None when the stamp
    validates (or when there is nothing to validate)."""
    our = entry.get("our_code")
    gev = entry.get("kalshi_event")
    if not our or not gev:
        return None
    tail = gev.rsplit("-", 1)[-1]
    m = _KALSHI_EVENT_CODE_RE.match(tail)
    if not m:
        return None
    raw_code = m.group(1)
    if our == raw_code:
        return None
    canon = _canonical_code({
        "league": entry.get("league") or "", "code": raw_code,
        "kalshi_event": gev,
        "tickers_by_event": entry.get("kalshi_tickers_by_event") or {}})
    return None if our == canon else our


def _mapping_gate(games, matched_ours, mapping, listed_ours=None):
    """INV-03 gate over a finished build. Returns a status dict:
    priced/matched NBA events for today (America/New_York), the
    match rate, canonical-dialect violations found among matched
    entries, and the pass/fail verdict with a reason. Since the
    Dec 13, 2026 owner ruling (OPS-188), the floor is judged over the
    priced games the BestBook board still lists at build time
    (listed_ours, from _event_game_keys; matched games always count as
    listed); games the board has dropped (finished games) no longer
    count against the build. The matched-zero catastrophe leg is still
    judged on the full priced set; the 0.85 floor and dialect leg are
    unchanged. Pure function of the build's own data, so it is
    unit-testable on synthetic builds."""
    from zoneinfo import ZoneInfo
    today_et = datetime.now(ZoneInfo("America/New_York")).date()
    priced_keys = {
        (g["league"], g["kalshi_date"], g["code"])
        for g in games
        if g.get("league") == "nba"
        and _tag_to_date(g.get("kalshi_date") or "") == today_et
    }
    priced_all = len(priced_keys)
    counted = (priced_keys if listed_ours is None
               else priced_keys & (listed_ours | matched_ours))
    matched = len(counted & matched_ours)
    priced = len(counted)
    match_rate = (matched / priced) if priced else None
    violations = []
    for ev_id, e in (mapping.get("by_bb_event") or {}).items():
        bad = _entry_dialect_violation(e)
        if bad is not None:
            violations.append({"bb_event": ev_id, "token": bad,
                               "raw": e.get("kalshi_event")})
    passed = True
    reason = "ok"
    if priced_all > 0 and not (priced_keys & matched_ours):
        passed, reason = False, "matched_zero_priced_nba_events"
    elif match_rate is not None and match_rate < MAPPING_MATCH_FLOOR:
        passed, reason = False, f"match_rate_{match_rate:.3f}_below_floor"
    elif violations:
        passed, reason = False, "canonical_dialect_violations"
    return {"built_utc": iso(), "gate": "pass" if passed else "kept_previous",
            "passed": passed, "reason": reason,
            "priced_nba_events": priced, "matched_nba_events": matched,
            "priced_nba_events_all": priced_all,
            "unlisted_nba_events": priced_all - priced,
            "match_rate": match_rate,
            "canonical_violations": violations[:20],
            "n_canonical_violations": len(violations)}


def _write_mapping_build_status(gate):
    tmp = MAPPING_BUILD_STATUS_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(gate, f, indent=1)
    os.replace(tmp, MAPPING_BUILD_STATUS_PATH)


def load_mapping():
    if os.path.exists(MAPPING_PATH):
        with open(MAPPING_PATH) as f:
            return json.load(f)
    return {"by_our_code": {}, "by_bb_event": {},
            "unmatched_bestbook": [], "unmatched_ours": []}


def resolve_game(ref):
    """Resolve our code or a BestBook event id -> mapping entry
    (bidirectional: both directions are first-class lookups)."""
    m = load_mapping()
    if ref in m.get("by_our_code", {}):
        return m["by_our_code"][ref]
    if ref in m.get("by_bb_event", {}):
        return m["by_bb_event"][ref]
    for e in m.get("unmatched_bestbook", []):
        if e.get("bb_event_id") == ref:
            return e
    return None


# ---------------------------------------------------------------- queries
def best_per_side(line):
    """Best taker price per side. Ranked by decimal odds; exchange
    prices also carry size + fee and a fee-adjusted decimal
    (decimal * (1 - fee), fee being per $1 of payout)."""
    out = {}
    for side in ("yes", "no"):
        cands = [p for p in line.get("prices", []) if p.get("side") == side]
        if not cands:
            continue

        def keyf(p):
            d = p.get("decimal") or 0
            fee = p.get("fee")
            adj = d * (1 - fee) if fee else d
            return adj

        best = max(cands, key=keyf)
        fee = best.get("fee")
        out[side] = {
            "book": best.get("book"), "american": best.get("american"),
            "decimal": best.get("decimal"), "prob": best.get("prob"),
            "fee": fee, "size": best.get("size"),
            "fee_adj_decimal": (round(best["decimal"] * (1 - fee), 4)
                                if fee and best.get("decimal") else None),
            "book_ts": best.get("book_ts"), "since": best.get("since"),
            "n_books": len(cands),
        }
    return out


# ---------------------------------------------------------------- CLI
def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="bbq")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("state-info")
    pe = sub.add_parser("events")
    pe.add_argument("--league")
    pg = sub.add_parser("game")
    pg.add_argument("ref")
    pp = sub.add_parser("price")
    pp.add_argument("line_id")
    pb = sub.add_parser("best")
    pb.add_argument("line_id")
    pl = sub.add_parser("lines")
    pl.add_argument("event_id")
    sub.add_parser("build-mapping")
    a = ap.parse_args(argv)

    if a.cmd == "build-mapping":
        m = build_mapping()
        print(json.dumps({
            "built_utc": m["built_utc"],
            "mapping_version": m["mapping_version"],
            "matched": len(m["by_our_code"]),
            "unmatched_bestbook": len(m["unmatched_bestbook"]),
            "unmatched_ours": len(m["unmatched_ours"])}, indent=1))
        return 0
    if a.cmd == "events":
        path = "/v2/events" + (f"?league={a.league}" if a.league else "")
        print(json.dumps(api_get(path), indent=1))
        return 0
    if a.cmd == "lines":
        print(json.dumps(api_get(f"/v2/events/{a.event_id}/lines"),
                         indent=1))
        return 0

    st = BoardState.load()
    if a.cmd == "state-info":
        by_event = {}
        for ln in st.lines.values():
            by_event[ln.get("event")] = by_event.get(ln.get("event"), 0) + 1
        print(json.dumps({
            "tape_msgs_replayed": st.msgs, "lines_in_state": len(st.lines),
            "events_in_state": len(by_event), "live": st.live,
            "seq": st.seq, "state_built_utc": st.built_utc}, indent=1))
        st.save_cache()
        return 0
    if a.cmd == "game":
        entry = resolve_game(a.ref)
        evid = entry["bb_event_id"] if entry else a.ref
        lines = [ln for ln in st.lines.values() if ln.get("event") == evid]
        lines.sort(key=lambda x: x["id"])
        print(json.dumps({
            "game": a.ref, "bb_event_id": evid,
            "our_code": entry.get("our_code") if entry else None,
            "kalshi_event": entry.get("kalshi_event") if entry else None,
            "n_lines": len(lines),
            "lines": [{"id": ln["id"], "type": ln.get("type"),
                       "best": best_per_side(ln)} for ln in lines]},
            indent=1))
        st.save_cache()
        return 0
    if a.cmd in ("price", "best"):
        line = st.lines.get(a.line_id)
        if line is None:
            print(json.dumps({"error": "line not in current state",
                              "line_id": a.line_id}))
            return 1
        if a.cmd == "price":
            print(json.dumps(line, indent=1))
        else:
            print(json.dumps({"line_id": a.line_id,
                              "best": best_per_side(line)}, indent=1))
        st.save_cache()
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
