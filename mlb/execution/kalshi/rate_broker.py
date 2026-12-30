"""
mlb.execution.kalshi.rate_broker -- Estate local Kalshi REST rate broker (OPS-226 Build 2).

Plain in-process token-bucket broker (`KalshiRateBroker`) plus a thin UNIX-socket
JSON-lines server (`RateBrokerServer`) and client (`BrokerClient`).

Three buckets mirroring Kalshi's limits:
  * `read_general`
  * `read_balance`
  * `write_orders`

Tier policy while `s2_live=True`:
  * Tier 0 (S2 confirms, cancels, reconciliation, event-driven balance):
      - Hard reservation of 40% of `read_general` capacity and 60% of `write_orders`.
      - Exclusive priority on `read_balance` via a global 1.1 s spacing lock.
  * Tier 1 (RFQ control, recorders, shadow runners):
      - Capped at 40% of `read_general`.
      - ZERO direct `read_balance` hits (use `get_cached_balance(max_age_s=10)`).
  * Tier 2 (ad hoc, taker tests, backfills):
      - Hard cap 10% of `read_general`.
      - Auto-pauses to 0 when remaining headroom < 30% OR any 429 occurred in the last 60 s.
      - Blocked from `read_balance` and bulk market scans (`bulk_scan=True`).

Fail-safe for `BrokerClient` when the broker socket is unreachable:
  * Tier 0 fails OPEN (`acquire` returns True).
  * Tiers 1 and 2 fail CLOSED (`acquire` returns False).

CLI:
    python -m mlb.execution.kalshi.rate_broker --socket <path> --limits-json <file>
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
import os
import signal
import socket
import socketserver
import threading
import time
from typing import Any, Callable

VALID_BUCKETS = ("read_general", "read_balance", "write_orders")
TIER0_READ_GENERAL_RESERVE_FRAC = 0.40
TIER0_WRITE_ORDERS_RESERVE_FRAC = 0.60
TIER1_READ_GENERAL_CAP_FRAC = 0.40
TIER2_READ_GENERAL_CAP_FRAC = 0.10
TIER2_HEADROOM_FLOOR_FRAC = 0.30
TIER2_PAUSE_AFTER_429_S = 60.0
TIER0_BALANCE_MIN_SPACING_S = 1.1
DEFAULT_BALANCE_CACHE_MAX_AGE_S = 10.0

DEFAULT_LIMITS = {
    "read_general_rps": 5.0,
    "read_balance_rps": 1.0,
    "write_orders_rps": 5.0,
}


def _positive_float(val: Any) -> float | None:
    if isinstance(val, bool) or val is None:
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f) or f <= 0.0:
        return None
    return f


def _get_ci(headers: dict | None, name: str) -> Any:
    if not headers:
        return None
    target = name.lower()
    for k, v in headers.items():
        if str(k).lower() == target:
            return v
    return None


def _parse_wait_header(headers: dict | None, now: float) -> float:
    wait = 0.0
    ra = _get_ci(headers, "Retry-After")
    if ra is not None:
        try:
            wait = max(wait, max(0.0, float(str(ra).strip())))
        except (TypeError, ValueError):
            pass
    reset = _get_ci(headers, "X-RateLimit-Reset")
    if reset is not None:
        try:
            rval = float(str(reset).strip())
            if math.isfinite(rval):
                delta = (rval - now) if rval > 1_000_000_000.0 else rval
                wait = max(wait, max(0.0, delta))
        except (TypeError, ValueError):
            pass
    return min(wait, 60.0)


@dataclass(frozen=True)
class ParsedAccountLimits:
    """Structured result from parsing a Kalshi `GET /account/limits` payload."""

    rates: dict[str, float]
    capacities: dict[str, float | None]
    usage_tier: str | None
    used_defaults: bool


def parse_account_limits_detail(limits: dict | None) -> ParsedAccountLimits:
    """Defensively parse a Kalshi `GET /account/limits` dict into bucket rates,
    token-bucket capacities, `usage_tier`, and `used_defaults`.

    Supports the real Kalshi payload shape:
        {
            "grants": [],
            "read": {"bucket_capacity": 600, "refill_rate": 200},
            "usage_tier": "basic",
            "write": {"bucket_capacity": 100, "refill_rate": 100},
        }
    as well as previously supported flat (`read_limit`, `read_per_sec`,
    `read_general_rps`, etc.) and nested `rate_limits` dict shapes.
    """
    src = limits if isinstance(limits, dict) else {}
    nested = src.get("rate_limits") if isinstance(src.get("rate_limits"), dict) else {}
    read_obj = src.get("read") if isinstance(src.get("read"), dict) else {}
    write_obj = src.get("write") if isinstance(src.get("write"), dict) else {}
    used_defaults = False

    read_rps = (
        _positive_float(read_obj.get("refill_rate"))
        or _positive_float(src.get("read_limit"))
        or _positive_float(src.get("read_per_sec"))
        or _positive_float(src.get("read_general_rps"))
        or _positive_float(nested.get("read"))
        or _positive_float(nested.get("read_limit"))
    )
    if read_rps is None:
        read_rps = DEFAULT_LIMITS["read_general_rps"]
        used_defaults = True

    read_cap = _positive_float(read_obj.get("bucket_capacity"))

    bal_rps = (
        _positive_float(src.get("balance_limit"))
        or _positive_float(src.get("read_balance_limit"))
        or _positive_float(src.get("read_balance_rps"))
        or _positive_float(nested.get("balance"))
    )
    if bal_rps is None:
        # Kalshi's GET /account/limits payload does not expose a separate
        # balance bucket or per-endpoint token costs. Keep read_balance as the
        # broker's own spacing-locked sub-bucket at its conservative default;
        # the 1.1 s lock (TIER0_BALANCE_MIN_SPACING_S) is the control, so an
        # absent balance bucket must not mark used_defaults=True when real
        # read/write limits were parsed.
        bal_rps = min(DEFAULT_LIMITS["read_balance_rps"], read_rps)

    write_rps = (
        _positive_float(write_obj.get("refill_rate"))
        or _positive_float(src.get("write_limit"))
        or _positive_float(src.get("write_per_sec"))
        or _positive_float(src.get("write_orders_rps"))
        or _positive_float(nested.get("write"))
        or _positive_float(nested.get("write_limit"))
    )
    if write_rps is None:
        write_rps = DEFAULT_LIMITS["write_orders_rps"]
        used_defaults = True

    write_cap = _positive_float(write_obj.get("bucket_capacity"))

    raw_tier = src.get("usage_tier")
    if raw_tier is None:
        raw_tier = src.get("tier")
    usage_tier = raw_tier.strip() if isinstance(raw_tier, str) and raw_tier.strip() else None

    return ParsedAccountLimits(
        rates={
            "read_general": float(read_rps),
            "read_balance": float(bal_rps),
            "write_orders": float(write_rps),
        },
        capacities={
            "read_general": read_cap,
            "read_balance": None,
            "write_orders": write_cap,
        },
        usage_tier=usage_tier,
        used_defaults=used_defaults,
    )


def parse_account_limits(limits: dict | None) -> tuple[dict[str, float], bool]:
    """Defensively parse a Kalshi `GET /account/limits` dict into bucket RPS rates.

    Returns `(rates_by_bucket, used_defaults)`. For capacities and `usage_tier`,
    call `parse_account_limits_detail`.
    """
    parsed = parse_account_limits_detail(limits)
    return parsed.rates, parsed.used_defaults


@dataclass
class _TokenBucket:
    rate: float
    capacity: float
    tokens: float
    last_refill: float
    retry_until: float = 0.0
    last_remaining: float | None = None
    last_remaining_ts: float = 0.0

    def refill(self, now: float) -> None:
        elapsed = max(0.0, now - self.last_refill)
        if elapsed > 0.0:
            self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
            self.last_refill = now


class KalshiRateBroker:
    """In-process thread-safe Kalshi REST rate broker with injectable clock."""

    def __init__(
        self,
        limits: dict | None = None,
        *,
        s2_live: bool = True,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
        burst_seconds: float = 1.0,
    ):
        self._clock = clock
        self._sleeper = sleeper
        self._lock = threading.Lock()
        self.s2_live = bool(s2_live)
        parsed = parse_account_limits_detail(limits)
        self.rates = parsed.rates
        self.usage_tier = parsed.usage_tier
        self.used_defaults = parsed.used_defaults
        self.raw_limits = dict(limits) if isinstance(limits, dict) else {}

        now = float(self._clock())
        self._buckets: dict[str, _TokenBucket] = {}
        self.capacities: dict[str, float] = {}
        for name, rps in parsed.rates.items():
            parsed_cap = parsed.capacities.get(name)
            cap = (
                max(1.0, float(parsed_cap))
                if parsed_cap is not None
                else max(1.0, rps * max(1.0, float(burst_seconds)))
            )
            self.capacities[name] = cap
            self._buckets[name] = _TokenBucket(
                rate=rps, capacity=cap, tokens=cap, last_refill=now
            )

        rg = self._buckets["read_general"]
        t1_rate = max(0.01, rg.rate * TIER1_READ_GENERAL_CAP_FRAC)
        t1_cap = max(1.0, rg.capacity * TIER1_READ_GENERAL_CAP_FRAC)
        self._tier1_rg = _TokenBucket(rate=t1_rate, capacity=t1_cap, tokens=t1_cap, last_refill=now)

        t2_rate = max(0.01, rg.rate * TIER2_READ_GENERAL_CAP_FRAC)
        t2_cap = max(1.0, rg.capacity * TIER2_READ_GENERAL_CAP_FRAC)
        self._tier2_rg = _TokenBucket(rate=t2_rate, capacity=t2_cap, tokens=t2_cap, last_refill=now)

        self._last_balance_ts: float | None = None
        self._last_429_ts: float | None = None
        self._cached_balance: dict | None = None
        self._cached_balance_ts: float | None = None

        self._acquired_by_consumer: dict[str, int] = {}
        self._denied_by_consumer: dict[str, int] = {}
        self._429s_by_consumer: dict[str, int] = {}

    def _try_acquire_locked(
        self,
        consumer_id: str,
        tier: int,
        bucket: str,
        *,
        bulk_scan: bool,
        now: float,
    ) -> bool:
        if bucket not in self._buckets:
            return False
        b = self._buckets[bucket]
        b.refill(now)
        self._tier1_rg.refill(now)
        self._tier2_rg.refill(now)

        if tier not in (0, 1, 2):
            return False

        if self.s2_live:
            if bucket == "read_balance":
                if tier != 0:
                    return False
                if (
                    self._last_balance_ts is not None
                    and (now - self._last_balance_ts) < TIER0_BALANCE_MIN_SPACING_S - 1e-9
                ):
                    return False
                if now < b.retry_until:
                    return False
                if b.tokens < 1.0:
                    return False
                b.tokens -= 1.0
                self._last_balance_ts = now
                return True

            if tier == 2:
                if bulk_scan:
                    return False
                if (
                    self._last_429_ts is not None
                    and (now - self._last_429_ts) < TIER2_PAUSE_AFTER_429_S - 1e-9
                ):
                    return False
                headroom = b.tokens / b.capacity if b.capacity > 0 else 0.0
                if headroom < TIER2_HEADROOM_FLOOR_FRAC - 1e-9:
                    return False
                if (
                    b.last_remaining is not None
                    and (now - b.last_remaining_ts) < TIER2_PAUSE_AFTER_429_S
                    and b.last_remaining < TIER2_HEADROOM_FLOOR_FRAC
                ):
                    return False

            if bucket == "read_general":
                reserve_floor = b.capacity * TIER0_READ_GENERAL_RESERVE_FRAC
                if tier == 0:
                    if now < b.retry_until or b.tokens < 1.0:
                        return False
                    b.tokens -= 1.0
                    return True
                if now < b.retry_until or (b.tokens - 1.0) < reserve_floor - 1e-9:
                    return False
                sub = self._tier1_rg if tier == 1 else self._tier2_rg
                if sub.tokens < 1.0:
                    return False
                b.tokens -= 1.0
                sub.tokens -= 1.0
                return True

            if bucket == "write_orders":
                reserve_floor = b.capacity * TIER0_WRITE_ORDERS_RESERVE_FRAC
                if tier == 0:
                    if now < b.retry_until or b.tokens < 1.0:
                        return False
                    b.tokens -= 1.0
                    return True
                if now < b.retry_until or (b.tokens - 1.0) < reserve_floor - 1e-9:
                    return False
                b.tokens -= 1.0
                return True

        # Non-S2-live mode: plain shared token bucket.
        if now < b.retry_until or b.tokens < 1.0:
            return False
        b.tokens -= 1.0
        if bucket == "read_balance":
            self._last_balance_ts = now
        return True

    def acquire(
        self,
        consumer_id: str,
        tier: int,
        bucket: str,
        timeout_s: float = 0.0,
        *,
        bulk_scan: bool = False,
    ) -> bool:
        """Acquire a token for `(consumer_id, tier, bucket)`. Waits up to `timeout_s`."""
        cid = str(consumer_id or "unknown")
        deadline = float(self._clock()) + max(0.0, float(timeout_s))
        while True:
            now = float(self._clock())
            with self._lock:
                ok = self._try_acquire_locked(
                    cid, int(tier), str(bucket), bulk_scan=bool(bulk_scan), now=now
                )
                if ok:
                    self._acquired_by_consumer[cid] = self._acquired_by_consumer.get(cid, 0) + 1
                    return True
                if now >= deadline:
                    self._denied_by_consumer[cid] = self._denied_by_consumer.get(cid, 0) + 1
                    return False
            sleep_s = min(0.05, max(0.001, deadline - now))
            self._sleeper(sleep_s)

    def report(
        self,
        consumer_id: str,
        bucket: str,
        status: int | None,
        headers: dict | None = None,
    ) -> None:
        """Feed back HTTP outcome and rate-limit headers into bucket state."""
        cid = str(consumer_id or "unknown")
        now = float(self._clock())
        with self._lock:
            b = self._buckets.get(str(bucket))
            if b is not None:
                b.refill(now)
                rem_raw = _get_ci(headers, "X-RateLimit-Remaining")
                if rem_raw is not None:
                    try:
                        rem_val = float(str(rem_raw).strip())
                        if math.isfinite(rem_val) and rem_val >= 0.0:
                            b.last_remaining = min(1.0, rem_val / max(1.0, b.capacity))
                            b.last_remaining_ts = now
                    except (TypeError, ValueError):
                        pass
                if status == 429:
                    wait = _parse_wait_header(headers, now)
                    b.retry_until = max(b.retry_until, now + max(wait, 0.5))
                    b.tokens = 0.0
                    b.last_remaining = 0.0
                    b.last_remaining_ts = now
            if status == 429:
                self._last_429_ts = now
                self._429s_by_consumer[cid] = self._429s_by_consumer.get(cid, 0) + 1

    def get_cached_balance(self, max_age_s: float = DEFAULT_BALANCE_CACHE_MAX_AGE_S) -> dict | None:
        """Return shared cached balance payload if fresh within `max_age_s`, else None."""
        now = float(self._clock())
        with self._lock:
            if self._cached_balance is None or self._cached_balance_ts is None:
                return None
            if (now - self._cached_balance_ts) > float(max_age_s) + 1e-9:
                return None
            return dict(self._cached_balance)

    def put_cached_balance(self, payload: dict) -> None:
        """Update shared cached balance payload."""
        if not isinstance(payload, dict):
            return
        now = float(self._clock())
        with self._lock:
            self._cached_balance = dict(payload)
            self._cached_balance_ts = now

    def snapshot(self) -> dict[str, Any]:
        now = float(self._clock())
        with self._lock:
            buckets_out = {}
            for name, b in self._buckets.items():
                b.refill(now)
                buckets_out[name] = {
                    "rate": b.rate,
                    "capacity": b.capacity,
                    "tokens": round(b.tokens, 4),
                    "retry_until_in_s": round(max(0.0, b.retry_until - now), 4),
                }
            return {
                "s2_live": self.s2_live,
                "usage_tier": self.usage_tier,
                "used_defaults": self.used_defaults,
                "last_429_age_s": round(now - self._last_429_ts, 4) if self._last_429_ts is not None else None,
                "buckets": buckets_out,
                "acquired_by_consumer": dict(self._acquired_by_consumer),
                "denied_by_consumer": dict(self._denied_by_consumer),
                "429s_by_consumer": dict(self._429s_by_consumer),
            }


class BrokerClient:
    """UNIX-socket JSON-lines client with tier-aware fail-safe.

    If the broker is unreachable:
      * Tier 0 fails OPEN (`acquire` returns True).
      * Tiers 1 and 2 fail CLOSED (`acquire` returns False).
    """

    def __init__(self, socket_path: str, timeout_s: float = 0.5):
        self.socket_path = str(socket_path)
        self.timeout_s = float(timeout_s)

    def _rpc(self, payload: dict) -> dict | None:
        raw = (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.settimeout(self.timeout_s)
            sock.connect(self.socket_path)
            sock.sendall(raw)
            buf = b""
            while b"\n" not in buf:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                buf += chunk
            if not buf:
                return None
            line = buf.split(b"\n", 1)[0]
            resp = json.loads(line.decode("utf-8"))
            return resp if isinstance(resp, dict) else None
        except OSError:
            return None
        except (ValueError, TypeError):
            return None
        finally:
            try:
                sock.close()
            except OSError:
                pass

    def acquire(
        self,
        consumer_id: str,
        tier: int,
        bucket: str,
        timeout_s: float = 0.0,
        *,
        bulk_scan: bool = False,
    ) -> bool:
        resp = self._rpc({
            "op": "acquire",
            "consumer_id": str(consumer_id),
            "tier": int(tier),
            "bucket": str(bucket),
            "timeout_s": float(timeout_s),
            "bulk_scan": bool(bulk_scan),
        })
        if resp is None or "ok" not in resp:
            return int(tier) == 0  # Tier 0 fails OPEN; Tiers 1 & 2 fail CLOSED.
        return bool(resp["ok"])

    def report(
        self,
        consumer_id: str,
        bucket: str,
        status: int | None,
        headers: dict | None = None,
    ) -> None:
        self._rpc({
            "op": "report",
            "consumer_id": str(consumer_id),
            "bucket": str(bucket),
            "status": status,
            "headers": dict(headers) if headers else None,
        })

    def get_cached_balance(self, max_age_s: float = DEFAULT_BALANCE_CACHE_MAX_AGE_S) -> dict | None:
        resp = self._rpc({"op": "get_cached_balance", "max_age_s": float(max_age_s)})
        if resp is None:
            return None
        bal = resp.get("payload")
        return bal if isinstance(bal, dict) else None

    def put_cached_balance(self, payload: dict) -> None:
        self._rpc({"op": "put_cached_balance", "payload": payload})


class _RateBrokerHandler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        broker: KalshiRateBroker = self.server.broker  # type: ignore[attr-defined]
        line = self.rfile.readline()
        if not line:
            return
        try:
            req = json.loads(line.decode("utf-8"))
        except (ValueError, TypeError):
            self.wfile.write(b'{"error":"invalid_json"}\n')
            return
        if not isinstance(req, dict):
            self.wfile.write(b'{"error":"invalid_request"}\n')
            return
        op = req.get("op")
        if op == "acquire":
            ok = broker.acquire(
                str(req.get("consumer_id") or "unknown"),
                int(req.get("tier", 2)),
                str(req.get("bucket") or "read_general"),
                float(req.get("timeout_s") or 0.0),
                bulk_scan=bool(req.get("bulk_scan", False)),
            )
            resp: dict[str, Any] = {"ok": ok}
        elif op == "report":
            broker.report(
                str(req.get("consumer_id") or "unknown"),
                str(req.get("bucket") or "read_general"),
                req.get("status"),
                req.get("headers"),
            )
            resp = {"ok": True}
        elif op == "get_cached_balance":
            resp = {"payload": broker.get_cached_balance(float(req.get("max_age_s", DEFAULT_BALANCE_CACHE_MAX_AGE_S)))}
        elif op == "put_cached_balance":
            broker.put_cached_balance(req.get("payload") or {})
            resp = {"ok": True}
        elif op == "status":
            resp = broker.snapshot()
        else:
            resp = {"error": f"unknown_op:{op}"}
        self.wfile.write((json.dumps(resp, separators=(",", ":")) + "\n").encode("utf-8"))


class RateBrokerServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

    def __init__(self, socket_path: str, broker: KalshiRateBroker):
        self.socket_path = str(socket_path)
        self.broker = broker
        if os.path.exists(self.socket_path):
            os.unlink(self.socket_path)
        super().__init__(self.socket_path, _RateBrokerHandler)

    def server_close(self) -> None:
        super().server_close()
        try:
            if os.path.exists(self.socket_path):
                os.unlink(self.socket_path)
        except OSError:
            pass


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Estate Kalshi REST rate broker daemon")
    p.add_argument("--socket", required=True, help="UNIX domain socket path")
    p.add_argument("--limits-json", required=True, help="Path to GET /account/limits JSON file")
    p.add_argument("--s2-live", dest="s2_live", action="store_true", default=True)
    p.add_argument("--no-s2-live", dest="s2_live", action="store_false")
    args = p.parse_args(argv)

    with open(os.path.expanduser(args.limits_json), encoding="utf-8") as fh:
        limits = json.load(fh)
    broker = KalshiRateBroker(limits, s2_live=args.s2_live)
    server = RateBrokerServer(args.socket, broker)

    def _stop(_signum, _frame):
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
