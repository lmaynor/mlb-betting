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
    # Case A (target_cost, the canary arm's primary shape), corrected
    # Dec 31, 2026 to the venue's counter-price derivation, using the exact
    # Dec 31, 2026 live breach cell:
    #   T = 1.00, p (our NO price) = 0.69, excludes_fees = False
    #   counter price = 1 - 0.69 = 0.31
    #   fee_term = min(0.07 * 0.31 * 0.69, 0.01) = 0.01 (flat shape binds)
    #   count = trunc2(1 / (0.31 + 0.01)) = 3.12 (venue read back 3.07, covered)
    #   principal (our exposure) = 3.12 * 0.69 = 2.1528
    #   fee (our maker fee) = ceil_centicent(0.035 * 3.12 * 0.69 * 0.31)
    #                       = ceil_centicent(0.02335788) = 0.0234
    #   predicted worst case = 2.1528 + 0.0234 = 2.1762
    #   cushion = 3.12 * 0.01 = 0.0312
    #   reserve requirement = 2.1762 + 0.0312 = 2.2074
    exp_count = Decimal("3.12")
    exp_principal = Decimal("2.1528")
    exp_fee = Decimal("0.0234")
    exp_wc = Decimal("2.1762")
    exp_cushion = Decimal("0.0312")
    exp_req = Decimal("2.2074")
    # Independent Decimal recomputation of the fee line at the maker coef:
    raw_fee = _COEF * exp_count * Decimal("0.69") * Decimal("0.31")
    assert _ceil_centicent(raw_fee) == exp_fee
    assert exp_count * Decimal("0.69") == exp_principal

    assert bound_contracts(1.00, 0.69) == float(exp_count)
    assert fee_bound(3.12, 0.69, CANARY_CFG) == float(exp_fee)
    assert worst_case(3.12, 0.69, cfg=CANARY_CFG) == float(exp_wc)
    assert fee_cushion(3.12, CANARY_CFG) == float(exp_cushion)
    assert reserve_requirement(3.12, 0.69, CANARY_CFG) == float(exp_req)

    # Cap test passes on the fee-only worst case (2.1762 <= 5.00 canary cap).
    assert pre_quote_check("target_cost", 1.00, 0.69, cfg=CANARY_CFG) == (True, 3.12, 2.1762)

    # Through S2RiskLedger with tmp sqlite and canary cfg:
    ledger = S2RiskLedger(str(tmp_path / "canary_risk.sqlite3"), cfg=CANARY_CFG)
    try:
        allowed, reason, c_bound, res_fee, res_wc = ledger.check_and_reserve(
            quote_id="q-canary-a",
            rfq_id="rfq-canary-a",
            shape="target_cost",
            T_or_C=1.00,
            price=0.69,
            games=("nba:2026-12-26:MEM@LAC", "nba:2026-12-26:PHX@DAL"),
            event_date="2026-12-26",
            now=NOW,
        )
        assert allowed is True
        assert reason == ""
        assert c_bound == 3.12
        assert res_fee == 0.0234
        assert res_wc == 2.1762

        row = ledger.get_quote_row("q-canary-a")
        assert row is not None
        assert row["reserved_fee"] == 0.0234
        assert row["reserved_wc"] == 2.1762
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
