"""Data models and constants for the master player & team identity resolver."""
from __future__ import annotations

from dataclasses import dataclass

MISS_BUCKETS: tuple[str, ...] = (
    "UNMAPPED_TEAM_CODE",
    "UNMAPPED_PLAYER_NO_CANDIDATE",
    "AMBIGUOUS_PLAYER_MULTI_MATCH",
    "TEAM_MISMATCH",
    "NO_BOXSCORE_OUTCOME_BANKED",
    "NO_WITNESS_PANEL",
)

TIERS: tuple[str, ...] = (
    "REGISTRY_ID",
    "SCOPED_ALIAS",
    "TEAM_CODE",
    "NONE",
)


@dataclass(frozen=True)
class ResolutionResult:
    """Result contract returned by resolve_player() and resolve_team()."""

    ok: bool
    canonical_id: str | None
    reason: str          # "OK" | named MissBucket
    tier: str            # "REGISTRY_ID" | "SCOPED_ALIAS" | "TEAM_CODE" | "NONE"
    candidates: tuple[str, ...] = ()


@dataclass(frozen=True)
class PlayerRecord:
    """Row from players_master."""

    canonical_player_id: str
    sport: str
    canonical_name: str
    birth_date: str | None
    primary_league_id: str | None
    status: str = "active"


@dataclass(frozen=True)
class SourceKeyRecord:
    """Row from source_key_registry."""

    source: str
    sport: str
    source_entity_type: str
    source_key: str
    canonical_id: str
    valid_from: str | None = None
    valid_to: str | None = None
    confidence: float = 1.0
    provenance: str = ""
    created_at_utc: str = ""


@dataclass(frozen=True)
class AliasRecord:
    """Row from alias_table."""

    alias_id: int | None
    sport: str
    entity_type: str
    alias_norm: str
    alias_kind: str
    canonical_id: str
    team_scope_id_nullable: str | None = None
    valid_from: str | None = None
    valid_to: str | None = None
    approved_by: str = ""


@dataclass(frozen=True)
class TeamRecord:
    """Row from teams."""

    canonical_team_id: str
    sport: str
    franchise_slug: str
    canonical_code: str
    display_name: str


@dataclass(frozen=True)
class TeamAliasEntry:
    """Alias entry loaded from teams_<sport>.yaml."""

    source: str
    code: str
    valid_from: str | None
    valid_to: str | None
    canonical_team_id: str


@dataclass(frozen=True)
class QuarantineRecord:
    """Row from unmapped_quarantine."""

    id: int | None
    ts_utc: str
    source: str
    sport: str
    entity_type: str
    raw_payload_json: str
    miss_bucket: str
