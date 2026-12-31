"""
mak02-participation/kalshi_transport.py -- Kalshi venue transport for the frozen Engine.

Implements the frozen `engine.Transport` protocol by delegating to the existing
`mlb.execution.kalshi.rfq_client` clients (never modifying them).

Verified Kalshi wire facts (docs.kalshi.com, 2026-12-24):
  * POST /trade-api/v2/communications/quotes
    body = {rfq_id, yes_bid, no_bid, rest_remainder, post_only[, allowed_leg_misses]}
    - rest_remainder is always False (one-contract full-size responses have no remainder).
    - post_only is always False.
    - allowed_leg_misses is REQUIRED iff the RFQ's allowed_leg_misses > 0 (must match).
    - Response: 201 {"id": "<quote uuid>"}.
  * DELETE /trade-api/v2/communications/quotes/{quote_id}
  * PUT /trade-api/v2/communications/rfqs/{rfq_id}/quotes/{quote_id}/confirm -> 204
    (3 s HVM window on combo markets; fast path, no retries).

A Kalshi 429 is a hard stop: never retry-loop around it. This transport passes
`max_retries=0` when talking to a real `KalshiClient`, records any 429 exception on
`self.last_429`, and propagates all exceptions untouched to the frozen Engine.
"""

from __future__ import annotations

import os
import sys
import threading
import time
from datetime import timezone
from email.utils import parsedate_to_datetime
from typing import Callable

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from mlb.execution.kalshi.client import KalshiAPIError, KalshiClient  # noqa: E402
from mlb.execution.kalshi.rfq_client import validate_quote_prices     # noqa: E402


def parse_http_date(value) -> float | None:
    """Parse an HTTP Date header value into UTC epoch seconds, or None on failure."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = parsedate_to_datetime(value)
        if dt is None:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return float(dt.timestamp())
    except (TypeError, ValueError, OverflowError, OSError):
        return None


class ServerClockTracker:
    """Thread-safe tracker for the latest observed (server_ts - local_ts) offset in seconds."""

    def __init__(self):
        self._lock = threading.Lock()
        self._offset_s: float | None = None
        self._ts: float | None = None

    def note_offset(self, offset_s: float, ts: float | None = None) -> None:
        when = time.time() if ts is None else float(ts)
        with self._lock:
            self._offset_s = float(offset_s)
            self._ts = when

    def note_date_header(self, date_value, *, mid_ts: float) -> float | None:
        server_ts = parse_http_date(date_value)
        if server_ts is None:
            return None
        offset = server_ts - float(mid_ts)
        self.note_offset(offset, ts=mid_ts)
        return offset

    def latest(self) -> float | None:
        with self._lock:
            return self._offset_s

    def latest_ts(self) -> float | None:
        with self._lock:
            return self._ts


def measure_server_clock_offset(client) -> float | None:
    """Probe unauthenticated /exchange/status and return (server_ts - mid_ts), or None."""
    try:
        session = getattr(client, "_s", None)
        base_url = getattr(client, "base_url", None)
        if session is None or not base_url:
            return None
        t0 = time.time()
        resp = session.get(base_url + "/exchange/status", timeout=5.0)
        t1 = time.time()
        headers = getattr(resp, "headers", None)
        if headers is None:
            return None
        date_val = headers.get("Date") or headers.get("date")
        if date_val is None and hasattr(headers, "items"):
            for k, v in headers.items():
                if isinstance(k, str) and k.lower() == "date":
                    date_val = v
                    break
        server_ts = parse_http_date(date_val)
        if server_ts is None:
            return None
        return server_ts - (t0 + t1) / 2.0
    except Exception:
        return None


class KalshiRFQTransport:
    """Adapter implementing the frozen Engine's Transport protocol over a Kalshi RFQ client."""

    def __init__(self, client, rfq_meta: Callable[[str], dict | None] | None = None):
        self.client = client
        self._rfq_meta = rfq_meta
        self.last_429: KalshiAPIError | None = None
        self.clock_tracker = ServerClockTracker()

    def _allowed_leg_misses(self, rfq_id: str) -> int:
        if self._rfq_meta is None:
            return 0
        meta = self._rfq_meta(rfq_id)
        if not meta:
            return 0
        raw = meta.get("allowed_leg_misses")
        if raw is None:
            return 0
        try:
            val = int(raw)
        except (TypeError, ValueError):
            return 0
        return val if val > 0 else 0

    def _note_if_429(self, exc: BaseException) -> None:
        if isinstance(exc, KalshiAPIError):
            if exc.status == 429:
                self.last_429 = exc
            try:
                headers = getattr(exc, "headers", None)
                if isinstance(headers, dict):
                    date_val = headers.get("Date") or headers.get("date")
                    if date_val is None:
                        for k, v in headers.items():
                            if isinstance(k, str) and k.lower() == "date":
                                date_val = v
                                break
                    if date_val is not None:
                        self.clock_tracker.note_date_header(date_val, mid_ts=time.time())
            except Exception:
                pass

    def clock_offset_s(self) -> float | None:
        return self.clock_tracker.latest()

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str) -> tuple[str, float]:
        """Validate prices, POST /communications/quotes, return (venue_quote_id, ack_ms).
        Exceptions propagate untouched so the frozen Engine handles ambiguity."""
        y, n = validate_quote_prices(yes_bid, no_bid)
        body: dict = {
            "rfq_id": rfq_id,
            "yes_bid": y,
            "no_bid": n,
            "rest_remainder": False,
            "post_only": False,
        }
        alm = self._allowed_leg_misses(rfq_id)
        if alm > 0:
            body["allowed_leg_misses"] = alm

        t0 = time.perf_counter()
        try:
            if isinstance(self.client, KalshiClient):
                resp = self.client.request("POST", "/communications/quotes", body=body, max_retries=0)
            else:
                resp = self.client.request("POST", "/communications/quotes", body=body)
        except Exception as exc:
            self._note_if_429(exc)
            raise
        ack_ms = (time.perf_counter() - t0) * 1000.0
        venue_quote_id = str(resp["id"])
        return venue_quote_id, ack_ms

    def delete_quote(self, venue_quote_id: str):
        try:
            return self.client.delete_quote(venue_quote_id)
        except Exception as exc:
            self._note_if_429(exc)
            raise

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        try:
            return self.client.confirm_quote(venue_quote_id, rfq_id)
        except Exception as exc:
            self._note_if_429(exc)
            raise
