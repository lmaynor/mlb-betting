"""OPS-158 parlay expansion: generalized (margin, total) latent engine, 10-leg cap, grouped parlays, settlement, grouped-parlay cashout."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import NormalDist

import pytest
import sqlalchemy as sa

from tests._contest_engine import make_engine

from contest import store
from contest.altlines import prob_to_american
from contest.cashout import cashout_offer
from contest.odds import OPPOSITE, american_to_decimal, devig, payout_cents
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.sgp import bvn_cdf, build_group_model, derive_kind, group_conditions, joint_prob, ticket_price
from contest.slips import GameInfo, Leg, Quote, Slip, SlipError, validate_slip, win_decimal

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
KICK = NOW + timedelta(hours=5)
AFTER = KICK + timedelta(hours=4)
R = ContestRules(sport="ncaaf")
_N = NormalDist()
_FIXTURE_PATH = Path(__file__).resolve().parent.parent / "contest" / "group_fixtures.json"


def _load_fixtures():
    return json.loads(_FIXTURE_PATH.read_text())["cases"]


def _board_from_fixture(raw_board: dict) -> dict:
    t = NOW - timedelta(seconds=30)
    board = {}
    for gid_s, mkts in raw_board.items():
        gid = int(gid_s)
        sp = mkts.get("spread")
        if sp:
            board[(gid, "spread", "home")] = Quote(sp["line"], sp["home"], t)
            board[(gid, "spread", "away")] = Quote(-sp["line"], sp["away"], t)
        tot = mkts.get("total")
        if tot:
            board[(gid, "total", "over")] = Quote(tot["line"], tot["over"], t)
            board[(gid, "total", "under")] = Quote(tot["line"], tot["under"], t)
        ml = mkts.get("ml")
        if ml:
            board[(gid, "ml", "home")] = Quote(None, ml["home"], t)
            board[(gid, "ml", "away")] = Quote(None, ml["away"], t)
    return board


def _legs_from_picks(picks: list[dict]) -> tuple[Leg, ...]:
    return tuple(Leg(int(p["gameId"]), p["market"], p["side"], p["line"], int(p["price"])) for p in picks)


def test_fixture_pin_all_cases():
    for case in _load_fixtures():
        board = _board_from_fixture(case["board"])
        legs = _legs_from_picks(case["picks"])
        assert derive_kind(legs) == case["kind"], case["name"]
        assert ticket_price(legs, board, R) == case["expectedAmerican"], case["name"]


def test_two_leg_agreement_with_direct_gaussian_copula():
    cases = {c["name"]: c for c in _load_fixtures()}
    for name in ("spread_total_aligned", "spread_total_crossed", "ml_total"):
        case = cases[name]
        board = _board_from_fixture(case["board"])
        legs = _legs_from_picks(case["picks"])
        gid = legs[0].game_id
        spread_line = case["board"][str(gid)]["spread"]["line"]
        total_line = case["board"][str(gid)]["total"]["line"]
        mag = R.sgp_latent_rho(abs(spread_line), total_line)
        sign = 1.0 if spread_line < 0 else -1.0

        probs = []
        signs = []
        for leg in legs:
            q = board[(leg.game_id, leg.market, leg.side)]
            o = board[(leg.game_id, leg.market, OPPOSITE[leg.side])]
            probs.append(devig(q.price, o.price))
            signs.append(1.0 if leg.side in ("home", "over") else -1.0)
        rho_event = sign * mag * signs[0] * signs[1]
        joint = bvn_cdf(_N.inv_cdf(probs[0]), _N.inv_cdf(probs[1]), rho_event)
        direct_price = prob_to_american(min(joint * (1.0 + R.sgp_margin_bp / 10_000.0), 0.985))
        assert ticket_price(legs, board, R) == direct_price == case["expectedAmerican"]


def test_three_leg_sanity():
    cases = {c["name"]: c for c in _load_fixtures()}
    case = cases["three_leg_same_game"]
    board = _board_from_fixture(case["board"])
    legs = _legs_from_picks(case["picks"])
    gc3 = group_conditions(legs, board, R)
    assert gc3 is not None
    j3 = joint_prob(gc3["legs"], gc3["rho"])
    p3 = ticket_price(legs, board, R)
    assert j3 > 0 and p3 is not None

    for i in range(len(legs)):
        sub = tuple(l for j, l in enumerate(legs) if j != i)
        gc2 = group_conditions(sub, board, R)
        assert gc2 is not None
        j2 = joint_prob(gc2["legs"], gc2["rho"])
        p2 = ticket_price(sub, board, R)
        assert p2 is not None
        assert j3 <= j2
        assert float(american_to_decimal(p3)) > float(american_to_decimal(p2))


def _setup_world(tmp_path, n_games: int = 11):
    engine = make_engine(tmp_path)
    ensure_schema(engine)
    cid = store.create_contest(engine, "ops158", "OPS-158", R, NOW)
    store.create_invite(engine, cid, "INV1", 5, NOW)
    store.join_contest(engine, cid, "u1", "Alex", "INV1", NOW)
    t = NOW - timedelta(seconds=30)
    board = {}
    gids = []
    for i in range(1, n_games + 1):
        gid = store.upsert_game(engine, cid, f"ev-{i}", KICK, f"Away{i}", f"Home{i}", round_label=f"Bowl {i}")
        gids.append(gid)
        board[(gid, "spread", "home")] = Quote(-10.5, -110, t)
        board[(gid, "spread", "away")] = Quote(10.5, -110, t)
        board[(gid, "total", "over")] = Quote(52.5, -110, t)
        board[(gid, "total", "under")] = Quote(52.5, -110, t)
        board[(gid, "ml", "home")] = Quote(None, -380, t)
        board[(gid, "ml", "away")] = Quote(None, 300, t)
    return engine, cid, gids, board


def test_cap_ten_legs_and_grouped_parlay_placement_and_cashout(tmp_path):
    engine, cid, gids, board = _setup_world(tmp_path, 11)

    ten_legs = tuple(Leg(gid, "spread", "home", -10.5, -110) for gid in gids[:10])
    b10 = store.place_bet(engine, cid, "u1", Slip("parlay", ten_legs, 5_000, "p10"), NOW, board)
    assert len(b10["legs"]) == 10

    eleven_legs = tuple(Leg(gid, "spread", "home", -10.5, -110) for gid in gids[:11])
    with pytest.raises(SlipError) as e_cap:
        store.place_bet(engine, cid, "u1", Slip("parlay", eleven_legs, 5_000, "p11"), NOW, board)
    assert e_cap.value.code == "LEG_COUNT"

    teaser_dup = (
        Leg(gids[0], "spread", "home", -10.5, -110, teaser_points=6.0),
        Leg(gids[0], "total", "over", 52.5, -110, teaser_points=6.0),
    )
    with pytest.raises(SlipError) as e_dup:
        store.place_bet(engine, cid, "u1", Slip("teaser", teaser_dup, 5_000, "tdup"), NOW, board)
    assert e_dup.value.code == "DUP_GAME"

    grouped_legs = (
        Leg(gids[0], "spread", "home", -10.5, -110),
        Leg(gids[0], "total", "over", 52.5, -110),
        Leg(gids[1], "ml", "away", None, 300),
    )
    tp = ticket_price(grouped_legs, board, R)
    assert tp is not None
    b_grp = store.place_bet(engine, cid, "u1", Slip("parlay", grouped_legs, 10_000, "grp1", ticket_price=tp), NOW, board)
    assert b_grp["ticket_price"] == tp
    assert b_grp["group_model"] is not None
    stored_gm = json.loads(b_grp["group_model"])
    assert len(stored_gm) == 1 and stored_gm[0]["game_id"] == gids[0]

    games = {gid: GameInfo(KICK, "scheduled") for gid in gids}
    gm = json.loads(b_grp["group_model"])
    offer = cashout_offer("parlay", 10_000, grouped_legs, board, R, games, NOW,
                          ticket_price=tp, group_model=gm)
    assert offer.cents > 0
    assert offer.payout_cents == payout_cents(10_000, win_decimal("parlay", grouped_legs, R, tp, gm))

    quote = store.cashout_quote(engine, cid, "u1", [b_grp["id"]], NOW, board)
    assert quote == offer.cents          # the store prices it from the stored ticket price + group model


def test_grouped_parlay_settlement_reprices_from_stored_group_model_on_push(tmp_path):
    engine, cid, gids, board = _setup_world(tmp_path, 3)
    t = NOW - timedelta(seconds=30)
    board[(gids[0], "spread", "home")] = Quote(-7.0, -110, t)
    board[(gids[0], "spread", "away")] = Quote(7.0, -110, t)
    legs = (
        Leg(gids[0], "spread", "home", -7.0, -110),
        Leg(gids[0], "ml", "home", None, -380),
        Leg(gids[0], "total", "over", 52.5, -110),
        Leg(gids[1], "ml", "away", None, 300),
    )
    tp = ticket_price(legs, board, R)
    assert tp is not None
    bet = store.place_bet(engine, cid, "u1", Slip("parlay", legs, 10_000, "push1", ticket_price=tp), NOW, board)
    gm = json.loads(bet["group_model"])

    # Game 0 finishes 35-28 (home wins by 7 -> spread PUSH, ml WIN, total 63 > 52.5 -> over WIN)
    store.settle_game(engine, gids[0], 35, 28, AFTER)
    # Game 1 finishes 14-21 (away wins -> away ml WIN)
    store.settle_game(engine, gids[1], 14, 21, AFTER)

    with engine.begin() as c:
        row = c.execute(sa.text("SELECT status, payout_cents FROM contest_bet WHERE id = :i"), {"i": bet["id"]}).one()
    assert row[0] == "won"
    survivors = (legs[1], legs[2], legs[3])
    expected_payout = payout_cents(10_000, win_decimal("parlay", survivors, R, group_model=gm))
    assert int(row[1]) == expected_payout
