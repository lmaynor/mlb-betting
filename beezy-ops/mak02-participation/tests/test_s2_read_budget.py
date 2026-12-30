"""Acceptance & unit tests for OPS-226 Build 2 S2 read-budget behavior.

Covers:
  * Case 2.1: transient read 429 then 503 with Retry-After / X-RateLimit-Reset
    headers -> header-aware backoff journaled, zero runner exits/kills,
    self-recovery on the first 200.
  * Case 2.2: sustained 6-minute read outage -> park at 300 s, resting quotes
    cancelled via Write bucket (with backoff), probes at 60 s, 15-min alert,
    single 200 does NOT clear, two consecutive clean rounds (>=5 s apart) DO
    clear, pre-existing SEND_UNCERTAIN latch untouched throughout.
  * Case 2.3: write-path 429 on POST /communications/quotes releases reservation
    and classifies TERMINAL_REJECT_RATE_LIMIT with no latch, while a socket
    timeout on the same call latches SEND_UNCERTAIN and later self-clears via
    a scoped 200 lookup. Also verifies confirm lane isolation.
  * Balance freshness bounds (300 s idle / 60 s active, effective_free_cash,
    event-driven refresh coalesced >=1.5 s, ABSTAIN_STALE_BALANCE).
  * Hard-stop audit (R7): static proof that no read-failure path calls kill.
  * Account limits boot query, polling trims, and SpendJournal summarization.
"""

from __future__ import annotations

import json
import os
import random
import re
import sys
import threading
import time
from types import SimpleNamespace

import pytest

_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from engine import ENABLE_ENV_FLAG
from journal import (
    Journal,
    Q_CANCEL_PENDING,
    Q_SEND_UNCERTAIN,
    Q_SENT,
    Q_UNSENT,
)
from mlb.execution.kalshi.client import KalshiAPIError, KalshiClient
from s2_config import S2Config
from s2_decide import S2LegInput, S2RFQInput, S2_ABSTAIN, S2_QUOTE
from s2_engine import (
    ABSTAIN_STALE_BALANCE,
    SEND_REJECTED_FINAL,
    SHARD_BALANCE_ABSTAIN,
    STATE_PARKED_READ_OUTAGE,
    TERMINAL_REJECT_RATE_LIMIT,
    S2Engine,
    S2TransportGuard,
)
from s2_read_budget import (
    CONSUMER_ID,
    ReadOutageTracker,
    SpendJournal,
    compute_read_backoff,
    parse_ratelimit_reset,
    summarize_spend_journal,
)
from s2_runner import S2Runner, run_s2_loop

NOW = 1798560000.0
TIP = NOW + 3600.0


class _FakeClock:
    def __init__(self, start: float = NOW):
        self.t = float(start)

    def __call__(self) -> float:
        return self.t

    def advance(self, delta: float) -> float:
        self.t += float(delta)
        return self.t


def _cfg(**kwargs) -> S2Config:
    return S2Config(require_probe_confirmation=False, **kwargs)


def _rfq(rfq_id: str, now: float = NOW, *, target_cost_dollars: float = 10.0) -> S2RFQInput:
    return S2RFQInput(
        rfq_id,
        "KXMVECROSS-S2",
        (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-29:LAC@IND", 0.70, now - 10.0, TIP, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.50, now - 10.0, TIP, "pregame", n_books=3),
        ),
        target_cost_dollars=target_cost_dollars,
    )


def _balance_payload(shard1: str = "100.0000") -> dict:
    return {
        "balance_dollars": shard1,
        "portfolio_value_dollars": "0.0000",
        "balance_breakdown": [
            {"balance": "50.0000", "exchange_index": 0},
            {"balance": shard1, "exchange_index": 1},
        ],
    }


class _ScriptedClient:
    def __init__(self, handler):
        self._handler = handler
        self.calls: list[tuple[str, str, dict | None]] = []

    def request(self, method: str, path: str, params: dict | None = None, body: dict | None = None):
        self.calls.append((method, path, dict(params) if params is not None else None))
        return self._handler(method, path, params, body)


class _ScriptedTransport:
    def __init__(
        self,
        *,
        client=None,
        send_handler=None,
        delete_handler=None,
        confirm_handler=None,
        get_quote_handler=None,
        settlements_handler=None,
    ):
        self.client = client
        self._send_handler = send_handler
        self._delete_handler = delete_handler
        self._confirm_handler = confirm_handler
        self._get_quote_handler = get_quote_handler
        self._settlements_handler = settlements_handler
        self.last_429: KalshiAPIError | None = None
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []

    def _note_if_429(self, exc: BaseException) -> None:
        if isinstance(exc, KalshiAPIError) and exc.status == 429:
            self.last_429 = exc

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        if self._send_handler is not None:
            try:
                return self._send_handler(rfq_id, yes_bid, no_bid)
            except Exception as exc:
                self._note_if_429(exc)
                raise
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"vq-{rfq_id}", 5.0

    def delete_quote(self, vid: str):
        self.deleted.append(vid)
        if self._delete_handler is not None:
            return self._delete_handler(vid)
        return {"ok": True}

    def confirm_quote(self, vid: str, rid: str):
        self.confirmed.append((vid, rid))
        if self._confirm_handler is not None:
            return self._confirm_handler(vid, rid)
        return {"ok": True}

    def get_quote(self, vid: str):
        if self._get_quote_handler is not None:
            return self._get_quote_handler(vid)
        return {"id": vid, "no_contracts_fp": "10.00"}

    def get_settlements(self):
        if self._settlements_handler is not None:
            return self._settlements_handler()
        return []


def _make_runner(tmp_path, transport, clock, *, sleeps: list[float] | None = None, spend_journal=None):
    j = Journal(str(tmp_path / "j.sqlite3"))
    sleeper = (lambda s: sleeps.append(s)) if sleeps is not None else (lambda _s: None)
    eng = S2Engine(
        j,
        cfg=_cfg(),
        transport=transport,
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
        clock=clock,
        mono_clock=clock,
        sleeper=sleeper,
        rng=random.Random(7),
        spend_journal=spend_journal,
        state_dir=str(tmp_path),
    )
    runner = S2Runner(
        engine=eng,
        journal=j,
        tape=None,
        espn_state=lambda: None,
        client=transport.client,
        transport=transport,
        s2_cfg=_cfg(),
        clock=clock,
        mono_clock=clock,
        prop_serving_dir=str(tmp_path / "no_props"),
        parlay_client=None,
    )
    return runner, eng, j


# ---- Case 2.1 -------------------------------------------------------------------

def test_kalshi_api_error_headers_backward_compatible():
    e1 = KalshiAPIError(429, "rate limited", "GET", "/portfolio/balance")
    assert e1.status == 429
    assert e1.headers == {}

    e2 = KalshiAPIError(
        429,
        "rate limited",
        "GET",
        "/portfolio/balance",
        headers={"Retry-After": "3", "X-RateLimit-Reset": "1798560005"},
    )
    assert e2.headers["Retry-After"] == "3"

    # Also verify KalshiClient.request populates headers at raise site.
    class _FakeResp:
        status_code = 429
        text = '{"error":{"code":"rate_limit"}}'
        headers = {"Retry-After": "4", "X-RateLimit-Remaining": "0"}
        content = b'{}'

    class _FakeSess:
        headers: dict = {}

        def request(self, *args, **kwargs):
            return _FakeResp()

    cli = KalshiClient("demo", None, None, session=_FakeSess())
    with pytest.raises(KalshiAPIError) as exc_info:
        cli.request("GET", "/exchange/status", auth=False, max_retries=0)
    assert exc_info.value.headers["Retry-After"] == "4"
    assert exc_info.value.headers["X-RateLimit-Remaining"] == "0"


def test_case_2_1_transient_read_429_then_503_recovers_with_backoff(tmp_path):
    """Case 2.1: transient read 429 then 503 with Retry-After / X-RateLimit-Reset
    headers -> header-aware backoff journaled, zero runner exits/kills,
    self-recovery on the first 200.
    """
    clock = _FakeClock(NOW)
    sleeps: list[float] = []
    attempts = {"balance": 0, "settlements": 0}

    def handler(method, path, params, body):
        if path == "/portfolio/balance":
            attempts["balance"] += 1
            if attempts["balance"] == 1:
                raise KalshiAPIError(
                    429, "too many", "GET", path, headers={"Retry-After": "2.5"}
                )
            if attempts["balance"] == 2:
                raise KalshiAPIError(
                    503,
                    "unavailable",
                    "GET",
                    path,
                    headers={"X-RateLimit-Reset": str(int(clock() + 4))},
                )
            return _balance_payload("88.0000")
        if path == "/account/limits":
            return {"tier": "advanced", "read_limit": 20, "write_limit": 10}
        return {}

    def settlements_handler():
        attempts["settlements"] += 1
        if attempts["settlements"] == 1:
            raise KalshiAPIError(429, "slow down", "GET", "/portfolio/settlements", headers={"Retry-After": "1"})
        return []

    spend = SpendJournal(str(tmp_path / "spend.jsonl"))
    client = _ScriptedClient(handler)
    transport = _ScriptedTransport(client=client, settlements_handler=settlements_handler)
    runner, eng, j = _make_runner(tmp_path, transport, clock, sleeps=sleeps, spend_journal=spend)
    try:
        # Boot balance read already hit 429 -> 503 -> 200 and recovered!
        assert attempts["balance"] == 3
        assert eng._shard_cash == 88.0
        assert j.killed is False

        retry_evs = [
            json.loads(r["payload_json"])
            for r in j._c.execute("SELECT payload_json FROM events WHERE kind = 's2_read_retry_backoff'").fetchall()
        ]
        assert len(retry_evs) == 2
        assert retry_evs[0]["endpoint_class"] == "read_balance"
        assert retry_evs[0]["attempt"] == 1
        assert retry_evs[0]["governed_by"] == "Retry-After"
        assert retry_evs[0]["delay_s"] == pytest.approx(2.5)
        assert retry_evs[1]["endpoint_class"] == "read_balance"
        assert retry_evs[1]["attempt"] == 2
        assert retry_evs[1]["governed_by"] == "X-RateLimit-Reset"
        assert 0.0 <= retry_evs[1]["delay_s"] <= 4.0
        assert len(sleeps) == 2
        assert sleeps[0] == pytest.approx(2.5)
        assert round(sleeps[1], 4) == pytest.approx(retry_evs[1]["delay_s"])

        # _check_429 must NOT raise RateLimitStop or kill on S2!
        runner._check_429()
        assert j.killed is False

        # run_s2_loop completes with exit code 0 and zero kills.
        rc = run_s2_loop(
            runner,
            clock=clock,
            max_iterations=2,
            close_stores_on_exit=False,
            run_startup_recovery=False,
            force_due_on_start=True,
        )
        assert rc == 0
        assert j.killed is False

        # Settlement sweep with open position also recovers from 429 without raising RateLimitStop.
        j.record_decision(
            SimpleNamespace(
                action=S2_QUOTE, reason="ok", rfq_id="rfq-s1", band="primary",
                arm="live", fair_no=0.75, quote_price=0.70, tick_delta=5,
                component_games=("nba:2026-12-29:LAC@IND",), component_id="c1",
                event_date="2026-12-29", resolved_quantity=None,
            ),
            [],
            NOW,
        )
        j.persist_intent(
            quote_id="q:1", decision_id="dec:rfq-s1", rfq_id="rfq-s1",
            price=0.70, quantity=5.0, reserved_fee=0.05, reserved_exposure=3.55,
            band="primary", component_id="c1", event_date="2026-12-29",
            fair_at_submission=0.75, ts=NOW,
        )
        j.record_execution(
            execution_id="ex:1", quote_id="q:1", venue_execution_id="vx:1",
            side="no", price=0.70, quantity=5.0, fee_actual=0.05, ts=NOW,
        )
        runner.settlement_sweep(clock())
        assert attempts["settlements"] == 2
        assert j.killed is False

        # Defensive delta X-RateLimit-Reset parsing check
        assert parse_ratelimit_reset({"X-RateLimit-Reset": "3.5"}, NOW) == pytest.approx(3.5)
        assert parse_ratelimit_reset({"X-RateLimit-Reset": str(NOW + 7.0)}, NOW) == pytest.approx(7.0)
    finally:
        eng.ledger.close()
        j.close()


# ---- Case 2.2 -------------------------------------------------------------------

def test_case_2_2_sustained_6min_read_outage_parks_cancels_and_clears(tmp_path):
    """Case 2.2: sustained 6-minute read outage -> park at 300 s, resting quotes
    cancelled via Write bucket (with backoff), probes at 60 s, a single 200 does
    NOT clear, two consecutive clean rounds (>=5 s apart) DO clear, and a
    pre-existing SEND_UNCERTAIN latch is untouched throughout.
    """
    clock = _FakeClock(NOW)
    sleeps: list[float] = []
    mode = {"healthy": True}
    cancel_attempts = {"n": 0}

    def handler(method, path, params, body):
        if not mode["healthy"]:
            raise KalshiAPIError(503, "venue down", method, path, headers={"Retry-After": "0.1"})
        if path == "/portfolio/balance":
            return _balance_payload("100.0000")
        if path == "/communications/quotes":
            return {"quotes": []}
        if path == "/account/limits":
            return {"tier": "advanced", "read_limit": 20, "write_limit": 10}
        return {}

    def delete_handler(vid):
        cancel_attempts["n"] += 1
        if cancel_attempts["n"] == 1:
            raise KalshiAPIError(429, "cancel throttled", "DELETE", f"/communications/quotes/{vid}", headers={"Retry-After": "0.5"})
        return {"ok": True}

    client = _ScriptedClient(handler)
    transport = _ScriptedTransport(client=client, delete_handler=delete_handler)
    runner, eng, j = _make_runner(tmp_path, transport, clock, sleeps=sleeps)
    try:
        # Place a resting quote and a pre-existing SEND_UNCERTAIN latch.
        j.record_decision(
            SimpleNamespace(
                action=S2_QUOTE, reason="ok", rfq_id="rfq-rest", band="primary",
                arm="live", fair_no=0.65, quote_price=0.60, tick_delta=5,
                component_games=("nba:2026-12-29:LAC@IND",), component_id="c1",
                event_date="2026-12-29", resolved_quantity=None,
            ),
            [],
            NOW,
        )
        j.persist_intent(
            quote_id="q:rfq-rest",
            decision_id="dec:rfq-rest",
            rfq_id="rfq-rest",
            price=0.60,
            quantity=10.0,
            reserved_fee=0.1,
            reserved_exposure=6.1,
            band="primary",
            component_id="c1",
            event_date="2026-12-29",
            fair_at_submission=0.65,
            ts=NOW,
        )
        j.mark_sent("q:rfq-rest", "vq-rest", NOW)
        j.meta_set("sends_paused", "send_uncertain")

        # Begin sustained 6-minute outage.
        mode["healthy"] = False
        assert eng.transport.get_portfolio_balance() is None
        assert runner.outage_tracker.parked is False

        # At +299s: not yet parked.
        clock.advance(299.0)
        runner.check_read_outage(clock())
        assert runner.outage_tracker.parked is False

        # At +300s (5 min): parks, cancels resting quote with backoff over Write bucket.
        clock.advance(1.0)
        tr = runner.check_read_outage(clock())
        assert tr["entered_park"] is True
        assert runner.outage_tracker.parked is True
        assert j.killed is False
        assert runner.status_payload(clock())["state"] == STATE_PARKED_READ_OUTAGE
        assert cancel_attempts["n"] == 2  # retried 429 on cancel with header-aware backoff
        assert j.get_quote("q:rfq-rest")["state"] == Q_CANCEL_PENDING
        assert j.meta_get("sends_paused") == "send_uncertain"

        # New evaluations/sends are stopped while parked.
        assert runner.handle_event("rfq_created", {"id": "rfq-blocked"}, received_ts=clock()) is None
        d_parked = eng.process_rfq(_rfq("rfq-blocked-eng", clock()), snapshot_ts=clock(), now=clock())
        assert d_parked.action == S2_ABSTAIN
        assert d_parked.reason == STATE_PARKED_READ_OUTAGE

        # At +360s (6 min total, 60 s parked): probe due; still failing -> stays parked.
        clock.advance(60.0)
        assert runner.outage_tracker.probe_due(clock()) is True
        p0 = runner.run_outage_probe(clock())
        assert p0["balance_ok"] is False and p0["quotes_ok"] is False
        assert p0["cleared"] is False
        assert runner.outage_tracker.parked is True

        # At 15 min parked: emits s2_read_outage_alert + alert file without exiting.
        clock.advance(840.0)
        tr_alert = runner.check_read_outage(clock())
        assert tr_alert["emit_alert"] is True
        assert runner.status_payload(clock())["read_outage_alert"] is True
        assert os.path.exists(tmp_path / "s2_read_outage_alert.json")
        assert j.killed is False

        # First clean probe round (both 200) -> does NOT clear!
        mode["healthy"] = True
        clock.advance(60.0)
        p1 = runner.run_outage_probe(clock())
        assert p1["balance_ok"] is True and p1["quotes_ok"] is True
        assert p1["cleared"] is False
        assert runner.outage_tracker.parked is True
        assert p1["clean_probe_rounds"] == 1

        # Clean round too soon (<5 s apart) -> does NOT clear!
        clock.advance(2.0)
        p_soon = runner.run_outage_probe(clock())
        assert p_soon["cleared"] is False
        assert runner.outage_tracker.parked is True

        # Second clean probe round >=5 s after first -> DOES clear!
        clock.advance(4.0)
        p2 = runner.run_outage_probe(clock())
        assert p2["balance_ok"] is True and p2["quotes_ok"] is True
        assert p2["cleared"] is True
        assert runner.outage_tracker.parked is False
        assert j.killed is False
        # Pre-existing SEND_UNCERTAIN latch is UNTOUCHED throughout!
        assert j.meta_get("sends_paused") == "send_uncertain"

        cleared_evs = j._c.execute("SELECT 1 FROM events WHERE kind = 's2_read_outage_cleared'").fetchall()
        assert len(cleared_evs) == 1
    finally:
        eng.ledger.close()
        j.close()


# ---- Case 2.3 -------------------------------------------------------------------

def test_case_2_3_write_429_terminal_no_latch_vs_timeout_latches_and_clears(tmp_path):
    """Case 2.3: write-path 429 on POST /communications/quotes releases the
    reservation and classifies TERMINAL_REJECT_RATE_LIMIT with no latch, while
    a socket timeout on the same call latches SEND_UNCERTAIN and later
    self-clears via a scoped 200 lookup.
    """
    clock = _FakeClock(NOW)
    mode = {"send": "429", "quotes_open": []}

    def req_handler(method, path, params, body):
        if path == "/portfolio/balance":
            return _balance_payload("100.0000")
        if path == "/communications/quotes":
            assert params["user_filter"] == "self"
            if params["status"] == "cancelled":
                return {"quotes": mode["quotes_open"]}
            return {"quotes": []}
        if path.startswith("/communications/quotes/"):
            raise KalshiAPIError(404, "not found", method, path)
        return {}

    def send_handler(rfq_id, yes_bid, no_bid):
        if mode["send"] == "429":
            raise KalshiAPIError(
                429,
                "plain text rate limit",
                "POST",
                "/communications/quotes",
                headers={"Retry-After": "5", "X-RateLimit-Reset": str(int(clock() + 3))},
            )
        if mode["send"] == "timeout":
            raise TimeoutError("socket timed out")
        return f"vq-{rfq_id}", 5.0

    client = _ScriptedClient(req_handler)
    transport = _ScriptedTransport(client=client, send_handler=send_handler)
    runner, eng, j = _make_runner(tmp_path, transport, clock)
    try:
        # 1. Write-path 429 (even non-JSON body!) is terminal, releases reservation, NO latch.
        d1 = eng.process_rfq(_rfq("rfq-w429", clock()), snapshot_ts=clock(), now=clock())
        assert d1.action == S2_ABSTAIN
        assert d1.reason == TERMINAL_REJECT_RATE_LIMIT
        assert j.get_quote("q:rfq-w429")["state"] == Q_UNSENT
        assert j.meta_get("sends_paused") is None
        assert eng.ledger.snapshot(clock())["concurrent_wc"] == 0.0
        assert eng._write_backoff_until == pytest.approx(NOW + 5.0)
        assert j.killed is False

        # Backoff suppresses new sends for max(Retry-After, Reset, 2s).
        d_bo = eng.process_rfq(_rfq("rfq-during-bo", clock()), snapshot_ts=clock(), now=clock())
        assert d_bo.reason == TERMINAL_REJECT_RATE_LIMIT
        assert j.meta_get("sends_paused") is None

        # 2. After backoff window expires, socket timeout latches SEND_UNCERTAIN.
        clock.advance(6.0)
        mode["send"] = "timeout"
        eng.process_rfq(_rfq("rfq-timeout", clock()), snapshot_ts=clock(), now=clock())
        assert j.get_quote("q:rfq-timeout")["state"] == Q_SEND_UNCERTAIN
        assert j.meta_get("sends_paused") == "send_uncertain"
        assert eng.ledger.snapshot(clock())["concurrent_wc"] > 0.0

        # 3. Scoped 200 lookup confirms cancelled -> self-clears latch & reservation.
        mode["quotes_open"] = [{"id": "vq-timeout", "rfq_id": "rfq-timeout", "status": "cancelled"}]
        rec = runner.periodic_recovery_sweep(clock())
        assert rec["all_terminal"] is True
        assert j.meta_get("sends_paused") is None
        assert eng.ledger.snapshot(clock())["concurrent_wc"] == 0.0

        # 4. Confirm lane isolation: holding _read_lock must NOT block confirm_quote!
        guard = eng.transport
        assert isinstance(guard, S2TransportGuard)
        acquired = guard._read_lock.acquire()
        assert acquired is True
        done = threading.Event()
        try:
            def _confirm():
                guard.confirm_quote("vq-c", "rfq-c")
                done.set()
            th = threading.Thread(target=_confirm)
            th.start()
            assert done.wait(timeout=1.0) is True
            th.join(timeout=1.0)
        finally:
            guard._read_lock.release()
    finally:
        eng.ledger.close()
        j.close()


# ---- Focused unit tests ---------------------------------------------------------

def test_balance_freshness_bounds_and_abstain_stale_balance(tmp_path):
    clock = _FakeClock(NOW)
    bal_state = {"ok": True, "cash": "100.0000", "calls": 0}

    def handler(method, path, params, body):
        if path == "/portfolio/balance":
            bal_state["calls"] += 1
            if not bal_state["ok"]:
                raise KalshiAPIError(503, "down", method, path)
            return _balance_payload(bal_state["cash"])
        return {}

    client = _ScriptedClient(handler)
    transport = _ScriptedTransport(client=client)
    _runner, eng, j = _make_runner(tmp_path, transport, clock)
    try:
        # Idle bound = 300 s.
        assert eng.balance_is_active(clock()) is False
        assert eng.balance_freshness_bound_s(clock()) == 300.0

        # Advance 301 s with failing balance -> ABSTAIN_STALE_BALANCE, arm alive!
        bal_state["ok"] = False
        clock.advance(301.0)
        d_stale = eng.process_rfq(_rfq("rfq-stale", clock()), snapshot_ts=clock(), now=clock())
        assert d_stale.action == S2_ABSTAIN
        assert d_stale.reason == ABSTAIN_STALE_BALANCE
        assert j.killed is False
        assert eng.ledger.snapshot(clock())["concurrent_wc"] == 0.0

        # Recover balance and confirm active bound (60 s) after a fill.
        bal_state["ok"] = True
        eng.refresh_shard_balance(clock(), force=True)
        eng._last_fill_ts = clock()
        assert eng.balance_is_active(clock()) is True
        assert eng.balance_freshness_bound_s(clock()) == 60.0

        bal_state["ok"] = False
        clock.advance(61.0)
        d_active_stale = eng.process_rfq(_rfq("rfq-active-stale", clock()), snapshot_ts=clock(), now=clock())
        assert d_active_stale.reason == ABSTAIN_STALE_BALANCE

        # Effective free cash deducts locally reserved cash since last read.
        bal_state["ok"] = True
        bal_state["cash"] = "10.0000"
        eng.refresh_shard_balance(clock(), force=True)
        eng._reserved_since_read["q:other"] = 8.0
        assert eng.effective_free_cash() == pytest.approx(2.0)
        d_short = eng.process_rfq(_rfq("rfq-short", clock()), snapshot_ts=clock(), now=clock())
        assert d_short.reason == SHARD_BALANCE_ABSTAIN

        # Event-driven refresh coalesces bursts < 1.5 s apart.
        clock.advance(2.0)
        calls_before = bal_state["calls"]
        eng.request_balance_refresh("fill", clock())
        calls_after_1 = bal_state["calls"]
        assert calls_after_1 == calls_before + 1
        clock.advance(0.5)
        eng.request_balance_refresh("cancel_confirm", clock())
        assert bal_state["calls"] == calls_after_1  # coalesced!
        clock.advance(1.1)
        eng.refresh_shard_balance(clock())
        assert bal_state["calls"] == calls_after_1 + 1  # deferred refresh fired
    finally:
        eng.ledger.close()
        j.close()


def test_account_limits_boot_query_polling_trims_and_spend_journal(tmp_path):
    clock = _FakeClock(NOW)
    limits_resp = {"tier": "premier", "read_limit": 30, "write_limit": 15}
    quotes_calls = {"n": 0}

    def handler(method, path, params, body):
        if path == "/account/limits":
            return limits_resp
        if path == "/portfolio/balance":
            return _balance_payload("100.0000")
        if path == "/communications/quotes":
            quotes_calls["n"] += 1
            return {"quotes": []}
        return {}

    spend_path = str(tmp_path / "spend.jsonl")
    spend = SpendJournal(spend_path)
    client = _ScriptedClient(handler)
    transport = _ScriptedTransport(client=client)
    runner, eng, j = _make_runner(tmp_path, transport, clock, spend_journal=spend)
    try:
        # R5: boot query records limits verbatim.
        lim = runner.query_account_limits_at_boot(clock())
        assert lim == limits_resp
        ev = j._c.execute("SELECT payload_json FROM events WHERE kind = 's2_account_limits'").fetchone()
        assert json.loads(ev["payload_json"]) == limits_resp

        # R5: when no quotes open and no reconcile pending, quotes list is NOT polled.
        runner.reconcile_rest(clock())
        assert quotes_calls["n"] == 0

        # Spend journal has exact required schema and consumer_id="ops226_s2".
        required = {
            "ts", "consumer_id", "endpoint_class", "status",
            "x_ratelimit_remaining", "x_ratelimit_reset", "retry_after_s", "latency_ms",
        }
        assert len(spend.records) >= 2
        for rec in spend.records:
            assert set(rec.keys()) == required
            assert rec["consumer_id"] == CONSUMER_ID

        summary = summarize_spend_journal(spend_path)
        assert summary["total_calls"] == len(spend.records)
        assert summary["minutes"][0]["consumer_id"] == CONSUMER_ID
    finally:
        eng.ledger.close()
        j.close()


def test_hard_stop_audit_no_read_failure_kills():
    """R7 audit: prove via AST that no read-failure / 429 path raises RateLimitStop or kills."""
    import ast

    for fname in ("s2_engine.py", "s2_runner.py", "s2_read_budget.py"):
        src = open(os.path.join(_PKG_DIR, fname), encoding="utf-8").read()
        tree = ast.parse(src, filename=fname)
        for node in ast.walk(tree):
            if isinstance(node, ast.Raise) and node.exc is not None:
                exc_node = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
                if isinstance(exc_node, ast.Name):
                    assert exc_node.id != "RateLimitStop", f"{fname}:{node.lineno} raises RateLimitStop"
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in ("kill", "trip_kill"):
                    assert fname != "s2_read_budget.py", f"{fname}:{node.lineno} calls {node.func.attr}"
                    if node.args and isinstance(node.args[0], ast.Constant):
                        val = str(node.args[0].value)
                        assert "kalshi_429" not in val, f"{fname}:{node.lineno} kills on kalshi_429"
                        assert "missed confirmation" not in val, f"{fname}:{node.lineno} kills on transient confirm"
