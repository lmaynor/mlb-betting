"""Tests for mlb.execution.prophetx.client read endpoints.

Covers the Dec 14, 2026 fix: `get_order_history` must always supply the
venue's required date range (a bare call used to fail live with HTTP 400
`missing_date_range`), plus the `get_order` read-back method owed since the
Dec 13, 2026 production lifecycle test. All tests run on a fake session; the
history payload mirrors the envelope and row shape observed live on
production (Dec 14, 2026 read-back of the Dec 13 lifecycle order).
"""

from __future__ import annotations

import json
import time

import pytest

from mlb.execution.prophetx.client import ProphetXClient

# Row shape as returned by production get_order_history / get_order on
# Dec 14, 2026 for the Dec 13 lifecycle test order (identifiers kept: they
# are the lane's own test order, already recorded in the lifecycle report).
ORDER_ROW = {
    "aggregator_id": "",
    "created_at": "2026-12-13T18:24:14Z",
    "external_id": "beezy-lifecycle-20261213-001",
    "fee": 0,
    "filled_quantity": 0,
    "market_id": 219,
    "matching_status": "unmatched",
    "open_quantity": 0,
    "order_id": "partner_4958e256-5474-4abb-8957-e1321cb5fa9d",
    "original_quantity": 5,
    "outcome_id": 4,
    "price": -150,
    "profit": 0,
    "quantity": 0,
    "settled_at": None,
    "sport_event_id": 1700060542,
    "status": "canceled",
    "strike": 0,
    "strike_id": "513178b341cf687dd877d4e36c38ee97",
    "updated_at": "2026-12-13T18:24:40Z",
    "winning_status": "tbd",
}

HISTORY_PAYLOAD = {
    "data": {"orders": [ORDER_ROW], "next_cursor": None},
    "last_synced_at": "2026-12-14T22:07:40.101517Z",
}


class _FakeResp:
    def __init__(self, status_code: int, payload=None, text: str = ""):
        self.status_code = status_code
        self._payload = payload
        self.text = text or (json.dumps(payload) if payload is not None else "")
        self.content = b"" if payload is None and not text else self.text.encode("utf-8")

    def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, handler):
        self.handler = handler
        self.headers: dict[str, str] = {}
        self.calls: list[dict] = []

    def request(self, method: str, url: str, params=None, json=None, headers=None, timeout=None):
        call = {
            "method": method,
            "url": url,
            "params": params,
            "json": json,
            "headers": dict(headers or {}),
            "timeout": timeout,
        }
        self.calls.append(call)
        return self.handler(call)


def _handler(call):
    url = call["url"]
    if url.endswith("/auth/login"):
        return _FakeResp(200, {"data": {"access_token": "tok"}})
    if url.endswith("/v4/mm/get_order_history"):
        return _FakeResp(200, HISTORY_PAYLOAD)
    if "/v4/mm/get_order/" in url:
        return _FakeResp(200, {"data": ORDER_ROW, "last_synced_at": "2026-12-14T22:07:40.101517Z"})
    raise AssertionError(f"unexpected URL {url}")


def _client(session) -> ProphetXClient:
    return ProphetXClient(
        "k", "s", environment="production-readonly", session=session, pace_s=0.0, env={}
    )


def _history_calls(session) -> list[dict]:
    return [c for c in session.calls if c["url"].endswith("/v4/mm/get_order_history")]


def test_bare_get_order_history_supplies_default_date_range():
    session = _FakeSession(_handler)
    client = _client(session)

    before = int(time.time())
    rows = client.get_order_history()
    after = int(time.time())

    assert rows == [ORDER_ROW]
    calls = _history_calls(session)
    assert len(calls) == 1
    params = calls[0]["params"]
    assert params is not None
    # The venue's required range is always present on a bare call.
    assert params["limit"] == 1000
    assert params["to"] - params["from"] == 59 * 86400
    assert before <= params["to"] <= after


def test_get_order_history_overrides_are_passed_through():
    session = _FakeSession(_handler)
    client = _client(session)

    rows = client.get_order_history(from_ts=1760000000, to_ts=1760100000, limit=25)

    assert rows == [ORDER_ROW]
    params = _history_calls(session)[0]["params"]
    assert params == {"from": 1760000000, "to": 1760100000, "limit": 25}


def test_get_order_history_days_window_anchors_on_to_ts():
    session = _FakeSession(_handler)
    client = _client(session)

    client.get_order_history(days=7, to_ts=1760100000)

    params = _history_calls(session)[0]["params"]
    assert params["to"] == 1760100000
    assert params["from"] == 1760100000 - 7 * 86400


def test_get_order_history_rejects_span_over_60_days_without_network():
    session = _FakeSession(_handler)
    client = _client(session)

    with pytest.raises(ValueError):
        client.get_order_history(from_ts=1760000000, to_ts=1760000000 + 61 * 86400)

    assert _history_calls(session) == []


def test_get_order_returns_unwrapped_order():
    session = _FakeSession(_handler)
    client = _client(session)

    order = client.get_order(ORDER_ROW["order_id"])

    assert order == ORDER_ROW
    get_calls = [c for c in session.calls if "/v4/mm/get_order/" in c["url"]]
    assert len(get_calls) == 1
    assert get_calls[0]["url"].endswith(f"/v4/mm/get_order/{ORDER_ROW['order_id']}")
    assert get_calls[0]["method"] == "GET"
