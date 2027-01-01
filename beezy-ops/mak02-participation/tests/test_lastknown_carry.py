"""Tests for Q3 two-regime G.5.a last-known tape carry rule."""

from __future__ import annotations

import pytest

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
from engine import ENABLE_ENV_FLAG
from journal import Journal
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s2_config import S2Config
from s2_decide import (
    FV_PRICE_SOURCES,
    S2_ABSTAIN,
    S2_FV_MISSING,
    S2_NO_LIVE_TWO_SIDED,
)
from s2_engine import S2Engine
from s2_runner import S2Runner

NOW = 1798560000.0
TIP = NOW + 3600.0
EV = "nba:2026-12-29-GSW-NYK"
GAME_KEY = "nba:2026-12-29:GSW@NYK"
GAME_TK = "KXNBAGAME-26DEC29GSWNYK-GSW"
LEG_TK_2 = "KXNBAGAME-26DEC29BOSCHI-BOS"


class _StubTape:
    def __init__(self, cons_by_tk: dict[str, dict | None]):
        self._cons = cons_by_tk
        self._catalog_floors: dict[str, float] = {}

    def leg_constituents(self, ticker: str) -> dict | None:
        return self._cons.get(ticker)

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


def _two_book_cons(age_s: float) -> dict:
    stamp = NOW - age_s
    return {
        "bb_event": EV,
        "books": [
            {"book": "dk", "fair": 0.60, "ts_a": stamp, "ts_b": stamp, "qts_a": stamp, "qts_b": stamp},
            {"book": "fd", "fair": 0.62, "ts_a": stamp, "ts_b": stamp, "qts_a": stamp, "qts_b": stamp},
        ],
    }


def _make_runner(tmp_path, cons_by_tk: dict[str, dict | None]):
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
        tape=_StubTape(cons_by_tk),
        espn_state=lambda: snap,
        client=None,
        transport=None,
        rfq_cache={},
        s2_cfg=cfg,
        clock=lambda: NOW,
        parlay_client=None,
    )
    return j, eng, runner, snap


def test_60s_old_two_book_pair_builds_tape_carry_90s(tmp_path):
    assert "tape_carry_90s" in FV_PRICE_SOURCES
    j, eng, runner, snap = _make_runner(tmp_path, {GAME_TK: _two_book_cons(60.0)})
    try:
        built, bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBAGAME-26DEC29GSWNYK", "market_ticker": GAME_TK, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        assert failures == {}
        assert len(built) == 1
        leg = built[0]
        assert leg.price_source == "tape_carry_90s"
        assert leg.anchor_source == "last_known_tape"
        assert leg.approx_kind == "last_known_anchor"
        assert leg.source_ts == pytest.approx(NOW - 60.0)
        assert leg.anchor_age_sec == pytest.approx(60.0)
        assert bc[GAME_TK] == 2
    finally:
        eng.ledger.close()
        j.close()


def test_300s_old_two_book_pair_rejects_no_live_two_sided(tmp_path):
    j, eng, runner, snap = _make_runner(tmp_path, {GAME_TK: _two_book_cons(300.0)})
    try:
        built, bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBAGAME-26DEC29GSWNYK", "market_ticker": GAME_TK, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is False
        assert failures == {GAME_TK: "no_live_two_sided"}
        assert runner._leg_fail_reason(failures, bc, built) == S2_NO_LIVE_TWO_SIDED

        d = runner.on_rfq_created(
            {
                "id": "rfq-stale-pair",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBAGAME-26DEC29GSWNYK", "market_ticker": GAME_TK, "side": "yes"},
                    {"event_ticker": "KXNBAGAME-26DEC29BOSCHI", "market_ticker": LEG_TK_2, "side": "yes"},
                ],
                "target_cost_dollars": "10.00",
            },
            received_ts=NOW,
        )
        assert d is not None
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_NO_LIVE_TWO_SIDED
    finally:
        eng.ledger.close()
        j.close()


def test_no_pair_at_all_falls_through_to_fv_missing(tmp_path):
    j, eng, runner, snap = _make_runner(tmp_path, {})
    try:
        built, bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBAGAME-26DEC29GSWNYK", "market_ticker": GAME_TK, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is False
        assert failures == {GAME_TK: "fv_missing"}
        assert runner._leg_fail_reason(failures, bc, built) == S2_FV_MISSING
    finally:
        eng.ledger.close()
        j.close()
