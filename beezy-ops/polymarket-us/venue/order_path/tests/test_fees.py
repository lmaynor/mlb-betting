"""Fee math against the venue's published schedule:
fee = ceil5(0.0695 * C * p * (1-p)) for API takers."""
import pytest

from venue.order_path.fees import (taker_fee, taker_fee_bound,
                                   combo_taker_fee,
                                   premium_usd, total_cost_usd,
                                   TAKER_THETA_API,
                                   COMBO_FIXED_COEF, COMBO_P8_COEF)


def test_theta_is_the_api_flat_rate():
    assert TAKER_THETA_API == 0.0695


def test_fee_at_midpoint_matches_docs_example():
    # docs: Tier-4/API coefficient, 100-lot at p=0.50 -> $1.74 max
    assert taker_fee(100, 0.50) == pytest.approx(1.7375, abs=1e-9)


def test_fee_ceils_to_five_decimals():
    # 0.0695 * 1 * 0.98 * 0.02 = 0.0013622 -> ceiled to 0.00137
    assert taker_fee(1, 0.98) == pytest.approx(0.00137, abs=1e-9)


def test_fee_symmetric_around_half():
    assert taker_fee(10, 0.30) == taker_fee(10, 0.70)


def test_fee_zero_contracts():
    assert taker_fee(0, 0.50) == 0.0


def test_fee_rejects_bad_price():
    with pytest.raises(ValueError):
        taker_fee(1, 1.0)
    with pytest.raises(ValueError):
        taker_fee(1, 0.0)


def test_bound_buy_above_half_evaluates_at_half():
    # an IOC buy limited at 0.98 can fill at 0.50 and pay MORE fee
    # than the at-limit figure; the bound must use 0.50
    assert taker_fee_bound(10, 0.98, "buy") == taker_fee(10, 0.50)
    assert taker_fee_bound(10, 0.98, "buy") > taker_fee(10, 0.98)


def test_bound_buy_below_half_uses_limit():
    assert taker_fee_bound(10, 0.30, "buy") == taker_fee(10, 0.30)


def test_bound_sell_below_half_evaluates_at_half():
    assert taker_fee_bound(10, 0.02, "sell") == taker_fee(10, 0.50)


def test_premium_and_total():
    assert premium_usd(4, 0.50) == 2.0
    assert total_cost_usd(4, 0.50) == round(
        2.0 + taker_fee_bound(4, 0.50, "buy"), 4)


def test_combo_constants():
    assert COMBO_FIXED_COEF == 0.06
    assert COMBO_P8_COEF == 0.60


@pytest.mark.parametrize("contracts,price,expected", [
    (100, 0.50, 1.9836),
    (100, 0.10, 1.01917),
    (100, 0.25, 1.77791),
    (100, 0.90, 2.95057),
])
def test_combo_taker_fee_pinned_values(contracts, price, expected):
    assert combo_taker_fee(contracts, price) == pytest.approx(
        expected, abs=1e-9)


def test_combo_taker_fee_custom_theta():
    assert combo_taker_fee(100, 0.50, theta=0.11) == pytest.approx(
        2.99610, abs=1e-9)


def test_combo_taker_fee_zero_and_bad_price():
    assert combo_taker_fee(0, 0.50) == 0.0
    with pytest.raises(ValueError):
        combo_taker_fee(1, 1.0)
    with pytest.raises(ValueError):
        combo_taker_fee(1, 0.0)


@pytest.mark.parametrize("price", [0.10, 0.50, 0.90])
def test_combo_fee_exceeds_straight_fee(price):
    assert combo_taker_fee(100, price) > taker_fee(100, price)
