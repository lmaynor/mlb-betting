"""Falsifiable invariant tests (spec section 6 / OPS-210)."""
from __future__ import annotations

import shutil
from collections import defaultdict
from pathlib import Path

import pytest
import yaml

from ev.kalshi_props import kalshi_player_codes as ev_kalshi_player_codes
from mlb_core.data.player_names import _ALIAS_PAIRS as LEGACY_ALIAS_PAIRS
from mlb_core.data.player_names import norm_name as legacy_norm_name
from mlb_core.identity import (
    DEFAULT_DATA_DIR,
    DEFAULT_DB_PATH,
    MISS_BUCKETS,
    ConservationError,
    IdentityResolver,
    IdentityStore,
    MissCounter,
    funnel_receipt,
    kalshi_player_codes,
    norm_name,
)


@pytest.fixture
def seeded_store(tmp_path: Path):
    db_copy = tmp_path / "identity.sqlite"
    shutil.copy2(DEFAULT_DB_PATH, db_copy)
    store = IdentityStore(db_copy)
    yield store
    store.close()


def test_invariant_unique_identity_mapping(seeded_store: IdentityStore):
    # 1. No (sport, primary_league_id) shared across 2 canonical_player_ids
    rows = seeded_store.conn.execute(
        "SELECT sport, primary_league_id, COUNT(DISTINCT canonical_player_id) "
        "FROM players_master WHERE primary_league_id IS NOT NULL "
        "GROUP BY sport, primary_league_id HAVING COUNT(DISTINCT canonical_player_id) > 1"
    ).fetchall()
    assert rows == [], f"Split-brain primary_league_id found: {rows}"

    # 2. No unscoped alias_norm in alias_table mapping to >= 2 canonical_ids
    unscoped_map: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    for (sp, etype, anorm), recs in seeded_store.aliases.items():
        for rec in recs:
            if rec.team_scope_id_nullable is None:
                unscoped_map[(sp, etype, anorm)].add(rec.canonical_id)
    multi = {k: v for k, v in unscoped_map.items() if len(v) > 1}
    assert multi == {}, f"Unscoped alias_norm maps to multiple canonical IDs: {multi}"


def test_invariant_fail_closed_ambiguity(seeded_store: IdentityStore):
    resolver = IdentityResolver(seeded_store)
    for sport, ambig_name in [
        ("nhl", "Sebastian Aho"),
        ("nhl", "Elias Pettersson"),
        ("nhl", "Jeremy Langlois"),
        ("nba", "Trevon Scott"),
    ]:
        res = resolver.resolve_player("bestbook", sport, raw_name=ambig_name)
        assert not res.ok, f"Ambiguous name {ambig_name!r} ({sport}) must fail closed"
        assert res.canonical_id is None
        assert res.reason == "AMBIGUOUS_PLAYER_MULTI_MATCH"
        assert len(res.candidates) >= 2


def test_invariant_funnel_conservation_and_empty_receipt(seeded_store: IdentityStore):
    resolver = IdentityResolver(seeded_store)
    batch = [
        {"source": "bestbook", "sport": "nhl", "raw_name": "Connor McDavid", "team": "EDM"},
        {"source": "bestbook", "sport": "nhl", "raw_name": "Zachary Werenski", "team": "CBJ"},
        {"source": "bestbook", "sport": "nhl", "raw_name": "Sebastian Aho", "team": None},       # ambiguous
        {"source": "bestbook", "sport": "nhl", "raw_name": "Zach Werenski", "team": "BOS"},      # team mismatch
        {"source": "bestbook", "sport": "nhl", "raw_name": "Ghost Skater", "team": "TOR"},       # unmapped player
        {"source": "kalshi", "sport": "nhl", "raw_team": "INVALID_TEAM"},                        # unmapped team
    ]
    resolved_rows = 0
    for item in batch:
        if "raw_team" in item:
            r = resolver.resolve_team(item["source"], item["sport"], item["raw_team"])
        else:
            r = resolver.resolve_player(item["source"], item["sport"], raw_name=item["raw_name"], team_id=item["team"])
        if r.ok:
            resolved_rows += 1

    # Simulate 1 resolved row lacking a banked boxscore outcome on the consumer side
    resolved_rows -= 1
    resolver.miss_counter.increment("NO_BOXSCORE_OUTCOME_BANKED")

    receipt = funnel_receipt(len(batch), resolved_rows, resolver.miss_counter)
    assert receipt["conserved"] is True
    assert receipt["input_rows"] == len(batch)
    assert receipt["resolved_rows"] == 1
    assert receipt["total_misses"] == 5
    assert receipt["join_miss_rows"] == 4
    assert receipt["no_boxscore_rows"] == 1
    assert receipt["is_empty"] is False

    # Conservation violation must raise
    with pytest.raises(ConservationError):
        funnel_receipt(len(batch), resolved_rows + 1, resolver.miss_counter)

    # Empty-result disambiguation rule
    empty_mc = MissCounter()
    empty_mc.increment("UNMAPPED_PLAYER_NO_CANDIDATE", 3)
    empty_join = funnel_receipt(3, 0, empty_mc)
    assert empty_join["is_empty"] is True
    assert empty_join["empty_reason"] == "ALL_ROWS_FAILED_IDENTITY_JOIN"

    box_mc = MissCounter()
    box_mc.increment("NO_BOXSCORE_OUTCOME_BANKED", 3)
    empty_box = funnel_receipt(3, 0, box_mc)
    assert empty_box["is_empty"] is True
    assert empty_box["empty_reason"] == "ALL_ROWS_NO_BOXSCORE_OUTCOME_BANKED"


def test_invariant_join_miss_vs_missing_boxscore_separation():
    mc = MissCounter()
    mc.increment("UNMAPPED_TEAM_CODE", 2)
    mc.increment("UNMAPPED_PLAYER_NO_CANDIDATE", 1)
    mc.increment("NO_BOXSCORE_OUTCOME_BANKED", 4)
    mc.increment("NO_WITNESS_PANEL", 3)
    rec = funnel_receipt(15, 5, mc)
    assert set(rec["miss_buckets"].keys()) == set(MISS_BUCKETS)
    assert rec["join_miss_rows"] == 3
    assert rec["no_boxscore_rows"] == 4
    assert rec["no_witness_rows"] == 3
    assert rec["total_misses"] == 10
    assert rec["resolved_rows"] + rec["total_misses"] == rec["input_rows"]


def test_invariant_equivalence_sets(seeded_store: IdentityStore):
    # norm_name behavior identical to mlb_core.data.player_names.norm_name
    samples = [
        "Ja'Marr Chase Jr.",
        "Alex Barré-Boulet",
        "Kelly Oubre Jr.",
        "Nikola Jokić",
        "P.J. Washington III",
        "Jean-Luc Picard Sr.",
        "R.J. Hampton",
        "",
    ]
    for s in samples:
        assert norm_name(s) == legacy_norm_name(s)

    # kalshi_player_codes identical in behavior to ev.kalshi_props.kalshi_player_codes
    for disp in [
        "Shai Gilgeous-Alexander",
        "Ja'Marr Chase Jr.",
        "Amon-Ra St. Brown",
        "Gustav Nyquist",
        "Alex Barré-Boulet",
    ]:
        pn = norm_name(disp)
        assert kalshi_player_codes(pn, disp) == ev_kalshi_player_codes(pn, disp)

    # diminutives.yaml includes every pair from mlb_core.data.player_names._ALIAS_PAIRS
    dim_data = yaml.safe_load((DEFAULT_DATA_DIR / "diminutives.yaml").read_text(encoding="utf-8"))
    yaml_pairs = {(a, b) for a, b in dim_data["pairs"]}
    for a, b in LEGACY_ALIAS_PAIRS:
        assert (a, b) in yaml_pairs or (b, a) in yaml_pairs

    # Team-code equivalence sets
    resolver = IdentityResolver(seeded_store)
    for src, sp, code, expected in [
        ("kalshi", "nhl", "LA", "tm:nhl:lak"),
        ("nhl_api", "nhl", "LAK", "tm:nhl:lak"),
        ("kalshi", "nhl", "NJ", "tm:nhl:njd"),
        ("kalshi", "nhl", "SJ", "tm:nhl:sjs"),
        ("kalshi", "nhl", "TB", "tm:nhl:tbl"),
        ("bestbook", "nba", "GS", "tm:nba:gsw"),
        ("bestbook", "nba", "NY", "tm:nba:nyk"),
        ("bestbook", "nba", "NO", "tm:nba:nop"),
        ("bestbook", "nba", "SA", "tm:nba:sas"),
        ("bestbook", "nba", "UTAH", "tm:nba:uta"),
        ("bestbook", "nba", "WSH", "tm:nba:was"),
        ("nflverse", "nfl", "LA", "tm:nfl:lar"),
        ("nflverse", "nfl", "JAX", "tm:nfl:jac"),
        ("nflverse", "nfl", "WSH", "tm:nfl:was"),
        ("nflverse", "nfl", "NO", "tm:nfl:no"),
    ]:
        r = resolver.resolve_team(src, sp, code)
        assert r.ok and r.canonical_id == expected, (src, sp, code, r)


def test_invariant_relocation_date_bound_integrity(seeded_store: IdentityStore):
    resolver = IdentityResolver(seeded_store)

    # NHL ARI -> UTA valid only >= 2024-07-01
    pre = resolver.resolve_team("nhl_api", "nhl", "ARI", game_date="2023-11-15")
    assert not pre.ok and pre.reason == "UNMAPPED_TEAM_CODE"

    edge_before = resolver.resolve_team("nhl_api", "nhl", "ARI", game_date="2024-06-30")
    assert not edge_before.ok and edge_before.reason == "UNMAPPED_TEAM_CODE"

    edge_on = resolver.resolve_team("nhl_api", "nhl", "ARI", game_date="2024-07-01")
    assert edge_on.ok and edge_on.canonical_id == "tm:nhl:uta"

    post = resolver.resolve_team("nhl_api", "nhl", "ARI", game_date="2024-11-15")
    assert post.ok and post.canonical_id == "tm:nhl:uta"

    # NFL era aliases OAK/SD/STL bounded pre-2020-06-30
    assert resolver.resolve_team("nflverse", "nfl", "OAK", game_date="2019-10-01").canonical_id == "tm:nfl:lv"
    assert not resolver.resolve_team("nflverse", "nfl", "OAK", game_date="2025-10-01").ok
    assert resolver.resolve_team("nflverse", "nfl", "SD", game_date="2016-10-01").canonical_id == "tm:nfl:lac"
    assert not resolver.resolve_team("nflverse", "nfl", "SD", game_date="2025-10-01").ok
    assert resolver.resolve_team("nflverse", "nfl", "STL", game_date="2015-10-01").canonical_id == "tm:nfl:lar"
    assert not resolver.resolve_team("nflverse", "nfl", "STL", game_date="2025-10-01").ok
