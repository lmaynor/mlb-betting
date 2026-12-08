"""Tests for OPS-134 market-implied SGP correlation blend (`ev.sgp_market_blend` + `ev.kalshi_rfq_pricer`)."""

import pytest

from ev.kalshi_rfq_pricer import (
    InMemoryFairBook,
    KalshiRFQPricer,
    LegFairValue,
    PricerConfig,
    _pair_rho,
    lookup_sgp_rho,
)
from ev.sgp_market_blend import (
    DEFAULT_TABLE_PATH,
    TABLE_VERSION,
    MarketRead,
    blend_rho,
    family_key,
    load_market_table,
)

NOW = 1_800_000_000.0
GK = "nfl:2026-10-25:BUF@KC"


def mk_leg(ticker="T1", sport="nfl", gk=GK, market_class="player_prop", player="p1",
           stat="rec_yds", p=0.5, n=5, disp=0.01, ts=NOW, **kw):
    return LegFairValue(
        ticker=ticker,
        sport=sport,
        game_key=gk,
        market_class=market_class,
        player_norm=player,
        stat=stat,
        strike=49.5,
        p_cons_yes=p,
        n_books=n,
        disp=disp,
        p_model_yes=None,
        pooled=False,
        updated_ts=ts,
        **kw,
    )


def book_of(*legs):
    b = InMemoryFairBook(clock=lambda: NOW)
    b.replace_all(legs)
    return b


def combo_rfq(tickers, rfq_id="r1", contracts=50.0, sides=None):
    sides = sides or ["yes"] * len(tickers)
    return {
        "id": rfq_id,
        "market_ticker": "KXMVE-" + rfq_id,
        "contracts_fp": f"{contracts:.2f}",
        "mve_collection_ticker": "KXMVECOLL",
        "mve_selected_legs": [
            {"event_ticker": "E", "market_ticker": t, "side": s}
            for t, s in zip(tickers, sides)
        ],
    }


def test_loader_reads_19_usable_rows_and_excludes_artifact():
    assert DEFAULT_TABLE_PATH.is_file()
    assert TABLE_VERSION == "v1"
    table = load_market_table()
    assert len(table) == 19
    assert ("nba", "NBA_PROP", "points x pra", "diff_player") not in table

    read = table[("nfl", "NFL_PROP", "anytime_td x anytime_td", "diff_player")]
    assert read.weight == pytest.approx(0.75)
    assert read.n_market == 276
    assert read.rho_market == pytest.approx(-0.0015472362311062)
    assert read.allowance_market == pytest.approx(0.9656863827960602)

    with pytest.raises(FileNotFoundError):
        load_market_table("/nonexistent/path/sgp_market_implied_missing.csv")


def test_family_key_mapping():
    nba_a = mk_leg("A", sport="nba", gk="nba:2026-10-25:BOS@MIL", player="j_tatum", stat="rebounds")
    nba_b = mk_leg("B", sport="nba", gk="nba:2026-10-25:BOS@MIL", player="j_tatum", stat="assists")
    assert family_key("nba", nba_a, nba_b, "same_player") == (
        "nba",
        "NBA_PROP",
        "assists x rebounds",
        "same_player",
    )

    nfl_a = mk_leg("C", sport="nfl", player="j_allen", stat="anytime_td", team="BUF")
    nfl_b = mk_leg("D", sport="nfl", player="p_mahomes", stat="anytime_td", team="KC")
    assert family_key("nfl", nfl_a, nfl_b, "cross_team") == (
        "nfl",
        "NFL_PROP",
        "anytime_td x anytime_td",
        "diff_player",
    )

    gl_a = mk_leg("E", sport="nba", gk="nba:2026-10-25:BOS@MIL", market_class="game_spread", player=None, stat="spread")
    gl_b = mk_leg("F", sport="nba", gk="nba:2026-10-25:BOS@MIL", market_class="game_total", player=None, stat="total")
    assert family_key("nba", gl_a, gl_b, "same_team_diff_player") == (
        "nba",
        "GAME_LINE",
        "spread x total",
        "no_player",
    )


def test_blend_rho_arithmetic():
    read = MarketRead(
        sport="nfl",
        leg_family="NFL_PROP",
        pair_type="anytime_td x anytime_td",
        scope="diff_player",
        n_market=276,
        rho_market=-0.02,
        allowance_market=0.95,
        weight=0.75,
    )
    assert blend_rho(0.08, read) == pytest.approx(0.75 * (-0.02) + 0.25 * 0.08)


def test_default_off_invariance():
    cfg = PricerConfig()
    assert cfg.sgp_market_blend_enabled is False
    a = mk_leg("A", stat="rec_yds", player="p1")
    b = mk_leg("B", stat="rec_yds", player="p2")
    c = mk_leg("C", stat="receptions", player="p2")
    assert _pair_rho(a, 1, b, 1, cfg) == pytest.approx(0.04)
    assert _pair_rho(a, 1, c, 1, cfg) == pytest.approx(0.06)
    assert lookup_sgp_rho("same_team_diff_player", "rec_yds", "rec_yds", cfg) == pytest.approx(0.04)
    assert lookup_sgp_rho("same_team_diff_player", "rec_yds", "receptions", cfg) == pytest.approx(0.06)


def test_enabled_integration_anytime_td_pair_and_cap():
    p1, p2 = 0.25, 0.25
    leg_a = mk_leg("TD1", sport="nfl", player="p1", stat="anytime_td", p=p1, team="BUF")
    leg_b = mk_leg("TD2", sport="nfl", player="p2", stat="anytime_td", p=p2, team="KC")
    book = book_of(leg_a, leg_b)
    rfq = combo_rfq(["TD1", "TD2"])

    cfg_on = PricerConfig(allow_same_game_combos=True, sgp_market_blend_enabled=True)
    d_on = KalshiRFQPricer(book, cfg_on).price(rfq, NOW)

    assert "sgp_market_blend" in d_on.notes
    blend_note = d_on.notes["sgp_market_blend"]
    assert blend_note["table_version"] == "v1"
    assert len(blend_note["pairs"]) == 1

    pair = blend_note["pairs"][0]
    expected_rho_market = -0.0015472362311062
    expected_allowance = 0.9656863827960602
    assert pair["rho_derived"] == pytest.approx(0.081)
    assert pair["rho_blend"] == pytest.approx(0.75 * expected_rho_market + 0.25 * 0.081)
    assert pair["capped"] is True
    assert blend_note["flagged"] is True
    assert d_on.p_yes_true <= expected_allowance * p1 * p2 + 1e-9

    cfg_off = PricerConfig(allow_same_game_combos=True, sgp_market_blend_enabled=False)
    d_off = KalshiRFQPricer(book, cfg_off).price(rfq, NOW)
    assert "sgp_market_blend" not in d_off.notes
    assert d_off.p_yes_true > d_on.p_yes_true


def test_fail_closed_preserved_with_blend_enabled():
    cfg_on = PricerConfig(allow_same_game_combos=True, sgp_market_blend_enabled=True)
    assert lookup_sgp_rho("same_player", "points", "steals", cfg_on) is None
    assert lookup_sgp_rho("same_player", "pass_yds", "pass_tds", cfg_on) is None

    a = mk_leg("A", sport="nba", gk="nba:2026-10-25:BOS@MIL", player="p1", stat="points", team="BUF")
    b = mk_leg("B", sport="nba", gk="nba:2026-10-25:BOS@MIL", player="p1", stat="steals", team="BUF")
    assert _pair_rho(a, 1, b, 1, cfg_on) is None
    assert _pair_rho(a, 1, b, 1, cfg_on, signed=True) is None

    d = KalshiRFQPricer(book_of(a, b), cfg_on).price(combo_rfq(["A", "B"]), NOW)
    assert not d.quoted and d.reason == "REJ_SGP_SAME_PLAYER"
