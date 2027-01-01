"""
mak02-participation/journal.py -- the durable own-execution journal (Astra ruling, HOLD).

Minimal form, as ruled: a durable journal joining
    decision -> quote ID -> execution -> position -> settlement/cash,
with intended price, quantity and reserved exposure persisted BEFORE any send, and
uncertain sends remaining reserved. This replaces the withdrawn full-recorder
precondition; the broader recorder is deferred, not a launch dependency.

Properties:
  * SQLite, one file, WAL mode. Every mutating method commits before returning, so a
    persisted intent survives a crash between journaling and sending -- the ordering the
    ruling requires (persist first, send second, reconcile the outcome into the same row).
  * Append-only audit `events` table: every state transition lands there with its
    payload; state tables are the current view, events are the history.
  * One response per unique RFQ is enforced by a UNIQUE constraint on decisions.rfq_id.
  * The kill switch lives in this journal's meta table under its own key, so the engine,
    the risk controls and any future runner read the same fact. Manual reset only.
  * Errors complete no endpoint: failed writes raise; nothing is swallowed here.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time

KILL_KEY = "kill_reason:mak02_participation"

# Quote lifecycle states. A quote's reserved exposure is held from INTENT until a
# venue-evidenced terminal transition releases it (see risk.release rules in risk.py).
Q_INTENT = "intent"                    # persisted, not yet sent (send path dark or pre-send)
Q_SEND_UNCERTAIN = "send_uncertain"    # send attempted, outcome unknown: STAYS RESERVED
Q_SENT = "sent"                        # venue returned a quote id
Q_ACKED = "acked"                      # submission acknowledged inside the ack budget
Q_ACCEPTED = "accepted"                # requester accepted; confirm window running
Q_CONFIRMED = "confirmed"              # we confirmed inside the window
Q_EXECUTED = "executed"                # venue execution joined to our quote id (position opens)
Q_CANCEL_PENDING = "cancel_pending"    # deletion sent, not yet acknowledged: STAYS RESERVED
Q_CANCELLED = "cancelled"              # cancellation acknowledged (or venue expiry evidenced)
Q_EXPIRED = "expired"                  # lifetime ended with venue expiry / rfq_deleted evidence
Q_DECLINED = "declined"                # we declined at confirm (last-look), venue-evidenced
Q_UNSENT = "unsent"                    # intent persisted, never transmitted (local pre-send abort)

QUOTE_RESERVED_STATES = (Q_INTENT, Q_SEND_UNCERTAIN, Q_SENT, Q_ACKED, Q_ACCEPTED,
                         Q_CONFIRMED, Q_CANCEL_PENDING)
QUOTE_TERMINAL_STATES = (Q_EXECUTED, Q_CANCELLED, Q_EXPIRED, Q_DECLINED, Q_UNSENT)

FUNNEL_OUTCOME_SHED_STALE = "shed_stale"
FUNNEL_OUTCOME_EVICTED_DELETED = "evicted_deleted"
FUNNEL_OUTCOME_FAST_ABSTAINED = "fast_abstained"
FUNNEL_OUTCOME_DECIDED = "decided"
FUNNEL_OUTCOMES = (FUNNEL_OUTCOME_SHED_STALE, FUNNEL_OUTCOME_EVICTED_DELETED,
                   FUNNEL_OUTCOME_FAST_ABSTAINED, FUNNEL_OUTCOME_DECIDED)

# Cold-start fix (OPS-226, 2026-12-31): the decisions total and the funnel
# reconciliation window live in meta so startup work is bounded by what is
# new, not by total journal history. A plain COUNT(*) over the decisions
# table scans every historical row (648k rows / ~900 MB on the live journal)
# and ran on every status write; the funnel startup reconciliation ran two
# full anti-join scans over all claims/outcomes to resolve a few hundred
# stranded rows. Both wedged cold starts past the service guard's 600 s
# status bound (wedge-fix deploy, 2026-12-31 17:33-17:59Z).
DECISIONS_TOTAL_KEY = "decisions_total"
FUNNEL_RECONCILED_THROUGH_KEY = "funnel_reconciled_through_ts"
# Funnel-conservation fix (OPS-226, 2026-12-31): the unwindowed hourly
# conservation counts live in meta as running counters, bumped inside the
# same transaction as every funnel claim/outcome write. The old
# funnel_conservation() ran a full LEFT JOIN over all claims x outcomes
# (plus a reverse anti-join for orphans) on the main loop thread at every
# hour boundary: on the copied live journal (198,491 claims / 198,014
# outcomes, random UUID keys, so every join probe is a random page read)
# the aggregate alone measured 75.5 s cold-cache and 2.9-16.3 s warm, and
# the 2026-12-31 19:00Z-class live dump caught it inside the 249.6 s
# watchdog stall (journal.py:494 on 0d290bb). Its cost grows with total
# funnel history; the counters are O(1) at any history size. Windowed
# calls (since/until given) keep the exact SQL computation: their callers
# are offline readers and tests, never the live loop.
FUNNEL_CONSERVATION_COUNTERS_KEY = "funnel_conservation_counters"
_FUNNEL_CONS_OUTCOME_KEYS = {
    FUNNEL_OUTCOME_SHED_STALE: "shed_stale",
    FUNNEL_OUTCOME_EVICTED_DELETED: "evicted_deleted",
    FUNNEL_OUTCOME_FAST_ABSTAINED: "fast_abstained",
    FUNNEL_OUTCOME_DECIDED: "decided",
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, kind TEXT NOT NULL,
    ref TEXT, payload_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS decisions (
    decision_id TEXT PRIMARY KEY, rfq_id TEXT NOT NULL UNIQUE, ts REAL NOT NULL,
    action TEXT NOT NULL, reason TEXT NOT NULL, arm TEXT, band TEXT,
    fair_no REAL, quote_price REAL, tick_delta REAL,
    component_id TEXT, event_date TEXT, resolved_quantity REAL,
    games_json TEXT NOT NULL, players_json TEXT NOT NULL, legs_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS components (
    component_id TEXT PRIMARY KEY, games_json TEXT NOT NULL, created_ts REAL NOT NULL,
    created_by_decision TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quotes (
    quote_id TEXT PRIMARY KEY, decision_id TEXT NOT NULL, rfq_id TEXT NOT NULL,
    venue_quote_id TEXT, state TEXT NOT NULL, side TEXT NOT NULL DEFAULT 'no',
    price REAL NOT NULL, quantity REAL NOT NULL,
    reserved_fee REAL NOT NULL, reserved_exposure REAL NOT NULL,
    band TEXT NOT NULL, component_id TEXT, event_date TEXT,
    fair_at_submission REAL, created_ts REAL NOT NULL, updated_ts REAL NOT NULL,
    sent_ts REAL, ack_ts REAL, note TEXT);
CREATE INDEX IF NOT EXISTS ix_quotes_state ON quotes(state);
CREATE INDEX IF NOT EXISTS ix_quotes_rfq ON quotes(rfq_id);
CREATE TABLE IF NOT EXISTS executions (
    execution_id TEXT PRIMARY KEY, quote_id TEXT NOT NULL, venue_execution_id TEXT,
    side TEXT NOT NULL, price REAL NOT NULL, quantity REAL NOT NULL,
    fee_actual REAL, ts REAL NOT NULL, note TEXT);
CREATE TABLE IF NOT EXISTS positions (
    position_id TEXT PRIMARY KEY, quote_id TEXT NOT NULL, execution_id TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'open',            -- open | settled
    outcome TEXT,                                  -- no_win | yes_win | unresolved (NULL while open)
    price REAL NOT NULL, quantity REAL NOT NULL, fee_actual REAL,
    cashflow REAL, settled_ts REAL, reconciled INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS cash_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, kind TEXT NOT NULL,
    amount REAL NOT NULL, ref TEXT NOT NULL, note TEXT);
CREATE TABLE IF NOT EXISTS funnel_claims (
    rfq_id TEXT PRIMARY KEY, claim_ts REAL NOT NULL,
    created_ts REAL, ws_recv_ts REAL, clock_offset_s REAL);
CREATE TABLE IF NOT EXISTS funnel_outcomes (
    rfq_id TEXT PRIMARY KEY, outcome TEXT NOT NULL, reason TEXT, action TEXT,
    created_ts REAL, ws_recv_ts REAL, eval_start_ts REAL, decided_ts REAL,
    clock_offset_s REAL, consensus_coverage INTEGER,
    quote_price REAL, fair_no REAL, recorded_ts REAL NOT NULL);
CREATE INDEX IF NOT EXISTS ix_funnel_claims_claim_ts ON funnel_claims(claim_ts);
CREATE INDEX IF NOT EXISTS ix_funnel_outcomes_recorded_ts ON funnel_outcomes(recorded_ts);
"""


def now_iso(ts: float) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


class Journal:
    def __init__(self, path: str):
        self.path = path
        self._lock = threading.RLock()
        self._c = sqlite3.connect(path, check_same_thread=False)
        self._c.row_factory = sqlite3.Row
        with self._lock:
            self._c.execute("PRAGMA journal_mode=WAL")
            self._c.executescript(_SCHEMA)
            self._c.commit()

    def close(self) -> None:
        with self._lock:
            self._c.close()

    # ---- audit + meta -------------------------------------------------------------
    def event(self, kind: str, ref: str | None, payload: dict, ts: float | None = None) -> None:
        ts = time.time() if ts is None else ts
        with self._lock:
            self._c.execute("INSERT INTO events (ts, kind, ref, payload_json) VALUES (?,?,?,?)",
                            (ts, kind, ref, json.dumps(payload, default=str)))
            self._c.commit()

    def meta_get(self, key: str) -> str | None:
        with self._lock:
            r = self._c.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return None if r is None else r["value"]

    def meta_set(self, key: str, value: str) -> None:
        with self._lock:
            self._c.execute("INSERT INTO meta (key, value) VALUES (?,?) "
                            "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
            self._c.commit()

    def meta_del(self, key: str) -> None:
        with self._lock:
            self._c.execute("DELETE FROM meta WHERE key=?", (key,))
            self._c.commit()

    # ---- kill switch ----------------------------------------------------------------
    @property
    def killed(self) -> bool:
        return self.meta_get(KILL_KEY) is not None

    @property
    def kill_reason(self) -> str | None:
        return self.meta_get(KILL_KEY)

    def trip_kill(self, reason: str, ts: float | None = None) -> None:
        if not self.killed:
            self.meta_set(KILL_KEY, reason)
            self.event("kill_tripped", None, {"reason": reason}, ts)

    def reset_kill(self, ts: float | None = None) -> None:
        """Manual reset only. Nothing in the engine calls this on its own."""
        self.meta_del(KILL_KEY)
        self.event("kill_reset", None, {}, ts)

    # ---- decisions ------------------------------------------------------------------
    def record_decision(self, d, legs: list, ts: float) -> str:
        """Persist a candidate decision (quote or abstention). Raises on a duplicate
        rfq_id: one response per unique RFQ is a hard rule, not a preference."""
        decision_id = f"dec:{d.rfq_id}"
        players = sorted({l.get("player_norm") for l in legs if isinstance(l, dict) and l.get("player_norm")})
        with self._lock:
            self._c.execute(
                "INSERT INTO decisions (decision_id, rfq_id, ts, action, reason, arm, band, fair_no,"
                " quote_price, tick_delta, component_id, event_date, resolved_quantity, games_json,"
                " players_json, legs_json)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (decision_id, d.rfq_id, ts, d.action, d.reason, d.arm, d.band, d.fair_no,
                 d.quote_price, d.tick_delta, d.component_id, d.event_date, d.resolved_quantity,
                 json.dumps(list(d.component_games)), json.dumps(players),
                 json.dumps(legs, default=str)))
            self._bump_decisions_total_locked()
            self._c.commit()
        self.event("decision", d.rfq_id, {"action": d.action, "reason": d.reason, "arm": d.arm,
                                          "band": d.band, "price": d.quote_price}, ts)
        return decision_id

    @staticmethod
    def _decision_row(r) -> dict | None:
        if r is None:
            return None
        d = dict(r)
        d["games"] = json.loads(d.pop("games_json") or "[]")
        d["players"] = json.loads(d.pop("players_json") or "[]")
        d["legs"] = json.loads(d.pop("legs_json") or "[]")
        return d

    def decision_for_rfq(self, rfq_id: str) -> dict | None:
        with self._lock:
            r = self._c.execute("SELECT * FROM decisions WHERE rfq_id=?", (rfq_id,)).fetchone()
        return self._decision_row(r)

    def decision_by_id(self, decision_id: str) -> dict | None:
        with self._lock:
            r = self._c.execute("SELECT * FROM decisions WHERE decision_id=?", (decision_id,)).fetchone()
        return self._decision_row(r)

    def _decisions_total_locked(self) -> int:
        """Running decisions total from meta (caller holds the lock). Seeds
        itself with one full COUNT(*) the first time it is read on a journal
        that predates the counter; every later read is O(1)."""
        row = self._c.execute(
            "SELECT value FROM meta WHERE key=?", (DECISIONS_TOTAL_KEY,)
        ).fetchone()
        if row is not None:
            return int(row[0])
        total = int(self._c.execute("SELECT COUNT(*) AS n FROM decisions").fetchone()["n"])
        self._c.execute(
            "INSERT INTO meta (key, value) VALUES (?,?)", (DECISIONS_TOTAL_KEY, str(total))
        )
        self._c.commit()
        return total

    def _bump_decisions_total_locked(self) -> None:
        """Increment the running decisions total inside the caller's
        transaction (caller holds the lock and commits). If the counter has
        never been seeded, the COUNT(*) here already includes the row the
        caller just inserted in this transaction, so it IS the new total."""
        row = self._c.execute(
            "SELECT value FROM meta WHERE key=?", (DECISIONS_TOTAL_KEY,)
        ).fetchone()
        if row is None:
            total = int(self._c.execute("SELECT COUNT(*) AS n FROM decisions").fetchone()["n"])
            self._c.execute(
                "INSERT INTO meta (key, value) VALUES (?,?)",
                (DECISIONS_TOTAL_KEY, str(total)),
            )
        else:
            self._c.execute(
                "UPDATE meta SET value=? WHERE key=?",
                (str(int(row[0]) + 1), DECISIONS_TOTAL_KEY),
            )

    def count_decisions(self, action: str | None = None, band: str | None = None) -> int:
        if action is None and band is None:
            with self._lock:
                return self._decisions_total_locked()
        q = "SELECT COUNT(*) AS n FROM decisions"
        conds, args = [], []
        if action:
            conds.append("action=?")
            args.append(action)
        if band:
            conds.append("band=?")
            args.append(band)
        if conds:
            q += " WHERE " + " AND ".join(conds)
        with self._lock:
            return int(self._c.execute(q, args).fetchone()["n"])

    # ---- components -------------------------------------------------------------------
    def register_component(self, component_id: str, games, decision_id: str, ts: float) -> None:
        with self._lock:
            self._c.execute(
                "INSERT OR IGNORE INTO components (component_id, games_json, created_ts, created_by_decision)"
                " VALUES (?,?,?,?)", (component_id, json.dumps(sorted(games)), ts, decision_id))
            self._c.commit()

    def components(self) -> dict:
        with self._lock:
            rows = self._c.execute("SELECT component_id, games_json FROM components").fetchall()
        return {r["component_id"]: json.loads(r["games_json"]) for r in rows}

    # ---- quotes -----------------------------------------------------------------------
    def persist_intent(self, *, quote_id: str, decision_id: str, rfq_id: str, price: float,
                       quantity: float, reserved_fee: float, reserved_exposure: float,
                       band: str, component_id: str | None, event_date: str | None,
                       fair_at_submission: float, ts: float) -> None:
        """The pre-send write. This MUST commit before any transport call; the engine's
        ordering (and its fixture) depends on it."""
        with self._lock:
            self._c.execute(
                "INSERT INTO quotes (quote_id, decision_id, rfq_id, state, side, price, quantity,"
                " reserved_fee, reserved_exposure, band, component_id, event_date, fair_at_submission,"
                " created_ts, updated_ts) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (quote_id, decision_id, rfq_id, Q_INTENT, "no", price, quantity, reserved_fee,
                 reserved_exposure, band, component_id, event_date, fair_at_submission, ts, ts))
            self._c.commit()
        self.event("quote_intent", quote_id, {"rfq_id": rfq_id, "price": price, "quantity": quantity,
                                              "reserved_exposure": reserved_exposure}, ts)

    def set_quote_state(self, quote_id: str, state: str, ts: float, note: str | None = None,
                        venue_quote_id: str | None = None) -> None:
        with self._lock:
            self._c.execute(
                "UPDATE quotes SET state=?, updated_ts=?, note=COALESCE(?, note),"
                " venue_quote_id=COALESCE(?, venue_quote_id) WHERE quote_id=?",
                (state, ts, note, venue_quote_id, quote_id))
            self._c.commit()
        self.event("quote_state", quote_id, {"state": state, "note": note}, ts)

    def mark_sent(self, quote_id: str, venue_quote_id: str, ts: float) -> None:
        with self._lock:
            self._c.execute("UPDATE quotes SET state=?, venue_quote_id=?, sent_ts=?, updated_ts=? WHERE quote_id=?",
                            (Q_SENT, venue_quote_id, ts, ts, quote_id))
            self._c.commit()
        self.event("quote_sent", quote_id, {"venue_quote_id": venue_quote_id}, ts)

    def mark_acked(self, quote_id: str, ts: float) -> None:
        with self._lock:
            self._c.execute("UPDATE quotes SET state=?, ack_ts=?, updated_ts=? WHERE quote_id=?",
                            (Q_ACKED, ts, ts, quote_id))
            self._c.commit()
        self.event("quote_acked", quote_id, {}, ts)

    def get_quote(self, quote_id: str) -> dict | None:
        with self._lock:
            r = self._c.execute("SELECT * FROM quotes WHERE quote_id=?", (quote_id,)).fetchone()
        return dict(r) if r else None

    def quote_for_rfq(self, rfq_id: str) -> dict | None:
        with self._lock:
            r = self._c.execute("SELECT * FROM quotes WHERE rfq_id=?", (rfq_id,)).fetchone()
        return dict(r) if r else None

    def quotes_in(self, states) -> list[dict]:
        states = tuple(states)
        with self._lock:
            rows = self._c.execute(
                "SELECT * FROM quotes WHERE state IN (%s)" % ",".join("?" * len(states)), states).fetchall()
        return [dict(r) for r in rows]

    def transmitted_quote_ids(self) -> list[str]:
        """Quote ids carrying transmission evidence (venue_quote_id or sent_ts).

        mark_sent sets both atomically when the venue returns a quote id, so
        the evidence survives every later lifecycle state (acked,
        cancel_pending, executed, cancelled)."""
        with self._lock:
            rows = self._c.execute(
                "SELECT quote_id FROM quotes "
                "WHERE venue_quote_id IS NOT NULL OR sent_ts IS NOT NULL").fetchall()
        return [r["quote_id"] for r in rows]

    # ---- executions / positions / cash --------------------------------------------------
    def record_execution(self, *, execution_id: str, quote_id: str, venue_execution_id: str | None,
                         side: str, price: float, quantity: float, fee_actual: float | None,
                         ts: float, note: str | None = None) -> str:
        """Join a venue execution to our quote ID and open its position. Cash events for the
        premium (and the fee, when the venue reports it at execution) are written with the
        execution so settlement reconciliation has something independent to check against."""
        position_id = f"pos:{execution_id}"
        with self._lock:
            self._c.execute(
                "INSERT INTO executions (execution_id, quote_id, venue_execution_id, side, price, quantity,"
                " fee_actual, ts, note) VALUES (?,?,?,?,?,?,?,?,?)",
                (execution_id, quote_id, venue_execution_id, side, price, quantity, fee_actual, ts, note))
            self._c.execute(
                "INSERT INTO positions (position_id, quote_id, execution_id, state, price, quantity, fee_actual)"
                " VALUES (?,?,?,?,?,?,?)",
                (position_id, quote_id, execution_id, "open", price, quantity, fee_actual))
            self._c.execute(
                "INSERT INTO cash_events (ts, kind, amount, ref, note) VALUES (?,?,?,?,?)",
                (ts, "premium_paid", -(price * quantity), position_id, "NO premium paid at execution"))
            if fee_actual is not None:
                self._c.execute(
                    "INSERT INTO cash_events (ts, kind, amount, ref, note) VALUES (?,?,?,?,?)",
                    (ts, "fee_paid", -fee_actual, position_id, "venue-reported execution fee"))
            self._c.commit()
        self.event("execution", quote_id, {"execution_id": execution_id, "side": side, "price": price,
                                           "quantity": quantity, "fee_actual": fee_actual}, ts)
        return position_id

    def get_position(self, position_id: str) -> dict | None:
        with self._lock:
            r = self._c.execute("SELECT * FROM positions WHERE position_id=?", (position_id,)).fetchone()
        return dict(r) if r else None

    def positions(self, state: str | None = None) -> list[dict]:
        with self._lock:
            if state:
                rows = self._c.execute("SELECT * FROM positions WHERE state=?", (state,)).fetchall()
            else:
                rows = self._c.execute("SELECT * FROM positions").fetchall()
        return [dict(r) for r in rows]

    def settle_position(self, position_id: str, outcome: str, cashflow: float, ts: float) -> None:
        with self._lock:
            self._c.execute(
                "UPDATE positions SET state='settled', outcome=?, cashflow=?, settled_ts=? WHERE position_id=?",
                (outcome, cashflow, ts, position_id))
            if cashflow > 0:
                self._c.execute(
                    "INSERT INTO cash_events (ts, kind, amount, ref, note) VALUES (?,?,?,?,?)",
                    (ts, "payout_received", cashflow + self._position_cost(position_id), position_id,
                     "settlement payout (gross of premium and fee already booked)"))
            self._c.commit()
        self.event("position_settled", position_id, {"outcome": outcome, "cashflow": cashflow}, ts)

    def _position_cost(self, position_id: str) -> float:
        """Premium + fee already booked as cash outflows for a position (positive number)."""
        with self._lock:
            r = self._c.execute(
                "SELECT COALESCE(SUM(-amount),0) AS s FROM cash_events WHERE ref=? AND kind IN ('premium_paid','fee_paid')",
                (position_id,)).fetchone()
        return float(r["s"])

    def mark_reconciled(self, position_id: str, ts: float) -> None:
        with self._lock:
            self._c.execute("UPDATE positions SET reconciled=1 WHERE position_id=?", (position_id,))
            self._c.commit()
        self.event("position_reconciled", position_id, {}, ts)

    def cash_events(self, ref: str | None = None) -> list[dict]:
        with self._lock:
            if ref:
                rows = self._c.execute("SELECT * FROM cash_events WHERE ref=? ORDER BY id", (ref,)).fetchall()
            else:
                rows = self._c.execute("SELECT * FROM cash_events ORDER BY id").fetchall()
        return [dict(r) for r in rows]

    def add_cash_event(self, kind: str, amount: float, ref: str, ts: float, note: str | None = None) -> None:
        with self._lock:
            self._c.execute("INSERT INTO cash_events (ts, kind, amount, ref, note) VALUES (?,?,?,?,?)",
                            (ts, kind, amount, ref, note))
            self._c.commit()

    # ---- funnel accounting ------------------------------------------------------------
    def record_funnel_claim(
        self,
        rfq_id: str,
        claim_ts: float,
        *,
        created_ts: float | None = None,
        ws_recv_ts: float | None = None,
        clock_offset_s: float | None = None,
    ) -> bool:
        """Record the first claim for an RFQ. Returns True iff a new row was inserted."""
        with self._lock:
            counters = self._funnel_cons_counters_locked()
            cur = self._c.execute(
                "INSERT OR IGNORE INTO funnel_claims"
                " (rfq_id, claim_ts, created_ts, ws_recv_ts, clock_offset_s)"
                " VALUES (?,?,?,?,?)",
                (rfq_id, claim_ts, created_ts, ws_recv_ts, clock_offset_s),
            )
            inserted = cur.rowcount == 1
            if inserted:
                counters["claims"] += 1
                row = self._c.execute(
                    "SELECT outcome FROM funnel_outcomes WHERE rfq_id=?", (rfq_id,)
                ).fetchone()
                if row is not None:
                    # A pre-existing orphan outcome joins this claim: it
                    # leaves the orphan count and joins its outcome bucket.
                    counters["joined"] += 1
                    counters["orphans"] -= 1
                    key = _FUNNEL_CONS_OUTCOME_KEYS.get(row[0])
                    if key is not None:
                        counters[key] += 1
                self._store_funnel_cons_counters_locked(counters)
            self._c.commit()
            return inserted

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
    ) -> bool:
        """Record the first terminal outcome for an RFQ (first writer wins).
        Returns True iff a new row was inserted."""
        rec_ts = time.time() if recorded_ts is None else recorded_ts
        with self._lock:
            counters = self._funnel_cons_counters_locked()
            cur = self._c.execute(
                "INSERT OR IGNORE INTO funnel_outcomes"
                " (rfq_id, outcome, reason, action, created_ts, ws_recv_ts, eval_start_ts,"
                "  decided_ts, clock_offset_s, consensus_coverage, quote_price, fair_no, recorded_ts)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    rfq_id,
                    outcome,
                    reason,
                    action,
                    created_ts,
                    ws_recv_ts,
                    eval_start_ts,
                    decided_ts,
                    clock_offset_s,
                    consensus_coverage,
                    quote_price,
                    fair_no,
                    rec_ts,
                ),
            )
            inserted = cur.rowcount == 1
            if inserted:
                has_claim = self._c.execute(
                    "SELECT 1 FROM funnel_claims WHERE rfq_id=?", (rfq_id,)
                ).fetchone() is not None
                if has_claim:
                    counters["joined"] += 1
                    key = _FUNNEL_CONS_OUTCOME_KEYS.get(outcome)
                    if key is not None:
                        counters[key] += 1
                else:
                    counters["orphans"] += 1
                self._store_funnel_cons_counters_locked(counters)
            self._c.commit()
            return inserted

    def funnel_claim_for(self, rfq_id: str) -> dict | None:
        with self._lock:
            r = self._c.execute("SELECT * FROM funnel_claims WHERE rfq_id=?", (rfq_id,)).fetchone()
        return dict(r) if r else None

    def funnel_outcome_for(self, rfq_id: str) -> dict | None:
        with self._lock:
            r = self._c.execute("SELECT * FROM funnel_outcomes WHERE rfq_id=?", (rfq_id,)).fetchone()
        return dict(r) if r else None

    # ---- funnel conservation counters ------------------------------------
    # Invariant: counters == the unwindowed SQL computation below, at all
    # times. Every funnel_claims / funnel_outcomes write in this class
    # (single and bulk) seeds the counters if needed BEFORE its insert and
    # applies its delta in the same transaction, so a crash leaves the
    # rows and the counters consistent (both committed or neither).
    #   claims  = rows in funnel_claims
    #   joined  = outcomes whose rfq_id has a claim (any outcome string)
    #   <bucket> = joined outcomes in that canonical outcome class
    #   orphans = outcomes whose rfq_id has no claim
    # Derived exactly as the SQL form: in_flight = claims - joined, and
    # discrepancy = claims - (four buckets) - in_flight (= joined minus
    # the four buckets, so a non-canonical joined outcome still surfaces
    # as a discrepancy, never silently absorbed).

    def _store_funnel_cons_counters_locked(self, counters: dict) -> None:
        self._c.execute(
            "INSERT INTO meta (key, value) VALUES (?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (FUNNEL_CONSERVATION_COUNTERS_KEY, json.dumps(counters, sort_keys=True)),
        )

    def _funnel_cons_counters_locked(self) -> dict:
        """Running conservation counters from meta (caller holds the lock).
        Seeds itself with one full SQL computation the first time it is
        read or bumped on a journal that predates the counters; every
        later access is O(1). Callers must invoke this BEFORE applying a
        funnel write, so the seed reflects the pre-write state."""
        row = self._c.execute(
            "SELECT value FROM meta WHERE key=?", (FUNNEL_CONSERVATION_COUNTERS_KEY,)
        ).fetchone()
        if row is not None:
            stored = json.loads(row[0])
            return {k: int(stored[k]) for k in
                    ("claims", "joined", "shed_stale", "evicted_deleted",
                     "fast_abstained", "decided", "orphans")}
        sql = self._funnel_conservation_sql_locked(None, None)
        counters = {
            "claims": sql["received_unique"],
            "joined": sql["received_unique"] - sql["in_flight"],
            "shed_stale": sql["shed_stale"],
            "evicted_deleted": sql["evicted_deleted"],
            "fast_abstained": sql["fast_abstained"],
            "decided": sql["decided"],
            "orphans": sql["orphan_outcomes"],
        }
        self._store_funnel_cons_counters_locked(counters)
        self._c.commit()
        return counters

    def _funnel_conservation_sql_locked(
        self,
        since_ts: float | None,
        until_ts: float | None,
    ) -> dict:
        """The original exact SQL computation (caller holds the lock).
        Kept for windowed calls and for seeding the counters."""
        conds: list[str] = []
        args: list = [
            FUNNEL_OUTCOME_SHED_STALE,
            FUNNEL_OUTCOME_EVICTED_DELETED,
            FUNNEL_OUTCOME_FAST_ABSTAINED,
            FUNNEL_OUTCOME_DECIDED,
        ]
        if since_ts is not None:
            conds.append("c.claim_ts >= ?")
            args.append(since_ts)
        if until_ts is not None:
            conds.append("c.claim_ts < ?")
            args.append(until_ts)
        where_sql = (" WHERE " + " AND ".join(conds)) if conds else ""
        agg_sql = (
            "SELECT"
            " COUNT(*) AS received_unique,"
            " COALESCE(SUM(CASE WHEN o.outcome = ? THEN 1 ELSE 0 END), 0) AS shed_stale,"
            " COALESCE(SUM(CASE WHEN o.outcome = ? THEN 1 ELSE 0 END), 0) AS evicted_deleted,"
            " COALESCE(SUM(CASE WHEN o.outcome = ? THEN 1 ELSE 0 END), 0) AS fast_abstained,"
            " COALESCE(SUM(CASE WHEN o.outcome = ? THEN 1 ELSE 0 END), 0) AS decided,"
            " COALESCE(SUM(CASE WHEN o.rfq_id IS NULL THEN 1 ELSE 0 END), 0) AS in_flight"
            " FROM funnel_claims c"
            " LEFT JOIN funnel_outcomes o ON o.rfq_id = c.rfq_id"
            + where_sql
        )
        orphan_sql = (
            "SELECT COUNT(*) AS n"
            " FROM funnel_outcomes o"
            " LEFT JOIN funnel_claims c ON c.rfq_id = o.rfq_id"
            " WHERE c.rfq_id IS NULL"
        )
        with self._lock:
            row = self._c.execute(agg_sql, args).fetchone()
            orphan_row = self._c.execute(orphan_sql).fetchone()
        received_unique = int(row["received_unique"])
        shed_stale = int(row["shed_stale"])
        evicted_deleted = int(row["evicted_deleted"])
        fast_abstained = int(row["fast_abstained"])
        decided = int(row["decided"])
        in_flight = int(row["in_flight"])
        orphan_outcomes = int(orphan_row["n"])
        discrepancy = received_unique - (shed_stale + evicted_deleted + fast_abstained + decided) - in_flight
        return {
            "since_ts": since_ts,
            "until_ts": until_ts,
            "received_unique": received_unique,
            "shed_stale": shed_stale,
            "evicted_deleted": evicted_deleted,
            "fast_abstained": fast_abstained,
            "decided": decided,
            "in_flight": in_flight,
            "orphan_outcomes": orphan_outcomes,
            "discrepancy": discrepancy,
        }

    def funnel_conservation(
        self,
        since_ts: float | None = None,
        until_ts: float | None = None,
    ) -> dict:
        """Exact funnel conservation counts for claims in [since_ts, until_ts).

        The unwindowed form (the live hourly check's call) is served from
        the running counters in O(1): identical numbers to the SQL form,
        at any history size. A windowed call keeps the SQL form, whose
        cost is proportional to the claims scanned; its callers are
        offline readers and tests, never the live loop."""
        if since_ts is not None or until_ts is not None:
            with self._lock:
                return self._funnel_conservation_sql_locked(since_ts, until_ts)
        with self._lock:
            counters = self._funnel_cons_counters_locked()
        received_unique = counters["claims"]
        in_flight = counters["claims"] - counters["joined"]
        discrepancy = received_unique - (
            counters["shed_stale"] + counters["evicted_deleted"]
            + counters["fast_abstained"] + counters["decided"]
        ) - in_flight
        return {
            "since_ts": None,
            "until_ts": None,
            "received_unique": received_unique,
            "shed_stale": counters["shed_stale"],
            "evicted_deleted": counters["evicted_deleted"],
            "fast_abstained": counters["fast_abstained"],
            "decided": counters["decided"],
            "in_flight": in_flight,
            "orphan_outcomes": counters["orphans"],
            "discrepancy": discrepancy,
        }

    def funnel_reconciled_through(self) -> float | None:
        """Watermark: the before_ts cutoff of the last COMPLETED startup
        funnel reconciliation, or None if none has completed on this
        journal. Startup reconciliation only needs to scan claims/outcomes
        from (watermark - overlap) forward: claims are written only by a
        running process, and every earlier start's completed reconciliation
        already resolved everything older."""
        raw = self.meta_get(FUNNEL_RECONCILED_THROUGH_KEY)
        return None if raw is None else float(raw)

    def set_funnel_reconciled_through(self, ts: float) -> None:
        self.meta_set(FUNNEL_RECONCILED_THROUGH_KEY, repr(float(ts)))

    def unresolved_funnel_claims(
        self, before_ts: float | None = None, since_ts: float | None = None
    ) -> list[dict]:
        """Claims with no funnel outcome yet (optionally only
        since_ts <= claim_ts < before_ts)."""
        sql = ("SELECT c.* FROM funnel_claims c LEFT JOIN funnel_outcomes o"
               " ON o.rfq_id = c.rfq_id WHERE o.rfq_id IS NULL")
        args: list = []
        if since_ts is not None:
            sql += " AND c.claim_ts >= ?"
            args.append(float(since_ts))
        if before_ts is not None:
            sql += " AND c.claim_ts < ?"
            args.append(float(before_ts))
        sql += " ORDER BY c.claim_ts"
        with self._lock:
            rows = self._c.execute(sql, args).fetchall()
        return [dict(r) for r in rows]

    def orphan_funnel_outcomes(self, since_ts: float | None = None) -> list[dict]:
        """Outcome rows with no matching claim row (optionally only
        recorded_ts >= since_ts)."""
        sql = ("SELECT o.* FROM funnel_outcomes o LEFT JOIN funnel_claims c"
               " ON c.rfq_id = o.rfq_id WHERE c.rfq_id IS NULL")
        args: list = []
        if since_ts is not None:
            sql += " AND o.recorded_ts >= ?"
            args.append(float(since_ts))
        sql += " ORDER BY o.recorded_ts"
        with self._lock:
            rows = self._c.execute(sql, args).fetchall()
        return [dict(r) for r in rows]

    # Wedge fix (OPS-226, 2026-12-31): bulk funnel writes commit in bounded
    # chunks instead of one unbounded transaction per batch. The single
    # transaction form (d7b03bd) removed the per-record commit cost but left
    # the batch size unbounded: under the post-restart reconnect burst the
    # main loop drained tens of thousands of accumulated drop/intake rows in
    # one synchronous call and could not beat the 240 s liveness watchdog
    # until the whole batch finished (watchdog exits 13:27-13:53Z on
    # 0d290bb, main thread sampled inside these bulk writes). Chunked
    # commits bound each transaction; the caller-facing semantics are
    # unchanged (INSERT OR IGNORE, first writer wins, same rows). A crash
    # mid-batch leaves a committed prefix; the un-written remainder is
    # re-driven by the restart reconciliation, exactly as a crash before
    # the old single commit would have been.
    FUNNEL_BULK_CHUNK_SIZE = 500

    def record_funnel_claims_bulk(self, rows, *, chunk_size: int | None = None) -> int:
        """INSERT OR IGNORE many claims, committing every chunk_size rows.
        Each row is a dict with rfq_id, claim_ts and optional created_ts,
        ws_recv_ts, clock_offset_s. Returns the number of rows actually
        inserted."""
        rows = list(rows)
        if not rows:
            return 0
        chunk = int(chunk_size) if chunk_size else self.FUNNEL_BULK_CHUNK_SIZE
        if chunk < 1:
            chunk = self.FUNNEL_BULK_CHUNK_SIZE
        params = [
            (r["rfq_id"], float(r["claim_ts"]), r.get("created_ts"),
             r.get("ws_recv_ts"), r.get("clock_offset_s"))
            for r in rows
        ]
        inserted = 0
        with self._lock:
            counters = self._funnel_cons_counters_locked()
            for start in range(0, len(params), chunk):
                part = params[start:start + chunk]
                # Orphan outcomes among this chunk's ids join when their
                # claim lands below; classify BEFORE the insert, from the
                # pre-chunk state (first occurrence wins for dup ids).
                ids = list(dict.fromkeys(p[0] for p in part))
                marks = ",".join("?" * len(ids))
                existing_claims = {
                    r[0] for r in self._c.execute(
                        f"SELECT rfq_id FROM funnel_claims WHERE rfq_id IN ({marks})", ids
                    ).fetchall()
                }
                joining = {
                    r[0]: r[1] for r in self._c.execute(
                        f"SELECT rfq_id, outcome FROM funnel_outcomes WHERE rfq_id IN ({marks})", ids
                    ).fetchall()
                    if r[0] not in existing_claims
                }
                cur = self._c.executemany(
                    "INSERT OR IGNORE INTO funnel_claims"
                    " (rfq_id, claim_ts, created_ts, ws_recv_ts, clock_offset_s)"
                    " VALUES (?,?,?,?,?)",
                    part,
                )
                inserted += cur.rowcount
                counters["claims"] += cur.rowcount
                for outcome in joining.values():
                    counters["joined"] += 1
                    counters["orphans"] -= 1
                    key = _FUNNEL_CONS_OUTCOME_KEYS.get(outcome)
                    if key is not None:
                        counters[key] += 1
                self._store_funnel_cons_counters_locked(counters)
                self._c.commit()
        return inserted

    def record_funnel_outcomes_bulk(self, rows, *, recorded_ts: float,
                                     chunk_size: int | None = None) -> int:
        """INSERT OR IGNORE many outcomes, committing every chunk_size rows.
        Each row is a dict with rfq_id, outcome and optional reason, action,
        created_ts, ws_recv_ts, eval_start_ts, decided_ts, clock_offset_s,
        consensus_coverage, quote_price, fair_no. Returns the number of rows
        actually inserted."""
        rows = list(rows)
        if not rows:
            return 0
        chunk = int(chunk_size) if chunk_size else self.FUNNEL_BULK_CHUNK_SIZE
        if chunk < 1:
            chunk = self.FUNNEL_BULK_CHUNK_SIZE
        rec_ts = float(recorded_ts)
        params = [
            (r["rfq_id"], r["outcome"], r.get("reason"), r.get("action"),
             r.get("created_ts"), r.get("ws_recv_ts"), r.get("eval_start_ts"),
             r.get("decided_ts"), r.get("clock_offset_s"), r.get("consensus_coverage"),
             r.get("quote_price"), r.get("fair_no"), rec_ts)
            for r in rows
        ]
        inserted = 0
        with self._lock:
            counters = self._funnel_cons_counters_locked()
            for start in range(0, len(params), chunk):
                part = params[start:start + chunk]
                # Classify this chunk's first-occurrence ids BEFORE the
                # insert, from the pre-chunk state: an inserted outcome
                # joins its claim if one exists, else it is an orphan.
                ids = list(dict.fromkeys(p[0] for p in part))
                marks = ",".join("?" * len(ids))
                existing_outcomes = {
                    r[0] for r in self._c.execute(
                        f"SELECT rfq_id FROM funnel_outcomes WHERE rfq_id IN ({marks})", ids
                    ).fetchall()
                }
                existing_claims = {
                    r[0] for r in self._c.execute(
                        f"SELECT rfq_id FROM funnel_claims WHERE rfq_id IN ({marks})", ids
                    ).fetchall()
                }
                first_outcome: dict = {}
                for p in part:
                    first_outcome.setdefault(p[0], p[1])
                cur = self._c.executemany(
                    "INSERT OR IGNORE INTO funnel_outcomes"
                    " (rfq_id, outcome, reason, action, created_ts, ws_recv_ts, eval_start_ts,"
                    "  decided_ts, clock_offset_s, consensus_coverage, quote_price, fair_no, recorded_ts)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    part,
                )
                inserted += cur.rowcount
                for rfq_id, outcome in first_outcome.items():
                    if rfq_id in existing_outcomes:
                        continue
                    if rfq_id in existing_claims:
                        counters["joined"] += 1
                        key = _FUNNEL_CONS_OUTCOME_KEYS.get(outcome)
                        if key is not None:
                            counters[key] += 1
                    else:
                        counters["orphans"] += 1
                self._store_funnel_cons_counters_locked(counters)
                self._c.commit()
        return inserted
