"""Tests for OPS-226 S2 speed Step 1B (e): evaluate/commit seam and worker pool."""

from __future__ import annotations

import os
import sys

import pytest

_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import candidate as cand
from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_SENT
from s2_config import S2Config
from s2_decide import S2LegInput, S2RFQInput, S2_ABSTAIN, S2_QUOTE
from s2_engine import S2Engine
from s2_risk import S2RiskLedger
from speed_core import (
    DEFAULT_POOL_SIZE,
    EvalRequest,
    S2CorePool,
    THREAD_CAP_ENV,
    WorkerBlockedTransport,
    WriteBlockedJournal,
    WriteBlockedJournalError,
    drain_in_commit_order,
)

NOW = 1798600000.0
TIP = NOW + 3600.0


def _cfg(**kwargs) -> S2Config:
    return S2Config(require_probe_confirmation=False, **kwargs)


def _priced_rfq(rfq_id: str, *, target_cost_dollars: float = 10.0) -> S2RFQInput:
    return S2RFQInput(
        rfq_id,
        "KXMVECROSS-S2",
        (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-30:CHI@MIA", 0.70, NOW - 5.0, TIP, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-30:POR@BOS", 0.50, NOW - 5.0, TIP, "pregame", n_books=3),
        ),
        target_cost_dollars=target_cost_dollars,
    )


def _abstained_rfq(rfq_id: str) -> S2RFQInput:
    # Single-leg or out-of-band probability -> clean abstain
    return S2RFQInput(
        rfq_id,
        "KXMVECROSS-S2",
        (
            S2LegInput("L1", "yes", "nba", "nba:2026-12-30:CHI@MIA", 0.99, NOW - 5.0, TIP, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-30:POR@BOS", 0.99, NOW - 5.0, TIP, "pregame", n_books=3),
        ),
        target_cost_dollars=10.0,
    )


class _DummyTransport:
    last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        return f"vq-{rfq_id}", 5.0

    def get_quote(self, venue_quote_id: str):
        return {"id": venue_quote_id, "no_contracts_fp": "15.00"}

    def delete_quote(self, venue_quote_id: str):
        pass

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        pass


def test_evaluate_rfq_write_blocked_journal_priced_and_abstained():
    raw_j = Journal(":memory:")
    blocked_j = WriteBlockedJournal(raw_j)
    ledger = S2RiskLedger(":memory:", cfg=_cfg())
    eng = S2Engine(
        blocked_j,  # type: ignore[arg-type]
        cfg=_cfg(),
        risk_ledger=ledger,
        transport=WorkerBlockedTransport(),
        armed=False,
        clock=lambda: NOW,
    )
    try:
        ev_q = eng.evaluate_rfq(
            _priced_rfq("rfq-eval-q"),
            snapshot_ts=NOW,
            now=NOW,
            component_index=cand.ComponentIndex(),
        )
        assert ev_q.decision.action == S2_QUOTE
        assert ev_q.needs_reserve is True
        assert ev_q.c_bound is not None and ev_q.c_bound > 0
        assert ev_q.res_wc is not None and ev_q.res_wc > 0
        assert ev_q.res_fee is not None and ev_q.res_fee >= 0
        assert ev_q.quote_id == "q:rfq-eval-q"
        assert ev_q.snapshot_data_ts == NOW - 5.0

        ev_a = eng.evaluate_rfq(
            _abstained_rfq("rfq-eval-a"),
            snapshot_ts=NOW,
            now=NOW,
            component_index=cand.ComponentIndex(),
        )
        assert ev_a.decision.action == S2_ABSTAIN
        assert ev_a.needs_reserve is False

        # Sanity: write methods really DO raise on WriteBlockedJournal
        with pytest.raises(WriteBlockedJournalError):
            blocked_j.event("x", None, {}, NOW)
        with pytest.raises(WriteBlockedJournalError):
            blocked_j.meta_set("k", "v")
        with pytest.raises(WriteBlockedJournalError):
            blocked_j.persist_intent(
                quote_id="q", decision_id="d", rfq_id="r", price=0.5,
                quantity=1.0, reserved_fee=0.0, reserved_exposure=0.5,
                band="primary", component_id=None, event_date="2026-12-30",
                fair_at_submission=0.5, ts=NOW,
            )

        # Confirm zero rows were written to journal or risk ledger
        assert raw_j._c.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == 0
        assert raw_j._c.execute("SELECT COUNT(*) FROM quotes").fetchone()[0] == 0
        assert ledger._conn.execute("SELECT COUNT(*) FROM risk_quotes").fetchone()[0] == 0
    finally:
        ledger.close()
        blocked_j.close()


def test_commit_evaluation_matches_process_rfq_end_to_end(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _DummyTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW, state_dir=str(tmp_path),
    )
    try:
        rfq = _priced_rfq("rfq-seam-e2e")
        ev = eng.evaluate_rfq(rfq, snapshot_ts=NOW, now=NOW)
        assert ev.needs_reserve is True
        assert j.decision_for_rfq("rfq-seam-e2e") is None  # nothing written yet
        d = eng.commit_evaluation(ev, now=NOW)
        assert d.action == S2_QUOTE
        assert j.decision_for_rfq("rfq-seam-e2e") is not None
        assert j.get_quote("q:rfq-seam-e2e")["state"] in (Q_SENT, "acked")
    finally:
        eng.ledger.close()
        j.close()


def test_worker_pool_3_matches_serial_field_for_field_and_env_caps():
    cfg = _cfg()
    raw_j = Journal(":memory:")
    blocked_j = WriteBlockedJournal(raw_j)
    ledger = S2RiskLedger(":memory:", cfg=cfg)
    serial_eng = S2Engine(
        blocked_j,  # type: ignore[arg-type]
        cfg=cfg,
        risk_ledger=ledger,
        transport=WorkerBlockedTransport(),
        armed=False,
        clock=lambda: NOW,
    )

    # Build 36 recorded-shape RFQs mixing priced, abstained, target_cost, resolved, and varying probs/books
    rfqs: list[S2RFQInput] = []
    for i in range(36):
        rid = f"rfq-batch-{i:03d}"
        if i % 3 == 0:
            p1 = 0.60 + (i % 7) * 0.02
            p2 = 0.50 + (i % 5) * 0.01
            rfqs.append(
                S2RFQInput(
                    rid,
                    "KXMVECROSS-S2",
                    (
                        S2LegInput(f"L1-{i}", "yes", "nba", "nba:2026-12-30:CHI@MIA", p1, NOW - 5.0, TIP, "pregame", n_books=3, source_quote_ts=NOW - 4.0),
                        S2LegInput(f"L2-{i}", "yes", "nba", "nba:2026-12-30:POR@BOS", p2, NOW - 6.0, TIP, "pregame", n_books=3, source_quote_ts=NOW - 5.0),
                    ),
                    target_cost_dollars=10.0,
                )
            )
        elif i % 3 == 1:
            rfqs.append(
                S2RFQInput(
                    rid,
                    "KXMVECROSS-S2",
                    (
                        S2LegInput(f"L1-{i}", "yes", "nba", "nba:2026-12-30:LAL@GSW", 0.70, NOW - 4.0, TIP, "pregame", n_books=3),
                        S2LegInput(f"L2-{i}", "yes", "nba", "nba:2026-12-30:NYK@BKN", 0.50, NOW - 4.0, TIP, "pregame", n_books=3),
                    ),
                    contracts=float(2 + (i % 5)),
                )
            )
        else:
            rfqs.append(_abstained_rfq(rid))

    # Intentionally scramble sequence numbers to verify commit-ordered drain restores order
    requests = [
        EvalRequest(seq=i, rfq=rfqs[i], snapshot_ts=NOW, now=NOW, components={})
        for i in range(len(rfqs))
    ]
    shuffled_requests = list(reversed(requests))

    serial_evs = [
        serial_eng.evaluate_rfq(
            r.rfq,
            r.snapshot_ts,
            now=r.now,
            component_index=cand.ComponentIndex(),
        )
        for r in requests
    ]

    try:
        assert DEFAULT_POOL_SIZE >= 1
        with S2CorePool(pool_size=3, cfg=cfg) as pool:
            envs = pool.echo_worker_env()
            assert len(envs) == 3
            pids = {e["pid"] for e in envs}
            assert len(pids) == 3
            for e in envs:
                assert e["pid"] != os.getpid()
                for k, v in THREAD_CAP_ENV.items():
                    assert e["env"][k] == v

            tagged = pool.evaluate_batch_tagged(shuffled_requests)
            assert len(tagged) == len(requests)
            drained = list(drain_in_commit_order(tagged))
            batch_evs = pool.evaluate_batch(shuffled_requests)

        assert len(drained) == len(serial_evs)
        assert drained == batch_evs
        for ser, par in zip(serial_evs, drained):
            assert par == ser
    finally:
        ledger.close()
        blocked_j.close()
