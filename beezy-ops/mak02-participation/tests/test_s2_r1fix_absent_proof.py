"""Tests for R1 Fix A: absent-proof discipline on S2 Q_INTENT and orphan reservations."""

from __future__ import annotations

import json

from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_INTENT, Q_SENT, Q_UNSENT
from s2_config import S2Config
from s2_engine import (
    SEND_UNCERTAIN_ABSENT_ROUNDS,
    SEND_UNCERTAIN_GRACE_S,
    S2Engine,
)
from s2_risk import S2RiskLedger

NOW = 1798300000.0


class _AbsentProofTransport:
    def __init__(self):
        self.venue_quotes: dict[str, dict] = {}
        self.fail_get_quotes_statuses: set[str] = set()
        self.last_429 = None

    def get_quote(self, venue_quote_id: str):
        return self.venue_quotes.get(venue_quote_id)

    def get_quotes(self, status: str = "open"):
        if status in self.fail_get_quotes_statuses:
            raise RuntimeError(f"partial list failure on status={status}")
        return [dict(r) for r in self.venue_quotes.values() if r.get("status") == status]

    def delete_quote(self, venue_quote_id: str):
        if venue_quote_id in self.venue_quotes:
            self.venue_quotes[venue_quote_id]["status"] = "cancelled"


def _events_of_kind(j: Journal, kind: str) -> list[dict]:
    with j._lock:
        rows = j._c.execute(
            "SELECT ts, ref, payload_json FROM events WHERE kind=? ORDER BY id ASC",
            (kind,),
        ).fetchall()
    return [
        {"ts": float(r["ts"]), "ref": r["ref"], "payload": json.loads(r["payload_json"])}
        for r in rows
    ]


def _seed_intent(j: Journal, eng: S2Engine, qid: str, rfq_id: str, ts: float = NOW) -> None:
    j.persist_intent(
        quote_id=qid,
        decision_id=f"dec:{rfq_id}",
        rfq_id=rfq_id,
        price=0.65,
        quantity=2.0,
        reserved_fee=0.03,
        reserved_exposure=1.33,
        band="primary",
        component_id="c1",
        event_date="2026-12-26",
        fair_at_submission=0.65,
        ts=ts,
    )
    eng.ledger.check_and_reserve(
        quote_id=qid,
        rfq_id=rfq_id,
        shape="resolved",
        T_or_C=2,
        price=0.65,
        games=("g1", "g2"),
        event_date="2026-12-26",
        now=ts,
    )


def _new_engine(tmp_path, t: _AbsentProofTransport, *, now: float = NOW):
    j_path = tmp_path / "j.sqlite3"
    r_path = tmp_path / "r.sqlite3"
    j = Journal(str(j_path))
    eng = S2Engine(
        j,
        cfg=S2Config(require_probe_confirmation=False),
        risk_ledger=S2RiskLedger(str(r_path)),
        transport=t,
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: now,
        state_dir=str(tmp_path),
    )
    return j, eng


def test_r1fix_intent_single_absent_lookup_does_not_resolve(tmp_path):
    t = _AbsentProofTransport()
    j, eng = _new_engine(tmp_path, t)
    qid = "q:r1-intent-1"
    _seed_intent(j, eng, qid, "r1-intent-1", ts=NOW)

    res = eng.recovery_protocol(NOW + 1.0)
    assert j.get_quote(qid)["state"] == Q_INTENT
    assert eng.ledger.get_quote_row(qid)["state"] == "reserved"
    assert res["all_terminal"] is False
    assert j.meta_get(f"s2_intent_absent_rounds:{qid}") == "1"
    assert j.meta_get(f"s2_intent_first_absent_ts:{qid}") == str(NOW + 1.0)

    pending = _events_of_kind(j, "s2_intent_absent_pending")
    assert len(pending) == 1
    assert pending[0]["payload"]["quote_id"] == qid
    assert pending[0]["payload"]["rounds"] == 1
    assert pending[0]["payload"]["elapsed"] == 0.0

    eng.ledger.close()
    j.close()


def test_r1fix_intent_absent_proof_resolves_after_rounds_and_grace(tmp_path):
    t = _AbsentProofTransport()
    j, eng = _new_engine(tmp_path, t)
    qid = "q:r1-intent-2"
    _seed_intent(j, eng, qid, "r1-intent-2", ts=NOW)

    t0 = NOW + 10.0
    eng.recovery_protocol(t0)
    assert j.get_quote(qid)["state"] == Q_INTENT

    # Second sweep before SEND_UNCERTAIN_GRACE_S elapses still does not resolve
    t1 = t0 + SEND_UNCERTAIN_GRACE_S - 5.0
    eng.recovery_protocol(t1)
    assert j.get_quote(qid)["state"] == Q_INTENT
    assert eng.ledger.get_quote_row(qid)["state"] == "reserved"
    assert j.meta_get(f"s2_intent_absent_rounds:{qid}") == "2"

    pending = _events_of_kind(j, "s2_intent_absent_pending")
    assert len(pending) == 2
    assert pending[1]["payload"]["rounds"] == 2
    assert pending[1]["payload"]["elapsed"] == SEND_UNCERTAIN_GRACE_S - 5.0

    # Sweep after rounds >= 2 and elapsed >= grace resolves to Q_UNSENT and releases
    t2 = t0 + SEND_UNCERTAIN_GRACE_S + 1.0
    res = eng.recovery_protocol(t2)
    q_row = j.get_quote(qid)
    assert q_row["state"] == Q_UNSENT
    assert "rounds=3" in (q_row["note"] or "")
    assert f"elapsed={SEND_UNCERTAIN_GRACE_S + 1.0:.1f}s" in (q_row["note"] or "")
    assert eng.ledger.get_quote_row(qid)["state"] == "released"
    assert j.meta_get(f"s2_intent_absent_rounds:{qid}") is None
    assert j.meta_get(f"s2_intent_first_absent_ts:{qid}") is None
    assert res["all_terminal"] is True

    eng.ledger.close()
    j.close()


def test_r1fix_intent_found_after_absent_round_clears_counters(tmp_path):
    t = _AbsentProofTransport()
    j, eng = _new_engine(tmp_path, t)
    qid = "q:r1-intent-found"
    _seed_intent(j, eng, qid, "r1-intent-found", ts=NOW)

    # First sweep: absent -> counters stamped
    eng.recovery_protocol(NOW + 1.0)
    assert j.get_quote(qid)["state"] == Q_INTENT
    assert j.meta_get(f"s2_intent_absent_rounds:{qid}") == "1"
    assert j.meta_get(f"s2_intent_first_absent_ts:{qid}") is not None

    # Venue quote actually exists open -> existing open path marks sent and clears counters
    t.venue_quotes["vq-found"] = {
        "id": "vq-found",
        "rfq_id": "r1-intent-found",
        "status": "open",
        "no_contracts_fp": "2.00",
    }
    eng.recovery_protocol(NOW + 2.0)
    q_row = j.get_quote(qid)
    assert q_row["state"] == Q_SENT
    assert q_row["venue_quote_id"] == "vq-found"
    assert eng.ledger.get_quote_row(qid)["state"] == "reserved"
    assert j.meta_get(f"s2_intent_absent_rounds:{qid}") is None
    assert j.meta_get(f"s2_intent_first_absent_ts:{qid}") is None

    eng.ledger.close()
    j.close()


def test_r1fix_orphan_reservation_single_absent_kept_then_released(tmp_path):
    t = _AbsentProofTransport()
    j, eng = _new_engine(tmp_path, t)
    qid = "q:r1-orphan"
    eng.ledger.check_and_reserve(
        quote_id=qid,
        rfq_id="r1-orphan",
        shape="resolved",
        T_or_C=2,
        price=0.65,
        games=("g1", "g2"),
        event_date="2026-12-26",
        now=NOW,
    )

    # Round 1: absent -> kept, flagged, durable counters stamped
    t0 = NOW + 1.0
    res1 = eng.recovery_protocol(t0)
    assert eng.ledger.get_quote_row(qid)["state"] == "reserved"
    assert res1["orphan_reservations_flagged"] == 1
    assert res1["orphan_reservations_released"] == 0
    assert res1["all_terminal"] is False
    assert j.meta_get(f"s2_orphan_absent_rounds:{qid}") == "1"
    assert j.meta_get(f"s2_orphan_first_absent_ts:{qid}") == str(t0)

    kept = _events_of_kind(j, "s2_orphan_reservation_kept")
    assert len(kept) == 1
    assert kept[0]["payload"]["quote_id"] == qid
    assert kept[0]["payload"]["rounds"] == 1
    assert kept[0]["payload"]["elapsed"] == 0.0

    # Round 2 before grace: still kept & flagged
    t1 = t0 + SEND_UNCERTAIN_GRACE_S - 10.0
    res2 = eng.recovery_protocol(t1)
    assert eng.ledger.get_quote_row(qid)["state"] == "reserved"
    assert res2["orphan_reservations_flagged"] == 1
    assert res2["orphan_reservations_released"] == 0
    kept = _events_of_kind(j, "s2_orphan_reservation_kept")
    assert len(kept) == 2
    assert kept[1]["payload"]["rounds"] == 2
    assert kept[1]["payload"]["elapsed"] == SEND_UNCERTAIN_GRACE_S - 10.0

    # Round 3 after grace: released & counters cleared
    t2 = t0 + SEND_UNCERTAIN_GRACE_S + 2.0
    res3 = eng.recovery_protocol(t2)
    assert eng.ledger.get_quote_row(qid)["state"] == "released"
    assert res3["orphan_reservations_flagged"] == 0
    assert res3["orphan_reservations_released"] == 1
    assert res3["all_terminal"] is True
    assert j.meta_get(f"s2_orphan_absent_rounds:{qid}") is None
    assert j.meta_get(f"s2_orphan_first_absent_ts:{qid}") is None

    released = _events_of_kind(j, "s2_orphan_reservation_released")
    assert len(released) == 1
    assert released[0]["payload"]["quote_id"] == qid
    assert released[0]["payload"]["rounds"] == 3
    assert released[0]["payload"]["elapsed"] == SEND_UNCERTAIN_GRACE_S + 2.0

    eng.ledger.close()
    j.close()


def test_r1fix_orphan_found_after_absent_round_clears_counters(tmp_path):
    t = _AbsentProofTransport()
    j, eng = _new_engine(tmp_path, t)
    qid = "q:r1-orphan-found"
    eng.ledger.check_and_reserve(
        quote_id=qid,
        rfq_id="r1-orphan-found",
        shape="resolved",
        T_or_C=2,
        price=0.65,
        games=("g1", "g2"),
        event_date="2026-12-26",
        now=NOW,
    )

    eng.recovery_protocol(NOW + 1.0)
    assert j.meta_get(f"s2_orphan_absent_rounds:{qid}") == "1"

    t.venue_quotes["vq-orph"] = {"id": "vq-orph", "rfq_id": "r1-orphan-found", "status": "open"}
    res = eng.recovery_protocol(NOW + 200.0)
    assert eng.ledger.get_quote_row(qid)["state"] == "reserved"
    assert res["orphan_reservations_flagged"] == 1
    assert res["orphan_reservations_released"] == 0
    assert j.meta_get(f"s2_orphan_absent_rounds:{qid}") is None
    assert j.meta_get(f"s2_orphan_first_absent_ts:{qid}") is None

    eng.ledger.close()
    j.close()


def test_r1fix_failed_lookup_counts_no_round(tmp_path):
    t = _AbsentProofTransport()
    j, eng = _new_engine(tmp_path, t)
    qid_intent = "q:r1-fail-intent"
    qid_orphan = "q:r1-fail-orphan"
    _seed_intent(j, eng, qid_intent, "r1-fail-intent", ts=NOW)
    eng.ledger.check_and_reserve(
        quote_id=qid_orphan,
        rfq_id="r1-fail-orphan",
        shape="resolved",
        T_or_C=2,
        price=0.65,
        games=("g3", "g4"),
        event_date="2026-12-26",
        now=NOW,
    )

    # Round 1: clean absent lookup
    t0 = NOW + 1.0
    eng.recovery_protocol(t0)
    assert j.meta_get(f"s2_intent_absent_rounds:{qid_intent}") == "1"
    assert j.meta_get(f"s2_orphan_absent_rounds:{qid_orphan}") == "1"

    # Failing lookup after grace must NOT increment rounds or release either reservation
    t.fail_get_quotes_statuses.add("executed")
    t1 = t0 + SEND_UNCERTAIN_GRACE_S + 10.0
    res_fail = eng.recovery_protocol(t1)
    assert j.get_quote(qid_intent)["state"] == Q_INTENT
    assert eng.ledger.get_quote_row(qid_intent)["state"] == "reserved"
    assert eng.ledger.get_quote_row(qid_orphan)["state"] == "reserved"
    assert res_fail["orphan_reservations_flagged"] == 1
    assert res_fail["orphan_reservations_released"] == 0
    assert j.meta_get(f"s2_intent_absent_rounds:{qid_intent}") == "1"
    assert j.meta_get(f"s2_intent_first_absent_ts:{qid_intent}") == str(t0)
    assert j.meta_get(f"s2_orphan_absent_rounds:{qid_orphan}") == "1"
    assert j.meta_get(f"s2_orphan_first_absent_ts:{qid_orphan}") == str(t0)

    # Next clean absent lookup reaches SEND_UNCERTAIN_ABSENT_ROUNDS (2) and resolves both
    t.fail_get_quotes_statuses.clear()
    t2 = t1 + 1.0
    res_ok = eng.recovery_protocol(t2)
    assert SEND_UNCERTAIN_ABSENT_ROUNDS == 2
    assert j.get_quote(qid_intent)["state"] == Q_UNSENT
    assert eng.ledger.get_quote_row(qid_intent)["state"] == "released"
    assert eng.ledger.get_quote_row(qid_orphan)["state"] == "released"
    assert res_ok["orphan_reservations_released"] == 1
    assert res_ok["all_terminal"] is True

    eng.ledger.close()
    j.close()
