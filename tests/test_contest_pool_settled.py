"""The pool feed's settlement fields: a pool row carries the settlement record's own payout and each shown
leg's graded result, so the pool tab's Settled column and dots read exactly what My Bets reads. The payout
is contest_bet.payout_cents as `store.visible_bets` reveals it (null until every leg is visible, the same
reveal rule as the stake), never a figure recomputed from prices. Offline: SQLite, hand-built ESPN events."""
from datetime import datetime, timedelta, timezone

import pytest

from tests._contest_engine import make_engine

from contest import service, store
from contest.espn import parse_event
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.sync import sync_events

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
KICK = NOW + timedelta(hours=5)
SLUG = "bowls"


def espn_event(eid, kick=KICK, spread="+5.5", state="pre", name="STATUS_SCHEDULED", completed=False, scores=(None, None)):
    odds = [{"provider": {"name": "DraftKings"}, "pointSpread": {"home": {"close": {"line": spread, "odds": "-112"}}, "away": {"close": {"line": "-5.5", "odds": "-108"}}},
             "total": {"over": {"close": {"line": "o47.5", "odds": "-108"}}, "under": {"close": {"line": "u47.5", "odds": "-112"}}},
             "moneyline": {"home": {"close": {"odds": "+185"}}, "away": {"close": {"odds": "-225"}}}}]
    comp = {"odds": odds, "competitors": [
        {"homeAway": "home", "score": scores[0], "curatedRank": {"current": 99}, "team": {"id": "2305", "abbreviation": "KU", "shortDisplayName": "Kansas"}},
        {"homeAway": "away", "score": scores[1], "curatedRank": {"current": 10}, "team": {"id": "252", "abbreviation": "BYU", "shortDisplayName": "BYU"}}]}
    return parse_event({"id": eid, "date": kick.strftime("%Y-%m-%dT%H:%MZ"), "season": {"slug": "postseason"},
                        "status": {"type": {"name": name, "state": state, "completed": completed, "detail": "Final" if completed else "x"}}, "competitions": [comp]})


def world(tmp_path, spread="+5.5"):
    engine = make_engine(tmp_path)
    ensure_schema(engine)
    cid = store.create_contest(engine, SLUG, "Bowl Bankroll", ContestRules(sport="ncaaf"), NOW)
    store.create_invite(engine, cid, "WELCOME", 5, NOW)
    sync_events(engine, cid, [espn_event("1", spread=spread), espn_event("2", kick=KICK + timedelta(hours=3), spread=spread)], NOW)
    return engine, cid


def joined(engine, user, name):
    service.join(engine, SLUG, user, {"inviteCode": "WELCOME", "displayName": name}, NOW)


def blakes_bet(engine, line=5.5):
    """Blake (u2) risks $100 on Kansas +line at -112; Alex (u1) reads it in the pool."""
    service.place(engine, SLUG, "u2", {"kind": "straight", "picks": [{"gameId": 1, "market": "spread", "side": "home", "line": line, "price": -112}], "stakeCents": 10_000, "key": "b"}, NOW)


def final(engine, cid, scores, spread="+5.5"):
    sync_events(engine, cid, [espn_event("1", spread=spread, state="post", name="STATUS_FINAL", completed=True, scores=scores)], KICK + timedelta(hours=4))
    return KICK + timedelta(hours=4)


@pytest.fixture
def w(tmp_path):
    return world(tmp_path)


def test_a_won_pool_bet_carries_the_settlement_payout_and_the_leg_result(w):
    engine, cid = w
    joined(engine, "u1", "Alex")
    joined(engine, "u2", "Blake")
    blakes_bet(engine)
    at = final(engine, cid, ("21", "20"))                       # Kansas wins outright: the +5.5 bet wins
    row = service.feed(engine, SLUG, "u1", at)["pool"][0]
    assert row["owner"] == "Blake" and row["status"] == "won"
    assert row["stakeCents"] == 10_000 and row["payoutCents"] == 18_929   # $100 back plus $89.29 won, the settlement record's figure
    assert row["legs"][0]["result"] == "win"
    # The pool figure is the same money the owner's own balance was credited.
    assert service.feed(engine, SLUG, "u2", at)["balanceCents"] == 500_000 - 10_000 + row["payoutCents"]


def test_a_lost_pool_bet_pays_zero(w):
    engine, cid = w
    joined(engine, "u1", "Alex")
    joined(engine, "u2", "Blake")
    blakes_bet(engine)
    at = final(engine, cid, ("10", "30"))                       # BYU by 20: the +5.5 bet loses
    row = service.feed(engine, SLUG, "u1", at)["pool"][0]
    assert row["status"] == "lost" and row["payoutCents"] == 0 and row["legs"][0]["result"] == "loss"
    assert service.feed(engine, SLUG, "u2", at)["balanceCents"] == 500_000 - 10_000


def test_a_pushed_pool_bet_returns_the_stake_exactly(tmp_path):
    engine, cid = world(tmp_path, spread="+6")
    joined(engine, "u1", "Alex")
    joined(engine, "u2", "Blake")
    blakes_bet(engine, line=6)
    at = final(engine, cid, ("20", "26"), spread="+6")          # BYU by exactly 6: Kansas +6 pushes
    row = service.feed(engine, SLUG, "u1", at)["pool"][0]
    assert row["status"] == "push" and row["payoutCents"] == 10_000 and row["legs"][0]["result"] == "push"


def test_an_unsettled_pool_bet_has_no_payout_and_no_leg_result(w):
    engine, _ = w
    joined(engine, "u1", "Alex")
    joined(engine, "u2", "Blake")
    blakes_bet(engine)
    before = service.feed(engine, SLUG, "u1", NOW)["pool"][0]
    assert before["legs"] == [None] and before["stakeCents"] is None and before["payoutCents"] is None   # money hidden until kickoff
    after = service.feed(engine, SLUG, "u1", KICK + timedelta(minutes=1))["pool"][0]
    assert after["status"] == "pending" and after["stakeCents"] == 10_000
    assert after["payoutCents"] is None and after["legs"][0]["result"] is None                            # revealed, but nothing settled yet
