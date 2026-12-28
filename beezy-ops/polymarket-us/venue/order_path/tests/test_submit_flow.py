"""Submit flow against a fake venue client: preview gating, caps
inside submit, reconcile halt, and the happy path. The triple lock
is satisfied here via a tmp lock path — the SHIPPED lock is never
touched by these tests."""
import pytest

from venue.order_path import config as cfgmod
from venue.order_path.config import PMUSExecConfig
from venue.order_path.ledger import NightLedger, NO_PREVIEW, STALE_PREVIEW
from venue.order_path.orders import OrderIntent, OrderRejected
from venue.order_path.venue import (PMUSVenue, ReconcileHalt,
                                    MarketRecordError, market_tick)

ARMED = {cfgmod.LIVE_ENV: "1", cfgmod.PROD_ARM_ENV: "1"}
SLUG = "aec-nba-lal-hou-2026-11-30"


class FakeOrders:
    def __init__(self, parent):
        self.p = parent

    def preview(self, params):
        req = params["request"]
        return {"order": {**req, "id": "", "state": "ORDER_STATE_PENDING_NEW",
                          "cumQuantity": 0, "leavesQuantity": req["quantity"],
                          "avgPx": {"value": "0.0000"}}}

    def create(self, params):
        self.p.create_calls.append(params)
        return {"id": "ord-123"}

    def list(self, params=None):
        return {"orders": self.p.open_orders}

    def retrieve(self, order_id):
        return {"order": {"id": order_id, "state": self.p.final_state,
                          "cumQuantity": self.p.final_cum,
                          "avgPx": {"value": "0.5000"}}}


class FakePortfolio:
    def __init__(self, parent):
        self.p = parent

    def positions(self, params=None):
        return {"positions": self.p.positions}


class FakeAccount:
    def balances(self):
        return {"balances": []}


class FakeClient:
    def __init__(self):
        self.create_calls = []
        self.open_orders = []
        self.positions = []
        self.final_state = "ORDER_STATE_FILLED"
        self.final_cum = 4
        self.orders = FakeOrders(self)
        self.portfolio = FakePortfolio(self)
        self.account = FakeAccount()


def _default_fetcher(slug):
    return {"orderPriceMinTickSize": "0.01", "minimumTradeQty": 1}


def make_venue(tmp_path, client=None, market_fetcher=None):
    cfg = PMUSExecConfig(fill_timeout_s=5.0, fill_poll_s=0.01)
    venue = PMUSVenue(cfg, NightLedger(), str(tmp_path / "audit.jsonl"),
                      env=ARMED, lock_path=str(tmp_path / "LIVE.LOCK"),
                      kill_path=str(tmp_path / "KILL"),
                      market_fetcher=market_fetcher or _default_fetcher)
    venue.inject_client(client or FakeClient())
    return venue


def intent(qty=4, price=0.50):
    return OrderIntent(market_slug=SLUG, intent="ORDER_INTENT_BUY_LONG",
                       limit_price=price, quantity=qty, night="2026-11-30")


def test_submit_requires_preview(tmp_path):
    client = FakeClient()
    v = make_venue(tmp_path, client)
    out = v.submit(intent())
    assert out == {"verdict": "REFUSED", "reason": NO_PREVIEW}
    assert client.create_calls == []


def test_preview_then_submit_happy_path(tmp_path):
    client = FakeClient()
    v = make_venue(tmp_path, client)
    v.preview(intent())
    out = v.submit(intent())
    assert out["verdict"] == "SUBMITTED"
    assert out["order_id"] == "ord-123"
    assert out["cum_qty"] == 4
    assert len(client.create_calls) == 1
    night = v.ledger.night("2026-11-30")
    assert night["entries"] == 1
    assert night["premium_usd"] == 2.0
    assert night["order_ids"] == ["ord-123"]


def test_stale_preview_refused(tmp_path):
    client = FakeClient()
    v = make_venue(tmp_path, client)
    receipt = v.preview(intent())
    fp = receipt["fingerprint"]
    ts, summary = v._previews[fp]
    v._previews[fp] = (ts - 10000, summary)   # age it out
    out = v.submit(intent())
    assert out == {"verdict": "REFUSED", "reason": STALE_PREVIEW}
    assert client.create_calls == []


def test_preview_for_other_params_does_not_authorize(tmp_path):
    client = FakeClient()
    v = make_venue(tmp_path, client)
    v.preview(intent(qty=2))
    out = v.submit(intent(qty=4))
    assert out["reason"] == NO_PREVIEW
    assert client.create_calls == []


def test_caps_refuse_inside_submit(tmp_path):
    client = FakeClient()
    v = make_venue(tmp_path, client)
    big = intent(qty=20)   # $10 premium > $5 per-market cap
    v.preview(big)
    out = v.submit(big)
    assert out["verdict"] == "REFUSED"
    assert out["reason"] == "CAP_PER_MARKET_PREMIUM"
    assert client.create_calls == []


def test_unexplained_position_halts_before_create(tmp_path):
    client = FakeClient()
    client.positions = [{"marketSlug": "aec-nfl-xxx-2026-12-01",
                         "netPositionDecimal": "5"}]
    v = make_venue(tmp_path, client)
    v.preview(intent())
    with pytest.raises(ReconcileHalt):
        v.submit(intent())
    assert client.create_calls == []


def test_kill_switch_refuses_inside_submit(tmp_path):
    client = FakeClient()
    v = make_venue(tmp_path, client)
    (tmp_path / "KILL").touch()
    v.preview(intent())
    out = v.submit(intent())
    assert out["reason"] == "KILL_SWITCH"
    assert client.create_calls == []


@pytest.mark.parametrize("tick_val", [0.005, "0.005", 0.001, "0.001"])
def test_subcent_tick_allows_half_cent_price_in_dry_verdict_and_preview(
        tmp_path, tick_val):
    v = make_venue(
        tmp_path,
        market_fetcher=lambda _slug: {
            "orderPriceMinTickSize": tick_val, "minimumTradeQty": 1
        },
    )
    half_cent = intent(price=0.505)
    verdict = v.dry_verdict(half_cent)
    assert verdict["verdict"] == "WOULD_SUBMIT"
    assert verdict["params"]["price"]["value"] == "0.505"
    receipt = v.preview(half_cent)
    assert receipt["summary"]["marketSlug"] == SLUG


def test_cent_tick_refuses_half_cent_price_in_dry_verdict(tmp_path):
    v = make_venue(
        tmp_path,
        market_fetcher=lambda _slug: {
            "orderPriceMinTickSize": "0.01", "minimumTradeQty": 1
        },
    )
    with pytest.raises(OrderRejected) as exc:
        v.dry_verdict(intent(price=0.505))
    assert exc.value.reason == "PRICE_OFF_TICK"


def test_missing_tick_makes_dry_verdict_refuse_unavailable(tmp_path):
    v = make_venue(
        tmp_path,
        market_fetcher=lambda _slug: {"minimumTradeQty": 1},
    )
    out = v.dry_verdict(intent())
    assert out == {"verdict": "REFUSED",
                   "reason": "MARKET_RECORD_UNAVAILABLE"}


def test_preview_fetches_market_record_before_client_construction(tmp_path):
    client_calls = []

    def bad_factory(env=None):
        client_calls.append(env)
        raise AssertionError("client must not be built if market fetch fails")

    def failing_fetcher(_slug):
        raise MarketRecordError("404")

    v = PMUSVenue(PMUSExecConfig(), NightLedger(),
                  str(tmp_path / "audit.jsonl"),
                  client_factory=bad_factory, env=ARMED,
                  lock_path=str(tmp_path / "LIVE.LOCK"),
                  kill_path=str(tmp_path / "KILL"),
                  market_fetcher=failing_fetcher)
    with pytest.raises(MarketRecordError):
        v.preview(intent())
    assert client_calls == []


def test_market_tick_validation():
    assert market_tick({"orderPriceMinTickSize": "0.01"}) == 0.01
    assert market_tick({"orderPriceMinTickSize": 0.0025}) == 0.0025
    for bad in ({}, {"orderPriceMinTickSize": None},
                {"orderPriceMinTickSize": 0},
                {"orderPriceMinTickSize": -0.01},
                {"orderPriceMinTickSize": "abc"},
                {"orderPriceMinTickSize": True}):
        with pytest.raises(MarketRecordError):
            market_tick(bad)
