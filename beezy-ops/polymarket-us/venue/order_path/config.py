"""Polymarket US order path configuration + the live-arming lock pattern.

Mirrors the Kalshi prop order path's lock pattern
(~/workspace/beezy/live-sniper-signals/nba/props_taker_desk/order_path),
with the venue env key renamed for this venue:

LIVE LOCK (three keys, ALL required):
  1. Environment variable PMUS_EXEC_LIVE=1 in the process env.
  2. Environment variable KALSHI_PROD_QUOTES_ARMED=1 — the shared
     venue-arming key across all beezy order paths (deliberately the
     same name as the Kalshi lanes: one owner key arms the fleet's
     production posture, each lane still needs its own env key too).
  3. The file LIVE.LOCK in this directory must be REMOVED by the owner.

Default shipped state: LIVE.LOCK present, no env vars set -> the order
path can only run in dry mode. Arming is an owner action, never a code
path: nothing in this package creates the env vars or removes the lock.

Kill switch: a file named KILL in this directory blocks all new
submissions the moment it appears (checked before every entry).

CAPS are canary-grade and refuse rather than trim: premium is
contracts x limit price (the cash committed at the limit, before
fees). An order that breaches a cap is refused with a named reason;
this path never resizes an order.
"""
import json
import os
from dataclasses import dataclass, asdict

ORDER_PATH_DIR = os.path.dirname(os.path.abspath(__file__))
LOCK_PATH = os.path.join(ORDER_PATH_DIR, "LIVE.LOCK")
KILL_PATH = os.path.join(ORDER_PATH_DIR, "KILL")
CONFIG_PATH = os.path.join(ORDER_PATH_DIR, "pmus_exec_config.json")
STATE_PATH = os.path.join(ORDER_PATH_DIR, "pmus_exec_state.json")
AUDIT_PATH = os.path.join(ORDER_PATH_DIR, "pmus_orders.jsonl")

LIVE_ENV = "PMUS_EXEC_LIVE"
PROD_ARM_ENV = "KALSHI_PROD_QUOTES_ARMED"   # shared venue-arming key

KEY_ID_ENV = "POLYMARKET_KEY_ID"
SECRET_ENV = "POLYMARKET_SECRET_KEY"


def live_armed(env=None, lock_path=LOCK_PATH):
    """True only when ALL THREE owner keys are turned. Pure function
    of the environment mapping and the lock file's existence
    (unit-tested truth table, same shape as the Kalshi lanes)."""
    env = os.environ if env is None else env
    return (env.get(LIVE_ENV) == "1"
            and env.get(PROD_ARM_ENV) == "1"
            and not os.path.exists(lock_path))


def kill_switch_active(kill_path=KILL_PATH):
    return os.path.exists(kill_path)


def keys_present(env=None):
    """Presence only — key VALUES are never read anywhere except the
    single client-construction site in venue.py, and never logged."""
    env = os.environ if env is None else env
    return bool(env.get(KEY_ID_ENV) and env.get(SECRET_ENV))


@dataclass
class PMUSExecConfig:
    # ---- canary caps (hard limits; a breach refuses with a named
    # reason, it never trims — sizing is the caller's decision and is
    # never re-derived here) ----
    max_premium_per_market_usd: float = 5.0    # contracts x limit price
    max_entries_per_night: int = 3
    max_premium_per_night_usd: float = 15.0
    night_loss_halt_usd: float = 10.0          # halt at/below -$10 night P&L
    # ---- venue behaviour ----
    preview_freshness_s: float = 120.0         # a preview older than
    # this cannot authorize a submit; re-preview instead
    fill_poll_s: float = 2.0                   # post-submit read cadence
    fill_timeout_s: float = 30.0               # IOC should settle fast;
    # after this, report the venue-read state as-is

    @classmethod
    def load(cls, path=CONFIG_PATH):
        cfg = cls()
        if os.path.exists(path):
            with open(path) as f:
                overrides = json.load(f)
            for k, v in overrides.items():
                if hasattr(cfg, k):
                    setattr(cfg, k, v)
        return cfg

    def to_json(self):
        return asdict(self)
