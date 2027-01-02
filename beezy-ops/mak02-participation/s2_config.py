"""
OPS-226 S2 target-cost participation arm configuration (`s2_config.py`).

Frozen preregistration: ~/workspace/beezy/OPS-226-S2-PREREG-2026-12-25.md
Pure configuration and validation; shares no mutable state with the control or S1 arms.
Config loading fails hard on any missing, None, wrong-typed, or out-of-range value.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import candidate as cand
from risk import RiskConfig

S2_CANDIDATE_ID = "ops226_s2_target_cost_v1"
S2_STATE_DIR = "~/workspace/beezy/mak02-participation-s2"

PAUSE_MARKER_NAME = "pause.active"


def read_pause_state(state_dir: str) -> dict | None:
    """Deliberate-pause marker (Luc's order, 2026-12-30): while
    `pause.active` exists in the state dir, the arm is intentionally down.
    The service guard will not start the runner while it exists, and the
    runner exits 0 without arming if it is started anyway (boot enable,
    manual start). Returns the marker's JSON payload, {} if the marker
    exists but is unreadable, or None when no marker exists."""
    path = os.path.join(os.path.expanduser(state_dir), PAUSE_MARKER_NAME)
    try:
        with open(path) as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return None
    except Exception:  # noqa: BLE001
        return {}
    return data if isinstance(data, dict) else {}

# Frozen preregistration constants
ENVELOPE_MAX_NET_LOSS = 500.00
PER_QUOTE_CAP = 25.00
CONCURRENT_CAP = 200.00
PER_GAME_CAP = 100.00
DAILY_SETTLED_STOP = -50.00
DAILY_INTRADAY_BRAKE = -100.00
DAILY_FILL_BUDGET = 10
BAND = (0.603, 0.90)
WINDOW_MIN_MINUTES = 10.0
WINDOW_MAX_MINUTES = 840.0
MAX_START_SPAN_HOURS = 14.0
TTL_SECONDS = 10.0
# Reserve tiers on raw NO fair when minutes_out > 120:
# (lo_inclusive, hi_inclusive, reserve_dollars), with primary boundary 0.603 inclusive
# and upper 0.85 boundary handled strictly in lookup.
RESERVE_TIERS = (
    (0.603, 0.85, 0.010),
    (0.85, 0.92, 0.005),
)
RESERVE_MIN_MINUTES_OUT = 120.0
MAX_LEG_STALENESS_S = 600.0
APPROX_ANCHOR_MAX_AGE_S = 1800.0
LASTKNOWN_CARRY_MAX_ABSENCE_S = 90.0
# Amended Dec 28, 2026 on Luc's decision (S2-FRESHNESS-AMENDMENT-2026-12-28.md):
# the old SNAPSHOT_TO_TRANSMISSION_MAX_MS = 250.0 bounded snapshot-assembly-to-
# transmission path latency (passed 0 of 15 lifetime sends); the new constant
# bounds the pricing snapshot's data age at send, in seconds.
SNAPSHOT_DATA_MAX_AGE_S = 500.0
MIN_BOOKS_PER_LEG = 3
LAST_LOOK_WINDOW_S = 3.0
S2_CONFIRM_SAFETY_MARGIN_S = 0.5  # covers venue-to-receipt + confirm call latency within the 3s window
LAST_LOOK_ADVERSE_C = 1.5
CLV_HALT_MIN_FILLS = 20
CLV_HALT_MEAN_C = -1.5
QUOTES_STOP_UTC = "2027-01-17T23:59Z"
QUOTES_STOP_TS = datetime(2027, 1, 17, 23, 59, 0, tzinfo=timezone.utc).timestamp()

RESOLVED_MIN_QTY = 2
RESOLVED_MAX_QTY = 25
REQUIRE_PROBE_CONFIRMATION = True

# Verified KXMVECROSSCATEGORY combo maker coefficient (official Kalshi fee
# schedule effective Jul 7, 2026; KXMVE fee filing Jul 12, 2026; verified
# Dec 29, 2026, W-P3); the quoter pays; fees ceiling-round to the centicent.
# Single fee coefficient for every fee calculation in the S2 stack (Astra fee
# unification, Dec 30, 2026).
VERIFIED_MAKER_FEE_COEF = 0.035


def _parse_utc_ts(raw: str) -> float:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"quotes_stop_utc must be a non-empty ISO-8601 UTC string, got {raw!r}")
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        raise ValueError(f"quotes_stop_utc must include timezone offset or 'Z': {raw!r}")
    return dt.astimezone(timezone.utc).timestamp()


def _check_finite_float(name: str, val: Any) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{name} must be a number, got {val!r}")
    f = float(val)
    if not math.isfinite(f):
        raise ValueError(f"{name} must be finite, got {val!r}")
    return f


def _check_int(name: str, val: Any) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"{name} must be an int, got {val!r}")
    return int(val)


def _check_bool(name: str, val: Any) -> bool:
    if not isinstance(val, bool):
        raise ValueError(f"{name} must be a bool, got {val!r}")
    return val


@dataclass(frozen=True)
class S2Config:
    """Frozen OPS-226 S2 configuration. Validates all invariants at construction."""

    candidate_id: str = S2_CANDIDATE_ID
    state_dir: str = S2_STATE_DIR
    sport: str = "nba"
    min_legs: int = 2
    max_legs: int | None = None
    tick: float = 0.01
    envelope_max_net_loss: float = ENVELOPE_MAX_NET_LOSS
    per_quote_cap: float = PER_QUOTE_CAP
    concurrent_cap: float = CONCURRENT_CAP
    per_game_cap: float = PER_GAME_CAP
    daily_settled_stop: float = DAILY_SETTLED_STOP
    daily_intraday_brake: float = DAILY_INTRADAY_BRAKE
    daily_fill_budget: int = DAILY_FILL_BUDGET
    band: tuple[float, float] = BAND
    window_min_minutes: float = WINDOW_MIN_MINUTES
    window_max_minutes: float = WINDOW_MAX_MINUTES
    max_start_span_hours: float = MAX_START_SPAN_HOURS
    ttl_seconds: float = TTL_SECONDS
    reserve_tiers: tuple[tuple[float, float, float], ...] = RESERVE_TIERS
    reserve_min_minutes_out: float = RESERVE_MIN_MINUTES_OUT
    max_leg_staleness_s: float = MAX_LEG_STALENESS_S
    # VENUE-age bound (now - created_ts) enforced at intake and re-checked at pop.
    intake_freshness_bound_s: float = 15.0
    approx_anchor_max_age_s: float = APPROX_ANCHOR_MAX_AGE_S
    lastknown_carry_max_absence_s: float = LASTKNOWN_CARRY_MAX_ABSENCE_S
    snapshot_data_max_age_s: float = SNAPSHOT_DATA_MAX_AGE_S
    ack_pause_after_ms: float = 500.0
    cancel_fair_fall: float = 0.005
    min_books_per_leg: int = MIN_BOOKS_PER_LEG
    last_look_window_s: float = LAST_LOOK_WINDOW_S
    last_look_adverse_c: float = LAST_LOOK_ADVERSE_C
    clv_halt_min_fills: int = CLV_HALT_MIN_FILLS
    clv_halt_mean_c: float = CLV_HALT_MEAN_C
    quotes_stop_utc: str = QUOTES_STOP_UTC
    resolved_min_qty: int = RESOLVED_MIN_QTY
    resolved_max_qty: int = RESOLVED_MAX_QTY
    fee_rate: float = VERIFIED_MAKER_FEE_COEF
    # Explicit reserve cushion of the capital layer, in dollars per contract;
    # value equals the largest per-contract fee reserve shape observed in the
    # Dec 26, 2026 demo probe (a flat $0.01/contract on a counterparty account);
    # held ONLY at the pre-send shard-cash sufficiency check, on top of the
    # predicted venue reserve; NOT a fee coefficient and never enters a fee
    # calculation, a cap's worst case, or the venue-reserve prediction the
    # canary compares against.
    fee_reserve_cushion_per_contract: float = 0.01
    # Branch B canary (Luc's order, Jan 1, 2027, 19:03 CT; Neon ruling
    # RUL-20261231-s2-tfresh-canary-coupling): while the canary_25usd.active
    # marker is present, at most this many canary quotes may be active/sent
    # at once until one venue-confirmed send clears the canary. None means
    # no canary in-flight limit (the standing regime, and the $5 canary,
    # which is bound by per_quote_cap alone).
    canary_max_in_flight: int | None = None
    require_probe_confirmation: bool = REQUIRE_PROBE_CONFIRMATION
    quoting_exchange_index: int = 1  # KXMVECROSSCATEGORY's shard, verified 2026-12-29
    shard_balance_refresh_s: float = 300.0
    metadata_cache_ttl_s: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.candidate_id, str) or not self.candidate_id.strip():
            raise ValueError("candidate_id must be a non-empty string")
        if not isinstance(self.state_dir, str) or not self.state_dir.strip():
            raise ValueError("state_dir must be a non-empty string")
        if self.sport != "nba":
            raise ValueError(f"sport must be 'nba', got {self.sport!r}")
        if _check_int("min_legs", self.min_legs) < 2:
            raise ValueError("min_legs must be >= 2")
        if self.max_legs is not None and _check_int("max_legs", self.max_legs) < self.min_legs:
            raise ValueError("max_legs must be >= min_legs")
        tick = _check_finite_float("tick", self.tick)
        if tick <= 0.0 or tick >= 1.0:
            raise ValueError("tick must be in (0, 1)")

        env = _check_finite_float("envelope_max_net_loss", self.envelope_max_net_loss)
        pq = _check_finite_float("per_quote_cap", self.per_quote_cap)
        cc = _check_finite_float("concurrent_cap", self.concurrent_cap)
        pg = _check_finite_float("per_game_cap", self.per_game_cap)
        if env <= 0.0 or pq <= 0.0 or cc <= 0.0 or pg <= 0.0:
            raise ValueError("caps and envelope must be positive")
        if pq > cc or cc > env or pg > cc:
            raise ValueError("cap hierarchy invalid (per_quote <= concurrent <= envelope, per_game <= concurrent)")

        ds = _check_finite_float("daily_settled_stop", self.daily_settled_stop)
        ib = _check_finite_float("daily_intraday_brake", self.daily_intraday_brake)
        if ds >= 0.0 or ib >= 0.0 or ib > ds:
            raise ValueError("daily_intraday_brake <= daily_settled_stop < 0 required")

        dfb = _check_int("daily_fill_budget", self.daily_fill_budget)
        if dfb <= 0:
            raise ValueError("daily_fill_budget must be > 0")

        if not isinstance(self.band, (tuple, list)) or len(self.band) != 2:
            raise ValueError(f"band must be a 2-tuple, got {self.band!r}")
        b_lo = _check_finite_float("band[0]", self.band[0])
        b_hi = _check_finite_float("band[1]", self.band[1])
        if not (0.0 < b_lo < b_hi < 1.0):
            raise ValueError(f"band must satisfy 0 < lo < hi < 1, got {self.band!r}")
        if not isinstance(self.band, tuple):
            object.__setattr__(self, "band", (b_lo, b_hi))

        w_min = _check_finite_float("window_min_minutes", self.window_min_minutes)
        w_max = _check_finite_float("window_max_minutes", self.window_max_minutes)
        if w_min <= 0.0 or w_max <= w_min:
            raise ValueError("window_min_minutes > 0 and window_max_minutes > window_min_minutes required")
        span_h = _check_finite_float("max_start_span_hours", self.max_start_span_hours)
        if span_h <= 0.0:
            raise ValueError("max_start_span_hours must be > 0")
        ttl = _check_finite_float("ttl_seconds", self.ttl_seconds)
        if ttl <= 0.0:
            raise ValueError("ttl_seconds must be > 0")

        if not isinstance(self.reserve_tiers, (tuple, list)) or not self.reserve_tiers:
            raise ValueError("reserve_tiers must be a non-empty sequence of 3-tuples")
        norm_tiers = []
        for idx, tier in enumerate(self.reserve_tiers):
            if not isinstance(tier, (tuple, list)) or len(tier) != 3:
                raise ValueError(f"reserve_tiers[{idx}] must be a 3-tuple, got {tier!r}")
            t_lo = _check_finite_float(f"reserve_tiers[{idx}][0]", tier[0])
            t_hi = _check_finite_float(f"reserve_tiers[{idx}][1]", tier[1])
            t_res = _check_finite_float(f"reserve_tiers[{idx}][2]", tier[2])
            if not (0.0 < t_lo < t_hi < 1.0) or t_res < 0.0:
                raise ValueError(f"invalid reserve tier {tier!r}")
            norm_tiers.append((t_lo, t_hi, t_res))
        object.__setattr__(self, "reserve_tiers", tuple(norm_tiers))

        _check_finite_float("reserve_min_minutes_out", self.reserve_min_minutes_out)
        if _check_finite_float("max_leg_staleness_s", self.max_leg_staleness_s) <= 0.0:
            raise ValueError("max_leg_staleness_s must be > 0")
        if _check_finite_float("intake_freshness_bound_s", self.intake_freshness_bound_s) <= 0.0:
            raise ValueError("intake_freshness_bound_s must be > 0")
        if _check_finite_float("approx_anchor_max_age_s", self.approx_anchor_max_age_s) <= 0.0:
            raise ValueError("approx_anchor_max_age_s must be > 0")
        if _check_finite_float("lastknown_carry_max_absence_s", self.lastknown_carry_max_absence_s) <= 0.0:
            raise ValueError("lastknown_carry_max_absence_s must be > 0")
        if _check_finite_float("snapshot_data_max_age_s", self.snapshot_data_max_age_s) <= 0.0:
            raise ValueError("snapshot_data_max_age_s must be > 0")
        if _check_finite_float("ack_pause_after_ms", self.ack_pause_after_ms) <= 0.0:
            raise ValueError("ack_pause_after_ms must be > 0")
        if _check_finite_float("cancel_fair_fall", self.cancel_fair_fall) <= 0.0:
            raise ValueError("cancel_fair_fall must be > 0")
        if _check_int("min_books_per_leg", self.min_books_per_leg) < 1:
            raise ValueError("min_books_per_leg must be >= 1")
        if _check_finite_float("last_look_window_s", self.last_look_window_s) <= 0.0:
            raise ValueError("last_look_window_s must be > 0")
        if _check_finite_float("last_look_adverse_c", self.last_look_adverse_c) <= 0.0:
            raise ValueError("last_look_adverse_c must be > 0")
        if _check_int("clv_halt_min_fills", self.clv_halt_min_fills) < 1:
            raise ValueError("clv_halt_min_fills must be >= 1")
        if _check_finite_float("clv_halt_mean_c", self.clv_halt_mean_c) >= 0.0:
            raise ValueError("clv_halt_mean_c must be < 0")
        _parse_utc_ts(self.quotes_stop_utc)
        r_min = _check_int("resolved_min_qty", self.resolved_min_qty)
        r_max = _check_int("resolved_max_qty", self.resolved_max_qty)
        if r_min < 2 or r_max < r_min:
            raise ValueError("resolved_min_qty >= 2 and resolved_max_qty >= resolved_min_qty required")
        fr = _check_finite_float("fee_rate", self.fee_rate)
        if fr <= 0.0 or fr >= 1.0:
            raise ValueError("fee_rate must be in (0, 1)")
        frc = _check_finite_float("fee_reserve_cushion_per_contract", self.fee_reserve_cushion_per_contract)
        if frc < 0.0 or frc >= 1.0:
            raise ValueError("fee_reserve_cushion_per_contract must be in [0, 1)")
        if self.canary_max_in_flight is not None and _check_int("canary_max_in_flight", self.canary_max_in_flight) < 1:
            raise ValueError("canary_max_in_flight must be None or >= 1")
        _check_bool("require_probe_confirmation", self.require_probe_confirmation)
        if _check_int("quoting_exchange_index", self.quoting_exchange_index) < 0:
            raise ValueError("quoting_exchange_index must be >= 0")
        if _check_finite_float("shard_balance_refresh_s", self.shard_balance_refresh_s) <= 0.0:
            raise ValueError("shard_balance_refresh_s must be > 0")

    @property
    def quotes_stop_ts(self) -> float:
        return _parse_utc_ts(self.quotes_stop_utc)

    def as_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "state_dir": self.state_dir,
            "sport": self.sport,
            "min_legs": self.min_legs,
            "max_legs": self.max_legs,
            "tick": self.tick,
            "envelope_max_net_loss": self.envelope_max_net_loss,
            "per_quote_cap": self.per_quote_cap,
            "concurrent_cap": self.concurrent_cap,
            "per_game_cap": self.per_game_cap,
            "daily_settled_stop": self.daily_settled_stop,
            "daily_intraday_brake": self.daily_intraday_brake,
            "daily_fill_budget": self.daily_fill_budget,
            "band": list(self.band),
            "window_min_minutes": self.window_min_minutes,
            "window_max_minutes": self.window_max_minutes,
            "max_start_span_hours": self.max_start_span_hours,
            "ttl_seconds": self.ttl_seconds,
            "reserve_tiers": [list(t) for t in self.reserve_tiers],
            "reserve_min_minutes_out": self.reserve_min_minutes_out,
            "max_leg_staleness_s": self.max_leg_staleness_s,
            "intake_freshness_bound_s": self.intake_freshness_bound_s,
            "approx_anchor_max_age_s": self.approx_anchor_max_age_s,
            "lastknown_carry_max_absence_s": self.lastknown_carry_max_absence_s,
            "snapshot_data_max_age_s": self.snapshot_data_max_age_s,
            "ack_pause_after_ms": self.ack_pause_after_ms,
            "cancel_fair_fall": self.cancel_fair_fall,
            "min_books_per_leg": self.min_books_per_leg,
            "last_look_window_s": self.last_look_window_s,
            "last_look_adverse_c": self.last_look_adverse_c,
            "clv_halt_min_fills": self.clv_halt_min_fills,
            "clv_halt_mean_c": self.clv_halt_mean_c,
            "quotes_stop_utc": self.quotes_stop_utc,
            "resolved_min_qty": self.resolved_min_qty,
            "resolved_max_qty": self.resolved_max_qty,
            "fee_rate": self.fee_rate,
            "fee_reserve_cushion_per_contract": self.fee_reserve_cushion_per_contract,
            "canary_max_in_flight": self.canary_max_in_flight,
            "require_probe_confirmation": self.require_probe_confirmation,
            "quoting_exchange_index": self.quoting_exchange_index,
            "shard_balance_refresh_s": self.shard_balance_refresh_s,
        }


REQUIRED_CONFIG_KEYS = (
    "envelope_max_net_loss",
    "per_quote_cap",
    "concurrent_cap",
    "per_game_cap",
    "daily_settled_stop",
    "daily_intraday_brake",
    "daily_fill_budget",
    "band",
    "window_min_minutes",
    "window_max_minutes",
    "ttl_seconds",
    "reserve_tiers",
    "max_leg_staleness_s",
    "min_books_per_leg",
    "last_look_window_s",
    "last_look_adverse_c",
    "clv_halt_min_fills",
    "clv_halt_mean_c",
    "quotes_stop_utc",
    "require_probe_confirmation",
)

_OPTIONAL_OVERRIDE_KEYS = (
    "candidate_id",
    "state_dir",
    "sport",
    "min_legs",
    "max_legs",
    "tick",
    "max_start_span_hours",
    "reserve_min_minutes_out",
    "intake_freshness_bound_s",
    "approx_anchor_max_age_s",
    "lastknown_carry_max_absence_s",
    "snapshot_data_max_age_s",
    "ack_pause_after_ms",
    "cancel_fair_fall",
    "resolved_min_qty",
    "resolved_max_qty",
    "fee_rate",
    "fee_reserve_cushion_per_contract",
    "canary_max_in_flight",
    "quoting_exchange_index",
    "shard_balance_refresh_s",
)


def default_s2_config() -> S2Config:
    """Return the frozen preregistered S2Config."""
    return S2Config()


def load_s2_config(source: dict[str, Any] | str | os.PathLike[str]) -> S2Config:
    """Load and strictly validate an S2Config from a JSON file path or dict.

    Fails hard (raises ValueError / KeyError / RuntimeError) on any missing required
    key, None value, unknown key, or malformed value. Never silently falls back to defaults.
    """
    if isinstance(source, (str, os.PathLike)):
        path = os.fspath(source)
        try:
            with open(path, encoding="utf-8") as fh:
                raw = json.load(fh)
        except Exception as exc:
            raise RuntimeError(f"failed to load S2Config from {path!r}: {exc}") from exc
    elif isinstance(source, dict):
        raw = dict(source)
    else:
        raise TypeError(f"S2Config source must be a dict or path, got {type(source).__name__}")

    if not isinstance(raw, dict):
        raise ValueError("S2Config JSON root must be an object")

    allowed_keys = set(REQUIRED_CONFIG_KEYS) | set(_OPTIONAL_OVERRIDE_KEYS)
    unknown = set(raw.keys()) - allowed_keys
    if unknown:
        raise ValueError(f"unknown S2Config keys: {sorted(unknown)}")

    for key in REQUIRED_CONFIG_KEYS:
        if key not in raw or raw[key] is None:
            raise KeyError(f"S2Config missing required field {key!r}")

    kwargs: dict[str, Any] = {}
    for key, val in raw.items():
        if key == "band":
            if not isinstance(val, (list, tuple)) or len(val) != 2:
                raise ValueError(f"band must be a 2-element sequence, got {val!r}")
            kwargs["band"] = (val[0], val[1])
        elif key == "reserve_tiers":
            if not isinstance(val, (list, tuple)) or not val:
                raise ValueError(f"reserve_tiers must be a non-empty sequence, got {val!r}")
            kwargs["reserve_tiers"] = tuple(tuple(t) for t in val)
        else:
            kwargs[key] = val

    return S2Config(**kwargs)


def reserve_cents(fair_no: float, minutes_out: float, cfg: S2Config | None = None) -> float:
    """Early-window reserve in dollars (>120 min out only), computed on raw NO fair."""
    c = default_s2_config() if cfg is None else cfg
    if minutes_out <= c.reserve_min_minutes_out:
        return 0.0
    for idx, (lo, hi, res) in enumerate(c.reserve_tiers):
        if idx == 0:
            if lo <= fair_no <= hi:
                return float(res)
        else:
            if lo < fair_no <= hi:
                return float(res)
    return 0.0


def s2_candidate_config(cfg: S2Config | None = None) -> cand.CandidateConfig:
    """Return a CandidateConfig projection for shared admission/funnel/fee helpers."""
    c = default_s2_config() if cfg is None else cfg
    return cand.CandidateConfig(
        candidate_id=c.candidate_id,
        sport=c.sport,
        min_legs=c.min_legs,
        max_legs=c.max_legs,
        tick=c.tick,
        primary_band=c.band,
        secondary_band=(c.band[1], c.band[1]),
        timing_min_minutes=c.window_min_minutes,
        timing_max_minutes=c.window_max_minutes,
        max_start_span_hours=c.max_start_span_hours,
        quote_lifetime_sec=c.ttl_seconds,
        max_leg_input_age_sec=c.max_leg_staleness_s,
        # Frozen control config's own field (candidate.py); nothing in the S2 send path reads it.
        snapshot_to_transmission_max_ms=250.0,
        ack_pause_after_ms=c.ack_pause_after_ms,
        cancel_fair_fall=c.cancel_fair_fall,
        venue_one_contract_response_documented=False,
        allowed_resolved_quantities=tuple(float(q) for q in range(c.resolved_min_qty, c.resolved_max_qty + 1)),
        fee_rate=c.fee_rate,
        max_fee_per_contract=0.02,
        min_winning_payoff_margin=0.02,
        live_arm_fraction=1.0,
        split_salt=f"{c.candidate_id}:split:v1",
        max_primary_responses=100_000,
        max_secondary_responses=0,
        max_secondary_executions=0,
        max_primary_exec_per_component=100_000,
        max_primary_exec_per_date=100_000,
        participation_failure_responses=100_000,
        secondary_max_response_share=0.0,
        secondary_max_concurrent_exposure=0.0,
    )


def s2_risk_config(cfg: S2Config | None = None) -> RiskConfig:
    """Return a RiskConfig projection matching S2's frozen limits."""
    c = default_s2_config() if cfg is None else cfg
    return RiskConfig(
        max_loss_per_quote=c.per_quote_cap,
        max_concurrent_exposure=c.concurrent_cap,
        start_lock_concurrent=c.concurrent_cap,
        shared_component_cap=c.per_game_cap,
        campaign_envelope=c.envelope_max_net_loss,
        secondary_sub_envelope=0.0,
        secondary_max_concurrent=0.0,
    )
