"""OPS-216: the adaptive cadence (tiers from the stored slate), the settlement guards, and the contest staying
fully usable while dormant. The tier policy is the Astra cadence ruling of Dec 19, 2026: two clocks (minute pass
and full refresh) on independent per-tier schedules, LIVE / IMMINENT / SLEEP / GAME_DAY / IDLE tiers, nominal
minute-slot gating on the 60 s tiers, engine_armed no longer a cadence input, and guard-forced passes narrowed
to settlement scope. Offline: ESPN is a fake http callable."""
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
    assert cadence.slate_tier(store.games_of(engine, cid), NOW, live_enabled=True) == (cadence.LIVE, "game_in_progress")


def test_imminent_tier_when_a_game_starts_within_15_minutes(tmp_path):
    engine, cid = _setup(tmp_path)
    _game(engine, cid, "1", NOW + timedelta(minutes=10))
    assert cadence.slate_tier(store.games_of(engine, cid), NOW, live_enabled=True) == (cadence.IMMINENT, "game_starts_within_15m")


def test_imminent_tier_when_kickoff_passed_unconfirmed(tmp_path):
    engine, cid = _setup(tmp_path)
    _game(engine, cid, "1", NOW - timedelta(minutes=20))           # kicked off 20m ago, ESPN still shows it unstarted
    assert cadence.slate_tier(store.games_of(engine, cid), NOW, live_enabled=True) == (cadence.IMMINENT, "kickoff_passed_unconfirmed")


def test_game_day_tier_for_a_game_later_today_ct(tmp_path):
    engine, cid = _setup(tmp_path)
    _game(engine, cid, "1", NOW + timedelta(hours=8))              # 19:00 CT today
    assert cadence.slate_tier(store.games_of(engine, cid), NOW, live_enabled=True) == (cadence.GAME_DAY, "games_today")


def test_game_day_tier_for_an_unfinished_game_while_live_betting_is_closed(tmp_path):
    engine, cid = _setup(tmp_path)
    _game(engine, cid, "1", NOW - timedelta(hours=1), state={"home_score": 7, "away_score": 3})
    assert cadence.slate_tier(store.games_of(engine, cid), NOW, live_enabled=False) == (cadence.GAME_DAY, "unfinished_game_live_betting_closed")


def test_idle_tier_when_the_next_game_is_tomorrow(tmp_path):
    engine, cid = _setup(tmp_path)
    _game(engine, cid, "1", NOW + timedelta(hours=25))             # Dec 20, noon CT
    assert cadence.slate_tier(store.games_of(engine, cid), NOW, live_enabled=True) == (cadence.IDLE, "no_games_today")


def test_a_final_game_today_does_not_hold_the_game_day_tier(tmp_path):
    engine, cid = _setup(tmp_path)
    _game(engine, cid, "1", NOW - timedelta(hours=4), status="final")
    assert cadence.slate_tier(store.games_of(engine, cid), NOW, live_enabled=True) == (cadence.IDLE, "no_games_today")


# ---------------------------------------------------------------- the switch (no longer a cadence input)

LIVE_OPEN = ContestRules(sport="ncaaf", live_enabled=True)         # engine_armed still OFF


def test_engine_armed_is_not_a_cadence_input(tmp_path):
    # The Astra ruling (Dec 19, 2026): engine_armed controls organiser operations, not polling. The same
    # slate earns the same decision with the switch on or off.
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW - timedelta(hours=1), state={"home_score": 7, "away_score": 3})
    off = cadence.decide(engine, _contest(engine), NOW, cadence.PASS_MINUTE)
    assert (off["tier"], off["reason"], off["interval_s"]) == (cadence.LIVE, "game_in_progress", 60)
    out = service.admin_action(engine, SLUG, "organiser", "rules", {"engine_armed": True}, NOW)
    assert out["switches"]["engine_armed"] is True
    on = cadence.decide(engine, _contest(engine), NOW, cadence.PASS_MINUTE)
    assert (on["tier"], on["reason"], on["interval_s"]) == (off["tier"], off["reason"], off["interval_s"])


def test_a_live_game_with_live_betting_closed_is_game_day_not_dormant_idle(tmp_path):
    # The Dec 19, 2026 incident's other half: engine off used to force IDLE (600 s) even mid-game. Now the
    # slate rules: a game in progress with live betting closed earns GAME_DAY on the minute clock (300 s).
    engine, cid = _setup(tmp_path, DORMANT)
    _game(engine, cid, "1", NOW - timedelta(hours=1), state={"home_score": 7, "away_score": 3})
    d = cadence.decide(engine, _contest(engine), NOW, cadence.PASS_MINUTE)
    assert (d["tier"], d["reason"], d["interval_s"]) == (cadence.GAME_DAY, "unfinished_game_live_betting_closed", 300)


def test_imminent_decision_while_live_betting_is_open(tmp_path):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW + timedelta(minutes=10))
    d = cadence.decide(engine, _contest(engine), NOW, cadence.PASS_MINUTE)
    assert (d["tier"], d["reason"], d["interval_s"]) == (cadence.IMMINENT, "game_starts_within_15m", 60)


def test_live_gate_runs_every_minute_and_holds_between(tmp_path):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW - timedelta(hours=1), state={"home_score": 7, "away_score": 3})
    c = _contest(engine)
    assert cadence.gate(engine, c, NOW, cadence.PASS_MINUTE)["due"] is True
    assert cadence.gate(engine, c, NOW + timedelta(seconds=30), cadence.PASS_MINUTE)["due"] is False
    assert cadence.gate(engine, c, NOW + timedelta(seconds=61), cadence.PASS_MINUTE)["due"] is True


def test_a_game_later_today_is_game_day_with_the_engine_off(tmp_path):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW + timedelta(hours=8))
    d = cadence.decide(engine, _contest(engine), NOW, cadence.PASS_MINUTE)
    assert (d["tier"], d["reason"], d["interval_s"]) == (cadence.GAME_DAY, "games_today", 300)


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

def test_idle_minute_pass_fetches_once_per_30_minutes(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    calls = []

    def fake_http(url, params=None):
        calls.append(url)
        return {"events": []}

    first = refresh.halftime_refresh(engine, SLUG, NOW, http=fake_http)
    assert "skipped" not in first and len(calls) == 2              # yesterday + today
    second = refresh.halftime_refresh(engine, SLUG, NOW + timedelta(minutes=10), http=fake_http)
    assert second["skipped"] is True and second["cadence"]["tier"] == cadence.IDLE and len(calls) == 2
    third = refresh.halftime_refresh(engine, SLUG, NOW + timedelta(minutes=30), http=fake_http)
    assert "skipped" not in third and len(calls) == 4


def test_tier_change_is_logged_with_reason_and_interval(tmp_path, caplog):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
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
    # a guard-forced pass is narrowed to settlement scope, on both clocks
    assert d["scope"] == "settlement"
    store.record_pass(engine, cid, cadence.PASS_REFRESH, cadence.IDLE, NOW)
    r = cadence.decide(engine, _contest(engine), NOW + timedelta(minutes=1), cadence.PASS_REFRESH)
    assert r["due"] is True and r["scope"] == "settlement"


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
    # the stored slate still shows the game unstarted 4 h after its listed kickoff: kickoff passed, start
    # unconfirmed, so the slate sits on the IMMINENT tier (the Astra ruling) while the pass settles the final
    assert res["settled_bets"] == 1 and res["cadence"]["tier"] == cadence.IMMINENT and res["cadence"]["reason"] == "kickoff_passed_unconfirmed"
    bets = store.bets_of(engine, cid, "u1")
    assert bets[0]["status"] == "won"


# ---------------------------------------------------------------- the two clocks (Astra ruling, Dec 19 2026)

def test_live_tier_clocks_minute_60_refresh_1200(tmp_path):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW - timedelta(hours=1), state={"home_score": 7, "away_score": 3})
    c = _contest(engine)
    m = cadence.decide(engine, c, NOW, cadence.PASS_MINUTE)
    r = cadence.decide(engine, c, NOW, cadence.PASS_REFRESH)
    assert (m["tier"], m["interval_s"]) == (cadence.LIVE, 60)
    assert (r["tier"], r["interval_s"]) == (cadence.LIVE, 1200)
    assert cadence.gate(engine, c, NOW, cadence.PASS_REFRESH)["due"] is True
    assert cadence.decide(engine, c, NOW + timedelta(seconds=1199), cadence.PASS_REFRESH)["due"] is False
    assert cadence.decide(engine, c, NOW + timedelta(seconds=1200), cadence.PASS_REFRESH)["due"] is True


def test_imminent_tier_clocks_minute_60_refresh_1200(tmp_path):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW + timedelta(minutes=10))
    c = _contest(engine)
    assert cadence.decide(engine, c, NOW, cadence.PASS_MINUTE)["interval_s"] == 60
    assert cadence.decide(engine, c, NOW, cadence.PASS_REFRESH)["interval_s"] == 1200


def test_game_day_tier_clocks_minute_300_refresh_3600(tmp_path):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW + timedelta(hours=8))
    c = _contest(engine)
    assert cadence.decide(engine, c, NOW, cadence.PASS_MINUTE)["interval_s"] == 300
    assert cadence.decide(engine, c, NOW, cadence.PASS_REFRESH)["interval_s"] == 3600
    assert cadence.gate(engine, c, NOW, cadence.PASS_MINUTE)["due"] is True
    assert cadence.decide(engine, c, NOW + timedelta(seconds=299), cadence.PASS_MINUTE)["due"] is False
    assert cadence.decide(engine, c, NOW + timedelta(seconds=300), cadence.PASS_MINUTE)["due"] is True
    assert cadence.gate(engine, c, NOW, cadence.PASS_REFRESH)["due"] is True
    assert cadence.decide(engine, c, NOW + timedelta(seconds=3599), cadence.PASS_REFRESH)["due"] is False
    assert cadence.decide(engine, c, NOW + timedelta(seconds=3600), cadence.PASS_REFRESH)["due"] is True


def test_idle_tier_clocks_minute_1800_refresh_21600(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    c = _contest(engine)
    assert cadence.decide(engine, c, NOW, cadence.PASS_MINUTE)["interval_s"] == 1800
    assert cadence.decide(engine, c, NOW, cadence.PASS_REFRESH)["interval_s"] == 21600
    assert cadence.gate(engine, c, NOW, cadence.PASS_MINUTE)["due"] is True
    assert cadence.decide(engine, c, NOW + timedelta(seconds=1799), cadence.PASS_MINUTE)["due"] is False
    assert cadence.decide(engine, c, NOW + timedelta(seconds=1800), cadence.PASS_MINUTE)["due"] is True
    assert cadence.gate(engine, c, NOW, cadence.PASS_REFRESH)["due"] is True
    assert cadence.decide(engine, c, NOW + timedelta(seconds=21599), cadence.PASS_REFRESH)["due"] is False
    assert cadence.decide(engine, c, NOW + timedelta(seconds=21600), cadence.PASS_REFRESH)["due"] is True


# ---------------------------------------------------------------- the nominal minute-slot gate

def test_minute_slot_gate_runs_a_tick_59s_after_the_last_start(tmp_path):
    # The ruling's case against elapsed-time gating: a pass starting at :59 leaves the next scheduler tick
    # 59 s later inside the NEXT nominal minute slot. The old start-to-start comparison skipped that tick
    # (59 < 60) and stretched the gap to ~120 s; the slot gate runs it.
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW - timedelta(hours=1), state={"home_score": 7, "away_score": 3})
    c = _contest(engine)
    t0 = NOW + timedelta(seconds=59)                               # 17:00:59 UTC
    assert cadence.gate(engine, c, t0, cadence.PASS_MINUTE)["due"] is True
    assert cadence.decide(engine, c, t0 + timedelta(seconds=59), cadence.PASS_MINUTE)["due"] is True


def test_minute_slot_gate_holds_a_second_tick_inside_the_same_slot(tmp_path):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", NOW - timedelta(hours=1), state={"home_score": 7, "away_score": 3})
    c = _contest(engine)
    assert cadence.gate(engine, c, NOW, cadence.PASS_MINUTE)["due"] is True          # 17:00:00, slot 17:00
    assert cadence.decide(engine, c, NOW + timedelta(seconds=59), cadence.PASS_MINUTE)["due"] is False
    assert cadence.decide(engine, c, NOW + timedelta(seconds=60), cadence.PASS_MINUTE)["due"] is True


# ---------------------------------------------------------------- the SLEEP tier (2-8 AM Pacific)

SLEEP_T = datetime(2026, 12, 19, 11, 0, tzinfo=timezone.utc)      # 03:00 PT / 05:00 CT, Dec 19
WAKE_T = datetime(2026, 12, 19, 16, 0, tzinfo=timezone.utc)        # 08:00 PT / 10:00 CT, Dec 19


def test_sleep_tier_holds_both_clocks(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    c = _contest(engine)
    for kind in (cadence.PASS_MINUTE, cadence.PASS_REFRESH):
        d = cadence.decide(engine, c, SLEEP_T, kind)
        assert d["tier"] == cadence.SLEEP and d["due"] is False and d["interval_s"] is None
        assert d["next_due_at"] == "2026-12-19T16:00:00+00:00"    # the 8 AM Pacific wake


def test_sleep_beats_game_day_for_a_game_later_today(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    _game(engine, cid, "1", datetime(2026, 12, 20, 1, 0, tzinfo=timezone.utc))   # 19:00 CT today
    assert cadence.slate_tier(store.games_of(engine, cid), SLEEP_T, live_enabled=False) == (cadence.SLEEP, "overnight_sleep_window")


def test_sleep_exception_a_live_game(tmp_path):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", SLEEP_T - timedelta(hours=1), state={"home_score": 7, "away_score": 3})
    d = cadence.decide(engine, _contest(engine), SLEEP_T, cadence.PASS_MINUTE)
    assert d["tier"] == cadence.LIVE and d["due"] is True


def test_sleep_exception_an_imminent_kickoff(tmp_path):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    _game(engine, cid, "1", SLEEP_T + timedelta(minutes=10))
    assert cadence.slate_tier(store.games_of(engine, cid), SLEEP_T, live_enabled=True) == (cadence.IMMINENT, "game_starts_within_15m")


def test_sleep_exception_a_settlement_guard_runs_narrowed(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    kick = SLEEP_T + timedelta(hours=5)
    sync_events(engine, cid, [espn_event("1", kick=kick)], SLEEP_T)
    gid = store.games_of(engine, cid)[0]["id"]
    service.join(engine, SLUG, "u1", {"inviteCode": "WELCOME", "displayName": "Alex"}, SLEEP_T)
    service.place(engine, SLUG, "u1", {"kind": "straight", "stakeCents": 10_000, "key": "k1",
                                       "picks": [{"gameId": gid, "market": "spread", "side": "home", "line": 5.5, "price": -112}]}, SLEEP_T)
    with engine.begin() as c:
        c.execute(text("UPDATE contest_game SET status = 'final', home_score = 30, away_score = 20 WHERE id = :g"), {"g": gid})
    d = cadence.decide(engine, _contest(engine), SLEEP_T + timedelta(minutes=1), cadence.PASS_MINUTE)
    assert d["tier"] == cadence.SLEEP and d["due"] is True and d["scope"] == "settlement"
    assert d["settlement_guard"] == "final_game_has_pending_bets"


def test_wake_from_sleep_makes_both_clocks_due(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    c = _contest(engine)
    just_before_wake = WAKE_T - timedelta(minutes=1)
    store.record_pass(engine, cid, cadence.PASS_MINUTE, cadence.SLEEP, just_before_wake)
    store.record_pass(engine, cid, cadence.PASS_REFRESH, cadence.SLEEP, just_before_wake)
    for kind in (cadence.PASS_MINUTE, cadence.PASS_REFRESH):
        d = cadence.decide(engine, c, WAKE_T, kind)
        # 60 s after the last recorded run, far inside either IDLE interval: due only because the slate woke
        assert d["tier"] == cadence.IDLE and d["woke_from_sleep"] is True and d["due"] is True


def test_no_sleep_outside_the_window(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    c = _contest(engine)
    before = datetime(2026, 12, 19, 9, 59, tzinfo=timezone.utc)  # 01:59 PT
    assert cadence.decide(engine, c, before, cadence.PASS_MINUTE)["tier"] == cadence.IDLE


# ---------------------------------------------------------------- a guard-forced pass pulls no prices

def test_a_guard_forced_minute_pass_settles_without_price_pulls(tmp_path):
    engine, cid = _setup(tmp_path, DORMANT)
    kick = NOW + timedelta(hours=5)
    sync_events(engine, cid, [espn_event("1", kick=kick)], NOW)
    gid = store.games_of(engine, cid)[0]["id"]
    service.join(engine, SLUG, "u1", {"inviteCode": "WELCOME", "displayName": "Alex"}, NOW)
    service.place(engine, SLUG, "u1", {"kind": "straight", "stakeCents": 10_000, "key": "k1",
                                       "picks": [{"gameId": gid, "market": "spread", "side": "home", "line": 5.5, "price": -112}]}, NOW)
    with engine.begin() as c:
        c.execute(text("UPDATE contest_game SET status = 'final', home_score = 30, away_score = 20 WHERE id = :g"), {"g": gid})
    store.record_pass(engine, cid, cadence.PASS_MINUTE, cadence.IDLE, NOW)   # the tier clock itself is not due
    calls = []

    def fake_http(url, params=None):
        calls.append(url)
        return {"events": [_raw_event("1", kick, completed=True)]}

    res = refresh.halftime_refresh(engine, SLUG, NOW + timedelta(minutes=1), http=fake_http)
    assert res["cadence"]["scope"] == "settlement" and res["prices"] == {"skipped": "settlement_scope"}
    assert res["settled_bets"] == 1 and store.bets_of(engine, cid, "u1")[0]["status"] == "won"
    assert calls and all("espn" in u for u in calls)               # ESPN only: no Kalshi or BestBook fetch


# ---------------------------------------------------------------- the 80 s availability cutoff

from contest.cashout import CashoutRefused, cashout_offer          # noqa: E402
from contest.espn import parse_event                              # noqa: E402
from contest.slips import GameInfo, Leg, Quote, Slip, SlipError, validate_slip  # noqa: E402
from tests.test_contest_live import LIVE_AT, _live_board, _live_espn  # noqa: E402
from tests.test_contest_service import KICK, espn_event            # noqa: E402

CUTOFF_RULES = ContestRules(sport="ncaaf", live_enabled=True)
_LIVE_GAMES = {1: GameInfo(KICK, "scheduled", period=3, clock_s=300.0, is_live=True)}
_LIVE_SLIP = Slip("straight", (Leg(1, "spread", "home", -3.5, -110),), 10_000, "k")


def test_live_quote_at_79s_still_places():
    validate_slip(_LIVE_SLIP, CUTOFF_RULES, 500_000, 0, LIVE_AT, _LIVE_GAMES,
                  _live_board(1, fetched_at=LIVE_AT - timedelta(seconds=79)))


def test_live_quote_in_the_cutoff_band_is_unavailable_not_stale():
    for age in (80, 85, 90):
        with pytest.raises(SlipError) as e:
            validate_slip(_LIVE_SLIP, CUTOFF_RULES, 500_000, 0, LIVE_AT, _LIVE_GAMES,
                          _live_board(1, fetched_at=LIVE_AT - timedelta(seconds=age)))
        assert e.value.code == "QUOTE_UNAVAILABLE", age


def test_live_quote_past_90s_still_hits_the_stale_backstop():
    with pytest.raises(SlipError) as e:
        validate_slip(_LIVE_SLIP, CUTOFF_RULES, 500_000, 0, LIVE_AT, _LIVE_GAMES,
                      _live_board(1, fetched_at=LIVE_AT - timedelta(seconds=91)))
    assert e.value.code == "QUOTE_STALE"


def test_cashout_suspends_in_the_cutoff_band():
    legs = [Leg(1, "spread", "home", -3.5, -110)]
    offer = cashout_offer("straight", 10_000, legs, _live_board(1, fetched_at=LIVE_AT - timedelta(seconds=79)),
                          CUTOFF_RULES, _LIVE_GAMES, LIVE_AT)
    assert offer.cents >= 0
    with pytest.raises(CashoutRefused) as e:
        cashout_offer("straight", 10_000, legs, _live_board(1, fetched_at=LIVE_AT - timedelta(seconds=85)),
                      CUTOFF_RULES, _LIVE_GAMES, LIVE_AT)
    assert e.value.code == "QUOTE_UNAVAILABLE"


def test_the_board_hides_a_live_market_once_its_quote_reaches_the_cutoff(tmp_path):
    engine, cid = _setup(tmp_path, LIVE_OPEN)
    sync_events(engine, cid, [espn_event("401")], NOW)
    sync_events(engine, cid, [parse_event(_live_espn("401"))], LIVE_AT)
    gid = store.games_of(engine, cid)[0]["id"]
    fresh = {("spread", "home"): Quote(-3.5, -110, LIVE_AT), ("spread", "away"): Quote(3.5, -110, LIVE_AT)}
    store.write_quotes(engine, gid, fresh, LIVE_AT - timedelta(seconds=30), source="bestbook-live")
    assert service.games_json(engine, cid, LIVE_AT)[0]["spread"] is not None
    store.write_quotes(engine, gid, fresh, LIVE_AT - timedelta(seconds=85), source="bestbook-live")
    assert service.games_json(engine, cid, LIVE_AT)[0]["spread"] is None
