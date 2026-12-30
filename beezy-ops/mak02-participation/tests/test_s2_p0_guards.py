"""Tests for OPS-226 S2 speed Step 1B (d): P0 booking guards.

Covers:
  1. POST timeout AFTER venue created the quote (found via get_quotes by rfq_id):
     reservation stays held, sends paused, pending_reconcile meta + event written;
     recovery_protocol promotes to Q_SENT with venue_quote_id, clears meta,
     emits s2_pending_reconcile_resolved {outcome: "found"}, keeps reservation
     intact, makes no second send and no delete.
  2. POST HTTP 504 and venue never has the quote:
     stays reserved and paused before two absent scans spanning >= 120s;
     after 2+ complete absent scans spanning >= 120s, reservation released once,
     state Q_UNSENT with note "send_uncertain_absent_on_venue", metas cleared,
     event {outcome: "absent_released"}, resume_sends() succeeds.
  3. resume_sends() refuses while a pending_reconcile meta exists even if no row
     is currently in Q_SEND_UNCERTAIN.
  4. quote_accepted delivered BEFORE process_rfq's send returns (mid-call):
     stashed under rfq_id ("PROMOTED_PENDING"), duplicate stash is idempotent,
     drained once after mark_sent + readback -> exactly one confirm_quote call,
     exposure booked once on execution, duplicate acceptance afterwards returns
     "IGNORED" and changes nothing.
  5. quote_accepted delivered while send fails into Q_SEND_UNCERTAIN:
     stashed as "PROMOTED_PENDING", then drained on recovery "found" promotion ->
     exactly one confirm_quote call.
  6. quote_accepted for an unknown rfq: "IGNORED", no state change.
"""

from __future__ import annotations

import json
import os
import sys

_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_CONFIRMED, Q_EXECUTED, Q_INTENT, Q_SEND_UNCERTAIN, Q_SENT, Q_UNSENT
from mlb.execution.kalshi.client import KalshiAPIError
from s2_config import S2Config
from s2_decide import S2LegInput, S2RFQInput
from s2_engine import S2Engine
from s2_risk import fee_bound

NOW = 1798600000.0
TIP = NOW + 3600.0


def _cfg(**kwargs) -> S2Config:
    return S2Config(require_probe_confirmation=False, **kwargs)


def _rfq(rfq_id: str, *, target_cost_dollars: float = 10.0) -> S2RFQInput:
    return S2RFQInput(
        rfq_id,
        "KXMVECROSS-S2",
        (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-30:CHI@MIA", 0.70, NOW - 5.0, TIP, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-30:POR@BOS", 0.50, NOW - 5.0, TIP, "pregame", n_books=3),
        ),
        target_cost_dollars=target_cost_dollars,
    )


def _events(j: Journal, kind: str, ref: str | None = None) -> list[dict]:
    with j._lock:
        if ref is None:
            rows = j._c.execute(
                "SELECT ts, ref, payload_json FROM events WHERE kind = ? ORDER BY id ASC",
                (kind,),
            ).fetchall()
        else:
            rows = j._c.execute(
                "SELECT ts, ref, payload_json FROM events WHERE kind = ? AND ref = ? ORDER BY id ASC",
                (kind, ref),
            ).fetchall()
    return [
        {"ts": float(r["ts"]), "ref": r["ref"], "payload": json.loads(r["payload_json"])}
        for r in rows
    ]


class _ScriptedGuardTransport:
    def __init__(self):
        self.send_calls: list[tuple[str, str, str]] = []
        self.venue_quotes: dict[str, dict] = {}
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.send_hook = None
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.send_calls.append((rfq_id, yes_bid, no_bid))
        if self.send_hook is not None:
            return self.send_hook(self, rfq_id, yes_bid, no_bid)
        vid = f"vq-{rfq_id}"
        self.venue_quotes[vid] = {
            "id": vid,
            "rfq_id": rfq_id,
            "status": "open",
            "no_contracts_fp": "15.00",
        }
        return vid, 5.0

    def get_quote(self, venue_quote_id: str):
        return self.venue_quotes.get(venue_quote_id)

    def get_quotes(self, status: str = "open"):
        return [dict(r) for r in self.venue_quotes.values() if r.get("status") == status]

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)
        if venue_quote_id in self.venue_quotes:
            self.venue_quotes[venue_quote_id]["status"] = "cancelled"

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        self.confirmed.append((venue_quote_id, rfq_id))


def test_timeout_after_venue_create_promotes_found_without_resend(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _ScriptedGuardTransport()
    now_box = [NOW]

    def _timeout_after_create(tr, rfq_id, yes_bid, no_bid):
        vid = f"vq-venue-{rfq_id}"
        tr.venue_quotes[vid] = {
            "id": vid,
            "rfq_id": rfq_id,
            "status": "open",
            "no_contracts_fp": "15.00",
        }
        raise TimeoutError("read timeout after venue accepted POST")

    t.send_hook = _timeout_after_create
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: now_box[0], mono_clock=lambda: 100.0, state_dir=str(tmp_path),
    )
    try:
        rfq_id = "rfq-to-found"
        qid = f"q:{rfq_id}"
        eng.process_rfq(_rfq(rfq_id), snapshot_ts=NOW, now=NOW)

        assert j.get_quote(qid)["state"] == Q_SEND_UNCERTAIN
        assert j.meta_get("sends_paused") == "send_uncertain"
        assert j.meta_get(f"pending_reconcile:{qid}") == str(NOW)
        assert eng.ledger.get_quote_row(qid)["state"] == "reserved"
        assert eng.resume_sends(NOW + 1.0) is False

        pr_evs = _events(j, "s2_pending_reconcile", rfq_id)
        assert len(pr_evs) == 1
        assert pr_evs[0]["payload"]["quote_id"] == qid
        assert pr_evs[0]["payload"]["rfq_id"] == rfq_id
        assert "TimeoutError" in pr_evs[0]["payload"]["note"]

        # Recovery finds quote open on venue -> promote to Q_SENT, keep reservation, no resend/delete
        now_box[0] = NOW + 5.0
        eng.recovery_protocol(now=NOW + 5.0)
        q_row = j.get_quote(qid)
        assert q_row["state"] == Q_SENT
        assert q_row["venue_quote_id"] == f"vq-venue-{rfq_id}"
        assert eng.ledger.get_quote_row(qid)["state"] == "reserved"
        assert j.meta_get(f"pending_reconcile:{qid}") is None
        assert len(t.send_calls) == 1
        assert t.deleted == []

        res_evs = _events(j, "s2_pending_reconcile_resolved", rfq_id)
        assert len(res_evs) == 1
        assert res_evs[0]["payload"]["outcome"] == "found"
        assert res_evs[0]["payload"]["venue_quote_id"] == f"vq-venue-{rfq_id}"
    finally:
        eng.ledger.close()
        j.close()


def test_http_504_absent_releases_only_after_two_scans_and_grace(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _ScriptedGuardTransport()
    now_box = [NOW]

    def _raise_504(tr, rfq_id, yes_bid, no_bid):
        raise KalshiAPIError(504, "<html>Gateway Timeout</html>", "POST", "/communications/quotes")

    t.send_hook = _raise_504
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: now_box[0], mono_clock=lambda: 100.0, state_dir=str(tmp_path),
    )
    try:
        rfq_id = "rfq-504-absent"
        qid = f"q:{rfq_id}"
        eng.process_rfq(_rfq(rfq_id), snapshot_ts=NOW, now=NOW)
        assert j.get_quote(qid)["state"] == Q_SEND_UNCERTAIN
        assert j.meta_get(f"pending_reconcile:{qid}") == str(NOW)
        assert j.meta_get("sends_paused") == "send_uncertain"
        wc_held = eng.ledger.snapshot(NOW)["concurrent_wc"]
        assert wc_held > 0.0

        # Scan 1: absent -> no release
        now_box[0] = NOW + 10.0
        eng.recovery_protocol(now=NOW + 10.0)
        assert j.get_quote(qid)["state"] == Q_SEND_UNCERTAIN
        assert eng.ledger.get_quote_row(qid)["state"] == "reserved"
        assert eng.resume_sends(NOW + 10.0) is False

        # Scan 2 at +60s (< 120s since first absent at +10s) -> still no release
        now_box[0] = NOW + 70.0
        eng.recovery_protocol(now=NOW + 70.0)
        assert j.get_quote(qid)["state"] == Q_SEND_UNCERTAIN
        assert eng.ledger.get_quote_row(qid)["state"] == "reserved"
        assert eng.resume_sends(NOW + 70.0) is False

        # Scan 3 at +135s (elapsed 125s >= 120s, rounds >= 2) -> released once, Q_UNSENT, resumable
        now_box[0] = NOW + 135.0
        eng.recovery_protocol(now=NOW + 135.0)
        q_row = j.get_quote(qid)
        assert q_row["state"] == Q_UNSENT
        assert q_row["note"] == "send_uncertain_absent_on_venue"
        assert eng.ledger.get_quote_row(qid)["state"] == "released"
        assert eng.ledger.snapshot(NOW + 135.0)["concurrent_wc"] == 0.0
        assert j.meta_get(f"pending_reconcile:{qid}") is None
        assert j.meta_get(f"s2_send_uncertain_absent_rounds:{qid}") is None
        assert j.meta_get(f"s2_send_uncertain_first_absent_ts:{qid}") is None
        assert eng.resume_sends(NOW + 135.0) is True
        assert j.meta_get("sends_paused") is None

        res_evs = _events(j, "s2_pending_reconcile_resolved", rfq_id)
        assert len(res_evs) == 1
        assert res_evs[0]["payload"]["outcome"] == "absent_released"

        # Subsequent recovery scan is a no-op (released once)
        eng.recovery_protocol(now=NOW + 200.0)
        assert len(_events(j, "s2_pending_reconcile_resolved", rfq_id)) == 1
    finally:
        eng.ledger.close()
        j.close()


def test_http_504_absent_releases_on_exact_two_scans_spanning_120s(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _ScriptedGuardTransport()
    now_box = [NOW]
    t.send_hook = lambda tr, r, y, n: (_ for _ in ()).throw(
        KalshiAPIError(504, "", "POST", "/communications/quotes")
    )
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: now_box[0], mono_clock=lambda: 100.0, state_dir=str(tmp_path),
    )
    try:
        rfq_id = "rfq-504-two"
        qid = f"q:{rfq_id}"
        eng.process_rfq(_rfq(rfq_id), snapshot_ts=NOW, now=NOW)
        eng.recovery_protocol(now=NOW + 1.0)
        assert j.get_quote(qid)["state"] == Q_SEND_UNCERTAIN
        eng.recovery_protocol(now=NOW + 121.0)
        assert j.get_quote(qid)["state"] == Q_UNSENT
        assert j.get_quote(qid)["note"] == "send_uncertain_absent_on_venue"
        assert eng.ledger.get_quote_row(qid)["state"] == "released"
        assert eng.resume_sends(NOW + 121.0) is True
    finally:
        eng.ledger.close()
        j.close()


def test_resume_sends_refuses_on_pending_reconcile_meta_alone(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    eng = S2Engine(j, cfg=_cfg(), clock=lambda: NOW, state_dir=str(tmp_path))
    try:
        j.meta_set("sends_paused", "send_uncertain")
        j.meta_set("pending_reconcile:q:ghost", str(NOW))
        assert eng.resume_sends(NOW + 1.0) is False
        assert j.meta_get("sends_paused") == "send_uncertain"

        j.meta_del("pending_reconcile:q:ghost")
        assert eng.resume_sends(NOW + 2.0) is True
        assert j.meta_get("sends_paused") is None
    finally:
        eng.ledger.close()
        j.close()


def test_acceptance_before_send_returns_confirms_and_books_once(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _ScriptedGuardTransport()
    mid_results: list[str] = []
    eng_box: list[S2Engine] = []

    def _send_with_mid_accept(tr, rfq_id, yes_bid, no_bid):
        # Acceptance arrives BEFORE send_quote returns (quote is still Q_INTENT)
        qid = f"q:{rfq_id}"
        assert j.get_quote(qid)["state"] == Q_INTENT
        r1 = eng_box[0].on_quote_accepted(
            qid, "no", 0.65, True, True, now=NOW + 0.05, receipt_mono=100.0
        )
        # Duplicate acceptance while still Q_INTENT is idempotent
        r2 = eng_box[0].on_quote_accepted(
            qid, "no", 0.65, True, True, now=NOW + 0.05, receipt_mono=100.0
        )
        mid_results.extend([r1, r2])
        vid = f"vq-{rfq_id}"
        tr.venue_quotes[vid] = {
            "id": vid,
            "rfq_id": rfq_id,
            "status": "open",
            "no_contracts_fp": "15.00",
        }
        return vid, 5.0

    t.send_hook = _send_with_mid_accept
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW, mono_clock=lambda: 100.2, state_dir=str(tmp_path),
    )
    eng_box.append(eng)
    try:
        rfq_id = "rfq-race-accept"
        qid = f"q:{rfq_id}"
        eng.process_rfq(_rfq(rfq_id), snapshot_ts=NOW, now=NOW)

        assert mid_results == ["PROMOTED_PENDING", "PROMOTED_PENDING"]
        assert eng._pending_acceptances == {}
        assert t.confirmed == [(f"vq-{rfq_id}", rfq_id)]
        assert j.get_quote(qid)["state"] == Q_CONFIRMED

        # Duplicate acceptance afterwards changes nothing
        dup = eng.on_quote_accepted(
            qid, "no", 0.65, True, True, now=NOW + 0.5, receipt_mono=100.0
        )
        assert dup == "IGNORED"
        assert t.confirmed == [(f"vq-{rfq_id}", rfq_id)]

        # Execution books exposure exactly once
        fee = fee_bound(15.0, 0.63, _cfg())
        pos1 = eng.on_execution(qid, "vx-race-1", "no", 0.63, 15.0, fee, now=NOW + 1.0)
        assert pos1.startswith("pos:")
        assert j.get_quote(qid)["state"] == Q_EXECUTED
        pos2 = eng.on_execution(qid, "vx-race-1", "no", 0.63, 15.0, fee, now=NOW + 1.1)
        assert pos2 == "IGNORED"
        assert len(j.positions()) == 1
        assert len(eng.ledger._conn.execute("SELECT 1 FROM risk_positions").fetchall()) == 1
    finally:
        eng.ledger.close()
        j.close()


def test_acceptance_during_uncertain_send_drains_on_recovery_found(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _ScriptedGuardTransport()
    eng_box: list[S2Engine] = []
    mid_res: list[str] = []

    def _send_accept_then_timeout(tr, rfq_id, yes_bid, no_bid):
        qid = f"q:{rfq_id}"
        mid_res.append(
            eng_box[0].on_quote_accepted(
                qid, "no", 0.65, True, True, now=NOW + 0.05, receipt_mono=100.0
            )
        )
        vid = f"vq-u-{rfq_id}"
        tr.venue_quotes[vid] = {
            "id": vid,
            "rfq_id": rfq_id,
            "status": "open",
            "no_contracts_fp": "15.00",
        }
        raise TimeoutError("lost response")

    t.send_hook = _send_accept_then_timeout
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW, mono_clock=lambda: 100.2, state_dir=str(tmp_path),
    )
    eng_box.append(eng)
    try:
        rfq_id = "rfq-unc-accept"
        qid = f"q:{rfq_id}"
        eng.process_rfq(_rfq(rfq_id), snapshot_ts=NOW, now=NOW)
        assert mid_res == ["PROMOTED_PENDING"]
        assert j.get_quote(qid)["state"] == Q_SEND_UNCERTAIN
        assert rfq_id in eng._pending_acceptances
        assert t.confirmed == []

        eng.recovery_protocol(now=NOW + 1.0)
        assert eng._pending_acceptances == {}
        assert t.confirmed == [(f"vq-u-{rfq_id}", rfq_id)]
        assert j.get_quote(qid)["state"] == Q_CONFIRMED
    finally:
        eng.ledger.close()
        j.close()


def test_quote_accepted_unknown_rfq_is_ignored(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    eng = S2Engine(j, cfg=_cfg(), clock=lambda: NOW, state_dir=str(tmp_path))
    try:
        res = eng.on_quote_accepted(
            "q:unknown-rfq", "no", 0.65, True, True, now=NOW, receipt_mono=100.0
        )
        assert res == "IGNORED"
        assert eng._pending_acceptances == {}
        assert j.quotes_in((Q_INTENT, Q_SENT, Q_CONFIRMED)) == []
    finally:
        eng.ledger.close()
        j.close()
