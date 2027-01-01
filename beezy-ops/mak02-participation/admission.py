"""
mak02-participation/admission.py -- conservative admission filter and deadline event queue.

Filters provably dead NBA RFQs before they occupy the bounded main-loop queue while
preserving a deterministic audit sample (AUDIT_SAMPLE_RATE) that flows all the way through
the frozen Engine so false exclusions can be detected continuously.
"""

from __future__ import annotations

import hashlib
import heapq
import math
import queue
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

import candidate as cand

AUDIT_SAMPLE_RATE = 0.01
_TIMING_EPS_SEC = 1e-6
_TOMBSTONE_PRUNE_THRESHOLD = 1000
_TOMBSTONE_MAX_AGE_S = 3600.0


def parse_venue_created_ts(msg) -> float | None:
    """Parse venue creation timestamp from an RFQ message as UTC epoch seconds.

    Reads ``msg["created_ts"]`` first, then ``msg["created_time"]``. Accepts
    int/float epoch seconds (excluding bool) or ISO-8601 strings (trailing
    ``"Z"`` normalized to ``"+00:00"``; naive values treated as UTC). Returns
    ``None`` on missing, unparseable, or non-dict input. Never raises.
    """
    if not isinstance(msg, dict):
        return None
    raw = msg.get("created_ts")
    if raw is None:
        raw = msg.get("created_time")
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        return val if math.isfinite(val) else None
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            val = float(dt.timestamp())
            return val if math.isfinite(val) else None
        except (ValueError, TypeError, OverflowError, OSError):
            return None
    return None


def _extract_rfq_id(msg) -> str:
    if not isinstance(msg, dict):
        return ""
    return str(msg.get("id") or msg.get("rfq_id") or "")


def _extract_ws_recv_ts(msg) -> float | None:
    if not isinstance(msg, dict):
        return None
    try:
        raw = msg.get("_s2_ws_recv_ts")
        if raw is None or isinstance(raw, bool):
            return None
        val = float(raw)
        return val if math.isfinite(val) else None
    except (TypeError, ValueError):
        return None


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
        claim_limit: int | None = None,
    ):
        self.maxsize = int(maxsize)
        self._clock = clock
        self._freshness_bound_s = freshness_bound_s
        self._claim_limit = int(claim_limit) if (claim_limit is not None and int(claim_limit) > 0) else None
        self._claimed: dict[str, float] = {}
        self._cond = threading.Condition()
        self._lifecycle: deque[tuple] = deque()
        self._heap: list[tuple] = []
        self._seq = 0
        self._expired_shed = 0
        self._stale_shed = 0
        self._evicted_shed = 0
        self._deleted_rfq_ids: dict[str, float] = {}
        self._stale_records: deque[dict] = deque(maxlen=200_000)

    def _claim_locked(self, rfq_id: str, now: float) -> bool:
        if rfq_id in self._claimed:
            return False
        self._claimed[rfq_id] = now
        while self._claim_limit is not None and len(self._claimed) > self._claim_limit:
            self._claimed.pop(next(iter(self._claimed)))
        return True

    def _release_claim_locked(self, rfq_id: str) -> None:
        self._claimed.pop(rfq_id, None)

    def release_claim(self, rfq_id: str) -> bool:
        """Release a claim-once claim (e.g. queue-full drop). Returns True iff a claim was held."""
        if not rfq_id:
            return False
        with self._cond:
            held = str(rfq_id) in self._claimed
            self._release_claim_locked(str(rfq_id))
            return held

    def has_claim(self, rfq_id: str) -> bool:
        if not rfq_id:
            return False
        with self._cond:
            return str(rfq_id) in self._claimed

    def _intake_check_locked(
        self,
        *,
        rfq_id: str,
        receipt_ts: float,
        venue_created_ts: float | None,
        sampled: bool,
        ws_recv_ts: float | None = None,
    ) -> str | None:
        if self._freshness_bound_s is None:
            return None
        if rfq_id and rfq_id in self._deleted_rfq_ids:
            shed_ts = self._clock()
            self._evicted_shed += 1
            self._append_drop_record_locked(
                rfq_id=rfq_id,
                receipt_ts=receipt_ts,
                shed_ts=shed_ts,
                venue_created_ts=venue_created_ts,
                drop_stage="intake",
                reason="RFQ_DELETED_EVICTED",
                sampled=bool(sampled),
                ws_recv_ts=ws_recv_ts,
            )
            return "deleted"
        shed_ts = self._clock()
        age = (
            (shed_ts - venue_created_ts)
            if venue_created_ts is not None
            else (shed_ts - receipt_ts)
        )
        if age > self._freshness_bound_s:
            self._stale_shed += 1
            self._append_drop_record_locked(
                rfq_id=rfq_id,
                receipt_ts=receipt_ts,
                shed_ts=shed_ts,
                venue_created_ts=venue_created_ts,
                drop_stage="intake",
                reason="STALE_AT_INTAKE",
                sampled=bool(sampled),
                ws_recv_ts=ws_recv_ts,
            )
            return "stale"
        return None

    def _append_drop_record_locked(
        self,
        *,
        rfq_id: str,
        receipt_ts: float,
        shed_ts: float,
        venue_created_ts: float | None,
        drop_stage: str,
        reason: str,
        sampled: bool,
        ws_recv_ts: float | None = None,
    ) -> None:
        if venue_created_ts is not None:
            venue_age_s = shed_ts - venue_created_ts
            basis = "venue_created_ts"
        else:
            venue_age_s = shed_ts - receipt_ts
            basis = "receipt_fallback"
        queue_wait_s = 0.0 if drop_stage == "intake" else (shed_ts - receipt_ts)
        self._stale_records.append({
            "rfq_id": rfq_id,
            "receipt_ts": receipt_ts,
            "shed_ts": shed_ts,
            "age_s": venue_age_s,
            "venue_age_s": venue_age_s,
            "queue_wait_s": queue_wait_s,
            "created_ts": venue_created_ts,
            "ws_recv_ts": ws_recv_ts,
            "basis": basis,
            "drop_stage": drop_stage,
            "reason": reason,
            "sampled": bool(sampled),
        })

    def evict_rfq(self, rfq_id: str) -> None:
        """Record a deletion tombstone so queued or late-arriving RFQs are evicted."""
        if not rfq_id:
            return
        rid = str(rfq_id)
        with self._cond:
            now = self._clock()
            self._deleted_rfq_ids[rid] = now
            if len(self._deleted_rfq_ids) > _TOMBSTONE_PRUNE_THRESHOLD:
                cutoff = now - _TOMBSTONE_MAX_AGE_S
                expired = [k for k, ts in self._deleted_rfq_ids.items() if ts < cutoff]
                for k in expired:
                    del self._deleted_rfq_ids[k]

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

    def admit_rfq(self, item: tuple, *, sampled: bool) -> str:
        """Run claim-once dedup and intake checks; return ``"claimed"|"duplicate"|"stale"|"deleted"``."""
        _typ, msg, receipt_ts = item
        venue_created_ts = parse_venue_created_ts(msg)
        ws_recv_ts = _extract_ws_recv_ts(msg)
        rfq_id = _extract_rfq_id(msg)
        with self._cond:
            if self._claim_limit is not None and rfq_id:
                now = self._clock()
                if not self._claim_locked(rfq_id, now):
                    self._append_drop_record_locked(
                        rfq_id=rfq_id,
                        receipt_ts=receipt_ts,
                        shed_ts=now,
                        venue_created_ts=venue_created_ts,
                        drop_stage="intake",
                        reason="DUPLICATE_RFQ",
                        sampled=bool(sampled),
                        ws_recv_ts=ws_recv_ts,
                    )
                    return "duplicate"
            status = self._intake_check_locked(
                rfq_id=rfq_id,
                receipt_ts=receipt_ts,
                venue_created_ts=venue_created_ts,
                sampled=sampled,
                ws_recv_ts=ws_recv_ts,
            )
            if status is not None:
                return status
            return "claimed"

    def enqueue_admitted(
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
    ) -> str:
        """Enqueue a previously admitted RFQ; return ``"enqueued"|"deleted"|"full"``."""
        wait_s = 0.0 if timeout is None else float(timeout)
        _typ, msg, receipt_ts = item
        venue_created_ts = parse_venue_created_ts(msg)
        ws_recv_ts = _extract_ws_recv_ts(msg)
        meta = {
            "deadline": deadline,
            "sampled": bool(sampled),
            "would_exclude": would_exclude,
            "earliest_start": earliest_start,
            "venue_created_ts": venue_created_ts,
        }
        rfq_id = _extract_rfq_id(msg)
        with self._cond:
            if self._freshness_bound_s is not None and rfq_id and rfq_id in self._deleted_rfq_ids:
                shed_ts = self._clock()
                self._evicted_shed += 1
                self._append_drop_record_locked(
                    rfq_id=rfq_id,
                    receipt_ts=receipt_ts,
                    shed_ts=shed_ts,
                    venue_created_ts=venue_created_ts,
                    drop_stage="intake",
                    reason="RFQ_DELETED_EVICTED",
                    sampled=bool(sampled),
                    ws_recv_ts=ws_recv_ts,
                )
                return "deleted"
            if not self._wait_for_space_locked(wait_s):
                if self._claim_limit is not None and rfq_id:
                    self._release_claim_locked(rfq_id)
                return "full"
            self._seq += 1
            heap_key = (
                (venue_created_ts if venue_created_ts is not None else receipt_ts)
                if (self._freshness_bound_s is not None and klass == 0)
                else sort_key
            )
            heapq.heappush(self._heap, (klass, heap_key, self._seq, item, meta))
            self._cond.notify()
            return "enqueued"

    def put_rfq_status(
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
    ) -> str:
        """Enqueue an RFQ item and return ``"enqueued"|"duplicate"|"stale"|"deleted"|"full"``."""
        wait_s = 0.0 if timeout is None else float(timeout)
        _typ, msg, receipt_ts = item
        venue_created_ts = parse_venue_created_ts(msg)
        ws_recv_ts = _extract_ws_recv_ts(msg)
        meta = {
            "deadline": deadline,
            "sampled": bool(sampled),
            "would_exclude": would_exclude,
            "earliest_start": earliest_start,
            "venue_created_ts": venue_created_ts,
        }
        rfq_id = _extract_rfq_id(msg)
        with self._cond:
            claimed_now = False
            if self._claim_limit is not None and rfq_id:
                now = self._clock()
                if not self._claim_locked(rfq_id, now):
                    self._append_drop_record_locked(
                        rfq_id=rfq_id,
                        receipt_ts=receipt_ts,
                        shed_ts=now,
                        venue_created_ts=venue_created_ts,
                        drop_stage="intake",
                        reason="DUPLICATE_RFQ",
                        sampled=bool(sampled),
                        ws_recv_ts=ws_recv_ts,
                    )
                    return "duplicate"
                claimed_now = True
            status = self._intake_check_locked(
                rfq_id=rfq_id,
                receipt_ts=receipt_ts,
                venue_created_ts=venue_created_ts,
                sampled=sampled,
                ws_recv_ts=ws_recv_ts,
            )
            if status is not None:
                return status
            if not self._wait_for_space_locked(wait_s):
                if claimed_now:
                    self._release_claim_locked(rfq_id)
                return "full"
            self._seq += 1
            heap_key = (
                (venue_created_ts if venue_created_ts is not None else receipt_ts)
                if (self._freshness_bound_s is not None and klass == 0)
                else sort_key
            )
            heapq.heappush(self._heap, (klass, heap_key, self._seq, item, meta))
            self._cond.notify()
            return "enqueued"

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
        return (
            self.put_rfq_status(
                item,
                klass=klass,
                sort_key=sort_key,
                deadline=deadline,
                sampled=sampled,
                would_exclude=would_exclude,
                earliest_start=earliest_start,
                timeout=timeout,
            )
            == "enqueued"
        )

    def _pop_next_locked(self) -> tuple | None:
        if self._lifecycle:
            typ, msg, ts = self._lifecycle.popleft()
            self._cond.notify_all()
            return (typ, msg, ts, {})
        shed_any = False
        while self._heap:
            klass, _sort_key, _seq, item, meta = heapq.heappop(self._heap)
            deadline = meta["deadline"]
            if deadline is not None and not meta["sampled"]:
                shed_ts = self._clock()
                if shed_ts > deadline:
                    _typ, msg, ts = item
                    self._expired_shed += 1
                    self._append_drop_record_locked(
                        rfq_id=_extract_rfq_id(msg),
                        receipt_ts=ts,
                        shed_ts=shed_ts,
                        venue_created_ts=meta.get("venue_created_ts"),
                        drop_stage="queue",
                        reason="DEADLINE_EXPIRED",
                        sampled=bool(meta["sampled"]),
                        ws_recv_ts=_extract_ws_recv_ts(msg),
                    )
                    shed_any = True
                    continue
            if self._freshness_bound_s is not None and klass == 0:
                _typ, msg, ts = item
                rfq_id = _extract_rfq_id(msg)
                venue_created_ts = meta.get("venue_created_ts")
                ws_recv_ts = _extract_ws_recv_ts(msg)
                shed_ts = self._clock()
                if rfq_id and rfq_id in self._deleted_rfq_ids:
                    self._evicted_shed += 1
                    self._append_drop_record_locked(
                        rfq_id=rfq_id,
                        receipt_ts=ts,
                        shed_ts=shed_ts,
                        venue_created_ts=venue_created_ts,
                        drop_stage="queue",
                        reason="RFQ_DELETED_EVICTED",
                        sampled=bool(meta["sampled"]),
                        ws_recv_ts=ws_recv_ts,
                    )
                    shed_any = True
                    continue
                # Staleness is a property of the venue clock, not of filter correctness;
                # audit visibility is preserved because every shed is recorded to the
                # funnel with its audit_sample flag.
                age = (
                    (shed_ts - venue_created_ts)
                    if venue_created_ts is not None
                    else (shed_ts - ts)
                )
                if age > self._freshness_bound_s:
                    self._stale_shed += 1
                    self._append_drop_record_locked(
                        rfq_id=rfq_id,
                        receipt_ts=ts,
                        shed_ts=shed_ts,
                        venue_created_ts=venue_created_ts,
                        drop_stage="queue",
                        reason="STALE_AT_INTAKE",
                        sampled=bool(meta["sampled"]),
                        ws_recv_ts=ws_recv_ts,
                    )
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

    @property
    def evicted_shed(self) -> int:
        with self._cond:
            return self._evicted_shed

    def drain_stale_records(self) -> list[dict]:
        """Return all recorded freshness/eviction drop items and clear the buffer."""
        with self._cond:
            records = list(self._stale_records)
            self._stale_records.clear()
            return records
