"""
mak02-participation/admission.py -- conservative admission filter and deadline event queue.

Filters provably dead NBA RFQs before they occupy the bounded main-loop queue while
preserving a deterministic audit sample (AUDIT_SAMPLE_RATE) that flows all the way through
the frozen Engine so false exclusions can be detected continuously.
"""

from __future__ import annotations

import hashlib
import heapq
import queue
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable

import candidate as cand

AUDIT_SAMPLE_RATE = 0.01
_TIMING_EPS_SEC = 1e-6


def audit_sample_selected(rfq_id: str, rate: float = AUDIT_SAMPLE_RATE) -> bool:
    """Deterministic hash-based audit selection for a given `rfq_id`."""
    if rate <= 0.0:
        return False
    if rate >= 1.0:
        return True
    digest = hashlib.sha256(rfq_id.encode("utf-8")).digest()
    frac = int.from_bytes(digest[:8], "big") / float(1 << 64)
    return frac < rate


class GameScheduleCache:
    """Thread-safe published snapshot mapping `market_ticker -> (game_key, start_ts)`."""

    def __init__(self, initial: dict[str, tuple[str, float]] | None = None):
        self._lock = threading.Lock()
        self._snapshot: dict[str, tuple[str, float]] = dict(initial) if initial else {}

    def update(self, mapping: dict[str, tuple[str, float]]) -> None:
        """Atomically replace the published schedule snapshot with a copy of `mapping`."""
        snap = dict(mapping)
        with self._lock:
            self._snapshot = snap

    def lookup(self, ticker: str) -> tuple[str, float] | None:
        """Return `(game_key, start_ts)` for `ticker`, or `None` if unknown."""
        snap = self._snapshot
        return snap.get(ticker)

    def __len__(self) -> int:
        return len(self._snapshot)


@dataclass(frozen=True)
class AdmissionVerdict:
    """Result of conservative pre-queue admission classification for one NBA RFQ."""

    action: str                      # 'admit' | 'exclude'
    exclude_reason: str | None       # None | 'same_game' | 'timing_dead'
    klass: int                       # 0 | 1
    sort_key: float
    deadline: float | None
    earliest_start: float | None
    resolved: bool


def classify_admission(
    legs: list[dict],
    cache: GameScheduleCache | None,
    receipt_ts: float,
    cfg: cand.CandidateConfig,
) -> AdmissionVerdict:
    """Conservatively classify an NBA RFQ for admission and queue scheduling.

    Never excludes on partial information:
      1. Same-game proof A: duplicate non-empty `event_ticker` across legs.
      2. Same-game proof B: duplicate `game_key` among resolved legs (even if
         other legs remain unresolved).
      3. Timing proof: only when `legs` is non-empty and EVERY leg resolves,
         exclude if `(earliest_start - receipt_ts) < cfg.timing_min_minutes * 60 - 1e-6`.
      4. Otherwise admit:
         - All resolved: `klass=1` with window-open sort key if arriving before
           `cfg.timing_max_minutes * 60` out; else `klass=0` sorted by deadline.
         - Unresolved or empty: `klass=0`, `sort_key=receipt_ts`, `deadline=None`,
           `resolved=False`.
    """
    seen_events: set[str] = set()
    for leg in legs:
        ev = leg.get("event_ticker") or ""
        if ev:
            if ev in seen_events:
                return AdmissionVerdict(
                    action="exclude",
                    exclude_reason="same_game",
                    klass=0,
                    sort_key=receipt_ts,
                    deadline=None,
                    earliest_start=None,
                    resolved=False,
                )
            seen_events.add(ev)

    if cache is None or not legs:
        return AdmissionVerdict(
            action="admit",
            exclude_reason=None,
            klass=0,
            sort_key=receipt_ts,
            deadline=None,
            earliest_start=None,
            resolved=False,
        )

    resolved_keys: list[str] = []
    starts: list[float] = []
    all_resolved = True
    for leg in legs:
        tk = leg.get("market_ticker") or ""
        hit = cache.lookup(tk) if tk else None
        if hit is None:
            all_resolved = False
            continue
        gk, start_ts = hit
        resolved_keys.append(gk)
        starts.append(float(start_ts))

    if len(resolved_keys) != len(set(resolved_keys)):
        earliest = min(starts) if (all_resolved and starts) else None
        return AdmissionVerdict(
            action="exclude",
            exclude_reason="same_game",
            klass=0,
            sort_key=receipt_ts,
            deadline=None,
            earliest_start=earliest,
            resolved=all_resolved,
        )

    if not all_resolved:
        return AdmissionVerdict(
            action="admit",
            exclude_reason=None,
            klass=0,
            sort_key=receipt_ts,
            deadline=None,
            earliest_start=None,
            resolved=False,
        )

    earliest_start = min(starts)
    min_sec = cfg.timing_min_minutes * 60.0
    max_sec = cfg.timing_max_minutes * 60.0
    deadline = earliest_start - min_sec
    remaining = earliest_start - receipt_ts

    if remaining < min_sec - _TIMING_EPS_SEC:
        return AdmissionVerdict(
            action="exclude",
            exclude_reason="timing_dead",
            klass=0,
            sort_key=receipt_ts,
            deadline=deadline,
            earliest_start=earliest_start,
            resolved=True,
        )

    if remaining > max_sec:
        return AdmissionVerdict(
            action="admit",
            exclude_reason=None,
            klass=1,
            sort_key=earliest_start - max_sec,
            deadline=deadline,
            earliest_start=earliest_start,
            resolved=True,
        )

    return AdmissionVerdict(
        action="admit",
        exclude_reason=None,
        klass=0,
        sort_key=deadline,
        deadline=deadline,
        earliest_start=earliest_start,
        resolved=True,
    )


class DeadlineEventQueue:
    """Thread-safe bounded priority queue with lifecycle priority and deadline shedding.

    Lifecycle items live in a FIFO deque and are always returned before any RFQ item.
    RFQ items are ordered by `(klass, sort_key, seq)` in a min-heap. When popping an
    RFQ whose deadline has passed (`clock() > deadline`), non-sampled items are
    discarded and counted in `expired_shed`; sampled items are always returned.
    """

    def __init__(
        self,
        maxsize: int = 20_000,
        clock: Callable[[], float] = time.time,
        freshness_bound_s: float | None = None,
    ):
        self.maxsize = int(maxsize)
        self._clock = clock
        self._freshness_bound_s = freshness_bound_s
        self._cond = threading.Condition()
        self._lifecycle: deque[tuple] = deque()
        self._heap: list[tuple] = []
        self._seq = 0
        self._expired_shed = 0
        self._stale_shed = 0
        self._stale_records: deque[dict] = deque(maxlen=200_000)

    def _size_locked(self) -> int:
        return len(self._lifecycle) + len(self._heap)

    def _wait_for_space_locked(self, timeout: float) -> bool:
        if self.maxsize <= 0 or self._size_locked() < self.maxsize:
            return True
        if timeout <= 0.0:
            return False
        end = time.monotonic() + timeout
        while self._size_locked() >= self.maxsize:
            remaining = end - time.monotonic()
            if remaining <= 0.0:
                return False
            self._cond.wait(timeout=remaining)
        return True

    def put_lifecycle(self, item: tuple, timeout: float | None = None) -> bool:
        """Enqueue a lifecycle item `(typ, msg, ts)` with FIFO priority over RFQs."""
        wait_s = 0.0 if timeout is None else float(timeout)
        with self._cond:
            if not self._wait_for_space_locked(wait_s):
                return False
            self._lifecycle.append(item)
            self._cond.notify()
            return True

    def put_rfq(
        self,
        item: tuple,
        *,
        klass: int,
        sort_key: float,
        deadline: float | None,
        sampled: bool,
        would_exclude: str | None = None,
        earliest_start: float | None = None,
        timeout: float = 0.0,
    ) -> bool:
        """Enqueue an RFQ item `(typ, msg, ts)` ordered by `(klass, sort_key, seq)`."""
        wait_s = 0.0 if timeout is None else float(timeout)
        meta = {
            "deadline": deadline,
            "sampled": bool(sampled),
            "would_exclude": would_exclude,
            "earliest_start": earliest_start,
        }
        with self._cond:
            if not self._wait_for_space_locked(wait_s):
                return False
            self._seq += 1
            heapq.heappush(self._heap, (klass, sort_key, self._seq, item, meta))
            self._cond.notify()
            return True

    def _pop_next_locked(self) -> tuple | None:
        if self._lifecycle:
            typ, msg, ts = self._lifecycle.popleft()
            self._cond.notify_all()
            return (typ, msg, ts, {})
        shed_any = False
        while self._heap:
            klass, _sort_key, _seq, item, meta = heapq.heappop(self._heap)
            deadline = meta["deadline"]
            if deadline is not None and not meta["sampled"] and self._clock() > deadline:
                self._expired_shed += 1
                shed_any = True
                continue
            if self._freshness_bound_s is not None and klass == 0:
                # Staleness is a property of the venue clock, not of filter correctness;
                # audit visibility is preserved because every shed is recorded to the
                # funnel with its audit_sample flag.
                shed_ts = self._clock()
                _typ, msg, ts = item
                age = shed_ts - ts
                if age > self._freshness_bound_s:
                    self._stale_shed += 1
                    rfq_id = (
                        str(msg.get("id") or msg.get("rfq_id") or "")
                        if isinstance(msg, dict)
                        else ""
                    )
                    self._stale_records.append({
                        "rfq_id": rfq_id,
                        "receipt_ts": ts,
                        "shed_ts": shed_ts,
                        "age_s": age,
                        "sampled": bool(meta["sampled"]),
                    })
                    shed_any = True
                    continue
            self._cond.notify_all()
            typ, msg, ts = item
            return (typ, msg, ts, meta)
        if shed_any:
            self._cond.notify_all()
        return None

    def get(self, timeout: float | None = None) -> tuple:
        """Return `(typ, msg, ts, meta)`, shedding expired non-sampled RFQ items."""
        with self._cond:
            out = self._pop_next_locked()
            if out is not None:
                return out
            if timeout is not None and timeout <= 0.0:
                raise queue.Empty
            end = None if timeout is None else (time.monotonic() + float(timeout))
            while True:
                if end is None:
                    self._cond.wait()
                else:
                    remaining = end - time.monotonic()
                    if remaining <= 0.0:
                        raise queue.Empty
                    self._cond.wait(timeout=remaining)
                out = self._pop_next_locked()
                if out is not None:
                    return out

    def qsize(self) -> int:
        with self._cond:
            return self._size_locked()

    @property
    def expired_shed(self) -> int:
        with self._cond:
            return self._expired_shed

    @property
    def stale_shed(self) -> int:
        with self._cond:
            return self._stale_shed

    def drain_stale_records(self) -> list[dict]:
        """Return all recorded freshness-shed items and clear the buffer."""
        with self._cond:
            records = list(self._stale_records)
            self._stale_records.clear()
            return records
