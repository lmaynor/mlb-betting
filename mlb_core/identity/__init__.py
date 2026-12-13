"""Master player & team identity resolver package (beezy_id)."""
from __future__ import annotations

from mlb_core.identity.funnel import ConservationError, MissCounter, funnel_receipt
from mlb_core.identity.kalshi_codes import derive_kalshi_codes, kalshi_player_codes
from mlb_core.identity.model import (
    MISS_BUCKETS,
    TIERS,
    AliasRecord,
    PlayerRecord,
    QuarantineRecord,
    ResolutionResult,
    SourceKeyRecord,
    TeamAliasEntry,
    TeamRecord,
)
from mlb_core.identity.normalize import (
    collapse_spaced_initials,
    norm_first_last,
    norm_name,
    norm_name_with_suffix,
    norm_surname,
    split_team_tail,
    strip_suffix_tokens,
    tier1_variant_keys,
)
from mlb_core.identity.resolver import (
    IdentityResolver,
    get_default_resolver,
    reset_default_resolver,
    resolve_player,
    resolve_team,
)
from mlb_core.identity.store import (
    BEEZY_IDENTITY_NAMESPACE,
    DEFAULT_DATA_DIR,
    DEFAULT_DB_PATH,
    IdentityStore,
    make_canonical_player_id,
    make_canonical_team_id,
)

__all__ = [
    "AliasRecord",
    "BEEZY_IDENTITY_NAMESPACE",
    "ConservationError",
    "DEFAULT_DATA_DIR",
    "DEFAULT_DB_PATH",
    "IdentityResolver",
    "IdentityStore",
    "MISS_BUCKETS",
    "MissCounter",
    "PlayerRecord",
    "QuarantineRecord",
    "ResolutionResult",
    "SourceKeyRecord",
    "TIERS",
    "TeamAliasEntry",
    "TeamRecord",
    "collapse_spaced_initials",
    "derive_kalshi_codes",
    "funnel_receipt",
    "get_default_resolver",
    "kalshi_player_codes",
    "make_canonical_player_id",
    "make_canonical_team_id",
    "norm_first_last",
    "norm_name",
    "norm_name_with_suffix",
    "norm_surname",
    "reset_default_resolver",
    "resolve_player",
    "resolve_team",
    "split_team_tail",
    "strip_suffix_tokens",
    "tier1_variant_keys",
]
