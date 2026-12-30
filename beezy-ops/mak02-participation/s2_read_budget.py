"""
OPS-226 Build 2: S2 read-budget behavior, header-aware backoff, outage parking,
and REST spend journal (`s2_read_budget.py`).

Shared by `s2_engine.py` and `s2_runner.py`. Keeps OPS-223 / manifest-covered
modules untouched.
"""

from __future__ import annotations

from collections import defaultdict
from email.utils import parsedate_to_datetime
import json
import math
import os
import random
import threading
import time
from typing import Any, Callable

import requests

from mlb.execution.kalshi.client import KalshiAPIError
from mlb.execution.kalshi.rate_broker import BrokerClient

CONSUMER_ID = "ops226_s2"
BROKER_SOCKET_ENV = "KALSHI_RATE_BROKER_SOCKET"

# R1: header-aware read backoff constants
READ_BASE_GENERAL_S = 0.2
READ_BASE_BALANCE_S = 1.2
READ_BACKOFF_CAP_S = 30.0
READ_MAX_RETRIES = 3

# R2: balance freshness bounds & event-driven refresh coalescing
BALANCE_FRESH_IDLE_S = 300.0
BALANCE_FRESH_ACTIVE_S = 60.0
EVENT_REFRESH_MIN_SPACING_S = 1.5
ABSTAIN_STALE_BALANCE = "ABSTAIN_STALE_BALANCE"

# R3: write-path 429 rejection & backoff
TERMINAL_REJECT_RATE_LIMIT = "TERMINAL_REJECT_RATE_LIMIT"
WRITE_429_MIN_BACKOFF_S = 2.0

# R4: PARKED_READ_OUTAGE constants
STATE_PARKED_READ_OUTAGE = "PARKED_READ_OUTAGE"
OUTAGE_PARK_AFTER_S = 300.0       # 5 min continuous read failure
OUTAGE_ALERT_AFTER_S = 900.0      # 15 min parked -> high-severity alert
OUTAGE_PROBE_INTERVAL_S = 60.0    # 60 s recovery heartbeat while parked
OUTAGE_CLEAR_ROUNDS = 2
OUTAGE_CLEAR_MIN_GAP_S = 5.0

# R5: polling trims & hard spacing
BALANCE_POLL_IDLE_S = 120.0
BALANCE_POLL_ACTIVE_S = 30.0
QUOTES_POLL_INTERVAL_S = 15.0
MIN_REST_SPACING_S = 2.0

CONSERVATIVE_ACCOUNT_LIMITS: dict[str, Any] = {
    "tier": "unknown_default",
    "read_limit": 5,
    "write_limit": 5,
    "balance_limit": 1,
    "used_defaults": True,
}


def get_header_ci(headers: dict | None, name: str) -> str | None:
    if not headers:
        return None
    target = name.lower()
    for k, v in headers.items():
        if str(k).lower() == target and v is not None:
            return str(v).strip()
    return None


def parse_retry_after(headers: dict | None, now: float) -> float | None:
    raw = get_header_ci(headers, "Retry-After")
    if raw is None or raw == "":
        return None
    try:
        val = float(raw)
        if math.isfinite(val):
            return max(0.0, val)
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(raw)
        return max(0.0, dt.timestamp() - float(now))
    except (TypeError, ValueError, OverflowError):
        return None


def parse_ratelimit_reset(headers: dict | None, now: float) -> float | None:
    """Parse `X-RateLimit-Reset` defensively as epoch seconds or delta seconds."""
    raw = get_header_ci(headers, "X-RateLimit-Reset")
    if raw is None or raw == "":
        return None
    try:
        val = float(raw)
    except ValueError:
        return None
    if not math.isfinite(val):
        return None
    if val > 1_000_000_000.0:
        return max(0.0, val - float(now))
    return max(0.0, val)


def parse_ratelimit_remaining(headers: dict | None) -> int | None:
    raw = get_header_ci(headers, "X-RateLimit-Remaining")
    if raw is None or raw == "":
        return None
    try:
        val = int(float(raw))
        return val if val >= 0 else None
    except ValueError:
        return None


def endpoint_class_for(method: str, path: str) -> str:
    m = str(method).upper()
    p = str(path or "").split("?", 1)[0]
    if m == "GET":
        if p == "/portfolio/balance":
            return "read_balance"
        if p == "/communications/quotes":
            return "read_quotes_list"
        if p.startswith("/communications/quotes/"):
            return "read_quote"
        if p.startswith("/markets/"):
            return "read_market_status"
        if p == "/portfolio/settlements":
            return "read_settlements"
        if p == "/account/limits":
            return "read_account_limits"
        return "read_general"
    if m == "POST" and p == "/communications/quotes":
        return "write_quote"
    if m == "DELETE" and p.startswith("/communications/quotes/"):
        return "write_cancel"
    if p.endswith("/confirm"):
        return "write_confirm"
    return "write_orders"


def broker_bucket_for(method: str, path: str) -> str:
    m = str(method).upper()
    p = str(path or "").split("?", 1)[0]
    if m == "GET" and p == "/portfolio/balance":
        return "read_balance"
    if m == "GET":
        return "read_general"
    return "write_orders"


def compute_read_backoff(
    attempt: int,
    *,
    endpoint_class: str,
    headers: dict | None = None,
    now: float = 0.0,
    rng: random.Random | None = None,
) -> tuple[float, str]:
    """Compute R1 header-aware read backoff `(delay_s, governed_by)`.

    delay = `Retry-After` if present, else
            uniform(0, min(30s, max(X-RateLimit-Reset wait, base * 2^attempt))).
    """
    ra = parse_retry_after(headers, now)
    if ra is not None:
        return min(READ_BACKOFF_CAP_S, max(0.0, ra)), "Retry-After"

    base = READ_BASE_BALANCE_S if endpoint_class == "read_balance" else READ_BASE_GENERAL_S
    exp_wait = base * (2 ** max(0, int(attempt)))
    reset_wait = parse_ratelimit_reset(headers, now)
    if reset_wait is not None and reset_wait >= exp_wait:
        raw_delay = min(READ_BACKOFF_CAP_S, reset_wait)
        governed = "X-RateLimit-Reset"
    else:
        raw_delay = min(READ_BACKOFF_CAP_S, exp_wait)
        governed = "exponential"
    r = rng if rng is not None else random
    delay = float(r.uniform(0.0, raw_delay))
    return min(READ_BACKOFF_CAP_S, max(0.0, delay)), governed


def compute_write_429_backoff(headers: dict | None, now: float) -> tuple[float, str]:
    """R3 write-path 429 backoff: max(Retry-After, X-RateLimit-Reset, 2 s)."""
    ra = parse_retry_after(headers, now)
    reset = parse_ratelimit_reset(headers, now)
    delay = WRITE_429_MIN_BACKOFF_S
    governed = "min_2s"
    if ra is not None and ra >= delay:
        delay = ra
        governed = "Retry-After"
    if reset is not None and reset >= delay:
        delay = reset
        governed = "X-RateLimit-Reset"
    return min(READ_BACKOFF_CAP_S, delay), governed


def is_retryable_read_error(exc: BaseException) -> bool:
    """True for HTTP 429, 5xx, or transport timeouts/connection errors."""
    if isinstance(exc, KalshiAPIError):
        return exc.status == 429 or (500 <= exc.status < 600)
    return isinstance(exc, (TimeoutError, requests.Timeout, requests.ConnectionError))


def is_hard_auth_error(exc: BaseException) -> bool:
    """True only for terminal auth failures (401, or non-CDN-HTML 403)."""
    if not isinstance(exc, KalshiAPIError):
        return False
    if exc.status == 401:
        return True
    if exc.status == 403:
        body = (exc.body or "")[:2000].lower()
        if "could not be satisfied" in body:
            return False
        return True
    return False


def make_broker_from_env(env: dict | os._Environ[str] | None = None) -> BrokerClient | None:
    src = os.environ if env is None else env
    sock = src.get(BROKER_SOCKET_ENV)
    if sock and str(sock).strip():
        return BrokerClient(str(sock).strip())
    return None


class SpendJournal:
    """Append-only JSONL journal of every Kalshi REST call made on the S2 path."""

    def __init__(self, path: str | None = None, *, consumer_id: str = CONSUMER_ID):
        self.path = path
        self.consumer_id = str(consumer_id)
        self._lock = threading.Lock()
        self.records: list[dict[str, Any]] = []
        if self.path:
            parent = os.path.dirname(os.path.abspath(self.path))
            if parent:
                os.makedirs(parent, exist_ok=True)

    def record(
        self,
        *,
        ts: float,
        endpoint_class: str,
        status: int | str | None,
        headers: dict | None = None,
        latency_ms: float = 0.0,
        consumer_id: str | None = None,
    ) -> dict[str, Any]:
        cid = self.consumer_id if consumer_id is None else str(consumer_id)
        rem = parse_ratelimit_remaining(headers)
        reset_raw = get_header_ci(headers, "X-RateLimit-Reset")
        reset_val: float | str | None = None
        if reset_raw is not None and reset_raw != "":
            try:
                reset_val = float(reset_raw)
            except ValueError:
                reset_val = reset_raw
        ra = parse_retry_after(headers, ts)
        entry = {
            "ts": round(float(ts), 4),
            "consumer_id": cid,
            "endpoint_class": str(endpoint_class),
            "status": status,
            "x_ratelimit_remaining": rem,
            "x_ratelimit_reset": reset_val,
            "retry_after_s": round(ra, 4) if ra is not None else None,
            "latency_ms": round(float(latency_ms), 3),
        }
        with self._lock:
            self.records.append(entry)
            if self.path:
                with open(self.path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(entry, separators=(",", ":")) + "\n")
        return entry


def summarize_spend_journal(source: str | list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate spend journal entries per minute per consumer_id."""
    if isinstance(source, str):
        rows: list[dict[str, Any]] = []
        if os.path.exists(source):
            with open(source, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        rows.append(json.loads(line))
    else:
        rows = list(source)

    buckets: dict[tuple[int, str], dict[str, Any]] = {}
    for row in rows:
        minute_ts = int(float(row["ts"]) // 60) * 60
        cid = str(row.get("consumer_id") or "unknown")
        key = (minute_ts, cid)
        agg = buckets.get(key)
        if agg is None:
            agg = {
                "minute_ts": minute_ts,
                "consumer_id": cid,
                "total_calls": 0,
                "by_endpoint_class": defaultdict(int),
                "by_status": defaultdict(int),
                "min_remaining": None,
            }
            buckets[key] = agg
        agg["total_calls"] += 1
        agg["by_endpoint_class"][str(row.get("endpoint_class") or "unknown")] += 1
        agg["by_status"][str(row.get("status"))] += 1
        rem = row.get("x_ratelimit_remaining")
        if rem is not None and not isinstance(rem, bool):
            rem_int = int(rem)
            if agg["min_remaining"] is None or rem_int < agg["min_remaining"]:
                agg["min_remaining"] = rem_int

    out = []
    for (minute_ts, cid) in sorted(buckets.keys()):
        agg = buckets[(minute_ts, cid)]
        out.append({
            "minute_ts": minute_ts,
            "consumer_id": cid,
            "total_calls": agg["total_calls"],
            "by_endpoint_class": dict(agg["by_endpoint_class"]),
            "by_status": dict(agg["by_status"]),
            "min_remaining": agg["min_remaining"],
        })
    return {"minutes": out, "total_calls": len(rows)}


class ReadOutageTracker:
    """R4 PARKED_READ_OUTAGE state machine (distinct from SEND_UNCERTAIN and killed)."""

    def __init__(
        self,
        *,
        park_after_s: float = OUTAGE_PARK_AFTER_S,
        alert_after_s: float = OUTAGE_ALERT_AFTER_S,
        probe_interval_s: float = OUTAGE_PROBE_INTERVAL_S,
        clear_rounds: int = OUTAGE_CLEAR_ROUNDS,
        clear_min_gap_s: float = OUTAGE_CLEAR_MIN_GAP_S,
    ):
        self.park_after_s = float(park_after_s)
        self.alert_after_s = float(alert_after_s)
        self.probe_interval_s = float(probe_interval_s)
        self.clear_rounds = int(clear_rounds)
        self.clear_min_gap_s = float(clear_min_gap_s)
        self._lock = threading.Lock()

        self.last_success_ts: float | None = None
        self.first_failure_ts: float | None = None
        self.parked: bool = False
        self.parked_since_ts: float | None = None
        self.alert_emitted: bool = False
        self.last_probe_ts: float | None = None
        self.clean_probe_rounds: int = 0
        self.last_clean_probe_ts: float | None = None

    def record_success(self, now: float) -> None:
        ts = float(now)
        with self._lock:
            self.last_success_ts = ts
            self.first_failure_ts = None

    def record_failure(self, now: float) -> bool:
        """Record a read failure; returns True if this call just crossed into parked."""
        ts = float(now)
        with self._lock:
            if self.first_failure_ts is None:
                self.first_failure_ts = ts
            if not self.parked and (ts - self.first_failure_ts) >= self.park_after_s - 1e-9:
                self.parked = True
                self.parked_since_ts = ts
                self.alert_emitted = False
                self.clean_probe_rounds = 0
                self.last_clean_probe_ts = None
                self.last_probe_ts = ts
                return True
            return False

    def check_transitions(self, now: float) -> dict[str, bool]:
        """Evaluate park (5 min) and alert (15 min) thresholds at `now`."""
        ts = float(now)
        entered_park = False
        emit_alert = False
        with self._lock:
            if (
                not self.parked
                and self.first_failure_ts is not None
                and (ts - self.first_failure_ts) >= self.park_after_s - 1e-9
            ):
                self.parked = True
                self.parked_since_ts = ts
                self.alert_emitted = False
                self.clean_probe_rounds = 0
                self.last_clean_probe_ts = None
                self.last_probe_ts = ts
                entered_park = True
            if (
                self.parked
                and not self.alert_emitted
                and self.parked_since_ts is not None
                and (ts - self.parked_since_ts) >= self.alert_after_s - 1e-9
            ):
                self.alert_emitted = True
                emit_alert = True
        return {"entered_park": entered_park, "emit_alert": emit_alert}

    def probe_due(self, now: float) -> bool:
        ts = float(now)
        with self._lock:
            if not self.parked:
                return False
            if self.last_probe_ts is None:
                return True
            return (ts - self.last_probe_ts) >= self.probe_interval_s - 1e-9

    def record_probe_round(self, now: float, *, balance_ok: bool, quotes_ok: bool) -> bool:
        """Record a recovery probe round. Returns True iff parking just self-cleared."""
        ts = float(now)
        with self._lock:
            self.last_probe_ts = ts
            if not self.parked:
                return False
            if not (balance_ok and quotes_ok):
                self.clean_probe_rounds = 0
                self.last_clean_probe_ts = None
                return False
            if self.clean_probe_rounds == 0:
                self.clean_probe_rounds = 1
                self.last_clean_probe_ts = ts
                self.last_success_ts = ts
                return False
            if (
                self.last_clean_probe_ts is not None
                and (ts - self.last_clean_probe_ts) >= self.clear_min_gap_s - 1e-9
            ):
                self.clean_probe_rounds += 1
                self.last_clean_probe_ts = ts
                self.last_success_ts = ts
                if self.clean_probe_rounds >= self.clear_rounds:
                    self.parked = False
                    self.parked_since_ts = None
                    self.first_failure_ts = None
                    self.alert_emitted = False
                    self.clean_probe_rounds = 0
                    self.last_clean_probe_ts = None
                    return True
            return False

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "parked": self.parked,
                "parked_since_ts": self.parked_since_ts,
                "alert_emitted": self.alert_emitted,
                "first_failure_ts": self.first_failure_ts,
                "last_success_ts": self.last_success_ts,
                "clean_probe_rounds": self.clean_probe_rounds,
            }


def execute_read_with_backoff(
    fn: Callable[[], Any],
    *,
    method: str = "GET",
    path: str = "",
    endpoint_class: str | None = None,
    bucket: str | None = None,
    consumer_id: str = CONSUMER_ID,
    max_retries: int = READ_MAX_RETRIES,
    clock: Callable[[], float] = time.time,
    sleeper: Callable[[float], None] = time.sleep,
    rng: random.Random | None = None,
    read_lock: threading.Lock | None = None,
    journal_fn: Callable[[str, str | None, dict, float], None] | None = None,
    spend_journal: SpendJournal | None = None,
    broker: Any = None,
    outage_tracker: ReadOutageTracker | None = None,
    note_429_fn: Callable[[BaseException], None] | None = None,
    update_outage_on_failure: bool = True,
    ref: str | None = None,
) -> Any:
    """Execute an S2 read call with R1 header-aware backoff, spend journaling,
    broker acquisition/reporting (Tier 0 fail-open), and outage tracking.

    Retries up to `max_retries` times on 429, 5xx, or timeout/connection error.
    Never kills, latches, or exits on transient read failure.
    """
    ep_cls = endpoint_class or endpoint_class_for(method, path)
    bkt = bucket or broker_bucket_for(method, path)

    def _run() -> Any:
        for attempt in range(max_retries + 1):
            if broker is not None:
                try:
                    allowed = broker.acquire(consumer_id, 0, bkt, timeout_s=0.0)
                    if not allowed:
                        # Tier 0 fails open if broker denies due to temporary glitch?
                        # Broker itself handles policy; only unreachable returns True in BrokerClient.
                        pass
                except Exception:  # noqa: BLE001 -- Tier 0 fails OPEN
                    pass

            t_start = float(clock())
            try:
                result = fn()
            except Exception as exc:
                t_end = float(clock())
                latency_ms = max(0.0, (t_end - t_start) * 1000.0)
                status = exc.status if isinstance(exc, KalshiAPIError) else type(exc).__name__
                headers = getattr(exc, "headers", None) if isinstance(exc, KalshiAPIError) else None

                if spend_journal is not None:
                    spend_journal.record(
                        ts=t_end,
                        endpoint_class=ep_cls,
                        status=status,
                        headers=headers,
                        latency_ms=latency_ms,
                        consumer_id=consumer_id,
                    )
                if broker is not None:
                    try:
                        broker.report(
                            consumer_id,
                            bkt,
                            exc.status if isinstance(exc, KalshiAPIError) else None,
                            headers,
                        )
                    except Exception:  # noqa: BLE001
                        pass
                if isinstance(exc, KalshiAPIError) and exc.status == 429 and note_429_fn is not None:
                    note_429_fn(exc)

                if is_retryable_read_error(exc) and attempt < max_retries:
                    delay_s, governed_by = compute_read_backoff(
                        attempt,
                        endpoint_class=ep_cls,
                        headers=headers,
                        now=t_end,
                        rng=rng,
                    )
                    if journal_fn is not None:
                        try:
                            journal_fn(
                                "s2_read_retry_backoff",
                                ref,
                                {
                                    "endpoint_class": ep_cls,
                                    "path": path,
                                    "attempt": attempt + 1,
                                    "delay_s": round(delay_s, 4),
                                    "governed_by": governed_by,
                                    "status": status,
                                    "error": repr(exc)[:200],
                                },
                                t_end,
                            )
                        except Exception:  # noqa: BLE001
                            pass
                    if delay_s > 0.0:
                        sleeper(delay_s)
                    continue

                if outage_tracker is not None and update_outage_on_failure and is_retryable_read_error(exc):
                    outage_tracker.record_failure(t_end)
                raise

            t_end = float(clock())
            latency_ms = max(0.0, (t_end - t_start) * 1000.0)
            if spend_journal is not None:
                spend_journal.record(
                    ts=t_end,
                    endpoint_class=ep_cls,
                    status=200,
                    headers=None,
                    latency_ms=latency_ms,
                    consumer_id=consumer_id,
                )
            if broker is not None:
                try:
                    broker.report(consumer_id, bkt, 200, None)
                    if bkt == "read_balance" and isinstance(result, dict):
                        broker.put_cached_balance(result)
                except Exception:  # noqa: BLE001
                    pass
            if outage_tracker is not None:
                outage_tracker.record_success(t_end)
            return result
        raise AssertionError("unreachable")

    if read_lock is not None:
        with read_lock:
            return _run()
    return _run()
