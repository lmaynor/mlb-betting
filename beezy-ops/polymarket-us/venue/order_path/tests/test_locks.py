"""Lock truth table, shipped-state proof, kill switch, and the
venue/CLI unreachable-submit proofs. No network anywhere in here."""
import os
import subprocess
import sys

import pytest

from venue.order_path import config as cfgmod
from venue.order_path.config import PMUSExecConfig
from venue.order_path.ledger import NightLedger
from venue.order_path.orders import OrderIntent
from venue.order_path.venue import PMUSVenue, NotArmedError

PROJECT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
EXECUTOR = os.path.join(PROJECT, "venue", "order_path", "pmus_executor.py")


def _intent():
    return OrderIntent(market_slug="aec-nba-lal-hou-2026-11-30",
                       intent="ORDER_INTENT_BUY_LONG", limit_price=0.50,
                       quantity=4, night="2026-11-30")


@pytest.mark.parametrize("live,armed,lock,expected", [
    ("1", "1", False, True),
    ("1", "1", True, False),
    ("1", None, False, False),
    (None, "1", False, False),
    ("1", "0", False, False),
    ("0", "1", False, False),
    ("true", "1", False, False),
    (None, None, False, False),
])
def test_lock_truth_table(tmp_path, live, armed, lock, expected):
    lock_path = tmp_path / "LIVE.LOCK"
    if lock:
        lock_path.touch()
    env = {}
    if live is not None:
        env[cfgmod.LIVE_ENV] = live
    if armed is not None:
        env[cfgmod.PROD_ARM_ENV] = armed
    assert cfgmod.live_armed(env, str(lock_path)) is expected


def test_shipped_default_is_locked():
    assert os.path.exists(cfgmod.LOCK_PATH)
    assert cfgmod.live_armed({}) is False
    assert cfgmod.live_armed({cfgmod.LIVE_ENV: "1",
                              cfgmod.PROD_ARM_ENV: "1"}) is False


def test_kill_switch(tmp_path):
    kill = tmp_path / "KILL"
    assert cfgmod.kill_switch_active(str(kill)) is False
    kill.touch()
    assert cfgmod.kill_switch_active(str(kill)) is True


def test_venue_submit_raises_before_any_client(tmp_path):
    calls = []

    def factory(env=None):
        calls.append(env)
        raise AssertionError("client factory must never run unarmed")

    audit_path = str(tmp_path / "audit.jsonl")
    venue = PMUSVenue(
        PMUSExecConfig(), NightLedger(), audit_path,
        client_factory=factory, env={},
        market_fetcher=lambda _slug: {
            "orderPriceMinTickSize": "0.01", "minimumTradeQty": 1
        })
    with pytest.raises(NotArmedError):
        venue.submit(_intent())
    assert calls == []
    assert not os.path.exists(audit_path)   # nothing written


def test_cli_live_mode_refused_in_shipped_state():
    audit_path = cfgmod.AUDIT_PATH
    before = (open(audit_path, "rb").read()
              if os.path.exists(audit_path) else None)
    env = {k: v for k, v in os.environ.items()
           if k not in (cfgmod.LIVE_ENV, cfgmod.PROD_ARM_ENV,
                        cfgmod.KEY_ID_ENV, cfgmod.SECRET_ENV)}
    proc = subprocess.run(
        [sys.executable, EXECUTOR, "--mode", "live",
         "--slug", "aec-nba-lal-hou-2026-11-30", "--price", "0.50",
         "--qty", "4"],
        capture_output=True, text=True, env=env, timeout=60)
    assert proc.returncode == 2
    assert "REFUSED NOT_ARMED" in proc.stdout
    after = (open(audit_path, "rb").read()
             if os.path.exists(audit_path) else None)
    assert before == after   # byte-identical: the refusal wrote nothing
