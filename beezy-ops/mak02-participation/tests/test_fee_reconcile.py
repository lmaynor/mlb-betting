"""Unit tests for fee_reconcile.FeeReconciler."""

from __future__ import annotations

import json

import pytest

import candidate as cand
from fee_reconcile import FeeReconciler
from journal import Journal


def _events(journal: Journal, kind: str) -> list[dict]:
    rows = journal._c.execute(
        "SELECT ref, payload_json, ts FROM events WHERE kind = ? ORDER BY id",
        (kind,),
    ).fetchall()
    return [
        {"ref": r["ref"], "payload": json.loads(r["payload_json"]), "ts": r["ts"]}
        for r in rows
    ]


def _quote_row(quote_id: str = "q-1", venue_quote_id: str = "vq-1", rfq_id: str = "rfq-1") -> dict:
    return {
        "quote_id": quote_id,
        "venue_quote_id": venue_quote_id,
        "rfq_id": rfq_id,
        "side": "no",
        "price": 0.75,
        "quantity": 1.0,
    }


def _fields(exec_id: str = "ord-1", side: str = "no", price: float = 0.75, qty: float = 1.0, fee=None):
    return (exec_id, side, price, qty, fee)


def test_begin_writes_pending_event_and_reserves(tmp_path):
    journal = Journal(str(tmp_path / "j.sqlite3"))
    cfg = cand.CandidateConfig()
    rec = FeeReconciler(journal, cfg, deadline_sec=300.0, attempt_interval_sec=5.0)
    assert not rec.paused

    entry = rec.begin(_quote_row(), _fields(), now=100.0)
    assert rec.paused
    expected_fee = cand.fee_max(1.0, 0.75, cfg)
    assert entry["fee_reserve"] == pytest.approx(expected_fee)
    assert entry["loss_reserve"] == pytest.approx(0.75)

    evs = _events(journal, "fee_reconciliation_pending")
    assert len(evs) == 1
    assert evs[0]["ref"] == "q-1"
    payload = evs[0]["payload"]
    assert payload["fee_reserve"] == pytest.approx(expected_fee)
    assert payload["loss_reserve"] == pytest.approx(0.75)
    assert payload["deadline_ts"] == pytest.approx(400.0)

    # Duplicate begin returns the same entry unchanged.
    entry2 = rec.begin(_quote_row(), _fields(), now=120.0)
    assert entry2 is entry
    assert len(_events(journal, "fee_reconciliation_pending")) == 1
    journal.close()


def test_sweep_reconciles_matching_fee_and_respects_interval(tmp_path):
    journal = Journal(str(tmp_path / "j.sqlite3"))
    cfg = cand.CandidateConfig()
    rec = FeeReconciler(journal, cfg, deadline_sec=300.0, attempt_interval_sec=5.0)
    rec.begin(_quote_row(), _fields(), now=100.0)

    calls: list[float] = []

    def _fetch_none(vid):
        calls.append(1.0)
        return None

    # First attempt at t=100
    assert rec.sweep(100.0, _fetch_none) == []
    assert len(calls) == 1
    assert rec.paused

    # Too soon (t=103 < 105): must not fetch again
    assert rec.sweep(103.0, _fetch_none) == []
    assert len(calls) == 1

    # Due again at t=105 with matching fee -> reconciled
    resolved = rec.sweep(105.0, lambda vid: ("no", 0.75, 1.0, 0.0132))
    assert len(resolved) == 1
    entry, outcome, fee = resolved[0]
    assert outcome == "reconciled"
    assert fee == pytest.approx(0.0132)
    assert len(entry["attempts"]) == 2
    assert not rec.paused

    evs = _events(journal, "fee_reconciliation_attempt")
    assert len(evs) == 2
    assert evs[0]["payload"] == {"attempt": 1, "found": False}
    assert evs[1]["payload"] == {"attempt": 2, "found": True}
    journal.close()


def test_sweep_deadline_returns_deadline(tmp_path):
    journal = Journal(str(tmp_path / "j.sqlite3"))
    cfg = cand.CandidateConfig()
    rec = FeeReconciler(journal, cfg, deadline_sec=300.0, attempt_interval_sec=5.0)
    rec.begin(_quote_row(), _fields(), now=100.0)

    resolved = rec.sweep(401.0, lambda vid: None)
    assert len(resolved) == 1
    _entry, outcome, fee = resolved[0]
    assert outcome == "deadline"
    assert fee is None
    assert not rec.paused
    journal.close()


def test_sweep_disagreeing_price_returns_disagree(tmp_path):
    journal = Journal(str(tmp_path / "j.sqlite3"))
    cfg = cand.CandidateConfig()
    rec = FeeReconciler(journal, cfg, deadline_sec=300.0, attempt_interval_sec=5.0)
    rec.begin(_quote_row(), _fields(), now=100.0)

    resolved = rec.sweep(105.0, lambda vid: ("no", 0.74, 1.0, 0.0132))
    assert len(resolved) == 1
    _entry, outcome, fee = resolved[0]
    assert outcome == "disagree"
    assert fee is None
    assert not rec.paused
    journal.close()


def test_sweep_row_without_fee_stays_pending(tmp_path):
    journal = Journal(str(tmp_path / "j.sqlite3"))
    cfg = cand.CandidateConfig()
    rec = FeeReconciler(journal, cfg, deadline_sec=300.0, attempt_interval_sec=5.0)
    rec.begin(_quote_row(), _fields(), now=100.0)

    resolved = rec.sweep(105.0, lambda vid: ("no", 0.75, 1.0, None))
    assert resolved == []
    assert rec.paused
    evs = _events(journal, "fee_reconciliation_attempt")
    assert len(evs) == 1
    assert evs[0]["payload"] == {"attempt": 1, "found": True}
    journal.close()


def test_extract_fee_reads_known_keys():
    assert FeeReconciler.extract_fee({"fee_actual": 0.01}) == pytest.approx(0.01)
    assert FeeReconciler.extract_fee({"fee_dollars": "0.02"}) == pytest.approx(0.02)
    assert FeeReconciler.extract_fee({"fee_cost": "0.03"}) == pytest.approx(0.03)
    assert FeeReconciler.extract_fee({"fee": 0.04}) == pytest.approx(0.04)
    assert FeeReconciler.extract_fee({"no_fee": 0.05}) is None
