"""Tests for the OPS-226 CLV cold-start fix (2026-12-31).

During the funnel-conservation deploy verification, the host was
machine-replaced at ~20:59Z and the first post-replacement start took one
liveness watchdog exit (#31): the faulthandler dump caught the main thread
at `S2ClvStore.open_print_legs` (s2_clv.py), stalled 242.6 s, on a cold
machine under a prime-time backlog. That code is byte-identical on every
build; it is the fourth history-proportional startup cost found that day.

Reproduction (harness driving the real `s2_runner.main()` startup against
a consistent copy of the live stores, page cache evicted, venue surface
stubbed as in tests/test_r2fix_f_s2_startup.py; see
~/workspace/beezy/OPS-226-CLV-COLD-START-FIX-2026-12-31.md):

- Pre-fix first `clv_sweep`: 29.60 s, of which `open_print_legs` was
  24.23 s cold (0.71 s warm) — its query scanned ALL 240,295 `clv_legs`
  rows ever recorded (plus a temp B-tree sort) to return 0 rows, because
  the live store holds zero unclosed VALID prints: 41,866 of 41,877
  prints are `void`, and their legs are never eligible. The scan ran on
  every 15 s sweep (and the accounting reads beside it scanned all
  41,877 prints), so the cost grew with total leg/print history, not
  with the work pending. `has_incomplete_filled_past_deadline` added
  0.27 s cold the same way.
- Post-fix first `clv_sweep`: 1.66 s; `open_print_legs` 0.03 s;
  `has_incomplete_filled_past_deadline` ~0.00 s; first RUNNING status at
  58.8 s vs 88.3 s pre-fix on the same copied state.

The fix: two indexes on `clv_prints` — (state, closed) and (filled,
state) — created in the store schema, and `open_print_legs` rewritten to
drive from `clv_prints` so every sweep read is proportional to the
qualifying prints (unclosed VALID / filled), never to total history.
Outputs are byte-identical to the pre-fix computation on the copied live
state enriched with prints in every discriminated state (parity capture
in the lane report).

The timing test uses only pre-fix APIs, runs on both builds, FAILS on
efadd7f (the three reads pay the full history scans) and passes on the
fix. The plan test fails on efadd7f because the index does not exist
there and the legs table is scanned.
"""

from __future__ import annotations

import os
import time

from s2_clv import S2ClvStore

NOW = 1798800000.0  # 2026-12-31T22:00:00Z


def _seed_leg_history(store: S2ClvStore, n_prints: int, legs_per_print: int) -> None:
    """Bulk-seed void prints + legs by raw SQL (the live store's shape:
    ~42k prints / ~240k legs, almost all void, none eligible for reads)."""
    conn = store._conn
    for start in range(0, n_prints, 5_000):
        batch = list(range(start, min(start + 5_000, n_prints)))
        conn.executemany(
            "INSERT INTO clv_prints (rfq_id, quote_id, band, quote_price, fair_no,"
            " submitted_ts, filled, closed, state) VALUES (?, ?, 'primary', 0.5, 0.5,"
            " ?, 0, 0, 'void')",
            [(f"hist-{i}", f"q-{i}", NOW - 100_000.0 + i) for i in batch],
        )
        conn.executemany(
            "INSERT INTO clv_legs (rfq_id, leg_seq, ticker, side, game_key, event_id,"
            " start_ts, p_quote) VALUES (?, ?, 'TIX', 'yes', 'g', 'g', ?, 0.5)",
            [
                (f"hist-{i}", seq, NOW - 90_000.0 + i)
                for i in batch
                for seq in range(legs_per_print)
            ],
        )
        conn.commit()


def _seed_open_valid_print(store: S2ClvStore, rfq_id: str, start_ts: float) -> None:
    store.record_print(
        rfq_id=rfq_id,
        quote_id=f"q-{rfq_id}",
        band="primary",
        quote_price=0.5,
        fair_no=0.5,
        ts=NOW - 1_000.0,
        legs=[
            {
                "ticker": "TIX",
                "side": "yes",
                "game_key": "nba:2026-12-31:AAA@BBB",
                "start_ts": start_ts,
                "p_quote": 0.5,
            }
        ],
        state="UNRECONCILED",
    )
    store.update_print_send(
        rfq_id, f"q-{rfq_id}", "primary", 0.5, 0.5, 1.0, NOW - 900.0
    )


# --- 1. Correctness: reads discriminate exactly as before --------------------


def test_open_print_legs_returns_only_valid_open_legs(tmp_path):
    store = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    try:
        _seed_open_valid_print(store, "open-early", NOW + 3_600.0)
        _seed_open_valid_print(store, "open-late", NOW + 7_200.0)
        # A void print with legs and an intent print must not appear.
        store.record_print(
            rfq_id="voided", quote_id="q-voided", band="primary", quote_price=0.5,
            fair_no=0.5, ts=NOW - 500.0,
            legs=[{"ticker": "TIX", "side": "yes",
                   "game_key": "nba:2026-12-31:AAA@BBB",
                   "start_ts": NOW + 100.0, "p_quote": 0.5}],
            state="UNRECONCILED",
        )
        store.void_print("voided")
        legs = store.open_print_legs()
        assert [leg["rfq_id"] for leg in legs] == ["open-early", "open-late"]
        assert all(leg["close_status"] is None for leg in legs)
    finally:
        store.close()


def test_fills_accounting_exact_on_mixed_states(tmp_path):
    store = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    try:
        _seed_open_valid_print(store, "filled-valid", NOW - 7_200.0)
        store.mark_filled("filled-valid")
        store.record_leg_close(
            "filled-valid", 0, 0.48, closed_ts=NOW - 3_600.0,
            close_capture_ts=NOW - 7_300.0, close_obs_ts=NOW - 7_400.0,
        )
        _seed_open_valid_print(store, "open-valid", NOW + 3_600.0)
        acct = store.fills_accounting()
        assert acct["fills_total"] == 1
        assert acct["fills_valid"] == 1
        assert acct["fills_fully_observed"] == 1
        assert acct["legs_total"] == 1
        assert acct["legs_observed"] == 1
        assert acct["pooled_mean_fully_observed"] == 0.5 - 0.48
        assert store.has_incomplete_filled_past_deadline(NOW + 10_000.0, 3600.0) is False
    finally:
        store.close()


# --- 2. The plan: no read scans the legs table -------------------------------


def test_open_print_legs_plan_uses_prints_index(tmp_path):
    store = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    try:
        plan = [
            str(r[3])
            for r in store._conn.execute(
                "EXPLAIN QUERY PLAN SELECT l.rfq_id FROM clv_prints p"
                " JOIN clv_legs l ON l.rfq_id = p.rfq_id"
                " WHERE p.closed = 0 AND p.state = 'VALID'"
                " ORDER BY l.start_ts ASC, l.rfq_id ASC, l.leg_seq ASC"
            )
        ]
        assert any("ix_clv_prints_state_closed" in step for step in plan), plan
        assert not any(step.startswith("SCAN l") or step.startswith("SCAN clv_legs")
                       for step in plan), plan
    finally:
        store.close()


# --- 3. The stall repro: sweep reads are bounded on a live-sized history -----


def test_clv_reads_bounded_on_large_leg_history():
    """Uses only pre-fix APIs, so it runs on efadd7f too: there the three
    reads scan the full seeded history (measured ~1.3 s warm / far worse
    cold on this VM at the live 240k-leg size) and blow the bound; on the
    fix they are index searches over the qualifying prints and take
    milliseconds. The DB lives on workspace disk, not tmp_path: /tmp is a
    512 MB tmpfs on this VM."""
    scratch = os.path.expanduser("~/workspace/beezy/ops226-clv/test-tmp")
    os.makedirs(scratch, exist_ok=True)
    path = os.path.join(scratch, "clv.sqlite3")
    for suffix in ("", "-wal", "-shm"):
        if os.path.exists(path + suffix):
            os.remove(path + suffix)
    store = S2ClvStore(path)
    try:
        _seed_leg_history(store, 40_000, 6)  # 240,000 legs, all void prints
        _seed_open_valid_print(store, "open-1", NOW + 3_600.0)
        _seed_open_valid_print(store, "open-2", NOW + 7_200.0)
        with open(path, "rb") as fh:
            os.posix_fadvise(fh.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        t0 = time.monotonic()
        legs = store.open_print_legs()
        acct = store.fills_accounting()
        incomplete = store.has_incomplete_filled_past_deadline(NOW, 3600.0)
        elapsed = time.monotonic() - t0
        print(f"clv sweep reads on 240k-leg history: {elapsed:.3f}s")
        assert [leg["rfq_id"] for leg in legs] == ["open-1", "open-2"]
        assert acct["fills_total"] == 0
        assert incomplete is False
        assert elapsed < 0.5, (
            f"CLV sweep reads took {elapsed:.2f}s on a 240k-leg / 40k-print "
            "history: sweep cost is proportional to total history "
            "(the cold-start CLV stall)"
        )
    finally:
        store.close()
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
