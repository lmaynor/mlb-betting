"""Tests for OPS-226 S2 Stage 3 canonical funnel, admission claim-once, and fast-screen parity."""

from __future__ import annotations

import json
import queue

import pytest

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
import admission as adm
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from funnel import FunnelStore
from journal import (
    FUNNEL_OUTCOME_DECIDED,
    FUNNEL_OUTCOME_FAST_ABSTAINED,
    FUNNEL_OUTCOME_SHED_STALE,
    Journal,
)
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from runner import IntakeOutcomeSink, KnownRFQSet, WSEventPrefilter
from s2_config import S2Config, s2_candidate_config
from s2_decide import (
    S2_ABSTAIN,
    S2_FV_MISSING,
    S2_QUANTITY_OUT_OF_RANGE,
    S2_QUOTE,
    S2_SAME_GAME,
)
from s2_engine import S2Engine
from s2_runner import S2Runner

NOW = 1798560000.0  # 2026-12-29T16:00:00Z
TIP = NOW + 3600.0  # 2026-12-29T17:00:00Z


class _RecordingTransport:
    def __init__(self, no_contracts_fp: str = "5.00"):
        self._no_contracts_fp = no_contracts_fp
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"vq-{rfq_id}", 5.0

    def get_quote(self, venue_quote_id: str):
        return {"id": venue_quote_id, "no_contracts_fp": self._no_contracts_fp}

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono: float | None = None):
        self.confirmed.append((venue_quote_id, rfq_id))

    def get_market(self, ticker: str):
        return {"ticker": ticker, "status": "active"}


def _complete_tape_rows(now: float = NOW) -> list[dict]:
    rows = []
    for tk, p, ev in (
        ("LEG1", 0.70, "nba:2026-12-29-CHI-MIA"),
        ("LEG2", 0.50, "nba:2026-12-29-POR-BOS"),
    ):
        for book in ("dk", "fd", "mgm"):
            rows.append({
                "tk": tk, "book": book, "side": "yes", "prob": p, "t": now,
                "bb_event": ev, "period": "full", "removed": False,
                "is_placeholder_cap": False, "player": None,
            })
            rows.append({
                "tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": now,
                "bb_event": ev, "period": "full", "removed": False,
                "is_placeholder_cap": False, "player": None,
            })
    return rows


def _make_snap(tip: float = TIP, fetched_at: float = NOW) -> GameStateSnapshot:
    return GameStateSnapshot(
        games={
            "nba:2026-12-29:CHI@MIA": GameState(
                "nba:2026-12-29:CHI@MIA", "e1", tip, "pre", "STATUS_SCHEDULED", "MIA", "CHI"
            ),
            "nba:2026-12-29:POR@BOS": GameState(
                "nba:2026-12-29:POR@BOS", "e2", tip, "pre", "STATUS_SCHEDULED", "BOS", "POR"
            ),
        },
        fetched_at=fetched_at,
    )


def _make_runner(
    root,
    *,
    tape_rows: list[dict] | None = None,
    snap: GameStateSnapshot | None = None,
    with_funnel: bool = True,
):
    root.mkdir(parents=True, exist_ok=True)
    tape_path = root / "tape.jsonl"
    content = "" if not tape_rows else ("\n".join(json.dumps(r) for r in tape_rows) + "\n")
    tape_path.write_text(content, encoding="utf-8")
    tape = TapeConsensus(str(tape_path), catalog_path="")
    j = Journal(str(root / "journal.sqlite3"))
    t = _RecordingTransport()
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(
        j,
        cfg=cfg,
        transport=t,
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
        mono_clock=lambda: 100.0,
        state_dir=str(root),
    )
    funnel = FunnelStore(str(root / "funnel.sqlite3")) if with_funnel else None
    espn_snap = _make_snap() if snap is None else snap
    runner = S2Runner(
        engine=eng,
        journal=j,
        tape=tape,
        espn_state=lambda: espn_snap,
        client=t,
        transport=t,
        s2_cfg=cfg,
        funnel=funnel,
        known_rfqs=KnownRFQSet(),
        funnel_retention=True,
        clock=lambda: NOW,
        mono_clock=lambda: 100.0,
        prop_serving_dir=str(root / "empty_serving"),
        parlay_client=None,
    )
    return j, t, eng, funnel, runner


def _close_runner(j, eng, funnel):
    if funnel is not None:
        funnel.close()
    eng.ledger.close()
    j.close()


# --- 1. Duplicate precedes stale ---

def test_admission_claim_duplicate_precedes_stale():
    clock = [NOW]
    dq = adm.DeadlineEventQueue(
        maxsize=10,
        clock=lambda: clock[0],
        freshness_bound_s=15.0,
        claim_limit=100,
    )
    item = ("rfq_created", {"id": "dup-stale-1", "created_ts": NOW - 60.0}, NOW)
    assert dq.put_rfq_status(item, klass=0, sort_key=NOW, deadline=None, sampled=False) == "stale"
    assert dq.put_rfq_status(item, klass=0, sort_key=NOW, deadline=None, sampled=False) == "duplicate"
    records = dq.drain_stale_records()
    assert [r["reason"] for r in records] == ["STALE_AT_INTAKE", "DUPLICATE_RFQ"]


# --- 2. Claim released on full ---

def test_admission_claim_released_on_full():
    clock = [NOW]
    dq = adm.DeadlineEventQueue(
        maxsize=1,
        clock=lambda: clock[0],
        freshness_bound_s=15.0,
        claim_limit=100,
    )
    item_a = ("rfq_created", {"id": "rfq-a", "created_ts": NOW}, NOW)
    item_b = ("rfq_created", {"id": "rfq-b", "created_ts": NOW}, NOW)
    assert dq.put_rfq_status(item_a, klass=0, sort_key=NOW, deadline=None, sampled=False) == "enqueued"
    assert dq.put_rfq_status(item_b, klass=0, sort_key=NOW, deadline=None, sampled=False) == "full"
    typ, msg, _ts, _meta = dq.get(timeout=0)
    assert typ == "rfq_created" and msg["id"] == "rfq-a"
    assert dq.put_rfq_status(item_b, klass=0, sort_key=NOW, deadline=None, sampled=False) == "enqueued"


# --- 3. admit_rfq / enqueue_admitted split ---

def test_admission_admit_enqueue_split():
    clock = [NOW]
    dq = adm.DeadlineEventQueue(
        maxsize=10,
        clock=lambda: clock[0],
        freshness_bound_s=15.0,
        claim_limit=100,
    )
    item = ("rfq_created", {"id": "split-1", "created_ts": NOW}, NOW)
    assert dq.admit_rfq(item, sampled=False) == "claimed"
    assert dq.admit_rfq(item, sampled=False) == "duplicate"
    assert dq.enqueue_admitted(item, klass=0, sort_key=NOW, deadline=None, sampled=False) == "enqueued"
    typ, msg, ts, meta = dq.get(timeout=0)
    assert typ == "rfq_created"
    assert msg["id"] == "split-1"
    assert ts == NOW
    assert meta["sampled"] is False
    with pytest.raises(queue.Empty):
        dq.get(timeout=0)


# --- 4. Journal conservation counts ---

def test_journal_conservation_counts(tmp_path):
    j = Journal(str(tmp_path / "journal.sqlite3"))
    try:
        for i in range(4):
            assert j.record_funnel_claim(f"r{i}", NOW + i) is True

        assert j.record_funnel_outcome("r0", FUNNEL_OUTCOME_SHED_STALE, reason="STALE_AT_INTAKE") is True
        assert j.record_funnel_outcome("r1", FUNNEL_OUTCOME_DECIDED, reason=S2_QUOTE, action=S2_QUOTE) is True
        assert j.record_funnel_outcome("r2", FUNNEL_OUTCOME_FAST_ABSTAINED, reason=S2_FV_MISSING, action=S2_ABSTAIN) is True

        c = j.funnel_conservation()
        assert c["received_unique"] == 4
        assert c["shed_stale"] == 1
        assert c["decided"] == 1
        assert c["fast_abstained"] == 1
        assert c["evicted_deleted"] == 0
        assert c["in_flight"] == 1
        assert c["orphan_outcomes"] == 0
        assert c["discrepancy"] == 0

        # Second outcome for same rfq_id is ignored.
        assert j.record_funnel_outcome("r1", FUNNEL_OUTCOME_SHED_STALE, reason="STALE_AT_INTAKE") is False
        assert j.funnel_conservation() == c

        # Outcome with no matching claim increments orphan_outcomes.
        assert j.record_funnel_outcome("orphan-1", FUNNEL_OUTCOME_DECIDED, reason=S2_QUOTE) is True
        c2 = j.funnel_conservation()
        assert c2["orphan_outcomes"] == 1
        assert c2["received_unique"] == 4
        assert c2["discrepancy"] == 0
    finally:
        j.close()


# --- 5. Fast-screen parity ---

def _compare_fast_screen_case(
    tmp_path,
    *,
    msg: dict,
    tape_rows: list[dict],
    snap: GameStateSnapshot,
    expected_screen_non_none: bool,
    expected_reason: str | None = None,
    expected_check: str | None = None,
):
    j_fs, _t_fs, eng_fs, f_fs, r_fs = _make_runner(
        tmp_path / "fast", tape_rows=tape_rows, snap=snap
    )
    j_he, _t_he, eng_he, f_he, r_he = _make_runner(
        tmp_path / "handle", tape_rows=tape_rows, snap=snap
    )
    try:
        outcome = r_fs.fast_screen(msg, received_ts=NOW)
        if not expected_screen_non_none:
            assert outcome is None
            return
        assert outcome is not None
        r_fs.record_fast_abstain(outcome, received_ts=NOW)
        r_he.handle_event("rfq_created", msg, received_ts=NOW)

        rfq_id = msg["id"]
        d_fs = j_fs.decision_for_rfq(rfq_id)
        d_he = j_he.decision_for_rfq(rfq_id)
        assert d_fs is not None and d_he is not None
        for field in ("action", "reason", "quote_price", "fair_no"):
            assert d_fs[field] == d_he[field], f"mismatch on {field}: fast={d_fs[field]} vs handle={d_he[field]}"
        if expected_reason is not None:
            assert d_fs["reason"] == expected_reason
        if expected_check is not None:
            fr_fs = f_fs.get_rfq(rfq_id)
            assert fr_fs is not None
            elig = json.loads(fr_fs["eligibility_json"])
            assert elig[-1]["check"] == expected_check
    finally:
        _close_runner(j_fs, eng_fs, f_fs)
        _close_runner(j_he, eng_he, f_he)


def test_fast_screen_parity_fv_missing(tmp_path):
    msg = {
        "id": "fs-fv-missing",
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAAST-26DEC29CHIMIA", "market_ticker": "ABSENT1", "side": "yes"},
            {"event_ticker": "KXNBA3PT-26DEC29PORBOS", "market_ticker": "ABSENT2", "side": "yes"},
        ],
        "target_cost_dollars": "10.00",
    }
    _compare_fast_screen_case(
        tmp_path,
        msg=msg,
        tape_rows=[],
        snap=_make_snap(),
        expected_screen_non_none=True,
        expected_reason=S2_FV_MISSING,
        expected_check="s2_gate",
    )


def test_fast_screen_parity_quantity_out_of_range(tmp_path):
    msg = {
        "id": "fs-qty-oor",
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC29PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "contracts_fp": "30.00",
    }
    _compare_fast_screen_case(
        tmp_path,
        msg=msg,
        tape_rows=_complete_tape_rows(),
        snap=_make_snap(),
        expected_screen_non_none=True,
        expected_reason=S2_QUANTITY_OUT_OF_RANGE,
        expected_check="s2_engine_decision",
    )


def test_fast_screen_parity_same_game(tmp_path):
    msg = {
        "id": "fs-same-game",
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "no"},
        ],
        "target_cost_dollars": "10.00",
    }
    _compare_fast_screen_case(
        tmp_path,
        msg=msg,
        tape_rows=_complete_tape_rows(),
        snap=_make_snap(),
        expected_screen_non_none=True,
        expected_reason=S2_SAME_GAME,
        expected_check="s2_engine_decision",
    )


def test_fast_screen_falls_through_beyond_window_max(tmp_path):
    msg = {
        "id": "fs-window-max",
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC29PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "target_cost_dollars": "10.00",
    }
    far_snap = _make_snap(tip=NOW + 2000.0 * 60.0)
    _compare_fast_screen_case(
        tmp_path,
        msg=msg,
        tape_rows=_complete_tape_rows(),
        snap=far_snap,
        expected_screen_non_none=False,
    )


def test_fast_screen_falls_through_quotable(tmp_path):
    msg = {
        "id": "fs-quotable",
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC29PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "contracts_fp": "5.00",
    }
    j_fs, _t_fs, eng_fs, f_fs, r_fs = _make_runner(
        tmp_path / "fast", tape_rows=_complete_tape_rows(), snap=_make_snap()
    )
    try:
        assert r_fs.fast_screen(msg, received_ts=NOW) is None
        d = r_fs.handle_event("rfq_created", msg, received_ts=NOW)
        assert d is not None
        assert d.action == S2_QUOTE
    finally:
        _close_runner(j_fs, eng_fs, f_fs)


def test_fast_screen_falls_through_when_journal_killed(tmp_path):
    msg = {
        "id": "fs-killed",
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAAST-26DEC29CHIMIA", "market_ticker": "ABSENT1", "side": "yes"},
            {"event_ticker": "KXNBA3PT-26DEC29PORBOS", "market_ticker": "ABSENT2", "side": "yes"},
        ],
        "target_cost_dollars": "10.00",
    }
    j_fs, _t_fs, eng_fs, f_fs, r_fs = _make_runner(
        tmp_path / "fast", tape_rows=[], snap=_make_snap()
    )
    try:
        j_fs.trip_kill("test_kill", ts=NOW)
        assert r_fs.fast_screen(msg, received_ts=NOW) is None
    finally:
        _close_runner(j_fs, eng_fs, f_fs)


# --- 6. Intake pipeline conservation ---

def test_intake_pipeline_conservation(tmp_path):
    j, _t, eng, funnel, runner = _make_runner(
        tmp_path / "intake",
        tape_rows=_complete_tape_rows(),
        snap=_make_snap(),
    )
    try:
        ev_queue = adm.DeadlineEventQueue(
            maxsize=100,
            clock=lambda: NOW,
            freshness_bound_s=15.0,
            claim_limit=1000,
        )
        sink = IntakeOutcomeSink()

        def _screen_fn(msg, event_ts, meta):
            outcome = runner.fast_screen(msg, received_ts=event_ts)
            if outcome is None:
                return False
            sink.add_fast_abstain({"outcome": outcome, "meta": meta, "received_ts": event_ts})
            return True

        pre = WSEventPrefilter(
            ev_queue,
            runner.known_rfqs,
            clock=lambda: NOW,
            admission_cfg=s2_candidate_config(runner.s2_cfg),
        )
        pre._rfq_created_sink = lambda item: (
            pre.process_rfq_created_intake(item, screen_fn=_screen_fn, outcome_sink=sink),
            True,
        )[1]

        fv_missing_msg = {
            "id": "intake-fv-miss",
            "created_ts": NOW,
            "market_ticker": "KXMVECROSS-S2",
            "mve_selected_legs": [
                {"event_ticker": "KXNBAAST-26DEC29CHIMIA", "market_ticker": "ABSENT1", "side": "yes"},
                {"event_ticker": "KXNBA3PT-26DEC29PORBOS", "market_ticker": "ABSENT2", "side": "yes"},
            ],
            "target_cost_dollars": "10.00",
        }
        quotable_msg = {
            "id": "intake-quotable",
            "created_ts": NOW,
            "market_ticker": "KXMVECROSS-S2",
            "mve_selected_legs": [
                {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
                {"event_ticker": "KXNBAGAME-26DEC29PORBOS", "market_ticker": "LEG2", "side": "yes"},
            ],
            "contracts_fp": "5.00",
        }

        pre("rfq_created", fv_missing_msg, NOW)
        pre("rfq_created", dict(fv_missing_msg), NOW)  # duplicate
        pre("rfq_created", quotable_msg, NOW)

        # Pop and handle survivor.
        typ, q_msg, recv_ts, meta = ev_queue.get(timeout=0)
        assert typ == "rfq_created" and q_msg["id"] == "intake-quotable"
        d = runner.handle_event(typ, q_msg, received_ts=recv_ts, admission=meta or None)
        assert d is not None and d.action == S2_QUOTE
        with pytest.raises(queue.Empty):
            ev_queue.get(timeout=0)

        drained = ev_queue.drain_stale_records()
        assert [r["reason"] for r in drained] == ["DUPLICATE_RFQ"]
        runner.record_intake_outcomes(sink)

        c = j.funnel_conservation()
        assert c["discrepancy"] == 0
        assert c["received_unique"] == 2
        assert c["fast_abstained"] == 1
        assert c["decided"] == 1
        assert c["shed_stale"] == 0
        assert c["evicted_deleted"] == 0
        assert c["in_flight"] == 0
        assert c["orphan_outcomes"] == 0

        dup_rows = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 'dup_ignored'"
        ).fetchall()
        assert len(dup_rows) == 1
        assert json.loads(dup_rows[0]["payload_json"])["count"] == 1
    finally:
        _close_runner(j, eng, funnel)
