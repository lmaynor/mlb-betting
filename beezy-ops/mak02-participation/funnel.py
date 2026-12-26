"""
mak02-participation/funnel.py -- shadow SQLite funnel store for observable NBA RFQs.

Purely observational: never influences any trading decision or writes to the campaign
journal. Uses its own SQLite connection in WAL mode.
"""

from __future__ import annotations

import json
import os
import queue
import sqlite3
import threading
import time
from typing import Callable, Iterable

import candidate as cand

SAMPLE_COLUMNS = ("fair_t1", "fair_t5", "fair_t10")
SAMPLE_OFFSETS_SEC = (1.0, 5.0, 10.0)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS funnel_rfqs (
    rfq_id TEXT PRIMARY KEY,
    first_seen_ts REAL NOT NULL,
    received_ts REAL,
    market_ticker TEXT,
    contracts_raw REAL,
    resolved_quantity REAL,
    quantity_status TEXT,
    leg_count INTEGER,
    legs_json TEXT,
    game_keys_json TEXT,
    cross_game INTEGER,
    earliest_start_ts REAL,
    time_to_start_sec REAL,
    tts_bin TEXT,
    consensus_coverage INTEGER,
    min_books INTEGER,
    fair_no REAL,
    hypothetical_price REAL,
    band_hypothetical TEXT,
    eligibility_json TEXT,
    decision_action TEXT,
    decision_reason TEXT,
    decision_arm TEXT,
    decision_band TEXT,
    decision_latency_ms REAL,
    audit_sample INTEGER NOT NULL DEFAULT 0,
    fair_t1 REAL,
    fair_t5 REAL,
    fair_t10 REAL,
    samples_done INTEGER NOT NULL DEFAULT 0,
    deleted_ts REAL,
    target_cost_dollars REAL,
    target_cost_excludes_fees INTEGER
);
CREATE INDEX IF NOT EXISTS ix_funnel_pending ON funnel_rfqs(samples_done, first_seen_ts);

CREATE TABLE IF NOT EXISTS funnel_minutes (
    minute_ts INTEGER PRIMARY KEY,
    non_nba_count INTEGER NOT NULL DEFAULT 0,
    unparsed_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS funnel_class_counts (
    minute_ts INTEGER NOT NULL,
    cross_game INTEGER NOT NULL,
    quantity_class TEXT NOT NULL,
    coverage INTEGER NOT NULL,
    band_class TEXT NOT NULL,
    has_target_cost INTEGER NOT NULL DEFAULT 0,
    target_cost_excludes_fees INTEGER NOT NULL DEFAULT -1,
    n INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (
        minute_ts, cross_game, quantity_class, coverage, band_class,
        has_target_cost, target_cost_excludes_fees
    )
);

CREATE TABLE IF NOT EXISTS runner_metrics (
    minute_ts INTEGER PRIMARY KEY,
    payload_json TEXT NOT NULL
);
"""

_RECORD_COLUMNS = (
    "rfq_id",
    "first_seen_ts",
    "received_ts",
    "market_ticker",
    "contracts_raw",
    "resolved_quantity",
    "quantity_status",
    "leg_count",
    "legs_json",
    "game_keys_json",
    "cross_game",
    "earliest_start_ts",
    "time_to_start_sec",
    "tts_bin",
    "consensus_coverage",
    "min_books",
    "fair_no",
    "hypothetical_price",
    "band_hypothetical",
    "eligibility_json",
    "decision_action",
    "decision_reason",
    "decision_arm",
    "decision_band",
    "decision_latency_ms",
    "audit_sample",
    "target_cost_dollars",
    "target_cost_excludes_fees",
)

_UPDATABLE_COLUMNS = frozenset({
    "eligibility_json",
    "decision_action",
    "decision_reason",
    "decision_arm",
    "decision_band",
    "decision_latency_ms",
    "earliest_start_ts",
    "time_to_start_sec",
    "tts_bin",
    "consensus_coverage",
    "min_books",
    "fair_no",
    "hypothetical_price",
    "band_hypothetical",
})


def quantity_status_for(
    contracts: float | None,
    target_cost_dollars: float | None,
) -> tuple[float | None, str]:
    """Classify request quantity under the venue rule without inventing authority."""
    if contracts is not None:
        return float(contracts), "resolved"
    if target_cost_dollars is not None:
        return None, "unknown_target_cost_only"
    return None, "missing"


def tts_bin(time_to_start_sec: float | None) -> str:
    """Bucket time-to-start in seconds into the funnel reporting bins."""
    if time_to_start_sec is None:
        return "unknown"
    if time_to_start_sec < 0.0:
        return "past"
    minutes = time_to_start_sec / 60.0
    if minutes < 10.0:
        return "0-10"
    if minutes < 30.0:
        return "10-30"
    if minutes < 60.0:
        return "30-60"
    if minutes < 90.0:
        return "60-90"
    if minutes < 120.0:
        return "90-120"
    return "120+"


def band_hypothetical(price: float | None, cfg: cand.CandidateConfig) -> str | None:
    """Classify `hypothetical_price` against `cfg.primary_band` and `cfg.secondary_band`."""
    if price is None:
        return None
    if cfg.primary_band[0] - 1e-12 <= price <= cfg.primary_band[1] + 1e-12:
        return "primary"
    if cfg.secondary_band[0] + 1e-12 < price <= cfg.secondary_band[1] + 1e-12:
        return "secondary"
    return "out"


def cross_game_flag(game_keys: Iterable[str | None], leg_count: int) -> int | None:
    """Return 1 if all legs have distinct non-null game keys (leg_count >= 2),
    0 if any two derivable game keys match, else None."""
    keys = list(game_keys)
    non_null = [k for k in keys if k is not None]
    if len(non_null) != len(set(non_null)):
        return 0
    if leg_count >= 2 and len(keys) == leg_count and len(non_null) == leg_count:
        return 1
    return None


def quantity_class(resolved_quantity: float | None) -> str:
    """Bucket `resolved_quantity` into retention/funnel quantity classes."""
    if resolved_quantity is None:
        return "unknown"
    q = float(resolved_quantity)
    if q == 1.0:
        return "one"
    if q > 1.0:
        return "larger"
    return "other"


def retention_protected(rec: dict) -> bool:
    """Return True for rows kept verbatim by funnel retention (candidate flow & selection cohort)."""
    return (
        rec.get("cross_game") == 1
        and rec.get("consensus_coverage") == 1
        and rec.get("band_hypothetical") is not None
    )


class FunnelStore:
    """Standalone SQLite WAL store for shadow NBA RFQ funnel observation."""

    def __init__(self, path: str, defer_commits: bool = False):
        self.path = os.path.expanduser(path)
        self._defer_commits = bool(defer_commits)
        parent = os.path.dirname(os.path.abspath(self.path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.executescript(_SCHEMA)
            cols = {r[1] for r in self._conn.execute("PRAGMA table_info(funnel_rfqs)").fetchall()}
            if "audit_sample" not in cols:
                self._conn.execute(
                    "ALTER TABLE funnel_rfqs ADD COLUMN audit_sample INTEGER NOT NULL DEFAULT 0"
                )
            if "target_cost_dollars" not in cols:
                self._conn.execute(
                    "ALTER TABLE funnel_rfqs ADD COLUMN target_cost_dollars REAL"
                )
            if "target_cost_excludes_fees" not in cols:
                self._conn.execute(
                    "ALTER TABLE funnel_rfqs ADD COLUMN target_cost_excludes_fees INTEGER"
                )
            cc_cols = {
                r[1] for r in self._conn.execute("PRAGMA table_info(funnel_class_counts)").fetchall()
            }
            if "has_target_cost" not in cc_cols or "target_cost_excludes_fees" not in cc_cols:
                has_tc_expr = "has_target_cost" if "has_target_cost" in cc_cols else "0"
                excl_expr = "target_cost_excludes_fees" if "target_cost_excludes_fees" in cc_cols else "-1"
                self._conn.execute("DROP TABLE IF EXISTS funnel_class_counts_new")
                self._conn.execute(
                    """
                    CREATE TABLE funnel_class_counts_new (
                        minute_ts INTEGER NOT NULL,
                        cross_game INTEGER NOT NULL,
                        quantity_class TEXT NOT NULL,
                        coverage INTEGER NOT NULL,
                        band_class TEXT NOT NULL,
                        has_target_cost INTEGER NOT NULL DEFAULT 0,
                        target_cost_excludes_fees INTEGER NOT NULL DEFAULT -1,
                        n INTEGER NOT NULL DEFAULT 0,
                        PRIMARY KEY (
                            minute_ts, cross_game, quantity_class, coverage, band_class,
                            has_target_cost, target_cost_excludes_fees
                        )
                    )
                    """
                )
                self._conn.execute(
                    f"""
                    INSERT INTO funnel_class_counts_new (
                        minute_ts, cross_game, quantity_class, coverage, band_class,
                        has_target_cost, target_cost_excludes_fees, n
                    )
                    SELECT minute_ts, cross_game, quantity_class, coverage, band_class,
                           {has_tc_expr}, {excl_expr}, n
                    FROM funnel_class_counts
                    """
                )
                self._conn.execute("DROP TABLE funnel_class_counts")
                self._conn.execute("ALTER TABLE funnel_class_counts_new RENAME TO funnel_class_counts")
            self._conn.commit()

    def _maybe_commit(self) -> None:
        if not self._defer_commits:
            self._conn.commit()

    def flush(self) -> None:
        """Commit any pending transaction when `defer_commits` is enabled."""
        with self._lock:
            if not self._defer_commits or not self._conn.in_transaction:
                return
            self._conn.commit()

    def record_rfq(self, rec: dict) -> bool:
        """Insert a new funnel RFQ row (`INSERT OR IGNORE`); return False if duplicate."""
        values = tuple(
            (0 if rec.get(col) is None else int(bool(rec.get(col))))
            if col == "audit_sample"
            else rec.get(col)
            for col in _RECORD_COLUMNS
        )
        placeholders = ",".join("?" for _ in _RECORD_COLUMNS)
        cols_sql = ",".join(_RECORD_COLUMNS)
        with self._lock:
            cur = self._conn.execute(
                f"INSERT OR IGNORE INTO funnel_rfqs ({cols_sql}) VALUES ({placeholders})",
                values,
            )
            self._maybe_commit()
            return cur.rowcount > 0

    def update_decision(self, rfq_id: str, fields: dict) -> None:
        """Update decision / eligibility / latency columns for an existing funnel row."""
        if not fields:
            return
        bad = set(fields) - _UPDATABLE_COLUMNS
        if bad:
            raise ValueError(f"unsupported funnel update columns: {sorted(bad)}")
        cols = list(fields.keys())
        assignments = ", ".join(f"{c} = ?" for c in cols)
        params = [fields[c] for c in cols] + [rfq_id]
        with self._lock:
            self._conn.execute(f"UPDATE funnel_rfqs SET {assignments} WHERE rfq_id = ?", params)
            self._maybe_commit()

    def pending_samples(self, now: float) -> list[dict]:
        """Return rows with `samples_done < 3` whose next due sample time <= `now`,
        ordered by `first_seen_ts`."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM funnel_rfqs
                WHERE samples_done < 3
                  AND (
                    (samples_done = 0 AND first_seen_ts + ? <= ?)
                    OR (samples_done = 1 AND first_seen_ts + ? <= ?)
                    OR (samples_done = 2 AND first_seen_ts + ? <= ?)
                  )
                ORDER BY first_seen_ts ASC
                """,
                (
                    SAMPLE_OFFSETS_SEC[0], now,
                    SAMPLE_OFFSETS_SEC[1], now,
                    SAMPLE_OFFSETS_SEC[2], now,
                ),
            ).fetchall()
        return [dict(r) for r in rows]

    def record_sample(self, rfq_id: str, which: str, fair: float | None) -> None:
        """Set one of `fair_t1`/`fair_t5`/`fair_t10` and increment `samples_done`."""
        if which not in SAMPLE_COLUMNS:
            raise ValueError(f"invalid sample column: {which!r}")
        with self._lock:
            self._conn.execute(
                f"UPDATE funnel_rfqs SET {which} = ?, samples_done = samples_done + 1 WHERE rfq_id = ?",
                (fair, rfq_id),
            )
            self._maybe_commit()

    def mark_deleted(self, rfq_id: str, ts: float) -> None:
        """Record the first `rfq_deleted` timestamp observed for a stored `rfq_id`."""
        with self._lock:
            self._conn.execute(
                "UPDATE funnel_rfqs SET deleted_ts = COALESCE(deleted_ts, ?) WHERE rfq_id = ?",
                (ts, rfq_id),
            )
            self._maybe_commit()

    def bump_minute(self, minute_ts: int, non_nba: int = 0, unparsed: int = 0) -> None:
        """Increment per-minute skipped firehose counters."""
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO funnel_minutes (minute_ts, non_nba_count, unparsed_count)
                VALUES (?, ?, ?)
                ON CONFLICT(minute_ts) DO UPDATE SET
                    non_nba_count = non_nba_count + excluded.non_nba_count,
                    unparsed_count = unparsed_count + excluded.unparsed_count
                """,
                (int(minute_ts), int(non_nba), int(unparsed)),
            )
            self._maybe_commit()

    def bump_class_count(
        self,
        minute_ts: int,
        cross_game: int,
        quantity_class: str,
        coverage: int,
        band_class: str,
        n: int = 1,
        has_target_cost: int = 0,
        target_cost_excludes_fees: int = -1,
    ) -> None:
        """Increment per-minute retention counter for non-protected NBA RFQs."""
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO funnel_class_counts (
                    minute_ts, cross_game, quantity_class, coverage, band_class,
                    has_target_cost, target_cost_excludes_fees, n
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(
                    minute_ts, cross_game, quantity_class, coverage, band_class,
                    has_target_cost, target_cost_excludes_fees
                )
                DO UPDATE SET n = n + excluded.n
                """,
                (
                    int(minute_ts),
                    int(cross_game),
                    str(quantity_class),
                    int(coverage),
                    str(band_class),
                    int(has_target_cost),
                    int(target_cost_excludes_fees),
                    int(n),
                ),
            )
            self._maybe_commit()

    def record_metrics(self, minute_ts: int, payload: dict) -> None:
        """Persist one completed minute of runner metrics JSON."""
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO runner_metrics (minute_ts, payload_json) VALUES (?, ?)",
                (int(minute_ts), json.dumps(payload, sort_keys=True)),
            )
            self._maybe_commit()

    def class_count_totals(self) -> list[dict]:
        """Return aggregated retention counters summed across all minutes."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT cross_game, quantity_class, coverage, band_class,
                       has_target_cost, target_cost_excludes_fees, SUM(n) AS n
                FROM funnel_class_counts
                GROUP BY 1, 2, 3, 4, 5, 6
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def metrics_rows(self) -> list[dict]:
        """Return all persisted `runner_metrics` rows ordered by `minute_ts`."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT minute_ts, payload_json FROM runner_metrics ORDER BY minute_ts"
            ).fetchall()
        return [
            {"minute_ts": int(r["minute_ts"]), "payload": json.loads(r["payload_json"])}
            for r in rows
        ]

    def get_rfq(self, rfq_id: str) -> dict | None:
        """Return a stored funnel row as a dict, or None if absent."""
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM funnel_rfqs WHERE rfq_id = ?",
                (rfq_id,),
            ).fetchone()
        return dict(row) if row is not None else None

    def get_minute(self, minute_ts: int) -> dict | None:
        """Return one `funnel_minutes` row as a dict, or None if absent."""
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM funnel_minutes WHERE minute_ts = ?",
                (int(minute_ts),),
            ).fetchone()
        return dict(row) if row is not None else None

    def close(self) -> None:
        """Flush any pending deferred writes and close the SQLite connection."""
        with self._lock:
            try:
                self.flush()
            finally:
                self._conn.close()


_WRITER_COMMIT_INTERVAL_S = 1.0
_WRITER_COMMIT_OPS = 1000


class FunnelWriter:
    """Async single-writer wrapper keeping all FunnelStore writes off the decision path.

    Wraps a `FunnelStore` constructed with `defer_commits=True`. All write methods
    enqueue non-blocking FIFO ops and never raise; on queue overflow or store failure,
    subsequent ops are discarded and counted in `dropped_ops` while keeping producers
    unblocked.
    """

    def __init__(
        self,
        store: FunnelStore,
        *,
        maxsize: int = 50_000,
        on_error: Callable[[Exception], None] | None = None,
    ):
        self._store = store
        self._on_error = on_error
        self._queue: queue.Queue = queue.Queue(maxsize=int(maxsize))
        self._state_lock = threading.Lock()
        self._failed: Exception | None = None
        self._error_reported = False
        self._dropped_ops = 0
        self._last_enqueued_kind: str | None = None
        self._closed = False
        self._thread = threading.Thread(
            target=self._loop, name="funnel-writer", daemon=True
        )
        self._thread.start()

    @property
    def failed(self) -> Exception | None:
        with self._state_lock:
            return self._failed

    @property
    def dropped_ops(self) -> int:
        with self._state_lock:
            return self._dropped_ops

    @property
    def healthy(self) -> bool:
        return self.failed is None

    def _record_failure(self, exc: Exception) -> None:
        report = False
        with self._state_lock:
            if self._failed is None:
                self._failed = exc
            if not self._error_reported:
                self._error_reported = True
                report = True
        if report and self._on_error is not None:
            try:
                self._on_error(exc)
            except Exception:  # noqa: BLE001
                pass

    def _enqueue(self, op: str, args: tuple) -> bool:
        with self._state_lock:
            if self._closed or self._failed is not None:
                self._dropped_ops += 1
                return False
            try:
                self._queue.put_nowait((op, args))
                self._last_enqueued_kind = op
                return True
            except queue.Full:
                self._dropped_ops += 1
                return False

    def _loop(self) -> None:
        ops_since_commit = 0
        last_commit_mono = time.monotonic()

        def _commit_if_needed(force: bool = False) -> None:
            nonlocal ops_since_commit, last_commit_mono
            if self.failed is not None:
                return
            now_m = time.monotonic()
            if (
                force
                or self._queue.empty()
                or ops_since_commit >= _WRITER_COMMIT_OPS
                or (now_m - last_commit_mono) >= _WRITER_COMMIT_INTERVAL_S
            ):
                try:
                    self._store.flush()
                    ops_since_commit = 0
                    last_commit_mono = now_m
                except Exception as exc:  # noqa: BLE001
                    self._record_failure(exc)

        while True:
            try:
                op, args = self._queue.get(timeout=0.25)
            except queue.Empty:
                if ops_since_commit > 0:
                    _commit_if_needed(force=True)
                continue

            if op == "stop":
                _commit_if_needed(force=True)
                return

            if op == "barrier":
                (ev,) = args
                _commit_if_needed(force=True)
                ev.set()
                continue

            if op == "flush":
                _commit_if_needed(force=True)
                continue

            if self.failed is not None:
                with self._state_lock:
                    self._dropped_ops += 1
                continue

            try:
                if op == "record_rfq":
                    self._store.record_rfq(*args)
                elif op == "update_decision":
                    self._store.update_decision(*args)
                elif op == "record_sample":
                    self._store.record_sample(*args)
                elif op == "mark_deleted":
                    self._store.mark_deleted(*args)
                elif op == "bump_minute":
                    self._store.bump_minute(*args)
                elif op == "bump_class_count":
                    self._store.bump_class_count(*args)
                elif op == "record_metrics":
                    self._store.record_metrics(*args)
                ops_since_commit += 1
            except Exception as exc:  # noqa: BLE001
                self._record_failure(exc)
                with self._state_lock:
                    self._dropped_ops += 1
                continue

            _commit_if_needed(force=False)

    # ---- non-blocking write methods ----
    def record_rfq(self, rec: dict) -> bool:
        return self._enqueue("record_rfq", (dict(rec),))

    def update_decision(self, rfq_id: str, fields: dict) -> None:
        self._enqueue("update_decision", (rfq_id, dict(fields)))

    def record_sample(self, rfq_id: str, which: str, fair: float | None) -> None:
        self._enqueue("record_sample", (rfq_id, which, fair))

    def mark_deleted(self, rfq_id: str, ts: float) -> None:
        self._enqueue("mark_deleted", (rfq_id, ts))

    def bump_minute(self, minute_ts: int, non_nba: int = 0, unparsed: int = 0) -> None:
        self._enqueue("bump_minute", (minute_ts, non_nba, unparsed))

    def bump_class_count(
        self,
        minute_ts: int,
        cross_game: int,
        quantity_class: str,
        coverage: int,
        band_class: str,
        n: int = 1,
        has_target_cost: int = 0,
        target_cost_excludes_fees: int = -1,
    ) -> None:
        self._enqueue(
            "bump_class_count",
            (
                minute_ts,
                cross_game,
                quantity_class,
                coverage,
                band_class,
                n,
                has_target_cost,
                target_cost_excludes_fees,
            ),
        )

    def record_metrics(self, minute_ts: int, payload: dict) -> None:
        self._enqueue("record_metrics", (minute_ts, dict(payload)))

    # ---- read delegates ----
    def pending_samples(self, now: float) -> list[dict]:
        return self._store.pending_samples(now)

    def get_rfq(self, rfq_id: str) -> dict | None:
        return self._store.get_rfq(rfq_id)

    def get_minute(self, minute_ts: int) -> dict | None:
        return self._store.get_minute(minute_ts)

    def class_count_totals(self) -> list[dict]:
        return self._store.class_count_totals()

    def metrics_rows(self) -> list[dict]:
        return self._store.metrics_rows()

    # ---- lifecycle ----
    def flush(self) -> None:
        """Enqueue a coalesced commit op without blocking."""
        with self._state_lock:
            if self._closed or self._failed is not None:
                return
            if self._last_enqueued_kind == "flush":
                return
            try:
                self._queue.put_nowait(("flush", ()))
                self._last_enqueued_kind = "flush"
            except queue.Full:
                self._dropped_ops += 1

    def flush_wait(self, timeout: float = 10.0) -> bool:
        """Enqueue a commit barrier and wait up to `timeout` seconds for completion."""
        ev = threading.Event()
        end = time.monotonic() + float(timeout)
        try:
            self._queue.put(("barrier", (ev,)), timeout=max(0.0, end - time.monotonic()))
        except queue.Full:
            return False
        remaining = max(0.0, end - time.monotonic())
        return ev.wait(timeout=remaining)

    def close(self, timeout: float = 10.0) -> None:
        """Drain queued writes, flush, stop writer thread, and close the store. Idempotent."""
        with self._state_lock:
            if self._closed:
                return
            self._closed = True
        end = time.monotonic() + float(timeout)
        if self._thread.is_alive():
            self.flush_wait(timeout=max(0.0, end - time.monotonic()))
            try:
                self._queue.put(("stop", ()), timeout=max(0.0, end - time.monotonic()))
            except queue.Full:
                pass
            self._thread.join(timeout=max(0.0, end - time.monotonic()))
        if not self._thread.is_alive():
            self._store.close()
