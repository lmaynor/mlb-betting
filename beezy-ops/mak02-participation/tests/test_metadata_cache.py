"""Tests for S2TransportGuard static market metadata cache."""

from __future__ import annotations

from s2_config import S2Config
from s2_engine import S2Engine, S2TransportGuard
from journal import Journal
from engine import ENABLE_ENV_FLAG


class _CountingTransport:
    def __init__(self, handler=None):
        self.calls: list[str] = []
        self._handler = handler
        self.last_429 = None

    def get_leg_market_status(self, ticker: str):
        self.calls.append(ticker)
        if self._handler is not None:
            return self._handler(ticker)
        return {"ticker": ticker, "status": "active", "fetched_mono": 100.0, "fetched_ts": 1000.0}

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        return f"vq-{rfq_id}", 5.0

    def delete_quote(self, venue_quote_id: str):
        pass

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        pass


def test_within_ttl_single_call_and_identical_results():
    mono = [100.0]
    t = _CountingTransport()
    guard = S2TransportGuard(
        t,
        clock=lambda: 1000.0,
        mono_clock=lambda: mono[0],
        metadata_cache_ttl_s=120.0,
    )
    r1 = guard.get_leg_market_status_cached("TK1", ttl_s=120.0)
    mono[0] = 219.9
    r2 = guard.get_leg_market_status_cached("TK1", ttl_s=120.0)
    assert t.calls == ["TK1"]
    assert r1 == r2
    assert r1 is r2


def test_after_ttl_hits_transport_again():
    mono = [100.0]
    t = _CountingTransport()
    guard = S2TransportGuard(
        t,
        clock=lambda: 1000.0,
        mono_clock=lambda: mono[0],
        metadata_cache_ttl_s=120.0,
    )
    r1 = guard.get_leg_market_status_cached("TK1", ttl_s=120.0)
    mono[0] = 220.0
    r2 = guard.get_leg_market_status_cached("TK1", ttl_s=120.0)
    assert t.calls == ["TK1", "TK1"]
    assert r1 == r2


def test_none_result_and_raising_transport_not_cached():
    mono = [100.0]
    seq = [None, RuntimeError("boom"), {"ticker": "TK1", "status": "active", "fetched_mono": 100.0, "fetched_ts": 1000.0}]

    def handler(ticker: str):
        val = seq.pop(0)
        if isinstance(val, Exception):
            raise val
        return val

    t = _CountingTransport(handler=handler)
    guard = S2TransportGuard(
        t,
        clock=lambda: 1000.0,
        mono_clock=lambda: mono[0],
        metadata_cache_ttl_s=120.0,
    )
    assert guard.get_leg_market_status_cached("TK1", ttl_s=120.0) is None
    assert guard.get_leg_market_status_cached("TK1", ttl_s=120.0) is None  # exception caught inside get_leg_market_status -> None
    r3 = guard.get_leg_market_status_cached("TK1", ttl_s=120.0)
    assert r3 is not None and r3["status"] == "active"
    r4 = guard.get_leg_market_status_cached("TK1", ttl_s=120.0)
    assert r4 is r3
    assert t.calls == ["TK1", "TK1", "TK1"]


def test_direct_exception_from_get_leg_market_status_not_cached(monkeypatch):
    mono = [100.0]
    t = _CountingTransport()
    guard = S2TransportGuard(
        t,
        clock=lambda: 1000.0,
        mono_clock=lambda: mono[0],
        metadata_cache_ttl_s=120.0,
    )
    calls = [0]

    def flaky(ticker: str):
        calls[0] += 1
        if calls[0] == 1:
            raise RuntimeError("transient failure")
        return {"ticker": ticker, "status": "active", "fetched_mono": 100.0, "fetched_ts": 1000.0}

    monkeypatch.setattr(guard, "get_leg_market_status", flaky)
    try:
        guard.get_leg_market_status_cached("TK1", ttl_s=120.0)
        assert False, "expected RuntimeError"
    except RuntimeError:
        pass
    r2 = guard.get_leg_market_status_cached("TK1", ttl_s=120.0)
    assert r2 is not None and r2["status"] == "active"
    assert calls[0] == 2


def test_disabled_when_ttl_is_none():
    mono = [100.0]
    t = _CountingTransport()
    guard = S2TransportGuard(
        t,
        clock=lambda: 1000.0,
        mono_clock=lambda: mono[0],
        metadata_cache_ttl_s=None,
    )
    guard.get_leg_market_status_cached("TK1", ttl_s=120.0)
    guard.get_leg_market_status_cached("TK1", ttl_s=120.0)
    assert t.calls == ["TK1", "TK1"]


def test_s2_engine_passes_cfg_ttl_default_none(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _CountingTransport()
    try:
        cfg_default = S2Config(require_probe_confirmation=False)
        assert cfg_default.metadata_cache_ttl_s is None
        eng = S2Engine(j, cfg=cfg_default, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, state_dir=str(tmp_path))
        assert eng.transport.metadata_cache_ttl_s is None
        eng.ledger.close()

        cfg_on = S2Config(require_probe_confirmation=False, metadata_cache_ttl_s=90.0)
        eng2 = S2Engine(j, cfg=cfg_on, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, state_dir=str(tmp_path))
        assert eng2.transport.metadata_cache_ttl_s == 90.0
        eng2.ledger.close()
    finally:
        j.close()
