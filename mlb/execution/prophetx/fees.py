"""mlb.execution.prophetx.fees -- ProphetX fee model (maker/taker, per-trade).

PUBLISHED FORM (ProphetX CEO tweet, supplied by Luc on Dec 11, 2026; this is the
Dec 9, 2026 maker-taker structure in exact form):

    maker fee = PX_MAKER_FEE_COEF * C * P * (1 - P)
    taker fee = PX_TAKER_FEE_COEF * C * P * (1 - P)

where C is contracts filled and P is the fill price (probability units). The fee is
charged PER TRADE on every fill, win or lose. It replaces the pre-Dec 9 model
(2% of net gains, charged only on wins) that the quoter and the shared settlement
module previously carried as an UNVERIFIED secondhand parameter.

Sanity anchor: at P = 0.5 the per-contract fee is 0.0025 maker / 0.00625 taker,
i.e. 0.5% / 1.25% of the $0.50 per-contract notional -- exactly the headline
maker/taker rates recorded on Dec 8-9, 2026.

TIERS REBATES: ProphetX's Tiers program rebates fees by monthly traded volume
(Bronze $1K, Silver $10K, Gold $50K; thresholds PUBLISHED in the Dec 8, 2026 CEO
letter). The venue has NOT published how a rebate interacts with the formulas
above (fraction of fees rebated per tier, whether the monthly bonus is separate,
maker vs taker applicability) -- that is the one remaining open fee question.
The rebate machinery below therefore exists for REPORTING projections only.
Its per-tier fractions are DERIVED ASSUMPTIONS, back-solved from the venue's own
published all-in taker-at-even-money comparison (before-Tiers $13/$125/$625 vs
with-Tiers $7/$103/$506 at $1K/$10K/$50K monthly volume, Dec 8, 2026 letter);
they are not published rates. LIVE MATH NEVER APPLIES A REBATE: the standing
Dec 9, 2026 practical rule is to price off the headline with no rebate assumed,
so `apply_tier_rebate` defaults to False everywhere it appears.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# Published coefficients (CEO tweet via Luc, Dec 11, 2026). Named config
# constants: these are the ONLY fee literals for ProphetX pricing paths.
PX_MAKER_FEE_COEF = 0.01
PX_TAKER_FEE_COEF = 0.025

SIDES = ("maker", "taker")


@dataclass(frozen=True)
class TierBand:
    """One Tiers band. `rebate_fraction` is a DERIVED ASSUMPTION (see module docstring)."""

    name: str
    min_monthly_volume_usd: float
    rebate_fraction: float  # assumed share of gross fees rebated; reporting only


# Thresholds published (Dec 8, 2026 CEO letter). Rebate fractions back-solved
# from the letter's all-in taker-at-even-money comparison and ASSUMED:
#   Bronze anchor: (13 - 7) / 13 = 0.4615 at $1K volume
#   Silver anchor: (125 - 103) / 125 = 0.1760 at $10K volume
#   Gold anchor:   (625 - 506) / 625 = 0.1904 at $50K volume
# The letter's with-Tiers figures bundle "rebates on fees plus a monthly bonus",
# so these fractions overstate a pure fee rebate by an unknown amount.
TIER_BANDS: tuple[TierBand, ...] = (
    TierBand("none", 0.0, 0.0),
    TierBand("bronze", 1_000.0, 0.4615),
    TierBand("silver", 10_000.0, 0.1760),
    TierBand("gold", 50_000.0, 0.1904),
)


def _coef_for_side(side: str) -> float:
    s = str(side or "").lower()
    if s == "maker":
        return PX_MAKER_FEE_COEF
    if s == "taker":
        return PX_TAKER_FEE_COEF
    raise ValueError(f"Unsupported ProphetX fee side: {side!r} (expected one of {SIDES})")


def fee_coefficient(side: str) -> float:
    """Published fee coefficient for a side ('maker' or 'taker')."""
    return _coef_for_side(side)


def fee_usd(
    price: float,
    contracts: float,
    side: str = "maker",
    *,
    monthly_volume_usd: float = 0.0,
    apply_tier_rebate: bool = False,
) -> float:
    """Per-trade ProphetX fee in USD: coef * C * P * (1 - P), charged on every fill.

    `apply_tier_rebate` defaults to False (standing Dec 9, 2026 rule: no rebate
    in live math). When True -- reporting projections only -- the gross fee is
    reduced by the ASSUMED rebate fraction of the band `monthly_volume_usd`
    falls into.
    """
    p = float(price)
    c = float(contracts)
    if c <= 0.0 or not (0.0 < p < 1.0):
        return 0.0
    gross = _coef_for_side(side) * c * p * (1.0 - p)
    if apply_tier_rebate:
        gross *= 1.0 - tier_for_volume(monthly_volume_usd).rebate_fraction
    return gross


def fee_per_stake(price: float, side: str = "maker", *, coef_override: float | None = None) -> float:
    """Fee per $1 of stake for a fill at `price`: coef * (1 - P).

    Stake per contract is P dollars, so coef * C * P * (1 - P) over a stake of
    C * P reduces to coef * (1 - P) per $1 staked. Reporting unit (fee per $1 staked);
    the quoter's probability-target math uses fee_per_payout.
    `coef_override` exists for sensitivity measurement only; live paths pass None
    and get the published coefficient for `side`.
    """
    p = float(price)
    if not (0.0 < p < 1.0):
        return 0.0
    coef = float(coef_override) if coef_override is not None else _coef_for_side(side)
    return coef * (1.0 - p)


def fee_per_payout(price: float, side: str = "maker", *, coef_override: float | None = None) -> float:
    """Fee per contract (= per $1 of payout) for a fill at `price`: coef * P * (1 - P).

    This is the probability-space fee drag: the published per-trade fee
    coef * C * P * (1 - P) divided by contracts C. A quote at price q breaks
    even against fair p exactly when p - q >= fee_per_payout(q), so this --
    not fee_per_stake -- is the unit that may be subtracted from a
    probability target. fee_per_stake is the same fee divided by stake
    (coef * (1 - P) per $1 staked); subtracting it from a probability
    overstates the drag by 1/P (2x at 50/50, 4x at 25/75).
    """
    p = float(price)
    if not (0.0 < p < 1.0):
        return 0.0
    coef = float(coef_override) if coef_override is not None else _coef_for_side(side)
    return coef * p * (1.0 - p)


def tier_for_volume(monthly_volume_usd: float) -> TierBand:
    """Highest Tiers band whose published volume threshold is met."""
    v = float(monthly_volume_usd or 0.0)
    band = TIER_BANDS[0]
    for candidate in TIER_BANDS:
        if v >= candidate.min_monthly_volume_usd:
            band = candidate
    return band


def fee_usd_rounded(
    price: float,
    contracts: float,
    side: str = "maker",
    *,
    carry_in: float = 0.0,
) -> tuple[float, float]:
    """Per-fill ProphetX fee rounded half-up to the cent, returning `(charged_usd, carry_out)`.

    The published schedule rounds the fee half-up to the cent per fill and carries the
    remainder to the next fill of the same order; a fill whose fee rounds to $0.00 is free.
    Live target math (`fee_per_stake`) intentionally stays on the gross formula -- rounding
    is settlement accounting only and is sub-cent at quoter stakes.
    """
    gross = fee_usd(price, contracts, side) + float(carry_in)
    if gross <= 0.0:
        return (0.0, gross)
    charged = math.floor(gross * 100.0 + 0.5) / 100.0
    return (charged, gross - charged)


class OrderFeeLedger:
    """Per-order fee carry ledger for settlement accounting.

    Live target math (`fee_per_stake`) intentionally stays on the gross formula; rounding
    is settlement accounting only and is sub-cent at quoter stakes.
    """

    def __init__(self) -> None:
        self._carry: dict[str, float] = {}

    def charge(
        self,
        order_id: str,
        price: float,
        contracts: float,
        side: str = "maker",
    ) -> float:
        """Apply `fee_usd_rounded` with stored carry for `order_id`, store remainder, return USD charged."""
        charged, carry_out = fee_usd_rounded(
            price,
            contracts,
            side,
            carry_in=self._carry.get(order_id, 0.0),
        )
        self._carry[order_id] = carry_out
        return charged

    def carry_of(self, order_id: str) -> float:
        """Return the stored remainder carry (USD) for `order_id`."""
        return float(self._carry.get(order_id, 0.0))
