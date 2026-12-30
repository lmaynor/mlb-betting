"""Tests for OPS-226 S2 intake freshness shed, drop accounting, decided pre-check, and config."""

from __future__ import annotations

import json
import pytest

import admission as adm
import candidate as cand
from funnel import FunnelStore
from journal import Journal
from runner import KnownRFQSet, ParticipationRunner, WSEventPrefilter
from s2_config import S2Config, load_s2_config, s2_candidate_config
from s2_engine import S2Engine
from s2_runner import S2Runner, _record_stale_drops, run_s2_loop


NOW = 1798066800.0


class _StubJournal:
    def __init__(self, decisions: dict[str, dict] | None = None, raise_exc: Exception | None = None):
        self._decisions = dict(decisions or {})
        self._raise_exc = raise_exc
        self.calls: list[str] = []

    def decision_for_rfq(self, rfq_id: str) -> dict | None:
        self.calls.append(rfq_id)
        if self._raise_exc is not None:
            raise self._raise_exc
        return self._decisions.get(rfq_id)


class _StubOutageTracker:
    parked = False


class _StubEngine:
    def __init__(self):
        self.outage_tracker = _StubOutageTracker()


def _make_stub_runner(journal: _StubJournal, *, clock_fn=lambda: NOW) -> S2Runner:
    cfg = S2Config(require_probe_confirmation=False)
    return S2Runner(
        engine=_StubEngine(),
        journal=journal,
        tape=None,
        espn_state=lambda: None,
        cfg=s2_candidate_config(cfg),
        s2_cfg=cfg,
        clock=clock_fn,
        mono_clock=lambda: 100.0,
        parlay_client=None,
    )


def test_config_intake_freshness_bound_default_roundtrip_and_validation(tmp_path):
    cfg = S2Config()
    assert cfg.intake_freshness_bound_s == 15.0

    custom = S2Config(intake_freshness_bound_s=12.5)
    p = tmp_path / "s2_cfg.json"
    p.write_text(json.dumps(custom.as_dict()), encoding="utf-8")
    assert load_s2_config(p) == custom
    assert load_s2_config(custom.as_dict()).intake_freshness_bound_s == 12.5

    for bad_val in (0, 0.0, -0.001, -30.0, float("nan"), float("inf"), True, "30"):
        with pytest.raises(ValueError):
            S2Config(intake_freshness_bound_s=bad_val)  # type: ignore[arg-type]


def test_record_stale_drops_writes_funnel_and_logs(tmp_path):
    store = FunnelStore(str(tmp_path / "funnel.sqlite3"), defer_commits=True)
    logs: list[tuple[str, str, dict]] = []

    def log_fn(level: str, event: str, **kwargs):
        logs.append((level, event, kwargs))

    records = [
        {
            "rfq_id": "rfq-stale-sampled",
            "receipt_ts": NOW,
            "shed_ts": NOW + 45.25,
            "age_s": 45.25,
            "venue_age_s": 45.25,
            "queue_wait_s": 5.25,
            "created_ts": NOW - 40.0,
            "basis": "venue_created_ts",
            "drop_stage": "queue",
            "reason": "STALE_AT_INTAKE",
            "sampled": True,
        },
        {
            "rfq_id": "rfq-stale-plain",
            "receipt_ts": NOW + 1.0,
            "shed_ts": NOW + 33.5,
            "age_s": 32.5,
            "venue_age_s": 32.5,
            "queue_wait_s": 0.0,
            "created_ts": NOW - 31.5,
            "basis": "venue_created_ts",
            "drop_stage": "intake",
            "reason": "STALE_AT_INTAKE",
            "sampled": False,
        },
        {
            "rfq_id": "",
            "receipt_ts": NOW + 2.0,
            "shed_ts": NOW + 62.0,
            "age_s": 60.0,
            "venue_age_s": 60.0,
            "queue_wait_s": 0.0,
            "created_ts": None,
            "basis": "receipt_fallback",
            "drop_stage": "intake",
            "reason": "STALE_AT_INTAKE",
            "sampled": False,
        },
    ]

    try:
        n = _record_stale_drops(store, records, bound_s=15.0, log_fn=log_fn)
        store.flush()
        assert n == 3

        row_sampled = store.get_rfq("rfq-stale-sampled")
        assert row_sampled is not None
        assert row_sampled["decision_action"] == "ABSTAIN"
        assert row_sampled["decision_reason"] == "STALE_AT_INTAKE"
        assert row_sampled["decision_latency_ms"] == pytest.approx(5_250.0)
        assert row_sampled["audit_sample"] == 1
        assert row_sampled["first_seen_ts"] == pytest.approx(NOW)
        assert row_sampled["received_ts"] == pytest.approx(NOW)
        elig = json.loads(row_sampled["eligibility_json"])
        assert elig == [{
            "check": "intake_freshness",
            "result": "stale_at_intake",
            "venue_age_s": 45.25,
            "queue_wait_s": 5.25,
            "created_ts": NOW - 40.0,
            "bound_s": 15.0,
            "drop_stage": "queue",
            "basis": "venue_created_ts",
        }]

        row_plain = store.get_rfq("rfq-stale-plain")
        assert row_plain is not None
        assert row_plain["decision_reason"] == "STALE_AT_INTAKE"
        assert row_plain["decision_latency_ms"] == pytest.approx(0.0)
        assert row_plain["audit_sample"] == 0

        # Empty rfq_id writes no row
        count = store._conn.execute("SELECT COUNT(*) FROM funnel_rfqs").fetchone()[0]
        assert count == 2

        assert len(logs) == 1
        level, event, payload = logs[0]
        assert level == "info"
        assert event == "stale_at_intake"
        assert payload == {
            "dropped": 3,
            "funnel_recorded": 2,
            "max_venue_age_s": pytest.approx(60.0),
            "max_queue_wait_s": pytest.approx(5.25),
            "bound_s": 15.0,
        }
    finally:
        store.close()


def test_record_stale_drops_mixed_reasons_writes_both_funnel_and_logs(tmp_path):
    store = FunnelStore(str(tmp_path / "funnel_mixed.sqlite3"), defer_commits=True)
    logs: list[tuple[str, str, dict]] = []

    def log_fn(level: str, event: str, **kwargs):
        logs.append((level, event, kwargs))

    records = [
        {
            "rfq_id": "rfq-stale-1",
            "receipt_ts": NOW,
            "shed_ts": NOW + 2.0,
            "age_s": 20.0,
            "venue_age_s": 20.0,
            "queue_wait_s": 2.0,
            "created_ts": NOW - 18.0,
            "basis": "venue_created_ts",
            "drop_stage": "queue",
            "reason": "STALE_AT_INTAKE",
            "sampled": False,
        },
        {
            "rfq_id": "rfq-evicted-1",
            "receipt_ts": NOW,
            "shed_ts": NOW + 1.5,
            "age_s": 5.0,
            "venue_age_s": 5.0,
            "queue_wait_s": 1.5,
            "created_ts": NOW - 3.5,
            "basis": "venue_created_ts",
            "drop_stage": "queue",
            "reason": "RFQ_DELETED_EVICTED",
            "sampled": False,
        },
    ]

    try:
        n = _record_stale_drops(store, records, bound_s=15.0, log_fn=log_fn)
        store.flush()
        assert n == 2

        row_stale = store.get_rfq("rfq-stale-1")
        row_ev = store.get_rfq("rfq-evicted-1")
        assert row_stale["decision_reason"] == "STALE_AT_INTAKE"
        assert row_stale["decision_latency_ms"] == pytest.approx(2_000.0)
        assert row_ev["decision_reason"] == "RFQ_DELETED_EVICTED"
        assert row_ev["decision_latency_ms"] == pytest.approx(1_500.0)
        assert json.loads(row_ev["eligibility_json"])[0]["result"] == "rfq_deleted_evicted"

        events = {ev: payload for _lvl, ev, payload in logs}
        assert set(events) == {"stale_at_intake", "rfq_deleted_evicted"}
        assert events["stale_at_intake"]["dropped"] == 1
        assert events["stale_at_intake"]["max_queue_wait_s"] == pytest.approx(2.0)
        assert events["rfq_deleted_evicted"]["dropped"] == 1
        assert events["rfq_deleted_evicted"]["max_queue_wait_s"] == pytest.approx(1.5)
    finally:
        store.close()


def test_record_stale_drops_handles_none_funnel_and_empty_records():
    logs: list[tuple[str, str, dict]] = []

    def log_fn(level: str, event: str, **kwargs):
        logs.append((level, event, kwargs))

    assert _record_stale_drops(None, [], bound_s=15.0, log_fn=log_fn) == 0
    assert logs == []

    n = _record_stale_drops(
        None,
        [{
            "rfq_id": "rfq-1",
            "receipt_ts": NOW,
            "shed_ts": NOW + 40.0,
            "age_s": 40.0,
            "venue_age_s": 40.0,
            "queue_wait_s": 0.0,
            "created_ts": None,
            "basis": "receipt_fallback",
            "drop_stage": "intake",
            "reason": "STALE_AT_INTAKE",
            "sampled": False,
        }],
        bound_s=15.0,
        log_fn=log_fn,
    )
    assert n == 1
    assert len(logs) == 1
    assert logs[0] == (
        "info",
        "stale_at_intake",
        {
            "dropped": 1,
            "funnel_recorded": 0,
            "max_venue_age_s": pytest.approx(40.0),
            "max_queue_wait_s": pytest.approx(0.0),
            "bound_s": 15.0,
        },
    )


def test_prefilter_evicts_unknown_rfq_deleted_and_drops_stale_at_intake():
    dq = adm.DeadlineEventQueue(maxsize=10, clock=lambda: NOW, freshness_bound_s=15.0)
    known = KnownRFQSet()
    pf = WSEventPrefilter(dq, known, clock=lambda: NOW, admission_cfg=cand.CandidateConfig())

    # Unknown rfq_deleted still tombstones even though it returns False and is not queued.
    assert pf("rfq_deleted", {"id": "unknown-evict"}, NOW) is False
    assert dq.qsize() == 0
    assert dq.put_rfq_status(
        ("rfq_created", {"id": "unknown-evict", "created_ts": NOW}, NOW),
        klass=0, sort_key=NOW, deadline=None, sampled=False,
    ) == "deleted"

    # rfq_created with old created_ts drops at intake and bumps stale_at_intake admission count.
    nba_stale_msg = {
        "id": "stale-nba",
        "created_ts": NOW - 3600.0,
        "mve_selected_legs": [{"event_ticker": "KXNBAGAME-26DEC30LALBOS", "market_ticker": "M1"}],
    }
    assert pf("rfq_created", nba_stale_msg, NOW) is False
    assert dq.qsize() == 0
    m0 = int(NOW // 60) * 60
    adm_counts = pf.drain_admission_counts()
    assert adm_counts[m0]["stale_at_intake"] == 1

    # Deleted rfq_created via prefilter bumps rfq_deleted_evicted admission count.
    nba_deleted_msg = {
        "id": "unknown-evict",
        "created_ts": NOW,
        "mve_selected_legs": [{"event_ticker": "KXNBAGAME-26DEC30LALBOS", "market_ticker": "M2"}],
    }
    assert pf("rfq_created", nba_deleted_msg, NOW) is False
    assert dq.qsize() == 0
    adm_counts2 = pf.drain_admission_counts()
    assert adm_counts2[m0]["rfq_deleted_evicted"] == 1


def test_handle_event_precheck_skips_already_decided(monkeypatch):
    journal = _StubJournal({"rfq-dup": {"action": "ABSTAIN", "reason": "R_EXISTING"}})
    runner = _make_stub_runner(journal)
    assert runner.counters["skipped_already_decided"] == 0
    assert runner.counters["stale_at_intake"] == 0

    def _boom(*args, **kwargs):
        raise AssertionError("base handle_event must not be called for already-decided RFQ")

    monkeypatch.setattr(ParticipationRunner, "handle_event", _boom)

    dec = runner.handle_event("rfq_created", {"id": "rfq-dup"}, received_ts=NOW)
    assert dec == cand.Decision("ABSTAIN", "R_EXISTING", "rfq-dup")
    assert runner.counters["skipped_already_decided"] == 1
    assert journal.calls == ["rfq-dup"]


def test_handle_event_precheck_delegates_when_undecided_or_on_error(monkeypatch):
    sentinel = object()
    monkeypatch.setattr(ParticipationRunner, "handle_event", lambda *a, **kw: sentinel)

    journal_none = _StubJournal({})
    runner_none = _make_stub_runner(journal_none)
    out = runner_none.handle_event("rfq_created", {"rfq_id": "rfq-new"}, received_ts=NOW)
    assert out is sentinel
    assert runner_none.counters["skipped_already_decided"] == 0
    assert journal_none.calls == ["rfq-new"]

    journal_err = _StubJournal(raise_exc=RuntimeError("db locked"))
    runner_err = _make_stub_runner(journal_err)
    out_err = runner_err.handle_event("rfq_created", {"id": "rfq-err"}, received_ts=NOW)
    assert out_err is sentinel
    assert runner_err.counters["skipped_already_decided"] == 0
    assert journal_err.calls == ["rfq-err"]


def test_run_s2_loop_drains_stale_records_with_and_without_funnel(tmp_path):
    for use_funnel in (True, False):
        cur_now = [NOW]
        j = Journal(str(tmp_path / f"journal_{use_funnel}.sqlite3"))
        cfg = S2Config(require_probe_confirmation=False, intake_freshness_bound_s=30.0)
        eng = S2Engine(
            j, cfg=cfg, transport=None, armed=False, env={},
            clock=lambda: cur_now[0], mono_clock=lambda: 100.0, state_dir=str(tmp_path),
        )
        funnel = (
            FunnelStore(str(tmp_path / f"funnel_{use_funnel}.sqlite3"), defer_commits=True)
            if use_funnel
            else None
        )
        logs: list[tuple[str, str, dict]] = []

        def log_fn(level: str, event: str, **kwargs):
            logs.append((level, event, kwargs))

        runner = S2Runner(
            engine=eng, journal=j, tape=None, espn_state=lambda: None,
            cfg=s2_candidate_config(cfg), s2_cfg=cfg, funnel=funnel,
            log_fn=log_fn, clock=lambda: cur_now[0], mono_clock=lambda: 100.0,
            parlay_client=None,
        )
        dq = adm.DeadlineEventQueue(
            maxsize=10, clock=lambda: cur_now[0], freshness_bound_s=cfg.intake_freshness_bound_s,
        )
        dq.put_rfq(
            ("rfq_created", {"id": "rfq-loop-stale"}, NOW),
            klass=0, sort_key=NOW, deadline=None, sampled=False,
        )
        # Advance past freshness bound so ev_queue.get sheds the item on the first loop tick.
        cur_now[0] = NOW + 45.0

        run_s2_loop(
            runner,
            ev_queue=dq,
            funnel=funnel,
            clock=lambda: cur_now[0],
            max_iterations=1,
            poll_timeout_s=0.0,
            close_stores_on_exit=False,
            run_startup_recovery=False,
            force_due_on_start=True,
        )

        try:
            assert runner.counters["stale_at_intake"] == 1
            stale_logs = [entry for entry in logs if entry[1] == "stale_at_intake"]
            assert len(stale_logs) == 1
            assert stale_logs[0][2]["dropped"] == 1
            if funnel is not None:
                funnel.flush()
                row = funnel.get_rfq("rfq-loop-stale")
                assert row is not None
                assert row["decision_reason"] == "STALE_AT_INTAKE"
                assert stale_logs[0][2]["funnel_recorded"] == 1
            else:
                assert stale_logs[0][2]["funnel_recorded"] == 0
        finally:
            if funnel is not None:
                funnel.close()
            eng.ledger.close()
            j.close()
