"""Tests for kalshi_transport.KalshiRFQTransport (mock client, no network)."""

from __future__ import annotations

import os
import sys

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from kalshi_transport import KalshiRFQTransport                     # noqa: E402
from mlb.execution.kalshi.client import KalshiAPIError            # noqa: E402
from mlb.execution.kalshi.rfq_client import QuoteInvariantError   # noqa: E402


class FakeClient:
    def __init__(self, response=None, exc=None):
        self.calls: list[tuple] = []
        self._response = {"id": "vq-123"} if response is None else response
        self._exc = exc

    def request(self, method: str, path: str, body=None, **kwargs):
        self.calls.append(("request", method, path, body, kwargs))
        if self._exc is not None:
            raise self._exc
        return self._response

    def delete_quote(self, quote_id: str):
        self.calls.append(("delete_quote", quote_id))
        if self._exc is not None:
            raise self._exc
        return {}

    def confirm_quote(self, quote_id: str, rfq_id: str):
        self.calls.append(("confirm_quote", quote_id, rfq_id))
        if self._exc is not None:
            raise self._exc
        return {}


def test_send_quote_body_shape_no_leg_misses():
    client = FakeClient(response={"id": "q-abc"})
    tr = KalshiRFQTransport(client, rfq_meta=lambda rid: {"allowed_leg_misses": 0})
    qid, ack_ms = tr.send_quote("rfq-1", "0.0000", "0.75")
    assert qid == "q-abc"
    assert ack_ms >= 0.0
    assert len(client.calls) == 1
    kind, method, path, body, _kw = client.calls[0]
    assert kind == "request"
    assert method == "POST"
    assert path == "/communications/quotes"
    assert body == {
        "rfq_id": "rfq-1",
        "yes_bid": "0.0000",
        "no_bid": "0.7500",
        "rest_remainder": False,
        "post_only": False,
    }
    assert "allowed_leg_misses" not in body


def test_send_quote_includes_allowed_leg_misses_when_positive():
    client = FakeClient(response={"id": "q-miss"})
    tr = KalshiRFQTransport(client, rfq_meta=lambda rid: {"allowed_leg_misses": 1})
    qid, ack_ms = tr.send_quote("rfq-miss", "0", "0.823")
    assert qid == "q-miss"
    assert ack_ms >= 0.0
    body = client.calls[0][3]
    assert body["allowed_leg_misses"] == 1
    assert body["rest_remainder"] is False
    assert body["post_only"] is False
    assert body["yes_bid"] == "0.0000"
    assert body["no_bid"] == "0.8230"


def test_send_quote_omits_allowed_leg_misses_when_meta_missing():
    client = FakeClient()
    tr = KalshiRFQTransport(client, rfq_meta=lambda rid: None)
    tr.send_quote("rfq-none", "0.0000", "0.7000")
    assert "allowed_leg_misses" not in client.calls[0][3]


def test_send_quote_rejects_invalid_prices_before_client_call():
    client = FakeClient()
    tr = KalshiRFQTransport(client)
    with pytest.raises(QuoteInvariantError):
        tr.send_quote("rfq-bad1", "0.0000", "0.0000")
    with pytest.raises(QuoteInvariantError):
        tr.send_quote("rfq-bad2", "0.5500", "0.5000")
    assert client.calls == []


def test_delete_and_confirm_delegate_correctly():
    client = FakeClient()
    tr = KalshiRFQTransport(client)
    tr.delete_quote("vq-9")
    tr.confirm_quote("vq-9", "rfq-9")
    assert client.calls == [
        ("delete_quote", "vq-9"),
        ("confirm_quote", "vq-9", "rfq-9"),
    ]


def test_send_quote_propagates_429_and_records_last_429():
    err = KalshiAPIError(429, "rate limited", "POST", "/communications/quotes")
    client = FakeClient(exc=err)
    tr = KalshiRFQTransport(client)
    with pytest.raises(KalshiAPIError) as exc_info:
        tr.send_quote("rfq-429", "0.0000", "0.7500")
    assert exc_info.value is err
    assert tr.last_429 is err
    assert len(client.calls) == 1
