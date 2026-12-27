"""Gate-integrity audit (Dec 26, 2026): the S2 sends pause must clear.

`S2Engine.process_rfq` sets the journal `sends_paused` meta on an uncertain
send or an ack slower than the configured budget, and holds every later
quote at INTENT (never transmitted) while it is set. S1's recovery
coordinator calls `engine.resume_sends` once its unresolved count reaches
zero; S2 called it nowhere, so the first slow ack or uncertain send would
have paused S2's sends permanently while decisions kept flowing and the
runner looked healthy. Existing S2 tests worked around the gap by clearing
the meta by hand (`j.meta_del("sends_paused")`). These tests pin the
production behavior: the periodic recovery sweep resumes sends exactly
when no quote remains in a reserved state in either store.
"""

from __future__ import annotations

import json

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_CANCELLED
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s2_config import S2Config
from s2_decide import S2_QUOTE
from s2_engine import S2Engine
from s2_runner import S2Runner

NOW = 1798300000.0


class _FakeTransport:
    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []
        self.venue_quotes: dict[str, dict] = {}
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        vid = f"vq-{rfq_id}"
        self.venue_quotes[vid] = {
            "id": vid,
            "rfq_id": rfq_id,
            "status": "open",
            # $10 budget at fair 0.65: venue-derived bound is 15.01, so a
            # 15.00 read-back verifies (Amendment 1).
            "no_contracts_fp": "15.00",
        }
        return vid, 5.0

    def get_quote(self, venue_quote_id: str):
        return self.venue_quotes.get(venue_quote_id)

    def get_quotes(self, status: str = "open"):
        return [dict(r) for r in self.venue_quotes.values() if r.get("status") == status]

    def delete_quote(self, venue_quote_id: str):
        if venue_quote_id in self.venue_quotes:
            self.venue_quotes[venue_quote_id]["status"] = "cancelled"

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono=None):
        pass

    def get_market(self, ticker: str):
        return {"ticker": ticker, "status": "active"}


def _write_tape(path, ts: float):
    rows = []
    for tk, p, ev in (("LEG1", 0.70, "nba:2026-12-26-CHI-MIA"),
                      ("LEG2", 0.50, "nba:2026-12-26-POR-BOS")):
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


def _snap(ts: float) -> GameStateSnapshot:
    return GameStateSnapshot(
        games={
            "nba:2026-12-26:CHI@MIA": GameState(
                "nba:2026-12-26:CHI@MIA", "e1", ts + 3600, "pre", "STATUS_SCHEDULED", "MIA", "CHI"
            ),
            "nba:2026-12-26:POR@BOS": GameState(
                "nba:2026-12-26:POR@BOS", "e2", ts + 3600, "pre", "STATUS_SCHEDULED", "BOS", "POR"
            ),
        },
        fetched_at=ts,
    )


def _rfq_msg(rfq_id: str) -> dict:
    return {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC26CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC26PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "target_cost_dollars": "10.00",
    }


def _make_runner(tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, NOW)
    tape = TapeConsensus(str(tape_path))
    j = Journal(str(tmp_path / "journal.sqlite3"))
    t = _FakeTransport()
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(
        j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW, mono_clock=lambda: 100.0, state_dir=str(tmp_path),
    )
    runner = S2Runner(
        engine=eng, journal=j, tape=tape, espn_state=lambda: _snap(NOW),
        client=t, transport=t, s2_cfg=cfg, clock=lambda: NOW, mono_clock=lambda: 100.0,
    )
    return runner, j, t, eng


def test_sends_pause_clears_when_nothing_unresolved(tmp_path):
    runner, j, _t, _eng = _make_runner(tmp_path / "clear")
    j.meta_set("sends_paused", "ack_unresolved_750ms")
    runner.periodic_recovery_sweep(NOW)
    assert j.meta_get("sends_paused") is None


def test_sends_pause_survives_while_a_quote_is_reserved(tmp_path):
    runner, j, _t, eng = _make_runner(tmp_path / "reserved")
    d = runner.handle_event("rfq_created", _rfq_msg("r-reserved"), received_ts=NOW)
    assert d is not None and d.action == S2_QUOTE
    q = j.quote_for_rfq("r-reserved")
    assert q is not None
    j.meta_set("sends_paused", "ack_unresolved_750ms")
    runner.periodic_recovery_sweep(NOW)
    assert j.meta_get("sends_paused") == "ack_unresolved_750ms"
    # The quote reaches a terminal state in both stores; the next sweep resumes.
    j.set_quote_state(q["quote_id"], Q_CANCELLED, NOW, note="test terminal")
    eng.ledger.release_quote(q["quote_id"])
    runner.periodic_recovery_sweep(NOW)
    assert j.meta_get("sends_paused") is None


def test_quotes_transmit_again_after_pause_clears(tmp_path):
    runner, j, t, _eng = _make_runner(tmp_path / "liveness")
    j.meta_set("sends_paused", "ack_unresolved_750ms")
    d1 = runner.handle_event("rfq_created", _rfq_msg("r-held"), received_ts=NOW)
    assert d1 is not None and d1.action == S2_QUOTE
    assert t.sent == []  # held at INTENT while paused: nothing transmitted
    # The held quote sits in Q_INTENT, a reserved state: recovery first has
    # to prove it absent on the venue (2 clean lookups spanning >= 120 s,
    # Step D) and release it; only then may the pause clear.
    runner.periodic_recovery_sweep(NOW)
    assert j.meta_get("sends_paused") == "ack_unresolved_750ms"
    runner.periodic_recovery_sweep(NOW + 130.0)
    runner.periodic_recovery_sweep(NOW + 260.0)
    assert j.meta_get("sends_paused") is None
    d2 = runner.handle_event("rfq_created", _rfq_msg("r-after"), received_ts=NOW)
    assert d2 is not None and d2.action == S2_QUOTE
    assert [s[0] for s in t.sent] == ["r-after"]
