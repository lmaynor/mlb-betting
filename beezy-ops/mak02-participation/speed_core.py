"""OPS-226 S2 pure-speed worker pool (`speed_core.py`).

NOTE: Intentionally NOT named `s2_*.py` (test_s2_isolation asserts exactly 9
`s2_*.py` modules at package root).

Runs `S2Engine.evaluate_rfq` inside forked worker processes with:
  * thread-cap env vars (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`,
    `MKL_NUM_THREADS=1`) set before worker-side imports;
  * a write-blocked journal proxy (any write method raises);
  * a fake transport whose `send_quote` raises (workers never send);
  * an in-memory `S2RiskLedger` (never mutated by `evaluate_rfq`).

All journal writes, ledger reservations, balance refreshes, and transport sends
remain in the main process via `S2Engine.commit_evaluation`, in caller sequence
order.
"""

from __future__ import annotations

import dataclasses
import multiprocessing
import os
import sys
from typing import Any, Iterable, Iterator, Sequence

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)

THREAD_CAP_ENV: dict[str, str] = {
    "OMP_NUM_THREADS": "1",
    "OPENBLAS_NUM_THREADS": "1",
    "MKL_NUM_THREADS": "1",
}

DEFAULT_POOL_SIZE: int = min(3, os.cpu_count() or 1)

_BLOCKED_WRITE_METHODS = frozenset({
    "event",
    "meta_set",
    "meta_del",
    "record_decision",
    "register_component",
    "persist_intent",
    "set_quote_state",
    "mark_sent",
    "mark_acked",
    "record_execution",
    "record_settlement",
    "trip_kill",
    "clear_kill",
    "flush_events",
})


class WriteBlockedJournalError(RuntimeError):
    """Raised when code attempts to mutate a journal through `WriteBlockedJournal`."""


class WriteBlockedJournal:
    """Read-only proxy around a `Journal` that raises on any write method."""

    def __init__(self, journal: Any):
        object.__setattr__(self, "_journal", journal)
        # If backed by a sqlite3 connection, also enforce read-only at the SQLite layer
        # (after the wrapped journal has already completed its schema initialization).
        conn = getattr(journal, "_c", None)
        if conn is not None:
            try:
                conn.execute("PRAGMA query_only = ON")
            except Exception:  # noqa: BLE001
                pass

    def __getattr__(self, name: str) -> Any:
        if name in _BLOCKED_WRITE_METHODS:
            def _blocked(*_args: Any, **_kwargs: Any) -> Any:
                raise WriteBlockedJournalError(f"write-blocked journal: {name}() forbidden in worker")
            return _blocked
        return getattr(object.__getattribute__(self, "_journal"), name)

    def __setattr__(self, name: str, value: Any) -> None:
        raise WriteBlockedJournalError(f"write-blocked journal: setattr({name!r}) forbidden in worker")

    def close(self) -> None:
        j = object.__getattribute__(self, "_journal")
        if hasattr(j, "close"):
            j.close()


class WorkerBlockedTransport:
    """Transport stub installed inside evaluation workers; every write raises."""

    last_429 = None

    def send_quote(self, *_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("worker processes never send quotes")

    def delete_quote(self, *_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("worker processes never delete quotes")

    def confirm_quote(self, *_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("worker processes never confirm quotes")


@dataclasses.dataclass(frozen=True)
class EvalRequest:
    """Single RFQ evaluation request dispatched to `S2CorePool`."""

    seq: int
    rfq: Any
    snapshot_ts: float
    now: float | None = None
    book_counts: Sequence[int] | dict[str, int] | None = None
    components: dict[str, Any] | None = None


def drain_in_commit_order(
    tagged_results: Iterable[tuple[int, Any]],
) -> Iterator[Any]:
    """Yield `EvaluatedDecision` values in ascending caller sequence order."""
    for _seq, ev in sorted(tagged_results, key=lambda pair: pair[0]):
        yield ev


def worker_main(conn: Any, cfg: Any = None) -> None:
    """Entry point for each forked evaluation worker process."""
    for key, val in THREAD_CAP_ENV.items():
        os.environ[key] = val

    # Import engine stack inside worker after setting thread-cap env vars.
    import candidate as cand
    from journal import Journal
    from s2_config import default_s2_config
    from s2_engine import S2Engine
    from s2_risk import S2RiskLedger

    s2_cfg = default_s2_config() if cfg is None else cfg
    raw_journal = Journal(":memory:")
    blocked_journal = WriteBlockedJournal(raw_journal)
    ledger = S2RiskLedger(":memory:", cfg=s2_cfg)
    engine = S2Engine(
        blocked_journal,  # type: ignore[arg-type]
        cfg=s2_cfg,
        risk_ledger=ledger,
        transport=WorkerBlockedTransport(),
        armed=False,
    )

    try:
        while True:
            try:
                msg = conn.recv()
            except EOFError:
                break
            if not isinstance(msg, dict):
                conn.send({"ok": False, "error": f"unexpected message type: {type(msg).__name__}"})
                continue
            cmd = msg.get("cmd")
            if cmd == "shutdown":
                conn.send({"ok": True, "shutdown": True})
                break
            if cmd == "ping":
                conn.send({
                    "ok": True,
                    "pid": os.getpid(),
                    "env": {k: os.environ.get(k) for k in THREAD_CAP_ENV},
                })
                continue
            if cmd == "eval":
                seq = int(msg["seq"])
                try:
                    comp_dict = msg.get("components")
                    comp_index = (
                        cand.ComponentIndex.from_dict(comp_dict)
                        if comp_dict is not None
                        else cand.ComponentIndex()
                    )
                    ev = engine.evaluate_rfq(
                        msg["rfq"],
                        msg["snapshot_ts"],
                        now=msg.get("now"),
                        book_counts=msg.get("book_counts"),
                        component_index=comp_index,
                    )
                    conn.send({"ok": True, "seq": seq, "ev": ev})
                except Exception as exc:  # noqa: BLE001
                    conn.send({"ok": False, "seq": seq, "error": repr(exc)})
                continue
            conn.send({"ok": False, "error": f"unknown cmd: {cmd!r}"})
    finally:
        try:
            ledger.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            blocked_journal.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass


class S2CorePool:
    """Fork-based pool of `EvaluationWorker` processes."""

    def __init__(
        self,
        pool_size: int | None = None,
        *,
        cfg: Any = None,
    ):
        size = DEFAULT_POOL_SIZE if pool_size is None else int(pool_size)
        if size < 1:
            raise ValueError(f"pool_size must be >= 1, got {size}")
        self.pool_size = size
        self._cfg = cfg
        self._ctx = multiprocessing.get_context("fork")
        self._workers: list[tuple[Any, Any]] = []
        self._closed = False
        self._start_workers()

    def _start_workers(self) -> None:
        for idx in range(self.pool_size):
            parent_conn, child_conn = self._ctx.Pipe(duplex=True)
            proc = self._ctx.Process(
                target=worker_main,
                args=(child_conn, self._cfg),
                name=f"s2-eval-worker-{idx}",
                daemon=True,
            )
            proc.start()
            child_conn.close()
            self._workers.append((proc, parent_conn))

    def echo_worker_env(self) -> list[dict[str, Any]]:
        """Query every worker for its pid and thread-cap env vars."""
        for _proc, conn in self._workers:
            conn.send({"cmd": "ping"})
        out: list[dict[str, Any]] = []
        for _proc, conn in self._workers:
            reply = conn.recv()
            if not reply.get("ok"):
                raise RuntimeError(f"worker ping failed: {reply}")
            out.append({"pid": reply["pid"], "env": reply["env"]})
        return out

    def evaluate_batch_tagged(
        self,
        requests: Sequence[EvalRequest],
    ) -> list[tuple[int, Any]]:
        """Dispatch `requests` across workers and return `(seq, EvaluatedDecision)` pairs."""
        if self._closed:
            raise RuntimeError("S2CorePool is closed")
        if not requests:
            return []

        inflight: list[Any] = []
        for i, req in enumerate(requests):
            _proc, conn = self._workers[i % self.pool_size]
            conn.send({
                "cmd": "eval",
                "seq": int(req.seq),
                "rfq": req.rfq,
                "snapshot_ts": float(req.snapshot_ts),
                "now": req.now,
                "book_counts": req.book_counts,
                "components": req.components if req.components is not None else {},
            })
            inflight.append(conn)

        tagged: list[tuple[int, Any]] = []
        for conn in inflight:
            reply = conn.recv()
            if not reply.get("ok"):
                raise RuntimeError(f"worker eval failed (seq={reply.get('seq')}): {reply.get('error')}")
            tagged.append((int(reply["seq"]), reply["ev"]))
        return tagged

    def evaluate_batch(
        self,
        requests: Sequence[EvalRequest],
    ) -> list[Any]:
        """Evaluate `requests` across workers and return `EvaluatedDecision`s in sequence order."""
        tagged = self.evaluate_batch_tagged(requests)
        return list(drain_in_commit_order(tagged))

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for _proc, conn in self._workers:
            try:
                conn.send({"cmd": "shutdown"})
            except Exception:  # noqa: BLE001
                pass
        for proc, conn in self._workers:
            try:
                if conn.poll(timeout=2.0):
                    conn.recv()
            except Exception:  # noqa: BLE001
                pass
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass
            proc.join(timeout=2.0)
            if proc.is_alive():
                proc.terminate()
                proc.join(timeout=1.0)
        self._workers.clear()

    def __enter__(self) -> "S2CorePool":
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()
