"""
mak02-participation/journal_async.py -- opt-in async single-writer events and funnel singles subclass of Journal.

`journal.py` is in the frozen manifest set and is never modified. `AsyncEventJournal`
subclasses `journal.Journal` with opt-in `async_events: bool = False` and
`async_records: bool = False` flags:

  * When `async_events=False` and `async_records=False` (default): all calls delegate
    directly to `journal.Journal` synchronously (no writer thread started).
  * When `async_events=True` and `async_records=False`: identical behavior to the
    original async-events implementation (`event()` is async and batched; funnel
    singles and all reads remain synchronous).
  * When `async_records=True`: `record_funnel_claim` and `record_funnel_outcome` are
    also enqueued onto the SAME strict-FIFO queue (`maxsize=262144`) as items
    `("funnel_claim", payload)` and `("funnel_outcome", payload)` alongside
    `("event", payload)`. On queue Full or dead writer, ops fall back synchronously
    to the base-class method and increment `async_fallback_count`.
  * Strict FIFO ordering: when the single daemon writer thread pops a funnel op
    while holding uncommitted batched events, it commits the event batch FIRST, then
    executes the funnel op via `Journal.record_funnel_claim` /
    `Journal.record_funnel_outcome` so SQL and conservation-counter logic are reused
    exactly.
  * `flush_records(timeout_s=5.0) -> bool` and `flush_events(timeout_s=None) -> bool`
    share a single FIFO barrier covering all queued items (events + funnel records).
  * Read-your-writes: when `async_records=True`, `funnel_claim_for`,
    `funnel_outcome_for`, `funnel_conservation`, `unresolved_funnel_claims`, and
    `orphan_funnel_outcomes` call `flush_records()` (bounded; proceeds on timeout)
    before running the base-class read.
  * `close()` flushes all queued events and records before stopping the writer and
    closing the SQLite connection.

Methods that STAY SYNCHRONOUS (by design, never enqueued):
  * `record_decision`: raises on duplicate `rfq_id` (a hard contract), and its
    returned `decision_id` is consumed by `persist_intent` on the send path.
  * `persist_intent`: must commit durably before any transport call.
  * Quote / execution / cash / position writes: venue money state machine, read
    back immediately by recovery.
  * `meta_set` / `meta_del` / `trip_kill` / `reset_kill`: latches read every loop
    iteration and by the external guard.
  * `register_component`: synchronous risk-component registration.
  * Bulk funnel writes (`record_funnel_claims_bulk`, `record_funnel_outcomes_bulk`):
    already chunked single-transaction batches.
"""

from __future__ import annotations

from collections import deque
import json
import math
import queue
import threading
import time

import journal

EVENT_QUEUE_MAXSIZE = 262144
BATCH_MAX_ROWS = 256
BATCH_MAX_WAIT_S = 0.025
CLOSE_FLUSH_TIMEOUT_S = 30.0
RECORD_FLUSH_TIMEOUT_S = 5.0
ENQUEUE_LATENCY_WINDOW = 8192

_FLUSH = object()
_STOP = object()


def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    if len(s) == 1:
        return float(s[0])
    pos = (len(s) - 1) * float(q)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(s) - 1)
    frac = pos - lo
    return float(s[lo] + (s[hi] - s[lo]) * frac)


class AsyncEventJournal(journal.Journal):
    """`Journal` subclass with optional batched single-writer async events and funnel singles."""

    def __init__(
        self,
        path: str,
        async_events: bool = False,
        async_records: bool = False,
    ):
        super().__init__(path)
        self.async_events = bool(async_events)
        self.async_records = bool(async_records)
        self._async_active = self.async_events or self.async_records
        self.async_fallback_count = 0
        self.records_enqueued = 0
        self.records_written = 0
        self._enqueue_latencies_ms: deque[float] = deque(maxlen=ENQUEUE_LATENCY_WINDOW)
        self._fallback_lock = threading.Lock()
        self._event_queue: queue.Queue = queue.Queue(maxsize=EVENT_QUEUE_MAXSIZE)
        self._seq_cond = threading.Condition()
        self._enqueued_seq = 0
        self._committed_seq = 0
        self._writer_failed = False
        self._closing = False
        self._writer_thread: threading.Thread | None = None

        if self._async_active:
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

    def enqueue_p95_ms(self) -> float | None:
        with self._seq_cond:
            samples = list(self._enqueue_latencies_ms)
        return _percentile(samples, 0.95)

    def _exec_event_fallback(self, row: tuple[str, str | None, str, float]) -> None:
        kind, ref, payload_json, ts = row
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

    def _exec_record_base(self, op_kind: str, payload: tuple) -> None:
        if op_kind == "funnel_claim":
            rfq_id, claim_ts, kwargs = payload
            super().record_funnel_claim(rfq_id, claim_ts, **kwargs)
        elif op_kind == "funnel_outcome":
            rfq_id, outcome, kwargs = payload
            super().record_funnel_outcome(rfq_id, outcome, **kwargs)

    def _exec_record_fallback(self, op_kind: str, payload: tuple) -> None:
        self._bump_fallback()
        try:
            self._exec_record_base(op_kind, payload)
        except Exception:  # noqa: BLE001 -- never raise into the decision path
            pass

    def _fallback_sync_insert(self, item: tuple) -> None:
        if len(item) == 2 and item[0] in ("event", "funnel_claim", "funnel_outcome"):
            op_kind, payload = item
            if op_kind == "event":
                self._exec_event_fallback(payload)
            else:
                self._exec_record_fallback(op_kind, payload)
        else:
            self._exec_event_fallback(item)

    def _commit_batch(self, batch: list[tuple[str, str | None, str, float]]) -> None:
        rows = [(ts, kind, ref, payload_json) for kind, ref, payload_json, ts in batch]
        with self._lock:
            self._c.executemany(
                "INSERT INTO events (ts, kind, ref, payload_json) VALUES (?,?,?,?)",
                rows,
            )
            self._c.commit()

    def _drain_pending_fallback(self, first_items: list[tuple]) -> int:
        drained = 0
        for item in first_items:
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

    def _commit_event_batch_on_writer(self, event_batch: list[tuple[str, str | None, str, float]]) -> None:
        if not event_batch:
            return
        self._commit_batch(event_batch)
        committed = len(event_batch)
        event_batch.clear()
        with self._seq_cond:
            self._committed_seq += committed
            self._seq_cond.notify_all()

    def _writer_loop(self) -> None:
        stopping = False
        while True:
            event_batch: list[tuple[str, str | None, str, float]] = []
            pending_record: tuple[str, tuple] | None = None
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
            elif item[0] == "event":
                event_batch.append(item[1])
                deadline = time.monotonic() + BATCH_MAX_WAIT_S
                while len(event_batch) < BATCH_MAX_ROWS and not stopping and not flush_now:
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
                    if nxt[0] == "event":
                        event_batch.append(nxt[1])
                    else:
                        pending_record = nxt
                        break
            else:
                pending_record = item

            try:
                # Strict FIFO: commit any preceding event batch BEFORE executing a funnel op.
                if event_batch:
                    self._commit_event_batch_on_writer(event_batch)
                if pending_record is not None:
                    self._exec_record_base(pending_record[0], pending_record[1])
                    pending_record = None
                    with self._seq_cond:
                        self._committed_seq += 1
                        self.records_written += 1
                        self._seq_cond.notify_all()

                if stopping:
                    while True:
                        try:
                            nxt = self._event_queue.get_nowait()
                        except queue.Empty:
                            break
                        if nxt is _FLUSH or nxt is _STOP:
                            continue
                        if nxt[0] == "event":
                            event_batch.append(nxt[1])
                            if len(event_batch) >= BATCH_MAX_ROWS:
                                self._commit_event_batch_on_writer(event_batch)
                        else:
                            if event_batch:
                                self._commit_event_batch_on_writer(event_batch)
                            self._exec_record_base(nxt[0], nxt[1])
                            with self._seq_cond:
                                self._committed_seq += 1
                                self.records_written += 1
                                self._seq_cond.notify_all()
                    if event_batch:
                        self._commit_event_batch_on_writer(event_batch)
                elif flush_now:
                    with self._seq_cond:
                        self._seq_cond.notify_all()
            except Exception:  # noqa: BLE001 -- fall back to sync per-row inserts
                with self._seq_cond:
                    self._writer_failed = True
                failed_items: list[tuple] = [("event", e) for e in event_batch]
                if pending_record is not None:
                    failed_items.append(pending_record)
                drained = self._drain_pending_fallback(failed_items)
                with self._seq_cond:
                    self._committed_seq += drained
                    self._seq_cond.notify_all()
                break

            if stopping:
                break

    def event(self, kind: str, ref: str | None, payload: dict, ts: float | None = None) -> None:
        if not self.async_events:
            super().event(kind, ref, payload, ts)
            return

        ts_val = time.time() if ts is None else ts
        payload_json = json.dumps(payload, default=str)
        row = (kind, ref, payload_json, ts_val)
        item = ("event", row)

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
            self._exec_event_fallback(row)

    def _enqueue_record(self, op_kind: str, payload: tuple) -> bool:
        item = (op_kind, payload)
        t0 = time.perf_counter()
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
                    self.records_enqueued += 1
                    self._enqueue_latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                    use_fallback = False
        return not use_fallback

    def record_funnel_claim(
        self,
        rfq_id: str,
        claim_ts: float,
        *,
        created_ts: float | None = None,
        ws_recv_ts: float | None = None,
        clock_offset_s: float | None = None,
    ) -> bool | None:
        if not self.async_records:
            return super().record_funnel_claim(
                rfq_id,
                claim_ts,
                created_ts=created_ts,
                ws_recv_ts=ws_recv_ts,
                clock_offset_s=clock_offset_s,
            )
        kwargs = {
            "created_ts": created_ts,
            "ws_recv_ts": ws_recv_ts,
            "clock_offset_s": clock_offset_s,
        }
        if self._enqueue_record("funnel_claim", (rfq_id, claim_ts, kwargs)):
            return None
        self._bump_fallback()
        return super().record_funnel_claim(rfq_id, claim_ts, **kwargs)

    def record_funnel_outcome(
        self,
        rfq_id: str,
        outcome: str,
        *,
        reason: str | None = None,
        action: str | None = None,
        created_ts: float | None = None,
        ws_recv_ts: float | None = None,
        eval_start_ts: float | None = None,
        decided_ts: float | None = None,
        clock_offset_s: float | None = None,
        consensus_coverage: int | None = None,
        quote_price: float | None = None,
        fair_no: float | None = None,
        recorded_ts: float | None = None,
    ) -> bool | None:
        if not self.async_records:
            return super().record_funnel_outcome(
                rfq_id,
                outcome,
                reason=reason,
                action=action,
                created_ts=created_ts,
                ws_recv_ts=ws_recv_ts,
                eval_start_ts=eval_start_ts,
                decided_ts=decided_ts,
                clock_offset_s=clock_offset_s,
                consensus_coverage=consensus_coverage,
                quote_price=quote_price,
                fair_no=fair_no,
                recorded_ts=recorded_ts,
            )
        rec_ts = time.time() if recorded_ts is None else recorded_ts
        kwargs = {
            "reason": reason,
            "action": action,
            "created_ts": created_ts,
            "ws_recv_ts": ws_recv_ts,
            "eval_start_ts": eval_start_ts,
            "decided_ts": decided_ts,
            "clock_offset_s": clock_offset_s,
            "consensus_coverage": consensus_coverage,
            "quote_price": quote_price,
            "fair_no": fair_no,
            "recorded_ts": rec_ts,
        }
        if self._enqueue_record("funnel_outcome", (rfq_id, outcome, kwargs)):
            return None
        self._bump_fallback()
        return super().record_funnel_outcome(rfq_id, outcome, **kwargs)

    # ---- read-your-writes barriers (only when async_records=True) ---------------------
    def funnel_claim_for(self, rfq_id: str) -> dict | None:
        if self.async_records:
            self.flush_records()
        return super().funnel_claim_for(rfq_id)

    def funnel_outcome_for(self, rfq_id: str) -> dict | None:
        if self.async_records:
            self.flush_records()
        return super().funnel_outcome_for(rfq_id)

    def funnel_conservation(
        self,
        since_ts: float | None = None,
        until_ts: float | None = None,
    ) -> dict:
        if self.async_records:
            self.flush_records()
        return super().funnel_conservation(since_ts=since_ts, until_ts=until_ts)

    def unresolved_funnel_claims(
        self, before_ts: float | None = None, since_ts: float | None = None
    ) -> list[dict]:
        if self.async_records:
            self.flush_records()
        return super().unresolved_funnel_claims(before_ts=before_ts, since_ts=since_ts)

    def orphan_funnel_outcomes(self, since_ts: float | None = None) -> list[dict]:
        if self.async_records:
            self.flush_records()
        return super().orphan_funnel_outcomes(since_ts=since_ts)

    def _flush_all(self, timeout_s: float | None = None) -> bool:
        if not self._async_active:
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

    def flush_records(self, timeout_s: float = RECORD_FLUSH_TIMEOUT_S) -> bool:
        """Block until all queued events and funnel records are committed."""
        return self._flush_all(timeout_s=timeout_s)

    def flush_events(self, timeout_s: float | None = None) -> bool:
        """Block until the FIFO queue (events + records) is drained and committed.

        Returns `True` when flushed, `False` on timeout. In sync mode returns `True`.
        """
        return self._flush_all(timeout_s=timeout_s)

    def close(self) -> None:
        if not self._async_active:
            super().close()
            return

        with self._seq_cond:
            self._closing = True
        self._flush_all(timeout_s=CLOSE_FLUSH_TIMEOUT_S)
        try:
            self._event_queue.put(_STOP, timeout=1.0)
        except queue.Full:
            pass
        t = self._writer_thread
        if t is not None and t.is_alive():
            t.join(timeout=CLOSE_FLUSH_TIMEOUT_S)
        super().close()
