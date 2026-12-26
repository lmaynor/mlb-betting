"""
OPS-225 S1 leg-level CLV store (own SQLite WAL database).

Sign convention:
  For a leg whose selected side has consensus probability `p`,
      leg_clv = p_at_quote - p_at_close
  (probability points; x100 = cents). Positive means the selected side became
  LESS likely after we quoted (the move favored our NO position). Negative is
  adverse selection. The prereg's read bar (mean leg CLV >= -0.5c) and auto-halt
  (< -1.5c) use this signed value.
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time

from runner import bb_event_to_game_key

CLOSE_MAX_AGE_S = 900
CLOSE_DEADLINE_S = 3600

_SCHEMA = """
CREATE TABLE IF NOT EXISTS clv_prints (
    rfq_id TEXT PRIMARY KEY,
    quote_id TEXT,
    band TEXT,
    quote_price REAL,
    fair_no REAL,
    reserve REAL,
    minutes_out REAL,
    submitted_ts REAL,
    filled INTEGER NOT NULL DEFAULT 0,
    closed INTEGER NOT NULL DEFAULT 0,
    legs_observed INTEGER NOT NULL DEFAULT 0,
    legs_missing INTEGER NOT NULL DEFAULT 0,
    state TEXT NOT NULL DEFAULT 'recorded',
    version INTEGER NOT NULL DEFAULT 1,
    mean_leg_clv REAL,
    closed_ts REAL,
    quarantine_reason TEXT
);

CREATE TABLE IF NOT EXISTS clv_legs (
    rfq_id TEXT NOT NULL,
    leg_seq INTEGER NOT NULL,
    ticker TEXT NOT NULL,
    side TEXT NOT NULL,
    game_key TEXT NOT NULL,
    start_ts REAL NOT NULL,
    p_quote REAL NOT NULL,
    p_close REAL,
    leg_clv REAL,
    close_obs_ts REAL,
    close_status TEXT,
    PRIMARY KEY (rfq_id, leg_seq)
);

CREATE TABLE IF NOT EXISTS clv_close_obs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bb_event TEXT NOT NULL,
    ticker TEXT NOT NULL,
    side TEXT NOT NULL,
    p_selected REAL NOT NULL,
    obs_ts REAL NOT NULL,
    capture_ts REAL NOT NULL,
    conservative_ts REAL,
    newest_ts REAL,
    n_books INTEGER
);

-- NOTE: ix_clv_close_obs_lookup is created in _migrate(), not here: on a
-- legacy store whose clv_close_obs predates capture_ts, CREATE TABLE above is
-- a no-op and an index on capture_ts would fail before migration can run.
"""


class ClvStore:
    """SQLite WAL store tracking quote-time and closing leg consensus probabilities."""

    def __init__(self, path: str):
        self.path = os.path.expanduser(path)
        parent = os.path.dirname(os.path.abspath(self.path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.executescript(_SCHEMA)
            self._migrate()
            self._conn.commit()

    def _table_columns(self, table: str) -> set[str]:
        rows = self._conn.execute(f"PRAGMA table_info({table})").fetchall()
        return {str(r["name"]) for r in rows}

    def _migrate(self) -> None:
        print_cols = self._table_columns("clv_prints")
        for col, ddl in (
            ("minutes_out", "REAL"),
            ("legs_observed", "INTEGER NOT NULL DEFAULT 0"),
            ("legs_missing", "INTEGER NOT NULL DEFAULT 0"),
            ("state", "TEXT NOT NULL DEFAULT 'recorded'"),
            ("version", "INTEGER NOT NULL DEFAULT 1"),
            ("quarantine_reason", "TEXT"),
        ):
            if col not in print_cols:
                self._conn.execute(f"ALTER TABLE clv_prints ADD COLUMN {col} {ddl}")

        obs_info = self._conn.execute("PRAGMA table_info(clv_close_obs)").fetchall()
        obs_cols = {str(r["name"]) for r in obs_info}
        if "id" not in obs_cols or "capture_ts" not in obs_cols:
            # Rebuild clv_close_obs retaining ALL captures per (bb_event, ticker, side).
            # Legacy NULL bb_event rows migrate under '' so they never validate against real events.
            self._conn.execute("DROP TABLE IF EXISTS clv_close_obs_new")
            self._conn.execute(
                """
                CREATE TABLE clv_close_obs_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    bb_event TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    side TEXT NOT NULL,
                    p_selected REAL NOT NULL,
                    obs_ts REAL NOT NULL,
                    capture_ts REAL NOT NULL,
                    conservative_ts REAL,
                    newest_ts REAL,
                    n_books INTEGER
                )
                """
            )
            bb_expr = "COALESCE(bb_event, '')" if "bb_event" in obs_cols else "''"
            cap_expr = "COALESCE(capture_ts, obs_ts)" if "capture_ts" in obs_cols else "obs_ts"
            cons_expr = "conservative_ts" if "conservative_ts" in obs_cols else "NULL"
            new_expr = "newest_ts" if "newest_ts" in obs_cols else "NULL"
            nbooks_expr = "n_books" if "n_books" in obs_cols else "NULL"
            self._conn.execute(
                f"""
                INSERT INTO clv_close_obs_new (
                    bb_event, ticker, side, p_selected, obs_ts, capture_ts,
                    conservative_ts, newest_ts, n_books
                )
                SELECT {bb_expr}, ticker, side, p_selected, obs_ts, {cap_expr},
                       {cons_expr}, {new_expr}, {nbooks_expr}
                FROM clv_close_obs
                ORDER BY {cap_expr} ASC, rowid ASC
                """
            )
            self._conn.execute("DROP TABLE clv_close_obs")
            self._conn.execute("ALTER TABLE clv_close_obs_new RENAME TO clv_close_obs")
        self._conn.execute(
            """
            CREATE INDEX IF NOT EXISTS ix_clv_close_obs_lookup
                ON clv_close_obs (bb_event, ticker, side, capture_ts DESC)
            """
        )

        leg_cols = self._table_columns("clv_legs")
        if "leg_seq" not in leg_cols:
            # Rebuild clv_legs preserving rows in rowid order, assigning per-rfq leg_seq.
            self._conn.execute(
                """
                CREATE TABLE clv_legs_new (
                    rfq_id TEXT NOT NULL,
                    leg_seq INTEGER NOT NULL,
                    ticker TEXT NOT NULL,
                    side TEXT NOT NULL,
                    game_key TEXT NOT NULL,
                    start_ts REAL NOT NULL,
                    p_quote REAL NOT NULL,
                    p_close REAL,
                    leg_clv REAL,
                    close_obs_ts REAL,
                    close_status TEXT,
                    PRIMARY KEY (rfq_id, leg_seq)
                )
                """
            )
            old_rows = self._conn.execute(
                """
                SELECT rowid, rfq_id, ticker, side, game_key, start_ts, p_quote, p_close, leg_clv
                FROM clv_legs
                ORDER BY rfq_id ASC, rowid ASC
                """
            ).fetchall()
            seq_by_rfq: dict[str, int] = {}
            for r in old_rows:
                rid = r["rfq_id"]
                seq = seq_by_rfq.get(rid, 0)
                seq_by_rfq[rid] = seq + 1
                close_status = "observed" if r["p_close"] is not None else None
                self._conn.execute(
                    """
                    INSERT INTO clv_legs_new (
                        rfq_id, leg_seq, ticker, side, game_key, start_ts,
                        p_quote, p_close, leg_clv, close_obs_ts, close_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
                    """,
                    (
                        rid,
                        seq,
                        r["ticker"],
                        r["side"],
                        r["game_key"],
                        r["start_ts"],
                        r["p_quote"],
                        r["p_close"],
                        r["leg_clv"],
                        close_status,
                    ),
                )
            self._conn.execute("DROP TABLE clv_legs")
            self._conn.execute("ALTER TABLE clv_legs_new RENAME TO clv_legs")
        else:
            for col, ddl in (
                ("close_obs_ts", "REAL"),
                ("close_status", "TEXT"),
            ):
                if col not in leg_cols:
                    self._conn.execute(f"ALTER TABLE clv_legs ADD COLUMN {col} {ddl}")

    def record_print(
        self,
        rfq_id: str,
        quote_id: str | None = None,
        band: str | None = None,
        quote_price: float | None = None,
        fair_no: float | None = None,
        reserve: float | None = None,
        ts: float = 0.0,
        legs: list[dict] = (),
        *,
        state: str = "recorded",
        minutes_out: float | None = None,
    ) -> None:
        """Record a print (outbox `state='intent'` or `state='recorded'`) and its legs.

        On the void-reuse conflict-update path (`clv_prints.state = 'void'`), bumps
        `version = version + 1`, deletes existing `clv_legs` for `rfq_id`, and inserts
        the new legs in the same transaction.
        """
        q_price_val = None if quote_price is None else float(quote_price)
        fair_val = None if fair_no is None else float(fair_no)
        res_val = None if reserve is None else float(reserve)
        min_out_val = None if minutes_out is None else float(minutes_out)
        with self._lock:
            existing = self._conn.execute(
                "SELECT state FROM clv_prints WHERE rfq_id = ?",
                (rfq_id,),
            ).fetchone()
            was_void = existing is not None and existing["state"] == "void"
            self._conn.execute(
                """
                INSERT INTO clv_prints (
                    rfq_id, quote_id, band, quote_price, fair_no, reserve,
                    minutes_out, submitted_ts, state, version
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(rfq_id) DO UPDATE SET
                    quote_id = excluded.quote_id,
                    band = excluded.band,
                    quote_price = excluded.quote_price,
                    fair_no = excluded.fair_no,
                    reserve = excluded.reserve,
                    minutes_out = COALESCE(excluded.minutes_out, clv_prints.minutes_out),
                    submitted_ts = excluded.submitted_ts,
                    filled = 0,
                    closed = 0,
                    legs_observed = 0,
                    legs_missing = 0,
                    mean_leg_clv = NULL,
                    closed_ts = NULL,
                    state = excluded.state,
                    version = clv_prints.version + 1
                WHERE clv_prints.state = 'void'
                """,
                (
                    rfq_id,
                    quote_id,
                    band,
                    q_price_val,
                    fair_val,
                    res_val,
                    min_out_val,
                    float(ts),
                    str(state),
                ),
            )
            if was_void:
                self._conn.execute(
                    "DELETE FROM clv_legs WHERE rfq_id = ?",
                    (rfq_id,),
                )
            for leg_seq, leg in enumerate(legs):
                self._conn.execute(
                    """
                    INSERT OR IGNORE INTO clv_legs (
                        rfq_id, leg_seq, ticker, side, game_key, start_ts, p_quote
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rfq_id,
                        leg_seq,
                        str(leg["ticker"]),
                        str(leg["side"]).lower(),
                        str(leg["game_key"]),
                        float(leg["start_ts"]),
                        float(leg["p_quote"]),
                    ),
                )
            self._conn.commit()

    def get_print_legs(self, rfq_id: str) -> list[dict]:
        """Return `clv_legs` rows for `rfq_id` ordered by `leg_seq`."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM clv_legs WHERE rfq_id = ? ORDER BY leg_seq ASC",
                (rfq_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def replace_print_legs(self, rfq_id: str, legs: list[dict]) -> None:
        """Delete and re-insert `clv_legs` for `rfq_id` atomically in one transaction."""
        with self._lock:
            self._conn.execute(
                "DELETE FROM clv_legs WHERE rfq_id = ?",
                (rfq_id,),
            )
            for leg_seq, leg in enumerate(legs):
                self._conn.execute(
                    """
                    INSERT INTO clv_legs (
                        rfq_id, leg_seq, ticker, side, game_key, start_ts, p_quote
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rfq_id,
                        leg_seq,
                        str(leg["ticker"]),
                        str(leg["side"]).lower(),
                        str(leg["game_key"]),
                        float(leg["start_ts"]),
                        float(leg["p_quote"]),
                    ),
                )
            self._conn.execute(
                """
                UPDATE clv_prints
                SET legs_observed = 0, legs_missing = 0, closed = 0,
                    mean_leg_clv = NULL, closed_ts = NULL
                WHERE rfq_id = ?
                """,
                (rfq_id,),
            )
            self._conn.commit()

    def update_print_send(
        self,
        rfq_id: str,
        quote_id: str,
        band: str,
        quote_price: float,
        fair_no: float,
        reserve: float,
        ts: float,
        *,
        minutes_out: float | None = None,
    ) -> None:
        """Complete an outbox `intent` row with the actual sent quote fields and mark `recorded`."""
        min_out_val = None if minutes_out is None else float(minutes_out)
        with self._lock:
            self._conn.execute(
                """
                UPDATE clv_prints
                SET quote_id = ?,
                    band = ?,
                    quote_price = ?,
                    fair_no = ?,
                    reserve = ?,
                    minutes_out = COALESCE(?, minutes_out),
                    submitted_ts = ?,
                    state = 'recorded'
                WHERE rfq_id = ? AND state != 'quarantined'
                """,
                (
                    quote_id,
                    band,
                    float(quote_price),
                    float(fair_no),
                    float(reserve),
                    min_out_val,
                    float(ts),
                    rfq_id,
                ),
            )
            self._conn.commit()

    def void_print(self, rfq_id: str) -> None:
        """Mark an outbox print `void` (excluded from accounting and reconciliation)."""
        with self._lock:
            self._conn.execute(
                "UPDATE clv_prints SET state = 'void' WHERE rfq_id = ? AND state != 'quarantined'",
                (rfq_id,),
            )
            self._conn.commit()

    def quarantine_print(self, rfq_id: str, reason: str = "") -> None:
        """Mark a print `quarantined` (excluded from close capture, halt mean, and read)."""
        with self._lock:
            self._conn.execute(
                "UPDATE clv_prints SET state = 'quarantined', quarantine_reason = ? WHERE rfq_id = ?",
                (str(reason), rfq_id),
            )
            self._conn.commit()

    def get_print(self, rfq_id: str) -> dict | None:
        """Return the `clv_prints` row for `rfq_id`, or None."""
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM clv_prints WHERE rfq_id = ?",
                (rfq_id,),
            ).fetchone()
        return dict(row) if row is not None else None

    def mark_filled(self, rfq_id: str) -> None:
        """Mark the print for `rfq_id` as filled (excluding void and quarantined prints)."""
        with self._lock:
            self._conn.execute(
                "UPDATE clv_prints SET filled = 1 WHERE rfq_id = ? AND state NOT IN ('void', 'quarantined')",
                (rfq_id,),
            )
            self._conn.commit()

    @staticmethod
    def _is_valid_pregame_obs(
        row,
        start_ts: float | None,
        max_age_s: float = CLOSE_MAX_AGE_S,
    ) -> bool:
        if start_ts is None:
            return False
        start_val = float(start_ts)
        try:
            raw_cap = row["capture_ts"]
        except (KeyError, IndexError, TypeError):
            raw_cap = None
        if raw_cap is None:
            return False
        cap_ts = float(raw_cap)
        if cap_ts >= start_val:
            return False
        obs_ts = float(row["obs_ts"])
        cons_ts = float(row["conservative_ts"]) if row["conservative_ts"] is not None else obs_ts
        if obs_ts >= start_val or cons_ts >= start_val:
            return False
        bound = float(max_age_s) + 1e-9
        if (start_val - obs_ts) > bound or (start_val - cons_ts) > bound:
            return False
        return True

    def record_close_observation(
        self,
        ticker: str,
        side: str,
        p_selected: float,
        obs_ts: float,
        *,
        bb_event: str | None = None,
        capture_ts: float | None = None,
        conservative_ts: float | None = None,
        newest_ts: float | None = None,
        n_books: int | None = None,
    ) -> None:
        """Persist a pregame close observation for `(bb_event, ticker, side)`.

        Retains all captures rather than overwriting prior observations so an invalid
        later capture never discards or shadows an earlier valid pregame observation.
        """
        side_l = str(side).lower()
        event_key = "" if bb_event is None else str(bb_event)
        cap_ts = time.time() if capture_ts is None else float(capture_ts)
        cons_ts = float(obs_ts) if conservative_ts is None else float(conservative_ts)
        newest_val = None if newest_ts is None else float(newest_ts)
        n_books_val = None if n_books is None else int(n_books)
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO clv_close_obs (
                    bb_event, ticker, side, p_selected, obs_ts, capture_ts,
                    conservative_ts, newest_ts, n_books
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_key,
                    str(ticker),
                    side_l,
                    float(p_selected),
                    cons_ts,
                    cap_ts,
                    cons_ts if conservative_ts is not None else None,
                    newest_val,
                    n_books_val,
                ),
            )
            self._conn.commit()

    def get_close_observation(
        self,
        ticker: str,
        side: str,
        *,
        bb_event: str | None = None,
        start_ts: float | None = None,
        max_age_s: float = CLOSE_MAX_AGE_S,
    ) -> dict | None:
        """Return the latest (optionally valid pregame) close observation for `(ticker, side)`."""
        side_l = str(side).lower()
        with self._lock:
            if bb_event is not None:
                rows = self._conn.execute(
                    """
                    SELECT bb_event, ticker, side, p_selected, obs_ts, capture_ts,
                           conservative_ts, newest_ts, n_books
                    FROM clv_close_obs
                    WHERE bb_event = ? AND ticker = ? AND side = ?
                    ORDER BY capture_ts DESC, id DESC
                    """,
                    (str(bb_event), str(ticker), side_l),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    """
                    SELECT bb_event, ticker, side, p_selected, obs_ts, capture_ts,
                           conservative_ts, newest_ts, n_books
                    FROM clv_close_obs
                    WHERE ticker = ? AND side = ?
                    ORDER BY capture_ts DESC, id DESC
                    """,
                    (str(ticker), side_l),
                ).fetchall()
        for r in rows:
            if start_ts is not None and not self._is_valid_pregame_obs(
                r, float(start_ts), max_age_s=max_age_s
            ):
                continue
            return dict(r)
        return None

    def get_close_observation_for_game(
        self,
        ticker: str,
        side: str,
        game_key: str,
        *,
        start_ts: float | None = None,
        max_age_s: float = CLOSE_MAX_AGE_S,
    ) -> dict | None:
        """Return the latest (and when `start_ts` is given, valid pregame) close observation
        for `(ticker, side)` whose `bb_event` maps to `game_key`.

        Legacy empty/NULL `bb_event` rows never validate against a game.
        """
        side_l = str(side).lower()
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT bb_event, ticker, side, p_selected, obs_ts, capture_ts,
                       conservative_ts, newest_ts, n_books
                FROM clv_close_obs
                WHERE ticker = ? AND side = ?
                ORDER BY capture_ts DESC, id DESC
                """,
                (str(ticker), side_l),
            ).fetchall()
        for r in rows:
            ev = str(r["bb_event"] or "")
            if not ev:
                continue
            if bb_event_to_game_key(ev) != game_key:
                continue
            if start_ts is not None and not self._is_valid_pregame_obs(
                r, float(start_ts), max_age_s=max_age_s
            ):
                continue
            return dict(r)
        return None

    def has_close_observation(self, ticker: str, side: str) -> bool:
        """Return True if any close observation row exists for `(ticker, side)`."""
        side_l = str(side).lower()
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM clv_close_obs WHERE ticker = ? AND side = ? LIMIT 1",
                (str(ticker), side_l),
            ).fetchone()
        return row is not None

    def _resolve_print_if_complete_locked(self, rfq_id: str, ts_val: float) -> bool:
        leg_rows = self._conn.execute(
            "SELECT close_status, leg_clv FROM clv_legs WHERE rfq_id = ?",
            (rfq_id,),
        ).fetchall()
        n_obs = sum(1 for r in leg_rows if r["close_status"] == "observed")
        n_miss = sum(1 for r in leg_rows if r["close_status"] == "missing")
        self._conn.execute(
            "UPDATE clv_prints SET legs_observed = ?, legs_missing = ? WHERE rfq_id = ?",
            (n_obs, n_miss, rfq_id),
        )
        completed = False
        if leg_rows and all(r["close_status"] in ("observed", "missing") for r in leg_rows):
            obs_clvs = [
                float(r["leg_clv"])
                for r in leg_rows
                if r["close_status"] == "observed" and r["leg_clv"] is not None
            ]
            mean_clv = (sum(obs_clvs) / len(obs_clvs)) if obs_clvs else None
            cur = self._conn.execute(
                """
                UPDATE clv_prints
                SET closed = 1, mean_leg_clv = ?, closed_ts = ?
                WHERE rfq_id = ? AND closed = 0
                """,
                (mean_clv, ts_val, rfq_id),
            )
            completed = cur.rowcount > 0
        return completed

    def record_leg_close(
        self,
        rfq_id: str,
        leg_seq: int,
        p_close: float,
        closed_ts: float | None = None,
        *,
        close_obs_ts: float | None = None,
    ) -> bool:
        """Record closing probability for leg `leg_seq`; close the print if all legs are resolved."""
        ts_val = time.time() if closed_ts is None else float(closed_ts)
        obs_ts_val = None if close_obs_ts is None else float(close_obs_ts)
        with self._lock:
            row = self._conn.execute(
                "SELECT p_quote FROM clv_legs WHERE rfq_id = ? AND leg_seq = ?",
                (rfq_id, int(leg_seq)),
            ).fetchone()
            if row is None:
                return False
            leg_clv = float(row["p_quote"]) - float(p_close)
            self._conn.execute(
                """
                UPDATE clv_legs
                SET p_close = ?, leg_clv = ?, close_obs_ts = ?, close_status = 'observed'
                WHERE rfq_id = ? AND leg_seq = ?
                """,
                (float(p_close), leg_clv, obs_ts_val, rfq_id, int(leg_seq)),
            )
            completed = self._resolve_print_if_complete_locked(rfq_id, ts_val)
            self._conn.commit()
            return completed

    def record_missing_close(
        self,
        rfq_id: str,
        leg_seq: int,
        ts: float,
    ) -> bool:
        """Record an explicitly missing close for leg `leg_seq` (no zero imputation)."""
        ts_val = float(ts)
        with self._lock:
            row = self._conn.execute(
                "SELECT p_quote FROM clv_legs WHERE rfq_id = ? AND leg_seq = ?",
                (rfq_id, int(leg_seq)),
            ).fetchone()
            if row is None:
                return False
            self._conn.execute(
                """
                UPDATE clv_legs
                SET p_close = NULL, leg_clv = NULL, close_obs_ts = NULL, close_status = 'missing'
                WHERE rfq_id = ? AND leg_seq = ?
                """,
                (rfq_id, int(leg_seq)),
            )
            completed = self._resolve_print_if_complete_locked(rfq_id, ts_val)
            self._conn.commit()
            return completed

    def open_print_legs(self) -> list[dict]:
        """Return legs belonging to unclosed, non-void, non-quarantined prints."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT l.rfq_id, l.leg_seq, l.ticker, l.side, l.game_key, l.start_ts,
                       l.p_quote, l.p_close, l.leg_clv, l.close_obs_ts, l.close_status
                FROM clv_legs l
                JOIN clv_prints p ON p.rfq_id = l.rfq_id
                WHERE p.closed = 0 AND p.state NOT IN ('void', 'quarantined')
                ORDER BY l.start_ts ASC, l.rfq_id ASC, l.leg_seq ASC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def fills_clv(self) -> tuple[int, float | None, int]:
        """Return `(n_filled_resolved_prints, pooled_mean_leg_clv, observed_leg_count)`."""
        with self._lock:
            n_prints = int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM clv_prints WHERE filled = 1 AND closed = 1 AND state NOT IN ('void', 'quarantined')"
                ).fetchone()[0]
            )
            leg_rows = self._conn.execute(
                """
                SELECT l.leg_clv
                FROM clv_legs l
                JOIN clv_prints p ON p.rfq_id = l.rfq_id
                WHERE p.filled = 1
                  AND p.closed = 1
                  AND p.state NOT IN ('void', 'quarantined')
                  AND l.close_status = 'observed'
                  AND l.leg_clv IS NOT NULL
                """
            ).fetchall()
        total_legs = len(leg_rows)
        if total_legs == 0:
            return n_prints, None, 0
        mean_clv = sum(float(r[0]) for r in leg_rows) / total_legs
        return n_prints, mean_clv, total_legs

    def fills_accounting(self) -> dict:
        """Return detailed accounting across non-void/non-quarantined filled prints plus quarantine counts."""
        with self._lock:
            prints = self._conn.execute(
                """
                SELECT rfq_id, closed, legs_observed, legs_missing
                FROM clv_prints
                WHERE filled = 1 AND state NOT IN ('void', 'quarantined')
                """
            ).fetchall()
            leg_rows = self._conn.execute(
                """
                SELECT l.leg_clv, l.close_status, p.closed, p.legs_missing
                FROM clv_legs l
                JOIN clv_prints p ON p.rfq_id = l.rfq_id
                WHERE p.filled = 1 AND p.state NOT IN ('void', 'quarantined')
                """
            ).fetchall()
            prints_quarantined = int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM clv_prints WHERE state = 'quarantined'"
                ).fetchone()[0]
            )
            legs_quarantined = int(
                self._conn.execute(
                    """
                    SELECT COUNT(*)
                    FROM clv_legs l
                    JOIN clv_prints p ON p.rfq_id = l.rfq_id
                    WHERE p.state = 'quarantined'
                    """
                ).fetchone()[0]
            )

        fills_total = len(prints)
        fills_fully_observed = sum(
            1 for p in prints if p["closed"] == 1 and int(p["legs_missing"]) == 0
        )
        fills_with_missing_legs = sum(
            1 for p in prints if int(p["legs_missing"]) > 0
        )
        fills_unresolved = sum(1 for p in prints if p["closed"] == 0)

        legs_total = len(leg_rows)
        obs_all = [
            float(r["leg_clv"])
            for r in leg_rows
            if r["close_status"] == "observed" and r["leg_clv"] is not None
        ]
        obs_full = [
            float(r["leg_clv"])
            for r in leg_rows
            if r["close_status"] == "observed"
            and r["leg_clv"] is not None
            and r["closed"] == 1
            and int(r["legs_missing"]) == 0
        ]
        legs_observed = sum(1 for r in leg_rows if r["close_status"] == "observed")
        legs_missing = sum(1 for r in leg_rows if r["close_status"] == "missing")

        return {
            "fills_total": fills_total,
            "fills_fully_observed": fills_fully_observed,
            "fills_with_missing_legs": fills_with_missing_legs,
            "fills_unresolved": fills_unresolved,
            "legs_total": legs_total,
            "legs_observed": legs_observed,
            "legs_missing": legs_missing,
            "prints_quarantined": prints_quarantined,
            "legs_quarantined": legs_quarantined,
            "pooled_mean_fully_observed": (sum(obs_full) / len(obs_full)) if obs_full else None,
            "pooled_mean_all_observed": (sum(obs_all) / len(obs_all)) if obs_all else None,
        }

    def has_incomplete_filled_past_deadline(
        self,
        now: float,
        deadline_s: float = CLOSE_DEADLINE_S,
    ) -> bool:
        """Return True if any non-void, non-quarantined filled print past `max(start_ts) + deadline_s`
        still has any unresolved (`close_status IS NULL`) or `'missing'` leg.
        """
        with self._lock:
            row = self._conn.execute(
                """
                SELECT p.rfq_id
                FROM clv_prints p
                JOIN clv_legs l ON l.rfq_id = p.rfq_id
                WHERE p.filled = 1 AND p.state NOT IN ('void', 'quarantined')
                GROUP BY p.rfq_id
                HAVING (? > MAX(l.start_ts) + ?)
                   AND SUM(CASE WHEN l.close_status IS NULL OR l.close_status = 'missing' THEN 1 ELSE 0 END) > 0
                LIMIT 1
                """,
                (float(now), float(deadline_s)),
            ).fetchone()
        return row is not None

    def summary(self) -> dict:
        """Return summary statistics for status reporting."""
        with self._lock:
            prints_recorded = int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM clv_prints WHERE state NOT IN ('void', 'quarantined')"
                ).fetchone()[0]
            )
            fills = int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM clv_prints WHERE filled = 1 AND state NOT IN ('void', 'quarantined')"
                ).fetchone()[0]
            )
            unfilled_closed = int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM clv_prints WHERE filled = 0 AND closed = 1 AND state NOT IN ('void', 'quarantined')"
                ).fetchone()[0]
            )
            unfilled_legs = self._conn.execute(
                """
                SELECT l.leg_clv
                FROM clv_legs l
                JOIN clv_prints p ON p.rfq_id = l.rfq_id
                WHERE p.filled = 0
                  AND p.closed = 1
                  AND p.state NOT IN ('void', 'quarantined')
                  AND l.close_status = 'observed'
                  AND l.leg_clv IS NOT NULL
                """
            ).fetchall()
        fills_with_clv, mean_leg_clv_fills, _fill_legs = self.fills_clv()
        acct = self.fills_accounting()
        mean_leg_clv_unfilled = (
            sum(float(r[0]) for r in unfilled_legs) / len(unfilled_legs)
            if unfilled_legs
            else None
        )
        return {
            "prints_recorded": prints_recorded,
            "fills": fills,
            "unfilled_closed": unfilled_closed,
            "fills_with_clv": fills_with_clv,
            "mean_leg_clv_fills": mean_leg_clv_fills,
            "mean_leg_clv_unfilled": mean_leg_clv_unfilled,
            "fills_fully_observed": acct["fills_fully_observed"],
            "fills_with_missing_legs": acct["fills_with_missing_legs"],
            "legs_missing": acct["legs_missing"],
            "prints_quarantined": acct["prints_quarantined"],
            "legs_quarantined": acct["legs_quarantined"],
        }

    def close(self) -> None:
        """Close the SQLite connection."""
        with self._lock:
            self._conn.close()
