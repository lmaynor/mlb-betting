"""Live (in-play) betting + live cash out: ESPN structured state, Kalshi live pass, slip validation, and cash out. Offline."""
import math
from datetime import datetime, timedelta, timezone

import pytest

from contest import refresh, store
from contest.cashout import CashoutRefused, cashout_offer, devig
from contest.espn import parse_event
from contest.odds import american_to_decimal, payout_cents
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.sgp import ticket_price
from contest.slips import GameInfo, Leg, Quote, Slip, SlipError, validate_slip
from contest.sync import sync_events
from tests._contest_engine import make_engine
from tests.test_contest_halftime import KALSHI
from tests.test_contest_service import KICK, espn_event

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
LIVE_AT = KICK + timedelta(minutes=75)
SLUG = "bowls"
RULES_LIVE = ContestRules(sport="ncaaf", live_enabled=True, cashout_sigmas={"spread": 13.5, "total": 13.0}, key_weights_override={0: 1.0})
RULES_OFF = ContestRules(sport="ncaaf", live_enabled=False)


def _setup(tmp_path, rules=RULES_LIVE):
    eng = make_engine(tmp_path)
    ensure_schema(eng)
    cid = store.create_contest(eng, SLUG, "Bowls", rules, NOW)
    store.create_invite(eng, cid, "INV", 10, NOW)
    store.join_contest(eng, cid, "u1", "Alice", "INV", NOW)
    return eng, cid


def _live_espn(eid="401", *, period=3, clock_s=252.0, display_clock="04:12", down=2, distance=7, yard_line=16,
               dd="2nd & 7 at EMU 16", home_score=21, away_score=14, home_name="Kansas", away_name="BYU", commence=KICK):
    return {
        "id": eid,
        "date": commence.strftime("%Y-%m-%dT%H:%MZ"),
        "season": {"slug": "postseason"},
        "status": {
            "period": period, "clock": clock_s, "displayClock": display_clock,
            "type": {"name": "STATUS_IN_PROGRESS", "state": "in", "completed": False, "detail": f"{display_clock} - Q{period}"},
        },
        "competitions": [{
            "competitors": [
                {"homeAway": "home", "score": str(home_score), "curatedRank": {"current": 99},
                 "team": {"id": "2305", "abbreviation": "KU", "shortDisplayName": home_name, "displayName": home_name}},
                {"homeAway": "away", "score": str(away_score), "curatedRank": {"current": 10},
                 "team": {"id": "252", "abbreviation": "BYU", "shortDisplayName": away_name, "displayName": away_name}},
            ],
            "situation": {
                "down": down, "distance": distance, "yardLine": yard_line,
                "downDistanceText": dd, "shortDownDistanceText": "2nd & 7",
            },
        }],
    }


def _live_board(gid, *, fetched_at=LIVE_AT - timedelta(seconds=10), source="kalshi-live", line=-3.5, home_px=-110, away_px=-110):
    return {
        (gid, "spread", "home"): Quote(line, home_px, fetched_at, source=source),
        (gid, "spread", "away"): Quote(-line, away_px, fetched_at, source=source),
    }


# 1. ESPN parse
def test_espn_parse_live_structured_state():
    raw = _live_espn(period=3, clock_s=252.0, display_clock="04:12", down=2, distance=7, yard_line=16, dd="2nd & 7 at EMU 16")
    parsed = parse_event(raw)
    assert parsed is not None
    st = parsed["state"]
    assert st["period"] == 3
    assert st["clock_s"] == 252.0
    assert st["display_clock"] == "04:12"
    assert st["down"] == 2
    assert st["distance"] == 7
    assert st["yard_line"] == 16
    assert st["field_pos"] == "EMU 16"

    # fallback to shortDownDistanceText if long lacks "at XXX nn"
    raw2 = _live_espn(dd="2nd & 7")
    raw2["competitions"][0]["situation"]["shortDownDistanceText"] = "2nd & 7 at WMU 30"
    assert parse_event(raw2)["state"]["field_pos"] == "WMU 30"


# 2. Placement, live straight + settlement + reconcile
def test_live_straight_placement_phase_and_settlement(tmp_path):
    eng, cid = _setup(tmp_path)
    sync_events(eng, cid, [parse_event(_live_espn("401", period=3, clock_s=252.0))], LIVE_AT)
    gid = store.games_of(eng, cid)[0]["id"]
    brd = _live_board(gid)
    store.write_quotes(eng, gid, {(m, s): q for (g, m, s), q in brd.items()}, LIVE_AT - timedelta(seconds=10), source="kalshi-live")
    bet = store.place_bet(eng, cid, "u1", Slip("straight", (Leg(gid, "spread", "home", -3.5, -110),), 10_000, "k1"), LIVE_AT, brd)
    assert bet["phase"] == "live"
    assert store.entry_of(eng, cid, "u1")["balance_cents"] == 490_000

    store.settle_game(eng, gid, 28, 17, LIVE_AT + timedelta(hours=1))
    assert store.bets_of(eng, cid, "u1")[0]["status"] == "won"
    expected_bal = 490_000 + payout_cents(10_000, american_to_decimal(-110))
    assert store.entry_of(eng, cid, "u1")["balance_cents"] == expected_bal
    assert store.reconcile(eng, cid) == []


# 3. The close
@pytest.mark.parametrize("period,clock_s,expected_ok", [
    (4, 121.0, True),
    (4, 120.0, False),
    (4, 119.0, False),
    (5, 600.0, False),
    (None, None, False),
])
def test_live_close_clock_and_overtime(period, clock_s, expected_ok):
    games = {1: GameInfo(KICK, "scheduled", period=period, clock_s=clock_s, is_live=True)}
    brd = _live_board(1)
    slip = Slip("straight", (Leg(1, "spread", "home", -3.5, -110),), 10_000, "k")
    if expected_ok:
        validate_slip(slip, RULES_LIVE, 500_000, 0, LIVE_AT, games, brd)
    else:
        with pytest.raises(SlipError) as e:
            validate_slip(slip, RULES_LIVE, 500_000, 0, LIVE_AT, games, brd)
        assert e.value.code == "GAME_CLOSED"


# 4. Live quote discipline
def test_live_quote_discipline():
    games = {1: GameInfo(KICK, "scheduled", period=3, clock_s=300.0, is_live=True)}
    slip = Slip("straight", (Leg(1, "spread", "home", -3.5, -110),), 10_000, "k")

    # pregame-sourced quote on live game -> NO_QUOTE
    with pytest.raises(SlipError) as e:
        validate_slip(slip, RULES_LIVE, 500_000, 0, LIVE_AT, games, _live_board(1, source="draftkings"))
    assert e.value.code == "NO_QUOTE"

    # live quote 91s old -> QUOTE_STALE
    with pytest.raises(SlipError) as e:
        validate_slip(slip, RULES_LIVE, 500_000, 0, LIVE_AT, games, _live_board(1, fetched_at=LIVE_AT - timedelta(seconds=91)))
    assert e.value.code == "QUOTE_STALE"

    # price moved -> PRICE_CHANGED with current quote in detail
    with pytest.raises(SlipError) as e:
        validate_slip(slip, RULES_LIVE, 500_000, 0, LIVE_AT, games, _live_board(1, home_px=-120))
    assert e.value.code == "PRICE_CHANGED"
    assert e.value.detail["price"] == -120 and e.value.detail["line"] == -3.5

    # off-main line on live leg at a price that is not the model alt price -> PRICE_CHANGED
    off_main = Slip("straight", (Leg(1, "spread", "home", -4.5, -105),), 10_000, "k2")
    with pytest.raises(SlipError) as e:
        validate_slip(off_main, RULES_LIVE, 500_000, 0, LIVE_AT, games, _live_board(1))
    assert e.value.code == "PRICE_CHANGED"


# 5. Kinds
def test_live_bet_kinds_and_flag():
    games = {
        1: GameInfo(KICK, "scheduled", period=3, clock_s=300.0, is_live=True),
        2: GameInfo(KICK + timedelta(hours=3), "scheduled", is_live=False),
    }
    brd = {
        **_live_board(1),
        (2, "spread", "home"): Quote(-7.0, -110, LIVE_AT - timedelta(seconds=10), source="draftkings"),
        (2, "spread", "away"): Quote(7.0, -110, LIVE_AT - timedelta(seconds=10), source="draftkings"),
        (1, "total", "over"): Quote(47.5, -110, LIVE_AT - timedelta(seconds=10), source="kalshi-live"),
        (1, "total", "under"): Quote(47.5, -110, LIVE_AT - timedelta(seconds=10), source="kalshi-live"),
    }

    # teaser with live leg -> LIVE_KIND (teasers stay pregame-only)
    teaser = Slip("teaser", (Leg(1, "spread", "home", -3.5, -110, 6.0), Leg(2, "spread", "home", -7.0, -110, 6.0)), 10_000, "t1")
    with pytest.raises(SlipError) as e:
        validate_slip(teaser, RULES_LIVE, 500_000, 0, LIVE_AT, games, brd)
    assert e.value.code == "LIVE_KIND"
    assert e.value.message == "teasers are not offered in play"

    # sgp with live legs -> accepted at the board's own ticket price (OPS-229); a moved ticket price
    # refuses PRICE_CHANGED carrying the current quote, exactly as a live grouped parlay does
    sgp_legs = (Leg(1, "spread", "home", -3.5, -110), Leg(1, "total", "over", 47.5, -110))
    tp = ticket_price(sgp_legs, brd, RULES_LIVE)
    assert tp is not None
    validate_slip(Slip("sgp", sgp_legs, 10_000, "s1", ticket_price=tp), RULES_LIVE, 500_000, 0, LIVE_AT, games, brd)
    with pytest.raises(SlipError) as e:
        validate_slip(Slip("sgp", sgp_legs, 10_000, "s2", ticket_price=tp + 25), RULES_LIVE, 500_000, 0, LIVE_AT, games, brd)
    assert e.value.code == "PRICE_CHANGED" and e.value.detail["ticket_price"] == tp

    # a 3-leg same-game group on the live game travels as a grouped parlay, accepted at its ticket price
    brd[(1, "ml", "home")] = Quote(None, -150, LIVE_AT - timedelta(seconds=10), source="kalshi-live")
    brd[(1, "ml", "away")] = Quote(None, 130, LIVE_AT - timedelta(seconds=10), source="kalshi-live")
    grp_legs = (Leg(1, "spread", "home", -3.5, -110), Leg(1, "ml", "home", None, -150), Leg(1, "total", "over", 47.5, -110))
    tp3 = ticket_price(grp_legs, brd, RULES_LIVE)
    assert tp3 is not None
    validate_slip(Slip("parlay", grp_legs, 10_000, "g3", ticket_price=tp3), RULES_LIVE, 500_000, 0, LIVE_AT, games, brd)

    # parlay with one live leg + one pregame leg -> accepted
    parlay = Slip("parlay", (Leg(1, "spread", "home", -3.5, -110), Leg(2, "spread", "home", -7.0, -110)), 10_000, "p1")
    validate_slip(parlay, RULES_LIVE, 500_000, 0, LIVE_AT, games, brd)

    # live leg while live_enabled is False -> GAME_CLOSED
    straight = Slip("straight", (Leg(1, "spread", "home", -3.5, -110),), 10_000, "st1")
    with pytest.raises(SlipError) as e:
        validate_slip(straight, RULES_OFF, 500_000, 0, LIVE_AT, games, brd)
    assert e.value.code == "GAME_CLOSED"


# 5b. Live SGP end to end: placement phase + ticket price + group model, then settlement (OPS-229)
def test_live_sgp_placement_phase_and_settlement(tmp_path):
    eng, cid = _setup(tmp_path)
    sync_events(eng, cid, [parse_event(_live_espn("401", period=3, clock_s=252.0))], LIVE_AT)
    gid = store.games_of(eng, cid)[0]["id"]
    at = LIVE_AT - timedelta(seconds=10)
    brd = {
        (gid, "spread", "home"): Quote(-3.5, -110, at, source="kalshi-live"),
        (gid, "spread", "away"): Quote(3.5, -110, at, source="kalshi-live"),
        (gid, "total", "over"): Quote(47.5, -110, at, source="kalshi-live"),
        (gid, "total", "under"): Quote(47.5, -110, at, source="kalshi-live"),
    }
    store.write_quotes(eng, gid, {(m, s): q for (g, m, s), q in brd.items()}, at, source="kalshi-live")
    legs = (Leg(gid, "spread", "home", -3.5, -110), Leg(gid, "total", "over", 47.5, -110))
    tp = ticket_price(legs, brd, RULES_LIVE)
    assert tp is not None
    bet = store.place_bet(eng, cid, "u1", Slip("sgp", legs, 10_000, "sg1", ticket_price=tp), LIVE_AT, brd)
    assert bet["kind"] == "sgp" and bet["phase"] == "live" and bet["ticket_price"] == tp
    assert bet["group_model"] is not None
    assert store.entry_of(eng, cid, "u1")["balance_cents"] == 490_000

    store.settle_game(eng, gid, 35, 24, LIVE_AT + timedelta(hours=1))   # margin 11 covers -3.5; total 59 clears 47.5
    assert store.bets_of(eng, cid, "u1")[0]["status"] == "won"
    expected_bal = 490_000 + payout_cents(10_000, american_to_decimal(tp))
    assert store.entry_of(eng, cid, "u1")["balance_cents"] == expected_bal
    assert store.reconcile(eng, cid) == []


# 6. Live pass via halftime_refresh
def test_halftime_refresh_runs_live_pass_when_enabled(tmp_path):
    def fake_http(url, params=None):
        if "espn.com" in url:
            return {"events": [_live_espn("401")]}
        if "kalshi.com" in url:
            if params and params.get("cursor"):
                return {"markets": []}
            s = (params or {}).get("series_ticker", "")
            if s == "KXNCAAFGAME":
                return {"markets": KALSHI["game"]}
            if s == "KXNCAAFSPREAD":
                return {"markets": KALSHI["spread"]}
            if s == "KXNCAAFTOTAL":
                return {"markets": KALSHI["total"]}
            return {"markets": []}
        raise AssertionError(url)

    eng, cid = _setup(tmp_path, RULES_LIVE)
    res = refresh.halftime_refresh(eng, SLUG, LIVE_AT, http=fake_http)
    gid = store.games_of(eng, cid)[0]["id"]
    assert res["live"] == {gid: 6}
    brd = store.load_board(eng, cid)
    assert brd[(gid, "spread", "home")].source == "kalshi-live"

    (tmp_path / "off").mkdir(parents=True, exist_ok=True)
    eng_off, cid_off = _setup(tmp_path / "off", RULES_OFF)
    res_off = refresh.halftime_refresh(eng_off, SLUG, LIVE_AT, http=fake_http)
    assert "live" not in res_off
    assert store.load_board(eng_off, cid_off) == {}


# 7. Cash out, live straight
def test_cashout_live_straight_math_and_single_credit(tmp_path):
    eng, cid = _setup(tmp_path)
    sync_events(eng, cid, [parse_event(_live_espn("401", period=3, clock_s=252.0))], LIVE_AT)
    gid = store.games_of(eng, cid)[0]["id"]
    brd = _live_board(gid, home_px=-110, away_px=-110)
    bet = store.place_bet(eng, cid, "u1", Slip("straight", (Leg(gid, "spread", "home", -3.5, -110),), 10_000, "k1"), LIVE_AT, brd)

    # move board to favour home (-150 / +130)
    brd2 = _live_board(gid, home_px=-150, away_px=130)
    games = {gid: GameInfo(KICK, "scheduled", period=3, clock_s=240.0, is_live=True)}
    offer = cashout_offer("straight", 10_000, [Leg(gid, "spread", "home", -3.5, -110)], brd2, RULES_LIVE, games, LIVE_AT)
    payout = payout_cents(10_000, american_to_decimal(-110))
    expected = int(math.floor(payout * devig(-150, 130) * (1 - RULES_LIVE.cashout_margin_bp / 10_000)))
    assert offer.cents == expected

    quoted = store.cashout_quote(eng, cid, "u1", [bet["id"]], LIVE_AT, brd2)
    assert quoted == expected
    out = store.cash_out(eng, cid, "u1", [bet["id"]], expected, LIVE_AT, brd2)
    assert out[0]["status"] == "cashed_out"
    assert store.entry_of(eng, cid, "u1")["balance_cents"] == 490_000 + expected
    assert store.reconcile(eng, cid) == []

    with pytest.raises(store.ContestError) as e:
        store.cash_out(eng, cid, "u1", [bet["id"]], expected, LIVE_AT, brd2)
    assert e.value.code == "NOT_PENDING"


# 8. Cash out, partially settled parlay
def test_cashout_partially_settled_parlay(tmp_path):
    eng, cid = _setup(tmp_path)
    g1_ev = espn_event("401", KICK - timedelta(hours=4))
    g2_pre = espn_event("402", KICK)
    g2_ev = parse_event(_live_espn("402", period=3, clock_s=200.0))
    sync_events(eng, cid, [g1_ev, g2_pre], KICK - timedelta(hours=5))
    g1, g2 = [g["id"] for g in store.games_of(eng, cid)]
    brd = {
        (g1, "spread", "home"): Quote(-3.5, -110, KICK - timedelta(hours=5), source="draftkings"),
        (g1, "spread", "away"): Quote(3.5, -110, KICK - timedelta(hours=5), source="draftkings"),
        (g2, "spread", "home"): Quote(-3.5, -110, KICK - timedelta(hours=5), source="draftkings"),
        (g2, "spread", "away"): Quote(3.5, -110, KICK - timedelta(hours=5), source="draftkings"),
    }
    bet = store.place_bet(eng, cid, "u1", Slip("parlay", (Leg(g1, "spread", "home", -3.5, -110), Leg(g2, "spread", "home", -3.5, -110)), 10_000, "p1"), KICK - timedelta(hours=5), brd)

    # Settle g1 as won; g2 goes live
    store.settle_game(eng, g1, 28, 10, LIVE_AT)
    sync_events(eng, cid, [g2_ev], LIVE_AT)
    live_brd = _live_board(g2, home_px=-140, away_px=120)
    games = {g1: GameInfo(KICK - timedelta(hours=4), "final"), g2: GameInfo(KICK, "scheduled", period=3, clock_s=200.0, is_live=True)}
    offer = cashout_offer("parlay", 10_000, [Leg(g1, "spread", "home", -3.5, -110), Leg(g2, "spread", "home", -3.5, -110)],
                          live_brd, RULES_LIVE, games, LIVE_AT, leg_results=("won", None))
    # The settled winner still PAYS: the payout is the full ticket payout (both legs at their held prices),
    # and only the probability drops the won leg (p = 1.0). The pre-Dec-22 code priced the payout off the
    # surviving leg alone and this test asserted that shrinkage; that was the cashout defect of Dec 22, 2026
    # (diagnosis: ~/workspace/beezy/CASHOUT-DIAGNOSIS-2026-12-22.md; ruling RUL-20261222-cashout-pricing).
    full_payout = payout_cents(10_000, american_to_decimal(-110) * american_to_decimal(-110))
    assert offer.payout_cents == full_payout
    assert offer.cents == int(math.floor(full_payout * devig(-140, 120) * (1 - RULES_LIVE.cashout_margin_bp / 10_000)))
    assert store.cashout_quote(eng, cid, "u1", [bet["id"]], LIVE_AT, live_brd) == offer.cents

    # Lost leg -> LEG_LOST from cashout_offer and store.cash_out
    with pytest.raises(CashoutRefused) as e:
        cashout_offer("parlay", 10_000, [Leg(g1, "spread", "home", -3.5, -110), Leg(g2, "spread", "home", -3.5, -110)],
                      live_brd, RULES_LIVE, games, LIVE_AT, leg_results=("lost", None))
    assert e.value.code == "LEG_LOST"

    (tmp_path / "lost").mkdir(parents=True, exist_ok=True)
    eng2, cid2 = _setup(tmp_path / "lost")
    sync_events(eng2, cid2, [g1_ev, g2_pre], KICK - timedelta(hours=5))
    ga, gb = [g["id"] for g in store.games_of(eng2, cid2)]
    brd_ab = {
        (ga, "spread", "home"): Quote(-3.5, -110, KICK - timedelta(hours=5), source="draftkings"),
        (ga, "spread", "away"): Quote(3.5, -110, KICK - timedelta(hours=5), source="draftkings"),
        (gb, "spread", "home"): Quote(-3.5, -110, KICK - timedelta(hours=5), source="draftkings"),
        (gb, "spread", "away"): Quote(3.5, -110, KICK - timedelta(hours=5), source="draftkings"),
    }
    bet_lost = store.place_bet(eng2, cid2, "u1", Slip("parlay", (Leg(ga, "spread", "home", -3.5, -110), Leg(gb, "spread", "home", -3.5, -110)), 10_000, "p_lost"), KICK - timedelta(hours=5), brd_ab)
    store.settle_game(eng2, ga, 10, 28, LIVE_AT)
    with pytest.raises(store.ContestError) as e2:
        store.cash_out(eng2, cid2, "u1", [bet_lost["id"]], 1000, LIVE_AT, _live_board(gb))
    assert e2.value.code == "NOT_PENDING"


# 9. Cash out, close
def test_cashout_live_close(tmp_path):
    eng, cid = _setup(tmp_path)
    sync_events(eng, cid, [parse_event(_live_espn("401", period=3, clock_s=200.0))], LIVE_AT)
    gid = store.games_of(eng, cid)[0]["id"]
    brd = _live_board(gid)
    bet = store.place_bet(eng, cid, "u1", Slip("straight", (Leg(gid, "spread", "home", -3.5, -110),), 10_000, "k1"), LIVE_AT, brd)
    # Move to Q4 clock_s=90
    sync_events(eng, cid, [parse_event(_live_espn("401", period=4, clock_s=90.0))], LIVE_AT)
    games = {gid: GameInfo(KICK, "scheduled", period=4, clock_s=90.0, is_live=True)}
    with pytest.raises(CashoutRefused) as e:
        cashout_offer("straight", 10_000, [Leg(gid, "spread", "home", -3.5, -110)], brd, RULES_LIVE, games, LIVE_AT)
    assert e.value.code == "GAME_CLOSED"
    with pytest.raises(CashoutRefused) as e2:
        store.cash_out(eng, cid, "u1", [bet["id"]], 9000, LIVE_AT, brd)
    assert e2.value.code == "GAME_CLOSED"


# 10. Cash out, VALUE_CHANGED on a live price
def test_cashout_live_value_changed(tmp_path):
    eng, cid = _setup(tmp_path)
    sync_events(eng, cid, [parse_event(_live_espn("401", period=3, clock_s=200.0))], LIVE_AT)
    gid = store.games_of(eng, cid)[0]["id"]
    brd = _live_board(gid, home_px=-110, away_px=-110)
    bet = store.place_bet(eng, cid, "u1", Slip("straight", (Leg(gid, "spread", "home", -3.5, -110),), 10_000, "k1"), LIVE_AT, brd)
    old_val = store.cashout_quote(eng, cid, "u1", [bet["id"]], LIVE_AT, brd)
    moved = _live_board(gid, home_px=-160, away_px=140)
    new_val = store.cashout_quote(eng, cid, "u1", [bet["id"]], LIVE_AT, moved)
    assert new_val != old_val
    with pytest.raises(CashoutRefused) as e:
        store.cash_out(eng, cid, "u1", [bet["id"]], old_val, LIVE_AT, moved)
    assert e.value.code == "VALUE_CHANGED"
    assert e.value.detail["cents"] == new_val


# 11. Cash out, round robin group with a live leg
def test_cashout_round_robin_group_with_live_leg(tmp_path):
    eng, cid = _setup(tmp_path)
    g1_ev = parse_event(_live_espn("401", period=3, clock_s=200.0))
    g2_ev = espn_event("402", KICK + timedelta(hours=3))
    g3_ev = espn_event("403", KICK + timedelta(hours=4))
    sync_events(eng, cid, [g1_ev, g2_ev, g3_ev], LIVE_AT)
    g1, g2, g3 = [g["id"] for g in store.games_of(eng, cid)]
    brd = {
        **_live_board(g1),
        (g2, "spread", "home"): Quote(-3.5, -110, LIVE_AT - timedelta(seconds=10), source="draftkings"),
        (g2, "spread", "away"): Quote(3.5, -110, LIVE_AT - timedelta(seconds=10), source="draftkings"),
        (g3, "spread", "home"): Quote(-3.5, -110, LIVE_AT - timedelta(seconds=10), source="draftkings"),
        (g3, "spread", "away"): Quote(3.5, -110, LIVE_AT - timedelta(seconds=10), source="draftkings"),
    }
    picks = [Leg(g1, "spread", "home", -3.5, -110), Leg(g2, "spread", "home", -3.5, -110), Leg(g3, "spread", "home", -3.5, -110)]
    bets = store.place_round_robin(eng, cid, "u1", picks, [2], 5_000, "rr1", LIVE_AT, brd)
    assert len(bets) == 3
    assert all(b["phase"] == "live" for b in bets[:2])
    two_ids = [bets[0]["id"], bets[1]["id"]]
    q_sum = sum(store.cashout_quote(eng, cid, "u1", [bid], LIVE_AT, brd) for bid in two_ids)
    assert store.cashout_quote(eng, cid, "u1", two_ids, LIVE_AT, brd) == q_sum
    cashed = store.cash_out(eng, cid, "u1", two_ids, q_sum, LIVE_AT, brd)
    assert len(cashed) == 2 and all(b["status"] == "cashed_out" for b in cashed)
    assert store.reconcile(eng, cid) == []
