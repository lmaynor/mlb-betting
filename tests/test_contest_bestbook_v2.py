"""BestBook v2 payloads in the contest price pass (OPS-235).

The fixtures are real captured boards: GET /v1/events/cfb:2026-12-28-ARIZ-DUKE/lines and the same call on
/v2, taken minutes apart on Dec 28, 2026, trimmed to the full-game spread / total / moneyline lines (the
only lines contest.bestbook reads; prices untrimmed). On v1 every price carries `american`; on v2 the
exchange prices (Kalshi, ProphetX, Polymarket, Novig) carry `prob` alone. Before the derivation in
contest.bestbook._with_american, those exchange prices failed the pass's `american is not None` filter and
silently dropped out of the rung medians and best-price picks: on this board the best moneyline prices on
BOTH sides are exchange prices (ProphetX +305 on Duke; Polymarket's derived -310 on Arizona against a
-330 sportsbook best), so a bare v2 flip would have posted worse contest prices while looking healthy.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

from contest import bestbook
from contest.altlines import prob_to_american

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)
SIDES = {"ARIZ": "home", "DUKE": "away"}   # BestBook team id -> contest side (Arizona home, Duke away)
EXCHANGES = {"kalshi", "px", "polymarket", "novig"}


def _lines(version):
    d = json.loads((FIXTURES / f"bestbook_{version}_cfb_ariz_duke_lines.json").read_text())
    return d["lines"]


def _prices(lines):
    return [p for l in lines for p in l.get("prices") or []]


def test_v2_fixture_shape_exchange_prices_carry_no_american():
    prices = _prices(_lines("v2"))
    exch = [p for p in prices if p.get("book") in EXCHANGES]
    assert exch, "fixture must contain exchange prices"
    assert all(p.get("american") is None and p.get("prob") is not None for p in exch)
    books = [p for p in prices if p.get("book") not in EXCHANGES]
    assert all(p.get("american") is not None for p in books)


def test_with_american_derives_exchange_prices_and_leaves_the_rest_untouched():
    for p in _prices(_lines("v2")):
        (filled,) = bestbook._with_american([p])
        if p.get("book") in EXCHANGES:
            assert filled["american"] == prob_to_american(float(p["prob"]))
        else:
            assert filled["american"] == p["american"]
    # A v1-shaped payload is a no-op: every price already carries american.
    for p in _prices(_lines("v1")):
        (filled,) = bestbook._with_american([p])
        assert filled["american"] == p["american"]


def test_v2_exchange_prices_survive_the_filter_and_win_the_moneyline():
    lines = _lines("v2")
    ml = next(l for l in lines if l.get("type") == "moneyline")
    filled = bestbook._with_american(ml["prices"])
    # The best Duke (yes) price on the whole board is ProphetX's, an exchange price: prob 0.247 -> +305.
    # The best sportsbook offers +285, so +305 proves the exchange price passed the filter.
    assert bestbook._best(filled, "yes") == 305
    # The best Arizona (no) price is likewise exchange-derived: Polymarket's prob 0.755 -> -310,
    # against a -330 sportsbook best.
    assert bestbook._best(filled, "no") == -310
    # And through the whole pass: quotes land on every market and side, moneyline included.
    quotes = bestbook.quotes_from_lines(lines, SIDES, NOW)
    for market in ("spread", "total", "ml"):
        sides = {"away", "home"} if market != "total" else {"over", "under"}
        assert all((market, s) in quotes for s in sides), market


def test_v2_quotes_match_v1_quotes_on_the_same_board():
    """The two captures are the same board minutes apart; with the derivation, the v2 payload composes to
    exactly the v1 payload's quotes on every market and side (the overround floor then treats the composed
    pair identically, which is the contest's own anti-arbitrage design, not a v2 effect)."""
    q1 = bestbook.quotes_from_lines(_lines("v1"), SIDES, NOW)
    q2 = bestbook.quotes_from_lines(_lines("v2"), SIDES, NOW)
    assert set(q1) == set(q2)
    for k in q1:
        assert (q2[k].line, q2[k].price) == (q1[k].line, q1[k].price), k


def test_v1_payload_behaves_as_before():
    quotes = bestbook.quotes_from_lines(_lines("v1"), SIDES, NOW)
    for market in ("spread", "total", "ml"):
        sides = {"away", "home"} if market != "total" else {"over", "under"}
        assert all((market, s) in quotes for s in sides), market
