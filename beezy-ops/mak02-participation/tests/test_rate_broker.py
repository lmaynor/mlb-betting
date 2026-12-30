"""Acceptance & unit tests for the estate Kalshi rate broker (OPS-226 Build 2, R6).

Covers:
  * Case 2.4: 10-minute simulated contention across Tier 0 + Tier 1 + noisy
    Tier 2 against the broker -> zero Tier 0 429s, zero balance 429s, and 100%
    consumer attribution in the spend journal.
  * Broker fail-safe: Tier 0 fails OPEN, Tiers 1 and 2 fail CLOSED when down.
  * UNIX socket JSON-lines protocol round-trip and shared balance cache.
  * S2Engine integration via `KALSHI_RATE_BROKER_SOCKET`.
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading

import pytest

_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from engine import ENABLE_ENV_FLAG
from journal import Journal
from mlb.execution.kalshi.rate_broker import (
    BrokerClient,
    KalshiRateBroker,
    RateBrokerServer,
    parse_account_limits,
    parse_account_limits_detail,
)
from s2_config import S2Config
from s2_engine import S2Engine
from s2_read_budget import BROKER_SOCKET_ENV, CONSUMER_ID, SpendJournal, summarize_spend_journal


class _FakeClock:
    def __init__(self, start: float = 1798560000.0):
        self.t = float(start)

    def __call__(self) -> float:
        return self.t

    def advance(self, dt: float) -> float:
        self.t += float(dt)
        return self.t


def test_parse_account_limits_defensive_defaults():
    rates, used_defaults = parse_account_limits(None)
    assert used_defaults is True
    assert rates["read_general"] == 5.0
    assert rates["read_balance"] == 1.0
    assert rates["write_orders"] == 5.0

    rates2, used_defaults2 = parse_account_limits(
        {"read_limit": 20, "balance_limit": 2, "write_limit": 10}
    )
    assert used_defaults2 is False
    assert rates2 == {"read_general": 20.0, "read_balance": 2.0, "write_orders": 10.0}

    # Previously supported alternative shapes stay working.
    rates_alt, used_alt = parse_account_limits({"read_per_sec": 12, "write_per_sec": 6})
    assert used_alt is False
    assert rates_alt == {"read_general": 12.0, "read_balance": 1.0, "write_orders": 6.0}

    nested = parse_account_limits_detail(
        {"tier": "premier", "rate_limits": {"read": 15, "balance": 2, "write": 8}}
    )
    assert nested.used_defaults is False
    assert nested.rates == {"read_general": 15.0, "read_balance": 2.0, "write_orders": 8.0}
    assert nested.capacities == {"read_general": None, "read_balance": None, "write_orders": None}
    assert nested.usage_tier == "premier"

    # Missing write falls back to default and flags used_defaults=True.
    partial = parse_account_limits_detail({"read": {"bucket_capacity": 60, "refill_rate": 20}})
    assert partial.used_defaults is True
    assert partial.rates["read_general"] == 20.0
    assert partial.capacities["read_general"] == 60.0
    assert partial.rates["write_orders"] == 5.0


def test_parse_account_limits_real_kalshi_payload_shape():
    """Exact payload measured by parent from read-only GET /account/limits."""
    real_payload = {
        "grants": [],
        "read": {"bucket_capacity": 600, "refill_rate": 200},
        "usage_tier": "basic",
        "write": {"bucket_capacity": 100, "refill_rate": 100},
    }

    parsed = parse_account_limits_detail(real_payload)
    assert parsed.used_defaults is False
    assert parsed.usage_tier == "basic"
    assert parsed.rates == {
        "read_general": 200.0,
        "read_balance": 1.0,
        "write_orders": 100.0,
    }
    assert parsed.capacities == {
        "read_general": 600.0,
        "read_balance": None,
        "write_orders": 100.0,
    }

    rates, used_defaults = parse_account_limits(real_payload)
    assert used_defaults is False
    assert rates == {
        "read_general": 200.0,
        "read_balance": 1.0,
        "write_orders": 100.0,
    }

    broker = KalshiRateBroker(real_payload, s2_live=True, clock=_FakeClock())
    assert broker.used_defaults is False
    assert broker.usage_tier == "basic"
    assert broker.rates == {
        "read_general": 200.0,
        "read_balance": 1.0,
        "write_orders": 100.0,
    }
    assert broker.capacities == {
        "read_general": 600.0,
        "read_balance": 1.0,
        "write_orders": 100.0,
    }
    assert broker._tier1_rg.capacity == pytest.approx(240.0)
    assert broker._tier1_rg.rate == pytest.approx(80.0)
    assert broker._tier2_rg.capacity == pytest.approx(60.0)
    assert broker._tier2_rg.rate == pytest.approx(20.0)

    snap = broker.snapshot()
    assert snap["usage_tier"] == "basic"
    assert snap["used_defaults"] is False
    assert snap["buckets"]["read_general"]["rate"] == 200.0
    assert snap["buckets"]["read_general"]["capacity"] == 600.0
    assert snap["buckets"]["write_orders"]["rate"] == 100.0
    assert snap["buckets"]["write_orders"]["capacity"] == 100.0
    assert snap["buckets"]["read_balance"]["rate"] == 1.0
    assert snap["buckets"]["read_balance"]["capacity"] == 1.0


def test_case_2_4_ten_minute_contention_tier0_tier1_tier2(tmp_path):
    """Case 2.4: 10-minute simulated contention across Tier 0 + Tier 1 + a noisy
    Tier 2 against the broker: zero Tier 0 429s, zero balance 429s, and 100%
    consumer attribution in the spend journal.
    """
    clock = _FakeClock()
    broker = KalshiRateBroker(
        {"read_limit": 10, "balance_limit": 1, "write_limit": 10},
        s2_live=True,
        clock=clock,
        sleeper=lambda dt: clock.advance(dt),
        burst_seconds=1.0,
    )
    spend = SpendJournal(str(tmp_path / "spend.jsonl"))

    # Simulated venue limits (per second): total reads=10, balance spacing>=1.0s.
    tier0_429s = 0
    balance_429s = 0
    tier1_direct_balance_hits = 0
    tier2_direct_balance_hits = 0
    tier2_bulk_hits = 0
    venue_reads_this_sec = 0
    current_sec = int(clock())
    last_balance_hit: float | None = None

    def _venue_call(consumer_id: str, tier: int, bucket: str, endpoint_class: str) -> int:
        nonlocal tier0_429s, balance_429s, venue_reads_this_sec, current_sec, last_balance_hit
        sec = int(clock())
        if sec != current_sec:
            current_sec = sec
            venue_reads_this_sec = 0

        if bucket == "read_balance":
            if last_balance_hit is not None and (clock() - last_balance_hit) < 1.0 - 1e-9:
                balance_429s += 1
                if tier == 0:
                    tier0_429s += 1
                status = 429
            else:
                last_balance_hit = clock()
                status = 200
                broker.put_cached_balance({"balance_dollars": "100.00"})
        else:
            venue_reads_this_sec += 1
            if venue_reads_this_sec > 10:
                status = 429
                if tier == 0:
                    tier0_429s += 1
            else:
                status = 200

        rem = max(0, 10 - venue_reads_this_sec)
        headers = {"X-RateLimit-Remaining": str(rem)}
        if status == 429:
            headers["Retry-After"] = "1"
        broker.report(consumer_id, bucket, status, headers)
        spend.record(
            ts=clock(),
            consumer_id=consumer_id,
            endpoint_class=endpoint_class,
            status=status,
            headers=headers,
            latency_ms=4.0,
        )
        return status

    # Inject one external Tier 2 429 at t=120s to prove auto-pause protects Tier 0.
    start = clock()
    for tick in range(600):
        clock.t = start + tick

        # Tier 0: S2 reads, writes, and occasional event-driven balance (every 30s).
        if broker.acquire(CONSUMER_ID, 0, "read_general"):
            _venue_call(CONSUMER_ID, 0, "read_general", "read_quotes_list")
        if tick % 30 == 0 and broker.acquire(CONSUMER_ID, 0, "read_balance"):
            _venue_call(CONSUMER_ID, 0, "read_balance", "read_balance")
        if tick % 5 == 0 and broker.acquire(CONSUMER_ID, 0, "write_orders"):
            _venue_call(CONSUMER_ID, 0, "write_orders", "write_confirm")

        # Tier 1: RFQ control tries balance (must be denied & use cache) + general reads.
        if broker.acquire("rfq_control", 1, "read_balance"):
            tier1_direct_balance_hits += 1
        else:
            _ = broker.get_cached_balance(max_age_s=10.0)
        for _ in range(3):
            if broker.acquire("rfq_control", 1, "read_general"):
                _venue_call("rfq_control", 1, "read_general", "read_market_status")

        # Noisy Tier 2: attempts bulk scans, balance hits, and heavy general polling.
        if broker.acquire("adhoc_backfill", 2, "read_general", bulk_scan=True):
            tier2_bulk_hits += 1
        if broker.acquire("adhoc_backfill", 2, "read_balance"):
            tier2_direct_balance_hits += 1
        for _ in range(12):
            if broker.acquire("adhoc_backfill", 2, "read_general"):
                _venue_call("adhoc_backfill", 2, "read_general", "read_general")
        if tick == 120:
            broker.report("adhoc_backfill", "read_general", 429, {"Retry-After": "2"})
            # Immediately after 429, Tier 2 must be auto-paused for 60 s.
            assert broker.acquire("adhoc_backfill", 2, "read_general") is False

    assert tier0_429s == 0
    assert balance_429s == 0
    assert tier1_direct_balance_hits == 0
    assert tier2_direct_balance_hits == 0
    assert tier2_bulk_hits == 0

    # 100% consumer attribution in spend journal
    assert len(spend.records) > 0
    assert all(bool(r.get("consumer_id")) for r in spend.records)
    summary = summarize_spend_journal(str(tmp_path / "spend.jsonl"))
    assert summary["total_calls"] == len(spend.records)
    consumers_seen = {m["consumer_id"] for m in summary["minutes"]}
    assert CONSUMER_ID in consumers_seen
    assert "rfq_control" in consumers_seen
    assert "adhoc_backfill" in consumers_seen


def test_broker_failsafe_tier0_open_tier1_2_closed():
    dead_sock = os.path.join(tempfile.gettempdir(), f"nonexistent_broker_{os.getpid()}.sock")
    if os.path.exists(dead_sock):
        os.unlink(dead_sock)
    client = BrokerClient(dead_sock, timeout_s=0.1)
    assert client.acquire(CONSUMER_ID, 0, "write_orders") is True
    assert client.acquire(CONSUMER_ID, 0, "read_balance") is True
    assert client.acquire("rfq_control", 1, "read_general") is False
    assert client.acquire("adhoc_backfill", 2, "read_general") is False
    assert client.get_cached_balance() is None
    # report / put must not raise when broker is down
    client.report(CONSUMER_ID, "read_general", 429, {"Retry-After": "1"})
    client.put_cached_balance({"balance_dollars": "10.00"})


def test_broker_unix_socket_roundtrip_and_cached_balance():
    with tempfile.TemporaryDirectory(prefix="rb_") as td:
        sock_path = os.path.join(td, "b.sock")
        broker = KalshiRateBroker(
            {"read_limit": 10, "balance_limit": 2, "write_limit": 10},
            s2_live=True,
        )
        server = RateBrokerServer(sock_path, broker)
        th = threading.Thread(target=server.serve_forever, daemon=True)
        th.start()
        try:
            cli = BrokerClient(sock_path, timeout_s=1.0)
            assert cli.acquire(CONSUMER_ID, 0, "read_balance") is True
            # Global 1.1 s spacing lock blocks immediate second balance acquire.
            assert cli.acquire(CONSUMER_ID, 0, "read_balance") is False
            # Tier 1 blocked from direct balance read.
            assert cli.acquire("rfq_control", 1, "read_balance") is False
            # Shared balance cache works across callers.
            cli.put_cached_balance({"balance_dollars": "42.50"})
            assert cli.get_cached_balance(max_age_s=10.0) == {"balance_dollars": "42.50"}
            # Tier 2 bulk scan blocked while S2 live.
            assert cli.acquire("adhoc", 2, "read_general", bulk_scan=True) is False
            # 429 feedback pauses Tier 2.
            cli.report("adhoc", "read_general", 429, {"Retry-After": "1"})
            assert cli.acquire("adhoc", 2, "read_general") is False
        finally:
            server.shutdown()
            server.server_close()
            th.join(timeout=2.0)


def test_s2_engine_routes_through_broker_when_env_set(tmp_path):
    j1 = Journal(str(tmp_path / "j1.sqlite3"))
    eng_local = S2Engine(
        j1, cfg=S2Config(require_probe_confirmation=False), armed=False, env={}, state_dir=str(tmp_path)
    )
    assert eng_local.broker is None
    eng_local.ledger.close()
    j1.close()

    with tempfile.TemporaryDirectory(prefix="rb_eng_") as td:
        sock_path = os.path.join(td, "b.sock")
        broker = KalshiRateBroker({"read_limit": 10, "balance_limit": 2, "write_limit": 10}, s2_live=True)
        server = RateBrokerServer(sock_path, broker)
        th = threading.Thread(target=server.serve_forever, daemon=True)
        th.start()
        try:
            j2 = Journal(str(tmp_path / "j2.sqlite3"))
            eng_broker = S2Engine(
                j2,
                cfg=S2Config(require_probe_confirmation=False),
                armed=False,
                env={ENABLE_ENV_FLAG: "1", BROKER_SOCKET_ENV: sock_path},
                state_dir=str(tmp_path),
            )
            assert isinstance(eng_broker.broker, BrokerClient)
            assert eng_broker.broker.socket_path == sock_path
            eng_broker.ledger.close()
            j2.close()
        finally:
            server.shutdown()
            server.server_close()
            th.join(timeout=2.0)
