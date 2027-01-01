"""Unit and integration tests for prop_pricing and S2 anchored/PROT prop wiring.

Synthetic fixtures only; no external files are read.
"""

from __future__ import annotations

import json
import os

import pytest

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
import prop_models
import prop_pricing
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s2_config import S2Config
from s2_decide import (
    CONSTRUCTED_PRICE_SOURCES,
    S2LegInput,
    S2RFQInput,
    S2_BOOK_COUNT,
    S2_QUOTE,
    decide_s2,
)
from s2_engine import S2Engine
from s2_runner import S2Runner

NOW = 1798300000.0
TIP = NOW + 3600.0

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

SYNTH_REB_ROW = {
    "reb36_mu": 8.4,
    "oreb_share_hat": 0.25,
    "pace_g": 100.2,
    "fga_poss_hat": 0.89,
    "fg_pct_hat": 0.47,
    "opp_fga_poss_hat": 0.88,
    "opp_fg_pct_hat": 0.46,
    "mu_comp": 31.0,
    "sd_comp": 3.5,
    "mu_blow": 26.0,
    "sd_blow": 4.0,
    "mu_ot": 35.0,
    "sd_ot": 4.0,
    "w_competitive": 0.72,
    "w_blowout": 0.22,
    "w_ot": 0.06,
    "p_foul": 0.08,
    "mu_foul": 21.0,
    "sd_foul": 3.0,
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


# ----------------------------------------------------------------- surname_of

@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Giannis Antetokounmpo", "antetokounmpo"),
        ("Wendell Carter Jr.", "carter"),
        ("Jaren Jackson Jr,", "jackson"),
        ("Gary Payton II", "payton"),
        ("Trey Murphy III", "murphy"),
        ("Lonnie Walker IV", "walker"),
        ("Michael Porter SR.", "porter"),
        ("Nickeil Alexander-Walker", "alexander-walker"),
        ("Luka Dončić", "doncic"),
        ("Luka Doncic", "doncic"),
        ("Nikola Jokić", "jokic"),
        ("Nikola Vučević", "vucevic"),
        ("Nikola Jović", "jovic"),
        ("Egor Dëmin", "demin"),
        ("Moussa Diabaté", "diabate"),
        ("Dario Šarić", "saric"),
        ("Jonas Valančiūnas", "valanciunas"),
        ("Kevin Durant", "durant"),
        ("Player V", "player"),
        ("", ""),
        (None, ""),
    ],
)
def test_surname_of(raw, expected):
    assert prop_pricing.surname_of(raw) == expected


# ----------------------------------------------------------- PropServingStore

def _write_serving(tmp_path, date_str: str, rows: list[dict], *, injuries_status: str = "ok"):
    payload = {
        "date": date_str,
        "built_at": "2026-12-26T12:00:00Z",
        "states_asof": "2026-12-01",
        "injuries_status": injuries_status,
        "injuries_fetched_at": "2026-12-26T11:55:00Z",
        "games": {"GSW@NYK": {}},
        "rows": rows,
    }
    path = tmp_path / f"serving_{date_str}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_prop_serving_store_hit_missing_and_canon(tmp_path):
    _write_serving(
        tmp_path,
        "2026-12-26",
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
                "reb": SYNTH_REB_ROW,
                "ast": SYNTH_AST_ROW,
                "tpm": None,
            },
            {
                "game": "GSW@NYK",
                "team": "NYK",
                "surname": "Josh Hart",
                "person_id": 1628404,
                "starter": True,
                "exp_minutes": 36.0,
                "minutes_class": "20plus",
                "injury_tags": [],
                "reb": SYNTH_REB_ROW,
                "ast": None,
                "tpm": None,
            },
        ],
    )
    store = prop_pricing.PropServingStore(tmp_path)

    # Canonicalization: tape dialect GS/NY matches artifact GSW@NYK
    hit = store.row_for("nba:2026-12-26-GS-NY", "Curry", "ast")
    assert hit is not None
    assert hit["model_row"] == SYNTH_AST_ROW
    assert hit["starter"] is True
    assert hit["exp_minutes"] == 34.0
    assert hit["minutes_class"] == "20plus"
    assert hit["injury_tags"] == []
    assert hit["injuries_status"] == "ok"
    assert hit["states_asof"] == "2026-12-01"

    # Full name passed on request side also normalizes cleanly
    hit2 = store.row_for("nba:2026-12-26-GSW-NYK", "Stephen Curry Jr.", "reb")
    assert hit2 is not None
    assert hit2["model_row"] == SYNTH_REB_ROW

    # Null family entry -> None
    assert store.row_for("nba:2026-12-26-GS-NY", "Curry", "tpm") is None

    # Missing date file -> None
    assert store.row_for("nba:2026-12-27-GS-NY", "Curry", "ast") is None

    # Missing player -> None
    assert store.row_for("nba:2026-12-26-GS-NY", "Nobody", "ast") is None


def test_prop_serving_store_duplicate_surname_fails_closed(tmp_path):
    _write_serving(
        tmp_path,
        "2026-12-26",
        [
            {
                "game": "ORL@CHA",
                "team": "ORL",
                "surname": "Wendell Carter Jr.",
                "person_id": 1628976,
                "starter": True,
                "exp_minutes": 28.0,
                "minutes_class": "20plus",
                "injury_tags": [],
                "reb": SYNTH_REB_ROW,
                "ast": None,
                "tpm": None,
            },
            {
                "game": "ORL@CHA",
                "team": "CHA",
                "surname": "Jevon Carter",
                "person_id": 1628975,
                "starter": False,
                "exp_minutes": 14.0,
                "minutes_class": "12_20",
                "injury_tags": [],
                "reb": SYNTH_REB_ROW,
                "ast": None,
                "tpm": None,
            },
        ],
    )
    store = prop_pricing.PropServingStore(tmp_path)
    assert store.row_for("nba:2026-12-26-ORL-CHA", "Carter", "reb") is None


def _diacritic_row(surname: str, person_id: int, team: str = "ORL") -> dict:
    return {
        "game": "ORL@IND",
        "team": team,
        "surname": surname,
        "person_id": person_id,
        "starter": True,
        "exp_minutes": 30.0,
        "minutes_class": "20plus",
        "injury_tags": [],
        "reb": SYNTH_REB_ROW,
        "ast": None,
        "tpm": None,
    }


def test_prop_serving_store_diacritic_forms_match_both_directions(tmp_path):
    # Artifact carries the diacritic form (as prop_forward writes it from the
    # banked roster name); queries arrive in either form.
    _write_serving(
        tmp_path,
        "2026-12-26",
        [_diacritic_row("Nikola Vučević", 202696)],
    )
    store = prop_pricing.PropServingStore(tmp_path)
    for query in ("Vucevic", "Vučević", "Nikola Vucevic", "Nikola Vučević"):
        hit = store.row_for("nba:2026-12-26-ORL-IND", query, "reb")
        assert hit is not None, query
        assert hit["model_row"] == SYNTH_REB_ROW


def test_prop_serving_store_ascii_artifact_matches_diacritic_query(tmp_path):
    # The reverse direction: an ASCII artifact row must also resolve when the
    # tape-side name carries diacritics (books differ in which form they send).
    _write_serving(
        tmp_path,
        "2026-12-26",
        [_diacritic_row("Luka Doncic", 1629029, team="ORL")],
    )
    store = prop_pricing.PropServingStore(tmp_path)
    hit = store.row_for("nba:2026-12-26-ORL-IND", "Luka Dončić", "reb")
    assert hit is not None
    assert hit["model_row"] == SYNTH_REB_ROW


def test_prop_serving_store_fold_collision_fails_closed(tmp_path):
    # Two DISTINCT players whose names fold to the same surname token in one
    # game: the normalized match is ambiguous and must refuse, never guess.
    _write_serving(
        tmp_path,
        "2026-12-26",
        [
            _diacritic_row("Dario Šarić", 1628651),
            _diacritic_row("Dario Saric", 9990001),
        ],
    )
    store = prop_pricing.PropServingStore(tmp_path)
    assert store.row_for("nba:2026-12-26-ORL-IND", "Saric", "reb") is None
    assert store.row_for("nba:2026-12-26-ORL-IND", "Šarić", "reb") is None


# ------------------------------------------------------------- anchored_price

@pytest.mark.parametrize(
    ("family", "row", "main_line", "demanded_line"),
    [
        ("ast", SYNTH_AST_ROW, 5.5, 7.5),
        ("reb", SYNTH_REB_ROW, 6.5, 8.5),
    ],
)
def test_anchored_price_exactness_and_offline_consistency(family, row, main_line, demanded_line):
    p_model = prop_models.tail(family, row, HAND_PARAMS, main_line)
    # Shift market consensus away from raw model by > 0.10 to test divergence flag too
    p_mkt = max(0.25, min(0.75, p_model - 0.12 if p_model > 0.45 else p_model + 0.12))

    res, refusal = prop_pricing.anchored_price(
        family, row, HAND_PARAMS, p_mkt, main_line, demanded_line, witness_p=None
    )
    assert refusal is None
    assert res is not None

    s = res["scale"]
    re_main = prop_models.tail(family, row, HAND_PARAMS, main_line, scale=s)
    assert abs(re_main - p_mkt) <= 1e-9

    expected_dem = prop_models.tail(family, row, HAND_PARAMS, demanded_line, scale=s)
    assert res["p_cons_yes"] == pytest.approx(expected_dem, abs=1e-12)
    assert res["anchor_line"] == main_line
    assert res["anchor_p_mkt"] == p_mkt
    assert res["anchor_p_model"] == pytest.approx(p_model, abs=1e-12)
    assert res["anchor_divergence"] is True
    assert res["witness_p"] is None


@pytest.mark.parametrize(
    ("family", "row", "main_line", "far_line"),
    [
        ("ast", SYNTH_AST_ROW, 5.5, 9.5),
        ("reb", SYNTH_REB_ROW, 6.5, 10.5),
    ],
)
def test_anchored_price_refusals(family, row, main_line, far_line):
    p_model = prop_models.tail(family, row, HAND_PARAMS, main_line)

    # 1. Non-divergent happy path (no flag)
    ok_res, ok_ref = prop_pricing.anchored_price(
        family, row, HAND_PARAMS, p_model + 0.02, main_line, main_line + 1.0, witness_p=None
    )
    assert ok_ref is None
    assert ok_res is not None and ok_res["anchor_divergence"] is False

    # 2. Witness within tolerance passes
    w_ok, w_ref = prop_pricing.anchored_price(
        family,
        row,
        HAND_PARAMS,
        p_model + 0.02,
        main_line,
        main_line + 1.0,
        witness_p=ok_res["p_cons_yes"] + 0.03,
    )
    assert w_ref is None
    assert w_ok is not None and w_ok["witness_p"] == pytest.approx(ok_res["p_cons_yes"] + 0.03)

    # 3. Strike distance cap
    res, refusal = prop_pricing.anchored_price(family, row, HAND_PARAMS, p_model, main_line, far_line)
    assert res is None and refusal == "strike_distance"

    # 4. Witness disagreement
    res, refusal = prop_pricing.anchored_price(
        family,
        row,
        HAND_PARAMS,
        p_model + 0.02,
        main_line,
        main_line + 1.0,
        witness_p=ok_res["p_cons_yes"] + 0.05,
    )
    assert res is None and refusal == "witness_disagreement"

    # 5. Anchor unreachable (beyond scale=[0.05, 20.0])
    p_hi = prop_models.tail(family, row, HAND_PARAMS, main_line, scale=20.0)
    res, refusal = prop_pricing.anchored_price(
        family, row, HAND_PARAMS, min(0.999999, p_hi + 0.05) if p_hi < 0.99 else 0.0001, main_line, main_line
    )
    if p_hi < 0.9999:
        assert res is None and refusal == "anchor_unreachable"
    else:
        res2, refusal2 = prop_pricing.anchored_price(
            family, row, HAND_PARAMS, 1e-6, main_line, main_line
        )
        assert res2 is None and refusal2 == "anchor_unreachable"

    # 6. Tail guard (demanded line within distance cap but anchored p outside [0.08, 0.92])
    p_lo = prop_models.tail(family, row, HAND_PARAMS, main_line, scale=0.05)
    low_target = max(p_lo + 1e-4, 0.09)
    res_tg, ref_tg = prop_pricing.anchored_price(
        family, row, HAND_PARAMS, low_target, main_line, main_line + 3.0
    )
    if res_tg is not None:
        # Push higher at main_line - 3.0 to breach 0.92 instead
        hi_target = min(p_hi - 1e-4, 0.90)
        res_tg, ref_tg = prop_pricing.anchored_price(
            family, row, HAND_PARAMS, hi_target, main_line, main_line - 3.0
        )
    assert res_tg is None and ref_tg == "tail_guard"


# ---------------------------------------------------------------- prot_adjust

def test_prot_adjust_cases():
    starter_row = {"starter": True, "minutes_class": "20plus", "injury_tags": []}
    res = prop_pricing.prot_adjust(0.5, starter_row)
    assert res == (pytest.approx(0.508), pytest.approx(0.0160), "starter")

    bench_12_20_row = {"starter": False, "minutes_class": "12_20", "injury_tags": []}
    res = prop_pricing.prot_adjust(0.5, bench_12_20_row)
    assert res == (pytest.approx(0.5275), pytest.approx(0.0550), "bench_12_20")

    bench_u12_row = {"starter": False, "minutes_class": "under12", "injury_tags": []}
    assert prop_pricing.prot_adjust(0.5, bench_u12_row) == (None, "prot_ceiling")

    injured_row = {"starter": True, "minutes_class": "20plus", "injury_tags": ["Day-To-Day"]}
    assert prop_pricing.prot_adjust(0.5, injured_row) == (None, "prot_injury_tag")

    unknown_inj_row = {"starter": True, "minutes_class": "20plus", "injury_tags": None}
    assert prop_pricing.prot_adjust(0.5, unknown_inj_row) == (None, "prot_class_unknown")

    assert prop_pricing.prot_adjust(0.5, None) == (None, "prot_class_missing")
    assert prop_pricing.prot_adjust(0.5, {"starter": True, "minutes_class": "bad", "injury_tags": []}) == (
        None,
        "prot_class_missing",
    )


# ------------------------------------------------------- decide_s2 integration

def test_decide_s2_accepts_anchored_and_prot_with_two_books():
    assert "anchored_dist_prop" in CONSTRUCTED_PRICE_SOURCES
    assert "prot_adjusted" in CONSTRUCTED_PRICE_SOURCES

    leg1 = S2LegInput(
        ticker="KXNBAAST-26DEC26CHIMIA-CHIJGIDDEY3-6",
        side="yes",
        sport="nba",
        game_key="nba:2026-12-26:CHI@MIA",
        p_cons_yes=0.50,
        source_ts=NOW - 10.0,
        game_start_ts=TIP,
        game_status="pregame",
        n_books=2,
        price_source="anchored_dist_prop",
        anchor_line=4.5,
        anchor_p_mkt=0.55,
        anchor_p_model=0.53,
        anchor_scale=1.04,
    )
    leg2 = S2LegInput(
        ticker="KXNBAREBPROT-26DEC26PORBOS-PORAYTON2-8",
        side="yes",
        sport="nba",
        game_key="nba:2026-12-26:POR@BOS",
        p_cons_yes=0.508,
        source_ts=NOW - 10.0,
        game_start_ts=TIP,
        game_status="pregame",
        n_books=2,
        price_source="prot_adjusted",
        prot_p_c=0.0160,
        prot_class="starter",
        prot_minutes_class="20plus",
        prot_injury_tags=(),
        prot_base_source="anchored_dist_prop",
    )
    rfq = S2RFQInput(
        rfq_id="rfq-prop-quote",
        market_ticker="KXMVECROSS-S2",
        legs=(leg1, leg2),
        target_cost_dollars=5.0,
    )
    d = decide_s2(rfq, NOW, book_counts={leg1.ticker: 2, leg2.ticker: 2})
    assert d.reason != S2_BOOK_COUNT
    assert d.action == S2_QUOTE


# ------------------------------------------- Runner + TapeConsensus wiring

class _FakeTransport:
    def send_quote(self, *a, **kw):
        raise AssertionError("not expected")

    def get_market(self, ticker: str):
        return {"ticker": ticker, "status": "active"}


def _prop_row(book: str, side: str, prob: float, t: float, *, bb_event: str, market: str, line: float, player: str):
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


def test_runner_try_prop_pricing_anchored_and_prot(tmp_path):
    ev_6 = "nba:2026-12-26-GSW-NYK"
    serving_dir = tmp_path / "serving"
    serving_dir.mkdir()
    _write_serving(
        serving_dir,
        "2026-12-26",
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
                "reb": SYNTH_REB_ROW,
                "ast": SYNTH_AST_ROW,
                "tpm": None,
            },
        ],
    )
    rows2 = (
        _prop_pair("dk", 0.52, 0.48, NOW - 10.0, bb_event=ev_6, market="player_assists", line=5.5, player="Stephen Curry")
        + _prop_pair("fd", 0.50, 0.50, NOW - 15.0, bb_event=ev_6, market="player_assists", line=5.5, player="Stephen Curry")
    )
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text("\n".join(json.dumps(r) for r in rows2) + "\n", encoding="utf-8")
    tape = TapeConsensus(str(tape_path), catalog_path="")
    plain_tk = "KXNBAAST-26DEC26GSWNYK-GSWSCURRY30-7"
    prot_tk = "KXNBAASTPROT-26DEC26GSWNYK-GSWSCURRY30-7"

    ident_plain = tape.prop_identity(plain_tk)
    assert ident_plain is not None and ident_plain["is_prot"] is False
    assert len(ident_plain["candidates"]) == 1
    assert tape.lines_for(ev_6, "player_assists", "full", "SCURRY") == [5.5]
    names = tape.player_names_for_key(ident_plain["candidates"][0])
    assert names == {"Stephen Curry"}
    names.add("mutate-check")
    assert tape.player_names_for_key(ident_plain["candidates"][0]) == {"Stephen Curry"}

    j = Journal(str(tmp_path / "journal.sqlite3"))
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(
        j,
        cfg=cfg,
        transport=_FakeTransport(),
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
        mono_clock=lambda: 100.0,
        state_dir=str(tmp_path),
    )
    snap = GameStateSnapshot(
        games={
            "nba:2026-12-26:GSW@NYK": GameState(
                "nba:2026-12-26:GSW@NYK", "e1", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
            )
        },
        fetched_at=NOW,
    )
    runner = S2Runner(
        engine=eng,
        journal=j,
        tape=tape,
        espn_state=lambda: snap,
        client=_FakeTransport(),
        transport=_FakeTransport(),
        s2_cfg=cfg,
        clock=lambda: NOW,
        mono_clock=lambda: 100.0,
        prop_serving_dir=str(serving_dir),
    )
    runner.prop_params = HAND_PARAMS
    try:
        built, bc, complete, _failures, _detail = runner._build_leg_inputs_partial(
            [
                {"event_ticker": "KXNBAAST-26DEC26GSWNYK", "market_ticker": plain_tk, "side": "yes"},
                {"event_ticker": "KXNBAASTPROT-26DEC26GSWNYK", "market_ticker": prot_tk, "side": "yes"},
            ],
            snap,
            now=NOW,
        )
        assert complete is True
        assert len(built) == 2
        p_leg, pr_leg = built
        assert p_leg.price_source == "anchored_dist_prop"
        assert p_leg.n_books == 2
        assert bc[plain_tk] == 2
        assert p_leg.anchor_line == 5.5
        assert p_leg.anchor_p_mkt == pytest.approx(0.51, abs=1e-12)
        assert p_leg.prot_minutes_class == "20plus"

        assert pr_leg.price_source == "prot_adjusted"
        assert pr_leg.prot_base_source == "anchored_dist_prop"
        assert pr_leg.prot_class == "starter"
        assert pr_leg.prot_p_c == pytest.approx(0.0160)
        assert pr_leg.prot_injury_tags == ()
        assert pr_leg.p_cons_yes == pytest.approx(min(p_leg.p_cons_yes * 1.0160, 1.0 - 1e-9))
        assert pr_leg.anchor_line == 5.5
        assert bc[prot_tk] == 2
    finally:
        eng.ledger.close()
        j.close()


def test_runner_prop_refusal_propagates_to_partial_leg(tmp_path):
    ev_6 = "nba:2026-12-26-GSW-NYK"
    serving_dir = tmp_path / "serving"
    serving_dir.mkdir()
    _write_serving(
        serving_dir,
        "2026-12-26",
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
                "reb": SYNTH_REB_ROW,
                "ast": SYNTH_AST_ROW,
                "tpm": None,
            },
        ],
    )
    # Three books at anchor line 5.5 (wins max by n_books) and two books at
    # demanded line 10.5 (|10.5 - 5.5| = 5.0 > 3.0 -> strike_distance refusal).
    rows = (
        _prop_pair("dk", 0.52, 0.48, NOW - 10.0, bb_event=ev_6, market="player_assists", line=5.5, player="Stephen Curry")
        + _prop_pair("fd", 0.50, 0.50, NOW - 15.0, bb_event=ev_6, market="player_assists", line=5.5, player="Stephen Curry")
        + _prop_pair("mgm", 0.51, 0.49, NOW - 12.0, bb_event=ev_6, market="player_assists", line=5.5, player="Stephen Curry")
        + _prop_pair("dk", 0.12, 0.88, NOW - 10.0, bb_event=ev_6, market="player_assists", line=10.5, player="Stephen Curry")
        + _prop_pair("fd", 0.11, 0.89, NOW - 15.0, bb_event=ev_6, market="player_assists", line=10.5, player="Stephen Curry")
    )
    tape_path = tmp_path / "tape.jsonl"
    tape_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    tape = TapeConsensus(str(tape_path), catalog_path="")
    far_tk = "KXNBAAST-26DEC26GSWNYK-GSWSCURRY30-11"
    prot_far_tk = "KXNBAASTPROT-26DEC26GSWNYK-GSWSCURRY30-11"

    logs: list[tuple[str, str, dict]] = []
    j = Journal(str(tmp_path / "journal.sqlite3"))
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(
        j,
        cfg=cfg,
        transport=_FakeTransport(),
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW,
        mono_clock=lambda: 100.0,
        state_dir=str(tmp_path),
    )
    snap = GameStateSnapshot(
        games={
            "nba:2026-12-26:GSW@NYK": GameState(
                "nba:2026-12-26:GSW@NYK", "e1", TIP, "pre", "STATUS_SCHEDULED", "NYK", "GSW"
            )
        },
        fetched_at=NOW,
    )
    runner = S2Runner(
        engine=eng,
        journal=j,
        tape=tape,
        espn_state=lambda: snap,
        client=_FakeTransport(),
        transport=_FakeTransport(),
        s2_cfg=cfg,
        clock=lambda: NOW,
        mono_clock=lambda: 100.0,
        log_fn=lambda lvl, evt, **kw: logs.append((lvl, evt, kw)),
        prop_serving_dir=str(serving_dir),
    )
    runner.prop_params = HAND_PARAMS
    try:
        built, _bc, complete, _failures, _detail = runner._build_leg_inputs_partial(
            [
                {"event_ticker": "KXNBAAST-26DEC26GSWNYK", "market_ticker": far_tk, "side": "yes"},
                {"event_ticker": "KXNBAASTPROT-26DEC26GSWNYK", "market_ticker": prot_far_tk, "side": "yes"},
            ],
            snap,
            now=NOW,
        )
        assert complete is False
        assert len(built) == 1
        assert built[0].ticker == far_tk
        assert built[0].prop_refusal == "strike_distance"
        assert ("info", "prop_pricing_refusal", {"ticker": prot_far_tk, "reason": "strike_distance"}) in logs
    finally:
        eng.ledger.close()
        j.close()
