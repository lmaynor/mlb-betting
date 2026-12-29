"""Verified venue fee engine for Kalshi and Novig.

Sources archived under ``venue-archive/``:
  - Kalshi: ``venue-archive/kalshi/kalshi-series-fee-extract-2026-12-29.csv``
  - Novig:  ``venue-archive/novig/fees-on-novig.html``

Only verified fee schedules are implemented here.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import math

KALSHI_TAKER_COEF = 0.07
KALSHI_MAKER_COEFS: dict[str, float] = {
    "quadratic": 0.0,
    "quadratic_with_maker_fees": 0.0175,
    "quadratic_with_combo_maker_fees": 0.035,
}

NOVIG_TAKER_COEFS: dict[str, Decimal] = {
    "PREGAME": Decimal("0.03"),
    "LIVE": Decimal("0.06"),
    "FUTURES": Decimal("0.06"),
}
_NOVIG_QUANT = Decimal("0.00001")
_ONE = Decimal("1")


def _validate_price_and_contracts(price: float, contracts: float) -> None:
    if not (0.0 <= price <= 1.0):
        raise ValueError(f"price must be in [0.0, 1.0], got {price!r}")
    if contracts < 0.0:
        raise ValueError(f"contracts must be non-negative, got {contracts!r}")


def round_up_centicent(fee_usd: float) -> float:
    """Round a USD fee up to the nearest centicent ($0.0001)."""
    return math.ceil(fee_usd * 10000 - 1e-9) / 10000


def kalshi_fee(
    price: float,
    contracts: float,
    *,
    maker: bool,
    series_fee_type: str,
    fee_multiplier: float = 1,
) -> float:
    """Compute Kalshi quadratic fee in USD, rounded up to the nearest centicent.

    Taker orders always use coefficient ``0.07`` regardless of
    ``series_fee_type``. Maker orders use:
      - ``"quadratic_with_maker_fees"`` -> ``0.0175``
      - ``"quadratic_with_combo_maker_fees"`` -> ``0.035``
      - ``"quadratic"`` -> ``0.0``
    """
    _validate_price_and_contracts(price, contracts)
    if fee_multiplier < 0.0:
        raise ValueError(f"fee_multiplier must be non-negative, got {fee_multiplier!r}")
    if series_fee_type not in KALSHI_MAKER_COEFS:
        raise ValueError(
            f"Unknown Kalshi series_fee_type {series_fee_type!r}; "
            f"expected one of {sorted(KALSHI_MAKER_COEFS)}"
        )

    coef = KALSHI_MAKER_COEFS[series_fee_type] if maker else KALSHI_TAKER_COEF
    raw_fee = fee_multiplier * coef * contracts * price * (1.0 - price)
    return round_up_centicent(raw_fee)


def _normalize_novig_window(window: str) -> str:
    if not isinstance(window, str):
        raise ValueError(f"Unknown Novig window {window!r}")
    key = window.strip().upper()
    if key not in NOVIG_TAKER_COEFS:
        raise ValueError(
            f"Unknown Novig window {window!r}; expected one of {sorted(NOVIG_TAKER_COEFS)}"
        )
    return key


def novig_fee(
    price: float,
    contracts: float,
    *,
    maker: bool,
    window: str,
) -> float:
    """Compute Novig straight-contract fee in USD.

    Maker fills always pay ``0.0``. Taker fills use ``0.03`` for ``PREGAME``
    and ``0.06`` for ``LIVE`` or ``FUTURES``, rounded to the nearest $0.00001
    with midpoint rounded up (``ROUND_HALF_UP``).
    """
    _validate_price_and_contracts(price, contracts)
    norm_window = _normalize_novig_window(window)
    if maker:
        return 0.0

    coef = NOVIG_TAKER_COEFS[norm_window]
    p = Decimal(str(price))
    c = Decimal(str(contracts))
    raw = coef * p * (_ONE - p) * c
    return float(raw.quantize(_NOVIG_QUANT, rounding=ROUND_HALF_UP))


def novig_maker_credit(
    price: float,
    contracts: float,
    *,
    window: str,
) -> float:
    """Compute Novig maker rebate credit in USD (matches incumbent MAK-01 model).

    Returns ``0.25 * 0.06 * P * (1 - P) * C`` for ``window == "LIVE"``,
    else ``0.0``.
    """
    _validate_price_and_contracts(price, contracts)
    norm_window = _normalize_novig_window(window)
    if norm_window == "LIVE":
        return 0.25 * 0.06 * price * (1.0 - price) * contracts
    return 0.0
