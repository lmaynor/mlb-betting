"""mlb.execution.prophetx -- ProphetX live two-sided game-lines quoting package (built DARK).

Safety posture:
- Production enablement ships OFF (`PROPHETX_LIVE_QUOTES_ENABLE` unset, `PROPHETX_PROD_ORDERS_ARMED`
  unset, and GCS ENABLE flag absent).
- Default client environment is `production-readonly`, which refuses every order-submission or
  cancellation call before any network I/O.
- `production-orders` construction is refused unless `PROPHETX_PROD_ORDERS_ARMED=1` is explicitly
  set in the environment, and `build_orders_client` additionally enforces
  `PROPHETX_LIVE_QUOTES_ENABLE=1`.
- NOTE ON QUANTITY SEMANTICS: `quantity` on `/v4/mm/submit_order` is sent as USD stake (float,
  venue minimum $1.00). This semantics comes from a third-party adapter's reading of the official
  reference and is NOT yet sandbox-verified.
"""

from __future__ import annotations

from mlb.execution.prophetx.books import (
    TOURNAMENTS,
    BookView,
    OutcomeView,
    american_to_prob,
    parse_ts,
    prob_to_american_conservative,
    views_from_markets,
    views_from_probe_rows,
)
from mlb.execution.prophetx.client import (
    ORDERS_ARMED_ENV,
    PROD_BASE_URL,
    SANDBOX_BASE_URL,
    USER_AGENT,
    ProductionNotEnabled,
    ProphetXAPIError,
    ProphetXClient,
)
from mlb.execution.prophetx.fairs import BookMidFairProvider, FileFairProvider
from mlb.execution.prophetx.fees import (
    PX_MAKER_FEE_COEF,
    PX_TAKER_FEE_COEF,
    TIER_BANDS,
    TierBand,
    fee_coefficient,
    fee_per_payout,
    fee_per_stake,
    fee_usd,
    tier_for_volume,
)
from mlb.execution.prophetx.quoter import (
    ENABLE_ENV,
    ENABLE_KEY,
    FLAG_PREFIX,
    STOP_KEY,
    DecisionLog,
    DryRunClient,
    ExposureBook,
    FileFlagSource,
    GcsFlagSource,
    MarketEvaluation,
    ProphetXQuoter,
    ProphetXQuoterConfig,
    QuoteSide,
    build_orders_client,
    evaluate_market,
    expected_fee_drag,
    paper_clock_config,
    resolved_fee_coef,
)

__all__ = [
    "BookMidFairProvider",
    "BookView",
    "DecisionLog",
    "DryRunClient",
    "ENABLE_ENV",
    "ENABLE_KEY",
    "ExposureBook",
    "FLAG_PREFIX",
    "FileFairProvider",
    "FileFlagSource",
    "GcsFlagSource",
    "MarketEvaluation",
    "ORDERS_ARMED_ENV",
    "OutcomeView",
    "PX_MAKER_FEE_COEF",
    "PX_TAKER_FEE_COEF",
    "PROD_BASE_URL",
    "ProductionNotEnabled",
    "ProphetXAPIError",
    "ProphetXClient",
    "ProphetXQuoter",
    "ProphetXQuoterConfig",
    "QuoteSide",
    "SANDBOX_BASE_URL",
    "STOP_KEY",
    "TIER_BANDS",
    "TOURNAMENTS",
    "TierBand",
    "USER_AGENT",
    "american_to_prob",
    "build_orders_client",
    "evaluate_market",
    "expected_fee_drag",
    "fee_coefficient",
    "fee_per_payout",
    "fee_per_stake",
    "fee_usd",
    "paper_clock_config",
    "parse_ts",
    "resolved_fee_coef",
    "tier_for_volume",
    "prob_to_american_conservative",
    "views_from_markets",
    "views_from_probe_rows",
]
