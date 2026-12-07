#!/usr/bin/env python3
"""Incremental byte-offset cursor over the normalized BestBook tape
(OPS-64 lever L2, Dec 6, 2026).

The panel loaders (witness.load_bestbook_panel,
verification.build_panel_snapshots) used to re-read, re-decode, and
re-parse the last TAIL_BYTES of the tape on every call: ~0.55 s of the
~0.9 s load in raw scan+parse alone (OPS-63 K1 profile), paid once per
desk cycle per firing candidate. The tape is append-only and
change-only, so a cursor is exact, not approximate: this module caches
the parsed candidate rows (the ones passing the loaders' own
substring + JSON + market pre-filters) keyed by their byte offset,
and on each call parses only the bytes appended since the last call.

Behavior identity with the legacy full tail scan, by construction:
  - rows are returned in file order, exactly the rows the legacy
    splitlines() loop would have parsed out of the current tail
    window (same substring needles, same json.loads, same market
    check; every downstream filter — period, game resolution,
    staleness, dedupe, pairing — still runs per call in the loaders,
    untouched);
  - the sliding window is honored by evicting cached rows whose
    offset is before the current window start (the legacy scan sees
    the row straddling the window start only as an unparseable
    partial line, which its json.loads rejects — the same net row
    set);
  - a final line fragment that is not newline-terminated and does
    not parse as a complete JSON object is NOT consumed: its offset
    is held and retried on the next call, so a torn mid-write line
    is never half-read (the legacy scan likewise fails its parse);
    a fragment that DOES parse is a complete object missing only
    its newline (a proper prefix of a JSON object that parses is
    the whole object), and is consumed;
  - file identity is (st_dev, st_ino, size): an inode change (the
    writer's roll-by-rename) or a size shrink forces a full rebuild
    through the same code path as a first call.

Kill switch: BEEZY_TAPE_CURSOR=0 makes rows() raise CursorDisabled;
the loaders catch it and fall back to the legacy full tail scan, so
the pre-OPS-64 code path remains one env var away.

Roll-rebuild seeding (OPS-100, Dec 7, 2026): the tape is logically
one append-only stream split across segments by the writer's
roll-by-rename; the live segment is only the newest piece. A rebuild
used to read only the live segment's tail window, so for the first
tail_bytes of every segment the panel silently lost every pair the
previous segment held (OPS-98 burst 1: a roll 50 s before a cycle
wiped the panel for a whole game). On any rebuild where the live
segment is smaller than the tail window, the cursor now seeds its
row set from the newest roll archive's tail (chaining to older
archives if a segment is smaller than the deficit), restoring the
logical stream's tail window: seed rows are exactly the rows the
legacy scan would have parsed out of that window had the stream
never rolled, run through the same substring + JSON + market
pre-filters, and every downstream loader filter (staleness,
latest-per-key, pairing, simultaneity) applies to them unchanged.
Seeding restores what the tape held; it admits nothing the loaders'
own rules would reject. Seed rows carry their distance to the
stream's end and are evicted as the live segment grows past them,
so the seed is fully gone once the live segment alone fills the
window. Any seeding failure (missing/corrupt archive) degrades to
the pre-OPS-100 no-seed rebuild and is counted in stats; rows()
never breaks because seeding failed. Kill switch:
BEEZY_TAPE_SEED=0 disables seeding alone.

Stdlib only. One cursor per (path, market, tail_bytes) is kept in a
module-level registry; processes that call the loaders repeatedly
(the desk, family_shadow) hold the cache across cycles. Memory is
bounded by the tail window's candidate rows for one market.
"""
from __future__ import annotations

import gzip
import json
import os
from pathlib import Path


class CursorDisabled(Exception):
    pass


def _disabled() -> bool:
    return os.environ.get("BEEZY_TAPE_CURSOR", "1") == "0"


def _seeding_disabled() -> bool:
    return os.environ.get("BEEZY_TAPE_SEED", "1") == "0"


class TailCursor:
    """Parsed-row cache over the tail window of one append-only
    JSONL tape, for one market pre-filter."""

    def __init__(self, path: Path, market: str, tail_bytes: int,
                 needles: tuple[bytes, ...]):
        self.path = Path(path)
        self.market = market
        self.tail_bytes = int(tail_bytes)
        self.needles = needles
        self._dev: int | None = None
        self._ino: int | None = None
        self._end: int = 0            # next byte offset to read
        self._rows: dict[int, dict] = {}   # line-start offset -> row
        # Roll-rebuild seed (OPS-100): rows parsed from roll-archive
        # tails, as (distance from the row's line start to the end
        # of the logical stream at seed time, row), in stream order.
        self._seed: list[tuple[int, dict]] = []
        self._seed_live_size: int = 0   # live size when seeded
        self._seed_from: list[str] = []  # archive names used
        self.stats = {"rebuilds": 0, "appends": 0,
                      "bytes_read": 0, "rows_parsed": 0,
                      "seeds": 0, "seed_failures": 0}

    # -- internals ----------------------------------------------------
    def _ingest(self, chunk: bytes, base: int) -> int:
        """Parse complete lines out of chunk (which starts at byte
        offset base). Returns the offset just past the last consumed
        byte. A trailing fragment that is not newline-terminated and
        does not parse as a complete JSON object is NOT consumed:
        its start offset is returned, so the next call re-reads it
        once the writer completes it (the legacy scan likewise fails
        its parse on every call until then). A fragment that does
        parse is a complete object missing only its newline and is
        consumed."""
        pos = 0
        n = len(chunk)
        while pos < n:
            nl = chunk.find(b"\n", pos)
            if nl == -1:
                frag = chunk[pos:]
                if not frag.strip():
                    return base + n
                line = frag.decode("utf-8", "ignore")
                row = self._parse_line(line)
                if row is not None:
                    self._rows[base + pos] = row
                    return base + n
                return base + pos
            raw = chunk[pos:nl]
            if raw.strip():
                line = raw.decode("utf-8", "ignore")
                row = self._parse_line(line)
                if row is not None:
                    self._rows[base + pos] = row
            pos = nl + 1
        return base + n

    def _parse_line(self, line: str) -> dict | None:
        for nd in self.needles:
            if nd.decode("ascii") not in line:
                return None
        if self.market not in line:
            return None
        try:
            r = json.loads(line)
        except Exception:
            return None
        if not isinstance(r, dict) or r.get("market") != self.market:
            return None
        self.stats["rows_parsed"] += 1
        return r

    def _rebuild(self, size: int, window_start: int) -> None:
        self._rows = {}
        self._seed = []
        self._seed_from = []
        with open(self.path, "rb") as f:
            f.seek(window_start)
            chunk = f.read()
        self.stats["bytes_read"] += len(chunk)
        self._end = self._ingest(chunk, window_start)
        self.stats["rebuilds"] += 1
        self._build_seed(size)

    # -- roll-rebuild seeding (OPS-100) -------------------------------
    def _find_archives(self) -> list[Path]:
        """Roll archives for this tape, oldest first. The writer
        names them <tape>.<ISO-ts>.jsonl.gz, so name order is
        chronological."""
        try:
            sibs = [p for p in self.path.parent.iterdir()
                    if p.name.startswith(self.path.name + ".")
                    and p.name.endswith(".jsonl.gz")]
        except OSError:
            return []
        return sorted(sibs, key=lambda p: p.name)

    @staticmethod
    def _archive_tail(archive: Path, keep: int) -> tuple[bytes, int]:
        """(last `keep` decompressed bytes, total decompressed size)
        of a .jsonl.gz roll archive, streamed so memory stays
        bounded by `keep` plus one chunk."""
        buf = bytearray()
        total = 0
        with gzip.open(archive, "rb") as f:
            while True:
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                buf += chunk
                if len(buf) > keep:
                    del buf[: len(buf) - keep]
        return bytes(buf), total

    def _scan_seed_rows(self, chunk: bytes, base: int) -> list[tuple[int, dict]]:
        """(line-start offset, row) pairs parsed out of a closed
        archive tail chunk, with the same pre-filters as _ingest.
        Archives never grow, so a trailing fragment is final: it is
        kept only if it parses as a complete object, exactly the
        live path's rule for a parseable fragment."""
        out: list[tuple[int, dict]] = []
        pos = 0
        n = len(chunk)
        while pos < n:
            nl = chunk.find(b"\n", pos)
            end = n if nl == -1 else nl
            raw = chunk[pos:end]
            if raw.strip():
                row = self._parse_line(raw.decode("utf-8", "ignore"))
                if row is not None:
                    out.append((base + pos, row))
            if nl == -1:
                break
            pos = nl + 1
        return out

    def _build_seed(self, live_size: int) -> None:
        """Seed the row set from roll-archive tails when the live
        segment alone does not fill the tail window. Distances are
        measured to the end of the logical stream (archives + live
        segment) as it stands at seed time; rows() grows them by
        the live segment's growth since."""
        self._seed = []
        self._seed_from = []
        self._seed_live_size = live_size
        if _seeding_disabled() or live_size >= self.tail_bytes:
            return
        try:
            deficit = self.tail_bytes - live_size
            archives = self._find_archives()
            if not archives:
                return
            segments: list[tuple[bytes, int, int]] = []  # newest first
            trailing = live_size  # bytes after the archive being read
            remaining = deficit
            for archive in reversed(archives):
                if remaining <= 0:
                    break
                tail, total = self._archive_tail(archive, remaining)
                segments.append((tail, total, trailing))
                trailing += total
                remaining -= total
            seeded: list[tuple[int, dict]] = []
            for tail, total, after in reversed(segments):
                base = total - len(tail)
                for off, row in self._scan_seed_rows(tail, base):
                    seeded.append((total - off + after, row))
            self._seed = seeded
            used = list(reversed(archives))[:len(segments)]
            self._seed_from = [a.name for a in reversed(used)]
            self.stats["seeds"] += 1
        except Exception:
            self._seed = []
            self._seed_from = []
            self.stats["seed_failures"] += 1

    # -- public -------------------------------------------------------
    def rows(self) -> list[dict]:
        """The parsed candidate rows inside the current tail window,
        in file order — the same row sequence the legacy full scan
        would feed the loader's per-row logic."""
        if _disabled():
            raise CursorDisabled
        st = self.path.stat()
        size = st.st_size
        window_start = max(0, size - self.tail_bytes)
        if (self._ino != st.st_ino or self._dev != st.st_dev
                or size < self._end):
            self._dev, self._ino = st.st_dev, st.st_ino
            self._rebuild(size, window_start)
        elif size > self._end:
            with open(self.path, "rb") as f:
                f.seek(self._end)
                chunk = f.read()
            self.stats["bytes_read"] += len(chunk)
            self._end = self._ingest(chunk, self._end)
            self.stats["appends"] += 1
        if self._rows:
            stale = [o for o in self._rows if o < window_start]
            for o in stale:
                del self._rows[o]
        if self._seed:
            growth = size - self._seed_live_size
            self._seed = [(d, r) for (d, r) in self._seed
                          if d + growth <= self.tail_bytes]
            if not self._seed:
                self._seed_from = []
        return ([r for (_d, r) in self._seed]
                + [self._rows[o] for o in sorted(self._rows)])

    def snapshot(self) -> dict:
        """Point-in-time cursor state for the desk's per-cycle
        panel log (OPS-100): where the cursor sits relative to the
        tape file, what it holds (live rows + seeded rows), and its
        cumulative counters. This is the instrument that makes a
        panel-versus-tape divergence diagnosable while the process
        is alive: end_offset vs file_size is the byte lag, and the
        seed fields name exactly which archives the panel view was
        restored from after a roll."""
        try:
            size: int | None = self.path.stat().st_size
        except OSError:
            size = None
        return {
            "path": str(self.path),
            "market": self.market,
            "tail_bytes": self.tail_bytes,
            "file_size": size,
            "end_offset": self._end,
            "lag_bytes": (size - self._end) if size is not None else None,
            "cached_rows": len(self._rows),
            "seed_rows": len(self._seed),
            "seeded_from": list(self._seed_from),
            "stats": dict(self.stats),
        }


_registry: dict[tuple, TailCursor] = {}


def get_cursor(path: Path, market: str, tail_bytes: int,
               needles: tuple[bytes, ...]) -> TailCursor:
    key = (str(path), market, int(tail_bytes), needles)
    cur = _registry.get(key)
    if cur is None:
        cur = TailCursor(path, market, tail_bytes, needles)
        _registry[key] = cur
    return cur


def snapshot(path: Path, market: str, tail_bytes: int,
             needles: tuple[bytes, ...]) -> dict | None:
    """The registered cursor's snapshot for a loader key, or None
    when no cursor exists for it (never creates one)."""
    cur = _registry.get((str(path), market, int(tail_bytes), needles))
    return cur.snapshot() if cur is not None else None


def legacy_tail_rows(path: Path, tail_bytes: int) -> list[str]:
    """The pre-OPS-64 scan, kept as the loaders' fallback: read the
    tail window and return its decoded lines."""
    st = Path(path).stat()
    with open(path, "rb") as f:
        f.seek(max(0, st.st_size - int(tail_bytes)))
        return f.read().decode("utf-8", "ignore").splitlines()
