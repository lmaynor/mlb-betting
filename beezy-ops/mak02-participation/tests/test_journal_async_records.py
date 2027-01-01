"""Tests for AsyncEventJournal async funnel records support."""

from __future__ import annotations

import sqlite3

from journal import (
    FUNNEL_OUTCOME_DECIDED,
    FUNNEL_OUTCOME_FAST_ABSTAINED,
    Journal,
)
from journal_async import AsyncEventJournal


def _apply_sequence(j: Journal, *, count: int = 50) -> None:
    for i in range(count):
        rfq_id = f"rfq-{i}"
        ts = 1000.0 + i
        j.event("ev_before", rfq_id, {"i": i}, ts=ts)
        j.record_funnel_claim(
            rfq_id,
            ts,
            created_ts=ts - 1.0,
            ws_recv_ts=ts - 0.5,
            clock_offset_s=0.01,
        )
        if i % 3 == 0:
            j.record_funnel_outcome(
                rfq_id,
                FUNNEL_OUTCOME_DECIDED,
                reason="S2_QUOTE",
                action="QUOTE",
                created_ts=ts - 1.0,
                ws_recv_ts=ts - 0.5,
                eval_start_ts=ts,
                decided_ts=ts + 0.1,
                recorded_ts=ts + 0.1,
            )
        elif i % 3 == 1:
            j.record_funnel_outcome(
                rfq_id,
                FUNNEL_OUTCOME_FAST_ABSTAINED,
                reason="S2_ABSTAIN_TIMING",
                action="ABSTAIN",
                recorded_ts=ts + 0.05,
            )
        # i % 3 == 2 intentionally left unresolved (in-flight)
    # Also add an orphan outcome with no claim.
    j.record_funnel_outcome(
        "rfq-orphan",
        FUNNEL_OUTCOME_FAST_ABSTAINED,
        reason="orphan",
        recorded_ts=2000.0,
    )


def test_read_your_writes_and_conservation_parity_with_sync_journal(tmp_path):
    sync_path = str(tmp_path / "sync.sqlite3")
    async_path = str(tmp_path / "async.sqlite3")

    js = Journal(sync_path)
    ja = AsyncEventJournal(async_path, async_events=True, async_records=True)
    try:
        _apply_sequence(js, count=30)
        _apply_sequence(ja, count=30)

        # WITHOUT any explicit flush, reads must see all queued writes.
        claim_0 = ja.funnel_claim_for("rfq-0")
        assert claim_0 is not None
        assert claim_0 == js.funnel_claim_for("rfq-0")

        out_0 = ja.funnel_outcome_for("rfq-0")
        assert out_0 is not None
        assert out_0 == js.funnel_outcome_for("rfq-0")

        assert ja.funnel_outcome_for("rfq-2") is None
        assert ja.funnel_conservation() == js.funnel_conservation()
        assert ja.unresolved_funnel_claims() == js.unresolved_funnel_claims()
        assert ja.orphan_funnel_outcomes() == js.orphan_funnel_outcomes()
        assert ja.async_fallback_count == 0
        assert ja.records_enqueued == ja.records_written
    finally:
        js.close()
        ja.close()


def test_burst_1000_funnel_ops_enqueue_latency(tmp_path):
    db_path = str(tmp_path / "burst.sqlite3")
    ja = AsyncEventJournal(db_path, async_events=True, async_records=True)
    try:
        for i in range(500):
            rfq_id = f"b-{i}"
            ja.record_funnel_claim(rfq_id, 3000.0 + i)
            ja.record_funnel_outcome(
                rfq_id,
                FUNNEL_OUTCOME_DECIDED,
                reason="ok",
                action="QUOTE",
                recorded_ts=3000.0 + i,
            )
        p95 = ja.enqueue_p95_ms()
        assert p95 is not None
        assert p95 < 10.0, f"enqueue p95 {p95:.3f} ms >= 10 ms"
        assert ja.flush_records(timeout_s=5.0) is True
        assert ja.records_enqueued == 1000
        assert ja.records_written == 1000
        cons = ja.funnel_conservation()
        assert cons["received_unique"] == 500
        assert cons["decided"] == 500
        assert cons["in_flight"] == 0
        assert cons["discrepancy"] == 0
        assert ja.async_fallback_count == 0
    finally:
        ja.close()


def test_async_records_false_writes_claims_synchronously(tmp_path):
    db_path = str(tmp_path / "sync_rec.sqlite3")
    ja = AsyncEventJournal(db_path, async_events=True, async_records=False)
    try:
        inserted = ja.record_funnel_claim("rfq-sync-1", 5000.0)
        assert inserted is True
        # Visible immediately from a second SQLite connection without flushing.
        con = sqlite3.connect(db_path)
        try:
            row = con.execute(
                "SELECT rfq_id, claim_ts FROM funnel_claims WHERE rfq_id=?",
                ("rfq-sync-1",),
            ).fetchone()
        finally:
            con.close()
        assert row == ("rfq-sync-1", 5000.0)
        assert ja.records_enqueued == 0
    finally:
        ja.close()
