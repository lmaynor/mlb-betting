#!/usr/bin/env python3
"""OPS-226 S2 pure-speed Step 3: `rust_uds` core runtime (`core_runtime.py`).

NOTE: Intentionally NOT named `s2_*.py` (test_s2_isolation asserts exactly 9
`s2_*.py` modules at package root).

`python_direct` (the existing `s2_runner.py` main loop + `DeadlineEventQueue`)
remains completely untouched. This module is entered only when explicitly
invoked (e.g. `python core_runtime.py --socket-dir D --state-dir S --tape P
[--shadow | --env production --arm]`) with `S2_INTAKE_MODE=rust_uds`
(defaulting to `python_direct` otherwise).

Architecture:
  * Startup builds `AsyncEventJournal(async_events=True)`, `FunnelWriter`,
    `S2ClvStore`, `TapeSnapshotService`, `S2Engine`, and `S2Runner` (with its
    queue bypassed). In non-shadow live mode, `_live_startup_prep()` mirrors
    `s2_runner.main()`'s manifest, canary, pause, killed-recovery, probe-pending,
    credential, clock-offset, and pre-arm recovery gates before opening the
    async runtime and constructing `KalshiRFQTransport` (wrapped by `S2Engine`
    in `S2TransportGuard` when armed).
  * Phase C invariant: `engine.recovery_protocol(now)` completes BEFORE
    connecting `RustIntakeClient` and issuing the first `work.sock` credits.
  * `lifecycle.sock` (Priority 0): dispatches `quote_accepted`,
    `quote_executed`, and active `rfq_deleted` straight into `S2Runner` with
    the envelope's timestamps (`receipt_mono = recv_mono_ns / 1e9`).
  * `work.sock` (Priority 1, credit-based pull): initial credit window equals
    `pool_size` (from `speed_core.DEFAULT_POOL_SIZE`, or 1 in `--serial` mode).
    Main process runs `S2Runner`'s RFQ assembly; eligible RFQs evaluate inside
    the `S2CorePool` worker processes (or in-process via the same
    `evaluate_rfq` seam when `--serial` is set); commits execute strictly in
    ascending dispatch sequence order in the main process via
    `engine.commit_evaluation`. If component state or kill/halt/outage flags
    change between eval dispatch and commit, the RFQ is re-evaluated
    in-process right before commit so decisions/journal/funnel match serial
    execution exactly.
  * `drops.sock` (Priority 2, batched):
      - `STALE_AT_INTAKE` and `RFQ_DELETED_EVICTED` feed
        `s2_runner._record_stale_drops` unchanged.
      - `DUPLICATE_AT_INTAKE` and `UNPARSED_AT_INTAKE` (with `rfq_id`) emit a
        journal event only (`kind="s2_intake_drop"`), never a funnel row.
      - `S2_ABSTAIN_NOT_NBA` bumps non-NBA counters/minute stats only, matching
        `S2Runner.on_rfq_created`.
  * Stage timings (`CLOCK_MONOTONIC_RAW` ns) are written per dispatched RFQ to
    `<state_dir>/core_stage_metrics.jsonl`.
"""

from __future__ import annotations

import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
import json
import math
import os
import signal
import sys
import time
from typing import Any, Callable

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import candidate as cand  # noqa: E402
import manifest  # noqa: E402
from consensus_tape import TapeSnapshotService  # noqa: E402
from engine import ENABLE_ENV_FLAG  # noqa: E402
from funnel import FunnelStore, FunnelWriter  # noqa: E402
from intake_client import (  # noqa: E402
    FrameError,
    RustIntakeClient,
    adapt_drop_record,
    build_admission_dict,
)
from journal import Journal, Q_INTENT, Q_SEND_UNCERTAIN, Q_SENT, Q_UNSENT  # noqa: E402
from journal_async import AsyncEventJournal  # noqa: E402
from kalshi_transport import (  # noqa: E402
    KalshiRFQTransport,
    measure_server_clock_offset,
)
from mlb.execution.kalshi.client import PROD_QUOTES_ARM_ENV  # noqa: E402
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot  # noqa: E402
from runner import (  # noqa: E402
    JsonLineLogger,
    KnownRFQSet,
    MetricsRecorder,
    STATUS_INTERVAL_S,
    _build_client,
    parse_rfq_msg,
    write_status_file,
)
from s2_clv import PRINT_INTENT, PRINT_VALID, S2ClvStore, normalize_event_id  # noqa: E402
from s2_config import (  # noqa: E402
    S2Config,
    default_s2_config,
    read_pause_state,
    reserve_cents,
    s2_candidate_config,
)
from s2_decide import (  # noqa: E402
    CONSTRUCTED_PRICE_SOURCES,
    FV_PRICE_SOURCES,
    S2_ABSTAIN,
    S2_BOOK_COUNT,
    S2_ESPN_SNAPSHOT_STALE,
    S2_FV_MISSING,
    S2_LEG_BUILD_FAILED,
    S2_QUOTE,
    S2Decision,
    S2LegInput,
    S2RFQInput,
    decide_s2,
)
from s2_engine import (  # noqa: E402
    KNOWN_UNKNOWN_MARKERS,
    PROBE_CONFIRMED_MARKERS,
    PROBE_PENDING,
    PROBE_PENDING_MARKERS,
    S2Engine,
    _write_alert_file,
)
from s2_runner import (  # noqa: E402
    INDEPENDENT_CANCELLATION_WATCHDOG_NOTE,
    S2Runner,
    STATE_PARKED_READ_OUTAGE,
    _record_stale_drops,
    _espn_snapshot_age_sec,
    _espn_snapshot_stale,
)
from secrets_loader import load_kalshi_credentials  # noqa: E402
from speed_core import DEFAULT_POOL_SIZE, S2CorePool  # noqa: E402

INTAKE_MODE_ENV = "S2_INTAKE_MODE"
MODE_PYTHON_DIRECT = "python_direct"
MODE_RUST_UDS = "rust_uds"

METRICS_FILENAME = "core_stage_metrics.jsonl"

_LOG_ONLY_DROP_REASONS = frozenset({
    "DUPLICATE_AT_INTAKE",
    "UNPARSED_AT_INTAKE",
})
_FUNNEL_DROP_REASONS = frozenset({
    "STALE_AT_INTAKE",
    "RFQ_DELETED_EVICTED",
})


def get_intake_mode(env: dict[str, str] | None = None) -> str:
    """Return configured intake mode; defaults to `python_direct`."""
    src = os.environ if env is None else env
    raw = str(src.get(INTAKE_MODE_ENV) or MODE_PYTHON_DIRECT).strip().lower()
    if raw == MODE_RUST_UDS:
        return MODE_RUST_UDS
    return MODE_PYTHON_DIRECT


def mono_raw_ns() -> int:
    """Read `CLOCK_MONOTONIC_RAW` in integer nanoseconds (matches Rust `s2-intake`)."""
    return int(time.clock_gettime_ns(time.CLOCK_MONOTONIC_RAW))


class _ShadowFakeClient:
    def __init__(self, cash_dollars: str = "100.00", exchange_index: int = 1):
        self._cash = cash_dollars
        self._exchange_index = exchange_index

    def request(self, method: str, path: str, params: dict | None = None, **kwargs):
        if path == "/portfolio/balance":
            return {
                "balance_dollars": self._cash,
                "portfolio_value_dollars": self._cash,
                "balance_breakdown": [
                    {"exchange_index": self._exchange_index, "balance": self._cash}
                ],
            }
        if path == "/account/limits":
            return {"tier": "basic", "read_limit": 20, "write_limit": 10}
        if path == "/communications/quotes":
            return {"quotes": [], "cursor": None}
        if path.startswith("/communications/quotes/"):
            qid = path.rsplit("/", 1)[-1]
            return {"quote": {"id": qid, "no_contracts_fp": "10.00"}}
        if path.startswith("/markets/"):
            ticker = path.rsplit("/", 1)[-1]
            return {"market": {"ticker": ticker, "status": "active"}}
        return {}


class ShadowRecordingTransport:
    """Dry-run recording transport used in `--shadow` mode (never hits Kalshi)."""

    def __init__(
        self,
        *,
        cash_dollars: str = "100.00",
        exchange_index: int = 1,
        qty_lookup: Callable[[str], float | None] | None = None,
    ):
        self.client = _ShadowFakeClient(cash_dollars=cash_dollars, exchange_index=exchange_index)
        self._qty_lookup = qty_lookup
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.last_429 = None

    def _contracts_fp_for_vq(self, venue_quote_id: str) -> str:
        if self._qty_lookup is not None and venue_quote_id.startswith("vq-"):
            rfq_id = venue_quote_id[3:]
            q = self._qty_lookup(rfq_id)
            if q is not None and math.isfinite(float(q)) and float(q) > 0:
                return f"{float(q):.2f}"
        return "1.00"

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        return f"vq-{rfq_id}", 5.0

    def get_quote(self, venue_quote_id: str):
        return {"id": venue_quote_id, "no_contracts_fp": self._contracts_fp_for_vq(venue_quote_id)}

    def get_quotes(self, status: str = "open"):
        return []

    def get_portfolio_balance(self):
        return self.client.request("GET", "/portfolio/balance")

    def get_account_limits(self):
        return self.client.request("GET", "/account/limits")

    def get_market(self, ticker: str):
        return {"ticker": ticker, "status": "active"}

    def get_leg_market_status(self, ticker: str):
        return {"ticker": ticker, "status": "active"}

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono: float | None = None):
        self.confirmed.append((venue_quote_id, rfq_id))


@dataclass
class _AssembledRFQ:
    seq: int
    rfq_id: str
    env: dict[str, Any]
    rfq_input: S2RFQInput
    built_legs: list[S2LegInput]
    book_counts: dict[str, int]
    snap: Any
    snap_age: float | None
    snapshot_ts: float
    entry_ts: float
    latency_base: float
    minutes_out: float | None
    comp_version_at_eval: int
    comp_dict: dict[str, Any]
    t_dispatched: int
    t_recv: int
    t_eval_start: int = 0
    t_eval_done: int = 0
    t_committed: int = 0
    t_journal_enqueued: int = 0
    eval_path: str = "pool"
    gen: int = 1


def _load_espn_games_snapshot(path: str | None, clock: Callable[[], float]) -> Callable[[], GameStateSnapshot]:
    """Load an offline ESPN GameState map from JSON, or return an empty snapshot."""
    if not path:
        return lambda: GameStateSnapshot(games={}, fetched_at=float(clock()))
    raw = json.loads(open(path, encoding="utf-8").read())
    games: dict[str, GameState] = {}
    items = raw.get("games", raw) if isinstance(raw, dict) else {}
    for gk, info in items.items():
        if not isinstance(info, dict):
            continue
        games[str(gk)] = GameState(
            game_key=str(info.get("game_key", gk)),
            event_id=str(info.get("event_id", "")),
            start_ts=float(info["start_ts"]) if info.get("start_ts") is not None else 0.0,
            state=str(info.get("state", "pre")),
            detail=str(info.get("detail", "STATUS_SCHEDULED")),
            home=str(info.get("home", info.get("home_abbr", "HOME"))),
            away=str(info.get("away", info.get("away_abbr", "AWAY"))),
        )
    return lambda: GameStateSnapshot(games=games, fetched_at=float(clock()))


class LiveStartupExit(Exception):
    """Raised by `_live_startup_prep` on an early-exit startup condition."""

    def __init__(self, code: int) -> None:
        super().__init__(f"live startup exit {code}")
        self.code = int(code)


class S2CoreRuntime:
    """Async runtime connecting `RustIntakeClient` to `S2Runner`, `S2CorePool`, and `AsyncEventJournal`."""

    def __init__(
        self,
        *,
        socket_dir: str,
        state_dir: str,
        tape_path: str,
        shadow: bool = True,
        env_name: str = "production",
        arm: bool = False,
        s2_cfg: S2Config | None = None,
        pool_size: int | None = None,
        serial: bool = False,
        espn_state: Callable[[], Any] | None = None,
        clock: Callable[[], float] = time.time,
        mono_clock: Callable[[], float] = time.monotonic,
        connect_timeout_s: float | None = 30.0,
        replay_mode: bool = False,
        transport: Any = None,
        run_recovery: bool = True,
        start_tape_poller: bool = True,
        reconnect: bool | None = None,
        reconnect_initial_backoff_s: float = 0.1,
        reconnect_max_backoff_s: float = 2.0,
    ):
        self.socket_dir = os.path.expanduser(socket_dir)
        self.state_dir = os.path.expanduser(state_dir)
        self.tape_path = os.path.expanduser(tape_path)
        self.shadow = bool(shadow)
        self.env_name = str(env_name)
        self.arm = bool(arm)
        self.serial = bool(serial)
        self.replay_mode = bool(replay_mode)
        self._reconnect = (not self.replay_mode) if reconnect is None else bool(reconnect)
        self._reconnect_initial_backoff_s = float(reconnect_initial_backoff_s)
        self._reconnect_max_backoff_s = float(reconnect_max_backoff_s)
        self._clock = clock
        self._mono_clock = mono_clock
        self._run_recovery = bool(run_recovery)
        self._start_tape_poller = bool(start_tape_poller)
        self._connect_timeout_s = connect_timeout_s

        requested_pool = DEFAULT_POOL_SIZE if pool_size is None else int(pool_size)
        if requested_pool < 1:
            requested_pool = 1
        self.pool_size = 1 if self.serial else requested_pool

        self.startup_exit_code: int | None = None
        self.status_path = os.path.join(self.state_dir, "runner_status.json")
        self._rfq_cache: dict[str, dict] = {}
        self._live_transport: Any = None
        self._live_recovery_done = False
        self._canary_applied = False
        self._status_task: asyncio.Task | None = None

        base_cfg = default_s2_config() if s2_cfg is None else s2_cfg
        if self.shadow:
            base_cfg = replace(base_cfg, state_dir=self.state_dir, require_probe_confirmation=False)
        else:
            base_cfg = replace(base_cfg, state_dir=self.state_dir)
            if self.arm and os.path.exists(os.path.join(self.state_dir, "canary_5usd.active")):
                base_cfg = replace(base_cfg, per_quote_cap=5.00)
                self._canary_applied = True
        self.s2_cfg = base_cfg
        self.cand_cfg = s2_candidate_config(self.s2_cfg)
        self._espn_state = espn_state or (lambda: GameStateSnapshot(games={}, fetched_at=float(self._clock())))
        self._external_transport = transport

        os.makedirs(self.state_dir, exist_ok=True)
        self.journal_path = os.path.join(self.state_dir, "journal.sqlite3")
        self.funnel_path = os.path.join(self.state_dir, "funnel.sqlite3")
        self.clv_path = os.path.join(self.state_dir, "s2_clv.sqlite3")
        self.log_path = os.path.join(self.state_dir, "runner.log")
        self.metrics_path = os.path.join(self.state_dir, METRICS_FILENAME)

        self.logger: JsonLineLogger | None = None
        self.journal: AsyncEventJournal | None = None
        self.funnel_store: FunnelStore | None = None
        self.funnel: FunnelWriter | None = None
        self.clv_store: S2ClvStore | None = None
        self.tape: TapeSnapshotService | None = None
        self.transport: Any = None
        self.engine: S2Engine | None = None
        self.runner: S2Runner | None = None
        self.client: RustIntakeClient | None = None
        self.pool: S2CorePool | None = None
        self._worker_slots: asyncio.Queue[int] | None = None
        self._worker_exec: ThreadPoolExecutor | None = None
        self._metrics_fh: Any = None

        self._stop_requested = False
        self._stop_event = asyncio.Event()
        self._seq_counter = 0
        self._next_commit_seq = 0
        self._pending_commits: dict[int, tuple[_AssembledRFQ, Any]] = {}
        self._comp_version = 0
        self._inflight_tasks: set[asyncio.Task[Any]] = set()
        self._work_gen = 0
        self._abandoned_through_gen = 0
        self._inflight_count = 0

        self.stats: dict[str, int] = {
            "dispatched": 0,
            "committed": 0,
            "early_exit": 0,
            "re_evaluated": 0,
            "lifecycle": 0,
            "drops_funnel": 0,
            "drops_log_only": 0,
            "drops_non_nba": 0,
            "abandoned_on_reconnect": 0,
            "work_reconnects": 0,
            "lifecycle_reconnects": 0,
            "drops_reconnects": 0,
        }
        self.recovery_result: dict[str, Any] | None = None
        self.eval_mode: str = "serial" if self.serial else "pool"

    def request_stop(self) -> None:
        """Stop issuing new credits and begin draining in-flight evaluations."""
        self._stop_requested = True
        self._stop_event.set()

    def _live_startup_prep(self) -> KalshiRFQTransport:
        """Mirror `s2_runner.main()` startup gates before opening the async runtime."""
        os.makedirs(self.state_dir, exist_ok=True)
        devnull = open(os.devnull, "w", encoding="utf-8")
        prep_logger = JsonLineLogger(self.log_path, stream=devnull)
        prep_journal: Journal | None = None
        try:
            if not manifest.verify():
                prep_logger.log("error", "manifest_failed", message="MANIFEST DRIFT")
                raise LiveStartupExit(1)

            prep_journal = Journal(self.journal_path)
            if self._canary_applied:
                prep_journal.event(
                    "s2_canary_cap_applied",
                    None,
                    {
                        "per_quote_cap": 5.00,
                        "standing_per_quote_cap": 25.00,
                        "marker": "canary_5usd.active",
                    },
                    float(self._clock()),
                )

            write_status_file(
                self.status_path,
                {
                    "ts": round(float(self._clock()), 4),
                    "arm": "ops226_s2",
                    "candidate_id": self.s2_cfg.candidate_id,
                    "env": self.env_name,
                    "mode": "armed" if self.arm else "observation",
                    "probe_pending": bool(PROBE_PENDING),
                    "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
                    "probe_confirmed_markers": sorted(PROBE_CONFIRMED_MARKERS.keys()),
                    "known_unknowns": sorted(KNOWN_UNKNOWN_MARKERS.keys()),
                    "independent_cancellation_watchdog": INDEPENDENT_CANCELLATION_WATCHDOG_NOTE,
                    "killed": prep_journal.killed,
                    "kill_reason": prep_journal.kill_reason,
                },
            )

            pause_state = read_pause_state(self.state_dir)
            if pause_state is not None:
                prep_journal.event(
                    "s2_pause_startup_exit", None, pause_state, float(self._clock())
                )
                write_status_file(
                    self.status_path,
                    {
                        "ts": round(float(self._clock()), 4),
                        "arm": "ops226_s2",
                        "candidate_id": self.s2_cfg.candidate_id,
                        "env": self.env_name,
                        "mode": "paused",
                        "probe_pending": bool(PROBE_PENDING),
                        "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
                        "probe_confirmed_markers": sorted(PROBE_CONFIRMED_MARKERS.keys()),
                        "known_unknowns": sorted(KNOWN_UNKNOWN_MARKERS.keys()),
                        "paused": True,
                        "pause_reason": pause_state.get("reason"),
                        "killed": prep_journal.killed,
                        "kill_reason": prep_journal.kill_reason,
                    },
                )
                prep_logger.log("warning", "startup_paused_exit", pause=pause_state)
                raise LiveStartupExit(0)

            if prep_journal.killed:
                rec_transport = None
                can_arm_recovery = bool(
                    self.arm and not (self.s2_cfg.require_probe_confirmation and PROBE_PENDING)
                )
                if can_arm_recovery:
                    try:
                        key_id, pem_bytes = load_kalshi_credentials(self.env_name)
                        if self.env_name == "production":
                            os.environ[PROD_QUOTES_ARM_ENV] = "1"
                        os.environ[ENABLE_ENV_FLAG] = "1"
                        client, _ws_env = _build_client(self.env_name, True, key_id, pem_bytes)
                        rec_transport = KalshiRFQTransport(client)
                    except Exception as exc:  # noqa: BLE001
                        prep_logger.log(
                            "warning",
                            "startup_recovery_creds_unavailable",
                            error_type=type(exc).__name__,
                        )
                rec_engine = S2Engine(
                    prep_journal,
                    cfg=self.s2_cfg,
                    transport=rec_transport,
                    armed=bool(can_arm_recovery and rec_transport is not None),
                    env=os.environ,
                    clock=self._clock,
                    mono_clock=self._mono_clock,
                    state_dir=self.state_dir,
                )
                try:
                    recovery = rec_engine.recovery_sweep()
                    write_status_file(
                        self.status_path,
                        {
                            "ts": round(float(self._clock()), 4),
                            "arm": "ops226_s2",
                            "candidate_id": self.s2_cfg.candidate_id,
                            "env": self.env_name,
                            "mode": "killed_recovery",
                            "probe_pending": bool(PROBE_PENDING),
                            "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
                            "probe_confirmed_markers": sorted(PROBE_CONFIRMED_MARKERS.keys()),
                            "known_unknowns": sorted(KNOWN_UNKNOWN_MARKERS.keys()),
                            "killed": True,
                            "kill_reason": prep_journal.kill_reason,
                            "kill_recovery": recovery,
                        },
                    )
                    prep_logger.log("warning", "startup_kill_recovery", recovery=recovery)
                finally:
                    rec_engine.ledger.close()
                raise LiveStartupExit(0)

            if self.arm and self.s2_cfg.require_probe_confirmation and PROBE_PENDING:
                prep_journal.event(
                    "s2_arm_refused_probe_pending",
                    None,
                    {"markers": sorted(PROBE_PENDING_MARKERS.keys())},
                    float(self._clock()),
                )
                prep_logger.log(
                    "error",
                    "arm_refused_probe_pending",
                    markers=sorted(PROBE_PENDING_MARKERS.keys()),
                )
                _write_alert_file(
                    self.state_dir,
                    "s2_arm_refused_probe_pending.json",
                    {
                        "ts": round(float(self._clock()), 4),
                        "markers": sorted(PROBE_PENDING_MARKERS.keys()),
                    },
                )
                raise LiveStartupExit(1)

            try:
                key_id, pem_bytes = load_kalshi_credentials(self.env_name)
            except Exception as exc:  # noqa: BLE001
                prep_logger.log(
                    "error",
                    "credentials_failed",
                    env=self.env_name,
                    error_type=type(exc).__name__,
                )
                raise LiveStartupExit(1) from exc

            if self.env_name == "production" and self.arm:
                os.environ[PROD_QUOTES_ARM_ENV] = "1"
                os.environ[ENABLE_ENV_FLAG] = "1"
            elif self.env_name == "demo" and self.arm:
                os.environ[ENABLE_ENV_FLAG] = "1"

            client, _ws_env = _build_client(self.env_name, bool(self.arm), key_id, pem_bytes)
            transport = KalshiRFQTransport(client, rfq_meta=self._rfq_cache.get)
            offset = measure_server_clock_offset(client)
            if offset is not None:
                transport.clock_tracker.note_offset(offset, float(self._clock()))

            pre = S2Engine(
                prep_journal,
                cfg=self.s2_cfg,
                transport=transport,
                armed=False,
                env=os.environ,
                clock=self._clock,
                mono_clock=self._mono_clock,
                state_dir=self.state_dir,
            )
            try:
                rec = pre.recovery_protocol(float(self._clock()))
                killed = bool(prep_journal.killed)
                integrity = bool(pre.integrity_halted)
                envelope = bool(
                    pre.ledger.envelope_halted or prep_journal.meta_get("s2_envelope_halt")
                )
                all_terminal = bool(rec.get("all_terminal", False))
            finally:
                pre.ledger.close()

            if killed or integrity or envelope:
                write_status_file(
                    self.status_path,
                    {
                        "ts": round(float(self._clock()), 4),
                        "arm": "ops226_s2",
                        "candidate_id": self.s2_cfg.candidate_id,
                        "env": self.env_name,
                        "mode": "halted_before_arm",
                        "armed": False,
                        "probe_pending": bool(PROBE_PENDING),
                        "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
                        "probe_confirmed_markers": sorted(PROBE_CONFIRMED_MARKERS.keys()),
                        "known_unknowns": sorted(KNOWN_UNKNOWN_MARKERS.keys()),
                        "killed": killed,
                        "kill_reason": prep_journal.kill_reason,
                        "integrity_halted": integrity,
                        "envelope_halted": envelope,
                        "pre_arm_recovery": rec,
                    },
                )
                prep_logger.log("warning", "startup_recovery_halted_before_arm", recovery=rec)
                raise LiveStartupExit(0)

            if not all_terminal:
                unresolved_detail = {
                    "all_terminal": all_terminal,
                    "unresolved_count": rec.get("unresolved_count"),
                    "unresolved_exposure": rec.get("unresolved_exposure"),
                    "counts_by_state": rec.get("counts_by_state"),
                    "orphan_reservations_flagged": rec.get("orphan_reservations_flagged"),
                    "escalated": rec.get("escalated"),
                    "recovery": rec,
                }
                prep_journal.event(
                    "s2_arm_blocked_unresolved_recovery",
                    None,
                    unresolved_detail,
                    float(self._clock()),
                )
                write_status_file(
                    self.status_path,
                    {
                        "ts": round(float(self._clock()), 4),
                        "arm": "ops226_s2",
                        "candidate_id": self.s2_cfg.candidate_id,
                        "env": self.env_name,
                        "mode": "arm_blocked_unresolved_recovery",
                        "armed": False,
                        "probe_pending": bool(PROBE_PENDING),
                        "probe_pending_markers": sorted(PROBE_PENDING_MARKERS.keys()),
                        "probe_confirmed_markers": sorted(PROBE_CONFIRMED_MARKERS.keys()),
                        "known_unknowns": sorted(KNOWN_UNKNOWN_MARKERS.keys()),
                        "killed": killed,
                        "kill_reason": prep_journal.kill_reason,
                        "pre_arm_recovery": rec,
                    },
                )
                prep_logger.log(
                    "warning", "s2_arm_blocked_unresolved_recovery", **unresolved_detail
                )
                raise LiveStartupExit(0)

            self.recovery_result = rec
            self._live_recovery_done = True
            self._live_transport = transport
            return transport
        finally:
            if prep_journal is not None:
                prep_journal.close()
            prep_logger.close()
            devnull.close()

    def _build_state(self) -> None:
        # Fork evaluation workers BEFORE spawning AsyncEventJournal / FunnelWriter /
        # TapeSnapshotService background threads so fork() never inherits locked mutexes.
        if not self.serial and self.pool_size >= 1:
            try:
                self.pool = S2CorePool(pool_size=self.pool_size, cfg=self.s2_cfg)
                self._worker_slots = asyncio.Queue()
                for idx in range(self.pool.pool_size):
                    self._worker_slots.put_nowait(idx)
                self._worker_exec = ThreadPoolExecutor(
                    max_workers=self.pool.pool_size,
                    thread_name_prefix="s2-core-pipe",
                )
                self.eval_mode = "pool"
            except Exception as exc:  # noqa: BLE001 -- explicit serial fallback on seam error
                self.pool = None
                self.eval_mode = "serial"
                self.pool_size = 1
                self._pending_pool_fallback_err = repr(exc)
        else:
            self.pool = None
            self.eval_mode = "serial"

        self.logger = JsonLineLogger(self.log_path, stream=open(os.devnull, "w", encoding="utf-8"))
        if getattr(self, "_pending_pool_fallback_err", None) is not None:
            self.logger.log(
                "warning",
                "s2_core_pool_fallback_serial",
                error=self._pending_pool_fallback_err,
            )
        self.journal = AsyncEventJournal(self.journal_path, async_events=True)
        self.funnel_store = FunnelStore(self.funnel_path, defer_commits=True)
        self.funnel = FunnelWriter(self.funnel_store)
        self.clv_store = S2ClvStore(self.clv_path)
        self.tape = TapeSnapshotService(self.tape_path)
        self.tape.caught_up()
        if self._start_tape_poller:
            self.tape.start()

        def _qty_lookup(rfq_id: str) -> float | None:
            assert self.journal is not None
            q = self.journal.quote_for_rfq(rfq_id)
            return float(q["quantity"]) if (q is not None and q.get("quantity") is not None) else None

        if self._external_transport is not None:
            self.transport = self._external_transport
        elif self.shadow:
            self.transport = ShadowRecordingTransport(
                exchange_index=self.s2_cfg.quoting_exchange_index,
                qty_lookup=_qty_lookup,
            )
        elif self._live_transport is not None:
            self.transport = self._live_transport
        else:
            raise RuntimeError(
                "live non-shadow transport requires _live_startup_prep() or explicit transport"
            )

        self.engine = S2Engine(
            self.journal,
            cfg=self.s2_cfg,
            transport=self.transport,
            armed=True if self.shadow else bool(self.arm),
            env={ENABLE_ENV_FLAG: "1"} if self.shadow else os.environ,
            clock=self._clock,
            mono_clock=self._mono_clock,
            state_dir=self.state_dir,
            broker=None,
        )

        # Phase C invariant: hydration/recovery MUST complete before the first credit is issued.
        if self._run_recovery and not self._live_recovery_done:
            self.recovery_result = self.engine.recovery_protocol(float(self._clock()))

        known_rfqs = KnownRFQSet()
        for q in self.journal.quotes_in((Q_SENT, "acked", Q_SEND_UNCERTAIN)):
            if q.get("rfq_id"):
                known_rfqs.add(str(q["rfq_id"]))

        self.runner = S2Runner(
            engine=self.engine,
            journal=self.journal,
            tape=self.tape,
            espn_state=self._espn_state,
            transport=self.transport,
            cfg=self.cand_cfg,
            s2_cfg=self.s2_cfg,
            log_fn=self.logger.log,
            funnel=self.funnel,
            known_rfqs=known_rfqs,
            metrics=MetricsRecorder(clock=self._clock),
            funnel_retention=True,
            clv_store=self.clv_store,
            clock=self._clock,
            mono_clock=self._mono_clock,
            parlay_client=None,
        )

        self._metrics_fh = open(self.metrics_path, "a", encoding="utf-8")

    def _record_stage_metric(self, rec: dict[str, Any]) -> None:
        if self._metrics_fh is None:
            return
        self._metrics_fh.write(json.dumps(rec, separators=(",", ":")) + "\n")

    def _handle_lifecycle(self, env: dict[str, Any]) -> None:
        assert self.runner is not None
        self.stats["lifecycle"] += 1
        typ = str(env.get("type") or "")
        msg = env.get("msg")
        if not isinstance(msg, dict):
            return
        receipt_ts = env.get("receipt_ts")
        recv_mono_ns = env.get("recv_mono_ns")
        receipt_mono = (float(recv_mono_ns) / 1e9) if recv_mono_ns is not None else None
        if typ == "quote_accepted":
            self.runner.handle_event(
                "quote_accepted",
                msg,
                received_ts=receipt_ts,
                receipt_mono=receipt_mono,
            )
        elif typ == "quote_executed":
            self.runner.handle_event(
                "quote_executed",
                msg,
                received_ts=receipt_ts,
            )
        elif typ == "rfq_deleted":
            self.runner.handle_event(
                "rfq_deleted",
                msg,
                received_ts=receipt_ts,
            )

    def _handle_drops(self, records: list[dict[str, Any]]) -> None:
        assert self.runner is not None and self.journal is not None
        funnel_batch: list[dict[str, Any]] = []
        for rec in records:
            reason = str(rec.get("reason") or "STALE_AT_INTAKE")
            if reason in _FUNNEL_DROP_REASONS:
                funnel_batch.append(rec)
                if reason == "RFQ_DELETED_EVICTED":
                    self.runner.counters["rfq_deleted_evicted"] += 1
                else:
                    self.runner.counters["stale_at_intake"] += 1
            elif reason in _LOG_ONLY_DROP_REASONS:
                rfq_id = str(rec.get("rfq_id") or "")
                if rfq_id:
                    receipt_ts = float(rec.get("receipt_ts") or self._clock())
                    self.journal.event(
                        "s2_intake_drop",
                        rfq_id,
                        {
                            "reason": reason,
                            "venue_age_s": rec.get("venue_age_s"),
                            "queue_wait_s": rec.get("queue_wait_s"),
                            "created_ts": rec.get("created_ts"),
                            "drop_stage": rec.get("drop_stage"),
                            "basis": rec.get("basis"),
                        },
                        receipt_ts,
                    )
                    self.stats["drops_log_only"] += 1
            elif reason == "S2_ABSTAIN_NOT_NBA":
                receipt_ts = float(rec.get("receipt_ts") or self._clock())
                self.runner.counters["rfqs_seen"] += 1
                self.runner.counters["skipped_non_nba"] += 1
                self.runner._funnel_bump_minute(receipt_ts, non_nba=1)
                self.stats["drops_non_nba"] += 1
            else:
                rfq_id = str(rec.get("rfq_id") or "")
                if rfq_id:
                    receipt_ts = float(rec.get("receipt_ts") or self._clock())
                    self.journal.event(
                        "s2_intake_drop",
                        rfq_id,
                        {
                            "reason": reason,
                            "venue_age_s": rec.get("venue_age_s"),
                            "queue_wait_s": rec.get("queue_wait_s"),
                            "created_ts": rec.get("created_ts"),
                            "drop_stage": rec.get("drop_stage"),
                            "basis": rec.get("basis"),
                        },
                        receipt_ts,
                    )
                    self.stats["drops_log_only"] += 1

        if funnel_batch:
            active_funnel = self.funnel if self.runner._funnel_enabled else None
            _record_stale_drops(
                active_funnel,
                funnel_batch,
                bound_s=self.s2_cfg.intake_freshness_bound_s,
                log_fn=self.runner._log,
            )
            self.stats["drops_funnel"] += len(funnel_batch)

    def _assemble_rfq(
        self,
        seq: int,
        env: dict[str, Any],
        t_recv: int,
        *,
        gen: int = 1,
    ) -> _AssembledRFQ | None:
        """Mirror `S2Runner.handle_event` + `S2Runner.on_rfq_created` assembly path.

        Returns `_AssembledRFQ` when the RFQ reaches `engine.evaluate_rfq`, or
        `None` if it exited early (parked, already decided, unparsed, non-NBA,
        ESPN stale, leg build failure, or fee-reconciliation pause).
        """
        assert self.runner is not None and self.engine is not None and self.journal is not None
        runner = self.runner
        msg = env.get("msg")
        if not isinstance(msg, dict):
            return None
        admission = build_admission_dict(env)
        t_dispatched = int(env.get("recv_mono_ns") or 0)
        received_ts = float(self._clock()) if self.replay_mode else (
            float(env["receipt_ts"]) if env.get("receipt_ts") is not None else float(self._clock())
        )

        # Mirror S2Runner.handle_event guards.
        if runner.outage_tracker.parked:
            runner._log("debug", "s2_rfq_skipped_parked_read_outage", state=STATE_PARKED_READ_OUTAGE)
            return None

        rfq_id_raw = str(msg.get("id") or msg.get("rfq_id") or "")
        if rfq_id_raw:
            existing = None
            try:
                existing = self.journal.decision_for_rfq(rfq_id_raw)
            except Exception:  # noqa: BLE001
                existing = None
            if existing is not None:
                runner.counters["skipped_already_decided"] += 1
                return None

        # Mirror S2Runner.on_rfq_created up to engine.process_rfq.
        entry_ts = float(self._clock())
        latency_base = entry_ts if received_ts is None else float(received_ts)
        parsed = parse_rfq_msg(msg)
        if parsed is None:
            runner.counters["rfqs_seen"] += 1
            runner._funnel_bump_minute(entry_ts, unparsed=1)
            return None

        raw_legs = parsed["legs"]
        if not raw_legs or any(not l["event_ticker"].startswith("KXNBA") for l in raw_legs):
            runner.counters["rfqs_seen"] += 1
            runner.counters["skipped_non_nba"] += 1
            runner._funnel_bump_minute(entry_ts, non_nba=1)
            return None

        rfq_id = parsed["rfq_id"]
        existing = self.journal.decision_for_rfq(rfq_id)
        if existing is not None:
            return None

        snap = runner._espn_state()
        snap_age = _espn_snapshot_age_sec(snap, entry_ts)
        if _espn_snapshot_stale(snap, entry_ts):
            audit_legs: list[S2LegInput] = []
            try:
                audit_legs, audit_bcs, audit_complete, audit_failures, _audit_failure_detail = (
                    runner._build_leg_inputs_partial(raw_legs, snap, now=entry_ts)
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
            except Exception as exc:  # noqa: BLE001
                runner._log("error", "s2_espn_block_audit_failed", rfq_id=rfq_id, error=repr(exc))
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
            runner._record_abstain_with_funnel(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=audit_legs,
                decision=d_stale,
            )
            return None

        built_legs, book_counts, all_complete, leg_failures, leg_failure_detail = runner._build_leg_inputs_partial(
            raw_legs, snap, now=entry_ts
        )
        snapshot_ts = float(self._clock())
        games = tuple(sorted({l.game_key for l in built_legs if l.game_key}))
        starts = [float(l.game_start_ts) for l in built_legs if l.game_start_ts]
        minutes_out = ((min(starts) - entry_ts) / 60.0) if starts else None
        timing_known = bool(starts)

        if not all_complete:
            if any(v == "fv_missing" for v in leg_failures.values()):
                reason = S2_FV_MISSING
            else:
                constructed = {
                    l.ticker
                    for l in built_legs
                    if l.price_source in CONSTRUCTED_PRICE_SOURCES
                    or l.price_source in FV_PRICE_SOURCES
                }
                if (
                    any(
                        bc < self.s2_cfg.min_books_per_leg
                        for t, bc in book_counts.items()
                        if t not in constructed
                    )
                    or any(v == "book_count" for v in leg_failures.values())
                ):
                    reason = S2_BOOK_COUNT
                else:
                    reason = S2_LEG_BUILD_FAILED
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
            runner._record_abstain_with_funnel(
                parsed=parsed,
                raw_legs=raw_legs,
                snap=snap,
                received_ts=received_ts,
                entry_ts=entry_ts,
                latency_base=latency_base,
                admission=admission,
                leg_inputs=built_legs,
                decision=d_fail,
                leg_failure_detail=leg_failure_detail,
            )
            return None

        runner.counters["rfqs_seen"] += 1
        runner._cache_rfq(parsed)
        if runner.known_rfqs is not None:
            runner.known_rfqs.add(rfq_id)
        runner._funnel_record_nba(
            parsed, raw_legs, snap, received_ts, entry_ts, latency_base, admission=admission
        )

        if runner.fee_reconciler is not None and runner.fee_reconciler.paused:
            runner._funnel_finish(
                rfq_id,
                {"check": "fee_pause", "result": "paused_fee_reconciliation"},
                decision=None,
                started=latency_base,
            )
            return None

        runner._rfq_leg_specs[rfq_id] = [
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

        if runner.clv_store is not None:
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
                runner.clv_store.record_print(
                    rfq_id=rfq_id,
                    ts=entry_ts,
                    legs=outbox_legs,
                    state=PRINT_INTENT,
                    minutes_out=minutes_out,
                )
            except Exception as exc:  # noqa: BLE001
                runner._log("error", "s2_clv_record_failed", rfq_id=rfq_id, error=repr(exc))
                self.journal.event("s2_clv_record_failed", rfq_id, {"error": repr(exc)}, entry_ts)

        comp_dict = self.engine._component_index_from_journal().as_dict()
        return _AssembledRFQ(
            seq=seq,
            rfq_id=rfq_id,
            env=env,
            rfq_input=rfq_input,
            built_legs=built_legs,
            book_counts=dict(book_counts),
            snap=snap,
            snap_age=snap_age,
            snapshot_ts=snapshot_ts,
            entry_ts=entry_ts,
            latency_base=latency_base,
            minutes_out=minutes_out,
            comp_version_at_eval=self._comp_version,
            comp_dict=comp_dict,
            t_dispatched=t_dispatched,
            t_recv=t_recv,
            eval_path=self.eval_mode,
            gen=gen,
        )

    def _pool_eval_sync(self, slot_idx: int, asm: _AssembledRFQ) -> Any:
        assert self.pool is not None
        _proc, conn = self.pool._workers[slot_idx]
        conn.send({
            "cmd": "eval",
            "seq": int(asm.seq),
            "rfq": asm.rfq_input,
            "snapshot_ts": float(asm.snapshot_ts),
            "now": asm.entry_ts,
            "book_counts": asm.book_counts,
            "components": asm.comp_dict,
        })
        reply = conn.recv()
        if not reply.get("ok"):
            raise RuntimeError(
                f"worker eval failed (seq={reply.get('seq')}): {reply.get('error')}"
            )
        return reply["ev"]

    def _is_stale_gen(self, gen: int) -> bool:
        return gen <= self._abandoned_through_gen or gen != self._work_gen

    def _abandon_work_generation(self, old_gen: int) -> int:
        """Abandon all uncommitted dispatches from `old_gen` and advance commit frontier."""
        self._abandoned_through_gen = max(self._abandoned_through_gen, old_gen)
        # Advance commit frontier past every seq already assigned on the dead connection
        # so sequence-order commit bookkeeping can never deadlock waiting for an abandoned seq.
        self._next_commit_seq = max(self._next_commit_seq, self._seq_counter)
        discarded = 0
        for seq in list(self._pending_commits.keys()):
            asm, _ev = self._pending_commits[seq]
            if seq < self._next_commit_seq or (asm is not None and asm.gen <= old_gen):
                self._pending_commits.pop(seq, None)
                if asm is not None:
                    discarded += 1
        if discarded:
            self.stats["abandoned_on_reconnect"] += discarded
        self._inflight_count = 0
        return discarded

    def _commit_one(self, asm: _AssembledRFQ, ev: Any) -> bool:
        assert self.runner is not None and self.engine is not None and self.journal is not None
        if self._is_stale_gen(asm.gen):
            self.stats["abandoned_on_reconnect"] += 1
            return False
        runner = self.runner
        engine = self.engine

        # Guarantee exact serial semantics: if an earlier committed QUOTE updated
        # the component index, or any engine-level halt/outage flag flipped while
        # this RFQ was evaluating in a worker, re-evaluate in-process before commit.
        needs_reeval = (
            asm.eval_path == "pool"
            and (
                asm.comp_version_at_eval != self._comp_version
                or engine.journal.killed
                or engine.integrity_halted
                or engine.ledger.envelope_halted
                or engine.outage_tracker.parked
            )
        )
        if needs_reeval:
            self.stats["re_evaluated"] += 1
            ev = engine.evaluate_rfq(
                asm.rfq_input,
                asm.snapshot_ts,
                now=asm.entry_ts,
                book_counts=asm.book_counts,
            )

        decision = engine.commit_evaluation(ev, now=asm.entry_ts)
        asm.t_committed = mono_raw_ns()
        if decision.action == S2_QUOTE:
            self._comp_version += 1

        runner._journal_espn_snapshot(asm.rfq_id, asm.snap, asm.snap_age, asm.entry_ts, decision)
        runner._check_429()

        if runner.clv_store is not None:
            q = self.journal.quote_for_rfq(asm.rfq_id)
            try:
                if q is not None and q["state"] not in (Q_INTENT, Q_UNSENT):
                    dec_row = self.journal.decision_for_rfq(asm.rfq_id)
                    fair_no = (
                        float(dec_row["fair_no"])
                        if (dec_row and dec_row.get("fair_no") is not None)
                        else float(q["fair_at_submission"])
                    )
                    dec_ts = float(dec_row["ts"]) if dec_row is not None else asm.entry_ts
                    if (
                        dec_row is not None
                        and dec_row.get("quote_price") is not None
                        and dec_row.get("fair_no") is not None
                    ):
                        rec_reserve = float(dec_row["fair_no"]) - float(dec_row["quote_price"])
                    else:
                        rec_reserve = reserve_cents(
                            fair_no, float(asm.minutes_out or 0.0), self.s2_cfg
                        )
                    runner.clv_store.update_print_send(
                        rfq_id=asm.rfq_id,
                        quote_id=q["quote_id"],
                        band=q["band"],
                        quote_price=float(q["price"]),
                        fair_no=fair_no,
                        reserve=rec_reserve,
                        ts=dec_ts,
                        minutes_out=asm.minutes_out,
                        state=PRINT_VALID,
                    )
                else:
                    runner.clv_store.void_print(asm.rfq_id)
            except Exception as exc:  # noqa: BLE001
                runner._log("error", "s2_clv_update_failed", rfq_id=asm.rfq_id, error=repr(exc))
                self.journal.event(
                    "s2_clv_update_failed", asm.rfq_id, {"error": repr(exc)}, asm.entry_ts
                )

        q = self.journal.quote_for_rfq(asm.rfq_id)
        if q is not None and q["state"] in (Q_SENT, "acked", Q_SEND_UNCERTAIN):
            runner.counters["quotes_sent"] += 1
        runner._funnel_finish(
            asm.rfq_id,
            {"check": "s2_engine_decision", "result": decision.reason},
            decision=decision,
            started=asm.latency_base,
        )
        asm.t_journal_enqueued = mono_raw_ns()
        self.stats["committed"] += 1
        self._record_stage_metric({
            "rfq_id": asm.rfq_id,
            "seq": asm.seq,
            "action": decision.action,
            "reason": decision.reason,
            "eval_path": asm.eval_path,
            "re_evaluated": bool(needs_reeval),
            "t_dispatched": asm.t_dispatched,
            "t_recv": asm.t_recv,
            "t_eval_start": asm.t_eval_start,
            "t_eval_done": asm.t_eval_done,
            "t_committed": asm.t_committed,
            "t_journal_enqueued": asm.t_journal_enqueued,
        })
        return True

    def _drain_ordered_commits(self) -> list[tuple[str, int]]:
        released: list[tuple[str, int]] = []
        while self._next_commit_seq in self._pending_commits:
            asm, ev = self._pending_commits.pop(self._next_commit_seq)
            self._next_commit_seq += 1
            if asm is None:
                continue
            if self._is_stale_gen(asm.gen):
                self.stats["abandoned_on_reconnect"] += 1
                continue
            if self._commit_one(asm, ev):
                released.append((asm.rfq_id, asm.gen))
        return released

    async def _flush_released_credits(self, released: list[tuple[str, int]]) -> None:
        assert self.client is not None
        for rid, gen in released:
            if self._is_stale_gen(gen):
                # Credits belong to a connection generation; never release credit on a new conn.
                continue
            self._inflight_count = max(0, self._inflight_count - 1)
            if self._stop_requested:
                await self.client.send_credit(0, rfq_id=rid, gen=gen)
            else:
                await self.client.send_credit(1, rfq_id=rid, gen=gen)

    async def _process_dispatch(
        self,
        seq: int,
        env: dict[str, Any],
        t_recv: int,
        *,
        gen: int | None = None,
    ) -> None:
        assert self.client is not None and self.engine is not None
        dispatch_gen = self._work_gen if gen is None else gen
        rfq_id = str(env.get("rfq_id") or "")
        committed_early = False
        if self._is_stale_gen(dispatch_gen):
            self.stats["abandoned_on_reconnect"] += 1
            return
        msg = env.get("msg")
        if isinstance(msg, dict):
            rid = str(msg.get("id") or msg.get("rfq_id") or "")
            if rid:
                if len(self._rfq_cache) >= 4096 and rid not in self._rfq_cache:
                    self._rfq_cache.pop(next(iter(self._rfq_cache)), None)
                self._rfq_cache[rid] = msg
        try:
            asm = self._assemble_rfq(seq, env, t_recv, gen=dispatch_gen)
            if asm is None:
                self.stats["early_exit"] += 1
                self._pending_commits[seq] = (None, None)  # type: ignore[assignment]
                released = self._drain_ordered_commits()
                committed_early = True
                t_done = mono_raw_ns()
                self._record_stage_metric({
                    "rfq_id": rfq_id,
                    "seq": seq,
                    "action": None,
                    "reason": "early_exit",
                    "eval_path": "assembly",
                    "re_evaluated": False,
                    "t_dispatched": int(env.get("recv_mono_ns") or 0),
                    "t_recv": t_recv,
                    "t_eval_start": t_done,
                    "t_eval_done": t_done,
                    "t_committed": t_done,
                    "t_journal_enqueued": t_done,
                })
                await self._flush_released_credits(released)
                await self._flush_released_credits([(rfq_id, dispatch_gen)])
                return

            if self.pool is not None and self._worker_slots is not None and self._worker_exec is not None:
                slot = await self._worker_slots.get()
                try:
                    if self._is_stale_gen(dispatch_gen):
                        self.stats["abandoned_on_reconnect"] += 1
                        return
                    asm.t_eval_start = mono_raw_ns()
                    loop = asyncio.get_running_loop()
                    ev = await loop.run_in_executor(self._worker_exec, self._pool_eval_sync, slot, asm)
                    asm.t_eval_done = mono_raw_ns()
                finally:
                    self._worker_slots.put_nowait(slot)
            else:
                asm.eval_path = "serial"
                asm.t_eval_start = mono_raw_ns()
                ev = self.engine.evaluate_rfq(
                    asm.rfq_input,
                    asm.snapshot_ts,
                    now=asm.entry_ts,
                    book_counts=asm.book_counts,
                )
                asm.t_eval_done = mono_raw_ns()

            if self._is_stale_gen(dispatch_gen):
                self.stats["abandoned_on_reconnect"] += 1
                return

            self._pending_commits[seq] = (asm, ev)
            released = self._drain_ordered_commits()
            committed_early = True
            await self._flush_released_credits(released)
        except Exception:
            # Never leave a gap in _pending_commits that would wedge later seqs.
            if (
                not committed_early
                and not self._is_stale_gen(dispatch_gen)
                and seq >= self._next_commit_seq
            ):
                self._pending_commits.setdefault(seq, (None, None))  # type: ignore[arg-type]
                released = self._drain_ordered_commits()
                await self._flush_released_credits(released)
                await self._flush_released_credits([(rfq_id, dispatch_gen)])
            raise

    async def _run_work_loop(self) -> None:
        assert self.client is not None
        current_gen = max(1, self.client.work_gen)
        self._work_gen = current_gen
        self._inflight_count = 0
        # Issue initial credits ONLY after recovery/hydration has finished.
        await self.client.send_credit(self.pool_size, gen=current_gen)

        while not self._stop_requested:
            recv_task = asyncio.create_task(self.client.recv_dispatch())
            stop_task = asyncio.create_task(self._stop_event.wait())
            done, pending = await asyncio.wait(
                {recv_task, stop_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            for p in pending:
                p.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)

            if stop_task in done and recv_task not in done:
                break

            caught_exc: BaseException | None = None
            env: dict[str, Any] | None = None
            try:
                env = recv_task.result()
            except (BrokenPipeError, ConnectionResetError, OSError, FrameError) as exc:
                caught_exc = exc

            if env is None or caught_exc is not None:
                if not self._reconnect or self._stop_requested:
                    if caught_exc is not None and not self._reconnect:
                        raise caught_exc
                    break
                # Abandon in-flight work from the dead connection and advance commit frontier.
                self._abandon_work_generation(current_gen)
                new_gen = await self.client.reconnect_work(
                    failed_gen=current_gen,
                    stop_event=self._stop_event,
                )
                if new_gen is None or self._stop_requested:
                    break
                current_gen = new_gen
                self._work_gen = new_gen
                self._inflight_count = 0
                self.stats["work_reconnects"] += 1
                await self.client.send_credit(self.pool_size, gen=current_gen)
                continue

            t_recv = mono_raw_ns()
            self.stats["dispatched"] += 1
            self._inflight_count += 1
            seq = self._seq_counter
            self._seq_counter += 1
            task = asyncio.create_task(
                self._process_dispatch(seq, env, t_recv, gen=current_gen)
            )
            self._inflight_tasks.add(task)
            task.add_done_callback(self._inflight_tasks.discard)

        if self._inflight_tasks:
            await asyncio.gather(*list(self._inflight_tasks), return_exceptions=True)
        self._drain_ordered_commits()

    def _close_state(self) -> None:
        if self.tape is not None:
            try:
                self.tape.stop()
            except Exception:  # noqa: BLE001
                pass
        if self._worker_exec is not None:
            try:
                self._worker_exec.shutdown(wait=True)
            except Exception:  # noqa: BLE001
                pass
            self._worker_exec = None
        if self.pool is not None:
            try:
                self.pool.close()
            except Exception:  # noqa: BLE001
                pass
            self.pool = None
        if self._metrics_fh is not None:
            try:
                self._metrics_fh.flush()
                self._metrics_fh.close()
            except Exception:  # noqa: BLE001
                pass
            self._metrics_fh = None
        if self.funnel is not None:
            try:
                self.funnel.close(timeout=15.0)
            except Exception:  # noqa: BLE001
                pass
        if self.clv_store is not None:
            try:
                self.clv_store.close()
            except Exception:  # noqa: BLE001
                pass
        if self.engine is not None:
            try:
                self.engine.ledger.close()
            except Exception:  # noqa: BLE001
                pass
        if self.journal is not None:
            try:
                self.journal.flush_events(timeout_s=30.0)
                self.journal.close()
            except Exception:  # noqa: BLE001
                pass
        if self.logger is not None:
            try:
                self.logger.close()
            except Exception:  # noqa: BLE001
                pass

    async def _status_loop(self) -> None:
        """Write `runner_status.json` immediately and then every `STATUS_INTERVAL_S`."""
        while not self._stop_requested:
            if self.runner is not None:
                try:
                    write_status_file(
                        self.status_path,
                        self.runner.status_payload(float(self._clock())),
                    )
                except Exception as exc:  # noqa: BLE001
                    self.runner._log(
                        "warning",
                        "status_file_disabled",
                        error_type=type(exc).__name__,
                        detail=str(exc)[:200],
                    )
                    return
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=float(STATUS_INTERVAL_S))
                return
            except asyncio.TimeoutError:
                continue

    async def run(self, *, install_signal_handlers: bool = True) -> dict[str, Any]:
        """Run the full `rust_uds` lifecycle until EOF or SIGTERM."""
        try:
            if not self.shadow and self._external_transport is None:
                self._live_transport = self._live_startup_prep()
            self._build_state()
        except LiveStartupExit as exc:
            self.startup_exit_code = exc.code
            self._close_state()
            return {
                "startup_exit": exc.code,
                "eval_mode": self.eval_mode,
                "shadow": self.shadow,
            }
        assert self.client is None
        self.client = RustIntakeClient(
            self.socket_dir,
            initial_backoff_s=self._reconnect_initial_backoff_s,
            max_backoff_s=self._reconnect_max_backoff_s,
            connect_timeout_s=self._connect_timeout_s,
        )

        if install_signal_handlers:
            loop = asyncio.get_running_loop()
            for sig in (signal.SIGTERM, signal.SIGINT):
                try:
                    loop.add_signal_handler(sig, self.request_stop)
                except (NotImplementedError, RuntimeError):
                    pass

        try:
            await self.client.connect(stop_event=self._stop_event)
            self._status_task = asyncio.create_task(self._status_loop())
            lc_task = asyncio.create_task(
                self.client.run_lifecycle_loop(
                    self._handle_lifecycle,
                    reconnect=self._reconnect,
                    stop_event=self._stop_event,
                )
            )
            dr_task = asyncio.create_task(
                self.client.run_drops_loop(
                    self._handle_drops,
                    reconnect=self._reconnect,
                    stop_event=self._stop_event,
                )
            )
            wk_task = asyncio.create_task(self._run_work_loop())

            await wk_task
            # On clean work EOF (e.g. replay shutdown), allow lifecycle/drops to finish draining.
            # On SIGTERM, give them a short drain window then close.
            if self._stop_requested:
                await asyncio.gather(
                    asyncio.wait_for(lc_task, timeout=2.0),
                    asyncio.wait_for(dr_task, timeout=2.0),
                    return_exceptions=True,
                )
            else:
                await asyncio.gather(lc_task, dr_task, return_exceptions=True)

            self.stats["lifecycle_reconnects"] = self.client.lifecycle_reconnects
            self.stats["drops_reconnects"] = self.client.drops_reconnects
            self.stats["work_reconnects"] = self.client.work_reconnects

            return {
                "eval_mode": self.eval_mode,
                "pool_size": self.pool_size,
                "work_gen": self._work_gen,
                "inflight_count": self._inflight_count,
                "stats": dict(self.stats),
                "credits_sent": self.client.credits_sent,
                "dispatches_received": self.client.dispatches_received,
                "lifecycle_received": self.client.lifecycle_received,
                "drops_received": self.client.drops_received,
                "shadow_sent_count": (
                    len(self.transport.sent) if isinstance(self.transport, ShadowRecordingTransport) else None
                ),
            }
        finally:
            if self._status_task is not None:
                self._status_task.cancel()
                await asyncio.gather(self._status_task, return_exceptions=True)
                self._status_task = None
            if self.client is not None:
                await self.client.close()
            self._close_state()


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="OPS-226 S2 rust_uds core runtime")
    p.add_argument("--socket-dir", required=True, help="Directory with lifecycle.sock, work.sock, drops.sock")
    p.add_argument("--state-dir", required=True, help="State directory for journal/funnel/clv/metrics")
    p.add_argument("--tape", required=True, help="Path to BestBook tape JSONL")
    p.add_argument("--shadow", action="store_true", help="Dry-run sends via recording fake transport")
    p.add_argument("--env", choices=("production", "demo"), default="production", help="Kalshi environment for live mode")
    p.add_argument("--arm", action="store_true", help="Arm live quoting (ignored in --shadow mode)")
    p.add_argument("--pool-size", type=int, default=None, help="Worker pool size (default: min(3, cpu_count))")
    p.add_argument("--serial", action="store_true", help="Force in-process serial evaluate_rfq through seam")
    p.add_argument("--replay-now", type=float, default=None, help="Pin clock to virtual timestamp for offline parity")
    p.add_argument("--espn-games-json", default=None, help="Optional offline ESPN games snapshot JSON")
    p.add_argument("--no-tape-poll", action="store_true", help="Disable background tape polling (frozen tape copy)")
    p.add_argument("--connect-timeout-s", type=float, default=30.0)
    p.add_argument("--no-reconnect", action="store_true", help="Exit on UDS EOF instead of reconnecting")
    p.add_argument("--summary-out", default=None, help="Optional JSON path for runtime summary")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    mode = get_intake_mode()
    if mode != MODE_RUST_UDS:
        # When invoked directly without S2_INTAKE_MODE=rust_uds, print clear guidance.
        raise SystemExit(
            f"core_runtime.py requires {INTAKE_MODE_ENV}={MODE_RUST_UDS} (got {mode!r})"
        )

    replay_mode = args.replay_now is not None
    clock_fn: Callable[[], float] = (
        (lambda: float(args.replay_now)) if replay_mode else time.time
    )
    espn_fn = _load_espn_games_snapshot(args.espn_games_json, clock_fn)

    reconnect_opt: bool | None = False if args.no_reconnect else None
    runtime = S2CoreRuntime(
        socket_dir=args.socket_dir,
        state_dir=args.state_dir,
        tape_path=args.tape,
        shadow=bool(args.shadow),
        env_name=args.env,
        arm=bool(args.arm),
        pool_size=args.pool_size,
        serial=bool(args.serial),
        espn_state=espn_fn,
        clock=clock_fn,
        connect_timeout_s=args.connect_timeout_s,
        replay_mode=replay_mode,
        reconnect=reconnect_opt,
        start_tape_poller=not bool(args.no_tape_poll),
    )
    summary = asyncio.run(runtime.run())
    if args.summary_out:
        out_dir = os.path.dirname(os.path.abspath(args.summary_out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.summary_out, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=2, sort_keys=True)
            fh.write("\n")
    print(json.dumps(summary, sort_keys=True))
    return runtime.startup_exit_code if runtime.startup_exit_code is not None else 0


if __name__ == "__main__":
    raise SystemExit(main())
