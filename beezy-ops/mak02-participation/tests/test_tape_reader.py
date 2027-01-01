"""Tests for TapeReaderService and TapeConsensus.freshest_book_stamp."""

from __future__ import annotations

import json
import os
import stat
import time

import pytest

from consensus_tape import TapeConsensus
from s2_decide import S2_READER_LAG_STALE, S2_TAPE_SILENT
from tape_reader import TapeReaderService

NOW = 1798667000.0
EV = "nba:2026-12-30-BOS-CHI"
GAME_TK = "KXNBAGAME-26DEC30BOSCHI-BOS"


def _pair_rows(ticker: str, ts: float, bb_event: str = EV) -> list[dict]:
    rows: list[dict] = []
    for book, p in (("dk", 0.62), ("fd", 0.64), ("mgm", 0.63)):
        rows.append({
            "tk": ticker, "book": book, "side": "yes", "prob": p, "t": ts,
            "bb_event": bb_event, "period": "full", "removed": False,
            "is_placeholder_cap": False,
        })
        rows.append({
            "tk": ticker, "book": book, "side": "no", "prob": 1.0 - p, "t": ts,
            "bb_event": bb_event, "period": "full", "removed": False,
            "is_placeholder_cap": False,
        })
    return rows


def _jsonl(rows: list[dict]) -> str:
    return "".join(json.dumps(r) + "\n" for r in rows)


def test_appended_rows_visible_lag_small_and_gate_clear(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text(_jsonl(_pair_rows(GAME_TK, NOW)), encoding="utf-8")

    cons = TapeConsensus(str(tape_path), catalog_path=None, external_poll_only=True,
                         poll_read_budget_bytes=None)
    svc = TapeReaderService(
        str(tape_path),
        poll_sleep_s=0.005,
        tail_peek_interval_s=0.05,
        consensus=cons,
    )
    try:
        svc.start()
        assert svc.wait_caught_up(timeout_s=3.0) is True
        cons_data = svc.leg_constituents(GAME_TK)
        assert cons_data is not None
        assert len(cons_data["books"]) == 3
        assert svc.head_ts() == pytest.approx(NOW)
        assert svc.freshest_stamp(GAME_TK) == pytest.approx(NOW)
        assert svc.freshest_stamp("KXNBAGAME-26DEC30BOSCHI-MISSING") is None

        # Append newer rows and verify reader drains them promptly.
        newer_ts = NOW + 5.0
        with open(tape_path, "a", encoding="utf-8") as fh:
            fh.write(_jsonl(_pair_rows(GAME_TK, newer_ts)))

        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline and svc.head_ts() < newer_ts:
            time.sleep(0.01)

        assert svc.head_ts() == pytest.approx(newer_ts)
        assert svc.freshest_stamp(GAME_TK) == pytest.approx(newer_ts)

        # Wait briefly for a tail peek after catch-up
        time.sleep(0.1)
        h = svc.health(time.time())
        assert h["running"] is True
        assert h["tape_head_ts"] == pytest.approx(newer_ts)
        assert h["reader_cursor_ts"] == pytest.approx(newer_ts)
        assert h["reader_lag_s"] is not None and h["reader_lag_s"] <= 1.0
        assert h["reader_lag_p50_s"] is not None and h["reader_lag_p50_s"] <= 1.0
        assert h["reader_lag_p95_s"] is not None and h["reader_lag_p95_s"] <= 1.0
        assert h["caught_up"] is True
        assert h["rows_ingested"] is None
        assert svc.gate_reason(time.time()) is None
    finally:
        svc.stop()


def test_silence_gate_triggers_when_now_far_ahead(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text(_jsonl(_pair_rows(GAME_TK, NOW)), encoding="utf-8")

    cons = TapeConsensus(str(tape_path), catalog_path=None, external_poll_only=True,
                         poll_read_budget_bytes=None)
    svc = TapeReaderService(
        str(tape_path),
        poll_sleep_s=0.01,
        tail_peek_interval_s=0.05,
        consensus=cons,
    )
    try:
        svc.start()
        assert svc.wait_caught_up(timeout_s=3.0) is True
        future = time.time() + 120.0
        h = svc.health(future)
        assert h["tape_silent_s"] > 60.0
        assert svc.gate_reason(future) == S2_TAPE_SILENT
    finally:
        svc.stop()


class _FakeConsensus:
    def __init__(self, initial_head: float):
        self._head = initial_head
        self.poll_calls = 0

    def poll(self) -> int:
        self.poll_calls += 1
        return 0

    def head_ts(self) -> float:
        return self._head

    def freshest_book_stamp(self, ticker: str) -> float | None:
        return self._head if ticker == GAME_TK else None


def test_lag_gate_arms_after_catch_up_then_trips_on_lag(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text(_jsonl(_pair_rows(GAME_TK, NOW)), encoding="utf-8")

    fake = _FakeConsensus(initial_head=NOW)
    svc = TapeReaderService(
        str(tape_path),
        poll_sleep_s=0.01,
        tail_peek_interval_s=0.05,
        consensus=fake,
    )
    try:
        svc.start()
        assert svc.wait_caught_up(timeout_s=3.0) is True
        assert svc.gate_reason(time.time()) is None

        # File advances far past the pinned fake cursor.
        with open(tape_path, "a", encoding="utf-8") as fh:
            fh.write(_jsonl(_pair_rows(GAME_TK, NOW + 120.0)))

        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            reason = svc.gate_reason(time.time())
            if reason == S2_READER_LAG_STALE:
                break
            time.sleep(0.02)

        assert svc.gate_reason(time.time()) == S2_READER_LAG_STALE
        h = svc.health(time.time())
        assert h["reader_lag_s"] >= 119.0
        assert h["caught_up"] is False
    finally:
        svc.stop()


def test_lag_gate_does_not_trip_before_first_catch_up(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text(_jsonl(_pair_rows(GAME_TK, NOW + 500.0)), encoding="utf-8")

    fake = _FakeConsensus(initial_head=NOW)
    svc = TapeReaderService(
        str(tape_path),
        poll_sleep_s=0.01,
        tail_peek_interval_s=0.05,
        consensus=fake,
    )
    try:
        svc.start()
        time.sleep(0.15)
        h = svc.health(time.time())
        assert h["reader_lag_s"] >= 499.0
        assert h["caught_up"] is False
        # Not armed before first catch-up
        assert svc.gate_reason(time.time()) is None
    finally:
        svc.stop()


def test_poll_is_noop_and_performs_no_file_reads(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text(_jsonl(_pair_rows(GAME_TK, NOW)), encoding="utf-8")

    cons = TapeConsensus(str(tape_path), catalog_path=None, external_poll_only=True,
                         poll_read_budget_bytes=None)
    # Prime consensus via one explicit poll on the consensus object, NOT via svc.poll().
    cons.poll()
    svc = TapeReaderService(str(tape_path), consensus=cons)

    orig_mode = stat.S_IMODE(os.stat(tape_path).st_mode)
    os.chmod(tape_path, 0)
    try:
        assert svc.poll() == 0
        assert svc.leg_constituents(GAME_TK) is not None
        assert svc.freshest_stamp(GAME_TK) == pytest.approx(NOW)
    finally:
        os.chmod(tape_path, orig_mode)


def test_empty_tape_caught_up_immediately(tmp_path):
    tape_path = tmp_path / "empty_tape.jsonl"
    tape_path.write_text("", encoding="utf-8")

    cons = TapeConsensus(str(tape_path), catalog_path=None, external_poll_only=True,
                         poll_read_budget_bytes=None)
    svc = TapeReaderService(
        str(tape_path),
        poll_sleep_s=0.005,
        tail_peek_interval_s=0.05,
        consensus=cons,
    )
    try:
        svc.start()
        t0 = time.monotonic()
        assert svc.wait_caught_up(timeout_s=2.0) is True
        elapsed = time.monotonic() - t0
        assert elapsed < 0.5
        h = svc.health(time.time())
        assert h["tape_head_ts"] is None
        assert h["caught_up"] is True
        assert h["poll_errors"] == 0
    finally:
        svc.stop()


def test_poll_exception_counted_and_thread_keeps_draining(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text(_jsonl(_pair_rows(GAME_TK, NOW)), encoding="utf-8")

    class _FlakyConsensus(_FakeConsensus):
        def poll(self) -> int:
            self.poll_calls += 1
            if self.poll_calls <= 2:
                raise ValueError("transient parse failure")
            return 0

    fake = _FlakyConsensus(initial_head=NOW)
    svc = TapeReaderService(
        str(tape_path),
        poll_sleep_s=0.005,
        tail_peek_interval_s=0.05,
        consensus=fake,
    )
    try:
        svc.start()
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and fake.poll_calls < 4:
            time.sleep(0.01)
        h = svc.health(time.time())
        assert h["running"] is True
        assert h["poll_errors"] == 2
        assert fake.poll_calls >= 4
    finally:
        svc.stop()
