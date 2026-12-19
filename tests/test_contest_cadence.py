"""OPS-216: the adaptive cadence (live / game-day / idle tiers from the stored slate), the engine_armed master switch,
the settlement guards, and the contest staying fully usable while dormant. Offline: ESPN is a fake http callable."""
import json
import logging
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from contest import cadence, refresh, service, store
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.sync import sync_events
from tests._contest_engine import make_engine
from tests.test_contest_service import espn_event

NOW = datetime(2026, 12, 19, 17, 0, tzinfo=timezone.utc)          # 11:00 CT, Dec 19
SLUG = "bowls"
ARMED = ContestRules(sport="ncaaf", engine_armed=True)
DORMANT = ContestRules(sport="ncaaf")                              # engine_armed defaults OFF


def _setup(tmp_path, rules=ARMED):
    engine = make_engine(tmp_path)
    ensure_schema(engine)
    cid = store.create_contest(engine, SLUG, "Bowl Bankroll", rules, NOW)
    store.create_invite(engine, cid, "WELCOME", 5, NOW)
    return engine, cid


def _game(engine, cid, eid, kick, state=None, status=None):
    gid = store.upsert_game(engine, cid, eid, kick, "BYU", "Kansas")
    if state is not None:
        store.set_game_meta(engine, gid, state=state)
    if status is not None:
        with engine.begin() as c:
            c.execute(text("UPDATE contest_game SET status = :s WHERE id = :g"), {"s": status, "g": gid})
    return gid


def _contest(engine):
    return store.contest_by_slug(engine, SLUG)


# ---------------------------------------------------------------- tiers from the slate

def test_live_tier_when_a_game_is_in_progress(tmp_path):
    engine, cid = _setup(tmp_path)
    _game(engine, cid, "1", NOW - timedelta(hours=1), state={"home_score": 7, "away_score": 3, "detail": "In play"})
    assert cadence.slate_tier(store.games_of(engine, cid), NOW) == (cadence.LIVE, "game_in_progress")


def test_live_tier_when_a_game_starts_within_15_minutes(tmp_path):
    engine, cid = _setup(tmp_path)
    _game(engine, cid, "1", NOW + timedelta(minutes=10))
    assert cadence.slate_tier(store.games_of(engine, cid), NOW) == (cadence.LIVE, "game_starts_within_15m")


def test_game_day_tier_for_a_game_later_today_ct(tmp_path):
    engine, cid = _setup(tmp_path)
    _game(engine, cid, "1", NOW + timedelta(hours=8))              # 19:00 CT today
    assert cadence.slate_tier(store.games_of(engine, cid), NOW) == (cadence.GAME_DAY, "games_today")


def test_idle_tier_when_the_next_game_is_tomorrow(tmp_path):
    engine, cid = _setup(tmp_path)
    _game(engine, cid, "1", NOW + timedelta(hours=25))             # Dec 20, noon CT
    assert cadence.slate_tier(store.games_of(engine, cid), NOW) == (cadence.IDLE, "no_games_today")


def test_a_final_game_today_does_not_hold_the_game_day_tier(tmp_path):
    engine, cid = _setup(tmp_path)
    _game(engine, cid, "1", NOW - timedelta(hours=4), status="final")
    assert cadence.slate_tier(store.games_of(engine, cid), NOW) == (cadence.IDLE, "no_games_today")


# ---------------------------------------------------------------- the switch

def test_engine_off_forces_the_idle_tier_even_with_a_game_live(tmp_path):
    # Live betting CLOSED (the DORMANT rules carry live_enabled=False): the dormant posture holds even mid-game.
    engine, cid = _setup(tmp_path, DORMANT)
    _game(engine, cid, "1", NOW - timedelta(hours=1), state={"home_score": 7, "away_score": 3})
    d = cadence.decide(engine, _contest(engine), NOW, cadence.PASS_MINUTE)
    assert (d["tier"], d["reason"], d["interval_s"]) == (cadence.IDLE, "engine_off", 600)


LIVE_OPEN = ContestRules(sport="ncaaf", live_enabled=True)         # engine_armed still OFF


def test_engine_off_yields_to_the_live_tier_while_live_betting_is_open(tmp_path):
    # The Dec 19, 2026 incident: live betting open + engine off held the minute pass at 600 s while live
    # placement enforces a 90 s quote age, so every live bet was refused QUOTE_STALE. With a game in
    # progress and live betting enabled, the slate's LIVE tier stands despite the dormant switch.
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW - timedelta(hours=1), state={"home_score": 7, "away_score": 3})
    d = cadence.decide(engine, _contest(engine), NOW, cadence.PASS_MINUTE)
    assert (d["tier"], d["reason"], d["interval_s"]) == (cadence.LIVE, "game_in_progress", 60)


def test_engine_off_yields_for_an_imminent_game_while_live_betting_is_open(tmp_path):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW + timedelta(minutes=10))
    d = cadence.decide(engine, _contest(engine), NOW, cadence.PASS_MINUTE)
    assert (d["tier"], d["reason"], d["interval_s"]) == (cadence.LIVE, "game_starts_within_15m", 60)


def test_engine_off_live_open_gate_runs_every_minute_and_holds_between(tmp_path):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW - timedelta(hours=1), state={"home_score": 7, "away_score": 3})
    c = _contest(engine)
    assert cadence.gate(engine, c, NOW, cadence.PASS_MINUTE)["due"] is True
    assert cadence.gate(engine, c, NOW + timedelta(seconds=30), cadence.PASS_MINUTE)["due"] is False
    assert cadence.gate(engine, c, NOW + timedelta(seconds=61), cadence.PASS_MINUTE)["due"] is True


def test_engine_off_live_open_stays_idle_when_nothing_is_live(tmp_path):
    # The dormant savings are the point of the switch: a game later today (no live game, none imminent)
    # does not wake the passes just because live betting is enabled.
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW + timedelta(hours=8))
    d = cadence.decide(engine, _contest(engine), NOW, cadence.PASS_MINUTE)
    assert (d["tier"], d["reason"], d["interval_s"]) == (cadence.IDLE, "engine_off", 600)


def test_engine_armed_defaults_off_and_legacy_rules_json_reads_off(tmp_path):
    assert ContestRules(sport="ncaaf").engine_armed is False
    legacy = json.loads(ContestRules(sport="ncaaf", engine_armed=True).to_json())
    del legacy["engine_armed"]                                     # a rules row written before OPS-216
    assert ContestRules.from_json(json.dumps(legacy)).engine_armed is False


def test_the_organiser_op_flips_engine_armed_and_admin_state_shows_it(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    out = service.admin_action(engine, SLUG, "organiser", "rules", {"engine_armed": True}, NOW)
    assert out["switches"]["engine_armed"] is True
    assert store.contest_by_slug(engine, SLUG)["rules"].engine_armed is True
    assert service.rules_json(store.contest_by_slug(engine, SLUG)["rules"])["engineArmed"] is True


# ---------------------------------------------------------------- the gate in the passes

def test_armed_live_tier_runs_every_minute_and_holds_between(tmp_path):
    engine, cid = _setup(tmp_path, ARMED)
    _game(engine, cid, "1", NOW - timedelta(hours=1), state={"home_score": 7, "away_score": 3})
    c = _contest(engine)
    assert cadence.gate(engine, c, NOW, cadence.PASS_MINUTE)["due"] is True
    assert cadence.gate(engine, c, NOW + timedelta(seconds=30), cadence.PASS_MINUTE)["due"] is False
    assert cadence.gate(engine, c, NOW + timedelta(seconds=61), cadence.PASS_MINUTE)["due"] is True


def test_dormant_minute_pass_fetches_once_per_10_minutes(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    calls = []

    def fake_http(url, params=None):
        calls.append(url)
        return {"events": []}

    first = refresh.halftime_refresh(engine, SLUG, NOW, http=fake_http)
    assert "skipped" not in first and len(calls) == 2              # yesterday + today
    second = refresh.halftime_refresh(engine, SLUG, NOW + timedelta(minutes=1), http=fake_http)
    assert second["skipped"] is True and second["cadence"]["tier"] == cadence.IDLE and len(calls) == 2
    third = refresh.halftime_refresh(engine, SLUG, NOW + timedelta(minutes=10), http=fake_http)
    assert "skipped" not in third and len(calls) == 4


def test_tier_change_is_logged_with_reason_and_interval(tmp_path, caplog):
    engine, cid = _setup(tmp_path, ARMED)
    _game(engine, cid, "1", NOW + timedelta(hours=8))              # game-day slate
    c = _contest(engine)
    cadence.gate(engine, c, NOW, cadence.PASS_MINUTE)              # records the game_day tier
    gid = store.games_of(engine, cid)[0]["id"]
    store.set_game_meta(engine, gid, state={"home_score": 3, "away_score": 0})
    with caplog.at_level(logging.INFO, logger="contest.cadence"):
        d = cadence.decide(engine, c, NOW + timedelta(minutes=1), cadence.PASS_MINUTE)
    assert d["tier"] == cadence.LIVE and d["tier_changed"] is True
    line = next(r.getMessage() for r in caplog.records if "tier change" in r.getMessage())
    assert "tier=live" in line and "reason=game_in_progress" in line and "interval_s=60" in line


# ---------------------------------------------------------------- settlement guards

def test_a_final_game_with_pending_bets_forces_a_pass(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    kick = NOW + timedelta(hours=5)
    sync_events(engine, cid, [espn_event("1", kick=kick)], NOW)
    gid = store.games_of(engine, cid)[0]["id"]
    service.join(engine, SLUG, "u1", {"inviteCode": "WELCOME", "displayName": "Alex"}, NOW)
    service.place(engine, SLUG, "u1", {"kind": "straight", "stakeCents": 10_000, "key": "k1",
                                       "picks": [{"gameId": gid, "market": "spread", "side": "home", "line": 5.5, "price": -112}]}, NOW)
    with engine.begin() as c:                                      # the game finaled but settlement was interrupted
        c.execute(text("UPDATE contest_game SET status = 'final', home_score = 30, away_score = 20 WHERE id = :g"), {"g": gid})
    store.record_pass(engine, cid, cadence.PASS_MINUTE, cadence.IDLE, NOW)
    d = cadence.decide(engine, _contest(engine), NOW + timedelta(minutes=1), cadence.PASS_MINUTE)
    assert d["due"] is True and d["settlement_guard"] == "final_game_has_pending_bets" and d["reason"] == "final_game_has_pending_bets"


def test_a_game_long_past_kickoff_and_never_finaled_forces_a_pass(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    _game(engine, cid, "1", NOW - timedelta(hours=7))              # kicked off 7h ago, still 'scheduled' on the stored slate
    store.record_pass(engine, cid, cadence.PASS_MINUTE, cadence.IDLE, NOW - timedelta(minutes=1))
    d = cadence.decide(engine, _contest(engine), NOW, cadence.PASS_MINUTE)
    assert d["due"] is True and d["settlement_guard"] == "game_overdue_unfinaled"


# ---------------------------------------------------------------- dormant, but fully usable

def _raw_event(eid, kick, completed=False, scores=("30", "20")):
    comp = {"odds": [], "competitors": [
        {"homeAway": "home", "score": scores[0], "curatedRank": {"current": 99}, "team": {"id": "2305", "abbreviation": "KU", "shortDisplayName": "Kansas"}},
        {"homeAway": "away", "score": scores[1], "curatedRank": {"current": 10}, "team": {"id": "252", "abbreviation": "BYU", "shortDisplayName": "BYU"}}]}
    return {"id": eid, "date": kick.strftime("%Y-%m-%dT%H:%MZ"), "season": {"slug": "postseason"},
            "status": {"type": {"name": "STATUS_FINAL" if completed else "STATUS_SCHEDULED",
                                "state": "post" if completed else "pre", "completed": completed,
                                "detail": "Final" if completed else "x"}},
            "competitions": [comp]}


def test_dormant_contest_still_places_and_settles(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    kick = NOW + timedelta(hours=5)
    sync_events(engine, cid, [espn_event("1", kick=kick)], NOW)
    gid = store.games_of(engine, cid)[0]["id"]
    service.join(engine, SLUG, "u1", {"inviteCode": "WELCOME", "displayName": "Alex"}, NOW)
    feed = service.place(engine, SLUG, "u1", {"kind": "straight", "stakeCents": 10_000, "key": "k1",
                                              "picks": [{"gameId": gid, "market": "spread", "side": "home", "line": 5.5, "price": -112}]}, NOW)
    assert feed["myBets"][0]["status"] == "pending"

    def fake_http(url, params=None):
        return {"events": [_raw_event("1", kick, completed=True)]}   # Kansas (home, +5.5) wins 30-20: the bet wins

    res = refresh.refresh(engine, SLUG, kick + timedelta(hours=4), http=fake_http)
    assert res["settled_bets"] == 1 and res["cadence"]["tier"] == cadence.IDLE and res["cadence"]["reason"] == "engine_off"
    bets = store.bets_of(engine, cid, "u1")
    assert bets[0]["status"] == "won"
