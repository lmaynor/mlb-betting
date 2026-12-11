"""Prop order path configuration + the live-arming lock pattern.

Cloned from the NBA game-line executor's lock pattern
(../../executor/config.py), with the env key renamed for this desk:

LIVE LOCK (three keys, ALL required):
  1. Environment variable PROP_EXEC_LIVE=1 in the process env.
  2. Environment variable KALSHI_PROD_QUOTES_ARMED=1 (also enforced
     inside mlb.execution.kalshi.client: without it the production
     client refuses to construct at all).
  3. The file LIVE.LOCK in this directory must be REMOVED by the owner.

Default shipped state: LIVE.LOCK present, no env vars set -> the order
path can only run in dry mode. Arming is an owner action, never a code
path: nothing in this package creates the env vars or removes the lock.

Kill switch: a file named KILL in this directory blocks all new
submissions the moment it appears (checked before every entry).

CAPS are canary-grade and at least as tight as the game-line
executor's: the desk's own paper caps ($50 group / $250 day) do NOT
carry over; the live caps below are the ones BRIDGE.md's canary shape
names (<= $10 per market at the touch, sized off measured capacity).
"""
import json
import os
from dataclasses import dataclass, asdict

ORDER_PATH_DIR = os.path.dirname(os.path.abspath(__file__))
LOCK_PATH = os.path.join(ORDER_PATH_DIR, "LIVE.LOCK")
KILL_PATH = os.path.join(ORDER_PATH_DIR, "KILL")
CONFIG_PATH = os.path.join(ORDER_PATH_DIR, "prop_exec_config.json")
STATE_PATH = os.path.join(ORDER_PATH_DIR, "prop_exec_state.json")

LIVE_ENV = "PROP_EXEC_LIVE"
PROD_ARM_ENV = "KALSHI_PROD_QUOTES_ARMED"   # enforced inside KalshiClient

SERIES_TICKER = "KXNBAREB"


def live_armed(env=None, lock_path=LOCK_PATH):
    """True only when ALL THREE owner keys are turned. Pure function
    of the environment mapping and the lock file's existence
    (unit-tested, same truth table as the game-line executor)."""
    env = os.environ if env is None else env
    return (env.get(LIVE_ENV) == "1"
            and env.get(PROD_ARM_ENV) == "1"
            and not os.path.exists(lock_path))


def kill_switch_active(kill_path=KILL_PATH):
    return os.path.exists(kill_path)


@dataclass
class PropExecConfig:
    # ---- canary caps (hard limits; a breach refuses with a named
    # reason, it never trims — sizing comes from the desk's decision
    # rows as-is and is never re-derived here) ----
    max_usd_per_market: float = 10.0      # contracts x limit price
    max_entries_per_slate: int = 5
    max_stake_per_slate_usd: float = 40.0
    daily_loss_halt_usd: float = 20.0     # halt at/below -$20 day P&L
    # ---- venue behaviour (mirrors the game-line executor) ----
    geo_block_retries: int = 3            # fresh-connection retries
    fill_read_lag_s: float = 2.5          # Kalshi read-after-write lag
    fill_poll_s: float = 2.5              # fill polling cadence
    fill_timeout_s: float = 120.0         # then report RESTING/PARTIAL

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
