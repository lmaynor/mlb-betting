"""Tests for the OPS-226 drop-flush wedge fix (2026-12-31).

On 0d290bb the live S2 runner watchdog-exited five times in 31 minutes
(13:27-13:53Z) with the main thread sampled inside
record_drop_outcomes -> record_funnel_outcomes_bulk /
record_funnel_claims_bulk. The d7b03bd bulk form writes each batch as ONE
unbounded transaction and record_drop_outcomes has no chunking and no
progress hook, so a post-restart backlog flush holds the main thread in a
single call while the liveness watchdog can only beat at the end of a
run_s2_loop iteration.

The fix: journal bulk writes commit in bounded chunks (executemany), and
S2Runner.record_drop_outcomes processes records in bounded chunks,
invoking progress_fn between chunks; run_s2_loop wires the watchdog's
progress() as that callback. Funnel accounting semantics are unchanged:
INSERT OR IGNORE, first writer wins, conservation closes exactly.

Every test in this module fails on 0d290bb (the chunk_size / progress_fn
parameters do not exist there) and passes on the fix.
"""

from __future__ import annotations

import time
from types import SimpleNamespace

from journal import (
    FUNNEL_OUTCOME_EVICTED_DELETED,
    FUNNEL_OUTCOME_SHED_STALE,
    Journal,
)
from s2_runner import S2Runner

NOW = 1798560000.0  # 2026-12-29T16:00:00Z


def _slim_runner(journal) -> S2Runner:
    """An S2Runner carrying only what record_drop_outcomes touches."""
    runner = object.__new__(S2Runner)
    runner.journal = journal
    runner._clock = lambda: NOW
    runner.transport = SimpleNamespace()  # no clock_offset_s -> offset None
    runner._log = lambda *a, **kw: None
    return runner


def _drop_records(n: int, *, prefix: str = "wedge") -> list[dict]:
    records = []
    for i in range(n):
        reason = (
            "STALE_AT_INTAKE" if i % 3 == 0
            else "RFQ_DELETED_EVICTED" if i % 3 == 1
            else "DEADLINE_EXPIRED"
        )
        records.append({
            "rfq_id": f"{prefix}-{i}",
            "reason": reason,
            "receipt_ts": NOW + i,
            "shed_ts": NOW + i + 5.0,
            "created_ts": NOW - 60.0,
            "ws_recv_ts": NOW + i,
        })
    return records


# --- 1. Journal bulk writes commit in bounded chunks -------------------------

def test_journal_bulk_chunked_commits(tmp_path):
    j = Journal(str(tmp_path / "journal.sqlite3"))
    try:
        commits: list[str] = []
        j._c.set_trace_callback(lambda sql: commits.append(sql))
        rows = [
            {"rfq_id": f"bulk-{i}", "claim_ts": NOW + i,
             "created_ts": NOW, "ws_recv_ts": NOW}
            for i in range(1000)
        ]
        inserted = j.record_funnel_claims_bulk(rows, chunk_size=100)
        j._c.set_trace_callback(None)
        assert inserted == 1000
        n_commits = sum(1 for s in commits if s.strip().upper() == "COMMIT")
        # One commit per 100-row chunk: 10, not 1 (0d290bb) and not 1000.
        assert n_commits >= 10

        orows = [
            {"rfq_id": f"bulk-{i}", "outcome": "shed_stale",
             "reason": "STALE_AT_INTAKE"}
            for i in range(1000)
        ]
        inserted = j.record_funnel_outcomes_bulk(
            orows, recorded_ts=NOW + 10.0, chunk_size=250)
        assert inserted == 1000
        # First writer wins across chunk boundaries: a full re-write of the
        # same ids inserts nothing and changes no stored row.
        again = j.record_funnel_outcomes_bulk(
            [{**r, "outcome": "decided"} for r in orows],
            recorded_ts=NOW + 20.0, chunk_size=250)
        assert again == 0
        assert j.funnel_outcome_for("bulk-0")["outcome"] == "shed_stale"
        c = j.funnel_conservation()
        assert c["received_unique"] == 1000
        assert c["shed_stale"] == 1000
        assert c["in_flight"] == 0
        assert c["orphan_outcomes"] == 0
        assert c["discrepancy"] == 0
    finally:
        j.close()


# --- 2. Large drop batch: progress beats + exact conservation ----------------

def test_drop_outcomes_large_batch_progress_and_conservation(tmp_path):
    j = Journal(str(tmp_path / "journal.sqlite3"))
    runner = _slim_runner(j)
    try:
        records = _drop_records(3000)
        # One pre-existing outcome: first writer must win for this rfq.
        j.record_funnel_claim("wedge-0", NOW)
        j.record_funnel_outcome(
            "wedge-0", FUNNEL_OUTCOME_EVICTED_DELETED,
            reason="RFQ_DELETED_EVICTED", recorded_ts=NOW)

        beats: list[float] = []
        t0 = time.monotonic()
        emitted = runner.record_drop_outcomes(
            records, chunk_size=250,
            progress_fn=lambda: beats.append(time.monotonic()))
        elapsed = time.monotonic() - t0

        # 3000 records minus the one pre-written outcome.
        assert emitted == 2999
        # A beat after every 250-record chunk: 12 chunks.
        assert len(beats) >= 12
        # The whole large batch finishes far inside the 240 s bound.
        assert elapsed < 30.0

        assert j.funnel_outcome_for("wedge-0")["outcome"] == (
            FUNNEL_OUTCOME_EVICTED_DELETED)
        c = j.funnel_conservation()
        assert c["received_unique"] == 3000
        # wedge-0 (a STALE_AT_INTAKE record) keeps its pre-written evicted
        # outcome, so shed loses one row to evicted vs the raw record mix.
        assert c["shed_stale"] == 1999  # STALE_AT_INTAKE + DEADLINE_EXPIRED
        assert c["evicted_deleted"] == 1001  # 1000 evicted records + wedge-0
        assert c["in_flight"] == 0
        assert c["orphan_outcomes"] == 0
        assert c["discrepancy"] == 0
    finally:
        j.close()


# --- 3. Under slow writes, no gap between progress beats grows unbounded -----

class _SlowJournal(Journal):
    """Simulates the live DB's per-call write cost (~150 ms per commit on
    the 790 MB live journal, scaled down) inside the bulk entry points."""

    def record_funnel_claims_bulk(self, rows, **kw):
        time.sleep(0.05)
        return super().record_funnel_claims_bulk(rows, **kw)

    def record_funnel_outcomes_bulk(self, rows, **kw):
        time.sleep(0.05)
        return super().record_funnel_outcomes_bulk(rows, **kw)


def test_drop_outcomes_beats_stay_bounded_under_slow_writes(tmp_path):
    j = _SlowJournal(str(tmp_path / "journal.sqlite3"))
    runner = _slim_runner(j)
    try:
        records = _drop_records(2000, prefix="slow")
        beats: list[float] = []
        start = time.monotonic()
        emitted = runner.record_drop_outcomes(
            records, chunk_size=100,
            progress_fn=lambda: beats.append(time.monotonic()))
        total = time.monotonic() - start

        assert emitted == 2000
        # 20 chunks -> at least 20 beats, and the simulated write cost makes
        # the flush take ~2 s in total...
        assert len(beats) >= 20
        assert total > 1.5
        # ...yet no interval without a progress beat exceeds a bounded
        # slice of the flush (on 0d290bb there is no beat at all: the whole
        # flush is one uninterruptible call).
        marks = [start] + beats
        gaps = [b - a for a, b in zip(marks, marks[1:])]
        assert max(gaps) < 0.5
        c = j.funnel_conservation()
        assert c["discrepancy"] == 0
        assert c["orphan_outcomes"] == 0
        assert c["in_flight"] == 0
    finally:
        j.close()


# --- 4. Chunk boundaries never split a claim from its outcome -----------------

def test_drop_outcomes_chunk_boundary_conservation(tmp_path):
    j = Journal(str(tmp_path / "journal.sqlite3"))
    runner = _slim_runner(j)
    try:
        # Odd chunk size so stale/evicted/deadline rows land on both sides
        # of every boundary; invalid and id-less records are skipped as
        # before and produce neither claims nor outcomes.
        records = _drop_records(777, prefix="edge")
        records.append({"rfq_id": "edge-skip", "reason": "DUPLICATE_RFQ",
                        "receipt_ts": NOW, "shed_ts": NOW})
        records.append({"rfq_id": "", "reason": "STALE_AT_INTAKE",
                        "receipt_ts": NOW, "shed_ts": NOW})
        emitted = runner.record_drop_outcomes(records, chunk_size=100)
        assert emitted == 777
        c = j.funnel_conservation()
        assert c["received_unique"] == 777
        assert c["shed_stale"] + c["evicted_deleted"] == 777
        assert c["in_flight"] == 0
        assert c["orphan_outcomes"] == 0
        assert c["discrepancy"] == 0
        assert j.funnel_outcome_for("edge-skip") is None
    finally:
        j.close()
