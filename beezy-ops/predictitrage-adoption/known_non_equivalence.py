"""B-J1 known-non-equivalence registry policy module.

Pure, deterministic classifier over a versioned YAML registry of known
cross-venue / cross-book settlement-rule divergences.

Fail-closed contract:
    ``AUDITED_EQUIVALENT_FAMILIES = {"game_winner", "spread", "total"}``
    contains the market families whose standard forms are rule-equivalent
    across Phase 1 venues when no seeded registry entry matches (full-game,
    half-point lines, overtime included on both sides).

    Every other ``market_family`` MUST be covered by at least one registry
    entry; otherwise ``Registry.classify()`` fails closed and returns
    ``Verdict(status="FLAG_NON_EQUIVALENT", class_ids=["UNKNOWN_RULE_CLASS"], ...)``.

Purity:
    No I/O outside ``load_registry()``, no randomness, and no clocks.
"""

from __future__ import annotations

from dataclasses import dataclass
import datetime as _dt
from pathlib import Path
import re
from typing import Any, Mapping

import yaml

VALID_SCOPES: frozenset[str] = frozenset({"cross_venue", "cross_book"})
VALID_ACTIONS: frozenset[str] = frozenset({"BLOCK_EQUIVALENCE", "FLAG_NON_EQUIVALENT"})
VALID_STATUSES: frozenset[str] = frozenset(
    {"EQUIVALENT", "BLOCK_EQUIVALENCE", "FLAG_NON_EQUIVALENT"}
)

AUDITED_EQUIVALENT_FAMILIES: frozenset[str] = frozenset(
    {"game_winner", "spread", "total"}
)

REQUIRED_TOP_LEVEL_FIELDS: frozenset[str] = frozenset({"schema_version", "entries"})
REQUIRED_ENTRY_FIELDS: frozenset[str] = frozenset(
    {
        "class_id",
        "scope",
        "venues_or_books",
        "market_families",
        "rule_summary",
        "action",
        "primary_source_url",
        "verified_date",
        "concrete_example",
        "owner_pr",
    }
)

UNKNOWN_RULE_CLASS = "UNKNOWN_RULE_CLASS"
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_VENUE_ALIASES: dict[str, str] = {
    "pmus": "polymarket us",
}


class RegistryError(ValueError):
    """Raised when a known-non-equivalence registry fails schema validation."""


def _normalize_venue(name: str) -> str:
    key = " ".join(name.strip().lower().split())
    return _VENUE_ALIASES.get(key, key)


def _require_non_empty_str(value: Any, field: str, ctx: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise RegistryError(f"{ctx}: field '{field}' must be a non-empty string")
    return value.strip()


def _require_str_list(value: Any, field: str, ctx: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise RegistryError(f"{ctx}: field '{field}' must be a non-empty list of strings")
    items: list[str] = []
    for idx, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            raise RegistryError(
                f"{ctx}: field '{field}[{idx}]' must be a non-empty string"
            )
        items.append(item.strip())
    return tuple(items)


def _parse_verified_date(value: Any, ctx: str) -> str:
    if isinstance(value, _dt.date) and not isinstance(value, _dt.datetime):
        return value.isoformat()
    if isinstance(value, str) and _ISO_DATE_RE.match(value):
        try:
            _dt.date.fromisoformat(value)
        except ValueError as exc:
            raise RegistryError(
                f"{ctx}: field 'verified_date' is not a valid calendar date: {value!r}"
            ) from exc
        return value
    raise RegistryError(
        f"{ctx}: field 'verified_date' must be YYYY-MM-DD, got {value!r}"
    )


@dataclass(frozen=True)
class RegistryEntry:
    """Single validated entry from ``config/known_non_equivalence.yaml``."""

    class_id: str
    scope: str
    venues_or_books: tuple[str, ...]
    market_families: tuple[str, ...]
    rule_summary: str
    action: str
    primary_source_url: str
    verified_date: str
    concrete_example: str
    owner_pr: str

    def normalized_venues(self) -> frozenset[str]:
        return frozenset(_normalize_venue(v) for v in self.venues_or_books)


@dataclass(frozen=True)
class Verdict:
    """Deterministic classification result returned by ``Registry.classify``."""

    status: str
    class_ids: list[str]
    reason: str


@dataclass(frozen=True)
class Registry:
    """Validated B-J1 registry providing deterministic pair classification."""

    schema_version: int
    entries: tuple[RegistryEntry, ...]
    audited_families: frozenset[str] = AUDITED_EQUIVALENT_FAMILIES

    def known_families(self) -> frozenset[str]:
        families = set(self.audited_families)
        for entry in self.entries:
            families.update(entry.market_families)
        return frozenset(families)

    def classify(self, pair: Mapping[str, Any]) -> Verdict:
        """Classify a venue/book pair for contract-rule equivalence.

        ``pair`` must contain ``venue_a``, ``venue_b``, and ``market_family``.
        Optional keys: ``scope`` (default ``"cross_venue"``) and ``context``
        (optional dict reserved for downstream annotations).
        """
        if not isinstance(pair, Mapping):
            raise RegistryError("pair must be a mapping")
        for req in ("venue_a", "venue_b", "market_family"):
            if req not in pair or not isinstance(pair[req], str) or not pair[req].strip():
                raise RegistryError(f"pair missing valid string key '{req}'")

        scope = pair.get("scope", "cross_venue")
        if not isinstance(scope, str) or scope not in VALID_SCOPES:
            raise RegistryError(
                f"pair 'scope' must be one of {sorted(VALID_SCOPES)}, got {scope!r}"
            )

        context = pair.get("context")
        if context is not None and not isinstance(context, Mapping):
            raise RegistryError("pair 'context' must be a mapping when provided")

        venue_a = _normalize_venue(pair["venue_a"])
        venue_b = _normalize_venue(pair["venue_b"])
        market_family = pair["market_family"].strip()

        matched: list[RegistryEntry] = []
        for entry in self.entries:
            if entry.scope != scope:
                continue
            if market_family not in entry.market_families:
                continue
            venues = entry.normalized_venues()
            if venue_a in venues and venue_b in venues:
                matched.append(entry)

        if matched:
            class_ids = [e.class_id for e in matched]
            if any(e.action == "BLOCK_EQUIVALENCE" for e in matched):
                status = "BLOCK_EQUIVALENCE"
            else:
                status = "FLAG_NON_EQUIVALENT"
            reason = (
                f"Matched {len(matched)} registry rule(s) for {market_family!r} "
                f"({pair['venue_a']} vs {pair['venue_b']}, scope={scope}): "
                f"{', '.join(class_ids)}."
            )
            return Verdict(status=status, class_ids=class_ids, reason=reason)

        if market_family not in self.known_families():
            return Verdict(
                status="FLAG_NON_EQUIVALENT",
                class_ids=[UNKNOWN_RULE_CLASS],
                reason=(
                    f"Fail-closed: market_family {market_family!r} has no registry "
                    "entry and is not in AUDITED_EQUIVALENT_FAMILIES."
                ),
            )

        if market_family not in self.audited_families:
            return Verdict(
                status="EQUIVALENT",
                class_ids=[],
                reason=(
                    f"No registry rule matched ({pair['venue_a']} vs "
                    f"{pair['venue_b']}, scope={scope}) for known family "
                    f"{market_family!r}."
                ),
            )

        return Verdict(
            status="EQUIVALENT",
            class_ids=[],
            reason=(
                f"Audited equivalent family {market_family!r} with no matching "
                f"divergence entry ({pair['venue_a']} vs {pair['venue_b']}, "
                f"scope={scope})."
            ),
        )


def load_registry(path: str | Path) -> Registry:
    """Load and strictly validate a B-J1 YAML registry file."""
    p = Path(path)
    try:
        raw_text = p.read_text(encoding="utf-8")
    except OSError as exc:
        raise RegistryError(f"Cannot read registry file {p}: {exc}") from exc

    try:
        data = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        raise RegistryError(f"Malformed YAML in {p}: {exc}") from exc

    if not isinstance(data, Mapping):
        raise RegistryError("Registry root must be a YAML mapping")

    top_keys = set(data.keys())
    if top_keys != REQUIRED_TOP_LEVEL_FIELDS:
        missing = sorted(REQUIRED_TOP_LEVEL_FIELDS - top_keys)
        unknown = sorted(top_keys - REQUIRED_TOP_LEVEL_FIELDS)
        raise RegistryError(
            f"Invalid top-level keys (missing={missing}, unknown={unknown})"
        )

    schema_version = data["schema_version"]
    if isinstance(schema_version, bool) or schema_version != 1:
        raise RegistryError(
            f"Unsupported schema_version: {schema_version!r} (expected integer 1)"
        )

    raw_entries = data["entries"]
    if not isinstance(raw_entries, list):
        raise RegistryError("'entries' must be a list")

    seen_ids: set[str] = set()
    entries: list[RegistryEntry] = []

    for idx, raw in enumerate(raw_entries):
        ctx = f"entries[{idx}]"
        if not isinstance(raw, Mapping):
            raise RegistryError(f"{ctx} must be a mapping")

        entry_keys = set(raw.keys())
        if entry_keys != REQUIRED_ENTRY_FIELDS:
            missing = sorted(REQUIRED_ENTRY_FIELDS - entry_keys)
            unknown = sorted(entry_keys - REQUIRED_ENTRY_FIELDS)
            raise RegistryError(
                f"{ctx}: invalid fields (missing={missing}, unknown={unknown})"
            )

        class_id = _require_non_empty_str(raw["class_id"], "class_id", ctx)
        if class_id in seen_ids:
            raise RegistryError(f"{ctx}: duplicate class_id {class_id!r}")
        seen_ids.add(class_id)

        scope = _require_non_empty_str(raw["scope"], "scope", ctx)
        if scope not in VALID_SCOPES:
            raise RegistryError(
                f"{ctx}: invalid scope {scope!r} (expected one of {sorted(VALID_SCOPES)})"
            )

        action = _require_non_empty_str(raw["action"], "action", ctx)
        if action not in VALID_ACTIONS:
            raise RegistryError(
                f"{ctx}: invalid action {action!r} (expected one of {sorted(VALID_ACTIONS)})"
            )

        entries.append(
            RegistryEntry(
                class_id=class_id,
                scope=scope,
                venues_or_books=_require_str_list(raw["venues_or_books"], "venues_or_books", ctx),
                market_families=_require_str_list(raw["market_families"], "market_families", ctx),
                rule_summary=_require_non_empty_str(raw["rule_summary"], "rule_summary", ctx),
                action=action,
                primary_source_url=_require_non_empty_str(raw["primary_source_url"], "primary_source_url", ctx),
                verified_date=_parse_verified_date(raw["verified_date"], ctx),
                concrete_example=_require_non_empty_str(raw["concrete_example"], "concrete_example", ctx),
                owner_pr=_require_non_empty_str(raw["owner_pr"], "owner_pr", ctx),
            )
        )

    return Registry(schema_version=schema_version, entries=tuple(entries))
