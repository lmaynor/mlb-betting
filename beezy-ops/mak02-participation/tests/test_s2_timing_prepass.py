"""Tests for OPS-226 Q1 gate-ordering fix: TIMING live-game pre-pass in S2Runner.fast_screen."""

from __future__ import annotations

import json

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from funnel import FunnelStore
from journal import Journal
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from runner import KnownRFQSet, parse_rfq_msg
from s2_config import S2Config
from s2_decide import (
    S2LegInput,
    S2RFQInput,
    S2_ABSTAIN,
    S2_TIMING,
    decide_s2,
)
from s2_engine import S2Engine
from s2_runner import S2Runner

NOW = 1798560000.0  # 2026-12-29T16:00:00Z
TIP = NOW + 3600.0  # 2026-12-29T17:00:00Z

_MATCH_FIELDS = (
    "action",
    "reason",
    "shape",
    "target_cost_dollars",
    "target_cost_excludes_fees",
    "component_games",
    "minutes_out",
    "timing_known",
    "event_date",
    "fair_no",
    "quote_price",
    "resolved_quantity",
)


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
        ("LEG3", 0.60, "nba:2026-12-29-LAL-DEN"),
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


def _make_snap(
    *,
    chi_mia_state: str = "in",
    chi_mia_detail: str = "STATUS_IN_PROGRESS",
    chi_mia_tip: float = TIP,
    por_bos_tip: float = TIP,
    fetched_at: float = NOW,
) -> GameStateSnapshot:
    return GameStateSnapshot(
        games={
            "nba:2026-12-29:CHI@MIA": GameState(
                "nba:2026-12-29:CHI@MIA", "e1", chi_mia_tip, chi_mia_state, chi_mia_detail, "MIA", "CHI"
            ),
            "nba:2026-12-29:POR@BOS": GameState(
                "nba:2026-12-29:POR@BOS", "e2", por_bos_tip, "pre", "STATUS_SCHEDULED", "BOS", "POR"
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


def _in_progress_target_cost_msg(rfq_id: str = "tp-live-tc") -> dict:
    return {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC29PORBOS", "market_ticker": "LEG2", "side": "yes"},
        ],
        "target_cost_dollars": "10.00",
    }


def _stub_decide_s2(msg: dict, snap: GameStateSnapshot, cfg: S2Config):
    parsed = parse_rfq_msg(msg)
    assert parsed is not None
    legs = (
        S2LegInput(
            ticker="LEG1",
            side="yes",
            sport="nba",
            game_key="nba:2026-12-29:CHI@MIA",
            p_cons_yes=0.70,
            source_ts=NOW,
            game_start_ts=snap.games["nba:2026-12-29:CHI@MIA"].start_ts,
            game_status="in",
            n_books=3,
        ),
        S2LegInput(
            ticker="LEG2",
            side="yes",
            sport="nba",
            game_key="nba:2026-12-29:POR@BOS",
            p_cons_yes=0.50,
            source_ts=NOW,
            game_start_ts=snap.games["nba:2026-12-29:POR@BOS"].start_ts,
            game_status="pregame",
            n_books=3,
        ),
    )
    rfq_in = S2RFQInput(
        rfq_id=parsed["rfq_id"],
        market_ticker=parsed["market_ticker"],
        legs=legs,
        contracts=parsed["contracts"],
        target_cost_dollars=parsed["target_cost_dollars"],
        target_cost_excludes_fees=parsed["target_cost_excludes_fees"],
    )
    return decide_s2(rfq_in, NOW, cfg, book_counts={"LEG1": 3, "LEG2": 3})


# --- 1. Fires and matches decide_s2 ---

def test_timing_prepass_fires_and_matches_decide_s2(tmp_path, monkeypatch):
    snap = _make_snap()
    j, _t, eng, funnel, runner = _make_runner(
        tmp_path / "fire", tape_rows=_complete_tape_rows(), snap=snap
    )
    try:
        def _must_not_build(*args, **kwargs):
            raise AssertionError("_build_leg_inputs_partial must not be called")

        monkeypatch.setattr(runner, "_build_leg_inputs_partial", _must_not_build)
        msg = _in_progress_target_cost_msg()
        outcome = runner.fast_screen(msg, received_ts=NOW)
        assert outcome is not None
        assert outcome.decision.action == S2_ABSTAIN
        assert outcome.decision.reason == S2_TIMING
        assert outcome.via_decide_s2 is True
        assert outcome.leg_inputs == []
        assert outcome.book_counts == {}

        expected = _stub_decide_s2(msg, snap, runner.s2_cfg)
        for field in _MATCH_FIELDS:
            assert getattr(outcome.decision, field) == getattr(expected, field), (
                f"mismatch on {field}: prepass={getattr(outcome.decision, field)!r} "
                f"vs decide_s2={getattr(expected, field)!r}"
            )
    finally:
        _close_runner(j, eng, funnel)


# --- 2. Recorded identically ---

def test_timing_prepass_recorded_identically(tmp_path):
    snap = _make_snap()
    tape_rows = _complete_tape_rows()
    msg = _in_progress_target_cost_msg("tp-parity-rec")
    j_fs, _t_fs, eng_fs, f_fs, r_fs = _make_runner(
        tmp_path / "fast", tape_rows=tape_rows, snap=snap
    )
    j_he, _t_he, eng_he, f_he, r_he = _make_runner(
        tmp_path / "handle", tape_rows=tape_rows, snap=snap
    )
    try:
        outcome = r_fs.fast_screen(msg, received_ts=NOW)
        assert outcome is not None
        r_fs.record_fast_abstain(outcome, received_ts=NOW)
        r_he.handle_event("rfq_created", msg, received_ts=NOW)

        rfq_id = msg["id"]
        d_fs = j_fs.decision_for_rfq(rfq_id)
        d_he = j_he.decision_for_rfq(rfq_id)
        assert d_fs is not None and d_he is not None
        for field in ("action", "reason", "quote_price", "fair_no"):
            assert d_fs[field] == d_he[field], (
                f"mismatch on {field}: fast={d_fs[field]} vs handle={d_he[field]}"
            )
        assert d_fs["reason"] == S2_TIMING
        fr_fs = f_fs.get_rfq(rfq_id)
        assert fr_fs is not None
        elig = json.loads(fr_fs["eligibility_json"])
        assert elig[-1]["check"] == "s2_engine_decision"
    finally:
        _close_runner(j_fs, eng_fs, f_fs)
        _close_runner(j_he, eng_he, f_he)


# --- 3. All pregame ---

def test_timing_prepass_all_pregame_runs_build(tmp_path, monkeypatch):
    snap = _make_snap(chi_mia_state="pre", chi_mia_detail="STATUS_SCHEDULED")
    j, _t, eng, funnel, runner = _make_runner(
        tmp_path / "pregame", tape_rows=_complete_tape_rows(), snap=snap
    )
    try:
        msg = _in_progress_target_cost_msg("tp-pregame")
        parsed = parse_rfq_msg(msg)
        assert parsed is not None
        assert runner._timing_block_prepass(parsed, snap, NOW) is None

        build_calls = []
        orig_build = runner._build_leg_inputs_partial

        def _counting_build(*args, **kwargs):
            build_calls.append(1)
            return orig_build(*args, **kwargs)

        monkeypatch.setattr(runner, "_build_leg_inputs_partial", _counting_build)
        assert runner.fast_screen(msg, received_ts=NOW) is None
        assert len(build_calls) == 1
    finally:
        _close_runner(j, eng, funnel)


# --- 4. Bails — unresolved leg ---

def test_timing_prepass_bails_unresolved_leg(tmp_path):
    snap = _make_snap()
    j, _t, eng, funnel, runner = _make_runner(
        tmp_path / "unresolved", tape_rows=_complete_tape_rows(), snap=snap
    )
    try:
        msg = {
            "id": "tp-unresolved",
            "market_ticker": "KXMVECROSS-S2",
            "mve_selected_legs": [
                {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
                {"event_ticker": "KXNBAGAME-26DEC29PORBOS", "market_ticker": "NO_SUCH_TAPE", "side": "yes"},
            ],
            "target_cost_dollars": "10.00",
        }
        parsed = parse_rfq_msg(msg)
        assert parsed is not None
        assert runner._timing_block_prepass(parsed, snap, NOW) is None
    finally:
        _close_runner(j, eng, funnel)


# --- 5. Bails — missing game state ---

def test_timing_prepass_bails_missing_game_state(tmp_path):
    snap = _make_snap()  # LAL@DEN is absent from snapshot
    j, _t, eng, funnel, runner = _make_runner(
        tmp_path / "missing-gs", tape_rows=_complete_tape_rows(), snap=snap
    )
    try:
        msg = {
            "id": "tp-missing-gs",
            "market_ticker": "KXMVECROSS-S2",
            "mve_selected_legs": [
                {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
                {"event_ticker": "KXNBAGAME-26DEC29LALDEN", "market_ticker": "LEG3", "side": "yes"},
            ],
            "target_cost_dollars": "10.00",
        }
        parsed = parse_rfq_msg(msg)
        assert parsed is not None
        assert runner._timing_block_prepass(parsed, snap, NOW) is None
    finally:
        _close_runner(j, eng, funnel)


# --- 6. Bails — shape error ---

def test_timing_prepass_bails_shape_error_quantity_one(tmp_path):
    snap = _make_snap()
    j, _t, eng, funnel, runner = _make_runner(
        tmp_path / "shape-err", tape_rows=_complete_tape_rows(), snap=snap
    )
    try:
        msg = {
            "id": "tp-qty-one",
            "market_ticker": "KXMVECROSS-S2",
            "mve_selected_legs": [
                {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
                {"event_ticker": "KXNBAGAME-26DEC29PORBOS", "market_ticker": "LEG2", "side": "yes"},
            ],
            "contracts_fp": "1.00",
        }
        parsed = parse_rfq_msg(msg)
        assert parsed is not None
        assert runner._timing_block_prepass(parsed, snap, NOW) is None
    finally:
        _close_runner(j, eng, funnel)


# --- 7. Bails — same game ---

def test_timing_prepass_bails_same_game(tmp_path):
    snap = _make_snap()
    j, _t, eng, funnel, runner = _make_runner(
        tmp_path / "same-game", tape_rows=_complete_tape_rows(), snap=snap
    )
    try:
        msg = {
            "id": "tp-same-game",
            "market_ticker": "KXMVECROSS-S2",
            "mve_selected_legs": [
                {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
                {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "no"},
            ],
            "target_cost_dollars": "10.00",
        }
        parsed = parse_rfq_msg(msg)
        assert parsed is not None
        assert runner._timing_block_prepass(parsed, snap, NOW) is None
    finally:
        _close_runner(j, eng, funnel)


# --- 8. Bails — bad side ---

def test_timing_prepass_bails_bad_side(tmp_path):
    snap = _make_snap()
    j, _t, eng, funnel, runner = _make_runner(
        tmp_path / "bad-side", tape_rows=_complete_tape_rows(), snap=snap
    )
    try:
        msg = {
            "id": "tp-bad-side",
            "market_ticker": "KXMVECROSS-S2",
            "mve_selected_legs": [
                {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
                {"event_ticker": "KXNBAGAME-26DEC29PORBOS", "market_ticker": "LEG2", "side": "maybe"},
            ],
            "target_cost_dollars": "10.00",
        }
        parsed = parse_rfq_msg(msg)
        assert parsed is not None
        assert runner._timing_block_prepass(parsed, snap, NOW) is None
    finally:
        _close_runner(j, eng, funnel)


# --- 9. Resolved-quantity shape ---

def test_timing_prepass_resolved_quantity_shape(tmp_path, monkeypatch):
    snap = _make_snap()
    j, _t, eng, funnel, runner = _make_runner(
        tmp_path / "resolved", tape_rows=_complete_tape_rows(), snap=snap
    )
    try:
        def _must_not_build(*args, **kwargs):
            raise AssertionError("_build_leg_inputs_partial must not be called")

        monkeypatch.setattr(runner, "_build_leg_inputs_partial", _must_not_build)
        msg = {
            "id": "tp-resolved-5",
            "market_ticker": "KXMVECROSS-S2",
            "mve_selected_legs": [
                {"event_ticker": "KXNBAGAME-26DEC29CHIMIA", "market_ticker": "LEG1", "side": "yes"},
                {"event_ticker": "KXNBAGAME-26DEC29PORBOS", "market_ticker": "LEG2", "side": "yes"},
            ],
            "contracts_fp": "5.00",
        }
        outcome = runner.fast_screen(msg, received_ts=NOW)
        assert outcome is not None
        assert outcome.decision.action == S2_ABSTAIN
        assert outcome.decision.reason == S2_TIMING
        assert outcome.decision.shape == "resolved"

        expected = _stub_decide_s2(msg, snap, runner.s2_cfg)
        for field in _MATCH_FIELDS:
            assert getattr(outcome.decision, field) == getattr(expected, field), (
                f"mismatch on {field}: prepass={getattr(outcome.decision, field)!r} "
                f"vs decide_s2={getattr(expected, field)!r}"
            )
    finally:
        _close_runner(j, eng, funnel)
