"""Contest snapshots (OPS-215): capture, checksum verification, restore, the pre-restore safety snapshot, the
listing, and the organiser ops. Offline, on the SQLite test engine and a local snapshot directory -- a production
restore is never exercised here."""
import json
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa
from sqlalchemy import text

from contest import service, snapshots, store
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.slips import Leg, Quote, Slip
from tests._contest_engine import make_engine

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
KICK = NOW + timedelta(hours=5)
LATER = NOW + timedelta(hours=2)
RULES = ContestRules(sport="ncaaf")


@pytest.fixture
def world(tmp_path):
    """A seeded contest: two players, one settled bet (ledger + payout), one pending bet, a flipped switch."""
    engine = make_engine(tmp_path)
    ensure_schema(engine)
    cid = store.create_contest(engine, "bowls-2026", "Bowl Bankroll", RULES, NOW)
    store.create_invite(engine, cid, "WELCOME", 10, NOW)
    g1 = store.upsert_game(engine, cid, "ev1", KICK, "A1", "H1", round_label="Bowl")
    g2 = store.upsert_game(engine, cid, "ev2", KICK + timedelta(hours=3), "A2", "H2", round_label="Bowl")
    legs = [Leg(g1, "spread", "home", -3.5, -110), Leg(g2, "spread", "home", -3.5, -110)]
    board = {(l.game_id, l.market, l.side): Quote(l.line, l.price, NOW) for l in legs}
    store.write_quotes(engine, g1, {(("spread", "home")): board[(g1, "spread", "home")]}, NOW, "espn:dk")
    store.write_quotes(engine, g2, {(("spread", "home")): board[(g2, "spread", "home")]}, NOW, "espn:dk")
    store.join_contest(engine, cid, "u1", "Alex", "WELCOME", NOW)
    store.join_contest(engine, cid, "u2", "Blake", "WELCOME", NOW)
    store.place_bet(engine, cid, "u1", Slip("straight", (legs[0],), 10_000, "k1"), NOW, board)
    store.place_bet(engine, cid, "u2", Slip("straight", (legs[1],), 5_000, "k2"), NOW, board)
    store.settle_game(engine, g1, 31, 24, NOW + timedelta(hours=4))       # u1's home -3.5 wins
    store.set_rule_switches(engine, cid, {"live_enabled": True})
    return engine, cid, (g1, g2)


@pytest.fixture
def storage(tmp_path):
    return snapshots.LocalStorage(tmp_path / "snaps")


def _capture(engine, cid):
    with engine.connect() as c:
        return snapshots._capture(c, cid)


def test_snapshot_restore_roundtrip_is_exact(world, storage):
    engine, cid, _ = world
    before = _capture(engine, cid)
    snap = snapshots.take_snapshot(engine, cid, "seeded state", NOW, "boss", storage)
    assert snap["counts"]["entries"] == 2 and snap["counts"]["bets"] == 2 and snap["counts"]["ledger"] >= 4

    # Mutate everything the snapshot owns: a new player, a new bet, a settled game, a flipped switch, an adjustment.
    store.join_contest(engine, cid, "u3", "Casey", "WELCOME", LATER)
    g2 = world[2][1]
    board = {(g2, "spread", "home"): Quote(-3.5, -110, LATER)}
    store.place_bet(engine, cid, "u3", Slip("straight", (Leg(g2, "spread", "home", -3.5, -110),), 7_500, "k3"), LATER, board)
    store.settle_game(engine, g2, 10, 40, LATER + timedelta(hours=4))
    store.set_rule_switches(engine, cid, {"live_enabled": False})
    store.adjust(engine, 1, -1_000, "test mutation", LATER)
    assert _capture(engine, cid) != before

    rep = snapshots.restore_snapshot(engine, cid, snap["snapshot_id"], LATER + timedelta(hours=5), "boss", storage)
    assert _capture(engine, cid) == before                                  # byte-level: same rows, same order
    assert rep["sections"]["entries"] == {"before": 3, "after": 2}
    assert rep["sections"]["bets"]["after"] == 2
    assert store.reconcile(engine, cid) == []                               # balances still agree with the ledger
    rules = store.contest_by_slug(engine, "bowls-2026")["rules"]
    assert rules.live_enabled is True                                       # the switch came back with the snapshot


def test_restore_creates_a_pre_restore_snapshot_of_the_mutated_state(world, storage):
    engine, cid, _ = world
    snap = snapshots.take_snapshot(engine, cid, "original", NOW, "boss", storage)
    store.adjust(engine, 1, -2_500, "drift", LATER)
    mutated = _capture(engine, cid)
    rep = snapshots.restore_snapshot(engine, cid, snap["snapshot_id"], LATER + timedelta(hours=1), "boss", storage)

    pre = snapshots.load_bundle("bowls-2026", rep["pre_restore_snapshot_id"], storage)
    assert pre["label"].startswith("pre-restore of ")
    assert pre["sections"] == mutated                                       # the rollback captured what it replaced
    listing = snapshots.list_snapshots("bowls-2026", storage)
    assert [e["snapshot_id"] for e in listing] == [snap["snapshot_id"], rep["pre_restore_snapshot_id"]]

    # and the pre-restore snapshot itself restores: the rollback is reversible
    snapshots.restore_snapshot(engine, cid, rep["pre_restore_snapshot_id"], LATER + timedelta(hours=2), "boss", storage)
    assert _capture(engine, cid) == mutated


def test_checksum_tamper_refuses_and_changes_nothing(world, storage, tmp_path):
    engine, cid, _ = world
    snap = snapshots.take_snapshot(engine, cid, "original", NOW, "boss", storage)
    path = tmp_path / "snaps" / f"{snap['snapshot_id']}.json"
    bundle = json.loads(path.read_text())
    bundle["sections"]["entries"][0]["balance_cents"] += 1                  # tamper: a balance that was never real
    path.write_text(json.dumps(bundle))

    before = _capture(engine, cid)
    with pytest.raises(store.ContestError) as e:
        snapshots.load_bundle("bowls-2026", snap["snapshot_id"], storage)
    assert e.value.code == "SNAPSHOT_CORRUPT"
    with pytest.raises(store.ContestError) as e:
        snapshots.restore_snapshot(engine, cid, snap["snapshot_id"], LATER, "boss", storage)
    assert e.value.code == "SNAPSHOT_CORRUPT"
    assert _capture(engine, cid) == before                                  # nothing written, no pre-restore taken
    assert len(snapshots.list_snapshots("bowls-2026", storage)) == 1


def test_missing_and_wrong_contest_snapshots_refuse(world, storage):
    engine, cid, _ = world
    with pytest.raises(store.ContestError) as e:
        snapshots.restore_snapshot(engine, cid, "snap-19990101T000000Z-nope", NOW, "boss", storage)
    assert e.value.code == "SNAPSHOT_NOT_FOUND"
    snap = snapshots.take_snapshot(engine, cid, "original", NOW, "boss", storage)
    other = store.create_contest(engine, "other-2026", "Other", RULES, NOW)
    with pytest.raises(store.ContestError) as e:
        snapshots.restore_snapshot(engine, other, snap["snapshot_id"], NOW, "boss",
                                   snapshots.LocalStorage(storage.root))
    assert e.value.code in ("SNAPSHOT_CORRUPT", "SNAPSHOT_WRONG_CONTEST")   # a bowls bundle never lands in another contest


def test_list_output_carries_id_label_and_counts(world, storage):
    engine, cid, _ = world
    snapshots.take_snapshot(engine, cid, "first", NOW, "boss", storage)
    snapshots.take_snapshot(engine, cid, "second", NOW + timedelta(minutes=1), "boss", storage)
    listing = snapshots.list_snapshots("bowls-2026", storage)
    assert [e["label"] for e in listing] == ["first", "second"]
    assert listing[0]["counts"]["entries"] == 2 and listing[0]["created_at"] == snapshots.iso(NOW)
    assert listing[0]["counts"]["ledger"] == listing[1]["counts"]["ledger"]


def test_register_bundle_imports_an_external_snapshot(world, storage, tmp_path):
    engine, cid, _ = world
    snap = snapshots.take_snapshot(engine, cid, "exported", NOW, "boss", storage)
    raw = (tmp_path / "snaps" / f"{snap['snapshot_id']}.json").read_bytes()

    elsewhere = snapshots.LocalStorage(tmp_path / "imported")
    entry = snapshots.register_bundle("bowls-2026", raw, elsewhere)
    assert entry["snapshot_id"] == snap["snapshot_id"] and entry["counts"]["entries"] == 2
    assert [e["snapshot_id"] for e in snapshots.list_snapshots("bowls-2026", elsewhere)] == [snap["snapshot_id"]]

    store.adjust(engine, 1, -3_000, "drift", LATER)
    snapshots.restore_snapshot(engine, cid, snap["snapshot_id"], LATER, "boss", elsewhere)
    assert store.reconcile(engine, cid) == []


def test_imported_reset_snapshot_registers_and_restores_partially(world, tmp_path):
    engine, cid, games = world
    src = {
        "snapshot_at": "2026-12-14T18:54:13.623601Z", "games_count": 48,
        "contest": {"id": cid, "slug": "bowls-2026", "status": "open", "start_bankroll_cents": 500_000,
                    "profit_boosts_per_player": 5, "live_enabled": False},
        "invites": [{"code": "bakla", "created_at": "2026-12-08T06:27:55+00:00", "max_uses": 25, "uses": 2}],
        "entries": [{"id": 9, "contest_id": cid, "user_id": "u9", "display_name": "Old Timer", "name_key": "oldtimer",
                     "name_changes": 0, "balance_cents": 493_450, "status": "active",
                     "joined_at": "2026-12-08T06:27:55+00:00", "eliminated_at": None, "boosts_remaining": 4}],
        "bets": [{"id": 9, "entry_id": 9, "kind": "straight", "stake_cents": 10_000, "payout_cents": None,
                  "status": "pending", "teaser_points": 0, "idempotency_key": "old1", "phase": "pregame",
                  "group_id": None, "ticket_price": None, "group_model": None, "boost_bp": 0,
                  "boosted_payout_cents": None, "placed_at": "2026-12-13T00:00:00+00:00", "settled_at": None}],
        "legs": [{"id": 9, "bet_id": 9, "game_id": games[0], "market": "spread", "side": "home", "line": -3.5,
                  "price": -110, "quote_fetched_at": "2026-12-13T00:00:00+00:00", "result": None, "graded_at": None}],
        "blackjack": [],
        "ledger": [{"id": 9, "entry_id": 9, "ts": "2026-12-08T06:27:55+00:00", "kind": "START",
                    "amount_cents": 500_000, "bet_id": None, "balance_after_cents": 500_000, "note": "starting bankroll"},
                   {"id": 10, "entry_id": 9, "ts": "2026-12-13T00:00:00+00:00", "kind": "STAKE",
                    "amount_cents": -10_000, "bet_id": 9, "balance_after_cents": 490_000, "note": None},
                   {"id": 11, "entry_id": 9, "ts": "2026-12-13T01:00:00+00:00", "kind": "ADJUST",
                    "amount_cents": 3_450, "bet_id": None, "balance_after_cents": 493_450, "note": "fix"}],
    }
    storage = snapshots.LocalStorage(tmp_path / "registry")
    entry = snapshots.import_reset_snapshot(json.dumps(src).encode(), storage)
    assert entry["partial"] is True and entry["counts"]["entries"] == 1 and entry["counts"]["bets"] == 1
    assert [e["snapshot_id"] for e in snapshots.list_snapshots("bowls-2026", storage)] == [entry["snapshot_id"]]

    rep = snapshots.restore_snapshot(engine, cid, entry["snapshot_id"], LATER, "boss", storage)
    assert rep["partial"] is True and "games" in rep["not_restored"] and "contest" in rep["not_restored"]
    after = _capture(engine, cid)
    assert [r["user_id"] for r in after["entries"]] == ["u9"] and after["entries"][0]["balance_cents"] == 493_450
    assert len(after["bets"]) == 1 and len(after["legs"]) == 1 and len(after["ledger"]) == 3
    assert len(after["games"]) == 2                                        # the slate was NOT the snapshot's to replace
    rules = store.contest_by_slug(engine, "bowls-2026")["rules"]
    assert rules.live_enabled is True                                       # nor were the live rules/switches


def test_organiser_ops_snapshot_and_restore(world, tmp_path, monkeypatch):
    engine, cid, _ = world
    monkeypatch.setenv("CONTEST_SNAPSHOT_DIR", str(tmp_path / "opsnaps"))
    s = service.admin_action(engine, "bowls-2026", "boss", "snapshot", {"label": "via op"}, NOW)
    snap_id = s["snapshot"]["snapshot_id"]
    assert any(e["snapshot_id"] == snap_id for e in s["snapshots"])         # the list rides the admin state
    assert s["log"][0]["action"] == "snapshot" and s["log"][0]["detail"]["snapshot_id"] == snap_id

    store.adjust(engine, 1, -4_000, "drift", LATER)
    s = service.admin_action(engine, "bowls-2026", "boss", "snapshot-restore", {"snapshotId": snap_id}, LATER)
    assert s["restore"]["snapshot_id"] == snap_id and s["restore"]["pre_restore_snapshot_id"]
    # u1: 500_000 start - 10_000 stake + 19_091 settled payout at -110; the -4_000 drift is rolled back
    assert s["entries"][0]["balance_cents"] == 509_091
    assert store.reconcile(engine, cid) == []
    assert s["log"][0]["action"] == "snapshot-restore"
