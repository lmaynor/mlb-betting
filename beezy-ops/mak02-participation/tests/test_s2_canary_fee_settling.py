"""Deterministic canary fee-settling tests for OPS-226 S2 (Astra step 5).

Pins every fee, predicted venue reserve, reserve cushion, and shard-cash
requirement value on the verified KXMVECROSSCATEGORY combo maker coefficient
(0.035, W-P3 Dec 29, 2026; Astra fee unification, Dec 30, 2026). All expected
values are hand-computed independently with Decimal from the stated formulas,
never derived by calling the functions under test.
"""

from __future__ import annotations

import dataclasses
from decimal import Decimal, ROUND_CEILING, ROUND_DOWN

import s2_decide
from s2_config import S2Config, default_s2_config, s2_candidate_config
from s2_risk import (
    S2RiskLedger,
    bound_contracts,
    fee_bound,
    fee_cushion,
    pre_quote_check,
    reserve_requirement,
    worst_case,
)

NOW = 1798300000.0  # 2026-12-26 ET
CANARY_CFG = dataclasses.replace(default_s2_config(), per_quote_cap=5.00)

_COEF = Decimal("0.035")
_CUSHION_PER_CONTRACT = Decimal("0.01")


def _ceil_centicent(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.0001"), rounding=ROUND_CEILING)


def _trunc2(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_DOWN)


def test_case_a_canary_target_cost_decomposition(tmp_path):
    # Case A (target_cost, the canary arm's primary shape):
    #   T = 5.00, p = 0.75, excludes_fees = False
    #   fee_term = 0.035 * 0.75 * 0.25 = 0.0065625
    #   count = trunc2(5 / 0.7565625) = 6.60
    #   principal = 6.60 * 0.75 = 4.95
    #   fee = ceil_centicent(0.035 * 6.60 * 0.1875) = ceil_centicent(0.0433125) = 0.0434
    #   predicted venue reserve = 4.95 + 0.0434 = 4.9934
    #   cushion = 6.60 * 0.01 = 0.066
    #   reserve requirement = 4.9934 + 0.066 = 5.0594
    t = Decimal("5.00")
    p = Decimal("0.75")
    fee_term = _COEF * p * (Decimal("1") - p)
    assert fee_term == Decimal("0.0065625")
    exp_count = _trunc2(t / (p + fee_term))
    assert exp_count == Decimal("6.60")
    exp_principal = exp_count * p
    assert exp_principal == Decimal("4.95")
    raw_fee = _COEF * exp_count * p * (Decimal("1") - p)
    assert raw_fee == Decimal("0.0433125")
    exp_fee = _ceil_centicent(raw_fee)
    assert exp_fee == Decimal("0.0434")
    exp_wc = exp_principal + exp_fee
    assert exp_wc == Decimal("4.9934")
    exp_cushion = exp_count * _CUSHION_PER_CONTRACT
    assert exp_cushion == Decimal("0.0660")
    exp_req = exp_wc + exp_cushion
    assert exp_req == Decimal("5.0594")

    assert bound_contracts(5.00, 0.75, fee_rate=CANARY_CFG.fee_rate) == float(exp_count)
    assert fee_bound(6.60, 0.75, CANARY_CFG) == float(exp_fee)
    assert worst_case(6.60, 0.75, cfg=CANARY_CFG) == float(exp_wc)
    assert fee_cushion(6.60, CANARY_CFG) == float(exp_cushion)
    assert reserve_requirement(6.60, 0.75, CANARY_CFG) == float(exp_req)

    # Cap test passes on the fee-only worst case (4.9934 <= 5.00) even though
    # the shard-cash requirement (5.0594) exceeds $5.00; that separation is by design.
    assert pre_quote_check("target_cost", 5.00, 0.75, cfg=CANARY_CFG) == (True, 6.60, 4.9934)

    # Through S2RiskLedger with tmp sqlite and canary cfg:
    ledger = S2RiskLedger(str(tmp_path / "canary_risk.sqlite3"), cfg=CANARY_CFG)
    try:
        allowed, reason, c_bound, res_fee, res_wc = ledger.check_and_reserve(
            quote_id="q-canary-a",
            rfq_id="rfq-canary-a",
            shape="target_cost",
            T_or_C=5.00,
            price=0.75,
            games=("nba:2026-12-26:MEM@LAC", "nba:2026-12-26:PHX@DAL"),
            event_date="2026-12-26",
            now=NOW,
        )
        assert allowed is True
        assert reason == ""
        assert c_bound == 6.60
        assert res_fee == 0.0434
        assert res_wc == 4.9934

        row = ledger.get_quote_row("q-canary-a")
        assert row is not None
        assert row["reserved_fee"] == 0.0434
        assert row["reserved_wc"] == 4.9934
    finally:
        ledger.close()


def test_case_b_resolved_shape_decomposition():
    # Case B (resolved shape): count = 6, p = 0.75
    #   fee = ceil_centicent(0.035 * 6 * 0.1875) = ceil_centicent(0.039375) = 0.0394
    #   predicted reserve = 4.50 + 0.0394 = 4.5394
    #   cushion = 0.06
    #   requirement = 4.5994
    count = Decimal("6")
    p = Decimal("0.75")
    raw_fee = _COEF * count * p * (Decimal("1") - p)
    assert raw_fee == Decimal("0.039375")
    exp_fee = _ceil_centicent(raw_fee)
    assert exp_fee == Decimal("0.0394")
    exp_wc = count * p + exp_fee
    assert exp_wc == Decimal("4.5394")
    exp_cushion = count * _CUSHION_PER_CONTRACT
    assert exp_cushion == Decimal("0.06")
    exp_req = exp_wc + exp_cushion
    assert exp_req == Decimal("4.5994")

    assert pre_quote_check("resolved", 6, 0.75, cfg=CANARY_CFG) == (True, 6, 4.5394)
    assert fee_bound(6, 0.75, CANARY_CFG) == 0.0394
    assert reserve_requirement(6, 0.75, CANARY_CFG) == 4.5994


def test_case_c_centicent_rounding_boundary():
    # Exact centicent boundary: 0.035 * 8 * 0.25 = 0.0700 -> must NOT round up to 0.0701
    raw_exact = _COEF * Decimal("8") * Decimal("0.5") * Decimal("0.5")
    assert raw_exact == Decimal("0.0700")
    assert fee_bound(8, 0.5) == 0.07

    # Half-centicent above boundary: 0.035 * 5.28 * 0.75 * 0.25 = 0.034650 -> rounds up to 0.0347
    raw_half = _COEF * Decimal("5.28") * Decimal("0.75") * Decimal("0.25")
    assert raw_half == Decimal("0.034650")
    assert _ceil_centicent(raw_half) == Decimal("0.0347")
    assert fee_bound(5.28, 0.75) == 0.0347


def test_case_d_single_coefficient_no_cushion_in_fee():
    assert S2Config().fee_rate == 0.035
    assert s2_candidate_config().fee_rate == 0.035
    assert s2_decide.MAKER_FEE_COEF_VERIFIED == 0.035
    assert S2Config().fee_reserve_cushion_per_contract == 0.01
    # Cushion ($0.01/contract) must NOT be blended into the fee calculation.
    assert fee_bound(6.60, 0.75) == 0.0434
