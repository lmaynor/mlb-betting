"""Tests for S2 worst-case bounds, native decision path, and strict config loading."""

from __future__ import annotations

import json
import pytest

import candidate as cand
from s2_config import (
    BAND,
    CLV_HALT_MEAN_C,
    CLV_HALT_MIN_FILLS,
    CONCURRENT_CAP,
    DAILY_FILL_BUDGET,
    DAILY_INTRADAY_BRAKE,
    DAILY_SETTLED_STOP,
    ENVELOPE_MAX_NET_LOSS,
    LAST_LOOK_ADVERSE_C,
    LAST_LOOK_WINDOW_S,
    MAX_LEG_STALENESS_S,
    MIN_BOOKS_PER_LEG,
    PER_GAME_CAP,
    PER_QUOTE_CAP,
    QUOTES_STOP_UTC,
    TTL_SECONDS,
    WINDOW_MAX_MINUTES,
    WINDOW_MIN_MINUTES,
    S2Config,
    default_s2_config,
    load_s2_config,
    s2_candidate_config,
)
from s2_decide import (
    S2LegInput,
    S2RFQInput,
    S2_ABSTAIN,
    S2_BOOK_COUNT,
    S2_OUT_OF_BAND,
    S2_PER_QUOTE_CAP,
    S2_QUANTITY_ONE,
    S2_QUANTITY_OUT_OF_RANGE,
    S2_QUOTE,
    S2_SLATE,
    S2_STALE_INPUT,
    S2_TIMING,
    S2_TIMING_UNKNOWN,
    decide_s2,
)
from s2_risk import bound_contracts, fee_bound, pre_quote_check, worst_case

NOW = 1798300000.0  # 2026-12-26


def _legs(
    *,
    p1: float = 0.50,
    p2: float = 0.50,
    source_ts: float = NOW,
    tip_offset_s: float = 60.0 * 60.0,
    tip2_offset_s: float | None = None,
    n_books: int = 3,
    game1: str = "nba:2026-12-26:CHI@MIA",
    game2: str = "nba:2026-12-26:POR@BOS",
):
    t1 = NOW + tip_offset_s if tip_offset_s is not None else None
    t2 = (NOW + tip2_offset_s) if tip2_offset_s is not None else t1
    return (
        S2LegInput("L1", "yes", "nba", game1, p1, source_ts, t1, "pregame", n_books=n_books),
        S2LegInput("L2", "yes", "nba", game2, p2, source_ts, t2, "pregame", n_books=n_books),
    )


def test_frozen_prereg_constants_and_strict_config_load(tmp_path):
    cfg = default_s2_config()
    assert cfg.envelope_max_net_loss == ENVELOPE_MAX_NET_LOSS == 500.00
    assert cfg.per_quote_cap == PER_QUOTE_CAP == 25.00
    assert cfg.concurrent_cap == CONCURRENT_CAP == 200.00
    assert cfg.per_game_cap == PER_GAME_CAP == 100.00
    assert cfg.daily_settled_stop == DAILY_SETTLED_STOP == -50.00
    assert cfg.daily_intraday_brake == DAILY_INTRADAY_BRAKE == -100.00
    assert cfg.daily_fill_budget == DAILY_FILL_BUDGET == 10
    assert cfg.band == BAND == (0.603, 0.90)
    assert cfg.window_min_minutes == WINDOW_MIN_MINUTES == 10.0
    assert cfg.window_max_minutes == WINDOW_MAX_MINUTES == 840.0
    assert cfg.ttl_seconds == TTL_SECONDS == 10.0
    assert cfg.max_leg_staleness_s == MAX_LEG_STALENESS_S == 600.0
    assert cfg.min_books_per_leg == MIN_BOOKS_PER_LEG == 3
    assert cfg.last_look_window_s == LAST_LOOK_WINDOW_S == 3.0
    assert cfg.last_look_adverse_c == LAST_LOOK_ADVERSE_C == 1.5
    assert cfg.clv_halt_min_fills == CLV_HALT_MIN_FILLS == 20
    assert cfg.clv_halt_mean_c == CLV_HALT_MEAN_C == -1.5
    assert cfg.quotes_stop_utc == QUOTES_STOP_UTC
    assert cfg.require_probe_confirmation is True

    # Round-trip valid config dict/file
    cfg_path = tmp_path / "s2_cfg.json"
    cfg_path.write_text(json.dumps(cfg.as_dict()), encoding="utf-8")
    loaded = load_s2_config(cfg_path)
    assert loaded == cfg

    # Missing required field must fail hard (never fallback)
    bad = cfg.as_dict()
    del bad["per_quote_cap"]
    with pytest.raises(KeyError):
        load_s2_config(bad)

    # None required field must fail hard
    bad_none = cfg.as_dict()
    bad_none["concurrent_cap"] = None
    with pytest.raises(KeyError):
        load_s2_config(bad_none)

    # Malformed type / value must fail hard
    for field, bad_val in (
        ("daily_fill_budget", "10"),
        ("band", [0.90, 0.603]),
        ("quotes_stop_utc", "not-a-date"),
        ("per_quote_cap", -5.0),
        ("require_probe_confirmation", "yes"),
    ):
        d = cfg.as_dict()
        d[field] = bad_val
        with pytest.raises(ValueError):
            load_s2_config(d)


def test_worked_points_from_envelope_scope():
    # Worked points from the envelope scope, recomputed under the venue-derived
    # bound basis at the verified 0.035 maker fee coefficient (W-P3 Dec 29, 2026;
    # Astra fee unification, Dec 30, 2026). Under the superseded ceil(T / (1 - p))
    # estimator these were 29 / $19.3119, 23 / ~$18.22, 15 / ~$9.99; the venue
    # derivation sizes the count so WC lands at the budget.
    # Corrected Dec 31, 2026: the venue derives the count on the counter
    # price (1 - p), so our worst case is count * p at OUR price and is NOT
    # sized to the requester's budget (the old quoter-seat estimator wrongly
    # landed WC at the budget).
    # $10 budget at p=0.65 -> count = trunc2(10 / (0.35 + 0.01)) = 27.77, WC = 18.2717
    ok, c_bound, wc = pre_quote_check("target_cost", 10.0, 0.65)
    assert ok is True
    assert c_bound == 27.77
    assert wc == pytest.approx(27.77 * 0.65 + cand.fee_max(27.77, 0.65, s2_candidate_config()), abs=1e-4)
    assert wc == pytest.approx(18.2717, abs=1e-4)

    # $5 budget at p=0.78 -> count = trunc2(5 / (0.22 + 0.01)) = 21.73, WC = 17.08
    ok2, c2, wc2 = pre_quote_check("target_cost", 5.0, 0.78)
    assert ok2 is True
    assert c2 == 21.73
    assert wc2 == pytest.approx(17.08, abs=1e-4)

    # $5 budget at p=0.65 -> count = trunc2(5 / (0.35 + 0.01)) = 13.88, WC = 9.1326
    ok3, c3, wc3 = pre_quote_check("target_cost", 5.0, 0.65)
    assert ok3 is True
    assert c3 == 13.88
    assert wc3 == pytest.approx(9.1326, abs=1e-4)


def test_target_cost_just_over_25_cap_rejected_and_excludes_fees_bounded():
    # Venue-derived basis (verified 0.035 maker fee): at p=0.65 the derived
    # count sizes WC to the budget, so the cap binds on budget, not on the old estimator.
    # At p=0.65 (counter 0.35) our WC runs about 1.83x the requester budget:
    # T = 13.50 -> count = 37.50 -> WC = 24.6736 (<= 25) -> fits
    # T = 14.50 -> count = 40.27 -> WC = 26.47 (> 25) -> REJECTED
    ok_fit, c_fit, wc_fit = pre_quote_check("target_cost", 13.50, 0.65)
    assert c_fit == 37.50
    assert wc_fit <= 25.00
    assert ok_fit is True

    ok_over, c_over, wc_over = pre_quote_check("target_cost", 14.50, 0.65)
    assert c_over == 40.27
    assert wc_over > 25.00
    assert ok_over is False

    # Excludes-fees mode: the venue derives trunc2(T / p) with the fee on top
    # (probe-measured), NOT the fee-inclusive count. This test previously
    # asserted the excludes-fees count equals the fee-inclusive count (15.01 /
    # 39.04); that assertion encoded the defect the Dec 26, 2026 gate-integrity
    # audit proved (planning WC understated in excludes-fees mode) and is
    # corrected here to the probe's derivation.
    # Choose legs with raw NO fair = 0.65 (e.g. p1=0.70, p2=0.50 -> 1 - 0.35 = 0.65)
    d_excl_fit = decide_s2(
        S2RFQInput(
            "rfq-excl-ok",
            "MVE",
            _legs(p1=0.70, p2=0.50),
            target_cost_dollars=10.0,
            target_cost_excludes_fees=1,
        ),
        NOW,
    )
    assert d_excl_fit.action == S2_QUOTE
    assert d_excl_fit.quote_price == pytest.approx(0.63)
    assert d_excl_fit.c_bound == 27.02  # trunc2(10 / (1 - 0.63)), fee charged on top
    assert d_excl_fit.target_cost_excludes_fees == 1

    d_excl_over = decide_s2(
        S2RFQInput(
            "rfq-excl-over",
            "MVE",
            _legs(p1=0.70, p2=0.50),
            target_cost_dollars=26.00,
            target_cost_excludes_fees=True,
        ),
        NOW,
    )
    assert d_excl_over.action == S2_ABSTAIN
    assert d_excl_over.reason == S2_PER_QUOTE_CAP
    assert d_excl_over.c_bound == 70.27  # trunc2(26 / (1 - 0.63)), fee charged on top
    assert d_excl_over.worst_case > 25.00


def test_resolved_shapes_2_and_25_allowed_1_and_26_rejected():
    # Use p=0.65 so 25 contracts = 25*0.65 + fee = 16.65 <= 25.00
    legs = _legs(p1=0.70, p2=0.50)

    d1 = decide_s2(S2RFQInput("r1", "MVE", legs, contracts=1.0), NOW)
    assert d1.action == S2_ABSTAIN
    assert d1.reason == S2_QUANTITY_ONE

    d2 = decide_s2(S2RFQInput("r2", "MVE", legs, contracts=2.0), NOW)
    assert d2.action == S2_QUOTE
    assert d2.c_bound == 2

    d25 = decide_s2(S2RFQInput("r25", "MVE", legs, contracts=25.0), NOW)
    assert d25.action == S2_QUOTE
    assert d25.c_bound == 25

    d26 = decide_s2(S2RFQInput("r26", "MVE", legs, contracts=26.0), NOW)
    assert d26.action == S2_ABSTAIN
    assert d26.reason == S2_QUANTITY_OUT_OF_RANGE

    # Also verify pre_quote_check directly
    assert pre_quote_check("resolved", 2, 0.65)[0] is True
    assert pre_quote_check("resolved", 25, 0.65)[0] is True
    assert pre_quote_check("resolved", 1, 0.65)[0] is False
    assert pre_quote_check("resolved", 26, 0.65)[0] is False


def test_unknown_fee_inputs_fail_hard_and_native_decision_gates():
    with pytest.raises(ValueError):
        fee_bound(None, 0.65)
    with pytest.raises(ValueError):
        fee_bound(10, None)
    with pytest.raises(ValueError):
        fee_bound(0, 0.65)
    with pytest.raises(ValueError):
        fee_bound(10, 1.0)
    with pytest.raises(ValueError):
        bound_contracts(0.0, 0.65)
    with pytest.raises(ValueError):
        worst_case(10, float("nan"))

    # Primary band only: 0.91 -> secondary in S1, OUT OF BAND in S2
    d_sec = decide_s2(
        S2RFQInput("r-sec", "MVE", _legs(p1=0.30, p2=0.30), target_cost_dollars=5.0),
        NOW,
    )
    assert d_sec.action == S2_ABSTAIN
    assert d_sec.reason == S2_OUT_OF_BAND
    assert d_sec.timing_known is True
    assert d_sec.minutes_out == pytest.approx(60.0)

    # Margin-floor pricing (OPS-226 FV-first): raw fair 0.85 -> verified fee(0.83)=0.0050,
    # largest tick with >= 0.01 margin after fee is 0.83 (deduction/reserve = 0.02).
    # p1=0.50, p2=0.30 -> 1 - 0.15 = 0.85
    d_early = decide_s2(
        S2RFQInput("r-early", "MVE", _legs(p1=0.50, p2=0.30, tip_offset_s=180.0 * 60.0), contracts=5.0),
        NOW,
    )
    assert d_early.action == S2_QUOTE
    assert d_early.reserve == pytest.approx(0.02)
    assert d_early.quote_price == pytest.approx(0.83)

    # Stale (>600s), book count (<3), timing (<10m / >840m / unknown), cross-slate
    d_stale = decide_s2(
        S2RFQInput("r-stale", "MVE", _legs(source_ts=NOW - 601.0), contracts=2.0), NOW
    )
    assert d_stale.reason == S2_STALE_INPUT and d_stale.timing_known is True

    d_books = decide_s2(
        S2RFQInput("r-books", "MVE", _legs(n_books=2), contracts=2.0), NOW
    )
    assert d_books.reason == S2_BOOK_COUNT and d_books.timing_known is True

    d_late = decide_s2(
        S2RFQInput("r-late", "MVE", _legs(tip_offset_s=9.0 * 60.0), contracts=2.0), NOW
    )
    assert d_late.reason == S2_TIMING and d_late.minutes_out == pytest.approx(9.0)

    d_unk = decide_s2(
        S2RFQInput("r-unk", "MVE", _legs(tip_offset_s=None), contracts=2.0), NOW
    )
    assert d_unk.reason == S2_TIMING_UNKNOWN and d_unk.timing_known is False and d_unk.minutes_out is None

    d_slate = decide_s2(
        S2RFQInput(
            "r-slate",
            "MVE",
            _legs(game2="nba:2026-12-27:POR@BOS", tip2_offset_s=24 * 3600.0),
            contracts=2.0,
        ),
        NOW,
    )
    assert d_slate.reason == S2_SLATE
