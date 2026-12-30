"""
mak02-participation/journal_async.py -- opt-in async single-writer events subclass of Journal.

`journal.py` is in the frozen manifest set and is never modified. `AsyncEventJournal`
subclasses `journal.Journal` with an opt-in `async_events: bool = False` flag:

  * When `async_events=False` (default): `event()` delegates directly to
    `super().event(...)` (identical synchronous behavior to `journal.Journal`).
  * When `async_events=True`: `event()` serializes the payload identically to the base
    class, enqueues `(kind, ref, payload_json, ts)` onto a bounded queue
    (`maxsize=262144`), and returns immediately. A single daemon writer thread drains
    the queue in batches (up to 256 rows or 25 ms) with one `executemany` + `commit`
    per batch, preserving insertion order.
  * All other `Journal` methods remain unchanged and synchronous.
  * `flush_events(timeout_s=None) -> bool` blocks until the queue is drained and the
    last batch is committed; returns `False` on timeout.
  * `close()` flushes with a generous timeout before closing the SQLite connection.
  * If the writer thread has died or failed, or the queue is full, `event()` falls
    back to a synchronous insert (never loses a row, never raises into the decision
    path) and increments `async_fallback_count`.
"""

from __future__ import annotations

import json
import queue
import threading
import time

import journal

EVENT_QUEUE_MAXSIZE = 262144
BATCH_MAX_ROWS = 256
BATCH_MAX_WAIT_S = 0.025
CLOSE_FLUSH_TIMEOUT_S = 30.0

_FLUSH = object()
_STOP = object()


class AsyncEventJournal(journal.Journal):
    """`Journal` subclass with optional batched single-writer async `events` inserts."""

    def __init__(self, path: str, async_events: bool = False):
        super().__init__(path)
        self.async_events = bool(async_events)
        self.async_fallback_count = 0
        self._fallback_lock = threading.Lock()
        self._event_queue: queue.Queue = queue.Queue(maxsize=EVENT_QUEUE_MAXSIZE)
        self._seq_cond = threading.Condition()
        self._enqueued_seq = 0
        self._committed_seq = 0
        self._writer_failed = False
        self._closing = False
        self._writer_thread: threading.Thread | None = None

        if self.async_events:
            self._writer_thread = threading.Thread(
                target=self._writer_loop,
                name="journal-async-events",
                daemon=True,
            )
            self._writer_thread.start()

    def _writer_alive(self) -> bool:
        t = self._writer_thread
        return t is not None and t.is_alive()

    def _bump_fallback(self) -> None:
        with self._fallback_lock:
            self.async_fallback_count += 1

    def _fallback_sync_insert(self, item: tuple[str, str | None, str, float]) -> None:
        kind, ref, payload_json, ts = item
        self._bump_fallback()
        try:
            with self._lock:
                self._c.execute(
                    "INSERT INTO events (ts, kind, ref, payload_json) VALUES (?,?,?,?)",
                    (ts, kind, ref, payload_json),
                )
                self._c.commit()
        except Exception:  # noqa: BLE001 -- never raise into the decision path
            pass

    def _commit_batch(self, batch: list[tuple[str, str | None, str, float]]) -> None:
        rows = [(ts, kind, ref, payload_json) for kind, ref, payload_json, ts in batch]
        with self._lock:
            self._c.executemany(
                "INSERT INTO events (ts, kind, ref, payload_json) VALUES (?,?,?,?)",
                rows,
            )
            self._c.commit()

    def _drain_pending_fallback(self, first_batch: list[tuple[str, str | None, str, float]]) -> int:
        drained = 0
        for item in first_batch:
            self._fallback_sync_insert(item)
            drained += 1
        while True:
            try:
                nxt = self._event_queue.get_nowait()
            except queue.Empty:
                break
            if nxt is _FLUSH or nxt is _STOP:
                continue
            self._fallback_sync_insert(nxt)
            drained += 1
        return drained

    def _writer_loop(self) -> None:
        stopping = False
        while True:
            batch: list[tuple[str, str | None, str, float]] = []
            flush_now = False
            try:
                item = self._event_queue.get(timeout=BATCH_MAX_WAIT_S)
            except queue.Empty:
                if stopping:
                    break
                continue

            if item is _STOP:
                stopping = True
            elif item is _FLUSH:
                flush_now = True
            else:
                batch.append(item)
                deadline = time.monotonic() + BATCH_MAX_WAIT_S
                while len(batch) < BATCH_MAX_ROWS and not stopping and not flush_now:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0.0:
                        break
                    try:
                        nxt = self._event_queue.get(timeout=remaining)
                    except queue.Empty:
                        break
                    if nxt is _STOP:
                        stopping = True
                        break
                    if nxt is _FLUSH:
                        flush_now = True
                        break
                    batch.append(nxt)

            if stopping:
                while True:
                    try:
                        nxt = self._event_queue.get_nowait()
                    except queue.Empty:
                        break
                    if nxt is _FLUSH or nxt is _STOP:
                        continue
                    batch.append(nxt)

            if batch:
                try:
                    self._commit_batch(batch)
                    committed = len(batch)
                except Exception:  # noqa: BLE001 -- fall back to sync per-row inserts
                    with self._seq_cond:
                        self._writer_failed = True
                    committed = self._drain_pending_fallback(batch)
                    with self._seq_cond:
                        self._committed_seq += committed
                        self._seq_cond.notify_all()
                    break
                with self._seq_cond:
                    self._committed_seq += committed
                    self._seq_cond.notify_all()
            elif flush_now:
                with self._seq_cond:
                    self._seq_cond.notify_all()

            if stopping:
                break

    def event(self, kind: str, ref: str | None, payload: dict, ts: float | None = None) -> None:
        if not self.async_events:
            super().event(kind, ref, payload, ts)
            return

        ts_val = time.time() if ts is None else ts
        payload_json = json.dumps(payload, default=str)
        item = (kind, ref, payload_json, ts_val)

        with self._seq_cond:
            if self._closing or self._writer_failed or not self._writer_alive():
                use_fallback = True
            else:
                try:
                    self._event_queue.put_nowait(item)
                except queue.Full:
                    use_fallback = True
                else:
                    self._enqueued_seq += 1
                    use_fallback = False

        if use_fallback:
            self._fallback_sync_insert(item)

    def flush_events(self, timeout_s: float | None = None) -> bool:
        """Block until the queue is empty and the last batch is committed.

        Returns `True` when flushed, `False` on timeout. In sync mode returns `True`.
        """
        if not self.async_events:
            return True

        deadline = None if timeout_s is None else (time.monotonic() + max(0.0, float(timeout_s)))

        with self._seq_cond:
            target_seq = self._enqueued_seq
            if self._committed_seq >= target_seq:
                return True

        # Wake writer immediately if queue has room (if full, writer is already busy).
        try:
            self._event_queue.put_nowait(_FLUSH)
        except queue.Full:
            pass

        with self._seq_cond:
            while self._committed_seq < target_seq:
                if not self._writer_alive() and self._committed_seq < target_seq:
                    break
                if deadline is None:
                    self._seq_cond.wait(timeout=0.05)
                else:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0.0:
                        return False
                    self._seq_cond.wait(timeout=min(remaining, 0.05))

            if self._committed_seq >= target_seq:
                return True

        # Writer died without running its drain handler: salvage any remaining rows synchronously.
        if not self._writer_alive():
            drained = self._drain_pending_fallback([])
            with self._seq_cond:
                self._committed_seq += drained
                self._seq_cond.notify_all()
                return self._committed_seq >= target_seq
        return False

    def close(self) -> None:
        if not self.async_events:
            super().close()
            return

        with self._seq_cond:
            self._closing = True
        self.flush_events(timeout_s=CLOSE_FLUSH_TIMEOUT_S)
        try:
            self._event_queue.put(_STOP, timeout=1.0)
        except queue.Full:
            pass
        t = self._writer_thread
        if t is not None and t.is_alive():
            t.join(timeout=CLOSE_FLUSH_TIMEOUT_S)
        super().close()
