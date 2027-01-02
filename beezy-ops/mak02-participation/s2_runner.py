"""
OPS-226 S2 live/test runner (`s2_runner.py`).

Own state dir (`~/workspace/beezy/mak02-participation-s2`), own journal, own
`S2RiskLedger`, own funnel partition, own CLV store, own status/alert/log files.
Shares the frozen admission/scheduling/funnel layer (`admission.py`, `funnel.py`,
`consensus_tape.py`, `runner.py` helpers) by import. Never touches control or S1
state directories, and installs/starts NO systemd unit.

Kalshi demo probe (2026-12-26) resolved the blocking PROBE_PENDING gates;
`maker_fee_schedule` remains a non-gating known-unknown reported in status
(arming is no longer refused on probe grounds while `PROBE_PENDING` is False).
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime
import faulthandler
import json
import math
import os
import queue
import signal
import statistics
import sys
import threading
import time
from dataclasses import asdict, dataclass, replace
from typing import Callable, Sequence

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import candidate as cand                                           # noqa: E402
import consensus_tape                                              # noqa: E402
import manifest                                                    # noqa: E402
import parlay_anchor                                               # noqa: E402
import prop_models                                                 # noqa: E402
import prop_pricing                                                # noqa: E402
import settlement                                                  # noqa: E402
from prop_pricing import model_fv_price                            # noqa: E402
from admission import DeadlineEventQueue, GameScheduleCache, parse_venue_created_ts  # noqa: E402
from consensus_tape import DEFAULT_TAPE_PATH, TapeConsensus        # noqa: E402
from engine import ENABLE_ENV_FLAG                                 # noqa: E402
from pricing_construction import construct_price, line_consensus   # noqa: E402
from fee_reconcile import FeeReconciler                            # noqa: E402
from funnel import FunnelStore, FunnelWriter                       # noqa: E402
from journal import (                                              # noqa: E402
    FUNNEL_OUTCOME_DECIDED,
    FUNNEL_OUTCOME_EVICTED_DELETED,
    FUNNEL_OUTCOME_FAST_ABSTAINED,
    FUNNEL_OUTCOME_SHED_STALE,
    Journal,
    QUOTE_RESERVED_STATES,
    Q_CANCELLED,
    Q_CANCEL_PENDING,
    Q_DECLINED,
    Q_EXECUTED,
    Q_EXPIRED,
    Q_INTENT,
    Q_SEND_UNCERTAIN,
    Q_SENT,
    Q_UNSENT,
)
from journal_async import AsyncEventJournal                        # noqa: E402
from kalshi_transport import (                                     # noqa: E402
    KalshiRFQTransport,
    measure_server_clock_offset,
)
from mlb.execution.kalshi.client import (                          # noqa: E402
    KalshiAPIError,
    PROD_QUOTES_ARM_ENV,
    load_private_key,
)
from mlb.execution.kalshi.espn_tipoff import EspnGameStatePoller    # noqa: E402
from mlb.execution.kalshi.rfq_client import KalshiRFQStream        # noqa: E402
from runner import (                                               # noqa: E402
    COUNTER_LOG_INTERVAL_S,
    DRAIN_MAX_EVENTS,
    ENGINE_TICK_INTERVAL_S,
    ESPN_POLL_INTERVAL_S,
    FAIR_SWEEP_INTERVAL_S,
    FEE_RECONCILE_INTERVAL_S,
    FUNNEL_FLUSH_INTERVAL_S,
    IntakeDrain,
    IntakeOutcomeSink,
    JsonLineLogger,
    KnownRFQSet,
    MetricsRecorder,
    ParticipationRunner,
    REST_RECONCILE_INTERVAL_S,
    RateLimitStop,
    SCHED_CACHE_REFRESH_INTERVAL_S,
    STATUS_INTERVAL_S,
    TAPE_POLL_INTERVAL_S,
    WS_EVENT_QUEUE_MAXSIZE,
    WSEventPrefilter,
    _RESTING_STATES,
    _build_client,
    bb_event_to_game_key,
    build_schedule_mapping,
    extract_execution_fields,
    fetch_espn_json,
    flush_prefilter_minutes,
    map_espn_status,
    parse_rfq_msg,
    write_status_file,
)
from s2_clv import (                                               # noqa: E402
    CLOSE_DEADLINE_S,
    CLOSE_MAX_AGE_S,
    PRINT_INTENT,
    PRINT_QUARANTINED,
    PRINT_UNRECONCILED,
    PRINT_VALID,
    S2ClvStore,
    normalize_event_id,
)
from s2_config import (                                            # noqa: E402
    S2Config,
    S2_CANDIDATE_ID,
    S2_STATE_DIR,
    default_s2_config,
    read_pause_state,
    reserve_cents,
    s2_candidate_config,
)
from s2_decide import (                                            # noqa: E402
    CONSTRUCTED_PRICE_SOURCES,
    FRESHNESS_RULE_MODEL_IMPLIED,
    FV_PRICE_SOURCES,
    S2Decision,
    S2LegInput,
    S2RFQInput,
    S2_ABSTAIN,
    S2_BOOK_COUNT,
    S2_COMPONENT_BRIDGE,
    S2_FV_MISSING,
    S2_KILLED,
    S2_LEG_BUILD_FAILED,
    S2_NOT_NBA,
    S2_NO_LIVE_TWO_SIDED,
    S2_QUOTE,
    S2_QUOTES_STOPPED,
    S2_READER_LAG_STALE,
    S2_STALE_INPUT,
    S2_TAPE_SILENT,
    S2_TIMING,
    S2_ESPN_SNAPSHOT_STALE,
    WITNESS_FUZZ,
    _parse_shape,
    decide_s2,
    leg_freshness_rule,
)
from tape_reader import TapeReaderService                          # noqa: E402
from s2_engine import (                                            # noqa: E402
    KNOWN_UNKNOWN_MARKERS,
    OPEN_MARKET_STATUSES,
    PROBE_CONFIRMED_MARKERS,
    PROBE_PENDING,
    PROBE_PENDING_MARKERS,
    S2Engine,
    S2ProbePendingError,
    _write_alert_file,
)
from s2_read_budget import (                                       # noqa: E402
    BALANCE_POLL_ACTIVE_S,
    BALANCE_POLL_IDLE_S,
    MIN_REST_SPACING_S,
    OUTAGE_PROBE_INTERVAL_S,
    QUOTES_POLL_INTERVAL_S,
    STATE_PARKED_READ_OUTAGE,
    is_hard_auth_error,
)
from secrets_loader import load_kalshi_credentials                 # noqa: E402

# ESPN team-code aliases: the BestBook tape's bb_event codes and the ESPN
# scoreboard's game keys disagree for several NBA teams (tape NOP vs ESPN
# NO, tape UTA vs ESPN UTAH, tape GSW vs ESPN GS, tape NYK vs ESPN NY,
# tape SAS vs ESPN SA; tape WAS is handled by the poller's own alias map,
# which also indexes ESPN's WSH games under WAS). A leg whose game_key
# uses the tape code found no ESPN game state at all (NO_ESPN_STATE) and
# killed every basket containing it, even pregame. Lookups against the
# ESPN snapshot therefore try the alias-substituted key as a fallback;
# the leg's own game_key (identity, per-game caps, CLV) always stays on
# the tape-canonical code. Fail-closed: if no alias variant resolves, the
# game state is genuinely unknown. The GSW/NYK/SAS entries were added by
# the Dec 26, 2026 gate-integrity audit, which compared the tape's codes
# against ESPN's actual Dec 26-27 scoreboard abbreviations and found the
# original two-entry table incomplete.
_ESPN_TEAM_ALIASES: dict[str, str] = {
    "NOP": "NO",
    "UTA": "UTAH",
    "GSW": "GS",
    "NYK": "NY",
    "SAS": "SA",
}


def _espn_game_state(snap, game_key: str):
    """Return the ESPN GameState for `game_key`, trying team-code aliases."""
    if snap is None or not game_key:
        return None
    gs = snap.games.get(game_key)
    if gs is not None:
        return gs
    parts = game_key.split(":")
    if len(parts) != 3 or "@" not in parts[2]:
        return None
    away, home = parts[2].split("@", 1)
    away_variants = [away, _ESPN_TEAM_ALIASES.get(away, away)]
    home_variants = [home, _ESPN_TEAM_ALIASES.get(home, home)]
    for a in away_variants:
        for h in home_variants:
            if a == away and h == home:
                continue
            gs = snap.games.get(f"{parts[0]}:{parts[1]}:{a}@{h}")
            if gs is not None:
                return gs
    return None


# --- ESPN snapshot-age gate (gate-map row 32; B6 gate-proofing, Dec 28, 2026) -------
# Luc authorized this fix Dec 28, 2026, 21:44 CT. Legs must be built from a
# CURRENT ESPN snapshot: the poller keeps serving its last good snapshot after
# poll failures, so without an age check a basket can be priced off hours-old
# game state. The bound mirrors TipoffGate's default max_snapshot_age_sec in
# mlb/execution/kalshi/espn_tipoff.py (180 s, fail-closed: no snapshot, or a
# fetched_at of 0.0 from a poller that has never fetched, is stale).
ESPN_SNAPSHOT_MAX_AGE_SEC = 180.0


def _espn_snapshot_age_sec(snap, now: float) -> float | None:
    """Age of an ESPN GameStateSnapshot at `now`; None when there is no snapshot."""
    if snap is None:
        return None
    return float(now) - float(snap.fetched_at)


def _espn_snapshot_stale(snap, now: float) -> bool:
    """Fail-closed TipoffGate age semantics: missing or over-age snapshot is stale."""
    age = _espn_snapshot_age_sec(snap, now)
    return age is None or age > ESPN_SNAPSHOT_MAX_AGE_SEC


def _quote_aggregates(books) -> tuple[float | None, float | None, int]:
    """(oldest_quote_ts, newest_quote_ts, n_quote_missing) over per-book
    constituent dicts carrying qts_a/qts_b, same convention as
    pricing_construction.line_consensus. Missing stamps never exclude."""
    oldest_qts: float | None = None
    newest_qts: float | None = None
    n_missing = 0
    for b in books:
        qa = b.get("qts_a")
        qb = b.get("qts_b")
        if qa is None or qb is None:
            n_missing += 1
        stamps = [float(s) for s in (qa, qb) if s is not None]
        if stamps:
            lo_b = min(stamps)
            hi_b = max(stamps)
            oldest_qts = lo_b if oldest_qts is None else min(oldest_qts, lo_b)
            newest_qts = hi_b if newest_qts is None else max(newest_qts, hi_b)
    return oldest_qts, newest_qts, n_missing


def _book_age_fields(oldest_qts, newest_qts, n_missing, now) -> dict:
    """S2LegInput kwargs for the book-age instrumentation fields."""
    return {
        "source_quote_ts": oldest_qts,
        "newest_quote_ts": newest_qts,
        "n_quote_missing": n_missing,
        "book_oldest_age_sec": (float(now) - float(oldest_qts)) if oldest_qts is not None else None,
        "book_newest_age_sec": (float(now) - float(newest_qts)) if newest_qts is not None else None,
    }


def _witness_fields(p_cons_yes: float, witness_p: float | None) -> dict:
    """S2LegInput kwargs for witness comparison against WITNESS_FUZZ."""
    if witness_p is None:
        return {
            "witness_p": None,
            "witness_divergence": None,
            "witness_within_fuzz": None,
        }
    w = float(witness_p)
    div = float(p_cons_yes) - w
    return {
        "witness_p": w,
        "witness_divergence": div,
        "witness_within_fuzz": bool(abs(div) <= WITNESS_FUZZ),
    }


_PARLAY_UNSET = object()


CLV_SWEEP_INTERVAL_S = 15.0
CLV_MISSING_PRINT_AGE_S = 120.0
SETTLEMENT_POLL_INTERVAL_S = 15.0
RECOVERY_SWEEP_INTERVAL_S = 15.0
# Stall-without-exit bound (2026-12-31): the main loop must complete an
# iteration at least this often while running, or the _LivenessWatchdog
# forces a non-zero exit so systemd restarts the runner. Healthy iterations
# complete in well under a second (status writes land every
# STATUS_INTERVAL_S = 15 s); 240 s is far above any legitimate in-loop block
# (journal commits ~150 ms, REST calls individually spaced and timed out)
# and far below the 13+ minutes the traced 2026-12-31 stall sat frozen.
S2_LIVENESS_BOUND_S = 240.0
# Cold-start fix (OPS-226, 2026-12-31): startup funnel reconciliation scans
# only back to (last completed reconciliation watermark - this overlap).
# The overlap absorbs clock skew between claim_ts writers and a process
# that died between writing claims and its own start's reconciliation.
FUNNEL_RECONCILE_OVERLAP_S = 3600.0
DEFAULT_S2_JOURNAL_PATH = os.path.expanduser(os.path.join(S2_STATE_DIR, "journal.sqlite3"))
DEFAULT_PROP_SERVING_DIR = os.path.expanduser(os.path.join(S2_STATE_DIR, "prop_serving"))

# SHARED-4: Because the venue has no quote TTL, an in-process sweep cannot enforce expiry
# if the runner process hangs or crashes. Service installation MUST register an independent
# account-aware cancellation watchdog alongside the S2 runner.
# INSTALLED 2026-12-26 (Luc's launch decision): the ttl-watchdog systemd service
# is live, supervised by watchdog_service_guard.py + the ttl-watchdog-guard cron,
# and watches this arm's journal (plus the control's and S1's) read-only.
INDEPENDENT_CANCELLATION_WATCHDOG_NOTE = (
    "INSTALLED 2026-12-26 — ttl-watchdog.service live (systemd + guard cron); "
    "deletes this arm's quotes past TTL + grace if the runner is hung or down"
)


FUNNEL_REASON_RESTART_STRANDED = "RESTART_STRANDED_CLAIM"
FUNNEL_REASON_PARKED_OUTAGE = "S2_PARKED_READ_OUTAGE"
FUNNEL_REASON_FEE_PAUSED = "S2_FEE_RECONCILIATION_PAUSED"
FUNNEL_REASON_UNPARSEABLE = "S2_UNPARSEABLE_RFQ"


class S2PrefilterWrapper:
    """Wrap `WSEventPrefilter` to stamp monotonic receipt time before enqueueing."""

    def __init__(self, inner, mono_clock: Callable[[], float] = time.monotonic):
        self._inner = inner
        self._mono_clock = mono_clock

    def __call__(self, typ: str, msg: dict, ts: float | None = None) -> bool:
        receipt_mono = float(self._mono_clock())
        if isinstance(msg, dict):
            msg = dict(msg)
            msg["_s2_receipt_mono"] = receipt_mono
            msg["_s2_ws_recv_ts"] = time.time()
        return self._inner(typ, msg, ts)

    def __getattr__(self, name: str):
        return getattr(self._inner, name)

_CLV_RECONCILE_STATES = (
    Q_SENT,
    Q_CANCEL_PENDING,
    Q_CANCELLED,
    Q_EXPIRED,
    Q_DECLINED,
    Q_EXECUTED,
    Q_SEND_UNCERTAIN,
    "acked",
    "accepted",
    "confirmed",
)


@dataclass
class _ScreenOutcome:
    decision: S2Decision
    leg_inputs: list[S2LegInput]
    book_counts: dict[str, int]
    snap: object
    eval_start_ts: float
    parsed: dict
    raw_legs: list[dict]
    created_ts: float | None
    ws_recv_ts: float | None
    via_decide_s2: bool = False
    leg_failure_detail: dict | None = None


class S2Runner(ParticipationRunner):
    """ParticipationRunner subclass for OPS-226 S2."""

    def __init__(
        self,
        *args,
        s2_cfg: S2Config | None = None,
        clv_store: S2ClvStore | None = None,
        mono_clock=time.monotonic,
        prop_serving_dir: str | None = None,
        parlay_client: object = _PARLAY_UNSET,
        **kwargs,
    ):
        self.s2_cfg = default_s2_config() if s2_cfg is None else s2_cfg
        if "cfg" not in kwargs or kwargs["cfg"] is None:
            kwargs["cfg"] = s2_candidate_config(self.s2_cfg)
        super().__init__(*args, **kwargs)
        self.counters.setdefault("skipped_already_decided", 0)
        self.counters.setdefault("stale_at_intake", 0)
        self.counters.setdefault("rfq_deleted_evicted", 0)
        self.clv_store = clv_store
        self._mono_clock = mono_clock
        self._clv_halt_tripped = False
        self._clv_halt_reason: str | None = None
        self._clv_advisory_tripped = False
        self._clv_close_incomplete = False
        self._accept_mono: dict[str, float] = {}
        self._pinned_constituents: dict[str, dict] = {}
        self._recorded_operating_days: set[str] = set()
        self.outage_tracker = self.engine.outage_tracker
        self._reconcile_pending: bool = False
        self._last_rest_call_ts: float | None = None
        self._status_path: str | None = None
        self._screen_ctx = threading.local()
        self._next_conservation_ts: float | None = None
        serving_dir = DEFAULT_PROP_SERVING_DIR if prop_serving_dir is None else prop_serving_dir
        try:
            self.prop_store: prop_pricing.PropServingStore | None = prop_pricing.PropServingStore(serving_dir)
            self.prop_params: dict | None = prop_models.load_params()
        except Exception as exc:  # noqa: BLE001 -- fail-closed: disable prop path
            self.prop_store = None
            self.prop_params = None
            self._log("error", "prop_serving_init_failed", error=repr(exc))
        if parlay_client is _PARLAY_UNSET:
            self.parlay = parlay_anchor.load_default_client()
        else:
            self.parlay = parlay_client  # type: ignore[assignment]
        self._log("info", "parlayapi_fallback", enabled=bool(self.parlay is not None))

    def _clock_offset_s(self) -> float | None:
        fn = getattr(self.transport, "clock_offset_s", None)
        if not callable(fn):
            return None
        try:
            return fn()
        except Exception:  # noqa: BLE001
            return None

    def _emit_funnel_outcome(
        self,
        rfq_id: str,
        outcome: str,
        *,
        reason: str | None = None,
        action: str | None = None,
        created_ts: float | None = None,
        ws_recv_ts: float | None = None,
        eval_start_ts: float | None = None,
        decided_ts: float | None = None,
        consensus_coverage: int | None = None,
        quote_price: float | None = None,
        fair_no: float | None = None,
        claim_ts: float | None = None,
    ) -> None:
        try:
            self.journal.record_funnel_claim(
                rfq_id,
                float(claim_ts if claim_ts is not None else (decided_ts or eval_start_ts or self._clock())),
                created_ts=created_ts,
                ws_recv_ts=ws_recv_ts,
                clock_offset_s=self._clock_offset_s(),
            )
            self.journal.record_funnel_outcome(
                rfq_id,
                outcome,
                reason=reason,
                action=action,
                created_ts=created_ts,
                ws_recv_ts=ws_recv_ts,
                eval_start_ts=eval_start_ts,
                decided_ts=decided_ts,
                clock_offset_s=self._clock_offset_s(),
                consensus_coverage=consensus_coverage,
                quote_price=quote_price,
                fair_no=fair_no,
                recorded_ts=float(self._clock()),
            )
        except Exception as exc:  # noqa: BLE001
            self._log("error", "s2_funnel_outcome_failed", rfq_id=rfq_id, error=repr(exc))

    def _leg_fail_reason(
        self,
        leg_failures: dict[str, str],
        book_counts: dict[str, int],
        built_legs: list[S2LegInput],
    ) -> str:
        if any(v == "no_live_two_sided" for v in leg_failures.values()):
            return S2_NO_LIVE_TWO_SIDED
        if any(v == "fv_missing" for v in leg_failures.values()):
            return S2_FV_MISSING
        constructed = {
            l.ticker for l in built_legs
            if l.price_source in CONSTRUCTED_PRICE_SOURCES
            or l.price_source in FV_PRICE_SOURCES
        }
        if (
            any(
                bc < self.s2_cfg.min_books_per_leg
                for t, bc in book_counts.items() if t not in constructed
            )
            or any(v == "book_count" for v in leg_failures.values())
        ):
            return S2_BOOK_COUNT
        return S2_LEG_BUILD_FAILED

    def _screen_parlay_blocked(self) -> bool:
        if getattr(self._screen_ctx, "active", False):
            self._screen_ctx.parlay_consults = (
                getattr(self._screen_ctx, "parlay_consults", 0) + 1
            )
            return True
        return False

    def _check_429(self) -> None:
        """R1: Read-path 429s must NEVER kill or raise RateLimitStop on S2."""
        if self.transport is None:
            return
        exc = getattr(self.transport, "last_429", None)
        if exc is not None:
            self._log(
                "warning",
                "s2_read_429_observed",
                error_type=type(exc).__name__,
                detail=str(exc)[:200],
            )
            if hasattr(self.engine.transport, "clear_last_429"):
                self.engine.transport.clear_last_429()
            elif hasattr(self.transport, "last_429"):
                try:
                    self.transport.last_429 = None
                except Exception:  # noqa: BLE001
                    pass

    def _rest_spacing_ok(self, now: float) -> bool:
        """R5: Hard minimum 2.0 s spacing between runner-initiated REST calls."""
        if self._last_rest_call_ts is None:
            return True
        return (now - self._last_rest_call_ts) >= MIN_REST_SPACING_S - 1e-9

    def _mark_rest_call(self, now: float) -> None:
        self._last_rest_call_ts = float(now)

    def _venue_reader(self):
        return getattr(self.engine, "_venue_reader", None) or getattr(self.engine, "transport", None)

    def query_account_limits_at_boot(self, now: float | None = None) -> dict:
        """R5: Query GET /account/limits once at boot (read-only)."""
        cur_now = float(self._clock()) if now is None else float(now)
        reader = self._venue_reader()
        if reader is not None and callable(getattr(reader, "has_balance_surface", None)) and reader.has_balance_surface():
            self._mark_rest_call(cur_now)
        return self.engine.query_account_limits(cur_now)

    def check_read_outage(self, now: float | None = None) -> dict[str, bool]:
        """R4: Evaluate PARKED_READ_OUTAGE entry (5 min) and alert (15 min)."""
        cur_now = float(self._clock()) if now is None else float(now)
        transitions = self.outage_tracker.check_transitions(cur_now)
        if transitions["entered_park"]:
            self.journal.event(
                "s2_parked_read_outage",
                None,
                {
                    "state": STATE_PARKED_READ_OUTAGE,
                    "first_failure_ts": self.outage_tracker.first_failure_ts,
                    "parked_since_ts": self.outage_tracker.parked_since_ts,
                    "sends_paused": self.journal.meta_get("sends_paused"),
                },
                cur_now,
            )
            self._log(
                "warning",
                "s2_parked_read_outage",
                state=STATE_PARKED_READ_OUTAGE,
                first_failure_ts=self.outage_tracker.first_failure_ts,
            )
            self.engine.cancel_resting_with_backoff("parked_read_outage", now=cur_now)
        if transitions["emit_alert"]:
            alert_payload = {
                "ts": round(cur_now, 4),
                "arm": "ops226_s2",
                "severity": "high",
                "state": STATE_PARKED_READ_OUTAGE,
                "parked_since_ts": self.outage_tracker.parked_since_ts,
                "read_outage_alert": True,
            }
            self.journal.event("s2_read_outage_alert", None, alert_payload, cur_now)
            self._log("error", "s2_read_outage_alert", **alert_payload)
            _write_alert_file(self.engine._state_dir, "s2_read_outage_alert.json", alert_payload)
        return transitions

    def run_outage_probe(self, now: float | None = None) -> dict:
        """R4: Recovery probe = balance AND scoped quotes list both 200.

        Self-clears ONLY after 2 consecutive clean rounds >= 5 s apart.
        Never touches a latched SEND_UNCERTAIN.
        """
        cur_now = float(self._clock()) if now is None else float(now)
        self._mark_rest_call(cur_now)
        reader = self._venue_reader()
        balance_ok = False
        quotes_ok = False
        if reader is not None:
            try:
                bal = reader.get_portfolio_balance()
                balance_ok = isinstance(bal, dict)
            except Exception as exc:  # noqa: BLE001
                if is_hard_auth_error(exc):
                    self.engine.kill(f"terminal_auth_{exc.status}", now=cur_now)
                balance_ok = False
            try:
                rows = reader.get_quotes(status="open")
                quotes_ok = isinstance(rows, list)
            except Exception as exc:  # noqa: BLE001
                if is_hard_auth_error(exc):
                    self.engine.kill(f"terminal_auth_{exc.status}", now=cur_now)
                quotes_ok = False

        cleared = self.outage_tracker.record_probe_round(
            cur_now, balance_ok=balance_ok, quotes_ok=quotes_ok
        )
        snap = self.outage_tracker.snapshot()
        self.journal.event(
            "s2_read_outage_probe",
            None,
            {
                "balance_ok": balance_ok,
                "quotes_ok": quotes_ok,
                "clean_probe_rounds": snap["clean_probe_rounds"],
                "parked": snap["parked"],
                "cleared": cleared,
            },
            cur_now,
        )
        if cleared:
            self.journal.event(
                "s2_read_outage_cleared",
                None,
                {"state": "RUNNING", "sends_paused": self.journal.meta_get("sends_paused")},
                cur_now,
            )
            self._log("info", "s2_read_outage_cleared", state="RUNNING")
        return {
            "balance_ok": balance_ok,
            "quotes_ok": quotes_ok,
            "cleared": cleared,
            "parked": snap["parked"],
            "clean_probe_rounds": snap["clean_probe_rounds"],
        }

    def handle_event(
        self,
        typ: str,
        msg: dict,
        received_ts: float | None = None,
        admission: dict | None = None,
        receipt_mono: float | None = None,
    ):
        """Extract monotonic receipt anchor from admission or message; never manufacture one."""
        if typ == "rfq_created" and self.outage_tracker.parked:
            rfq_id = (
                str(msg.get("id") or msg.get("rfq_id") or "")
                if isinstance(msg, dict)
                else ""
            )
            self._resolve_claimed_drop(
                rfq_id,
                FUNNEL_OUTCOME_FAST_ABSTAINED,
                reason=FUNNEL_REASON_PARKED_OUTAGE,
            )
            self._log("debug", "s2_rfq_skipped_parked_read_outage", state=STATE_PARKED_READ_OUTAGE)
            return None
        if typ == "rfq_created":
            rfq_id = (
                str(msg.get("id") or msg.get("rfq_id") or "")
                if isinstance(msg, dict)
                else ""
            )
            if rfq_id and getattr(self, "journal", None) is not None:
                existing = None
                try:
                    existing = self.journal.decision_for_rfq(rfq_id)
                except Exception:  # noqa: BLE001 -- fail-open: pre-check must never break intake
                    existing = None
                if existing is not None:
                    self._resolve_claimed_drop(
                        rfq_id,
                        FUNNEL_OUTCOME_DECIDED,
                        reason=existing["reason"],
                        action=existing["action"],
                    )
                    self.counters["skipped_already_decided"] += 1
                    return cand.Decision(existing["action"], existing["reason"], rfq_id)
        if receipt_mono is None and isinstance(admission, dict):
            rm = admission.get("receipt_mono")
            if rm is not None:
                receipt_mono = float(rm)
        if receipt_mono is None and isinstance(msg, dict):
            rm = msg.get("_s2_receipt_mono")
            if rm is not None:
                receipt_mono = float(rm)

        if typ == "quote_accepted":
            if self.fee_reconciler is not None and self.fee_reconciler.paused:
                self._log(
                    "info", "quote_accepted_paused",
                    quote_id=str(msg.get("quote_id") or msg.get("id") or ""),
                )
                return "PAUSED"
            return self.on_quote_accepted(
                msg,
                received_ts=received_ts,
                receipt_mono=receipt_mono,
            )
        return super().handle_event(typ, msg, received_ts=received_ts, admission=admission)

    def _qualify_constituents(
        self,
        ticker: str,
        now: float,
        *,
        max_age: float | None = None,
        min_books: int | None = None,
    ) -> dict | None:
        cons = self.tape.leg_constituents(ticker)
        if cons is None:
            return None
        bound = self.s2_cfg.max_leg_staleness_s if max_age is None else float(max_age)
        req_books = self.s2_cfg.min_books_per_leg if min_books is None else int(min_books)
        qualifying: list[dict] = []
        for b in cons["books"]:
            age_a = now - float(b["ts_a"])
            age_b = now - float(b["ts_b"])
            if 0.0 <= age_a <= bound + 1e-9 and 0.0 <= age_b <= bound + 1e-9:
                qualifying.append(b)
        if len(qualifying) < req_books:
            return None
        p_cons_yes = float(statistics.median(float(b["fair"]) for b in qualifying))
        conservative_ts = float(
            min(min(float(b["ts_a"]), float(b["ts_b"])) for b in qualifying)
        )
        newest_ts = float(
            max(max(float(b["ts_a"]), float(b["ts_b"])) for b in qualifying)
        )
        oldest_qts, newest_qts, n_quote_missing = _quote_aggregates(qualifying)
        return {
            "p_cons_yes": p_cons_yes,
            "conservative_ts": conservative_ts,
            "newest_ts": newest_ts,
            "oldest_quote_ts": oldest_qts,
            "newest_quote_ts": newest_qts,
            "n_quote_missing": n_quote_missing,
            "bb_event": str(cons["bb_event"]),
            "n_books": len(qualifying),
        }

    def _game_tape_witness(self, ticker: str, key: tuple | None, now: float) -> float | None:
        """Return current (<=max_leg_staleness_s) tape consensus at a demanded game leg, or None."""
        books = None
        if key is not None:
            books = self.tape.raw_books_for_key(key)
        if books is None:
            books = self.tape.raw_books_for_ticker(ticker)
        if books is None:
            return None
        c = line_consensus(
            books,
            now=now,
            max_age_s=self.s2_cfg.max_leg_staleness_s,
            pair_sum_cap=consensus_tape.MAX_PAIR_SUM,
        )
        return float(c["p"]) if c is not None else None

    def _try_prop_pricing(
        self,
        ticker: str,
        raw_leg: dict,
        snap,
        now: float,
    ) -> tuple[S2LegInput | None, str | None]:
        """Attempt anchored/FV player-prop pricing (and Q5 PROT adjustment when applicable).

        Anchor order: strict tape anchor -> ParlayAPI anchor -> unanchored model FV; a
        last-known tape anchor is computed and shadow-journaled (s2_prop_anchor_shadow)
        but never prices a prop leg live (Luc split fuzzy policy, Dec 29, 2026).
        Returns ``(S2LegInput, None)`` on success, ``(None, refusal)`` for a
        post-serving-hit refusal, or ``(None, None)`` for routine misses.
        """
        if self.prop_store is None or self.prop_params is None:
            return None, None
        ident = self.tape.prop_identity(ticker)
        if ident is None or len(ident["candidates"]) != 1:
            return None, None
        key = ident["candidates"][0]
        bb_event, market, period, subject, demanded_line = key
        family = prop_pricing.FAMILY_BY_MARKET.get(market)
        if family is None:
            return None, None
        names = self.tape.player_names_for_key(key)
        if len(names) == 1:
            player_full: str | None = next(iter(names))
            surname = prop_pricing.surname_of(player_full)
            serving = self.prop_store.row_for(bb_event, surname, family)
        else:
            # Tape player names unavailable or ambiguous: resolve from serving artifact
            # via the ticker's parsed surname part (exact unique match required).
            surname_part = "".join(ch for ch in subject[1:] if ch.isalpha()).lower()
            if not surname_part:
                return None, None
            event_rows = self.prop_store.rows_for_event(bb_event)
            matches = [
                r for r in event_rows
                if r.get(family) is not None
                and "".join(
                    ch for ch in prop_pricing.surname_of(r.get("surname")) if ch.isalpha()
                ).lower() == surname_part
            ]
            if len(matches) != 1:
                return None, None
            row = matches[0]
            player_full = None
            surname = prop_pricing.surname_of(row.get("surname"))
            serving = {
                "model_row": row.get(family),
                "starter": row.get("starter"),
                "exp_minutes": row.get("exp_minutes"),
                "minutes_class": row.get("minutes_class"),
                "injury_tags": row.get("injury_tags"),
                "injuries_status": row.get("injuries_status"),
                "states_asof": row.get("states_asof"),
            }
        if serving is None or serving.get("model_row") is None:
            return None, None

        dem_c = line_consensus(
            self.tape.raw_books_for_key(key),
            now=now,
            max_age_s=self.s2_cfg.max_leg_staleness_s,
            pair_sum_cap=consensus_tape.MAX_PAIR_SUM,
        )
        witness_p_strict = float(dem_c["p"]) if (dem_c is not None and dem_c["n_books"] == 1) else None
        witness_p_journal = float(dem_c["p"]) if (dem_c is not None and dem_c["n_books"] >= 1) else None
        direct_fair = float(dem_c["p"]) if (dem_c is not None and dem_c["n_books"] >= 3) else None

        anchor_candidates: list[tuple[float, dict]] = []
        for line in self.tape.lines_for(bb_event, market, period, subject):
            c = line_consensus(
                self.tape.raw_books_for_key((bb_event, market, period, subject, line)),
                now=now,
                max_age_s=self.s2_cfg.max_leg_staleness_s,
                pair_sum_cap=consensus_tape.MAX_PAIR_SUM,
            )
            if c is not None and c["n_books"] >= 2:
                anchor_candidates.append((float(line), c))

        chosen: dict | None = None
        anchor_source: str | None = None
        approx_kind: str | None = None
        anchor_ts_val: float | None = None
        anchor_age_sec: float | None = None
        src_ts: float | None = None
        provider_fetch_ts: float | None = None
        leg_freshness_rule_val: str | None = None
        anchor_books: int = 0
        main_c: dict | None = None
        is_model_fv = False
        artifact_states_asof: str | None = None
        lk_shadow: dict | None = None

        def _emit_lk_shadow(live_basis: str, live_anchor_source: str | None) -> None:
            nonlocal lk_shadow
            if lk_shadow is None:
                return
            payload = lk_shadow
            lk_shadow = None
            payload["live_basis"] = live_basis
            payload["live_anchor_source"] = live_anchor_source
            try:
                self.journal.event("s2_prop_anchor_shadow", ticker, payload, now)
            except Exception as exc:  # noqa: BLE001 -- shadow audit must never break pricing
                self._log(
                    "error",
                    "s2_prop_anchor_shadow_failed",
                    ticker=ticker,
                    error=repr(exc),
                )

        if anchor_candidates:
            main_line, main_c = max(
                anchor_candidates,
                key=lambda item: (item[1]["n_books"], -abs(item[0] - float(demanded_line))),
            )
            p_mkt = float(main_c["p"])
            anchor_ts_val = float(main_c["conservative_ts"])
            anchor_age_sec = float(now) - anchor_ts_val
            src_ts = anchor_ts_val
            anchor_books = int(main_c["n_books"])
            anchored, anchor_refusal = prop_pricing.anchored_price(
                family,
                serving["model_row"],
                self.prop_params,
                p_mkt,
                main_line,
                demanded_line,
                witness_p_strict,
            )
            if anchored is None:
                return None, anchor_refusal
            chosen = anchored
            anchor_source = "tape"
            approx_kind = None
        else:
            orig_refusal = "anchor_books"
            # (i) Last-known tape anchor (shadow-only per split fuzzy policy, Dec 29, 2026)
            lk_candidates: list[tuple[float, dict]] = []
            for line in self.tape.lines_for(bb_event, market, period, subject):
                c = line_consensus(
                    self.tape.raw_books_for_key((bb_event, market, period, subject, line)),
                    now=now,
                    max_age_s=self.s2_cfg.approx_anchor_max_age_s,
                    pair_sum_cap=consensus_tape.MAX_PAIR_SUM,
                )
                if c is not None and c["n_books"] >= 2:
                    lk_candidates.append((float(line), c))
            if lk_candidates:
                lk_line, lk_c = max(
                    lk_candidates,
                    key=lambda item: (item[1]["conservative_ts"], item[1]["n_books"]),
                )
                anchored_lk, _lk_ref = prop_pricing.anchored_price(
                    family,
                    serving["model_row"],
                    self.prop_params,
                    float(lk_c["p"]),
                    lk_line,
                    demanded_line,
                    witness_p_strict,
                )
                if anchored_lk is not None:
                    lk_anchor_ts = float(lk_c["conservative_ts"])
                    shadow_p_prot: float | None = None
                    if ident["is_prot"]:
                        lk_prot_adj = prop_pricing.prot_adjust(
                            float(anchored_lk["p_cons_yes"]), serving
                        )
                        if lk_prot_adj[0] is not None:
                            shadow_p_prot = float(lk_prot_adj[0])
                    lk_shadow = {
                        "ticker": ticker,
                        "bb_event": bb_event,
                        "market": market,
                        "period": period,
                        "subject": subject,
                        "demanded_line": float(demanded_line),
                        "shadow_kind": "last_known_anchor",
                        "shadow_price_source": (
                            "prot_adjusted" if ident["is_prot"] else "anchored_dist_prop"
                        ),
                        "shadow_p_cons_yes": float(anchored_lk["p_cons_yes"]),
                        "shadow_anchor_line": float(lk_line),
                        "shadow_anchor_p_mkt": float(lk_c["p"]),
                        "shadow_anchor_ts": lk_anchor_ts,
                        "shadow_anchor_age_sec": float(now) - lk_anchor_ts,
                        "shadow_n_books": int(lk_c["n_books"]),
                        "shadow_p_prot": shadow_p_prot,
                    }

            # (ii) ParlayAPI anchor
            if chosen is None and self.parlay is not None and not self._screen_parlay_blocked():
                pa = self.parlay.prop_anchor(bb_event, market, surname, player_full)
                if pa is not None:
                    anchored_pa, _pa_ref = prop_pricing.anchored_price(
                        family,
                        serving["model_row"],
                        self.prop_params,
                        float(pa["p"]),
                        float(pa["line"]),
                        demanded_line,
                        witness_p_strict,
                    )
                    if anchored_pa is not None:
                        chosen = anchored_pa
                        main_c = None
                        anchor_source = "parlayapi"
                        approx_kind = None
                        pa_ts = (
                            float(pa["books_last_update_max"])
                            if pa.get("books_last_update_max") is not None
                            else None
                        )
                        anchor_ts_val = pa_ts
                        anchor_age_sec = (
                            float(now) - pa_ts if pa_ts is not None else None
                        )
                        src_ts = pa_ts
                        provider_fetch_ts = float(pa["fetch_ts"])
                        anchor_books = int(pa["n_books"])

            # (iii) Unanchored model FV
            if chosen is None:
                mf, _mf_ref = model_fv_price(
                    family,
                    serving["model_row"],
                    self.prop_params,
                    demanded_line,
                )
                if mf is not None:
                    chosen = mf
                    main_c = None
                    anchor_source = "model"
                    approx_kind = "model_implied_anchor"
                    anchor_ts_val = None
                    anchor_age_sec = None
                    src_ts = None
                    leg_freshness_rule_val = FRESHNESS_RULE_MODEL_IMPLIED
                    anchor_books = 0
                    is_model_fv = True
                    artifact_states_asof = serving.get("states_asof")

            if chosen is None:
                _emit_lk_shadow("unpriced", None)
                return None, orig_refusal

        game_key = bb_event_to_game_key(bb_event)
        if not game_key:
            _emit_lk_shadow("unpriced", None)
            return None, None
        gs = _espn_game_state(snap, game_key)
        if gs is None or not gs.start_ts:
            _emit_lk_shadow("unpriced", None)
            return None, None
        start_ts = float(gs.start_ts)
        status = map_espn_status(gs.state)
        side = str(raw_leg["side"]).lower()
        event_ticker = raw_leg.get("event_ticker") or None
        leg_player_norm = player_full if player_full is not None else surname

        if ident["is_prot"]:
            if direct_fair is not None and dem_c is not None:
                base = direct_fair
                prot_base_source = "direct"
                prot_price_source = "prot_adjusted"
                prot_src_ts: float | None = float(dem_c["conservative_ts"])
                nb = int(dem_c["n_books"])
                base_c = dem_c
                leg_anchor_source = "tape"
                leg_approx_kind = None
                leg_anchor_ts = None
                leg_anchor_age = None
                leg_asof = None
                leg_provider_fetch_ts = None
                leg_freshness_rule_out = None
            elif is_model_fv:
                base = float(chosen["p_cons_yes"])
                prot_base_source = "model_fv_prop"
                prot_price_source = "prot_model_fv"
                prot_src_ts = src_ts
                nb = anchor_books
                base_c = None
                leg_anchor_source = anchor_source
                leg_approx_kind = approx_kind
                leg_anchor_ts = anchor_ts_val
                leg_anchor_age = anchor_age_sec
                leg_asof = artifact_states_asof
                leg_provider_fetch_ts = None
                leg_freshness_rule_out = leg_freshness_rule_val
            else:
                base = float(chosen["p_cons_yes"])
                prot_base_source = "anchored_dist_prop"
                prot_price_source = "prot_adjusted"
                prot_src_ts = src_ts
                nb = anchor_books
                base_c = main_c
                leg_anchor_source = anchor_source
                leg_approx_kind = approx_kind
                leg_anchor_ts = anchor_ts_val
                leg_anchor_age = anchor_age_sec
                leg_asof = serving.get("states_asof") if anchor_source == "parlayapi" else None
                leg_provider_fetch_ts = provider_fetch_ts
                leg_freshness_rule_out = leg_freshness_rule_val
            adj = prop_pricing.prot_adjust(base, serving)
            if adj[0] is None:
                _emit_lk_shadow("unpriced", None)
                return None, adj[1]
            p_prot, p_c, prot_class = adj
            use_anchor = prot_base_source == "anchored_dist_prop"
            base_q_fields = (
                _book_age_fields(
                    base_c["oldest_quote_ts"],
                    base_c["newest_quote_ts"],
                    base_c["n_quote_missing"],
                    now,
                )
                if base_c is not None
                else _book_age_fields(None, None, None, now)
            )
            w_fields = _witness_fields(float(p_prot), witness_p_journal) if (use_anchor or is_model_fv) else _witness_fields(float(p_prot), None)
            _emit_lk_shadow(prot_price_source, leg_anchor_source)
            return S2LegInput(
                ticker=ticker,
                side=side,
                sport="nba",
                game_key=game_key,
                p_cons_yes=float(p_prot),
                source_ts=prot_src_ts,
                game_start_ts=start_ts,
                game_status=status,
                player_norm=leg_player_norm,
                event_ticker=event_ticker,
                n_books=nb,
                price_source=prot_price_source,
                prot_p_c=float(p_c),
                anchor_line=float(chosen["anchor_line"]) if (use_anchor and chosen["anchor_line"] is not None) else None,
                anchor_p_mkt=float(chosen["anchor_p_mkt"]) if (use_anchor and chosen["anchor_p_mkt"] is not None) else None,
                anchor_p_model=float(chosen["anchor_p_model"]) if (use_anchor and chosen["anchor_p_model"] is not None) else None,
                anchor_scale=float(chosen["scale"]) if use_anchor else None,
                anchor_divergence=bool(chosen["anchor_divergence"]) if use_anchor else False,
                prot_class=prot_class,
                prot_minutes_class=serving.get("minutes_class"),
                prot_injury_tags=tuple(serving["injury_tags"]),
                prot_base_source=prot_base_source,
                anchor_source=leg_anchor_source,
                approx_kind=leg_approx_kind,
                anchor_age_sec=leg_anchor_age,
                anchor_ts=leg_anchor_ts,
                artifact_states_asof=leg_asof,
                assembled_ts=float(now),
                provider_fetch_ts=leg_provider_fetch_ts,
                freshness_rule=leg_freshness_rule_out,
                **w_fields,
                **base_q_fields,
            ), None

        anchor_q_fields = (
            _book_age_fields(
                main_c["oldest_quote_ts"],
                main_c["newest_quote_ts"],
                main_c["n_quote_missing"],
                now,
            )
            if main_c is not None
            else _book_age_fields(None, None, None, now)
        )
        p_out = float(chosen["p_cons_yes"])
        w_fields = _witness_fields(p_out, witness_p_journal)
        live_price_source = "model_fv_prop" if is_model_fv else "anchored_dist_prop"
        _emit_lk_shadow(live_price_source, anchor_source)
        return S2LegInput(
            ticker=ticker,
            side=side,
            sport="nba",
            game_key=game_key,
            p_cons_yes=p_out,
            source_ts=src_ts,
            game_start_ts=start_ts,
            game_status=status,
            player_norm=leg_player_norm,
            event_ticker=event_ticker,
            n_books=anchor_books,
            price_source=live_price_source,
            anchor_line=float(chosen["anchor_line"]) if chosen["anchor_line"] is not None else None,
            anchor_p_mkt=float(chosen["anchor_p_mkt"]) if chosen["anchor_p_mkt"] is not None else None,
            anchor_p_model=float(chosen["anchor_p_model"]) if chosen["anchor_p_model"] is not None else None,
            anchor_scale=float(chosen["scale"]),
            anchor_divergence=bool(chosen["anchor_divergence"]),
            prot_minutes_class=serving.get("minutes_class"),
            anchor_source=anchor_source,
            approx_kind=approx_kind,
            anchor_age_sec=anchor_age_sec,
            anchor_ts=anchor_ts_val,
            artifact_states_asof=artifact_states_asof if is_model_fv else None,
            assembled_ts=float(now),
            provider_fetch_ts=provider_fetch_ts,
            freshness_rule=leg_freshness_rule_val,
            **w_fields,
            **anchor_q_fields,
        ), None

    def _build_leg_inputs_partial(
        self,
        raw_legs: list[dict],
        snap,
        *,
        now: float,
    ) -> tuple[list[S2LegInput], dict[str, int], bool, dict[str, str], dict[str, dict]]:
        """Build `S2LegInput` list preserving partial legs/timing even if some legs fail.

        Returns `(built_legs, book_counts_by_ticker, all_complete, leg_failures, leg_failure_detail)`.
        `leg_failures` maps failed tickers to one of `{"fv_missing", "book_count", "other"}`.
        `leg_failure_detail` maps `"fv_missing"` tickers to structured failure metadata.
        """
        built: list[S2LegInput] = []
        book_counts: dict[str, int] = {}
        prop_refusals: dict[str, str] = {}
        shadow_candidates: dict[str, dict] = {}
        leg_failures: dict[str, str] = {}
        leg_failure_detail: dict[str, dict] = {}
        all_complete = True
        for raw_leg in raw_legs:
            ticker = str(raw_leg["market_ticker"])
            side = str(raw_leg["side"]).lower()
            cons = self.tape.leg_constituents(ticker)
            q_detail = self._qualify_constituents(ticker, now) if cons is not None else None

            if q_detail is not None and cons is not None:
                bb_event = str(cons["bb_event"])
                game_key = bb_event_to_game_key(bb_event)
                if not game_key:
                    leg_failures[ticker] = "other"
                    all_complete = False
                    continue
                gs = _espn_game_state(snap, game_key)
                start_ts = float(gs.start_ts) if (gs is not None and gs.start_ts) else None
                status = map_espn_status(gs.state) if gs is not None else "unknown"
                player_norm = self.tape.player_for(ticker)
                if gs is None or start_ts is None:
                    leg_failures[ticker] = "other"
                    all_complete = False
                book_counts[ticker] = int(q_detail["n_books"])
                built.append(S2LegInput(
                    ticker=ticker,
                    side=side,
                    sport="nba",
                    game_key=game_key,
                    p_cons_yes=float(q_detail["p_cons_yes"]),
                    source_ts=float(q_detail["conservative_ts"]),
                    game_start_ts=start_ts,
                    game_status=status,
                    player_norm=player_norm,
                    event_ticker=raw_leg.get("event_ticker") or None,
                    n_books=int(q_detail["n_books"]),
                    price_source="direct_2book",
                    anchor_source="tape",
                    assembled_ts=float(now),
                    **_book_age_fields(
                        q_detail["oldest_quote_ts"],
                        q_detail["newest_quote_ts"],
                        q_detail["n_quote_missing"],
                        now,
                    ),
                ))
                continue

            # q_detail is None: attempt game-market midpoint construction before
            # falling through to prop / FV fallback / partial-leg behavior.
            plan = self.tape.construction_plan(ticker)
            c_result = None
            if plan is not None:
                if plan["kind"] == "tickered_total":
                    direct_books = self.tape.raw_books_for_ticker(plan["demanded_ticker"])
                    low_books = self.tape.raw_books_for_ticker(plan["low_ticker"])
                    high_books = self.tape.raw_books_for_ticker(plan["high_ticker"])
                else:
                    direct_books = self.tape.raw_books_for_key(plan["demanded_key"])
                    if direct_books is None:
                        direct_books = self.tape.raw_books_for_ticker(ticker)
                    low_books = self.tape.raw_books_for_key(plan["low_key"])
                    high_books = self.tape.raw_books_for_key(plan["high_key"])
                c_result = construct_price(
                    direct_books=direct_books,
                    low_books=low_books,
                    high_books=high_books,
                    now=now,
                    max_age_s=self.s2_cfg.max_leg_staleness_s,
                    market=plan["market"],
                )
            if c_result is not None:
                is_shadow = str(c_result["price_source"]) == "midpoint_single_book_shadow"
                c_bb_event = str(cons["bb_event"]) if cons is not None else str(c_result["bb_event"])
                c_game_key = bb_event_to_game_key(c_bb_event)
                c_gs = _espn_game_state(snap, c_game_key) if c_game_key else None
                c_start_ts = float(c_gs.start_ts) if (c_gs is not None and c_gs.start_ts) else None
                if c_game_key and c_gs is not None and c_start_ts is not None:
                    c_status = map_espn_status(c_gs.state)
                    player_norm = self.tape.player_for(ticker)
                    book_counts[ticker] = int(c_result["n_books"])
                    c_q_fields = _book_age_fields(
                        c_result["oldest_quote_ts"],
                        c_result["newest_quote_ts"],
                        c_result["n_quote_missing"],
                        now,
                    )
                    if is_shadow:
                        built.append(S2LegInput(
                            ticker=ticker,
                            side=side,
                            sport="nba",
                            game_key=c_game_key,
                            p_cons_yes=float(c_result["p_cons_yes"]),
                            source_ts=float(c_result["source_ts"]),
                            game_start_ts=c_start_ts,
                            game_status=c_status,
                            player_norm=player_norm,
                            event_ticker=raw_leg.get("event_ticker") or None,
                            n_books=int(c_result["n_books"]),
                            price_source=None,
                            shadow_price_source="midpoint_single_book_shadow",
                            shadow_p_cons_yes=float(c_result["p_cons_yes"]),
                            bracket_gap=float(c_result["bracket_gap"]),
                            max_bracket_age_sec=float(c_result["max_bracket_age_sec"]),
                            bracket_sync_delta_sec=float(c_result["bracket_sync_delta_sec"]),
                            key_number_flag=bool(c_result["key_number_flag"]),
                            bracket_low_books=tuple(c_result["bracket_low_books"]),
                            bracket_high_books=tuple(c_result["bracket_high_books"]),
                            bracket_low_p=float(c_result["bracket_low_p"]),
                            bracket_high_p=float(c_result["bracket_high_p"]),
                            devig_power_p=float(c_result["devig_power_p"]),
                            devig_abs_diff=float(c_result["devig_abs_diff"]),
                            anchor_source="tape",
                            assembled_ts=float(now),
                            **c_q_fields,
                        ))
                        leg_failures[ticker] = "book_count"
                        all_complete = False
                        continue
                    c_ps = str(c_result["price_source"])
                    c_approx = (
                        "midpoint_bracket"
                        if c_ps in {"midpoint_bracket", "direct_1book_corroborated"}
                        else None
                    )
                    built.append(S2LegInput(
                        ticker=ticker,
                        side=side,
                        sport="nba",
                        game_key=c_game_key,
                        p_cons_yes=float(c_result["p_cons_yes"]),
                        source_ts=float(c_result["source_ts"]),
                        game_start_ts=c_start_ts,
                        game_status=c_status,
                        player_norm=player_norm,
                        event_ticker=raw_leg.get("event_ticker") or None,
                        n_books=int(c_result["n_books"]),
                        price_source=c_ps,
                        bracket_gap=float(c_result["bracket_gap"]),
                        max_bracket_age_sec=float(c_result["max_bracket_age_sec"]),
                        bracket_sync_delta_sec=float(c_result["bracket_sync_delta_sec"]),
                        key_number_flag=bool(c_result["key_number_flag"]),
                        bracket_low_books=tuple(c_result["bracket_low_books"]),
                        bracket_high_books=tuple(c_result["bracket_high_books"]),
                        bracket_low_p=float(c_result["bracket_low_p"]),
                        bracket_high_p=float(c_result["bracket_high_p"]),
                        devig_power_p=float(c_result["devig_power_p"]),
                        devig_abs_diff=float(c_result["devig_abs_diff"]),
                        anchor_source="tape",
                        approx_kind=c_approx,
                        assembled_ts=float(now),
                        **c_q_fields,
                    ))
                    continue
                if is_shadow:
                    shadow_candidates[ticker] = c_result

            prop_leg, prop_refusal = self._try_prop_pricing(ticker, raw_leg, snap, now)
            if prop_leg is not None:
                book_counts[ticker] = int(prop_leg.n_books or 0)
                built.append(prop_leg)
                continue
            if prop_refusal is not None:
                prop_refusals[ticker] = prop_refusal
                p_ident = self.tape.prop_identity(ticker)
                if p_ident is not None and p_ident["is_prot"]:
                    self._log("info", "prop_pricing_refusal", ticker=ticker, reason=prop_refusal)

            # Identify whether this ticker is a player prop so game-leg FV fallbacks
            # never override prop refusals or misprice props as game legs.
            p_ident_check = self.tape.prop_identity(ticker)
            is_prop_ticker = bool(
                p_ident_check is not None
                and p_ident_check["candidates"]
                and p_ident_check["candidates"][0][1] in consensus_tape._PROP_MARKETS
            )
            single_game_key: tuple | None = None
            if not is_prop_ticker:
                try:
                    parsed_gk = consensus_tape._ticker_key_candidates(
                        ticker, self.tape._catalog_floors
                    )
                    if parsed_gk is not None:
                        gk_cands, gk_prot = parsed_gk
                        if not gk_prot and len(gk_cands) == 1:
                            single_game_key = gk_cands[0]
                except Exception:  # noqa: BLE001
                    single_game_key = None

            # G.5.a: Game-leg two-regime last-known tape rule (RUL-20261231 Q3)
            if not is_prop_ticker and cons is not None:
                q_carry = self._qualify_constituents(
                    ticker,
                    now,
                    max_age=self.s2_cfg.lastknown_carry_max_absence_s,
                    min_books=2,
                )
                if q_carry is not None:
                    q_bb_event = str(q_carry["bb_event"])
                    q_game_key = bb_event_to_game_key(q_bb_event)
                    q_gs = _espn_game_state(snap, q_game_key) if q_game_key else None
                    q_start_ts = (
                        float(q_gs.start_ts) if (q_gs is not None and q_gs.start_ts) else None
                    )
                    if q_game_key and q_gs is not None and q_start_ts is not None:
                        q_anchor_ts = float(q_carry["conservative_ts"])
                        q_p = float(q_carry["p_cons_yes"])
                        q_w = self._game_tape_witness(ticker, single_game_key, now)
                        book_counts[ticker] = int(q_carry["n_books"])
                        built.append(S2LegInput(
                            ticker=ticker,
                            side=side,
                            sport="nba",
                            game_key=q_game_key,
                            p_cons_yes=q_p,
                            source_ts=q_anchor_ts,
                            game_start_ts=q_start_ts,
                            game_status=map_espn_status(q_gs.state),
                            player_norm=self.tape.player_for(ticker),
                            event_ticker=raw_leg.get("event_ticker") or None,
                            n_books=int(q_carry["n_books"]),
                            price_source="tape_carry_90s",
                            anchor_source="last_known_tape",
                            approx_kind="last_known_anchor",
                            anchor_ts=q_anchor_ts,
                            anchor_age_sec=float(now) - q_anchor_ts,
                            assembled_ts=float(now),
                            **_witness_fields(q_p, q_w),
                            **_book_age_fields(
                                q_carry["oldest_quote_ts"],
                                q_carry["newest_quote_ts"],
                                q_carry["n_quote_missing"],
                                now,
                            ),
                        ))
                        continue
                    leg_failures[ticker] = "other"
                    all_complete = False
                    continue
                # Existence check only: the inf-bound qualify's pricing fields are never used.
                if (
                    self._qualify_constituents(
                        ticker,
                        now,
                        max_age=float("inf"),
                        min_books=2,
                    )
                    is not None
                ):
                    leg_failures[ticker] = "no_live_two_sided"
                    all_complete = False
                    continue

            # G.5.b: Game-leg ParlayAPI reference fallback (full-game lines only)
            if (
                not is_prop_ticker
                and self.parlay is not None
                and single_game_key is not None
                and not self._screen_parlay_blocked()
            ):
                sg_bb_event, sg_market, sg_period, sg_subject, sg_line = single_game_key
                if sg_period == "full" and sg_market in ("total", "spread", "winner", "moneyline", "h2h"):
                    gp = self.parlay.game_leg_price(
                        sg_bb_event, sg_market, sg_subject, float(sg_line)
                    )
                    if gp is not None:
                        gp_game_key = bb_event_to_game_key(sg_bb_event)
                        gp_gs = _espn_game_state(snap, gp_game_key) if gp_game_key else None
                        gp_start_ts = (
                            float(gp_gs.start_ts)
                            if (gp_gs is not None and gp_gs.start_ts)
                            else None
                        )
                        if gp_game_key and gp_gs is not None and gp_start_ts is not None:
                            gp_anchor_ts = (
                                float(gp["books_last_update_max"])
                                if gp.get("books_last_update_max") is not None
                                else None
                            )
                            gp_p = float(gp["p"])
                            gp_w = self._game_tape_witness(ticker, single_game_key, now)
                            book_counts[ticker] = int(gp["n_books"])
                            built.append(S2LegInput(
                                ticker=ticker,
                                side=side,
                                sport="nba",
                                game_key=gp_game_key,
                                p_cons_yes=gp_p,
                                source_ts=gp_anchor_ts,
                                game_start_ts=gp_start_ts,
                                game_status=map_espn_status(gp_gs.state),
                                player_norm=self.tape.player_for(ticker),
                                event_ticker=raw_leg.get("event_ticker") or None,
                                n_books=int(gp["n_books"]),
                                price_source="parlayapi_ref",
                                anchor_source="parlayapi",
                                anchor_ts=gp_anchor_ts,
                                anchor_age_sec=(
                                    float(now) - gp_anchor_ts if gp_anchor_ts is not None else None
                                ),
                                assembled_ts=float(now),
                                provider_fetch_ts=float(gp["fetch_ts"]),
                                **_witness_fields(gp_p, gp_w),
                                **_book_age_fields(None, None, None, now),
                            ))
                            continue
                        leg_failures[ticker] = "other"
                        all_complete = False
                        continue

            if cons is None:
                if ticker in shadow_candidates:
                    sc = shadow_candidates[ticker]
                    self._log(
                        "info",
                        "midpoint_shadow_candidate",
                        ticker=ticker,
                        shadow_p_cons_yes=float(sc["p_cons_yes"]),
                        bracket_low_books=list(sc["bracket_low_books"]),
                        bracket_high_books=list(sc["bracket_high_books"]),
                    )
                    leg_failures[ticker] = "book_count"
                elif c_result is not None and not (
                    str(c_result["price_source"]) == "midpoint_single_book_shadow"
                ):
                    leg_failures[ticker] = "other"
                else:
                    leg_failures[ticker] = "fv_missing"
                    leg_failure_detail[ticker] = {
                        "check": "lt2_constituents",
                        "is_prop": bool(is_prop_ticker),
                        "prop_refusal": prop_refusals.get(ticker),
                        "prop_unpriced": bool(is_prop_ticker and ticker not in prop_refusals),
                    }
                all_complete = False
                continue
            bb_event = str(cons["bb_event"])
            game_key = bb_event_to_game_key(bb_event)
            if not game_key:
                leg_failures[ticker] = "other"
                all_complete = False
                continue
            gs = _espn_game_state(snap, game_key)
            start_ts = float(gs.start_ts) if (gs is not None and gs.start_ts) else None
            status = map_espn_status(gs.state) if gs is not None else "unknown"
            player_norm = self.tape.player_for(ticker)

            # Preserve partial leg identity & timing if available, while flagging incomplete
            valid_books = [
                b for b in cons["books"]
                if 0.0 <= (now - float(b["ts_a"])) <= self.s2_cfg.max_leg_staleness_s + 1e-9
                and 0.0 <= (now - float(b["ts_b"])) <= self.s2_cfg.max_leg_staleness_s + 1e-9
            ]
            n_books = len(valid_books)
            if valid_books:
                p_cons = float(statistics.median(float(b["fair"]) for b in valid_books))
                src_ts = float(min(min(float(b["ts_a"]), float(b["ts_b"])) for b in valid_books))
                q_books = valid_books
            else:
                p_cons = float(statistics.median(float(b["fair"]) for b in cons["books"])) if cons["books"] else 0.5
                src_ts = float(min(min(float(b["ts_a"]), float(b["ts_b"])) for b in cons["books"])) if cons["books"] else 0.0
                q_books = cons["books"]
            p_old_qts, p_new_qts, p_n_miss = _quote_aggregates(q_books)
            shadow_kw: dict = {}
            if ticker in shadow_candidates:
                sc = shadow_candidates[ticker]
                shadow_kw = {
                    "shadow_price_source": str(sc["price_source"]),
                    "shadow_p_cons_yes": float(sc["p_cons_yes"]),
                    "bracket_gap": float(sc["bracket_gap"]),
                    "max_bracket_age_sec": float(sc["max_bracket_age_sec"]),
                    "bracket_sync_delta_sec": float(sc["bracket_sync_delta_sec"]),
                    "key_number_flag": bool(sc["key_number_flag"]),
                    "bracket_low_books": tuple(sc["bracket_low_books"]),
                    "bracket_high_books": tuple(sc["bracket_high_books"]),
                    "bracket_low_p": float(sc["bracket_low_p"]),
                    "bracket_high_p": float(sc["bracket_high_p"]),
                    "devig_power_p": float(sc["devig_power_p"]),
                    "devig_abs_diff": float(sc["devig_abs_diff"]),
                }
            book_counts[ticker] = n_books
            built.append(S2LegInput(
                ticker=ticker,
                side=side,
                sport="nba",
                game_key=game_key,
                p_cons_yes=p_cons,
                source_ts=src_ts,
                game_start_ts=start_ts,
                game_status=status,
                player_norm=player_norm,
                event_ticker=raw_leg.get("event_ticker") or None,
                n_books=n_books,
                prop_refusal=prop_refusals.get(ticker),
                assembled_ts=float(now),
                **_book_age_fields(p_old_qts, p_new_qts, p_n_miss, now),
                **shadow_kw,
            ))
            if gs is None or start_ts is None:
                leg_failures[ticker] = "other"
                all_complete = False
            elif n_books < self.s2_cfg.min_books_per_leg:
                leg_failures[ticker] = "book_count"
            else:
                leg_failures[ticker] = "other"

        if len(built) != len(raw_legs):
            all_complete = False
        return built, book_counts, all_complete, leg_failures, leg_failure_detail

    def _journal_espn_snapshot(self, rfq_id, snap, age_sec, ts, decision) -> None:
        """Audit row for the Jan 20 read: snapshot fetch time and age at decision."""
        try:
            self.journal.event(
                "espn_snapshot",
                rfq_id,
                {
                    "espn_snapshot_fetched_at": (None if snap is None else float(snap.fetched_at)),
                    "espn_snapshot_age_sec": age_sec,
                    "espn_snapshot_max_age_sec": ESPN_SNAPSHOT_MAX_AGE_SEC,
                    "action": decision.action,
                    "reason": decision.reason,
                },
                ts,
            )
        except Exception as exc:  # noqa: BLE001 -- audit write must not break the decision path
            self._log("error", "espn_snapshot_journal_failed", rfq_id=rfq_id, error=repr(exc))

    def _tape_gate_reason(self, now: float) -> str | None:
        gate = getattr(self.tape, "gate_reason", None)
        if not callable(gate):
            return None
        return gate(now)

    def _tape_clocks(self, now: float, leg_inputs: Sequence[S2LegInput]) -> dict:
        health_fn = getattr(self.tape, "health", None)
        health = health_fn(now) if callable(health_fn) else None
        freshest_fn = getattr(self.tape, "freshest_stamp", None)
        tape_head_ts = health.get("tape_head_ts") if isinstance(health, dict) else None
        tape_head_age_s = (
            float(now) - float(tape_head_ts) if tape_head_ts is not None else None
        )
        legs_info = []
        for leg in leg_inputs:
            acted_on_age_s = (
                float(now) - float(leg.source_ts) if leg.source_ts is not None else None
            )
            tape_held_age_s = None
            if callable(freshest_fn):
                stamp = freshest_fn(leg.ticker)
                if stamp is not None:
                    tape_held_age_s = float(now) - float(stamp)
            legs_info.append({
                "ticker": leg.ticker,
                "acted_on_age_s": acted_on_age_s,
                "tape_held_age_s": tape_held_age_s,
                "price_source": leg.price_source,
            })
        return {
            "reader_lag_s": health.get("reader_lag_s") if isinstance(health, dict) else None,
            "reader_lag_p95_s": health.get("reader_lag_p95_s") if isinstance(health, dict) else None,
            "tape_head_age_s": tape_head_age_s,
            "tape_silent_s": health.get("tape_silent_s") if isinstance(health, dict) else None,
            "legs": legs_info,
        }

    def _record_abstain_with_funnel(
        self,
        *,
        parsed: dict,
        raw_legs: list[dict],
        snap,
        received_ts: float | None,
        entry_ts: float,
        latency_base: float,
        admission: dict | None,
        leg_inputs: list[S2LegInput],
        decision: S2Decision,
        canonical_outcome: str = FUNNEL_OUTCOME_DECIDED,
        funnel_check: str = "s2_gate",
        created_ts: float | None = None,
        ws_recv_ts: float | None = None,
        leg_failure_detail: dict | None = None,
    ) -> S2Decision:
        rfq_id = parsed["rfq_id"]
        self.counters["rfqs_seen"] += 1
        self._cache_rfq(parsed)
        if self.known_rfqs is not None:
            self.known_rfqs.add(rfq_id)
        self._funnel_record_nba(
            parsed, raw_legs, snap, received_ts, entry_ts, latency_base, admission=admission
        )
        now = float(self._clock())
        leg_dicts = [asdict(l) for l in leg_inputs]
        if self.journal.decision_for_rfq(rfq_id) is None:
            self.journal.record_decision(decision, leg_dicts, now)
            self.journal.event(
                "s2_decision_meta",
                rfq_id,
                {
                    "shape": decision.shape,
                    "target_cost_dollars": decision.target_cost_dollars,
                    "target_cost_excludes_fees": decision.target_cost_excludes_fees,
                    "minutes_out": decision.minutes_out,
                    "timing_known": decision.timing_known,
                },
                now,
            )
            self._journal_espn_snapshot(
                rfq_id, snap, _espn_snapshot_age_sec(snap, entry_ts), now, decision)
            if decision.reason == S2_FV_MISSING and leg_failure_detail:
                try:
                    self.journal.event(
                        "s2_fv_missing_legs",
                        rfq_id,
                        {"legs": [
                            {"ticker": t, **leg_failure_detail[t]}
                            for t in sorted(leg_failure_detail)
                        ]},
                        now,
                    )
                except Exception as exc:  # noqa: BLE001 -- audit write must not break the decision path
                    self._log("error", "s2_fv_missing_legs_journal_failed", rfq_id=rfq_id, error=repr(exc))
            try:
                self.journal.event(
                    "s2_tape_clocks",
                    rfq_id,
                    self._tape_clocks(now, leg_inputs),
                    now,
                )
            except Exception as exc:  # noqa: BLE001 -- telemetry must never break a decision
                self._log("error", "s2_tape_clocks_failed", rfq_id=rfq_id, error=repr(exc))
        coverage = self._funnel_finish(
            rfq_id,
            {"check": funnel_check, "result": decision.reason},
            decision=decision,
            started=latency_base,
        )
        self._emit_funnel_outcome(
            rfq_id,
            canonical_outcome,
            reason=decision.reason,
            action=decision.action,
            created_ts=created_ts,
            ws_recv_ts=ws_recv_ts,
            eval_start_ts=entry_ts,
            decided_ts=float(self._clock()),
            consensus_coverage=coverage,
            quote_price=decision.quote_price,
            fair_no=decision.fair_no,
        )
        if self.metrics is not None:
            starts = [float(l.game_start_ts) for l in leg_inputs if l.game_start_ts]
            deadline = (
                min(starts) - self.s2_cfg.window_min_minutes * 60.0
                if starts
                else (admission or {}).get("deadline")
            )
            self.metrics.record_decision(rfq_id, now, deadline)
        return decision

    # Q1 gate-ordering fix per RUL-20261231-lakers-pilot-postmortem: sequence the
    # TIMING live-game block ahead of pricing in fast_screen so in-progress
    # baskets never burn Python evaluator cycles. Fires only when a leg's game
    # is already known non-pregame from the ESPN snapshot and every decide_s2
    # prefix gate is provably passed from raw values; any doubt returns None
    # and the normal build decides. The priced-leg records for these baskets
    # are intentionally not built (the decision record is unchanged).
    def _timing_block_prepass(self, parsed: dict, snap, now: float) -> S2Decision | None:
        raw_legs = parsed["legs"]
        game_keys: list[str] = []
        starts: list[float] = []
        statuses: list[str] = []
        for raw_leg in raw_legs:
            cons = self.tape.leg_constituents(str(raw_leg["market_ticker"]))
            if cons is None:
                return None
            game_key = bb_event_to_game_key(str(cons["bb_event"]))
            if not game_key:
                return None
            gs = _espn_game_state(snap, game_key)
            if gs is None or not gs.start_ts:
                return None
            st_f = float(gs.start_ts)
            if not math.isfinite(st_f) or st_f <= 0.0:
                return None
            game_keys.append(game_key)
            starts.append(st_f)
            statuses.append(map_espn_status(gs.state))

        if all(st == "pregame" for st in statuses):
            return None

        probe = S2RFQInput(
            rfq_id=parsed["rfq_id"],
            market_ticker=parsed["market_ticker"],
            legs=(),
            contracts=parsed["contracts"],
            target_cost_dollars=parsed["target_cost_dollars"],
            target_cost_excludes_fees=parsed["target_cost_excludes_fees"],
        )
        shape, _t_or_c, excl_flag, shape_err = _parse_shape(probe, self.s2_cfg)
        if shape_err is not None:
            return None

        if len(raw_legs) < self.s2_cfg.min_legs or (
            self.s2_cfg.max_legs is not None and len(raw_legs) > self.s2_cfg.max_legs
        ):
            return None
        if len(set(game_keys)) != len(game_keys):
            return None
        if any(str(l["side"]).lower() not in ("yes", "no") for l in raw_legs):
            return None

        minutes_out = (min(starts) - float(now)) / 60.0
        slate_dates = {datetime.fromtimestamp(s, cand.ET).date().isoformat() for s in starts}
        event_date = next(iter(slate_dates)) if len(slate_dates) == 1 else None
        raw_tc = parsed["target_cost_dollars"]
        tc_val = (
            float(raw_tc)
            if (raw_tc is not None and isinstance(raw_tc, (int, float)) and math.isfinite(float(raw_tc)))
            else None
        )
        return S2Decision(
            action=S2_ABSTAIN,
            reason=S2_TIMING,
            rfq_id=parsed["rfq_id"],
            shape=shape,
            target_cost_excludes_fees=excl_flag,
            target_cost_dollars=tc_val,
            component_games=tuple(sorted(set(game_keys))),
            minutes_out=minutes_out,
            timing_known=True,
            event_date=event_date,
        )

    def fast_screen(
        self,
        msg: dict,
        *,
        received_ts: float | None = None,
    ) -> _ScreenOutcome | None:
        """Pure, side-effect-free fast screen for definitely-abstaining RFQs.

        Never raises; returns None whenever an RFQ must proceed to the main thread.
        """
        try:
            now = float(self._clock())
            if getattr(self.journal, "killed", False):
                return None
            if getattr(self.engine, "integrity_halted", False):
                return None
            ledger = getattr(self.engine, "ledger", None)
            if ledger is not None and getattr(ledger, "envelope_halted", False):
                return None
            outage = getattr(self, "outage_tracker", None)
            if outage is not None and getattr(outage, "parked", False):
                return None
            if now >= self.s2_cfg.quotes_stop_ts:
                return None
            fee_rec = getattr(self, "fee_reconciler", None)
            if fee_rec is not None and getattr(fee_rec, "paused", False):
                return None

            parsed = parse_rfq_msg(msg)
            if parsed is None:
                return None
            raw_legs = parsed["legs"]
            if not raw_legs or any(not l["event_ticker"].startswith("KXNBA") for l in raw_legs):
                return None

            snap = self._espn_state()
            if _espn_snapshot_stale(snap, now):
                return None

            created_ts = parse_venue_created_ts(msg)
            ws_recv_ts = msg.get("_s2_ws_recv_ts") if isinstance(msg, dict) else None
            if ws_recv_ts is None:
                ws_recv_ts = received_ts

            gate_reason = self._tape_gate_reason(now)
            if gate_reason is not None:
                d_gate = S2Decision(
                    action=S2_ABSTAIN,
                    reason=gate_reason,
                    rfq_id=parsed["rfq_id"],
                    target_cost_dollars=parsed["target_cost_dollars"],
                    target_cost_excludes_fees=parsed["target_cost_excludes_fees"],
                    component_games=(),
                    minutes_out=None,
                    timing_known=False,
                )
                return _ScreenOutcome(
                    decision=d_gate,
                    leg_inputs=[],
                    book_counts={},
                    snap=snap,
                    eval_start_ts=now,
                    parsed=parsed,
                    raw_legs=raw_legs,
                    created_ts=created_ts,
                    ws_recv_ts=ws_recv_ts,
                    via_decide_s2=False,
                )

            prepass_decision = self._timing_block_prepass(parsed, snap, now)
            if prepass_decision is not None:
                return _ScreenOutcome(
                    decision=prepass_decision,
                    leg_inputs=[],
                    book_counts={},
                    snap=snap,
                    eval_start_ts=now,
                    parsed=parsed,
                    raw_legs=raw_legs,
                    created_ts=created_ts,
                    ws_recv_ts=ws_recv_ts,
                    via_decide_s2=True,
                )

            self._screen_ctx.active = True
            self._screen_ctx.parlay_consults = 0
            try:
                built_legs, book_counts, all_complete, leg_failures, leg_failure_detail = (
                    self._build_leg_inputs_partial(raw_legs, snap, now=now)
                )
            finally:
                self._screen_ctx.active = False

            if getattr(self._screen_ctx, "parlay_consults", 0) > 0:
                return None

            rfq_id = parsed["rfq_id"]
            if not all_complete:
                games = tuple(sorted({l.game_key for l in built_legs if l.game_key}))
                starts = [float(l.game_start_ts) for l in built_legs if l.game_start_ts]
                minutes_out = ((min(starts) - now) / 60.0) if starts else None
                timing_known = bool(starts)
                reason = self._leg_fail_reason(leg_failures, book_counts, built_legs)
                d_fail = S2Decision(
                    action=S2_ABSTAIN,
                    reason=reason,
                    rfq_id=rfq_id,
                    target_cost_dollars=parsed["target_cost_dollars"],
                    target_cost_excludes_fees=parsed["target_cost_excludes_fees"],
                    component_games=games,
                    minutes_out=minutes_out,
                    timing_known=timing_known,
                )
                return _ScreenOutcome(
                    decision=d_fail,
                    leg_inputs=built_legs,
                    book_counts=book_counts,
                    snap=snap,
                    eval_start_ts=now,
                    parsed=parsed,
                    raw_legs=raw_legs,
                    created_ts=created_ts,
                    ws_recv_ts=ws_recv_ts,
                    via_decide_s2=False,
                    leg_failure_detail=leg_failure_detail,
                )

            rfq_input = S2RFQInput(
                rfq_id=rfq_id,
                market_ticker=parsed["market_ticker"],
                legs=tuple(built_legs),
                contracts=parsed["contracts"],
                target_cost_dollars=parsed["target_cost_dollars"],
                target_cost_excludes_fees=parsed["target_cost_excludes_fees"],
            )
            decision = decide_s2(
                rfq_input,
                now,
                self.s2_cfg,
                book_counts=book_counts,
                ledger=None,
                components=None,
            )
            if decision.action == S2_QUOTE:
                return None
            if decision.reason == S2_COMPONENT_BRIDGE:
                return None
            if decision.reason == S2_STALE_INPUT:
                for leg in built_legs:
                    if (
                        leg.source_ts is not None
                        and leg_freshness_rule(leg) != FRESHNESS_RULE_MODEL_IMPLIED
                    ):
                        age = now - float(leg.source_ts)
                        if age < 0.0:
                            return None
            elif decision.reason == S2_TIMING:
                non_pregame = any(l.game_status != "pregame" for l in built_legs)
                too_close = (
                    decision.minutes_out is not None
                    and decision.minutes_out < self.s2_cfg.window_min_minutes - 1e-9
                )
                if not (non_pregame or too_close):
                    return None
            return _ScreenOutcome(
                decision=decision,
                leg_inputs=built_legs,
                book_counts=book_counts,
                snap=snap,
                eval_start_ts=now,
                parsed=parsed,
                raw_legs=raw_legs,
                created_ts=created_ts,
                ws_recv_ts=ws_recv_ts,
                via_decide_s2=True,
            )
        except Exception as exc:  # noqa: BLE001
            self._log("error", "s2_fast_screen_failed", error=repr(exc))
            return None

    def record_fast_abstain(
        self,
        outcome: _ScreenOutcome,
        *,
        admission: dict | None = None,
        received_ts: float | None = None,
    ) -> S2Decision:
        return self._record_abstain_with_funnel(
            parsed=outcome.parsed,
            raw_legs=outcome.raw_legs,
            snap=outcome.snap,
            received_ts=received_ts,
            entry_ts=outcome.eval_start_ts,
            latency_base=(received_ts if received_ts is not None else outcome.eval_start_ts),
            admission=admission,
            leg_inputs=outcome.leg_inputs,
            decision=outcome.decision,
            canonical_outcome=FUNNEL_OUTCOME_FAST_ABSTAINED,
            funnel_check="s2_engine_decision" if outcome.via_decide_s2 else "s2_gate",
            created_ts=outcome.created_ts,
            ws_recv_ts=outcome.ws_recv_ts,
            leg_failure_detail=outcome.leg_failure_detail,
        )

    def record_intake_outcomes(self, sink, *, progress_fn: Callable[[], None] | None = None) -> dict:
        batch = sink.drain()
        claims = batch.get("claims") or []
        dups = batch.get("dups") or []
        fast_abstains = batch.get("fast_abstains") or []
        off = self._clock_offset_s()
        if claims:
            # Bulk single-transaction claim write: a per-claim commit here wedged
            # the main loop past the 240 s liveness bound under connect-burst
            # backlogs (watchdog stack, 2026-12-31 07:53Z), crash-looping the arm.
            try:
                self.journal.record_funnel_claims_bulk([
                    {
                        "rfq_id": entry["rfq_id"],
                        "claim_ts": entry["claim_ts"],
                        "created_ts": entry.get("created_ts"),
                        "ws_recv_ts": entry.get("ws_recv_ts"),
                        "clock_offset_s": off,
                    }
                    for entry in claims
                    if entry.get("rfq_id")
                ])
            except Exception as exc:  # noqa: BLE001
                self._log("error", "s2_intake_outcome_failed", kind="claim", error=repr(exc))
        if dups:
            try:
                self.journal.event(
                    "dup_ignored",
                    None,
                    {
                        "count": len(dups),
                        "rfq_ids": [d["rfq_id"] for d in dups][:50],
                    },
                    float(self._clock()),
                )
            except Exception as exc:  # noqa: BLE001
                self._log("error", "s2_intake_outcome_failed", kind="dup", error=repr(exc))
        if progress_fn is not None:
            # The claims/dups writes above are the unbounded-batch part of
            # this drain that shares the drop-flush wedge class (watchdog
            # stack 2026-12-31 on 0d290bb caught the main thread inside
            # record_intake_outcomes -> record_decision); beat before the
            # per-entry fast-abstain loop and periodically inside it.
            progress_fn()
        for idx, entry in enumerate(fast_abstains):
            try:
                self.record_fast_abstain(
                    entry["outcome"],
                    admission=entry.get("meta"),
                    received_ts=entry.get("received_ts"),
                )
            except Exception as exc:  # noqa: BLE001
                self._log("error", "s2_intake_outcome_failed", kind="fast_abstain", error=repr(exc))
            if progress_fn is not None and (idx + 1) % self.FUNNEL_FLUSH_CHUNK_SIZE == 0:
                progress_fn()
        return {
            "claims": len(claims),
            "dups": len(dups),
            "fast_abstains": len(fast_abstains),
        }

    def _resolve_claimed_drop(self, rfq_id, outcome, *, reason, action=None, created_ts=None, ws_recv_ts=None) -> bool:
        """Emit a canonical outcome ONLY if a journal claim exists and has no outcome yet.
        Returns True iff an outcome was emitted. Never creates a claim for an unclaimed RFQ."""
        if not rfq_id:
            return False
        try:
            if self.journal.funnel_claim_for(rfq_id) is None:
                return False
            if self.journal.funnel_outcome_for(rfq_id) is not None:
                return False
        except Exception:  # noqa: BLE001
            return False
        now = float(self._clock())
        self._emit_funnel_outcome(
            rfq_id,
            outcome,
            reason=reason,
            action=action,
            created_ts=created_ts,
            ws_recv_ts=ws_recv_ts,
            eval_start_ts=now,
            decided_ts=now,
            claim_ts=now,
        )
        return True

    # Wedge fix (OPS-226, 2026-12-31): drop/intake flushes are processed in
    # bounded chunks with a progress callback between chunks. The watchdog
    # only beats at the end of a run_s2_loop iteration, so one unbounded
    # synchronous flush of a post-restart backlog (thousands of records,
    # reconciliations of 1,352-3,878 stranded claims per restart on
    # 2026-12-31) could hold the main thread past the 240 s bound even
    # though each individual bulk write is a single transaction.
    FUNNEL_FLUSH_CHUNK_SIZE = 500

    def record_drop_outcomes(
        self,
        records: Sequence[dict],
        *,
        chunk_size: int | None = None,
        progress_fn: Callable[[], None] | None = None,
    ) -> int:
        # Chunked bulk writes (claims first, then outcomes, per chunk, so no
        # outcome is ever an orphan): a per-record commit pair here wedged
        # the main loop past the 240 s liveness bound on thousand-record
        # flushes (watchdog stack, 2026-12-31 07:53Z), crash-looping the arm;
        # the single-transaction bulk form still wedged it on 0d290bb
        # (watchdog exits 13:27-13:53Z, 2026-12-31) because the batch itself
        # was unbounded and the loop could not beat the watchdog mid-flush.
        chunk = int(chunk_size) if chunk_size else self.FUNNEL_FLUSH_CHUNK_SIZE
        if chunk < 1:
            chunk = self.FUNNEL_FLUSH_CHUNK_SIZE
        records = list(records)
        total = 0
        for start in range(0, len(records), chunk):
            total += self._record_drop_outcomes_chunk(records[start:start + chunk])
            if progress_fn is not None:
                progress_fn()
        return total

    def _record_drop_outcomes_chunk(self, records: Sequence[dict]) -> int:
        now = float(self._clock())
        off = self._clock_offset_s()
        claim_rows: list[dict] = []
        outcome_rows: list[dict] = []
        for rec in records:
            rfq_id = str(rec.get("rfq_id") or "")
            if not rfq_id:
                continue
            reason = str(rec.get("reason") or "")
            if reason == "RFQ_DELETED_EVICTED":
                outcome = FUNNEL_OUTCOME_EVICTED_DELETED
            elif reason in ("STALE_AT_INTAKE", "DEADLINE_EXPIRED"):
                outcome = FUNNEL_OUTCOME_SHED_STALE
            else:
                continue
            claim_ts = rec.get("receipt_ts")
            if claim_ts is None:
                claim_ts = rec.get("shed_ts")
            if claim_ts is None:
                claim_ts = now
            claim_rows.append({
                "rfq_id": rfq_id,
                "claim_ts": float(claim_ts),
                "created_ts": rec.get("created_ts"),
                "ws_recv_ts": rec.get("ws_recv_ts"),
                "clock_offset_s": off,
            })
            outcome_rows.append({
                "rfq_id": rfq_id,
                "outcome": outcome,
                "reason": reason,
                "action": None,
                "created_ts": rec.get("created_ts"),
                "ws_recv_ts": rec.get("ws_recv_ts"),
                "eval_start_ts": rec.get("shed_ts"),
                "decided_ts": rec.get("shed_ts"),
                "clock_offset_s": off,
                "consensus_coverage": None,
                "quote_price": None,
                "fair_no": None,
            })
        if not outcome_rows:
            return 0
        try:
            self.journal.record_funnel_claims_bulk(claim_rows)
            return self.journal.record_funnel_outcomes_bulk(outcome_rows, recorded_ts=now)
        except Exception as exc:  # noqa: BLE001
            self._log("error", "s2_funnel_outcome_failed", error=repr(exc))
            return 0

    def reconcile_stranded_funnel_claims(self, now: float, *, before_ts: float | None = None) -> dict:
        """Resolve funnel claims left unresolved by a previous process in bulk, and
        synthesize claim rows for any orphan funnel outcomes.
        A journal decision -> decided; otherwise shed_stale with FUNNEL_REASON_RESTART_STRANDED.
        Returns {"reconciled": n, "decided": d, "shed": s, "orphan_claims": o}."""
        cutoff = float(now) if before_ts is None else float(before_ts)
        off = self._clock_offset_s()
        try:
            # Cold-start fix (OPS-226, 2026-12-31): bound the scan to claims
            # and outcomes newer than the last completed reconciliation's
            # watermark (minus an overlap that absorbs clock skew and claims
            # written by a process that died mid-reconcile). The unbounded
            # form anti-joined the entire funnel history (198k x 198k rows on
            # the live journal) at every start to resolve a few hundred
            # stranded rows, and wedged cold starts past the service guard's
            # 600 s status bound. The first reconcile on a journal with no
            # watermark still scans everything once and sets the watermark.
            watermark = self.journal.funnel_reconciled_through()
            since_ts = (
                None if watermark is None else watermark - FUNNEL_RECONCILE_OVERLAP_S
            )
            stranded = self.journal.unresolved_funnel_claims(
                before_ts=cutoff, since_ts=since_ts
            )
            rows: list[dict] = []
            decided = 0
            shed = 0
            for claim in stranded:
                rfq_id = str(claim.get("rfq_id") or "")
                if not rfq_id:
                    continue
                existing = None
                try:
                    existing = self.journal.decision_for_rfq(rfq_id)
                except Exception:  # noqa: BLE001
                    existing = None
                if existing is not None:
                    rows.append({
                        "rfq_id": rfq_id,
                        "outcome": FUNNEL_OUTCOME_DECIDED,
                        "reason": existing["reason"],
                        "action": existing["action"],
                        "created_ts": claim.get("created_ts"),
                        "ws_recv_ts": claim.get("ws_recv_ts"),
                        "eval_start_ts": None,
                        "decided_ts": float(now),
                        "clock_offset_s": off,
                        "consensus_coverage": None,
                        "quote_price": None,
                        "fair_no": None,
                    })
                    decided += 1
                else:
                    rows.append({
                        "rfq_id": rfq_id,
                        "outcome": FUNNEL_OUTCOME_SHED_STALE,
                        "reason": FUNNEL_REASON_RESTART_STRANDED,
                        "action": None,
                        "created_ts": claim.get("created_ts"),
                        "ws_recv_ts": claim.get("ws_recv_ts"),
                        "eval_start_ts": None,
                        "decided_ts": float(now),
                        "clock_offset_s": off,
                        "consensus_coverage": None,
                        "quote_price": None,
                        "fair_no": None,
                    })
                    shed += 1
            inserted = self.journal.record_funnel_outcomes_bulk(rows, recorded_ts=float(now)) if rows else 0
            orphans = self.journal.orphan_funnel_outcomes(since_ts=since_ts)
            claim_rows = [
                {
                    "rfq_id": str(o["rfq_id"]),
                    "claim_ts": (o.get("recorded_ts") or o.get("decided_ts") or float(now)),
                    "created_ts": o.get("created_ts"),
                    "ws_recv_ts": o.get("ws_recv_ts"),
                    "clock_offset_s": off,
                }
                for o in orphans
                if o.get("rfq_id")
            ]
            orphan_claims = self.journal.record_funnel_claims_bulk(claim_rows) if claim_rows else 0
            total = inserted
            if total or orphan_claims:
                try:
                    self.journal.event(
                        "s2_funnel_restart_reconciliation",
                        None,
                        {
                            "reconciled": total,
                            "decided": decided,
                            "shed": shed,
                            "orphan_claims": orphan_claims,
                            "before_ts": cutoff,
                        },
                        float(now),
                    )
                except Exception:  # noqa: BLE001
                    pass
                self._log(
                    "info",
                    "s2_funnel_restart_reconciliation",
                    reconciled=total,
                    decided=decided,
                    shed=shed,
                    orphan_claims=orphan_claims,
                )
            # Reconciliation completed: advance the watermark so the next
            # start scans only the overlap window plus new claims. A failure
            # anywhere above lands in the except branch and leaves the
            # watermark untouched, so nothing is ever skipped unreconciled.
            self.journal.set_funnel_reconciled_through(cutoff)
            return {"reconciled": total, "decided": decided, "shed": shed, "orphan_claims": orphan_claims}
        except Exception as exc:  # noqa: BLE001
            self._log("error", "s2_funnel_reconcile_failed", error=repr(exc))
            return {"reconciled": 0, "decided": 0, "shed": 0, "orphan_claims": 0}

    def check_funnel_conservation(self, now: float) -> dict | None:
        try:
            cur_now = float(now)
            if self._next_conservation_ts is None:
                self._next_conservation_ts = (int(cur_now // 3600) + 1) * 3600
                return None
            if cur_now < self._next_conservation_ts:
                return None
            report = self.journal.funnel_conservation()
            self.journal.event("s2_funnel_conservation", None, report, cur_now)
            level = (
                "info"
                if report["discrepancy"] == 0 and report["orphan_outcomes"] == 0
                else "warning"
            )
            self._log(level, "s2_funnel_conservation", **report)
            while self._next_conservation_ts <= cur_now:
                self._next_conservation_ts += 3600
            return report
        except Exception as exc:  # noqa: BLE001
            self._log("error", "s2_funnel_conservation_failed", error=repr(exc))
            return None

    def on_rfq_created(
        self,
        msg: dict,
        received_ts: float | None = None,
        admission: dict | None = None,
    ) -> S2Decision | None:
        entry_ts = float(self._clock())
        latency_base = entry_ts if received_ts is None else float(received_ts)
        created_ts = parse_venue_created_ts(msg)
        ws_recv_ts = msg.get("_s2_ws_recv_ts") if isinstance(msg, dict) else None
        if ws_recv_ts is None:
            ws_recv_ts = received_ts
        parsed = parse_rfq_msg(msg)
        if parsed is None:
            self.counters["rfqs_seen"] += 1
            self._funnel_bump_minute(entry_ts, unparsed=1)
            rfq_id = str(msg.get("id") or msg.get("rfq_id") or "") if isinstance(msg, dict) else ""
            self._resolve_claimed_drop(
                rfq_id,
                FUNNEL_OUTCOME_FAST_ABSTAINED,
                reason=FUNNEL_REASON_UNPARSEABLE,
                created_ts=created_ts,
                ws_recv_ts=ws_recv_ts,
            )
            return None

        rfq_id = parsed["rfq_id"]
        raw_legs = parsed["legs"]
        if not raw_legs or any(not l["event_ticker"].startswith("KXNBA") for l in raw_legs):
            self.counters["rfqs_seen"] += 1
            self.counters["skipped_non_nba"] += 1
            self._funnel_bump_minute(entry_ts, non_nba=1)
            self._resolve_claimed_drop(
                rfq_id,
                FUNNEL_OUTCOME_FAST_ABSTAINED,
                reason=S2_NOT_NBA,
                created_ts=created_ts,
                ws_recv_ts=ws_recv_ts,
            )
            return None

        existing = self.journal.decision_for_rfq(rfq_id)
        if existing is not None:
            self._resolve_claimed_drop(
                rfq_id,
                FUNNEL_OUTCOME_DECIDED,
                reason=existing["reason"],
                action=existing["action"],
                created_ts=created_ts,
                ws_recv_ts=ws_recv_ts,
            )
            return S2Decision(existing["action"], existing["reason"], rfq_id)

        snap = self._espn_state()
        gate_reason = self._tape_gate_reason(entry_ts)
        if gate_reason is not None:
            d_gate = S2Decision(
                action=S2_ABSTAIN,
                reason=gate_reason,
                rfq_id=rfq_id,
                target_cost_dollars=parsed["target_cost_dollars"],
                target_cost_excludes_fees=parsed["target_cost_excludes_fees"],
                component_games=(),
                minutes_out=None,
                timing_known=False,
            )
            return self._record_abstain_with_funnel(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=[],
                decision=d_gate,
                created_ts=created_ts,
                ws_recv_ts=ws_recv_ts,
            )

        snap_age = _espn_snapshot_age_sec(snap, entry_ts)
        if _espn_snapshot_stale(snap, entry_ts):
            audit_legs: list[S2LegInput] = []
            try:
                audit_legs, audit_bcs, audit_complete, audit_failures, audit_failure_detail = (
                    self._build_leg_inputs_partial(raw_legs, snap, now=entry_ts)
                )
                if audit_complete:
                    audit_rfq = S2RFQInput(
                        rfq_id=rfq_id,
                        market_ticker=parsed["market_ticker"],
                        legs=tuple(audit_legs),
                        contracts=parsed["contracts"],
                        target_cost_dollars=parsed["target_cost_dollars"],
                        target_cost_excludes_fees=parsed["target_cost_excludes_fees"],
                    )
                    audit_dec = decide_s2(
                        audit_rfq,
                        entry_ts,
                        self.s2_cfg,
                        book_counts=audit_bcs,
                        ledger=None,
                    )
                    would_quote = audit_dec.action == S2_QUOTE
                    audit_reason = audit_dec.reason
                else:
                    would_quote = False
                    audit_reason = (
                        S2_FV_MISSING
                        if any(v == "fv_missing" for v in audit_failures.values())
                        else S2_LEG_BUILD_FAILED
                    )
                self.journal.event(
                    "s2_espn_block_audit",
                    rfq_id,
                    {
                        "would_quote": bool(would_quote),
                        "decision_reason": audit_reason,
                        "snapshot_age_sec": snap_age,
                        "leg_price_sources": [l.price_source for l in audit_legs],
                        "leg_anchor_ages_sec": [l.anchor_age_sec for l in audit_legs],
                    },
                    entry_ts,
                )
            except Exception as exc:  # noqa: BLE001 -- audit must never break abstain path
                self._log("error", "s2_espn_block_audit_failed", rfq_id=rfq_id, error=repr(exc))
            d_stale = S2Decision(
                action=S2_ABSTAIN,
                reason=S2_ESPN_SNAPSHOT_STALE,
                rfq_id=rfq_id,
                target_cost_dollars=parsed["target_cost_dollars"],
                target_cost_excludes_fees=parsed["target_cost_excludes_fees"],
                component_games=(),
                minutes_out=None,
                timing_known=False,
            )
            return self._record_abstain_with_funnel(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=audit_legs,
                decision=d_stale,
                created_ts=created_ts,
                ws_recv_ts=ws_recv_ts,
            )
        built_legs, book_counts, all_complete, leg_failures, leg_failure_detail = self._build_leg_inputs_partial(
            raw_legs, snap, now=entry_ts
        )
        # Assembly timestamp for this handler entry. On 2026-12-26 wiring RFQ
        # receipt time here aborted 3 of 3 sends (259s-2024s against the old
        # 250ms assembly-to-transmission bound). Since the Dec 28, 2026
        # amendment, the send guard no longer measures assembly-to-transmission
        # latency; it measures the pricing snapshot's data age at send from the
        # legs' source stamps (S2-FRESHNESS-AMENDMENT-2026-12-28.md).
        # snapshot_ts is still passed to the engine, which forwards it to the
        # transport guard, but it is no longer a freshness input.
        snapshot_ts = float(self._clock())
        games = tuple(sorted({l.game_key for l in built_legs if l.game_key}))
        starts = [float(l.game_start_ts) for l in built_legs if l.game_start_ts]
        minutes_out = ((min(starts) - entry_ts) / 60.0) if starts else None
        timing_known = bool(starts)

        if not all_complete:
            # Explicit reason when leg build failed, while still preserving partial legs + timing!
            reason = self._leg_fail_reason(leg_failures, book_counts, built_legs)
            d_fail = S2Decision(
                action=S2_ABSTAIN,
                reason=reason,
                rfq_id=rfq_id,
                target_cost_dollars=parsed["target_cost_dollars"],
                target_cost_excludes_fees=parsed["target_cost_excludes_fees"],
                component_games=games,
                minutes_out=minutes_out,
                timing_known=timing_known,
            )
            return self._record_abstain_with_funnel(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=built_legs,
                decision=d_fail,
                created_ts=created_ts,
                ws_recv_ts=ws_recv_ts,
                leg_failure_detail=leg_failure_detail,
            )

        self.counters["rfqs_seen"] += 1
        self._cache_rfq(parsed)
        if self.known_rfqs is not None:
            self.known_rfqs.add(rfq_id)
        self._funnel_record_nba(
            parsed, raw_legs, snap, received_ts, entry_ts, latency_base, admission=admission
        )

        if self.fee_reconciler is not None and self.fee_reconciler.paused:
            self._funnel_finish(
                rfq_id,
                {"check": "fee_pause", "result": "paused_fee_reconciliation"},
                decision=None,
                started=latency_base,
            )
            self._resolve_claimed_drop(
                rfq_id,
                FUNNEL_OUTCOME_FAST_ABSTAINED,
                reason=FUNNEL_REASON_FEE_PAUSED,
                created_ts=created_ts,
                ws_recv_ts=ws_recv_ts,
            )
            return None

        self._rfq_leg_specs[rfq_id] = [
            (l.ticker, l.side, l.game_key) for l in built_legs
        ]
        rfq_input = S2RFQInput(
            rfq_id=rfq_id,
            market_ticker=parsed["market_ticker"],
            legs=tuple(built_legs),
            contracts=parsed["contracts"],
            target_cost_dollars=parsed["target_cost_dollars"],
            target_cost_excludes_fees=parsed["target_cost_excludes_fees"],
        )

        # Write CLV outbox BEFORE send when pre-send eligibility passes
        if self.clv_store is not None:
            outbox_legs = []
            for leg in built_legs:
                side = str(leg.side).lower()
                p_yes = float(leg.p_cons_yes)
                p_quote = p_yes if side == "yes" else (1.0 - p_yes)
                outbox_legs.append({
                    "ticker": leg.ticker,
                    "side": side,
                    "game_key": leg.game_key,
                    "event_id": normalize_event_id(leg.game_key),
                    "start_ts": float(leg.game_start_ts),
                    "p_quote": p_quote,
                })
            try:
                self.clv_store.record_print(
                    rfq_id=rfq_id,
                    ts=entry_ts,
                    legs=outbox_legs,
                    state=PRINT_INTENT,
                    minutes_out=minutes_out,
                )
            except Exception as exc:  # noqa: BLE001 -- Luc Dec 30, 2026: CLV write failures journal loudly and never halt; Neon hard-stop list is exhaustive
                self._log("error", "s2_clv_record_failed", rfq_id=rfq_id, error=repr(exc))
                self.journal.event("s2_clv_record_failed", rfq_id, {"error": repr(exc)}, entry_ts)

        decision = self.engine.process_rfq(
            rfq_input,
            snapshot_ts=snapshot_ts,
            now=entry_ts,
            book_counts=book_counts,
        )
        self._journal_espn_snapshot(rfq_id, snap, snap_age, entry_ts, decision)
        try:
            self.journal.event(
                "s2_tape_clocks",
                rfq_id,
                self._tape_clocks(entry_ts, built_legs),
                entry_ts,
            )
        except Exception as exc:  # noqa: BLE001 -- telemetry must never break a decision
            self._log("error", "s2_tape_clocks_failed", rfq_id=rfq_id, error=repr(exc))
        self._check_429()

        if self.clv_store is not None:
            q = self.journal.quote_for_rfq(rfq_id)
            try:
                if q is not None and q["state"] not in (Q_INTENT, Q_UNSENT):
                    dec_row = self.journal.decision_for_rfq(rfq_id)
                    fair_no = float(dec_row["fair_no"]) if (dec_row and dec_row.get("fair_no") is not None) else float(q["fair_at_submission"])
                    dec_ts = float(dec_row["ts"]) if dec_row is not None else entry_ts
                    if (
                        dec_row is not None
                        and dec_row.get("quote_price") is not None
                        and dec_row.get("fair_no") is not None
                    ):
                        rec_reserve = float(dec_row["fair_no"]) - float(dec_row["quote_price"])
                    else:
                        rec_reserve = reserve_cents(fair_no, float(minutes_out or 0.0), self.s2_cfg)
                    self.clv_store.update_print_send(
                        rfq_id=rfq_id,
                        quote_id=q["quote_id"],
                        band=q["band"],
                        quote_price=float(q["price"]),
                        fair_no=fair_no,
                        reserve=rec_reserve,
                        ts=dec_ts,
                        minutes_out=minutes_out,
                        state=PRINT_VALID,
                    )
                else:
                    self.clv_store.void_print(rfq_id)
            except Exception as exc:  # noqa: BLE001 -- Luc Dec 30, 2026: CLV write failures journal loudly and never halt; Neon hard-stop list is exhaustive
                self._log("error", "s2_clv_update_failed", rfq_id=rfq_id, error=repr(exc))
                self.journal.event("s2_clv_update_failed", rfq_id, {"error": repr(exc)}, entry_ts)

        q = self.journal.quote_for_rfq(rfq_id)
        if q is not None and q["state"] in (Q_SENT, "acked", Q_SEND_UNCERTAIN):
            self.counters["quotes_sent"] += 1
        coverage = self._funnel_finish(
            rfq_id,
            {"check": "s2_engine_decision", "result": decision.reason},
            decision=decision,
            started=latency_base,
        )
        self._emit_funnel_outcome(
            rfq_id,
            FUNNEL_OUTCOME_DECIDED,
            reason=decision.reason,
            action=decision.action,
            created_ts=created_ts,
            ws_recv_ts=ws_recv_ts,
            eval_start_ts=entry_ts,
            decided_ts=float(self._clock()),
            consensus_coverage=coverage,
            quote_price=decision.quote_price,
            fair_no=decision.fair_no,
        )
        return decision

    # ---- last-look confirm path -----------------------------------------------------
    def _lookup_leg_market_status(self, ticker: str) -> dict | None:
        """Fetch authoritative leg-market status via transport/client, or None if unavailable."""
        eng_t = getattr(self.engine, "transport", None)
        if eng_t is not None and hasattr(eng_t, "get_leg_market_status") and callable(eng_t.get_leg_market_status):
            ttl = getattr(eng_t, "metadata_cache_ttl_s", None)
            if ttl is not None and callable(getattr(eng_t, "get_leg_market_status_cached", None)):
                return eng_t.get_leg_market_status_cached(ticker, ttl_s=ttl)
            return eng_t.get_leg_market_status(ticker)

        t = self.transport
        if t is not None and hasattr(t, "get_leg_market_status") and callable(t.get_leg_market_status):
            try:
                res = t.get_leg_market_status(ticker)
                return res if isinstance(res, dict) else None
            except Exception:  # noqa: BLE001
                return None

        mkt: dict | None = None
        for obj in (t, getattr(t, "client", None), self.client):
            if obj is None:
                continue
            if hasattr(obj, "get_market") and callable(obj.get_market):
                try:
                    raw = obj.get_market(ticker)
                except Exception as exc:  # noqa: BLE001
                    if hasattr(t, "_note_if_429"):
                        t._note_if_429(exc)
                    return None
                if isinstance(raw, dict):
                    mkt = raw.get("market") if isinstance(raw.get("market"), dict) else raw
                    break
            if hasattr(obj, "request") and callable(obj.request):
                try:
                    raw = obj.request("GET", f"/markets/{ticker}")
                except Exception as exc:  # noqa: BLE001
                    if hasattr(t, "_note_if_429"):
                        t._note_if_429(exc)
                    return None
                if isinstance(raw, dict):
                    mkt = raw.get("market") if isinstance(raw.get("market"), dict) else raw
                    break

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

    def _check_leg_markets_s2(self, tickers: Sequence[str], now: float) -> tuple[bool, str | None]:
        """Require every leg market to have fresh authoritative status in OPEN_MARKET_STATUSES.

        Samples clocks AFTER each poll, then takes one final clock sample across
        all legs so earlier polls that aged out during later polls fail closed.
        """
        if not tickers:
            return False, "leg_market_status_unavailable"
        max_stale = self.s2_cfg.max_leg_staleness_s
        polled: list[tuple[str, str, float | None, float | None]] = []
        for ticker in tickers:
            st = self._lookup_leg_market_status(ticker)
            poll_wall = float(self._clock())
            poll_mono = float(self._mono_clock())
            if not isinstance(st, dict):
                return False, "leg_market_status_unavailable"
            fetched_ts_raw = st.get("fetched_ts")
            fetched_mono_raw = st.get("fetched_mono")
            if fetched_ts_raw is None and fetched_mono_raw is None:
                return False, "leg_market_status_unavailable"
            fetched_ts = float(fetched_ts_raw) if fetched_ts_raw is not None else None
            fetched_mono = float(fetched_mono_raw) if fetched_mono_raw is not None else None
            if fetched_ts is not None:
                age_wall = poll_wall - fetched_ts
                if not math.isfinite(age_wall) or age_wall < -1e-9 or age_wall > max_stale + 1e-9:
                    return False, "leg_market_status_stale"
            if fetched_mono is not None:
                age_mono = poll_mono - fetched_mono
                if not math.isfinite(age_mono) or age_mono < -1e-9 or age_mono > max_stale + 1e-9:
                    return False, "leg_market_status_stale"
            mkt_status = str(st.get("status") or "").lower()
            if mkt_status not in OPEN_MARKET_STATUSES:
                return False, "leg_market_closed"
            polled.append((ticker, mkt_status, fetched_ts, fetched_mono))

        final_wall = float(self._clock())
        final_mono = float(self._mono_clock())
        for _ticker, mkt_status, fetched_ts, fetched_mono in polled:
            if fetched_ts is not None:
                age_wall = final_wall - fetched_ts
                if not math.isfinite(age_wall) or age_wall < -1e-9 or age_wall > max_stale + 1e-9:
                    return False, "leg_market_status_stale"
            if fetched_mono is not None:
                age_mono = final_mono - fetched_mono
                if not math.isfinite(age_mono) or age_mono < -1e-9 or age_mono > max_stale + 1e-9:
                    return False, "leg_market_status_stale"
            if mkt_status not in OPEN_MARKET_STATUSES:
                return False, "leg_market_closed"
        return True, None

    def _basket_state_for_rfq_s2(
        self,
        rfq_id: str,
        now: float,
        *,
        check_markets: bool = True,
    ) -> tuple[float | None, bool, bool, bool, str | None, bool]:
        """Return `(fair_now, inputs_fresh, game_ok, adverse_move, decline_reason, leg_markets_ok)`."""
        specs = self._leg_specs_for_rfq(rfq_id)
        decision = self.journal.decision_for_rfq(rfq_id)
        if not specs or decision is None or not decision.get("legs"):
            return None, False, False, False, "missing_decision_or_specs", False

        sub_probs: dict[str, tuple[str, float]] = {}
        sub_bb_events: dict[str, str] = {}
        for leg in decision["legs"]:
            tk = str(leg.get("ticker") or "")
            if tk:
                sub_probs[tk] = (str(leg.get("side") or "").lower(), float(leg["p_cons_yes"]))
                if leg.get("bb_event"):
                    sub_bb_events[tk] = str(leg["bb_event"])

        snap = self._espn_state()
        game_ok = snap is not None
        max_age = self.s2_cfg.max_leg_staleness_s
        adverse_thresh = self.s2_cfg.last_look_adverse_c / 100.0
        stubs: list[cand.LegInput] = []
        leg_books: list[list[dict]] = []

        for ticker, spec_side, game_key in specs:
            if game_ok:
                gs = _espn_game_state(snap, game_key)
                if gs is None or str(gs.state).lower() != "pre":
                    game_ok = False
            cons = self.tape.leg_constituents(ticker)
            if cons is None:
                return None, False, False, False, "leg_market_gone", False

            saved_gk = game_key
            if not saved_gk and ticker in sub_bb_events:
                saved_gk = bb_event_to_game_key(sub_bb_events[ticker]) or ""
            cons_bb_event = cons.get("bb_event") if isinstance(cons, dict) else None
            cons_gk = bb_event_to_game_key(str(cons_bb_event)) if cons_bb_event else None
            if not saved_gk or not cons_gk or cons_gk != saved_gk:
                return None, False, False, False, "leg_event_mismatch", True

            qualifying = [
                b for b in cons["books"]
                if 0.0 <= (now - float(b["ts_a"])) <= max_age + 1e-9
                and 0.0 <= (now - float(b["ts_b"])) <= max_age + 1e-9
            ]
            if len(qualifying) < self.s2_cfg.min_books_per_leg:
                return None, False, False, False, "leg_insufficient_books", False
            cur_p_yes = float(statistics.median(float(b["fair"]) for b in qualifying))
            freshest_ts = float(max(max(float(b["ts_a"]), float(b["ts_b"])) for b in qualifying))
            if (now - freshest_ts) > self.s2_cfg.last_look_window_s + 1e-9:
                return None, False, game_ok, False, "leg_stale_at_confirm", False

            sub_info = sub_probs.get(ticker)
            if sub_info is None:
                return None, False, game_ok, False, "leg_missing_submission", False
            side, sub_p_yes = sub_info
            sub_sel = sub_p_yes if side == "yes" else (1.0 - sub_p_yes)
            cur_sel = cur_p_yes if side == "yes" else (1.0 - cur_p_yes)
            if (cur_sel - sub_sel) > adverse_thresh + 1e-9:
                return None, True, game_ok, True, "leg_adverse_move", True

            stubs.append(cand.LegInput(
                ticker=ticker,
                side=spec_side,
                sport="nba",
                game_key=game_key,
                p_cons_yes=cur_p_yes,
                source_ts=freshest_ts,
                game_start_ts=0.0,
            ))
            leg_books.append(qualifying)

        fair_now = cand.consensus_no_fair(stubs)
        if check_markets:
            leg_markets_ok, mkt_reason = self._check_leg_markets_s2(
                [ticker for ticker, _, _ in specs], now
            )
            if not leg_markets_ok:
                return fair_now, True, game_ok, False, mkt_reason, False
            final_wall = max(now, float(self._clock()))
            # Final-set recompute (R3 contained item): age revalidation may
            # drop books, so the median, the adverse-move check, and the
            # basket fair are all recomputed from the FINAL qualifying set,
            # never carried over from the initial set.
            final_stubs: list[cand.LegInput] = []
            for (ticker, spec_side, game_key), qual in zip(specs, leg_books):
                final_qual = [
                    b for b in qual
                    if 0.0 <= (final_wall - float(b["ts_a"])) <= max_age + 1e-9
                    and 0.0 <= (final_wall - float(b["ts_b"])) <= max_age + 1e-9
                ]
                if len(final_qual) < self.s2_cfg.min_books_per_leg:
                    return fair_now, False, game_ok, False, "leg_insufficient_books", True
                final_freshest = float(
                    max(max(float(b["ts_a"]), float(b["ts_b"])) for b in final_qual)
                )
                if (final_wall - final_freshest) > self.s2_cfg.last_look_window_s + 1e-9:
                    return fair_now, False, game_ok, False, "leg_stale_at_confirm", True
                final_p_yes = float(statistics.median(float(b["fair"]) for b in final_qual))
                sub_info = sub_probs.get(ticker)
                if sub_info is None:
                    return fair_now, False, game_ok, False, "leg_missing_submission", True
                side, sub_p_yes = sub_info
                sub_sel = sub_p_yes if side == "yes" else (1.0 - sub_p_yes)
                cur_sel = final_p_yes if side == "yes" else (1.0 - final_p_yes)
                if (cur_sel - sub_sel) > adverse_thresh + 1e-9:
                    return fair_now, True, game_ok, True, "leg_adverse_move", True
                final_stubs.append(cand.LegInput(
                    ticker=ticker,
                    side=spec_side,
                    sport="nba",
                    game_key=game_key,
                    p_cons_yes=final_p_yes,
                    source_ts=final_freshest,
                    game_start_ts=0.0,
                ))
            fair_now = cand.consensus_no_fair(final_stubs)
        return fair_now, True, game_ok, False, None, True

    def on_quote_accepted(
        self,
        msg: dict,
        received_ts: float | None = None,
        receipt_mono: float | None = None,
    ) -> str:
        if receipt_mono is None and isinstance(msg, dict):
            rm = msg.get("_s2_receipt_mono")
            if rm is not None:
                receipt_mono = float(rm)
        venue_quote_id = str(msg.get("quote_id") or msg.get("id") or "")
        q = self._resolve_quote_by_venue_id(venue_quote_id)
        if q is None:
            return "IGNORED"
        accepted_side = str(msg.get("accepted_side") or msg.get("side") or "").lower()
        self._accepted_side[q["quote_id"]] = accepted_side
        last_look_wall = float(self._clock())

        fair_now, inputs_fresh, game_ok, adverse_move, dec_reason, leg_markets_ok = (
            self._basket_state_for_rfq_s2(q["rfq_id"], last_look_wall, check_markets=True)
        )
        cur_now = float(self._clock())
        res = self.engine.on_quote_accepted(
            q["quote_id"],
            accepted_side,
            fair_now,
            inputs_fresh,
            game_ok,
            now=cur_now,
            receipt_mono=receipt_mono,
            adverse_move=adverse_move,
            decline_reason=dec_reason,
            leg_markets_ok=leg_markets_ok,
        )
        self._check_429()
        return res

    def fair_update_sweep(self, now: float | None = None) -> int:
        """Push S2 qualified tape consensus fair updates to resting quotes."""
        cur_now = float(self._clock()) if now is None else float(now)
        updates = 0
        for q in self.journal.quotes_in(_RESTING_STATES):
            rfq_id = str(q["rfq_id"])
            fair_now, _fresh, _game_ok, _adv, _reason, _mkts_ok = self._basket_state_for_rfq_s2(
                rfq_id, cur_now, check_markets=False
            )
            if fair_now is None:
                continue
            last = self._last_fair_pushed.get(rfq_id)
            if last is None or abs(fair_now - last) > 1e-12:
                self._last_fair_pushed[rfq_id] = fair_now
                self.engine.on_fair_update(rfq_id, fair_now, now=cur_now)
                self._check_429()
                updates += 1
        return updates

    def cancel_resting_on_stop(self, reason: str, now: float | None = None) -> int:
        """Cancel all resting S2 quotes when a stop/halt trips."""
        return self.engine.cancel_resting_on_stop(reason, now=now)

    def record_operating_day_if_eligible(self, now: float | None = None) -> str | None:
        """Record the ET day as an armed quoting-eligible operating day in the journal."""
        cur_now = float(self._clock()) if now is None else float(now)
        if not self.engine.armed:
            return None
        if (
            self.journal.killed
            or self.engine.integrity_halted
            or self.engine.ledger.envelope_halted
            or cur_now >= self.s2_cfg.quotes_stop_ts
        ):
            return None
        day_str = datetime.fromtimestamp(cur_now, cand.ET).date().isoformat()
        if day_str in self._recorded_operating_days:
            return day_str
        if getattr(self.journal, "async_events", False):
            self.journal.flush_events()
        with self.journal._lock:
            existing = self.journal._c.execute(
                "SELECT 1 FROM events WHERE kind = 's2_operating_day' AND ref = ? LIMIT 1",
                (day_str,),
            ).fetchone()
        if existing is None:
            self.journal.event("s2_operating_day", day_str, {"day": day_str}, cur_now)
        self._recorded_operating_days.add(day_str)
        return day_str

    def settlement_sweep(self, now: float | None = None) -> int:
        """Poll venue settlements, settle & cash-reconcile journal positions, and wire into engine.on_settlement."""
        cur_now = float(self._clock()) if now is None else float(now)
        synced = 0

        # 1. Sync any journal-settled positions not yet settled in S2RiskLedger
        for p in self.journal.positions(state="settled"):
            pos_id = str(p["position_id"])
            l_pos = self.engine.ledger.get_position_row(pos_id)
            if (l_pos is None or l_pos.get("state") != "settled") and p.get("cashflow") is not None:
                if l_pos is None:
                    q_row = self.journal.get_quote(str(p["quote_id"]))
                    if q_row is not None:
                        self.engine._book_into_ledger_safe(
                            position_id=pos_id,
                            quote_row=q_row,
                            quantity=float(p["quantity"]),
                            price=float(p["price"]),
                            fee_actual=p["fee_actual"],
                            now=cur_now,
                        )
                self.engine.on_settlement(
                    position_id=pos_id,
                    outcome=str(p.get("outcome") or "unresolved"),
                    cashflow=float(p["cashflow"]),
                    now=cur_now,
                )
                synced += 1

        open_positions = self.journal.positions(state="open")
        if not open_positions:
            return synced

        # 2. Poll authoritative venue settlements through read-budget backoff (R1: never raise RateLimitStop)
        reader = self._venue_reader()
        getter = None
        if reader is not None and hasattr(reader, "get_settlements") and callable(reader.get_settlements):
            getter = reader.get_settlements
        elif self.client is not None and hasattr(self.client, "get_settlements") and callable(self.client.get_settlements):
            getter = self.client.get_settlements
        elif self.transport is not None and hasattr(self.transport, "get_settlements") and callable(self.transport.get_settlements):
            getter = self.transport.get_settlements
        if getter is None:
            return synced

        self._mark_rest_call(cur_now)
        try:
            settlements = getter() or []
        except KalshiAPIError as exc:
            if is_hard_auth_error(exc):
                self.engine.kill(f"terminal_auth_{exc.status}", now=cur_now)
                return synced
            self._log(
                "warning",
                "settlement_poll_degraded",
                status=exc.status,
                error_type=type(exc).__name__,
            )
            return synced
        except Exception as exc:  # noqa: BLE001
            self._log("warning", "settlement_poll_error", error_type=type(exc).__name__)
            return synced

        results_by_ticker: dict[str, str] = {}
        direct_by_pos: dict[str, dict] = {}
        for row in settlements:
            if not isinstance(row, dict):
                continue
            if row.get("position_id") and row.get("outcome") in ("yes_win", "no_win") and row.get("cashflow") is not None:
                direct_by_pos[str(row["position_id"])] = row
            tk = row.get("ticker")
            m_res = str(row.get("market_result") or "").lower()
            if tk and m_res in ("yes", "no"):
                results_by_ticker[str(tk)] = m_res

        for p in open_positions:
            pos_id = str(p["position_id"])
            if pos_id in direct_by_pos:
                row = direct_by_pos[pos_id]
                outcome = str(row["outcome"])
                cf = float(row["cashflow"])
                self.journal.settle_position(pos_id, outcome, cf, cur_now)
                settlement.reconcile_position(self.journal, pos_id, cur_now)
                self.engine.on_settlement(position_id=pos_id, outcome=outcome, cashflow=cf, now=cur_now)
                synced += 1
                continue

            if p.get("fee_actual") is None:
                continue

            q = self.journal.get_quote(str(p["quote_id"]))
            if q is None:
                continue
            rfq_id = str(q["rfq_id"])
            dec = self.journal.decision_for_rfq(rfq_id)
            dec_legs = (dec or {}).get("legs") or []

            settled_outcome: str | None = None
            if dec_legs:
                leg_tickers = [str(l["ticker"]) for l in dec_legs]
                leg_outcomes: dict[str, bool | None] = {}
                for leg in dec_legs:
                    lt = str(leg["ticker"])
                    ls = str(leg["side"]).lower()
                    res = results_by_ticker.get(lt)
                    if res in ("yes", "no"):
                        leg_outcomes[lt] = (res == ls)
                    else:
                        leg_outcomes[lt] = None
                out = settlement.reconstruct_and_settle(
                    self.journal, pos_id, leg_outcomes, leg_tickers, cur_now
                )
                if out in ("yes_win", "no_win"):
                    settled_outcome = out

            if settled_outcome is None:
                cached = self.rfq_cache.get(rfq_id) or {}
                mkt_tk = str(cached.get("market_ticker") or "")
                if mkt_tk and mkt_tk in results_by_ticker:
                    yes_wins = results_by_ticker[mkt_tk] == "yes"
                    cf = settlement.cashflow_for(
                        float(p["price"]), float(p["quantity"]), float(p["fee_actual"]), yes_wins
                    )
                    settled_outcome = "yes_win" if yes_wins else "no_win"
                    self.journal.settle_position(pos_id, settled_outcome, cf, cur_now)

            if settled_outcome in ("yes_win", "no_win"):
                settlement.reconcile_position(self.journal, pos_id, cur_now)
                settled_p = self.journal.get_position(pos_id)
                if settled_p is not None and settled_p.get("cashflow") is not None:
                    self.engine.on_settlement(
                        position_id=pos_id,
                        outcome=settled_outcome,
                        cashflow=float(settled_p["cashflow"]),
                        now=cur_now,
                    )
                    synced += 1

        return synced

    # ---- execution sync & CLV sweep -------------------------------------------------
    def _sync_clv_fills(self) -> None:
        if self.clv_store is None:
            return
        for p in self.journal.positions():
            q = self.journal.get_quote(p["quote_id"])
            if q is not None:
                self.clv_store.mark_filled(q["rfq_id"])

    def deliver_execution(self, quote_row: dict, fields: tuple, now: float, source: str) -> str:
        res = super().deliver_execution(quote_row, fields, now, source)
        self._sync_clv_fills()
        return res

    def clv_sweep(self, now: float | None = None) -> int:
        """Reconcile CLV prints against journal, capture event-keyed pregame closes,
        and evaluate the S2 adverse-selection auto-halt.
        """
        if self.clv_store is None:
            return 0
        cur_now = float(self._clock()) if now is None else float(now)

        # Backfill any missing prints from journal quotes before validating
        for q in self.journal.quotes_in(_CLV_RECONCILE_STATES):
            rfq_id = str(q["rfq_id"])
            if self.clv_store.get_print(rfq_id) is not None:
                continue
            dec_row = self.journal.decision_for_rfq(rfq_id)
            dec_legs = (dec_row or {}).get("legs") or []
            if dec_row is None or not dec_legs:
                self.clv_store.record_print(
                    rfq_id=rfq_id,
                    quote_id=q["quote_id"],
                    band=q["band"],
                    quote_price=float(q["price"]),
                    fair_no=q.get("fair_at_submission"),
                    ts=float(q["created_ts"]),
                    legs=[],
                    state=PRINT_UNRECONCILED,
                )
            else:
                clv_legs = []
                for leg in dec_legs:
                    side = str(leg["side"]).lower()
                    p_yes = float(leg["p_cons_yes"])
                    p_quote = p_yes if side == "yes" else (1.0 - p_yes)
                    clv_legs.append({
                        "ticker": leg["ticker"],
                        "side": side,
                        "game_key": leg["game_key"],
                        "event_id": normalize_event_id(leg["game_key"]),
                        "start_ts": float(leg["game_start_ts"]),
                        "p_quote": p_quote,
                    })
                self.clv_store.record_print(
                    rfq_id=rfq_id,
                    quote_id=q["quote_id"],
                    band=q["band"],
                    quote_price=float(q["price"]),
                    fair_no=dec_row.get("fair_no"),
                    ts=float(dec_row["ts"]),
                    legs=clv_legs,
                    state=PRINT_UNRECONCILED,
                )

        self.clv_store.reconcile_with_journal(self.journal, now=cur_now)
        self._sync_clv_fills()

        snap = self._espn_state()
        legs_closed = 0
        for leg in self.clv_store.open_print_legs():
            if leg.get("close_status") is not None:
                continue
            rfq_id = leg["rfq_id"]
            leg_seq = int(leg["leg_seq"])
            ticker = leg["ticker"]
            side = str(leg["side"]).lower()
            game_key = leg["game_key"]
            event_id = leg.get("event_id") or normalize_event_id(game_key)
            start_ts = float(leg["start_ts"])
            game = _espn_game_state(snap, game_key)
            started = (game is not None and str(game.state).lower() != "pre") or cur_now >= start_ts

            if not started:
                q_obs = self._qualify_constituents(ticker, cur_now)
                if q_obs is not None:
                    obs_event = normalize_event_id(q_obs["bb_event"])
                    if obs_event == event_id:
                        p_yes = float(q_obs["p_cons_yes"])
                        p_sel = p_yes if side == "yes" else (1.0 - p_yes)
                        self.clv_store.record_close_observation(
                            event_id,
                            ticker,
                            side,
                            p_sel,
                            capture_ts=cur_now,
                            conservative_ts=float(q_obs["conservative_ts"]),
                            newest_ts=float(q_obs["newest_ts"]),
                            n_books=int(q_obs["n_books"]),
                        )
                continue

            obs = self.clv_store.get_close_observation(
                event_id,
                ticker,
                side,
                start_ts=start_ts,
                max_age_s=CLOSE_MAX_AGE_S,
                min_books=self.s2_cfg.min_books_per_leg,
            )
            if obs is None:
                self.clv_store.record_missing_close(rfq_id, leg_seq, cur_now)
                legs_closed += 1
            else:
                self.clv_store.record_leg_close(
                    rfq_id,
                    leg_seq,
                    float(obs["p_selected"]),
                    closed_ts=cur_now,
                    close_capture_ts=float(obs["capture_ts"]),
                    close_obs_ts=float(obs["conservative_ts"]),
                )
                legs_closed += 1

        if self.clv_store.has_incomplete_filled_past_deadline(cur_now, CLOSE_DEADLINE_S):
            self._clv_close_incomplete = True

        with self.journal._lock:
            n_positions = int(self.journal._c.execute("SELECT COUNT(*) FROM positions").fetchone()[0])
        halt_eval = self.clv_store.evaluate_auto_halt(
            min_fills=self.s2_cfg.clv_halt_min_fills,
            threshold_cents=self.s2_cfg.clv_halt_mean_c,
            accumulated_fills=n_positions,
        )
        if halt_eval["tripped"]:
            reason_str = str(halt_eval["reason"])
            if halt_eval.get("integrity_halt") or "integrity" in reason_str.lower():
                if not self._clv_halt_tripped:
                    self._clv_halt_tripped = True
                    self._clv_halt_reason = halt_eval["reason"]
                    payload = dict(halt_eval)
                    payload["action"] = "integrity_halt"
                    self.journal.event("s2_clv_auto_halt", None, payload, cur_now)
                    self.engine.trip_integrity_halt(reason_str, now=cur_now)
            else:
                # Luc Dec 30, 2026: adverse-selection CLV rule is advisory only;
                # Neon hard-stop list is exhaustive (no ledger trip, alert, cancel, or kill).
                if not self._clv_advisory_tripped:
                    self._clv_advisory_tripped = True
                    payload = dict(halt_eval)
                    payload["action"] = "advisory_no_halt"
                    self.journal.event("s2_clv_auto_halt", None, payload, cur_now)
        else:
            self._clv_advisory_tripped = False

        return legs_closed

    def kill_recovery_sweep(self, now: float | None = None) -> dict:
        cur_now = float(self._clock()) if now is None else float(now)
        if not self.journal.killed:
            return {
                "ts": round(cur_now, 4),
                "killed": False,
                "reason": None,
                "unresolved_count": 0,
                "unresolved_exposure": 0.0,
                "all_terminal": True,
            }
        return self.engine.recovery_sweep(now=cur_now)

    def periodic_recovery_sweep(self, now: float | None = None) -> dict:
        """Run bounded cross-store recovery whenever killed or unresolved reserved states exist."""
        cur_now = float(self._clock()) if now is None else float(now)
        if self.journal.killed:
            res = self.engine.recovery_sweep(now=cur_now)
            self._check_429()
            return res
        has_reserved = bool(
            self.journal.quotes_in(QUOTE_RESERVED_STATES)
            or self.engine.ledger.reserved_quotes()
        )
        if not has_reserved:
            self._maybe_resume_sends(cur_now)
            return {
                "ts": round(cur_now, 4),
                "killed": False,
                "reason": None,
                "unresolved_count": 0,
                "unresolved_exposure": 0.0,
                "all_terminal": True,
            }
        res = self.engine.recovery_protocol(now=cur_now)
        self._check_429()
        self._maybe_resume_sends(cur_now)
        return res

    def _maybe_resume_sends(self, cur_now: float) -> None:
        """Clear a sends pause once nothing remains unresolved (mirrors S1).

        `S2Engine.process_rfq` sets the journal `sends_paused` meta on an
        uncertain send or an ack slower than the budget, and holds every
        later quote at INTENT until the meta clears. S1's recovery
        coordinator calls `engine.resume_sends` when its unresolved count
        reaches zero; S2 called it nowhere, so the first slow ack or
        uncertain send would have paused S2's sends permanently while
        decisions kept flowing (gate-integrity audit, Dec 26, 2026; the
        test suite worked around the gap by clearing the meta by hand).
        Resume only when no quote remains in a reserved state in either
        store; `resume_sends` itself also refuses while any
        Q_SEND_UNCERTAIN remains.
        """
        if self.journal.meta_get("sends_paused") is None:
            return
        if self.journal.quotes_in(QUOTE_RESERVED_STATES):
            return
        if self.engine.ledger.reserved_quotes():
            return
        self.engine.resume_sends(now=cur_now)

    def reconcile_rest(self, now: float | None = None, *, ws_connects: int = 0) -> None:
        """R1/R5: Poll quotes list ONLY while quotes are open or a reconcile is pending.

        Routes reads through read-budget backoff; never raises RateLimitStop.
        """
        cur_now = float(self._clock()) if now is None else float(now)
        local_active = self.journal.quotes_in(_RESTING_STATES + (Q_CANCEL_PENDING,))
        if not local_active and not self._reconcile_pending:
            self._log("info", "ws_health", ws_connects=ws_connects, local_active=0)
            return
        reader = self._venue_reader()
        has_surface = (
            (reader is not None and hasattr(reader, "get_quotes") and callable(reader.get_quotes))
            or (self.client is not None and hasattr(self.client, "get_quotes"))
        )
        if not has_surface:
            self._log("info", "ws_health", ws_connects=ws_connects)
            return
        self._mark_rest_call(cur_now)
        try:
            if reader is not None and hasattr(reader, "get_quotes") and callable(reader.get_quotes):
                open_quotes = reader.get_quotes(status="open") or []
            else:
                open_quotes = self.client.get_quotes(status="open") or []
        except KalshiAPIError as exc:
            if is_hard_auth_error(exc):
                self.engine.kill(f"terminal_auth_{exc.status}", now=cur_now)
                return
            self._log("warning", "reconcile_degraded", status=exc.status, ws_connects=ws_connects)
            return
        except Exception as exc:  # noqa: BLE001
            self._log("warning", "reconcile_error", error_type=type(exc).__name__, ws_connects=ws_connects)
            return

        self._reconcile_pending = False
        open_ids = {
            str(item.get("id") or item.get("quote_id") or "")
            for item in open_quotes
            if isinstance(item, dict)
        }
        missing = [q for q in local_active if q.get("venue_quote_id") and q["venue_quote_id"] not in open_ids]
        self._log("info", "ws_health", ws_connects=ws_connects, local_active=len(local_active), missing_open=len(missing))
        if not missing:
            return

        closed_by_id: dict[str, tuple[str, dict]] = {}
        for status in ("executed", "cancelled", "expired"):
            try:
                if reader is not None and hasattr(reader, "get_quotes") and callable(reader.get_quotes):
                    rows = reader.get_quotes(status=status) or []
                else:
                    rows = self.client.get_quotes(status=status) or []
            except KalshiAPIError as exc:
                if is_hard_auth_error(exc):
                    self.engine.kill(f"terminal_auth_{exc.status}", now=cur_now)
                    return
                self._log("warning", "reconcile_status_unavailable", status=status, code=exc.status)
                continue
            except Exception as exc:  # noqa: BLE001
                self._log("warning", "reconcile_status_unavailable", status=status, error_type=type(exc).__name__)
                continue
            for row in rows:
                if isinstance(row, dict):
                    vid = str(row.get("id") or row.get("quote_id") or "")
                    if vid:
                        closed_by_id[vid] = (status, row)

        for q in missing:
            vid = q["venue_quote_id"]
            hit = closed_by_id.get(vid)
            if hit is None:
                self._log("warning", "reconcile_ambiguous", rfq_id=q["rfq_id"], local_state=q["state"])
                continue
            status, row = hit
            if status == "cancelled" and q["state"] == Q_CANCEL_PENDING:
                self.engine.on_cancel_ack(q["quote_id"], now=cur_now)
            elif status == "expired":
                self.engine.on_rfq_deleted(q["rfq_id"], now=cur_now)
            elif status == "executed":
                fields = extract_execution_fields(
                    row, q, self._accepted_side.get(q["quote_id"])
                )
                self.deliver_execution(q, fields, cur_now, source="rest")
            else:
                self._log("warning", "reconcile_ambiguous", rfq_id=q["rfq_id"], local_state=q["state"], venue_status=status)

    def fee_reconcile_sweep(self, now: float | None = None) -> int:
        """R1: Fee-reconciliation sweep routed through read-budget backoff; never raises RateLimitStop."""
        if self.fee_reconciler is None or not self.fee_reconciler.paused:
            return 0
        cur_now = float(self._clock()) if now is None else float(now)
        cache_loaded = False
        load_error: Exception | None = None
        rows_by_vid: dict[str, dict] = {}
        reader = self._venue_reader()

        def _load_executed() -> dict[str, dict]:
            nonlocal cache_loaded, load_error
            if cache_loaded:
                if load_error is not None:
                    raise load_error
                return rows_by_vid
            cache_loaded = True
            if reader is not None and hasattr(reader, "get_quotes") and callable(reader.get_quotes):
                getter = lambda: reader.get_quotes(status="executed") or []
            elif self.client is not None and hasattr(self.client, "get_quotes"):
                getter = lambda: self.client.get_quotes(status="executed") or []
            else:
                return rows_by_vid
            self._mark_rest_call(cur_now)
            try:
                rows = getter()
            except KalshiAPIError as exc:
                if is_hard_auth_error(exc):
                    self.engine.kill(f"terminal_auth_{exc.status}", now=cur_now)
                else:
                    self._log("warning", "fee_reconcile_degraded", status=exc.status)
                load_error = exc
                raise
            except Exception as exc:  # noqa: BLE001
                load_error = exc
                raise
            for row in rows:
                if isinstance(row, dict):
                    vid = str(row.get("id") or row.get("quote_id") or "")
                    if vid:
                        rows_by_vid[vid] = row
            return rows_by_vid

        def _fetch_fields(venue_quote_id: str | None):
            if not venue_quote_id:
                return None
            by_vid = _load_executed()
            row = by_vid.get(venue_quote_id)
            if row is None:
                return None
            q_row = self._resolve_quote_by_venue_id(venue_quote_id)
            if q_row is None:
                return None
            _vid, side, price, quantity, fee_actual = extract_execution_fields(
                row, q_row, self._accepted_side.get(q_row["quote_id"])
            )
            return (side, price, quantity, fee_actual)

        resolved = self.fee_reconciler.sweep(cur_now, _fetch_fields)
        for entry, outcome, fee in resolved:
            quote_id = entry["quote_id"]
            attempts_n = len(entry["attempts"])
            if outcome == "reconciled":
                delay_sec = max(0.0, cur_now - entry["received_ts"])
                self.journal.event(
                    "fee_reconciled",
                    quote_id,
                    {"fee_actual": fee, "delay_sec": delay_sec, "attempts": attempts_n},
                    cur_now,
                )
                res = self.engine.on_execution(
                    quote_id, entry["venue_execution_id"], entry["side"],
                    entry["price"], entry["quantity"], fee, now=cur_now,
                )
                if res.startswith("pos:"):
                    self.counters["executions"] += 1
            else:
                self.journal.event(
                    "fee_reconciliation_failed",
                    quote_id,
                    {"outcome": outcome, "attempts": attempts_n},
                    cur_now,
                )
                self.engine.on_execution(
                    quote_id, entry["venue_execution_id"], entry["side"],
                    entry["price"], entry["quantity"], None, now=cur_now,
                )
            if self.journal.killed:
                self.fee_reconciler.clear()
        return len(resolved)

    def status_payload(self, now: float | None = None, *, ws_connects: int = 0) -> dict:
        cur_now = float(self._clock()) if now is None else float(now)
        outage = self.outage_tracker.snapshot()
        state = (
            "KILLED"
            if self.journal.killed
            else (STATE_PARKED_READ_OUTAGE if outage["parked"] else "RUNNING")
        )
        return {
            "ts": round(cur_now, 4),
            "arm": "ops226_s2",
            "state": state,
            "candidate_id": self.s2_cfg.candidate_id,
            "probe_pending": bool(PROBE_PENDING),
            "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
            "probe_confirmed_markers": sorted(PROBE_CONFIRMED_MARKERS.keys()),
            "known_unknowns": sorted(KNOWN_UNKNOWN_MARKERS.keys()),
            "independent_cancellation_watchdog": INDEPENDENT_CANCELLATION_WATCHDOG_NOTE,
            "armed": bool(self.engine.armed),
            "ws_connects": ws_connects,
            "decisions_total": self.journal.count_decisions(),
            "quotes_sent": self.counters["quotes_sent"],
            "executions": self.counters["executions"],
            "rfqs_seen": self.counters["rfqs_seen"],
            "ledger": self.engine.ledger.snapshot(now=cur_now),
            "clv": self.clv_store.summary() if self.clv_store is not None else None,
            "clv_halt_tripped": self._clv_halt_tripped,
            "clv_halt_reason": self._clv_halt_reason,
            "clv_advisory_tripped": self._clv_advisory_tripped,
            "integrity_halted": self.engine.integrity_halted,
            "parked_read_outage": bool(outage["parked"]),
            "parked_since_ts": outage["parked_since_ts"],
            "read_outage_alert": bool(outage["alert_emitted"]),
            "clean_probe_rounds": int(outage["clean_probe_rounds"]),
            "sends_paused": self.journal.meta_get("sends_paused"),
            "killed": self.journal.killed,
            "kill_reason": self.journal.kill_reason,
            "tape_reader": (
                self.tape.health(cur_now)
                if callable(getattr(self.tape, "health", None))
                else None
            ),
        }


def shutdown_cleanup(
    runner: S2Runner,
    *,
    stream=None,
    espn=None,
    funnel=None,
    clv_store=None,
    prefilter=None,
    metrics=None,
    ev_queue=None,
    logger=None,
    clock: Callable[[], float] = time.time,
    close_stores: bool = True,
) -> dict:
    """Cancel all resting quotes, attempt final reconciliation, and cleanly close S2 stores."""
    end_now = float(clock())
    cancelled = 0
    try:
        cancelled = runner.cancel_all_resting("runner_shutdown", now=end_now)
        runner._log("info", "shutdown_cancel_sweep", cancelled=cancelled)
    except Exception as exc:  # noqa: BLE001
        runner._log(
            "error", "shutdown_cancel_error",
            error_type=type(exc).__name__, detail=str(exc)[:200],
        )

    try:
        runner.reconcile_rest(end_now)
    except Exception as exc:  # noqa: BLE001
        runner._log("warning", "shutdown_reconcile_error", error_type=type(exc).__name__)

    try:
        runner.engine.recovery_protocol(end_now)
    except Exception as exc:  # noqa: BLE001
        runner._log("warning", "shutdown_recovery_error", error_type=type(exc).__name__)

    if stream is not None:
        try:
            stream.stop()
        except Exception:  # noqa: BLE001
            pass
    if espn is not None:
        try:
            espn.stop()
        except Exception:  # noqa: BLE001
            pass

    if prefilter is not None and funnel is not None and runner._funnel_enabled:
        flush_prefilter_minutes(
            prefilter, funnel, now=end_now, include_partial=True, log_fn=runner._log,
        )
    if metrics is not None and prefilter is not None and funnel is not None and runner._funnel_enabled:
        adm_counts = prefilter.drain_admission_counts(before_minute=None)
        for m_ts, counts in sorted(adm_counts.items()):
            metrics.record_admission_counts(m_ts, counts)
        if ev_queue is not None:
            cur_shed = getattr(ev_queue, "expired_shed", 0)
            if cur_shed > 0:
                metrics.record_expired(cur_shed)
        for m_ts, payload in sorted(metrics.drain_minutes(before_minute=None).items()):
            funnel.record_metrics(m_ts, payload)
    runner.flush_funnel()

    stop_day = datetime.fromtimestamp(end_now, cand.ET).date().isoformat()
    try:
        runner.journal.event(
            "s2_runner_stop",
            stop_day,
            {"day": stop_day, "armed": bool(runner.engine.armed), "cancelled": cancelled},
            end_now,
        )
    except Exception as exc:  # noqa: BLE001
        runner._log("warning", "shutdown_stop_event_error", error_type=type(exc).__name__)

    if close_stores:
        if funnel is not None:
            try:
                funnel.close()
            except Exception:  # noqa: BLE001
                pass
        if clv_store is not None:
            try:
                clv_store.close()
            except Exception:  # noqa: BLE001
                pass
        tape_obj = getattr(runner, "tape", None)
        stop_tape = getattr(tape_obj, "stop", None)
        if callable(stop_tape):
            try:
                stop_tape()
            except Exception:  # noqa: BLE001
                pass
        runner.engine.ledger.close()
        runner.journal.close()
        if logger is not None:
            logger.close()

    return {"cancelled": cancelled, "ts": round(end_now, 4)}


_DROP_REASON_EVENTS = {
    "STALE_AT_INTAKE": "stale_at_intake",
    "RFQ_DELETED_EVICTED": "rfq_deleted_evicted",
}


def _record_stale_drops(
    funnel,
    records: list[dict],
    *,
    bound_s: float,
    log_fn,
) -> int:
    """Record queue freshness-shed and deleted-evicted RFQs to the funnel and log summaries."""
    if not records:
        return 0
    stats_by_reason: dict[str, dict] = {}
    for rec in records:
        reason = str(rec.get("reason") or "STALE_AT_INTAKE")
        venue_age_s = float(rec["venue_age_s"] if "venue_age_s" in rec else rec["age_s"])
        queue_wait_s = float(rec.get("queue_wait_s", 0.0))
        created_ts = rec.get("created_ts")
        drop_stage = str(rec.get("drop_stage") or "queue")
        basis = str(rec.get("basis") or "receipt_fallback")

        st = stats_by_reason.get(reason)
        if st is None:
            st = {
                "dropped": 0,
                "funnel_recorded": 0,
                "max_venue_age_s": None,
                "max_queue_wait_s": None,
            }
            stats_by_reason[reason] = st
        st["dropped"] += 1
        st["max_venue_age_s"] = (
            venue_age_s if st["max_venue_age_s"] is None else max(st["max_venue_age_s"], venue_age_s)
        )
        st["max_queue_wait_s"] = (
            queue_wait_s if st["max_queue_wait_s"] is None else max(st["max_queue_wait_s"], queue_wait_s)
        )

        rfq_id = str(rec.get("rfq_id") or "")
        if funnel is not None and rfq_id:
            receipt_ts = rec["receipt_ts"]
            sampled = bool(rec.get("sampled"))
            funnel.record_rfq({
                "rfq_id": rfq_id,
                "first_seen_ts": receipt_ts,
                "received_ts": receipt_ts,
                "audit_sample": 1 if sampled else 0,
            })
            funnel.update_decision(rfq_id, {
                "decision_action": "ABSTAIN",
                "decision_reason": reason,
                "decision_latency_ms": queue_wait_s * 1000.0,
                "eligibility_json": json.dumps([{
                    "check": "intake_freshness",
                    "result": reason.lower(),
                    "venue_age_s": round(venue_age_s, 3),
                    "queue_wait_s": round(queue_wait_s, 3),
                    "created_ts": created_ts,
                    "bound_s": bound_s,
                    "drop_stage": drop_stage,
                    "basis": basis,
                }]),
            })
            st["funnel_recorded"] += 1
    for reason, st in stats_by_reason.items():
        log_fn(
            "info",
            _DROP_REASON_EVENTS.get(reason, reason.lower()),
            dropped=st["dropped"],
            funnel_recorded=st["funnel_recorded"],
            max_venue_age_s=st["max_venue_age_s"],
            max_queue_wait_s=st["max_queue_wait_s"],
            bound_s=bound_s,
        )
    return len(records)


class _LivenessWatchdog:
    """In-process progress watchdog for the S2 main loop (stall fix, 2026-12-31).

    Traced failure (2026-12-31 00:30:25Z): after repeated venue 1011
    keepalive timeouts the main loop wedged -- journal, funnel, status file
    and spend journal all froze while the process kept burning ~63% CPU --
    so systemd's Restart=on-failure never fired and the arm sat dead until
    a human noticed. run_s2_loop calls progress() at the end of every
    iteration; if no iteration completes within bound_s, this watchdog
    forces exit code 1 via os._exit (a wedged loop cannot be trusted to
    unwind) so systemd restarts the runner. A best-effort journal event is
    attempted on a side thread with a bounded 2 s join; the stderr line is
    the guaranteed record. External backstop: s2_service_guard.py restarts
    the service when the status heartbeat is provably stale, which covers
    the case where this thread itself is starved.
    """

    def __init__(
        self,
        *,
        bound_s: float,
        journal_event_fn: Callable[[], None] | None = None,
        exit_fn: Callable[[int], None] | None = None,
        mono_clock: Callable[[], float] = time.monotonic,
        check_interval_s: float | None = None,
    ) -> None:
        self._bound_s = float(bound_s)
        self._journal_event_fn = journal_event_fn
        self._exit_fn = exit_fn if exit_fn is not None else os._exit
        self._mono = mono_clock
        self._check_interval_s = (
            float(check_interval_s)
            if check_interval_s is not None
            else min(15.0, max(1.0, self._bound_s / 4.0))
        )
        self._last_progress = self._mono()
        self._stopped = threading.Event()
        self._thread: threading.Thread | None = None

    def progress(self) -> None:
        self._last_progress = self._mono()

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._run, name="s2-liveness-watchdog", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stopped.set()

    def _run(self) -> None:
        while not self._stopped.wait(self._check_interval_s):
            if self._mono() - self._last_progress > self._bound_s:
                self._trip()
                return

    def _trip(self) -> None:
        stalled_s = self._mono() - self._last_progress
        # Name the wedge before exiting (stall diagnosis lane, 2026-12-31):
        # dump every thread's stack to stderr (runner_error.log) so a
        # future freeze is attributable to a function and line instead of
        # being inferred from I/O evidence. Best-effort only; the exit
        # below must not depend on it.
        try:
            faulthandler.dump_traceback(file=sys.stderr)
        except Exception:  # noqa: BLE001
            pass
        if self._journal_event_fn is not None:
            t = threading.Thread(target=self._journal_event_fn, daemon=True)
            t.start()
            t.join(timeout=2.0)
        print(
            "s2_liveness_watchdog_exit "
            f"bound_s={self._bound_s} stalled_s={stalled_s:.1f} "
            "exiting 1 for systemd restart",
            file=sys.stderr,
            flush=True,
        )
        self._exit_fn(1)


def run_s2_loop(
    runner: S2Runner,
    *,
    ev_queue=None,
    schedule_cache: GameScheduleCache | None = None,
    espn_snapshot: Callable[[], object] | None = None,
    prefilter=None,
    funnel=None,
    metrics: MetricsRecorder | None = None,
    stream=None,
    espn=None,
    clv_store=None,
    status_path: str | None = None,
    logger=None,
    stop_checker: Callable[[], bool] | None = None,
    clock: Callable[[], float] = time.time,
    max_iterations: int | None = None,
    poll_timeout_s: float = 0.02,
    close_stores_on_exit: bool = True,
    run_startup_recovery: bool = True,
    force_due_on_start: bool = False,
    liveness_bound_s: float | None = None,
    intake_sink=None,
    intake_drain=None,
) -> int:
    """Testable S2 main event + sweep loop with bounded intervals and shutdown cleanup."""
    now = float(clock())
    start_day = datetime.fromtimestamp(now, cand.ET).date().isoformat()
    runner.journal.event(
        "s2_runner_start",
        start_day,
        {"day": start_day, "armed": bool(runner.engine.armed)},
        now,
    )
    if run_startup_recovery:
        runner.engine.recovery_protocol(now)
    runner.reconcile_stranded_funnel_claims(now, before_ts=now)
    # R5: query GET /account/limits once at boot (read-only; never upgrades tier).
    runner.query_account_limits_at_boot(now)

    if force_due_on_start:
        next_tape = now
        next_sched_cache = now
        next_tick = now
        next_balance = now
        next_fair = now
        next_fee_reconcile = now
        next_reconcile = now
        next_settlement = now
        next_clv = now
        next_recovery = now
        next_funnel_flush = now
        next_status = now
        next_counters = now
    else:
        next_tape = now + TAPE_POLL_INTERVAL_S
        next_sched_cache = now + SCHED_CACHE_REFRESH_INTERVAL_S
        next_tick = now + ENGINE_TICK_INTERVAL_S
        next_balance = now + BALANCE_POLL_IDLE_S
        next_fair = now + FAIR_SWEEP_INTERVAL_S
        next_fee_reconcile = now + FEE_RECONCILE_INTERVAL_S
        next_reconcile = now + QUOTES_POLL_INTERVAL_S
        next_settlement = now + SETTLEMENT_POLL_INTERVAL_S
        next_clv = now + CLV_SWEEP_INTERVAL_S
        next_recovery = now + RECOVERY_SWEEP_INTERVAL_S
        next_funnel_flush = now + FUNNEL_FLUSH_INTERVAL_S
        next_status = now + STATUS_INTERVAL_S
        next_counters = now + COUNTER_LOG_INTERVAL_S

    funnel_flush_enabled = funnel is not None
    status_enabled = status_path is not None
    last_expired_shed = 0
    exit_code = 0
    iterations = 0

    def _drain_metrics(cur_now: float) -> None:
        nonlocal last_expired_shed
        if metrics is None:
            return
        if ev_queue is not None:
            cur_shed = getattr(ev_queue, "expired_shed", 0)
            delta = cur_shed - last_expired_shed
            last_expired_shed = cur_shed
            if delta > 0:
                metrics.record_expired(delta)
        before_minute = int(cur_now // 60) * 60
        if prefilter is not None and hasattr(prefilter, "drain_admission_counts"):
            adm_counts = prefilter.drain_admission_counts(before_minute=before_minute)
            for m_ts, counts in sorted(adm_counts.items()):
                metrics.record_admission_counts(m_ts, counts)
        if funnel_flush_enabled and runner._funnel_enabled and funnel is not None:
            for m_ts, payload in sorted(metrics.drain_minutes(before_minute=before_minute).items()):
                funnel.record_metrics(m_ts, payload)

    watchdog: _LivenessWatchdog | None = None
    if liveness_bound_s is not None:

        def _liveness_journal() -> None:
            runner.journal.event(
                "s2_liveness_watchdog_exit",
                start_day,
                {"bound_s": float(liveness_bound_s)},
                float(clock()),
            )

        watchdog = _LivenessWatchdog(
            bound_s=float(liveness_bound_s), journal_event_fn=_liveness_journal
        )
        watchdog.progress()
        watchdog.start()

    # Wedge fix (OPS-226): chunked funnel flushes beat the watchdog between
    # chunks so a large post-restart backlog cannot hold the main thread
    # past the liveness bound inside a single flush call.
    _flush_progress = watchdog.progress if watchdog is not None else None

    try:
        while True:
            if stop_checker is not None and stop_checker():
                break
            if max_iterations is not None and iterations >= max_iterations:
                break
            iterations += 1

            if ev_queue is not None:
                try:
                    item = ev_queue.get(timeout=poll_timeout_s)
                    typ, msg, recv_ts, meta = item
                    runner.handle_event(typ, msg, received_ts=recv_ts, admission=meta or None)
                    drained = 0
                    while drained < DRAIN_MAX_EVENTS and not (stop_checker is not None and stop_checker()):
                        try:
                            typ, msg, recv_ts, meta = ev_queue.get(timeout=0)
                        except queue.Empty:
                            break
                        runner.handle_event(typ, msg, received_ts=recv_ts, admission=meta or None)
                        drained += 1
                except queue.Empty:
                    pass

            if intake_sink is not None:
                if len(intake_sink):
                    runner.record_intake_outcomes(intake_sink, progress_fn=_flush_progress)
                runner.check_funnel_conservation(float(clock()))

            now = float(clock())
            ws_connects = int(getattr(stream, "connects", 0)) if stream is not None else 0
            runner.record_operating_day_if_eligible(now)
            runner.check_read_outage(now)

            if runner.outage_tracker.parked:
                if runner.outage_tracker.probe_due(now) and runner._rest_spacing_ok(now):
                    runner.run_outage_probe(now)
            else:
                allow_rest = (force_due_on_start and iterations == 1) or runner._rest_spacing_ok(now)
                if now >= next_tape:
                    if runner.tape is not None and hasattr(runner.tape, "poll"):
                        runner.tape.poll()
                    next_tape = now + TAPE_POLL_INTERVAL_S

                if now >= next_sched_cache:
                    if schedule_cache is not None and runner.tape is not None:
                        snap_val = espn_snapshot() if espn_snapshot is not None else runner._espn_state()
                        schedule_cache.update(build_schedule_mapping(runner.tape, snap_val))
                    next_sched_cache = now + SCHED_CACHE_REFRESH_INTERVAL_S

                if now >= next_tick:
                    runner.engine.tick(now)
                    runner._check_429()
                    next_tick = now + ENGINE_TICK_INTERVAL_S

                if now >= next_balance and allow_rest:
                    if runner.engine._has_balance_surface():
                        runner._mark_rest_call(now)
                        runner.engine.refresh_shard_balance(now)
                    next_balance = now + runner.engine.balance_poll_interval_s(now)

                if now >= next_fair:
                    runner.fair_update_sweep(now)
                    runner.funnel_sweep(now)
                    next_fair = now + FAIR_SWEEP_INTERVAL_S

                if now >= next_fee_reconcile and allow_rest:
                    runner.fee_reconcile_sweep(now)
                    next_fee_reconcile = now + FEE_RECONCILE_INTERVAL_S

                if now >= next_reconcile and allow_rest:
                    runner.reconcile_rest(now, ws_connects=ws_connects)
                    next_reconcile = now + QUOTES_POLL_INTERVAL_S

                if now >= next_settlement and allow_rest:
                    runner.settlement_sweep(now)
                    next_settlement = now + SETTLEMENT_POLL_INTERVAL_S

                if now >= next_clv:
                    runner.clv_sweep(now)
                    next_clv = now + CLV_SWEEP_INTERVAL_S

                if now >= next_recovery:
                    runner.periodic_recovery_sweep(now)
                    next_recovery = now + RECOVERY_SWEEP_INTERVAL_S

            if now >= next_funnel_flush:
                if funnel_flush_enabled and runner._funnel_enabled:
                    if prefilter is not None and hasattr(prefilter, "drain_minute_counts"):
                        funnel_flush_enabled = flush_prefilter_minutes(
                            prefilter, funnel, now=now, include_partial=False, log_fn=runner._log,
                        )
                    _drain_metrics(now)
                if ev_queue is not None and hasattr(ev_queue, "drain_stale_records"):
                    stale_records = ev_queue.drain_stale_records()
                    if stale_records:
                        remaining_records = []
                        for rec in stale_records:
                            if str(rec.get("reason") or "") == "DUPLICATE_RFQ":
                                if intake_sink is not None:
                                    intake_sink.add_dup({
                                        "rfq_id": str(rec.get("rfq_id") or ""),
                                        "ts": rec.get("shed_ts"),
                                    })
                            else:
                                remaining_records.append(rec)
                        if remaining_records:
                            active_funnel = (
                                funnel
                                if (funnel_flush_enabled and funnel is not None and runner._funnel_enabled)
                                else None
                            )
                            _record_stale_drops(
                                active_funnel,
                                remaining_records,
                                bound_s=runner.s2_cfg.intake_freshness_bound_s,
                                log_fn=runner._log,
                            )
                            for rec in remaining_records:
                                reason = str(rec.get("reason") or "STALE_AT_INTAKE")
                                if reason == "RFQ_DELETED_EVICTED":
                                    runner.counters["rfq_deleted_evicted"] += 1
                                else:
                                    runner.counters["stale_at_intake"] += 1
                            runner.record_drop_outcomes(remaining_records, progress_fn=_flush_progress)
                next_funnel_flush = now + FUNNEL_FLUSH_INTERVAL_S

            if funnel_flush_enabled:
                runner.flush_funnel()

            if status_enabled and status_path is not None and now >= next_status:
                try:
                    write_status_file(status_path, runner.status_payload(now, ws_connects=ws_connects))
                except Exception as exc:  # noqa: BLE001
                    status_enabled = False
                    runner._log(
                        "warning", "status_file_disabled",
                        error_type=type(exc).__name__, detail=str(exc)[:200],
                    )
                next_status = now + STATUS_INTERVAL_S

            if now >= next_counters:
                runner.log_counters(ws_connects=ws_connects)
                next_counters = now + COUNTER_LOG_INTERVAL_S

            if watchdog is not None:
                watchdog.progress()
    except RateLimitStop as exc:
        # R1/R7: read-path 429s must NEVER kill or exit the S2 runner.
        runner._log("warning", "s2_rate_limit_stop_suppressed", detail=str(exc)[:200])
    except KeyboardInterrupt:
        pass
    finally:
        if watchdog is not None:
            watchdog.stop()
        if intake_sink is not None and len(intake_sink):
            runner.record_intake_outcomes(intake_sink, progress_fn=_flush_progress)
        if intake_drain is not None:
            intake_drain.stop()
        if ev_queue is not None and hasattr(ev_queue, "drain_stale_records"):
            try:
                _pending = ev_queue.drain_stale_records()
                _pending = [r for r in _pending if str(r.get("reason") or "") != "DUPLICATE_RFQ"]
                if _pending:
                    runner.record_drop_outcomes(_pending, progress_fn=_flush_progress)
            except Exception:  # noqa: BLE001
                pass
        shutdown_cleanup(
            runner,
            stream=stream,
            espn=espn,
            funnel=funnel,
            clv_store=clv_store,
            prefilter=prefilter,
            metrics=metrics,
            ev_queue=ev_queue,
            logger=logger,
            clock=clock,
            close_stores=close_stores_on_exit,
        )
    return exit_code


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Runner for OPS-226 S2 target-cost arm")
    p.add_argument("--env", choices=("production", "demo"), required=True)
    p.add_argument("--arm", action="store_true")
    p.add_argument("--journal", default=DEFAULT_S2_JOURNAL_PATH)
    p.add_argument("--funnel", default=None)
    p.add_argument("--tape", default=DEFAULT_TAPE_PATH)
    p.add_argument("--log", default=None)
    return p


def main(argv: list[str] | None = None, *, cfg: S2Config | None = None) -> int:
    args = _build_parser().parse_args(argv)
    s2_cfg = default_s2_config() if cfg is None else cfg
    # CANARY (Luc's order, Dec 29, 2026, 9:21 PM CT): while the marker file
    # canary_5usd.active exists in the state dir, an armed start runs with a
    # $5.00 per-quote cap instead of the standing $25.00, so the first quote
    # sent under the activated stack is a $5 canary. The operator removes the
    # marker once one send returns venue-confirmed (HTTP 201) with its
    # reserved cash matching the predicted reserve to the cent, and journals
    # the outcome as s2_canary_outcome. No other cap or stop changes.
    canary_marker = os.path.join(
        os.path.expanduser(s2_cfg.state_dir), "canary_5usd.active"
    )
    # Branch B (Luc's order, Jan 1, 2027, 19:03 CT; Neon ruling
    # RUL-20261231-s2-tfresh-canary-coupling, pulled forward from the
    # Jan 2 gate): while canary_25usd.active exists, the canary per-quote
    # bound is the standing $25.00 and at most one canary quote may be
    # active/sent at a time (canary_max_in_flight=1) until one
    # venue-confirmed send clears the canary, at which point the engine
    # journals s2_canary_outcome and removes the marker. The $25 marker
    # takes precedence over the $5 marker. No other cap or stop changes;
    # T_fresh stays 15s (the 45s step is interlocked with the Rust
    # cutover and is not part of this order).
    canary25_marker = os.path.join(
        os.path.expanduser(s2_cfg.state_dir), "canary_25usd.active"
    )
    canary25_applied = bool(args.arm) and os.path.exists(canary25_marker)
    canary_applied = (
        bool(args.arm) and not canary25_applied and os.path.exists(canary_marker)
    )
    if canary25_applied:
        s2_cfg = replace(s2_cfg, per_quote_cap=25.00, canary_max_in_flight=1)
    elif canary_applied:
        s2_cfg = replace(s2_cfg, per_quote_cap=5.00)
    journal_path = os.path.expanduser(args.journal)
    journal_dir = os.path.dirname(os.path.abspath(journal_path))
    funnel_path = os.path.expanduser(args.funnel) if args.funnel else os.path.join(
        journal_dir, "funnel.sqlite3"
    )
    clv_path = os.path.join(journal_dir, "s2_clv.sqlite3")
    status_path = os.path.join(journal_dir, "runner_status.json")
    tape_path = os.path.expanduser(args.tape)
    log_path = os.path.expanduser(args.log) if args.log else os.path.join(
        journal_dir, "runner.log"
    )
    os.makedirs(journal_dir, exist_ok=True)
    logger = JsonLineLogger(log_path, stream=open(os.devnull, "w", encoding="utf-8"))

    if not manifest.verify():
        logger.log("error", "manifest_failed", message="MANIFEST DRIFT")
        logger.close()
        return 1

    journal = AsyncEventJournal(journal_path, async_events=True, async_records=True)
    if canary25_applied:
        journal.event(
            "s2_canary_cap_applied",
            None,
            {"per_quote_cap": 25.00, "standing_per_quote_cap": 25.00,
             "max_in_flight_canary_quotes": 1,
             "marker": "canary_25usd.active"},
            time.time(),
        )
    elif canary_applied:
        journal.event(
            "s2_canary_cap_applied",
            None,
            {"per_quote_cap": 5.00, "standing_per_quote_cap": 25.00,
             "marker": "canary_5usd.active"},
            time.time(),
        )
    write_status_file(status_path, {
        "ts": round(time.time(), 4),
        "arm": "ops226_s2",
        "candidate_id": s2_cfg.candidate_id,
        "env": args.env,
        "mode": "armed" if args.arm else "observation",
        "probe_pending": bool(PROBE_PENDING),
        "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
        "probe_confirmed_markers": sorted(PROBE_CONFIRMED_MARKERS.keys()),
        "known_unknowns": sorted(KNOWN_UNKNOWN_MARKERS.keys()),
        "independent_cancellation_watchdog": INDEPENDENT_CANCELLATION_WATCHDOG_NOTE,
        "killed": journal.killed,
        "kill_reason": journal.kill_reason,
    })

    # Deliberate pause (Luc's order, 2026-12-30): while the pause marker
    # exists in the state dir, any start exits 0 without arming, so a
    # boot-time or manual start cannot resurrect a deliberately paused
    # arm. The service guard honors the same marker and will not start
    # the service at all; this is the second line for starts that bypass
    # the guard. No recovery sweep: the pause is only ever set with zero
    # live quotes, and the ttl-watchdog remains the stale-quote net while
    # the arm is down.
    pause_state = read_pause_state(journal_dir)
    if pause_state is not None:
        journal.event("s2_pause_startup_exit", None, pause_state, time.time())
        write_status_file(status_path, {
            "ts": round(time.time(), 4),
            "arm": "ops226_s2",
            "candidate_id": s2_cfg.candidate_id,
            "env": args.env,
            "mode": "paused",
            "probe_pending": bool(PROBE_PENDING),
            "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
            "probe_confirmed_markers": sorted(PROBE_CONFIRMED_MARKERS.keys()),
            "known_unknowns": sorted(KNOWN_UNKNOWN_MARKERS.keys()),
            "paused": True,
            "pause_reason": pause_state.get("reason"),
            "killed": journal.killed,
            "kill_reason": journal.kill_reason,
        })
        logger.log("warning", "startup_paused_exit", pause=pause_state)
        journal.close()
        logger.close()
        return 0

    # Killed startup: run kill recovery sweep FIRST and write exposure status before exit.
    if journal.killed:
        rec_transport = None
        can_arm_recovery = bool(
            args.arm and not (s2_cfg.require_probe_confirmation and PROBE_PENDING)
        )
        if can_arm_recovery:
            try:
                key_id, pem_bytes = load_kalshi_credentials(args.env)
                if args.env == "production":
                    os.environ[PROD_QUOTES_ARM_ENV] = "1"
                os.environ[ENABLE_ENV_FLAG] = "1"
                client, _ws_env = _build_client(args.env, True, key_id, pem_bytes)
                rec_transport = KalshiRFQTransport(client)
            except Exception as exc:  # noqa: BLE001
                logger.log("warning", "startup_recovery_creds_unavailable", error_type=type(exc).__name__)
        engine = S2Engine(
            journal,
            cfg=s2_cfg,
            transport=rec_transport,
            armed=bool(can_arm_recovery and rec_transport is not None),
            env=os.environ,
            state_dir=journal_dir,
        )
        recovery = engine.recovery_sweep()
        write_status_file(status_path, {
            "ts": round(time.time(), 4),
            "arm": "ops226_s2",
            "candidate_id": s2_cfg.candidate_id,
            "env": args.env,
            "mode": "killed_recovery",
            "probe_pending": bool(PROBE_PENDING),
            "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
            "probe_confirmed_markers": sorted(PROBE_CONFIRMED_MARKERS.keys()),
            "known_unknowns": sorted(KNOWN_UNKNOWN_MARKERS.keys()),
            "killed": True,
            "kill_reason": journal.kill_reason,
            "kill_recovery": recovery,
        })
        logger.log("warning", "startup_kill_recovery", recovery=recovery)
        engine.ledger.close()
        journal.close()
        logger.close()
        return 0

    # Refuse to arm while PROBE_PENDING is unconfirmed and require_probe_confirmation is True
    if args.arm and s2_cfg.require_probe_confirmation and PROBE_PENDING:
        journal.event(
            "s2_arm_refused_probe_pending",
            None,
            {"markers": sorted(PROBE_PENDING_MARKERS.keys())},
            time.time(),
        )
        logger.log(
            "error",
            "arm_refused_probe_pending",
            markers=sorted(PROBE_PENDING_MARKERS.keys()),
        )
        _write_alert_file(
            journal_dir,
            "s2_arm_refused_probe_pending.json",
            {"ts": round(time.time(), 4), "markers": sorted(PROBE_PENDING_MARKERS.keys())},
        )
        journal.close()
        logger.close()
        return 1

    try:
        key_id, pem_bytes = load_kalshi_credentials(args.env)
    except Exception as exc:  # noqa: BLE001
        logger.log("error", "credentials_failed", env=args.env, error_type=type(exc).__name__)
        journal.close()
        logger.close()
        return 1

    if args.env == "production" and args.arm:
        os.environ[PROD_QUOTES_ARM_ENV] = "1"
        os.environ[ENABLE_ENV_FLAG] = "1"
    elif args.env == "demo" and args.arm:
        os.environ[ENABLE_ENV_FLAG] = "1"

    client, ws_env = _build_client(args.env, bool(args.arm), key_id, pem_bytes)
    rfq_cache: dict[str, dict] = {}
    transport = KalshiRFQTransport(client, rfq_meta=rfq_cache.get)
    _startup_offset = measure_server_clock_offset(client)
    if _startup_offset is not None:
        transport.clock_tracker.note_offset(_startup_offset, time.time())
    # Run cross-store & venue recovery BEFORE arming/starting the live WS quoting loop.
    pre_arm_engine = S2Engine(
        journal,
        cfg=s2_cfg,
        transport=transport,
        armed=False,
        env=os.environ,
        state_dir=journal_dir,
    )
    try:
        pre_arm_recovery = pre_arm_engine.recovery_protocol(time.time())
        pre_arm_killed = bool(journal.killed)
        pre_arm_integrity_halted = bool(pre_arm_engine.integrity_halted)
        pre_arm_envelope_halted = bool(
            pre_arm_engine.ledger.envelope_halted or journal.meta_get("s2_envelope_halt")
        )
        pre_arm_all_terminal = bool(pre_arm_recovery.get("all_terminal", False))
    finally:
        pre_arm_engine.ledger.close()

    if pre_arm_killed or pre_arm_integrity_halted or pre_arm_envelope_halted:
        write_status_file(status_path, {
            "ts": round(time.time(), 4),
            "arm": "ops226_s2",
            "candidate_id": s2_cfg.candidate_id,
            "env": args.env,
            "mode": "halted_before_arm",
            "armed": False,
            "probe_pending": bool(PROBE_PENDING),
            "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
            "probe_confirmed_markers": sorted(PROBE_CONFIRMED_MARKERS.keys()),
            "known_unknowns": sorted(KNOWN_UNKNOWN_MARKERS.keys()),
            "killed": pre_arm_killed,
            "kill_reason": journal.kill_reason,
            "integrity_halted": pre_arm_integrity_halted,
            "envelope_halted": pre_arm_envelope_halted,
            "pre_arm_recovery": pre_arm_recovery,
        })
        logger.log("warning", "startup_recovery_halted_before_arm", recovery=pre_arm_recovery)
        journal.close()
        logger.close()
        return 0

    if not pre_arm_all_terminal:
        unresolved_detail = {
            "all_terminal": pre_arm_all_terminal,
            "unresolved_count": pre_arm_recovery.get("unresolved_count"),
            "unresolved_exposure": pre_arm_recovery.get("unresolved_exposure"),
            "counts_by_state": pre_arm_recovery.get("counts_by_state"),
            "orphan_reservations_flagged": pre_arm_recovery.get("orphan_reservations_flagged"),
            "escalated": pre_arm_recovery.get("escalated"),
            "recovery": pre_arm_recovery,
        }
        journal.event(
            "s2_arm_blocked_unresolved_recovery",
            None,
            unresolved_detail,
            time.time(),
        )
        write_status_file(status_path, {
            "ts": round(time.time(), 4),
            "arm": "ops226_s2",
            "candidate_id": s2_cfg.candidate_id,
            "env": args.env,
            "mode": "arm_blocked_unresolved_recovery",
            "armed": False,
            "probe_pending": bool(PROBE_PENDING),
            "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
            "probe_confirmed_markers": sorted(PROBE_CONFIRMED_MARKERS.keys()),
            "known_unknowns": sorted(KNOWN_UNKNOWN_MARKERS.keys()),
            "killed": pre_arm_killed,
            "kill_reason": journal.kill_reason,
            "pre_arm_recovery": pre_arm_recovery,
        })
        logger.log("warning", "s2_arm_blocked_unresolved_recovery", **unresolved_detail)
        journal.close()
        logger.close()
        return 0

    engine = S2Engine(
        journal,
        cfg=s2_cfg,
        transport=transport,
        armed=bool(args.arm),
        env=os.environ,
        state_dir=journal_dir,
    )
    tape = TapeReaderService(tape_path)
    tape.start()
    warmed = tape.wait_caught_up(timeout_s=120.0)
    logger.log("info" if warmed else "warning", "s2_tape_reader_warmup", caught_up=warmed)
    espn = EspnGameStatePoller(
        leagues=("nba",),
        poll_interval_sec=ESPN_POLL_INTERVAL_S,
        fetcher=fetch_espn_json,
    )
    espn.poll_once()
    espn.start()

    funnel: FunnelWriter | None = None
    try:
        funnel = FunnelWriter(FunnelStore(funnel_path, defer_commits=True))
    except Exception:  # noqa: BLE001
        funnel = None

    clv_store = S2ClvStore(clv_path)
    cand_cfg = s2_candidate_config(s2_cfg)
    known_rfqs = KnownRFQSet()
    for q in journal.quotes_in(_RESTING_STATES):
        if q.get("rfq_id"):
            known_rfqs.add(str(q["rfq_id"]))

    runner = S2Runner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=espn.snapshot,
        client=client,
        transport=transport,
        rfq_cache=rfq_cache,
        cfg=cand_cfg,
        s2_cfg=s2_cfg,
        log_fn=logger.log,
        funnel=funnel,
        fee_reconciler=FeeReconciler(journal, cand_cfg),
        known_rfqs=known_rfqs,
        metrics=MetricsRecorder(),
        funnel_retention=True,
        clv_store=clv_store,
    )

    ev_queue = DeadlineEventQueue(
        maxsize=WS_EVENT_QUEUE_MAXSIZE,
        freshness_bound_s=s2_cfg.intake_freshness_bound_s,
        claim_limit=100_000,
    )
    schedule_cache = GameScheduleCache()
    schedule_cache.update(build_schedule_mapping(tape, espn.snapshot()))
    intake_sink = IntakeOutcomeSink()

    def _screen_fn(msg, event_ts, meta) -> bool:
        outcome = runner.fast_screen(msg, received_ts=event_ts)
        if outcome is None:
            return False
        intake_sink.add_fast_abstain({"outcome": outcome, "meta": meta, "received_ts": event_ts})
        return True

    intake_drain = IntakeDrain(log_fn=logger.log)
    base_prefilter = WSEventPrefilter(
        ev_queue,
        runner.known_rfqs,
        log_fn=logger.log,
        schedule_cache=schedule_cache,
        admission_cfg=cand_cfg,
        rfq_created_sink=intake_drain.submit,
    )
    intake_drain.process_fn = lambda item: base_prefilter.process_rfq_created_intake(
        item, screen_fn=_screen_fn, outcome_sink=intake_sink
    )
    prefilter = S2PrefilterWrapper(base_prefilter, mono_clock=runner._mono_clock)
    stream = KalshiRFQStream(ws_env, key_id, load_private_key(pem_bytes), prefilter)
    intake_drain.start()
    ws_thread = threading.Thread(
        target=lambda: asyncio.run(stream.run()), name="kalshi-rfq-ws-s2", daemon=True
    )
    ws_thread.start()

    stop_requested = False

    def _handle_signal(_signum, _frame) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGTERM, _handle_signal)

    return run_s2_loop(
        runner,
        ev_queue=ev_queue,
        schedule_cache=schedule_cache,
        espn_snapshot=espn.snapshot,
        prefilter=base_prefilter,
        funnel=funnel,
        metrics=runner.metrics,
        stream=stream,
        espn=espn,
        clv_store=clv_store,
        status_path=status_path,
        logger=logger,
        stop_checker=lambda: stop_requested,
        run_startup_recovery=False,
        liveness_bound_s=S2_LIVENESS_BOUND_S,
        intake_sink=intake_sink,
        intake_drain=intake_drain,
    )


if __name__ == "__main__":
    raise SystemExit(main())
