"""OPS-161: SGPx as a first-class bet kind."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa

from tests._contest_engine import make_engine

from contest import service, store
from contest.cashout import CashoutRefused, cashout_offer
from contest.odds import american_to_decimal, boosted_payout_cents, payout_cents
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.service import RequestError
from contest.sgp import build_group_model, derive_kind, ticket_price
from contest.slips import GameInfo, Leg, Quote, Slip, SlipError, validate_slip, win_decimal

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
KICK = NOW + timedelta(hours=5)
AFTER = KICK + timedelta(hours=4)
R = ContestRules(sport="ncaaf")


def _leg(gid: int, market: str = "spread", side: str = "home", line: float | None = -10.5, price: int = -110) -> Leg:
    return Leg(gid, market, side, line, price)


def _setup_world(tmp_path, rules: ContestRules = R, n_games: int = 3):
    engine = make_engine(tmp_path)
    ensure_schema(engine)
    cid = store.create_contest(engine, "ops161", "OPS-161", rules, NOW)
    store.create_invite(engine, cid, "INV1", 5, NOW)
    store.join_contest(engine, cid, "u1", "Alex", "INV1", NOW)
    t = NOW - timedelta(seconds=30)
    quotes = []
    board = {}
    gids = []
    for i in range(1, n_games + 1):
        gid = store.upsert_game(engine, cid, f"ev-{i}", KICK, f"Away{i}", f"Home{i}", round_label=f"Bowl {i}")
        gids.append(gid)
        pairs = [
            (gid, "spread", "home", -10.5, -110),
            (gid, "spread", "away", 10.5, -110),
            (gid, "total", "over", 52.5, -110),
            (gid, "total", "under", 52.5, -110),
            (gid, "ml", "home", None, -380),
            (gid, "ml", "away", None, 300),
        ]
        game_quotes = {}
        for _, m, s, l, p in pairs:
            q = Quote(l, p, t)
            game_quotes[(m, s)] = q
            board[(gid, m, s)] = q
        store.write_quotes(engine, gid, game_quotes, t)
    return engine, cid, gids, board


def _pick_dict(leg: Leg) -> dict:
    return {"gameId": leg.game_id, "market": leg.market, "side": leg.side, "line": leg.line, "price": leg.price}


def test_derive_kind_table():
    assert derive_kind([_leg(101, "spread", "home", -10.5)]) == "straight"
    assert derive_kind([_leg(101, "spread", "home", -10.5), _leg(101, "total", "over", 52.5)]) == "sgp"
    assert derive_kind([_leg(101, "ml", "home", None, -380), _leg(101, "total", "over", 52.5)]) == "sgp"
    assert derive_kind([
        _leg(101, "spread", "home", -10.5),
        _leg(101, "ml", "home", None, -380),
        _leg(101, "total", "over", 52.5),
    ]) == "parlay"
    assert derive_kind([_leg(101, "spread", "home", -10.5), _leg(101, "ml", "home", None, -380)]) == "parlay"
    assert derive_kind([
        _leg(101, "spread", "home", -10.5),
        _leg(102, "total", "over", 52.5),
        _leg(103, "ml", "away", None, 300),
    ]) == "parlay"

    # 2+1
    assert derive_kind([
        _leg(101, "spread", "home", -10.5),
        _leg(101, "total", "over", 52.5),
        _leg(102, "ml", "away", None, 300),
    ]) == "sgpx"
    # 2+2
    assert derive_kind([
        _leg(101, "spread", "home", -10.5),
        _leg(101, "total", "over", 52.5),
        _leg(102, "spread", "away", 10.5),
        _leg(102, "total", "under", 52.5),
    ]) == "sgpx"
    # 3+1
    assert derive_kind([
        _leg(101, "spread", "home", -10.5),
        _leg(101, "ml", "home", None, -380),
        _leg(101, "total", "over", 52.5),
        _leg(102, "ml", "away", None, 300),
    ]) == "sgpx"
    # 3+2+1
    assert derive_kind([
        _leg(101, "spread", "home", -10.5),
        _leg(101, "ml", "home", None, -380),
        _leg(101, "total", "over", 52.5),
        _leg(102, "spread", "away", 10.5),
        _leg(102, "total", "under", 52.5),
        _leg(103, "ml", "home", None, -380),
    ]) == "sgpx"


def test_sgpx_service_placement_and_storage(tmp_path):
    engine, cid, gids, board = _setup_world(tmp_path)
    legs = (
        _leg(gids[0], "spread", "home", -10.5, -110),
        _leg(gids[0], "total", "over", 52.5, -110),
        _leg(gids[1], "ml", "away", None, 300),
    )
    tp = ticket_price(legs, board, R)
    assert tp is not None

    feed = service.place(
        engine,
        "ops161",
        "u1",
        {
            "kind": "sgpx",
            "picks": [_pick_dict(l) for l in legs],
            "stakeCents": 10_000,
            "key": "sgpx-1",
            "ticketPrice": tp,
        },
        NOW,
    )
    assert len(feed["myBets"]) == 1
    assert feed["myBets"][0]["kind"] == "sgpx"

    with engine.begin() as c:
        row = c.execute(sa.text("SELECT kind, ticket_price, group_model FROM contest_bet")).one()
    assert row[0] == "sgpx"
    assert int(row[1]) == tp
    assert row[2] is not None and json.loads(row[2])[0]["game_id"] == gids[0]


def test_sgpx_shape_and_toggle_refusals(tmp_path):
    engine, cid, gids, board = _setup_world(tmp_path)
    games = {gid: GameInfo(KICK, "scheduled") for gid in gids}

    one_game = (
        _leg(gids[0], "spread", "home", -10.5, -110),
        _leg(gids[0], "total", "over", 52.5, -110),
    )
    with pytest.raises(SlipError) as e_one:
        validate_slip(Slip("sgpx", one_game, 10_000, "bad-1", ticket_price=255), R, 500_000, 0, NOW, games, board)
    assert e_one.value.code == "SGPX_SHAPE"

    no_repeat = (
        _leg(gids[0], "spread", "home", -10.5, -110),
        _leg(gids[1], "total", "over", 52.5, -110),
        _leg(gids[2], "ml", "away", None, 300),
    )
    with pytest.raises(SlipError) as e_norep:
        validate_slip(Slip("sgpx", no_repeat, 10_000, "bad-2", ticket_price=500), R, 500_000, 0, NOW, games, board)
    assert e_norep.value.code == "SGPX_SHAPE"

    rules_off = ContestRules(sport="ncaaf", sgp_enabled=False)
    valid_sgpx = (
        _leg(gids[0], "spread", "home", -10.5, -110),
        _leg(gids[0], "total", "over", 52.5, -110),
        _leg(gids[1], "ml", "away", None, 300),
    )
    with pytest.raises(SlipError) as e_off:
        validate_slip(Slip("sgpx", valid_sgpx, 10_000, "bad-3", ticket_price=500), rules_off, 500_000, 0, NOW, games, board)
    assert e_off.value.code == "SGP_OFF"


def test_sgpx_settlement_push_reprice_and_full_win(tmp_path):
    engine, cid, gids, board = _setup_world(tmp_path)
    t = NOW - timedelta(seconds=30)
    board[(gids[0], "spread", "home")] = Quote(-7.0, -110, t)
    board[(gids[0], "spread", "away")] = Quote(7.0, -110, t)
    store.write_quotes(
        engine,
        gids[0],
        {(m, s): q for (g, m, s), q in board.items() if g == gids[0]},
        t,
    )

    # Bet 1: 3+1 SGPx where spread pushes -> reprices from stored group_model
    legs_push = (
        _leg(gids[0], "spread", "home", -7.0, -110),
        _leg(gids[0], "ml", "home", None, -380),
        _leg(gids[0], "total", "over", 52.5, -110),
        _leg(gids[1], "ml", "away", None, 300),
    )
    tp_push = ticket_price(legs_push, board, R)
    assert tp_push is not None
    bet_push = store.place_bet(engine, cid, "u1", Slip("sgpx", legs_push, 10_000, "sgpx-push", ticket_price=tp_push), NOW, board)
    gm_push = json.loads(bet_push["group_model"])

    # Bet 2: 2+1 SGPx where all legs win -> pays stored ticket_price
    legs_win = (
        _leg(gids[0], "ml", "home", None, -380),
        _leg(gids[0], "total", "over", 52.5, -110),
        _leg(gids[1], "ml", "away", None, 300),
    )
    tp_win = ticket_price(legs_win, board, R)
    assert tp_win is not None
    bet_win = store.place_bet(engine, cid, "u1", Slip("sgpx", legs_win, 10_000, "sgpx-win", ticket_price=tp_win), NOW, board)

    # Game 0: 35-28 (home by 7 -> spread PUSH, ml WIN, total 63 > 52.5 -> over WIN)
    store.settle_game(engine, gids[0], 35, 28, AFTER)
    # Game 1: 14-21 (away wins -> away ml WIN)
    store.settle_game(engine, gids[1], 14, 21, AFTER)

    with engine.begin() as c:
        row_push = c.execute(sa.text("SELECT status, payout_cents FROM contest_bet WHERE id = :i"), {"i": bet_push["id"]}).one()
        row_win = c.execute(sa.text("SELECT status, payout_cents FROM contest_bet WHERE id = :i"), {"i": bet_win["id"]}).one()

    assert row_push[0] == "won"
    survivors = (legs_push[1], legs_push[2], legs_push[3])
    expected_push = payout_cents(10_000, win_decimal("parlay", survivors, R, group_model=gm_push))
    assert int(row_push[1]) == expected_push

    assert row_win[0] == "won"
    assert int(row_win[1]) == payout_cents(10_000, american_to_decimal(tp_win))


def test_sgpx_cashes_out_end_to_end(tmp_path):
    engine, cid, gids, board = _setup_world(tmp_path)
    legs = (
        _leg(gids[0], "spread", "home", -10.5, -110),
        _leg(gids[0], "total", "over", 52.5, -110),
        _leg(gids[1], "ml", "away", None, 300),
    )
    tp = ticket_price(legs, board, R)
    assert tp is not None
    bet = store.place_bet(engine, cid, "u1", Slip("sgpx", legs, 10_000, "sgpx-co", ticket_price=tp), NOW, board)
    games = {gid: GameInfo(KICK, "scheduled") for gid in gids}

    o = cashout_offer("sgpx", 10_000, legs, board, R, games, NOW, ticket_price=tp,
                      group_model=build_group_model(legs, board, R))
    assert o.cents > 0

    quote = store.cashout_quote(engine, cid, "u1", [bet["id"]], NOW, board)
    assert quote == o.cents                                # the store prices it from the stored ticket price + group model
    out = store.cash_out(engine, cid, "u1", [bet["id"]], quote, NOW, board)
    assert out[0]["status"] == "cashed_out" and out[0]["payout_cents"] == quote


def test_sgpx_boost_placement_and_settlement(tmp_path):
    engine, cid, gids, board = _setup_world(tmp_path)
    legs = (
        _leg(gids[0], "spread", "home", -10.5, -110),
        _leg(gids[0], "total", "over", 52.5, -110),
        _leg(gids[1], "ml", "away", None, 300),
    )
    tp = ticket_price(legs, board, R)
    assert tp is not None
    stake = 10_000

    feed_before = service.feed(engine, "ops161", "u1", NOW)
    boosts_before = feed_before["me"]["boostsRemaining"]

    feed_after = service.place(
        engine,
        "ops161",
        "u1",
        {
            "kind": "sgpx",
            "picks": [_pick_dict(l) for l in legs],
            "stakeCents": stake,
            "key": "sgpx-boost",
            "ticketPrice": tp,
            "boost": True,
        },
        NOW,
    )
    assert feed_after["me"]["boostsRemaining"] == boosts_before - 1
    placed = feed_after["myBets"][0]
    assert placed["kind"] == "sgpx"

    unboosted = payout_cents(stake, win_decimal("sgpx", legs, R, ticket_price=tp))
    expected_boosted = boosted_payout_cents(unboosted, stake, R.profit_boost_bp)
    assert expected_boosted > unboosted

    with engine.begin() as c:
        row_before = c.execute(sa.text("SELECT boost_bp, boosted_payout_cents FROM contest_bet WHERE id = :i"), {"i": int(placed["id"])}).one()
    assert int(row_before[0]) == R.profit_boost_bp
    assert int(row_before[1]) == expected_boosted

    # Win all legs: Game 0 42-21 (home covers -10.5, total 63 > 52.5), Game 1 14-21 (away ml wins)
    store.settle_game(engine, gids[0], 42, 21, AFTER)
    store.settle_game(engine, gids[1], 14, 21, AFTER)

    with engine.begin() as c:
        row_settled = c.execute(sa.text("SELECT status, payout_cents FROM contest_bet WHERE id = :i"), {"i": int(placed["id"])}).one()
    assert row_settled[0] == "won"
    assert int(row_settled[1]) == expected_boosted
