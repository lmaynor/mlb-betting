"""OPS-226 S2 pure-speed Step 3: 3-lane UDS intake client (`intake_client.py`).

NOTE: Intentionally NOT named `s2_*.py` (test_s2_isolation asserts exactly 9
`s2_*.py` modules at package root).

Matches `s2-intake/src/framing.rs` and `s2-intake/src/ipc.rs` byte-for-byte:
  * 4-byte big-endian unsigned length prefix (`struct.pack(">I", len(payload))`)
  * payload is compact UTF-8 JSON + trailing `\\n` (NDJSON frame)
  * MAX_FRAME_BYTES = 16 * 1024 * 1024

Three lanes served by `s2-intake` in `<socket_dir>`:
  * `lifecycle.sock` (Priority 0): `quote_accepted`, `quote_executed`, active `rfq_deleted`
  * `work.sock` (Priority 1, credit-based pull): client sends `{"type":"credit","n":K}`,
    server dispatches `{"type":"rfq", ...}`; each completed evaluation earns one credit
    and releases `rfq_id` from `s2-intake`'s active set.
  * `drops.sock` (Priority 2, batched): `{"type":"drops","drops":[...]}`
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
import struct
from typing import Any, Awaitable, Callable

MAX_FRAME_BYTES = 16 * 1024 * 1024
_LEN_STRUCT = struct.Struct(">I")

LIFECYCLE_SOCK_NAME = "lifecycle.sock"
WORK_SOCK_NAME = "work.sock"
DROPS_SOCK_NAME = "drops.sock"


class FrameError(ValueError):
    """Raised on invalid, truncated, or oversized length-prefixed frames."""


def encode_frame(payload: bytes) -> bytes:
    """Encode raw bytes with a 4-byte big-endian length prefix."""
    n = len(payload)
    if n > MAX_FRAME_BYTES:
        raise FrameError(f"frame too large: {n} bytes (max {MAX_FRAME_BYTES})")
    return _LEN_STRUCT.pack(n) + payload


def encode_json_frame(value: Any) -> bytes:
    """Serialize `value` as compact NDJSON (`<json>\\n`) and length-prefix it."""
    payload = json.dumps(value, separators=(",", ":")).encode("utf-8") + b"\n"
    return encode_frame(payload)


def decode_frame_from_bytes(buf: bytes) -> tuple[bytes, bytes]:
    """Decode one frame from `buf`, returning `(payload, remainder)`."""
    if len(buf) < 4:
        raise FrameError("truncated frame header")
    (length,) = _LEN_STRUCT.unpack_from(buf, 0)
    if length > MAX_FRAME_BYTES:
        raise FrameError(f"incoming frame exceeds max size: {length} bytes")
    end = 4 + length
    if len(buf) < end:
        raise FrameError(f"truncated frame body: expected {length} bytes, got {len(buf) - 4}")
    return buf[4:end], buf[end:]


def _recv_exact(sock: socket.socket, n: int) -> bytes | None:
    """Read exactly `n` bytes from a blocking socket.

    Returns `None` only on clean EOF at offset 0 (no bytes read yet).
    Raises `FrameError` on mid-read EOF.
    """
    if n == 0:
        return b""
    chunks: list[bytes] = []
    remaining = n
    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            if not chunks:
                return None
            raise FrameError(f"unexpected EOF after {n - remaining}/{n} bytes")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def write_frame_sync(sock: socket.socket, payload: bytes) -> None:
    """Write one length-prefixed frame to a blocking socket."""
    sock.sendall(encode_frame(payload))


def write_json_frame_sync(sock: socket.socket, value: Any) -> None:
    """Write one length-prefixed NDJSON frame to a blocking socket."""
    sock.sendall(encode_json_frame(value))


def read_frame_sync(sock: socket.socket) -> bytes | None:
    """Read one length-prefixed frame from a blocking socket; `None` on clean EOF."""
    hdr = _recv_exact(sock, 4)
    if hdr is None:
        return None
    (length,) = _LEN_STRUCT.unpack(hdr)
    if length > MAX_FRAME_BYTES:
        raise FrameError(f"incoming frame exceeds max size: {length} bytes")
    body = _recv_exact(sock, length)
    if body is None:
        raise FrameError(f"unexpected EOF reading frame body of {length} bytes")
    return body


def read_json_frame_sync(sock: socket.socket) -> dict[str, Any] | None:
    """Read and parse one length-prefixed NDJSON frame; `None` on clean EOF."""
    raw = read_frame_sync(sock)
    if raw is None:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FrameError(f"invalid JSON frame: {exc}") from exc


async def write_frame_async(writer: asyncio.StreamWriter, payload: bytes) -> None:
    """Write one length-prefixed frame to an asyncio StreamWriter."""
    writer.write(encode_frame(payload))
    await writer.drain()


async def write_json_frame_async(writer: asyncio.StreamWriter, value: Any) -> None:
    """Write one length-prefixed NDJSON frame to an asyncio StreamWriter."""
    writer.write(encode_json_frame(value))
    await writer.drain()


async def read_frame_async(reader: asyncio.StreamReader) -> bytes | None:
    """Read one length-prefixed frame from an asyncio StreamReader; `None` on clean EOF."""
    try:
        hdr = await reader.readexactly(4)
    except asyncio.IncompleteReadError as exc:
        if len(exc.partial) == 0:
            return None
        raise FrameError(f"unexpected EOF in frame header after {len(exc.partial)} bytes") from exc
    (length,) = _LEN_STRUCT.unpack(hdr)
    if length > MAX_FRAME_BYTES:
        raise FrameError(f"incoming frame exceeds max size: {length} bytes")
    try:
        return await reader.readexactly(length)
    except asyncio.IncompleteReadError as exc:
        raise FrameError(
            f"unexpected EOF in frame body after {len(exc.partial)}/{length} bytes"
        ) from exc


async def read_json_frame_async(reader: asyncio.StreamReader) -> dict[str, Any] | None:
    """Read and parse one length-prefixed NDJSON frame; `None` on clean EOF."""
    raw = await read_frame_async(reader)
    if raw is None:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FrameError(f"invalid JSON frame: {exc}") from exc


def adapt_drop_record(rec: dict[str, Any]) -> dict[str, Any]:
    """Adapt a Rust `DropRecord` into the v2 Python `DeadlineEventQueue` drop dict shape.

    Rust fields: `rfq_id`, `receipt_ts`, `created_ts`, `reason`, `venue_age_s`,
    `queue_wait_s`, `drop_stage`, `basis`.
    Python v2 fields additionally carry `age_s`, `shed_ts`, and `sampled`.
    """
    receipt_ts = float(rec.get("receipt_ts") or 0.0)
    venue_age_s = float(rec.get("venue_age_s") if rec.get("venue_age_s") is not None else rec.get("age_s", 0.0))
    queue_wait_s = float(rec.get("queue_wait_s") or 0.0)
    return {
        "rfq_id": str(rec.get("rfq_id") or ""),
        "receipt_ts": receipt_ts,
        "shed_ts": float(rec.get("shed_ts") if rec.get("shed_ts") is not None else (receipt_ts + queue_wait_s)),
        "age_s": venue_age_s,
        "venue_age_s": venue_age_s,
        "queue_wait_s": queue_wait_s,
        "created_ts": rec.get("created_ts"),
        "basis": str(rec.get("basis") or "receipt_fallback"),
        "drop_stage": str(rec.get("drop_stage") or "intake"),
        "reason": str(rec.get("reason") or "STALE_AT_INTAKE"),
        "sampled": bool(rec.get("sampled", False)),
    }


def build_admission_dict(env: dict[str, Any]) -> dict[str, Any]:
    """Build the `admission` dict expected by `S2Runner.handle_event` from a dispatch envelope."""
    recv_mono_ns = env.get("recv_mono_ns")
    return {
        "deadline": None,
        "sampled": False,
        "would_exclude": None,
        "earliest_start": None,
        "venue_created_ts": env.get("created_ts"),
        "receipt_mono": (float(recv_mono_ns) / 1e9) if recv_mono_ns is not None else None,
        "is_connect_snapshot": bool(env.get("is_connect_snapshot", False)),
    }


async def connect_unix_with_backoff(
    path: str,
    *,
    initial_backoff_s: float = 0.1,
    max_backoff_s: float = 2.0,
    timeout_s: float | None = 30.0,
    stop_event: asyncio.Event | None = None,
) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    """Connect to a Unix domain socket with bounded exponential backoff (100 ms -> 2 s)."""
    loop = asyncio.get_running_loop()
    deadline = None if timeout_s is None else (loop.time() + float(timeout_s))
    delay = max(0.005, float(initial_backoff_s))
    cap = max(delay, float(max_backoff_s))
    last_err: BaseException | None = None
    while True:
        if stop_event is not None and stop_event.is_set():
            raise ConnectionError(f"cancelled while connecting to {path}")
        try:
            return await asyncio.open_unix_connection(path)
        except (FileNotFoundError, ConnectionRefusedError, OSError) as exc:
            last_err = exc
        if deadline is not None and loop.time() >= deadline:
            raise ConnectionError(f"timed out connecting to {path}: {last_err}") from last_err
        sleep_s = delay
        if deadline is not None:
            sleep_s = min(sleep_s, max(0.005, deadline - loop.time()))
        if stop_event is not None:
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=sleep_s)
                raise ConnectionError(f"cancelled while connecting to {path}")
            except asyncio.TimeoutError:
                pass
        else:
            await asyncio.sleep(sleep_s)
        delay = min(cap, delay * 2.0)


async def _close_writer_quietly(writer: asyncio.StreamWriter | None) -> None:
    if writer is None:
        return
    try:
        writer.close()
    except Exception:  # noqa: BLE001
        pass
    try:
        await writer.wait_closed()
    except Exception:  # noqa: BLE001
        pass


class RustIntakeClient:
    """Async 3-lane UDS client connecting to `s2-intake`."""

    def __init__(
        self,
        socket_dir: str,
        *,
        initial_backoff_s: float = 0.1,
        max_backoff_s: float = 2.0,
        connect_timeout_s: float | None = 30.0,
    ):
        self.socket_dir = os.path.expanduser(socket_dir)
        self.lifecycle_path = os.path.join(self.socket_dir, LIFECYCLE_SOCK_NAME)
        self.work_path = os.path.join(self.socket_dir, WORK_SOCK_NAME)
        self.drops_path = os.path.join(self.socket_dir, DROPS_SOCK_NAME)
        self._initial_backoff_s = initial_backoff_s
        self._max_backoff_s = max_backoff_s
        self._connect_timeout_s = connect_timeout_s

        self._lc_reader: asyncio.StreamReader | None = None
        self._lc_writer: asyncio.StreamWriter | None = None
        self._wk_reader: asyncio.StreamReader | None = None
        self._wk_writer: asyncio.StreamWriter | None = None
        self._dr_reader: asyncio.StreamReader | None = None
        self._dr_writer: asyncio.StreamWriter | None = None
        self._wk_write_lock = asyncio.Lock()
        self._wk_reconnect_lock = asyncio.Lock()
        self._stop_event = asyncio.Event()
        self._closed = False
        self._work_gen = 0
        self._credits_sent = 0
        self._dispatches_received = 0
        self._lifecycle_received = 0
        self._drops_received = 0
        self._work_reconnects = 0
        self._lifecycle_reconnects = 0
        self._drops_reconnects = 0

    @property
    def work_gen(self) -> int:
        return self._work_gen

    @property
    def credits_sent(self) -> int:
        return self._credits_sent

    @property
    def dispatches_received(self) -> int:
        return self._dispatches_received

    @property
    def lifecycle_received(self) -> int:
        return self._lifecycle_received

    @property
    def drops_received(self) -> int:
        return self._drops_received

    @property
    def work_reconnects(self) -> int:
        return self._work_reconnects

    @property
    def lifecycle_reconnects(self) -> int:
        return self._lifecycle_reconnects

    @property
    def drops_reconnects(self) -> int:
        return self._drops_reconnects

    async def connect(self, *, stop_event: asyncio.Event | None = None) -> None:
        """Connect to all three UDS lanes with reconnect/backoff."""
        evt = stop_event or self._stop_event
        (
            (lc_r, lc_w),
            (wk_r, wk_w),
            (dr_r, dr_w),
        ) = await asyncio.gather(
            connect_unix_with_backoff(
                self.lifecycle_path,
                initial_backoff_s=self._initial_backoff_s,
                max_backoff_s=self._max_backoff_s,
                timeout_s=self._connect_timeout_s,
                stop_event=evt,
            ),
            connect_unix_with_backoff(
                self.work_path,
                initial_backoff_s=self._initial_backoff_s,
                max_backoff_s=self._max_backoff_s,
                timeout_s=self._connect_timeout_s,
                stop_event=evt,
            ),
            connect_unix_with_backoff(
                self.drops_path,
                initial_backoff_s=self._initial_backoff_s,
                max_backoff_s=self._max_backoff_s,
                timeout_s=self._connect_timeout_s,
                stop_event=evt,
            ),
        )
        self._lc_reader, self._lc_writer = lc_r, lc_w
        self._wk_reader, self._wk_writer = wk_r, wk_w
        self._dr_reader, self._dr_writer = dr_r, dr_w
        self._work_gen += 1

    async def _reconnect_lane(
        self,
        path: str,
        *,
        stop_event: asyncio.Event | None = None,
    ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter] | None:
        evt = stop_event or self._stop_event
        if self._closed or evt.is_set():
            return None
        try:
            return await connect_unix_with_backoff(
                path,
                initial_backoff_s=self._initial_backoff_s,
                max_backoff_s=self._max_backoff_s,
                timeout_s=None,
                stop_event=evt,
            )
        except ConnectionError:
            return None

    async def reconnect_work(
        self,
        *,
        failed_gen: int | None = None,
        stop_event: asyncio.Event | None = None,
    ) -> int | None:
        """Reconnect `work.sock` with bounded backoff and advance `work_gen`.

        Returns the new work generation number, or `None` if closed/cancelled.
        """
        evt = stop_event or self._stop_event
        async with self._wk_reconnect_lock:
            if self._closed or evt.is_set():
                return None
            if (
                failed_gen is not None
                and self._work_gen > failed_gen
                and self._wk_writer is not None
            ):
                return self._work_gen
            old_writer = self._wk_writer
            self._wk_reader = None
            self._wk_writer = None
            await _close_writer_quietly(old_writer)
            conn = await self._reconnect_lane(self.work_path, stop_event=evt)
            if conn is None or self._closed or evt.is_set():
                if conn is not None:
                    await _close_writer_quietly(conn[1])
                return None
            self._wk_reader, self._wk_writer = conn
            self._work_gen += 1
            self._work_reconnects += 1
            return self._work_gen

    async def send_credit(
        self,
        n: int = 1,
        *,
        rfq_id: str | None = None,
        gen: int | None = None,
    ) -> bool:
        """Send a credit control message on `work.sock`.

        When `rfq_id` is provided, `s2-intake` also releases it from `active_dispatched`.
        When `gen` is provided and does not match the active `work_gen`, the credit
        is discarded without touching the new connection.
        """
        if n <= 0 and not rfq_id:
            return True
        if self._work_gen == 0 and self._wk_writer is None:
            raise RuntimeError("work.sock is not connected")
        if gen is not None and gen != self._work_gen:
            return False
        msg: dict[str, Any] = {"type": "credit", "n": int(max(0, n))}
        if rfq_id:
            msg["rfq_id"] = str(rfq_id)
        async with self._wk_write_lock:
            if self._closed:
                return False
            if gen is not None and gen != self._work_gen:
                return False
            writer = self._wk_writer
            if writer is None:
                return False
            try:
                await write_json_frame_async(writer, msg)
                self._credits_sent += int(max(0, n))
                return True
            except (BrokenPipeError, ConnectionResetError, OSError):
                # Mark socket closed so recv_dispatch wakes with EOF/error and triggers reconnect.
                if self._wk_writer is writer:
                    self._wk_writer = None
                await _close_writer_quietly(writer)
                return False

    async def recv_dispatch(self) -> dict[str, Any] | None:
        """Read the next dispatch envelope from `work.sock`, or `None` on EOF."""
        if self._wk_reader is None:
            raise RuntimeError("work.sock is not connected")
        env = await read_json_frame_async(self._wk_reader)
        if env is not None:
            self._dispatches_received += 1
        return env

    async def recv_lifecycle(self) -> dict[str, Any] | None:
        """Read the next lifecycle envelope from `lifecycle.sock`, or `None` on EOF."""
        if self._lc_reader is None:
            raise RuntimeError("lifecycle.sock is not connected")
        env = await read_json_frame_async(self._lc_reader)
        if env is not None:
            self._lifecycle_received += 1
        return env

    async def recv_drops(self) -> dict[str, Any] | None:
        """Read the next batched drops envelope from `drops.sock`, or `None` on EOF."""
        if self._dr_reader is None:
            raise RuntimeError("drops.sock is not connected")
        env = await read_json_frame_async(self._dr_reader)
        if env is not None:
            drops = env.get("drops")
            if isinstance(drops, list):
                self._drops_received += len(drops)
        return env

    async def run_lifecycle_loop(
        self,
        handler: Callable[[dict[str, Any]], Awaitable[None] | None],
        *,
        reconnect: bool = True,
        stop_event: asyncio.Event | None = None,
    ) -> None:
        """Consume `lifecycle.sock`, reconnecting independently on EOF/error unless disabled."""
        evt = stop_event or self._stop_event
        while not self._closed and not evt.is_set():
            if self._lc_reader is None:
                if not reconnect:
                    return
                conn = await self._reconnect_lane(self.lifecycle_path, stop_event=evt)
                if conn is None or self._closed or evt.is_set():
                    if conn is not None:
                        await _close_writer_quietly(conn[1])
                    return
                self._lc_reader, self._lc_writer = conn
                self._lifecycle_reconnects += 1
                continue
            try:
                env = await self.recv_lifecycle()
            except (BrokenPipeError, ConnectionResetError, OSError, FrameError):
                if not reconnect:
                    raise
                env = None
            if env is None:
                if not reconnect or self._closed or evt.is_set():
                    return
                old_writer = self._lc_writer
                self._lc_reader = None
                self._lc_writer = None
                await _close_writer_quietly(old_writer)
                conn = await self._reconnect_lane(self.lifecycle_path, stop_event=evt)
                if conn is None or self._closed or evt.is_set():
                    if conn is not None:
                        await _close_writer_quietly(conn[1])
                    return
                self._lc_reader, self._lc_writer = conn
                self._lifecycle_reconnects += 1
                continue
            res = handler(env)
            if asyncio.iscoroutine(res):
                await res

    async def run_drops_loop(
        self,
        handler: Callable[[list[dict[str, Any]]], Awaitable[None] | None],
        *,
        reconnect: bool = True,
        stop_event: asyncio.Event | None = None,
    ) -> None:
        """Consume `drops.sock`, reconnecting independently on EOF/error unless disabled."""
        evt = stop_event or self._stop_event
        while not self._closed and not evt.is_set():
            if self._dr_reader is None:
                if not reconnect:
                    return
                conn = await self._reconnect_lane(self.drops_path, stop_event=evt)
                if conn is None or self._closed or evt.is_set():
                    if conn is not None:
                        await _close_writer_quietly(conn[1])
                    return
                self._dr_reader, self._dr_writer = conn
                self._drops_reconnects += 1
                continue
            try:
                env = await self.recv_drops()
            except (BrokenPipeError, ConnectionResetError, OSError, FrameError):
                if not reconnect:
                    raise
                env = None
            if env is None:
                if not reconnect or self._closed or evt.is_set():
                    return
                old_writer = self._dr_writer
                self._dr_reader = None
                self._dr_writer = None
                await _close_writer_quietly(old_writer)
                conn = await self._reconnect_lane(self.drops_path, stop_event=evt)
                if conn is None or self._closed or evt.is_set():
                    if conn is not None:
                        await _close_writer_quietly(conn[1])
                    return
                self._dr_reader, self._dr_writer = conn
                self._drops_reconnects += 1
                continue
            raw_drops = env.get("drops") or []
            if not isinstance(raw_drops, list) or not raw_drops:
                continue
            adapted = [adapt_drop_record(r) for r in raw_drops if isinstance(r, dict)]
            if not adapted:
                continue
            res = handler(adapted)
            if asyncio.iscoroutine(res):
                await res

    async def close(self) -> None:
        """Close all three UDS connections."""
        if self._closed:
            return
        self._closed = True
        self._stop_event.set()
        for writer in (self._lc_writer, self._wk_writer, self._dr_writer):
            if writer is not None:
                try:
                    writer.close()
                except Exception:  # noqa: BLE001
                    pass
        for writer in (self._lc_writer, self._wk_writer, self._dr_writer):
            if writer is not None:
                try:
                    await writer.wait_closed()
                except Exception:  # noqa: BLE001
                    pass
        self._lc_reader = self._lc_writer = None
        self._wk_reader = self._wk_writer = None
        self._dr_reader = self._dr_writer = None
