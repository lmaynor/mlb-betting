"""Tests for R2 Fix Brief D: shared last-look identity, clock ordering, anchors, margins."""

from __future__ import annotations

import json
import time

import pytest

import candidate as cand
import s1_runner  # noqa: F401 -- ensures repo root is on sys.path
import s2_runner  # noqa: F401
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_CONFIRMED, Q_DECLINED
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s1_config import (
    S1_CONFIRM_SAFETY_MARGIN_S,
    s1_candidate_config,
    s1_risk_config,
)
from s1_engine import CONFIRM_DEADLINE_S, S1Engine
from s1_runner import S1Runner
from s2_config import S2Config
from s2_decide import S2_QUOTE
from s2_engine import S2Engine
from s2_runner import S2Runner

NOW = 1798300000.0


class _S1FakeTransport:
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


class _S2FakeTransport:
    def __init__(self, *, market_fn=None):
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.venue_quotes: dict[str, dict] = {}
        self.market_fn = market_fn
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

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono: float | None = None):
        self.confirmed.append((venue_quote_id, rfq_id))

    def get_market(self, ticker: str):
        if self.market_fn is not None:
            return self.market_fn(ticker)
        return {"ticker": ticker, "status": "active"}


def _write_tape(
    path,
    ts: float,
    *,
    ev1: str = "nba:2026-12-26-CHI-MIA",
    ev2: str = "nba:2026-12-26-POR-BOS",
    p1: float = 0.50,
    p2: float = 0.50,
):
    rows = []
    for tk, p, ev in (("LEG1", p1, ev1), ("LEG2", p2, ev2)):
        for book in ("dk", "fd", "mgm"):
            rows.append({
                "tk": tk, "book": book, "side": "yes", "prob": p,
                "t": ts, "bb_event": ev, "period": "full",
                "removed": False, "is_placeholder_cap": False, "player": None,
            })
            rows.append({
                "tk": tk, "book": book, "side": "no", "prob": 1.0 - p,
                "t": ts, "bb_event": ev, "period": "full",
                "removed": False, "is_placeholder_cap": False, "player": None,
            })
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def _snap(ts: float = NOW, *, tip_offset_s: float = 300 * 60) -> GameStateSnapshot:
    return GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState(
                "nba:2026-12-26:CHI@MIA", "e1", ts + tip_offset_s, "pre", "STATUS_SCHEDULED", "MIA", "CHI"
            ),
            "nba:2026-12-26:POR@BOS": GameState(
                "nba:2026-12-26:POR@BOS", "e2", ts + tip_offset_s, "pre", "STATUS_SCHEDULED", "BOS", "POR"
            ),
        },
        fetched_at=ts,
    )


def _s1_rfq_msg(rfq_id: str) -> dict:
    return {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-S1",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "contracts_fp": "1.00",
    }


def _s2_rfq_msg(rfq_id: str) -> dict:
    return {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        # $10 budget: venue-derived bound at 0.65 is 15.01, so the fake
        # venue's 15.00 readback verifies (Amendment 1).
        "target_cost_dollars": "10.00",
    }


def _make_s1(tmp_path, *, clock=None, msp=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, NOW)
    tape = TapeConsensus(str(tape_path))
    j = Journal(str(tmp_path / "journal.sqlite3"))
    t = _S1FakeTransport()
    clk = (lambda: NOW) if clock is None else clock
    cfg = s1_candidate_config()
    rc = s1_risk_config()
    eng = S1Engine(j, cfg=cfg, risk_cfg=rc, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=clk)
    snap = _snap(NOW)
    status_fn = (lambda _tk: ("active", time.monotonic())) if msp is None else msp
    runner = S1Runner(
        engine=eng, journal=j, tape=tape, espn_state=lambda: snap,
        transport=t, cfg=cfg, clock=clk, market_status_provider=status_fn,
    )
    return runner, j, t, tape_path


def _make_s2(tmp_path, *, wall_clock=None, mono_clock=None, market_fn=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, NOW, p1=0.70, p2=0.50)
    tape = TapeConsensus(str(tape_path))
    j = Journal(str(tmp_path / "journal.sqlite3"))
    t = _S2FakeTransport(market_fn=market_fn)
    w_clk = (lambda: NOW) if wall_clock is None else wall_clock
    m_clk = (lambda: 100.0) if mono_clock is None else mono_clock
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(
        j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=w_clk, mono_clock=m_clk, state_dir=str(tmp_path),
    )
    runner = S2Runner(
        engine=eng, journal=j, tape=tape, espn_state=lambda: _snap(NOW, tip_offset_s=3600.0),
        client=t, transport=t, s2_cfg=cfg, clock=w_clk, mono_clock=m_clk,
    )
    return runner, j, t, eng, tape_path


# ---- Fix D1: last-look event identity (both arms) ----

def test_r2fix_s1_last_look_event_mismatch_declines(tmp_path, monkeypatch):
    mono_now = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: mono_now[0])
    r, j, t, tape_path = _make_s1(tmp_path / "s1_ev")
    d = r.handle_event("rfq_created", _s1_rfq_msg("s1-ev-mis"), received_ts=NOW)
    assert d is not None and d.action == cand.QUOTE

    # Ticker LEG1 is reused for a DIFFERENT event with fresh coherent books before acceptance
    _write_tape(tape_path, NOW, ev1="nba:2026-12-27-BOS-NYK", ev2="nba:2026-12-26-POR-BOS")
    r.tape = TapeConsensus(str(tape_path))

    res = r.handle_event(
        "quote_accepted",
        {"quote_id": "vq-s1-ev-mis", "accepted_side": "no"},
        received_ts=NOW,
        received_mono=1000.0,
    )
    assert res == "DECLINED"
    assert t.confirmed == []
    q_row = j.quote_for_rfq("s1-ev-mis")
    assert q_row["state"] == Q_DECLINED
    assert q_row["note"] == "leg_event_mismatch"
    ev = json.loads(
        j._c.execute(
            "SELECT payload_json FROM events WHERE kind='s1_last_look' AND ref='s1-ev-mis' ORDER BY id DESC LIMIT 1"
        ).fetchone()["payload_json"]
    )
    assert ev["outcome"] == "decline"
    assert ev["reason"] == "leg_event_mismatch"
    assert ev["saved_game_key"] == "nba:2026-12-26:CHI@MIA"
    assert ev["constituent_game_key"] == "nba:2026-12-27:BOS@NYK"
    j.close()


def test_r2fix_s2_last_look_event_mismatch_declines(tmp_path):
    r, j, t, eng, tape_path = _make_s2(tmp_path / "s2_ev")
    d = r.on_rfq_created(_s2_rfq_msg("s2-ev-mis"), received_ts=NOW)
    assert d.action == S2_QUOTE

    # Reused ticker LEG1 switches event between submission and acceptance
    _write_tape(tape_path, NOW, ev1="nba:2026-12-27-BOS-NYK", ev2="nba:2026-12-26-POR-BOS", p1=0.70, p2=0.50)
    r.tape = TapeConsensus(str(tape_path))

    res = r.handle_event(
        "quote_accepted",
        {"quote_id": "vq-s2-ev-mis", "accepted_side": "no"},
        received_ts=NOW,
        receipt_mono=100.0,
    )
    assert res == "DECLINED"
    assert t.confirmed == []
    q_row = j.get_quote("q:s2-ev-mis")
    assert q_row["state"] == Q_DECLINED
    assert q_row["note"] == "leg_event_mismatch"
    # R3 (c2): the decline reservation is held until venue terminal-state
    # evidence, then released by the decline-hold processor.
    assert eng.ledger.snapshot(NOW)["concurrent_wc"] > 0.0
    t.venue_quotes["vq-s2-ev-mis"]["status"] = "cancelled"
    eng._process_decline_holds(NOW)
    assert eng.ledger.snapshot(NOW)["concurrent_wc"] == 0.0
    eng.ledger.close()
    j.close()


# ---- Fix D2: clock sampled after polling + final revalidation (both arms) ----

def test_r2fix_s2_status_clock_sampled_after_poll(tmp_path):
    wall = [NOW]
    mono = [100.0]

    def _advancing_provider(ticker: str) -> dict:
        # Provider takes time and stamps its response using the advanced clock
        wall[0] += 0.15
        mono[0] += 0.15
        return {
            "ticker": ticker,
            "status": "active",
            "fetched_ts": wall[0],
            "fetched_mono": mono[0],
        }

    r, j, t, eng, _ = _make_s2(
        tmp_path / "s2_clk",
        wall_clock=lambda: wall[0],
        mono_clock=lambda: mono[0],
        market_fn=_advancing_provider,
    )
    d = r.on_rfq_created(_s2_rfq_msg("s2-adv-clk"), received_ts=NOW)
    assert d.action == S2_QUOTE

    # Receipt mono was 100.0; two polls advance mono to 100.30 (< 2.5s budget) and wall to NOW+0.30.
    # Previously confirm_wall/mono_now sampled BEFORE polling read negative age and declined!
    res = r.handle_event(
        "quote_accepted",
        {"quote_id": "vq-s2-adv-clk", "accepted_side": "no"},
        received_ts=NOW,
        receipt_mono=100.0,
    )
    assert res == "CONFIRMED"
    assert t.confirmed == [("vq-s2-adv-clk", "s2-adv-clk")]
    assert j.get_quote("q:s2-adv-clk")["state"] == Q_CONFIRMED
    eng.ledger.close()
    j.close()


def test_r2fix_s1_last_look_final_revalidation(tmp_path, monkeypatch):
    mono_now = [1000.0]
    wall_now = [NOW]
    monkeypatch.setattr(time, "monotonic", lambda: mono_now[0])

    # Case A: LEG1 status is 4.0s old at poll 1 (<= 5.0s bound), then poll 2 advances
    # monotonic clock by +1.5s so LEG1 status is 5.5s old at final revalidation -> DECLINED!
    def _msp_aging(ticker: str):
        if ticker == "LEG1":
            return ("active", mono_now[0] - 4.0)
        mono_now[0] += 1.5
        return ("active", mono_now[0])

    r1, j1, t1, _ = _make_s1(tmp_path / "s1_status_age", clock=lambda: wall_now[0], msp=_msp_aging)
    d1 = r1.handle_event("rfq_created", _s1_rfq_msg("s1-reval-mkt"), received_ts=NOW)
    assert d1 is not None and d1.action == cand.QUOTE

    res1 = r1.handle_event(
        "quote_accepted",
        {"quote_id": "vq-s1-reval-mkt", "accepted_side": "no"},
        received_ts=NOW,
        received_mono=1000.0,
    )
    assert res1 == "DECLINED"
    assert t1.confirmed == []
    assert j1.quote_for_rfq("s1-reval-mkt")["state"] == Q_DECLINED
    ev1 = json.loads(
        j1._c.execute(
            "SELECT payload_json FROM events WHERE kind='s1_last_look' AND ref='s1-reval-mkt' ORDER BY id DESC LIMIT 1"
        ).fetchone()["payload_json"]
    )
    assert ev1["reason"] == "leg_market_not_open"
    assert ev1["ticker"] == "LEG1"
    assert ev1["final_revalidation"] is True
    j1.close()

    # Case B: tape constituent starts fresh at 2.0s old, then market poll advances wall clock
    # by +1.5s (now 3.5s > 3.0s) -> final revalidation declines as leg_stale_at_confirm!
    mono_now[0] = 2000.0
    wall_now[0] = NOW + 2.0

    def _msp_wall_adv(ticker: str):
        if ticker == "LEG2":
            wall_now[0] += 1.5
        return ("active", mono_now[0])

    r2, j2, t2, _ = _make_s1(tmp_path / "s1_tape_age", clock=lambda: wall_now[0], msp=_msp_wall_adv)
    d2 = r2.handle_event("rfq_created", _s1_rfq_msg("s1-reval-tape"), received_ts=NOW + 2.0)
    assert d2 is not None and d2.action == cand.QUOTE

    res2 = r2.handle_event(
        "quote_accepted",
        {"quote_id": "vq-s1-reval-tape", "accepted_side": "no"},
        received_ts=NOW + 2.0,
        received_mono=2000.0,
    )
    assert res2 == "DECLINED"
    assert t2.confirmed == []
    ev2 = json.loads(
        j2._c.execute(
            "SELECT payload_json FROM events WHERE kind='s1_last_look' AND ref='s1-reval-tape' ORDER BY id DESC LIMIT 1"
        ).fetchone()["payload_json"]
    )
    assert ev2["reason"] == "leg_stale_at_confirm"
    assert ev2["final_revalidation"] is True
    j2.close()


# ---- Fix D3: S2 tape freshness evaluated at last-look time ----

def test_r2fix_s2_tape_freshness_at_last_look(tmp_path):
    wall = [NOW]
    mono = [100.0]
    r, j, t, eng, _ = _make_s2(
        tmp_path / "s2_ll_tape",
        wall_clock=lambda: wall[0],
        mono_clock=lambda: mono[0],
    )
    d = r.on_rfq_created(_s2_rfq_msg("s2-ll-stale"), received_ts=NOW)
    assert d.action == S2_QUOTE

    # Acceptance was stamped fresh at receipt (received_ts = NOW + 1.0),
    # then a queue delay pushes last-look wall clock to NOW + 4.0 (> 3.0s tape window),
    # while mono elapsed (1.0s) is still inside the 2.5s confirm deadline.
    wall[0] = NOW + 4.0
    mono[0] = 101.0
    res = r.handle_event(
        "quote_accepted",
        {"quote_id": "vq-s2-ll-stale", "accepted_side": "no"},
        received_ts=NOW + 1.0,
        receipt_mono=100.0,
    )
    assert res == "DECLINED"
    assert t.confirmed == []
    q_row = j.get_quote("q:s2-ll-stale")
    assert q_row["state"] == Q_DECLINED
    assert q_row["note"] == "leg_stale_at_confirm"
    # R3 (c2): held until venue terminal-state evidence.
    assert eng.ledger.snapshot(wall[0])["concurrent_wc"] > 0.0
    t.venue_quotes["vq-s2-ll-stale"]["status"] = "cancelled"
    eng._process_decline_holds(wall[0])
    assert eng.ledger.snapshot(wall[0])["concurrent_wc"] == 0.0
    eng.ledger.close()
    j.close()


# ---- Fix D4: S2 must not manufacture a receipt anchor ----

def test_r2fix_s2_missing_receipt_anchor_fails_closed(tmp_path):
    r, j, t, eng, _ = _make_s2(tmp_path / "s2_no_anchor")
    d = r.on_rfq_created(_s2_rfq_msg("s2-no-anc"), received_ts=NOW)
    assert d.action == S2_QUOTE

    # handle_event called with NO receipt_mono, NO admission["receipt_mono"], NO msg["_s2_receipt_mono"]
    res = r.handle_event(
        "quote_accepted",
        {"quote_id": "vq-s2-no-anc", "accepted_side": "no"},
        received_ts=NOW,
    )
    assert res == "DECLINED"
    assert t.confirmed == []
    q_row = j.get_quote("q:s2-no-anc")
    assert q_row["state"] == Q_DECLINED
    assert q_row["note"] == "confirm_anchor_unavailable"
    # R3 (c2): held until venue terminal-state evidence.
    assert eng.ledger.snapshot(NOW)["concurrent_wc"] > 0.0
    t.venue_quotes["vq-s2-no-anc"]["status"] = "cancelled"
    eng._process_decline_holds(NOW)
    assert eng.ledger.snapshot(NOW)["concurrent_wc"] == 0.0
    evs = j._c.execute(
        "SELECT payload_json FROM events WHERE kind = 's2_confirm_anchor_unavailable' AND ref = 's2-no-anc'"
    ).fetchall()
    assert len(evs) == 1
    eng.ledger.close()
    j.close()


# ---- Fix D5: S1 confirm safety margin inside frozen 3.0s deadline ----

def test_r2fix_s1_confirm_safety_margin(tmp_path, monkeypatch):
    assert CONFIRM_DEADLINE_S == pytest.approx(3.0)
    assert S1_CONFIRM_SAFETY_MARGIN_S == pytest.approx(0.5)

    mono_now = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: mono_now[0])

    # 1. Confirm landing at 2.6s (inside final 0.5s of 3.0s budget) -> declines as confirm_deadline_exceeded
    r1, j1, t1, _ = _make_s1(tmp_path / "s1_inside_margin")
    d1 = r1.handle_event("rfq_created", _s1_rfq_msg("s1-margin-late"), received_ts=NOW)
    assert d1 is not None and d1.action == cand.QUOTE

    mono_now[0] = 1002.6
    res1 = r1.handle_event(
        "quote_accepted",
        {"quote_id": "vq-s1-margin-late", "accepted_side": "no"},
        received_ts=NOW,
        received_mono=1000.0,
    )
    assert res1 == "DECLINED"
    assert t1.confirmed == []
    q1 = j1.quote_for_rfq("s1-margin-late")
    assert q1["state"] == Q_DECLINED
    assert q1["note"] == "confirm_deadline_exceeded"
    ev1 = json.loads(
        j1._c.execute(
            "SELECT payload_json FROM events WHERE kind='s1_last_look' AND ref='s1-margin-late' ORDER BY id DESC LIMIT 1"
        ).fetchone()["payload_json"]
    )
    assert ev1["reason"] == "confirm_deadline_exceeded"
    assert ev1["budget_s"] == pytest.approx(2.5)
    j1.close()

    # 2. Confirm landing at 2.4s (outside final 0.5s) -> confirms
    mono_now[0] = 2002.4
    r2, j2, t2, _ = _make_s1(tmp_path / "s1_outside_margin")
    d2 = r2.handle_event("rfq_created", _s1_rfq_msg("s1-margin-ok"), received_ts=NOW)
    assert d2 is not None and d2.action == cand.QUOTE

    res2 = r2.handle_event(
        "quote_accepted",
        {"quote_id": "vq-s1-margin-ok", "accepted_side": "no"},
        received_ts=NOW,
        received_mono=2000.0,
    )
    assert res2 == "CONFIRMED"
    assert t2.confirmed == [("vq-s1-margin-ok", "s1-margin-ok")]
    assert j2.quote_for_rfq("s1-margin-ok")["state"] == Q_CONFIRMED
    j2.close()
