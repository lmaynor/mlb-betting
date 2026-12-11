"""Profit boosts: grant, placement consumption, settlement payouts, push/void restores, and the OPS-164 eligibility refusals (teasers and round robins cannot be boosted)."""
import random
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa
from sqlalchemy import text

from contest import service, store
from tests._contest_engine import make_engine
from contest.odds import boosted_payout_cents, payout_cents
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.sgp import sgp_price
from contest.slips import Leg, Quote, Slip, SlipError, win_decimal

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
KICK = NOW + timedelta(hours=5)
AFTER = KICK + timedelta(hours=4)
RULES = ContestRules(sport="ncaaf")


def _world(tmp_path, rules=RULES):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'contest.db'}")
    ensure_schema(engine)
    cid = store.create_contest(engine, "bowls-2026", "Bowl Bankroll", rules, NOW)
    store.create_invite(engine, cid, "WELCOME", 10, NOW)
    games = [store.upsert_game(engine, cid, f"ev{i}", KICK + timedelta(minutes=30 * i), f"A{i}", f"H{i}", round_label="Bowl") for i in range(1, 5)]
    return engine, cid, games


@pytest.fixture
def world(tmp_path):
    return _world(tmp_path)


def join(w, user="u1", name=None):
    engine, cid, _ = w
    name = name or ("Alex" if user == "u1" else f"Player {user}")
    return store.join_contest(engine, cid, user, name, "WELCOME", NOW)


def leg(gid, market="spread", side="home", line=-3.5, price=-110, pts=0.0):
    return Leg(gid, market, side, line, price, pts)


def board(*legs, at=NOW):
    return {(g.game_id, g.market, g.side): Quote(g.line, g.price, at - timedelta(seconds=30)) for g in legs}


def place(w, user, kind, legs, stake=10_000, key="k1", now=NOW, boost=False, ticket_price=None):
    engine, cid, _ = w
    slip = Slip(kind, tuple(legs), stake, key, ticket_price=ticket_price, boost=boost)
    return store.place_bet(engine, cid, user, slip, now, board(*legs, at=now))


def balance(w, user="u1"):
    engine, cid, _ = w
    with engine.connect() as c:
        return c.execute(text("SELECT balance_cents FROM contest_entry WHERE contest_id = :c AND user_id = :u"), {"c": cid, "u": user}).scalar_one()


def boosts(w, user="u1"):
    engine, cid, _ = w
    with engine.connect() as c:
        return c.execute(text("SELECT boosts_remaining FROM contest_entry WHERE contest_id = :c AND user_id = :u"), {"c": cid, "u": user}).scalar_one()


def books_balance(w):
    assert store.reconcile(w[0], w[1]) == []


def test_join_grants_five_boosts(world):
    engine, _, _ = world
    join(world)
    assert boosts(world) == 5
    f = service.feed(engine, "bowls-2026", "u1", NOW)
    assert f["me"]["boostsRemaining"] == 5


def test_boosted_straight_win_pays_stake_plus_110_percent_profit(world):
    engine, _, g = world
    join(world)
    b = place(world, "u1", "straight", [leg(g[0])], stake=10_000, key="k1", boost=True)
    assert boosts(world) == 4
    store.settle_game(engine, g[0], 24, 14, AFTER)
    assert balance(world) == 510_000
    assert boosts(world) == 4
    with engine.connect() as c:
        row = c.execute(text("SELECT payout_cents FROM contest_bet WHERE id = :i"), {"i": b["id"]}).scalar_one()
        assert row == 20_000
    books_balance(world)


def test_boosted_parlay_settles_boosted(world):
    engine, _, g = world
    join(world)
    legs = [leg(g[0]), leg(g[1])]
    stake = 10_000
    b = place(world, "u1", "parlay", legs, stake=stake, key="p1", boost=True)
    assert boosts(world) == 4
    store.settle_game(engine, g[0], 24, 14, AFTER)
    store.settle_game(engine, g[1], 24, 14, AFTER)
    expected = boosted_payout_cents(payout_cents(stake, win_decimal("parlay", legs, RULES)), stake, 1000)
    assert balance(world) == 500_000 - stake + expected
    assert boosts(world) == 4
    with engine.connect() as c:
        assert c.execute(text("SELECT payout_cents FROM contest_bet WHERE id = :i"), {"i": b["id"]}).scalar_one() == expected
    books_balance(world)


def test_boosted_sgp_settles_boosted(world):
    engine, _, g = world
    join(world)
    t = NOW - timedelta(seconds=30)
    sgp_board = {
        (g[0], "spread", "home"): Quote(-3.5, -110, t),
        (g[0], "spread", "away"): Quote(3.5, -110, t),
        (g[0], "total", "over"): Quote(50.5, -110, t),
        (g[0], "total", "under"): Quote(50.5, -110, t),
    }
    legs = (leg(g[0], "spread", "home", -3.5, -110), leg(g[0], "total", "over", 50.5, -110))
    tp = sgp_price(legs, sgp_board, RULES)
    stake = 10_000
    b = store.place_bet(engine, world[1], "u1", Slip("sgp", legs, stake, "sgp1", ticket_price=tp, boost=True), NOW, sgp_board)
    assert boosts(world) == 4
    store.settle_game(engine, g[0], 35, 24, AFTER)
    expected = boosted_payout_cents(payout_cents(stake, win_decimal("sgp", legs, RULES, tp)), stake, 1000)
    assert balance(world) == 500_000 - stake + expected
    assert boosts(world) == 4
    with engine.connect() as c:
        assert c.execute(text("SELECT payout_cents FROM contest_bet WHERE id = :i"), {"i": b["id"]}).scalar_one() == expected
    books_balance(world)


def test_boosted_teaser_refused(world):
    engine, _, g = world
    join(world)
    legs = [leg(g[0], line=-7.5, pts=6.0), leg(g[1], line=-7.5, pts=6.0)]
    with pytest.raises(SlipError) as exc:
        place(world, "u1", "teaser", legs, stake=10_000, key="t1", boost=True)
    assert exc.value.code == "BOOST_KIND"
    assert boosts(world) == 5
    assert balance(world) == 500_000
    with engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM contest_bet")).scalar_one() == 0
    b = place(world, "u1", "teaser", legs, stake=10_000, key="t2", boost=False)
    assert b["boost_bp"] == 0
    assert boosts(world) == 5
    books_balance(world)


def test_boosted_loss_consumes_the_boost(world):
    engine, _, g = world
    join(world)
    b = place(world, "u1", "straight", [leg(g[0])], stake=10_000, key="l1", boost=True)
    store.settle_game(engine, g[0], 14, 24, AFTER)
    assert balance(world) == 490_000
    assert boosts(world) == 4
    with engine.connect() as c:
        assert c.execute(text("SELECT payout_cents FROM contest_bet WHERE id = :i"), {"i": b["id"]}).scalar_one() == 0
    books_balance(world)


def test_full_push_restores_the_boost(world):
    engine, _, g = world
    join(world)
    place(world, "u1", "straight", [leg(g[0], line=-3.0)], stake=10_000, key="push1", boost=True)
    assert boosts(world) == 4
    store.settle_game(engine, g[0], 20, 17, AFTER)
    assert balance(world) == 500_000
    assert boosts(world) == 5
    books_balance(world)


def test_void_game_restores_the_boost(world):
    engine, _, g = world
    join(world)
    place(world, "u1", "straight", [leg(g[0])], stake=10_000, key="v1", boost=True)
    assert boosts(world) == 4
    store.void_game(engine, g[0], AFTER)
    assert balance(world) == 500_000
    assert boosts(world) == 5
    books_balance(world)


def test_reduced_parlay_keeps_boost_on_reduced_payout(world):
    engine, _, g = world
    join(world)
    legs = [leg(g[0], line=-3.0), leg(g[1], line=-3.5)]
    stake = 10_000
    b = place(world, "u1", "parlay", legs, stake=stake, key="rp1", boost=True)
    assert boosts(world) == 4
    store.settle_game(engine, g[0], 20, 17, AFTER)
    store.settle_game(engine, g[1], 24, 14, AFTER)
    expected = boosted_payout_cents(payout_cents(stake, win_decimal("parlay", [legs[1]], RULES)), stake, 1000)
    assert expected == 20_000
    assert balance(world) == 500_000 - stake + expected
    assert boosts(world) == 4
    with engine.connect() as c:
        assert c.execute(text("SELECT payout_cents FROM contest_bet WHERE id = :i"), {"i": b["id"]}).scalar_one() == expected
    books_balance(world)


def test_sixth_boost_attempt_refused_and_unboosted_still_places(world):
    engine, cid, g = world
    join(world)
    g5 = store.upsert_game(engine, cid, "ev5", KICK + timedelta(minutes=150), "A5", "H5", round_label="Bowl")
    g6 = store.upsert_game(engine, cid, "ev6", KICK + timedelta(minutes=180), "A6", "H6", round_label="Bowl")
    all_games = g + [g5, g6]
    for i in range(5):
        place(world, "u1", "straight", [leg(all_games[i])], stake=10_000, key=f"b{i}", boost=True)
    assert boosts(world) == 0
    with pytest.raises(SlipError) as e:
        place(world, "u1", "straight", [leg(all_games[5])], stake=10_000, key="b5", boost=True)
    assert e.value.code == "NO_BOOSTS"
    assert boosts(world) == 0
    unboosted = place(world, "u1", "straight", [leg(all_games[5])], stake=10_000, key="u5", boost=False)
    assert unboosted["boost_bp"] == 0
    books_balance(world)


def test_price_changed_refusal_consumes_no_boost_then_replace_consumes_one(world):
    engine, cid, g = world
    join(world)
    real_leg = leg(g[0], price=-110)
    stale_leg = leg(g[0], price=120)
    with pytest.raises(SlipError) as e:
        store.place_bet(engine, cid, "u1", Slip("straight", (stale_leg,), 10_000, "pc1", boost=True), NOW, board(real_leg))
    assert e.value.code == "PRICE_CHANGED"
    assert boosts(world) == 5
    place(world, "u1", "straight", [real_leg], stake=10_000, key="pc2", boost=True)
    assert boosts(world) == 4
    books_balance(world)


def test_boosted_settlement_is_idempotent(world):
    engine, _, g = world
    join(world)
    place(world, "u1", "straight", [leg(g[0])], stake=10_000, key="id1", boost=True)
    store.settle_game(engine, g[0], 24, 14, AFTER)
    assert balance(world) == 510_000
    assert boosts(world) == 4
    store.settle_game(engine, g[0], 24, 14, AFTER)
    assert balance(world) == 510_000
    assert boosts(world) == 4
    books_balance(world)


def test_boosted_round_robin_refused(world):
    engine, cid, g = world
    join(world)
    picks = [leg(g[0]), leg(g[1]), leg(g[2])]
    with pytest.raises(SlipError) as exc:
        store.place_round_robin(engine, cid, "u1", picks, [2], 5_000, "rr1", NOW, board(*picks), boost=True)
    assert exc.value.code == "BOOST_KIND"
    assert boosts(world) == 5
    assert balance(world) == 500_000
    with engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM contest_bet")).scalar_one() == 0
    bets = store.place_round_robin(engine, cid, "u1", picks, [2], 5_000, "rr2", NOW, board(*picks), boost=False)
    assert len(bets) == 3
    assert boosts(world) == 5
    books_balance(world)


def _service_world(tmp_path):
    engine = make_engine(tmp_path)
    ensure_schema(engine)
    cid = store.create_contest(engine, "bowls-2026", "Bowl Bankroll", RULES, NOW)
    store.create_invite(engine, cid, "WELCOME", 10, NOW)
    store.join_contest(engine, cid, "u1", "Alex", "WELCOME", NOW)
    t = NOW - timedelta(seconds=30)
    gids = []
    for i in range(1, 4):
        gid = store.upsert_game(engine, cid, f"ev{i}", KICK + timedelta(minutes=30 * i), f"A{i}", f"H{i}", round_label="Bowl")
        gids.append(gid)
        pairs = {
            ("spread", "home"): Quote(-3.5, -110, t),
            ("spread", "away"): Quote(3.5, -110, t),
            ("total", "over"): Quote(52.5, -110, t),
            ("total", "under"): Quote(52.5, -110, t),
            ("ml", "home"): Quote(None, -170, t),
            ("ml", "away"): Quote(None, 145, t),
        }
        store.write_quotes(engine, gid, pairs, t)
    return engine, cid, gids


def test_boosted_round_robin_refused_at_the_service(tmp_path):
    engine, _, g = _service_world(tmp_path)
    picks = [{"gameId": gid, "market": "spread", "side": "home", "line": -3.5, "price": -110} for gid in g]
    with pytest.raises(service.RequestError) as exc:
        service.place(
            engine,
            "bowls-2026",
            "u1",
            {"kind": "round_robin", "picks": picks, "robinSizes": [2], "stakeCents": 5_000, "key": "svc-rr", "boost": True},
            NOW,
        )
    assert exc.value.code == "BOOST_KIND"
    f = service.feed(engine, "bowls-2026", "u1", NOW)
    assert f["me"]["boostsRemaining"] == 5
    assert f["myBets"] == []


def test_boosted_teaser_refused_at_the_service(tmp_path):
    engine, _, g = _service_world(tmp_path)
    picks = [{"gameId": gid, "market": "spread", "side": "home", "line": -3.5, "price": -110} for gid in g[:2]]
    with pytest.raises(service.RequestError) as exc:
        service.place(
            engine,
            "bowls-2026",
            "u1",
            {"kind": "teaser", "picks": picks, "teaserPoints": 6, "stakeCents": 10_000, "key": "svc-t", "boost": True},
            NOW,
        )
    assert exc.value.code == "BOOST_KIND"
    f = service.feed(engine, "bowls-2026", "u1", NOW)
    assert f["me"]["boostsRemaining"] == 5
    assert f["myBets"] == []


def test_random_season_ledger_invariant_with_boosted_bets(world):
    engine, cid, g = world
    rng = random.Random(11)
    users = [f"u{i}" for i in range(4)]
    for u in users:
        join(world, u, u)
    n = 0
    for u in users:
        picks = [leg(gid, side="home", line=-3.5) for gid in g[:3]]
        try:
            store.place_round_robin(engine, cid, u, picks, [2], 2_000, f"{u}-rr", NOW, board(*picks), boost=True)
        except SlipError:
            pass
    for gid in g:
        for u in users:
            for _ in range(3):
                kind = rng.choice(["straight", "parlay", "teaser"])
                others = [x for x in g if x != gid]
                if kind == "straight":
                    legs = [leg(gid, side=rng.choice(["home", "away"]), line=rng.choice([-3.5, 3.5, -7.0, 2.5]))]
                else:
                    legs = [leg(gid, line=-3.5, pts=6.0 if kind == "teaser" else 0.0),
                            leg(rng.choice(others), side="away", line=rng.choice([3.5, 7.5]), pts=6.0 if kind == "teaser" else 0.0)]
                try:
                    place(world, u, kind, legs, stake=rng.choice([2_500, 5_000, 10_000]), key=f"{u}-{n}", boost=rng.random() < 0.5)
                except SlipError:
                    pass
                n += 1
    books_balance(world)
    for gid in g:
        store.settle_game(engine, gid, rng.randint(0, 45), rng.randint(0, 45), AFTER)
    books_balance(world)
    with engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM contest_bet WHERE status = 'pending'")).scalar_one() == 0
        counts = [r[0] for r in c.execute(text("SELECT boosts_remaining FROM contest_entry WHERE contest_id = :c"), {"c": cid}).all()]
        assert all(0 <= cnt <= 5 for cnt in counts)


def test_boosted_bet_records_rate_and_quoted_figures(world):
    engine, _, g = world
    join(world)
    legs = [leg(g[0]), leg(g[1])]
    stake = 10_000
    b = place(world, "u1", "parlay", legs, stake=stake, key="q1", boost=True)
    expected_quoted = boosted_payout_cents(payout_cents(stake, win_decimal("parlay", legs, RULES)), stake, 1000)
    assert b["boost_bp"] == 1000
    assert b["boosted_payout_cents"] == expected_quoted
    f = service.feed(engine, "bowls-2026", "u1", NOW)
    assert f["me"]["boostsRemaining"] == 4
    mb = f["myBets"][0]
    assert mb["boosted"] is True
    assert mb["boostBp"] == 1000
    assert mb["toWinCents"] == expected_quoted - stake


def test_schema_migration_grants_existing_entries(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as c:
        c.execute(text("""CREATE TABLE contest (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            sport TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            starts_at TEXT,
            ends_at TEXT,
            rules_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )"""))
        c.execute(text("""CREATE TABLE contest_entry (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contest_id INTEGER NOT NULL,
            user_id TEXT NOT NULL,
            display_name TEXT NOT NULL,
            name_key TEXT NOT NULL,
            name_changes INTEGER NOT NULL DEFAULT 0,
            balance_cents BIGINT NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active',
            joined_at TEXT NOT NULL,
            eliminated_at TEXT,
            UNIQUE (contest_id, user_id),
            UNIQUE (contest_id, name_key)
        )"""))
        cid = c.execute(text("""INSERT INTO contest (slug, name, sport, status, rules_json, created_at)
                                VALUES ('old', 'Old', 'ncaaf', 'open', :r, :t) RETURNING id"""),
                        {"r": RULES.to_json(), "t": NOW.isoformat()}).scalar_one()
        c.execute(text("""INSERT INTO contest_entry (contest_id, user_id, display_name, name_key, balance_cents, status, joined_at)
                          VALUES (:c, 'u1', 'Alex', 'alex', 500000, 'active', :t)"""), {"c": cid, "t": NOW.isoformat()})

    ensure_schema(engine)
    with engine.connect() as c:
        rem = c.execute(text("SELECT boosts_remaining FROM contest_entry WHERE contest_id = :c AND user_id = 'u1'"), {"c": cid}).scalar_one()
        assert rem == 5
        bet_cols = {row[1] for row in c.execute(text("PRAGMA table_info(contest_bet)")).all()}
        assert "boost_bp" in bet_cols
        assert "boosted_payout_cents" in bet_cols

    ensure_schema(engine)
    with engine.connect() as c:
        rem2 = c.execute(text("SELECT boosts_remaining FROM contest_entry WHERE contest_id = :c AND user_id = 'u1'"), {"c": cid}).scalar_one()
        assert rem2 == 5


def test_unboosted_bets_are_untouched(world):
    engine, _, g = world
    join(world)
    legs = [leg(g[0])]
    stake = 10_000
    b = place(world, "u1", "straight", legs, stake=stake, key="ub1", boost=False)
    assert b["boost_bp"] == 0
    assert b["boosted_payout_cents"] is None
    assert boosts(world) == 5
    store.settle_game(engine, g[0], 24, 14, AFTER)
    expected = payout_cents(stake, win_decimal("straight", legs, RULES))
    assert balance(world) == 500_000 - stake + expected
    assert boosts(world) == 5
    with engine.connect() as c:
        row = c.execute(text("SELECT payout_cents, boost_bp, boosted_payout_cents FROM contest_bet WHERE id = :i"), {"i": b["id"]}).first()
        assert tuple(row) == (expected, 0, None)
    books_balance(world)
