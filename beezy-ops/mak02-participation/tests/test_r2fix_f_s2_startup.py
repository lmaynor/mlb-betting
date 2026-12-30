"""Tests for R2 Fix Brief F: S2 startup ledger bug, arming gate, periodic recovery, operating-day completeness."""

from __future__ import annotations

from datetime import datetime, timedelta
import json
import pytest

import candidate as cand
import s2_runner
from admission import DeadlineEventQueue, GameScheduleCache
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from funnel import FunnelStore, FunnelWriter
from journal import (
    Journal,
    Q_CANCELLED,
    Q_CANCEL_PENDING,
    Q_SEND_UNCERTAIN,
    Q_UNSENT,
)
from mlb.execution.kalshi.client import PROD_QUOTES_ARM_ENV
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from runner import KnownRFQSet, MetricsRecorder
from s2_clv import PRINT_VALID, S2ClvStore
from s2_config import S2Config, s2_candidate_config
from s2_decide import S2LegInput, S2RFQInput
from s2_engine import S2Engine
from s2_read import (
    VERDICT_INCONCLUSIVE,
    VERDICT_MET,
    build_read,
)
from s2_risk import S2RiskLedger
from s2_runner import (
    RECOVERY_SWEEP_INTERVAL_S,
    S2Runner,
    run_s2_loop,
)

NOW = 1798300000.0
BASE_DAY = datetime(2027, 1, 1, 18, 0, tzinfo=cand.ET)


class _StubClient:
    def __init__(self, venue_quotes: dict[str, dict] | None = None):
        self.venue_quotes = dict(venue_quotes or {})
        self.deleted: list[str] = []
        self.last_429 = None

    def get_quotes(self, status: str = "open"):
        return [dict(r) for r in self.venue_quotes.values() if r.get("status") == status]

    def get_quote(self, venue_quote_id: str):
        return self.venue_quotes.get(venue_quote_id)

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)
        if venue_quote_id in self.venue_quotes:
            self.venue_quotes[venue_quote_id]["status"] = "cancelled"

    def get_settlements(self):
        return []


class _FakeEspn:
    def __init__(self, *args, **kwargs):
        pass

    def poll_once(self):
        pass

    def start(self):
        pass

    def stop(self):
        pass

    def snapshot(self):
        return GameStateSnapshot(games={}, fetched_at=NOW)


class _FakeStream:
    connects = 0

    def __init__(self, *args, **kwargs):
        pass

    async def run(self):
        return None

    def stop(self):
        pass


def _stub_main_deps(monkeypatch, client_factory, loop_fn):
    monkeypatch.delenv(ENABLE_ENV_FLAG, raising=False)
    monkeypatch.delenv(PROD_QUOTES_ARM_ENV, raising=False)
    monkeypatch.setattr(s2_runner, "load_kalshi_credentials", lambda _env: ("kid", b"pem"))
    monkeypatch.setattr(s2_runner, "_build_client", lambda env, _arm, _k, _p: (client_factory(), env))
    monkeypatch.setattr(s2_runner, "load_private_key", lambda _pem: object())
    monkeypatch.setattr(s2_runner, "EspnGameStatePoller", _FakeEspn)
    monkeypatch.setattr(s2_runner, "KalshiRFQStream", _FakeStream)
    monkeypatch.setattr(s2_runner, "run_s2_loop", loop_fn)


def _rfq(rfq_id: str) -> S2RFQInput:
    return S2RFQInput(
        rfq_id=rfq_id,
        market_ticker="KXMVECROSS-S2",
        legs=(
            S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
        ),
        # $10 budget: venue-derived bound at 0.65 is 15.01, so the fake
        # venue's 15.00 readback verifies (Amendment 1).
        target_cost_dollars=10.0,
    )


def _seed_fills(
    j: Journal,
    clv: S2ClvStore,
    *,
    day_offsets: list[int],
    fills_per_day: int,
    slate_day_offsets: list[int] | None = None,
    cashflow: float = 1.50,
    n_games: int = 10,
):
    idx = 0
    for pos_i, d_off in enumerate(day_offsets):
        exec_dt = BASE_DAY + timedelta(days=d_off)
        exec_day_str = exec_dt.date().isoformat()
        exec_ts = exec_dt.timestamp()
        slate_off = slate_day_offsets[pos_i] if slate_day_offsets is not None else d_off
        slate_dt = BASE_DAY + timedelta(days=slate_off)
        slate_day_str = slate_dt.date().isoformat()
        tip_ts = slate_dt.timestamp() + 3600.0
        for _ in range(fills_per_day):
            idx += 1
            rid = f"rfq-{idx}"
            g1 = f"nba:{slate_day_str}:G{idx % n_games}A@G{idx % n_games}B"
            g2 = f"nba:{slate_day_str}:H{(idx + 1) % n_games}A@H{(idx + 1) % n_games}B"
            dec = cand.Decision(
                cand.QUOTE, cand.QUOTE, rid,
                band="primary", arm="live", fair_no=0.75, quote_price=0.75,
                tick_delta=0.0, component_games=(g1, g2), component_id="c1",
                event_date=slate_day_str, resolved_quantity=10.0,
            )
            legs = [
                {"ticker": f"TK1-{idx}", "side": "yes", "game_key": g1, "p_cons_yes": 0.50, "source_ts": exec_ts, "game_start_ts": tip_ts},
                {"ticker": f"TK2-{idx}", "side": "no", "game_key": g2, "p_cons_yes": 0.50, "source_ts": exec_ts, "game_start_ts": tip_ts},
            ]
            j.record_decision(dec, legs, exec_ts)
            qid = f"q:{rid}"
            j.persist_intent(
                quote_id=qid, decision_id=f"dec:{rid}", rfq_id=rid,
                price=0.75, quantity=10.0, reserved_fee=0.14, reserved_exposure=7.64,
                band="primary", component_id="c1", event_date=exec_day_str,
                fair_at_submission=0.75, ts=exec_ts,
            )
            j.mark_sent(qid, f"vq-{rid}", exec_ts)
            pos_id = j.record_execution(
                execution_id=f"ex-{rid}", quote_id=qid, venue_execution_id=f"vx-{rid}",
                side="no", price=0.75, quantity=10.0, fee_actual=0.14, ts=exec_ts + 1.0,
            )
            j.set_quote_state(qid, "executed", exec_ts + 1.0)
            j.settle_position(pos_id, "no_win" if cashflow >= 0 else "yes_win", cashflow, tip_ts + 7200.0)
            j.mark_reconciled(pos_id, tip_ts + 7201.0)
            clv.record_print(
                rfq_id=rid, quote_id=qid, band="primary", quote_price=0.75,
                fair_no=0.75, reserve=0.0, ts=exec_ts,
                legs=[
                    {"ticker": f"TK1-{idx}", "side": "yes", "game_key": g1, "start_ts": tip_ts, "p_quote": 0.50},
                    {"ticker": f"TK2-{idx}", "side": "no", "game_key": g2, "start_ts": tip_ts, "p_quote": 0.50},
                ],
                state=PRINT_VALID,
            )
            clv.mark_filled(rid)
            clv.record_leg_close(rid, 0, 0.48, closed_ts=tip_ts - 60.0)
            clv.record_leg_close(rid, 1, 0.48, closed_ts=tip_ts - 60.0)


# ---- Fix F1: main() startup reads halt status before closing ledger ----

def test_r2fix_f1_main_startup_clean_does_not_raise(tmp_path, monkeypatch):
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text("", encoding="utf-8")

    seen: list[dict] = []

    def _fake_loop(runner, **kwargs):
        seen.append({
            "armed": runner.engine.armed,
            "integrity_halted": runner.engine.integrity_halted,
            "killed": runner.journal.killed,
        })
        if kwargs.get("funnel") is not None:
            kwargs["funnel"].close()
        if kwargs.get("clv_store") is not None:
            kwargs["clv_store"].close()
        runner.engine.ledger.close()
        runner.journal.close()
        if kwargs.get("logger") is not None:
            kwargs["logger"].close()
        return 0

    _stub_main_deps(monkeypatch, _StubClient, _fake_loop)

    j_armed = tmp_path / "armed" / "journal.sqlite3"
    rc_arm = s2_runner.main([
        "--env", "demo", "--arm",
        "--journal", str(j_armed),
        "--tape", str(tape_path),
        "--log", str(tmp_path / "armed" / "runner.log"),
    ])
    assert rc_arm == 0
    assert len(seen) == 1
    assert seen[0] == {"armed": True, "integrity_halted": False, "killed": False}

    j_obs = tmp_path / "obs" / "journal.sqlite3"
    rc_obs = s2_runner.main([
        "--env", "demo",
        "--journal", str(j_obs),
        "--tape", str(tape_path),
        "--log", str(tmp_path / "obs" / "runner.log"),
    ])
    assert rc_obs == 0
    assert len(seen) == 2
    assert seen[1] == {"armed": False, "integrity_halted": False, "killed": False}


def test_r2fix_f1_main_startup_halted_stays_disarmed(tmp_path, monkeypatch):
    state_dir = tmp_path / "halted"
    state_dir.mkdir()
    j_path = state_dir / "journal.sqlite3"
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text("", encoding="utf-8")

    # Trip integrity halt ONLY in S2RiskLedger (absent from journal meta) to verify
    # pre_arm_engine.integrity_halted is evaluated while the ledger is open.
    j = Journal(str(j_path))
    ledger = S2RiskLedger(str(state_dir / "s2_risk.sqlite3"), cfg=S2Config(require_probe_confirmation=False))
    ledger.trip_integrity_halt("ledger_only_integrity_halt")
    assert j.meta_get("s2_integrity_halt") is None
    ledger.close()
    j.close()

    def _fail_loop(*args, **kwargs):
        raise AssertionError("run_s2_loop must not start when pre-arm recovery detects halt")

    _stub_main_deps(monkeypatch, _StubClient, _fail_loop)
    rc = s2_runner.main([
        "--env", "demo", "--arm",
        "--journal", str(j_path),
        "--tape", str(tape_path),
        "--log", str(state_dir / "runner.log"),
    ])
    assert rc == 0
    st = json.loads((state_dir / "runner_status.json").read_text())
    assert st["mode"] == "halted_before_arm"
    assert st["armed"] is False
    assert st["integrity_halted"] is True

    # Legacy risk DB carrying a clv_halt row in risk_meta must NOT block startup
    # after Luc's Dec 30, 2026 ruling (Neon hard-stop list is exhaustive).
    import sqlite3

    clv_dir = tmp_path / "clv_halted"
    clv_dir.mkdir()
    j2_path = clv_dir / "journal.sqlite3"
    risk2_path = clv_dir / "s2_risk.sqlite3"
    j2 = Journal(str(j2_path))
    l2 = S2RiskLedger(str(risk2_path), cfg=S2Config(require_probe_confirmation=False))
    l2.close()
    j2.close()

    conn = sqlite3.connect(str(risk2_path))
    conn.execute(
        "INSERT OR REPLACE INTO risk_meta (key, value) VALUES (?, ?)",
        ("clv_halt", "legacy_clv_halt"),
    )
    conn.commit()
    conn.close()

    seen: list[dict] = []

    def _pass_loop(runner, **kwargs):
        seen.append({
            "armed": runner.engine.armed,
            "integrity_halted": runner.engine.integrity_halted,
            "killed": runner.journal.killed,
        })
        if kwargs.get("status_path") is not None:
            s2_runner.write_status_file(kwargs["status_path"], runner.status_payload(ws_connects=0))
        if kwargs.get("funnel") is not None:
            kwargs["funnel"].close()
        if kwargs.get("clv_store") is not None:
            kwargs["clv_store"].close()
        runner.engine.ledger.close()
        runner.journal.close()
        if kwargs.get("logger") is not None:
            kwargs["logger"].close()
        return 0

    _stub_main_deps(monkeypatch, _StubClient, _pass_loop)
    rc2 = s2_runner.main([
        "--env", "demo", "--arm",
        "--journal", str(j2_path),
        "--tape", str(tape_path),
        "--log", str(clv_dir / "runner.log"),
    ])
    assert rc2 == 0
    assert len(seen) == 1
    assert seen[0] == {"armed": True, "integrity_halted": False, "killed": False}
    st2 = json.loads((clv_dir / "runner_status.json").read_text())
    assert st2.get("mode") != "halted_before_arm"
    assert "clv_halted" not in st2
    assert "clv_halt" not in st2["ledger"]


# ---- Fix F2: arming gated on all_terminal; periodic recovery runs without kill ----

def test_r2fix_f2_startup_unresolved_recovery_blocks_arming(tmp_path, monkeypatch):
    state_dir = tmp_path / "unresolved"
    state_dir.mkdir()
    j_path = state_dir / "journal.sqlite3"
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text("", encoding="utf-8")

    # Seed a non-killed ambiguous send (Q_SEND_UNCERTAIN) with venue absent:
    # 1st pre-arm recovery round leaves it Q_SEND_UNCERTAIN -> all_terminal=False.
    class _SendUncertainTransport(_StubClient):
        def send_quote(self, rfq_id, yes_bid, no_bid):
            raise TimeoutError("ambiguous send")

    j = Journal(str(j_path))
    t = _SendUncertainTransport()
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW, state_dir=str(state_dir))
    eng.process_rfq(_rfq("r-unc-block"), snapshot_ts=NOW, now=NOW)
    assert j.get_quote("q:r-unc-block")["state"] == Q_SEND_UNCERTAIN
    assert j.killed is False
    eng.ledger.close()
    j.close()

    def _fail_loop(*args, **kwargs):
        raise AssertionError("run_s2_loop must not arm or start when pre_arm_recovery.all_terminal is False")

    _stub_main_deps(monkeypatch, _StubClient, _fail_loop)
    rc = s2_runner.main([
        "--env", "demo", "--arm",
        "--journal", str(j_path),
        "--tape", str(tape_path),
        "--log", str(state_dir / "runner.log"),
    ])
    assert rc == 0

    j_check = Journal(str(j_path))
    evs = j_check._c.execute(
        "SELECT payload_json FROM events WHERE kind = 's2_arm_blocked_unresolved_recovery'"
    ).fetchall()
    assert len(evs) == 1
    payload = json.loads(evs[0]["payload_json"])
    assert payload["all_terminal"] is False
    assert payload["unresolved_count"] == 1
    assert payload["counts_by_state"][Q_SEND_UNCERTAIN] == 1
    j_check.close()

    st = json.loads((state_dir / "runner_status.json").read_text())
    assert st["mode"] == "arm_blocked_unresolved_recovery"
    assert st["armed"] is False


def test_r2fix_f2_periodic_recovery_runs_without_kill(tmp_path):
    class _PeriodicRecoveryTransport(_StubClient):
        def __init__(self):
            super().__init__()
            self.fail_send_ids: set[str] = set()
            self.fail_delete_ids: set[str] = set()
            self.market_status = "active"

        def send_quote(self, rfq_id, yes_bid, no_bid):
            if rfq_id in self.fail_send_ids:
                raise TimeoutError("ambiguous send")
            vid = f"vq-{rfq_id}"
            self.venue_quotes[vid] = {"id": vid, "rfq_id": rfq_id, "status": "open", "no_contracts_fp": "15.00"}
            return vid, 5.0

        def delete_quote(self, venue_quote_id):
            self.deleted.append(venue_quote_id)
            if venue_quote_id in self.fail_delete_ids:
                raise RuntimeError("transient delete failure")
            if venue_quote_id in self.venue_quotes:
                self.venue_quotes[venue_quote_id]["status"] = "cancelled"

        def confirm_quote(self, venue_quote_id, rfq_id, *, deadline_mono=None):
            pass

        def get_market(self, ticker):
            return {"ticker": ticker, "status": self.market_status}

    j = Journal(str(tmp_path / "journal.sqlite3"))
    t = _PeriodicRecoveryTransport()
    cur_now = [NOW]
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(
        j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: cur_now[0], mono_clock=lambda: 100.0, state_dir=str(tmp_path),
    )
    cand_cfg = s2_candidate_config(cfg)
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text("", encoding="utf-8")
    tape = TapeConsensus(str(tape_path))
    funnel = FunnelWriter(FunnelStore(str(tmp_path / "funnel.sqlite3"), defer_commits=True))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    runner = S2Runner(
        engine=eng, journal=j, tape=tape,
        espn_state=lambda: GameStateSnapshot(games={}, fetched_at=cur_now[0]),
        client=t, transport=t, cfg=cand_cfg, s2_cfg=cfg,
        funnel=funnel, known_rfqs=KnownRFQSet(), metrics=MetricsRecorder(),
        clv_store=clv, clock=lambda: cur_now[0], mono_clock=lambda: 100.0,
    )

    # 1. Non-killed ambiguous send absent from venue
    t.fail_send_ids.add("r-per-unc")
    eng.process_rfq(_rfq("r-per-unc"), snapshot_ts=NOW, now=NOW)
    assert j.get_quote("q:r-per-unc")["state"] == Q_SEND_UNCERTAIN

    # 2. Non-killed failed cancel leaving Q_CANCEL_PENDING
    j.meta_del("sends_paused")
    eng.process_rfq(_rfq("r-per-del"), snapshot_ts=NOW, now=NOW)
    t.fail_delete_ids.add("vq-r-per-del")
    eng.request_cancel("q:r-per-del", "fair_fall", NOW)
    assert j.get_quote("q:r-per-del")["state"] == Q_CANCEL_PENDING
    assert j.killed is False

    # Clear delete failure before periodic loop runs; advance clock across 2 recovery intervals
    t.fail_delete_ids.clear()
    # Iteration 1 at NOW -> sets next_recovery = NOW + RECOVERY_SWEEP_INTERVAL_S
    # Iteration 2 at NOW + RECOVERY_SWEEP_INTERVAL_S -> 1st recovery sweep (resolves Q_CANCEL_PENDING, 1st absent round for Q_SEND_UNCERTAIN)
    # Iteration 3 at NOW + RECOVERY_SWEEP_INTERVAL_S + 125.0 -> 2nd recovery sweep (>=120s grace -> resolves Q_SEND_UNCERTAIN -> Q_UNSENT)
    loop_times = iter([
        NOW,                              # loop start
        NOW,                              # iter 1
        NOW + RECOVERY_SWEEP_INTERVAL_S,  # iter 2 (due!)
        NOW + RECOVERY_SWEEP_INTERVAL_S + 125.0,  # iter 3 (due, >=120s!)
        NOW + RECOVERY_SWEEP_INTERVAL_S + 126.0,  # shutdown
    ])

    def _step_clock():
        return next(loop_times, NOW + RECOVERY_SWEEP_INTERVAL_S + 126.0)

    rc = run_s2_loop(
        runner,
        ev_queue=DeadlineEventQueue(maxsize=10),
        schedule_cache=GameScheduleCache(),
        espn_snapshot=lambda: GameStateSnapshot(games={}, fetched_at=NOW),
        funnel=funnel,
        metrics=runner.metrics,
        clv_store=clv,
        clock=_step_clock,
        max_iterations=3,
        poll_timeout_s=0.0,
        close_stores_on_exit=False,
        run_startup_recovery=False,
        force_due_on_start=False,
    )
    assert rc == 0
    assert j.killed is False
    assert j.get_quote("q:r-per-del")["state"] == Q_CANCELLED
    assert j.get_quote("q:r-per-unc")["state"] == Q_UNSENT
    assert eng.ledger.snapshot(NOW + 200.0)["concurrent_wc"] == 0.0

    rec_evs = j._c.execute("SELECT id FROM events WHERE kind = 's2_recovery_protocol'").fetchall()
    assert len(rec_evs) >= 2

    funnel.close()
    clv.close()
    eng.ledger.close()
    j.close()


# ---- Fix F3: operating-day projection completeness ----

def test_r2fix_f3_missing_operating_day_makes_projection_inconclusive(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))

    # 100 settled valid profitable fills across 10 days (Jan 1..Jan 10)
    _seed_fills(j, clv, day_offsets=list(range(10)), fills_per_day=10, cashflow=1.50)

    # Part A: nonempty s2_operating_day WITHOUT runner start/stop window -> INCONCLUSIVE!
    for d in range(10):
        day_dt = BASE_DAY + timedelta(days=d)
        j.event("s2_operating_day", day_dt.date().isoformat(), {"day": day_dt.date().isoformat()}, day_dt.timestamp())

    rep_no_window = build_read(clv, j, now=(BASE_DAY + timedelta(days=10)).timestamp())
    assert rep_no_window["projection_bar"]["verdict"] == VERDICT_INCONCLUSIVE
    assert rep_no_window["verdicts"]["projection_bar"] == VERDICT_INCONCLUSIVE
    assert rep_no_window["projection_bar"]["reason"] == "operating_day_coverage_incomplete"

    # Part B: service-active window Jan 1..Jan 10, but Jan 5 (day index 4) has NO s2_operating_day -> INCONCLUSIVE with missing date!
    j2 = Journal(str(tmp_path / "j2.sqlite3"))
    clv2 = S2ClvStore(str(tmp_path / "clv2.sqlite3"))
    _seed_fills(j2, clv2, day_offsets=[0, 1, 2, 3, 5, 6, 7, 8, 9], fills_per_day=12, cashflow=1.50)
    start_ts = BASE_DAY.timestamp()
    stop_ts = (BASE_DAY + timedelta(days=9)).timestamp() + 3600.0
    j2.event("s2_runner_start", BASE_DAY.date().isoformat(), {"day": BASE_DAY.date().isoformat(), "armed": True}, start_ts)
    j2.event("s2_runner_stop", (BASE_DAY + timedelta(days=9)).date().isoformat(), {"day": (BASE_DAY + timedelta(days=9)).date().isoformat(), "armed": True}, stop_ts)
    for d in [0, 1, 2, 3, 5, 6, 7, 8, 9]:  # missing day 4 (2027-01-05)
        day_dt = BASE_DAY + timedelta(days=d)
        j2.event("s2_operating_day", day_dt.date().isoformat(), {"day": day_dt.date().isoformat()}, day_dt.timestamp())

    rep_gap = build_read(clv2, j2, now=stop_ts)
    assert rep_gap["projection_bar"]["verdict"] == VERDICT_INCONCLUSIVE
    assert rep_gap["verdicts"]["projection_bar"] == VERDICT_INCONCLUSIVE
    assert rep_gap["projection_bar"]["reason"] == "operating_day_coverage_incomplete"
    assert rep_gap["projection_bar"]["coverage_complete"] is False
    assert rep_gap["projection_bar"]["missing_operating_days"] == ["2027-01-05"]
    assert rep_gap["projection_bar"]["expected_operating_days_count"] == 10
    assert rep_gap["projection_bar"]["operating_days_count"] == 9

    clv2.close()
    j2.close()
    clv.close()
    j.close()


def test_r2fix_f3_zero_fill_day_counts_and_slate_dates_not_unioned(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))

    # Service-active window spans 10 days (2027-01-01 .. 2027-01-10), all 10 operating days recorded.
    start_ts = BASE_DAY.timestamp()
    stop_ts = (BASE_DAY + timedelta(days=9)).timestamp() + 3600.0
    j.event("s2_runner_start", BASE_DAY.date().isoformat(), {"day": BASE_DAY.date().isoformat(), "armed": True}, start_ts)
    j.event("s2_runner_stop", (BASE_DAY + timedelta(days=9)).date().isoformat(), {"day": (BASE_DAY + timedelta(days=9)).date().isoformat(), "armed": True}, stop_ts)
    for d in range(10):
        day_dt = BASE_DAY + timedelta(days=d)
        j.event("s2_operating_day", day_dt.date().isoformat(), {"day": day_dt.date().isoformat()}, day_dt.timestamp())

    # 104 fills executed across days 0..7 (days 8 and 9 are zero-fill recorded operating days!),
    # with some fills having slate dates OUTSIDE the operating window (days 11 and 12).
    _seed_fills(
        j,
        clv,
        day_offsets=list(range(8)),
        slate_day_offsets=[0, 1, 2, 3, 4, 5, 11, 12],
        fills_per_day=13,
        cashflow=1.50,
    )

    # Venue-truth gate (evidence build): MET now requires a complete, clean
    # identifier-level venue reconciliation input.
    clean_vr = {
        "complete": True,
        "executions_total": 104,
        "executions_matched": 104,
        "unreconciled_execution_ids": [],
        "discrepancies": [],
        "venue_only_fills": [],
    }
    rep = build_read(clv, j, now=stop_ts, venue_reconciliation=clean_vr)
    pb = rep["projection_bar"]
    assert pb["verdict"] == VERDICT_MET
    assert pb["coverage_complete"] is True
    assert pb["missing_operating_days"] == []
    assert pb["operating_days_count"] == 10  # NOT 12 (slate dates 2027-01-12/13 NOT unioned!)
    assert pb["zero_fill_operating_days"] == 2
    assert pb["operating_days_source"] == "journal_service_window"
    # 104 fills * $1.50 = $156.00 across 10 operating days -> $15.60/day -> $468.00/month
    assert pb["total_settled_pnl"] == pytest.approx(156.0)
    assert pb["mean_daily_pnl"] == pytest.approx(15.6)
    assert pb["projected_monthly_net"] == pytest.approx(468.0)

    clv.close()
    j.close()
