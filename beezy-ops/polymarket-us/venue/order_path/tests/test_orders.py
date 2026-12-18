"""Construction: the exact SDK payload, YES-terms pricing, and
construction-time refusals."""
import pytest

from venue.order_path.orders import OrderIntent, OrderRejected


def intent(**kw):
    base = dict(market_slug="aec-nba-lal-hou-2026-11-30",
                intent="ORDER_INTENT_BUY_LONG", limit_price=0.50,
                quantity=4, night="2026-11-30")
    base.update(kw)
    return OrderIntent(**base)


def test_create_params_shape():
    p = intent().to_create_params(tick=0.01)
    assert p == {
        "marketSlug": "aec-nba-lal-hou-2026-11-30",
        "intent": "ORDER_INTENT_BUY_LONG",
        "type": "ORDER_TYPE_LIMIT",
        "price": {"value": "0.50", "currency": "USD"},
        "quantity": 4,
        "tif": "TIME_IN_FORCE_IMMEDIATE_OR_CANCEL",
        "manualOrderIndicator": "MANUAL_ORDER_INDICATOR_MANUAL",
    }


def test_to_create_params_requires_tick():
    with pytest.raises(TypeError):
        intent().to_create_params()
    with pytest.raises(ValueError):
        intent().to_create_params(None)
    with pytest.raises(ValueError):
        intent().to_create_params(0)


def test_price_string_formatting():
    assert intent(limit_price=0.98).to_create_params(tick=0.01)["price"]["value"] == "0.98"
    assert intent(limit_price=0.5).to_create_params(tick=0.01)["price"]["value"] == "0.50"
    assert intent(limit_price=0.125).to_create_params(tick=0.001)["price"]["value"] == "0.125"
    assert intent(limit_price=0.011).to_create_params(tick=0.001)["price"]["value"] == "0.011"
    assert intent(limit_price=0.5075).to_create_params(tick=0.0025)["price"]["value"] == "0.5075"


def test_no_side_keeps_yes_terms_price():
    # venue convention: price.value is always the YES price; the
    # intent carries the NO direction, the price does not flip here
    p = intent(intent="ORDER_INTENT_BUY_SHORT",
               limit_price=0.30).to_create_params(tick=0.01)
    assert p["intent"] == "ORDER_INTENT_BUY_SHORT"
    assert p["price"]["value"] == "0.30"


@pytest.mark.parametrize("price", [0.0, 1.0, 1.5, -0.1])
def test_price_out_of_bounds_refused(price):
    with pytest.raises(OrderRejected) as e:
        intent(limit_price=price).to_create_params(tick=0.01)
    assert e.value.reason == "PRICE_OUT_OF_BOUNDS"


def test_off_tick_refused():
    with pytest.raises(OrderRejected) as e:
        intent(limit_price=0.505).validate(tick=0.01)
    assert e.value.reason == "PRICE_OFF_TICK"
    intent(limit_price=0.505).validate(tick=0.001)   # finer tick passes


def test_below_min_qty_refused():
    with pytest.raises(OrderRejected) as e:
        intent(quantity=0.5).validate(min_qty=1)
    assert e.value.reason == "BELOW_MIN_QTY"


def test_bad_intent_and_quantity_refused():
    with pytest.raises(OrderRejected):
        intent(intent="ORDER_INTENT_SIDEWAYS").to_create_params(tick=0.01)
    with pytest.raises(OrderRejected):
        intent(quantity=0).to_create_params(tick=0.01)
