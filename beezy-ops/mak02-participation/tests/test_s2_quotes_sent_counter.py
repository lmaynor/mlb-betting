"""Tests for the OPS-226 quotes_sent status counter fix (Step 1, Dec 31 ruling).

Defect: the post-decision block counted a quote toward quotes_sent only if it
was still resting in (sent, acked, send_uncertain) at that moment. A quote
deleted by the read-back guard into cancel_pending inside the same decision
pass (the Dec 31, 2026 live send q:4fc6fb7a, transmitted 00:23:09Z, read back
3.07 vs bound 1.43, deleted 1s later) therefore read quotes_sent = 0 in
runner_status.json despite having been transmitted.

Fix: quotes_sent counts TRANSMITTED quotes, on transmission evidence
(venue_quote_id / sent_ts, set atomically by Journal.mark_sent, or the
send_uncertain state), exactly once per quote, seeded from the journal at
startup; the status payload additionally exposes quotes_resting (quotes
currently resting in sent/acked/accepted/confirmed) so the two populations
are never conflated again.
"""

from __future__ import annotations

import json

import pytest

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from funnel import FunnelStore
from journal import Journal, Q_CANCEL_PENDING
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s2_config import S2Config
from s2_engine import S2Engine
from s2_runner import S2Runner

NOW = 1798300000.0
TIP = NOW + 3600.0


class _FakeReadbackTransport:
    def __init__(self, readback_fn):
        self.readback_fn = readback_fn
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"vq-{rfq_id}", 5.0

    def get_quote(self, venue_quote_id: str):
        return self.readback_fn(venue_quote_id)

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono=None):
        pass


def _stack(tmp_path, transport, *, armed=True):
    tape_path = tmp_path / "tape.jsonl"
    rows = []
    for tk, p, ev in (
        ("LEG1", 0.70, "nba:2026-12-26-CHI-MIA"),
        ("LEG2", 0.50, "nba:2026-12-26-POR-BOS"),
    ):
        for book in ("dk", "fd", "mgm"):
            rows.append({"tk": tk, "book": book, "side": "yes", "prob": p, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
            rows.append({"tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    tape_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    tape = TapeConsensus(str(tape_path))
    snap = GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", TIP, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", TIP, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
        },
        fetched_at=NOW,
    )
    j = Journal(str(tmp_path / "journal.sqlite3"))
    s2_cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(
        j, cfg=s2_cfg, transport=transport, armed=armed,
        env={ENABLE_ENV_FLAG: "1"} if armed else {},
        clock=lambda: NOW, state_dir=str(tmp_path),
    )
    funnel = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    runner = S2Runner(
        engine=eng, journal=j, tape=tape, espn_state=lambda: snap,
        s2_cfg=s2_cfg, clock=lambda: NOW, funnel=funnel, funnel_retention=True,
    )
    return runner, j, funnel, eng


def _drive(runner, rfq_id):
    runner.handle_event("rfq_created", {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "target_cost_dollars": "10.00",
        "target_cost_excludes_fees": False,
    }, received_ts=NOW)


def _close(j, funnel, eng):
    funnel.close()
    eng.ledger.close()
    j.close()


def test_transmitted_then_deleted_counts_sent_not_resting(tmp_path):
    # Tonight's live pattern: venue read-back (40.00) breaches the bound, the
    # guard deletes the quote into cancel_pending in the same pass.
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "40.00"})
    runner, j, funnel, eng = _stack(tmp_path, t)
    _drive(runner, "rfq-breach")
    assert len(t.sent) == 1
    assert j.quote_for_rfq("rfq-breach")["state"] == Q_CANCEL_PENDING
    st = runner.status_payload(NOW)
    assert st["quotes_sent"] == 1
    assert st["quotes_resting"] == 0
    _close(j, funnel, eng)


def test_verified_quote_counts_sent_and_resting(tmp_path):
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "15.00"})
    runner, j, funnel, eng = _stack(tmp_path, t)
    _drive(runner, "rfq-ok")
    assert len(t.sent) == 1
    st = runner.status_payload(NOW)
    assert st["quotes_sent"] == 1
    assert st["quotes_resting"] == 1
    _close(j, funnel, eng)


def test_no_send_counts_zero(tmp_path):
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "15.00"})
    runner, j, funnel, eng = _stack(tmp_path, t, armed=False)
    _drive(runner, "rfq-dark")
    assert len(t.sent) == 0
    st = runner.status_payload(NOW)
    assert st["quotes_sent"] == 0
    assert st["quotes_resting"] == 0
    _close(j, funnel, eng)


def test_transmitted_count_seeded_from_journal_on_restart(tmp_path):
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "15.00"})
    runner, j, funnel, eng = _stack(tmp_path, t)
    _drive(runner, "rfq-ok")
    assert runner.status_payload(NOW)["quotes_sent"] == 1
    _close(j, funnel, eng)

    # A fresh runner on the same journal seeds the transmitted count, and
    # re-noting the same quote does not double count.
    runner2, j2, funnel2, eng2 = _stack(tmp_path, t)
    st = runner2.status_payload(NOW)
    assert st["quotes_sent"] == 1
    assert st["quotes_resting"] == 1
    q = j2.quote_for_rfq("rfq-ok")
    assert runner2._note_quote_transmitted(q) is False
    assert runner2.status_payload(NOW)["quotes_sent"] == 1
    _close(j2, funnel2, eng2)
