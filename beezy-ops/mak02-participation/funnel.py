"""
mak02-participation/funnel.py -- shadow SQLite funnel store for observable NBA RFQs.

Purely observational: never influences any trading decision or writes to the campaign
journal. Uses its own SQLite connection in WAL mode.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from typing import Iterable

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
    fair_t1 REAL,
    fair_t5 REAL,
    fair_t10 REAL,
    samples_done INTEGER NOT NULL DEFAULT 0,
    deleted_ts REAL
);
CREATE INDEX IF NOT EXISTS ix_funnel_pending ON funnel_rfqs(samples_done, first_seen_ts);

CREATE TABLE IF NOT EXISTS funnel_minutes (
    minute_ts INTEGER PRIMARY KEY,
    non_nba_count INTEGER NOT NULL DEFAULT 0,
    unparsed_count INTEGER NOT NULL DEFAULT 0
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
        values = tuple(rec.get(col) for col in _RECORD_COLUMNS)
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
