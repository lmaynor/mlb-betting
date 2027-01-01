"""
mak02-participation/tape_reader.py -- decoupled background BestBook tape reader service.

Snapshot semantics:
  * A single daemon writer thread (`s2-tape-reader`) continuously drains the BestBook
    JSONL tape with NO per-poll byte cap (`poll_read_budget_bytes=None`) and mutates
    the wrapped `TapeConsensus` state.
  * Evaluator reads (`leg_detail`, `leg_constituents`, `raw_books_for_*`,
    `construction_plan`, `prop_identity`, `player_for`, `player_names_for_key`,
    `books_for_market`, `head_ts`, `freshest_stamp`, `_catalog_floors`, etc.) are
    per-call consistent under `TapeConsensus`'s existing `RLock`.
  * The evaluator never performs tape I/O; `poll()` is a documented no-op returning 0.
"""

from __future__ import annotations

from collections import deque
import json
import math
import os
import threading
import time

from consensus_tape import TapeConsensus
from s2_decide import S2_READER_LAG_STALE, S2_TAPE_SILENT

TAIL_PEEK_BYTES = 64 * 1024
SILENT_GATE_S = 60.0
LAG_GATE_S = 30.0
CAUGHT_UP_LAG_S = 1.0


def _percentile(values: list[float], q: float) -> float | None:
    """Linear-interpolation percentile over `values` (no numpy dependency)."""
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


class TapeReaderService:
    """Background daemon reader draining the BestBook tape without a poll byte cap."""

    def __init__(
        self,
        tape_path: str,
        *,
        poll_sleep_s: float = 0.005,
        tail_peek_interval_s: float = 1.0,
        lag_window: int = 8192,
        consensus=None,
    ):
        self.tape_path = os.path.expanduser(str(tape_path))
        self._poll_sleep_s = max(0.0, float(poll_sleep_s))
        self._tail_peek_interval_s = max(0.05, float(tail_peek_interval_s))
        if consensus is None:
            consensus = TapeConsensus(
                self.tape_path,
                external_poll_only=True,
                poll_read_budget_bytes=None,
            )
        self._consensus = consensus
        self._state_lock = threading.Lock()
        self._lag_samples: deque[float] = deque(maxlen=max(1, int(lag_window)))
        self._file_head_ts: float | None = None
        self._last_byte_wall_ts: float | None = None
        self._last_size: int | None = None
        self._last_lag_s: float | None = None
        self._caught_up_once: bool = False
        self._poll_errors: int = 0
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def consensus(self):
        return self._consensus

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        start_wall = time.time()
        try:
            init_size: int | None = os.path.getsize(self.tape_path)
        except OSError:
            init_size = None
        with self._state_lock:
            self._last_byte_wall_ts = start_wall
            self._last_size = init_size
        self._sample_tail_and_lag()
        self._thread = threading.Thread(
            target=self._run,
            name="s2-tape-reader",
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout_s: float = 5.0) -> None:
        self._stop_event.set()
        t = self._thread
        if t is not None and t.is_alive():
            t.join(timeout=timeout_s)
        self._thread = None

    def _peek_file_head_ts(self) -> float | None:
        """Read the last <= 64 KiB of the tape and parse `t` from the last complete line."""
        try:
            size = os.path.getsize(self.tape_path)
            if size <= 0:
                return None
            start = max(0, size - TAIL_PEEK_BYTES)
            with open(self.tape_path, "rb") as fh:
                fh.seek(start)
                chunk = fh.read()
            if not chunk:
                return None
            parts = chunk.split(b"\n")
            # Drop the trailing fragment after the final newline (empty if complete,
            # or an incomplete write in progress).
            complete = parts[:-1]
            for raw in reversed(complete):
                line = raw.strip()
                if not line:
                    continue
                obj = json.loads(line)
                if not isinstance(obj, dict):
                    continue
                raw_t = obj.get("t")
                if raw_t is None or isinstance(raw_t, bool):
                    continue
                t_val = float(raw_t)
                if math.isfinite(t_val):
                    return t_val
            return None
        except Exception:  # noqa: BLE001 -- tolerate partial writes, rotation, parse errors
            return None

    def _record_tail_and_lag(self, file_head: float | None) -> None:
        try:
            cursor = float(self._consensus.head_ts())
        except Exception:  # noqa: BLE001
            cursor = 0.0
        with self._state_lock:
            if file_head is not None:
                self._file_head_ts = file_head
            fh = self._file_head_ts
            if fh is not None and cursor > 0.0:
                lag = max(0.0, float(fh) - cursor)
                self._lag_samples.append(lag)
                self._last_lag_s = lag
                if lag <= CAUGHT_UP_LAG_S:
                    self._caught_up_once = True

    def _sample_tail_and_lag(self) -> None:
        self._record_tail_and_lag(self._peek_file_head_ts())

    def _run(self) -> None:
        next_peek = 0.0
        while not self._stop_event.is_set():
            do_peek = time.monotonic() >= next_peek
            peeked_head = self._peek_file_head_ts() if do_peek else None

            try:
                n = int(self._consensus.poll() or 0)
            except Exception:  # noqa: BLE001 -- never die on a transient poll error
                with self._state_lock:
                    self._poll_errors += 1
                n = 0

            try:
                sz = os.path.getsize(self.tape_path)
            except OSError:
                sz = None
            if sz is not None:
                with self._state_lock:
                    if self._last_size is None or sz != self._last_size:
                        self._last_size = sz
                        self._last_byte_wall_ts = time.time()

            if do_peek:
                self._record_tail_and_lag(peeked_head)
                next_peek = time.monotonic() + self._tail_peek_interval_s

            if n == 0:
                self._stop_event.wait(self._poll_sleep_s)

    def health(self, now: float | None = None) -> dict:
        cur_now = time.time() if now is None else float(now)
        try:
            cursor = float(self._consensus.head_ts())
        except Exception:  # noqa: BLE001
            cursor = 0.0
        with self._state_lock:
            tape_head_ts = self._file_head_ts
            samples = list(self._lag_samples)
            last_lag = self._last_lag_s
            last_byte_wall_ts = self._last_byte_wall_ts
            poll_errors = self._poll_errors
        if last_lag is not None:
            reader_lag_s: float | None = last_lag
        elif tape_head_ts is not None and cursor > 0.0:
            reader_lag_s = max(0.0, float(tape_head_ts) - cursor)
        else:
            reader_lag_s = None
        tape_silent_s = (
            cur_now - last_byte_wall_ts if last_byte_wall_ts is not None else None
        )
        rows_fn = getattr(self._consensus, "rows_ingested", None)
        rows_ingested = rows_fn() if callable(rows_fn) else None
        running = bool(self._thread is not None and self._thread.is_alive())
        return {
            "running": running,
            "tape_head_ts": tape_head_ts,
            "reader_cursor_ts": cursor,
            "reader_lag_s": reader_lag_s,
            "reader_lag_p50_s": _percentile(samples, 0.50),
            "reader_lag_p95_s": _percentile(samples, 0.95),
            "last_byte_wall_ts": last_byte_wall_ts,
            "tape_silent_s": tape_silent_s,
            "rows_ingested": rows_ingested,
            "poll_errors": poll_errors,
            "caught_up": bool(
                tape_head_ts is None
                or (reader_lag_s is not None and reader_lag_s <= CAUGHT_UP_LAG_S)
            ),
        }

    def gate_reason(self, now: float) -> str | None:
        h = self.health(now)
        silent = h["tape_silent_s"]
        if silent is not None and silent > SILENT_GATE_S:
            return S2_TAPE_SILENT
        with self._state_lock:
            armed = self._caught_up_once
        lag = h["reader_lag_s"]
        if armed and lag is not None and lag > LAG_GATE_S:
            return S2_READER_LAG_STALE
        return None

    def freshest_stamp(self, ticker: str) -> float | None:
        fn = getattr(self._consensus, "freshest_book_stamp", None)
        if not callable(fn):
            return None
        return fn(ticker)

    def poll(self) -> int:
        """No-op: the background reader thread owns all tape polling."""
        return 0

    def wait_caught_up(self, timeout_s: float) -> bool:
        deadline = time.monotonic() + max(0.0, float(timeout_s))
        while True:
            if self.health(time.time())["caught_up"]:
                return True
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                return False
            time.sleep(min(0.05, remaining))

    def __getattr__(self, name: str):
        if name == "_consensus":
            raise AttributeError(name)
        return getattr(self._consensus, name)
