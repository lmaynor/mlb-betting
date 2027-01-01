"""Tests for OPS-226 Step 2b intake/eval queue changes."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from types import SimpleNamespace

import pytest

_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)

import admission as adm
from journal_async import AsyncEventJournal
from runner import IntakeDrain

NOW = 1_798_664_400.0


def test_intake_drain_newest_first_order_and_stop_drains():
    seen: list[str] = []
    drain = IntakeDrain(process_fn=lambda item: seen.append(item[1]["id"]), newest_first=True)
    # Submit out of order before starting so all items sit in the heap simultaneously.
    items = [
        ("rfq_created", {"id": "t20"}, 20.0),
        ("rfq_created", {"id": "t05"}, 5.0),
        ("rfq_created", {"id": "t50"}, 50.0),
        ("rfq_created", {"id": "t10"}, 10.0),
        ("rfq_created", {"id": "t35"}, 35.0),
    ]
    for item in items:
        assert drain.submit(item) is True
    assert drain.qsize() == 5

    drain.start()
    drain.stop(timeout=5.0)

    assert drain.qsize() == 0
    assert seen == ["t50", "t35", "t20", "t10", "t05"]
    assert len(seen) == len(set(seen)) == 5
    assert drain.errors == 0
    assert drain.dropped == 0


def test_intake_drain_default_fifo_preserved():
    seen: list[str] = []
    drain = IntakeDrain(process_fn=lambda item: seen.append(item[1]["id"]))
    items = [
        ("rfq_created", {"id": "t20"}, 20.0),
        ("rfq_created", {"id": "t05"}, 5.0),
        ("rfq_created", {"id": "t50"}, 50.0),
        ("rfq_created", {"id": "t10"}, 10.0),
    ]
    for item in items:
        assert drain.submit(item) is True
    assert drain.qsize() == 4

    drain.start()
    drain.stop(timeout=5.0)

    assert drain.qsize() == 0
    assert seen == ["t20", "t05", "t50", "t10"]


def test_intake_drain_newest_first_malformed_items_fallback_oldest():
    seen: list[object] = []
    drain = IntakeDrain(process_fn=seen.append, newest_first=True)
    malformed = [
        "not-a-tuple",
        ("only-two", {}),
        ("rfq_created", {"id": "bad-str-ts"}, "not-a-number"),
        ("rfq_created", {"id": "bad-bool-ts"}, True),
        ("rfq_created", {"id": "bad-nan-ts"}, float("nan")),
        None,
    ]
    valid_old = ("rfq_created", {"id": "valid-10"}, 10.0)
    valid_new = ("rfq_created", {"id": "valid-20"}, 20.0)

    for item in malformed:
        assert drain.submit(item) is True
    assert drain.submit(valid_old) is True
    assert drain.submit(valid_new) is True
    assert drain.qsize() == len(malformed) + 2

    drain.start()
    drain.stop(timeout=5.0)

    assert drain.qsize() == 0
    assert drain.errors == 0
    assert seen[0] == valid_new
    assert seen[1] == valid_old
    assert seen[2:] == malformed


def test_intake_drain_bounded_drop_and_qsize():
    for newest_first in (False, True):
        drain = IntakeDrain(maxsize=2, newest_first=newest_first)
        assert drain.submit(("rfq_created", {"id": "1"}, 1.0)) is True
        assert drain.submit(("rfq_created", {"id": "2"}, 2.0)) is True
        assert drain.qsize() == 2
        assert drain.submit(("rfq_created", {"id": "3"}, 3.0)) is False
        assert drain.qsize() == 2
        assert drain.dropped == 1


def test_deadline_queue_earliest_created_first_and_pop_shed():
    clock = [NOW + 10.0]
    dq = adm.DeadlineEventQueue(maxsize=10, clock=lambda: clock[0], freshness_bound_s=15.0)

    # Distinct venue created_ts ordered opposite to both receipt_ts and sort_key.
    items = [
        ("rfq_created", {"id": "late", "created_ts": NOW + 8.0}, NOW + 2.0, NOW + 10.0),
        ("rfq_created", {"id": "early", "created_ts": NOW + 1.0}, NOW + 9.0, NOW + 90.0),
        ("rfq_created", {"id": "mid", "created_ts": NOW + 4.0}, NOW + 6.0, NOW + 50.0),
    ]
    for typ, msg, receipt_ts, sort_key in items:
        assert dq.put_rfq_status(
            (typ, msg, receipt_ts),
            klass=0, sort_key=sort_key, deadline=None, sampled=False,
        ) == "enqueued"

    assert [dq.get(timeout=0)[1]["id"] for _ in range(3)] == ["early", "mid", "late"]

    # Also verify enqueue_admitted uses earliest-created-first and pop-time shedding holds.
    assert dq.enqueue_admitted(
        ("rfq_created", {"id": "will-expire", "created_ts": NOW + 1.0}, NOW + 9.0),
        klass=0, sort_key=NOW + 100.0, deadline=None, sampled=False,
    ) == "enqueued"
    assert dq.enqueue_admitted(
        ("rfq_created", {"id": "stays-fresh", "created_ts": NOW + 9.0}, NOW + 9.0),
        klass=0, sort_key=NOW + 1.0, deadline=None, sampled=False,
    ) == "enqueued"

    clock[0] = NOW + 20.0  # will-expire venue age = 19s (>15s); stays-fresh = 11s (<=15s)
    _typ, msg, _ts, _meta = dq.get(timeout=0)
    assert msg["id"] == "stays-fresh"
    assert dq.stale_shed == 1
    records = dq.drain_stale_records()
    assert len(records) == 1
    assert records[0]["rfq_id"] == "will-expire"
    assert records[0]["drop_stage"] == "queue"
    assert records[0]["basis"] == "venue_created_ts"
    assert records[0]["venue_age_s"] == pytest.approx(19.0)


def test_async_event_journal_s2_wiring_events_and_decision(tmp_path):
    db_path = str(tmp_path / "journal.sqlite3")
    j = AsyncEventJournal(db_path, async_events=True)
    try:
        for i in range(10):
            j.event("s2_step2b_evt", f"ref-{i}", {"idx": i}, ts=NOW + i)

        decision = SimpleNamespace(
            rfq_id="rfq-dec-1",
            action="abstain",
            reason="NO_QUOTE",
            arm="ops226_s2",
            band=None,
            fair_no=0.5,
            quote_price=None,
            tick_delta=None,
            component_id="comp-1",
            event_date="2026-12-31",
            resolved_quantity=10.0,
            component_games=("G1",),
        )
        decision_id = j.record_decision(decision, [], ts=NOW + 20.0)
        assert decision_id == "dec:rfq-dec-1"
        assert j.flush_events(timeout_s=5.0) is True
        assert j.async_fallback_count == 0
    finally:
        j.close()

    con = sqlite3.connect(db_path)
    try:
        evt_rows = con.execute(
            "SELECT kind, ref, payload_json, ts FROM events ORDER BY id ASC"
        ).fetchall()
        # 10 explicit events followed by the "decision" event emitted by record_decision().
        assert len(evt_rows) == 11
        explicit = evt_rows[:10]
        assert [r[0] for r in explicit] == ["s2_step2b_evt"] * 10
        assert [r[1] for r in explicit] == [f"ref-{i}" for i in range(10)]
        assert [json.loads(r[2])["idx"] for r in explicit] == list(range(10))
        assert [r[3] for r in explicit] == [NOW + i for i in range(10)]
        assert evt_rows[10][0] == "decision"
        assert evt_rows[10][1] == "rfq-dec-1"

        dec_rows = con.execute(
            "SELECT decision_id, rfq_id, action, reason, arm FROM decisions"
        ).fetchall()
        assert dec_rows == [("dec:rfq-dec-1", "rfq-dec-1", "abstain", "NO_QUOTE", "ops226_s2")]
    finally:
        con.close()
