"""Tests for the OPS-226 cold-start fix (2026-12-31).

The wedge-fix build (4a6e0e8) fixed the main-loop flush wedge but its first
two live starts stalled in the STARTUP phase and were stall-restarted by the
service guard at its 600 s status bound, with no verified decision. Local
reproduction against a consistent copy of the live state (journal 932 MB,
648k decisions, 198k funnel claims / 198k outcomes) named the consumers:

- S2Runner.status_payload -> Journal.count_decisions(): a full COUNT(*)
  scan of the decisions table on EVERY status write (15.0 s, then 37.0 s
  per call in the repro harness, growing under cache pressure).
- S2Runner.reconcile_stranded_funnel_claims -> Journal
  .unresolved_funnel_claims() + .orphan_funnel_outcomes(): two full
  anti-join scans over the whole funnel history (8.9 s + 7.0 s) to resolve
  477 stranded claims and 0 orphans.

Both costs are proportional to TOTAL history, not to work pending at
startup. The fix bounds them: the decisions total is a running counter in
journal meta (incremented inside record_decision's own transaction,
seeded once), and startup reconciliation scans only the window since the
last completed reconciliation's watermark (minus a 1 h overlap), advancing
the watermark only on completion.

The timing test (test_startup_work_bounded_on_large_history) uses only
pre-fix APIs, runs on both builds, FAILS on 4a6e0e8 (the second startup
pays the full scans again) and passes on the fix. The API tests fail on
4a6e0e8 because funnel_reconciled_through / since_ts do not exist there.
"""

from __future__ import annotations

import os
import time
from types import SimpleNamespace

import candidate as cand
from journal import Journal
from s2_runner import FUNNEL_RECONCILE_OVERLAP_S, S2Runner

NOW = 1798560000.0  # 2026-12-29T16:00:00Z


def _slim_runner(journal) -> S2Runner:
    runner = object.__new__(S2Runner)
    runner.journal = journal
    runner._clock = lambda: NOW
    runner.transport = SimpleNamespace()  # no clock_offset_s -> offset None
    runner._log = lambda *a, **kw: None
    return runner


def _decision(rfq_id: str) -> cand.Decision:
    return cand.Decision(
        cand.QUOTE, cand.QUOTE, rfq_id,
        band="primary", arm="live", fair_no=0.75, quote_price=0.75,
        tick_delta=0.0, component_games=("g1", "g2"), component_id="c1",
        event_date="2026-12-29", resolved_quantity=10.0,
    )


def _traced_statements(journal) -> list[str]:
    stmts: list[str] = []
    journal._c.set_trace_callback(stmts.append)
    return stmts


# --- 1. decisions_total is a running counter, not a per-call full scan ------


def test_count_decisions_no_full_scan_after_seed(tmp_path):
    j = Journal(str(tmp_path / "journal.sqlite3"))
    try:
        for i in range(25):
            j.record_decision(_decision(f"r-{i}"), [], NOW + i)
        assert j.count_decisions() == 25
        stmts = _traced_statements(j)
        assert j.count_decisions() == 25
        assert not any("COUNT(*)" in s and "decisions" in s for s in stmts), stmts
    finally:
        j.close()

    # Reopen: the counter persists in meta, still no scan.
    j2 = Journal(str(tmp_path / "journal.sqlite3"))
    try:
        stmts = _traced_statements(j2)
        assert j2.count_decisions() == 25
        assert not any("COUNT(*)" in s and "decisions" in s for s in stmts), stmts
    finally:
        j2.close()


def test_count_decisions_seeds_once_from_pre_counter_history(tmp_path):
    path = str(tmp_path / "journal.sqlite3")
    j = Journal(path)
    try:
        # Simulate a journal written before the counter existed: raw rows,
        # no meta key.
        rows = [
            (f"dec:old-{i}", f"old-{i}", NOW + i, "quote", "seed", "live",
             "primary", None, None, None, None, None, None, "[]", "[]", "[]")
            for i in range(40)
        ]
        j._c.executemany(
            "INSERT INTO decisions (decision_id, rfq_id, ts, action, reason, arm, band,"
            " fair_no, quote_price, tick_delta, component_id, event_date,"
            " resolved_quantity, games_json, players_json, legs_json)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            rows,
        )
        j._c.commit()
        assert j.count_decisions() == 40  # first read seeds the counter
        stmts = _traced_statements(j)
        assert j.count_decisions() == 40  # second read is O(1)
        assert not any("COUNT(*)" in s and "decisions" in s for s in stmts), stmts
        j.record_decision(_decision("r-new"), [], NOW + 100.0)
        assert j.count_decisions() == 41  # bumped inside the insert transaction
    finally:
        j.close()


# --- 2. Startup reconciliation is windowed by the watermark -----------------


def _seed_funnel_history(j: Journal, n: int, *, base_ts: float) -> None:
    claims = [
        {"rfq_id": f"hist-{i}", "claim_ts": base_ts + i,
         "created_ts": base_ts + i, "ws_recv_ts": base_ts + i, "clock_offset_s": None}
        for i in range(n)
    ]
    outcomes = [
        {"rfq_id": f"hist-{i}", "outcome": "shed_stale", "reason": "STALE_AT_INTAKE",
         "action": None, "created_ts": base_ts + i, "ws_recv_ts": base_ts + i,
         "eval_start_ts": None, "decided_ts": base_ts + i + 1.0,
         "clock_offset_s": None, "consensus_coverage": None,
         "quote_price": None, "fair_no": None}
        for i in range(n)
    ]
    j.record_funnel_claims_bulk(claims)
    j.record_funnel_outcomes_bulk(outcomes, recorded_ts=base_ts + n + 10.0)


def test_reconcile_windows_to_watermark(tmp_path):
    j = Journal(str(tmp_path / "journal.sqlite3"))
    try:
        runner = _slim_runner(j)
        old_ts = NOW - 200_000.0
        _seed_funnel_history(j, 300, base_ts=old_ts)
        # One stranded claim in the old history: the first (watermark-less)
        # reconcile resolves it and sets the watermark.
        j.record_funnel_claims_bulk([
            {"rfq_id": "stranded-old", "claim_ts": old_ts + 500.0,
             "created_ts": old_ts + 500.0, "ws_recv_ts": old_ts + 500.0,
             "clock_offset_s": None},
        ])
        first = runner.reconcile_stranded_funnel_claims(NOW - 100_000.0)
        assert first["reconciled"] == 1
        watermark = j.funnel_reconciled_through()
        assert watermark == NOW - 100_000.0

        # A claim stranded after the watermark is picked up by the next
        # start, and the scan is bounded to (watermark - overlap, cutoff).
        j.record_funnel_claims_bulk([
            {"rfq_id": "stranded-new", "claim_ts": NOW - 50_000.0,
             "created_ts": NOW - 50_000.0, "ws_recv_ts": NOW - 50_000.0,
             "clock_offset_s": None},
        ])
        seen: dict = {}
        orig = j.unresolved_funnel_claims

        def spy(before_ts=None, since_ts=None):
            seen["before_ts"] = before_ts
            seen["since_ts"] = since_ts
            return orig(before_ts=before_ts, since_ts=since_ts)

        j.unresolved_funnel_claims = spy  # type: ignore[method-assign]
        second = runner.reconcile_stranded_funnel_claims(NOW)
        assert second["reconciled"] == 1
        assert seen["since_ts"] == watermark - FUNNEL_RECONCILE_OVERLAP_S
        assert j.funnel_reconciled_through() == NOW
    finally:
        j.close()


def test_reconcile_failure_leaves_watermark_untouched(tmp_path):
    j = Journal(str(tmp_path / "journal.sqlite3"))
    try:
        runner = _slim_runner(j)
        j.set_funnel_reconciled_through(NOW - 10_000.0)

        def boom(**kwargs):
            raise RuntimeError("scan failed")

        j.unresolved_funnel_claims = boom  # type: ignore[method-assign]
        out = runner.reconcile_stranded_funnel_claims(NOW)
        assert out["reconciled"] == 0
        assert j.funnel_reconciled_through() == NOW - 10_000.0
    finally:
        j.close()


# --- 3. The stall repro: second startup on a large history is bounded -------


def test_startup_work_bounded_on_large_history():
    """Uses only pre-fix APIs, so it runs on 4a6e0e8 too: there the second
    startup pays both full scans again and blows the bound (the stall);
    on the fix the windowed reconcile + O(1) count stay far under it.
    The DB lives on workspace disk, not tmp_path: /tmp is a 512 MB tmpfs
    on this VM and the seeded journal is ~1 GB by design."""
    scratch = os.path.expanduser("~/workspace/beezy/ops226-coldstart/test-tmp")
    os.makedirs(scratch, exist_ok=True)
    path = os.path.join(scratch, "journal.sqlite3")
    for suffix in ("", "-wal", "-shm"):
        if os.path.exists(path + suffix):
            os.remove(path + suffix)
    j = Journal(path)
    try:
        n_claims = 200_000
        n_decisions = 60_000
        base_ts = NOW - 900_000.0
        # COUNT(*) cost is per page read, so the decisions table is made
        # big in BYTES (fat legs_json), matching the live journal where
        # 648k wide rows fill ~900 MB: 60k rows x ~16 KB ~ 1 GB of pages.
        pad = "x" * 16_384
        for start in range(0, n_decisions, 5_000):
            j._c.executemany(
                "INSERT INTO decisions (decision_id, rfq_id, ts, action, reason, arm, band,"
                " fair_no, quote_price, tick_delta, component_id, event_date,"
                " resolved_quantity, games_json, players_json, legs_json)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [
                    (f"dec:h-{i}", f"h-{i}", base_ts + i, "abstain", "seed", "live",
                     "primary", None, None, None, None, None, None, "[]", "[]", pad)
                    for i in range(start, min(start + 5_000, n_decisions))
                ],
            )
            j._c.commit()
        claims = [
            {"rfq_id": f"h-{i}", "claim_ts": base_ts + i,
             "created_ts": base_ts + i, "ws_recv_ts": base_ts + i,
             "clock_offset_s": None}
            for i in range(n_claims)
        ]
        outcomes = [
            {"rfq_id": f"h-{i}", "outcome": "shed_stale", "reason": "STALE_AT_INTAKE",
             "action": None, "created_ts": base_ts + i, "ws_recv_ts": base_ts + i,
             "eval_start_ts": None, "decided_ts": base_ts + i + 1.0,
             "clock_offset_s": None, "consensus_coverage": None,
             "quote_price": None, "fair_no": None}
            for i in range(n_claims)
        ]
        for start in range(0, n_claims, 10_000):
            j.record_funnel_claims_bulk(claims[start:start + 10_000])
            j.record_funnel_outcomes_bulk(
                outcomes[start:start + 10_000], recorded_ts=base_ts + start + 20_000.0
            )

        runner = _slim_runner(j)
        # First startup: pays whatever the build charges for a full pass and
        # (on the fix) sets the watermark + seeds the counter.
        runner.reconcile_stranded_funnel_claims(NOW - 400_000.0)
        assert j.count_decisions() == n_decisions

        # Second startup (the cold start that wedged live): one fresh
        # stranded claim, then reconcile + the status-payload count. Evict
        # the file from the OS page cache first: the live stalls followed
        # service restarts / VM replacements, i.e. a cold cache, which is
        # when history-proportional scans cost real disk reads.
        j.record_funnel_claims_bulk([
            {"rfq_id": "stranded-fresh", "claim_ts": NOW - 100.0,
             "created_ts": NOW - 100.0, "ws_recv_ts": NOW - 100.0,
             "clock_offset_s": None},
        ])
        j._c.commit()
        with open(path, "rb") as fh:
            os.posix_fadvise(fh.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        t0 = time.monotonic()
        out = runner.reconcile_stranded_funnel_claims(NOW)
        total = j.count_decisions()
        elapsed = time.monotonic() - t0
        print(f"second startup reconcile + count: {elapsed:.2f}s "
              f"(claims={n_claims}, decisions={n_decisions})")
        assert out["reconciled"] == 1
        assert total == n_decisions
        assert elapsed < 5.0, (
            f"second startup reconcile + count took {elapsed:.1f}s on a "
            f"{n_claims}-claim / {n_decisions}-decision history: startup "
            "work is proportional to total history (the cold-start stall)"
        )
    finally:
        j.close()
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
