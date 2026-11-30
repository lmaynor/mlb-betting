"""Executor configuration + the live-arming lock pattern.

LIVE LOCK (two keys, both required, plus the Kalshi client's own arm):
  1. Environment variable NBA_EXEC_LIVE=1 in the executor process env.
  2. The file LIVE.LOCK in this directory must be REMOVED by the owner.
  3. The production Kalshi client additionally requires
     KALSHI_PROD_QUOTES_ARMED=1 (mlb.execution.kalshi.client); without it
     the client refuses to construct for production-quotes at all.

Default shipped state: LIVE.LOCK present, no env vars set -> the executor
can only run in shadow mode. Arming is an owner action, never a code path:
nothing in this package creates the env vars or removes the lock.

Kill switch: a file named KILL in this directory halts all NEW entries
the moment it appears (checked before every entry). Exits and settlement
handling continue. Removing KILL resumes entries (subject to other halts).
"""
import json
import os
from dataclasses import dataclass, field, asdict

EXEC_DIR = os.path.dirname(os.path.abspath(__file__))
LOCK_PATH = os.path.join(EXEC_DIR, "LIVE.LOCK")
KILL_PATH = os.path.join(EXEC_DIR, "KILL")
CONFIG_PATH = os.path.join(EXEC_DIR, "executor_config.json")
STATE_PATH = os.path.join(EXEC_DIR, "nba_exec_state.json")

LIVE_ENV = "NBA_EXEC_LIVE"
PROD_ARM_ENV = "KALSHI_PROD_QUOTES_ARMED"   # enforced inside KalshiClient


def live_armed(env=None, lock_path=LOCK_PATH):
    """True only when BOTH owner keys are turned. Pure function of the
    environment mapping and the lock file's existence (unit-tested)."""
    env = os.environ if env is None else env
    return (env.get(LIVE_ENV) == "1"
            and env.get(PROD_ARM_ENV) == "1"
            and not os.path.exists(lock_path))


def kill_switch_active(kill_path=KILL_PATH):
    return os.path.exists(kill_path)


@dataclass
class ExecutorConfig:
    # ---- signal / entry gates (mirror nba_paper_desk.py) ----
    qual_dwp_c: float = 5.0          # >= 5c WP jump to signal
    entry_buffer_c: float = 2.0      # stale must exceed round-trip fee + this
    price_min: float = 0.15
    price_max: float = 0.88
    depth_min_usd: float = 250.0
    notional_usd: float = 10.0
    fill_delay_s: float = 2.5
    max_entries_per_game: int = 3
    # ---- exits ----
    time_stop_s: float = 120.0
    adverse_stop_c: float = 8.0      # live-session ruling: -8c adverse stop
    adverse_stop_enabled: bool = True
    # ---- live risk caps (owner-visible; profits are NEVER recycled
    # into size: notional_usd is fixed regardless of balance or P&L) ----
    canary_enabled: bool = True
    canary_contracts: int = 3        # first live entry after arming
    per_trade_contracts_cap: int = 100
    max_entries_per_day: int = 6
    daily_loss_halt_usd: float = 15.0   # halt entries at/below -$15 day P&L
    # ---- BestBook witness (shadow mode only; see witness.py) ----
    # When True AND a witness is attached, the witness view governs
    # shadow entry decisions and every decision logs both views.
    # Execution truth (fills, depth) always stays on the Kalshi tape.
    shadow_witness: bool = False
    # ---- venue behaviour ----
    geo_block_retries: int = 3       # fresh-connection retries on geo-403
    geo_block_cooldown_s: float = 300.0  # entries paused after a geo-block
    fill_read_lag_s: float = 2.5     # Kalshi read-after-write lag (verified)
    # ---- desk-parity mode (replay test): turns OFF every live-only rule
    # so decisions can be compared trade-for-trade with the paper desk ----
    parity_mode: bool = False

    def __post_init__(self):
        # Parity adjustments apply on EVERY construction path, not
        # only load(): a directly-constructed parity config must never
        # leak live-only rules into a desk comparison (the first
        # replay pass diverged exactly this way — adverse stops fired
        # in what was labelled a parity run).
        if self.parity_mode:
            self.adverse_stop_enabled = False
            self.canary_enabled = False
            self.max_entries_per_day = 10 ** 9
            self.daily_loss_halt_usd = 10 ** 9

    @classmethod
    def load(cls, path=CONFIG_PATH):
        cfg = cls()
        if os.path.exists(path):
            with open(path) as f:
                overrides = json.load(f)
            for k, v in overrides.items():
                if hasattr(cfg, k):
                    setattr(cfg, k, v)
        if cfg.parity_mode:
            cfg.adverse_stop_enabled = False
            cfg.canary_enabled = False
            cfg.max_entries_per_day = 10 ** 9
            cfg.daily_loss_halt_usd = 10 ** 9
        return cfg

    def to_json(self):
        return asdict(self)
