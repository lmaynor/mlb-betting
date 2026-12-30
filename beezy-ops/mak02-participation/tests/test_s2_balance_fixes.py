"""Tests for OPS-226 S2 balance-lane defect fixes (Dec 29, 2026).

Covers:
  (a) Structured Kalshi 4xx rejections classify final (unsent, reservation
      released, sends_paused unset, subsequent RFQ sends). Also tests note
      truncation <= 400 chars with untruncated event body, and structured 429.
  (b) Ambiguous errors (TimeoutError, 503, 403 HTML body) stay Q_SEND_UNCERTAIN
      and pause sends.
  (c) S2TransportGuard.get_quotes sends user_filter=self, paginates cursor
      responses, enforces 20-page cap, notes 429, and supports
      _venue_quote_lookup returning (True, None) / (True, row).
  (d) Pre-send shard balance check abstains when quoting shard < reserve,
      sends when funded, and sends when balance surface is absent.
"""

from __future__ import annotations

import json
import os
import sys

import pytest

_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_SEND_UNCERTAIN, Q_UNSENT
from mlb.execution.kalshi.client import KalshiAPIError
from s2_config import S2Config
from s2_decide import S2LegInput, S2RFQInput, S2_ABSTAIN, S2_QUOTE
from s2_engine import (
    SEND_REJECTED_FINAL,
    SHARD_BALANCE_ABSTAIN,
    S2Engine,
    S2TransportGuard,
    TERMINAL_REJECT_RATE_LIMIT,
    _final_venue_rejection,
)

NOW = 1798560000.0
TIP = NOW + 3600.0


def _cfg(**kwargs) -> S2Config:
    return S2Config(require_probe_confirmation=False, **kwargs)


def _rfq(rfq_id: str, *, target_cost_dollars: float = 10.0) -> S2RFQInput:
    return S2RFQInput(
        rfq_id,
        "KXMVECROSS-S2",
        (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-29:LAC@IND", 0.70, NOW - 10.0, TIP, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.50, NOW - 10.0, TIP, "pregame", n_books=3),
        ),
        target_cost_dollars=target_cost_dollars,
    )


class _ScriptedTransport:
    def __init__(self, send_exc: BaseException | None = None, balance_resp: dict | None = None, has_request: bool = False):
        self.send_exc = send_exc
        self.balance_resp = balance_resp
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.last_429: KalshiAPIError | None = None
        self.requests: list[tuple[str, str, dict | None]] = []
        if has_request:
            self.request = self._request_impl  # type: ignore[attr-defined]

    def _note_if_429(self, exc: BaseException) -> None:
        if isinstance(exc, KalshiAPIError) and exc.status == 429:
            self.last_429 = exc

    def _request_impl(self, method: str, path: str, params: dict | None = None, body: dict | None = None):
        self.requests.append((method, path, params))
        if method == "GET" and path == "/portfolio/balance":
            return self.balance_resp
        raise AssertionError(f"unexpected request {method} {path}")

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        if self.send_exc is not None:
            exc = self.send_exc
            self._note_if_429(exc)
            raise exc
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"vq-{rfq_id}", 5.0

    def get_quote(self, venue_quote_id: str):
        return {"id": venue_quote_id, "no_contracts_fp": "10.00"}

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono: float | None = None):
        self.confirmed.append((venue_quote_id, rfq_id))


# --- (a) Final venue rejections ---

def test_structured_400_insufficient_balance_is_final_and_next_rfq_sends(tmp_path):
    body = '{"error":{"code":"insufficient_balance","message":"insufficient balance"}}'
    err = KalshiAPIError(400, body, "POST", "/communications/quotes")

    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _ScriptedTransport(send_exc=err)
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        d1 = eng.process_rfq(_rfq("rfq-rej-400"), snapshot_ts=NOW, now=NOW)
        assert d1.action == S2_ABSTAIN
        assert d1.reason == SEND_REJECTED_FINAL == "S2_SEND_REJECTED_FINAL"
        assert d1.arm is None

        q1 = j.get_quote("q:rfq-rej-400")
        assert q1["state"] == Q_UNSENT
        assert "venue_rejected_final:400" in q1["note"]
        assert "insufficient_balance" in q1["note"]
        assert len(q1["note"]) <= 400
        assert j.meta_get("sends_paused") is None
        assert eng.ledger.snapshot(NOW)["concurrent_wc"] == 0.0

        evs = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_send_rejected_final' AND ref = ?",
            ("rfq-rej-400",),
        ).fetchall()
        assert len(evs) == 1
        payload = json.loads(evs[0]["payload_json"])
        assert payload == {
            "quote_id": "q:rfq-rej-400",
            "venue_status": 400,
            "venue_error": body,
            "venue_error_code": "insufficient_balance",
        }

        # Second RFQ with working transport sends cleanly (arm not paused).
        t.send_exc = None
        d2 = eng.process_rfq(_rfq("rfq-ok-after"), snapshot_ts=NOW, now=NOW)
        assert d2.action == S2_QUOTE
        assert len(t.sent) == 1
        assert t.sent[0][0] == "rfq-ok-after"
    finally:
        eng.ledger.close()
        j.close()


def test_final_rejection_truncates_note_but_keeps_full_event_body_and_429_recorded(tmp_path):
    long_msg = "x" * 600
    body = json.dumps({"error": {"code": "rate_limited", "message": long_msg}})
    err = KalshiAPIError(429, body, "POST", "/communications/quotes")
    assert _final_venue_rejection(err) == (429, body)

    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _ScriptedTransport(send_exc=err)
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        d = eng.process_rfq(_rfq("rfq-429"), snapshot_ts=NOW, now=NOW)
        assert d.action == S2_ABSTAIN
        # OPS-226 Build 2 (R3): 429 on POST /communications/quotes classifies TERMINAL_REJECT_RATE_LIMIT.
        assert d.reason == TERMINAL_REJECT_RATE_LIMIT
        assert eng.transport.last_429 is err
        q = j.get_quote("q:rfq-429")
        assert q["state"] == Q_UNSENT
        assert len(q["note"]) == 400
        assert j.meta_get("sends_paused") is None

        ev = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_send_rejected_final' AND ref = ?",
            ("rfq-429",),
        ).fetchone()
        payload = json.loads(ev["payload_json"])
        assert payload["venue_error"] == body
        assert payload["venue_error_code"] == "rate_limited"
    finally:
        eng.ledger.close()
        j.close()


# --- (b) Ambiguous errors stay Q_SEND_UNCERTAIN ---

@pytest.mark.parametrize(
    ("rfq_id", "exc"),
    [
        ("rfq-timeout", TimeoutError("socket timed out")),
        (
            "rfq-503",
            KalshiAPIError(
                503,
                '{"error":{"code":"unavailable","message":"try again"}}',
                "POST",
                "/communications/quotes",
            ),
        ),
        (
            "rfq-403-html",
            KalshiAPIError(
                403,
                "<html><body>Blocked by CDN</body></html>",
                "POST",
                "/communications/quotes",
            ),
        ),
    ],
)
def test_ambiguous_send_errors_stay_uncertain_and_pause_sends(tmp_path, rfq_id, exc):
    j = Journal(str(tmp_path / f"{rfq_id}.sqlite3"))
    t = _ScriptedTransport(send_exc=exc)
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        eng.process_rfq(_rfq(rfq_id), snapshot_ts=NOW, now=NOW)
        q = j.get_quote(f"q:{rfq_id}")
        assert q["state"] == Q_SEND_UNCERTAIN
        assert j.meta_get("sends_paused") == "send_uncertain"
        assert eng.ledger.snapshot(NOW)["concurrent_wc"] > 0.0
    finally:
        eng.ledger.close()
        j.close()


# --- (c) S2TransportGuard.get_quotes pagination, user_filter=self, and lookup ---

class _FakeListClient:
    def __init__(self, handler):
        self._handler = handler
        self.calls: list[tuple[str, str, dict | None]] = []

    def request(self, method: str, path: str, params: dict | None = None):
        self.calls.append((method, path, dict(params) if params is not None else None))
        return self._handler(method, path, params)

    def get_quotes(self, status: str = "open"):
        raise AssertionError("S2TransportGuard.get_quotes must prefer request() over get_quotes()")


class _ClientWrapperTransport:
    def __init__(self, client):
        self.client = client
        self.last_429: KalshiAPIError | None = None

    def _note_if_429(self, exc: BaseException) -> None:
        if isinstance(exc, KalshiAPIError) and exc.status == 429:
            self.last_429 = exc


def test_guard_get_quotes_filters_self_and_paginates():
    pages = [
        {"quotes": [{"id": "q1", "rfq_id": "r1"}], "cursor": "cur-1"},
        {"quotes": [{"id": "q2", "rfq_id": "r2"}]},
    ]
    idx = [0]

    def handler(method, path, params):
        assert method == "GET"
        assert path == "/communications/quotes"
        assert params["user_filter"] == "self"
        assert params["status"] == "open"
        assert params["limit"] == 500
        out = pages[idx[0]]
        idx[0] += 1
        return out

    client = _FakeListClient(handler)
    guard = S2TransportGuard(_ClientWrapperTransport(client), cfg=_cfg(), clock=lambda: NOW)
    rows = guard.get_quotes(status="open")
    assert rows == [{"id": "q1", "rfq_id": "r1"}, {"id": "q2", "rfq_id": "r2"}]
    assert len(client.calls) == 2
    assert "cursor" not in client.calls[0][2]
    assert client.calls[1][2]["cursor"] == "cur-1"


def test_guard_get_quotes_page_cap_raises_runtime_error():
    counter = [0]

    def handler(method, path, params):
        assert params["user_filter"] == "self"
        assert params["status"] == "executed"
        counter[0] += 1
        return {"quotes": [{"id": f"q-{counter[0]}"}], "cursor": f"c-{counter[0]}"}

    client = _FakeListClient(handler)
    guard = S2TransportGuard(_ClientWrapperTransport(client), cfg=_cfg(), clock=lambda: NOW)
    with pytest.raises(RuntimeError, match="20-page cap"):
        guard.get_quotes(status="executed")
    assert counter[0] == 20


def test_guard_get_quotes_notes_429_and_reraises():
    err = KalshiAPIError(429, '{"error":{"code":"rate_limit"}}', "GET", "/communications/quotes")

    def handler(method, path, params):
        raise err

    client = _FakeListClient(handler)
    wrapper = _ClientWrapperTransport(client)
    guard = S2TransportGuard(wrapper, cfg=_cfg(), clock=lambda: NOW)
    with pytest.raises(KalshiAPIError):
        guard.get_quotes(status="open")
    assert wrapper.last_429 is err


def test_venue_quote_lookup_over_guard_absent_and_present(tmp_path):
    target_row = {"id": "vq-hit", "rfq_id": "rfq-hit"}

    def handler(method, path, params):
        if path == "/portfolio/balance":
            return {}
        if path.startswith("/communications/quotes/"):
            return {}
        assert path == "/communications/quotes"
        assert params["user_filter"] == "self"
        if params["status"] == "cancelled":
            return {"quotes": [target_row]}
        return {"quotes": []}

    client = _FakeListClient(handler)
    wrapper = _ClientWrapperTransport(client)
    j = Journal(str(tmp_path / "j.sqlite3"))
    eng = S2Engine(
        j, cfg=_cfg(), transport=wrapper, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        client.calls.clear()
        ok_abs, row_abs = eng._venue_quote_lookup({"venue_quote_id": "vq-miss", "rfq_id": "rfq-miss"})
        assert (ok_abs, row_abs) == (True, None)
        list_calls = [c for c in client.calls if c[1] == "/communications/quotes"]
        statuses = [c[2]["status"] for c in list_calls]
        assert statuses == ["open", "executed", "cancelled", "expired"]
        assert all(c[2]["user_filter"] == "self" for c in list_calls)

        client.calls.clear()
        ok_hit, row_hit = eng._venue_quote_lookup({"venue_quote_id": "vq-hit", "rfq_id": "rfq-hit"})
        assert ok_hit is True
        assert row_hit == {**target_row, "status": "cancelled"}
    finally:
        eng.ledger.close()
        j.close()


# --- (d) Pre-send shard balance check ---

def _balance_payload(shard0: str, shard1: str) -> dict:
    return {
        "balance_dollars": "405.4699",
        "portfolio_value_dollars": "120.0000",
        "balance_breakdown": [
            {"balance": shard0, "exchange_index": 0},
            {"balance": shard1, "exchange_index": 1},
        ],
    }


def test_shard_balance_insufficient_abstains_without_sending(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _ScriptedTransport(balance_resp=_balance_payload("405.4699", "0.0000"), has_request=True)
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        d = eng.process_rfq(_rfq("rfq-shard-empty"), snapshot_ts=NOW, now=NOW)
        assert d.action == S2_ABSTAIN
        assert d.reason == SHARD_BALANCE_ABSTAIN == "S2_ABSTAIN_SHARD_BALANCE"
        assert d.arm is None
        assert t.sent == []

        q = j.get_quote("q:rfq-shard-empty")
        assert q["state"] == Q_UNSENT
        assert "shard_balance_insufficient" in q["note"]
        assert eng.ledger.snapshot(NOW)["concurrent_wc"] == 0.0

        bal_evs = j._c.execute("SELECT payload_json FROM events WHERE kind = 's2_shard_balance'").fetchall()
        assert len(bal_evs) == 1
        bal_payload = json.loads(bal_evs[0]["payload_json"])
        assert bal_payload["exchange_index"] == 1
        assert bal_payload["shard_cash"] == 0.0
        assert bal_payload["balance_dollars"] == "405.4699"
        assert bal_payload["portfolio_value_dollars"] == "120.0000"
        assert len(bal_payload["balance_breakdown"]) == 2

        ab_evs = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_shard_balance_abstain' AND ref = ?",
            ("rfq-shard-empty",),
        ).fetchall()
        assert len(ab_evs) == 1
        ab_payload = json.loads(ab_evs[0]["payload_json"])
        assert ab_payload["quote_id"] == "q:rfq-shard-empty"
        assert ab_payload["shard_cash"] == 0.0
        assert ab_payload["exchange_index"] == 1
        assert ab_payload["reserve"] > 0.0
    finally:
        eng.ledger.close()
        j.close()


def test_shard_balance_funded_sends_and_journals_quoting_shard_cash(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _ScriptedTransport(balance_resp=_balance_payload("405.4699", "50.0000"), has_request=True)
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        d = eng.process_rfq(_rfq("rfq-shard-funded"), snapshot_ts=NOW, now=NOW)
        assert d.action == S2_QUOTE
        assert len(t.sent) == 1
        ev = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_send_freshness_ok' AND ref = ?",
            ("rfq-shard-funded",),
        ).fetchone()
        payload = json.loads(ev["payload_json"])
        assert payload["quoting_shard_cash"] == 50.0
    finally:
        eng.ledger.close()
        j.close()


def test_shard_balance_no_surface_sends_normally(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _ScriptedTransport(has_request=False)
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        assert eng._shard_cash is None
        d = eng.process_rfq(_rfq("rfq-no-bal-surface"), snapshot_ts=NOW, now=NOW)
        assert d.action == S2_QUOTE
        assert len(t.sent) == 1
        ev = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_send_freshness_ok' AND ref = ?",
            ("rfq-no-bal-surface",),
        ).fetchone()
        payload = json.loads(ev["payload_json"])
        assert payload["quoting_shard_cash"] is None
    finally:
        eng.ledger.close()
        j.close()


def test_config_shard_fields_validation():
    cfg = S2Config()
    assert cfg.quoting_exchange_index == 1
    assert cfg.shard_balance_refresh_s == 300.0
    with pytest.raises(ValueError):
        S2Config(quoting_exchange_index=-1)
    with pytest.raises(ValueError):
        S2Config(shard_balance_refresh_s=0.0)
