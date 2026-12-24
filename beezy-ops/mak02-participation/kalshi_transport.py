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
import time
from typing import Callable

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from mlb.execution.kalshi.client import KalshiAPIError, KalshiClient  # noqa: E402
from mlb.execution.kalshi.rfq_client import validate_quote_prices     # noqa: E402


class KalshiRFQTransport:
    """Adapter implementing the frozen Engine's Transport protocol over a Kalshi RFQ client."""

    def __init__(self, client, rfq_meta: Callable[[str], dict | None] | None = None):
        self.client = client
        self._rfq_meta = rfq_meta
        self.last_429: KalshiAPIError | None = None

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
        if isinstance(exc, KalshiAPIError) and exc.status == 429:
            self.last_429 = exc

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
