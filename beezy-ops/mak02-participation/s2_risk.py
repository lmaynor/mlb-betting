"""
OPS-226 S2 worst-case bound and durable atomic caps ledger (`s2_risk.py`).

Implements:
  * `fee_bound(count, price)`: reuses frozen `candidate.fee_max` by import; fails hard
    on unknown/missing/non-finite fee inputs rather than defaulting to zero.
  * `bound_contracts(target_cost, no_price)`: the fee-schedule-free fractional
    upper bound `ceil2(T / (1 - p)) = ceil(100 * T / (1 - p)) / 100`, computed
    in exact Decimal arithmetic (`ROUND_CEILING` to 0.01 contracts) and unified
    across fee-inclusive and fee-exclusive target-cost RFQs per ruling
    `RUL-20261231-s2-readback-restart` Q2. For any requester fee `f_req >= 0`,
    `N_venue <= T / ((1 - p) + f_req) <= T / (1 - p) <= ceil2(T / (1 - p))`
    (e.g. T=$1.00, no_price=0.69 -> bound 3.23; Dec 31 venue read-back 3.07).
    The $25 cap and post-send read-back authority are unchanged.
  * `worst_case(count, price)`: `count * price + fee_bound(count, price)`.
  * `fee_cushion(count, cfg=None)`: explicit capital-layer reserve cushion
    (`count * cfg.fee_reserve_cushion_per_contract`), rounded to 4dp; NOT a fee
    and excluded from `fee_bound`, `worst_case`, and the predicted venue reserve.
  * `reserve_requirement(count, price, cfg=None)`: shard-cash holding
    requirement (`worst_case(count, price) + fee_cushion(count)`).
  * `pre_quote_check(shape, T_or_C, price)`: checks shape validity and `WC <= $25.00`.
  * `S2RiskLedger`: SQLite WAL store in S2's own state dir enforcing atomic
    check-and-commit under a single `RLock` + `BEGIN IMMEDIATE` transaction for:
      - per-quote cap ($25)
      - concurrent open worst case ($200)
      - per-game_key concurrent AND cumulative worst case ($100)
      - active slate enforcement (one ET slate date at a time)
      - daily settled P&L stop (-$50) and intraday settled-minus-open brake (-$100)
      - daily fill budget (10 fills/day pacing stop)
      - campaign envelope halt (cumulative net P&L <= -$500)
      - durable integrity halt
"""

from __future__ import annotations

import json
import math
import os
import sqlite3
import threading
import time
from datetime import datetime
from decimal import Decimal, ROUND_CEILING, localcontext
from typing import Iterable

import candidate as cand
from s2_config import (
    S2Config,
    default_s2_config,
    s2_candidate_config,
)

EPS = 1e-9

REJ_INTEGRITY_HALT = "REJ_S2_INTEGRITY_HALT"
REJ_ENVELOPE_HALT = "REJ_S2_ENVELOPE_HALT"
REJ_DAILY_FILL_BUDGET = "REJ_S2_DAILY_FILL_BUDGET"
REJ_DAILY_SETTLED_STOP = "REJ_S2_DAILY_SETTLED_STOP"
REJ_DAILY_INTRADAY_BRAKE = "REJ_S2_DAILY_INTRADAY_BRAKE"
REJ_PER_QUOTE_CAP = "REJ_S2_PER_QUOTE_CAP"
REJ_CONCURRENT_CAP = "REJ_S2_CONCURRENT_CAP"
REJ_GAME_CONCURRENT_CAP = "REJ_S2_GAME_CONCURRENT_CAP"
REJ_GAME_CUMULATIVE_CAP = "REJ_S2_GAME_CUMULATIVE_CAP"
REJ_SLATE_ACTIVE = "REJ_S2_SLATE_ACTIVE"
REJ_INVALID_INPUT = "REJ_S2_INVALID_INPUT"

_BASE_CAND_CFG = s2_candidate_config()

_SCHEMA = """
CREATE TABLE IF NOT EXISTS risk_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS risk_quotes (
    quote_id TEXT PRIMARY KEY,
    rfq_id TEXT NOT NULL UNIQUE,
    event_date TEXT NOT NULL,
    day_key TEXT NOT NULL,
    games_json TEXT NOT NULL,
    shape TEXT NOT NULL,
    price REAL NOT NULL,
    c_bound INTEGER NOT NULL,
    readback_count INTEGER,
    reserved_fee REAL NOT NULL,
    reserved_wc REAL NOT NULL,
    executed_qty REAL,
    executed_fee REAL,
    executed_wc REAL,
    state TEXT NOT NULL,        -- reserved | open_position | settled | released
    created_ts REAL NOT NULL,
    updated_ts REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_risk_quotes_state ON risk_quotes(state);

CREATE TABLE IF NOT EXISTS risk_positions (
    position_id TEXT PRIMARY KEY,
    quote_id TEXT NOT NULL,
    rfq_id TEXT NOT NULL,
    event_date TEXT NOT NULL,
    fill_day TEXT NOT NULL,
    games_json TEXT NOT NULL,
    price REAL NOT NULL,
    quantity REAL NOT NULL,
    fee_actual REAL NOT NULL,
    worst_case REAL NOT NULL,
    state TEXT NOT NULL,        -- open | settled
    outcome TEXT,
    cashflow REAL,
    settled_day TEXT,
    created_ts REAL NOT NULL,
    settled_ts REAL
);
CREATE INDEX IF NOT EXISTS ix_risk_positions_state ON risk_positions(state);
CREATE INDEX IF NOT EXISTS ix_risk_positions_fill_day ON risk_positions(fill_day);
CREATE INDEX IF NOT EXISTS ix_risk_positions_settled_day ON risk_positions(settled_day);
"""


def _et_day(ts: float) -> str:
    return datetime.fromtimestamp(float(ts), cand.ET).date().isoformat()


def contracts_to_hundredths(raw: object) -> int | None:
    """Convert a positive finite contract count with <=2 decimal places to integer hundredths.

    1.00 contract -> 100; 21.39 -> 2139. Rejects values with >2 decimal places (beyond
    1e-9 tolerance), non-positive values, booleans, and non-finite inputs.
    """
    if raw is None or raw == "" or isinstance(raw, bool):
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val <= 0.0:
        return None
    scaled = val * 100.0
    rounded = round(scaled)
    if abs(scaled - rounded) > 1e-9 or rounded <= 0:
        return None
    return int(rounded)


def hundredths_to_contracts(hundredths: int) -> float:
    """Convert integer hundredths back to an exact 2-decimal contract float."""
    return round(int(hundredths) / 100.0, 2)


def _validate_positive_finite(name: str, val: float) -> float:
    if val is None or isinstance(val, bool):
        raise ValueError(f"{name} is missing or invalid: {val!r}")
    f = float(val)
    if not math.isfinite(f) or f <= 0.0:
        raise ValueError(f"{name} must be finite and > 0, got {val!r}")
    return f


def _validate_price(price: float) -> float:
    if price is None or isinstance(price, bool):
        raise ValueError(f"price is missing or invalid: {price!r}")
    p = float(price)
    if not math.isfinite(p) or p <= 0.0 or p >= 1.0:
        raise ValueError(f"price must be in (0, 1), got {price!r}")
    return p


def fee_bound(
    count: float | int,
    price: float,
    cfg: S2Config | cand.CandidateConfig | None = None,
) -> float:
    """Estate's exact conservative fee expression imported from frozen `candidate.fee_max`.

    Fails hard on unknown, missing, or non-finite inputs instead of defaulting to zero.
    """
    c_val = _validate_positive_finite("count", count)
    p_val = _validate_price(price)
    if cfg is None:
        cand_cfg = _BASE_CAND_CFG
    elif isinstance(cfg, S2Config):
        cand_cfg = s2_candidate_config(cfg)
    else:
        cand_cfg = cfg
    return float(cand.fee_max(c_val, p_val, cand_cfg))


# Target-cost planning bound (RUL-20261231-s2-readback-restart Q2):
# For a target-cost RFQ at our NO quote price p (counter price 1 - p), the
# requester's fee schedule f_req is unobservable pre-send. For any
# non-negative requester fee f_req >= 0, the venue enforces
# N * ((1 - p) + f_req) <= T, so
#
#     N_venue <= T / ((1 - p) + f_req) <= T / (1 - p) <= ceil2(T / (1 - p))
#
# where ceil2(x) = ceil(100 * x) / 100 in exact Decimal arithmetic
# (ROUND_CEILING to 0.01 contracts), unified across both fee-inclusive and
# fee-exclusive target-cost RFQs. This replaces the Dec 31 dual-fee-schedule
# estimator (303d3c3), which still hard-coded an unobservable requester fee
# floor. On the Dec 31, 2026 live cell (T=$1.00, no_price=0.69), the bound is
# ceil2(1.00 / 0.31) = 3.23 while the venue read back 3.07. The post-send
# `no_contracts_fp` read-back remains the authority, and any read-back count
# or worst case above the plan or the cap deletes the quote and halts. Our
# own maker fee (0.035) still applies in `fee_bound` / `worst_case`, which price
# OUR exposure on the contracts; it plays no part in bounding N_venue.


def venue_derived_count(
    target_cost: float,
    no_price: float,
    fee_rate: float | None = None,
    *,
    excludes_fees: bool = False,
) -> float:
    """Fee-schedule-free fractional upper bound `ceil2(T / (1 - no_price))`.

    Computed in exact Decimal arithmetic with `ROUND_CEILING` to `0.01`
    contracts, unified across fee-inclusive and fee-exclusive target-cost RFQs
    per ruling `RUL-20261231-s2-readback-restart` Q2.

    Both `fee_rate` and `excludes_fees` are retained in the signature for
    call-site compatibility and are intentionally unused for the count because
    the requester's fee schedule is unobservable pre-send and the bound must
    cover the supremum at `f_req = 0`.
    """
    del fee_rate, excludes_fees
    t_val = _validate_positive_finite("target_cost", target_cost)
    p_val = _validate_price(no_price)
    t_dec = Decimal(str(t_val))
    counter_dec = Decimal("1") - Decimal(str(p_val))
    with localcontext() as ctx:
        ctx.rounding = ROUND_CEILING
        ratio = t_dec / counter_dec
    return float(ratio.quantize(Decimal("0.01"), rounding=ROUND_CEILING))


def bound_contracts(
    target_cost: float,
    no_price: float,
    fee_rate: float | None = None,
    *,
    excludes_fees: bool = False,
) -> float:
    """Planning contract upper bound for a target-cost quote: `ceil2(T / (1 - p))`.

    Unified across fee-inclusive and fee-exclusive target-cost RFQs per ruling
    `RUL-20261231-s2-readback-restart` Q2 (see `venue_derived_count`). Both
    `fee_rate` and `excludes_fees` are retained for call-site compatibility and
    are intentionally unused for the count because the requester's fee schedule
    is unobservable pre-send and the bound must cover the supremum at
    `f_req = 0`. The $25 per-quote cap and post-send read-back enforcement are
    unchanged.
    """
    return venue_derived_count(target_cost, no_price, fee_rate=fee_rate, excludes_fees=excludes_fees)


def _count_for_store(count: float | int) -> int | float:
    """Exact storage form for a planning count: int when integral, else the 2dp float.

    SQLite's INTEGER-affinity column stores a non-integral value as REAL
    losslessly, so a fractional venue-derived count (e.g. 26.88) round-trips
    exactly while legacy integral counts stay ints.
    """
    f = float(count)
    return int(f) if f == int(f) else round(f, 2)


def worst_case(
    count: float | int,
    price: float,
    cfg: S2Config | cand.CandidateConfig | None = None,
) -> float:
    """Worst-case exposure in dollars: `count * price + fee_bound(count, price)`.

    The fee line is the verified maker fee at `S2Config.fee_rate` and excludes
    the reserve cushion by design.
    """
    c_val = _validate_positive_finite("count", count)
    p_val = _validate_price(price)
    fb = fee_bound(c_val, p_val, cfg=cfg)
    return round(c_val * p_val + fb, 4)


def fee_cushion(
    count: float | int,
    cfg: S2Config | None = None,
) -> float:
    """Explicit capital-layer reserve cushion in dollars:
    count * cfg.fee_reserve_cushion_per_contract, rounded to 4dp.
    NOT a fee: never part of fee_bound, worst_case, or the predicted
    venue reserve. Held only at the pre-send shard-cash check."""
    c_val = _validate_positive_finite("count", count)
    if cfg is None:
        s2_cfg = default_s2_config()
    elif isinstance(cfg, S2Config):
        s2_cfg = cfg
    else:
        raise TypeError(f"cfg must be an S2Config or None, got {type(cfg).__name__}")
    return round(c_val * s2_cfg.fee_reserve_cushion_per_contract, 4)


def reserve_requirement(
    count: float | int,
    price: float,
    cfg: S2Config | None = None,
) -> float:
    """Shard-cash holding requirement for a quote:
    worst_case(count, price) + fee_cushion(count). The predicted venue
    reserve is worst_case alone (principal + verified maker fee); the
    requirement adds the named cushion as a separate line."""
    wc = worst_case(count, price, cfg=cfg)
    cushion = fee_cushion(count, cfg=cfg)
    return round(wc + cushion, 4)


def worst_case_with_fee(
    count: float | int,
    price: float,
    fee_actual: float | None,
    cfg: S2Config | cand.CandidateConfig | None = None,
) -> float:
    """Conservative worst-case exposure given an optional reported fee.

    When `fee_actual` is None, falls back to `fee_bound(count, price)` (never 0).
    """
    c_val = _validate_positive_finite("count", count)
    p_val = _validate_price(price)
    if fee_actual is None:
        eff_fee = fee_bound(c_val, p_val, cfg=cfg)
    else:
        if isinstance(fee_actual, bool):
            raise ValueError(f"invalid fee_actual: {fee_actual!r}")
        eff_fee = float(fee_actual)
        if not math.isfinite(eff_fee) or eff_fee < 0.0:
            raise ValueError(f"invalid fee_actual: {fee_actual!r}")
    return round(c_val * p_val + eff_fee, 4)


def pre_quote_check(
    shape: str,
    T_or_C: float | int,
    price: float,
    *,
    cfg: S2Config | None = None,
    excludes_fees: bool = False,
) -> tuple[bool, float, float]:
    """Evaluate S2 pre-quote worst-case bound against the $25 per-quote cap.

    Returns `(allowed, C_bound, WC)`:
      * `shape == "target_cost"`: `C_bound = bound_contracts(T, price)` (the
        unified `ceil2(T / (1 - price))` planning upper bound per
        `RUL-20261231-s2-readback-restart` Q2),
        `WC = worst_case(C_bound, price)`, `allowed = (WC <= cap)`.
      * `shape == "resolved"`: `C_bound = int(C)` (must be an integer in `2..25`),
        `WC = worst_case(C_bound, price)`, `allowed = (2 <= C <= 25 and WC <= cap)`.
    """
    c = default_s2_config() if cfg is None else cfg
    p_val = _validate_price(price)
    if shape == "target_cost":
        c_bound = bound_contracts(float(T_or_C), p_val, excludes_fees=excludes_fees)
        wc = worst_case(c_bound, p_val, cfg=c)
        return wc <= c.per_quote_cap + EPS, c_bound, wc
    if shape == "resolved":
        if T_or_C is None or isinstance(T_or_C, bool):
            raise ValueError(f"resolved quantity missing/invalid: {T_or_C!r}")
        q_f = float(T_or_C)
        if not math.isfinite(q_f) or q_f <= 0.0 or abs(q_f - round(q_f)) > 1e-9:
            return False, 0, 0.0
        q_int = int(round(q_f))
        wc = worst_case(q_int, p_val, cfg=c)
        in_range = c.resolved_min_qty <= q_int <= c.resolved_max_qty
        return in_range and (wc <= c.per_quote_cap + EPS), q_int, wc
    raise ValueError(f"unknown S2 request shape {shape!r}")


class S2RiskLedger:
    """Durable SQLite WAL caps ledger for OPS-226 S2.

    Every check-and-commit, read-back update, execution booking, settlement, and
    release runs atomically under `self._lock` and an exclusive SQLite transaction.
    """

    def __init__(self, path: str, cfg: S2Config | None = None):
        self.path = os.path.expanduser(path)
        self.cfg = default_s2_config() if cfg is None else cfg
        if self.path != ":memory:":
            parent = os.path.dirname(os.path.abspath(self.path))
            if parent:
                os.makedirs(parent, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ---- meta / halt state helpers --------------------------------------------------
    def _meta_get_locked(self, key: str) -> str | None:
        row = self._conn.execute("SELECT value FROM risk_meta WHERE key = ?", (key,)).fetchone()
        return None if row is None else str(row["value"])

    def _meta_set_locked(self, key: str, value: str) -> None:
        self._conn.execute(
            "INSERT INTO risk_meta (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )

    def _meta_del_locked(self, key: str) -> None:
        self._conn.execute("DELETE FROM risk_meta WHERE key = ?", (key,))

    @property
    def integrity_halted(self) -> bool:
        with self._lock:
            return self._meta_get_locked("integrity_halt") is not None

    @property
    def integrity_halt_reason(self) -> str | None:
        with self._lock:
            return self._meta_get_locked("integrity_halt")

    @property
    def envelope_halted(self) -> bool:
        with self._lock:
            return self._meta_get_locked("envelope_halt") is not None

    def trip_integrity_halt(self, reason: str) -> None:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                if self._meta_get_locked("integrity_halt") is None:
                    self._meta_set_locked("integrity_halt", str(reason))
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def clear_integrity_halt(self) -> None:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                self._meta_del_locked("integrity_halt")
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    # ---- recomputed accounting views ------------------------------------------------
    def _concurrent_exposure_locked(self) -> float:
        q_sum = float(
            self._conn.execute(
                "SELECT COALESCE(SUM(reserved_wc), 0.0) FROM risk_quotes WHERE state = 'reserved'"
            ).fetchone()[0]
        )
        p_sum = float(
            self._conn.execute(
                "SELECT COALESCE(SUM(worst_case), 0.0) FROM risk_positions WHERE state = 'open'"
            ).fetchone()[0]
        )
        return round(q_sum + p_sum, 4)

    def _open_positions_wc_locked(self) -> float:
        p_sum = float(
            self._conn.execute(
                "SELECT COALESCE(SUM(worst_case), 0.0) FROM risk_positions WHERE state = 'open'"
            ).fetchone()[0]
        )
        return round(p_sum, 4)

    def _game_exposures_locked(self) -> tuple[dict[str, float], dict[str, float]]:
        concurrent: dict[str, float] = {}
        cumulative: dict[str, float] = {}
        for row in self._conn.execute(
            "SELECT games_json, reserved_wc FROM risk_quotes WHERE state = 'reserved'"
        ).fetchall():
            wc = float(row["reserved_wc"])
            for g in json.loads(row["games_json"]):
                concurrent[g] = concurrent.get(g, 0.0) + wc
                cumulative[g] = cumulative.get(g, 0.0) + wc
        for row in self._conn.execute(
            "SELECT games_json, worst_case, state FROM risk_positions"
        ).fetchall():
            wc = float(row["worst_case"])
            st = str(row["state"])
            for g in json.loads(row["games_json"]):
                cumulative[g] = cumulative.get(g, 0.0) + wc
                if st == "open":
                    concurrent[g] = concurrent.get(g, 0.0) + wc
        return (
            {g: round(v, 4) for g, v in concurrent.items()},
            {g: round(v, 4) for g, v in cumulative.items()},
        )

    def _active_slates_locked(self) -> set[str]:
        slates: set[str] = set()
        for row in self._conn.execute(
            "SELECT DISTINCT event_date FROM risk_quotes WHERE state = 'reserved'"
        ).fetchall():
            if row["event_date"]:
                slates.add(str(row["event_date"]))
        for row in self._conn.execute(
            "SELECT DISTINCT event_date FROM risk_positions WHERE state = 'open'"
        ).fetchall():
            if row["event_date"]:
                slates.add(str(row["event_date"]))
        return slates

    def _cumulative_net_pnl_locked(self) -> float:
        val = float(
            self._conn.execute(
                "SELECT COALESCE(SUM(cashflow), 0.0) FROM risk_positions WHERE state = 'settled' AND cashflow IS NOT NULL"
            ).fetchone()[0]
        )
        return round(val, 4)

    def _daily_settled_pnl_locked(self, day_key: str) -> float:
        val = float(
            self._conn.execute(
                "SELECT COALESCE(SUM(cashflow), 0.0) FROM risk_positions "
                "WHERE state = 'settled' AND settled_day = ? AND cashflow IS NOT NULL",
                (day_key,),
            ).fetchone()[0]
        )
        return round(val, 4)

    def _fills_on_day_locked(self, day_key: str) -> int:
        return int(
            self._conn.execute(
                "SELECT COUNT(*) FROM risk_positions WHERE fill_day = ?",
                (day_key,),
            ).fetchone()[0]
        )

    def _evaluate_stops_locked(self, day_key: str) -> dict[str, str | None]:
        net_pnl = self._cumulative_net_pnl_locked()
        if net_pnl <= -self.cfg.envelope_max_net_loss + EPS:
            if self._meta_get_locked("envelope_halt") is None:
                self._meta_set_locked(
                    "envelope_halt",
                    f"cumulative net PnL {net_pnl:.2f} <= -{self.cfg.envelope_max_net_loss:.2f}",
                )

        settled_day = self._daily_settled_pnl_locked(day_key)
        open_wc = self._open_positions_wc_locked()
        intraday_pnl = round(settled_day - open_wc, 4)
        fills_today = self._fills_on_day_locked(day_key)

        if settled_day <= self.cfg.daily_settled_stop + EPS:
            self._meta_set_locked(f"daily_settled_stop:{day_key}", f"{settled_day:.4f}")
        if intraday_pnl <= self.cfg.daily_intraday_brake + EPS:
            self._meta_set_locked(f"daily_intraday_brake:{day_key}", f"{intraday_pnl:.4f}")
        if fills_today >= self.cfg.daily_fill_budget:
            self._meta_set_locked(f"daily_fill_budget:{day_key}", str(fills_today))

        return {
            "integrity_halt": self._meta_get_locked("integrity_halt"),
            "envelope_halt": self._meta_get_locked("envelope_halt"),
            "daily_settled_stop": self._meta_get_locked(f"daily_settled_stop:{day_key}"),
            "daily_intraday_brake": self._meta_get_locked(f"daily_intraday_brake:{day_key}"),
            "daily_fill_budget": self._meta_get_locked(f"daily_fill_budget:{day_key}"),
        }

    # ---- public read APIs -----------------------------------------------------------
    def snapshot(self, now: float | None = None) -> dict:
        day_key = _et_day(time.time() if now is None else now)
        with self._lock:
            g_conc, g_cum = self._game_exposures_locked()
            settled_day = self._daily_settled_pnl_locked(day_key)
            open_wc = self._open_positions_wc_locked()
            return {
                "day_key": day_key,
                "concurrent_wc": self._concurrent_exposure_locked(),
                "open_positions_wc": open_wc,
                "game_concurrent_wc": g_conc,
                "game_cumulative_wc": g_cum,
                "cumulative_net_pnl": self._cumulative_net_pnl_locked(),
                "daily_settled_pnl": settled_day,
                "daily_intraday_pnl": round(settled_day - open_wc, 4),
                "fills_today": self._fills_on_day_locked(day_key),
                "active_slates": sorted(self._active_slates_locked()),
                "integrity_halt": self._meta_get_locked("integrity_halt"),
                "envelope_halt": self._meta_get_locked("envelope_halt"),
                "daily_settled_stopped": self._meta_get_locked(f"daily_settled_stop:{day_key}") is not None,
                "daily_intraday_braked": self._meta_get_locked(f"daily_intraday_brake:{day_key}") is not None,
                "daily_fill_budget_stopped": self._meta_get_locked(f"daily_fill_budget:{day_key}") is not None,
            }

    def fills_budget_stop_days(self) -> list[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT key FROM risk_meta WHERE key LIKE 'daily_fill_budget:%' ORDER BY key ASC"
            ).fetchall()
        return [str(r["key"]).split(":", 1)[1] for r in rows]

    def _check_locked(
        self,
        *,
        wc: float,
        games: Iterable[str],
        event_date: str,
        day_key: str,
    ) -> tuple[bool, str]:
        stops = self._evaluate_stops_locked(day_key)
        if stops["integrity_halt"] is not None:
            return False, REJ_INTEGRITY_HALT
        if stops["envelope_halt"] is not None:
            return False, REJ_ENVELOPE_HALT
        if stops["daily_fill_budget"] is not None:
            return False, REJ_DAILY_FILL_BUDGET
        if stops["daily_settled_stop"] is not None:
            return False, REJ_DAILY_SETTLED_STOP
        if stops["daily_intraday_brake"] is not None:
            return False, REJ_DAILY_INTRADAY_BRAKE

        if wc > self.cfg.per_quote_cap + EPS:
            return False, REJ_PER_QUOTE_CAP

        for active_date in self._active_slates_locked():
            if active_date != str(event_date):
                return False, REJ_SLATE_ACTIVE

        conc = self._concurrent_exposure_locked()
        if conc + wc > self.cfg.concurrent_cap + EPS:
            return False, REJ_CONCURRENT_CAP

        settled_net_loss = max(0.0, -self._cumulative_net_pnl_locked())
        if settled_net_loss + conc + wc > self.cfg.envelope_max_net_loss + EPS:
            return False, REJ_ENVELOPE_HALT

        g_conc, g_cum = self._game_exposures_locked()
        for g in games:
            if g_conc.get(g, 0.0) + wc > self.cfg.per_game_cap + EPS:
                return False, REJ_GAME_CONCURRENT_CAP
            if g_cum.get(g, 0.0) + wc > self.cfg.per_game_cap + EPS:
                return False, REJ_GAME_CUMULATIVE_CAP

        return True, ""

    def check(
        self,
        *,
        shape: str,
        T_or_C: float | int,
        price: float,
        games: Iterable[str],
        event_date: str,
        now: float | None = None,
        excludes_fees: bool = False,
    ) -> tuple[bool, str, float, float]:
        """Pure atomic check under lock (for decision-time evaluation without committing)."""
        cur_now = time.time() if now is None else float(now)
        day_key = _et_day(cur_now)
        try:
            pq_ok, c_bound, wc = pre_quote_check(shape, T_or_C, price, cfg=self.cfg, excludes_fees=excludes_fees)
        except ValueError:
            return False, REJ_INVALID_INPUT, 0, 0.0
        if not pq_ok:
            return False, REJ_PER_QUOTE_CAP, c_bound, wc
        with self._lock:
            ok, reason = self._check_locked(
                wc=wc,
                games=list(games),
                event_date=str(event_date),
                day_key=day_key,
            )
        return ok, reason, c_bound, wc

    def check_and_reserve(
        self,
        *,
        quote_id: str,
        rfq_id: str,
        shape: str,
        T_or_C: float | int,
        price: float,
        games: Iterable[str],
        event_date: str,
        now: float | None = None,
        excludes_fees: bool = False,
    ) -> tuple[bool, str, float, float, float]:
        """Atomically check all caps/stops and persist a quote reservation.

        Returns `(allowed, reason, c_bound, reserved_fee, reserved_wc)`.
        """
        cur_now = time.time() if now is None else float(now)
        day_key = _et_day(cur_now)
        game_list = sorted({str(g) for g in games})
        try:
            pq_ok, c_bound, wc = pre_quote_check(shape, T_or_C, price, cfg=self.cfg, excludes_fees=excludes_fees)
            res_fee = fee_bound(c_bound, price, cfg=self.cfg) if c_bound > 0 else 0.0
        except ValueError:
            return False, REJ_INVALID_INPUT, 0, 0.0, 0.0
        if not pq_ok:
            return False, REJ_PER_QUOTE_CAP, c_bound, res_fee, wc

        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                ok, reason = self._check_locked(
                    wc=wc,
                    games=game_list,
                    event_date=str(event_date),
                    day_key=day_key,
                )
                if not ok:
                    self._conn.rollback()
                    return False, reason, c_bound, res_fee, wc
                self._conn.execute(
                    """
                    INSERT INTO risk_quotes (
                        quote_id, rfq_id, event_date, day_key, games_json, shape,
                        price, c_bound, reserved_fee, reserved_wc, state, created_ts, updated_ts
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'reserved', ?, ?)
                    """,
                    (
                        str(quote_id),
                        str(rfq_id),
                        str(event_date),
                        day_key,
                        json.dumps(game_list),
                        str(shape),
                        float(price),
                        _count_for_store(c_bound),
                        float(res_fee),
                        float(wc),
                        cur_now,
                        cur_now,
                    ),
                )
                self._conn.commit()
                return True, "", c_bound, res_fee, wc
            except Exception:
                self._conn.rollback()
                raise

    def record_readback(self, quote_id: str, readback_hundredths: int, now: float | None = None) -> None:
        """Persist venue read-back count and true up the local reserve (two-stage contract).

        Mandatory two-stage reserve contract per ruling
        `RUL-20261231-s2-readback-restart` Q2:
          1. Pre-send: gate against the per-quote cap and reserve locally on
             `bound_contracts = ceil2(T / (1 - p))`.
          2. Post-read-back: on a passing read-back, record `readback_count` as
             exact integer hundredths (e.g. 3.07 -> 307) and true up the row's
             `reserved_fee` and `reserved_wc` to `rb_contracts =
             hundredths_to_contracts(readback_hundredths)` in the same
             `BEGIN IMMEDIATE` transaction so the canary's exact-cent reserve
             match compares the trued-up reserve against Kalshi's actual held
             collateral. If the quote row does not exist, 0 rows are affected.
        """
        if isinstance(readback_hundredths, bool) or not isinstance(readback_hundredths, int) or readback_hundredths <= 0:
            raise ValueError(f"readback_hundredths must be a positive int, got {readback_hundredths!r}")
        cur_now = time.time() if now is None else float(now)
        rb_contracts = hundredths_to_contracts(readback_hundredths)
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                row = self._conn.execute(
                    "SELECT price FROM risk_quotes WHERE quote_id = ?",
                    (str(quote_id),),
                ).fetchone()
                if row is not None:
                    price = float(row["price"])
                    res_fee = fee_bound(rb_contracts, price, cfg=self.cfg)
                    res_wc = worst_case(rb_contracts, price, cfg=self.cfg)
                    self._conn.execute(
                        "UPDATE risk_quotes "
                        "SET readback_count = ?, reserved_fee = ?, reserved_wc = ?, updated_ts = ? "
                        "WHERE quote_id = ?",
                        (int(readback_hundredths), float(res_fee), float(res_wc), cur_now, str(quote_id)),
                    )
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def reserved_quotes(self) -> list[dict]:
        """Return all `risk_quotes` currently in `'reserved'` state."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM risk_quotes WHERE state = 'reserved' ORDER BY created_ts ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_quote_row(self, quote_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM risk_quotes WHERE quote_id = ?",
                (str(quote_id),),
            ).fetchone()
        return dict(row) if row is not None else None

    def get_position_row(self, position_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM risk_positions WHERE position_id = ?",
                (str(position_id),),
            ).fetchone()
        return dict(row) if row is not None else None

    def ensure_quote_reservation_for_recovery(
        self,
        *,
        quote_id: str,
        rfq_id: str,
        event_date: str,
        games: Iterable[str],
        shape: str,
        price: float,
        c_bound: float | int,
        reserved_fee: float,
        reserved_wc: float,
        created_ts: float,
        readback_hundredths: int | None = None,
    ) -> None:
        """Idempotently reconstruct a missing `risk_quotes` row during cross-store recovery."""
        game_list = sorted({str(g) for g in games})
        day_key = _et_day(created_ts)
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                existing = self._conn.execute(
                    "SELECT quote_id FROM risk_quotes WHERE quote_id = ?",
                    (str(quote_id),),
                ).fetchone()
                if existing is None:
                    self._conn.execute(
                        """
                        INSERT INTO risk_quotes (
                            quote_id, rfq_id, event_date, day_key, games_json, shape,
                            price, c_bound, readback_count, reserved_fee, reserved_wc,
                            state, created_ts, updated_ts
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'reserved', ?, ?)
                        """,
                        (
                            str(quote_id),
                            str(rfq_id),
                            str(event_date),
                            day_key,
                            json.dumps(game_list),
                            str(shape),
                            float(price),
                            _count_for_store(c_bound),
                            None if readback_hundredths is None else int(readback_hundredths),
                            float(reserved_fee),
                            float(reserved_wc),
                            float(created_ts),
                            float(created_ts),
                        ),
                    )
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def evaluate_stops(self, now: float | None = None) -> dict[str, str | None]:
        """Re-evaluate and persist all daily/envelope/integrity stop states."""
        cur_now = time.time() if now is None else float(now)
        day_key = _et_day(cur_now)
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                stops = self._evaluate_stops_locked(day_key)
                self._conn.commit()
                return stops
            except Exception:
                self._conn.rollback()
                raise

    def release_quote(self, quote_id: str, now: float | None = None) -> bool:
        cur_now = time.time() if now is None else float(now)
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                cur = self._conn.execute(
                    "UPDATE risk_quotes SET state = 'released', updated_ts = ? "
                    "WHERE quote_id = ? AND state = 'reserved'",
                    (cur_now, str(quote_id)),
                )
                self._conn.commit()
                return cur.rowcount > 0
            except Exception:
                self._conn.rollback()
                raise

    def book_execution(
        self,
        *,
        position_id: str,
        quote_id: str,
        quantity: float,
        price: float,
        fee_actual: float | None,
        now: float | None = None,
    ) -> dict:
        """Atomically book an execution at `quantity` (`contracts_accepted_fp`), charging
        concurrent and per-game ledgers at executed worst case and evaluating daily stops.
        """
        cur_now = time.time() if now is None else float(now)
        day_key = _et_day(cur_now)
        qty_hundredths = contracts_to_hundredths(quantity)
        if qty_hundredths is None:
            raise ValueError(f"invalid execution quantity (must be positive <= 2dp): {quantity!r}")
        exact_qty = hundredths_to_contracts(qty_hundredths)
        exec_wc = worst_case_with_fee(exact_qty, price, fee_actual, cfg=self.cfg)
        eff_fee = fee_bound(exact_qty, price, cfg=self.cfg) if fee_actual is None else float(fee_actual)

        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                q_row = self._conn.execute(
                    "SELECT * FROM risk_quotes WHERE quote_id = ?",
                    (str(quote_id),),
                ).fetchone()
                if q_row is None:
                    raise KeyError(f"unknown quote_id in S2RiskLedger: {quote_id!r}")
                existing_pos = self._conn.execute(
                    "SELECT position_id FROM risk_positions WHERE position_id = ?",
                    (str(position_id),),
                ).fetchone()
                if existing_pos is not None:
                    self._conn.commit()
                    return {"duplicate": True, "stops": self._evaluate_stops_locked(day_key), "violations": []}

                self._conn.execute(
                    """
                    UPDATE risk_quotes
                    SET state = 'open_position', executed_qty = ?, executed_fee = ?,
                        executed_wc = ?, updated_ts = ?
                    WHERE quote_id = ?
                    """,
                    (float(exact_qty), float(eff_fee), float(exec_wc), cur_now, str(quote_id)),
                )
                self._conn.execute(
                    """
                    INSERT INTO risk_positions (
                        position_id, quote_id, rfq_id, event_date, fill_day, games_json,
                        price, quantity, fee_actual, worst_case, state, created_ts
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)
                    """,
                    (
                        str(position_id),
                        str(quote_id),
                        str(q_row["rfq_id"]),
                        str(q_row["event_date"]),
                        day_key,
                        str(q_row["games_json"]),
                        float(price),
                        float(exact_qty),
                        float(eff_fee),
                        float(exec_wc),
                        cur_now,
                    ),
                )
                violations = self._audit_caps_locked()
                if violations:
                    self._meta_set_locked("integrity_halt", "; ".join(violations))
                stops = self._evaluate_stops_locked(day_key)
                fills_today = self._fills_on_day_locked(day_key)
                self._conn.commit()
                return {
                    "duplicate": False,
                    "executed_wc": exec_wc,
                    "fills_today": fills_today,
                    "stops": stops,
                    "violations": violations,
                }
            except Exception:
                self._conn.rollback()
                raise

    def settle_position(
        self,
        *,
        position_id: str,
        outcome: str,
        cashflow: float,
        now: float | None = None,
    ) -> dict:
        """Atomically settle a position, update daily/envelope stops, and return stop status."""
        cur_now = time.time() if now is None else float(now)
        day_key = _et_day(cur_now)
        if cashflow is None or not math.isfinite(float(cashflow)):
            raise ValueError(f"invalid cashflow: {cashflow!r}")

        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                p_row = self._conn.execute(
                    "SELECT quote_id, state FROM risk_positions WHERE position_id = ?",
                    (str(position_id),),
                ).fetchone()
                if p_row is None:
                    raise KeyError(f"unknown position_id in S2RiskLedger: {position_id!r}")
                if str(p_row["state"]) != "settled":
                    self._conn.execute(
                        """
                        UPDATE risk_positions
                        SET state = 'settled', outcome = ?, cashflow = ?,
                            settled_day = ?, settled_ts = ?
                        WHERE position_id = ?
                        """,
                        (str(outcome), float(cashflow), day_key, cur_now, str(position_id)),
                    )
                    self._conn.execute(
                        "UPDATE risk_quotes SET state = 'settled', updated_ts = ? WHERE quote_id = ?",
                        (cur_now, str(p_row["quote_id"])),
                    )
                stops = self._evaluate_stops_locked(day_key)
                self._conn.commit()
                return {
                    "settled_day": day_key,
                    "cumulative_net_pnl": self._cumulative_net_pnl_locked(),
                    "daily_settled_pnl": self._daily_settled_pnl_locked(day_key),
                    "stops": stops,
                }
            except Exception:
                self._conn.rollback()
                raise

    def _audit_caps_locked(self) -> list[str]:
        violations: list[str] = []
        conc = self._concurrent_exposure_locked()
        if conc > self.cfg.concurrent_cap + EPS:
            violations.append(f"concurrent {conc:.4f} > {self.cfg.concurrent_cap:.2f}")
        g_conc, g_cum = self._game_exposures_locked()
        for g, v in g_conc.items():
            if v > self.cfg.per_game_cap + EPS:
                violations.append(f"game {g} concurrent {v:.4f} > {self.cfg.per_game_cap:.2f}")
        for g, v in g_cum.items():
            if v > self.cfg.per_game_cap + EPS:
                violations.append(f"game {g} cumulative {v:.4f} > {self.cfg.per_game_cap:.2f}")
        for row in self._conn.execute(
            "SELECT quote_id, reserved_wc FROM risk_quotes WHERE state = 'reserved'"
        ).fetchall():
            if float(row["reserved_wc"]) > self.cfg.per_quote_cap + EPS:
                violations.append(
                    f"quote {row['quote_id']} reserved_wc {float(row['reserved_wc']):.4f} > {self.cfg.per_quote_cap:.2f}"
                )
        for row in self._conn.execute(
            "SELECT position_id, worst_case FROM risk_positions WHERE state = 'open'"
        ).fetchall():
            if float(row["worst_case"]) > self.cfg.per_quote_cap + EPS:
                violations.append(
                    f"position {row['position_id']} worst_case {float(row['worst_case']):.4f} > {self.cfg.per_quote_cap:.2f}"
                )
        return violations

    def audit_caps(self) -> list[str]:
        with self._lock:
            return self._audit_caps_locked()
