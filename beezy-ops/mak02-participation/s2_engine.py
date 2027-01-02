"""
OPS-226 S2 engine, transport guard, read-back-and-delete, confirm discipline,
halt wiring, and kill-recovery coordinator (`s2_engine.py`).

Frozen base modules (`engine.py`, `candidate.py`, `journal.py`, `risk.py`,
`kalshi_transport.py`, `manifest.py`, `settlement.py`) and all `s1_*.py` modules
are untouched; S2 wraps/subclasses `Engine` and `KalshiRFQTransport` locally.

Kalshi demo probe (2026-12-26) resolved the blocking PROBE_PENDING gates
(`get_quote_readback_no_contracts_fp` and `target_cost_count_rounding`). The
maker fee schedule is verified at 0.035 (W-P3, Dec 29, 2026) and the fee input
is unified on it across pricing, bound, and reserve (Astra, Dec 30, 2026), with
the reserve cushion held separately at the shard-cash check.
"""

from __future__ import annotations

import dataclasses
import json
import math
import os
import random
import sys
import threading
import time
from typing import Any, Callable, Sequence

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from mlb.execution.kalshi.client import KalshiAPIError  # noqa: E402

import candidate as cand
from engine import ENABLE_ENV_FLAG, DisabledTransport, Engine
from journal import (
    Journal,
    Q_ACCEPTED,
    Q_ACKED,
    Q_CANCELLED,
    Q_CANCEL_PENDING,
    Q_CONFIRMED,
    Q_DECLINED,
    Q_EXECUTED,
    Q_EXPIRED,
    Q_INTENT,
    Q_SEND_UNCERTAIN,
    Q_SENT,
    Q_UNSENT,
    QUOTE_RESERVED_STATES,
)
from s2_config import (
    S2_CONFIRM_SAFETY_MARGIN_S,
    S2Config,
    default_s2_config,
    s2_candidate_config,
    s2_risk_config,
)
from s2_read_budget import (
    ABSTAIN_STALE_BALANCE,
    BALANCE_FRESH_ACTIVE_S,
    BALANCE_FRESH_IDLE_S,
    BALANCE_POLL_ACTIVE_S,
    BALANCE_POLL_IDLE_S,
    CONSERVATIVE_ACCOUNT_LIMITS,
    CONSUMER_ID,
    EVENT_REFRESH_MIN_SPACING_S,
    MIN_REST_SPACING_S,
    STATE_PARKED_READ_OUTAGE,
    TERMINAL_REJECT_RATE_LIMIT,
    ReadOutageTracker,
    SpendJournal,
    broker_bucket_for,
    compute_read_backoff,
    compute_write_429_backoff,
    endpoint_class_for,
    execute_read_with_backoff,
    is_hard_auth_error,
    is_retryable_read_error,
    make_broker_from_env,
)
from s2_decide import (
    FRESHNESS_RULE_MODEL_IMPLIED,
    S2Decision,
    S2RFQInput,
    S2_ABSTAIN,
    S2_KILLED,
    S2_QUOTE,
    S2_QUOTES_STOPPED,
    decide_s2,
)
from s2_risk import (
    S2RiskLedger,
    contracts_to_hundredths,
    fee_bound,
    fee_cushion,
    hundredths_to_contracts,
    pre_quote_check,
    worst_case,
)

# PROBE_PENDING markers: all blocking probe gates are resolved (empty dict).
PROBE_PENDING_MARKERS: dict[str, str] = {}
PROBE_PENDING = False

PROBE_CONFIRMED_MARKERS: dict[str, str] = {
    "get_quote_readback_no_contracts_fp": (
        "CONFIRMED by Kalshi demo probe 2026-12-26 Q1/Q2: venue prints no_contracts_fp on "
        "quote read-back before acceptance; executed count equaled read-back in all 5 probe "
        "executions; exactly-one enforced end to end."
    ),
    "target_cost_count_rounding": (
        "CONFIRMED by Kalshi demo probe 2026-12-26 Q1/Q4: fee-inclusive derivation fits "
        "trunc2(target / (p + 0.07*p*(1-p))) (3 of 4 cells exact, fourth 0.01 low, never "
        "above); excludes-fees is exactly trunc2(target / p) with fee on top; planning "
        "bound C_bound = ceil(T / (1 - p)) is conservative in both modes; read-back is the "
        "authority; non-confirm cancels quote at exactly acceptance + 3.000 s with no "
        "execution and no requester cost."
    ),
}

KNOWN_UNKNOWN_MARKERS: dict[str, str] = {
    "maker_fee_schedule": (
        "PARTIALLY RESOLVED (Dec 29-30, 2026): combo maker coefficient "
        "verified at 0.035 (W-P3; KXMVE fee filing Jul 12, 2026) and unified "
        "across pricing, fee bound, count derivation, and reserve prediction "
        "(Astra fee unification, Dec 30, 2026). The predicted reserve is "
        "decomposed in the journal as principal + fee + cushion lines. The "
        "remaining unknown is the venue's live reserved-cash composition on "
        "combo quotes, which the $5 canary settles by cent-match. Reported in "
        "runner status; does NOT gate arming."
    ),
}

INTEGRITY_HALT_META_KEY = "s2_integrity_halt"
ENVELOPE_HALT_META_KEY = "s2_envelope_halt"

READBACK_UNAVAILABLE = "READBACK_UNAVAILABLE"
READBACK_BREACH = "READBACK_BREACH"
SEND_FRESHNESS_ABORTED = "S2_SEND_FRESHNESS_ABORTED"
SEND_REJECTED_FINAL = "S2_SEND_REJECTED_FINAL"
SHARD_BALANCE_ABSTAIN = "S2_ABSTAIN_SHARD_BALANCE"
CANARY_IN_FLIGHT = "S2_ABSTAIN_CANARY_IN_FLIGHT"
CANARY_25_MARKER = "canary_25usd.active"

# Unsent proof constants mirroring S1 (s1_runner.py): require >= 2 clean absent
# venue lookups spanning >= 120s before releasing Q_SEND_UNCERTAIN as Q_UNSENT.
SEND_UNCERTAIN_ABSENT_ROUNDS = 2
SEND_UNCERTAIN_GRACE_S = 120.0

# Kalshi market status vocabulary verified in mlb/execution/kalshi/client.py:196-203
# (`get_markets(..., status="open")` filters `[m for m in ... if m.get("status") == "active"]`)
# and test_s2_readback.py:155 (`{"id": vid, "status": "open"}`).
OPEN_MARKET_STATUSES = frozenset({"open", "active"})


class S2ProbePendingError(RuntimeError):
    """Raised when attempting to arm S2 while PROBE_PENDING gates are unconfirmed."""


class S2QuotesStopped(RuntimeError):
    """Raised by `S2TransportGuard` when `send_quote` is attempted at/after `quotes_stop_ts`."""


class S2SendFreshnessError(RuntimeError):
    """Raised by `S2TransportGuard` when leg staleness or snapshot data age fails at send."""


class S2ConfirmDeadlineExpired(RuntimeError):
    """Raised by `S2TransportGuard` when the 3s acceptance deadline expires before confirm."""


@dataclasses.dataclass(frozen=True)
class EvaluatedDecision:
    """Pure evaluation output of `S2Engine.evaluate_rfq` consumed by `commit_evaluation`.

    Carries only immutable/plain-data fields so it is safe to pickle across
    multiprocessing worker processes.
    """

    rfq_id: str
    decision: S2Decision
    leg_dicts: tuple[dict, ...]
    snapshot_ts: float
    eval_ts: float
    needs_reserve: bool
    decision_id: str | None = None
    quote_id: str | None = None
    component_id: str | None = None
    component_games: tuple[str, ...] = ()
    c_bound: float | int | None = None
    res_fee: float | None = None
    res_wc: float | None = None
    observed_ts: tuple[float, ...] = ()
    pinned_qts: tuple[float, ...] = ()
    n_legs: int = 0
    snapshot_data_ts: float | None = None
    book_snapshot_ts: float | None = None
    freshness_observed_legs: int = 0
    freshness_model_implied_legs: int = 0
    freshness_model_implied_rule: str | None = None
    book_stamps_legs: int = 0
    book_age_complete: bool = False


def _write_alert_file(state_dir: str | None, filename: str, payload: dict) -> None:
    if not state_dir:
        return
    abs_dir = os.path.abspath(os.path.expanduser(state_dir))
    os.makedirs(abs_dir, exist_ok=True)
    path = os.path.join(abs_dir, filename)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, sort_keys=True, default=str)
        fh.write("\n")
        fh.flush()
    os.replace(tmp_path, path)


def _final_venue_rejection(exc: BaseException) -> tuple[int, str] | None:
    """Return `(status, body)` iff `exc` is a terminal structured Kalshi 4xx rejection.

    Requires `KalshiAPIError`, `400 <= status < 500`, and a JSON object `body`
    containing an `"error"` key. Non-JSON 4xx bodies (e.g. CDN HTML blocks), 5xx,
    timeouts, connection errors, and unparseable success responses return `None`
    so they stay ambiguous. A structured 429 classifies final under this rule: the
    venue rejects before processing, and the transport still records `last_429`,
    so the runner-level 429 hard stop is unaffected.
    """
    if not isinstance(exc, KalshiAPIError):
        return None
    status = exc.status
    if isinstance(status, bool) or not isinstance(status, int) or not (400 <= status < 500):
        return None
    body = exc.body
    if not isinstance(body, str):
        return None
    try:
        parsed = json.loads(body)
    except (ValueError, TypeError):
        return None
    if not isinstance(parsed, dict) or "error" not in parsed:
        return None
    return status, body


def _parse_no_contracts_fp(resp: object) -> int | None:
    """Extract positive `no_contracts_fp` as exact integer hundredths (e.g. 21.39 -> 2139).

    Rejects values with >2 decimal places (beyond 1e-9 tolerance), <= 0, or non-finite.
    """
    if not isinstance(resp, dict):
        return None
    obj = resp.get("quote") if isinstance(resp.get("quote"), dict) else resp
    return contracts_to_hundredths(obj.get("no_contracts_fp"))


class S2TransportGuard:
    """S2 transport wrapper providing:
      * Send-boundary quote-stop, per-leg staleness, and snapshot data-age enforcement
        (re-reading clock before send). `constituent_timestamps` carries the observed
        constituent stamps only; legs under the model-implied no-observation rule carry
        no stamp and are excluded by the caller; an all-unobserved basket never reaches
        the guard (`process_rfq` aborts first); the guard's empty-list raise remains as
        backstop. Snapshot data age is derived from those observed stamps (the newest
        of the legs' true observation stamps); `snapshot_ts` (assembly time) is accepted
        for signature compatibility and is no longer a freshness input.
      * `get_quote` read-back surface wrapping base transport/client (probe-confirmed;
        maker-fee schedule remains a non-gating known-unknown via `known_unknowns`)
      * Monotonic-clock deadline enforcement immediately before `confirm_quote`
    """

    def __init__(
        self,
        transport,
        *,
        cfg: S2Config | None = None,
        clock: Callable[[], float] = time.time,
        mono_clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
        rng: random.Random | None = None,
        journal_fn: Callable[[str, str | None, dict, float], None] | None = None,
        spend_journal: SpendJournal | None = None,
        broker: Any = None,
        outage_tracker: ReadOutageTracker | None = None,
        min_rest_spacing_s: float = 0.0,
        metadata_cache_ttl_s: float | None = None,
    ):
        self._transport = transport
        self._cfg = default_s2_config() if cfg is None else cfg
        self._clock = clock
        self._mono_clock = mono_clock
        self._sleeper = sleeper
        self._rng = rng
        self._journal_fn = journal_fn
        self._spend_journal = spend_journal
        self._broker = broker
        self._outage_tracker = outage_tracker
        self._min_rest_spacing_s = float(min_rest_spacing_s)
        self.metadata_cache_ttl_s = metadata_cache_ttl_s
        self._metadata_cache_lock = threading.Lock()
        self._metadata_cache: dict[str, tuple[float, dict]] = {}
        # Isolated lanes: confirm NEVER acquires `_read_lock` or checks read backoff state.
        self._read_lock = threading.Lock()
        self._confirm_lock = threading.Lock()
        self._stop_ts = self._cfg.quotes_stop_ts
        self.probe_pending = PROBE_PENDING
        self.known_unknowns = sorted(KNOWN_UNKNOWN_MARKERS.keys())

    def _run_read(
        self,
        fn: Callable[[], Any],
        *,
        path: str,
        endpoint_class: str | None = None,
        ref: str | None = None,
    ) -> Any:
        return execute_read_with_backoff(
            fn,
            method="GET",
            path=path,
            endpoint_class=endpoint_class,
            consumer_id=CONSUMER_ID,
            clock=self._clock,
            sleeper=self._sleeper,
            rng=self._rng,
            read_lock=self._read_lock,
            journal_fn=self._journal_fn,
            spend_journal=self._spend_journal,
            broker=self._broker,
            outage_tracker=self._outage_tracker,
            note_429_fn=self._note_429_if_needed,
            ref=ref,
        )

    def _record_write_spend(
        self,
        method: str,
        path: str,
        status: int | str | None,
        headers: dict | None,
        t_start: float,
        t_end: float,
    ) -> None:
        if self._spend_journal is not None:
            self._spend_journal.record(
                ts=t_end,
                endpoint_class=endpoint_class_for(method, path),
                status=status,
                headers=headers,
                latency_ms=max(0.0, (t_end - t_start) * 1000.0),
                consumer_id=CONSUMER_ID,
            )
        if self._broker is not None:
            try:
                self._broker.report(
                    CONSUMER_ID,
                    broker_bucket_for(method, path),
                    status if isinstance(status, int) else None,
                    headers,
                )
            except Exception:  # noqa: BLE001
                pass

    @property
    def last_429(self):
        return getattr(self._transport, "last_429", None)

    def clear_last_429(self) -> None:
        if hasattr(self._transport, "last_429"):
            try:
                self._transport.last_429 = None
            except Exception:  # noqa: BLE001
                pass

    def _note_429_if_needed(self, exc: BaseException) -> None:
        fn = getattr(self._transport, "_note_if_429", None)
        if callable(fn):
            fn(exc)

    def _request_client(self):
        if hasattr(self._transport, "request") and callable(self._transport.request):
            return self._transport
        client = getattr(self._transport, "client", None)
        if client is not None and hasattr(client, "request") and callable(client.request):
            return client
        return None

    def has_balance_surface(self) -> bool:
        """Return True iff the wrapped transport/client exposes a request surface for balance."""
        return self._request_client() is not None

    def send_quote(
        self,
        rfq_id: str,
        yes_bid: str,
        no_bid: str,
        *,
        constituent_timestamps: Sequence[float] | None = None,
        snapshot_ts: float | None = None,
    ):
        now = float(self._clock())
        if now >= self._stop_ts:
            raise S2QuotesStopped(
                f"quotes stopped at {self._cfg.quotes_stop_utc}; send_quote blocked for {rfq_id}"
            )
        if constituent_timestamps is not None:
            for ts in constituent_timestamps:
                age = now - float(ts)
                if not math.isfinite(age) or age < 0.0 or age > self._cfg.max_leg_staleness_s + 1e-9:
                    raise S2SendFreshnessError(
                        f"send-boundary leg staleness exceeded for {rfq_id}: age={age:.3f}s"
                    )
            if not constituent_timestamps:
                raise S2SendFreshnessError(
                    f"send-boundary snapshot data age unknown for {rfq_id}: no constituent timestamps"
                )
            snapshot_data_ts = max(float(ts) for ts in constituent_timestamps)
            age = now - snapshot_data_ts
            if (
                not math.isfinite(age)
                or age < -1e-9
                or age > self._cfg.snapshot_data_max_age_s + 1e-9
            ):
                raise S2SendFreshnessError(
                    f"send-boundary snapshot data age exceeded for {rfq_id}: age={age:.3f}s"
                )
        if self._broker is not None:
            try:
                self._broker.acquire(CONSUMER_ID, 0, "write_orders", timeout_s=0.0)
            except Exception:  # noqa: BLE001 -- Tier 0 fails OPEN
                pass
        t_start = float(self._clock())
        try:
            res = self._transport.send_quote(rfq_id, yes_bid, no_bid)
        except Exception as exc:
            t_end = float(self._clock())
            status = exc.status if isinstance(exc, KalshiAPIError) else type(exc).__name__
            headers = getattr(exc, "headers", None) if isinstance(exc, KalshiAPIError) else None
            self._record_write_spend("POST", "/communications/quotes", status, headers, t_start, t_end)
            raise
        t_end = float(self._clock())
        self._record_write_spend("POST", "/communications/quotes", 201, None, t_start, t_end)
        return res

    def get_quote(self, venue_quote_id: str) -> dict | None:
        """Read back a quote by `venue_quote_id` via transport or underlying client."""
        path = f"/communications/quotes/{venue_quote_id}"
        if hasattr(self._transport, "get_quote") and callable(self._transport.get_quote):
            return self._run_read(
                lambda: self._transport.get_quote(venue_quote_id),
                path=path,
                endpoint_class="read_quote",
                ref=str(venue_quote_id),
            )
        client = getattr(self._transport, "client", None)
        if client is not None:
            if hasattr(client, "get_quote") and callable(client.get_quote):
                return self._run_read(
                    lambda: client.get_quote(venue_quote_id),
                    path=path,
                    endpoint_class="read_quote",
                    ref=str(venue_quote_id),
                )
            if hasattr(client, "request") and callable(client.request):
                def _do_req():
                    resp = client.request("GET", path)
                    if isinstance(resp, dict) and isinstance(resp.get("quote"), dict):
                        return resp["quote"]
                    return resp
                return self._run_read(
                    _do_req,
                    path=path,
                    endpoint_class="read_quote",
                    ref=str(venue_quote_id),
                )
            if hasattr(client, "get_quotes") and callable(client.get_quotes):
                for status in ("open", "executed", "cancelled", "expired"):
                    rows = self._run_read(
                        lambda s=status: client.get_quotes(status=s) or [],
                        path="/communications/quotes",
                        endpoint_class="read_quotes_list",
                        ref=str(venue_quote_id),
                    )
                    for row in rows:
                        if isinstance(row, dict) and str(row.get("id") or row.get("quote_id") or "") == str(venue_quote_id):
                            return row
        return None

    def has_quotes_surface(self) -> bool:
        """Return True iff the wrapped transport or its client exposes `get_quotes` or `request`."""
        if self._request_client() is not None:
            return True
        if hasattr(self._transport, "get_quotes") and callable(self._transport.get_quotes):
            return True
        client = getattr(self._transport, "client", None)
        return bool(client is not None and hasattr(client, "get_quotes") and callable(client.get_quotes))

    def get_quotes(self, status: str = "open") -> list[dict]:
        req_client = self._request_client()
        if req_client is not None:
            quotes: list[dict] = []
            cursor: str | None = None
            for _page in range(20):
                params: dict = {
                    "status": status,
                    "user_filter": "self",
                    "limit": 500,
                }
                if cursor:
                    params["cursor"] = cursor
                resp = self._run_read(
                    lambda p=dict(params): req_client.request("GET", "/communications/quotes", params=p),
                    path="/communications/quotes",
                    endpoint_class="read_quotes_list",
                    ref=status,
                )
                if not isinstance(resp, dict):
                    raise RuntimeError(
                        f"get_quotes(status={status!r}) received non-dict response: {type(resp).__name__}"
                    )
                page_rows = resp.get("quotes")
                if isinstance(page_rows, list):
                    quotes.extend(page_rows)
                next_cursor = resp.get("cursor")
                if not next_cursor:
                    return quotes
                cursor = str(next_cursor)
            raise RuntimeError(
                f"get_quotes(status={status!r}) exceeded 20-page cap with cursor still outstanding"
            )
        if hasattr(self._transport, "get_quotes") and callable(self._transport.get_quotes):
            return self._run_read(
                lambda: self._transport.get_quotes(status=status),
                path="/communications/quotes",
                endpoint_class="read_quotes_list",
                ref=status,
            )
        client = getattr(self._transport, "client", None)
        if client is not None and hasattr(client, "get_quotes") and callable(client.get_quotes):
            return self._run_read(
                lambda: client.get_quotes(status=status) or [],
                path="/communications/quotes",
                endpoint_class="read_quotes_list",
                ref=status,
            )
        return []

    def get_portfolio_balance(self) -> dict | None:
        """GET `/portfolio/balance` via read-budget backoff; return dict or None."""
        req_client = self._request_client()
        if req_client is None:
            return None
        try:
            resp = self._run_read(
                lambda: req_client.request("GET", "/portfolio/balance"),
                path="/portfolio/balance",
                endpoint_class="read_balance",
            )
        except Exception as exc:  # noqa: BLE001
            self._note_429_if_needed(exc)
            if is_hard_auth_error(exc):
                raise
            return None
        return resp if isinstance(resp, dict) else None

    def get_settlements(self) -> list[dict]:
        """GET `/portfolio/settlements` via read-budget backoff."""
        client = getattr(self._transport, "client", None)
        getter = None
        if client is not None and hasattr(client, "get_settlements") and callable(client.get_settlements):
            getter = client.get_settlements
        elif hasattr(self._transport, "get_settlements") and callable(self._transport.get_settlements):
            getter = self._transport.get_settlements
        elif self._request_client() is not None:
            req_client = self._request_client()
            getter = lambda: (req_client.request("GET", "/portfolio/settlements") or {}).get("settlements", []) or []
        if getter is None:
            return []
        return self._run_read(
            getter,
            path="/portfolio/settlements",
            endpoint_class="read_settlements",
        ) or []

    def get_account_limits(self) -> dict:
        """GET `/account/limits` once (read-only) via read-budget backoff."""
        req_client = self._request_client()
        if req_client is None:
            raise RuntimeError("account_limits_surface_unavailable")
        resp = self._run_read(
            lambda: req_client.request("GET", "/account/limits"),
            path="/account/limits",
            endpoint_class="read_account_limits",
        )
        if not isinstance(resp, dict):
            raise RuntimeError(f"unexpected /account/limits response type: {type(resp).__name__}")
        return resp

    def get_leg_market_status(self, ticker: str) -> dict | None:
        """Fetch authoritative market lifecycle status for `ticker` via read-budget backoff.

        Returns `{"ticker", "status", "fetched_mono", "fetched_ts", "result", "close_time", "raw"}`
        or `None` when unavailable.
        """
        path = f"/markets/{ticker}"
        mkt: dict | None = None
        if hasattr(self._transport, "get_leg_market_status") and callable(self._transport.get_leg_market_status):
            try:
                res = self._run_read(
                    lambda: self._transport.get_leg_market_status(ticker),
                    path=path,
                    endpoint_class="read_market_status",
                    ref=ticker,
                )
            except Exception as exc:  # noqa: BLE001
                self._note_429_if_needed(exc)
                return None
            if not isinstance(res, dict):
                return None
            if "fetched_mono" in res or "fetched_ts" in res:
                return {
                    "ticker": str(res.get("ticker") or ticker),
                    "status": str(res.get("status") or "").lower(),
                    "fetched_mono": float(res["fetched_mono"]) if res.get("fetched_mono") is not None else float(self._mono_clock()),
                    "fetched_ts": float(res["fetched_ts"]) if res.get("fetched_ts") is not None else float(self._clock()),
                    "result": res.get("result"),
                    "close_time": res.get("close_time"),
                    "raw": res.get("raw", res),
                }
            mkt = res
        elif hasattr(self._transport, "get_market") and callable(self._transport.get_market):
            try:
                raw = self._run_read(
                    lambda: self._transport.get_market(ticker),
                    path=path,
                    endpoint_class="read_market_status",
                    ref=ticker,
                )
            except Exception as exc:  # noqa: BLE001
                self._note_429_if_needed(exc)
                return None
            if isinstance(raw, dict):
                mkt = raw.get("market") if isinstance(raw.get("market"), dict) else raw
        else:
            client = getattr(self._transport, "client", None)
            if client is not None:
                if hasattr(client, "get_market") and callable(client.get_market):
                    try:
                        raw = self._run_read(
                            lambda: client.get_market(ticker),
                            path=path,
                            endpoint_class="read_market_status",
                            ref=ticker,
                        )
                    except Exception as exc:  # noqa: BLE001
                        self._note_429_if_needed(exc)
                        return None
                    if isinstance(raw, dict):
                        mkt = raw.get("market") if isinstance(raw.get("market"), dict) else raw
                elif hasattr(client, "request") and callable(client.request):
                    try:
                        raw = self._run_read(
                            lambda: client.request("GET", path),
                            path=path,
                            endpoint_class="read_market_status",
                            ref=ticker,
                        )
                    except Exception as exc:  # noqa: BLE001
                        self._note_429_if_needed(exc)
                        return None
                    if isinstance(raw, dict):
                        mkt = raw.get("market") if isinstance(raw.get("market"), dict) else raw

        if not isinstance(mkt, dict):
            return None
        fetched_mono = (
            float(mkt["fetched_mono"])
            if mkt.get("fetched_mono") is not None
            else float(self._mono_clock())
        )
        fetched_ts = (
            float(mkt["fetched_ts"])
            if mkt.get("fetched_ts") is not None
            else float(self._clock())
        )
        return {
            "ticker": str(mkt.get("ticker") or ticker),
            "status": str(mkt.get("status") or "").lower(),
            "fetched_mono": fetched_mono,
            "fetched_ts": fetched_ts,
            "result": mkt.get("result"),
            "close_time": mkt.get("close_time") or mkt.get("expiration_time"),
            "raw": mkt,
        }

    def get_leg_market_status_cached(
        self, ticker: str, ttl_s: float = 120.0
    ) -> dict | None:
        """Thread-safe per-ticker cache around `get_leg_market_status`.

        Disabled (delegates straight through on every call) when
        `self.metadata_cache_ttl_s is None` (the default). None results and
        exceptions are never cached.
        """
        if self.metadata_cache_ttl_s is None:
            return self.get_leg_market_status(ticker)
        eff_ttl = float(ttl_s)
        now_mono = float(self._mono_clock())
        with self._metadata_cache_lock:
            entry = self._metadata_cache.get(ticker)
            if entry is not None:
                cached_mono, cached_val = entry
                if (now_mono - cached_mono) < eff_ttl:
                    return cached_val
        res = self.get_leg_market_status(ticker)
        if res is not None:
            with self._metadata_cache_lock:
                self._metadata_cache[ticker] = (float(self._mono_clock()), res)
        return res

    def delete_quote(self, venue_quote_id: str, *, with_backoff: bool = False, max_retries: int = 3):
        """DELETE `/communications/quotes/{id}` over the Write bucket.

        When `with_backoff=True` (used for PARKED_READ_OUTAGE resting-quote cancels),
        retries 429/5xx/timeouts with header-aware backoff.
        """
        path = f"/communications/quotes/{venue_quote_id}"
        retries = max_retries if with_backoff else 0
        for attempt in range(retries + 1):
            if self._broker is not None:
                try:
                    self._broker.acquire(CONSUMER_ID, 0, "write_orders", timeout_s=0.0)
                except Exception:  # noqa: BLE001 -- Tier 0 fails OPEN
                    pass
            t_start = float(self._clock())
            try:
                res = self._transport.delete_quote(venue_quote_id)
            except Exception as exc:
                t_end = float(self._clock())
                status = exc.status if isinstance(exc, KalshiAPIError) else type(exc).__name__
                headers = getattr(exc, "headers", None) if isinstance(exc, KalshiAPIError) else None
                self._record_write_spend("DELETE", path, status, headers, t_start, t_end)
                if with_backoff and is_retryable_read_error(exc) and attempt < retries:
                    delay_s, governed_by = compute_read_backoff(
                        attempt,
                        endpoint_class="write_cancel",
                        headers=headers,
                        now=t_end,
                        rng=self._rng,
                    )
                    if self._journal_fn is not None:
                        try:
                            self._journal_fn(
                                "s2_cancel_retry_backoff",
                                str(venue_quote_id),
                                {
                                    "endpoint_class": "write_cancel",
                                    "attempt": attempt + 1,
                                    "delay_s": round(delay_s, 4),
                                    "governed_by": governed_by,
                                    "status": status,
                                },
                                t_end,
                            )
                        except Exception:  # noqa: BLE001
                            pass
                    if delay_s > 0.0:
                        self._sleeper(delay_s)
                    continue
                raise
            t_end = float(self._clock())
            self._record_write_spend("DELETE", path, 200, None, t_start, t_end)
            return res
        raise AssertionError("unreachable")

    def confirm_quote(
        self,
        venue_quote_id: str,
        rfq_id: str,
        *,
        deadline_mono: float | None = None,
    ):
        """Isolated confirm lane: never touches `_read_lock`, read backoff, or park state."""
        path = f"/communications/rfqs/{rfq_id}/quotes/{venue_quote_id}/confirm"
        with self._confirm_lock:
            if deadline_mono is not None:
                now_mono = float(self._mono_clock())
                if now_mono > float(deadline_mono) + 1e-9:
                    raise S2ConfirmDeadlineExpired(
                        f"confirm deadline expired for {rfq_id} ({venue_quote_id})"
                    )
            if self._broker is not None:
                try:
                    self._broker.acquire(CONSUMER_ID, 0, "write_orders", timeout_s=0.0)
                except Exception:  # noqa: BLE001 -- Tier 0 fails OPEN
                    pass
            t_start = float(self._clock())
            try:
                res = self._transport.confirm_quote(venue_quote_id, rfq_id)
            except Exception as exc:
                t_end = float(self._clock())
                status = exc.status if isinstance(exc, KalshiAPIError) else type(exc).__name__
                headers = getattr(exc, "headers", None) if isinstance(exc, KalshiAPIError) else None
                self._record_write_spend("PUT", path, status, headers, t_start, t_end)
                raise
            t_end = float(self._clock())
            self._record_write_spend("PUT", path, 204, None, t_start, t_end)
            return res

    def __getattr__(self, name: str):
        return getattr(self._transport, name)


class S2Engine(Engine):
    """OPS-226 S2 execution engine with worst-case ledger, read-back-and-delete,
    monotonic confirm deadline, kill-recovery coordinator, and durable halts.
    """

    def __init__(
        self,
        journal: Journal,
        cfg: S2Config | None = None,
        risk_ledger: S2RiskLedger | None = None,
        transport=None,
        armed: bool = False,
        env=None,
        clock: Callable[[], float] = time.time,
        mono_clock: Callable[[], float] = time.monotonic,
        probe_confirmed: bool = False,
        state_dir: str | None = None,
        escalation_max_retries: int = 5,
        escalation_age_s: float = 120.0,
        sleeper: Callable[[float], None] = time.sleep,
        rng: random.Random | None = None,
        spend_journal: SpendJournal | None = None,
        broker: Any = None,
        outage_tracker: ReadOutageTracker | None = None,
    ):
        self.s2_cfg = default_s2_config() if cfg is None else cfg
        cand_cfg = s2_candidate_config(self.s2_cfg)
        risk_cfg = s2_risk_config(self.s2_cfg)
        super().__init__(
            journal,
            cfg=cand_cfg,
            risk_cfg=risk_cfg,
            transport=transport,
            armed=armed,
            env=env,
            clock=clock,
        )
        self._mono_clock = mono_clock
        self._sleeper = sleeper
        self._rng = rng
        self._probe_confirmed = bool(probe_confirmed)
        self._escalation_max_retries = int(escalation_max_retries)
        self._escalation_age_s = float(escalation_age_s)

        if state_dir is not None:
            self._state_dir: str | None = os.path.expanduser(state_dir)
        elif getattr(journal, "path", "") and journal.path != ":memory:":
            self._state_dir = os.path.dirname(os.path.abspath(journal.path))
        else:
            self._state_dir = None

        self.spend_journal = (
            spend_journal
            if spend_journal is not None
            else SpendJournal(
                os.path.join(self._state_dir, "spend_journal.jsonl")
                if self._state_dir is not None
                else None,
                consumer_id=CONSUMER_ID,
            )
        )
        self.broker = broker if broker is not None else make_broker_from_env(env)
        self.outage_tracker = outage_tracker if outage_tracker is not None else ReadOutageTracker()

        if risk_ledger is not None:
            self.ledger = risk_ledger
        elif self._state_dir is not None:
            self.ledger = S2RiskLedger(
                os.path.join(self._state_dir, "s2_risk.sqlite3"),
                cfg=self.s2_cfg,
            )
        else:
            self.ledger = S2RiskLedger(":memory:", cfg=self.s2_cfg)

        if armed and self.s2_cfg.require_probe_confirmation and PROBE_PENDING and not self._probe_confirmed:
            self.armed = False
            self.transport = DisabledTransport()
            now_ts = float(self._clock())
            self.journal.event(
                "s2_arm_refused_probe_pending",
                None,
                {"markers": sorted(PROBE_PENDING_MARKERS.keys())},
                now_ts,
            )
            raise S2ProbePendingError(
                "S2 cannot arm while PROBE_PENDING is True and require_probe_confirmation is enabled"
            )

        guard_kw = dict(
            cfg=self.s2_cfg,
            clock=self._clock,
            mono_clock=self._mono_clock,
            sleeper=self._sleeper,
            rng=self._rng,
            journal_fn=lambda kind, ref, payload, ts: self.journal.event(kind, ref, payload, ts),
            spend_journal=self.spend_journal,
            broker=self.broker,
            outage_tracker=self.outage_tracker,
            metadata_cache_ttl_s=self.s2_cfg.metadata_cache_ttl_s,
        )
        if self.armed:
            self.transport = S2TransportGuard(self.transport, **guard_kw)

        self._cancel_retry_counts: dict[str, int] = {}
        self._unresolved_first_seen: dict[str, float] = {}
        self._in_recovery: bool = False
        self._pending_acceptances: dict[str, dict] = {}
        self._venue_reader = (
            self.transport
            if self.armed
            else (S2TransportGuard(transport, **guard_kw) if transport is not None else None)
        )
        # R2 balance freshness state machine
        self._shard_cash: float | None = None
        self._shard_cash_ts: float = 0.0
        self._shard_cash_by_idx: dict[int, float] = {}
        self._shard_cash_ts_by_idx: dict[int, float] = {}
        self._reserved_since_read: dict[str, float] = {}
        self._last_fill_ts: float | None = None
        self._last_balance_attempt_ts: float | None = None
        self._pending_balance_refresh: bool = False
        # R3 write-path rate-limit backoff
        self._write_backoff_until: float = 0.0
        # Branch B canary (Jan 1, 2027): set once one venue-confirmed send
        # (HTTP 201 + read-back verified + reserve trued up) clears the
        # canary; the in-flight limit then lapses for this process.
        self._canary_cleared: bool = False
        # R5 account limits snapshot (queried once at boot)
        self.account_limits: dict = dict(CONSERVATIVE_ACCOUNT_LIMITS)
        self.refresh_shard_balance(force=True)

    def _has_balance_surface(self) -> bool:
        reader = self.transport if self.armed else getattr(self, "_venue_reader", None)
        if reader is None:
            return False
        if isinstance(reader, S2TransportGuard):
            return reader.has_balance_surface()
        return callable(getattr(reader, "get_portfolio_balance", None))

    def _has_open_quotes(self) -> bool:
        return bool(self.journal.quotes_in((Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED, Q_CANCEL_PENDING)))

    def balance_is_active(self, now: float | None = None) -> bool:
        cur_now = float(self._clock()) if now is None else float(now)
        if self._has_open_quotes():
            return True
        if self._last_fill_ts is not None and (cur_now - self._last_fill_ts) < 300.0:
            return True
        return False

    def balance_freshness_bound_s(self, now: float | None = None) -> float:
        return BALANCE_FRESH_ACTIVE_S if self.balance_is_active(now) else BALANCE_FRESH_IDLE_S

    def balance_poll_interval_s(self, now: float | None = None) -> float:
        return BALANCE_POLL_ACTIVE_S if self._has_open_quotes() else BALANCE_POLL_IDLE_S

    def locally_reserved_since_read(self) -> float:
        return sum(self._reserved_since_read.values())

    def effective_free_cash(self, exchange_index: int | None = None) -> float | None:
        idx = self.s2_cfg.quoting_exchange_index if exchange_index is None else int(exchange_index)
        raw = self._shard_cash_by_idx.get(idx)
        if raw is None and idx == self.s2_cfg.quoting_exchange_index:
            raw = self._shard_cash
        if raw is None:
            return None
        return float(raw) - self.locally_reserved_since_read()

    def request_balance_refresh(self, reason: str, now: float | None = None) -> float | None:
        """Event-driven refresh (fill, settlement, cancel-confirm, 400 insufficient balance).

        Enforces >= 1.5 s minimum spacing between refreshes to coalesce bursts.
        """
        cur_now = float(self._clock()) if now is None else float(now)
        self._pending_balance_refresh = True
        if (
            self._last_balance_attempt_ts is not None
            and (cur_now - self._last_balance_attempt_ts) < EVENT_REFRESH_MIN_SPACING_S - 1e-9
        ):
            self.journal.event(
                "s2_balance_refresh_coalesced",
                None,
                {"reason": reason, "since_last_s": round(cur_now - self._last_balance_attempt_ts, 4)},
                cur_now,
            )
            return self._shard_cash
        return self.refresh_shard_balance(cur_now, force=True, reason=reason)

    def refresh_shard_balance(
        self,
        now: float | None = None,
        *,
        force: bool = False,
        reason: str = "poll",
    ) -> float | None:
        """Fail-soft refresh of cached quoting-shard cash from `/portfolio/balance`."""
        try:
            reader = self.transport if self.armed else getattr(self, "_venue_reader", None)
            if reader is None or not callable(getattr(reader, "get_portfolio_balance", None)):
                return self._shard_cash
            if isinstance(reader, S2TransportGuard) and reader._request_client() is None:
                return self._shard_cash
            cur_now = float(self._clock()) if now is None else float(now)
            if (
                not force
                and self._pending_balance_refresh
                and (
                    self._last_balance_attempt_ts is None
                    or (cur_now - self._last_balance_attempt_ts) >= EVENT_REFRESH_MIN_SPACING_S - 1e-9
                )
            ):
                force = True
                reason = "deferred_event"
            if not force:
                poll_interval = min(self.s2_cfg.shard_balance_refresh_s, self.balance_poll_interval_s(cur_now))
                if self._shard_cash is not None and (cur_now - self._shard_cash_ts) < poll_interval:
                    return self._shard_cash
            elif (
                self._last_balance_attempt_ts is not None
                and (cur_now - self._last_balance_attempt_ts) < EVENT_REFRESH_MIN_SPACING_S - 1e-9
                and reason != "poll"
            ):
                self._pending_balance_refresh = True
                return self._shard_cash

            self._last_balance_attempt_ts = cur_now
            self._pending_balance_refresh = False
            resp = reader.get_portfolio_balance()
            if not isinstance(resp, dict):
                return self._shard_cash
            breakdown = resp.get("balance_breakdown")
            if not isinstance(breakdown, list):
                return self._shard_cash
            idx = self.s2_cfg.quoting_exchange_index
            parsed_any = False
            raw_balance = None
            for entry in breakdown:
                if not isinstance(entry, dict):
                    continue
                entry_idx = entry.get("exchange_index")
                if not isinstance(entry_idx, bool) and isinstance(entry_idx, int):
                    try:
                        val = float(entry.get("balance"))
                        if math.isfinite(val):
                            self._shard_cash_by_idx[entry_idx] = val
                            self._shard_cash_ts_by_idx[entry_idx] = cur_now
                            parsed_any = True
                            if entry_idx == idx:
                                raw_balance = entry.get("balance")
                    except (TypeError, ValueError):
                        pass
            if raw_balance is None:
                return self._shard_cash
            cash = float(raw_balance)
            if not math.isfinite(cash):
                return self._shard_cash
            self.journal.event(
                "s2_shard_balance",
                None,
                {
                    "exchange_index": idx,
                    "shard_cash": cash,
                    "reason": reason,
                    "balance_dollars": resp.get("balance_dollars"),
                    "portfolio_value_dollars": resp.get("portfolio_value_dollars"),
                    "balance_breakdown": breakdown,
                },
                cur_now,
            )
            self._shard_cash = cash
            self._shard_cash_ts = cur_now
            if parsed_any:
                self._reserved_since_read.clear()
            return cash
        except Exception as exc:  # noqa: BLE001 -- fail-soft except terminal auth
            if is_hard_auth_error(exc):
                self.kill(f"terminal_auth_{exc.status}", now=float(self._clock()))
            return self._shard_cash

    def query_account_limits(self, now: float | None = None) -> dict:
        """Query GET /account/limits once at boot (read-only); never attempts tier upgrade."""
        cur_now = float(self._clock()) if now is None else float(now)
        reader = self.transport if self.armed else getattr(self, "_venue_reader", None)
        if reader is None or not callable(getattr(reader, "get_account_limits", None)):
            self.journal.event(
                "s2_account_limits_failed",
                None,
                {"error": "account_limits_surface_unavailable", "defaults": CONSERVATIVE_ACCOUNT_LIMITS},
                cur_now,
            )
            self.account_limits = dict(CONSERVATIVE_ACCOUNT_LIMITS)
            return self.account_limits
        try:
            resp = reader.get_account_limits()
            self.account_limits = dict(resp)
            self.journal.event("s2_account_limits", None, dict(resp), cur_now)
            return self.account_limits
        except Exception as exc:  # noqa: BLE001
            if is_hard_auth_error(exc):
                self.kill(f"terminal_auth_{exc.status}", now=cur_now)
            self.journal.event(
                "s2_account_limits_failed",
                None,
                {"error": repr(exc)[:300], "defaults": CONSERVATIVE_ACCOUNT_LIMITS},
                cur_now,
            )
            self.account_limits = dict(CONSERVATIVE_ACCOUNT_LIMITS)
            return self.account_limits

    # ---- durable halt helpers -------------------------------------------------------
    @property
    def integrity_halted(self) -> bool:
        return (
            self.journal.meta_get(INTEGRITY_HALT_META_KEY) is not None
            or self.ledger.integrity_halted
        )

    def _emit_halt_alert(self, kind: str, reason: str, now: float, extra: dict | None = None) -> None:
        payload = {
            "ts": round(float(now), 4),
            "arm": "ops226_s2",
            "halt_kind": kind,
            "reason": reason,
            **(extra or {}),
        }
        _write_alert_file(self._state_dir, "s2_halt_alert.json", payload)
        _write_alert_file(self._state_dir, f"{kind}_alert.json", payload)

    def trip_integrity_halt(self, reason: str, now: float | None = None) -> None:
        cur_now = float(self._clock()) if now is None else float(now)
        if self.journal.meta_get(INTEGRITY_HALT_META_KEY) is None:
            self.journal.meta_set(INTEGRITY_HALT_META_KEY, reason)
            self.journal.event("s2_integrity_halt", None, {"reason": reason}, cur_now)
        self.ledger.trip_integrity_halt(reason)
        self.cancel_resting_on_stop(f"integrity:{reason}", now=cur_now)
        self._emit_halt_alert("integrity_halt", reason, cur_now)
        self.kill(f"integrity: {reason}", now=cur_now)

    def clear_integrity_halt(self, operator: str, reason: str, now: float | None = None) -> bool:
        """Explicit operator clearance recorded in the journal (never automatic)."""
        if not operator or not str(operator).strip():
            raise ValueError("operator name is required to clear integrity halt")
        cur_now = float(self._clock()) if now is None else float(now)
        if not self.integrity_halted:
            return False
        self.journal.meta_del(INTEGRITY_HALT_META_KEY)
        self.ledger.clear_integrity_halt()
        self.journal.event(
            "s2_integrity_halt_cleared",
            None,
            {"operator": str(operator), "reason": str(reason)},
            cur_now,
        )
        return True

    def trip_envelope_halt(self, reason: str, now: float | None = None) -> None:
        cur_now = float(self._clock()) if now is None else float(now)
        if self.journal.meta_get(ENVELOPE_HALT_META_KEY) is None:
            self.journal.meta_set(ENVELOPE_HALT_META_KEY, reason)
            self.journal.event("s2_envelope_halt", None, {"reason": reason}, cur_now)
        self.cancel_resting_on_stop(f"envelope:{reason}", now=cur_now)
        self._emit_halt_alert("envelope_halt", reason, cur_now)
        self.kill(f"envelope: {reason}", now=cur_now)

    def cancel_resting_on_stop(self, reason: str, now: float | None = None) -> int:
        """Idempotently request_cancel every resting quote when any stop/halt trips."""
        cur_now = float(self._clock()) if now is None else float(now)
        cancelled = 0
        for q in self.journal.quotes_in((Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED)):
            if self.request_cancel(q["quote_id"], f"stop:{reason}", cur_now) != "IGNORED":
                cancelled += 1
        if cancelled > 0:
            self.journal.event(
                "s2_stop_cancel_resting",
                None,
                {"reason": str(reason), "cancelled": cancelled},
                cur_now,
            )
        return cancelled

    def cancel_resting_with_backoff(self, reason: str, now: float | None = None) -> int:
        """Cancel all resting quotes over the Write bucket with header-aware backoff (R4)."""
        cur_now = float(self._clock()) if now is None else float(now)
        cancelled = 0
        for q in self.journal.quotes_in((Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED)):
            qid = str(q["quote_id"])
            vid = q.get("venue_quote_id")
            if self.armed and vid and isinstance(self.transport, S2TransportGuard):
                try:
                    self.transport.delete_quote(str(vid), with_backoff=True)
                    self.journal.set_quote_state(
                        qid, Q_CANCEL_PENDING, cur_now, note=f"cancel_with_backoff:{reason}"
                    )
                    cancelled += 1
                except Exception as exc:  # noqa: BLE001 -- stay Q_CANCEL_PENDING for recovery
                    self.journal.set_quote_state(
                        qid,
                        Q_CANCEL_PENDING,
                        cur_now,
                        note=f"cancel_with_backoff_failed:{reason}:{exc!r}"[:200],
                    )
                    cancelled += 1
            else:
                if self.request_cancel(qid, f"park:{reason}", cur_now) != "IGNORED":
                    cancelled += 1
        if cancelled > 0:
            self.journal.event(
                "s2_park_cancel_resting",
                None,
                {"reason": str(reason), "cancelled": cancelled},
                cur_now,
            )
        return cancelled

    def _component_index_from_journal(self) -> cand.ComponentIndex:
        """Rebuild ComponentIndex from registered components plus prior QUOTE decisions."""
        index = cand.ComponentIndex.from_dict(self.journal.components())
        with self.journal._lock:
            rows = self.journal._c.execute(
                "SELECT component_id, games_json FROM decisions WHERE action = ?",
                (S2_QUOTE,),
            ).fetchall()
        for r in rows:
            games = json.loads(r["games_json"] or "[]")
            if not games:
                continue
            cid = r["component_id"] or cand.component_id_for(games)
            if cid not in index._components:
                gset = frozenset(games)
                if not any(gset & cg for cg in index._components.values()):
                    index._components[cid] = gset
        return index

    # ---- decision & send path -------------------------------------------------------
    def _build_leg_dicts(self, legs: Sequence) -> list[dict]:
        out: list[dict] = []
        for l in legs:
            d = dataclasses.asdict(l) if dataclasses.is_dataclass(l) else dict(l)
            out.append(d)
        return out

    def evaluate_rfq(
        self,
        rfq: S2RFQInput | cand.RFQInput,
        snapshot_ts: float,
        now: float | None = None,
        *,
        book_counts: Sequence[int] | dict[str, int] | None = None,
        component_index: cand.ComponentIndex | None = None,
    ) -> EvaluatedDecision:
        """Pure evaluation half of `process_rfq` (no journal writes, no ledger
        mutation, no transport calls, no balance refresh).

        Pre-reserve reads performed here:
          * `self.journal.killed` (read)
          * `self.integrity_halted` (reads `journal.meta_get` and `ledger.integrity_halted`)
          * `self.ledger.envelope_halted` (read)
          * `self.outage_tracker.parked` (in-memory read)
          * `self._component_index_from_journal()` ONLY when `component_index is None`
            (reads `journal.components()` and prior QUOTE decisions)
        The `journal.decision_for_rfq` pre-check stays in `process_rfq` before
        calling `evaluate_rfq` so worker processes never run it.
        """
        cur_now = float(self._clock()) if now is None else float(now)
        snap_ts = float(snapshot_ts)
        legs = rfq.legs or ()
        leg_dicts = tuple(self._build_leg_dicts(legs))
        games = tuple(sorted({str(l.game_key) for l in legs if getattr(l, "game_key", None)}))
        starts = [float(l.game_start_ts) for l in legs if getattr(l, "game_start_ts", None)]
        minutes_out = ((min(starts) - cur_now) / 60.0) if starts else None
        timing_known = bool(starts)

        if self.journal.killed or self.integrity_halted or self.ledger.envelope_halted:
            d = S2Decision(
                S2_ABSTAIN,
                S2_KILLED,
                rfq.rfq_id,
                component_games=games,
                minutes_out=minutes_out,
                timing_known=timing_known,
            )
            return EvaluatedDecision(
                rfq_id=rfq.rfq_id,
                decision=d,
                leg_dicts=leg_dicts,
                snapshot_ts=snap_ts,
                eval_ts=cur_now,
                needs_reserve=False,
                component_games=games,
            )

        if self.outage_tracker.parked:
            d = S2Decision(
                S2_ABSTAIN,
                STATE_PARKED_READ_OUTAGE,
                rfq.rfq_id,
                component_games=games,
                minutes_out=minutes_out,
                timing_known=timing_known,
            )
            return EvaluatedDecision(
                rfq_id=rfq.rfq_id,
                decision=d,
                leg_dicts=leg_dicts,
                snapshot_ts=snap_ts,
                eval_ts=cur_now,
                needs_reserve=False,
                component_games=games,
            )

        if cur_now >= self.s2_cfg.quotes_stop_ts:
            d = S2Decision(
                S2_ABSTAIN,
                S2_QUOTES_STOPPED,
                rfq.rfq_id,
                component_games=games,
                minutes_out=minutes_out,
                timing_known=timing_known,
            )
            return EvaluatedDecision(
                rfq_id=rfq.rfq_id,
                decision=d,
                leg_dicts=leg_dicts,
                snapshot_ts=snap_ts,
                eval_ts=cur_now,
                needs_reserve=False,
                component_games=games,
            )

        comp_index = (
            component_index if component_index is not None else self._component_index_from_journal()
        )
        d = decide_s2(
            rfq,
            cur_now,
            self.s2_cfg,
            book_counts=book_counts,
            ledger=None,
            components=comp_index,
        )
        if d.action != S2_QUOTE:
            return EvaluatedDecision(
                rfq_id=rfq.rfq_id,
                decision=d,
                leg_dicts=leg_dicts,
                snapshot_ts=snap_ts,
                eval_ts=cur_now,
                needs_reserve=False,
                component_id=d.component_id,
                component_games=d.component_games,
            )

        decision_id = f"dec:{rfq.rfq_id}"
        quote_id = f"q:{rfq.rfq_id}"
        t_or_c = d.target_cost_dollars if d.shape == "target_cost" else d.resolved_quantity
        assert t_or_c is not None and d.shape is not None and d.quote_price is not None and d.event_date is not None

        c_bound: float | int | None = None
        res_fee: float | None = None
        res_wc: float | None = None
        try:
            _pq_ok, c_bound, res_wc = pre_quote_check(
                d.shape,
                t_or_c,
                d.quote_price,
                cfg=self.s2_cfg,
                excludes_fees=(d.target_cost_excludes_fees == 1),
            )
            res_fee = fee_bound(c_bound, d.quote_price, cfg=self.s2_cfg) if c_bound > 0 else 0.0
        except ValueError:
            c_bound, res_fee, res_wc = 0, 0.0, 0.0

        observed_ts = tuple(float(l.source_ts) for l in legs if l.source_ts is not None)
        n_model_implied = sum(1 for l in legs if l.source_ts is None)
        pinned_qts = tuple(
            float(l.source_quote_ts)
            for l in legs
            if getattr(l, "source_quote_ts", None) is not None
        )
        snapshot_data_ts = max(observed_ts) if observed_ts else None
        book_snapshot_ts = max(pinned_qts) if pinned_qts else None
        n_legs = len(legs)

        return EvaluatedDecision(
            rfq_id=rfq.rfq_id,
            decision=d,
            leg_dicts=leg_dicts,
            snapshot_ts=snap_ts,
            eval_ts=cur_now,
            needs_reserve=True,
            decision_id=decision_id,
            quote_id=quote_id,
            component_id=d.component_id,
            component_games=d.component_games,
            c_bound=c_bound,
            res_fee=res_fee,
            res_wc=res_wc,
            observed_ts=observed_ts,
            pinned_qts=pinned_qts,
            n_legs=n_legs,
            snapshot_data_ts=snapshot_data_ts,
            book_snapshot_ts=book_snapshot_ts,
            freshness_observed_legs=len(observed_ts),
            freshness_model_implied_legs=n_model_implied,
            freshness_model_implied_rule=(
                FRESHNESS_RULE_MODEL_IMPLIED if n_model_implied else None
            ),
            book_stamps_legs=len(pinned_qts),
            book_age_complete=bool(pinned_qts) and len(pinned_qts) == n_legs,
        )

    def commit_evaluation(
        self,
        ev: EvaluatedDecision,
        now: float | None = None,
    ) -> S2Decision:
        """Commit half of `process_rfq`: performs all ledger reservations, journal
        writes, balance refresh, send-boundary checks, transport send, read-back,
        and pending acceptance draining in the main process.
        """
        cur_now = float(ev.eval_ts) if now is None else float(now)
        d = ev.decision
        leg_dicts = list(ev.leg_dicts)

        if not ev.needs_reserve:
            self.journal.record_decision(d, leg_dicts, cur_now)
            return d

        decision_id = ev.decision_id or f"dec:{ev.rfq_id}"
        quote_id = ev.quote_id or f"q:{ev.rfq_id}"
        t_or_c = d.target_cost_dollars if d.shape == "target_cost" else d.resolved_quantity
        assert t_or_c is not None and d.shape is not None and d.quote_price is not None and d.event_date is not None

        with self._decision_lock:
            # Branch B canary in-flight gate (Luc's order, Jan 1, 2027;
            # RUL-20261231 Branch B): while the $25 canary is uncleared, at
            # most `canary_max_in_flight` quotes may be active/sent at once.
            # Checked inside the decision lock, before reserving, against
            # the ledger's reserved set: a quote that passes holds its
            # reservation before any other commit can check, so the count
            # is race-free on this path. Fail-closed: a stale reservation
            # blocks new canary sends until it terminates or is reconciled.
            canary_limit = self.s2_cfg.canary_max_in_flight
            if canary_limit is not None and not self._canary_cleared:
                others = [
                    row for row in self.ledger.reserved_quotes()
                    if row.get("quote_id") != quote_id
                ]
                if len(others) >= canary_limit:
                    rej_d = dataclasses.replace(
                        d, action=S2_ABSTAIN, reason=CANARY_IN_FLIGHT, arm=None
                    )
                    self.journal.record_decision(rej_d, leg_dicts, cur_now)
                    self.journal.event(
                        "s2_canary_in_flight_abstain",
                        d.rfq_id,
                        {
                            "quote_id": quote_id,
                            "canary_max_in_flight": canary_limit,
                            "active_quote_ids": [row.get("quote_id") for row in others],
                        },
                        cur_now,
                    )
                    return rej_d
            ok, rej_reason, c_bound, res_fee, res_wc = self.ledger.check_and_reserve(
                quote_id=quote_id,
                rfq_id=ev.rfq_id,
                shape=d.shape,
                T_or_C=t_or_c,
                price=d.quote_price,
                games=d.component_games,
                event_date=d.event_date,
                now=cur_now,
                excludes_fees=(d.target_cost_excludes_fees == 1),
            )
            if not ok:
                rej_d = dataclasses.replace(
                    d,
                    action=S2_ABSTAIN,
                    reason=rej_reason,
                    arm=None,
                    c_bound=c_bound,
                    worst_case=res_wc,
                )
                self.journal.record_decision(rej_d, leg_dicts, cur_now)
                self.journal.event("quote_gate_rejected", d.rfq_id, {"reason": rej_reason}, cur_now)
                return rej_d

            d = dataclasses.replace(d, c_bound=c_bound, worst_case=res_wc)
            res_cushion = fee_cushion(c_bound, self.s2_cfg)
            self.journal.record_decision(d, leg_dicts, cur_now)
            if d.component_id is not None:
                self.journal.register_component(d.component_id, d.component_games, decision_id, cur_now)
            self.journal.event(
                "s2_decision_meta",
                ev.rfq_id,
                {
                    "shape": d.shape,
                    "target_cost_dollars": d.target_cost_dollars,
                    "target_cost_excludes_fees": d.target_cost_excludes_fees,
                    "c_bound": c_bound,
                    "worst_case": res_wc,
                    "reserved_fee": res_fee,
                    "reserved_cushion": res_cushion,
                    "predicted_venue_reserve": res_wc,
                    "reserve_requirement": round(res_wc + res_cushion, 4),
                    "minutes_out": d.minutes_out,
                    "timing_known": d.timing_known,
                },
                cur_now,
            )
            self.journal.persist_intent(
                quote_id=quote_id,
                decision_id=decision_id,
                rfq_id=ev.rfq_id,
                price=d.quote_price,
                quantity=float(c_bound),
                reserved_fee=res_fee,
                reserved_exposure=res_wc,
                band=d.band or "primary",
                component_id=d.component_id,
                event_date=d.event_date,
                fair_at_submission=float(d.fair_no),
                ts=cur_now,
            )

        if not self.armed:
            self.journal.set_quote_state(quote_id, Q_INTENT, cur_now, note="held_dark: send path disabled")
            return d

        if self.journal.meta_get("sends_paused"):
            self.journal.set_quote_state(quote_id, Q_INTENT, cur_now, note="sends paused: unreconciled ack/send")
            return d

        # Send-boundary freshness guard: re-read clock immediately before transport call
        observed_ts = list(ev.observed_ts)
        pinned_ts = observed_ts
        send_now = float(self._clock())
        decision_to_send_ms = round((send_now - cur_now) * 1000.0, 3)
        oldest_age_s = max(send_now - t for t in pinned_ts) if pinned_ts else 0.0
        snapshot_data_ts = ev.snapshot_data_ts
        snapshot_data_age_s = (send_now - snapshot_data_ts) if snapshot_data_ts is not None else None
        pinned_qts = ev.pinned_qts
        oldest_book_age_s = (send_now - min(pinned_qts)) if pinned_qts else None
        book_snapshot_ts = ev.book_snapshot_ts
        book_snapshot_age_s = (send_now - book_snapshot_ts) if book_snapshot_ts is not None else None
        book_fields = {
            "oldest_constituent_book_age_s": round(oldest_book_age_s, 4) if oldest_book_age_s is not None else None,
            "snapshot_book_data_ts": book_snapshot_ts,
            "snapshot_book_data_age_s": round(book_snapshot_age_s, 4) if book_snapshot_age_s is not None else None,
            "book_stamps_legs": ev.book_stamps_legs,
            "book_age_complete": ev.book_age_complete,
        }
        freshness_fields = {
            "freshness_observed_legs": ev.freshness_observed_legs,
            "freshness_model_implied_legs": ev.freshness_model_implied_legs,
            "freshness_model_implied_rule": ev.freshness_model_implied_rule,
        }

        fresh_fail_reason: str | None = None
        if send_now >= self.s2_cfg.quotes_stop_ts:
            fresh_fail_reason = "quotes_stop_reached"
        elif snapshot_data_age_s is None or not math.isfinite(snapshot_data_age_s):
            fresh_fail_reason = "snapshot_data_age_unknown"
        elif snapshot_data_age_s < -1e-9 or snapshot_data_age_s > self.s2_cfg.snapshot_data_max_age_s + 1e-9:
            fresh_fail_reason = f"snapshot_data_age_{snapshot_data_age_s:.3f}s"
        elif any((send_now - t) < -1e-9 or (send_now - t) > self.s2_cfg.max_leg_staleness_s + 1e-9 for t in pinned_ts):
            fresh_fail_reason = f"leg_age_{oldest_age_s:.3f}s"

        if fresh_fail_reason is not None:
            return self._abort_unsent_freshness(
                d,
                quote_id,
                send_now,
                fresh_fail_reason,
                decision_to_send_ms,
                oldest_age_s,
                snapshot_data_ts=snapshot_data_ts,
                snapshot_data_age_s=snapshot_data_age_s,
                book_fields=book_fields,
                freshness_fields=freshness_fields,
            )

        # R3: respect write-path 429 backoff window before calling send_quote.
        if send_now < self._write_backoff_until - 1e-9:
            self.journal.set_quote_state(
                quote_id,
                Q_UNSENT,
                send_now,
                note=f"write_rate_limit_backoff_active:until={self._write_backoff_until:.3f}",
            )
            self.ledger.release_quote(quote_id, now=send_now)
            self.journal.event(
                "s2_send_backoff_active",
                ev.rfq_id,
                {"quote_id": quote_id, "backoff_until": round(self._write_backoff_until, 4)},
                send_now,
            )
            return dataclasses.replace(d, action=S2_ABSTAIN, reason=TERMINAL_REJECT_RATE_LIMIT, arm=None)

        # Pre-send shard balance freshness & sufficiency check (R2).
        # If the transport exposes no balance surface at all, transmit as before.
        reserve = float(res_wc)
        reserve_req = round(reserve + fee_cushion(c_bound, self.s2_cfg), 4)
        if self._has_balance_surface():
            self.refresh_shard_balance(send_now)
            bound_s = self.balance_freshness_bound_s(send_now)
            idx = self.s2_cfg.quoting_exchange_index
            last_ts = self._shard_cash_ts_by_idx.get(idx)
            if last_ts is None and self._shard_cash is not None:
                last_ts = self._shard_cash_ts
            age_s = (send_now - last_ts) if last_ts is not None else None
            if age_s is None or age_s > bound_s + 1e-9:
                self.journal.set_quote_state(
                    quote_id,
                    Q_UNSENT,
                    send_now,
                    note=(
                        f"abstain_stale_balance:age_s={age_s!r}"
                        f":bound_s={bound_s:.1f}:exchange_index={idx}"
                    ),
                )
                self.ledger.release_quote(quote_id, now=send_now)
                self.journal.event(
                    "s2_abstain_stale_balance",
                    ev.rfq_id,
                    {
                        "quote_id": quote_id,
                        "age_s": round(age_s, 4) if age_s is not None else None,
                        "bound_s": bound_s,
                        "active": self.balance_is_active(send_now),
                        "exchange_index": idx,
                    },
                    send_now,
                )
                return dataclasses.replace(d, action=S2_ABSTAIN, reason=ABSTAIN_STALE_BALANCE, arm=None)

            eff_cash = self.effective_free_cash(idx)
            if eff_cash is not None and eff_cash + 1e-9 < reserve_req:
                self.journal.set_quote_state(
                    quote_id,
                    Q_UNSENT,
                    send_now,
                    note=(
                        f"shard_balance_insufficient:shard_cash={eff_cash:.4f}"
                        f":reserve={reserve:.4f}:exchange_index={idx}"
                    ),
                )
                self.ledger.release_quote(quote_id, now=send_now)
                self.journal.event(
                    "s2_shard_balance_abstain",
                    ev.rfq_id,
                    {
                        "quote_id": quote_id,
                        "shard_cash": eff_cash,
                        "last_shard_balance": self._shard_cash,
                        "locally_reserved_since_read": self.locally_reserved_since_read(),
                        "reserve": reserve,
                        "reserve_requirement": reserve_req,
                        "reserved_cushion": round(reserve_req - reserve, 4),
                        "exchange_index": idx,
                    },
                    send_now,
                )
                return dataclasses.replace(d, action=S2_ABSTAIN, reason=SHARD_BALANCE_ABSTAIN, arm=None)

        self._reserved_since_read[quote_id] = reserve_req
        try:
            venue_quote_id, ack_ms = self.transport.send_quote(
                ev.rfq_id,
                "0.0000",
                f"{d.quote_price:.4f}",
                constituent_timestamps=observed_ts,
                snapshot_ts=ev.snapshot_ts,
            )
        except (S2SendFreshnessError, S2QuotesStopped) as exc:
            self._reserved_since_read.pop(quote_id, None)
            return self._abort_unsent_freshness(
                d,
                quote_id,
                float(self._clock()),
                repr(exc),
                decision_to_send_ms,
                oldest_age_s,
                snapshot_data_ts=snapshot_data_ts,
                snapshot_data_age_s=snapshot_data_age_s,
                book_fields=book_fields,
                freshness_fields=freshness_fields,
            )
        except Exception as exc:  # noqa: BLE001 -- venue call attempted; classify cleanly
            # R3: HTTP 429 on POST /communications/quotes is ALWAYS a terminal
            # pre-execution rejection: release reservation, classify TERMINAL_REJECT_RATE_LIMIT,
            # back off new sends by max(Retry-After, X-RateLimit-Reset, 2 s), NEVER latch.
            if isinstance(exc, KalshiAPIError) and exc.status == 429:
                self._reserved_since_read.pop(quote_id, None)
                body = exc.body if isinstance(exc.body, str) else ""
                venue_error_code = None
                try:
                    parsed_err = json.loads(body).get("error")
                    if isinstance(parsed_err, dict) and isinstance(parsed_err.get("code"), str):
                        venue_error_code = parsed_err.get("code")
                except (ValueError, TypeError, AttributeError):
                    pass
                delay_s, governed_by = compute_write_429_backoff(
                    getattr(exc, "headers", None), send_now
                )
                self._write_backoff_until = max(self._write_backoff_until, send_now + delay_s)
                note = f"venue_rejected_final:429:{body}"[:400]
                self.journal.set_quote_state(quote_id, Q_UNSENT, send_now, note=note)
                self.journal.event(
                    "s2_send_rejected_final",
                    ev.rfq_id,
                    {
                        "quote_id": quote_id,
                        "venue_status": 429,
                        "venue_error": body,
                        "venue_error_code": venue_error_code,
                    },
                    send_now,
                )
                self.journal.event(
                    "s2_write_rate_limit_backoff",
                    ev.rfq_id,
                    {
                        "quote_id": quote_id,
                        "classification": TERMINAL_REJECT_RATE_LIMIT,
                        "delay_s": round(delay_s, 4),
                        "backoff_until": round(self._write_backoff_until, 4),
                        "governed_by": governed_by,
                    },
                    send_now,
                )
                self.ledger.release_quote(quote_id, now=send_now)
                return dataclasses.replace(d, action=S2_ABSTAIN, reason=TERMINAL_REJECT_RATE_LIMIT, arm=None)

            final_rej = _final_venue_rejection(exc)
            if final_rej is not None:
                self._reserved_since_read.pop(quote_id, None)
                status, body = final_rej
                parsed_err = json.loads(body).get("error")
                venue_error_code = (
                    parsed_err.get("code")
                    if isinstance(parsed_err, dict) and isinstance(parsed_err.get("code"), str)
                    else None
                )
                note = f"venue_rejected_final:{status}:{body}"[:400]
                self.journal.set_quote_state(quote_id, Q_UNSENT, send_now, note=note)
                self.journal.event(
                    "s2_send_rejected_final",
                    ev.rfq_id,
                    {
                        "quote_id": quote_id,
                        "venue_status": status,
                        "venue_error": body,
                        "venue_error_code": venue_error_code,
                    },
                    send_now,
                )
                self.ledger.release_quote(quote_id, now=send_now)
                if status == 400 and (
                    (venue_error_code and "insufficient" in venue_error_code.lower() and "balance" in venue_error_code.lower())
                    or "insufficient_balance" in body.lower()
                    or "insufficient_shard_balance" in body.lower()
                ):
                    self.request_balance_refresh("insufficient_balance_400", send_now)
                if is_hard_auth_error(exc):
                    self.kill(f"terminal_auth_{status}", now=send_now)
                return dataclasses.replace(d, action=S2_ABSTAIN, reason=SEND_REJECTED_FINAL, arm=None)
            unc_note = f"send outcome unknown: {exc!r}"
            self.journal.set_quote_state(quote_id, Q_SEND_UNCERTAIN, send_now, note=unc_note)
            self.journal.meta_set(
                f"{self.PENDING_RECONCILE_META_PREFIX}{quote_id}", str(float(send_now))
            )
            self.journal.event(
                "s2_pending_reconcile",
                ev.rfq_id,
                {"quote_id": quote_id, "rfq_id": ev.rfq_id, "note": unc_note},
                send_now,
            )
            self.journal.meta_set("sends_paused", "send_uncertain")
            return d

        self.journal.event(
            "s2_send_freshness_ok",
            ev.rfq_id,
            {
                "decision_to_send_ms": decision_to_send_ms,
                "oldest_constituent_age_s": round(oldest_age_s, 4),
                "snapshot_data_ts": snapshot_data_ts,
                "snapshot_data_age_s": round(snapshot_data_age_s, 4),
                "snapshot_data_max_age_s": self.s2_cfg.snapshot_data_max_age_s,
                "quoting_shard_cash": self._shard_cash,
                **book_fields,
                **freshness_fields,
            },
            send_now,
        )
        self.journal.mark_sent(quote_id, venue_quote_id, send_now)

        # Read-back-and-delete immediately after create_quote returns
        rb_ok, rb_reason = self._verify_readback_or_delete(
            quote_id=quote_id,
            rfq_id=ev.rfq_id,
            venue_quote_id=venue_quote_id,
            price=float(d.quote_price),
            c_bound=c_bound,
            now=send_now,
        )
        if not rb_ok:
            self._pending_acceptances.pop(str(ev.rfq_id), None)
            return dataclasses.replace(d, action=S2_ABSTAIN, reason=rb_reason, arm=None)

        if ack_ms is not None and ack_ms > self.s2_cfg.ack_pause_after_ms:
            self.journal.meta_set("sends_paused", f"ack_unresolved_{ack_ms:.0f}ms")
        else:
            self.journal.mark_acked(quote_id, send_now)
        # Reaching here means the send is venue-confirmed: HTTP 201,
        # read-back verified against the ceil2 bound, and the reserve
        # trued up to the venue count by record_readback. That is the
        # canary-clearing event (Branch B, Jan 1, 2027).
        if self.s2_cfg.canary_max_in_flight is not None and not self._canary_cleared:
            self._canary_cleared = True
            self.journal.event(
                "s2_canary_outcome",
                ev.rfq_id,
                {
                    "outcome": "cleared",
                    "quote_id": quote_id,
                    "venue_quote_id": venue_quote_id,
                    "per_quote_cap": self.s2_cfg.per_quote_cap,
                    "marker": CANARY_25_MARKER,
                },
                send_now,
            )
            if self._state_dir is not None:
                try:
                    os.remove(os.path.join(self._state_dir, CANARY_25_MARKER))
                except OSError:
                    pass
        self._drain_pending_acceptance(str(ev.rfq_id))
        return d

    def process_rfq(
        self,
        rfq: S2RFQInput | cand.RFQInput,
        snapshot_ts: float,
        now: float | None = None,
        *,
        book_counts: Sequence[int] | dict[str, int] | None = None,
    ) -> S2Decision:
        cur_now = float(self._clock()) if now is None else float(now)
        existing = self.journal.decision_for_rfq(rfq.rfq_id)
        if existing is not None:
            return S2Decision(
                action=existing["action"],
                reason=existing["reason"],
                rfq_id=rfq.rfq_id,
                band=existing.get("band"),
                arm=existing.get("arm"),
                fair_no=existing.get("fair_no"),
                quote_price=existing.get("quote_price"),
                tick_delta=existing.get("tick_delta"),
                component_games=tuple(existing.get("games") or ()),
                component_id=existing.get("component_id"),
                event_date=existing.get("event_date"),
                resolved_quantity=existing.get("resolved_quantity"),
            )
        ev = self.evaluate_rfq(rfq, snapshot_ts, now=cur_now, book_counts=book_counts)
        return self.commit_evaluation(ev, now=cur_now)

    def _abort_unsent_freshness(
        self,
        d: S2Decision,
        quote_id: str,
        now: float,
        detail: str,
        decision_to_send_ms: float,
        oldest_age_s: float,
        *,
        snapshot_data_ts: float | None = None,
        snapshot_data_age_s: float | None = None,
        book_fields: dict | None = None,
        freshness_fields: dict | None = None,
    ) -> S2Decision:
        self.journal.set_quote_state(quote_id, Q_UNSENT, now, note=f"send_freshness_aborted:{detail}")
        self.ledger.release_quote(quote_id, now=now)
        payload = {
            "quote_id": quote_id,
            "detail": detail,
            "decision_to_send_ms": decision_to_send_ms,
            "oldest_constituent_age_s": round(oldest_age_s, 4),
            "snapshot_data_ts": snapshot_data_ts,
            "snapshot_data_age_s": (
                round(snapshot_data_age_s, 4)
                if snapshot_data_age_s is not None and math.isfinite(snapshot_data_age_s)
                else snapshot_data_age_s
            ),
            "snapshot_data_max_age_s": self.s2_cfg.snapshot_data_max_age_s,
        }
        if book_fields:
            payload.update(book_fields)
        if freshness_fields:
            payload.update(freshness_fields)
        self.journal.event(
            "s2_send_freshness_aborted",
            d.rfq_id,
            payload,
            now,
        )
        return dataclasses.replace(d, action=S2_ABSTAIN, reason=SEND_FRESHNESS_ABORTED, arm=None)

    def _delete_after_readback_failure(
        self,
        quote_id: str,
        venue_quote_id: str,
        reason: str,
        now: float,
    ) -> None:
        # Preserve exposure until terminal venue evidence (cancelled/expired/executed):
        # keep quote in Q_CANCEL_PENDING and do NOT release risk reservation on delete call.
        try:
            self.transport.delete_quote(venue_quote_id)
        except Exception as exc:  # noqa: BLE001 -- stays reserved until recovery confirms terminal state
            self.journal.set_quote_state(
                quote_id,
                Q_CANCEL_PENDING,
                now,
                note=f"{reason}: delete failed: {exc!r}",
            )
            return
        self.journal.set_quote_state(
            quote_id,
            Q_CANCEL_PENDING,
            now,
            note=f"{reason}: delete sent, awaiting terminal confirmation",
        )

    def _verify_readback_or_delete(
        self,
        *,
        quote_id: str,
        rfq_id: str,
        venue_quote_id: str,
        price: float,
        c_bound: float,
        now: float,
    ) -> tuple[bool, str]:
        try:
            rb_payload = self.transport.get_quote(venue_quote_id)
        except Exception as exc:  # noqa: BLE001
            self.journal.event(
                "s2_readback_unavailable",
                rfq_id,
                {"quote_id": quote_id, "venue_quote_id": venue_quote_id, "error": repr(exc)},
                now,
            )
            self._delete_after_readback_failure(quote_id, venue_quote_id, READBACK_UNAVAILABLE, now)
            return False, READBACK_UNAVAILABLE

        rb_hundredths = _parse_no_contracts_fp(rb_payload)
        if rb_hundredths is None:
            self.journal.event(
                "s2_readback_unavailable",
                rfq_id,
                {"quote_id": quote_id, "venue_quote_id": venue_quote_id, "payload": rb_payload},
                now,
            )
            self._delete_after_readback_failure(quote_id, venue_quote_id, READBACK_UNAVAILABLE, now)
            return False, READBACK_UNAVAILABLE

        # c_bound is a 2-decimal count since OPS-226 Amendment 1 (venue-derived
        # basis); convert exactly to integer hundredths for the read-back compare.
        _cb_h = contracts_to_hundredths(float(c_bound))
        c_bound_hundredths = _cb_h if _cb_h is not None else int(round(float(c_bound) * 100))
        rb_contracts = hundredths_to_contracts(rb_hundredths)
        rb_wc = worst_case(rb_contracts, price, cfg=self.s2_cfg)
        if rb_hundredths > c_bound_hundredths or rb_wc > self.s2_cfg.per_quote_cap + 1e-9:
            self.journal.event(
                "s2_readback_breach",
                rfq_id,
                {
                    "quote_id": quote_id,
                    "venue_quote_id": venue_quote_id,
                    "readback_count": rb_contracts,
                    "readback_hundredths": rb_hundredths,
                    "c_bound": c_bound,
                    "readback_wc": rb_wc,
                    "per_quote_cap": self.s2_cfg.per_quote_cap,
                },
                now,
            )
            self._delete_after_readback_failure(quote_id, venue_quote_id, READBACK_BREACH, now)
            self.trip_integrity_halt(
                f"read-back breach on {quote_id}: count={rb_contracts:.2f} (bound={c_bound}), wc={rb_wc:.4f}",
                now=now,
            )
            return False, READBACK_BREACH

        self.ledger.record_readback(quote_id, rb_hundredths, now=now)
        self.journal.event(
            "s2_readback_verified",
            rfq_id,
            {
                "quote_id": quote_id,
                "venue_quote_id": venue_quote_id,
                "readback_count": rb_contracts,
                "readback_hundredths": rb_hundredths,
                "c_bound": c_bound,
                "readback_wc": rb_wc,
            },
            now,
        )
        return True, ""

    # ---- pending_reconcile & rfq-keyed acceptance promotion (P0 guards) ----------
    PENDING_RECONCILE_META_PREFIX = "pending_reconcile:"

    def _has_pending_reconcile_meta(self) -> bool:
        with self.journal._lock:
            row = self.journal._c.execute(
                "SELECT 1 FROM meta WHERE key LIKE ? LIMIT 1",
                (f"{self.PENDING_RECONCILE_META_PREFIX}%",),
            ).fetchone()
        return row is not None

    def _clear_pending_reconcile(self, quote_id: str) -> None:
        self.journal.meta_del(f"{self.PENDING_RECONCILE_META_PREFIX}{quote_id}")

    def _drain_pending_acceptance(self, rfq_id: str) -> str | None:
        payload = self._pending_acceptances.pop(str(rfq_id), None)
        if payload is None:
            return None
        return self.on_quote_accepted(**payload)

    def resume_sends(self, now: float | None = None) -> bool:
        """Refuse to resume sends while any Q_SEND_UNCERTAIN or pending_reconcile meta exists."""
        cur_now = float(self._clock()) if now is None else float(now)
        if self.journal.quotes_in((Q_SEND_UNCERTAIN,)) or self._has_pending_reconcile_meta():
            return False
        self.journal.meta_del("sends_paused")
        self.journal.event("sends_resumed", None, {}, cur_now)
        return True

    # ---- venue event path -----------------------------------------------------------
    def on_quote_accepted(
        self,
        quote_id: str,
        accepted_side: str,
        fair_now: float | None,
        inputs_fresh: bool,
        game_ok: bool,
        now: float | None = None,
        *,
        receipt_mono: float | None = None,
        accept_mono: float | None = None,
        adverse_move: bool = False,
        decline_reason: str | None = None,
        leg_markets_ok: bool = True,
    ) -> str:
        """Last look (>1.5c adverse move or scratch declines) + monotonic confirm deadline."""
        cur_now = float(self._clock()) if now is None else float(now)
        q = self.journal.get_quote(quote_id)
        if q is None:
            return "IGNORED"
        if q["state"] in (Q_INTENT, Q_SEND_UNCERTAIN):
            rfq_key = str(q["rfq_id"])
            self._pending_acceptances[rfq_key] = {
                "quote_id": quote_id,
                "accepted_side": accepted_side,
                "fair_now": fair_now,
                "inputs_fresh": inputs_fresh,
                "game_ok": game_ok,
                "now": cur_now,
                "receipt_mono": receipt_mono,
                "accept_mono": accept_mono,
                "adverse_move": adverse_move,
                "decline_reason": decline_reason,
                "leg_markets_ok": leg_markets_ok,
            }
            return "PROMOTED_PENDING"
        if q["state"] not in (Q_SENT, Q_ACKED):
            return "IGNORED"
        if accepted_side != "no":
            self.trip_integrity_halt(
                f"wrong-side acceptance on {quote_id}: side {accepted_side!r}",
                now=cur_now,
            )
            return "STOP_WRONG_SIDE"

        self.journal.set_quote_state(quote_id, Q_ACCEPTED, cur_now)

        # Confirm-latency instrumentation (R3 item 3): measurement only.
        # Records socket-receipt -> handler and receipt -> confirm-call spans
        # on every accept-path outcome so the deadline budget can be compared
        # against measured live traffic. Never feeds a decision.
        _handler_mono = float(self._mono_clock())
        _latency_base = {
            "quote_id": quote_id,
            "receipt_to_handler_s": (
                round(_handler_mono - float(receipt_mono), 6)
                if receipt_mono is not None
                else None
            ),
            "receipt_to_confirm_call_s": None,
            "confirm_call_s": None,
        }

        def _emit_confirm_latency(outcome: str, **extra) -> None:
            payload = {**_latency_base, "outcome": outcome}
            payload.update(extra)
            self.journal.event("s2_confirm_latency", q["rfq_id"], payload, cur_now)

        decline: str | None = None
        if not leg_markets_ok:
            decline = decline_reason or "leg_market_closed"
        elif adverse_move:
            decline = decline_reason or "last_look_leg_adverse_move"
        elif fair_now is None or not inputs_fresh or not game_ok:
            decline = decline_reason or "last_look_inputs"
        else:
            adverse_thresh = self.s2_cfg.last_look_adverse_c / 100.0
            if float(fair_now) < float(q["fair_at_submission"]) - adverse_thresh - 1e-12:
                decline = decline_reason or "last_look_fair_fall"

        if decline is not None:
            self.journal.set_quote_state(quote_id, Q_DECLINED, cur_now, note=decline)
            self._hold_decline_reservation(quote_id, decline, cur_now)
            _emit_confirm_latency("declined_last_look", decline_reason=decline)
            return "DECLINED"

        # Anchor deadline on monotonic receipt timestamp minus safety margin; fail closed if missing.
        anchor_mono = receipt_mono if receipt_mono is not None else accept_mono
        if anchor_mono is None:
            self.journal.set_quote_state(
                quote_id, Q_DECLINED, cur_now, note="confirm_anchor_unavailable"
            )
            self._hold_decline_reservation(quote_id, "confirm_anchor_unavailable", cur_now)
            self.journal.event(
                "s2_confirm_anchor_unavailable",
                q["rfq_id"],
                {"quote_id": quote_id},
                cur_now,
            )
            _emit_confirm_latency("declined_anchor_unavailable")
            return "DECLINED"

        effective_budget = max(0.0, self.s2_cfg.last_look_window_s - S2_CONFIRM_SAFETY_MARGIN_S)
        deadline_mono = float(anchor_mono) + effective_budget
        now_mono = float(self._mono_clock())
        elapsed_s = now_mono - float(anchor_mono)
        if now_mono > deadline_mono + 1e-9:
            self.journal.set_quote_state(
                quote_id, Q_DECLINED, cur_now, note="confirm_deadline_exceeded"
            )
            self._hold_decline_reservation(quote_id, "confirm_deadline_exceeded", cur_now)
            self.journal.event(
                "s2_confirm_deadline_expired",
                q["rfq_id"],
                {"quote_id": quote_id, "elapsed_s": round(elapsed_s, 6), "budget_s": effective_budget},
                cur_now,
            )
            _emit_confirm_latency("declined_deadline_exceeded", elapsed_s=round(elapsed_s, 6))
            return "DECLINED"

        if self.armed:
            _call_start_mono = float(self._mono_clock())
            if receipt_mono is not None:
                _latency_base["receipt_to_confirm_call_s"] = round(
                    _call_start_mono - float(receipt_mono), 6
                )
            try:
                self.transport.confirm_quote(
                    q["venue_quote_id"],
                    q["rfq_id"],
                    deadline_mono=deadline_mono,
                )
                _latency_base["confirm_call_s"] = round(
                    float(self._mono_clock()) - _call_start_mono, 6
                )
            except S2ConfirmDeadlineExpired as exc:
                _latency_base["confirm_call_s"] = round(
                    float(self._mono_clock()) - _call_start_mono, 6
                )
                self.journal.set_quote_state(
                    quote_id, Q_DECLINED, cur_now, note="confirm_deadline_exceeded"
                )
                self._hold_decline_reservation(quote_id, "confirm_deadline_exceeded", cur_now)
                self.journal.event(
                    "s2_confirm_deadline_expired",
                    q["rfq_id"],
                    {"quote_id": quote_id, "detail": str(exc)},
                    cur_now,
                )
                _emit_confirm_latency("declined_deadline_exceeded_in_transport")
                return "DECLINED"
            except Exception as exc:  # noqa: BLE001
                _latency_base["confirm_call_s"] = round(
                    float(self._mono_clock()) - _call_start_mono, 6
                )
                self.journal.event(
                    "s2_confirm_failed",
                    q["rfq_id"],
                    {"quote_id": quote_id, "error": repr(exc)},
                    cur_now,
                )
                _emit_confirm_latency("confirm_failed")
                # R7: transient 429/5xx/timeout must NEVER kill; hold reservation
                # for recovery (venue auto-cancels unconfirmed quote at accept + 3s).
                if is_hard_auth_error(exc):
                    self.cancel_resting_on_stop("confirm_auth_failed", now=cur_now)
                    self.journal.trip_kill(f"terminal auth on confirm {quote_id}: {exc!r}", cur_now)
                    return "STOP_CONFIRM_FAILED"
                self.journal.set_quote_state(
                    quote_id, Q_DECLINED, cur_now, note=f"confirm_transient_failed: {exc!r}"[:200]
                )
                self._hold_decline_reservation(quote_id, "confirm_transient_failed", cur_now)
                return "DECLINED"

        self.journal.set_quote_state(quote_id, Q_CONFIRMED, cur_now)
        _emit_confirm_latency("confirmed")
        return "CONFIRMED"

    def _book_into_ledger_safe(
        self,
        *,
        position_id: str,
        quote_row: dict,
        quantity: float,
        price: float,
        fee_actual: float | None,
        now: float,
    ) -> dict | None:
        """Book a real execution into `self.ledger`, reconstructing quote reservation if missing."""
        quote_id = str(quote_row["quote_id"])
        if self.ledger.get_quote_row(quote_id) is None:
            dec = self.journal.decision_for_rfq(str(quote_row["rfq_id"]))
            games = tuple((dec or {}).get("games") or ())
            shape = "target_cost" if (dec and dec.get("resolved_quantity") is None) else "resolved"
            _raw_qty = float(quote_row.get("quantity") or 1)
            _qty_h = contracts_to_hundredths(_raw_qty)
            c_bound = hundredths_to_contracts(_qty_h) if _qty_h is not None else max(1.0, _raw_qty)
            self.ledger.ensure_quote_reservation_for_recovery(
                quote_id=quote_id,
                rfq_id=str(quote_row["rfq_id"]),
                event_date=str(quote_row.get("event_date") or "1970-01-01"),
                games=games,
                shape=shape,
                price=float(quote_row["price"]),
                c_bound=c_bound,
                reserved_fee=float(quote_row.get("reserved_fee") or 0.0),
                reserved_wc=float(quote_row.get("reserved_exposure") or 0.0),
                created_ts=float(quote_row.get("created_ts") or now),
            )
        qty_hundredths = contracts_to_hundredths(quantity)
        book_qty = hundredths_to_contracts(qty_hundredths) if qty_hundredths is not None else float(quantity)
        book_price = float(price) if (isinstance(price, (int, float)) and 0.0 < float(price) < 1.0) else float(quote_row["price"])
        book_fee = fee_actual if (fee_actual is None or (isinstance(fee_actual, (int, float)) and float(fee_actual) >= 0.0)) else None
        if book_qty <= 0.0 or not math.isfinite(book_qty):
            return None
        return self.ledger.book_execution(
            position_id=position_id,
            quote_id=quote_id,
            quantity=book_qty,
            price=book_price,
            fee_actual=book_fee,
            now=now,
        )

    def _check_execution_discrepancies(
        self,
        *,
        quote_row: dict,
        side: str,
        price: float,
        quantity: float,
        fee_actual: float | None,
        ledger_res: dict | None,
        now: float,
    ) -> str | None:
        """Evaluate execution integrity checks and trip halts AFTER ledger booking."""
        quote_id = str(quote_row["quote_id"])
        rfq_id = str(quote_row["rfq_id"])
        if side != "no":
            self.trip_integrity_halt(
                f"wrong-side execution on {quote_id}: side {side!r}",
                now=now,
            )
            return "STOP_WRONG_SIDE"

        rq = self.ledger.get_quote_row(quote_id)
        rb_hundredths = None if rq is None else rq["readback_count"]
        qty_hundredths = contracts_to_hundredths(quantity)
        if rb_hundredths is None or qty_hundredths is None or qty_hundredths > int(rb_hundredths):
            rb_contracts = hundredths_to_contracts(int(rb_hundredths)) if rb_hundredths is not None else None
            self.journal.event(
                "s2_executed_over_readback",
                rfq_id,
                {
                    "quote_id": quote_id,
                    "executed_qty": quantity,
                    "executed_hundredths": qty_hundredths,
                    "readback_count": rb_contracts,
                    "readback_hundredths": rb_hundredths,
                },
                now,
            )
            self.trip_integrity_halt(
                f"executed count {quantity} exceeds read-back {rb_contracts} on {quote_id}",
                now=now,
            )
            return "STOP_EXECUTED_OVER_READBACK"

        if abs(float(price) - float(quote_row["price"])) > 1e-9:
            self.trip_integrity_halt(
                f"unreconciled execution price on {quote_id}: {price} vs {quote_row['price']}",
                now=now,
            )
            return "STOP_UNRECONCILED_PRICE"

        if fee_actual is None:
            self.cancel_resting_on_stop("fee_unreported", now=now)
            self.journal.trip_kill(
                f"fee unreported at execution on {quote_id}: unreconciled state",
                now,
            )
            return "STOP_FEE_UNREPORTED"

        exact_qty = hundredths_to_contracts(qty_hundredths)
        fee_cap = fee_bound(exact_qty, price, self.s2_cfg)
        if float(fee_actual) > fee_cap + 1e-9:
            self.trip_integrity_halt(
                f"fee beyond bound on {quote_id}: actual {fee_actual:.4f} > bound {fee_cap:.4f}",
                now=now,
            )
            return "STOP_FEE_BREACH"

        if ledger_res is not None and ledger_res.get("violations"):
            self.trip_integrity_halt(
                f"cap breach after execution on {quote_id}: {ledger_res['violations']}",
                now=now,
            )
            return "STOP_CAP_BREACH"

        return None

    def on_execution(
        self,
        quote_id: str,
        venue_execution_id: str,
        side: str,
        price: float,
        quantity: float,
        fee_actual: float | None,
        now: float | None = None,
    ) -> str:
        cur_now = float(self._clock()) if now is None else float(now)
        q = self.journal.get_quote(quote_id)
        if q is None or q["state"] == Q_EXECUTED:
            return "IGNORED"

        qty_hundredths = contracts_to_hundredths(quantity)
        stored_qty = hundredths_to_contracts(qty_hundredths) if qty_hundredths is not None else float(quantity)
        execution_id = f"ex:{venue_execution_id or quote_id}"
        position_id = self.journal.record_execution(
            execution_id=execution_id,
            quote_id=quote_id,
            venue_execution_id=venue_execution_id,
            side=side,
            price=price,
            quantity=stored_qty,
            fee_actual=fee_actual,
            ts=cur_now,
        )
        self.journal.set_quote_state(quote_id, Q_EXECUTED, cur_now)
        self._last_fill_ts = cur_now
        self._reserved_since_read.pop(quote_id, None)

        # Book real execution into S2RiskLedger FIRST, before halting on discrepancies.
        res = self._book_into_ledger_safe(
            position_id=position_id,
            quote_row=q,
            quantity=stored_qty,
            price=price,
            fee_actual=fee_actual,
            now=cur_now,
        )
        self.request_balance_refresh("fill", cur_now)
        stop_code = self._check_execution_discrepancies(
            quote_row=q,
            side=side,
            price=price,
            quantity=stored_qty,
            fee_actual=fee_actual,
            ledger_res=res,
            now=cur_now,
        )
        if stop_code is not None:
            return stop_code

        assert res is not None
        stops = res["stops"]
        if stops.get("envelope_halt"):
            self.trip_envelope_halt(str(stops["envelope_halt"]), now=cur_now)
            return "STOP_ENVELOPE_HALT"
        if stops.get("daily_fill_budget"):
            self.journal.event(
                "s2_daily_fill_budget_stop",
                q["rfq_id"],
                {"fills_today": res["fills_today"]},
                cur_now,
            )
            self.cancel_resting_on_stop("daily_fill_budget", now=cur_now)
        if stops.get("daily_settled_stop") or stops.get("daily_intraday_brake"):
            self.journal.event("s2_daily_loss_stop", q["rfq_id"], stops, cur_now)
            _write_alert_file(
                self._state_dir,
                "s2_daily_stop_alert.json",
                {"ts": round(cur_now, 4), "stops": stops},
            )
            self.cancel_resting_on_stop("daily_loss_stop", now=cur_now)
        return position_id

    def on_settlement(
        self,
        *,
        position_id: str,
        outcome: str,
        cashflow: float,
        now: float | None = None,
    ) -> dict:
        """Mirror a settled position into S2RiskLedger and evaluate daily/envelope stops."""
        cur_now = float(self._clock()) if now is None else float(now)
        res = self.ledger.settle_position(
            position_id=position_id,
            outcome=outcome,
            cashflow=cashflow,
            now=cur_now,
        )
        stops = res["stops"]
        if stops.get("envelope_halt"):
            self.trip_envelope_halt(str(stops["envelope_halt"]), now=cur_now)
        elif stops.get("daily_settled_stop") or stops.get("daily_intraday_brake"):
            self.journal.event("s2_daily_loss_stop", position_id, stops, cur_now)
            _write_alert_file(
                self._state_dir,
                "s2_daily_stop_alert.json",
                {"ts": round(cur_now, 4), "stops": stops},
            )
            self.cancel_resting_on_stop("daily_loss_stop", now=cur_now)
        self.request_balance_refresh("settlement", cur_now)
        return res

    # ---- cancellation & expiry ------------------------------------------------------
    def request_cancel(self, quote_id: str, reason: str, now: float | None = None) -> str:
        res = super().request_cancel(quote_id, reason, now=now)
        return res

    def on_cancel_ack(self, quote_id: str, now: float | None = None) -> str:
        cur_now = float(self._clock()) if now is None else float(now)
        res = super().on_cancel_ack(quote_id, now=cur_now)
        if res == "CANCELLED":
            self._reserved_since_read.pop(quote_id, None)
            self.ledger.release_quote(quote_id, now=cur_now)
            self.request_balance_refresh("cancel_confirm", cur_now)
        return res

    def on_rfq_deleted(self, rfq_id: str, now: float | None = None) -> str:
        cur_now = float(self._clock()) if now is None else float(now)
        q = self.journal.quote_for_rfq(rfq_id)
        res = super().on_rfq_deleted(rfq_id, now=cur_now)
        if res == "EXPIRED" and q is not None:
            self._reserved_since_read.pop(q["quote_id"], None)
            self.ledger.release_quote(q["quote_id"], now=cur_now)
        return res

    def tick(self, now: float | None = None) -> list[str]:
        cur_now = float(self._clock()) if now is None else float(now)
        self.refresh_shard_balance(cur_now)
        out = []
        for q in self.journal.quotes_in((Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED)):
            anchor = q["sent_ts"] or q["created_ts"]
            if cur_now - anchor >= self.s2_cfg.ttl_seconds:
                out.append(self.request_cancel(q["quote_id"], "lifetime_10s", cur_now))
        return out

    # ---- kill & cross-store recovery coordinator ------------------------------------
    def _venue_quote_lookup(self, quote: dict) -> tuple[bool, dict | None]:
        """Query venue for `quote` (`get_quotes` full scan, or `get_quote(vid)` when status present).

        Returns `(query_succeeded, matching_venue_quote_dict_or_None)`. Never returns
        `(True, None)` unless a complete status scan succeeded without error.
        """
        vid = quote.get("venue_quote_id")
        reader = self.transport if self.armed else getattr(self, "_venue_reader", None)
        if reader is None:
            return False, None
        has_quotes = (
            reader.has_quotes_surface()
            if hasattr(reader, "has_quotes_surface")
            else hasattr(reader, "get_quotes")
        )
        if vid and hasattr(reader, "get_quote"):
            try:
                res = reader.get_quote(vid)
                if isinstance(res, dict) and (res.get("status") is not None or not has_quotes):
                    return True, res
            except Exception:  # noqa: BLE001
                pass

        if has_quotes:
            rfq_id = str(quote.get("rfq_id") or "")
            seen_any_list = False
            for status in ("open", "executed", "cancelled", "expired"):
                try:
                    rows = reader.get_quotes(status=status) or []
                    seen_any_list = True
                except Exception:  # noqa: BLE001
                    return False, None
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    row_vid = str(row.get("id") or row.get("quote_id") or "")
                    row_rfq = str(row.get("rfq_id") or "")
                    if (vid and row_vid == str(vid)) or (rfq_id and row_rfq == rfq_id):
                        if "status" not in row:
                            row = {**row, "status": status}
                        return True, row
            if seen_any_list:
                return True, None

        return False, None

    def _book_venue_execution_row(self, q: dict, v_row: dict, now: float) -> str | None:
        qid = str(q["quote_id"])
        v_vid = str(v_row.get("id") or v_row.get("quote_id") or q.get("venue_quote_id") or "")
        qty_hundredths = None
        for k in ("contracts_accepted_fp", "executed_contracts_fp", "contracts_fp", "contracts", "count_fp", "count"):
            if v_row.get(k) is not None:
                qty_hundredths = contracts_to_hundredths(v_row[k])
                if qty_hundredths is not None:
                    break
        if qty_hundredths is None:
            return None
        qty_val = hundredths_to_contracts(qty_hundredths)
        fee_val = None
        for fk in ("fee_actual", "fee_dollars", "fee_cost", "fee"):
            if v_row.get(fk) is not None:
                fee_val = float(v_row[fk])
                break
        return self.on_execution(
            qid,
            str(v_row.get("order_id") or v_row.get("execution_id") or v_vid or qid),
            str(v_row.get("accepted_side") or v_row.get("side") or "no").lower(),
            float(v_row.get("no_bid_dollars") or q["price"]),
            qty_val,
            fee_val,
            now=now,
        )

    def _absent_proof_keys(self, prefix: str, qid: str) -> tuple[str, str]:
        return f"{prefix}_absent_rounds:{qid}", f"{prefix}_first_absent_ts:{qid}"

    def _clear_absent_proof(self, prefix: str, qid: str) -> None:
        rounds_key, first_ts_key = self._absent_proof_keys(prefix, qid)
        self.journal.meta_del(rounds_key)
        self.journal.meta_del(first_ts_key)

    # ---- decline-reservation holds (R3 contained item) -------------------------
    # A last-look decline is a LOCAL decision. The venue cancels a non-confirmed
    # quote at acceptance + 3 s (demo probe Q4), but the reservation is NOT
    # released at the local decline: it is held until venue terminal evidence
    # (status cancelled/expired, a booked execution, or the standard two-round
    # absent-proof spanning the 120 s grace) arrives in the recovery protocol.
    DECLINE_HOLD_META_PREFIX = "s2_decline_hold:"

    def _hold_decline_reservation(self, quote_id: str, decline_note: str, now: float) -> None:
        self.journal.meta_set(f"{self.DECLINE_HOLD_META_PREFIX}{quote_id}", str(float(now)))
        self.journal.event(
            "s2_decline_reservation_held",
            None,
            {"quote_id": quote_id, "decline": decline_note},
            now,
        )

    def _decline_held_quote_ids(self) -> list[str]:
        with self.journal._lock:
            rows = self.journal._c.execute(
                "SELECT key FROM meta WHERE key LIKE ?",
                (f"{self.DECLINE_HOLD_META_PREFIX}%",),
            ).fetchall()
        return [str(r[0])[len(self.DECLINE_HOLD_META_PREFIX):] for r in rows]

    def _release_decline_hold(self, quote_id: str, evidence: str, now: float) -> None:
        self.journal.meta_del(f"{self.DECLINE_HOLD_META_PREFIX}{quote_id}")
        self._clear_absent_proof("s2_decline", quote_id)
        self.ledger.release_quote(quote_id, now=now)
        self.journal.event(
            "s2_decline_reservation_released",
            None,
            {"quote_id": quote_id, "evidence": evidence},
            now,
        )

    def _process_decline_holds(self, cur_now: float) -> tuple[int, float]:
        """Resolve held decline reservations against venue evidence.

        Returns (held_count, held_exposure). A hold is released ONLY on
        terminal venue evidence; a still-open declined quote is deleted
        (the venue should have auto-cancelled it at acceptance + 3 s) and
        the hold persists until a later sweep confirms the terminal state.
        """
        held = 0
        held_exposure = 0.0
        for qid in self._decline_held_quote_ids():
            q = self.journal.get_quote(qid)
            if q is None:
                # Journal row gone: nothing to hold against; drop the marker.
                self.journal.meta_del(f"{self.DECLINE_HOLD_META_PREFIX}{qid}")
                self._clear_absent_proof("s2_decline", qid)
                continue
            ok_lookup, v_row = self._venue_quote_lookup(q)
            if ok_lookup and v_row is not None:
                v_status = str(v_row.get("status") or "").lower()
                if v_status == "executed":
                    booked = self._book_venue_execution_row(q, v_row, cur_now)
                    if booked is None:
                        # Quote rows carry the executed count as
                        # `no_contracts_fp` (probe Q1/Q2), which the generic
                        # booking row parser does not read; book from the
                        # read-back count before giving up.
                        rb_h = _parse_no_contracts_fp(v_row)
                        if rb_h is not None:
                            fee_val = None
                            for fk in ("fee_actual", "fee_dollars", "fee_cost", "fee"):
                                if v_row.get(fk) is not None:
                                    fee_val = float(v_row[fk])
                                    break
                            booked = self.on_execution(
                                qid,
                                str(v_row.get("order_id") or v_row.get("id") or q.get("venue_quote_id") or qid),
                                str(v_row.get("accepted_side") or v_row.get("side") or "no").lower(),
                                float(q["price"]),
                                hundredths_to_contracts(rb_h),
                                fee_val,
                                now=cur_now,
                            )
                    if booked is not None:
                        self.journal.event(
                            "s2_decline_hold_executed_booked",
                            q.get("rfq_id"),
                            {"quote_id": qid, "venue_status": v_status},
                            cur_now,
                        )
                        self.journal.meta_del(f"{self.DECLINE_HOLD_META_PREFIX}{qid}")
                        self._clear_absent_proof("s2_decline", qid)
                        continue
                    # Booking failed: keep the hold (fall through to the
                    # held accounting below) rather than dropping the
                    # reservation with the execution unbooked.
                if v_status in ("cancelled", "canceled", "expired"):
                    self._release_decline_hold(qid, f"venue_status_{v_status}", cur_now)
                    continue
                if v_status == "open":
                    vid = q.get("venue_quote_id")
                    if vid:
                        try:
                            self.transport.delete_quote(str(vid))
                            self.journal.event(
                                "s2_decline_hold_delete_sent",
                                None,
                                {"quote_id": qid, "venue_quote_id": str(vid)},
                                cur_now,
                            )
                        except Exception as exc:  # noqa: BLE001
                            self.journal.event(
                                "s2_decline_hold_delete_failed",
                                None,
                                {"quote_id": qid, "error": repr(exc)},
                                cur_now,
                            )
            elif ok_lookup and v_row is None:
                proof_met, _rounds, _elapsed = self._record_absent_round("s2_decline", qid, cur_now)
                if proof_met:
                    self._release_decline_hold(qid, "absent_proof", cur_now)
                    continue
            held += 1
            held_exposure += float(q["reserved_exposure"])
        return held, held_exposure

    def _record_absent_round(self, prefix: str, qid: str, now: float) -> tuple[bool, int, float]:
        """Record a clean absent venue lookup; return `(proof_met, rounds, elapsed_s)`."""
        rounds_key, first_ts_key = self._absent_proof_keys(prefix, qid)
        cur_rounds = int(self.journal.meta_get(rounds_key) or 0) + 1
        first_absent_raw = self.journal.meta_get(first_ts_key)
        if first_absent_raw is None:
            first_absent_ts = now
            self.journal.meta_set(first_ts_key, str(first_absent_ts))
        else:
            first_absent_ts = float(first_absent_raw)
        self.journal.meta_set(rounds_key, str(cur_rounds))
        elapsed_s = now - first_absent_ts
        proof_met = (
            cur_rounds >= SEND_UNCERTAIN_ABSENT_ROUNDS
            and elapsed_s >= SEND_UNCERTAIN_GRACE_S - 1e-9
        )
        return proof_met, cur_rounds, elapsed_s

    def _reconcile_cross_stores_and_venue(
        self,
        cur_now: float,
        *,
        cancel_resting: bool,
        reason: str,
    ) -> dict:
        """Durable cross-store + venue recovery protocol."""
        orphan_released = 0
        orphan_flagged = 0
        execs_booked = 0
        settlements_synced = 0
        cancelled_now = 0

        # Step A: Reconcile journal executions -> S2RiskLedger (book first, then halt on discrepancies)
        with self.journal._lock:
            j_execs = [dict(r) for r in self.journal._c.execute("SELECT * FROM executions ORDER BY ts ASC").fetchall()]
            j_positions = {
                str(r["position_id"]): dict(r)
                for r in self.journal._c.execute("SELECT * FROM positions").fetchall()
            }

        for ex in j_execs:
            exec_id = str(ex["execution_id"])
            pos_id = f"pos:{exec_id}"
            qid = str(ex["quote_id"])
            q_row = self.journal.get_quote(qid)
            if q_row is None:
                continue
            if q_row["state"] != Q_EXECUTED:
                self.journal.set_quote_state(qid, Q_EXECUTED, cur_now, note="recovery_sync_executed")

            if self.ledger.get_position_row(pos_id) is None:
                res = self._book_into_ledger_safe(
                    position_id=pos_id,
                    quote_row=q_row,
                    quantity=float(ex["quantity"]),
                    price=float(ex["price"]),
                    fee_actual=ex["fee_actual"],
                    now=cur_now,
                )
                execs_booked += 1
                self.journal.event(
                    "s2_recovery_booked_execution",
                    q_row["rfq_id"],
                    {"position_id": pos_id, "quote_id": qid},
                    cur_now,
                )
                self._check_execution_discrepancies(
                    quote_row=q_row,
                    side=str(ex["side"]),
                    price=float(ex["price"]),
                    quantity=float(ex["quantity"]),
                    fee_actual=ex["fee_actual"],
                    ledger_res=res,
                    now=cur_now,
                )
            else:
                # Already booked in ledger: ensure any missed discrepancy halt or stop was tripped
                self._check_execution_discrepancies(
                    quote_row=q_row,
                    side=str(ex["side"]),
                    price=float(ex["price"]),
                    quantity=float(ex["quantity"]),
                    fee_actual=ex["fee_actual"],
                    ledger_res={"violations": self.ledger.audit_caps()},
                    now=cur_now,
                )

            # Sync settled state if journal position already settled but ledger position still open
            j_pos = j_positions.get(pos_id)
            l_pos = self.ledger.get_position_row(pos_id)
            if (
                j_pos is not None
                and j_pos.get("state") == "settled"
                and j_pos.get("cashflow") is not None
                and (l_pos is None or l_pos.get("state") != "settled")
            ):
                self.on_settlement(
                    position_id=pos_id,
                    outcome=str(j_pos.get("outcome") or "unresolved"),
                    cashflow=float(j_pos["cashflow"]),
                    now=cur_now,
                )
                settlements_synced += 1

        # Also sync any ledger-level halts/violations back to journal
        if self.ledger.integrity_halted and self.journal.meta_get(INTEGRITY_HALT_META_KEY) is None:
            self.trip_integrity_halt(
                self.ledger.integrity_halt_reason or "recovery_ledger_integrity_halt",
                now=cur_now,
            )
        if self.ledger.envelope_halted and self.journal.meta_get(ENVELOPE_HALT_META_KEY) is None:
            self.trip_envelope_halt("recovery_ledger_envelope_halt", now=cur_now)

        # Step B: Reconcile orphan risk reservations (risk_quotes reserved with no journal quote)
        # Release requires >= SEND_UNCERTAIN_ABSENT_ROUNDS clean absent lookups spanning
        # >= SEND_UNCERTAIN_GRACE_S, matching Step F.
        for rq in self.ledger.reserved_quotes():
            qid = str(rq["quote_id"])
            if self.journal.get_quote(qid) is not None:
                continue
            ok_lookup, v_row = self._venue_quote_lookup(
                {"quote_id": qid, "rfq_id": rq["rfq_id"], "venue_quote_id": None}
            )
            if ok_lookup and v_row is None and self.journal.get_quote(qid) is None:
                proof_met, cur_rounds, elapsed_s = self._record_absent_round("s2_orphan", qid, cur_now)
                if proof_met:
                    self.ledger.release_quote(qid, now=cur_now)
                    self._clear_absent_proof("s2_orphan", qid)
                    orphan_released += 1
                    self.journal.event(
                        "s2_orphan_reservation_released",
                        str(rq["rfq_id"]),
                        {"quote_id": qid, "rounds": cur_rounds, "elapsed": round(elapsed_s, 4)},
                        cur_now,
                    )
                else:
                    orphan_flagged += 1
                    self.journal.event(
                        "s2_orphan_reservation_kept",
                        str(rq["rfq_id"]),
                        {
                            "quote_id": qid,
                            "venue_lookup_ok": True,
                            "venue_found": False,
                            "rounds": cur_rounds,
                            "elapsed": round(elapsed_s, 4),
                        },
                        cur_now,
                    )
            else:
                if ok_lookup and v_row is not None:
                    self._clear_absent_proof("s2_orphan", qid)
                orphan_flagged += 1
                self.journal.event(
                    "s2_orphan_reservation_kept",
                    str(rq["rfq_id"]),
                    {"quote_id": qid, "venue_lookup_ok": ok_lookup, "venue_found": v_row is not None},
                    cur_now,
                )

        # Step C: Cancel resting quotes if requested (kill/halt/stop)
        if cancel_resting:
            for q in self.journal.quotes_in((Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED)):
                if self.request_cancel(q["quote_id"], f"kill: {reason}", cur_now) != "IGNORED":
                    cancelled_now += 1
        else:
            # Reconcile any resting quotes against venue records for missed fills/cancels/expiries
            for q in self.journal.quotes_in((Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED)):
                ok_lookup, v_row = self._venue_quote_lookup(q)
                if not ok_lookup or v_row is None:
                    continue
                v_status = str(v_row.get("status") or "").lower()
                if v_status == "executed":
                    self._book_venue_execution_row(q, v_row, cur_now)
                elif v_status == "cancelled":
                    self.journal.set_quote_state(str(q["quote_id"]), Q_CANCELLED, cur_now, note="recovery_venue_cancelled")
                    self.ledger.release_quote(str(q["quote_id"]), now=cur_now)
                elif v_status == "expired":
                    self.journal.set_quote_state(str(q["quote_id"]), Q_EXPIRED, cur_now, note="recovery_venue_expired")
                    self.ledger.release_quote(str(q["quote_id"]), now=cur_now)

        # Step D: Resolve Q_INTENT (crash between persist_intent and send/mark_sent)
        # Unsent proof requires >= SEND_UNCERTAIN_ABSENT_ROUNDS clean absent lookups
        # spanning >= SEND_UNCERTAIN_GRACE_S, matching Step F.
        for q in self.journal.quotes_in((Q_INTENT,)):
            qid = str(q["quote_id"])
            ok_lookup, v_row = self._venue_quote_lookup(q)
            if not ok_lookup:
                continue
            if v_row is None:
                proof_met, cur_rounds, elapsed_s = self._record_absent_round("s2_intent", qid, cur_now)
                if proof_met:
                    self.journal.set_quote_state(
                        qid,
                        Q_UNSENT,
                        cur_now,
                        note=f"recovery_intent_absent_on_venue(rounds={cur_rounds},elapsed={elapsed_s:.1f}s)",
                    )
                    self.ledger.release_quote(qid, now=cur_now)
                    self._clear_absent_proof("s2_intent", qid)
                else:
                    self.journal.event(
                        "s2_intent_absent_pending",
                        str(q.get("rfq_id") or ""),
                        {"quote_id": qid, "rounds": cur_rounds, "elapsed": round(elapsed_s, 4)},
                        cur_now,
                    )
                continue
            self._clear_absent_proof("s2_intent", qid)
            v_vid = str(v_row.get("id") or v_row.get("quote_id") or "")
            v_status = str(v_row.get("status") or "open").lower()
            if v_status == "executed":
                self._book_venue_execution_row(q, v_row, cur_now)
            elif v_status == "cancelled":
                self.journal.set_quote_state(qid, Q_CANCELLED, cur_now, note="recovery_intent_cancelled")
                self.ledger.release_quote(qid, now=cur_now)
            elif v_status == "expired":
                self.journal.set_quote_state(qid, Q_EXPIRED, cur_now, note="recovery_intent_expired")
                self.ledger.release_quote(qid, now=cur_now)
            elif v_status == "open" and v_vid:
                self.journal.mark_sent(qid, v_vid, cur_now)
                if cancel_resting:
                    if self.request_cancel(qid, f"kill: {reason}", cur_now) != "IGNORED":
                        cancelled_now += 1

        # Step E: Retry / resolve Q_CANCEL_PENDING (book if executed!)
        for q in self.journal.quotes_in((Q_CANCEL_PENDING,)):
            qid = str(q["quote_id"])
            vid = q.get("venue_quote_id")
            self._unresolved_first_seen.setdefault(qid, cur_now)

            ok_lookup, v_row = self._venue_quote_lookup(q)
            if ok_lookup and v_row is not None:
                v_status = str(v_row.get("status") or "").lower()
                if v_status == "executed":
                    self._book_venue_execution_row(q, v_row, cur_now)
                    continue
                if v_status == "cancelled":
                    self.journal.set_quote_state(qid, Q_CANCELLED, cur_now, note="recovery_venue_cancelled")
                    self.ledger.release_quote(qid, now=cur_now)
                    continue
                if v_status == "expired":
                    self.journal.set_quote_state(qid, Q_EXPIRED, cur_now, note="recovery_venue_expired")
                    self.ledger.release_quote(qid, now=cur_now)
                    continue

            if self.armed and vid:
                try:
                    self.transport.delete_quote(vid)
                except Exception as exc:  # noqa: BLE001
                    self._cancel_retry_counts[qid] = self._cancel_retry_counts.get(qid, 0) + 1
                    self.journal.set_quote_state(
                        qid, Q_CANCEL_PENDING, cur_now, note=f"recovery delete retry failed: {exc!r}"
                    )
                    continue

                ok_post, v_post = self._venue_quote_lookup(q)
                post_status = str(v_post.get("status") or "").lower() if v_post is not None else ""
                if ok_post and v_post is not None and post_status == "executed":
                    self._book_venue_execution_row(q, v_post, cur_now)
                elif ok_post and (v_post is None or post_status == "cancelled"):
                    self.journal.set_quote_state(qid, Q_CANCELLED, cur_now, note="recovery_delete_confirmed")
                    self.ledger.release_quote(qid, now=cur_now)
                elif ok_post and post_status == "expired":
                    self.journal.set_quote_state(qid, Q_EXPIRED, cur_now, note="recovery_venue_expired")
                    self.ledger.release_quote(qid, now=cur_now)
                else:
                    self._cancel_retry_counts[qid] = self._cancel_retry_counts.get(qid, 0) + 1

        # Step F: Resolve Q_SEND_UNCERTAIN against venue records
        # Unsent proof requires >= SEND_UNCERTAIN_ABSENT_ROUNDS (2) clean absent rounds
        # spanning >= SEND_UNCERTAIN_GRACE_S (120.0s), persisted durably in journal meta.
        for q in self.journal.quotes_in((Q_SEND_UNCERTAIN,)):
            qid = str(q["quote_id"])
            rfq_id = str(q.get("rfq_id") or "")
            self._unresolved_first_seen.setdefault(qid, cur_now)

            ok_lookup, v_row = self._venue_quote_lookup(q)
            if not ok_lookup:
                self._cancel_retry_counts[qid] = self._cancel_retry_counts.get(qid, 0) + 1
                continue

            if v_row is None:
                proof_met, cur_rounds, elapsed_absent_s = self._record_absent_round("s2_send_uncertain", qid, cur_now)
                if proof_met:
                    self.journal.set_quote_state(
                        qid,
                        Q_UNSENT,
                        cur_now,
                        note="send_uncertain_absent_on_venue",
                    )
                    self.ledger.release_quote(qid, now=cur_now)
                    self._clear_absent_proof("s2_send_uncertain", qid)
                    self._clear_pending_reconcile(qid)
                    self._pending_acceptances.pop(rfq_id, None)
                    self.journal.event(
                        "s2_pending_reconcile_resolved",
                        rfq_id,
                        {
                            "quote_id": qid,
                            "rfq_id": rfq_id,
                            "outcome": "absent_released",
                            "rounds": cur_rounds,
                            "elapsed_s": round(elapsed_absent_s, 4),
                        },
                        cur_now,
                    )
                continue

            # Found on venue: clear durable absent counters
            self._clear_absent_proof("s2_send_uncertain", qid)
            v_vid = str(v_row.get("id") or v_row.get("quote_id") or "")
            v_status = str(v_row.get("status") or "open").lower()
            if v_vid and not q.get("venue_quote_id"):
                self.journal.set_quote_state(qid, Q_SEND_UNCERTAIN, cur_now, venue_quote_id=v_vid)
            if v_status == "cancelled":
                self.journal.set_quote_state(qid, Q_CANCELLED, cur_now, note="recovery_send_cancelled")
                self.ledger.release_quote(qid, now=cur_now)
                self._clear_pending_reconcile(qid)
                self._pending_acceptances.pop(rfq_id, None)
                self.journal.event(
                    "s2_pending_reconcile_resolved",
                    rfq_id,
                    {
                        "quote_id": qid,
                        "rfq_id": rfq_id,
                        "venue_quote_id": v_vid,
                        "outcome": "venue_cancelled",
                    },
                    cur_now,
                )
            elif v_status == "expired":
                self.journal.set_quote_state(qid, Q_EXPIRED, cur_now, note="recovery_send_expired")
                self.ledger.release_quote(qid, now=cur_now)
                self._clear_pending_reconcile(qid)
                self._pending_acceptances.pop(rfq_id, None)
                self.journal.event(
                    "s2_pending_reconcile_resolved",
                    rfq_id,
                    {
                        "quote_id": qid,
                        "rfq_id": rfq_id,
                        "venue_quote_id": v_vid,
                        "outcome": "venue_expired",
                    },
                    cur_now,
                )
            elif v_status == "open":
                self.journal.mark_sent(qid, v_vid, cur_now)
                self._clear_pending_reconcile(qid)
                self.journal.event(
                    "s2_pending_reconcile_resolved",
                    rfq_id,
                    {
                        "quote_id": qid,
                        "rfq_id": rfq_id,
                        "venue_quote_id": v_vid,
                        "outcome": "found",
                    },
                    cur_now,
                )
                if cancel_resting:
                    self._pending_acceptances.pop(rfq_id, None)
                    if self.armed and v_vid:
                        try:
                            self.transport.delete_quote(v_vid)
                        except Exception as exc:  # noqa: BLE001
                            self.journal.set_quote_state(
                                qid, Q_CANCEL_PENDING, cur_now, note=f"recovery cancel of uncertain send failed: {exc!r}"
                            )
                            continue
                        ok_post, v_post = self._venue_quote_lookup({**q, "venue_quote_id": v_vid})
                        post_status = str(v_post.get("status") or "").lower() if v_post is not None else ""
                        if ok_post and v_post is not None and post_status == "executed":
                            self._book_venue_execution_row(q, v_post, cur_now)
                        elif ok_post and (v_post is None or post_status == "cancelled"):
                            self.journal.set_quote_state(qid, Q_CANCELLED, cur_now, note="recovery_uncertain_cancelled")
                            self.ledger.release_quote(qid, now=cur_now)
                        else:
                            self.journal.set_quote_state(qid, Q_CANCEL_PENDING, cur_now, note="recovery_uncertain_cancel_sent")
                else:
                    self._drain_pending_acceptance(rfq_id)
            elif v_status == "executed":
                self._book_venue_execution_row(q, v_row, cur_now)
                self._clear_pending_reconcile(qid)
                self._pending_acceptances.pop(rfq_id, None)
                self.journal.event(
                    "s2_pending_reconcile_resolved",
                    rfq_id,
                    {
                        "quote_id": qid,
                        "rfq_id": rfq_id,
                        "venue_quote_id": v_vid,
                        "outcome": "venue_executed",
                    },
                    cur_now,
                )

        # Step F2: Resolve decline-reservation holds against venue terminal
        # evidence (a local decline never releases its own reservation).
        decline_held_count, decline_held_exposure = self._process_decline_holds(cur_now)

        # Step G: Re-evaluate ledger stops & cancel resting if any stop is active
        stops = self.ledger.evaluate_stops(cur_now)
        if any(stops.get(k) is not None for k in (
            "integrity_halt", "envelope_halt",
            "daily_settled_stop", "daily_intraday_brake", "daily_fill_budget",
        )):
            cancelled_now += self.cancel_resting_on_stop("recovery_stop_active", now=cur_now)

        # Step H: Compute exposure status & escalations
        counts_by_state: dict[str, int] = {s: 0 for s in QUOTE_RESERVED_STATES}
        unresolved_exposure = 0.0
        escalated: list[str] = []
        for q in self.journal.quotes_in(QUOTE_RESERVED_STATES):
            st = str(q["state"])
            qid = str(q["quote_id"])
            counts_by_state[st] = counts_by_state.get(st, 0) + 1
            unresolved_exposure += float(q["reserved_exposure"])
            retries = self._cancel_retry_counts.get(qid, 0)
            age_s = cur_now - self._unresolved_first_seen.get(qid, cur_now)
            if retries >= self._escalation_max_retries or age_s >= self._escalation_age_s:
                escalated.append(qid)

        unresolved_count = sum(counts_by_state.values())
        return {
            "ts": round(cur_now, 4),
            "killed": self.journal.killed,
            "reason": reason,
            "cancelled_this_sweep": cancelled_now,
            "orphan_reservations_released": orphan_released,
            "orphan_reservations_flagged": orphan_flagged,
            "executions_booked": execs_booked,
            "settlements_synced": settlements_synced,
            "counts_by_state": counts_by_state,
            "unresolved_count": unresolved_count,
            "unresolved_exposure": round(unresolved_exposure, 4),
            "decline_held_count": decline_held_count,
            "decline_held_exposure": round(decline_held_exposure, 4),
            "escalated": escalated,
            "all_terminal": (
                unresolved_count == 0 and orphan_flagged == 0 and decline_held_count == 0
            ),
        }

    def recovery_protocol(self, now: float | None = None) -> dict:
        """Startup and periodic cross-store recovery protocol (no-op when clean)."""
        cur_now = float(self._clock()) if now is None else float(now)
        if self._in_recovery:
            return {"ts": round(cur_now, 4), "in_progress": True}
        self._in_recovery = True
        try:
            if getattr(self.journal, "async_events", False):
                self.journal.flush_events()
            cancel_resting = bool(self.journal.killed or self.integrity_halted or self.ledger.envelope_halted)
            reason = self.journal.kill_reason or "startup_recovery"
            status_payload = self._reconcile_cross_stores_and_venue(
                cur_now, cancel_resting=cancel_resting, reason=reason
            )
            self.journal.event("s2_recovery_protocol", None, status_payload, cur_now)
            return status_payload
        finally:
            self._in_recovery = False

    def recovery_sweep(self, now: float | None = None) -> dict:
        """Kill-recovery coordinator: reconciles cross-stores + venue and persists recovery status."""
        cur_now = float(self._clock()) if now is None else float(now)
        if self._in_recovery:
            return {"ts": round(cur_now, 4), "in_progress": True}
        self._in_recovery = True
        try:
            if getattr(self.journal, "async_events", False):
                self.journal.flush_events()
            reason = self.journal.kill_reason or "kill_recovery"
            status_payload = self._reconcile_cross_stores_and_venue(
                cur_now, cancel_resting=True, reason=reason
            )
            _write_alert_file(self._state_dir, "kill_recovery_status.json", status_payload)
            _write_alert_file(self._state_dir, "kill_recovery.json", status_payload)
            if status_payload["escalated"]:
                self.journal.event(
                    "s2_kill_escalation",
                    None,
                    {
                        "escalated": status_payload["escalated"],
                        "unresolved_exposure": status_payload["unresolved_exposure"],
                    },
                    cur_now,
                )
                _write_alert_file(self._state_dir, "s2_kill_escalation_alert.json", status_payload)

            self.journal.event("s2_kill_recovery_sweep", None, status_payload, cur_now)
            return status_payload
        finally:
            self._in_recovery = False

    def kill(self, reason: str, now: float | None = None) -> int:
        """Trip kill switch, cancel resting quotes, and run recovery sweep immediately."""
        cur_now = float(self._clock()) if now is None else float(now)
        self.journal.trip_kill(reason, cur_now)
        res = self.recovery_sweep(now=cur_now)
        self._emit_halt_alert("kill_halt", reason, cur_now, {"recovery": res})
        return int(res.get("cancelled_this_sweep", 0))
