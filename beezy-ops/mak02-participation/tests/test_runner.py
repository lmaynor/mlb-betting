"""Tests for runner.ParticipationRunner (mock venue, tmp journal & tape, no network)."""

from __future__ import annotations

import json
import os
import queue
import sqlite3
import sys
import threading
import time

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import candidate as cand                                           # noqa: E402
from consensus_tape import TapeConsensus                           # noqa: E402
from engine import ENABLE_ENV_FLAG, Engine                         # noqa: E402
from fee_reconcile import FeeReconciler                          # noqa: E402
from funnel import FunnelStore, FunnelWriter                       # noqa: E402
from journal import Journal, Q_CANCEL_PENDING, Q_EXPIRED           # noqa: E402
from kalshi_transport import KalshiRFQTransport                    # noqa: E402
from mlb.execution.kalshi.client import KalshiAPIError             # noqa: E402
from mlb.execution.kalshi.espn_tipoff import (                     # noqa: E402
    GameState, GameStateSnapshot,
)
from runner import (                                             # noqa: E402
    ESPN_HEADERS, FUNNEL_FLUSH_INTERVAL_S, KNOWN_RFQ_LIMIT,
    WS_EVENT_QUEUE_MAXSIZE, KnownRFQSet, ParticipationRunner,
    RateLimitStop, WSEventPrefilter, bb_event_to_game_key,
    build_schedule_mapping, fetch_espn_json, flush_prefilter_minutes,
    write_status_file,
)

# 2026-12-23T23:00:00Z = 1798066800.0 (games tip at 23:30Z = +30 min)
NOW = 1798066800.0
TIP = NOW + 1800.0


def _live_rfq_id(prefix: str, cfg: cand.CandidateConfig | None = None) -> str:
    cfg = cfg or cand.CandidateConfig()
    for i in range(100):
        rid = f"{prefix}-{i}"
        if cand.split_arm(rid, cfg) == "live":
            return rid
    raise AssertionError("no live rfq_id found")


class FakeTransport:
    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"vq-{rfq_id}", 5.0

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        self.confirmed.append((venue_quote_id, rfq_id))


def _write_tape(path, source_ts: float, p1: float = 0.50, p2: float = 0.50):
    rows = []
    for tk, p, ev in (
        ("LEG1", p1, "nba:2026-12-23-CHI-MIA"),
        ("LEG2", p2, "nba:2026-12-23-POR-BOS"),
    ):
        for book in ("dk", "fd"):
            rows.append({
                "tk": tk, "book": book, "side": "yes", "prob": p,
                "t": source_ts, "bb_event": ev, "period": "full",
                "removed": False, "is_placeholder_cap": False, "player": None,
            })
            rows.append({
                "tk": tk, "book": book, "side": "no", "prob": 1.0 - p,
                "t": source_ts, "bb_event": ev, "period": "full",
                "removed": False, "is_placeholder_cap": False, "player": None,
            })
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def _espn_snap(state: str = "pre", fetched_at: float = NOW) -> GameStateSnapshot:
    games = {
        "nba:2026-12-23:CHI@MIA": GameState(
            "nba:2026-12-23:CHI@MIA", "e1", TIP, state, "STATUS_SCHEDULED", "MIA", "CHI"
        ),
        "nba:2026-12-23:POR@BOS": GameState(
            "nba:2026-12-23:POR@BOS", "e2", TIP, state, "STATUS_SCHEDULED", "BOS", "POR"
        ),
    }
    return GameStateSnapshot(games=games, fetched_at=fetched_at)


def _rfq_msg(rfq_id: str, *, same_game: bool = False, allowed_leg_misses: int = 0) -> dict:
    leg2_ev = "KXNBAGAME-26DEC23CHIMIA" if same_game else "KXNBAGAME-26DEC23PORBOS"
    leg2_tk = "LEG1" if same_game else "LEG2"
    return {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-TEST",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC23CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": leg2_ev, "market_ticker": leg2_tk, "side": "yes"},
        ],
        "contracts_fp": "1.00",
        "allowed_leg_misses": allowed_leg_misses,
    }


def _make_harness(
    tmp_path,
    *,
    armed: bool = True,
    tape_ts: float = NOW,
    p1: float = 0.50,
    p2: float = 0.50,
    client=None,
    funnel=None,
    fee_reconciler=None,
    clock=None,
):
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, tape_ts, p1=p1, p2=p2)
    tape = TapeConsensus(str(tape_path))
    journal = Journal(str(tmp_path / "journal.sqlite3"))
    transport = FakeTransport()
    env = {ENABLE_ENV_FLAG: "1"} if armed else {}
    clk = (lambda: NOW) if clock is None else clock
    engine = Engine(journal, transport=transport, armed=armed, env=env, clock=clk)
    snap = _espn_snap()
    runner = ParticipationRunner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=lambda: snap,
        client=client,
        transport=transport,
        clock=clk,
        funnel=funnel,
        fee_reconciler=fee_reconciler,
    )
    return runner, journal, transport


def test_bb_event_to_game_key():
    assert bb_event_to_game_key("nba:2026-12-23-CHI-MIA") == "nba:2026-12-23:CHI@MIA"
    assert bb_event_to_game_key("bad") is None


def test_schedule_mapping_resolves_espn_alias_games(tmp_path):
    """Gate-integrity audit decision item 4 (Dec 26, 2026): the admission
    schedule map applied no team-code aliases at all, so games whose tape
    code differs from ESPN's (NOP vs NO, UTA vs UTAH) never entered the
    schedule cache either arm's admission filter reads. The mapping must
    resolve them through the alias fallback while keeping the
    tape-canonical game key."""
    tape_path = tmp_path / "tape.jsonl"
    rows = []
    for tk, ev in (
        ("TK-NOP", "nba:2026-12-26-NOP-BKN"),
        ("TK-UTA", "nba:2026-12-26-IND-UTA"),
    ):
        for book in ("dk", "fd"):
            for side, p in (("yes", 0.50), ("no", 0.50)):
                rows.append({
                    "tk": tk, "book": book, "side": side, "prob": p,
                    "t": NOW, "bb_event": ev, "period": "full",
                    "removed": False, "is_placeholder_cap": False, "player": None,
                })
    with open(tape_path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    tape = TapeConsensus(str(tape_path))
    games = {
        # ESPN keys its snapshot with ESPN's own codes: NO and UTAH.
        "nba:2026-12-26:NO@BKN": GameState(
            "nba:2026-12-26:NO@BKN", "e1", TIP, "pre", "STATUS_SCHEDULED", "BKN", "NO"
        ),
        "nba:2026-12-26:IND@UTAH": GameState(
            "nba:2026-12-26:IND@UTAH", "e2", TIP, "pre", "STATUS_SCHEDULED", "UTAH", "IND"
        ),
    }
    snap = GameStateSnapshot(games=games, fetched_at=NOW)
    mapping = build_schedule_mapping(tape, snap)
    assert mapping["TK-NOP"] == ("nba:2026-12-26:NOP@BKN", TIP)
    assert mapping["TK-UTA"] == ("nba:2026-12-26:IND@UTA", TIP)


def test_alias_games_reach_the_engine_instead_of_no_espn_state(tmp_path):
    """Gate-integrity audit decision item 5 (Dec 26, 2026): the frozen
    control had no ESPN alias fallback at any lookup site, so every basket
    touching a team whose tape code differs from ESPN's (NOP/NO, UTA/UTAH,
    GSW/GS, NYK/NY, SAS/SA) died pre-engine as NO_ESPN_STATE -- 42,150
    baskets on Dec 26 flow (41,086 NOP@BKN, 1,064 IND@UTA). A quotable
    cross-game basket on NOP@BKN + IND@UTA legs, with ESPN keying its
    snapshot NO@BKN / IND@UTAH, must now reach the engine and quote."""
    tape_path = tmp_path / "tape.jsonl"
    rows = []
    for tk, ev in (
        ("LEG1", "nba:2026-12-23-NOP-BKN"),
        ("LEG2", "nba:2026-12-23-IND-UTA"),
    ):
        for book in ("dk", "fd"):
            for side, p in (("yes", 0.50), ("no", 0.50)):
                rows.append({
                    "tk": tk, "book": book, "side": side, "prob": p,
                    "t": NOW, "bb_event": ev, "period": "full",
                    "removed": False, "is_placeholder_cap": False, "player": None,
                })
    with open(tape_path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    tape = TapeConsensus(str(tape_path))
    journal = Journal(str(tmp_path / "journal.sqlite3"))
    transport = FakeTransport()
    engine = Engine(journal, transport=transport, armed=True,
                    env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)
    games = {
        "nba:2026-12-23:NO@BKN": GameState(
            "nba:2026-12-23:NO@BKN", "e1", TIP, "pre", "STATUS_SCHEDULED", "BKN", "NO"
        ),
        "nba:2026-12-23:IND@UTAH": GameState(
            "nba:2026-12-23:IND@UTAH", "e2", TIP, "pre", "STATUS_SCHEDULED", "UTAH", "IND"
        ),
    }
    snap = GameStateSnapshot(games=games, fetched_at=NOW)
    runner = ParticipationRunner(
        engine=engine, journal=journal, tape=tape,
        espn_state=lambda: snap, client=None, transport=transport,
        clock=lambda: NOW, funnel=None, fee_reconciler=None,
    )
    rfq_id = _live_rfq_id("rfq-alias")
    msg = {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-TEST",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC23NOPBKN", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC23INDUTA", "market_ticker": "LEG2", "side": "yes"},
        ],
        "contracts_fp": "1.00",
        "allowed_leg_misses": 0,
    }
    d = runner.handle_event("rfq_created", msg, received_ts=NOW)
    assert d is not None and d.action == cand.QUOTE
    assert transport.sent == [(rfq_id, "0.0000", "0.7500")]
    assert runner.counters["skipped_no_espn"] == 0
    journal.close()


def test_quotable_nba_cross_game_sends_one_quote_at_frozen_price(tmp_path):
    # p1=0.50, p2=0.50 -> fair NO = 1 - 0.25 = 0.75 (primary band)
    runner, journal, transport = _make_harness(tmp_path, armed=True, tape_ts=NOW, p1=0.50, p2=0.50)
    rfq_id = _live_rfq_id("rfq-ok")
    d = runner.handle_event("rfq_created", _rfq_msg(rfq_id), received_ts=NOW)
    assert d is not None and d.action == cand.QUOTE
    assert transport.sent == [(rfq_id, "0.0000", "0.7500")]
    journal.close()


def test_queue_lagged_rfq_still_transmits(tmp_path):
    """Gate-integrity audit decision item 6 (Dec 26, 2026): the control's
    send-freshness guard was wired to the RFQ's websocket receipt time, so
    it measured receipt-to-decision latency (funnel median 17.7s) against
    the 250ms snapshot-to-transmission bound -- any basket surviving the
    gates after a queue lag would have been aborted as a stale snapshot.
    The guard must measure from snapshot assembly (handler time). A
    quotable basket received an hour before it is decided must transmit;
    pre-fix, transport.sent stays empty and the quote is journaled
    UNSENT with note snapshot_to_transmission_over_250ms."""
    runner, journal, transport = _make_harness(tmp_path, armed=True, tape_ts=NOW, p1=0.50, p2=0.50)
    rfq_id = _live_rfq_id("rfq-lag")
    d = runner.handle_event("rfq_created", _rfq_msg(rfq_id), received_ts=NOW - 3600.0)
    assert d is not None and d.action == cand.QUOTE
    assert transport.sent == [(rfq_id, "0.0000", "0.7500")]
    journal.close()


def test_stale_leg_no_send(tmp_path):
    runner, journal, transport = _make_harness(tmp_path, armed=True, tape_ts=NOW - 5.0)
    rfq_id = _live_rfq_id("rfq-stale")
    d = runner.handle_event("rfq_created", _rfq_msg(rfq_id), received_ts=NOW)
    assert d is not None and d.action == cand.ABSTAIN
    assert d.reason == cand.R_FRESHNESS
    assert transport.sent == []
    journal.close()


def test_same_game_abstains_no_send(tmp_path):
    runner, journal, transport = _make_harness(tmp_path, armed=True, tape_ts=NOW)
    rfq_id = _live_rfq_id("rfq-sg")
    d = runner.handle_event("rfq_created", _rfq_msg(rfq_id, same_game=True), received_ts=NOW)
    assert d is not None and d.action == cand.ABSTAIN
    assert d.reason == cand.R_SAME_GAME
    assert transport.sent == []
    journal.close()


def test_quote_accepted_calls_confirm(tmp_path):
    runner, journal, transport = _make_harness(tmp_path, armed=True, tape_ts=NOW)
    rfq_id = _live_rfq_id("rfq-acc")
    runner.handle_event("rfq_created", _rfq_msg(rfq_id), received_ts=NOW)
    res = runner.handle_event("quote_accepted", {
        "quote_id": f"vq-{rfq_id}",
        "accepted_side": "no",
    }, received_ts=NOW)
    assert res == "CONFIRMED"
    assert transport.confirmed == [(f"vq-{rfq_id}", rfq_id)]
    journal.close()


def test_quote_executed_with_fee_records_position(tmp_path):
    runner, journal, transport = _make_harness(tmp_path, armed=True, tape_ts=NOW)
    rfq_id = _live_rfq_id("rfq-exec")
    runner.handle_event("rfq_created", _rfq_msg(rfq_id), received_ts=NOW)
    res = runner.handle_event("quote_executed", {
        "quote_id": f"vq-{rfq_id}",
        "order_id": "ord-1",
        "accepted_side": "no",
        "no_bid_dollars": "0.7500",
        "contracts_accepted_fp": "1.00",
        "fee_actual": 0.0132,
    }, received_ts=NOW)
    assert res.startswith("pos:")
    positions = journal.positions()
    assert len(positions) == 1
    assert positions[0]["price"] == pytest.approx(0.75)
    assert positions[0]["quantity"] == pytest.approx(1.0)
    assert positions[0]["fee_actual"] == pytest.approx(0.0132)
    assert not journal.killed
    journal.close()


def test_quote_executed_without_fee_kills_journal(tmp_path):
    runner, journal, transport = _make_harness(tmp_path, armed=True, tape_ts=NOW)
    rfq_id = _live_rfq_id("rfq-nofee")
    runner.handle_event("rfq_created", _rfq_msg(rfq_id), received_ts=NOW)
    res = runner.handle_event("quote_executed", {
        "quote_id": f"vq-{rfq_id}",
        "order_id": "ord-2",
        "accepted_side": "no",
        "no_bid_dollars": "0.7500",
        "contracts_accepted_fp": "1.00",
    }, received_ts=NOW)
    assert res == "STOP_FEE_UNREPORTED"
    assert journal.killed
    journal.close()


def test_rfq_deleted_expires_quote(tmp_path):
    runner, journal, transport = _make_harness(tmp_path, armed=True, tape_ts=NOW)
    rfq_id = _live_rfq_id("rfq-del")
    runner.handle_event("rfq_created", _rfq_msg(rfq_id), received_ts=NOW)
    res = runner.handle_event("rfq_deleted", {"id": rfq_id}, received_ts=NOW)
    assert res == "EXPIRED"
    assert journal.quote_for_rfq(rfq_id)["state"] == Q_EXPIRED
    journal.close()


def test_observation_mode_journals_decision_never_calls_transport(tmp_path):
    runner, journal, transport = _make_harness(tmp_path, armed=False, tape_ts=NOW)
    rfq_id = _live_rfq_id("rfq-obs")
    d = runner.handle_event("rfq_created", _rfq_msg(rfq_id), received_ts=NOW)
    assert d is not None and d.action == cand.QUOTE
    assert journal.decision_for_rfq(rfq_id) is not None
    assert journal.quote_for_rfq(rfq_id)["state"] == "intent"
    assert transport.sent == []
    assert transport.confirmed == []
    assert transport.deleted == []
    journal.close()


def test_429_from_real_transport_triggers_rate_limit_stop(tmp_path):
    class Client429:
        def request(self, method, path, body=None):
            raise KalshiAPIError(429, "too many requests", method, path)

    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, NOW)
    tape = TapeConsensus(str(tape_path))
    journal = Journal(str(tmp_path / "journal.sqlite3"))
    rfq_cache: dict[str, dict] = {}
    transport = KalshiRFQTransport(Client429(), rfq_meta=rfq_cache.get)
    engine = Engine(journal, transport=transport, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)
    runner = ParticipationRunner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=lambda: _espn_snap(),
        transport=transport,
        rfq_cache=rfq_cache,
        clock=lambda: NOW,
    )
    rfq_id = _live_rfq_id("rfq-429")
    with pytest.raises(RateLimitStop):
        runner.handle_event("rfq_created", _rfq_msg(rfq_id, allowed_leg_misses=1), received_ts=NOW)
    assert rfq_cache[rfq_id]["allowed_leg_misses"] == 1
    journal.close()


def test_espn_fetcher_user_agent_has_no_email(monkeypatch):
    ua = ESPN_HEADERS["User-Agent"]
    assert "@" not in ua
    assert "research@" not in ua.lower()

    captured = {}

    class _FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"events": []}'

    def _fake_urlopen(req, timeout=None):
        captured["ua"] = req.get_header("User-agent")
        captured["accept"] = req.get_header("Accept")
        captured["timeout"] = timeout
        return _FakeResp()

    monkeypatch.setattr("runner.urllib.request.urlopen", _fake_urlopen)
    data = fetch_espn_json("https://site.api.espn.com/test")
    assert data == {"events": []}
    assert captured["ua"] == "Beezy Research (beezy.fyi)"
    assert "@" not in captured["ua"]
    assert captured["timeout"] == 15.0


def test_feeless_execution_with_reconciler_pauses_cancels_and_reconciles(tmp_path):
    clock = [NOW]

    class _FakeClient:
        def __init__(self):
            self.rows = []

        def get_quotes(self, status=None):
            assert status == "executed"
            return self.rows

    client = _FakeClient()
    funnel = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    runner, journal, transport = _make_harness(
        tmp_path, armed=True, tape_ts=NOW, client=client, funnel=funnel, clock=lambda: clock[0]
    )
    reconciler = FeeReconciler(journal, runner.cfg, deadline_sec=300.0, attempt_interval_sec=5.0, clock=lambda: clock[0])
    runner.fee_reconciler = reconciler

    rfq1 = _live_rfq_id("rfq-p1")
    rfq2 = _live_rfq_id("rfq-p2")
    runner.handle_event("rfq_created", _rfq_msg(rfq1), received_ts=NOW)
    runner.handle_event("rfq_created", _rfq_msg(rfq2), received_ts=NOW)
    decisions_before_pause = journal.count_decisions()

    res = runner.handle_event("quote_executed", {
        "quote_id": f"vq-{rfq1}",
        "order_id": "ord-nofee",
        "accepted_side": "no",
        "no_bid_dollars": "0.7500",
        "contracts_accepted_fp": "1.00",
    }, received_ts=NOW)
    assert res == "PAUSED_FEE_RECONCILIATION"
    assert not journal.killed
    assert journal.positions() == []
    assert reconciler.paused
    assert f"vq-{rfq2}" in transport.deleted
    assert journal.quote_for_rfq(rfq2)["state"] == Q_CANCEL_PENDING

    # While paused, rfq_created does not reach engine, but funnel still records it.
    rfq3 = _live_rfq_id("rfq-p3")
    assert runner.handle_event("rfq_created", _rfq_msg(rfq3), received_ts=NOW) is None
    assert journal.count_decisions() == decisions_before_pause
    assert funnel.get_rfq(rfq3) is not None
    elig3 = json.loads(funnel.get_rfq(rfq3)["eligibility_json"])
    assert {"check": "fee_pause", "result": "paused_fee_reconciliation"} in elig3

    # Reconcile sweep finds fee -> delivers execution, clears pause, journals fee_reconciled.
    client.rows = [{
        "id": f"vq-{rfq1}",
        "order_id": "ord-nofee",
        "accepted_side": "no",
        "no_bid_dollars": "0.7500",
        "contracts_accepted_fp": "1.00",
        "fee_dollars": "0.0132",
    }]
    clock[0] = NOW + 5.0
    assert runner.fee_reconcile_sweep(clock[0]) == 1
    assert not reconciler.paused
    assert not journal.killed
    positions = journal.positions()
    assert len(positions) == 1
    assert positions[0]["fee_actual"] == pytest.approx(0.0132)
    ev = journal._c.execute(
        "SELECT COUNT(*) AS n FROM events WHERE kind='fee_reconciled'"
    ).fetchone()["n"]
    assert ev == 1

    funnel.close()
    journal.close()


def test_feeless_execution_deadline_trips_kill(tmp_path):
    clock = [NOW]

    class _EmptyClient:
        def get_quotes(self, status=None):
            return []

    runner, journal, _transport = _make_harness(
        tmp_path, armed=True, tape_ts=NOW, client=_EmptyClient(), clock=lambda: clock[0]
    )
    reconciler = FeeReconciler(journal, runner.cfg, deadline_sec=300.0, attempt_interval_sec=5.0, clock=lambda: clock[0])
    runner.fee_reconciler = reconciler

    rfq_id = _live_rfq_id("rfq-dl")
    runner.handle_event("rfq_created", _rfq_msg(rfq_id), received_ts=NOW)
    assert runner.handle_event("quote_executed", {
        "quote_id": f"vq-{rfq_id}",
        "order_id": "ord-dl",
        "accepted_side": "no",
        "no_bid_dollars": "0.7500",
        "contracts_accepted_fp": "1.00",
    }, received_ts=NOW) == "PAUSED_FEE_RECONCILIATION"
    assert not journal.killed

    clock[0] = NOW + 301.0
    assert runner.fee_reconcile_sweep(clock[0]) == 1
    assert journal.killed
    assert not reconciler.paused
    ev = journal._c.execute(
        "SELECT COUNT(*) AS n FROM events WHERE kind='fee_reconciliation_failed'"
    ).fetchone()["n"]
    assert ev == 1
    journal.close()


def test_unarmed_runner_with_reconciler_keeps_immediate_kill(tmp_path):
    runner, journal, _transport = _make_harness(tmp_path, armed=False, tape_ts=NOW)
    runner.fee_reconciler = FeeReconciler(journal, runner.cfg)
    rfq_id = _live_rfq_id("rfq-unarm")
    runner.handle_event("rfq_created", _rfq_msg(rfq_id), received_ts=NOW)
    q = journal.quote_for_rfq(rfq_id)
    journal.set_quote_state(q["quote_id"], "sent", NOW, venue_quote_id=f"vq-{rfq_id}")
    res = runner.handle_event("quote_executed", {
        "quote_id": f"vq-{rfq_id}",
        "order_id": "ord-u",
        "accepted_side": "no",
        "no_bid_dollars": "0.7500",
        "contracts_accepted_fp": "1.00",
    }, received_ts=NOW)
    assert res == "STOP_FEE_UNREPORTED"
    assert journal.killed
    journal.close()


def test_cancel_all_resting_does_not_trip_kill(tmp_path):
    runner, journal, transport = _make_harness(tmp_path, armed=True, tape_ts=NOW)
    rfq_id = _live_rfq_id("rfq-shut")
    runner.handle_event("rfq_created", _rfq_msg(rfq_id), received_ts=NOW)
    cancelled = runner.cancel_all_resting("runner_shutdown")
    assert cancelled == 1
    assert transport.deleted == [f"vq-{rfq_id}"]
    assert journal.quote_for_rfq(rfq_id)["state"] == Q_CANCEL_PENDING
    assert not journal.killed
    journal.close()


def test_write_status_file_atomic_json(tmp_path):
    path = tmp_path / "runner_status.json"
    payload = {
        "ts": NOW,
        "env": "production",
        "mode": "observation",
        "pid": 1234,
        "ws_connects": 1,
        "decisions_total": 5,
        "quotes_sent": 2,
        "executions": 0,
        "rfqs_seen": 100,
        "killed": False,
        "kill_reason": None,
    }
    write_status_file(str(path), payload)
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded == payload
    assert not (tmp_path / "runner_status.json.tmp").exists()


def test_log_throttle_non_nba_and_unknown_rfq_deleted(tmp_path):
    logs: list[tuple[str, str, dict]] = []
    runner, journal, _transport = _make_harness(tmp_path, armed=True, tape_ts=NOW)
    runner._log = lambda level, event, **kw: logs.append((level, event, kw))

    runner.handle_event("rfq_created", {
        "id": "nfl-1",
        "market_ticker": "KXMVECROSS-NFL",
        "mve_selected_legs": [
            {"event_ticker": "KXNFLGAME-26DEC23ABCD", "market_ticker": "NFL1", "side": "yes"},
        ],
        "contracts_fp": "1.00",
    }, received_ts=NOW)
    assert runner.counters["skipped_non_nba"] == 1
    assert not any(ev == "rfq_skipped" for _lvl, ev, _kw in logs)

    assert runner.handle_event("rfq_deleted", {"id": "unknown-rfq"}, received_ts=NOW) == "IGNORED"
    assert not any(ev == "rfq_deleted" for _lvl, ev, _kw in logs)
    journal.close()


# ---- OPS-223: socket-side pre-filter, bounded queue, known-RFQ set, minute flush ----

def _nba_msg(rfq_id: str) -> dict:
    return _rfq_msg(rfq_id)


def _nfl_msg(rfq_id: str) -> dict:
    return {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-NFL",
        "mve_selected_legs": [
            {"event_ticker": "KXNFLGAME-26DEC23ABCD", "market_ticker": "NFL1", "side": "yes"},
        ],
        "contracts_fp": "1.00",
    }


def test_prefilter_routes_nba_non_nba_and_unparsed():
    q: queue.Queue = queue.Queue(maxsize=100)
    known = KnownRFQSet()
    pf = WSEventPrefilter(q, known, clock=lambda: NOW)
    m0 = int(NOW // 60) * 60

    # NBA rfq_created is enqueued.
    assert pf("rfq_created", _nba_msg("nba-1"), NOW) is True
    typ, msg, ts = q.get_nowait()
    assert typ == "rfq_created" and msg["id"] == "nba-1" and ts == NOW

    # Non-NBA, mixed-sport, empty legs, and non-dict leg items count as non_nba.
    assert pf("rfq_created", _nfl_msg("nfl-1"), NOW + 1.0) is False
    assert pf("rfq_created", {
        "id": "mixed-1",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC23CHIMIA", "market_ticker": "L1", "side": "yes"},
            {"event_ticker": "KXNFLGAME-26DEC23ABCD", "market_ticker": "L2", "side": "yes"},
        ],
    }, NOW + 2.0) is False
    assert pf("rfq_created", {"id": "empty-1", "mve_selected_legs": []}, NOW + 3.0) is False
    assert pf("rfq_created", {"id": "nondict-1", "mve_selected_legs": ["junk"]}, NOW + 4.0) is False

    # Garbage messages count as unparsed.
    assert pf("rfq_created", None, NOW + 5.0) is False
    assert pf("rfq_created", "garbage", NOW + 6.0) is False
    assert pf("rfq_created", {}, NOW + 7.0) is False
    assert pf("rfq_created", {"id": "   "}, NOW + 8.0) is False
    assert pf("rfq_created", {"id": "badlegs", "mve_selected_legs": 123}, NOW + 9.0) is False

    assert q.empty()
    assert pf.prefilter_dropped == 9
    assert pf.overflow_dropped == 0
    assert pf.total_dropped == 9
    assert pf.drain_minute_counts() == {m0: (4, 5)}
    assert pf.drain_minute_counts() == {}


def test_prefilter_rfq_deleted_filters_by_known_set():
    q: queue.Queue = queue.Queue(maxsize=10)
    known = KnownRFQSet()
    known.add("nba-known")
    logs: list[tuple[str, str, dict]] = []
    pf = WSEventPrefilter(q, known, log_fn=lambda lvl, ev, **kw: logs.append((lvl, ev, kw)))

    assert pf("rfq_deleted", {"id": "unknown-1"}, NOW) is False
    assert pf("rfq_deleted", {"id": ""}, NOW) is False
    assert pf("rfq_deleted", None, NOW) is False
    assert q.empty()
    assert logs == []
    assert pf.drain_minute_counts() == {}
    assert pf.prefilter_dropped == 3

    assert pf("rfq_deleted", {"id": "nba-known"}, NOW) is True
    typ, msg, _ts = q.get_nowait()
    assert typ == "rfq_deleted" and msg["id"] == "nba-known"


def test_prefilter_quote_lifecycle_events_enqueued_and_timeout_branch():
    q: queue.Queue = queue.Queue(maxsize=1)
    known = KnownRFQSet()
    logs: list[tuple[str, str, dict]] = []
    pf = WSEventPrefilter(
        q, known,
        log_fn=lambda lvl, ev, **kw: logs.append((lvl, ev, kw)),
        lifecycle_put_timeout_s=0.15,
    )

    # quote_created is dropped at the pre-filter and counted separately (not in
    # total_dropped or funnel minute counts).
    assert pf("quote_created", {"quote_id": "q-created-1"}, NOW) is False
    assert pf("quote_created", {"quote_id": "q-created-2"}, NOW) is False
    assert q.empty()
    assert pf.ignored_created == 2
    assert pf.prefilter_dropped == 0
    assert pf.overflow_dropped == 0
    assert pf.total_dropped == 0
    assert pf.drain_minute_counts() == {}

    # Normal case: quote_accepted / quote_executed / unknown always enqueue.
    for typ in ("quote_accepted", "quote_executed", "other_type"):
        assert pf(typ, {"quote_id": f"q-{typ}"}, NOW) is True
        got_typ, got_msg, _ = q.get_nowait()
        assert got_typ == typ and got_msg["quote_id"] == f"q-{typ}"

    # Queue full, consumer drains one slot before timeout -> quote_accepted succeeds.
    q.put_nowait(("rfq_created", _nba_msg("blocker"), NOW))

    def _free_slot():
        time.sleep(0.03)
        q.get_nowait()

    t = threading.Thread(target=_free_slot)
    t.start()
    assert pf("quote_accepted", {"quote_id": "vq-1"}, NOW) is True
    t.join()
    got_typ, got_msg, _ = q.get_nowait()
    assert got_typ == "quote_accepted" and got_msg["quote_id"] == "vq-1"
    assert logs == []
    assert pf.overflow_dropped == 0

    # Queue stays full past timeout -> quote_executed drops, counts, and logs error.
    q.put_nowait(("rfq_created", _nba_msg("blocker-2"), NOW))
    assert pf("quote_executed", {"quote_id": "vq-2"}, NOW) is False
    assert pf.overflow_dropped == 1
    assert pf.total_dropped == 1
    assert len(logs) == 1
    assert logs[0][0] == "error" and logs[0][1] == "ws_queue_overflow_drop"
    assert logs[0][2]["event_type"] == "quote_executed"


def test_bounded_queue_drops_and_counts_rfq_created_overflow():
    assert WS_EVENT_QUEUE_MAXSIZE == 20_000
    q: queue.Queue = queue.Queue(maxsize=3)
    pf = WSEventPrefilter(q, KnownRFQSet())

    for i in range(5):
        enqueued = pf("rfq_created", _nba_msg(f"nba-{i}"), NOW)
        assert enqueued is (i < 3)

    assert q.qsize() == 3
    assert pf.overflow_dropped == 2
    assert pf.prefilter_dropped == 0
    assert pf.total_dropped == 2


def test_known_rfq_set_is_bounded_fifo():
    assert KNOWN_RFQ_LIMIT == 8192
    known = KnownRFQSet(maxlen=3)
    known.add("a")
    known.add("b")
    known.add("a")  # duplicate add must not evict or duplicate deque entry
    known.add("c")
    assert len(known) == 3
    assert "a" in known and "b" in known and "c" in known

    known.add("d")
    assert len(known) == 3
    assert "a" not in known
    assert "b" in known and "c" in known and "d" in known


def test_runner_records_nba_rfq_in_known_rfqs(tmp_path):
    runner, journal, _transport = _make_harness(tmp_path, armed=False, tape_ts=NOW)
    known = KnownRFQSet()
    runner.known_rfqs = known

    runner.handle_event("rfq_created", _nfl_msg("nfl-skip"), received_ts=NOW)
    assert "nfl-skip" not in known

    rfq_id = _live_rfq_id("rfq-track")
    runner.handle_event("rfq_created", _nba_msg(rfq_id), received_ts=NOW)
    assert rfq_id in known
    journal.close()


def test_minute_aggregation_drain_once_and_flush_to_funnel(tmp_path):
    assert FUNNEL_FLUSH_INTERVAL_S == 5.0
    m0 = int(NOW // 60) * 60
    m1 = m0 + 60
    q: queue.Queue = queue.Queue(maxsize=10)
    pf = WSEventPrefilter(q, KnownRFQSet())

    pf("rfq_created", _nfl_msg("nfl-a"), m0 + 1.0)
    pf("rfq_created", _nfl_msg("nfl-b"), m0 + 59.0)
    pf("rfq_created", {}, m0 + 10.0)
    pf("rfq_created", _nfl_msg("nfl-c"), m1 + 2.0)

    funnel = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    try:
        # Periodic flush at m1 + 5s flushes only completed minute m0.
        assert flush_prefilter_minutes(pf, funnel, now=m1 + 5.0, include_partial=False) is True
        assert funnel.get_minute(m0) == {"minute_ts": m0, "non_nba_count": 2, "unparsed_count": 1}
        assert funnel.get_minute(m1) is None

        # Repeating flush does not double-count m0.
        assert flush_prefilter_minutes(pf, funnel, now=m1 + 10.0, include_partial=False) is True
        assert funnel.get_minute(m0) == {"minute_ts": m0, "non_nba_count": 2, "unparsed_count": 1}

        # Shutdown flush with include_partial=True flushes m1 exactly once.
        assert flush_prefilter_minutes(pf, funnel, now=m1 + 12.0, include_partial=True) is True
        assert funnel.get_minute(m1) == {"minute_ts": m1, "non_nba_count": 1, "unparsed_count": 0}
        assert pf.drain_minute_counts() == {}
    finally:
        funnel.close()


def test_flush_prefilter_minutes_disables_on_error():
    m0 = int(NOW // 60) * 60
    q: queue.Queue = queue.Queue(maxsize=10)
    pf = WSEventPrefilter(q, KnownRFQSet())
    pf("rfq_created", _nfl_msg("nfl-err"), m0 + 1.0)

    class _BrokenFunnel:
        def bump_minute(self, *_a, **_kw):
            raise RuntimeError("disk full")

    logs: list[tuple[str, str, dict]] = []
    enabled = flush_prefilter_minutes(
        pf, _BrokenFunnel(), now=m0 + 65.0, include_partial=False,
        log_fn=lambda lvl, ev, **kw: logs.append((lvl, ev, kw)),
    )
    assert enabled is False
    assert len(logs) == 1
    assert logs[0][0] == "warning" and logs[0][1] == "funnel_disabled"
    assert logs[0][2]["op"] == "flush_prefilter_minutes"


def test_runner_flush_funnel_commits_deferred_writes(tmp_path):
    funnel_path = str(tmp_path / "funnel.sqlite3")
    funnel = FunnelStore(funnel_path, defer_commits=True)
    runner, journal, _transport = _make_harness(tmp_path, armed=False, tape_ts=NOW, funnel=funnel)
    reader = sqlite3.connect(funnel_path)
    try:
        rfq_id = _live_rfq_id("rfq-defer")
        runner.handle_event("rfq_created", _nba_msg(rfq_id), received_ts=NOW)
        assert reader.execute("SELECT 1 FROM funnel_rfqs WHERE rfq_id = ?", (rfq_id,)).fetchone() is None

        assert runner.flush_funnel() is True
        assert reader.execute("SELECT 1 FROM funnel_rfqs WHERE rfq_id = ?", (rfq_id,)).fetchone() is not None
    finally:
        reader.close()
        funnel.close()
        journal.close()


def test_runner_flush_funnel_failure_disables_funnel_and_stops_flushes(tmp_path):
    calls = {"flush": 0}

    class _FailingFlushFunnel:
        def flush(self):
            calls["flush"] += 1
            raise RuntimeError("io error")

    logs: list[tuple[str, str, dict]] = []
    runner, journal, _transport = _make_harness(
        tmp_path, armed=False, tape_ts=NOW, funnel=_FailingFlushFunnel(),
    )
    runner._log = lambda lvl, ev, **kw: logs.append((lvl, ev, kw))
    runner._funnel_state["r1"] = (NOW, [])
    try:
        assert runner.flush_funnel() is False
        assert runner._funnel_enabled is False
        assert runner._funnel_state == {}
        assert calls["flush"] == 1
        assert len(logs) == 1
        assert logs[0][0] == "warning" and logs[0][1] == "funnel_disabled"
        assert logs[0][2]["op"] == "flush"

        # Subsequent calls are no-ops once disabled.
        assert runner.flush_funnel() is False
        assert calls["flush"] == 1
    finally:
        journal.close()


def test_runner_flush_funnel_skipped_after_other_funnel_disable(tmp_path):
    calls = {"flush": 0}

    class _BrokenRecordFunnel:
        def record_rfq(self, _rec):
            raise RuntimeError("write failed")

        def flush(self):
            calls["flush"] += 1

    runner, journal, _transport = _make_harness(
        tmp_path, armed=False, tape_ts=NOW, funnel=_BrokenRecordFunnel(),
    )
    try:
        rfq_id = _live_rfq_id("rfq-dis")
        runner.handle_event("rfq_created", _nba_msg(rfq_id), received_ts=NOW)
        assert runner._funnel_enabled is False
        assert runner.flush_funnel() is False
        assert calls["flush"] == 0
    finally:
        journal.close()


# ---- Dec 25 Astra fix package: admission prefilter, FunnelWriter parity, retention, metrics ----

def test_prefilter_admission_excludes_and_samples(tmp_path):
    import admission as adm

    cfg = cand.CandidateConfig()
    cache = adm.GameScheduleCache({
        "LEG_IN": ("g1", NOW + 1800.0),
        "LEG_IN2": ("g2", NOW + 1800.0),
        "LEG_DEAD": ("g3", NOW + 300.0),
        "LEG_EARLY": ("g4", NOW + 7200.0),
    })
    dq = adm.DeadlineEventQueue(maxsize=10, clock=lambda: NOW)
    pf = WSEventPrefilter(
        dq, KnownRFQSet(), schedule_cache=cache, admission_cfg=cfg, audit_rate=0.0,
    )
    m0 = int(NOW // 60) * 60

    # Same-game RFQ excluded and NOT in queue
    assert pf("rfq_created", _rfq_msg("sg-1", same_game=True), NOW) is False
    # Timing-dead excluded
    assert pf("rfq_created", {
        "id": "dead-1",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-A", "market_ticker": "LEG_DEAD", "side": "yes"},
            {"event_ticker": "KXNBAGAME-B", "market_ticker": "LEG_IN2", "side": "yes"},
        ],
    }, NOW) is False
    # Too-early admitted
    assert pf("rfq_created", {
        "id": "early-1",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-C", "market_ticker": "LEG_EARLY", "side": "yes"},
            {"event_ticker": "KXNBAGAME-D", "market_ticker": "LEG_IN2", "side": "yes"},
        ],
    }, NOW) is True

    assert dq.qsize() == 1
    typ, msg, _ts, meta = dq.get(timeout=0)
    assert typ == "rfq_created" and msg["id"] == "early-1"
    assert meta["sampled"] is False
    assert meta["would_exclude"] is None

    adm_counts = pf.drain_admission_counts()
    assert adm_counts[m0]["excluded_same_game"] == 1
    assert adm_counts[m0]["excluded_timing_dead"] == 1
    assert adm_counts[m0]["admitted_class0"] == 1

    # Forced audit sampling (audit_rate=1.0) admits would-exclude RFQ with would_exclude in meta
    pf_s = WSEventPrefilter(
        dq, KnownRFQSet(), schedule_cache=cache, admission_cfg=cfg, audit_rate=1.0,
    )
    assert pf_s("rfq_created", _rfq_msg("sg-sampled", same_game=True), NOW) is True
    typ_s, msg_s, _ts_s, meta_s = dq.get(timeout=0)
    assert typ_s == "rfq_created" and msg_s["id"] == "sg-sampled"
    assert meta_s["sampled"] is True
    assert meta_s["would_exclude"] == "same_game"
    assert pf_s.drain_admission_counts()[m0]["audit_would_exclude_admitted"] == 1


def test_funnel_off_path_parity_and_error_disable(tmp_path):
    seq = [
        _rfq_msg(_live_rfq_id("par-ok")),
        _rfq_msg(_live_rfq_id("par-sg"), same_game=True),
        _rfq_msg(_live_rfq_id("par-ok2")),
    ]

    def _run_seq(sub: str, funnel_obj):
        sub_dir = tmp_path / sub
        sub_dir.mkdir()
        runner, journal, _transport = _make_harness(sub_dir, armed=False, tape_ts=NOW, funnel=funnel_obj)
        for msg in seq:
            runner.handle_event("rfq_created", msg, received_ts=NOW)
        rows = [
            (r["rfq_id"], r["action"], r["reason"])
            for r in journal._c.execute("SELECT rfq_id, action, reason FROM decisions ORDER BY decision_id").fetchall()
        ]
        return runner, journal, rows

    # 1. funnel=None
    _r0, j0, dec0 = _run_seq("none", None)
    j0.close()

    # 2. FunnelWriter(normal store)
    s1 = FunnelStore(str(tmp_path / "f1.sqlite3"), defer_commits=True)
    w1 = FunnelWriter(s1)
    _r1, j1, dec1 = _run_seq("normal", w1)
    w1.close()
    j1.close()

    # 3. FunnelWriter(stalled store)
    s2 = FunnelStore(str(tmp_path / "f2.sqlite3"), defer_commits=True)
    w2 = FunnelWriter(s2)
    blocker = threading.Event()
    s2.record_rfq = lambda _rec: blocker.wait()
    _r2, j2, dec2 = _run_seq("stalled", w2)
    j2.close()
    # Unblock and close cleanly so worker thread exits
    blocker.set()
    w2.close(timeout=5.0)

    assert dec0 == dec1 == dec2

    # 4. FunnelWriter whose store raises on every op
    s3 = FunnelStore(str(tmp_path / "f3.sqlite3"), defer_commits=True)

    def _boom(*_a, **_kw):
        raise RuntimeError("disk boom")

    s3.record_rfq = _boom
    w3 = FunnelWriter(s3)
    r3, j3, dec3 = _run_seq("error", w3)
    assert dec3 == dec0
    assert w3.flush_wait(timeout=5.0) is True
    assert r3.flush_funnel() is False
    assert r3._funnel_enabled is False
    assert w3.failed is not None
    w3.close(timeout=5.0)
    j3.close()


def test_runner_funnel_retention_counts_bulk_and_stores_protected(tmp_path):
    store = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    runner, journal, _transport = _make_harness(tmp_path, armed=False, tape_ts=NOW, funnel=store)
    runner.funnel_retention = True
    try:
        # Protected RFQ (cross-game, covered, in-band) leaves a full row.
        prot_id = _live_rfq_id("ret-prot")
        runner.handle_event("rfq_created", _rfq_msg(prot_id), received_ts=NOW)
        assert store.get_rfq(prot_id) is not None

        # Bulk RFQ (coverage=0 due to unmapped leg) leaves NO row and one class-count bump.
        bulk_msg = {
            "id": "ret-bulk",
            "market_ticker": "KXMVECROSS-BULK",
            "mve_selected_legs": [
                {"event_ticker": "KXNBAGAME-26DEC23CHIMIA", "market_ticker": "LEG1", "side": "yes"},
                {"event_ticker": "KXNBAGAME-26DEC23PORBOS", "market_ticker": "UNMAPPED", "side": "yes"},
            ],
            "contracts_fp": "1.00",
        }
        runner.handle_event("rfq_created", bulk_msg, received_ts=NOW)
        assert store.get_rfq("ret-bulk") is None
        totals = store.class_count_totals()
        assert len(totals) == 1
        assert totals[0]["coverage"] == 0
        assert totals[0]["n"] == 1
    finally:
        store.close()
        journal.close()


def test_metrics_recorder_valid_and_late_decisions(tmp_path):
    from runner import MetricsRecorder

    clock = [NOW]
    metrics = MetricsRecorder(clock=lambda: clock[0])
    runner, journal, _transport = _make_harness(
        tmp_path, armed=False, tape_ts=NOW, clock=lambda: clock[0],
    )
    runner.metrics = metrics
    try:
        rfq_valid = _live_rfq_id("met-valid")
        runner.handle_event("rfq_created", _rfq_msg(rfq_valid), received_ts=NOW)
        snap = metrics.snapshot()
        assert snap["current_hour"]["decisions"] >= 1
        assert snap["current_hour"]["distinct_valid"] >= 1
        assert snap["current_hour"]["late"] == 0

        # Move clock past deadline (TIP - 600 = NOW + 1200) -> decision counts as late, not valid.
        clock[0] = TIP - 300.0
        # The live poller re-fetches on its 60 s loop, so the snapshot a
        # decision consumes at the moved clock was fetched at that clock,
        # not at NOW (ESPN snapshot-age gate, gate-map row 43, Dec 28, 2026).
        runner._espn_state = lambda: _espn_snap(fetched_at=clock[0])
        rfq_late = _live_rfq_id("met-late")
        runner.handle_event("rfq_created", _rfq_msg(rfq_late), received_ts=clock[0])
        snap2 = metrics.snapshot()
        assert snap2["current_hour"]["decisions"] == 2
        assert snap2["current_hour"]["distinct_valid"] == 1
        assert snap2["current_hour"]["late"] == 1
    finally:
        journal.close()

