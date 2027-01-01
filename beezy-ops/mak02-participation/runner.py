"""
mak02-participation/runner.py -- live runner for the frozen mak02_nearfair_participation_v1 Engine.

Arranges `sys.path` itself (this package dir for flat modules, repo root for `mlb.*`),
verifies the frozen manifest before startup, loads Kalshi credentials in memory only,
runs `KalshiRFQStream` in a daemon thread feeding a queue, and invokes every Engine
method on the main thread only.

Without `--arm`, the runner operates in observation mode: the Engine is constructed
unarmed, decisions are journaled, and the venue transport is never called (for
`--env production` without `--arm`, `RFQReadOnlyClient` is used so no write method
even exists on the client).
"""

from __future__ import annotations

import argparse
import asyncio
import heapq
import json
import math
import os
import queue
import signal
import sys
import threading
import time
import urllib.request
from collections import deque
from datetime import datetime, timezone
from typing import Callable

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import candidate as cand                                         # noqa: E402
import manifest                                                  # noqa: E402
from admission import (                                          # noqa: E402
    AUDIT_SAMPLE_RATE, DeadlineEventQueue, GameScheduleCache,
    audit_sample_selected, classify_admission, parse_venue_created_ts,
)
from consensus_tape import DEFAULT_TAPE_PATH, TapeConsensus      # noqa: E402
from engine import ENABLE_ENV_FLAG, Engine                       # noqa: E402
from fee_reconcile import FeeReconciler                          # noqa: E402
from funnel import (                                             # noqa: E402
    FunnelStore, FunnelWriter, SAMPLE_COLUMNS, band_hypothetical,
    cross_game_flag, quantity_class, quantity_status_for,
    retention_protected, tts_bin,
)
from journal import (                                            # noqa: E402
    Journal, Q_ACCEPTED, Q_ACKED, Q_CANCELLED, Q_CANCEL_PENDING,
    Q_CONFIRMED, Q_DECLINED, Q_EXECUTED, Q_EXPIRED, Q_SEND_UNCERTAIN,
    Q_SENT, QUOTE_RESERVED_STATES,
)
from kalshi_transport import KalshiRFQTransport                  # noqa: E402
from mlb.execution.kalshi.client import (                        # noqa: E402
    KalshiAPIError, PROD_QUOTES_ARM_ENV, PROD_QUOTES_ENV,
    PROD_READONLY_ENV, load_private_key,
)
from mlb.execution.kalshi.espn_tipoff import EspnGameStatePoller  # noqa: E402
from mlb.execution.kalshi.rfq_client import (                    # noqa: E402
    KalshiRFQStream, RFQClient, RFQProdQuoteClient, RFQReadOnlyClient,
)
from risk import RiskConfig                                      # noqa: E402
from secrets_loader import load_kalshi_credentials               # noqa: E402

DEFAULT_JOURNAL_PATH = os.path.expanduser("~/workspace/beezy/mak02-participation/journal.sqlite3")
TAPE_POLL_INTERVAL_S = 0.25
ESPN_POLL_INTERVAL_S = 15.0
ENGINE_TICK_INTERVAL_S = 0.10
FAIR_SWEEP_INTERVAL_S = 0.25
FEE_RECONCILE_INTERVAL_S = 1.0
REST_RECONCILE_INTERVAL_S = 5.0
FUNNEL_FLUSH_INTERVAL_S = 5.0
SCHED_CACHE_REFRESH_INTERVAL_S = 5.0
STATUS_INTERVAL_S = 15.0
COUNTER_LOG_INTERVAL_S = 60.0
# Cap the inner queue drain per outer loop iteration so sustained WS bursts
# (~1,000+ events/sec) cannot starve periodic work (tape poll, engine.tick,
# fair/funnel/fee sweeps, REST reconcile, heartbeat status write, counters).
# The initial blocking ev_queue.get(timeout=...) does not count against this cap.
DRAIN_MAX_EVENTS = 250
# Bounded WS->main event queue: at peak ~1,000 events/s, 20,000 slots absorbs
# transient stalls (e.g. SQLite checkpoints, REST calls) while capping payload
# memory to tens of MB (~1-2 KB per NBA RFQ dict -> ~20-40 MB worst case)
# instead of growing unboundedly until SIGKILL.
WS_EVENT_QUEUE_MAXSIZE = 20_000
# Brief bounded wait for quote-lifecycle events (and known rfq_deleted) when
# the queue is full so they are not dropped on momentary spikes, without ever
# blocking the WS thread indefinitely.
WS_LIFECYCLE_PUT_TIMEOUT_S = 1.0
# Cap the shared known-RFQ set so deletions for tracked NBA RFQs pass the
# pre-filter without allowing the set itself to grow without bound.
KNOWN_RFQ_LIMIT = 8192
ESPN_HEADERS = {
    "User-Agent": "Beezy Research (beezy.fyi)",
    "Accept": "application/json",
}
ESPN_TIMEOUT_S = 15.0


def fetch_espn_json(url: str) -> dict:
    """Fetch ESPN scoreboard JSON using a UA without an email address (ESPN 403s email UAs)."""
    req = urllib.request.Request(url, headers=ESPN_HEADERS)
    with urllib.request.urlopen(req, timeout=ESPN_TIMEOUT_S) as resp:
        return json.loads(resp.read().decode("utf-8"))

_RESTING_STATES = (Q_SENT, Q_ACKED, Q_ACCEPTED, Q_CONFIRMED)
_RESOLVABLE_STATES = QUOTE_RESERVED_STATES + (Q_EXECUTED, Q_CANCELLED, Q_EXPIRED, Q_DECLINED)
_FEE_KEYS = ("fee_actual", "fee_dollars", "fee_cost", "fee")
_QTY_KEYS = (
    "contracts_accepted_fp", "executed_contracts_fp",
    "contracts_fp", "contracts", "count_fp", "count",
)
_POST_GATES = frozenset({
    cand.R_SLATE,
    cand.R_QUANTITY,
    cand.R_QUANTITY_UNKNOWN,
    cand.R_BAND,
    cand.R_FEE_BOUND,
    cand.R_PER_QUOTE_LOSS,
    cand.R_COMPONENT_BRIDGE,
    cand.R_COMPONENT_CAP,
})
_RFQ_CACHE_LIMIT = 4096


class RateLimitStop(RuntimeError):
    """Raised on any Kalshi HTTP 429; the runner hard-stops without retrying."""


def write_status_file(path: str, payload: dict) -> None:
    """Write runner heartbeat status JSON atomically via temp file + `os.replace`."""
    abs_path = os.path.abspath(path)
    parent = os.path.dirname(abs_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = f"{abs_path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, sort_keys=True, default=str)
        fh.write("\n")
        fh.flush()
    os.replace(tmp_path, abs_path)


class JsonLineLogger:
    """Append JSON lines to stdout and an optional rotating log file (never logs credentials)."""

    def __init__(
        self,
        log_path: str | None = None,
        stream=None,
        *,
        max_bytes: int = 32 * 1024 * 1024,
        backups: int = 2,
    ):
        self._stream = sys.stdout if stream is None else stream
        self._log_path = log_path
        self._max_bytes = int(max_bytes)
        self._backups = int(backups)
        self._fh = None
        self._fh_size = 0
        if log_path:
            os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
            self._fh = open(log_path, "a", encoding="utf-8")
            self._fh_size = os.fstat(self._fh.fileno()).st_size

    def _rotate(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None
        if not self._log_path:
            return
        if self._backups > 0:
            oldest = f"{self._log_path}.{self._backups}"
            if os.path.exists(oldest):
                os.remove(oldest)
            for idx in range(self._backups - 1, 0, -1):
                src = f"{self._log_path}.{idx}"
                dst = f"{self._log_path}.{idx + 1}"
                if os.path.exists(src):
                    os.replace(src, dst)
            if os.path.exists(self._log_path):
                os.replace(self._log_path, f"{self._log_path}.1")
        self._fh = open(self._log_path, "a", encoding="utf-8")
        self._fh_size = os.fstat(self._fh.fileno()).st_size

    def log(self, level: str, event: str, **fields) -> None:
        rec = {
            "ts": round(time.time(), 4),
            "level": level,
            "event": event,
        }
        rec.update(fields)
        line = json.dumps(rec, sort_keys=True, default=str) + "\n"
        self._stream.write(line)
        self._stream.flush()
        if self._fh is not None:
            line_bytes = len(line.encode("utf-8"))
            if self._max_bytes > 0 and self._fh_size + line_bytes > self._max_bytes:
                self._rotate()
            self._fh.write(line)
            self._fh.flush()
            self._fh_size += line_bytes

    def close(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None
            self._fh_size = 0


def _float_or_none(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int_default(value, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def bb_event_to_game_key(bb_event: str) -> str | None:
    """Convert BestBook event id `'nba:2026-12-23-CHI-MIA'` to `'nba:2026-12-23:CHI@MIA'`."""
    if not bb_event or ":" not in bb_event:
        return None
    sport, rest = bb_event.split(":", 1)
    parts = rest.split("-")
    if len(parts) != 5:
        return None
    yyyy, mm, dd, away, home = parts
    if not (len(yyyy) == 4 and len(mm) == 2 and len(dd) == 2 and away and home):
        return None
    return f"{sport.lower()}:{yyyy}-{mm}-{dd}:{away.upper()}@{home.upper()}"


# ESPN team-code aliases (tape code -> ESPN scoreboard code). The tape's
# team codes and ESPN's scoreboard abbreviations disagree for several NBA
# teams (tape NOP vs ESPN NO, tape UTA vs ESPN UTAH, tape GSW vs ESPN GS,
# tape NYK vs ESPN NY, tape SAS vs ESPN SA; tape WAS is handled by the
# poller's own alias map, which also indexes ESPN's WSH games under WAS).
# Mirrors s2_runner._ESPN_TEAM_ALIASES, the S2 layer's corrected equivalent.
# The game_key an arm carries (identity, caps, CLV) always stays on the
# tape-canonical code; aliases are lookup-only. Fail-closed: if no variant
# resolves, the game state is genuinely unknown.
_ESPN_TEAM_ALIASES: dict[str, str] = {
    "NOP": "NO",
    "UTA": "UTAH",
    "GSW": "GS",
    "NYK": "NY",
    "SAS": "SA",
}


def _espn_game_state(snap, game_key: str):
    """Return the ESPN GameState for `game_key`, trying team-code aliases.

    Gate-integrity audit, Dec 26, 2026, decision items 4-5: the control's
    lookup sites and its schedule map applied no aliases at all, so every
    NOP/UTA (and GSW/NYK/SAS) game missed -- 42,150 baskets killed
    pre-engine on Dec 26 flow. Luc authorized the fix Dec 26, 20:31 CT."""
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


def build_schedule_mapping(
    tape: TapeConsensus,
    espn_snapshot,
) -> dict[str, tuple[str, float]]:
    """Build `market_ticker -> (game_key, start_ts)` from tape + ESPN snapshot."""
    if espn_snapshot is None:
        return {}
    mapping: dict[str, tuple[str, float]] = {}
    for ticker, bb_event in tape.ticker_game_keys().items():
        gk = bb_event_to_game_key(bb_event)
        if not gk:
            continue
        # The admission schedule map applies the same alias fallback as the
        # leg-build lookups (audit decision item 4): pre-fix, even NOP/UTA
        # games missed here, so the schedule cache the admission filter
        # reads never carried those games at all.
        gs = _espn_game_state(espn_snapshot, gk)
        if gs is not None and gs.start_ts:
            mapping[ticker] = (gk, float(gs.start_ts))
    return mapping


def map_espn_status(raw_state: str | None) -> str:
    """Map ESPN scoreboard `status.type.state` to the frozen candidate's status string."""
    s = str(raw_state or "").strip().lower()
    if s == "pre":
        return "pregame"
    return s or "unknown"


def parse_rfq_msg(msg: dict) -> dict | None:
    """Parse a Kalshi `rfq_created` WS message / REST RFQ object."""
    if not isinstance(msg, dict):
        return None
    rfq_id = str(msg.get("id") or msg.get("rfq_id") or "").strip()
    if not rfq_id:
        return None
    raw_legs = msg.get("mve_selected_legs") or msg.get("legs") or []
    legs: list[dict] = []
    for item in raw_legs:
        if not isinstance(item, dict):
            continue
        legs.append({
            "event_ticker": str(item.get("event_ticker") or ""),
            "market_ticker": str(item.get("market_ticker") or item.get("ticker") or ""),
            "side": str(item.get("side") or "").lower(),
        })
    contracts = _float_or_none(msg.get("contracts_fp", msg.get("contracts")))
    target_cost = _float_or_none(msg.get("target_cost_dollars"))
    raw_excl = msg.get("target_cost_excludes_fees")
    if isinstance(raw_excl, bool):
        target_cost_excludes_fees = 1 if raw_excl else 0
    elif isinstance(raw_excl, int):
        target_cost_excludes_fees = raw_excl
    else:
        target_cost_excludes_fees = None
    allowed_leg_misses = _int_default(msg.get("allowed_leg_misses"), 0)
    return {
        "rfq_id": rfq_id,
        "market_ticker": str(msg.get("market_ticker") or ""),
        "legs": legs,
        "contracts": contracts,
        "target_cost_dollars": target_cost,
        "target_cost_excludes_fees": target_cost_excludes_fees,
        "allowed_leg_misses": allowed_leg_misses,
    }


def _classify_rfq_created(msg) -> str:
    """Cheap socket-side classification for `rfq_created` messages.

    Returns `'nba'`, `'non_nba'`, or `'unparsed'` matching `parse_rfq_msg` +
    `ParticipationRunner.on_rfq_created` semantics without allocating leg lists
    or touching SQLite.
    """
    if not isinstance(msg, dict):
        return "unparsed"
    rfq_id = str(msg.get("id") or msg.get("rfq_id") or "").strip()
    if not rfq_id:
        return "unparsed"
    raw_legs = msg.get("mve_selected_legs") or msg.get("legs") or []
    if not isinstance(raw_legs, (list, tuple)):
        return "unparsed"
    has_leg = False
    for item in raw_legs:
        if not isinstance(item, dict):
            continue
        has_leg = True
        if not str(item.get("event_ticker") or "").startswith("KXNBA"):
            return "non_nba"
    return "nba" if has_leg else "non_nba"


class KnownRFQSet:
    """Bounded thread-safe set of NBA `rfq_id`s seen by the main thread.

    Guarded by a `threading.Lock` rather than relying on GIL atomicity so reads
    from the WS thread and writes/evictions from the main thread remain safe
    under any Python runtime, with negligible contention.
    """

    def __init__(self, maxlen: int = KNOWN_RFQ_LIMIT):
        self.maxlen = max(1, int(maxlen))
        self._lock = threading.Lock()
        self._ids: set[str] = set()
        self._order: deque[str] = deque()

    def add(self, rfq_id: str) -> None:
        if not rfq_id:
            return
        with self._lock:
            if rfq_id in self._ids:
                return
            while len(self._ids) >= self.maxlen:
                oldest = self._order.popleft()
                self._ids.discard(oldest)
            self._ids.add(rfq_id)
            self._order.append(rfq_id)

    def __contains__(self, rfq_id: object) -> bool:
        with self._lock:
            return rfq_id in self._ids

    def __len__(self) -> int:
        with self._lock:
            return len(self._ids)


class MetricsRecorder:
    """Thread-safe per-minute and per-hour settling/admission/audit metrics."""

    _CUM_KEYS = (
        "expired_shed",
        "excluded_same_game",
        "excluded_timing_dead",
        "audit_false_hard",
        "audit_suspect",
    )

    def __init__(self, clock: Callable[[], float] = time.time):
        self._clock = clock
        self._lock = threading.Lock()
        self._minutes: dict[int, dict[str, int]] = {}
        self._hours: dict[int, dict] = {}
        self._cum: dict[str, int] = {k: 0 for k in self._CUM_KEYS}

    def _minute_bucket_locked(self, minute_ts: int) -> dict[str, int]:
        b = self._minutes.get(minute_ts)
        if b is None:
            b = {}
            self._minutes[minute_ts] = b
        return b

    def _hour_bucket_locked(self, hour_ts: int) -> dict:
        b = self._hours.get(hour_ts)
        if b is None:
            b = {
                "hour_ts": hour_ts,
                "decisions": 0,
                "valid_ids": set(),
                "valid": 0,
                "valid_unknown": 0,
                "late": 0,
            }
            self._hours[hour_ts] = b
        return b

    def record_decision(self, rfq_id: str, ts: float, deadline: float | None) -> None:
        minute_ts = int(ts // 60) * 60
        hour_ts = int(ts // 3600) * 3600
        with self._lock:
            mb = self._minute_bucket_locked(minute_ts)
            hb = self._hour_bucket_locked(hour_ts)
            mb["decisions"] = mb.get("decisions", 0) + 1
            hb["decisions"] += 1
            if deadline is None:
                mb["valid_unknown"] = mb.get("valid_unknown", 0) + 1
                hb["valid_unknown"] += 1
            elif ts <= deadline:
                mb["valid"] = mb.get("valid", 0) + 1
                hb["valid"] += 1
                hb["valid_ids"].add(rfq_id)
            else:
                mb["late"] = mb.get("late", 0) + 1
                hb["late"] += 1

    def record_admission_counts(self, minute_ts: int, counts: dict[str, int]) -> None:
        if not counts:
            return
        with self._lock:
            mb = self._minute_bucket_locked(int(minute_ts))
            for key, val in counts.items():
                n = int(val)
                if not n:
                    continue
                mb[key] = mb.get(key, 0) + n
                if key in ("excluded_same_game", "excluded_timing_dead"):
                    self._cum[key] += n

    def record_expired(self, n: int) -> None:
        count = int(n)
        if count <= 0:
            return
        minute_ts = int(self._clock() // 60) * 60
        with self._lock:
            mb = self._minute_bucket_locked(minute_ts)
            mb["expired_shed"] = mb.get("expired_shed", 0) + count
            self._cum["expired_shed"] += count

    def record_audit_false_exclusion(self, hard: bool) -> None:
        minute_ts = int(self._clock() // 60) * 60
        key = "audit_false_hard" if hard else "audit_suspect"
        with self._lock:
            mb = self._minute_bucket_locked(minute_ts)
            mb[key] = mb.get(key, 0) + 1
            self._cum[key] += 1

    def drain_minutes(self, before_minute: int | None = None) -> dict[int, dict[str, int]]:
        drained: dict[int, dict[str, int]] = {}
        with self._lock:
            if before_minute is None:
                for minute_ts, payload in self._minutes.items():
                    drained[minute_ts] = dict(payload)
                self._minutes.clear()
            else:
                done_keys = [m for m in self._minutes if m < before_minute]
                for minute_ts in done_keys:
                    drained[minute_ts] = dict(self._minutes.pop(minute_ts))
        return drained

    def snapshot(self) -> dict:
        now_hour = int(self._clock() // 3600) * 3600
        prev_hour = now_hour - 3600

        def _fmt_hour(h_ts: int) -> dict:
            b = self._hours.get(h_ts)
            if b is None:
                return {
                    "hour_ts": h_ts,
                    "decisions": 0,
                    "distinct_valid": 0,
                    "valid": 0,
                    "valid_unknown": 0,
                    "late": 0,
                }
            return {
                "hour_ts": h_ts,
                "decisions": b["decisions"],
                "distinct_valid": len(b["valid_ids"]),
                "valid": b["valid"],
                "valid_unknown": b["valid_unknown"],
                "late": b["late"],
            }

        with self._lock:
            out = {
                "current_hour": _fmt_hour(now_hour),
                "last_hour": _fmt_hour(prev_hour),
            }
            out.update(self._cum)
            return out


class WSEventPrefilter:
    """Socket-side pre-filter and bounded-queue producer for `KalshiRFQStream`.

    Runs on the WS thread: drops non-NBA/unparsed `rfq_created` frames (aggregating
    per-minute counts in memory for periodic funnel flush), drops `rfq_deleted` for
    unknown `rfq_id`s silently, drops `quote_created` frames into their own counter,
    and always enqueues `quote_accepted`/`quote_executed`, known `rfq_deleted`, and
    other event types. When given a `DeadlineEventQueue` and `admission_cfg`, also
    applies the conservative pre-queue admission filter with deterministic audit
    sampling. Never touches SQLite or the Engine.
    """

    def __init__(
        self,
        ev_queue,
        known_rfqs: KnownRFQSet,
        *,
        log_fn: Callable[..., None] | None = None,
        clock: Callable[[], float] = time.time,
        lifecycle_put_timeout_s: float = WS_LIFECYCLE_PUT_TIMEOUT_S,
        schedule_cache: GameScheduleCache | None = None,
        admission_cfg: cand.CandidateConfig | None = None,
        audit_rate: float = AUDIT_SAMPLE_RATE,
        rfq_created_sink: Callable[[tuple], bool] | None = None,
    ):
        self._ev_queue = ev_queue
        self._known_rfqs = known_rfqs
        self._log = log_fn if log_fn is not None else (lambda *a, **kw: None)
        self._clock = clock
        self._lifecycle_put_timeout_s = float(lifecycle_put_timeout_s)
        self._schedule_cache = schedule_cache
        self._admission_cfg = admission_cfg
        self._audit_rate = float(audit_rate)
        self._rfq_created_sink = rfq_created_sink
        self._deadline_queue = hasattr(ev_queue, "put_rfq")
        self._lock = threading.Lock()
        self._minute_counts: dict[int, list[int]] = {}
        self._admission_counts: dict[int, dict[str, int]] = {}
        self._prefilter_dropped = 0
        self._overflow_dropped = 0
        self._ignored_created = 0

    def _bump_drop_locked(self, minute_ts: int, *, non_nba: int = 0, unparsed: int = 0) -> None:
        self._prefilter_dropped += 1
        entry = self._minute_counts.get(minute_ts)
        if entry is None:
            self._minute_counts[minute_ts] = [non_nba, unparsed]
        else:
            entry[0] += non_nba
            entry[1] += unparsed

    def _bump_admission_locked(self, minute_ts: int, key: str, n: int = 1) -> None:
        entry = self._admission_counts.get(minute_ts)
        if entry is None:
            self._admission_counts[minute_ts] = {key: n}
        else:
            entry[key] = entry.get(key, 0) + n

    def _put_rfq_status(self, item: tuple, **kwargs) -> str:
        ev_q = self._ev_queue
        if hasattr(ev_q, "put_rfq_status") and not (
            isinstance(ev_q, DeadlineEventQueue)
            and type(ev_q).put_rfq is not DeadlineEventQueue.put_rfq
            and type(ev_q).put_rfq_status is DeadlineEventQueue.put_rfq_status
        ):
            return ev_q.put_rfq_status(item, **kwargs)
        return "enqueued" if ev_q.put_rfq(item, **kwargs) else "full"

    def __call__(self, typ: str, msg: dict, ts: float | None = None) -> bool:
        event_ts = self._clock() if ts is None else ts
        if typ == "rfq_created":
            cls = _classify_rfq_created(msg)
            if cls != "nba":
                minute_ts = int(event_ts // 60) * 60
                with self._lock:
                    if cls == "unparsed":
                        self._bump_drop_locked(minute_ts, unparsed=1)
                    else:
                        self._bump_drop_locked(minute_ts, non_nba=1)
                return False
            if self._rfq_created_sink is not None and self._deadline_queue:
                return bool(self._rfq_created_sink((typ, msg, event_ts)))
            if not self._deadline_queue:
                try:
                    self._ev_queue.put_nowait((typ, msg, event_ts))
                    return True
                except queue.Full:
                    with self._lock:
                        self._overflow_dropped += 1
                    return False

            if self._admission_cfg is None:
                status = self._put_rfq_status(
                    (typ, msg, event_ts),
                    klass=0,
                    sort_key=event_ts,
                    deadline=None,
                    earliest_start=None,
                    sampled=False,
                    would_exclude=None,
                    timeout=0.0,
                )
                if status == "enqueued":
                    return True
                minute_ts = int(event_ts // 60) * 60
                with self._lock:
                    if status == "stale":
                        self._bump_admission_locked(minute_ts, "stale_at_intake")
                    elif status == "deleted":
                        self._bump_admission_locked(minute_ts, "rfq_deleted_evicted")
                    else:
                        self._overflow_dropped += 1
                return False

            rfq_id = str(msg.get("id") or msg.get("rfq_id") or "").strip()
            raw_legs = msg.get("mve_selected_legs") or msg.get("legs") or []
            legs = [
                {
                    "event_ticker": str(item.get("event_ticker") or ""),
                    "market_ticker": str(item.get("market_ticker") or item.get("ticker") or ""),
                }
                for item in raw_legs
                if isinstance(item, dict)
            ]
            sampled = audit_sample_selected(rfq_id, self._audit_rate) if rfq_id else False
            verdict = classify_admission(legs, self._schedule_cache, event_ts, self._admission_cfg)
            minute_ts = int(event_ts // 60) * 60
            if verdict.action == "exclude" and not sampled:
                excl_key = (
                    "excluded_same_game"
                    if verdict.exclude_reason == "same_game"
                    else "excluded_timing_dead"
                )
                with self._lock:
                    self._bump_admission_locked(minute_ts, excl_key)
                return False

            would_exclude = (
                verdict.exclude_reason
                if (sampled and verdict.action == "exclude")
                else None
            )
            status = self._put_rfq_status(
                (typ, msg, event_ts),
                klass=verdict.klass,
                sort_key=verdict.sort_key,
                deadline=verdict.deadline,
                earliest_start=verdict.earliest_start,
                sampled=sampled,
                would_exclude=would_exclude,
                timeout=self._lifecycle_put_timeout_s if sampled else 0.0,
            )
            if status == "enqueued":
                with self._lock:
                    if would_exclude is not None:
                        self._bump_admission_locked(minute_ts, "audit_would_exclude_admitted")
                    if not verdict.resolved:
                        self._bump_admission_locked(minute_ts, "admitted_unknown")
                    elif verdict.klass == 1:
                        self._bump_admission_locked(minute_ts, "admitted_class1")
                    else:
                        self._bump_admission_locked(minute_ts, "admitted_class0")
                return True
            with self._lock:
                if status == "stale":
                    self._bump_admission_locked(minute_ts, "stale_at_intake")
                elif status == "deleted":
                    self._bump_admission_locked(minute_ts, "rfq_deleted_evicted")
                else:
                    self._overflow_dropped += 1
            return False

        if typ == "rfq_deleted":
            rfq_id = str(msg.get("id") or msg.get("rfq_id") or "") if isinstance(msg, dict) else ""
            if rfq_id and hasattr(self._ev_queue, "evict_rfq"):
                self._ev_queue.evict_rfq(rfq_id)
            if not rfq_id or rfq_id not in self._known_rfqs:
                with self._lock:
                    self._prefilter_dropped += 1
                return False

        if typ == "quote_created":
            with self._lock:
                self._ignored_created += 1
            return False

        # Quote-lifecycle events (quote_accepted/quote_executed), known rfq_deleted,
        # and any other event types: always enqueue, never drop silently on overflow.
        if self._deadline_queue:
            if self._ev_queue.put_lifecycle((typ, msg, event_ts), timeout=0.0):
                return True
            if self._ev_queue.put_lifecycle(
                (typ, msg, event_ts), timeout=self._lifecycle_put_timeout_s
            ):
                return True
            with self._lock:
                self._overflow_dropped += 1
            try:
                self._log(
                    "error", "ws_queue_overflow_drop",
                    event_type=typ,
                    queue_maxsize=self._ev_queue.maxsize,
                    timeout_s=self._lifecycle_put_timeout_s,
                )
            except Exception:  # noqa: BLE001
                pass
            return False

        try:
            self._ev_queue.put_nowait((typ, msg, event_ts))
            return True
        except queue.Full:
            pass
        try:
            self._ev_queue.put((typ, msg, event_ts), timeout=self._lifecycle_put_timeout_s)
            return True
        except queue.Full:
            with self._lock:
                self._overflow_dropped += 1
            try:
                self._log(
                    "error", "ws_queue_overflow_drop",
                    event_type=typ,
                    queue_maxsize=self._ev_queue.maxsize,
                    timeout_s=self._lifecycle_put_timeout_s,
                )
            except Exception:  # noqa: BLE001
                pass
            return False

    def drain_minute_counts(self, *, before_minute: int | None = None) -> dict[int, tuple[int, int]]:
        """Atomically drain accumulated `{minute_ts: (non_nba, unparsed)}` counts.

        When `before_minute` is set, only completed minutes (`minute_ts < before_minute`)
        are drained and removed; otherwise all accumulated minutes are drained.
        """
        drained: dict[int, tuple[int, int]] = {}
        with self._lock:
            if before_minute is None:
                for minute_ts, counts in self._minute_counts.items():
                    drained[minute_ts] = (counts[0], counts[1])
                self._minute_counts.clear()
            else:
                done_keys = [m for m in self._minute_counts if m < before_minute]
                for minute_ts in done_keys:
                    counts = self._minute_counts.pop(minute_ts)
                    drained[minute_ts] = (counts[0], counts[1])
        return drained

    def drain_admission_counts(self, *, before_minute: int | None = None) -> dict[int, dict[str, int]]:
        """Atomically drain accumulated `{minute_ts: {counter_name: count}}` admission counts."""
        drained: dict[int, dict[str, int]] = {}
        with self._lock:
            if before_minute is None:
                for minute_ts, counts in self._admission_counts.items():
                    drained[minute_ts] = dict(counts)
                self._admission_counts.clear()
            else:
                done_keys = [m for m in self._admission_counts if m < before_minute]
                for minute_ts in done_keys:
                    drained[minute_ts] = dict(self._admission_counts.pop(minute_ts))
        return drained

    @property
    def prefilter_dropped(self) -> int:
        with self._lock:
            return self._prefilter_dropped

    @property
    def overflow_dropped(self) -> int:
        with self._lock:
            return self._overflow_dropped

    @property
    def total_dropped(self) -> int:
        with self._lock:
            return self._prefilter_dropped + self._overflow_dropped

    @property
    def ignored_created(self) -> int:
        with self._lock:
            return self._ignored_created

    def process_rfq_created_intake(
        self,
        item: tuple,
        *,
        screen_fn: Callable[[dict, float, dict], bool] | None = None,
        outcome_sink=None,
    ) -> str:
        """Process an already-classified NBA `rfq_created` item off the WS thread."""
        _typ, msg, event_ts = item
        minute_ts = int(event_ts // 60) * 60
        rfq_id = (
            str(msg.get("id") or msg.get("rfq_id") or "").strip()
            if isinstance(msg, dict)
            else ""
        )
        venue_created_ts = parse_venue_created_ts(msg)
        ws_recv_ts = (
            (msg.get("_s2_ws_recv_ts") if isinstance(msg, dict) else None)
            or event_ts
        )

        verdict = None
        if self._admission_cfg is None:
            klass = 0
            sort_key = event_ts
            deadline = None
            earliest_start = None
            sampled = False
            would_exclude = None
            timeout = 0.0
        else:
            raw_legs = msg.get("mve_selected_legs") or msg.get("legs") or []
            legs = [
                {
                    "event_ticker": str(leg.get("event_ticker") or ""),
                    "market_ticker": str(leg.get("market_ticker") or leg.get("ticker") or ""),
                }
                for leg in raw_legs
                if isinstance(leg, dict)
            ]
            sampled = audit_sample_selected(rfq_id, self._audit_rate) if rfq_id else False
            verdict = classify_admission(legs, self._schedule_cache, event_ts, self._admission_cfg)
            if verdict.action == "exclude" and not sampled:
                excl_key = (
                    "excluded_same_game"
                    if verdict.exclude_reason == "same_game"
                    else "excluded_timing_dead"
                )
                with self._lock:
                    self._bump_admission_locked(minute_ts, excl_key)
                return "excluded"
            would_exclude = (
                verdict.exclude_reason
                if (sampled and verdict.action == "exclude")
                else None
            )
            klass = verdict.klass
            sort_key = verdict.sort_key
            deadline = verdict.deadline
            earliest_start = verdict.earliest_start
            timeout = self._lifecycle_put_timeout_s if sampled else 0.0

        meta = {
            "deadline": deadline,
            "sampled": sampled,
            "would_exclude": would_exclude,
            "earliest_start": earliest_start,
            "venue_created_ts": venue_created_ts,
        }

        def _claim_entry() -> dict:
            return {
                "rfq_id": rfq_id,
                "claim_ts": event_ts,
                "created_ts": venue_created_ts,
                "ws_recv_ts": ws_recv_ts,
            }

        ev_q = self._ev_queue
        if hasattr(ev_q, "admit_rfq") and hasattr(ev_q, "enqueue_admitted"):
            status = ev_q.admit_rfq(item, sampled=sampled)
            if status == "duplicate":
                with self._lock:
                    self._bump_admission_locked(minute_ts, "dup_ignored")
                if outcome_sink is not None:
                    outcome_sink.add_dup({"rfq_id": rfq_id, "ts": event_ts})
                return "duplicate"
            if status == "stale":
                with self._lock:
                    self._bump_admission_locked(minute_ts, "stale_at_intake")
                if outcome_sink is not None:
                    outcome_sink.add_claim(_claim_entry())
                return "stale"
            if status == "deleted":
                with self._lock:
                    self._bump_admission_locked(minute_ts, "rfq_deleted_evicted")
                if outcome_sink is not None:
                    outcome_sink.add_claim(_claim_entry())
                return "deleted"
            if screen_fn is not None and screen_fn(msg, event_ts, meta):
                with self._lock:
                    self._bump_admission_locked(minute_ts, "fast_abstained")
                if outcome_sink is not None:
                    outcome_sink.add_claim(_claim_entry())
                return "fast_abstained"
            status2 = ev_q.enqueue_admitted(
                item,
                klass=klass,
                sort_key=sort_key,
                deadline=deadline,
                sampled=sampled,
                would_exclude=would_exclude,
                earliest_start=earliest_start,
                timeout=timeout,
            )
            if status2 == "enqueued":
                if verdict is not None:
                    with self._lock:
                        if would_exclude is not None:
                            self._bump_admission_locked(minute_ts, "audit_would_exclude_admitted")
                        if not verdict.resolved:
                            self._bump_admission_locked(minute_ts, "admitted_unknown")
                        elif verdict.klass == 1:
                            self._bump_admission_locked(minute_ts, "admitted_class1")
                        else:
                            self._bump_admission_locked(minute_ts, "admitted_class0")
                if outcome_sink is not None:
                    outcome_sink.add_claim(_claim_entry())
                return "enqueued"
            if status2 == "deleted":
                with self._lock:
                    self._bump_admission_locked(minute_ts, "rfq_deleted_evicted")
                if outcome_sink is not None:
                    outcome_sink.add_claim(_claim_entry())
                return "deleted"
            with self._lock:
                self._overflow_dropped += 1
            if hasattr(ev_q, "release_claim"):
                ev_q.release_claim(rfq_id)
            return "full"

        status = self._put_rfq_status(
            item,
            klass=klass,
            sort_key=sort_key,
            deadline=deadline,
            earliest_start=earliest_start,
            sampled=sampled,
            would_exclude=would_exclude,
            timeout=timeout,
        )
        if status == "enqueued":
            if verdict is not None:
                with self._lock:
                    if would_exclude is not None:
                        self._bump_admission_locked(minute_ts, "audit_would_exclude_admitted")
                    if not verdict.resolved:
                        self._bump_admission_locked(minute_ts, "admitted_unknown")
                    elif verdict.klass == 1:
                        self._bump_admission_locked(minute_ts, "admitted_class1")
                    else:
                        self._bump_admission_locked(minute_ts, "admitted_class0")
            return "enqueued"
        with self._lock:
            if status == "stale":
                self._bump_admission_locked(minute_ts, "stale_at_intake")
            elif status == "deleted":
                self._bump_admission_locked(minute_ts, "rfq_deleted_evicted")
            else:
                self._overflow_dropped += 1
        return status


class IntakeOutcomeSink:
    """Thread-safe hand-off of intake outcomes from the drain thread to the main loop."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._claims: list[dict] = []
        self._dups: list[dict] = []
        self._fast_abstains: list[dict] = []

    def add_claim(self, entry: dict) -> None:
        with self._lock:
            self._claims.append(entry)

    def add_dup(self, entry: dict) -> None:
        with self._lock:
            self._dups.append(entry)

    def add_fast_abstain(self, entry: dict) -> None:
        with self._lock:
            self._fast_abstains.append(entry)

    def drain(self) -> dict:
        with self._lock:
            out = {
                "claims": self._claims,
                "dups": self._dups,
                "fast_abstains": self._fast_abstains,
            }
            self._claims = []
            self._dups = []
            self._fast_abstains = []
        return out

    def __len__(self) -> int:
        with self._lock:
            return len(self._claims) + len(self._dups) + len(self._fast_abstains)


class IntakeDrain:
    """Dedicated intake thread: processes raw rfq_created frames off the WS thread."""

    def __init__(
        self,
        process_fn=None,
        *,
        maxsize: int = 50_000,
        log_fn=None,
        newest_first: bool = False,
    ):
        self.process_fn = process_fn
        self._maxsize = int(maxsize)
        self._newest_first = bool(newest_first)
        if self._newest_first:
            self._queue: queue.Queue | None = None
            self._cond: threading.Condition | None = threading.Condition()
            self._heap: list[tuple[float, int, object]] = []
            self._seq = 0
        else:
            self._queue = queue.Queue(maxsize=self._maxsize)
            self._cond = None
            self._heap = []
            self._seq = 0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.dropped = 0
        self.errors = 0
        self._log = log_fn or (lambda *a, **kw: None)

    @staticmethod
    def _extract_event_ts(item) -> float:
        try:
            if not isinstance(item, tuple) or len(item) != 3:
                return 0.0
            raw_ts = item[2]
            if isinstance(raw_ts, bool) or not isinstance(raw_ts, (int, float)):
                return 0.0
            val = float(raw_ts)
            return val if math.isfinite(val) else 0.0
        except Exception:  # noqa: BLE001 -- never raise in submit
            return 0.0

    def qsize(self) -> int:
        if self._newest_first:
            assert self._cond is not None
            with self._cond:
                return len(self._heap)
        assert self._queue is not None
        return self._queue.qsize()

    def submit(self, item) -> bool:
        if self._newest_first:
            event_ts = self._extract_event_ts(item)
            assert self._cond is not None
            with self._cond:
                if self._maxsize > 0 and len(self._heap) >= self._maxsize:
                    self.dropped += 1
                    return False
                self._seq += 1
                heapq.heappush(self._heap, (-event_ts, self._seq, item))
                self._cond.notify()
                return True
        assert self._queue is not None
        try:
            self._queue.put_nowait(item)
            return True
        except queue.Full:
            self.dropped += 1
            return False

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._run, name="s2-intake-drain", daemon=True
        )
        self._thread.start()

    def _run(self) -> None:
        while True:
            if self._newest_first:
                assert self._cond is not None
                with self._cond:
                    if not self._heap:
                        if self._stop.is_set():
                            return
                        self._cond.wait(timeout=0.05)
                        if not self._heap:
                            continue
                    _neg_ts, _seq, item = heapq.heappop(self._heap)
            else:
                assert self._queue is not None
                if self._stop.is_set() and self._queue.empty():
                    return
                try:
                    item = self._queue.get(timeout=0.05)
                except queue.Empty:
                    continue
            try:
                if self.process_fn is not None:
                    self.process_fn(item)
            except Exception as exc:  # noqa: BLE001 -- never die
                self.errors += 1
                try:
                    self._log("error", "intake_drain_process_failed", error=repr(exc))
                except Exception:  # noqa: BLE001
                    pass

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._newest_first and self._cond is not None:
            with self._cond:
                self._cond.notify_all()
        if self._thread is not None:
            self._thread.join(timeout=timeout)


def flush_prefilter_minutes(
    prefilter: WSEventPrefilter,
    funnel: FunnelStore | None,
    *,
    now: float | None = None,
    include_partial: bool = False,
    log_fn: Callable[..., None] | None = None,
) -> bool:
    """Flush aggregated pre-filter skip counts into `FunnelStore.bump_minute`.

    Returns True while funnel flushing remains enabled, or False if disabled
    after an error (mirroring `ParticipationRunner._disable_funnel`).
    """
    if funnel is None:
        return False
    before_minute = None if include_partial else (int((time.time() if now is None else now) // 60) * 60)
    counts = prefilter.drain_minute_counts(before_minute=before_minute)
    if not counts:
        return True
    try:
        for minute_ts, (non_nba, unparsed) in sorted(counts.items()):
            if non_nba or unparsed:
                funnel.bump_minute(minute_ts, non_nba=non_nba, unparsed=unparsed)
    except Exception as exc:  # noqa: BLE001
        if log_fn is not None:
            try:
                log_fn(
                    "warning", "funnel_disabled",
                    op="flush_prefilter_minutes",
                    error_type=type(exc).__name__,
                    detail=str(exc)[:200],
                )
            except Exception:  # noqa: BLE001
                pass
        return False
    return True


def extract_execution_fields(
    msg: dict,
    quote_row: dict,
    accepted_side_hint: str | None = None,
) -> tuple[str, str, float, float, float | None]:
    """Extract `(venue_execution_id, side, price, quantity, fee_actual)` from `quote_executed`.

    `fee_actual` is taken ONLY from an explicit fee field present in `msg`; if absent,
    returns `None` (never invented or estimated — the frozen Engine treats an unreported
    fee as a kill condition by design).
    """
    venue_execution_id = str(
        msg.get("order_id") or msg.get("execution_id") or msg.get("trade_id") or ""
    )
    side = str(
        msg.get("accepted_side") or msg.get("side") or accepted_side_hint or quote_row.get("side") or ""
    ).lower()

    price: float | None = None
    if side == "no":
        price = _float_or_none(msg.get("no_bid_dollars"))
    elif side == "yes":
        price = _float_or_none(msg.get("yes_bid_dollars"))
    if price is None:
        price = _float_or_none(msg.get("price_dollars"))
    if price is None:
        price = _float_or_none(msg.get("price"))
    if price is None:
        price = float(quote_row["price"])

    quantity: float | None = None
    for key in _QTY_KEYS:
        if key in msg and msg.get(key) is not None:
            quantity = _float_or_none(msg.get(key))
            if quantity is not None:
                break
    if quantity is None:
        quantity = float(quote_row["quantity"])

    fee_actual: float | None = None
    for key in _FEE_KEYS:
        if key in msg and msg.get(key) is not None:
            fee_actual = _float_or_none(msg.get(key))
            break

    return venue_execution_id, side, price, quantity, fee_actual


# ---- Jan 17, 2027 quote stop (Amendment 2026-12-27, Luc-authorized) -------------------
# The frozen terms stop quotes at 2027-01-17T23:59Z. S1 and S2 enforce that stop in
# code (S1TransportGuard / S2TransportGuard, plus decide-level checks); this arm had
# no stop anywhere in its send path (gate-map row 44), so a guard-restarted runner
# would have kept transmitting past the stop. The guard below mirrors the S1/S2
# mechanism at this arm's transport boundary; no frozen-six file changes.
QUOTES_STOP_UTC = "2027-01-17T23:59Z"
QUOTES_STOP_TS = datetime(2027, 1, 17, 23, 59, 0, tzinfo=timezone.utc).timestamp()


class ControlQuotesStopped(RuntimeError):
    """Raised by `QuotesStopTransportGuard` when `send_quote` is attempted at/after `QUOTES_STOP_TS`."""


class QuotesStopTransportGuard:
    """Transport wrapper enforcing the frozen Jan 17, 2027 quote stop before `send_quote`.

    The clock is re-read immediately before the venue call; at/after the stop the send
    raises and the frozen Engine treats the exception as SEND_UNCERTAIN and pauses
    sends, so the venue never sees the quote (the same fail-closed outcome the S1
    guard relies on). Deletes and confirms pass through untouched: the stop blocks
    new transmissions only, and pre-stop quotes still need their cancels/confirms.
    """

    def __init__(self, transport, *, clock=time.time, stop_ts: float = QUOTES_STOP_TS):
        self._transport = transport
        self._clock = clock
        self._stop_ts = float(stop_ts)

    @property
    def last_429(self):
        return getattr(self._transport, "last_429", None)

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        now = float(self._clock())
        if now >= self._stop_ts:
            raise ControlQuotesStopped(
                f"quotes stopped at {QUOTES_STOP_UTC}; send_quote blocked for {rfq_id}"
            )
        return self._transport.send_quote(rfq_id, yes_bid, no_bid)

    def delete_quote(self, venue_quote_id: str):
        return self._transport.delete_quote(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        return self._transport.confirm_quote(venue_quote_id, rfq_id)


# --- ESPN snapshot-age gate (gate-map row 43; B6 gate-proofing, Dec 28, 2026) -------
# Luc authorized this fix Dec 28, 2026, 21:44 CT. Legs must be built from a
# CURRENT ESPN snapshot: the poller keeps serving its last good snapshot after
# poll failures, so without an age check a basket can be priced off hours-old
# game state. The bound mirrors TipoffGate's default max_snapshot_age_sec in
# mlb/execution/kalshi/espn_tipoff.py (180 s, fail-closed: no snapshot, or a
# fetched_at of 0.0 from a poller that has never fetched, is stale).
ESPN_SNAPSHOT_MAX_AGE_SEC = 180.0
R_ESPN_SNAPSHOT_STALE = "ABSTAIN_ESPN_SNAPSHOT_STALE"


def _espn_snapshot_age_sec(snap, now: float) -> float | None:
    """Age of an ESPN GameStateSnapshot at `now`; None when there is no snapshot."""
    if snap is None:
        return None
    return float(now) - float(snap.fetched_at)


def _espn_snapshot_stale(snap, now: float) -> bool:
    """Fail-closed TipoffGate age semantics: missing or over-age snapshot is stale."""
    age = _espn_snapshot_age_sec(snap, now)
    return age is None or age > ESPN_SNAPSHOT_MAX_AGE_SEC


class ParticipationRunner:
    """Testable event-handling core for the frozen mak02_nearfair_participation_v1 Engine."""

    def __init__(
        self,
        *,
        engine: Engine,
        journal: Journal,
        tape: TapeConsensus,
        espn_state: Callable[[], object],
        client=None,
        transport: KalshiRFQTransport | None = None,
        rfq_cache: dict[str, dict] | None = None,
        cfg: cand.CandidateConfig | None = None,
        log_fn: Callable[..., None] | None = None,
        clock: Callable[[], float] = time.time,
        funnel: FunnelStore | FunnelWriter | None = None,
        fee_reconciler: FeeReconciler | None = None,
        known_rfqs: KnownRFQSet | None = None,
        metrics: MetricsRecorder | None = None,
        funnel_retention: bool = False,
    ):
        self.engine = engine
        self.journal = journal
        self.tape = tape
        self._espn_state = espn_state
        self.client = client
        self.transport = transport
        self.rfq_cache: dict[str, dict] = {} if rfq_cache is None else rfq_cache
        self.cfg = cfg or engine.cfg
        self._log = log_fn if log_fn is not None else (lambda *a, **kw: None)
        self._clock = clock
        self.funnel = funnel
        self._funnel_enabled = funnel is not None
        self._funnel_state: dict[str, tuple[float, list[dict], int]] = {}
        self._funnel_pending_recs: dict[str, dict] = {}
        self._funnel_bumped: set[str] = set()
        self.fee_reconciler = fee_reconciler
        self.known_rfqs = known_rfqs
        self.metrics = metrics
        self.funnel_retention = bool(funnel_retention)

        # In-memory hot caches for the 3 s confirm window (no disk I/O on quote_accepted).
        self._rfq_leg_specs: dict[str, list[tuple[str, str, str]]] = {}
        self._accepted_side: dict[str, str] = {}
        self._last_fair_pushed: dict[str, float] = {}

        self.counters: dict[str, int] = {
            "rfqs_seen": 0,
            "skipped_non_nba": 0,
            "skipped_unmapped": 0,
            "skipped_no_espn": 0,
            "skipped_espn_snapshot_stale": 0,
            "skipped_stale": 0,
            "quotes_sent": 0,
            "executions": 0,
        }

    def _check_429(self) -> None:
        if self.transport is not None and self.transport.last_429 is not None:
            exc = self.transport.last_429
            self._log("error", "kalshi_429", error_type=type(exc).__name__, detail=str(exc)[:200])
            raise RateLimitStop(f"Kalshi HTTP 429 hard stop: {exc}")

    def _cache_rfq(self, parsed: dict) -> None:
        rfq_id = parsed["rfq_id"]
        if len(self.rfq_cache) >= _RFQ_CACHE_LIMIT and rfq_id not in self.rfq_cache:
            oldest = next(iter(self.rfq_cache))
            self.rfq_cache.pop(oldest, None)
            self._rfq_leg_specs.pop(oldest, None)
        self.rfq_cache[rfq_id] = parsed

    def _resolve_quote_by_venue_id(self, venue_quote_id: str) -> dict | None:
        if not venue_quote_id:
            return None
        for q in self.journal.quotes_in(_RESOLVABLE_STATES):
            if q.get("venue_quote_id") == venue_quote_id:
                return q
        return None

    def _leg_specs_for_rfq(self, rfq_id: str) -> list[tuple[str, str, str]]:
        specs = self._rfq_leg_specs.get(rfq_id)
        if specs is not None:
            return specs
        dec = self.journal.decision_for_rfq(rfq_id)
        if dec and dec.get("legs"):
            specs = [
                (str(l.get("ticker") or ""), str(l.get("side") or "").lower(), str(l.get("game_key") or ""))
                for l in dec["legs"]
            ]
            self._rfq_leg_specs[rfq_id] = specs
            return specs
        return []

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

    def _basket_state_for_rfq(self, rfq_id: str, now: float) -> tuple[float | None, bool, bool]:
        specs = self._leg_specs_for_rfq(rfq_id)
        if not specs:
            return None, False, False
        snap = self._espn_state()
        stubs: list[cand.LegInput] = []
        inputs_fresh = True
        game_ok = snap is not None
        for ticker, side, game_key in specs:
            tape_res = self.tape.leg(ticker)
            if tape_res is None:
                return None, False, False
            p_cons_yes, source_ts, _bb_event = tape_res
            # Two-sided, matching candidate.decide (audit decision item 7):
            # a future source_ts is not fresh either.
            if (
                now - source_ts > self.cfg.max_leg_input_age_sec + 1e-9
                or source_ts - now > 1e-9
            ):
                inputs_fresh = False
            if game_ok:
                gs = _espn_game_state(snap, game_key)
                if gs is None or str(gs.state).lower() != "pre":
                    game_ok = False
            stubs.append(cand.LegInput(
                ticker=ticker,
                side=side,
                sport="nba",
                game_key=game_key,
                p_cons_yes=p_cons_yes,
                source_ts=source_ts,
                game_start_ts=0.0,
            ))
        fair_now = cand.consensus_no_fair(stubs)
        return fair_now, inputs_fresh, game_ok

    def _disable_funnel(self, exc: Exception, op: str) -> None:
        if self._funnel_enabled:
            self._funnel_enabled = False
            self._funnel_state.clear()
            self._funnel_pending_recs.clear()
            self._funnel_bumped.clear()
            try:
                self._log(
                    "warning", "funnel_disabled",
                    op=op, error_type=type(exc).__name__, detail=str(exc)[:200],
                )
            except Exception:  # noqa: BLE001
                pass

    def _funnel_bump_minute(self, ts: float, *, non_nba: int = 0, unparsed: int = 0) -> None:
        if not self._funnel_enabled or self.funnel is None:
            return
        try:
            self.funnel.bump_minute(int(ts // 60) * 60, non_nba=non_nba, unparsed=unparsed)
        except Exception as exc:  # noqa: BLE001
            self._disable_funnel(exc, "bump_minute")

    def _funnel_record_nba(
        self,
        parsed: dict,
        raw_legs: list[dict],
        snap,
        received_ts: float | None,
        entry_ts: float,
        latency_base: float,
        admission: dict | None = None,
    ) -> None:
        if not self._funnel_enabled or self.funnel is None:
            return
        try:
            rfq_id = parsed["rfq_id"]
            contracts_raw = parsed["contracts"]
            resolved_qty, qty_status = quantity_status_for(contracts_raw, parsed["target_cost_dollars"])
            leg_count = len(raw_legs)
            game_keys: list[str | None] = []
            starts: list[float] = []
            priced_legs: list[cand.LegInput] = []
            book_counts: list[int] = []
            for raw_leg in raw_legs:
                ticker = raw_leg["market_ticker"]
                side = raw_leg["side"]
                detail = self.tape.leg_detail(ticker)
                if detail is None:
                    game_keys.append(None)
                    continue
                p_cons_yes, source_ts, bb_event, n_books = detail
                gk = bb_event_to_game_key(bb_event)
                game_keys.append(gk)
                if gk and snap is not None:
                    gs = _espn_game_state(snap, gk)
                    if gs is not None and gs.start_ts is not None:
                        starts.append(gs.start_ts)
                book_counts.append(n_books)
                priced_legs.append(cand.LegInput(
                    ticker=ticker,
                    side=side,
                    sport="nba",
                    game_key=gk or "",
                    p_cons_yes=p_cons_yes,
                    source_ts=source_ts,
                    game_start_ts=0.0,
                ))
            cross_game = cross_game_flag(game_keys, leg_count)
            earliest_start = min(starts) if starts else None
            tts_sec = (earliest_start - entry_ts) if earliest_start is not None else None
            coverage = 1 if (leg_count > 0 and len(priced_legs) == leg_count) else 0
            min_books = min(book_counts) if coverage == 1 else None
            fair_no = cand.consensus_no_fair(priced_legs) if coverage == 1 else None
            hyp_price = (
                cand.nearest_tick_ties_down(fair_no, self.cfg.tick)
                if fair_no is not None else None
            )
            band_hyp = band_hypothetical(hyp_price, self.cfg)
            sampled = bool((admission or {}).get("sampled"))
            would_exclude = (admission or {}).get("would_exclude")
            elig = [
                {"check": "sport", "result": "nba"},
                {"check": "quantity", "result": qty_status, "value": resolved_qty},
            ]
            if would_exclude:
                elig.append({
                    "check": "admission_filter",
                    "result": f"would_exclude_{would_exclude}",
                    "sampled": True,
                })
            rec = {
                "rfq_id": rfq_id,
                "first_seen_ts": entry_ts,
                "received_ts": received_ts,
                "market_ticker": parsed["market_ticker"],
                "contracts_raw": contracts_raw,
                "resolved_quantity": resolved_qty,
                "quantity_status": qty_status,
                "leg_count": leg_count,
                "legs_json": json.dumps(raw_legs),
                "game_keys_json": json.dumps(game_keys),
                "cross_game": cross_game,
                "earliest_start_ts": earliest_start,
                "time_to_start_sec": tts_sec,
                "tts_bin": tts_bin(tts_sec),
                "consensus_coverage": coverage,
                "min_books": min_books,
                "fair_no": fair_no,
                "hypothetical_price": hyp_price,
                "band_hypothetical": band_hyp,
                "eligibility_json": json.dumps(elig),
                "audit_sample": 1 if sampled else 0,
                "target_cost_dollars": parsed["target_cost_dollars"],
                "target_cost_excludes_fees": parsed.get("target_cost_excludes_fees"),
            }
            if self.funnel_retention and not retention_protected(rec) and not sampled:
                excl = parsed.get("target_cost_excludes_fees")
                self.funnel.bump_class_count(
                    int(entry_ts // 60) * 60,
                    cross_game if cross_game is not None else -1,
                    quantity_class(resolved_qty),
                    coverage,
                    band_hyp or "none",
                    has_target_cost=1 if parsed["target_cost_dollars"] is not None else 0,
                    target_cost_excludes_fees=-1 if excl is None else int(excl),
                )
                self._funnel_pending_recs[rfq_id] = rec
                self._funnel_bumped.add(rfq_id)
                self._funnel_state[rfq_id] = (latency_base, elig, coverage)
                return
            inserted = self.funnel.record_rfq(rec)
            if inserted:
                self._funnel_state[rfq_id] = (latency_base, elig, coverage)
        except Exception as exc:  # noqa: BLE001
            self._disable_funnel(exc, "record_rfq")

    def _funnel_finish(
        self,
        rfq_id: str,
        eligibility_entry: dict | None,
        decision: cand.Decision | None = None,
        started: float | None = None,
    ) -> int | None:
        if not self._funnel_enabled or self.funnel is None:
            self._funnel_state.pop(rfq_id, None)
            self._funnel_bumped.discard(rfq_id)
            self._funnel_pending_recs.pop(rfq_id, None)
            return None
        try:
            state = self._funnel_state.pop(rfq_id, None)
            was_bumped = rfq_id in self._funnel_bumped
            if was_bumped:
                self._funnel_bumped.discard(rfq_id)
                pending_rec = self._funnel_pending_recs.pop(rfq_id, None)
            else:
                pending_rec = None
            if state is None:
                return None
            state_started, elig, coverage = state
            if was_bumped:
                if decision is None:
                    return coverage
                if pending_rec is not None:
                    self.funnel.record_rfq(pending_rec)
                    excl = pending_rec["target_cost_excludes_fees"]
                    self.funnel.bump_class_count(
                        int(pending_rec["first_seen_ts"] // 60) * 60,
                        pending_rec["cross_game"] if pending_rec["cross_game"] is not None else -1,
                        quantity_class(pending_rec["resolved_quantity"]),
                        pending_rec["consensus_coverage"],
                        pending_rec["band_hypothetical"] or "none",
                        n=-1,
                        has_target_cost=1 if pending_rec["target_cost_dollars"] is not None else 0,
                        target_cost_excludes_fees=-1 if excl is None else int(excl),
                    )
            if eligibility_entry is not None:
                elig.append(eligibility_entry)
            base_ts = state_started if state_started is not None else started
            done_ts = self._clock()
            latency_ms = max(0.0, (done_ts - base_ts) * 1000.0) if base_ts is not None else None
            fields: dict = {
                "eligibility_json": json.dumps(elig),
                "decision_latency_ms": latency_ms,
            }
            if decision is not None:
                fields["decision_action"] = decision.action
                fields["decision_reason"] = decision.reason
                fields["decision_arm"] = decision.arm
                fields["decision_band"] = decision.band
            self.funnel.update_decision(rfq_id, fields)
            return coverage
        except Exception as exc:  # noqa: BLE001
            self._disable_funnel(exc, "update_decision")
            return None

    def flush_funnel(self) -> bool:
        """Commit any deferred funnel writes; disable funnel on failure."""
        if not self._funnel_enabled or self.funnel is None:
            return False
        if isinstance(self.funnel, FunnelWriter):
            self.funnel.flush()
            if self.funnel.failed is not None and self._funnel_enabled:
                self._disable_funnel(self.funnel.failed, "writer")
            return self.funnel.failed is None
        try:
            self.funnel.flush()
            return True
        except Exception as exc:  # noqa: BLE001
            self._disable_funnel(exc, "flush")
            return False

    def funnel_sweep(self, now: float | None = None) -> int:
        """Sample basket NO fair from the tape for pending funnel rows."""
        if not self._funnel_enabled or self.funnel is None:
            return 0
        now = self._clock() if now is None else now
        try:
            pending = self.funnel.pending_samples(now)
            recorded = 0
            for row in pending:
                samples_done = int(row.get("samples_done", 0))
                if samples_done < 0 or samples_done >= len(SAMPLE_COLUMNS):
                    continue
                which = SAMPLE_COLUMNS[samples_done]
                legs = json.loads(row.get("legs_json") or "[]")
                stubs: list[cand.LegInput] = []
                priceable = bool(legs)
                for leg in legs:
                    ticker = str(leg.get("market_ticker") or leg.get("ticker") or "")
                    side = str(leg.get("side") or "").lower()
                    tape_res = self.tape.leg(ticker)
                    if tape_res is None:
                        priceable = False
                        break
                    p_cons_yes, source_ts, _bb_event = tape_res
                    stubs.append(cand.LegInput(
                        ticker=ticker,
                        side=side,
                        sport="nba",
                        game_key="",
                        p_cons_yes=p_cons_yes,
                        source_ts=source_ts,
                        game_start_ts=0.0,
                    ))
                fair = cand.consensus_no_fair(stubs) if priceable else None
                self.funnel.record_sample(row["rfq_id"], which, fair)
                recorded += 1
            return recorded
        except Exception as exc:  # noqa: BLE001
            self._disable_funnel(exc, "funnel_sweep")
            return 0

    def handle_event(
        self,
        typ: str,
        msg: dict,
        received_ts: float | None = None,
        admission: dict | None = None,
    ):
        if typ == "rfq_created":
            return self.on_rfq_created(msg, received_ts=received_ts, admission=admission)
        if typ == "quote_accepted":
            if self.fee_reconciler is not None and self.fee_reconciler.paused:
                self._log(
                    "info", "quote_accepted_paused",
                    quote_id=str(msg.get("quote_id") or msg.get("id") or ""),
                )
                return "PAUSED"
            return self.on_quote_accepted(msg, received_ts=received_ts)
        if typ == "quote_executed":
            return self.on_quote_executed(msg, received_ts=received_ts)
        if typ == "rfq_deleted":
            return self.on_rfq_deleted(msg, received_ts=received_ts)
        return None

    def on_rfq_created(
        self,
        msg: dict,
        received_ts: float | None = None,
        admission: dict | None = None,
    ) -> cand.Decision | None:
        entry_ts = self._clock()
        latency_base = entry_ts if received_ts is None else received_ts
        self.counters["rfqs_seen"] += 1
        parsed = parse_rfq_msg(msg)
        if parsed is None:
            self._funnel_bump_minute(entry_ts, unparsed=1)
            return None
        rfq_id = parsed["rfq_id"]
        self._cache_rfq(parsed)

        raw_legs = parsed["legs"]
        if not raw_legs or any(not l["event_ticker"].startswith("KXNBA") for l in raw_legs):
            self.counters["skipped_non_nba"] += 1
            self._funnel_bump_minute(entry_ts, non_nba=1)
            return None

        if self.known_rfqs is not None:
            self.known_rfqs.add(rfq_id)

        snap = self._espn_state()
        self._funnel_record_nba(
            parsed, raw_legs, snap, received_ts, entry_ts, latency_base,
            admission=admission,
        )

        gate_now = self._clock()
        snap_age = _espn_snapshot_age_sec(snap, gate_now)
        if _espn_snapshot_stale(snap, gate_now):
            existing = self.journal.decision_for_rfq(rfq_id)
            if existing is not None:
                return cand.Decision(existing["action"], existing["reason"], rfq_id)
            decision = cand.Decision(
                cand.ABSTAIN, R_ESPN_SNAPSHOT_STALE, rfq_id, component_games=())
            self.journal.record_decision(decision, [], gate_now)
            self._journal_espn_snapshot(rfq_id, snap, snap_age, gate_now, decision)
            self.counters["skipped_espn_snapshot_stale"] += 1
            self._log(
                "info", "rfq_skipped", rfq_id=rfq_id, action="ABSTAIN",
                reason=R_ESPN_SNAPSHOT_STALE, espn_snapshot_age_sec=snap_age,
            )
            self._funnel_finish(
                rfq_id,
                {"check": "espn_snapshot_age", "result": R_ESPN_SNAPSHOT_STALE},
                decision=decision,
                started=latency_base,
            )
            return decision

        if self.fee_reconciler is not None and self.fee_reconciler.paused:
            self._funnel_finish(
                rfq_id,
                {"check": "fee_pause", "result": "paused_fee_reconciliation"},
                decision=None,
                started=latency_base,
            )
            return None

        leg_inputs: list[cand.LegInput] = []
        leg_specs: list[tuple[str, str, str]] = []
        for raw_leg in raw_legs:
            ticker = raw_leg["market_ticker"]
            side = raw_leg["side"]
            tape_res = self.tape.leg(ticker)
            if tape_res is None:
                self.counters["skipped_unmapped"] += 1
                self._log("debug", "rfq_skipped", rfq_id=rfq_id, action="SKIP", reason="UNMAPPED_LEG", ticker=ticker)
                self._funnel_finish(
                    rfq_id,
                    {"check": "runner_filter", "result": "UNMAPPED_LEG"},
                    decision=None,
                    started=latency_base,
                )
                return None
            p_cons_yes, source_ts, bb_event = tape_res
            game_key = bb_event_to_game_key(bb_event)
            if not game_key:
                self.counters["skipped_unmapped"] += 1
                self._log("debug", "rfq_skipped", rfq_id=rfq_id, action="SKIP", reason="BAD_GAME_KEY", bb_event=bb_event)
                self._funnel_finish(
                    rfq_id,
                    {"check": "runner_filter", "result": "BAD_GAME_KEY"},
                    decision=None,
                    started=latency_base,
                )
                return None
            gs = _espn_game_state(snap, game_key)
            if gs is None:
                self.counters["skipped_no_espn"] += 1
                self._log("debug", "rfq_skipped", rfq_id=rfq_id, action="SKIP", reason="NO_ESPN_STATE", game_key=game_key)
                self._funnel_finish(
                    rfq_id,
                    {"check": "runner_filter", "result": "NO_ESPN_STATE"},
                    decision=None,
                    started=latency_base,
                )
                return None
            leg_inputs.append(cand.LegInput(
                ticker=ticker,
                side=side,
                sport="nba",
                game_key=game_key,
                p_cons_yes=p_cons_yes,
                source_ts=source_ts,
                game_start_ts=gs.start_ts,
                game_status=map_espn_status(gs.state),
                player_norm=self.tape.player_for(ticker),
                event_ticker=raw_leg["event_ticker"] or None,
            ))
            leg_specs.append((ticker, side, game_key))

        self._rfq_leg_specs[rfq_id] = leg_specs
        rfq_input = cand.RFQInput(
            rfq_id=rfq_id,
            market_ticker=parsed["market_ticker"],
            legs=tuple(leg_inputs),
            contracts=parsed["contracts"],
            target_cost_dollars=parsed["target_cost_dollars"],
        )
        now = self._clock()
        # The pricing snapshot for this decision was assembled in the leg
        # loop directly above, at handler time: legs are priced from the
        # live tape and ESPN state as of `now`. The engine's
        # snapshot-to-transmission guard (250ms) bounds assembly-to-send
        # latency, so snapshot_ts is this assembly time -- NOT the RFQ's
        # websocket receipt time. The pre-fix wiring passed receipt time,
        # so the guard measured receipt-to-decision latency (funnel median
        # 17.7s, p95 94.6s) and would have aborted every quote the control
        # ever produced as a "stale snapshot"; it never fired only because
        # the control has never produced one (gate-integrity audit,
        # Dec 26, 2026, decision item 6; the same defect S2 had fixed
        # earlier that day). Constituent freshness is enforced
        # independently by candidate.decide's leg-age check. Luc
        # authorized the fix Dec 26, 20:31 CT.
        snapshot_ts = now
        decision = self.engine.process_rfq(rfq_input, snapshot_ts=snapshot_ts, now=now)
        self._journal_espn_snapshot(rfq_id, snap, snap_age, now, decision)
        self._check_429()
        if self.metrics is not None:
            deadline = (
                min(l.game_start_ts for l in leg_inputs) - self.cfg.timing_min_minutes * 60.0
                if leg_inputs
                else (admission or {}).get("deadline")
            )
            self.metrics.record_decision(rfq_id, now, deadline)
        would_exclude = (admission or {}).get("would_exclude")
        if would_exclude and decision is not None:
            reason = decision.reason
            hard = (decision.action != cand.ABSTAIN) or (reason in _POST_GATES)
            suspect = (reason == cand.R_FRESHNESS)
            if hard:
                if self.metrics is not None:
                    self.metrics.record_audit_false_exclusion(hard=True)
                self._log(
                    "error", "audit_false_exclusion",
                    rfq_id=rfq_id,
                    would_exclude=would_exclude,
                    decision_reason=reason,
                    decision_action=decision.action,
                )
            elif suspect:
                if self.metrics is not None:
                    self.metrics.record_audit_false_exclusion(hard=False)
                self._log(
                    "warning", "audit_false_exclusion_suspect",
                    rfq_id=rfq_id,
                    would_exclude=would_exclude,
                    decision_reason=reason,
                )
        if decision.reason == cand.R_FRESHNESS:
            self.counters["skipped_stale"] += 1
        q = self.journal.quote_for_rfq(rfq_id)
        if q is not None and q["state"] in (Q_SENT, Q_ACKED, Q_SEND_UNCERTAIN):
            self.counters["quotes_sent"] += 1
        self._log("debug", "rfq_decision", rfq_id=rfq_id, action=decision.action, reason=decision.reason)
        self._funnel_finish(
            rfq_id,
            {"check": "engine_decision", "result": decision.reason},
            decision=decision,
            started=latency_base,
        )
        return decision

    def deliver_execution(
        self,
        quote_row: dict,
        fields: tuple[str, str, float, float, float | None],
        now: float,
        source: str,
    ) -> str:
        """Deliver an extracted execution to the Engine, or pause for fee reconciliation."""
        venue_exec_id, side, price, quantity, fee_actual = fields
        quote_id = quote_row["quote_id"]

        if fee_actual is None and self.engine.armed and self.fee_reconciler is not None:
            try:
                entry = self.fee_reconciler.begin(quote_row, fields, now)
                for rq in self.journal.quotes_in(_RESTING_STATES):
                    if rq["quote_id"] == quote_id:
                        continue
                    self.engine.request_cancel(rq["quote_id"], "fee_reconciliation_pause", now=now)
                self._log(
                    "error", "fee_reconciliation_pause",
                    quote_id=quote_id,
                    rfq_id=quote_row.get("rfq_id"),
                    source=source,
                    fee_reserve=entry["fee_reserve"],
                    loss_reserve=entry["loss_reserve"],
                    deadline_ts=entry["deadline_ts"],
                )
                return "PAUSED_FEE_RECONCILIATION"
            except Exception as exc:  # noqa: BLE001 -- fail closed into frozen kill
                self._log(
                    "error", "fee_reconciliation_pause_failed",
                    quote_id=quote_id, source=source, error_type=type(exc).__name__,
                )
                res = self.engine.on_execution(
                    quote_id, venue_exec_id, side, price, quantity, None, now=now
                )
                if self.journal.killed:
                    self.fee_reconciler.clear()
                return res

        res = self.engine.on_execution(
            quote_id, venue_exec_id, side, price, quantity, fee_actual, now=now
        )
        if res.startswith("pos:"):
            self.counters["executions"] += 1
        if self.journal.killed and self.fee_reconciler is not None:
            self.fee_reconciler.clear()
        return res

    def fee_reconcile_sweep(self, now: float | None = None) -> int:
        """Poll REST executed quotes to resolve pending fee-less executions."""
        if self.fee_reconciler is None or not self.fee_reconciler.paused:
            return 0
        now = self._clock() if now is None else now
        cache_loaded = False
        load_error: Exception | None = None
        rows_by_vid: dict[str, dict] = {}

        def _load_executed() -> dict[str, dict]:
            nonlocal cache_loaded, load_error
            if cache_loaded:
                if load_error is not None:
                    raise load_error
                return rows_by_vid
            cache_loaded = True
            if self.client is None or not hasattr(self.client, "get_quotes"):
                return rows_by_vid
            try:
                rows = self.client.get_quotes(status="executed") or []
            except KalshiAPIError as exc:
                if exc.status == 429:
                    self._log("error", "kalshi_429", error_type=type(exc).__name__, source="fee_reconcile")
                    rl = RateLimitStop(f"Kalshi HTTP 429 during fee_reconcile: {exc}")
                    load_error = rl
                    raise rl from exc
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

        resolved = self.fee_reconciler.sweep(now, _fetch_fields)
        for entry, outcome, fee in resolved:
            quote_id = entry["quote_id"]
            attempts_n = len(entry["attempts"])
            if outcome == "reconciled":
                delay_sec = max(0.0, now - entry["received_ts"])
                self.journal.event(
                    "fee_reconciled",
                    quote_id,
                    {"fee_actual": fee, "delay_sec": delay_sec, "attempts": attempts_n},
                    now,
                )
                res = self.engine.on_execution(
                    quote_id, entry["venue_execution_id"], entry["side"],
                    entry["price"], entry["quantity"], fee, now=now,
                )
                if res.startswith("pos:"):
                    self.counters["executions"] += 1
                self._log(
                    "info", "fee_reconciled",
                    quote_id=quote_id, rfq_id=entry["rfq_id"], action=res,
                    fee_actual=fee, delay_sec=delay_sec, attempts=attempts_n,
                )
            else:
                self.journal.event(
                    "fee_reconciliation_failed",
                    quote_id,
                    {"outcome": outcome, "attempts": attempts_n},
                    now,
                )
                res = self.engine.on_execution(
                    quote_id, entry["venue_execution_id"], entry["side"],
                    entry["price"], entry["quantity"], None, now=now,
                )
                self._log(
                    "error", "fee_reconciliation_failed",
                    quote_id=quote_id, rfq_id=entry["rfq_id"],
                    outcome=outcome, action=res, attempts=attempts_n,
                )
            if self.journal.killed:
                self.fee_reconciler.clear()
        return len(resolved)

    def cancel_all_resting(self, reason: str, now: float | None = None) -> int:
        """Cancel every resting quote without tripping the persistent kill switch."""
        now = self._clock() if now is None else now
        cancelled = 0
        for q in self.journal.quotes_in(_RESTING_STATES):
            res = self.engine.request_cancel(q["quote_id"], reason, now=now)
            if res != "IGNORED":
                cancelled += 1
        return cancelled

    def on_quote_accepted(self, msg: dict, received_ts: float | None = None) -> str:
        # Time-critical path (3 s confirm window): no network calls, no extra file I/O.
        venue_quote_id = str(msg.get("quote_id") or msg.get("id") or "")
        q = self._resolve_quote_by_venue_id(venue_quote_id)
        if q is None:
            return "IGNORED"
        accepted_side = str(msg.get("accepted_side") or msg.get("side") or "").lower()
        self._accepted_side[q["quote_id"]] = accepted_side
        now = self._clock()
        fair_now, inputs_fresh, game_ok = self._basket_state_for_rfq(q["rfq_id"], now)
        res = self.engine.on_quote_accepted(
            q["quote_id"], accepted_side, fair_now, inputs_fresh, game_ok, now=now
        )
        self._check_429()
        self._log("info", "quote_accepted", rfq_id=q["rfq_id"], action=res, side=accepted_side)
        return res

    def on_quote_executed(self, msg: dict, received_ts: float | None = None) -> str:
        venue_quote_id = str(msg.get("quote_id") or msg.get("id") or "")
        q = self._resolve_quote_by_venue_id(venue_quote_id)
        if q is None:
            return "IGNORED"
        now = self._clock()
        fields = extract_execution_fields(msg, q, self._accepted_side.get(q["quote_id"]))
        _venue_exec_id, side, price, quantity, fee_actual = fields
        res = self.deliver_execution(q, fields, now, source="ws")
        self._log(
            "info", "quote_executed",
            rfq_id=q["rfq_id"], action=res, side=side, price=price,
            quantity=quantity, fee_reported=(fee_actual is not None),
        )
        return res

    def on_rfq_deleted(self, msg: dict, received_ts: float | None = None) -> str:
        rfq_id = str(msg.get("id") or msg.get("rfq_id") or "")
        if not rfq_id:
            return "IGNORED"
        now = self._clock()
        if self._funnel_enabled and self.funnel is not None:
            try:
                self.funnel.mark_deleted(rfq_id, now)
            except Exception as exc:  # noqa: BLE001
                self._disable_funnel(exc, "mark_deleted")
        res = self.engine.on_rfq_deleted(rfq_id, now=now)
        if res != "IGNORED":
            self._log("debug", "rfq_deleted", rfq_id=rfq_id, action=res)
        return res

    def fair_update_sweep(self, now: float | None = None) -> int:
        now = self._clock() if now is None else now
        updates = 0
        for q in self.journal.quotes_in(_RESTING_STATES):
            rfq_id = q["rfq_id"]
            fair_now, _fresh, _game_ok = self._basket_state_for_rfq(rfq_id, now)
            if fair_now is None:
                continue
            last = self._last_fair_pushed.get(rfq_id)
            if last is None or abs(fair_now - last) > 1e-12:
                self._last_fair_pushed[rfq_id] = fair_now
                self.engine.on_fair_update(rfq_id, fair_now, now=now)
                self._check_429()
                updates += 1
        return updates

    def reconcile_rest(self, now: float | None = None, *, ws_connects: int = 0) -> None:
        """Reconcile resting local quotes against `client.get_quotes(status='open')`.
        Maps only unambiguous closed states; logs and skips anything ambiguous."""
        now = self._clock() if now is None else now
        if self.client is None or not hasattr(self.client, "get_quotes"):
            self._log("info", "ws_health", ws_connects=ws_connects)
            return
        local_active = self.journal.quotes_in(_RESTING_STATES + (Q_CANCEL_PENDING,))
        if not local_active:
            self._log("info", "ws_health", ws_connects=ws_connects, local_active=0)
            return
        try:
            open_quotes = self.client.get_quotes(status="open") or []
        except KalshiAPIError as exc:
            if exc.status == 429:
                self._log("error", "kalshi_429", error_type=type(exc).__name__, source="reconcile_open")
                raise RateLimitStop(f"Kalshi HTTP 429 during reconcile: {exc}") from exc
            self._log("warning", "reconcile_error", error_type=type(exc).__name__, ws_connects=ws_connects)
            return
        except Exception as exc:  # noqa: BLE001
            self._log("warning", "reconcile_error", error_type=type(exc).__name__, ws_connects=ws_connects)
            return

        open_ids = {str(item.get("id") or item.get("quote_id") or "") for item in open_quotes if isinstance(item, dict)}
        missing = [q for q in local_active if q.get("venue_quote_id") and q["venue_quote_id"] not in open_ids]
        self._log("info", "ws_health", ws_connects=ws_connects, local_active=len(local_active), missing_open=len(missing))
        if not missing:
            return

        # Fetch unambiguous closed statuses only when a local active quote disappeared from open.
        closed_by_id: dict[str, tuple[str, dict]] = {}
        for status in ("executed", "cancelled", "expired"):
            try:
                rows = self.client.get_quotes(status=status) or []
            except KalshiAPIError as exc:
                if exc.status == 429:
                    self._log("error", "kalshi_429", error_type=type(exc).__name__, source=f"reconcile_{status}")
                    raise RateLimitStop(f"Kalshi HTTP 429 during reconcile: {exc}") from exc
                self._log("warning", "reconcile_status_unavailable", status=status, error_type=type(exc).__name__)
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
                self.engine.on_cancel_ack(q["quote_id"], now=now)
            elif status == "expired":
                self.engine.on_rfq_deleted(q["rfq_id"], now=now)
            elif status == "executed":
                fields = extract_execution_fields(
                    row, q, self._accepted_side.get(q["quote_id"])
                )
                self.deliver_execution(q, fields, now, source="rest")
            else:
                self._log("warning", "reconcile_ambiguous", rfq_id=q["rfq_id"], local_state=q["state"], venue_status=status)

    def log_counters(self, *, ws_connects: int = 0) -> None:
        self._log("info", "counters", ws_connects=ws_connects, **self.counters)


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Live runner for frozen mak02_nearfair_participation_v1")
    p.add_argument("--env", choices=("production", "demo"), required=True,
                   help="Kalshi environment (required).")
    p.add_argument("--arm", action="store_true",
                   help="Arm live quote sending; omit for observation mode.")
    p.add_argument("--journal", default=DEFAULT_JOURNAL_PATH,
                   help="SQLite journal path (outside repo).")
    p.add_argument("--funnel", default=None,
                   help="Shadow SQLite funnel path (default: funnel.sqlite3 next to journal).")
    p.add_argument("--tape", default=DEFAULT_TAPE_PATH,
                   help="BestBook live normalized JSONL tape path.")
    p.add_argument("--log", default=None,
                   help="JSONL runner log path (default: runner.log next to journal).")
    return p


def _build_client(env: str, armed: bool, key_id: str, pem_bytes: bytes):
    if env == "production":
        if armed:
            client = RFQProdQuoteClient(key_id, pem_bytes)
            ws_env = PROD_QUOTES_ENV
        else:
            client = RFQReadOnlyClient(key_id, pem_bytes)
            ws_env = PROD_READONLY_ENV
    else:
        client = RFQClient("demo", key_id, pem_bytes)
        ws_env = "demo"
    # Constraint 4: a Kalshi 429 is a hard stop, never retry-loop around it.
    client.max_retries = 0
    return client, ws_env


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    journal_path = os.path.expanduser(args.journal)
    journal_dir = os.path.dirname(os.path.abspath(journal_path))
    funnel_path = os.path.expanduser(args.funnel) if args.funnel else os.path.join(
        journal_dir, "funnel.sqlite3"
    )
    status_path = os.path.join(journal_dir, "runner_status.json")
    tape_path = os.path.expanduser(args.tape)
    log_path = os.path.expanduser(args.log) if args.log else os.path.join(
        journal_dir, "runner.log"
    )
    os.makedirs(journal_dir, exist_ok=True)
    log_stream = open(os.devnull, "w", encoding="utf-8") if log_path else None
    logger = JsonLineLogger(log_path, stream=log_stream)

    # (1) Verify frozen manifest before anything else.
    if not manifest.verify():
        logger.log("error", "manifest_failed", message="MANIFEST DRIFT")
        logger.close()
        if log_stream is not None:
            log_stream.close()
        return 1

    # (2) Load credentials into memory only.
    try:
        key_id, pem_bytes = load_kalshi_credentials(args.env)
    except Exception as exc:  # noqa: BLE001
        logger.log("error", "credentials_failed", env=args.env, error_type=type(exc).__name__)
        logger.close()
        if log_stream is not None:
            log_stream.close()
        return 1

    # Open journal and check kill switch BEFORE arming.
    journal = Journal(journal_path)
    if journal.killed:
        logger.log(
            "warning", "journal_killed",
            env=args.env, journal=journal_path, reason=journal.kill_reason,
        )
        journal.close()
        logger.close()
        if log_stream is not None:
            log_stream.close()
        return 0

    # (3) Set arm flags ONLY when explicitly armed.
    if args.env == "production" and args.arm:
        os.environ[PROD_QUOTES_ARM_ENV] = "1"
        os.environ[ENABLE_ENV_FLAG] = "1"
    elif args.env == "demo" and args.arm:
        os.environ[ENABLE_ENV_FLAG] = "1"

    # (4) Construct client, transport, engine, tape, ESPN poller.
    client, ws_env = _build_client(args.env, bool(args.arm), key_id, pem_bytes)
    rfq_cache: dict[str, dict] = {}
    transport = KalshiRFQTransport(client, rfq_meta=rfq_cache.get)
    cfg = cand.CandidateConfig()
    risk_cfg = RiskConfig()
    engine = Engine(journal, cfg=cfg, risk_cfg=risk_cfg,
                    transport=QuotesStopTransportGuard(transport),
                    armed=bool(args.arm), env=os.environ)

    tape = TapeConsensus(tape_path)
    espn = EspnGameStatePoller(
        leagues=("nba",),
        poll_interval_sec=ESPN_POLL_INTERVAL_S,
        fetcher=fetch_espn_json,
    )
    espn.poll_once()
    espn.start()

    funnel: FunnelWriter | None = None
    try:
        funnel_store = FunnelStore(funnel_path, defer_commits=True)
        funnel = FunnelWriter(funnel_store)
    except Exception as exc:  # noqa: BLE001
        logger.log("warning", "funnel_disabled", op="init", error_type=type(exc).__name__, detail=str(exc)[:200])
        funnel = None
    fee_reconciler = FeeReconciler(journal, cfg)
    known_rfqs = KnownRFQSet()
    for q in journal.quotes_in(_RESTING_STATES):
        if q.get("rfq_id"):
            known_rfqs.add(str(q["rfq_id"]))
    metrics = MetricsRecorder()
    schedule_cache = GameScheduleCache()
    schedule_cache.update(build_schedule_mapping(tape, espn.snapshot()))

    runner = ParticipationRunner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=espn.snapshot,
        client=client,
        transport=transport,
        rfq_cache=rfq_cache,
        cfg=cfg,
        log_fn=logger.log,
        funnel=funnel,
        fee_reconciler=fee_reconciler,
        known_rfqs=known_rfqs,
        metrics=metrics,
        funnel_retention=True,
    )

    # (6) Startup summary.
    logger.log(
        "info", "startup",
        env=args.env,
        mode="armed" if engine.armed else "observation",
        journal=journal_path,
        tape=tape_path,
        manifest="OK",
        candidate_config=cfg.as_dict(),
        risk_config=risk_cfg.as_dict(),
    )

    # WebSocket stream in a daemon thread feeding a bounded deadline queue via a
    # socket-side pre-filter (all Engine calls stay on the main thread).
    ev_queue = DeadlineEventQueue(maxsize=WS_EVENT_QUEUE_MAXSIZE)
    prefilter = WSEventPrefilter(
        ev_queue,
        known_rfqs,
        log_fn=logger.log,
        schedule_cache=schedule_cache,
        admission_cfg=cfg,
    )
    private_key = load_private_key(pem_bytes)
    stream = KalshiRFQStream(
        ws_env, key_id, private_key,
        prefilter,
    )

    def _ws_thread_main() -> None:
        try:
            asyncio.run(stream.run())
        except Exception as exc:  # noqa: BLE001
            logger.log("error", "ws_thread_exit", error_type=type(exc).__name__)

    ws_thread = threading.Thread(target=_ws_thread_main, name="kalshi-rfq-ws", daemon=True)
    ws_thread.start()

    stop_requested = False

    def _handle_signal(_signum, _frame) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGTERM, _handle_signal)

    now = time.time()
    next_tape = now + TAPE_POLL_INTERVAL_S
    next_tick = now + ENGINE_TICK_INTERVAL_S
    next_fair = now + FAIR_SWEEP_INTERVAL_S
    next_fee_reconcile = now + FEE_RECONCILE_INTERVAL_S
    next_reconcile = now + REST_RECONCILE_INTERVAL_S
    next_funnel_flush = now + FUNNEL_FLUSH_INTERVAL_S
    next_sched_cache = now + SCHED_CACHE_REFRESH_INTERVAL_S
    next_status = now + STATUS_INTERVAL_S
    next_counters = now + COUNTER_LOG_INTERVAL_S
    funnel_flush_enabled = funnel is not None
    status_enabled = True
    last_expired_shed = 0
    exit_code = 0

    def _drain_metrics_and_persist(cur_now: float, *, include_partial: bool) -> None:
        nonlocal last_expired_shed
        cur_shed = ev_queue.expired_shed
        delta = cur_shed - last_expired_shed
        last_expired_shed = cur_shed
        if delta > 0:
            metrics.record_expired(delta)
        before_minute = None if include_partial else (int(cur_now // 60) * 60)
        adm_counts = prefilter.drain_admission_counts(before_minute=before_minute)
        for m_ts, counts in sorted(adm_counts.items()):
            metrics.record_admission_counts(m_ts, counts)
        if funnel_flush_enabled and runner._funnel_enabled and funnel is not None:
            metric_minutes = metrics.drain_minutes(before_minute=before_minute)
            for m_ts, payload in sorted(metric_minutes.items()):
                funnel.record_metrics(m_ts, payload)

    try:
        while not stop_requested:
            try:
                typ, msg, recv_ts, meta = ev_queue.get(timeout=0.02)
                runner.handle_event(typ, msg, received_ts=recv_ts, admission=meta or None)
                # Drain up to DRAIN_MAX_EVENTS additional queued events (initial get() not counted).
                drained = 0
                while not stop_requested and drained < DRAIN_MAX_EVENTS:
                    try:
                        typ, msg, recv_ts, meta = ev_queue.get(timeout=0)
                    except queue.Empty:
                        break
                    runner.handle_event(typ, msg, received_ts=recv_ts, admission=meta or None)
                    drained += 1
            except queue.Empty:
                pass

            now = time.time()
            if now >= next_tape:
                tape.poll()
                next_tape = now + TAPE_POLL_INTERVAL_S
            if now >= next_sched_cache:
                schedule_cache.update(build_schedule_mapping(tape, espn.snapshot()))
                next_sched_cache = now + SCHED_CACHE_REFRESH_INTERVAL_S
            if now >= next_tick:
                engine.tick(now)
                runner._check_429()
                next_tick = now + ENGINE_TICK_INTERVAL_S
            if now >= next_fair:
                runner.fair_update_sweep(now)
                runner.funnel_sweep(now)
                next_fair = now + FAIR_SWEEP_INTERVAL_S
            if now >= next_fee_reconcile:
                runner.fee_reconcile_sweep(now)
                next_fee_reconcile = now + FEE_RECONCILE_INTERVAL_S
            if now >= next_reconcile:
                runner.reconcile_rest(now, ws_connects=stream.connects)
                next_reconcile = now + REST_RECONCILE_INTERVAL_S
            if funnel_flush_enabled and runner._funnel_enabled and now >= next_funnel_flush:
                funnel_flush_enabled = flush_prefilter_minutes(
                    prefilter, funnel, now=now, include_partial=False, log_fn=logger.log,
                )
                _drain_metrics_and_persist(now, include_partial=False)
                next_funnel_flush = now + FUNNEL_FLUSH_INTERVAL_S
            if funnel_flush_enabled:
                runner.flush_funnel()
            if status_enabled and now >= next_status:
                try:
                    write_status_file(status_path, {
                        "ts": round(now, 4),
                        "env": args.env,
                        "mode": "armed" if engine.armed else "observation",
                        "pid": os.getpid(),
                        "ws_connects": stream.connects,
                        "decisions_total": journal.count_decisions(),
                        "quotes_sent": runner.counters["quotes_sent"],
                        "executions": runner.counters["executions"],
                        "rfqs_seen": runner.counters["rfqs_seen"],
                        "queue_depth": ev_queue.qsize(),
                        "ws_dropped": prefilter.total_dropped,
                        "ws_ignored_created": prefilter.ignored_created,
                        "settling": metrics.snapshot(),
                        "killed": journal.killed,
                        "kill_reason": journal.kill_reason,
                    })
                except Exception as exc:  # noqa: BLE001
                    status_enabled = False
                    logger.log(
                        "warning", "status_file_disabled",
                        error_type=type(exc).__name__, detail=str(exc)[:200],
                    )
                next_status = now + STATUS_INTERVAL_S
            if now >= next_counters:
                runner.log_counters(ws_connects=stream.connects)
                next_counters = now + COUNTER_LOG_INTERVAL_S
    except RateLimitStop:
        exit_code = 2
        try:
            engine.kill("kalshi_429")
        except Exception as exc:  # noqa: BLE001
            logger.log("error", "kill_error", error_type=type(exc).__name__)
    except KeyboardInterrupt:
        stop_requested = True
    finally:
        try:
            if stop_requested:
                n = runner.cancel_all_resting("runner_shutdown")
                logger.log("info", "shutdown_cancel_sweep", cancelled=n)
        except Exception as exc:  # noqa: BLE001
            logger.log("error", "shutdown_cancel_error", error_type=type(exc).__name__)
        stream.stop()
        espn.stop()
        end_now = time.time()
        _drain_metrics_and_persist(end_now, include_partial=True)
        if funnel_flush_enabled and runner._funnel_enabled and funnel is not None:
            funnel_flush_enabled = flush_prefilter_minutes(
                prefilter, funnel, now=end_now, include_partial=True, log_fn=logger.log,
            )
        if funnel_flush_enabled:
            runner.flush_funnel()
        if funnel is not None:
            try:
                funnel.close()
            except Exception as exc:  # noqa: BLE001
                logger.log("warning", "funnel_close_error", error_type=type(exc).__name__)
        journal.close()
        logger.log("info", "shutdown", exit_code=exit_code, ws_connects=stream.connects, **runner.counters)
        logger.close()
        if log_stream is not None:
            log_stream.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
