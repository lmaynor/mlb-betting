"""OPS-226 S2 timestamp-integrity fix tests (Astra D4/D5).

Verifies that:
  (a) Old last-known anchors fail staleness / send-boundary / snapshot-data-age checks.
  (b) Exact fresh anchors pass and journal true snapshot age.
  (c) Model-implied legs carry source_ts=None under FRESHNESS_RULE_MODEL_IMPLIED;
      mixed baskets send and journal rule counts; all-model baskets abort with
      snapshot_data_age_unknown; market-basis legs with source_ts=None fail closed.
  (d) ParlayAPI provider last_update governs freshness; provider_fetch_ts is
      preserved separately and never substituted for observation time.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json

import pytest

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
import parlay_anchor
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_UNSENT
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s2_config import S2Config
from s2_decide import (
    FRESHNESS_RULE_MODEL_IMPLIED,
    S2LegInput,
    S2RFQInput,
    S2_ABSTAIN,
    S2_QUOTE,
    S2_STALE_INPUT,
    decide_s2,
    leg_freshness_rule,
)
from s2_engine import SEND_FRESHNESS_ABORTED, S2Engine
from s2_runner import S2Runner

NOW = 1798560000.0  # 2026-12-29T16:00:00Z
TIP = NOW + 3600.0  # 2026-12-29T17:00:00Z

HAND_PARAMS = {
    "reb": {
        "lg": {"lg_pace": 99.5, "miss_lg": 0.465},
        "links": {
            "2025-26": {"alpha": 0.024, "platt": [-0.05, 0.33]},
            "2026-27": {"alpha": 0.020, "platt": [-0.04, 0.29]},
        },
    },
    "ast": {
        "r_pop": 3.8,
        "s_hat": 0.90,
        "alpha_base": 0.08,
        "beta_cal": {"a": 0.05, "b": 0.41},
        "hinge": {"a": 0.00, "b": 0.30, "c": 0.33},
        "chosen_calibration": "new_hinge",
    },
    "tpm": {
        "r_pop": 1.9,
        "s_hat": 0.97,
        "alpha_base": 0.13,
        "beta_cal": {"a": 0.04, "b": 0.61},
        "hinge": {"a": 0.03, "b": 0.60, "c": 0.02},
        "chosen_calibration": "new_hinge",
    },
}

SYNTH_AST_ROW = {
    "rate36_mu": 6.2,
    "rate36_var": 0.35,
    "mu_comp": 32.0,
    "sd_comp": 3.2,
    "mu_blow": 27.0,
    "sd_blow": 3.8,
    "mu_ot": 36.0,
    "sd_ot": 3.5,
    "w_competitive": 0.70,
    "w_blowout": 0.24,
    "w_ot": 0.06,
}

SYNTH_TPM_ROW = {
    "rate36_mu": 3.2,
    "rate36_var": 0.25,
    "mu_comp": 31.0,
    "sd_comp": 3.0,
    "mu_blow": 26.0,
    "sd_blow": 3.5,
    "mu_ot": 35.0,
    "sd_ot": 3.0,
    "w_competitive": 0.72,
    "w_blowout": 0.22,
    "w_ot": 0.06,
}


class _RecordingTransport:
    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"vq-{rfq_id}", 5.0

    def get_quote(self, venue_quote_id: str):
        return {"id": venue_quote_id, "no_contracts_fp": "10.00"}

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono: float | None = None):
        self.confirmed.append((venue_quote_id, rfq_id))

    def get_market(self, ticker: str):
        return {"ticker": ticker, "status": "active"}


def _cfg() -> S2Config:
    return S2Config(require_probe_confirmation=False)


def _iso_utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _write_serving(serving_dir, date_str: str, rows: list[dict], *, states_asof: str = "2026-12-29T15:30:00Z"):
    payload = {
        "date": date_str,
        "states_asof": states_asof,
        "injuries_status": "fresh",
        "rows": rows,
    }
    (serving_dir / f"serving_{date_str}.json").write_text(json.dumps(payload), encoding="utf-8")


def _make_runner(
    tmp_path,
    *,
    tape_rows: list[dict] | None = None,
    snap_games: dict[str, GameState] | None = None,
    serving_dir=None,
    parlay_client=None,
):
    tape_path = tmp_path / "tape.jsonl"
    content = "" if not tape_rows else ("\n".join(json.dumps(r) for r in tape_rows) + "\n")
    tape_path.write_text(content, encoding="utf-8")
    tape = TapeConsensus(str(tape_path), catalog_path="")
    j = Journal(str(tmp_path / "journal.sqlite3"))
    t = _RecordingTransport()
    cfg = _cfg()
    eng = S2Engine(
        j,
        cfg=cfg,
        transport=t,
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
        mono_clock=lambda: 100.0,
        state_dir=str(tmp_path),
    )
    snap = GameStateSnapshot(games=snap_games or {}, fetched_at=NOW)
    s_dir = str(serving_dir) if serving_dir is not None else str(tmp_path / "empty_serving")
    runner = S2Runner(
        engine=eng,
        journal=j,
        tape=tape,
        espn_state=lambda: snap,
        client=t,
        transport=t,
        s2_cfg=cfg,
        clock=lambda: NOW,
        mono_clock=lambda: 100.0,
        prop_serving_dir=s_dir,
        parlay_client=parlay_client,
    )
    runner.prop_params = HAND_PARAMS
    return j, t, eng, runner, snap


# --- (a) Old last-known anchor aborts end to end ---

def test_a1_old_last_known_anchor_abstains_staleness(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecordingTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        anchor_ts = NOW - 900.0
        rfq = S2RFQInput(
            "rfq-a1",
            "KXMVECROSS-S2",
            (
                S2LegInput(
                    "L1", "yes", "nba", "nba:2026-12-29:LAC@IND", 0.70,
                    source_ts=NOW - 10.0, game_start_ts=TIP, game_status="pregame",
                    n_books=3, price_source="direct_2book", anchor_source="tape",
                    assembled_ts=NOW,
                ),
                S2LegInput(
                    "L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.50,
                    source_ts=anchor_ts, game_start_ts=TIP, game_status="pregame",
                    n_books=2, price_source="lastknown_tape", anchor_source="last_known_tape",
                    approx_kind="last_known_anchor", anchor_ts=anchor_ts, anchor_age_sec=900.0,
                    assembled_ts=NOW,
                ),
            ),
            target_cost_dollars=10.0,
        )
        d = eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW)
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_STALE_INPUT
        assert t.sent == []
    finally:
        eng.ledger.close()
        j.close()


def test_a2_last_known_anchor_crosses_600s_at_send_boundary(tmp_path):
    times = iter([NOW, NOW + 2.0])
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecordingTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: next(times, NOW + 2.0),
    )
    try:
        anchor_ts = NOW - 599.0
        rfq = S2RFQInput(
            "rfq-a2",
            "KXMVECROSS-S2",
            (
                S2LegInput(
                    "L1", "yes", "nba", "nba:2026-12-29:LAC@IND", 0.70,
                    source_ts=NOW - 10.0, game_start_ts=TIP, game_status="pregame",
                    n_books=3, price_source="direct_2book", anchor_source="tape",
                    assembled_ts=NOW,
                ),
                S2LegInput(
                    "L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.50,
                    source_ts=anchor_ts, game_start_ts=TIP, game_status="pregame",
                    n_books=2, price_source="lastknown_tape", anchor_source="last_known_tape",
                    approx_kind="last_known_anchor", anchor_ts=anchor_ts, anchor_age_sec=599.0,
                    assembled_ts=NOW,
                ),
            ),
            target_cost_dollars=10.0,
        )
        d = eng.process_rfq(rfq, snapshot_ts=NOW)
        assert d.action == S2_ABSTAIN
        assert d.reason == SEND_FRESHNESS_ABORTED
        assert t.sent == []
        assert j.get_quote("q:rfq-a2")["state"] == Q_UNSENT
        evs = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_send_freshness_aborted'"
        ).fetchall()
        assert len(evs) == 1
        payload = json.loads(evs[0]["payload_json"])
        assert payload["oldest_constituent_age_s"] == pytest.approx(601.0, abs=0.01)
    finally:
        eng.ledger.close()
        j.close()


def test_a3_two_observed_legs_abort_on_snapshot_data_age(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecordingTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        rfq = S2RFQInput(
            "rfq-a3",
            "KXMVECROSS-S2",
            (
                S2LegInput(
                    "L1", "yes", "nba", "nba:2026-12-29:LAC@IND", 0.70,
                    source_ts=NOW - 550.0, game_start_ts=TIP, game_status="pregame",
                    n_books=3, price_source="direct_2book", anchor_source="tape",
                    assembled_ts=NOW,
                ),
                S2LegInput(
                    "L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.50,
                    source_ts=NOW - 580.0, game_start_ts=TIP, game_status="pregame",
                    n_books=2, price_source="lastknown_tape", anchor_source="last_known_tape",
                    approx_kind="last_known_anchor", anchor_ts=NOW - 580.0, anchor_age_sec=580.0,
                    assembled_ts=NOW,
                ),
            ),
            target_cost_dollars=10.0,
        )
        d = eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW)
        assert d.action == S2_ABSTAIN
        assert d.reason == SEND_FRESHNESS_ABORTED
        assert t.sent == []
        evs = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_send_freshness_aborted'"
        ).fetchall()
        assert len(evs) == 1
        payload = json.loads(evs[0]["payload_json"])
        assert payload["detail"].startswith("snapshot_data_age_")
        assert payload["snapshot_data_age_s"] == pytest.approx(550.0, abs=0.01)
    finally:
        eng.ledger.close()
        j.close()


# --- (b) Exact fresh anchors pass ---

def test_b_fresh_anchors_send_with_true_snapshot_age(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecordingTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        rfq = S2RFQInput(
            "rfq-b",
            "KXMVECROSS-S2",
            (
                S2LegInput(
                    "L1", "yes", "nba", "nba:2026-12-29:LAC@IND", 0.70,
                    source_ts=NOW - 45.0, game_start_ts=TIP, game_status="pregame",
                    n_books=3, price_source="direct_2book", anchor_source="tape",
                    assembled_ts=NOW,
                ),
                S2LegInput(
                    "L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.50,
                    source_ts=NOW - 90.0, game_start_ts=TIP, game_status="pregame",
                    n_books=3, price_source="direct_2book", anchor_source="tape",
                    assembled_ts=NOW,
                ),
            ),
            target_cost_dollars=10.0,
        )
        d = eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW)
        assert d.action == S2_QUOTE
        assert len(t.sent) == 1
        evs = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_send_freshness_ok'"
        ).fetchall()
        assert len(evs) == 1
        payload = json.loads(evs[0]["payload_json"])
        assert payload["snapshot_data_age_s"] == pytest.approx(45.0, abs=0.01)
        assert payload["oldest_constituent_age_s"] == pytest.approx(90.0, abs=0.01)
        assert payload["freshness_observed_legs"] == 2
        assert payload["freshness_model_implied_legs"] == 0
        assert payload["freshness_model_implied_rule"] is None
    finally:
        eng.ledger.close()
        j.close()


# --- (c) Model-implied treatment ---

def test_c1_mixed_fresh_and_model_implied_sends_and_journals_rule(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecordingTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        rfq = S2RFQInput(
            "rfq-c1",
            "KXMVECROSS-S2",
            (
                S2LegInput(
                    "L1", "yes", "nba", "nba:2026-12-29:LAC@IND", 0.70,
                    source_ts=NOW - 30.0, game_start_ts=TIP, game_status="pregame",
                    n_books=3, price_source="direct_2book", anchor_source="tape",
                    assembled_ts=NOW,
                ),
                S2LegInput(
                    "L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.50,
                    source_ts=None, game_start_ts=TIP, game_status="pregame",
                    n_books=0, price_source="model_fv_prop", anchor_source="model",
                    approx_kind="model_implied_anchor", assembled_ts=NOW,
                    freshness_rule=FRESHNESS_RULE_MODEL_IMPLIED,
                ),
            ),
            target_cost_dollars=10.0,
        )
        d = eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW)
        assert d.action == S2_QUOTE
        assert len(t.sent) == 1

        dec_row = j.decision_for_rfq("rfq-c1")
        assert dec_row is not None
        model_leg = [l for l in dec_row["legs"] if l["ticker"] == "L2"][0]
        assert model_leg["source_ts"] is None

        evs = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_send_freshness_ok'"
        ).fetchall()
        assert len(evs) == 1
        payload = json.loads(evs[0]["payload_json"])
        assert payload["freshness_observed_legs"] == 1
        assert payload["freshness_model_implied_legs"] == 1
        assert payload["freshness_model_implied_rule"] == FRESHNESS_RULE_MODEL_IMPLIED
        assert payload["snapshot_data_age_s"] == pytest.approx(30.0, abs=0.01)
    finally:
        eng.ledger.close()
        j.close()


def test_c2_all_model_implied_aborts_snapshot_data_age_unknown(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecordingTransport()
    eng = S2Engine(
        j, cfg=_cfg(), transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
    )
    try:
        rfq = S2RFQInput(
            "rfq-c2",
            "KXMVECROSS-S2",
            (
                S2LegInput(
                    "L1", "yes", "nba", "nba:2026-12-29:LAC@IND", 0.70,
                    source_ts=None, game_start_ts=TIP, game_status="pregame",
                    n_books=0, price_source="model_fv_prop", anchor_source="model",
                    approx_kind="model_implied_anchor", assembled_ts=NOW,
                    freshness_rule=FRESHNESS_RULE_MODEL_IMPLIED,
                ),
                S2LegInput(
                    "L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.50,
                    source_ts=None, game_start_ts=TIP, game_status="pregame",
                    n_books=0, price_source="model_fv_prop", anchor_source="model",
                    approx_kind="model_implied_anchor", assembled_ts=NOW,
                    freshness_rule=FRESHNESS_RULE_MODEL_IMPLIED,
                ),
            ),
            target_cost_dollars=10.0,
        )
        d = eng.process_rfq(rfq, snapshot_ts=NOW, now=NOW)
        assert d.action == S2_ABSTAIN
        assert d.reason == SEND_FRESHNESS_ABORTED
        assert t.sent == []
        assert j.get_quote("q:rfq-c2")["state"] == Q_UNSENT
        evs = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_send_freshness_aborted'"
        ).fetchall()
        assert len(evs) == 1
        payload = json.loads(evs[0]["payload_json"])
        assert payload["detail"] == "snapshot_data_age_unknown"
        assert payload["freshness_observed_legs"] == 0
        assert payload["freshness_model_implied_legs"] == 2
        assert payload["freshness_model_implied_rule"] == FRESHNESS_RULE_MODEL_IMPLIED
    finally:
        eng.ledger.close()
        j.close()


def test_c3_market_basis_leg_with_none_source_ts_fails_closed():
    rfq = S2RFQInput(
        "rfq-c3",
        "KXMVECROSS-S2",
        (
            S2LegInput(
                "L1", "yes", "nba", "nba:2026-12-29:LAC@IND", 0.70,
                source_ts=None, game_start_ts=TIP, game_status="pregame",
                n_books=3, price_source="direct_2book",
            ),
            S2LegInput(
                "L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.50,
                source_ts=NOW - 10.0, game_start_ts=TIP, game_status="pregame",
                n_books=3, price_source="direct_2book",
            ),
        ),
        target_cost_dollars=10.0,
    )
    d = decide_s2(rfq, NOW)
    assert d.action == S2_ABSTAIN
    assert d.reason == S2_STALE_INPUT


def test_c4_runner_built_model_fv_leg_fields(tmp_path):
    serving_dir = tmp_path / "serving"
    serving_dir.mkdir()
    _write_serving(
        serving_dir,
        "2026-12-29",
        [
            {
                "game": "GSW@NYK",
                "team": "GSW",
                "surname": "Stephen Curry",
                "person_id": 201939,
                "starter": True,
                "exp_minutes": 34.0,
                "minutes_class": "20plus",
                "injury_tags": [],
                "reb": None,
                "ast": SYNTH_AST_ROW,
                "tpm": None,
            },
            {
                "game": "LAC@IND",
                "team": "LAC",
                "surname": "Aaron Gordon",
                "person_id": 203932,
                "starter": True,
                "exp_minutes": 32.0,
                "minutes_class": "20plus",
                "injury_tags": [],
                "reb": None,
                "ast": None,
                "tpm": SYNTH_TPM_ROW,
            },
        ],
    )
    snap_games = {
        "nba:2026-12-29:GSW@NYK": GameState(
            "nba:2026-12-29:GSW@NYK", "e1", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
        ),
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e2", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
    }
    j, t, eng, runner, snap = _make_runner(
        tmp_path, tape_rows=[], snap_games=snap_games, serving_dir=serving_dir
    )
    try:
        built, _bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [
                {"event_ticker": "KXNBAAST-26DEC29GSWNYK", "market_ticker": "KXNBAAST-26DEC29GSWNYK-GSWSCURRY30-6", "side": "yes"},
                {"event_ticker": "KXNBA3PT-26DEC29LACIND", "market_ticker": "KXNBA3PT-26DEC29LACIND-LACAGORDON32-3", "side": "yes"},
            ],
            snap,
            now=NOW,
        )
        assert complete is True
        assert failures == {}
        assert len(built) == 2
        for leg in built:
            assert leg.price_source == "model_fv_prop"
            assert leg.source_ts is None
            assert leg.anchor_ts is None
            assert leg.assembled_ts == pytest.approx(NOW)
            assert leg_freshness_rule(leg) == FRESHNESS_RULE_MODEL_IMPLIED

        # Running the all-model basket through on_rfq_created aborts unsent.
        d = runner.on_rfq_created(
            {
                "id": "rfq-c4-all-model",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBAAST-26DEC29GSWNYK", "market_ticker": "KXNBAAST-26DEC29GSWNYK-GSWSCURRY30-6", "side": "yes"},
                    {"event_ticker": "KXNBA3PT-26DEC29LACIND", "market_ticker": "KXNBA3PT-26DEC29LACIND-LACAGORDON32-3", "side": "yes"},
                ],
                "target_cost_dollars": "1.00",
            },
            received_ts=NOW,
        )
        assert d is not None
        assert d.action == S2_ABSTAIN
        assert d.reason == SEND_FRESHNESS_ABORTED
        assert t.sent == []
    finally:
        eng.ledger.close()
        j.close()


# --- (d) ParlayAPI provider time governs ---

def _prop_payload_at(last_update_iso: str | None) -> dict:
    def _bm(key: str, over_p: float, under_p: float) -> dict:
        bm = {
            "key": key,
            "markets": [
                {
                    "key": "player_assists",
                    "outcomes": [
                        {"name": "Over Stephen Curry", "description": "Stephen Curry", "price": over_p, "point": 5.5},
                        {"name": "Under Stephen Curry", "description": "Stephen Curry", "price": under_p, "point": 5.5},
                    ],
                }
            ],
        }
        if last_update_iso is not None:
            bm["last_update"] = last_update_iso
        return bm

    return {
        "id": "ev-lac-ind",
        "bookmakers": [
            _bm("draftkings", 1.80, 2.00),
            _bm("fanduel", 1.90, 1.90),
        ],
    }


def _game_payload_at(last_update_iso: str | None) -> list[dict]:
    return [
        {
            "id": "ev-lac-ind",
            "commence_time": "2026-12-30T00:00:00Z",
            "away_team": "LA Clippers",
            "home_team": "Indiana Pacers",
            "bookmakers": [
                {
                    "key": "draftkings",
                    **({"last_update": last_update_iso} if last_update_iso is not None else {}),
                    "markets": [
                        {
                            "key": "totals",
                            "outcomes": [
                                {"name": "Over", "price": 1.90, "point": 225.5},
                                {"name": "Under", "price": 1.90, "point": 225.5},
                            ],
                        }
                    ],
                }
            ],
        }
    ]


def _setup_curry_serving(tmp_path):
    serving_dir = tmp_path / "serving"
    serving_dir.mkdir()
    _write_serving(
        serving_dir,
        "2026-12-29",
        [
            {
                "game": "LAC@IND",
                "team": "LAC",
                "surname": "Stephen Curry",
                "person_id": 201939,
                "starter": True,
                "exp_minutes": 34.0,
                "minutes_class": "20plus",
                "injury_tags": [],
                "reb": None,
                "ast": SYNTH_AST_ROW,
                "tpm": None,
            },
        ],
    )
    snap_games = {
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e1", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
    }
    return serving_dir, snap_games


def test_d1_parlayapi_stale_provider_time_abstains(tmp_path):
    serving_dir, snap_games = _setup_curry_serving(tmp_path)
    provider_ts = NOW - 700.0
    provider_iso = _iso_utc(provider_ts)

    def fake_transport(url, headers):
        if "/events/" in url:
            return 200, {"x-requests-last": "4"}, _prop_payload_at(provider_iso)
        return 200, {"x-requests-last": "3"}, _game_payload_at(provider_iso)

    pclient = parlay_anchor.ParlayAnchorClient(
        api_key="k",
        clock=lambda: NOW,  # fetched at decision clock NOW
        transport=fake_transport,
    )
    j, _t, eng, runner, snap = _make_runner(
        tmp_path, tape_rows=[], snap_games=snap_games, serving_dir=serving_dir, parlay_client=pclient
    )
    try:
        tk = "KXNBAAST-26DEC29LACIND-LACSCURRY30-6"
        built, bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBAAST-26DEC29LACIND", "market_ticker": tk, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        assert failures == {}
        leg = built[0]
        assert leg.price_source == "anchored_dist_prop"
        assert leg.anchor_source == "parlayapi"
        assert leg.source_ts == pytest.approx(provider_ts)
        assert leg.anchor_ts == pytest.approx(provider_ts)
        assert leg.anchor_age_sec == pytest.approx(700.0)
        assert leg.provider_fetch_ts == pytest.approx(NOW)
        assert leg.assembled_ts == pytest.approx(NOW)

        fresh_leg = S2LegInput(
            "L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.50,
            source_ts=NOW - 10.0, game_start_ts=TIP, game_status="pregame",
            n_books=3, price_source="direct_2book", anchor_source="tape",
            assembled_ts=NOW,
        )
        d = decide_s2(
            S2RFQInput("rfq-d1", "KXMVECROSS-S2", (leg, fresh_leg), target_cost_dollars=10.0),
            NOW,
            book_counts={**bc, "L2": 3},
        )
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_STALE_INPUT
    finally:
        eng.ledger.close()
        j.close()


def test_d2_parlayapi_fresh_provider_time_with_old_fetch_passes(tmp_path):
    serving_dir, snap_games = _setup_curry_serving(tmp_path)
    provider_ts = NOW - 60.0
    fetch_ts = NOW - 550.0
    provider_iso = _iso_utc(provider_ts)

    cur_clock = [fetch_ts]

    def fake_transport(url, headers):
        if "/events/" in url:
            return 200, {"x-requests-last": "4"}, _prop_payload_at(provider_iso)
        return 200, {"x-requests-last": "3"}, _game_payload_at(provider_iso)

    pclient = parlay_anchor.ParlayAnchorClient(
        api_key="k",
        cache_ttl_s=600.0,
        clock=lambda: cur_clock[0],
        transport=fake_transport,
    )
    # Prime cache at fetch_ts (550s before NOW).
    assert pclient.prop_anchor("nba:2026-12-29-LAC-IND", "player_assists", "curry", "Stephen Curry") is not None
    cur_clock[0] = NOW

    j, _t, eng, runner, snap = _make_runner(
        tmp_path, tape_rows=[], snap_games=snap_games, serving_dir=serving_dir, parlay_client=pclient
    )
    try:
        tk = "KXNBAAST-26DEC29LACIND-LACSCURRY30-6"
        built, bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBAAST-26DEC29LACIND", "market_ticker": tk, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        assert failures == {}
        leg = built[0]
        assert leg.price_source == "anchored_dist_prop"
        assert leg.anchor_source == "parlayapi"
        assert leg.source_ts == pytest.approx(provider_ts)
        assert leg.anchor_age_sec == pytest.approx(60.0)
        assert leg.provider_fetch_ts == pytest.approx(fetch_ts)
        assert leg.assembled_ts == pytest.approx(NOW)

        fresh_leg = S2LegInput(
            "L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.50,
            source_ts=NOW - 10.0, game_start_ts=TIP, game_status="pregame",
            n_books=3, price_source="direct_2book", anchor_source="tape",
            assembled_ts=NOW,
        )
        d = decide_s2(
            S2RFQInput("rfq-d2", "KXMVECROSS-S2", (leg, fresh_leg), target_cost_dollars=10.0),
            NOW,
            book_counts={**bc, "L2": 3},
        )
        assert d.reason != S2_STALE_INPUT
    finally:
        eng.ledger.close()
        j.close()


def test_d3_parlayapi_missing_last_update_never_substitutes_fetch_ts(tmp_path):
    serving_dir, snap_games = _setup_curry_serving(tmp_path)

    def fake_transport(url, headers):
        if "/events/" in url:
            return 200, {"x-requests-last": "4"}, _prop_payload_at(None)
        return 200, {"x-requests-last": "3"}, _game_payload_at(None)

    pclient = parlay_anchor.ParlayAnchorClient(
        api_key="k",
        clock=lambda: NOW,
        transport=fake_transport,
    )
    j, _t, eng, runner, snap = _make_runner(
        tmp_path, tape_rows=[], snap_games=snap_games, serving_dir=serving_dir, parlay_client=pclient
    )
    try:
        tk = "KXNBAAST-26DEC29LACIND-LACSCURRY30-6"
        built, bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBAAST-26DEC29LACIND", "market_ticker": tk, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        assert failures == {}
        leg = built[0]
        assert leg.anchor_source == "parlayapi"
        assert leg.source_ts is None
        assert leg.anchor_ts is None
        assert leg.anchor_age_sec is None
        assert leg.provider_fetch_ts == pytest.approx(NOW)

        fresh_leg = S2LegInput(
            "L2", "yes", "nba", "nba:2026-12-29:GSW@NYK", 0.50,
            source_ts=NOW - 10.0, game_start_ts=TIP, game_status="pregame",
            n_books=3, price_source="direct_2book", anchor_source="tape",
            assembled_ts=NOW,
        )
        d = decide_s2(
            S2RFQInput("rfq-d3", "KXMVECROSS-S2", (leg, fresh_leg), target_cost_dollars=10.0),
            NOW,
            book_counts={**bc, "L2": 3},
        )
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_STALE_INPUT
    finally:
        eng.ledger.close()
        j.close()
