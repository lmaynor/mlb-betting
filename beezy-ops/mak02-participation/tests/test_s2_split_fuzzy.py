"""OPS-226 S2 split fuzzy policy tests (Dec 29, 2026).

Policy: "Split it: fuzzy for game legs, exact-only for prop legs."
- Prop legs never use last-known tape anchors live; they compute and
  shadow-journal them as `s2_prop_anchor_shadow` and fall through to
  ParlayAPI anchor -> unanchored model FV (or abstain if neither prices).
- Fresh exact prop tape anchors still price live with no shadow event.
- Game legs keep last-known tape (G.5.a) and midpoint bracket construction live.
"""

from __future__ import annotations

import json

import pytest

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
import consensus_tape
import prop_pricing
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from pricing_construction import line_consensus
from s2_config import S2Config
from s2_decide import S2_ABSTAIN, S2_FV_MISSING, S2_QUOTE
from s2_engine import S2Engine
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


def _write_serving(
    serving_dir,
    date_str: str,
    rows: list[dict],
    *,
    states_asof: str = "2026-12-29T15:30:00Z",
):
    payload = {
        "date": date_str,
        "states_asof": states_asof,
        "injuries_status": "fresh",
        "rows": rows,
    }
    (serving_dir / f"serving_{date_str}.json").write_text(json.dumps(payload), encoding="utf-8")


def _prop_row(
    book: str,
    side: str,
    prob: float,
    t: float,
    *,
    bb_event: str,
    market: str,
    line: float,
    player: str,
):
    return {
        "tk": None,
        "book": book,
        "side": side,
        "prob": prob,
        "t": t,
        "bb_event": bb_event,
        "market": market,
        "period": "full",
        "line": line,
        "player": player,
        "removed": False,
        "is_placeholder_cap": False,
    }


def _prop_pair(book: str, py: float, pn: float, t: float, **kw):
    return [
        _prop_row(book, "yes", py, t, **kw),
        _prop_row(book, "no", pn, t, **kw),
    ]


def _game_pair(ticker: str, book: str, py: float, pn: float, t: float, *, bb_event: str):
    return [
        {
            "tk": ticker,
            "book": book,
            "side": "yes",
            "prob": py,
            "t": t,
            "bb_event": bb_event,
            "period": "full",
            "removed": False,
            "is_placeholder_cap": False,
        },
        {
            "tk": ticker,
            "book": book,
            "side": "no",
            "prob": pn,
            "t": t,
            "bb_event": bb_event,
            "period": "full",
            "removed": False,
            "is_placeholder_cap": False,
        },
    ]


def _make_runner(
    tmp_path,
    *,
    tape_rows: list[dict] | None = None,
    snap_games: dict[str, GameState] | None = None,
    snap_fetched_at: float = NOW,
    serving_dir=None,
    parlay_client=None,
):
    tape_path = tmp_path / "tape.jsonl"
    content = "" if not tape_rows else ("\n".join(json.dumps(r) for r in tape_rows) + "\n")
    tape_path.write_text(content, encoding="utf-8")
    tape = TapeConsensus(str(tape_path), catalog_path="")
    j = Journal(str(tmp_path / "journal.sqlite3"))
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
        state_dir=str(tmp_path),
    )
    snap = GameStateSnapshot(games=snap_games or {}, fetched_at=snap_fetched_at)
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


def _setup_curry_serving(tmp_path):
    serving_dir = tmp_path / "serving"
    serving_dir.mkdir(exist_ok=True)
    curry_row = {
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
    }
    _write_serving(serving_dir, "2026-12-29", [curry_row])
    snap_games = {
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e1", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
        "nba:2026-12-29:GSW@NYK": GameState(
            "nba:2026-12-29:GSW@NYK", "e2", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
        ),
    }
    return serving_dir, snap_games, curry_row


def _shadow_events(journal: Journal, ticker: str) -> list[dict]:
    rows = journal._c.execute(
        "SELECT payload_json FROM events WHERE kind = 's2_prop_anchor_shadow' AND ref = ?",
        (ticker,),
    ).fetchall()
    return [json.loads(r["payload_json"]) for r in rows]


def _lk_anchored_expectation(
    runner: S2Runner,
    *,
    bb_event: str,
    market: str,
    period: str,
    subject: str,
    anchor_line: float,
    demanded_line: float,
    family: str,
    model_row: dict,
):
    c = line_consensus(
        runner.tape.raw_books_for_key((bb_event, market, period, subject, anchor_line)),
        now=NOW,
        max_age_s=runner.s2_cfg.approx_anchor_max_age_s,
        pair_sum_cap=consensus_tape.MAX_PAIR_SUM,
    )
    assert c is not None
    anchored, ref = prop_pricing.anchored_price(
        family,
        model_row,
        HAND_PARAMS,
        float(c["p"]),
        anchor_line,
        demanded_line,
        None,
    )
    assert anchored is not None and ref is None
    return c, anchored


# --- (a1) Prop leg, last-known-only tape -> model_fv_prop + shadow event ---

def test_a1_prop_last_known_only_prices_model_fv_and_journals_shadow(tmp_path):
    ev = "nba:2026-12-29-LAC-IND"
    tk = "KXNBAAST-26DEC29LACIND-LACSCURRY30-6"  # demanded line 5.5
    serving_dir, snap_games, _curry = _setup_curry_serving(tmp_path)
    tape_rows = (
        _prop_pair("dk", 0.56, 0.44, NOW - 900.0, bb_event=ev, market="player_assists", line=5.5, player="Stephen Curry")
        + _prop_pair("fd", 0.54, 0.46, NOW - 900.0, bb_event=ev, market="player_assists", line=5.5, player="Stephen Curry")
    )
    j, _t, eng, runner, snap = _make_runner(
        tmp_path, tape_rows=tape_rows, snap_games=snap_games, serving_dir=serving_dir
    )
    try:
        lk_c, lk_exp = _lk_anchored_expectation(
            runner,
            bb_event=ev,
            market="player_assists",
            period="full",
            subject="SCURRY",
            anchor_line=5.5,
            demanded_line=5.5,
            family="ast",
            model_row=SYNTH_AST_ROW,
        )
        built, bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBAAST-26DEC29LACIND", "market_ticker": tk, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        assert failures == {}
        assert len(built) == 1
        leg = built[0]
        assert leg.price_source == "model_fv_prop"
        assert leg.anchor_source == "model"
        assert leg.approx_kind == "model_implied_anchor"
        assert leg.source_ts is None
        assert bc[tk] == 0

        shadows = _shadow_events(j, tk)
        assert len(shadows) == 1
        sh = shadows[0]
        assert sh["ticker"] == tk
        assert sh["bb_event"] == ev
        assert sh["market"] == "player_assists"
        assert sh["period"] == "full"
        assert sh["subject"] == "SCURRY"
        assert sh["demanded_line"] == pytest.approx(5.5)
        assert sh["shadow_kind"] == "last_known_anchor"
        assert sh["shadow_price_source"] == "anchored_dist_prop"
        assert sh["shadow_p_cons_yes"] == pytest.approx(float(lk_exp["p_cons_yes"]))
        assert sh["shadow_anchor_line"] == pytest.approx(5.5)
        assert sh["shadow_anchor_p_mkt"] == pytest.approx(float(lk_c["p"]))
        assert sh["shadow_anchor_ts"] == pytest.approx(float(lk_c["conservative_ts"]))
        assert sh["shadow_anchor_age_sec"] == pytest.approx(900.0)
        assert sh["shadow_n_books"] == int(lk_c["n_books"])
        assert sh["shadow_p_prot"] is None
        assert sh["live_basis"] == "model_fv_prop"
        assert sh["live_anchor_source"] == "model"
    finally:
        eng.ledger.close()
        j.close()


# --- (a2) End-to-end on_rfq_created with fresh observed game leg ---

def test_a2_prop_last_known_plus_fresh_game_sends_model_fv(tmp_path):
    ev_prop = "nba:2026-12-29-LAC-IND"
    ev_game = "nba:2026-12-29-GSW-NYK"
    prop_tk = "KXNBAAST-26DEC29LACIND-LACSCURRY30-6"
    game_tk = "KXNBAGAME-26DEC29GSWNYK-GSW"
    serving_dir, snap_games, _curry = _setup_curry_serving(tmp_path)
    tape_rows = (
        _prop_pair("dk", 0.56, 0.44, NOW - 900.0, bb_event=ev_prop, market="player_assists", line=5.5, player="Stephen Curry")
        + _prop_pair("fd", 0.54, 0.46, NOW - 900.0, bb_event=ev_prop, market="player_assists", line=5.5, player="Stephen Curry")
        + _game_pair(game_tk, "dk", 0.60, 0.40, NOW - 10.0, bb_event=ev_game)
        + _game_pair(game_tk, "fd", 0.60, 0.40, NOW - 10.0, bb_event=ev_game)
        + _game_pair(game_tk, "mgm", 0.60, 0.40, NOW - 10.0, bb_event=ev_game)
    )
    j, t, eng, runner, _snap = _make_runner(
        tmp_path, tape_rows=tape_rows, snap_games=snap_games, serving_dir=serving_dir
    )
    try:
        d = runner.on_rfq_created(
            {
                "id": "rfq-split-a2",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBAAST-26DEC29LACIND", "market_ticker": prop_tk, "side": "yes"},
                    {"event_ticker": "KXNBAGAME-26DEC29GSWNYK", "market_ticker": game_tk, "side": "yes"},
                ],
                "target_cost_dollars": "10.00",
            },
            received_ts=NOW,
        )
        assert d is not None
        assert d.action == S2_QUOTE
        assert len(t.sent) == 1

        dec_row = j.decision_for_rfq("rfq-split-a2")
        assert dec_row is not None
        by_tk = {l["ticker"]: l for l in dec_row["legs"]}
        assert by_tk[prop_tk]["price_source"] == "model_fv_prop"
        assert by_tk[prop_tk]["anchor_source"] == "model"
        assert by_tk[prop_tk]["approx_kind"] == "model_implied_anchor"
        assert by_tk[prop_tk]["source_ts"] is None

        shadows = _shadow_events(j, prop_tk)
        assert len(shadows) == 1
        assert shadows[0]["live_basis"] == "model_fv_prop"
    finally:
        eng.ledger.close()
        j.close()


# --- (a3) PROT prop leg, last-known-only tape -> prot_model_fv + shadow_p_prot ---

def test_a3_prot_prop_last_known_only_prices_prot_model_fv_with_shadow_p_prot(tmp_path):
    ev = "nba:2026-12-29-LAC-IND"
    prot_tk = "KXNBAASTPROT-26DEC29LACIND-LACSCURRY30-6"  # demanded line 5.5
    serving_dir, snap_games, curry_row = _setup_curry_serving(tmp_path)
    tape_rows = (
        _prop_pair("dk", 0.56, 0.44, NOW - 900.0, bb_event=ev, market="player_assists", line=5.5, player="Stephen Curry")
        + _prop_pair("fd", 0.54, 0.46, NOW - 900.0, bb_event=ev, market="player_assists", line=5.5, player="Stephen Curry")
    )
    j, _t, eng, runner, snap = _make_runner(
        tmp_path, tape_rows=tape_rows, snap_games=snap_games, serving_dir=serving_dir
    )
    try:
        lk_c, lk_exp = _lk_anchored_expectation(
            runner,
            bb_event=ev,
            market="player_assists",
            period="full",
            subject="SCURRY",
            anchor_line=5.5,
            demanded_line=5.5,
            family="ast",
            model_row=SYNTH_AST_ROW,
        )
        expected_prot = prop_pricing.prot_adjust(float(lk_exp["p_cons_yes"]), curry_row)
        assert expected_prot[0] is not None

        built, _bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBAASTPROT-26DEC29LACIND", "market_ticker": prot_tk, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        assert failures == {}
        assert len(built) == 1
        leg = built[0]
        assert leg.price_source == "prot_model_fv"
        assert leg.prot_base_source == "model_fv_prop"
        assert leg.anchor_source == "model"
        assert leg.approx_kind == "model_implied_anchor"

        shadows = _shadow_events(j, prot_tk)
        assert len(shadows) == 1
        sh = shadows[0]
        assert sh["shadow_kind"] == "last_known_anchor"
        assert sh["shadow_price_source"] == "prot_adjusted"
        assert sh["shadow_p_cons_yes"] == pytest.approx(float(lk_exp["p_cons_yes"]))
        assert sh["shadow_p_prot"] == pytest.approx(float(expected_prot[0]))
        assert sh["shadow_anchor_p_mkt"] == pytest.approx(float(lk_c["p"]))
        assert sh["shadow_anchor_age_sec"] == pytest.approx(900.0)
        assert sh["live_basis"] == "prot_model_fv"
        assert sh["live_anchor_source"] == "model"
    finally:
        eng.ledger.close()
        j.close()


# --- (b) Fresh exact tape anchor -> anchored_dist_prop, NO shadow event ---

def test_b_prop_fresh_exact_anchor_has_no_shadow_event(tmp_path):
    ev = "nba:2026-12-29-LAC-IND"
    tk = "KXNBAAST-26DEC29LACIND-LACSCURRY30-7"  # demanded line 6.5, anchor 5.5
    serving_dir, snap_games, _curry = _setup_curry_serving(tmp_path)
    tape_rows = (
        _prop_pair("dk", 0.52, 0.48, NOW - 10.0, bb_event=ev, market="player_assists", line=5.5, player="Stephen Curry")
        + _prop_pair("fd", 0.50, 0.50, NOW - 15.0, bb_event=ev, market="player_assists", line=5.5, player="Stephen Curry")
    )
    j, _t, eng, runner, snap = _make_runner(
        tmp_path, tape_rows=tape_rows, snap_games=snap_games, serving_dir=serving_dir
    )
    try:
        built, bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBAAST-26DEC29LACIND", "market_ticker": tk, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        assert failures == {}
        assert len(built) == 1
        assert built[0].price_source == "anchored_dist_prop"
        assert built[0].anchor_source == "tape"
        assert bc[tk] == 2
        assert _shadow_events(j, tk) == []
    finally:
        eng.ledger.close()
        j.close()


# --- (c) Last-known succeeds, unanchored model FV refuses (tail_guard) -> unpriced shadow ---

def test_c_prop_last_known_shadow_emitted_unpriced_when_model_fv_refuses(tmp_path):
    # Real SYNTH_TPM_ROW at demanded line 8.5: unanchored model_fv_price returns
    # (None, "tail_guard") (~0.0617 <= 0.08), while anchored_price from anchor
    # line 6.5 at p_mkt=0.25 (distance 2.0 == cap 2.0) succeeds (~0.1433).
    ev_prop = "nba:2026-12-29-LAC-IND"
    ev_game = "nba:2026-12-29-GSW-NYK"
    prop_tk = "KXNBA3PT-26DEC29LACIND-LACAGORDON32-9"  # demanded line 8.5
    game_tk = "KXNBAGAME-26DEC29GSWNYK-GSW"

    serving_dir = tmp_path / "serving"
    serving_dir.mkdir()
    _write_serving(
        serving_dir,
        "2026-12-29",
        [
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
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e1", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
        "nba:2026-12-29:GSW@NYK": GameState(
            "nba:2026-12-29:GSW@NYK", "e2", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
        ),
    }
    # Sanity-check the real model preconditions directly.
    mf, mf_ref = prop_pricing.model_fv_price("tpm", SYNTH_TPM_ROW, HAND_PARAMS, 8.5)
    assert mf is None and mf_ref == "tail_guard"

    tape_rows = (
        _prop_pair("dk", 0.26, 0.74, NOW - 900.0, bb_event=ev_prop, market="player_threes", line=6.5, player="Aaron Gordon")
        + _prop_pair("fd", 0.24, 0.76, NOW - 900.0, bb_event=ev_prop, market="player_threes", line=6.5, player="Aaron Gordon")
        + _game_pair(game_tk, "dk", 0.60, 0.40, NOW - 10.0, bb_event=ev_game)
        + _game_pair(game_tk, "fd", 0.60, 0.40, NOW - 10.0, bb_event=ev_game)
        + _game_pair(game_tk, "mgm", 0.60, 0.40, NOW - 10.0, bb_event=ev_game)
    )
    j, t, eng, runner, _snap = _make_runner(
        tmp_path, tape_rows=tape_rows, snap_games=snap_games, serving_dir=serving_dir
    )
    try:
        lk_c, lk_exp = _lk_anchored_expectation(
            runner,
            bb_event=ev_prop,
            market="player_threes",
            period="full",
            subject="AGORDON",
            anchor_line=6.5,
            demanded_line=8.5,
            family="tpm",
            model_row=SYNTH_TPM_ROW,
        )
        d = runner.on_rfq_created(
            {
                "id": "rfq-split-c",
                "market_ticker": "KXMVECROSS-S2",
                "mve_selected_legs": [
                    {"event_ticker": "KXNBA3PT-26DEC29LACIND", "market_ticker": prop_tk, "side": "yes"},
                    {"event_ticker": "KXNBAGAME-26DEC29GSWNYK", "market_ticker": game_tk, "side": "yes"},
                ],
                "target_cost_dollars": "10.00",
            },
            received_ts=NOW,
        )
        assert d is not None
        assert d.action == S2_ABSTAIN
        assert d.reason == S2_FV_MISSING
        assert t.sent == []

        shadows = _shadow_events(j, prop_tk)
        assert len(shadows) == 1
        sh = shadows[0]
        assert sh["shadow_kind"] == "last_known_anchor"
        assert sh["shadow_p_cons_yes"] == pytest.approx(float(lk_exp["p_cons_yes"]))
        assert sh["shadow_anchor_line"] == pytest.approx(6.5)
        assert sh["shadow_anchor_p_mkt"] == pytest.approx(float(lk_c["p"]))
        assert sh["shadow_anchor_age_sec"] == pytest.approx(900.0)
        assert sh["live_basis"] == "unpriced"
        assert sh["live_anchor_source"] is None

        fv_rows = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_fv_missing_legs' AND ref = ?",
            ("rfq-split-c",),
        ).fetchall()
        assert len(fv_rows) == 1
        fv_payload = json.loads(fv_rows[0]["payload_json"])
        assert fv_payload["legs"] == [
            {
                "ticker": prop_tk,
                "check": "lt2_constituents",
                "is_prop": True,
                "prop_refusal": "anchor_books",
                "prop_unpriced": False,
            }
        ]
    finally:
        eng.ledger.close()
        j.close()


# --- (d) Game leg last-known (G.5.a) still live ---

def test_d_game_leg_last_known_still_live(tmp_path):
    ev_game = "nba:2026-12-29-GSW-NYK"
    game_tk = "KXNBAGAME-26DEC29GSWNYK-GSW"
    snap_games = {
        "nba:2026-12-29:GSW@NYK": GameState(
            "nba:2026-12-29:GSW@NYK", "e2", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
        ),
    }
    tape_rows = (
        _game_pair(game_tk, "dk", 0.60, 0.40, NOW - 900.0, bb_event=ev_game)
        + _game_pair(game_tk, "fd", 0.60, 0.40, NOW - 900.0, bb_event=ev_game)
    )
    j, _t, eng, runner, snap = _make_runner(tmp_path, tape_rows=tape_rows, snap_games=snap_games)
    try:
        built, bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBAGAME-26DEC29GSWNYK", "market_ticker": game_tk, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        assert failures == {}
        assert len(built) == 1
        leg = built[0]
        assert leg.price_source == "lastknown_tape"
        assert leg.approx_kind == "last_known_anchor"
        assert leg.anchor_age_sec == pytest.approx(900.0)
        assert leg.source_ts == pytest.approx(NOW - 900.0)
        assert bc[game_tk] == 2
    finally:
        eng.ledger.close()
        j.close()


# --- (e) Game midpoint construction still live (two books per bracket) ---

def test_e_game_midpoint_construction_two_books_still_live(tmp_path):
    ev = "nba:2026-12-29-LAC-IND"
    low_tk = "KXNBATOTAL-26DEC29LACIND-224"
    high_tk = "KXNBATOTAL-26DEC29LACIND-226"
    dem_tk = "KXNBATOTAL-26DEC29LACIND-225"
    tape_rows = (
        _game_pair(low_tk, "dk", 0.54, 0.50, NOW - 10.0, bb_event=ev)
        + _game_pair(low_tk, "fd", 0.54, 0.50, NOW - 12.0, bb_event=ev)
        + _game_pair(high_tk, "dk", 0.50, 0.54, NOW - 10.0, bb_event=ev)
        + _game_pair(high_tk, "fd", 0.50, 0.54, NOW - 12.0, bb_event=ev)
    )
    snap_games = {
        "nba:2026-12-29:LAC@IND": GameState(
            "nba:2026-12-29:LAC@IND", "e1", TIP, "pre", "STATUS_SCHEDULED", "IND", "LAC"
        ),
    }
    j, _t, eng, runner, snap = _make_runner(tmp_path, tape_rows=tape_rows, snap_games=snap_games)
    try:
        built, _bc, complete, failures, _detail = runner._build_leg_inputs_partial(
            [{"event_ticker": "KXNBATOTAL-26DEC29LACIND", "market_ticker": dem_tk, "side": "yes"}],
            snap,
            now=NOW,
        )
        assert complete is True
        assert failures == {}
        assert len(built) == 1
        assert built[0].price_source == "midpoint_bracket"
        assert built[0].approx_kind == "midpoint_bracket"
    finally:
        eng.ledger.close()
        j.close()
