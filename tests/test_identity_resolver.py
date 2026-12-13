"""Tests for IdentityResolver behavior, duplicate guard, quarantine, and team resolution."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from mlb_core.identity import (
    DEFAULT_DB_PATH,
    IdentityResolver,
    IdentityStore,
    MissCounter,
    ResolutionResult,
    make_canonical_player_id,
    make_canonical_team_id,
    reset_default_resolver,
    resolve_player,
    resolve_team,
)


@pytest.fixture
def seeded_resolver(tmp_path: Path):
    """Copy the seeded identity.sqlite to tmp_path so quarantine writes never mutate packaged data."""
    db_copy = tmp_path / "identity.sqlite"
    shutil.copy2(DEFAULT_DB_PATH, db_copy)
    store = IdentityStore(db_copy)
    resolver = IdentityResolver(store)
    yield resolver
    store.close()


def test_exact_registry_id_and_canonical_name_hit(seeded_resolver: IdentityResolver):
    # NHL: Connor McDavid (8478402)
    r_id = seeded_resolver.resolve_player("nhl_api", "nhl", source_player_id="8478402")
    expected_cid = make_canonical_player_id("nhl", "nhl_api", "8478402")
    assert r_id == ResolutionResult(ok=True, canonical_id=expected_cid, reason="OK", tier="REGISTRY_ID")

    r_name = seeded_resolver.resolve_player("bestbook", "nhl", raw_name="Connor McDavid")
    assert r_name == ResolutionResult(ok=True, canonical_id=expected_cid, reason="OK", tier="REGISTRY_ID")

    # NBA: LeBron James (espn 1966)
    nba_id = seeded_resolver.resolve_player("espn", "nba", source_player_id="1966")
    expected_nba = make_canonical_player_id("nba", "espn", "1966")
    assert nba_id == ResolutionResult(ok=True, canonical_id=expected_nba, reason="OK", tier="REGISTRY_ID")


def test_diminutive_scoped_hit_zachary_werenski_seeded_and_synthetic(seeded_resolver: IdentityResolver):
    # Seeded DB: Zachary Werenski -> Zach Werenski's canonical ID (NHL, CBJ)
    zach_direct = seeded_resolver.resolve_player("bestbook", "nhl", raw_name="Zach Werenski")
    assert zach_direct.ok and zach_direct.canonical_id is not None

    zachary_res = seeded_resolver.resolve_player("bestbook", "nhl", raw_name="Zachary Werenski", team_id="CBJ")
    assert zachary_res.ok
    assert zachary_res.canonical_id == zach_direct.canonical_id
    assert zachary_res.tier == "SCOPED_ALIAS"

    # Synthetic DB with NO alias_table rows: must still resolve via Tier-2 diminutives.yaml + team scope
    mem_store = IdentityStore(":memory:")
    try:
        cid = mem_store.mint_player("nhl", "nhl_api", "8478460", "Zach Werenski", team_id="tm:nhl:cbj")
        mem_res = IdentityResolver(mem_store)
        r = mem_res.resolve_player("bestbook", "nhl", raw_name="Zachary Werenski", team_id="tm:nhl:cbj")
        assert r == ResolutionResult(ok=True, canonical_id=cid, reason="OK", tier="SCOPED_ALIAS")
    finally:
        mem_store.close()


def test_sebastian_aho_ambiguity_fails_closed_and_resolves_scoped(seeded_resolver: IdentityResolver):
    unscoped = seeded_resolver.resolve_player("bestbook", "nhl", raw_name="Sebastian Aho")
    assert not unscoped.ok
    assert unscoped.canonical_id is None
    assert unscoped.reason == "AMBIGUOUS_PLAYER_MULTI_MATCH"
    assert unscoped.tier == "NONE"
    assert len(unscoped.candidates) == 2

    car = seeded_resolver.resolve_player("bestbook", "nhl", raw_name="Sebastian Aho", team_id="CAR")
    nyi = seeded_resolver.resolve_player("bestbook", "nhl", raw_name="Sebastian Aho", team_id="NYI")
    assert car.ok and nyi.ok
    assert car.canonical_id != nyi.canonical_id
    assert set(unscoped.candidates) == {car.canonical_id, nyi.canonical_id}

    # Event-level scope_team_ids also disambiguates
    scoped_event = seeded_resolver.resolve_player(
        "bestbook", "nhl", raw_name="Sebastian Aho", scope_team_ids=["tm:nhl:nyi", "tm:nhl:tbl"]
    )
    assert scoped_event.ok and scoped_event.canonical_id == nyi.canonical_id

    # scope_team_ids with neither team leaves ambiguity fail-closed
    unrelated_scope = seeded_resolver.resolve_player(
        "bestbook", "nhl", raw_name="Sebastian Aho", scope_team_ids=["tm:nhl:bos", "tm:nhl:tor"]
    )
    assert not unrelated_scope.ok
    assert unrelated_scope.reason == "AMBIGUOUS_PLAYER_MULTI_MATCH"


def test_unknown_player_quarantines_and_counts(seeded_resolver: IdentityResolver):
    before_q = len(seeded_resolver.store.quarantine_rows())
    res = seeded_resolver.resolve_player("bestbook", "nhl", raw_name="Totally Fake Skater")
    assert res == ResolutionResult(
        ok=False, canonical_id=None, reason="UNMAPPED_PLAYER_NO_CANDIDATE", tier="NONE", candidates=()
    )
    assert seeded_resolver.miss_counter["UNMAPPED_PLAYER_NO_CANDIDATE"] == 1
    q_rows = seeded_resolver.store.quarantine_rows()
    assert len(q_rows) == before_q + 1
    assert q_rows[-1].miss_bucket == "UNMAPPED_PLAYER_NO_CANDIDATE"
    assert q_rows[-1].entity_type == "player"


def test_team_mismatch_fails_closed(seeded_resolver: IdentityResolver):
    res = seeded_resolver.resolve_player("bestbook", "nhl", raw_name="Zach Werenski", team_id="BOS")
    assert res == ResolutionResult(ok=False, canonical_id=None, reason="TEAM_MISMATCH", tier="NONE", candidates=())
    assert seeded_resolver.miss_counter["TEAM_MISMATCH"] == 1
    assert seeded_resolver.store.quarantine_rows()[-1].miss_bucket == "TEAM_MISMATCH"


def test_tier1_spaced_initial_variant_key():
    store = IdentityStore(":memory:")
    try:
        cid = store.mint_player("nba", "espn", "4592691", "R.J. Hampton", team_id="tm:nba:orl")
        resolver = IdentityResolver(store)
        r = resolver.resolve_player("bestbook", "nba", raw_name="R. J. Hampton")
        assert r == ResolutionResult(ok=True, canonical_id=cid, reason="OK", tier="SCOPED_ALIAS")
    finally:
        store.close()


def test_mint_player_duplicate_guard():
    store = IdentityStore(":memory:")
    try:
        cid1 = store.mint_player(
            "nhl",
            "nhl_api",
            "8478402",
            "Connor McDavid",
            birth_date="1997-01-13",
            team_id="tm:nhl:edm",
        )
        # Guard 1: same (sport, birth_date, normalized_surname) from another league/source attaches instead of minting
        cid2 = store.mint_player(
            "nhl",
            "espn",
            "3895074",
            "Connor McDavid",
            birth_date="1997-01-13",
            source_name="espn",
            external_id="3895074",
        )
        assert cid2 == cid1
        assert len(store.players) == 1

        # Guard 2: same (sport, source_name, external_id) attaches instead of minting
        cid3 = store.mint_player(
            "nhl",
            "nhl_api",
            "8478402",
            "Connor McDavid",
            source_name="nhl_api",
            external_id="8478402",
        )
        assert cid3 == cid1
        assert len(store.players) == 1

        resolver = IdentityResolver(store)
        assert resolver.resolve_player("espn", "nhl", source_player_id="3895074").canonical_id == cid1
        assert resolver.resolve_player("nhl_api", "nhl", source_player_id="8478402").canonical_id == cid1
    finally:
        store.close()


def test_team_resolution_nfl_nhl_nba_and_unknown(seeded_resolver: IdentityResolver):
    # NFL Rams: canonical LAR -> tm:nfl:lar, nflverse LA -> tm:nfl:lar
    lar = seeded_resolver.resolve_team("kalshi", "nfl", "LAR")
    assert lar == ResolutionResult(ok=True, canonical_id="tm:nfl:lar", reason="OK", tier="TEAM_CODE")
    la_nfl = seeded_resolver.resolve_team("nflverse", "nfl", "LA")
    assert la_nfl.ok and la_nfl.canonical_id == "tm:nfl:lar"

    # NHL LA Kings: canonical LAK -> tm:nhl:lak, kalshi LA -> tm:nhl:lak
    lak = seeded_resolver.resolve_team("nhl_api", "nhl", "LAK")
    assert lak == ResolutionResult(ok=True, canonical_id=make_canonical_team_id("nhl", "LAK"), reason="OK", tier="TEAM_CODE")
    la_kalshi = seeded_resolver.resolve_team("kalshi", "nhl", "LA")
    assert la_kalshi.ok and la_kalshi.canonical_id == "tm:nhl:lak"

    # NBA bestbook alias GS -> tm:nba:gsw
    gs_bb = seeded_resolver.resolve_team("bestbook", "nba", "GS")
    assert gs_bb.ok and gs_bb.canonical_id == "tm:nba:gsw"

    # Unknown team code fails closed with quarantine + counter
    unk = seeded_resolver.resolve_team("kalshi", "nhl", "XYZ")
    assert unk == ResolutionResult(ok=False, canonical_id=None, reason="UNMAPPED_TEAM_CODE", tier="NONE", candidates=())
    assert seeded_resolver.miss_counter["UNMAPPED_TEAM_CODE"] == 1
    assert seeded_resolver.store.quarantine_rows()[-1].miss_bucket == "UNMAPPED_TEAM_CODE"


def test_module_level_lazy_default_resolver():
    reset_default_resolver()
    try:
        r_team = resolve_team("kalshi", "nhl", "LA")
        assert r_team.ok and r_team.canonical_id == "tm:nhl:lak"

        r_player = resolve_player("nhl_api", "nhl", source_player_id="8478402")
        assert r_player.ok and r_player.canonical_id == make_canonical_player_id("nhl", "nhl_api", "8478402")
    finally:
        reset_default_resolver()


def test_apostrophe_dialects_converge(seeded_resolver):
    """OPS-213 review: sources that space an apostrophe ('Ryan O Reilly',
    the box-master dialect) must resolve to the same canonical id as the
    dropped-apostrophe form ('Ryan O'Reilly') — the defect class that bit
    the Novig NHL settlement join (audit C2)."""
    dropped = seeded_resolver.resolve_player("bestbook", "nhl", raw_name="Ryan O'Reilly")
    spaced = seeded_resolver.resolve_player("bestbook", "nhl", raw_name="Ryan O Reilly")
    assert dropped.ok and spaced.ok
    assert spaced.canonical_id == dropped.canonical_id


def test_spaced_apostrophe_surname_converges(seeded_resolver):
    dropped = seeded_resolver.resolve_player("bestbook", "nhl", raw_name="Charle-Edouard D'Astous")
    spaced = seeded_resolver.resolve_player("bestbook", "nhl", raw_name="Charle Edouard D Astous")
    assert dropped.ok and spaced.ok
    assert spaced.canonical_id == dropped.canonical_id
