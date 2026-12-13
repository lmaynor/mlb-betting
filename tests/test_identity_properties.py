"""Property tests (OPS-209): idempotence, perturbation invariance, adversarial collision fuzzing."""
from __future__ import annotations

import random
import shutil
from collections import Counter
from pathlib import Path

import pytest

from mlb_core.identity import (
    DEFAULT_DB_PATH,
    IdentityResolver,
    IdentityStore,
    norm_name,
)

_ACCENT_SUBS = str.maketrans({"a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú", "c": "ć", "n": "ñ"})


@pytest.fixture
def seeded_resolver(tmp_path: Path):
    db_copy = tmp_path / "identity.sqlite"
    shutil.copy2(DEFAULT_DB_PATH, db_copy)
    store = IdentityStore(db_copy)
    resolver = IdentityResolver(store)
    yield resolver
    store.close()


def test_property_idempotence_and_determinism(seeded_resolver: IdentityResolver):
    rng = random.Random(20261213)
    players = sorted(seeded_resolver.store.players.values(), key=lambda p: p.canonical_player_id)
    sample = rng.sample(players, k=min(300, len(players)))

    # Identify (sport, team_id, norm_name) collisions so expected unique players are verified
    team_name_counts = Counter()
    for p in players:
        pn = norm_name(p.canonical_name)
        teams = sorted(seeded_resolver.store.player_teams(p.canonical_player_id))
        tid = teams[0] if teams else None
        team_name_counts[(p.sport, tid, pn)] += 1

    for p in sample:
        teams = sorted(seeded_resolver.store.player_teams(p.canonical_player_id))
        tid = teams[0] if teams else None
        r1 = seeded_resolver.resolve_player("bestbook", p.sport, raw_name=p.canonical_name, team_id=tid)
        r2 = seeded_resolver.resolve_player("bestbook", p.sport, raw_name=p.canonical_name, team_id=tid)
        assert r1 == r2

        pn = norm_name(p.canonical_name)
        if team_name_counts[(p.sport, tid, pn)] == 1 and tid is not None:
            assert r1.ok and r1.canonical_id == p.canonical_player_id


def test_property_perturbation_invariance_all_seeded_players(seeded_resolver: IdentityResolver):
    """For every seeded master player with a unique (sport, team, norm_name), perturbing case,
    accents, hyphens/spaces, suffixes (Jr./III), and diminutives resolves to the SAME canonical_id
    or fails closed cleanly on a genuine team-level diminutive collision (never a wrong ID)."""
    store = seeded_resolver.store
    rng = random.Random(42)

    # Precompute unique (sport, team, norm_name) players
    team_name_counts = Counter()
    for p in store.players.values():
        pn = norm_name(p.canonical_name)
        for tid in store.player_teams(p.canonical_player_id):
            team_name_counts[(p.sport, tid, pn)] += 1

    tested = 0
    for cid, p in sorted(store.players.items()):
        teams = sorted(store.player_teams(cid))
        if not teams:
            continue
        tid = teams[0]
        pn = norm_name(p.canonical_name)
        if team_name_counts[(p.sport, tid, pn)] != 1:
            continue

        tested += 1
        variants = [
            p.canonical_name.upper(),
            p.canonical_name.lower(),
            p.canonical_name.title(),
            p.canonical_name.translate(_ACCENT_SUBS),
            p.canonical_name.replace(" ", "-") if " " in p.canonical_name else p.canonical_name,
            f"{p.canonical_name} Jr.",
            f"{p.canonical_name} III",
        ]

        toks = pn.split()
        if len(toks) >= 2:
            first, rest = toks[0], " ".join(toks[1:])
            alts = sorted(store.diminutives.get(first, ()))
            if alts:
                alt = rng.choice(alts)
                variants.append(f"{alt} {rest}")

        for v in variants:
            res = seeded_resolver.resolve_player("bestbook", p.sport, raw_name=v, team_id=tid)
            if res.ok:
                assert res.canonical_id == cid, (
                    f"Perturbation {v!r} for {p.canonical_name!r} ({cid}, {tid}) "
                    f"wrongly merged to {res.canonical_id}"
                )
            else:
                # Only permissible non-ok under diminutive perturbation is fail-closed ambiguity
                assert res.reason == "AMBIGUOUS_PLAYER_MULTI_MATCH", (p.canonical_name, v, res)

    assert tested > 3800


def test_property_adversarial_collision_fuzzing():
    """Synthetic same-name / same-surname player sets across teams: assert 0% false merges."""
    rng = random.Random(999111)
    first_names = [
        "Alex", "Alexander", "Zach", "Zachary", "Josh", "Joshua", "Nick", "Nicholas",
        "Matt", "Matthew", "Sam", "Samuel", "Ben", "Benjamin", "Jack", "Jake", "Jacob",
        "Sebastian", "Elias", "Jalen", "Jaylin",
    ]
    last_names = ["Smith", "Williams", "Aho", "Pettersson", "Hughes", "Brown", "Miller"]
    teams = ["tm:nhl:car", "tm:nhl:nyi", "tm:nhl:van", "tm:nhl:cbj", "tm:nhl:bos", "tm:nhl:edm"]

    for trial in range(25):
        store = IdentityStore(":memory:")
        resolver = IdentityResolver(store)
        try:
            roster: list[tuple[str, str, str]] = []
            for idx in range(30):
                fn = rng.choice(first_names)
                ln = rng.choice(last_names)
                full = f"{fn} {ln}"
                tid = rng.choice(teams)
                cid = store.mint_player("nhl", "nhl_api", f"{trial}_{idx}", full, team_id=tid)
                roster.append((cid, full, tid))

            # Query every player unscoped, scoped to true team, and scoped to random wrong team
            for true_cid, full, true_tid in roster:
                # 1. Scoped to true team: must NEVER return a different player's ID
                r_true = resolver.resolve_player("bestbook", "nhl", raw_name=full, team_id=true_tid)
                if r_true.ok:
                    # Any ok match with identical norm_name and team must be one of the players on that team with that name
                    matched_p = store.players[r_true.canonical_id]
                    assert norm_name(matched_p.canonical_name) == norm_name(full)
                    assert true_tid in store.player_teams(r_true.canonical_id)
                else:
                    assert r_true.reason == "AMBIGUOUS_PLAYER_MULTI_MATCH"

                # 2. Unscoped: must NEVER merge to a player with a different norm_name when exact matches exist,
                # and if ambiguous, must fail closed
                r_unscoped = resolver.resolve_player("bestbook", "nhl", raw_name=full)
                if r_unscoped.ok:
                    assert norm_name(store.players[r_unscoped.canonical_id].canonical_name) == norm_name(full)
                else:
                    assert r_unscoped.reason == "AMBIGUOUS_PLAYER_MULTI_MATCH"

                # 3. Wrong team query where NO compatible player of that surname plays on wrong_tid: must fail closed
                q_toks = norm_name(full).split()
                q_first, q_last = q_toks[0], q_toks[-1]
                other_teams = []
                for t in teams:
                    has_compat = False
                    for _, pf, pt in roster:
                        if pt != t:
                            continue
                        p_toks = norm_name(pf).split()
                        if p_toks[-1] != q_last:
                            continue
                        p_first = p_toks[0]
                        if (
                            p_first == q_first
                            or p_first in store.diminutives.get(q_first, ())
                            or (len(p_first) >= 3 and len(q_first) >= 3 and (p_first.startswith(q_first) or q_first.startswith(p_first) or p_first[:3] == q_first[:3]))
                        ):
                            has_compat = True
                            break
                    if not has_compat:
                        other_teams.append(t)
                if other_teams:
                    wrong_tid = rng.choice(other_teams)
                    r_wrong = resolver.resolve_player("bestbook", "nhl", raw_name=full, team_id=wrong_tid)
                    assert not r_wrong.ok
                    assert r_wrong.reason in ("TEAM_MISMATCH", "AMBIGUOUS_PLAYER_MULTI_MATCH")
        finally:
            store.close()
