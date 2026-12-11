"""tape_reader — shared read-only tape-consumption layer (schema tape.v1).

Implements RUL-20261202-D (Dec 2, 2026): one canonical read path over the
fleet's banked quote tapes so no consumer ever hand-rolls tape parsing
again. Kills, by construction:

* the 19,700-vs-2,532 denominator bug (TapeSliceHeader separates physical
  rows scanned from distinct market keys materialized),
* the 165 null-ask false-drift aborts (five-state hydration_status makes
  "tape never banked this market" a different value from "venue book is
  genuinely empty"),
* the dual UTC-vs-ET slate-date bugs (slate_date_et derives from the
  event's own date identity, in America/New_York terms),
* inconsistent per-consumer freshness rules (freshness_ttl_ms is declared
  per (tape_source, game_phase) in one table and stamped on every row).

SCOPE BOUNDARY (binding, per ruling section 4): this module does NO
devigging, NO fee math, NO net-edge computation, NO gating/sizing, NO
network I/O, and never mutates a tape. Prices out are raw, un-devigged
implied probabilities in [0.0, 1.0].

Stdlib only. Read-only against every tape.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

SCHEMA_VERSION = "tape.v1"

TAPE_SOURCE_BESTBOOK = "BESTBOOK_NORM_27"
TAPE_SOURCE_KALSHI = "KALSHI_BOOKS"
TAPE_SOURCE_PMUS = "PMUS_BOOKS"
TAPE_SOURCES = (TAPE_SOURCE_BESTBOOK, TAPE_SOURCE_KALSHI, TAPE_SOURCE_PMUS)

# Sources whose rows are central-limit-order-book quotes: touch depth is
# mandatory non-null whenever the corresponding ask is non-null.
CLOB_SOURCES = frozenset({TAPE_SOURCE_KALSHI, TAPE_SOURCE_PMUS})

# Ruling section 1D: immutable (tape_source, game_phase) freshness SLA.
FRESHNESS_TTL_MS = {
    (TAPE_SOURCE_KALSHI, "PREGAME"): 30_000,
    (TAPE_SOURCE_KALSHI, "IN_PLAY"): 5_000,
    (TAPE_SOURCE_BESTBOOK, "PREGAME"): 120_000,
    (TAPE_SOURCE_BESTBOOK, "IN_PLAY"): 15_000,
    (TAPE_SOURCE_PMUS, "PREGAME"): 30_000,
    (TAPE_SOURCE_PMUS, "IN_PLAY"): 5_000,
}

# Ruling section 1C state 1: poller considered dead past this lag.
POLLER_DEAD_TTL_MS = 180_000

HYDRATION_UNHYDRATED = "UNHYDRATED_TAPE"
HYDRATION_NO_QUOTE = "HYDRATED_NO_QUOTE"
HYDRATION_ONE_SIDED = "HYDRATED_ONE_SIDED"
HYDRATION_STALE = "HYDRATED_STALE"
HYDRATION_FRESH = "HYDRATED_FRESH"
HYDRATION_STATES = (
    HYDRATION_UNHYDRATED,
    HYDRATION_NO_QUOTE,
    HYDRATION_ONE_SIDED,
    HYDRATION_STALE,
    HYDRATION_FRESH,
)

GAME_PHASES = ("PREGAME", "IN_PLAY")

# Canonical row field order (the _finalize_row emission order). Base
# rows are stored as value tuples aligned with this order so a read is
# a dict(zip(...)) plus five dynamic-field writes.
_ROW_FIELDS = (
    "schema_version", "tape_source", "venue", "market_key",
    "venue_market_id", "event_tip_ts_utc_ms", "slate_date_et",
    "source_ts_utc_ms", "observed_ts_utc_ms",
    "poller_heartbeat_ts_utc_ms", "read_as_of_ts_utc_ms",
    "yes_bid_prob", "yes_ask_prob", "no_bid_prob", "no_ask_prob",
    "yes_ask_depth_usd", "no_ask_depth_usd", "bid_ask_spread_prob",
    "two_way_overround_prob", "is_two_sided", "hydration_status",
    "quote_age_ms", "poller_lag_ms", "freshness_ttl_ms", "is_fresh",
)
_I_MARKET_KEY = _ROW_FIELDS.index("market_key")
_I_VENUE = _ROW_FIELDS.index("venue")

_ET = ZoneInfo("America/New_York")
_MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}
_KALSHI_DATE_RE = re.compile(r"(\d{2})([A-Z]{3})(\d{2})")
_SPORT_PREFIXES = (
    ("NBA", "nba"), ("NFL", "nfl"), ("NHL", "nhl"), ("CBB", "cbb"),
    ("CFB", "cfb"), ("MLB", "mlb"), ("WNBA", "wnba"), ("UFC", "ufc"),
    ("PGA", "pga"), ("ATP", "atp"), ("WTA", "wta"),
)


# --------------------------------------------------------------------------
# Slate-date derivation
# --------------------------------------------------------------------------

def slate_date_et_from_tip_ms(event_tip_ts_utc_ms):
    """ET slate date (YYYY-MM-DD) for an official tip time in UTC ms.

    This is the ruling's canonical derivation: derived SOLELY from the
    tip timestamp converted to America/New_York. A 22:30 ET tip
    (03:30Z next-day UTC) belongs to its ET date.
    """
    dt = datetime.fromtimestamp(event_tip_ts_utc_ms / 1000.0, tz=timezone.utc)
    return dt.astimezone(_ET).strftime("%Y-%m-%d")


def _slate_date_from_kalshi_event(event_id):
    """Fallback for Kalshi rows: the tape carries no tip timestamp, so the
    date is parsed from the event ticker's own date segment (e.g.
    KXNBAGAME-26NOV29MIACLE -> 2026-11-29). Kalshi constructs that
    segment in the game's local (US) date terms. Returns None if absent.
    """
    m = _KALSHI_DATE_RE.search(event_id or "")
    if not m:
        return None
    yy, mon, dd = m.group(1), _MONTHS.get(m.group(2)), m.group(3)
    if mon is None:
        return None
    return "20%s-%02d-%s" % (yy, mon, dd)


def _sport_from_kalshi_series(series):
    s = (series or "").upper()
    if s.startswith("KX"):
        s = s[2:]
    for prefix, sport in _SPORT_PREFIXES:
        if s.startswith(prefix):
            return sport
    return s[:3].lower() if s else ""


def _line_x10(line):
    if line is None:
        return "NL"
    return str(int(round(float(line) * 10)))


def _market_key(sport, event_id, market_family, subject_id, line):
    return "|".join([
        sport or "",
        event_id or "",
        market_family or "",
        subject_id or "",
        _line_x10(line),
    ])


# --------------------------------------------------------------------------
# Hydration state machine (ruling section 1C)
# --------------------------------------------------------------------------

def _classify(observed_ms, heartbeat_ms, read_as_of_ms, source_ts_ms,
              freshness_ttl_ms, any_price, is_two_sided):
    """Five-state machine, ruling section 1C. Precedence where the
    ruling's prose overlaps: UNHYDRATED (never banked, or poller dead
    past POLLER_DEAD_TTL_MS) > NO_QUOTE (banked snapshot, genuinely
    empty book) > STALE (prior quote aged past TTL while the poller
    lives) > ONE_SIDED / FRESH. Returns (status, quote_age_ms,
    poller_lag_ms)."""
    if observed_ms is None or heartbeat_ms is None:
        return HYDRATION_UNHYDRATED, None, None
    poller_lag_ms = read_as_of_ms - heartbeat_ms
    if poller_lag_ms > POLLER_DEAD_TTL_MS:
        return HYDRATION_UNHYDRATED, None, poller_lag_ms
    ref_ts = source_ts_ms if source_ts_ms is not None else observed_ms
    quote_age_ms = read_as_of_ms - ref_ts
    if not any_price:
        return HYDRATION_NO_QUOTE, quote_age_ms, poller_lag_ms
    if quote_age_ms > freshness_ttl_ms:
        return HYDRATION_STALE, quote_age_ms, poller_lag_ms
    if not is_two_sided:
        return HYDRATION_ONE_SIDED, quote_age_ms, poller_lag_ms
    return HYDRATION_FRESH, quote_age_ms, poller_lag_ms


# --------------------------------------------------------------------------
# Per-source row adapters: raw tape row -> compact side/book records
# --------------------------------------------------------------------------

def _bestbook_identity(bb_line):
    """Derive canonical identity from a BestBook bb_line id:
    "nba:2026-12-02-SAC-PHX/player_rebounds/full/jordan poole/5.5".
    Returns (sport, event_id, market_family, subject_id, line,
    slate_date_et). The date embedded in bb_event is the game's date
    as BestBook dates it; the tape carries no tip timestamp (see
    BUILD-REPORT), so event_tip_ts_utc_ms is null for this source."""
    parts = bb_line.split("/")
    event = parts[0] if parts else ""
    sport = event.split(":", 1)[0] if ":" in event else ""
    event_id = event.split(":", 1)[1] if ":" in event else event
    market_family = ""
    if len(parts) >= 3:
        market_family = "%s/%s" % (parts[1], parts[2])
    subject = parts[-2] if len(parts) >= 2 else ""
    line = None
    if parts:
        try:
            line = float(parts[-1])
        except (TypeError, ValueError):
            line = None
    slate = event_id[:10] if len(event_id) >= 10 else None
    return sport, event_id, market_family, subject, line, slate


def _bestbook_side_record(raw):
    """One BestBook tape row = one book's ask for one side of one line.
    Returns ((venue, bb_line, side), (prob, observed_ms, source_ms)).
    Compact tuples keep the latest-map small (ruling 4B failure mode 3).
    Identity is re-derived from bb_line at materialization time."""
    bb_line = raw.get("bb_line") or ""
    observed_ms = int(round(float(raw["t"]) * 1000))
    book_ts = raw.get("book_ts")
    source_ms = int(book_ts) if book_ts is not None else None
    key = (raw.get("book") or "", bb_line, raw.get("side"))
    return key, (raw.get("prob"), observed_ms, source_ms)


def _kalshi_book_record(raw):
    """One Kalshi tape row = a full two-sided book snapshot for one ticker.

    Kalshi orderbook semantics: yes_dollars are resting YES bids,
    no_dollars are resting NO bids ([[price, usd], ...]). Therefore
    yes_ask = 1 - best(no_bid) with the best no-bid's dollars as the
    yes-ask touch depth, and symmetrically for the NO side.
    """
    tk = raw.get("tk") or ""
    ev = raw.get("ev") or (tk.rsplit("-", 1)[0] if "-" in tk else tk)
    series = raw.get("series") or (tk.split("-", 1)[0] if tk else "")
    subject = raw.get("player") or raw.get("team")
    if subject is None:
        subject = tk[len(ev) + 1:] if tk.startswith(ev + "-") else tk
    line = raw.get("floor_strike")
    ob = raw.get("ob") or {}
    yes_ladder = ob.get("yes_dollars") or []
    no_ladder = ob.get("no_dollars") or []

    def _best(ladder):
        best_price, best_usd = None, None
        for price_s, usd_s in ladder:
            p = float(price_s)
            if best_price is None or p > best_price:
                best_price, best_usd = p, float(usd_s)
        return best_price, best_usd

    yes_bid, yes_bid_usd = _best(yes_ladder)
    no_bid, no_bid_usd = _best(no_ladder)
    observed_ms = int(round(float(raw["t"]) * 1000))
    # Kalshi tape carries no upstream quote ts: source_ms is always None.
    # Tuple layout: (sport, event_id, market_family, subject_id, line,
    # slate_date_et, observed_ms, yes_bid, yes_bid_usd, no_bid, no_bid_usd)
    return tk, (
        _sport_from_kalshi_series(series), ev, series, subject or "", line,
        _slate_date_from_kalshi_event(ev), observed_ms,
        yes_bid, yes_bid_usd, no_bid, no_bid_usd,
    )


# --------------------------------------------------------------------------
# Canonical row finalization
# --------------------------------------------------------------------------

def _finalize_row(*, tape_source, venue, venue_market_id, sport, event_id,
                  market_family, subject_id, line, slate_date_et,
                  event_tip_ts_utc_ms, observed_ms, source_ms, heartbeat_ms,
                  read_as_of_ms, game_phase,
                  yes_bid, yes_ask, no_bid, no_ask,
                  yes_ask_depth, no_ask_depth):
    ttl = FRESHNESS_TTL_MS[(tape_source, game_phase)]
    is_clob = tape_source in CLOB_SOURCES
    if is_clob:
        is_two_sided = (
            yes_ask is not None and no_ask is not None
            and yes_ask_depth is not None and no_ask_depth is not None
        )
        spread = (yes_ask - yes_bid) if (yes_ask is not None and yes_bid is not None) else None
    else:
        # Sportsbook feed: no bids exist; two-sided means both asks quoted.
        # Depth stays null (spec 1B: null for non-CLOB sportsbooks).
        is_two_sided = yes_ask is not None and no_ask is not None
        spread = None
        yes_ask_depth = None
        no_ask_depth = None
    overround = None
    if yes_ask is not None and no_ask is not None:
        overround = yes_ask + no_ask - 1.0
    any_price = any(p is not None for p in (yes_bid, yes_ask, no_bid, no_ask))
    status, quote_age_ms, poller_lag_ms = _classify(
        observed_ms, heartbeat_ms, read_as_of_ms, source_ms, ttl,
        any_price, is_two_sided)
    if status == HYDRATION_UNHYDRATED:
        quote_age_ms = None  # ruling 1B: null when UNHYDRATED_TAPE
    is_fresh = status in (HYDRATION_FRESH, HYDRATION_ONE_SIDED) and (
        quote_age_ms is not None and quote_age_ms <= ttl)
    return {
        "schema_version": SCHEMA_VERSION,
        "tape_source": tape_source,
        "venue": venue,
        "market_key": _market_key(sport, event_id, market_family, subject_id, line),
        "venue_market_id": venue_market_id,
        "event_tip_ts_utc_ms": event_tip_ts_utc_ms,
        "slate_date_et": slate_date_et,
        "source_ts_utc_ms": source_ms,
        "observed_ts_utc_ms": observed_ms,
        "poller_heartbeat_ts_utc_ms": heartbeat_ms,
        "read_as_of_ts_utc_ms": read_as_of_ms,
        "yes_bid_prob": yes_bid,
        "yes_ask_prob": yes_ask,
        "no_bid_prob": no_bid,
        "no_ask_prob": no_ask,
        "yes_ask_depth_usd": yes_ask_depth,
        "no_ask_depth_usd": no_ask_depth,
        "bid_ask_spread_prob": spread,
        "two_way_overround_prob": overround,
        "is_two_sided": is_two_sided,
        "hydration_status": status,
        "quote_age_ms": quote_age_ms,
        "poller_lag_ms": poller_lag_ms,
        "freshness_ttl_ms": ttl,
        "is_fresh": is_fresh,
    }


def _canonical_from_kalshi_record(tk, rec, heartbeat_ms, read_as_of_ms,
                                  game_phase, tape_source):
    (sport, ev, series, subject, line, slate, observed_ms,
     yes_bid, yes_bid_usd, no_bid, no_bid_usd) = rec
    yes_ask = (1.0 - no_bid) if no_bid is not None else None
    no_ask = (1.0 - yes_bid) if yes_bid is not None else None
    return _finalize_row(
        tape_source=tape_source, venue="kalshi",
        venue_market_id=tk, sport=sport,
        event_id=ev, market_family=series,
        subject_id=subject, line=line,
        slate_date_et=slate, event_tip_ts_utc_ms=None,
        observed_ms=observed_ms, source_ms=None,
        heartbeat_ms=heartbeat_ms, read_as_of_ms=read_as_of_ms,
        game_phase=game_phase,
        yes_bid=yes_bid, yes_ask=yes_ask, no_bid=no_bid, no_ask=no_ask,
        yes_ask_depth=no_bid_usd, no_ask_depth=yes_bid_usd,
    )


def _canonical_from_bestbook_sides(venue, bb_line, yes_rec, no_rec,
                                   heartbeat_ms, read_as_of_ms,
                                   game_phase, tape_source):
    """yes_rec / no_rec are (prob, observed_ms, source_ms) tuples or None.
    Row timestamps are the freshest contributing side's (the quote's
    last update); source_ts is the freshest non-null side source ts."""
    sport, event_id, market_family, subject, line, slate = \
        _bestbook_identity(bb_line)
    observed_vals = [r[1] for r in (yes_rec, no_rec) if r is not None]
    source_vals = [r[2] for r in (yes_rec, no_rec)
                   if r is not None and r[2] is not None]
    return _finalize_row(
        tape_source=tape_source, venue=venue,
        venue_market_id=bb_line, sport=sport,
        event_id=event_id, market_family=market_family,
        subject_id=subject, line=line,
        slate_date_et=slate, event_tip_ts_utc_ms=None,
        observed_ms=max(observed_vals) if observed_vals else None,
        source_ms=max(source_vals) if source_vals else None,
        heartbeat_ms=heartbeat_ms, read_as_of_ms=read_as_of_ms,
        game_phase=game_phase,
        yes_bid=None,
        yes_ask=yes_rec[0] if yes_rec is not None else None,
        no_bid=None,
        no_ask=no_rec[0] if no_rec is not None else None,
        yes_ask_depth=None, no_ask_depth=None,
    )


# --------------------------------------------------------------------------
# Source index: byte-offset tailing + latest-by-market state
# --------------------------------------------------------------------------

class _SourceIndex:
    def __init__(self, path, tape_source):
        self.path = path
        self.tape_source = tape_source
        self.offset = 0
        self.raw_row_count = 0
        self.heartbeat_by_venue = {}
        # Kalshi: tk -> book record. BestBook: (venue, bb_line, side) -> side rec.
        self.latest = {}
        self._format = None  # "kalshi" | "bestbook", pinned on first row
        # Materialized canonical base rows per game_phase, built lazily
        # and invalidated whenever refresh() consumes new rows. A base
        # row is (sport, base_dict, observed_ms, source_ms, heartbeat_ms,
        # ttl_ms, any_price, is_two_sided); base_dict carries every
        # static field, and the five time-varying fields
        # (read_as_of/quote_age/poller_lag/hydration_status/is_fresh)
        # are recomputed per read from the tuple. This is what keeps
        # repeat reads at dict-copy cost instead of full re-derivation.
        self._base_cache = {}
        self._base_key_set = set()

    def _ingest(self, raw):
        if "bb_line" in raw:
            fmt = "bestbook"
        elif "ob" in raw:
            fmt = "kalshi"
        else:
            return  # not a quote row; not counted, not indexed
        if self._format is None:
            self._format = fmt
        if fmt != self._format:
            return  # mixed-format file: keep the pinned format only
        self.raw_row_count += 1
        if fmt == "kalshi":
            tk, rec = _kalshi_book_record(raw)
            prev = self.latest.get(tk)
            if prev is None or rec[6] >= prev[6]:
                self.latest[tk] = rec
            venue = "kalshi"
            obs = rec[6]
        else:
            key, rec = _bestbook_side_record(raw)
            prev = self.latest.get(key)
            if prev is None or rec[1] >= prev[1]:
                self.latest[key] = rec
            venue = key[0]
            obs = rec[1]
        if obs > self.heartbeat_by_venue.get(venue, -1):
            self.heartbeat_by_venue[venue] = obs

    def refresh(self):
        """Consume only bytes appended since the last refresh.

        Byte-offset tailing: a trailing partial line (writer mid-append)
        is held back, never parsed. If the file shrank (rotation), the
        index resets and rescans from byte 0. Returns rows consumed.
        """
        try:
            size = os.path.getsize(self.path)
        except OSError:
            return 0
        if size < self.offset:
            self.offset = 0
            self.latest.clear()
            self.heartbeat_by_venue.clear()
            self.raw_row_count = 0
            self._format = None
            self._base_cache.clear()
            self._base_key_set = set()
        if size == self.offset:
            return 0
        consumed_before = self.raw_row_count
        # Stream line by line from the saved offset: memory stays
        # bounded by the largest single line, never by the file size.
        # A trailing line without "\n" is a writer mid-append: it is
        # NOT consumed (offset does not advance past it) and is picked
        # up once completed.
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            for line in f:
                if not line.endswith(b"\n"):
                    break
                self.offset += len(line)
                if not line.strip():
                    continue
                try:
                    raw = json.loads(line)
                except ValueError:
                    continue  # torn/corrupt line: skipped, never fatal
                if isinstance(raw, dict):
                    self._ingest(raw)
        consumed = self.raw_row_count - consumed_before
        if consumed:
            self._base_cache.clear()
        return consumed

    def base_rows(self, game_phase):
        """Canonical base rows for the latest map (see __init__ note).
        Each entry: (sport, values_tuple, observed_ms, source_ms,
        heartbeat_ms, ttl_ms, any_price, is_two_sided) with
        values_tuple aligned to _ROW_FIELDS. any_price / is_two_sided
        are recovered from the built row so per-read classification
        matches a from-scratch finalize. Also (re)builds the cached
        market-key set used for header distinct counts."""
        cached = self._base_cache.get(game_phase)
        if cached is not None:
            return cached
        out = []
        key_set = set()
        if self._format == "kalshi":
            hb = self.heartbeat_by_venue.get("kalshi")
            for tk, rec in self.latest.items():
                row = _canonical_from_kalshi_record(
                    tk, rec, hb, rec[6], game_phase, self.tape_source)
                any_price = any(row[k] is not None for k in (
                    "yes_bid_prob", "yes_ask_prob",
                    "no_bid_prob", "no_ask_prob"))
                key_set.add(row["market_key"])
                out.append((rec[0],
                            tuple(row[f] for f in _ROW_FIELDS),
                            rec[6], None, hb,
                            row["freshness_ttl_ms"], any_price,
                            row["is_two_sided"]))
        elif self._format == "bestbook":
            grouped = {}
            for (venue, bb_line, side), rec in self.latest.items():
                grouped.setdefault((venue, bb_line), {})[side] = rec
            for (venue, bb_line), sides in grouped.items():
                yes, no = sides.get("yes"), sides.get("no")
                ref = yes if yes is not None else no
                row = _canonical_from_bestbook_sides(
                    venue, bb_line, yes, no,
                    self.heartbeat_by_venue.get(venue), ref[1],
                    game_phase, self.tape_source)
                sport = row["market_key"].split("|", 1)[0]
                any_price = (row["yes_ask_prob"] is not None
                             or row["no_ask_prob"] is not None)
                source_vals = [r[2] for r in (yes, no)
                               if r is not None and r[2] is not None]
                key_set.add(row["market_key"])
                out.append((sport,
                            tuple(row[f] for f in _ROW_FIELDS),
                            row["observed_ts_utc_ms"],
                            max(source_vals) if source_vals else None,
                            self.heartbeat_by_venue.get(venue),
                            row["freshness_ttl_ms"], any_price,
                            row["is_two_sided"]))
        self._base_cache[game_phase] = out
        self._base_key_set = key_set
        return out


# --------------------------------------------------------------------------
# Public reader
# --------------------------------------------------------------------------

class TapeReader:
    """Read-only canonical view over one or more banked quote tapes.

    Usage:
        r = TapeReader()
        r.add_source("/path/bestbook_books.jsonl", "BESTBOOK_NORM_27")
        r.add_source("/path/kalshi_books.jsonl", "KALSHI_BOOKS")
        r.refresh()
        header, rows = r.iter_latest_by_market(int(time.time() * 1000))
    """

    def __init__(self):
        self._sources = []

    def add_source(self, path, tape_source):
        if tape_source not in TAPE_SOURCES:
            raise ValueError("unknown tape_source: %r" % (tape_source,))
        if tape_source == TAPE_SOURCE_PMUS:
            raise ValueError(
                "PMUS_BOOKS is in the tape.v1 contract (enum + TTLs) but "
                "no PMUS tape file exists on this VM to adapt; refusing "
                "to guess a format.")
        idx = _SourceIndex(path, tape_source)
        self._sources.append(idx)
        return idx

    def refresh(self):
        """Tail every registered source. Returns total rows consumed."""
        return sum(idx.refresh() for idx in self._sources)

    # -- latest state ------------------------------------------------------

    def iter_latest_by_market(self, as_of_ts_utc_ms, tape_source=None,
                              sport=None, game_phase="PREGAME",
                              catalog=None):
        """Deduplicated current state as of the evaluation clock.

        Returns (header, rows): header is the TapeSliceHeader dict;
        rows are CanonicalQuoteRow dicts. `as_of_ts_utc_ms` is the
        evaluation clock stamped on every row (read_as_of) and used for
        all age/freshness math. The latest map holds the freshest banked
        state per market; historical reconstruction is iter_events' job.

        `catalog`: optional iterable of dicts with keys tape_source,
        venue, market_key, venue_market_id (plus optional sport,
        event_id, market_family, subject_id, line, slate_date_et,
        event_tip_ts_utc_ms). Catalog markets with no banked snapshot
        are emitted as UNHYDRATED_TAPE rows — this is how "market exists
        but the poller never banked it" becomes representable.
        """
        if game_phase not in GAME_PHASES:
            raise ValueError("game_phase must be one of %r" % (GAME_PHASES,))
        rows = []
        raw_total = 0
        heartbeats = {}
        seen_keys = set() if catalog else None
        key_sets = []
        as_of = as_of_ts_utc_ms
        for idx in self._sources:
            if tape_source is not None and idx.tape_source != tape_source:
                continue
            raw_total += idx.raw_row_count
            for venue, hb in idx.heartbeat_by_venue.items():
                if hb > heartbeats.get(venue, -1):
                    heartbeats[venue] = hb
            bases = idx.base_rows(game_phase)
            if sport is None and not catalog:
                key_sets.append(idx._base_key_set)
            for (rsport, values, obs, src, hb, ttl, any_price,
                 two_sided) in bases:
                if sport is not None and rsport != sport:
                    continue
                # Five-state classification, inlined (== _classify).
                if obs is None or hb is None:
                    status = HYDRATION_UNHYDRATED
                    quote_age_ms = None
                    poller_lag_ms = None
                else:
                    poller_lag_ms = as_of - hb
                    if poller_lag_ms > POLLER_DEAD_TTL_MS:
                        status = HYDRATION_UNHYDRATED
                        quote_age_ms = None
                    else:
                        quote_age_ms = as_of - (src if src is not None else obs)
                        if not any_price:
                            status = HYDRATION_NO_QUOTE
                        elif quote_age_ms > ttl:
                            status = HYDRATION_STALE
                        elif not two_sided:
                            status = HYDRATION_ONE_SIDED
                        else:
                            status = HYDRATION_FRESH
                row = dict(zip(_ROW_FIELDS, values))
                row["read_as_of_ts_utc_ms"] = as_of
                row["poller_heartbeat_ts_utc_ms"] = hb
                row["quote_age_ms"] = quote_age_ms
                row["poller_lag_ms"] = poller_lag_ms
                row["hydration_status"] = status
                row["is_fresh"] = status in (
                    HYDRATION_FRESH, HYDRATION_ONE_SIDED) and (
                    quote_age_ms is not None and quote_age_ms <= ttl)
                rows.append(row)
                if seen_keys is not None:
                    seen_keys.add((idx.tape_source, row["venue"],
                                   row["market_key"]))
        if catalog:
            for entry in catalog:
                key = (entry["tape_source"], entry["venue"], entry["market_key"])
                if key in seen_keys:
                    continue
                if tape_source is not None and entry["tape_source"] != tape_source:
                    continue
                hb = heartbeats.get(entry["venue"])
                row = _finalize_row(
                    tape_source=entry["tape_source"], venue=entry["venue"],
                    venue_market_id=entry.get("venue_market_id"),
                    sport=entry.get("sport", ""), event_id=entry.get("event_id", ""),
                    market_family=entry.get("market_family", ""),
                    subject_id=entry.get("subject_id", ""),
                    line=entry.get("line"),
                    slate_date_et=entry.get("slate_date_et"),
                    event_tip_ts_utc_ms=entry.get("event_tip_ts_utc_ms"),
                    observed_ms=None, source_ms=None, heartbeat_ms=hb,
                    read_as_of_ms=as_of_ts_utc_ms, game_phase=game_phase,
                    yes_bid=None, yes_ask=None, no_bid=None, no_ask=None,
                    yes_ask_depth=None, no_ask_depth=None)
                rows.append(row)
        if key_sets and sport is None and not catalog:
            if len(key_sets) == 1:
                distinct = len(key_sets[0])
            else:
                distinct = len(set().union(*key_sets))
        else:
            distinct = len({r["market_key"] for r in rows})
        header = {
            "raw_row_count": raw_total,
            "distinct_market_key_count": distinct,
            "poller_heartbeat_by_venue_ms": dict(heartbeats),
            "read_as_of_ts_utc_ms": as_of_ts_utc_ms,
        }
        return header, rows

    # -- append-stream replay ----------------------------------------------

    def iter_events(self, tape_source=None, since_ts_utc_ms=None,
                    until_ts_utc_ms=None, game_phase="PREGAME"):
        """Replay a tape from byte 0 in file order, one canonical row
        per source row (BestBook: single-side event rows; Kalshi: full
        book rows). Hydration is evaluated against the running poller
        heartbeat at each event's own observed time, so replay is
        deterministic: same file, same output, every run.
        """
        for idx in self._sources:
            if tape_source is not None and idx.tape_source != tape_source:
                continue
            heartbeats = {}
            with open(idx.path, "rb") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        raw = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(raw, dict):
                        continue
                    if "bb_line" in raw:
                        if idx.tape_source != TAPE_SOURCE_BESTBOOK:
                            continue
                        (venue, bb_line, side), rec = _bestbook_side_record(raw)
                        obs = rec[1]
                        if since_ts_utc_ms is not None and obs < since_ts_utc_ms:
                            continue
                        if until_ts_utc_ms is not None and obs > until_ts_utc_ms:
                            continue
                        if obs > heartbeats.get(venue, -1):
                            heartbeats[venue] = obs
                        yes = rec if side == "yes" else None
                        no = rec if side == "no" else None
                        yield _canonical_from_bestbook_sides(
                            venue, bb_line, yes, no,
                            heartbeats.get(venue), obs,
                            game_phase, idx.tape_source)
                    elif "ob" in raw:
                        if idx.tape_source != TAPE_SOURCE_KALSHI:
                            continue
                        tk, rec = _kalshi_book_record(raw)
                        obs = rec[6]
                        if since_ts_utc_ms is not None and obs < since_ts_utc_ms:
                            continue
                        if until_ts_utc_ms is not None and obs > until_ts_utc_ms:
                            continue
                        if obs > heartbeats.get("kalshi", -1):
                            heartbeats["kalshi"] = obs
                        yield _canonical_from_kalshi_record(
                            tk, rec, heartbeats.get("kalshi"), obs,
                            game_phase, idx.tape_source)


# --------------------------------------------------------------------------
# CLI (used by the Raw-Tape Sentinel via subprocess; no shared imports)
# --------------------------------------------------------------------------

def _cli(argv):
    import argparse

    p = argparse.ArgumentParser(prog="tape_reader")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("count")
    c.add_argument("--path", required=True)
    c.add_argument("--source", required=True, choices=list(TAPE_SOURCES))
    c.add_argument("--as-of-ms", type=int, default=None)
    args = p.parse_args(argv)
    if args.cmd == "count":
        import time
        r = TapeReader()
        r.add_source(args.path, args.source)
        r.refresh()
        as_of = args.as_of_ms or int(time.time() * 1000)
        header, _rows = r.iter_latest_by_market(as_of, tape_source=args.source)
        print(json.dumps(header, sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    import sys
    sys.exit(_cli(sys.argv[1:]))
