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

_SCHEMA = """
CREATE TABLE IF NOT EXISTS clv_prints (
    rfq_id TEXT PRIMARY KEY,
    quote_id TEXT,
    band TEXT,
    quote_price REAL,
    fair_no REAL,
    reserve REAL,
    submitted_ts REAL,
    filled INTEGER NOT NULL DEFAULT 0,
    closed INTEGER NOT NULL DEFAULT 0,
    mean_leg_clv REAL,
    closed_ts REAL
);

CREATE TABLE IF NOT EXISTS clv_legs (
    rfq_id TEXT,
    ticker TEXT,
    side TEXT,
    game_key TEXT,
    start_ts REAL,
    p_quote REAL,
    p_close REAL,
    leg_clv REAL,
    PRIMARY KEY (rfq_id, ticker)
);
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
            self._conn.commit()

    def record_print(
        self,
        rfq_id: str,
        quote_id: str,
        band: str,
        quote_price: float,
        fair_no: float,
        reserve: float,
        ts: float,
        legs: list[dict],
    ) -> None:
        """Record a sent quote print and its legs (`INSERT OR IGNORE`)."""
        with self._lock:
            self._conn.execute(
                """
                INSERT OR IGNORE INTO clv_prints (
                    rfq_id, quote_id, band, quote_price, fair_no, reserve, submitted_ts
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rfq_id,
                    quote_id,
                    band,
                    float(quote_price),
                    float(fair_no),
                    float(reserve),
                    float(ts),
                ),
            )
            for leg in legs:
                self._conn.execute(
                    """
                    INSERT OR IGNORE INTO clv_legs (
                        rfq_id, ticker, side, game_key, start_ts, p_quote
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rfq_id,
                        str(leg["ticker"]),
                        str(leg["side"]).lower(),
                        str(leg["game_key"]),
                        float(leg["start_ts"]),
                        float(leg["p_quote"]),
                    ),
                )
            self._conn.commit()

    def mark_filled(self, rfq_id: str) -> None:
        """Mark the print for `rfq_id` as filled."""
        with self._lock:
            self._conn.execute(
                "UPDATE clv_prints SET filled = 1 WHERE rfq_id = ?",
                (rfq_id,),
            )
            self._conn.commit()

    def record_leg_close(
        self,
        rfq_id: str,
        ticker: str,
        p_close: float,
        closed_ts: float | None = None,
    ) -> bool:
        """Record closing probability for one leg; close the print if all legs now have closes."""
        ts_val = time.time() if closed_ts is None else float(closed_ts)
        with self._lock:
            row = self._conn.execute(
                "SELECT p_quote FROM clv_legs WHERE rfq_id = ? AND ticker = ?",
                (rfq_id, ticker),
            ).fetchone()
            if row is None:
                return False
            leg_clv = float(row["p_quote"]) - float(p_close)
            self._conn.execute(
                """
                UPDATE clv_legs
                SET p_close = ?, leg_clv = ?
                WHERE rfq_id = ? AND ticker = ?
                """,
                (float(p_close), leg_clv, rfq_id, ticker),
            )
            leg_rows = self._conn.execute(
                "SELECT p_close, leg_clv FROM clv_legs WHERE rfq_id = ?",
                (rfq_id,),
            ).fetchall()
            completed = False
            if leg_rows and all(r["p_close"] is not None for r in leg_rows):
                mean_clv = sum(float(r["leg_clv"]) for r in leg_rows) / len(leg_rows)
                cur = self._conn.execute(
                    """
                    UPDATE clv_prints
                    SET closed = 1, mean_leg_clv = ?, closed_ts = ?
                    WHERE rfq_id = ? AND closed = 0
                    """,
                    (mean_clv, ts_val, rfq_id),
                )
                completed = cur.rowcount > 0
            self._conn.commit()
            return completed

    def open_print_legs(self) -> list[dict]:
        """Return legs belonging to unclosed prints."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT l.rfq_id, l.ticker, l.side, l.game_key, l.start_ts,
                       l.p_quote, l.p_close, l.leg_clv
                FROM clv_legs l
                JOIN clv_prints p ON p.rfq_id = l.rfq_id
                WHERE p.closed = 0
                ORDER BY l.start_ts ASC, l.rfq_id ASC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def fills_clv(self) -> tuple[int, float | None, int]:
        """Return `(n_filled_closed_prints, pooled_mean_leg_clv, total_leg_count)`."""
        with self._lock:
            n_prints = int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM clv_prints WHERE filled = 1 AND closed = 1"
                ).fetchone()[0]
            )
            leg_rows = self._conn.execute(
                """
                SELECT l.leg_clv
                FROM clv_legs l
                JOIN clv_prints p ON p.rfq_id = l.rfq_id
                WHERE p.filled = 1 AND p.closed = 1 AND l.leg_clv IS NOT NULL
                """
            ).fetchall()
        total_legs = len(leg_rows)
        if total_legs == 0:
            return n_prints, None, 0
        mean_clv = sum(float(r[0]) for r in leg_rows) / total_legs
        return n_prints, mean_clv, total_legs

    def summary(self) -> dict:
        """Return summary statistics for status reporting."""
        with self._lock:
            prints_recorded = int(
                self._conn.execute("SELECT COUNT(*) FROM clv_prints").fetchone()[0]
            )
            fills = int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM clv_prints WHERE filled = 1"
                ).fetchone()[0]
            )
            unfilled_closed = int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM clv_prints WHERE filled = 0 AND closed = 1"
                ).fetchone()[0]
            )
            unfilled_legs = self._conn.execute(
                """
                SELECT l.leg_clv
                FROM clv_legs l
                JOIN clv_prints p ON p.rfq_id = l.rfq_id
                WHERE p.filled = 0 AND p.closed = 1 AND l.leg_clv IS NOT NULL
                """
            ).fetchall()
        fills_with_clv, mean_leg_clv_fills, _fill_legs = self.fills_clv()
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
        }

    def close(self) -> None:
        """Close the SQLite connection."""
        with self._lock:
            self._conn.close()
