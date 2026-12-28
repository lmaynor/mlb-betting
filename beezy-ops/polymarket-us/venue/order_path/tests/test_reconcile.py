"""Reconciliation against fabricated accounts: clean passes,
unexplained positions/orders halt, ledger-explained state passes."""
from venue.order_path.config import PMUSExecConfig
from venue.order_path.ledger import NightLedger
from venue.order_path.orders import OrderIntent
from venue.order_path.venue import PMUSVenue
from test_submit_flow import FakeClient, SLUG


def make_venue(tmp_path, client):
    venue = PMUSVenue(PMUSExecConfig(), NightLedger(),
                      str(tmp_path / "audit.jsonl"), env={},
                      lock_path=str(tmp_path / "LIVE.LOCK"),
                      kill_path=str(tmp_path / "KILL"),
                      market_fetcher=lambda _slug: {
                          "orderPriceMinTickSize": "0.01",
                          "minimumTradeQty": 1,
                      })
    venue.inject_client(client)
    return venue


def test_clean_account_passes(tmp_path):
    report = make_venue(tmp_path, FakeClient()).reconcile()
    assert report["ok"] is True
    assert report["open_orders"] == 0 and report["positions"] == 0


def test_unexplained_open_order_halts(tmp_path):
    client = FakeClient()
    client.open_orders = [{"id": "mystery-1", "marketSlug": SLUG}]
    report = make_venue(tmp_path, client).reconcile()
    assert report["ok"] is False
    assert report["unexplained_orders"] == ["mystery-1"]


def test_unexplained_position_halts(tmp_path):
    client = FakeClient()
    client.positions = [{"marketSlug": "tec-mls-winner-2026-11-07-vwh",
                         "netPositionDecimal": "12.5"}]
    report = make_venue(tmp_path, client).reconcile()
    assert report["ok"] is False
    assert report["unexplained_positions"] == [
        "tec-mls-winner-2026-11-07-vwh"]


def test_zero_quantity_position_is_not_a_position(tmp_path):
    client = FakeClient()
    client.positions = [{"marketSlug": "tec-mls-winner-2026-11-07-vwh",
                         "netPositionDecimal": "0"}]
    report = make_venue(tmp_path, client).reconcile()
    assert report["ok"] is True


def test_ledger_explained_state_passes(tmp_path):
    client = FakeClient()
    venue = make_venue(tmp_path, client)
    intent = OrderIntent(market_slug=SLUG, intent="ORDER_INTENT_BUY_LONG",
                         limit_price=0.50, quantity=4, night="2026-11-30")
    venue.ledger.record_submission(intent, "ord-123")
    client.open_orders = [{"id": "ord-123", "marketSlug": SLUG}]
    client.positions = [{"marketSlug": SLUG, "netPositionDecimal": "4"}]
    report = venue.reconcile()
    assert report["ok"] is True
