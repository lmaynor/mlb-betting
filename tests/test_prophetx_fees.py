"""Tests for the ProphetX published fee model (mlb.execution.prophetx.fees).

Published form (CEO tweet via Luc, Dec 11, 2026): fee = coef * C * P * (1 - P),
maker coef 0.01, taker coef 0.025, charged per trade on every fill.
"""

from __future__ import annotations

import pytest

from mlb.execution.prophetx.fees import (
    PX_MAKER_FEE_COEF,
    PX_TAKER_FEE_COEF,
    OrderFeeLedger,
    fee_coefficient,
    fee_per_payout,
    fee_per_stake,
    fee_usd,
    fee_usd_rounded,
    tier_for_volume,
)


def test_published_coefficients():
    assert PX_MAKER_FEE_COEF == 0.01
    assert PX_TAKER_FEE_COEF == 0.025
    assert fee_coefficient("maker") == 0.01
    assert fee_coefficient("TAKER") == 0.025
    with pytest.raises(ValueError):
        fee_coefficient("both")


def test_fee_usd_sanity_anchor_at_even_money():
    # At P = 0.5, per-contract notional is $0.50: maker fee must be 0.5% of
    # notional and taker 1.25% (the recorded Dec 9, 2026 headline rates).
    assert fee_usd(0.5, 100, "maker") == pytest.approx(0.005 * 50.0)
    assert fee_usd(0.5, 100, "taker") == pytest.approx(0.0125 * 50.0)
    assert fee_usd(0.5, 100, "maker") == pytest.approx(0.25)
    assert fee_usd(0.5, 100, "taker") == pytest.approx(0.625)


@pytest.mark.parametrize(
    "price,contracts,side,expected",
    [
        (0.40, 10, "maker", 0.01 * 10 * 0.40 * 0.60),
        (0.40, 10, "taker", 0.025 * 10 * 0.40 * 0.60),
        (0.90, 10, "maker", 0.01 * 10 * 0.90 * 0.10),
        (0.10, 10, "maker", 0.01 * 10 * 0.10 * 0.90),
        (0.25, 40, "taker", 0.025 * 40 * 0.25 * 0.75),
        (0.75, 40, "taker", 0.025 * 40 * 0.75 * 0.25),
    ],
)
def test_fee_usd_formula_and_symmetry(price, contracts, side, expected):
    assert fee_usd(price, contracts, side) == pytest.approx(expected)
    # P * (1 - P) is symmetric: price p and 1 - p carry the same fee.
    assert fee_usd(price, contracts, side) == pytest.approx(fee_usd(1.0 - price, contracts, side))


def test_fee_usd_degenerate_inputs():
    assert fee_usd(0.5, 0, "maker") == 0.0
    assert fee_usd(0.0, 10, "maker") == 0.0
    assert fee_usd(1.0, 10, "maker") == 0.0
    with pytest.raises(ValueError):
        fee_usd(0.5, 10, "neither")


def test_fee_per_stake_matches_fee_usd():
    for price in (0.2, 0.4, 0.5, 0.65, 0.9):
        for side in ("maker", "taker"):
            stake = 100 * price
            assert fee_usd(price, 100, side) == pytest.approx(fee_per_stake(price, side) * stake)
    assert fee_per_stake(0.5, "maker") == pytest.approx(0.005)
    assert fee_per_stake(0.5, "taker") == pytest.approx(0.0125)
    # Sensitivity override is explicit and off the published path by default.
    assert fee_per_stake(0.5, "maker", coef_override=0.0) == 0.0
    assert fee_per_stake(0.5, coef_override=0.02) == pytest.approx(0.01)


def test_fee_per_payout():
    assert fee_per_payout(0.5, "maker") == pytest.approx(0.0025)
    assert fee_per_payout(0.25, "maker") == pytest.approx(0.01 * 0.25 * 0.75)
    assert fee_per_payout(0.5, "taker") == pytest.approx(0.00625)
    for p in (0.25, 0.5, 0.75):
        assert fee_per_payout(p) == pytest.approx(fee_per_stake(p) * p)
    assert fee_per_payout(0.5, "maker", coef_override=0.0) == 0.0
    assert fee_per_payout(0.5, coef_override=0.02) == pytest.approx(0.005)
    for bad in (0.0, 1.0, -0.1, 1.1):
        assert fee_per_payout(bad, "maker") == 0.0


def test_tier_thresholds():
    assert tier_for_volume(0).name == "none"
    assert tier_for_volume(999.99).name == "none"
    assert tier_for_volume(1_000).name == "bronze"
    assert tier_for_volume(9_999).name == "bronze"
    assert tier_for_volume(10_000).name == "silver"
    assert tier_for_volume(49_999).name == "silver"
    assert tier_for_volume(50_000).name == "gold"
    assert tier_for_volume(250_000).name == "gold"


def test_rebate_never_applied_by_default():
    gross = fee_usd(0.5, 100, "taker")
    # Even at Gold-level volume, live math (default) charges the gross fee.
    assert fee_usd(0.5, 100, "taker", monthly_volume_usd=50_000) == pytest.approx(gross)
    # Reporting-only path applies the ASSUMED band fraction.
    net = fee_usd(0.5, 100, "taker", monthly_volume_usd=50_000, apply_tier_rebate=True)
    assert net == pytest.approx(gross * (1.0 - 0.1904))
    # Below Bronze there is no band, so the reporting path is also gross.
    assert fee_usd(0.5, 100, "taker", monthly_volume_usd=500, apply_tier_rebate=True) == pytest.approx(gross)


def test_fee_usd_rounded_and_carry():
    # Worked example: 100 contracts @ 0.62 maker -> gross 0.2356 -> charged 0.24, carry -0.0044.
    charged, carry = fee_usd_rounded(0.62, 100, "maker")
    assert charged == pytest.approx(0.24)
    assert carry == pytest.approx(-0.0044)

    # Tiny fill whose gross fee is 0.004 rounds to $0.00 (free) with carry preserved.
    # 1.6 contracts @ 0.50 maker -> 0.01 * 1.6 * 0.5 * 0.5 = 0.004.
    charged_tiny, carry_tiny = fee_usd_rounded(0.50, 1.6, "maker")
    assert charged_tiny == 0.0
    assert carry_tiny == pytest.approx(0.004)

    # Degenerate inputs with no carry return (0.0, 0.0).
    assert fee_usd_rounded(0.5, 0, "maker") == (0.0, 0.0)


def test_order_fee_ledger_accumulates_and_isolates_orders():
    ledger = OrderFeeLedger()
    assert ledger.carry_of("ord-1") == 0.0

    # Two tiny fills on the same order accumulate carry across fills:
    # Fill 1: gross 0.004 -> charged 0.00, carry +0.004.
    assert ledger.charge("ord-1", 0.50, 1.6, "maker") == 0.0
    assert ledger.carry_of("ord-1") == pytest.approx(0.004)

    # Fill 2: gross 0.004 + carry 0.004 = 0.008 -> rounds half-up to 0.01, carry -0.002.
    assert ledger.charge("ord-1", 0.50, 1.6, "maker") == pytest.approx(0.01)
    assert ledger.carry_of("ord-1") == pytest.approx(-0.002)

    # Negative carry from an over-rounded fill reduces the next fill's fee on that order.
    assert ledger.charge("ord-2", 0.62, 100, "maker") == pytest.approx(0.24)
    assert ledger.carry_of("ord-2") == pytest.approx(-0.0044)
    assert ledger.charge("ord-2", 0.62, 100, "maker") == pytest.approx(0.23)
    assert ledger.carry_of("ord-2") == pytest.approx(0.0012)

    # Separate order remains completely independent.
    assert ledger.carry_of("ord-1") == pytest.approx(-0.002)
    assert ledger.carry_of("ord-3") == 0.0
