"""Tests for AsyncEventJournal (batched single-writer async events)."""

from __future__ import annotations

import json
import math
import queue
import sqlite3
import time

from journal_async import AsyncEventJournal, EVENT_QUEUE_MAXSIZE


def _p95(values: list[float]) -> float:
    s = sorted(values)
    pos = (len(s) - 1) * 0.95
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(s) - 1)
    frac = pos - lo
    return float(s[lo] + (s[hi] - s[lo]) * frac)


def _fresh_rows(db_path: str) -> list[tuple]:
    con = sqlite3.connect(db_path)
    try:
        return con.execute(
            "SELECT ts, kind, ref, payload_json FROM events ORDER BY id ASC"
        ).fetchall()
    finally:
        con.close()


def test_ordering_preserved_across_1000_events(tmp_path):
    db_path = str(tmp_path / "j.sqlite3")
    j = AsyncEventJournal(db_path, async_events=True)
    try:
        for i in range(1000):
            j.event("ord_test", f"ref-{i}", {"seq": i}, ts=1000.0 + i)
        assert j.flush_events(timeout_s=5.0) is True
        rows = _fresh_rows(db_path)
        assert len(rows) == 1000
        assert [r[1] for r in rows] == ["ord_test"] * 1000
        assert [r[2] for r in rows] == [f"ref-{i}" for i in range(1000)]
        assert [json.loads(r[3])["seq"] for r in rows] == list(range(1000))
        assert [r[0] for r in rows] == [1000.0 + i for i in range(1000)]
        assert j.async_fallback_count == 0
    finally:
        j.close()


def test_flush_barrier_makes_rows_visible_to_fresh_query(tmp_path):
    db_path = str(tmp_path / "j.sqlite3")
    j = AsyncEventJournal(db_path, async_events=True)
    try:
        for i in range(25):
            j.event("barrier", f"b-{i}", {"i": i}, ts=2000.0 + i)
        assert j.flush_events(timeout_s=5.0) is True
        rows = _fresh_rows(db_path)
        assert len(rows) == 25
        assert [json.loads(r[3])["i"] for r in rows] == list(range(25))
    finally:
        j.close()


def test_3000_event_burst_latency_and_drain(tmp_path):
    db_path = str(tmp_path / "j.sqlite3")
    j = AsyncEventJournal(db_path, async_events=True)
    try:
        enqueue_ms: list[float] = []
        t_burst0 = time.perf_counter()
        for i in range(3000):
            t0 = time.perf_counter()
            j.event("burst", f"r-{i}", {"i": i, "tag": "x"}, ts=3000.0 + i)
            enqueue_ms.append((time.perf_counter() - t0) * 1000.0)
        assert j.flush_events(timeout_s=5.0) is True
        drain_s = time.perf_counter() - t_burst0

        p95_ms = _p95(enqueue_ms)
        assert p95_ms <= 10.0, f"enqueue p95 {p95_ms:.3f} ms > 10 ms"
        assert drain_s <= 5.0, f"3000-event burst drain {drain_s:.3f} s > 5 s"

        rows = _fresh_rows(db_path)
        assert len(rows) == 3000
        assert j.async_fallback_count == 0
    finally:
        j.close()


def test_fallback_when_writer_fails(tmp_path, monkeypatch):
    db_path = str(tmp_path / "j.sqlite3")
    j = AsyncEventJournal(db_path, async_events=True)
    try:
        def boom(_batch):
            raise RuntimeError("forced writer failure")

        monkeypatch.setattr(j, "_commit_batch", boom)
        for i in range(20):
            j.event("fb", f"fb-{i}", {"i": i}, ts=4000.0 + i)
        assert j.flush_events(timeout_s=5.0) is True

        # Wait briefly if any event raced before _writer_failed flipped
        for i in range(20, 40):
            j.event("fb", f"fb-{i}", {"i": i}, ts=4000.0 + i)
        assert j.flush_events(timeout_s=5.0) is True

        rows = _fresh_rows(db_path)
        assert len(rows) == 40
        assert {json.loads(r[3])["i"] for r in rows} == set(range(40))
        assert j.async_fallback_count == 40
    finally:
        j.close()


def test_fallback_when_queue_full(tmp_path, monkeypatch):
    db_path = str(tmp_path / "j.sqlite3")
    j = AsyncEventJournal(db_path, async_events=True)
    try:
        assert j._event_queue.maxsize == EVENT_QUEUE_MAXSIZE

        def always_full(_item):
            raise queue.Full

        monkeypatch.setattr(j._event_queue, "put_nowait", always_full)
        for i in range(10):
            j.event("full", f"q-{i}", {"i": i}, ts=5000.0 + i)
        assert j.async_fallback_count == 10
        rows = _fresh_rows(db_path)
        assert len(rows) == 10
        assert [json.loads(r[3])["i"] for r in rows] == list(range(10))
    finally:
        j.close()


def test_sync_mode_default_writes_synchronously(tmp_path):
    db_path = str(tmp_path / "j.sqlite3")
    j = AsyncEventJournal(db_path)
    try:
        assert j.async_events is False
        assert j._writer_thread is None
        j.event("sync", "s-1", {"ok": True}, ts=6000.0)
        # Immediately visible without flush_events()
        rows = _fresh_rows(db_path)
        assert len(rows) == 1
        assert rows[0][1] == "sync"
        assert j.flush_events(timeout_s=1.0) is True
        assert j.async_fallback_count == 0
    finally:
        j.close()


def test_close_flushes_pending_events(tmp_path):
    db_path = str(tmp_path / "j.sqlite3")
    j = AsyncEventJournal(db_path, async_events=True)
    for i in range(200):
        j.event("close_flush", f"c-{i}", {"i": i}, ts=7000.0 + i)
    j.close()
    rows = _fresh_rows(db_path)
    assert len(rows) == 200
    assert [json.loads(r[3])["i"] for r in rows] == list(range(200))
