"""Consolidated tests for OPS-226 S2 (Astra submission-1 ruling — Fix Lane B)."""

from __future__ import annotations

from datetime import datetime, timedelta
import json
import math
import pytest

import candidate as cand
import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
from admission import DeadlineEventQueue, GameScheduleCache
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from fee_reconcile import FeeReconciler
from funnel import FunnelStore, FunnelWriter
from journal import (
    Journal,
    Q_CANCELLED,
    Q_CANCEL_PENDING,
    Q_CONFIRMED,
    Q_DECLINED,
    Q_EXECUTED,
    Q_INTENT,
    Q_SEND_UNCERTAIN,
    Q_SENT,
    Q_UNSENT,
)
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from runner import MetricsRecorder, WSEventPrefilter, KnownRFQSet
import settlement
from s2_clv import PRINT_QUARANTINED, PRINT_VALID, S2ClvStore
from s2_config import S2Config, S2_CONFIRM_SAFETY_MARGIN_S, s2_candidate_config
from s2_decide import (
    S2LegInput,
    S2RFQInput,
    S2_ABSTAIN,
    S2_BOOK_COUNT,
    S2_COMPONENT_BRIDGE,
    S2_FEE_BOUND,
    S2_QUOTE,
    decide_s2,
)
from s2_engine import (
    READBACK_BREACH,
    READBACK_UNAVAILABLE,
    SEND_UNCERTAIN_ABSENT_ROUNDS,
    SEND_UNCERTAIN_GRACE_S,
    S2Engine,
)
from s2_read import (
    VERDICT_INCONCLUSIVE,
    VERDICT_NOT_MET,
    build_read,
)
from s2_risk import (
    REJ_ENVELOPE_HALT,
    S2RiskLedger,
    contracts_to_hundredths,
    fee_bound,
    hundredths_to_contracts,
    worst_case,
)
from s2_runner import (
    INDEPENDENT_CANCELLATION_WATCHDOG_NOTE,
    S2PrefilterWrapper,
    S2Runner,
    run_s2_loop,
)

NOW = 1798300000.0
TIP = NOW + 3600.0
BASE_DAY = datetime(2027, 1, 1, 18, 0, tzinfo=cand.ET)


class _FakeVenueTransport:
    def __init__(self, *, market_status: str = "active", market_fn=None):
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.venue_quotes: dict[str, dict] = {}
        self.settlements: list[dict] = []
        self.fail_delete_ids: set[str] = set()
        self.fail_send_ids: set[str] = set()
        self.fail_get_quotes_statuses: set[str] = set()
        self.market_status = market_status
        self.market_fn = market_fn
        self.readback_fp = "15.00"
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        if rfq_id in self.fail_send_ids:
            raise TimeoutError("ambiguous send")
        self.sent.append((rfq_id, yes_bid, no_bid))
        vid = f"vq-{rfq_id}"
        self.venue_quotes[vid] = {
            "id": vid,
            "rfq_id": rfq_id,
            "status": "open",
            "no_contracts_fp": self.readback_fp,
        }
        return vid, 5.0

    def get_quote(self, venue_quote_id: str):
        return self.venue_quotes.get(venue_quote_id)

    def get_quotes(self, status: str = "open"):
        if status in self.fail_get_quotes_statuses:
            raise RuntimeError(f"partial list failure on status={status}")
        return [dict(r) for r in self.venue_quotes.values() if r.get("status") == status]

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)
        if venue_quote_id in self.fail_delete_ids:
            raise RuntimeError("delete failed")
        if venue_quote_id in self.venue_quotes and self.venue_quotes[venue_quote_id].get("status") != "executed":
            self.venue_quotes[venue_quote_id]["status"] = "cancelled"

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono: float | None = None):
        self.confirmed.append((venue_quote_id, rfq_id))

    def get_market(self, ticker: str):
        if self.market_fn is not None:
            return self.market_fn(ticker)
        return {"ticker": ticker, "status": self.market_status}

    def get_settlements(self):
        return list(self.settlements)


def _cfg(**kw) -> S2Config:
    return S2Config(require_probe_confirmation=False, **kw)


def _write_tape(path, *, ts: float = NOW, p1: float = 0.70, p2: float = 0.50):
    rows = []
    for tk, p, ev in (
        ("L1", p1, "nba:2026-12-26-CHI-MIA"),
        ("L2", p2, "nba:2026-12-26-POR-BOS"),
    ):
        for book in ("dk", "fd", "mgm"):
            rows.append({"tk": tk, "book": book, "side": "yes", "prob": p, "t": ts, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
            rows.append({"tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": ts, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def _snap(ts: float = NOW) -> GameStateSnapshot:
    return GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", ts + 3600, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", ts + 3600, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
        },
        fetched_at=ts,
    )


def _rfq_msg(rfq_id: str, *, target_cost: str = "10.00") -> dict:
    # Default $10 budget: at the tape's fair 0.65 the venue-derived bound
    # (Amendment 1) is 15.01, so the fake venue's default 15.00 readback
    # verifies exactly as the venue's own derivation would produce.
    return {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "L1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "L2", "side": "yes"},
        ],
        "target_cost_dollars": target_cost,
    }


def _setup_runner(tmp_path, *, transport=None, wall_clock=None, mono_clock=None):
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, ts=NOW)
    tape = TapeConsensus(str(tape_path))
    j = Journal(str(tmp_path / "journal.sqlite3"))
    t = _FakeVenueTransport() if transport is None else transport
    w_clk = (lambda: NOW) if wall_clock is None else wall_clock
    m_clk = (lambda: 100.0) if mono_clock is None else mono_clock
    cfg = _cfg()
    eng = S2Engine(
        j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=w_clk, mono_clock=m_clk, state_dir=str(tmp_path),
    )
    runner = S2Runner(
        engine=eng,
        journal=j,
        tape=tape,
        espn_state=lambda: _snap(NOW),
        client=t,
        transport=t,
        s2_cfg=cfg,
        clock=w_clk,
        mono_clock=m_clk,
    )
    return j, t, eng, runner, tape_path


# ---- SHARED-2: monotonic receipt anchor + safety margin + wall-clock tape check ----
def test_shared2_injected_queue_delay_declines_and_within_budget_confirms_and_missing_anchor_declines(tmp_path):
    wall = [NOW]
    mono = [100.0]
    j, t, eng, runner, _ = _setup_runner(tmp_path, wall_clock=lambda: wall[0], mono_clock=lambda: mono[0])

    # Quote 1: stamped at prefilter receipt mono=100.0, delayed in queue to 102.6 (> 3.0 - 0.5 = 2.5s budget)
    assert S2_CONFIRM_SAFETY_MARGIN_S == pytest.approx(0.5)
    d1 = runner.on_rfq_created(_rfq_msg("r-qdelay"), received_ts=NOW)
    assert d1.action == S2_QUOTE

    ev_q = DeadlineEventQueue(maxsize=100, clock=lambda: wall[0])
    prefilter = S2PrefilterWrapper(
        WSEventPrefilter(ev_q, KnownRFQSet()),
        mono_clock=lambda: mono[0],
    )
    assert prefilter("quote_accepted", {"quote_id": "vq-r-qdelay", "accepted_side": "no"}, ts=NOW)

    # Simulate 2.6s queue delay (< 3.0 raw, > 2.5 effective)
    mono[0] = 102.6
    typ, msg, recv_ts, meta = ev_q.get(timeout=0)
    res1 = runner.handle_event(typ, msg, received_ts=recv_ts, admission=meta or None)
    assert res1 == "DECLINED"
    assert t.confirmed == []
    assert j.get_quote("q:r-qdelay")["state"] == Q_DECLINED
    # R3 (c2): the decline reservation is held until venue terminal-state
    # evidence; the venue still shows the quote open, so the hold processor
    # sends a delete, and the next pass sees the cancellation and releases.
    assert eng.ledger.snapshot(NOW)["concurrent_wc"] > 0.0
    eng._process_decline_holds(NOW)
    assert "vq-r-qdelay" in t.deleted
    eng._process_decline_holds(NOW)
    assert eng.ledger.snapshot(NOW)["concurrent_wc"] == 0.0
    evs = j._c.execute("SELECT kind FROM events WHERE kind = 's2_confirm_deadline_expired'").fetchall()
    assert len(evs) == 1

    # Quote 2: within effective budget (2.4s < 2.5s) -> confirms
    mono[0] = 200.0
    d2 = runner.on_rfq_created(_rfq_msg("r-ok"), received_ts=NOW)
    assert d2.action == S2_QUOTE
    assert prefilter("quote_accepted", {"quote_id": "vq-r-ok", "accepted_side": "no"}, ts=NOW)
    mono[0] = 202.4
    typ2, msg2, recv_ts2, meta2 = ev_q.get(timeout=0)
    res2 = runner.handle_event(typ2, msg2, received_ts=recv_ts2, admission=meta2 or None)
    assert res2 == "CONFIRMED"
    assert t.confirmed == [("vq-r-ok", "r-ok")]

    # Quote 3: anchor missing (direct on_quote_accepted without receipt_mono) -> FAIL CLOSED
    mono[0] = 300.0
    d3 = runner.on_rfq_created(_rfq_msg("r-no-anchor"), received_ts=NOW)
    assert d3.action == S2_QUOTE
    res3 = runner.on_quote_accepted({"quote_id": "vq-r-no-anchor", "accepted_side": "no"}, received_ts=NOW)
    assert res3 == "DECLINED"
    assert j.get_quote("q:r-no-anchor")["state"] == Q_DECLINED
    # R3 (c2): reservation held until venue terminal-state evidence.
    assert eng.ledger.get_quote_row("q:r-no-anchor")["state"] == "reserved"
    t.venue_quotes["vq-r-no-anchor"]["status"] = "cancelled"
    eng._process_decline_holds(NOW)
    assert eng.ledger.get_quote_row("q:r-no-anchor")["state"] == "released"
    # Quote 2's reservation trued up from planning d2.worst_case to venue read-back 15.00
    assert eng.ledger.snapshot(NOW)["concurrent_wc"] == pytest.approx(worst_case(15.0, d2.quote_price))
    assert len(t.confirmed) == 1  # unchanged
    anchor_evs = j._c.execute("SELECT kind FROM events WHERE kind = 's2_confirm_anchor_unavailable'").fetchall()
    assert len(anchor_evs) == 1

    eng.ledger.close()
    j.close()


def test_shared2_wall_clock_tape_check_uses_last_look_time_not_received_ts(tmp_path):
    """D3: tape freshness is evaluated at last-look handler time, not receipt time."""
    wall = [NOW]
    mono = [100.0]
    j, t, eng, runner, _ = _setup_runner(tmp_path, wall_clock=lambda: wall[0], mono_clock=lambda: mono[0])

    d1 = runner.on_rfq_created(_rfq_msg("r-wall"), received_ts=NOW)
    assert d1.action == S2_QUOTE
    # Tape books are at NOW; receipt wall ts was NOW + 1.0 (fresh at receipt),
    # but handler runs at NOW + 5.0 -> 5.0s > 3.0s at last look -> declines!
    wall[0] = NOW + 5.0
    res = runner.handle_event(
        "quote_accepted",
        {"quote_id": "vq-r-wall", "accepted_side": "no"},
        received_ts=NOW + 1.0,
        receipt_mono=100.0,
    )
    assert res == "DECLINED"
    assert j.get_quote("q:r-wall")["note"] == "leg_stale_at_confirm"

    # When last-look handler clock itself is within 3s of tape ts -> confirms
    wall[0] = NOW + 2.0
    d2 = runner.on_rfq_created(_rfq_msg("r-wall-ok"), received_ts=NOW + 2.0)
    assert d2.action == S2_QUOTE
    res2 = runner.handle_event(
        "quote_accepted",
        {"quote_id": "vq-r-wall-ok", "accepted_side": "no"},
        received_ts=NOW,
        receipt_mono=100.0,
    )
    assert res2 == "CONFIRMED"

    eng.ledger.close()
    j.close()


# ---- SHARED-3: leg-market status check at confirmation ----
def test_shared3_leg_market_status_open_closed_unavailable_stale_settled(tmp_path):
    wall = [NOW]
    mono = [100.0]
    t = _FakeVenueTransport(market_status="active")
    j, t, eng, runner, _ = _setup_runner(tmp_path, transport=t, wall_clock=lambda: wall[0], mono_clock=lambda: mono[0])

    # 1. Open + fresh passes
    t.market_status = "open"
    d1 = runner.on_rfq_created(_rfq_msg("r-open"), received_ts=NOW)
    assert d1.action == S2_QUOTE
    assert runner.handle_event("quote_accepted", {"quote_id": "vq-r-open", "accepted_side": "no"}, received_ts=NOW, receipt_mono=100.0) == "CONFIRMED"

    # 2. Closed declines
    t.market_status = "closed"
    d2 = runner.on_rfq_created(_rfq_msg("r-closed"), received_ts=NOW)
    assert runner.handle_event("quote_accepted", {"quote_id": "vq-r-closed", "accepted_side": "no"}, received_ts=NOW, receipt_mono=100.0) == "DECLINED"
    assert j.get_quote("q:r-closed")["note"] == "leg_market_closed"

    # 3. Settled / finalized declines
    t.market_status = "settled"
    d3 = runner.on_rfq_created(_rfq_msg("r-settled"), received_ts=NOW)
    assert runner.handle_event("quote_accepted", {"quote_id": "vq-r-settled", "accepted_side": "no"}, received_ts=NOW, receipt_mono=100.0) == "DECLINED"
    assert j.get_quote("q:r-settled")["note"] == "leg_market_closed"

    # 4. Stale fetched_ts declines
    t.market_fn = lambda tk: {"ticker": tk, "status": "active", "fetched_ts": NOW - 700.0, "fetched_mono": 100.0}
    d4 = runner.on_rfq_created(_rfq_msg("r-stale-mkt"), received_ts=NOW)
    assert runner.handle_event("quote_accepted", {"quote_id": "vq-r-stale-mkt", "accepted_side": "no"}, received_ts=NOW, receipt_mono=100.0) == "DECLINED"
    assert j.get_quote("q:r-stale-mkt")["note"] == "leg_market_status_stale"

    # 5. Unavailable (exception or no surface) declines
    t.market_fn = lambda tk: None
    d5 = runner.on_rfq_created(_rfq_msg("r-unavail"), received_ts=NOW)
    assert runner.handle_event("quote_accepted", {"quote_id": "vq-r-unavail", "accepted_side": "no"}, received_ts=NOW, receipt_mono=100.0) == "DECLINED"
    assert j.get_quote("q:r-unavail")["note"] == "leg_market_status_unavailable"
    assert len(t.confirmed) == 1

    eng.ledger.close()
    j.close()


# ---- SHARED-4: independent cancellation watchdog note ----
def test_shared4_status_payload_includes_watchdog_note(tmp_path):
    j, _, eng, runner, _ = _setup_runner(tmp_path)
    st = runner.status_payload(NOW)
    assert st["independent_cancellation_watchdog"] == INDEPENDENT_CANCELLATION_WATCHDOG_NOTE
    assert "INSTALLED 2026-12-26" in st["independent_cancellation_watchdog"]
    eng.ledger.close()
    j.close()


# ---- S2-CODE-1: loop schedules sweeps, fee reconcile, settlement, cancels on shutdown ----
def test_s2_code1_loop_sweeps_fee_reconcile_settlement_and_shutdown_cancel(tmp_path):
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, ts=NOW)

    class _CountingTape(TapeConsensus):
        def __init__(self, p):
            super().__init__(p)
            self.poll_calls = 0

        def poll(self):
            self.poll_calls += 1
            return super().poll()

    tape = _CountingTape(str(tape_path))
    j = Journal(str(tmp_path / "journal.sqlite3"))
    t = _FakeVenueTransport()
    cur_now = [NOW]
    cfg = _cfg()
    eng = S2Engine(
        j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: cur_now[0], mono_clock=lambda: 100.0, state_dir=str(tmp_path),
    )
    cand_cfg = s2_candidate_config(cfg)
    funnel = FunnelWriter(FunnelStore(str(tmp_path / "funnel.sqlite3"), defer_commits=True))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    runner = S2Runner(
        engine=eng, journal=j, tape=tape, espn_state=lambda: _snap(NOW),
        client=t, transport=t, cfg=cand_cfg, s2_cfg=cfg,
        funnel=funnel, fee_reconciler=FeeReconciler(j, cand_cfg),
        known_rfqs=KnownRFQSet(), metrics=MetricsRecorder(),
        clv_store=clv, clock=lambda: cur_now[0], mono_clock=lambda: 100.0,
    )

    # Create 2 quotes: one resting (with delete failure initially, then succeeds),
    # one filled with missing fee at WS so FeeReconciler reconciles it via REST!
    d_rest = runner.on_rfq_created(_rfq_msg("r-rest"), received_ts=NOW)
    assert d_rest.action == S2_QUOTE

    d_fill = runner.on_rfq_created(_rfq_msg("r-fill"), received_ts=NOW)
    assert d_fill.action == S2_QUOTE
    runner.handle_event("quote_executed", {
        "quote_id": "vq-r-fill", "order_id": "vx-fill", "accepted_side": "no",
        "no_bid_dollars": d_fill.quote_price, "contracts_accepted_fp": "15.00",
    }, received_ts=NOW)
    assert runner.fee_reconciler.paused is True

    # Provide executed quote with fee in REST get_quotes(status='executed'), plus settlement for r-fill
    t.venue_quotes["vq-r-fill"]["status"] = "executed"
    t.venue_quotes["vq-r-fill"]["fee_actual"] = "0.25"
    t.venue_quotes["vq-r-fill"]["contracts_accepted_fp"] = "15.00"
    t.venue_quotes["vq-r-fill"]["order_id"] = "vx-fill"
    t.settlements = [
        {"ticker": "L1", "market_result": "no"},
        {"ticker": "L2", "market_result": "yes"},
    ]
    # Resting quote delete fails once during fee pause cancel, so it surfaces as Q_CANCEL_PENDING
    t.fail_delete_ids.add("vq-r-rest")

    j.meta_del("sends_paused")
    # Put a 3rd quote into Q_SENT for shutdown cancel test
    d_shut = eng.process_rfq(
        S2RFQInput("r-shut", "MVE", (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
        ), target_cost_dollars=10.0),
        snapshot_ts=NOW, now=NOW,
    )
    assert d_shut.action == S2_QUOTE

    # Clear fail_delete_ids before loop exit so shutdown cleanup finishes cleanly
    ev_q = DeadlineEventQueue(maxsize=100)
    sched = GameScheduleCache()
    status_path = str(tmp_path / "runner_status.json")

    def _adv_clock():
        return cur_now[0]

    # Run loop without pre-loop recovery so FeeReconciler + fee_reconcile_sweep runs inside the loop
    t.fail_delete_ids.clear()
    cur_now[0] = NOW + 20.0
    rc = run_s2_loop(
        runner,
        ev_queue=ev_q,
        schedule_cache=sched,
        espn_snapshot=lambda: _snap(NOW),
        funnel=funnel,
        metrics=runner.metrics,
        clv_store=clv,
        status_path=status_path,
        clock=_adv_clock,
        max_iterations=1,
        poll_timeout_s=0.0,
        close_stores_on_exit=False,
        run_startup_recovery=False,
        force_due_on_start=True,
    )
    assert rc == 0
    assert tape.poll_calls >= 1
    assert runner.fee_reconciler.paused is False
    # r-fill reconciled and settled via settlement_sweep!
    pos = j.get_position("pos:ex:vx-fill")
    assert pos is not None and pos["state"] == "settled" and pos["reconciled"] == 1
    # r-shut and r-rest cancelled on shutdown and released!
    assert "vq-r-shut" in t.deleted
    assert j.get_quote("q:r-shut")["state"] == Q_CANCELLED
    assert j.get_quote("q:r-rest")["state"] == Q_CANCELLED
    assert eng.ledger.snapshot(NOW + 20.0)["concurrent_wc"] == 0.0

    funnel.close()
    clv.close()
    eng.ledger.close()
    j.close()


# ---- S2-CODE-2: exact integer hundredths fractional counts ----
@pytest.mark.parametrize("cell", ["21.39", "10.69", "11.11", "55.55", "27.77", "43.47", "1.00"])
def test_s2_code2_fractional_probe_cells_preserved_end_to_end(tmp_path, cell):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeVenueTransport()
    t.readback_fp = cell
    cfg = _cfg(per_quote_cap=100.0, concurrent_cap=200.0, per_game_cap=100.0)
    eng = S2Engine(
        j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW, mono_clock=lambda: 100.0,
    )
    # Target cost $40 at p=0.65 -> venue-derived bound (Amendment 1) =
    # trunc2(40 / 0.665925) = 60.06 (> all probe cells)
    rfq = S2RFQInput(
        f"r-{cell}", "KXMVECROSS-S2",
        (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
        ),
        target_cost_dollars=40.0,
    )
    d = eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW)
    assert d.action == S2_QUOTE

    expected_h = contracts_to_hundredths(cell)
    expected_f = hundredths_to_contracts(expected_h)
    rq = eng.ledger.get_quote_row(f"q:r-{cell}")
    assert rq["readback_count"] == expected_h

    valid_fee = fee_bound(expected_f, 0.63)
    assert eng.on_quote_accepted(f"q:r-{cell}", "no", 0.65, True, True, now=NOW + 0.5, receipt_mono=100.0) == "CONFIRMED"
    pos_id = eng.on_execution(f"q:r-{cell}", f"vx-{cell}", "no", 0.63, expected_f, valid_fee, now=NOW + 1.0)
    assert pos_id.startswith("pos:")
    assert j.get_position(pos_id)["quantity"] == expected_f
    assert eng.ledger.get_position_row(pos_id)["quantity"] == expected_f

    cf = settlement.cashflow_for(0.63, expected_f, valid_fee, yes_wins=False)
    res_s = eng.on_settlement(position_id=pos_id, outcome="no_win", cashflow=cf, now=NOW + 2.0)
    assert res_s["cumulative_net_pnl"] == pytest.approx(cf, abs=1e-4)

    eng.ledger.close()
    j.close()


def test_s2_code2_fractional_breach_and_over_2dp_rejected(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeVenueTransport()
    eng = S2Engine(j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)

    # > 2 decimal places rejected as unavailable
    t.readback_fp = "21.395"
    rfq1 = S2RFQInput("r-3dp", "MVE", (
        S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
        S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
    ), target_cost_dollars=10.0)
    d1 = eng.process_rfq(rfq1, snapshot_ts=NOW, now=NOW)
    assert d1.reason == READBACK_UNAVAILABLE
    assert "vq-r-3dp" in t.deleted

    # 27.04 vs ceil2 bound 27.03 (at margin-floor price 0.63, counter
    # price 0.37: ceil2(10 / 0.37) = 27.03) breaches on count alone
    # (WC ~ $17.26 <= $25) and triggers integrity halt
    t.readback_fp = "27.04"
    rfq2 = S2RFQInput("r-frac-breach", "MVE", (
        S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
        S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
    ), target_cost_dollars=10.0)
    d2 = eng.process_rfq(rfq2, snapshot_ts=NOW, now=NOW)
    assert d2.reason == READBACK_BREACH
    assert eng.integrity_halted is True

    eng.ledger.close()
    j.close()


# ---- S2-CODE-3: stops cancel resting quotes, $500 headroom, restart reconciliation ----
def test_s2_code3_simultaneous_acceptances_hitting_daily_stop_cancel_resting(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeVenueTransport()
    t.readback_fp = "2.00"
    cfg = _cfg(daily_fill_budget=2)
    eng = S2Engine(j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)

    for i in range(3):
        rfq = S2RFQInput(f"r-sim-{i}", "MVE", (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
        ), contracts=2.0)
        assert eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW).action == S2_QUOTE

    # 2 fills trip daily_fill_budget=2 -> 3rd resting quote (q:r-sim-2) MUST be cancelled!
    # Verified 0.035 maker fee bound at (2, 0.63) is ceil4(0.035*2*0.63*0.37) = 0.0164
    res0 = eng.on_execution("q:r-sim-0", "vx-0", "no", 0.63, 2.0, 0.016, now=NOW + 1)
    assert res0.startswith("pos:")
    res1 = eng.on_execution("q:r-sim-1", "vx-1", "no", 0.63, 2.0, 0.016, now=NOW + 2)
    assert res1.startswith("pos:")
    assert "vq-r-sim-2" in t.deleted
    assert j.get_quote("q:r-sim-2")["state"] == Q_CANCEL_PENDING
    eng.ledger.close()
    j.close()


def test_s2_code3_envelope_headroom_reserves_outstanding_wc_against_500(tmp_path):
    ledger = S2RiskLedger(str(tmp_path / "risk.sqlite3"))
    # Settle 19 * (-$25.00) = -$475.00 cumulative net PnL
    for i in range(19):
        ok, why, _, _, _ = ledger.check_and_reserve(
            quote_id=f"qe-{i}", rfq_id=f"re-{i}", shape="target_cost", T_or_C=12.95,
            price=0.65, games=(f"g1-{i}", f"g2-{i}"), event_date=f"2026-12-{1 + (i // 2):02d}",
            now=NOW + (i // 2) * 86400,
        )
        assert ok, why
        ledger.book_execution(
            position_id=f"pe-{i}", quote_id=f"qe-{i}", quantity=37, price=0.65,
            fee_actual=0.95, now=NOW + (i // 2) * 86400,
        )
        ledger.settle_position(
            position_id=f"pe-{i}", outcome="yes_win", cashflow=-25.00,
            now=NOW + (i // 2) * 86400 + 100,
        )

    day_last = NOW + 10 * 86400
    # Open a ~$20.59 worst-case position (475 + 20.5877 = 495.5877 <= 500).
    # Under ceil2(T / (1 - p)): T=$10.95 at 0.65 -> count 31.29, WC 20.5877.
    ok_open, _, _, _, _ = ledger.check_and_reserve(
        quote_id="q-open", rfq_id="r-open", shape="target_cost", T_or_C=10.95,
        price=0.65, games=("ga", "gb"), event_date="2026-12-20", now=day_last,
    )
    assert ok_open is True
    # Attempting another identical reservation (475 + 20.5877 + 20.5877 > 500) MUST BE REJECTED with REJ_ENVELOPE_HALT!
    ok_over, why_over, _, _, _ = ledger.check_and_reserve(
        quote_id="q-over-env", rfq_id="r-over-env", shape="target_cost", T_or_C=10.95,
        price=0.65, games=("gc", "gd"), event_date="2026-12-20", now=day_last,
    )
    assert not ok_over and why_over == REJ_ENVELOPE_HALT

    # A small reservation that fits inside remaining headroom IS allowed (worst-case <= $500)
    ok_small, _, _, _, small_wc = ledger.check_and_reserve(
        quote_id="q-fit", rfq_id="r-fit", shape="resolved", T_or_C=2,
        price=0.65, games=("ge", "gf"), event_date="2026-12-20", now=day_last,
    )
    assert ok_small is True
    assert 475.0 + 20.5877 + small_wc <= 500.0 + 1e-6
    ledger.close()


def test_s2_code3_restart_reconciliation_rebuilds_ledger_at_threshold(tmp_path):
    j_path = tmp_path / "j.sqlite3"
    r_path = tmp_path / "s2_risk.sqlite3"
    j = Journal(str(j_path))
    eng1 = S2Engine(j, cfg=_cfg(), risk_ledger=S2RiskLedger(str(r_path)), clock=lambda: NOW)
    # Seed 2 settled losses in journal totaling -$50 (daily_settled_stop) WITHOUT updating ledger!
    for i in range(2):
        rid = f"r-rst-{i}"
        d = S2RFQInput(rid, "MVE", (
            S2LegInput("L1", "yes", "nba", f"nba:2026-12-26:A{i}@B{i}", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", f"nba:2026-12-26:C{i}@D{i}", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
        ), target_cost_dollars=12.95)
        eng1.process_rfq(d, snapshot_ts=NOW, now=NOW)
        j.mark_sent(f"q:{rid}", f"vq-{rid}", NOW)
        eng1.ledger.record_readback(f"q:{rid}", 3700, now=NOW)
        pos_id = j.record_execution(
            execution_id=f"ex-{rid}", quote_id=f"q:{rid}", venue_execution_id=f"vx-{rid}",
            side="no", price=0.65, quantity=37.0, fee_actual=0.95, ts=NOW + 1,
        )
        j.set_quote_state(f"q:{rid}", Q_EXECUTED, NOW + 1)
        j.settle_position(pos_id, "yes_win", -25.00, NOW + 2)
    eng1.ledger.close()
    j.close()

    # Restart: recovery_protocol rebuilds ledger state from journal and trips daily_settled_stop
    j2 = Journal(str(j_path))
    eng2 = S2Engine(j2, cfg=_cfg(), risk_ledger=S2RiskLedger(str(r_path)), clock=lambda: NOW + 5)
    eng2.recovery_protocol(NOW + 5)
    snap = eng2.ledger.snapshot(NOW + 5)
    assert snap["daily_settled_stopped"] is True
    assert snap["daily_settled_pnl"] == pytest.approx(-50.0)
    eng2.ledger.close()
    j2.close()


# ---- S2-CODE-4: crash consistency across boundaries, unsent proof, cancel-pending exec ----
def test_s2_code4_crash_boundaries_and_book_first_and_cancel_pending_executed(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeVenueTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW, state_dir=str(tmp_path),
    )

    # (a) Reservation-only orphan: kept if venue has quote; released only after absent proof
    eng.ledger.check_and_reserve(
        quote_id="q:orphan-absent", rfq_id="r-orphan-absent", shape="resolved", T_or_C=2,
        price=0.65, games=("g1", "g2"), event_date="2026-12-26", now=NOW,
    )
    eng.ledger.check_and_reserve(
        quote_id="q:orphan-venue", rfq_id="r-orphan-venue", shape="resolved", T_or_C=2,
        price=0.65, games=("g3", "g4"), event_date="2026-12-26", now=NOW,
    )
    t.venue_quotes["vq-orphan"] = {"id": "vq-orphan", "rfq_id": "r-orphan-venue", "status": "open"}

    # (b) Intent-only absent on venue -> stays Q_INTENT on 1st absent round, Q_UNSENT + released after proof
    j.persist_intent(
        quote_id="q:intent-only", decision_id="dec:r-intent", rfq_id="r-intent",
        price=0.65, quantity=2.0, reserved_fee=0.03, reserved_exposure=1.33,
        band="primary", component_id="c1", event_date="2026-12-26",
        fair_at_submission=0.65, ts=NOW,
    )
    eng.ledger.check_and_reserve(
        quote_id="q:intent-only", rfq_id="r-intent", shape="resolved", T_or_C=2,
        price=0.65, games=("g5", "g6"), event_date="2026-12-26", now=NOW,
    )

    # (c) Q_CANCEL_PENDING that executed on venue -> books execution!
    eng.process_rfq(S2RFQInput("r-cp-exec", "MVE", (
        S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
        S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
    ), contracts=2.0), snapshot_ts=NOW, now=NOW)
    j.set_quote_state("q:r-cp-exec", Q_CANCEL_PENDING, NOW)
    t.venue_quotes["vq-r-cp-exec"] = {
        "id": "vq-r-cp-exec", "rfq_id": "r-cp-exec", "status": "executed",
        "contracts_accepted_fp": "2.00", "no_bid_dollars": "0.65", "fee_actual": "0.03",
        "order_id": "ord-cp-1", "side": "no",
    }

    # (d) Journal execution NOT booked in ledger with price discrepancy -> books FIRST then halts!
    j.persist_intent(
        quote_id="q:exec-unbooked", decision_id="dec:r-ex-ub", rfq_id="r-ex-ub",
        price=0.65, quantity=2.0, reserved_fee=0.03, reserved_exposure=1.33,
        band="primary", component_id="c1", event_date="2026-12-26",
        fair_at_submission=0.65, ts=NOW,
    )
    j.set_quote_state("q:exec-unbooked", Q_EXECUTED, NOW)
    j.record_execution(
        execution_id="ex:ub-1", quote_id="q:exec-unbooked", venue_execution_id="vx-ub-1",
        side="no", price=0.70, quantity=2.0, fee_actual=0.03, ts=NOW,
    )

    res = eng.recovery_protocol(NOW + 1.0)
    assert eng.ledger.get_quote_row("q:orphan-absent")["state"] == "reserved"
    assert eng.ledger.get_quote_row("q:orphan-venue")["state"] == "reserved"
    assert res["orphan_reservations_flagged"] == 2
    assert j.get_quote("q:intent-only")["state"] == Q_INTENT
    assert eng.ledger.get_quote_row("q:intent-only")["state"] == "reserved"
    assert j.get_quote("q:r-cp-exec")["state"] == Q_EXECUTED
    assert eng.ledger.get_position_row("pos:ex:ord-cp-1") is not None
    assert eng.ledger.get_position_row("pos:ex:ub-1") is not None  # booked FIRST!
    assert eng.integrity_halted is True  # then halted on price discrepancy!

    # Second absent round after SEND_UNCERTAIN_GRACE_S releases both orphan-absent and intent-only
    res2 = eng.recovery_protocol(NOW + 1.0 + SEND_UNCERTAIN_GRACE_S)
    assert eng.ledger.get_quote_row("q:orphan-absent")["state"] == "released"
    assert eng.ledger.get_quote_row("q:orphan-venue")["state"] == "reserved"
    assert res2["orphan_reservations_released"] == 1
    assert res2["orphan_reservations_flagged"] == 1
    assert j.get_quote("q:intent-only")["state"] == Q_UNSENT
    assert eng.ledger.get_quote_row("q:intent-only")["state"] == "released"

    eng.ledger.close()
    j.close()


def test_s2_code4_on_execution_books_before_halting_on_all_discrepancies(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeVenueTransport()
    t.readback_fp = "5.00"
    eng = S2Engine(j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)

    cases = [
        ("r-ws", "yes", 0.63, 5.0, 0.08, "STOP_WRONG_SIDE"),
        ("r-over", "no", 0.63, 6.0, 0.08, "STOP_EXECUTED_OVER_READBACK"),
        ("r-price", "no", 0.70, 5.0, 0.08, "STOP_UNRECONCILED_PRICE"),
        ("r-fee", "no", 0.63, 5.0, 1.50, "STOP_FEE_BREACH"),
    ]
    for rid, side, price, qty, fee, expected_code in cases:
        eng.clear_integrity_halt("op", "reset", now=NOW)
        j.reset_kill(NOW)
        eng.process_rfq(S2RFQInput(rid, "MVE", (
            S2LegInput("L1", "yes", "nba", f"nba:2026-12-26:A{rid}@B{rid}", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", f"nba:2026-12-26:C{rid}@D{rid}", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
        ), contracts=5.0), snapshot_ts=NOW, now=NOW)
        code = eng.on_execution(f"q:{rid}", f"vx-{rid}", side, price, qty, fee, now=NOW + 1)
        assert code == expected_code
        assert eng.ledger.get_position_row(f"pos:ex:vx-{rid}") is not None
        assert eng.integrity_halted is True

    eng.ledger.close()
    j.close()


def test_s2_code4_unsent_proof_and_incomplete_venue_list(tmp_path):
    j_path = tmp_path / "j.sqlite3"
    r_path = tmp_path / "r.sqlite3"
    t = _FakeVenueTransport()
    t.fail_send_ids.add("r-unc")
    j = Journal(str(j_path))
    eng = S2Engine(
        j, cfg=_cfg(), risk_ledger=S2RiskLedger(str(r_path)),
        transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW,
    )
    eng.process_rfq(S2RFQInput("r-unc", "MVE", (
        S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
        S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
    ), contracts=2.0), snapshot_ts=NOW, now=NOW)
    assert j.get_quote("q:r-unc")["state"] == Q_SEND_UNCERTAIN

    # Incomplete venue list (get_quotes raises on "executed") -> NEVER counts as absent
    t.fail_get_quotes_statuses.add("executed")
    eng.recovery_protocol(NOW + 10.0)
    eng.recovery_protocol(NOW + 200.0)
    assert j.get_quote("q:r-unc")["state"] == Q_SEND_UNCERTAIN

    # Clean venue list: 1st absent round -> STILL unresolved
    t.fail_get_quotes_statuses.clear()
    eng.recovery_protocol(NOW + 201.0)
    assert j.get_quote("q:r-unc")["state"] == Q_SEND_UNCERTAIN
    assert eng.ledger.get_quote_row("q:r-unc")["state"] == "reserved"
    eng.ledger.close()
    j.close()

    # Restart preserves durable absent round & first-absent timestamp!
    j2 = Journal(str(j_path))
    eng2 = S2Engine(
        j2, cfg=_cfg(), risk_ledger=S2RiskLedger(str(r_path)),
        transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW + 250.0,
    )
    # 2nd absent round < 120s since first absent (201.0 -> 250.0 = 49s < 120s) -> STILL unresolved
    eng2.recovery_protocol(NOW + 250.0)
    assert j2.get_quote("q:r-unc")["state"] == Q_SEND_UNCERTAIN
    # Next absent round >= 120s since first absent (201.0 -> 325.0 = 124s >= 120s) -> Q_UNSENT + released!
    eng2.recovery_protocol(NOW + 325.0)
    assert j2.get_quote("q:r-unc")["state"] == Q_UNSENT
    assert eng2.ledger.get_quote_row("q:r-unc")["state"] == "released"
    eng2.ledger.close()
    j2.close()


# ---- S2-CODE-5: inherited component bridge, fee bound, missing book counts ----
def test_s2_code5_differential_bridge_fee_boundary_and_missing_books(tmp_path):
    # 1. Differential component bridge: cand.decide and decide_s2 both abstain with R_COMPONENT_BRIDGE
    g1, g2, g3 = "nba:2026-12-26:A@B", "nba:2026-12-26:C@D", "nba:2026-12-26:E@F"
    idx = cand.ComponentIndex()
    cid = cand.component_id_for((g1, g2))
    idx.register(cid, (g1, g2))

    cand_bridge = cand.RFQInput(
        "r-bridge", "MVE",
        (
            cand.LegInput("L1", "yes", "nba", g1, 0.70, NOW, NOW + 1800),
            cand.LegInput("L3", "yes", "nba", g3, 0.50, NOW, NOW + 1800),
        ),
        contracts=1.0,
    )
    s2_bridge = S2RFQInput(
        "r-bridge", "MVE",
        (
            S2LegInput("L1", "yes", "nba", g1, 0.70, NOW, NOW + 1800, "pregame", n_books=3),
            S2LegInput("L3", "yes", "nba", g3, 0.50, NOW, NOW + 1800, "pregame", n_books=3),
        ),
        contracts=2.0,
    )
    d_cand = cand.decide(cand_bridge, NOW, cand.CandidateConfig(), idx, cand.DeliveryState())
    d_s2 = decide_s2(s2_bridge, NOW, _cfg(), components=idx)
    assert d_cand.action == cand.ABSTAIN and d_cand.reason == cand.R_COMPONENT_BRIDGE
    assert d_s2.action == S2_ABSTAIN and d_s2.reason == S2_COMPONENT_BRIDGE

    # Engine.process_rfq also enforces component bridge from journal
    j = Journal(str(tmp_path / "j.sqlite3"))
    eng = S2Engine(j, cfg=_cfg(), armed=False, clock=lambda: NOW)
    d_first = eng.process_rfq(S2RFQInput("r-base", "MVE", (
        S2LegInput("L1", "yes", "nba", g1, 0.70, NOW, NOW + 1800, "pregame", n_books=3),
        S2LegInput("L2", "yes", "nba", g2, 0.50, NOW, NOW + 1800, "pregame", n_books=3),
    ), contracts=2.0), snapshot_ts=NOW, now=NOW)
    assert d_first.action == S2_QUOTE
    d_eng_bridge = eng.process_rfq(s2_bridge, snapshot_ts=NOW, now=NOW)
    assert d_eng_bridge.action == S2_ABSTAIN and d_eng_bridge.reason == S2_COMPONENT_BRIDGE
    eng.ledger.close()
    j.close()

    # 2. Differential fee boundary: fee_rate=0.15 makes fee_max(q=0.65) = 0.0342/contract > 0.02/contract
    cfg_hi_fee = S2Config(fee_rate=0.15)
    cand_cfg_hi = s2_candidate_config(cfg_hi_fee)
    d_cand_fee = cand.decide(
        cand.RFQInput("r-fee-hi", "MVE", (
            cand.LegInput("L1", "yes", "nba", g1, 0.70, NOW, NOW + 1800),
            cand.LegInput("L2", "yes", "nba", g2, 0.50, NOW, NOW + 1800),
        ), contracts=2.0),
        NOW, cand_cfg_hi, cand.ComponentIndex(), cand.DeliveryState(),
    )
    d_s2_fee = decide_s2(
        S2RFQInput("r-fee-hi", "MVE", (
            S2LegInput("L1", "yes", "nba", g1, 0.70, NOW, NOW + 1800, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", g2, 0.50, NOW, NOW + 1800, "pregame", n_books=3),
        ), contracts=2.0),
        NOW, cfg_hi_fee,
    )
    assert d_cand_fee.reason == cand.R_FEE_BOUND
    assert d_s2_fee.reason == S2_FEE_BOUND

    # 3. Missing book counts fail closed (book_counts=None with n_books=None, or missing leg in dict)
    d_miss_none = decide_s2(
        S2RFQInput("r-mb1", "MVE", (
            S2LegInput("L1", "yes", "nba", g1, 0.70, NOW, NOW + 1800, "pregame", n_books=None),
            S2LegInput("L2", "yes", "nba", g2, 0.50, NOW, NOW + 1800, "pregame", n_books=None),
        ), contracts=2.0),
        NOW, _cfg(), book_counts=None,
    )
    assert d_miss_none.action == S2_ABSTAIN and d_miss_none.reason == S2_BOOK_COUNT

    d_miss_dict = decide_s2(
        S2RFQInput("r-mb2", "MVE", (
            S2LegInput("L1", "yes", "nba", g1, 0.70, NOW, NOW + 1800, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", g2, 0.50, NOW, NOW + 1800, "pregame", n_books=3),
        ), contracts=2.0),
        NOW, _cfg(), book_counts={"L1": 4},
    )
    assert d_miss_dict.action == S2_ABSTAIN and d_miss_dict.reason == S2_BOOK_COUNT


# ---- S2-CODE-6 + S2-LOGIC: CLV validation, read completeness, projection denominator, auto-halt, read-back race ----
def _seed_read_fill(j: Journal, clv: S2ClvStore, idx: int, day_dt: datetime, *, cf: float = 1.50, settle: bool = True, reconcile_cash: bool = True):
    rid = f"rfq-rd-{idx}"
    day_str = day_dt.date().isoformat()
    ts = day_dt.timestamp()
    tip_ts = ts + 3600.0
    g1 = f"nba:{day_str}:G{idx % 10}A@G{idx % 10}B"
    g2 = f"nba:{day_str}:H{(idx + 1) % 10}A@H{(idx + 1) % 10}B"
    dec = cand.Decision(
        cand.QUOTE, cand.QUOTE, rid, band="primary", arm="live",
        fair_no=0.75, quote_price=0.75, tick_delta=0.0,
        component_games=(g1, g2), component_id="c1", event_date=day_str, resolved_quantity=10.0,
    )
    legs = [
        {"ticker": f"TK1-{idx}", "side": "yes", "game_key": g1, "p_cons_yes": 0.50, "source_ts": ts, "game_start_ts": tip_ts},
        {"ticker": f"TK2-{idx}", "side": "no", "game_key": g2, "p_cons_yes": 0.50, "source_ts": ts, "game_start_ts": tip_ts},
    ]
    j.record_decision(dec, legs, ts)
    qid = f"q:{rid}"
    j.persist_intent(
        quote_id=qid, decision_id=f"dec:{rid}", rfq_id=rid,
        price=0.75, quantity=10.0, reserved_fee=0.14, reserved_exposure=7.64,
        band="primary", component_id="c1", event_date=day_str, fair_at_submission=0.75, ts=ts,
    )
    j.mark_sent(qid, f"vq-{rid}", ts)
    pos_id = j.record_execution(
        execution_id=f"ex-{rid}", quote_id=qid, venue_execution_id=f"vx-{rid}",
        side="no", price=0.75, quantity=10.0, fee_actual=0.14, ts=ts + 1.0,
    )
    j.set_quote_state(qid, Q_EXECUTED, ts + 1.0)
    if settle:
        j.settle_position(pos_id, "no_win" if cf >= 0 else "yes_win", cf, tip_ts + 7200.0)
        if reconcile_cash:
            j.mark_reconciled(pos_id, tip_ts + 7201.0)
    clv.record_print(
        rfq_id=rid, quote_id=qid, band="primary", quote_price=0.75,
        fair_no=0.75, reserve=0.0, ts=ts,
        legs=[
            {"ticker": f"TK1-{idx}", "side": "yes", "game_key": g1, "start_ts": tip_ts, "p_quote": 0.50},
            {"ticker": f"TK2-{idx}", "side": "no", "game_key": g2, "start_ts": tip_ts, "p_quote": 0.50},
        ],
        state=PRINT_VALID,
    )
    clv.mark_filled(rid)
    clv.record_leg_close(rid, 0, 0.48, closed_ts=tip_ts - 60.0)
    clv.record_leg_close(rid, 1, 0.48, closed_ts=tip_ts - 60.0)


@pytest.mark.parametrize("missing_field", ["quote_id", "quote_price", "band", "fair_no"])
def test_s2_code6_missing_print_fields_quarantined(missing_field):
    dec = {
        "fair_no": 0.75, "quote_price": 0.75, "band": "primary",
        "legs": [{"ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "p_cons_yes": 0.50, "game_start_ts": TIP}],
    }
    quote = {"quote_id": "q:1", "price": 0.75, "band": "primary"}
    pr = {"quote_id": "q:1", "quote_price": 0.75, "band": "primary", "fair_no": 0.75}
    pr[missing_field] = None
    p_legs = [{"leg_seq": 0, "ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": TIP, "p_quote": 0.50}]

    st, why = S2ClvStore.validate_print_against_journal(pr, p_legs, dec, quote)
    assert st == PRINT_QUARANTINED
    assert "missing" in (why or "")


def test_s2_code6_read_completeness_operating_days_and_safety_deadline_expired(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    op_days = [(BASE_DAY + timedelta(days=d)).date().isoformat() for d in range(10)]
    for d in range(10):
        for f in range(10):
            idx = d * 10 + f
            # Last fill is settled but NOT cash-reconciled
            _seed_read_fill(j, clv, idx, BASE_DAY + timedelta(days=d), cf=1.50, settle=True, reconcile_cash=(idx != 99))

    rep_unrec = build_read(clv, j, operating_days=op_days)
    assert rep_unrec["completeness"]["completeness_ok"] is False
    assert rep_unrec["completeness"]["unreconciled_cash"] == 1
    assert rep_unrec["verdicts"]["projection_bar"] == VERDICT_INCONCLUSIVE
    assert rep_unrec["verdicts"]["adverse_selection"] == VERDICT_INCONCLUSIVE
    assert rep_unrec["verdicts"]["safety"] == VERDICT_INCONCLUSIVE
    assert rep_unrec["verdicts"]["integrity"] == VERDICT_INCONCLUSIVE

    # Reconcile cash on #99, leave #98 unsettled
    j.mark_reconciled("pos:ex-rfq-rd-99", BASE_DAY.timestamp())
    with j._lock:
        j._c.execute("UPDATE positions SET state = 'open', outcome = NULL, cashflow = NULL, reconciled = 1 WHERE position_id = 'pos:ex-rfq-rd-98'")
        j._c.commit()
    rep_unsettled = build_read(clv, j, operating_days=op_days)
    assert rep_unsettled["completeness"]["unsettled"] == 1
    assert rep_unsettled["verdicts"]["projection_bar"] == VERDICT_INCONCLUSIVE

    # Settle #98, then check operating-days denominator: 10 fill days + 5 zero-fill days -> drops by 10/15!
    j.settle_position("pos:ex-rfq-rd-98", "no_win", 1.50, BASE_DAY.timestamp())
    rep_no_op = build_read(clv, j)  # unknown operating_days -> INCONCLUSIVE
    assert rep_no_op["projection_bar"]["verdict"] == VERDICT_INCONCLUSIVE

    rep_10 = build_read(clv, j, operating_days=op_days)
    op_days_15 = [(BASE_DAY + timedelta(days=d)).date().isoformat() for d in range(15)]
    rep_15 = build_read(clv, j, operating_days=op_days_15)
    assert rep_15["projection_bar"]["zero_fill_operating_days"] == 5
    assert rep_15["projection_bar"]["projected_monthly_net"] == pytest.approx(
        rep_10["projection_bar"]["projected_monthly_net"] * (10.0 / 15.0), rel=1e-4
    )

    # Safety counts s2_confirm_deadline_expired
    j.event("s2_confirm_deadline_expired", "rfq-rd-0", {"quote_id": "q:rfq-rd-0"}, BASE_DAY.timestamp())
    rep_safety = build_read(clv, j, operating_days=op_days)
    assert rep_safety["safety"]["confirm_deadline_expired"] == 1
    assert rep_safety["safety"]["missed_last_look_confirm_penalties"] == 1
    # R3 (c3): the count is a labeled proxy; the venue-penalty criterion is
    # inconclusive and the proxy alone no longer fails the safety verdict.
    assert rep_safety["safety"]["missed_confirm_penalties_is_proxy"] is True
    assert rep_safety["safety"]["missed_confirm_venue_penalty_criterion"] == "inconclusive"
    assert rep_safety["safety"]["verdict"] != VERDICT_NOT_MET

    clv.close()
    j.close()


def test_s2_code6_auto_halt_accumulated_20_and_zero_eligible_integrity_halt(tmp_path):
    # Case A: 20 accumulated fills = 19 fully observed at -2c + 1 missing close -> halts!
    j1 = Journal(str(tmp_path / "j1.sqlite3"))
    clv1 = S2ClvStore(str(tmp_path / "clv1.sqlite3"))
    for i in range(20):
        rid = f"r-ah-{i}"
        clv1.record_print(
            rfq_id=rid, quote_id=f"q:{rid}", band="primary", quote_price=0.75,
            fair_no=0.75, reserve=0.0, ts=NOW,
            legs=[{"ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": TIP, "p_quote": 0.50}],
            state=PRINT_VALID,
        )
        clv1.mark_filled(rid)
        if i < 19:
            clv1.record_leg_close(rid, 0, 0.52, closed_ts=TIP - 10.0)  # -0.02
        else:
            clv1.record_missing_close(rid, 0, TIP + 10.0)
    ev1 = clv1.evaluate_auto_halt(min_fills=20, threshold_cents=-1.5)
    assert ev1["tripped"] is True
    assert ev1["integrity_halt"] is False
    assert ev1["accumulated_fills"] == 20
    assert ev1["fills_fully_observed"] == 19
    assert ev1["fills_missing_closes"] == 1
    assert ev1["fills_excluded_not_fully_observed"] == 1
    clv1.close()
    j1.close()

    # Case B: 20 accumulated fills with 0 eligible -> integrity halt wired into runner/ledger!
    j2 = Journal(str(tmp_path / "j2.sqlite3"))
    clv2 = S2ClvStore(str(tmp_path / "clv2.sqlite3"))
    tape_path = tmp_path / "tape2.jsonl"
    _write_tape(tape_path, ts=NOW)
    eng2 = S2Engine(j2, cfg=_cfg(), armed=False, clock=lambda: NOW, state_dir=str(tmp_path))
    runner2 = S2Runner(
        engine=eng2, journal=j2, tape=TapeConsensus(str(tape_path)),
        espn_state=lambda: _snap(NOW), s2_cfg=_cfg(), clv_store=clv2, clock=lambda: NOW,
    )
    for i in range(20):
        rid = f"r-zi-{i}"
        dec = cand.Decision(cand.QUOTE, cand.QUOTE, rid, band="primary", arm="live",
                            fair_no=0.75, quote_price=0.75, tick_delta=0.0,
                            component_games=("nba:2026-12-26:CHI@MIA", "nba:2026-12-26:POR@BOS"),
                            component_id="c1", event_date="2026-12-26", resolved_quantity=2.0)
        legs = [{"ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "p_cons_yes": 0.50, "source_ts": NOW, "game_start_ts": TIP}]
        j2.record_decision(dec, legs, NOW)
        j2.persist_intent(
            quote_id=f"q:{rid}", decision_id=f"dec:{rid}", rfq_id=rid,
            price=0.75, quantity=2.0, reserved_fee=0.03, reserved_exposure=1.53,
            band="primary", component_id="c1", event_date="2026-12-26", fair_at_submission=0.75, ts=NOW,
        )
        j2.record_execution(
            execution_id=f"ex:{rid}", quote_id=f"q:{rid}", venue_execution_id=f"vx:{rid}",
            side="no", price=0.75, quantity=2.0, fee_actual=0.03, ts=NOW,
        )
        j2.set_quote_state(f"q:{rid}", Q_EXECUTED, NOW)
        clv2.record_print(
            rfq_id=rid, quote_id=f"q:{rid}", band="primary", quote_price=0.75,
            fair_no=0.75, reserve=0.0, ts=NOW,
            legs=[{"ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": TIP, "p_quote": 0.50}],
            state=PRINT_QUARANTINED, quarantine_reason="bad",
        )
        clv2.mark_filled(rid)

    runner2.clv_sweep(NOW + 1.0)
    assert runner2._clv_halt_tripped is True
    assert "integrity" in (runner2._clv_halt_reason or "")
    assert eng2.integrity_halted is True
    assert eng2.ledger.integrity_halted is True

    clv2.close()
    eng2.ledger.close()
    j2.close()


def test_s2_code6_readback_breach_race_execution_after_delete_is_booked(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeVenueTransport()
    # Venue-derived bound = 15.01 at $10/0.65; venue returns 40.00 -> breach!
    # Simulate race where delete fails / acceptance lands on venue before delete completes.
    t.readback_fp = "40.00"
    t.fail_delete_ids.add("vq-r-race")
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW, state_dir=str(tmp_path),
    )
    rfq = S2RFQInput("r-race", "MVE", (
        S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
        S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
    ), target_cost_dollars=10.0)
    d = eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW)
    assert d.reason == READBACK_BREACH
    assert "vq-r-race" in t.deleted
    assert eng.integrity_halted is True
    # Exposure is PRESERVED in Q_CANCEL_PENDING (not released!)
    assert j.get_quote("q:r-race")["state"] == Q_CANCEL_PENDING
    assert eng.ledger.get_quote_row("q:r-race")["state"] == "reserved"
    assert eng.ledger.snapshot(NOW)["concurrent_wc"] > 0.0

    # Requester acceptance landed BEFORE our delete reached the venue -> execution arrives!
    t.venue_quotes["vq-r-race"]["status"] = "executed"
    t.venue_quotes["vq-r-race"]["contracts_accepted_fp"] = "40.00"
    t.venue_quotes["vq-r-race"]["no_bid_dollars"] = "0.65"
    t.venue_quotes["vq-r-race"]["fee_actual"] = "0.64"
    t.venue_quotes["vq-r-race"]["order_id"] = "ord-race-1"

    eng.recovery_sweep(NOW + 1.0)
    assert j.get_quote("q:r-race")["state"] == Q_EXECUTED
    pos = eng.ledger.get_position_row("pos:ex:ord-race-1")
    assert pos is not None
    assert pos["quantity"] == pytest.approx(40.0)
    assert pos["state"] == "open"
    assert eng.ledger.snapshot(NOW + 1.0)["open_positions_wc"] == pytest.approx(40.0 * 0.65 + 0.64, abs=1e-4)

    eng.ledger.close()
    j.close()
