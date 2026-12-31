"""OPS-226 funnel-conservation fix: the unwindowed hourly conservation
call is served from running counters (O(1) at any history size) instead
of a full claims x outcomes LEFT JOIN on the main loop thread.

Equivalence is the contract: counter numbers must equal the SQL form's
numbers on the same state, for every write path (single + bulk, claims
before outcomes, outcomes before claims / orphans, duplicates, chunk
boundaries, non-canonical outcomes). The SQL form survives as the
windowed path, so each test cross-checks the counter path against a
windowed SQL call over claim_ts >= 0 (all test claim_ts are > 0).
"""
from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from journal import (  # noqa: E402
    FUNNEL_CONSERVATION_COUNTERS_KEY,
    FUNNEL_OUTCOME_DECIDED,
    FUNNEL_OUTCOME_EVICTED_DELETED,
    FUNNEL_OUTCOME_FAST_ABSTAINED,
    FUNNEL_OUTCOME_SHED_STALE,
    Journal,
)

NOW = 1_767_000_000.0
COUNT_KEYS = ("received_unique", "shed_stale", "evicted_deleted",
              "fast_abstained", "decided", "in_flight",
              "orphan_outcomes", "discrepancy")


def _sql_form(j: Journal) -> dict:
    return j.funnel_conservation(since_ts=0.0)


def _assert_equivalent(j: Journal) -> dict:
    counter = j.funnel_conservation()
    sql = _sql_form(j)
    for k in COUNT_KEYS:
        assert counter[k] == sql[k], (k, counter, sql)
    return counter


def test_counter_matches_sql_on_mixed_single_writes(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    try:
        # claimed + decided
        assert j.record_funnel_claim("a", NOW)
        assert j.record_funnel_outcome("a", FUNNEL_OUTCOME_DECIDED, recorded_ts=NOW)
        # claimed, still in flight
        assert j.record_funnel_claim("b", NOW)
        # orphan outcome, then its claim arrives (synthesis order)
        assert j.record_funnel_outcome("c", FUNNEL_OUTCOME_EVICTED_DELETED, recorded_ts=NOW)
        c = _assert_equivalent(j)
        assert (c["received_unique"], c["orphan_outcomes"], c["in_flight"]) == (2, 1, 1)
        assert j.record_funnel_claim("c", NOW)
        # orphan that never gets a claim
        assert j.record_funnel_outcome("d", FUNNEL_OUTCOME_SHED_STALE, recorded_ts=NOW)
        # duplicates are first-writer-wins and move nothing
        assert j.record_funnel_claim("a", NOW) is False
        assert j.record_funnel_outcome("a", FUNNEL_OUTCOME_SHED_STALE, recorded_ts=NOW) is False
        assert j.record_funnel_outcome("b", FUNNEL_OUTCOME_FAST_ABSTAINED, recorded_ts=NOW)
        c = _assert_equivalent(j)
        assert c == {
            "since_ts": None, "until_ts": None, "received_unique": 3,
            "shed_stale": 0, "evicted_deleted": 1, "fast_abstained": 1,
            "decided": 1, "in_flight": 0, "orphan_outcomes": 1,
            "discrepancy": 0,
        }
    finally:
        j.close()


def test_noncanonical_joined_outcome_surfaces_as_discrepancy(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    try:
        j.record_funnel_claim("x", NOW)
        j.record_funnel_outcome("x", "some_future_outcome", recorded_ts=NOW)
        c = _assert_equivalent(j)
        assert c["in_flight"] == 0
        assert c["discrepancy"] == 1
    finally:
        j.close()


def test_bulk_paths_match_sql_across_chunk_boundaries(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    try:
        # pre-existing orphans that the claims bulk will join
        j.record_funnel_outcomes_bulk(
            [{"rfq_id": f"orphan-{i}", "outcome": FUNNEL_OUTCOME_SHED_STALE}
             for i in range(5)],
            recorded_ts=NOW, chunk_size=2,
        )
        _assert_equivalent(j)
        claims = [{"rfq_id": f"orphan-{i}", "claim_ts": NOW} for i in range(5)]
        claims += [{"rfq_id": f"plain-{i}", "claim_ts": NOW} for i in range(7)]
        claims += [{"rfq_id": "plain-0", "claim_ts": NOW}]  # duplicate id in batch
        assert j.record_funnel_claims_bulk(claims, chunk_size=3) == 12
        _assert_equivalent(j)
        outcomes = (
            [{"rfq_id": f"plain-{i}", "outcome": FUNNEL_OUTCOME_FAST_ABSTAINED}
             for i in range(4)]
            + [{"rfq_id": f"ghost-{i}", "outcome": FUNNEL_OUTCOME_DECIDED}
               for i in range(3)]
            + [{"rfq_id": "plain-0", "outcome": FUNNEL_OUTCOME_DECIDED}]  # dup of fast_abstained
        )
        assert j.record_funnel_outcomes_bulk(outcomes, recorded_ts=NOW, chunk_size=3) == 7
        c = _assert_equivalent(j)
        assert c["received_unique"] == 12
        assert c["shed_stale"] == 5
        assert c["fast_abstained"] == 4
        assert c["in_flight"] == 3
        assert c["orphan_outcomes"] == 3
        assert c["discrepancy"] == 0
    finally:
        j.close()


def test_counter_seeds_from_precounter_history(tmp_path):
    path = str(tmp_path / "j.sqlite3")
    j = Journal(path)
    try:
        j.record_funnel_claim("s1", NOW)
        j.record_funnel_outcome("s1", FUNNEL_OUTCOME_DECIDED, recorded_ts=NOW)
        j.record_funnel_claim("s2", NOW)
        # Simulate a journal written before the counters existed.
        j.meta_del(FUNNEL_CONSERVATION_COUNTERS_KEY)
        c = _assert_equivalent(j)
        assert (c["received_unique"], c["decided"], c["in_flight"]) == (2, 1, 1)
        # And the seeded counters keep tracking new writes.
        j.record_funnel_outcome("s2", FUNNEL_OUTCOME_SHED_STALE, recorded_ts=NOW)
        c = _assert_equivalent(j)
        assert (c["shed_stale"], c["in_flight"], c["discrepancy"]) == (1, 0, 0)
    finally:
        j.close()


def test_unwindowed_call_does_no_join_scan_after_seeding(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    try:
        for i in range(50):
            j.record_funnel_claim(f"t-{i}", NOW)
            j.record_funnel_outcome(f"t-{i}", FUNNEL_OUTCOME_SHED_STALE, recorded_ts=NOW)
        j.funnel_conservation()  # seed
        statements: list[str] = []
        j._c.set_trace_callback(statements.append)
        try:
            t0 = time.monotonic()
            for _ in range(20):
                c = j.funnel_conservation()
            elapsed = time.monotonic() - t0
        finally:
            j._c.set_trace_callback(None)
        assert c["received_unique"] == 50 and c["discrepancy"] == 0
        assert not any("JOIN" in s.upper() for s in statements), statements
        assert not any("FUNNEL_CLAIMS" in s.upper() and "SELECT" in s.upper()
                       and "META" not in s.upper() for s in statements), statements
        assert elapsed < 5.0  # 20 O(1) reads; the SQL form scans per call
    finally:
        j.close()
