"""Tests confirming the three removed S2 CLV kill sites never halt (Luc Dec 30, 2026)."""

from __future__ import annotations

import json

import candidate as cand
import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_EXECUTED
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s2_clv import PRINT_VALID, S2ClvStore
from s2_config import S2Config
from s2_decide import S2_KILLED, S2_QUOTE
from s2_engine import S2Engine
from s2_runner import S2Runner

NOW = 1798300000.0
TIP = NOW + 3600.0


class _FakeVenueTransport:
    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.venue_quotes: dict[str, dict] = {}
        self.readback_fp = "15.00"
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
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
        return [dict(r) for r in self.venue_quotes.values() if r.get("status") == status]

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)
        if venue_quote_id in self.venue_quotes and self.venue_quotes[venue_quote_id].get("status") != "executed":
            self.venue_quotes[venue_quote_id]["status"] = "cancelled"

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono: float | None = None):
        self.confirmed.append((venue_quote_id, rfq_id))

    def get_market(self, ticker: str):
        return {"ticker": ticker, "status": "active"}

    def get_settlements(self):
        return []


def _cfg(**kw) -> S2Config:
    return S2Config(require_probe_confirmation=False, **kw)


def _write_tape(path, *, ts: float = NOW, p1: float = 0.70, p2: float = 0.50):
    rows = []
    for tk, p, ev in (
        ("L1", p1, "nba:2026-12-26-CHI-MIA"),
        ("L2", p2, "nba:2026-12-26-POR-BOS"),
    ):
        for book in ("dk", "fd", "mgm"):
            rows.append({
                "tk": tk, "book": book, "side": "yes", "prob": p, "t": ts,
                "bb_event": ev, "period": "full", "removed": False,
                "is_placeholder_cap": False, "player": None,
            })
            rows.append({
                "tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": ts,
                "bb_event": ev, "period": "full", "removed": False,
                "is_placeholder_cap": False, "player": None,
            })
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
    return {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "L1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "L2", "side": "yes"},
        ],
        "target_cost_dollars": target_cost,
    }


def _setup_runner(tmp_path, *, clv_store, armed: bool = True):
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, ts=NOW)
    tape = TapeConsensus(str(tape_path))
    j = Journal(str(tmp_path / "journal.sqlite3"))
    t = _FakeVenueTransport()
    cfg = _cfg()
    eng = S2Engine(
        j, cfg=cfg, transport=t, armed=armed, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW, mono_clock=lambda: 100.0, state_dir=str(tmp_path),
    )
    runner = S2Runner(
        engine=eng,
        journal=j,
        tape=tape,
        espn_state=lambda: _snap(NOW),
        client=t,
        transport=t,
        s2_cfg=cfg,
        clv_store=clv_store,
        clock=lambda: NOW,
        mono_clock=lambda: 100.0,
    )
    return j, t, eng, runner


def _events(j: Journal, kind: str) -> list[dict]:
    rows = j._c.execute(
        "SELECT ref, payload_json FROM events WHERE kind = ? ORDER BY id ASC",
        (kind,),
    ).fetchall()
    return [{"ref": r["ref"], "payload": json.loads(r["payload_json"])} for r in rows]


class _StubClvStore:
    def __init__(self, *, fail_record: bool = False, fail_update: bool = False, fail_void: bool = False):
        self.fail_record = fail_record
        self.fail_update = fail_update
        self.fail_void = fail_void
        self.calls: list[str] = []

    def record_print(self, **kwargs):
        self.calls.append("record_print")
        if self.fail_record:
            raise RuntimeError("injected record_print failure")

    def update_print_send(self, **kwargs):
        self.calls.append("update_print_send")
        if self.fail_update:
            raise RuntimeError("injected update_print_send failure")

    def void_print(self, rfq_id):
        self.calls.append("void_print")
        if self.fail_void:
            raise RuntimeError("injected void_print failure")

    def summary(self):
        return {}


def test_s2_clv_adverse_selection_is_advisory_no_halt(tmp_path):
    clv = S2ClvStore(str(tmp_path / "clv.sqlite3"))
    j, t, eng, runner = _setup_runner(tmp_path, clv_store=clv)

    for i in range(20):
        rid = f"r-adv-{i}"
        dec = cand.Decision(
            cand.QUOTE, cand.QUOTE, rid, band="primary", arm="live",
            fair_no=0.75, quote_price=0.75, tick_delta=0.0,
            component_games=("nba:2026-12-26:CHI@MIA", "nba:2026-12-26:POR@BOS"),
            component_id="c1", event_date="2026-12-26", resolved_quantity=2.0,
        )
        legs = [{
            "ticker": "L1", "side": "yes", "game_key": "nba:2026-12-26:CHI@MIA",
            "p_cons_yes": 0.50, "source_ts": NOW, "game_start_ts": TIP,
        }]
        j.record_decision(dec, legs, NOW)
        j.persist_intent(
            quote_id=f"q:{rid}", decision_id=f"dec:{rid}", rfq_id=rid,
            price=0.75, quantity=2.0, reserved_fee=0.03, reserved_exposure=1.53,
            band="primary", component_id="c1", event_date="2026-12-26",
            fair_at_submission=0.75, ts=NOW,
        )
        j.record_execution(
            execution_id=f"ex:{rid}", quote_id=f"q:{rid}", venue_execution_id=f"vx:{rid}",
            side="no", price=0.75, quantity=2.0, fee_actual=0.03, ts=NOW,
        )
        j.set_quote_state(f"q:{rid}", Q_EXECUTED, NOW)
        clv.record_print(
            rfq_id=rid, quote_id=f"q:{rid}", band="primary", quote_price=0.75,
            fair_no=0.75, reserve=0.0, ts=NOW,
            legs=[{
                "ticker": "L1", "side": "yes",
                "game_key": "nba:2026-12-26:CHI@MIA", "start_ts": TIP, "p_quote": 0.50,
            }],
            state=PRINT_VALID,
        )
        clv.mark_filled(rid)
        clv.record_leg_close(rid, 0, 0.52, closed_ts=TIP - 10.0)  # -2.0c < -1.5c threshold

    runner.clv_sweep(NOW + 1.0)
    assert j.killed is False
    assert eng.integrity_halted is False
    assert eng.ledger.envelope_halted is False
    assert runner._clv_halt_tripped is False
    assert runner._clv_advisory_tripped is True
    assert runner.status_payload(ws_connects=0)["clv_advisory_tripped"] is True
    assert t.deleted == []
    assert not (tmp_path / "clv_halt_alert.json").exists()

    evs = _events(j, "s2_clv_auto_halt")
    assert len(evs) == 1
    assert evs[0]["payload"]["tripped"] is True
    assert evs[0]["payload"]["integrity_halt"] is False
    assert evs[0]["payload"]["action"] == "advisory_no_halt"

    # Second sweep while still tripped adds no duplicate event.
    runner.clv_sweep(NOW + 2.0)
    assert len(_events(j, "s2_clv_auto_halt")) == 1
    assert j.killed is False

    # Untripped sweep resets the edge-trigger latch.
    runner.s2_cfg = _cfg(clv_halt_min_fills=25)
    runner.clv_sweep(NOW + 3.0)
    assert runner._clv_advisory_tripped is False
    assert len(_events(j, "s2_clv_auto_halt")) == 1

    clv.close()
    eng.ledger.close()
    j.close()


def test_s2_clv_record_failed_journals_and_continues(tmp_path):
    clv_stub = _StubClvStore(fail_record=True)
    j, t, eng, runner = _setup_runner(tmp_path, clv_store=clv_stub)

    dec = runner.on_rfq_created(_rfq_msg("r-rec-fail"), received_ts=NOW)

    assert j.killed is False
    assert dec is not None
    assert dec.reason != S2_KILLED
    assert dec.action == S2_QUOTE
    assert "record_print" in clv_stub.calls
    assert "update_print_send" in clv_stub.calls

    evs = _events(j, "s2_clv_record_failed")
    assert len(evs) == 1
    assert evs[0]["ref"] == "r-rec-fail"
    assert "injected record_print failure" in evs[0]["payload"]["error"]

    eng.ledger.close()
    j.close()


def test_s2_clv_update_failed_journals_and_continues(tmp_path):
    # Case 1: update_print_send raises on quoted RFQ.
    d1 = tmp_path / "update_send"
    d1.mkdir()
    clv_stub1 = _StubClvStore(fail_update=True, fail_void=True)
    j1, t1, eng1, runner1 = _setup_runner(d1, clv_store=clv_stub1, armed=True)

    dec1 = runner1.on_rfq_created(_rfq_msg("r-upd-fail"), received_ts=NOW)
    assert j1.killed is False
    assert dec1 is not None
    assert dec1.reason != S2_KILLED
    assert "update_print_send" in clv_stub1.calls
    evs1 = _events(j1, "s2_clv_update_failed")
    assert len(evs1) == 1
    assert evs1[0]["ref"] == "r-upd-fail"
    assert "injected update_print_send failure" in evs1[0]["payload"]["error"]
    eng1.ledger.close()
    j1.close()

    # Case 2: void_print raises on unsent RFQ (disarmed runner).
    d2 = tmp_path / "update_void"
    d2.mkdir()
    clv_stub2 = _StubClvStore(fail_update=True, fail_void=True)
    j2, t2, eng2, runner2 = _setup_runner(d2, clv_store=clv_stub2, armed=False)

    dec2 = runner2.on_rfq_created(_rfq_msg("r-void-fail"), received_ts=NOW)
    assert j2.killed is False
    assert dec2 is not None
    assert dec2.reason != S2_KILLED
    assert "void_print" in clv_stub2.calls
    evs2 = _events(j2, "s2_clv_update_failed")
    assert len(evs2) == 1
    assert evs2[0]["ref"] == "r-void-fail"
    assert "injected void_print failure" in evs2[0]["payload"]["error"]
    eng2.ledger.close()
    j2.close()
