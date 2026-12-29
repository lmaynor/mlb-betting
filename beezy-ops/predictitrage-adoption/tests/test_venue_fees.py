"""Tests against Kalshi and Novig worked fee schedule numbers."""

import pytest

from venue_fees import (
    kalshi_fee,
    novig_fee,
    novig_maker_credit,
    round_up_centicent,
)


def test_kalshi_worked_numbers():
    assert kalshi_fee(0.50, 100, maker=False, series_fee_type="quadratic") == 1.75
    assert (
        kalshi_fee(0.50, 100, maker=False, series_fee_type="quadratic_with_maker_fees")
        == 1.75
    )
    assert (
        kalshi_fee(0.50, 100, maker=True, series_fee_type="quadratic_with_maker_fees")
        == 0.4375
    )
    assert (
        kalshi_fee(
            0.50, 100, maker=True, series_fee_type="quadratic_with_combo_maker_fees"
        )
        == 0.875
    )
    assert kalshi_fee(0.50, 100, maker=True, series_fee_type="quadratic") == 0.0


def test_kalshi_multiplier_and_centicent_rounding():
    assert (
        kalshi_fee(
            0.50,
            100,
            maker=False,
            series_fee_type="quadratic_with_maker_fees",
            fee_multiplier=0.5,
        )
        == 0.875
    )
    assert (
        kalshi_fee(
            0.50,
            100,
            maker=False,
            series_fee_type="quadratic",
            fee_multiplier=0,
        )
        == 0.0
    )
    assert round_up_centicent(0.0) == 0.0
    assert round_up_centicent(0.4375) == 0.4375
    assert round_up_centicent(0.00011) == 0.0002


def test_kalshi_unknown_fee_type_raises():
    with pytest.raises(ValueError, match="series_fee_type"):
        kalshi_fee(0.50, 100, maker=True, series_fee_type="flat_mystery")


def test_novig_worked_numbers():
    assert novig_fee(0.50, 100, maker=False, window="PREGAME") == 0.75
    assert novig_fee(0.50, 100, maker=False, window="LIVE") == 1.50
    assert novig_fee(0.50, 100, maker=True, window="PREGAME") == 0.0
    assert novig_fee(0.50, 100, maker=True, window="LIVE") == 0.0
    assert novig_fee(0.15, 100, maker=False, window="FUTURES") == 0.765


def test_novig_round_half_up_hundred_thousandth():
    # 0.03 * 0.75 * 0.25 * 1 = 0.005625 -> rounds half up to 0.00563.
    assert novig_fee(0.75, 1, maker=False, window="PREGAME") == 0.00563


def test_novig_unknown_window_raises():
    with pytest.raises(ValueError, match="window"):
        novig_fee(0.50, 100, maker=False, window="POSTSEASON")


def test_novig_maker_credit():
    assert novig_maker_credit(0.50, 100, window="LIVE") == 0.375
    assert novig_maker_credit(0.50, 100, window="PREGAME") == 0.0
    assert novig_maker_credit(0.50, 100, window="FUTURES") == 0.0
