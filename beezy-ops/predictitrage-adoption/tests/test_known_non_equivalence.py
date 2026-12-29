"""Settling tests for the B-J1 known-non-equivalence registry."""

from pathlib import Path

import pytest
import yaml

from known_non_equivalence import (
    AUDITED_EQUIVALENT_FAMILIES,
    RegistryError,
    UNKNOWN_RULE_CLASS,
    load_registry,
)

REGISTRY_PATH = Path(__file__).resolve().parent.parent / "config" / "known_non_equivalence.yaml"


@pytest.fixture(scope="module")
def registry():
    return load_registry(REGISTRY_PATH)


def test_registry_loads_seeded_entries(registry):
    assert registry.schema_version == 1
    # 6 seeded classes; the postponement class is split into two entries
    # (PM-Kalshi, PM-Novig) by the Dec 29, 2026 build-review amendment.
    assert len(registry.entries) == 7
    assert AUDITED_EQUIVALENT_FAMILIES == frozenset({"game_winner", "spread", "total"})


@pytest.mark.parametrize(
    ("pair", "expected_status", "expected_class_id"),
    [
        (
            {
                "venue_a": "Polymarket",
                "venue_b": "Novig",
                "market_family": "player_prop",
                "context": {"event": "NBA points prop, player scratched pre-game"},
            },
            "BLOCK_EQUIVALENCE",
            "DNP_SETTLEMENT_DIVERGENCE",
        ),
        (
            {
                "venue_a": "Polymarket",
                "venue_b": "Kalshi",
                "market_family": "half_winner",
                "context": {"event": "First half ends tied"},
            },
            "BLOCK_EQUIVALENCE",
            "TIED_HALF_SETTLEMENT_DIVERGENCE",
        ),
        (
            {
                "venue_a": "Polymarket",
                "venue_b": "Kalshi",
                "market_family": "game_winner",
                "context": {"event": "Game postponed beyond deadline, within 48h"},
            },
            "BLOCK_EQUIVALENCE",
            "POSTPONEMENT_WINDOW_DIVERGENCE_PM_KALSHI",
        ),
        (
            {
                "venue_a": "Polymarket",
                "venue_b": "Novig",
                "market_family": "total",
                "context": {"event": "Game postponed beyond deadline, within 48h"},
            },
            "BLOCK_EQUIVALENCE",
            "POSTPONEMENT_WINDOW_DIVERGENCE_PM_NOVIG",
        ),
        (
            {
                "venue_a": "Novig",
                "venue_b": "Kalshi",
                "market_family": "match_winner",
                "context": {"event": "Tennis player retires in first set"},
            },
            "BLOCK_EQUIVALENCE",
            "TENNIS_RETIREMENT_DIVERGENCE",
        ),
        (
            {
                "venue_a": "Polymarket",
                "venue_b": "Kalshi",
                "market_family": "crypto_level",
                "context": {"event": "BTC strike close to CF Benchmarks vs Binance"},
            },
            "FLAG_NON_EQUIVALENT",
            "SETTLEMENT_FEED_DIVERGENCE",
        ),
        (
            {
                "venue_a": "Novig",
                "venue_b": "Kalshi",
                "market_family": "player_prop",
                "context": {"variant": "*_PROTECTED", "sport": "NFL"},
            },
            "BLOCK_EQUIVALENCE",
            "INJURY_PROTECTION_VARIANT",
        ),
    ],
)
def test_positive_suppression_all_six_classes(
    registry, pair, expected_status, expected_class_id
):
    verdict = registry.classify(pair)
    assert verdict.status == expected_status
    assert expected_class_id in verdict.class_ids

    # Reversed venue order must produce the same suppression.
    rev = dict(pair, venue_a=pair["venue_b"], venue_b=pair["venue_a"])
    rev_verdict = registry.classify(rev)
    assert rev_verdict.status == expected_status
    assert expected_class_id in rev_verdict.class_ids


@pytest.mark.parametrize(
    ("venue_a", "venue_b", "family", "sport"),
    [
        ("Kalshi", "PMUS", "spread", "NFL"),
        ("Kalshi", "Polymarket US", "total", "NFL"),
        ("Novig", "PMUS", "spread", "NBA"),
        ("Novig", "Polymarket US", "total", "NBA"),
        ("Kalshi", "Novig", "spread", "NFL"),
        ("Kalshi", "Novig", "total", "NBA"),
        ("Novig", "Kalshi", "game_winner", "NBA"),
    ],
)
def test_negative_controls_equivalent(registry, venue_a, venue_b, family, sport):
    verdict = registry.classify(
        {
            "venue_a": venue_a,
            "venue_b": venue_b,
            "market_family": family,
            "context": {"sport": sport, "period": "full_game", "line_type": "half_point"},
        }
    )
    assert verdict.status == "EQUIVALENT"
    assert verdict.class_ids == []


def test_kalshi_novig_postponement_not_in_class(registry):
    # Reviewer amendment (build review, Dec 29, 2026): the postponement
    # class is the flat-50c Polymarket branch vs fair-value settlement.
    # Kalshi and Novig both settle the postponement branch on a fair-value
    # basis, so Kalshi-Novig game markets are not blocked by the class and
    # the ruling's negative controls (standard full-game spread/total pairs
    # pass cleanly) hold. Polymarket pairs stay blocked (fixtures above).
    verdict = registry.classify(
        {"venue_a": "Kalshi", "venue_b": "Novig", "market_family": "spread"}
    )
    assert verdict.status == "EQUIVALENT"
    assert verdict.class_ids == []


def test_unknown_rule_class_fails_closed(registry):
    verdict = registry.classify(
        {"venue_a": "Kalshi", "venue_b": "Novig", "market_family": "first_scorer"}
    )
    assert verdict.status == "FLAG_NON_EQUIVALENT"
    assert verdict.class_ids == [UNKNOWN_RULE_CLASS]


def _write_yaml(tmp_path: Path, data: dict) -> Path:
    p = tmp_path / "registry.yaml"
    p.write_text(yaml.safe_dump(data), encoding="utf-8")
    return p


def test_schema_rejects_duplicate_class_id(tmp_path):
    raw = yaml.safe_load(REGISTRY_PATH.read_text(encoding="utf-8"))
    raw["entries"].append(dict(raw["entries"][0]))
    with pytest.raises(RegistryError, match="duplicate class_id"):
        load_registry(_write_yaml(tmp_path, raw))


def test_schema_rejects_bad_action(tmp_path):
    raw = yaml.safe_load(REGISTRY_PATH.read_text(encoding="utf-8"))
    raw["entries"][0]["action"] = "ALLOW_ANYWAY"
    with pytest.raises(RegistryError, match="invalid action"):
        load_registry(_write_yaml(tmp_path, raw))


def test_schema_rejects_unknown_and_missing_fields(tmp_path):
    raw = yaml.safe_load(REGISTRY_PATH.read_text(encoding="utf-8"))
    raw["entries"][0]["extra_field"] = "nope"
    with pytest.raises(RegistryError, match="unknown"):
        load_registry(_write_yaml(tmp_path, raw))

    raw2 = yaml.safe_load(REGISTRY_PATH.read_text(encoding="utf-8"))
    del raw2["entries"][0]["owner_pr"]
    with pytest.raises(RegistryError, match="missing"):
        load_registry(_write_yaml(tmp_path, raw2))


def test_schema_rejects_bad_scope_and_date(tmp_path):
    raw = yaml.safe_load(REGISTRY_PATH.read_text(encoding="utf-8"))
    raw["entries"][0]["scope"] = "intergalactic"
    with pytest.raises(RegistryError, match="invalid scope"):
        load_registry(_write_yaml(tmp_path, raw))

    raw2 = yaml.safe_load(REGISTRY_PATH.read_text(encoding="utf-8"))
    raw2["entries"][0]["verified_date"] = "2026-13-45"
    with pytest.raises(RegistryError, match="verified_date"):
        load_registry(_write_yaml(tmp_path, raw2))
