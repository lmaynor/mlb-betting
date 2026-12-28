"""Cap enforcement: every cap refuses with its named reason and
never trims; boundaries pass exactly."""
from venue.order_path.config import PMUSExecConfig
from venue.order_path.ledger import (NightLedger, check_caps,
                                     CAP_PER_MARKET_PREMIUM,
                                     CAP_ENTRIES_PER_NIGHT,
                                     CAP_NIGHT_PREMIUM_USD,
                                     HALT_NIGHT_LOSS, KILL_SWITCH)
from venue.order_path.orders import OrderIntent

CFG = PMUSExecConfig()
NIGHT = "2026-11-30"


def intent(slug="aec-nba-lal-hou-2026-11-30", price=0.50, qty=4):
    return OrderIntent(market_slug=slug, intent="ORDER_INTENT_BUY_LONG",
                       limit_price=price, quantity=qty, night=NIGHT)


def test_clean_order_passes():
    assert check_caps(intent(), NightLedger(), CFG, False) is None


def test_kill_switch_outranks_everything():
    led = NightLedger()
    led.set_night_pnl(NIGHT, -50.0)   # would also trip the halt
    assert check_caps(intent(), led, CFG, True) == KILL_SWITCH


def test_per_market_cap_refuses_not_trims():
    # $5 cap: 11 contracts at 0.50 = $5.50 premium -> refuse
    assert check_caps(intent(qty=11), NightLedger(), CFG,
                      False) == CAP_PER_MARKET_PREMIUM


def test_per_market_boundary_exactly_five_passes():
    assert check_caps(intent(qty=10), NightLedger(), CFG, False) is None


def test_per_market_accumulates_across_entries():
    led = NightLedger()
    led.record_submission(intent(qty=6), "ord-1")   # $3.00 in
    # another $2.50 in the same market breaches the $5 market cap
    assert check_caps(intent(qty=5), led, CFG,
                      False) == CAP_PER_MARKET_PREMIUM
    # ...but a different market is unaffected by the per-market cap
    assert check_caps(intent(slug="aec-nba-bos-dal-2026-11-30", qty=5),
                      led, CFG, False) is None


def test_entries_cap():
    led = NightLedger()
    for i in range(3):
        led.record_submission(intent(slug=f"mkt-{i}", qty=2), f"ord-{i}")
    assert check_caps(intent(slug="mkt-9", qty=2), led, CFG,
                      False) == CAP_ENTRIES_PER_NIGHT


def test_night_premium_cap():
    big = PMUSExecConfig(max_entries_per_night=99)
    led = NightLedger()
    for i, slug in enumerate(("a", "b", "c")):
        led.record_submission(intent(slug=slug, qty=10), f"o{i}")  # $5 ea
    # night premium is already at the $15 cap; anything more refuses
    assert check_caps(intent(slug="d", qty=1), led, big,
                      False) == CAP_NIGHT_PREMIUM_USD


def test_night_premium_boundary_exactly_fifteen_passes():
    led = NightLedger()
    led.record_submission(intent(slug="a", qty=10), "o1")
    led.record_submission(intent(slug="b", qty=10), "o2")
    big = PMUSExecConfig(max_entries_per_night=99)
    assert check_caps(intent(slug="c", qty=10), led, big, False) is None


def test_night_loss_halt_at_exactly_minus_ten():
    led = NightLedger()
    led.set_night_pnl(NIGHT, -10.0)
    assert check_caps(intent(), led, CFG, False) == HALT_NIGHT_LOSS
    led.set_night_pnl(NIGHT, -9.99)
    assert check_caps(intent(), led, CFG, False) is None
