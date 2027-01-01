"""Tests for duck-typed tape health gate in S2Runner."""

from __future__ import annotations

import json

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
from engine import ENABLE_ENV_FLAG
from journal import Journal
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s2_config import S2Config
from s2_decide import S2_ABSTAIN, S2_FV_MISSING, S2_TAPE_SILENT
from s2_engine import S2Engine
from s2_runner import S2Runner

NOW = 1798560000.0
TIP = NOW + 3600.0
GAME_KEY = "nba:2026-12-29:GSW@NYK"
MSG = {
    "id": "rfq-gate-1",
    "market_ticker": "KXMVECROSS-S2",
    "mve_selected_legs": [
        {"event_ticker": "KXNBAGAME-26DEC29GSWNYK", "market_ticker": "KXNBAGAME-26DEC29GSWNYK-GSW", "side": "yes"},
        {"event_ticker": "KXNBAGAME-26DEC29BOSCHI", "market_ticker": "KXNBAGAME-26DEC29BOSCHI-BOS", "side": "yes"},
    ],
    "target_cost_dollars": "10.00",
}


class _BaseStubTape:
    def __init__(self):
        self._catalog_floors: dict[str, float] = {}

    def leg_constituents(self, ticker: str) -> dict | None:
        return None

    def prop_identity(self, ticker: str) -> dict | None:
        return None

    def raw_books_for_ticker(self, ticker: str) -> dict | None:
        return None

    def raw_books_for_key(self, key: tuple) -> dict | None:
        return None

    def player_for(self, ticker: str) -> str | None:
        return None

    def player_names_for_key(self, key: tuple) -> set[str]:
        return set()

    def construction_plan(self, ticker: str) -> dict | None:
        return None

    def head_ts(self) -> float:
        return NOW

    def poll(self) -> int:
        return 0


class _GatedStubTape(_BaseStubTape):
    def __init__(self, reason: str | None):
        super().__init__()
        self._reason = reason

    def gate_reason(self, now: float) -> str | None:
        return self._reason

    def health(self, now: float) -> dict:
        return {
            "running": True,
            "tape_head_ts": NOW - 5.0,
            "reader_cursor_ts": NOW - 5.0,
            "reader_lag_s": 0.0,
            "reader_lag_p50_s": 0.0,
            "reader_lag_p95_s": 0.0,
            "last_byte_wall_ts": NOW - 90.0,
            "tape_silent_s": 90.0,
            "rows_ingested": None,
            "caught_up": True,
        }


def _make_runner(tmp_path, tape):
    j = Journal(str(tmp_path / "j.sqlite3"))
    cfg = S2Config(state_dir=str(tmp_path))
    eng = S2Engine(j, cfg=cfg, transport=None, armed=False, env={ENABLE_ENV_FLAG: "1"},
                   state_dir=str(tmp_path))
    snap = GameStateSnapshot(
        games={
            GAME_KEY: GameState(GAME_KEY, "e1", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"),
        },
        fetched_at=NOW,
    )
    runner = S2Runner(
        engine=eng,
        journal=j,
        tape=tape,
        espn_state=lambda: snap,
        client=None,
        transport=None,
        rfq_cache={},
        s2_cfg=cfg,
        clock=lambda: NOW,
        parlay_client=None,
    )
    return j, eng, runner


def test_gated_tape_abstains_in_fast_screen_and_on_rfq_created(tmp_path):
    j, eng, runner = _make_runner(tmp_path, _GatedStubTape(S2_TAPE_SILENT))
    try:
        outcome = runner.fast_screen(MSG, received_ts=NOW)
        assert outcome is not None
        assert outcome.decision.action == S2_ABSTAIN
        assert outcome.decision.reason == S2_TAPE_SILENT
        assert outcome.leg_inputs == []
        assert outcome.book_counts == {}
        assert outcome.via_decide_s2 is False

        d = runner.on_rfq_created(MSG, received_ts=NOW)
        assert d is not None
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_TAPE_SILENT

        row = j.decision_for_rfq("rfq-gate-1")
        assert row is not None
        assert row["action"] == S2_ABSTAIN
        assert row["reason"] == S2_TAPE_SILENT

        ev_row = j._c.execute(
            "SELECT payload_json FROM events WHERE kind='s2_tape_clocks' AND ref=?",
            ("rfq-gate-1",),
        ).fetchone()
        assert ev_row is not None
        payload = json.loads(ev_row[0])
        assert payload["tape_silent_s"] == 90.0
        assert payload["tape_head_age_s"] == 5.0
        assert payload["legs"] == []

        status = runner.status_payload(now=NOW)
        assert status["tape_reader"]["tape_silent_s"] == 90.0
    finally:
        eng.ledger.close()
        j.close()


def test_stub_tape_without_gate_reason_is_unchanged(tmp_path):
    j, eng, runner = _make_runner(tmp_path, _BaseStubTape())
    try:
        outcome = runner.fast_screen(MSG, received_ts=NOW)
        assert outcome is not None
        assert outcome.decision.action == S2_ABSTAIN
        assert outcome.decision.reason == S2_FV_MISSING

        d = runner.on_rfq_created(MSG, received_ts=NOW)
        assert d is not None
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_FV_MISSING

        status = runner.status_payload(now=NOW)
        assert status["tape_reader"] is None
    finally:
        eng.ledger.close()
        j.close()
