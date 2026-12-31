"""
OPS-226 S2 leg-level CLV store with quarantine & event-keyed closes (`s2_clv.py`).

Fixes all S1 Round-3 CLV integrity & close-observation blockers by design:
  1. Explicit print states: `VALID`, `QUARANTINED`, `UNRECONCILED` (plus `intent` pre-send
     and `void` for unsent/aborted intents).
     - Any payload mismatch against the journal (identity fields, selected-side `p_quote`,
       `start_ts`, event/game identity, `quote_id`, `quote_price`, `fair_no`) transitions the
       print to `QUARANTINED`.
     - Absent decision evidence sets `UNRECONCILED` (never silently `VALID`).
     - `QUARANTINED` and `UNRECONCILED` prints are excluded from close capture
       (`open_print_legs`), the auto-halt mean, and every read statistic, and are counted
       explicitly in missingness/exclusion denominators.
  2. Close observations are keyed `(event_id, ticker, side, capture_ts)`:
     - Event identity is validated against the leg's `game_key` (normalizing BestBook
       `nba:YYYY-MM-DD-AWAY-HOME` <-> `nba:YYYY-MM-DD:AWAY@HOME`).
     - `capture_ts` is stored separately from `conservative_ts` (oldest qualifying
       constituent timestamp) and `newest_ts`.
     - Selection picks the latest valid pregame capture (`capture_ts <= start_ts` and
       `conservative_ts <= start_ts` and `start_ts - conservative_ts <= 900s` and
       `n_books >= 3`).
  3. Auto-halt evaluation reports `fills_total`, `fills_fully_observed`,
     `fills_excluded_quarantine`, `fills_unreconciled`, `fills_missing_closes`, and
     `mean_leg_clv`, flagging `tripped=True` on the frozen rule (`accumulated_fills >= 20`
     and `mean_leg_clv < -0.015`, or `integrity_halt=True` when eligible fills is zero).
     Since Luc's Dec 30, 2026 ruling, the runner journals an adverse-selection trip as
     advisory only and does not halt on it; only the zero-eligible `integrity_halt` case
     still trips the engine integrity halt.
"""

from __future__ import annotations

import math
import os
import sqlite3
import threading
import time

from s2_config import CLV_HALT_MEAN_C, CLV_HALT_MIN_FILLS, MIN_BOOKS_PER_LEG

CLOSE_MAX_AGE_S = 900.0
CLOSE_DEADLINE_S = 3600.0

PRINT_INTENT = "intent"
PRINT_VALID = "VALID"
PRINT_QUARANTINED = "QUARANTINED"
PRINT_UNRECONCILED = "UNRECONCILED"
PRINT_VOID = "void"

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
    state TEXT NOT NULL DEFAULT 'UNRECONCILED',
    quarantine_reason TEXT,
    version INTEGER NOT NULL DEFAULT 1,
    mean_leg_clv REAL,
    closed_ts REAL
);

CREATE TABLE IF NOT EXISTS clv_legs (
    rfq_id TEXT NOT NULL,
    leg_seq INTEGER NOT NULL,
    ticker TEXT NOT NULL,
    side TEXT NOT NULL,
    game_key TEXT NOT NULL,
    event_id TEXT NOT NULL,
    start_ts REAL NOT NULL,
    p_quote REAL NOT NULL,
    p_close REAL,
    leg_clv REAL,
    close_capture_ts REAL,
    close_obs_ts REAL,
    close_status TEXT,
    PRIMARY KEY (rfq_id, leg_seq)
);

CREATE TABLE IF NOT EXISTS clv_close_obs (
    event_id TEXT NOT NULL,
    ticker TEXT NOT NULL,
    side TEXT NOT NULL,
    capture_ts REAL NOT NULL,
    p_selected REAL NOT NULL,
    conservative_ts REAL NOT NULL,
    newest_ts REAL,
    n_books INTEGER,
    PRIMARY KEY (event_id, ticker, side, capture_ts)
);
CREATE INDEX IF NOT EXISTS ix_clv_close_lookup ON clv_close_obs(event_id, ticker, side, capture_ts);
CREATE INDEX IF NOT EXISTS ix_clv_prints_state_closed ON clv_prints(state, closed);
CREATE INDEX IF NOT EXISTS ix_clv_prints_filled_state ON clv_prints(filled, state);
"""


def normalize_event_id(raw_event: str | None) -> str:
    """Normalize BestBook `nba:YYYY-MM-DD-AWAY-HOME` to canonical `nba:YYYY-MM-DD:AWAY@HOME`.

    Other event identifiers are returned stripped as-is so arbitrary test event keys
    remain distinct.
    """
    if not raw_event:
        return ""
    s = str(raw_event).strip()
    if ":" not in s:
        return s
    sport, rest = s.split(":", 1)
    parts = rest.split("-")
    if len(parts) == 5:
        yyyy, mm, dd, away, home = parts
        if len(yyyy) == 4 and len(mm) == 2 and len(dd) == 2 and away and home:
            return f"{sport.lower()}:{yyyy}-{mm}-{dd}:{away.upper()}@{home.upper()}"
    return s


class S2ClvStore:
    """SQLite WAL CLV store for OPS-226 S2 with strict quarantine & event-keyed closes."""

    def __init__(self, path: str):
        self.path = os.path.expanduser(path)
        if self.path != ":memory:":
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

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ---- outbox / print lifecycle ---------------------------------------------------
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
        state: str = PRINT_UNRECONCILED,
        minutes_out: float | None = None,
        quarantine_reason: str | None = None,
    ) -> None:
        """Persist pre-send outbox intent (`state='intent'`) or print record."""
        q_price_val = None if quote_price is None else float(quote_price)
        fair_val = None if fair_no is None else float(fair_no)
        res_val = None if reserve is None else float(reserve)
        min_out_val = None if minutes_out is None else float(minutes_out)
        with self._lock:
            existing = self._conn.execute(
                "SELECT state FROM clv_prints WHERE rfq_id = ?",
                (rfq_id,),
            ).fetchone()
            was_void = existing is not None and existing["state"] == PRINT_VOID
            self._conn.execute(
                """
                INSERT INTO clv_prints (
                    rfq_id, quote_id, band, quote_price, fair_no, reserve,
                    minutes_out, submitted_ts, state, quarantine_reason, version
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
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
                    quarantine_reason = excluded.quarantine_reason,
                    version = clv_prints.version + 1
                WHERE clv_prints.state = 'void'
                """,
                (
                    str(rfq_id),
                    quote_id,
                    band,
                    q_price_val,
                    fair_val,
                    res_val,
                    min_out_val,
                    float(ts),
                    str(state),
                    quarantine_reason,
                ),
            )
            if was_void:
                self._conn.execute("DELETE FROM clv_legs WHERE rfq_id = ?", (str(rfq_id),))
            for leg_seq, leg in enumerate(legs):
                gk = str(leg["game_key"])
                ev = normalize_event_id(leg.get("event_id") or gk)
                self._conn.execute(
                    """
                    INSERT OR IGNORE INTO clv_legs (
                        rfq_id, leg_seq, ticker, side, game_key, event_id, start_ts, p_quote
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(rfq_id),
                        leg_seq,
                        str(leg["ticker"]),
                        str(leg["side"]).lower(),
                        gk,
                        ev,
                        float(leg["start_ts"]),
                        float(leg["p_quote"]),
                    ),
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
        state: str = PRINT_VALID,
    ) -> None:
        """Complete an outbox `intent` row after send."""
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
                    state = ?
                WHERE rfq_id = ? AND state != 'QUARANTINED'
                """,
                (
                    quote_id,
                    band,
                    float(quote_price),
                    float(fair_no),
                    float(reserve),
                    min_out_val,
                    float(ts),
                    str(state),
                    str(rfq_id),
                ),
            )
            self._conn.commit()

    def set_print_state(
        self,
        rfq_id: str,
        state: str,
        *,
        quarantine_reason: str | None = None,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                UPDATE clv_prints
                SET state = ?,
                    quarantine_reason = COALESCE(?, quarantine_reason)
                WHERE rfq_id = ?
                """,
                (str(state), quarantine_reason, str(rfq_id)),
            )
            self._conn.commit()

    def quarantine_print(self, rfq_id: str, reason: str) -> None:
        self.set_print_state(rfq_id, PRINT_QUARANTINED, quarantine_reason=reason)

    def void_print(self, rfq_id: str) -> None:
        self.set_print_state(rfq_id, PRINT_VOID)

    def mark_filled(self, rfq_id: str) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE clv_prints SET filled = 1 WHERE rfq_id = ? AND state != 'void'",
                (str(rfq_id),),
            )
            self._conn.commit()

    def get_print(self, rfq_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM clv_prints WHERE rfq_id = ?",
                (str(rfq_id),),
            ).fetchone()
        return dict(row) if row is not None else None

    def get_print_legs(self, rfq_id: str) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM clv_legs WHERE rfq_id = ? ORDER BY leg_seq ASC",
                (str(rfq_id),),
            ).fetchall()
        return [dict(r) for r in rows]

    # ---- validation / reconciliation against journal --------------------------------
    @staticmethod
    def validate_print_against_journal(
        print_row: dict,
        print_legs: list[dict],
        dec_row: dict | None,
        quote_row: dict | None,
    ) -> tuple[str, str | None]:
        """Validate full measurement payload against journal decision + quote.

        Returns `(target_state, mismatch_reason)`:
          * Absent decision evidence (`dec_row is None` or empty legs) -> `(UNRECONCILED, "missing_decision_evidence")`
          * Any mismatch in quote_id, quote_price, fair_no, band, leg count, ticker, side,
            game_key/event_id, start_ts, or selected-side p_quote -> `(QUARANTINED, reason)`
          * Exact match -> `(VALID, None)`.
        """
        if dec_row is None or not dec_row.get("legs"):
            return PRINT_UNRECONCILED, "missing_decision_evidence"
        dec_legs = dec_row["legs"]

        qid_raw = print_row.get("quote_id")
        if qid_raw is None or not str(qid_raw).strip():
            return PRINT_QUARANTINED, "missing_quote_id"

        qp_raw = print_row.get("quote_price")
        if qp_raw is None or isinstance(qp_raw, bool) or (isinstance(qp_raw, str) and not qp_raw.strip()):
            return PRINT_QUARANTINED, "missing_quote_price"
        try:
            qp_val = float(qp_raw)
        except (TypeError, ValueError):
            return PRINT_QUARANTINED, "invalid_quote_price"
        if not math.isfinite(qp_val):
            return PRINT_QUARANTINED, "invalid_quote_price"

        band_raw = print_row.get("band")
        if band_raw is None or not str(band_raw).strip():
            return PRINT_QUARANTINED, "missing_band"

        fair_raw = print_row.get("fair_no")
        if fair_raw is None or isinstance(fair_raw, bool) or (isinstance(fair_raw, str) and not fair_raw.strip()):
            return PRINT_QUARANTINED, "missing_fair_no"
        try:
            fair_val = float(fair_raw)
        except (TypeError, ValueError):
            return PRINT_QUARANTINED, "invalid_fair_no"
        if not math.isfinite(fair_val):
            return PRINT_QUARANTINED, "invalid_fair_no"

        if quote_row is not None:
            if str(qid_raw) != str(quote_row["quote_id"]):
                return PRINT_QUARANTINED, "quote_id_mismatch"
            if abs(qp_val - float(quote_row["price"])) > 1e-6:
                return PRINT_QUARANTINED, "quote_price_mismatch"
            if str(band_raw) != str(quote_row["band"]):
                return PRINT_QUARANTINED, "band_mismatch"
        else:
            if dec_row.get("quote_price") is not None and abs(qp_val - float(dec_row["quote_price"])) > 1e-6:
                return PRINT_QUARANTINED, "quote_price_mismatch"
            if dec_row.get("band") is not None and str(band_raw) != str(dec_row["band"]):
                return PRINT_QUARANTINED, "band_mismatch"

        if dec_row.get("fair_no") is not None and abs(fair_val - float(dec_row["fair_no"])) > 1e-6:
            return PRINT_QUARANTINED, "fair_no_mismatch"

        if len(print_legs) != len(dec_legs):
            return PRINT_QUARANTINED, f"leg_count_mismatch:{len(print_legs)}!={len(dec_legs)}"

        for seq, (pl, dl) in enumerate(zip(print_legs, dec_legs)):
            if int(pl["leg_seq"]) != seq:
                return PRINT_QUARANTINED, f"leg_seq_mismatch:{seq}"
            if str(pl["ticker"]) != str(dl["ticker"]):
                return PRINT_QUARANTINED, f"ticker_mismatch:leg_{seq}"
            p_side = str(pl["side"]).lower()
            d_side = str(dl["side"]).lower()
            if p_side != d_side:
                return PRINT_QUARANTINED, f"side_mismatch:leg_{seq}"
            if str(pl["game_key"]) != str(dl["game_key"]):
                return PRINT_QUARANTINED, f"game_key_mismatch:leg_{seq}"
            expected_ev = normalize_event_id(dl.get("event_id") or dl["game_key"])
            if normalize_event_id(pl.get("event_id") or pl["game_key"]) != expected_ev:
                return PRINT_QUARANTINED, f"event_id_mismatch:leg_{seq}"
            if abs(float(pl["start_ts"]) - float(dl["game_start_ts"])) > 1e-6:
                return PRINT_QUARANTINED, f"start_ts_mismatch:leg_{seq}"
            p_yes = float(dl["p_cons_yes"])
            expected_p_quote = p_yes if d_side == "yes" else (1.0 - p_yes)
            if abs(float(pl["p_quote"]) - expected_p_quote) > 1e-6:
                return PRINT_QUARANTINED, f"p_quote_mismatch:leg_{seq}"

        return PRINT_VALID, None

    def reconcile_with_journal(self, journal, now: float | None = None) -> dict:
        """Reconcile and validate all non-void prints against the journal.

        Never silently promotes a print lacking decision evidence (`UNRECONCILED`),
        and immediately quarantines any print whose payload mismatches the journal.
        """
        cur_now = time.time() if now is None else float(now)
        with self._lock:
            prints = [
                dict(r)
                for r in self._conn.execute(
                    "SELECT * FROM clv_prints WHERE state != 'void'"
                ).fetchall()
            ]
        validated = 0
        quarantined = 0
        unreconciled = 0
        for pr in prints:
            rfq_id = str(pr["rfq_id"])
            if pr["state"] == PRINT_QUARANTINED:
                quarantined += 1
                continue
            dec_row = journal.decision_for_rfq(rfq_id)
            quote_row = journal.quote_for_rfq(rfq_id)
            if pr["state"] == PRINT_INTENT and quote_row is None:
                continue
            print_legs = self.get_print_legs(rfq_id)
            target_state, reason = self.validate_print_against_journal(
                pr, print_legs, dec_row, quote_row
            )
            if target_state == PRINT_QUARANTINED:
                self.quarantine_print(rfq_id, reason or "payload_mismatch")
                journal.event(
                    "s2_clv_quarantined",
                    rfq_id,
                    {"rfq_id": rfq_id, "reason": reason},
                    cur_now,
                )
                quarantined += 1
            elif target_state == PRINT_UNRECONCILED:
                if pr["state"] != PRINT_UNRECONCILED:
                    self.set_print_state(rfq_id, PRINT_UNRECONCILED)
                unreconciled += 1
            else:
                if pr["state"] != PRINT_VALID:
                    self.set_print_state(rfq_id, PRINT_VALID)
                validated += 1
        return {
            "validated": validated,
            "quarantined": quarantined,
            "unreconciled": unreconciled,
        }

    # ---- event-keyed close observations ---------------------------------------------
    def record_close_observation(
        self,
        event_id: str,
        ticker: str,
        side: str,
        p_selected: float,
        capture_ts: float,
        conservative_ts: float,
        *,
        newest_ts: float | None = None,
        n_books: int | None = None,
    ) -> None:
        """Store a pregame close observation keyed by `(event_id, ticker, side, capture_ts)`."""
        ev_norm = normalize_event_id(event_id)
        side_l = str(side).lower()
        cap_val = float(capture_ts)
        cons_val = float(conservative_ts)
        newest_val = None if newest_ts is None else float(newest_ts)
        n_books_val = None if n_books is None else int(n_books)
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO clv_close_obs (
                    event_id, ticker, side, capture_ts, p_selected,
                    conservative_ts, newest_ts, n_books
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id, ticker, side, capture_ts) DO UPDATE SET
                    p_selected = excluded.p_selected,
                    conservative_ts = excluded.conservative_ts,
                    newest_ts = excluded.newest_ts,
                    n_books = excluded.n_books
                """,
                (
                    ev_norm,
                    str(ticker),
                    side_l,
                    cap_val,
                    float(p_selected),
                    cons_val,
                    newest_val,
                    n_books_val,
                ),
            )
            self._conn.commit()

    def get_close_observation(
        self,
        event_id: str,
        ticker: str,
        side: str,
        *,
        start_ts: float | None = None,
        max_age_s: float = CLOSE_MAX_AGE_S,
        min_books: int = MIN_BOOKS_PER_LEG,
    ) -> dict | None:
        """Select the latest valid pregame close capture for `(event_id, ticker, side)`.

        When `start_ts` is supplied, enforces:
          * `capture_ts <= start_ts` (pregame capture)
          * `conservative_ts <= start_ts` (constituent timestamps pregame)
          * `start_ts - conservative_ts <= max_age_s` (900s conservative age rule)
          * `n_books IS NULL OR n_books >= min_books`
        and returns the capture with greatest `capture_ts` (ties broken by `conservative_ts`).
        """
        ev_norm = normalize_event_id(event_id)
        side_l = str(side).lower()
        with self._lock:
            if start_ts is None:
                row = self._conn.execute(
                    """
                    SELECT * FROM clv_close_obs
                    WHERE event_id = ? AND ticker = ? AND side = ?
                      AND (n_books IS NULL OR n_books >= ?)
                    ORDER BY capture_ts DESC, conservative_ts DESC
                    LIMIT 1
                    """,
                    (ev_norm, str(ticker), side_l, int(min_books)),
                ).fetchone()
            else:
                st = float(start_ts)
                row = self._conn.execute(
                    """
                    SELECT * FROM clv_close_obs
                    WHERE event_id = ? AND ticker = ? AND side = ?
                      AND capture_ts <= ?
                      AND conservative_ts <= ?
                      AND (? - conservative_ts) <= ?
                      AND (n_books IS NULL OR n_books >= ?)
                    ORDER BY capture_ts DESC, conservative_ts DESC
                    LIMIT 1
                    """,
                    (
                        ev_norm,
                        str(ticker),
                        side_l,
                        st + 1e-9,
                        st + 1e-9,
                        st,
                        float(max_age_s) + 1e-9,
                        int(min_books),
                    ),
                ).fetchone()
        return dict(row) if row is not None else None

    # ---- leg close recording (VALID prints only) ------------------------------------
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
        close_capture_ts: float | None = None,
        close_obs_ts: float | None = None,
    ) -> bool:
        """Record a leg's closing probability ONLY if its print is in `VALID` state."""
        ts_val = time.time() if closed_ts is None else float(closed_ts)
        cap_val = None if close_capture_ts is None else float(close_capture_ts)
        obs_val = None if close_obs_ts is None else float(close_obs_ts)
        with self._lock:
            pr = self._conn.execute(
                "SELECT state FROM clv_prints WHERE rfq_id = ?",
                (str(rfq_id),),
            ).fetchone()
            if pr is None or pr["state"] != PRINT_VALID:
                return False
            row = self._conn.execute(
                "SELECT p_quote FROM clv_legs WHERE rfq_id = ? AND leg_seq = ?",
                (str(rfq_id), int(leg_seq)),
            ).fetchone()
            if row is None:
                return False
            leg_clv = float(row["p_quote"]) - float(p_close)
            self._conn.execute(
                """
                UPDATE clv_legs
                SET p_close = ?, leg_clv = ?, close_capture_ts = ?, close_obs_ts = ?,
                    close_status = 'observed'
                WHERE rfq_id = ? AND leg_seq = ?
                """,
                (float(p_close), leg_clv, cap_val, obs_val, str(rfq_id), int(leg_seq)),
            )
            completed = self._resolve_print_if_complete_locked(str(rfq_id), ts_val)
            self._conn.commit()
            return completed

    def record_missing_close(self, rfq_id: str, leg_seq: int, ts: float) -> bool:
        """Mark a leg's close explicitly missing (only for `VALID` prints)."""
        ts_val = float(ts)
        with self._lock:
            pr = self._conn.execute(
                "SELECT state FROM clv_prints WHERE rfq_id = ?",
                (str(rfq_id),),
            ).fetchone()
            if pr is None or pr["state"] != PRINT_VALID:
                return False
            row = self._conn.execute(
                "SELECT p_quote FROM clv_legs WHERE rfq_id = ? AND leg_seq = ?",
                (str(rfq_id), int(leg_seq)),
            ).fetchone()
            if row is None:
                return False
            self._conn.execute(
                """
                UPDATE clv_legs
                SET p_close = NULL, leg_clv = NULL, close_capture_ts = NULL,
                    close_obs_ts = NULL, close_status = 'missing'
                WHERE rfq_id = ? AND leg_seq = ?
                """,
                (str(rfq_id), int(leg_seq)),
            )
            completed = self._resolve_print_if_complete_locked(str(rfq_id), ts_val)
            self._conn.commit()
            return completed

    def open_print_legs(self) -> list[dict]:
        """Return legs of unclosed `VALID` prints ONLY (excludes QUARANTINED/UNRECONCILED/void).

        Driven from `clv_prints` via `ix_clv_prints_state_closed` so the cost is
        proportional to the legs of unclosed VALID prints, never to total leg
        history: the legs-driven form scanned every `clv_legs` row ever recorded
        (240k rows on the live store, returning 0) on every 15 s sweep, and on a
        cold page cache that scan was the statement the liveness watchdog caught
        at 242.6 s after the Dec 31, 2026 machine replacement (OPS-226 CLV
        cold-start fix).
        """
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT l.rfq_id, l.leg_seq, l.ticker, l.side, l.game_key, l.event_id,
                       l.start_ts, l.p_quote, l.p_close, l.leg_clv,
                       l.close_capture_ts, l.close_obs_ts, l.close_status
                FROM clv_prints p
                JOIN clv_legs l ON l.rfq_id = p.rfq_id
                WHERE p.closed = 0 AND p.state = 'VALID'
                ORDER BY l.start_ts ASC, l.rfq_id ASC, l.leg_seq ASC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    # ---- accounting & auto-halt evaluation ------------------------------------------
    def fills_accounting(self) -> dict:
        """Detailed fill/leg accounting explicitly excluding QUARANTINED and UNRECONCILED prints."""
        with self._lock:
            prints = self._conn.execute(
                """
                SELECT rfq_id, state, closed, legs_observed, legs_missing
                FROM clv_prints
                WHERE filled = 1 AND state != 'void'
                """
            ).fetchall()
            valid_legs = self._conn.execute(
                """
                SELECT l.leg_clv, l.close_status, p.closed, p.legs_missing
                FROM clv_legs l
                JOIN clv_prints p ON p.rfq_id = l.rfq_id
                WHERE p.filled = 1 AND p.state = 'VALID'
                """
            ).fetchall()
            excluded_legs = self._conn.execute(
                """
                SELECT COUNT(*) AS n
                FROM clv_legs l
                JOIN clv_prints p ON p.rfq_id = l.rfq_id
                WHERE p.filled = 1 AND p.state IN ('QUARANTINED', 'UNRECONCILED')
                """
            ).fetchone()["n"]

        fills_total = len(prints)
        valid_prints = [p for p in prints if p["state"] == PRINT_VALID]
        quarantined_prints = [p for p in prints if p["state"] == PRINT_QUARANTINED]
        unreconciled_prints = [p for p in prints if p["state"] == PRINT_UNRECONCILED]

        fills_fully_observed = sum(
            1
            for p in valid_prints
            if p["closed"] == 1 and int(p["legs_missing"]) == 0 and int(p["legs_observed"]) > 0
        )
        fills_missing_closes = sum(
            1
            for p in valid_prints
            if int(p["legs_missing"]) > 0 or p["closed"] == 0
        )

        obs_full = [
            float(r["leg_clv"])
            for r in valid_legs
            if r["close_status"] == "observed"
            and r["leg_clv"] is not None
            and r["closed"] == 1
            and int(r["legs_missing"]) == 0
        ]
        obs_all_valid = [
            float(r["leg_clv"])
            for r in valid_legs
            if r["close_status"] == "observed" and r["leg_clv"] is not None
        ]
        legs_observed = sum(1 for r in valid_legs if r["close_status"] == "observed")
        legs_missing_valid = sum(1 for r in valid_legs if r["close_status"] == "missing")
        legs_total = len(valid_legs) + int(excluded_legs)

        return {
            "fills_total": fills_total,
            "fills_valid": len(valid_prints),
            "fills_fully_observed": fills_fully_observed,
            "fills_excluded_quarantine": len(quarantined_prints),
            "fills_unreconciled": len(unreconciled_prints),
            "fills_missing_closes": fills_missing_closes,
            "legs_total": legs_total,
            "legs_observed": legs_observed,
            "legs_missing": legs_missing_valid + int(excluded_legs),
            "legs_excluded_quarantine_or_unreconciled": int(excluded_legs),
            "pooled_mean_fully_observed": (sum(obs_full) / len(obs_full)) if obs_full else None,
            "pooled_mean_all_observed": (sum(obs_all_valid) / len(obs_all_valid)) if obs_all_valid else None,
        }

    def evaluate_auto_halt(
        self,
        *,
        min_fills: int = CLV_HALT_MIN_FILLS,
        threshold_cents: float = CLV_HALT_MEAN_C,
        accumulated_fills: int | None = None,
    ) -> dict:
        """Evaluate the frozen CLV adverse-selection rule.

        Sets `tripped=True` on `accumulated_fills >= min_fills` (default 20), regardless of
        how many are fully observed. Computes mean over fully observed non-quarantined
        (`VALID`) fills only and reports all exclusion/missingness counts. If the trigger
        count is met with zero eligible fills, returns an integrity halt
        (`integrity_halt=True`). Since Luc's Dec 30, 2026 ruling, the runner journals an
        adverse-selection trip (`integrity_halt=False`) as advisory only; only the
        zero-eligible `integrity_halt=True` case still trips the engine integrity halt.
        """
        acct = self.fills_accounting()
        accumulated = (
            acct["fills_total"]
            if accumulated_fills is None
            else max(acct["fills_total"], int(accumulated_fills))
        )
        eligible_fills = acct["fills_fully_observed"]
        mean_clv = acct["pooled_mean_fully_observed"]
        threshold = float(threshold_cents) / 100.0
        excluded_not_fully_observed = max(0, accumulated - eligible_fills)

        tripped = False
        integrity_halt = False
        reason = None
        if accumulated >= int(min_fills):
            if eligible_fills <= 0 or mean_clv is None:
                tripped = True
                integrity_halt = True
                reason = (
                    f"clv_halt_integrity_no_eligible_mean: {accumulated} accumulated fills >= {min_fills}, "
                    f"eligible_fills=0 (excluded_quarantine={acct['fills_excluded_quarantine']}, "
                    f"unreconciled={acct['fills_unreconciled']}, missing_closes={acct['fills_missing_closes']})"
                )
            elif mean_clv < threshold:
                tripped = True
                reason = (
                    f"S2 CLV auto-halt: {accumulated} accumulated fills ({eligible_fills} fully observed), "
                    f"mean leg CLV {mean_clv * 100.0:.3f}c < {threshold_cents:.2f}c "
                    f"(excluded_quarantine={acct['fills_excluded_quarantine']}, "
                    f"unreconciled={acct['fills_unreconciled']}, missing_closes={acct['fills_missing_closes']})"
                )

        return {
            "tripped": tripped,
            "integrity_halt": integrity_halt,
            "reason": reason,
            "mean_leg_clv": mean_clv,
            "threshold": threshold,
            "accumulated_fills": accumulated,
            "fills_total": acct["fills_total"],
            "fills_fully_observed": eligible_fills,
            "fills_excluded_quarantine": acct["fills_excluded_quarantine"],
            "fills_unreconciled": acct["fills_unreconciled"],
            "fills_missing_closes": acct["fills_missing_closes"],
            "fills_excluded_not_fully_observed": excluded_not_fully_observed,
        }

    def has_incomplete_filled_past_deadline(
        self,
        now: float,
        deadline_s: float = CLOSE_DEADLINE_S,
    ) -> bool:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT p.rfq_id
                FROM clv_prints p
                JOIN clv_legs l ON l.rfq_id = p.rfq_id
                WHERE p.filled = 1 AND p.state = 'VALID'
                GROUP BY p.rfq_id
                HAVING (? > MAX(l.start_ts) + ?)
                   AND SUM(CASE WHEN l.close_status IS NULL OR l.close_status = 'missing' THEN 1 ELSE 0 END) > 0
                LIMIT 1
                """,
                (float(now), float(deadline_s)),
            ).fetchone()
        return row is not None

    def summary(self) -> dict:
        acct = self.fills_accounting()
        halt = self.evaluate_auto_halt()
        return {
            "fills_total": acct["fills_total"],
            "fills_fully_observed": acct["fills_fully_observed"],
            "fills_excluded_quarantine": acct["fills_excluded_quarantine"],
            "fills_unreconciled": acct["fills_unreconciled"],
            "fills_missing_closes": acct["fills_missing_closes"],
            "mean_leg_clv_fills": acct["pooled_mean_fully_observed"],
            "halt_tripped": halt["tripped"],
        }
