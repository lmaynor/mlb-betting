"""Tests for OPS-226 S2 claim-boundary invariants and stranded-claim reconciliation."""

from __future__ import annotations

import json
import queue
from types import SimpleNamespace

import pytest

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
import admission as adm
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from funnel import FunnelStore
from journal import (
    FUNNEL_OUTCOME_DECIDED,
    FUNNEL_OUTCOME_EVICTED_DELETED,
    FUNNEL_OUTCOME_FAST_ABSTAINED,
    FUNNEL_OUTCOME_SHED_STALE,
    Journal,
)
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from runner import IntakeOutcomeSink, KnownRFQSet, WSEventPrefilter
from s2_config import S2Config
from s2_decide import (
    S2Decision,
    S2_ABSTAIN,
    S2_FV_MISSING,
    S2_NOT_NBA,
)
from s2_engine import S2Engine
from s2_runner import S2Runner

# Reason codes under test, as literals so this module still collects (and each
# test fails individually) on the pre-fix code that lacks these constants.
FUNNEL_REASON_FEE_PAUSED = "S2_FEE_RECONCILIATION_PAUSED"
FUNNEL_REASON_RESTART_STRANDED = "RESTART_STRANDED_CLAIM"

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


# --- 1. Drop outcome synthesizes claim with no orphan ---

def test_drop_outcome_synthesizes_claim_no_orphan(tmp_path):
    j, _t, eng, funnel, runner = _make_runner(tmp_path / "drop_synth")
    try:
        records = [
            {
                "rfq_id": "drop-evicted-1",
                "reason": "RFQ_DELETED_EVICTED",
                "receipt_ts": NOW,
                "shed_ts": NOW + 5.0,
                "created_ts": NOW - 60.0,
                "ws_recv_ts": NOW,
            },
            {
                "rfq_id": "drop-stale-1",
                "reason": "STALE_AT_INTAKE",
                "receipt_ts": NOW,
                "shed_ts": NOW + 5.0,
                "created_ts": NOW - 60.0,
                "ws_recv_ts": NOW,
            },
        ]
        emitted = runner.record_drop_outcomes(records)
        assert emitted == 2

        o_ev = j.funnel_outcome_for("drop-evicted-1")
        o_st = j.funnel_outcome_for("drop-stale-1")
        assert o_ev is not None and o_ev["outcome"] == FUNNEL_OUTCOME_EVICTED_DELETED
        assert o_st is not None and o_st["outcome"] == FUNNEL_OUTCOME_SHED_STALE

        for rid in ("drop-evicted-1", "drop-stale-1"):
            claim = j.funnel_claim_for(rid)
            assert claim is not None
            assert claim["created_ts"] == NOW - 60.0
            assert claim["ws_recv_ts"] == NOW

        c = j.funnel_conservation()
        assert c["orphan_outcomes"] == 0
        assert c["in_flight"] == 0
        assert c["evicted_deleted"] == 1
        assert c["shed_stale"] == 1
        assert c["received_unique"] == 2
        assert c["discrepancy"] == 0
    finally:
        _close_runner(j, eng, funnel)


# --- 2. Deadline-expired drop resolves claim ---

def test_deadline_expired_drop_resolves_claim(tmp_path):
    j, _t, eng, funnel, runner = _make_runner(tmp_path / "deadline_drop")
    try:
        dq = adm.DeadlineEventQueue(
            maxsize=10,
            clock=lambda: NOW,
            freshness_bound_s=15.0,
            claim_limit=100,
        )
        item = ("rfq_created", {"id": "expired-1", "created_ts": NOW}, NOW)
        assert dq.admit_rfq(item, sampled=False) == "claimed"
        assert (
            dq.enqueue_admitted(
                item,
                klass=0,
                sort_key=NOW,
                deadline=NOW - 1.0,
                sampled=False,
            )
            == "enqueued"
        )
        with pytest.raises(queue.Empty):
            dq.get(timeout=0)

        records = dq.drain_stale_records()
        assert len(records) == 1
        assert records[0]["reason"] == "DEADLINE_EXPIRED"

        assert runner.record_drop_outcomes(records) == 1
        out = j.funnel_outcome_for("expired-1")
        assert out is not None
        assert out["outcome"] == FUNNEL_OUTCOME_SHED_STALE
        assert out["reason"] == "DEADLINE_EXPIRED"

        c = j.funnel_conservation()
        assert c["orphan_outcomes"] == 0
        assert c["in_flight"] == 0
        assert c["shed_stale"] == 1
        assert c["received_unique"] == 1
    finally:
        _close_runner(j, eng, funnel)


# --- 3. Queue full releases claim and journals nothing ---

def test_queue_full_releases_claim_and_journals_nothing():
    ev_q = adm.DeadlineEventQueue(
        maxsize=1,
        clock=lambda: NOW,
        freshness_bound_s=15.0,
        claim_limit=100,
    )
    sink = IntakeOutcomeSink()
    pre = WSEventPrefilter(
        ev_q,
        KnownRFQSet(),
        clock=lambda: NOW,
        admission_cfg=None,
    )
    item_1 = ("rfq_created", {"id": "full-1", "created_ts": NOW}, NOW)
    item_2 = ("rfq_created", {"id": "full-2", "created_ts": NOW}, NOW)

    assert pre.process_rfq_created_intake(item_1, outcome_sink=sink) == "enqueued"
    assert pre.process_rfq_created_intake(item_2, outcome_sink=sink) == "full"

    drained = sink.drain()
    assert [c["rfq_id"] for c in drained["claims"]] == ["full-1"]
    assert ev_q.has_claim("full-2") is False

    typ, msg, _ts, _meta = ev_q.get(timeout=0)
    assert typ == "rfq_created" and msg["id"] == "full-1"
    assert pre.process_rfq_created_intake(item_2, outcome_sink=sink) == "enqueued"


# --- 4. Restart stranded claims reconciled ---

def test_restart_stranded_claims_reconciled(tmp_path):
    j, _t, eng, funnel, runner = _make_runner(tmp_path / "restart_reconcile")
    try:
        j.record_funnel_claim("stranded-decided", NOW - 100.0)
        j.record_decision(
            S2Decision(action=S2_ABSTAIN, reason=S2_FV_MISSING, rfq_id="stranded-decided"),
            [],
            NOW - 99.0,
        )
        j.record_funnel_claim("stranded-plain", NOW - 100.0)
        j.record_funnel_claim("current-proc", NOW)

        res = runner.reconcile_stranded_funnel_claims(NOW, before_ts=NOW)
        assert res == {"reconciled": 2, "decided": 1, "shed": 1, "orphan_claims": 0}

        o_dec = j.funnel_outcome_for("stranded-decided")
        assert o_dec is not None
        assert o_dec["outcome"] == FUNNEL_OUTCOME_DECIDED
        assert o_dec["reason"] == S2_FV_MISSING

        o_plain = j.funnel_outcome_for("stranded-plain")
        assert o_plain is not None
        assert o_plain["outcome"] == FUNNEL_OUTCOME_SHED_STALE
        assert o_plain["reason"] == FUNNEL_REASON_RESTART_STRANDED

        # Current-process claim (claim_ts == NOW) is NOT reconciled.
        assert j.funnel_outcome_for("current-proc") is None

        c_pre = j.funnel_conservation(until_ts=NOW)
        assert c_pre["in_flight"] == 0
        assert c_pre["orphan_outcomes"] == 0
        assert c_pre["discrepancy"] == 0

        c_all = j.funnel_conservation()
        assert c_all["orphan_outcomes"] == 0
        assert c_all["in_flight"] == 1
        assert c_all["discrepancy"] == 0
    finally:
        _close_runner(j, eng, funnel)


# --- 5. Claimed non-NBA drop resolves; unclaimed creates neither ---

def test_claimed_non_nba_drop_resolves(tmp_path):
    j, _t, eng, funnel, runner = _make_runner(tmp_path / "non_nba")
    try:
        j.record_funnel_claim("claimed-nonnba", NOW)
        claimed_msg = {
            "id": "claimed-nonnba",
            "created_ts": NOW,
            "market_ticker": "KXMVECROSS-NFL",
            "mve_selected_legs": [
                {"event_ticker": "KXNFLGAME-26DEC29CHIMIA", "market_ticker": "NFL1", "side": "yes"},
            ],
            "contracts_fp": "5.00",
        }
        assert runner.handle_event("rfq_created", claimed_msg, received_ts=NOW) is None

        out = j.funnel_outcome_for("claimed-nonnba")
        assert out is not None
        assert out["outcome"] == FUNNEL_OUTCOME_FAST_ABSTAINED
        assert out["reason"] == S2_NOT_NBA
        assert j.funnel_conservation()["in_flight"] == 0

        unclaimed_msg = dict(claimed_msg, id="unclaimed-nonnba")
        assert runner.handle_event("rfq_created", unclaimed_msg, received_ts=NOW) is None
        assert j.funnel_claim_for("unclaimed-nonnba") is None
        assert j.funnel_outcome_for("unclaimed-nonnba") is None
    finally:
        _close_runner(j, eng, funnel)


# --- 6. Claimed fee-pause drop resolves ---

def test_claimed_fee_pause_drop_resolves(tmp_path):
    j, _t, eng, funnel, runner = _make_runner(
        tmp_path / "fee_pause",
        tape_rows=_complete_tape_rows(),
        snap=_make_snap(),
    )
    try:
        runner.fee_reconciler = SimpleNamespace(paused=True)
        j.record_funnel_claim("claimed-fee-paused", NOW)
        msg = {
            "id": "claimed-fee-paused",
            "created_ts": NOW,
            "market_ticker": "KXMVECROSS-S2",
            "mve_selected_legs": [
                {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
                {"event_ticker": "KXNBAGAME-26DEC29PORBOS", "market_ticker": "LEG2", "side": "yes"},
            ],
            "contracts_fp": "5.00",
        }
        assert runner.handle_event("rfq_created", msg, received_ts=NOW) is None

        out = j.funnel_outcome_for("claimed-fee-paused")
        assert out is not None
        assert out["outcome"] == FUNNEL_OUTCOME_FAST_ABSTAINED
        assert out["reason"] == FUNNEL_REASON_FEE_PAUSED
        assert j.funnel_conservation()["in_flight"] == 0
    finally:
        _close_runner(j, eng, funnel)


# --- 7. End-state conservation zero ---

def test_conservation_end_state_zero(tmp_path):
    j, _t, eng, funnel, runner = _make_runner(tmp_path / "conservation_zero")
    try:
        # (i) drop without prior claim
        runner.record_drop_outcomes([
            {
                "rfq_id": "cz-drop-evicted",
                "reason": "RFQ_DELETED_EVICTED",
                "receipt_ts": NOW,
                "shed_ts": NOW + 1.0,
                "created_ts": NOW - 5.0,
                "ws_recv_ts": NOW,
            }
        ])
        # (ii) stranded claim reconciled
        j.record_funnel_claim("cz-stranded", NOW - 100.0)
        runner.reconcile_stranded_funnel_claims(NOW, before_ts=NOW)
        # (iii) claimed rfq resolved via non-NBA handle_event
        j.record_funnel_claim("cz-nonnba", NOW)
        runner.handle_event(
            "rfq_created",
            {
                "id": "cz-nonnba",
                "created_ts": NOW,
                "market_ticker": "KXMVECROSS-NFL",
                "mve_selected_legs": [
                    {"event_ticker": "KXNFLGAME-26DEC29CHIMIA", "market_ticker": "NFL1", "side": "yes"},
                ],
                "contracts_fp": "5.00",
            },
            received_ts=NOW,
        )

        c = j.funnel_conservation()
        assert c["orphan_outcomes"] == 0
        assert c["in_flight"] == 0
        assert c["discrepancy"] == 0
        assert c["received_unique"] == 3
    finally:
        _close_runner(j, eng, funnel)


# --- 8. Restart reconciliation synthesizes claims for legacy orphan outcomes ---

def test_restart_reconcile_synthesizes_orphan_claims(tmp_path):
    j, _t, eng, funnel, runner = _make_runner(tmp_path / "orphan_synth")
    try:
        # Legacy orphan: an outcome row with no claim (pre-fix emitter behavior),
        # written directly through the journal exactly as the old code left it.
        assert j.record_funnel_outcome(
            "legacy-orphan-1", FUNNEL_OUTCOME_EVICTED_DELETED,
            reason="RFQ_DELETED_EVICTED", created_ts=NOW - 60.0, ws_recv_ts=NOW - 1.0,
            decided_ts=NOW - 1.0, recorded_ts=NOW - 1.0,
        ) is True
        assert j.funnel_conservation()["orphan_outcomes"] == 1

        res = runner.reconcile_stranded_funnel_claims(NOW, before_ts=NOW)
        assert res["orphan_claims"] == 1
        claim = j.funnel_claim_for("legacy-orphan-1")
        assert claim is not None
        assert claim["created_ts"] == NOW - 60.0
        assert claim["ws_recv_ts"] == NOW - 1.0
        c = j.funnel_conservation()
        assert c["orphan_outcomes"] == 0
        assert c["in_flight"] == 0
        assert c["discrepancy"] == 0
    finally:
        _close_runner(j, eng, funnel)
