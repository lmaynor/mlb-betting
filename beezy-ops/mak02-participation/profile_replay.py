#!/usr/bin/env python3
"""OPS-226 S2 pure-speed build, Step 0 — profiling harness (`s2_profile_replay.py`).

Decomposes the current S2 Python runner's per-RFQ service time into the six
stages named in the Dec 30, 2026 Neon ruling on recorded Dec 30 data:
  (a) ws_parse        — JSON frame encode/decode + WSEventPrefilter + parse_rfq_msg (approx)
  (b) tape_lookup     — TapeConsensus lookups / poll during the RFQ
  (c) metadata_broker — non-send_quote transport/guard calls during the RFQ
  (d) pricing         — pure decision/pricing math inside s2_decide.decide_s2
  (e) send            — in-harness fake send_quote (~0 ms) + live spend_journal RTT
  (f) journal_write   — Journal & FunnelWriter public write calls during the RFQ

Measurement only:
  * Never edits or signals any shipped code or live service.
  * Never makes a network call or connects to a rate broker socket.
  * Reads live funnel SQLite DB strictly via read-only URI (`?mode=ro`).
  * Copies bestbook_books.jsonl into a scratch directory before loading TapeConsensus.
  * All scratch state (journal, funnel, CLV, risk DBs, spend journal) lives in scratch.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass, field
import json
import math
import os
from pathlib import Path
import queue
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
from typing import Any, Callable

CODE_DIR = Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

import s2_runner  # noqa: E402 -- ensures repo root is on sys.path
from s2_runner import S2Runner  # noqa: E402
from admission import DeadlineEventQueue, GameScheduleCache  # noqa: E402
from consensus_tape import TapeConsensus, TapeSnapshotService  # noqa: E402
from engine import ENABLE_ENV_FLAG  # noqa: E402
from funnel import FunnelStore, FunnelWriter  # noqa: E402
from journal import Journal  # noqa: E402
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot  # noqa: E402
from runner import (  # noqa: E402
    KnownRFQSet,
    MetricsRecorder,
    WSEventPrefilter,
    build_schedule_mapping,
    parse_rfq_msg as _orig_parse_rfq_msg,
)
import s2_decide  # noqa: E402
from s2_clv import S2ClvStore  # noqa: E402
from s2_config import S2Config, default_s2_config, s2_candidate_config  # noqa: E402
from dataclasses import replace  # noqa: E402
import s2_engine  # noqa: E402
from s2_engine import S2Engine  # noqa: E402

DEFAULT_FUNNEL_DB = "/home/hatch/workspace/beezy/mak02-participation-s2/funnel.sqlite3"
DEFAULT_TAPE_SRC = "/home/hatch/workspace/beezy/live-odds-measurement/bestbook_books.jsonl"
DEFAULT_SPEND_JOURNAL = "/home/hatch/workspace/beezy/mak02-participation-s2/spend_journal.jsonl"
DEFAULT_OUT_JSON = "/home/hatch/workspace/beezy/step0-profile-2026-12-30.json"

COHORT_A_START = 1798660920.0  # 2026-12-30 20:02:00Z
COHORT_A_END = 1798661520.0    # 2026-12-30 20:12:00Z
COHORT_B_WINDOW_S = 600.0
COHORT_B_LIMIT = 800
DEC30_START_TS = 1798588800.0  # 2026-12-30 00:00:00Z
DEC30_END_TS = 1798675200.0    # 2026-12-31 00:00:00Z
PYO3_BAR_MS = 850.0

STAGE_KEYS = (
    "a_ws_parse",
    "b_tape_lookup",
    "c_metadata_broker",
    "d_pricing",
    "e_send",
    "f_journal_write",
)


def percentile(values: list[float], pct: float) -> float | None:
    """Linear-interpolation percentile matching numpy default."""
    if not values:
        return None
    s = sorted(values)
    if len(s) == 1:
        return float(s[0])
    pos = (len(s) - 1) * (pct / 100.0)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(s) - 1)
    frac = pos - lo
    return float(s[lo] + (s[hi] - s[lo]) * frac)


def _round_or_none(val: float | None, ndigits: int = 4) -> float | None:
    return None if val is None else round(float(val), ndigits)


def _choose_scratch_parent(min_free_bytes: int) -> Path:
    """Pick a temp parent directory with enough free space for the tape copy."""
    candidates = [
        Path(tempfile.gettempdir()),
        Path("/var/tmp"),
        Path.home() / "workspace" / "beezy",
    ]
    for cand_dir in candidates:
        try:
            if not cand_dir.exists():
                continue
            usage = shutil.disk_usage(cand_dir)
            if usage.free >= min_free_bytes:
                return cand_dir
        except OSError:
            continue
    return Path.home() / "workspace" / "beezy"


def _copy_tape_and_stats(src: Path, dst: Path) -> dict[str, Any]:
    """Copy tape file to scratch and scan size, line count, and timestamp range."""
    shutil.copyfile(src, dst)
    size = dst.stat().st_size
    lines = 0
    min_ts: float | None = None
    max_ts: float | None = None
    with dst.open("rb") as fh:
        for raw in fh:
            if not raw.strip():
                continue
            lines += 1
            # Fast timestamp peek from first line and periodic/last lines
            if lines == 1:
                try:
                    t = json.loads(raw).get("t")
                    if isinstance(t, (int, float)):
                        min_ts = float(t)
                        max_ts = float(t)
                except (ValueError, TypeError):
                    pass
    # Scan backwards from EOF for the true tail timestamp
    with dst.open("rb") as fh:
        fh.seek(max(0, size - 65536))
        tail_lines = [ln for ln in fh.read().splitlines() if ln.strip()]
        for raw in reversed(tail_lines):
            try:
                t = json.loads(raw).get("t")
                if isinstance(t, (int, float)):
                    max_ts = float(t)
                    break
            except (ValueError, TypeError):
                continue
    return {
        "source": str(src),
        "path": str(dst),
        "size": int(size),
        "lines": int(lines),
        "min_ts": min_ts,
        "max_ts": max_ts,
        "note": (
            "Dec 30 morning BestBook tape has rolled off under the firehose policy; "
            "this copy covers only the tail window [min_ts, max_ts]."
        ),
    }


def _read_live_send_rtt(spend_journal_path: Path) -> dict[str, Any]:
    """Extract Dec 30 POST /communications/quotes RTTs from spend_journal.jsonl."""
    rtts_ms: list[float] = []
    statuses: dict[str, int] = {}
    if not spend_journal_path.exists():
        return {
            "source": str(spend_journal_path),
            "n": 0,
            "median_ms": None,
            "p95_ms": None,
            "max_ms": None,
            "statuses": statuses,
            "note": "spend_journal.jsonl not found",
        }
    with spend_journal_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            ts = rec.get("ts")
            if not isinstance(ts, (int, float)) or not (DEC30_START_TS <= float(ts) < DEC30_END_TS):
                continue
            if rec.get("endpoint_class") != "write_quote":
                continue
            lat = rec.get("latency_ms")
            if isinstance(lat, (int, float)) and math.isfinite(float(lat)):
                rtts_ms.append(float(lat))
                sk = str(rec.get("status"))
                statuses[sk] = statuses.get(sk, 0) + 1
    note = None
    if statuses and "201" not in statuses:
        note = "All Dec 30 write_quote calls returned non-201 status (e.g., 409 rejections); RTT reflects full venue POST round-trip."
    return {
        "source": str(spend_journal_path),
        "n": len(rtts_ms),
        "median_ms": _round_or_none(percentile(rtts_ms, 50.0)),
        "p95_ms": _round_or_none(percentile(rtts_ms, 95.0)),
        "max_ms": _round_or_none(max(rtts_ms) if rtts_ms else None),
        "statuses": statuses,
        "note": note,
    }


def _reconstruct_rfq_msg(row: dict[str, Any]) -> dict[str, Any]:
    """Reconstruct a Kalshi rfq_created msg dict from a funnel_rfqs row."""
    legs_raw = row.get("legs_json")
    legs = json.loads(legs_raw) if legs_raw else []
    msg: dict[str, Any] = {
        "id": row["rfq_id"],
        "market_ticker": row.get("market_ticker") or "",
        "mve_selected_legs": [
            {
                "event_ticker": str(leg.get("event_ticker") or ""),
                "market_ticker": str(leg.get("market_ticker") or ""),
                "side": str(leg.get("side") or "").lower(),
            }
            for leg in legs
            if isinstance(leg, dict)
        ],
    }
    if row.get("contracts_raw") is not None:
        msg["contracts_fp"] = str(row["contracts_raw"])
    if row.get("target_cost_dollars") is not None:
        msg["target_cost_dollars"] = f"{float(row['target_cost_dollars']):.2f}"
    if row.get("target_cost_excludes_fees") is not None:
        msg["target_cost_excludes_fees"] = bool(int(row["target_cost_excludes_fees"]))
    return msg


def _load_cohorts(
    funnel_db_path: str,
    harness_start_ts: float,
    cohort_a_limit: int | None = None,
    cohort_b_limit: int = COHORT_B_LIMIT,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Read Cohort A and Cohort B strictly read-only from the live funnel SQLite DB."""
    uri = f"file:{funnel_db_path}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        cols = (
            "rfq_id, first_seen_ts, received_ts, market_ticker, contracts_raw, "
            "legs_json, game_keys_json, earliest_start_ts, decision_action, "
            "decision_reason, decision_latency_ms, target_cost_dollars, "
            "target_cost_excludes_fees"
        )
        sql_a = (
            f"SELECT {cols} FROM funnel_rfqs "
            "WHERE received_ts >= ? AND received_ts < ? "
            "AND decision_latency_ms IS NOT NULL "
            "ORDER BY received_ts ASC"
        )
        params_a: list[Any] = [COHORT_A_START, COHORT_A_END]
        if cohort_a_limit is not None and cohort_a_limit > 0:
            sql_a += " LIMIT ?"
            params_a.append(int(cohort_a_limit))
        rows_a = [dict(r) for r in con.execute(sql_a, params_a).fetchall()]

        b_start = harness_start_ts - COHORT_B_WINDOW_S
        raw_b_total, stale_b_count = con.execute(
            "SELECT COUNT(*), "
            "COALESCE(SUM(CASE WHEN decision_reason = 'STALE_AT_INTAKE' THEN 1 ELSE 0 END), 0) "
            "FROM funnel_rfqs "
            "WHERE received_ts >= ? AND received_ts <= ? "
            "AND decision_latency_ms IS NOT NULL",
            (b_start, harness_start_ts),
        ).fetchone()
        sql_b = (
            f"SELECT {cols} FROM funnel_rfqs "
            "WHERE received_ts >= ? AND received_ts <= ? "
            "AND decision_latency_ms IS NOT NULL "
            "AND legs_json IS NOT NULL AND legs_json != '[]' "
            "ORDER BY received_ts ASC LIMIT ?"
        )
        rows_b = [dict(r) for r in con.execute(sql_b, (b_start, harness_start_ts, int(cohort_b_limit))).fetchall()]
    finally:
        con.close()

    meta = {
        "cohort_b_window_start": b_start,
        "cohort_b_window_end": harness_start_ts,
        "cohort_b_raw_window_n": int(raw_b_total or 0),
        "cohort_b_stale_at_intake_skipped": int(stale_b_count or 0),
    }
    return rows_a, rows_b, meta


class _ProfileFakeClient:
    """Zero-network fake client providing read surfaces for S2TransportGuard."""

    def __init__(self, cash_dollars: str = "100.00", exchange_index: int = 1):
        self._cash = cash_dollars
        self._exchange_index = exchange_index
        self.calls: list[tuple[str, str]] = []

    def request(self, method: str, path: str, params: dict | None = None, **kwargs):
        self.calls.append((method, path))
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


class _ProfileFakeTransport:
    """Zero-network fake transport in the style of test_s2_freshness_confirm._RecordingTransport."""

    def __init__(
        self,
        cash_dollars: str = "100.00",
        exchange_index: int = 1,
        qty_lookup: Callable[[str], float | None] | None = None,
    ):
        self.client = _ProfileFakeClient(cash_dollars=cash_dollars, exchange_index=exchange_index)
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
class _RFQRecord:
    rfq_id: str
    total_ms: float = 0.0
    handle_event_only_ms: float = 0.0
    stage_ms: dict[str, float] = field(default_factory=lambda: {k: 0.0 for k in STAGE_KEYS})
    stage_calls: dict[str, int] = field(default_factory=lambda: {k: 0 for k in STAGE_KEYS})
    legs_total: int = 0
    legs_resolved: int = 0
    all_legs_resolved: bool = False
    pricer_reached: bool = False
    decision_action: str | None = None
    decision_reason: str | None = None
    recorded_service_ms: float | None = None
    # Informational diagnostics (outside canonical a..f accounting)
    prop_pricing_ms: float = 0.0
    prop_pricing_excl_ms: float = 0.0
    journal_read_ms: float = 0.0
    ledger_ms: float = 0.0


class _StageProfiler:
    """Thread-scoped, re-entrancy-safe stage timer via monkeypatch wrappers."""

    def __init__(self) -> None:
        self._owner_tid = threading.get_ident()
        self._active: _RFQRecord | None = None
        self._depths: dict[str, int] = {k: 0 for k in STAGE_KEYS}
        self._diag_depths: dict[str, int] = {"prop": 0, "jread": 0, "ledger": 0}
        self._restorers: list[Callable[[], None]] = []

    @contextmanager
    def rfq(self, rec: _RFQRecord):
        self._active = rec
        self._depths = {k: 0 for k in STAGE_KEYS}
        self._diag_depths = {"prop": 0, "jread": 0, "ledger": 0}
        try:
            yield rec
        finally:
            self._active = None

    def _wrap_callable(self, fn: Callable, stage: str) -> Callable:
        def wrapped(*args, **kwargs):
            rec = self._active
            if rec is None or threading.get_ident() != self._owner_tid:
                return fn(*args, **kwargs)
            rec.stage_calls[stage] += 1
            depth = self._depths[stage]
            if depth == 0:
                t0 = time.perf_counter()
                self._depths[stage] = 1
                try:
                    return fn(*args, **kwargs)
                finally:
                    rec.stage_ms[stage] += (time.perf_counter() - t0) * 1000.0
                    self._depths[stage] = 0
            self._depths[stage] = depth + 1
            try:
                return fn(*args, **kwargs)
            finally:
                self._depths[stage] = depth

        return wrapped

    def _wrap_diag(self, fn: Callable, key: str, attr: str) -> Callable:
        def wrapped(*args, **kwargs):
            rec = self._active
            if rec is None or threading.get_ident() != self._owner_tid:
                return fn(*args, **kwargs)
            depth = self._diag_depths[key]
            if depth == 0:
                t0 = time.perf_counter()
                self._diag_depths[key] = 1
                try:
                    return fn(*args, **kwargs)
                finally:
                    setattr(rec, attr, getattr(rec, attr) + (time.perf_counter() - t0) * 1000.0)
                    self._diag_depths[key] = 0
            self._diag_depths[key] = depth + 1
            try:
                return fn(*args, **kwargs)
            finally:
                self._diag_depths[key] = depth

        return wrapped

    def patch_attr(self, obj: Any, name: str, stage: str) -> None:
        if obj is None or not hasattr(obj, name):
            return
        orig = getattr(obj, name)
        if not callable(orig):
            return
        setattr(obj, name, self._wrap_callable(orig, stage))
        self._restorers.append(lambda o=obj, n=name, v=orig: setattr(o, n, v))

    def patch_diag(self, obj: Any, name: str, key: str, attr: str) -> None:
        if obj is None or not hasattr(obj, name):
            return
        orig = getattr(obj, name)
        if not callable(orig):
            return
        setattr(obj, name, self._wrap_diag(orig, key, attr))
        self._restorers.append(lambda o=obj, n=name, v=orig: setattr(o, n, v))

    def patch_prop_pricing(self, runner: S2Runner) -> None:
        orig = runner._try_prop_pricing

        def wrapped(*args, **kwargs):
            rec = self._active
            if rec is None or threading.get_ident() != self._owner_tid:
                return orig(*args, **kwargs)
            depth = self._diag_depths["prop"]
            if depth == 0:
                b0 = rec.stage_ms["b_tape_lookup"]
                f0 = rec.stage_ms["f_journal_write"]
                t0 = time.perf_counter()
                self._diag_depths["prop"] = 1
                try:
                    return orig(*args, **kwargs)
                finally:
                    dt = (time.perf_counter() - t0) * 1000.0
                    nested = (rec.stage_ms["b_tape_lookup"] - b0) + (rec.stage_ms["f_journal_write"] - f0)
                    rec.prop_pricing_ms += dt
                    rec.prop_pricing_excl_ms += max(0.0, dt - nested)
                    self._diag_depths["prop"] = 0
            self._diag_depths["prop"] = depth + 1
            try:
                return orig(*args, **kwargs)
            finally:
                self._diag_depths["prop"] = depth

        runner._try_prop_pricing = wrapped
        self._restorers.append(lambda: setattr(runner, "_try_prop_pricing", orig))

    def patch_decide(self) -> None:
        orig = s2_decide.decide_s2

        def wrapped(*args, **kwargs):
            rec = self._active
            if rec is None or threading.get_ident() != self._owner_tid:
                return orig(*args, **kwargs)
            rec.pricer_reached = True
            rec.stage_calls["d_pricing"] += 1
            depth = self._depths["d_pricing"]
            if depth == 0:
                t0 = time.perf_counter()
                self._depths["d_pricing"] = 1
                try:
                    return orig(*args, **kwargs)
                finally:
                    rec.stage_ms["d_pricing"] += (time.perf_counter() - t0) * 1000.0
                    self._depths["d_pricing"] = 0
            self._depths["d_pricing"] = depth + 1
            try:
                return orig(*args, **kwargs)
            finally:
                self._depths["d_pricing"] = depth

        orig_eng = s2_engine.decide_s2
        orig_run = s2_runner.decide_s2
        s2_decide.decide_s2 = wrapped
        s2_engine.decide_s2 = wrapped
        s2_runner.decide_s2 = wrapped

        def _restore():
            s2_decide.decide_s2 = orig
            s2_engine.decide_s2 = orig_eng
            s2_runner.decide_s2 = orig_run

        self._restorers.append(_restore)

    def patch_build_legs(self, runner: S2Runner) -> None:
        orig = runner._build_leg_inputs_partial

        def wrapped(raw_legs, snap, *, now):
            built, book_counts, all_complete, leg_failures, leg_failure_detail = orig(raw_legs, snap, now=now)
            rec = self._active
            if rec is not None and threading.get_ident() == self._owner_tid:
                rec.legs_total = len(raw_legs)
                # Count legs that produced an S2LegInput without failing
                failed = set(leg_failures.keys())
                rec.legs_resolved = sum(1 for lg in built if lg.ticker not in failed)
                rec.all_legs_resolved = bool(all_complete)
            return built, book_counts, all_complete, leg_failures, leg_failure_detail

        runner._build_leg_inputs_partial = wrapped
        self._restorers.append(lambda: setattr(runner, "_build_leg_inputs_partial", orig))

    def restore(self) -> None:
        for fn in reversed(self._restorers):
            fn()
        self._restorers.clear()


def _build_synthetic_espn_snapshot(rows: list[dict[str, Any]], now: float) -> GameStateSnapshot:
    """Build a local GameStateSnapshot covering all game_keys seen in rows (zero network)."""
    games: dict[str, GameState] = {}
    for row in rows:
        gk_raw = row.get("game_keys_json")
        if not gk_raw:
            continue
        try:
            gks = json.loads(gk_raw)
        except ValueError:
            continue
        earliest = row.get("earliest_start_ts")
        start_ts = float(earliest) if isinstance(earliest, (int, float)) else (now + 7200.0)
        for gk in gks:
            if not isinstance(gk, str) or gk in games:
                continue
            # Game key format: nba:YYYY-MM-DD:AWAY@HOME
            home, away = "HOME", "AWAY"
            parts = gk.split(":")
            if len(parts) == 3 and "@" in parts[2]:
                away, home = parts[2].split("@", 1)
            games[gk] = GameState(gk, f"evt-{len(games)}", start_ts, "pre", "STATUS_SCHEDULED", home, away)
    return GameStateSnapshot(games=games, fetched_at=now)


def _summarize_records(records: list[_RFQRecord]) -> dict[str, Any]:
    n = len(records)
    totals = [r.total_ms for r in records]
    he_only = [r.handle_event_only_ms for r in records]
    med_total = percentile(totals, 50.0)
    p95_total = percentile(totals, 95.0)
    max_total = max(totals) if totals else None

    stages_out: dict[str, Any] = {}
    sum_med = 0.0
    sum_p95 = 0.0
    for k in STAGE_KEYS:
        vals = [r.stage_ms[k] for r in records]
        calls = [r.stage_calls[k] for r in records]
        med = percentile(vals, 50.0)
        p95 = percentile(vals, 95.0)
        mx = max(vals) if vals else None
        sum_med += med or 0.0
        sum_p95 += p95 or 0.0
        fired_n = sum(1 for c in calls if c > 0)
        stages_out[k] = {
            "n": n,
            "fired_n": fired_n,
            "median_ms": _round_or_none(med),
            "p95_ms": _round_or_none(p95),
            "max_ms": _round_or_none(mx),
            "calls_per_rfq": _round_or_none(sum(calls) / n if n else 0.0, 3),
            "median_share_pct": _round_or_none((med / med_total * 100.0) if (med_total and med is not None) else None, 2),
            "p95_share_pct": _round_or_none((p95 / p95_total * 100.0) if (p95_total and p95 is not None) else None, 2),
        }

    pricer_vals = [r.stage_ms["d_pricing"] for r in records if r.pricer_reached]
    rec_srv = [r.recorded_service_ms for r in records if r.recorded_service_ms is not None]
    legs_total = sum(r.legs_total for r in records)
    legs_resolved = sum(r.legs_resolved for r in records)
    rfqs_all_resolved = sum(1 for r in records if r.all_legs_resolved)

    reasons: dict[str, int] = {}
    for r in records:
        rk = f"{r.decision_action}:{r.decision_reason}"
        reasons[rk] = reasons.get(rk, 0) + 1
    top_reasons = dict(sorted(reasons.items(), key=lambda kv: -kv[1])[:10])

    return {
        "n": n,
        "stages": stages_out,
        "totals": {
            "harness_median_ms": _round_or_none(med_total),
            "harness_p95_ms": _round_or_none(p95_total),
            "harness_max_ms": _round_or_none(max_total),
            "handle_event_only_median_ms": _round_or_none(percentile(he_only, 50.0)),
            "handle_event_only_p95_ms": _round_or_none(percentile(he_only, 95.0)),
            "sum_stage_medians_ms": _round_or_none(sum_med),
            "sum_stage_p95s_ms": _round_or_none(sum_p95),
            "accounting_median_pct": _round_or_none((sum_med / med_total * 100.0) if med_total else None, 2),
            "accounting_p95_pct": _round_or_none((sum_p95 / p95_total * 100.0) if p95_total else None, 2),
        },
        "pricer": {
            "reached_n": len(pricer_vals),
            "pure_pricing_median_ms": _round_or_none(percentile(pricer_vals, 50.0)),
            "pure_pricing_p95_ms": _round_or_none(percentile(pricer_vals, 95.0)),
            "pure_pricing_max_ms": _round_or_none(max(pricer_vals) if pricer_vals else None),
        },
        "leg_resolution": {
            "legs_total": legs_total,
            "legs_resolved": legs_resolved,
            "leg_resolution_share": _round_or_none((legs_resolved / legs_total) if legs_total else 0.0, 4),
            "rfqs_all_legs_resolved": rfqs_all_resolved,
            "rfqs_all_legs_resolved_share": _round_or_none((rfqs_all_resolved / n) if n else 0.0, 4),
        },
        "recorded_service": {
            "n": len(rec_srv),
            "median_ms": _round_or_none(percentile(rec_srv, 50.0)),
            "p95_ms": _round_or_none(percentile(rec_srv, 95.0)),
            "max_ms": _round_or_none(max(rec_srv) if rec_srv else None),
        },
        "diagnostics": {
            "prop_pricing_median_ms": _round_or_none(percentile([r.prop_pricing_ms for r in records], 50.0)),
            "prop_pricing_p95_ms": _round_or_none(percentile([r.prop_pricing_ms for r in records], 95.0)),
            "prop_pricing_excl_median_ms": _round_or_none(percentile([r.prop_pricing_excl_ms for r in records], 50.0)),
            "prop_pricing_excl_p95_ms": _round_or_none(percentile([r.prop_pricing_excl_ms for r in records], 95.0)),
            "journal_read_median_ms": _round_or_none(percentile([r.journal_read_ms for r in records], 50.0)),
            "journal_read_p95_ms": _round_or_none(percentile([r.journal_read_ms for r in records], 95.0)),
            "ledger_median_ms": _round_or_none(percentile([r.ledger_ms for r in records], 50.0)),
            "ledger_p95_ms": _round_or_none(percentile([r.ledger_ms for r in records], 95.0)),
        },
        "top_reasons": top_reasons,
    }


def _replay_cohort(
    *,
    name: str,
    rows: list[dict[str, Any]],
    tape: TapeConsensus,
    tape_head_ts: float,
    scratch_dir: Path,
    cfg_base: S2Config,
    espn_snap: GameStateSnapshot | None = None,
    force_balance_refresh_on_first: bool = False,
) -> tuple[list[_RFQRecord], dict[str, Any]]:
    """Construct a full S2Runner (zero network, broker=None) and replay rows."""
    cdir = scratch_dir / f"cohort_{name}"
    cdir.mkdir(parents=True, exist_ok=True)
    cfg = replace(cfg_base, state_dir=str(cdir), require_probe_confirmation=False)
    cand_cfg = s2_candidate_config(cfg)

    cur_now = [float(tape_head_ts)]
    mono_now = [1000.0]

    journal = Journal(str(cdir / "journal.sqlite3"))
    funnel_store = FunnelStore(str(cdir / "funnel.sqlite3"), defer_commits=True)
    funnel_writer = FunnelWriter(funnel_store)
    clv_store = S2ClvStore(str(cdir / "s2_clv.sqlite3"))
    def _qty_lookup(rfq_id: str) -> float | None:
        q = journal.quote_for_rfq(rfq_id)
        return float(q["quantity"]) if (q is not None and q.get("quantity") is not None) else None

    transport = _ProfileFakeTransport(
        exchange_index=cfg.quoting_exchange_index,
        qty_lookup=_qty_lookup,
    )
    # Explicit minimal env without KALSHI_RATE_BROKER_SOCKET guarantees broker=None.
    engine = S2Engine(
        journal,
        cfg=cfg,
        transport=transport,
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: cur_now[0],
        mono_clock=lambda: mono_now[0],
        state_dir=str(cdir),
        broker=None,
    )
    assert engine.broker is None, "broker must be None in profiling harness"

    if espn_snap is None:
        espn_snap = _build_synthetic_espn_snapshot(rows, tape_head_ts)

    # Keep ESPN snapshot fresh at every synthetic clock tick
    def _espn_fn():
        return GameStateSnapshot(games=espn_snap.games, fetched_at=cur_now[0])

    runner = S2Runner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=_espn_fn,
        transport=transport,
        cfg=cand_cfg,
        s2_cfg=cfg,
        funnel=funnel_writer,
        known_rfqs=KnownRFQSet(),
        metrics=MetricsRecorder(clock=lambda: cur_now[0]),
        funnel_retention=True,
        clv_store=clv_store,
        clock=lambda: cur_now[0],
        mono_clock=lambda: mono_now[0],
        parlay_client=None,
    )

    if force_balance_refresh_on_first:
        # Expire the boot balance read so the first quote-eligible RFQ triggers
        # refresh_shard_balance -> get_portfolio_balance inside handle_event.
        engine._shard_cash_ts = 0.0
        engine._shard_cash_ts_by_idx.clear()
        engine._last_balance_attempt_ts = None

    ev_queue = DeadlineEventQueue(
        maxsize=4096,
        clock=lambda: cur_now[0],
        freshness_bound_s=cfg.intake_freshness_bound_s,
    )
    schedule_cache = GameScheduleCache()
    schedule_cache.update(build_schedule_mapping(tape, _espn_fn()))
    prefilter = WSEventPrefilter(
        ev_queue,
        runner.known_rfqs,
        clock=lambda: cur_now[0],
        schedule_cache=schedule_cache,
        admission_cfg=cand_cfg,
    )

    prof = _StageProfiler()
    # Stage (a): parse_rfq_msg inside handle_event (frame encode/decode + prefilter timed below)
    prof.patch_attr(s2_runner, "parse_rfq_msg", "a_ws_parse")
    # Stage (b): TapeConsensus methods
    for meth in (
        "leg",
        "leg_detail",
        "leg_constituents",
        "poll",
        "player_for",
        "construction_plan",
        "raw_books_for_ticker",
        "raw_books_for_key",
        "prop_identity",
        "lines_for",
        "player_names_for_key",
    ):
        prof.patch_attr(tape, meth, "b_tape_lookup")
    # Stage (c): non-send_quote transport / guard calls
    broker_methods = (
        "get_leg_market_status",
        "get_portfolio_balance",
        "get_quotes",
        "get_quote",
        "get_account_limits",
        "get_settlements",
        "get_market",
    )
    for meth in broker_methods:
        prof.patch_attr(engine.transport, meth, "c_metadata_broker")
        if engine._venue_reader is not None and engine._venue_reader is not engine.transport:
            prof.patch_attr(engine._venue_reader, meth, "c_metadata_broker")
        prof.patch_attr(transport, meth, "c_metadata_broker")
    prof.patch_attr(transport.client, "request", "c_metadata_broker")
    # Stage (d): s2_decide.decide_s2
    prof.patch_decide()
    # Stage (e): send_quote
    prof.patch_attr(engine.transport, "send_quote", "e_send")
    prof.patch_attr(transport, "send_quote", "e_send")
    # Stage (f): Journal and FunnelWriter write methods
    for meth in (
        "event",
        "record_decision",
        "register_component",
        "persist_intent",
        "set_quote_state",
        "mark_sent",
        "mark_acked",
        "meta_set",
        "meta_del",
        "trip_kill",
        "reset_kill",
        "record_execution",
        "settle_position",
        "mark_reconciled",
        "add_cash_event",
    ):
        prof.patch_attr(journal, meth, "f_journal_write")
    for meth in (
        "record_rfq",
        "update_decision",
        "record_sample",
        "mark_deleted",
        "bump_minute",
        "bump_class_count",
        "record_metrics",
        "flush",
    ):
        prof.patch_attr(funnel_writer, meth, "f_journal_write")
    # Informational diagnostics
    prof.patch_prop_pricing(runner)
    for meth in ("decision_for_rfq", "quote_for_rfq", "components", "meta_get"):
        prof.patch_diag(journal, meth, "jread", "journal_read_ms")
    prof.patch_diag(engine, "_component_index_from_journal", "jread", "journal_read_ms")
    prof.patch_diag(engine.ledger, "check_and_reserve", "ledger", "ledger_ms")
    prof.patch_diag(engine.ledger, "release_quote", "ledger", "ledger_ms")
    prof.patch_build_legs(runner)

    records: list[_RFQRecord] = []
    try:
        for row in rows:
            rec_ts = float(row["received_ts"])
            syn_now = max(rec_ts, tape_head_ts)
            cur_now[0] = syn_now
            mono_now[0] += 0.01

            msg = _reconstruct_rfq_msg(row)
            rec = _RFQRecord(rfq_id=str(row["rfq_id"]))
            if row.get("decision_latency_ms") is not None and row.get("first_seen_ts") is not None:
                rec.recorded_service_ms = float(row["decision_latency_ms"]) - (
                    (float(row["first_seen_ts"]) - rec_ts) * 1000.0
                )

            with prof.rfq(rec):
                t_all0 = time.perf_counter()

                # Stage (a) approximation: frame encode/decode + WSEventPrefilter
                t_ws0 = time.perf_counter()
                frame = json.loads(json.dumps({"type": "rfq_created", "msg": msg}))
                prefilter("rfq_created", frame["msg"], syn_now)
                rec.stage_ms["a_ws_parse"] += (time.perf_counter() - t_ws0) * 1000.0
                rec.stage_calls["a_ws_parse"] += 1
                # Drain stub queue so it never fills up
                while ev_queue.qsize() > 0:
                    try:
                        ev_queue.get(timeout=0.0)
                    except queue.Empty:
                        break

                t_he0 = time.perf_counter()
                dec = runner.handle_event(
                    "rfq_created",
                    frame["msg"],
                    received_ts=syn_now,
                    receipt_mono=mono_now[0],
                )
                rec.handle_event_only_ms = (time.perf_counter() - t_he0) * 1000.0
                rec.total_ms = (time.perf_counter() - t_all0) * 1000.0

            if dec is not None:
                rec.decision_action = getattr(dec, "action", None)
                rec.decision_reason = getattr(dec, "reason", None)
            records.append(rec)
    finally:
        prof.restore()
        funnel_writer.close(timeout=10.0)
        clv_store.close()
        engine.ledger.close()
        journal.close()

    return records, _summarize_records(records)


def _print_table(report: dict[str, Any]) -> None:
    print("\n=== OPS-226 S2 STEP 0 PROFILING REPORT (Dec 30, 2026) ===")
    print(f"Method: {report['method']}")
    tc = report["tape_copy"]
    print(
        f"Tape copy: {tc['size']:,} bytes | {tc['lines']:,} lines | "
        f"ts=[{tc['min_ts']}, {tc['max_ts']}]"
    )
    print(f"  Note: {tc['note']}")

    ca = report["cohorts"]["A"]
    cb = report["cohorts"]["B"]
    print(
        f"\nCohort A (validation): n={ca['n']} | "
        f"recorded service med={ca['recorded_service_median_ms']} ms, p95={ca['recorded_service_p95_ms']} ms | "
        f"harness med={ca['harness_median_ms']} ms, p95={ca['harness_p95_ms']} ms"
    )
    print(
        f"Cohort B (tape-resolvable): n={cb['n']} (raw 10m window={cb['raw_window_n']}, "
        f"STALE_AT_INTAKE skipped={cb['stale_at_intake_skipped']}) | "
        f"leg resolution={cb['legs_resolved']}/{cb['legs_total']} ({cb['leg_resolution_share']*100:.1f}%) | "
        f"all-legs-resolved RFQs={cb['rfqs_all_legs_resolved']}/{cb['n']} ({cb['rfqs_all_legs_resolved_share']*100:.1f}%)"
    )

    print(f"\nStage breakdown (primary cohort = {report['primary_cohort']}):")
    hdr = f"{'Stage':<20} {'Median(ms)':>11} {'P95(ms)':>10} {'Max(ms)':>10} {'Calls/RFQ':>10} {'Med%':>7} {'P95%':>7} {'Fired':>7}"
    print(hdr)
    print("-" * len(hdr))
    for k in STAGE_KEYS:
        s = report["stages"][k]
        print(
            f"{k:<20} "
            f"{str(s['median_ms']):>11} "
            f"{str(s['p95_ms']):>10} "
            f"{str(s['max_ms']):>10} "
            f"{str(s['calls_per_rfq']):>10} "
            f"{str(s['median_share_pct']):>7} "
            f"{str(s['p95_share_pct']):>7} "
            f"{s['fired_n']:>7}"
        )
    tot = report["totals"]
    print("-" * len(hdr))
    print(
        f"{'TOTAL (ws+handle)':<20} "
        f"{str(tot['harness_median_ms']):>11} "
        f"{str(tot['harness_p95_ms']):>10} "
        f"{str(tot['harness_max_ms']):>10} "
        f"{'':>10} "
        f"{str(tot['accounting_median_pct']):>7} "
        f"{str(tot['accounting_p95_pct']):>7}"
    )
    print(
        f"  handle_event only: med={tot['handle_event_only_median_ms']} ms, "
        f"p95={tot['handle_event_only_p95_ms']} ms"
    )
    ls = report["live_send_rtt"]
    print(
        f"  live POST /communications/quotes RTT (Dec 30 spend_journal): "
        f"n={ls['n']}, med={ls['median_ms']} ms, p95={ls['p95_ms']} ms, max={ls['max_ms']} ms, "
        f"statuses={ls['statuses']}"
    )
    pr = report["pricer"]
    print(
        f"\nPricer (s2_decide.decide_s2 on all-legs-resolved RFQs): "
        f"reached_n={pr['reached_n']}, med={pr['pure_pricing_median_ms']} ms, "
        f"p95={pr['pure_pricing_p95_ms']} ms, max={pr['pure_pricing_max_ms']} ms"
    )
    diag = report.get("cohort_a_full", {}).get("diagnostics", {})
    diag_b = report.get("cohort_b_full", {}).get("diagnostics", {})
    if diag or diag_b:
        print(
            "  Residual diagnostics (outside canonical a..f): "
            f"A prop_pricing_excl med={diag.get('prop_pricing_excl_median_ms')} / p95={diag.get('prop_pricing_excl_p95_ms')} ms, "
            f"jread med={diag.get('journal_read_median_ms')} / p95={diag.get('journal_read_p95_ms')} ms | "
            f"B prop_pricing_excl med={diag_b.get('prop_pricing_excl_median_ms')} / p95={diag_b.get('prop_pricing_excl_p95_ms')} ms, "
            f"jread med={diag_b.get('journal_read_median_ms')} / p95={diag_b.get('journal_read_p95_ms')} ms"
        )
    v = report["verdict"]
    esc = "YES — PyO3 kernel escalation REQUIRED" if v["pyo3_escalation_required"] else "NO — Python pricer stays"
    print(
        f"\nVERDICT: pure_pricing_p95_ms={v['pure_pricing_p95_ms']} ms vs bar={v['bar_ms']} ms | "
        f"pyo3_escalation_required={v['pyo3_escalation_required']} ({esc})"
    )


def _run_selftest() -> int:
    """Run 5 synthetic RFQs through the harness and assert every stage fired and totals > 0."""
    now = 1798667000.0
    with tempfile.TemporaryDirectory(prefix="s2-step0-selftest-") as td:
        scratch = Path(td)
        tape_path = scratch / "tape.jsonl"
        rows_tape = []
        for tk, p, ev in (
            ("KXNBAGAME-26DEC30BOSCHI-BOS", 0.70, "nba:2026-12-30-BOS-CHI"),
            ("KXNBAGAME-26DEC30PHIPHX-PHI", 0.50, "nba:2026-12-30-PHI-PHX"),
        ):
            for book in ("dk", "fd", "mgm"):
                rows_tape.append({
                    "tk": tk, "book": book, "side": "yes", "prob": p, "t": now,
                    "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False,
                })
                rows_tape.append({
                    "tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": now,
                    "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False,
                })
        tape_path.write_text("\n".join(json.dumps(r) for r in rows_tape) + "\n", encoding="utf-8")
        tape = TapeConsensus(str(tape_path))

        synth_rows: list[dict[str, Any]] = []
        legs_ok = [
            {"event_ticker": "KXNBAGAME-26DEC30BOSCHI", "market_ticker": "KXNBAGAME-26DEC30BOSCHI-BOS", "side": "yes"},
            {"event_ticker": "KXNBAGAME-26DEC30PHIPHX", "market_ticker": "KXNBAGAME-26DEC30PHIPHX-PHI", "side": "yes"},
        ]
        for i in range(5):
            synth_rows.append({
                "rfq_id": f"selftest-{i}",
                "first_seen_ts": now,
                "received_ts": now,
                "market_ticker": "KXMVECROSSCATEGORY-SELFTEST",
                "contracts_raw": None,
                "legs_json": json.dumps(legs_ok),
                "game_keys_json": json.dumps(["nba:2026-12-30:BOS@CHI", "nba:2026-12-30:PHI@PHX"]),
                "earliest_start_ts": now + 3600.0,
                "decision_action": None,
                "decision_reason": None,
                "decision_latency_ms": None,
                "target_cost_dollars": 10.0,
                "target_cost_excludes_fees": 0,
            })

        records, summary = _replay_cohort(
            name="selftest",
            rows=synth_rows,
            tape=tape,
            tape_head_ts=now,
            scratch_dir=scratch,
            cfg_base=default_s2_config(),
            force_balance_refresh_on_first=True,
        )
        assert len(records) == 5, f"expected 5 records, got {len(records)}"
        for r in records:
            assert r.total_ms > 0.0, f"non-positive total for {r.rfq_id}: {r.total_ms}"
            assert r.handle_event_only_ms > 0.0, f"non-positive handle_event for {r.rfq_id}"
        for k in STAGE_KEYS:
            fired = summary["stages"][k]["fired_n"]
            assert fired >= 1, f"stage {k} never fired in selftest (fired_n={fired})"
        assert summary["pricer"]["reached_n"] >= 1, "pricer never reached in selftest"
        print(
            "SELFTEST PASSED: 5/5 synthetic RFQs; "
            + ", ".join(f"{k}={summary['stages'][k]['fired_n']}" for k in STAGE_KEYS)
            + f"; pricer_reached={summary['pricer']['reached_n']}"
            + f"; med_total={summary['totals']['harness_median_ms']} ms"
        )
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OPS-226 S2 Step 0 profiling harness")
    parser.add_argument("--selftest", action="store_true", help="Run 5 synthetic RFQs and assert all stage timers fire")
    parser.add_argument("--funnel-db", default=DEFAULT_FUNNEL_DB)
    parser.add_argument("--tape-src", default=DEFAULT_TAPE_SRC)
    parser.add_argument("--spend-journal", default=DEFAULT_SPEND_JOURNAL)
    parser.add_argument("--out-json", default=DEFAULT_OUT_JSON)
    parser.add_argument("--cohort-a-limit", type=int, default=0, help="0 = all rows in Cohort A window")
    parser.add_argument("--cohort-b-limit", type=int, default=COHORT_B_LIMIT)
    parser.add_argument("--cohort-b-end-ts", type=float, default=0.0, help="0 = now; override end timestamp for Cohort B 10m window")
    parser.add_argument("--snapshot-tape", action="store_true", help="Route TapeConsensus through TapeSnapshotService (caught up + background poller)")
    parser.add_argument("--cohort-b-only", action="store_true", help="Skip Cohort A replay and measure Cohort B only")
    parser.add_argument("--keep-scratch", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        return _run_selftest()

    harness_start_ts = time.time()
    tape_src = Path(args.tape_src)
    tape_size = tape_src.stat().st_size
    scratch_parent = _choose_scratch_parent(max(tape_size * 2, 256 * 1024 * 1024))
    scratch_dir = Path(tempfile.mkdtemp(prefix="s2-step0-scratch-", dir=str(scratch_parent)))
    tape_svc: TapeSnapshotService | None = None
    try:
        print(f"Scratch dir: {scratch_dir}")
        t0 = time.perf_counter()
        tape_copy_info = _copy_tape_and_stats(tape_src, scratch_dir / "bestbook_books.jsonl")
        print(
            f"Copied tape in {time.perf_counter() - t0:.2f}s: "
            f"{tape_copy_info['size']:,} bytes, {tape_copy_info['lines']:,} lines"
        )
        t0 = time.perf_counter()
        if args.snapshot_tape:
            tape_svc = TapeSnapshotService(tape_copy_info["path"])
            caught_ts = tape_svc.caught_up()
            tape_svc.start()
            tape = tape_svc
            print(
                f"Loaded TapeSnapshotService (caught_up head_ts={caught_ts}) in "
                f"{time.perf_counter() - t0:.2f}s"
            )
        else:
            tape = TapeConsensus(tape_copy_info["path"])
            print(f"Loaded TapeConsensus in {time.perf_counter() - t0:.2f}s")
        tape_head_ts = float(tape_copy_info["max_ts"] or harness_start_ts)

        b_end_ts = float(args.cohort_b_end_ts) if args.cohort_b_end_ts > 0.0 else harness_start_ts
        rows_a, rows_b, cohort_meta = _load_cohorts(
            args.funnel_db,
            b_end_ts,
            cohort_a_limit=(args.cohort_a_limit or None),
            cohort_b_limit=args.cohort_b_limit,
        )
        print(f"Loaded Cohort A: {len(rows_a)} rows | Cohort B: {len(rows_b)} rows (raw 10m window: {cohort_meta['cohort_b_raw_window_n']}, STALE_AT_INTAKE skipped: {cohort_meta['cohort_b_stale_at_intake_skipped']})")

        cfg_base = default_s2_config()
        if args.cohort_b_only:
            _recs_a, sum_a = [], _summarize_records([])
            print("Skipped Cohort A (--cohort-b-only)")
        else:
            t0 = time.perf_counter()
            _recs_a, sum_a = _replay_cohort(
                name="A",
                rows=rows_a,
                tape=tape,
                tape_head_ts=tape_head_ts,
                scratch_dir=scratch_dir,
                cfg_base=cfg_base,
            )
            print(f"Replayed Cohort A in {time.perf_counter() - t0:.2f}s (pricer_reached={sum_a['pricer']['reached_n']})")

        t0 = time.perf_counter()
        _recs_b, sum_b = _replay_cohort(
            name="B",
            rows=rows_b,
            tape=tape,
            tape_head_ts=tape_head_ts,
            scratch_dir=scratch_dir,
            cfg_base=cfg_base,
        )
        print(f"Replayed Cohort B in {time.perf_counter() - t0:.2f}s (pricer_reached={sum_b['pricer']['reached_n']})")

        live_send = _read_live_send_rtt(Path(args.spend_journal))

        # Prefer Cohort B as primary when it has more tape-resolved pricer hits; else A.
        primary_name = "B" if sum_b["pricer"]["reached_n"] >= sum_a["pricer"]["reached_n"] else "A"
        primary = sum_b if primary_name == "B" else sum_a
        # For verdict, pool all pricer-reached RFQs if primary reached 0, else use primary.
        pure_p95 = primary["pricer"]["pure_pricing_p95_ms"]
        pyo3_req = bool(pure_p95 is not None and pure_p95 > PYO3_BAR_MS)

        report: dict[str, Any] = {
            "generated_at_ts": harness_start_ts,
            "method": (
                "full S2Runner.handle_event('rfq_created', ...) replay with zero-network fake transport "
                "(broker=None in S2TransportGuard), parlay_client=None, synthetic local GameStateSnapshot, "
                "scratch Journal/FunnelWriter/S2ClvStore/S2RiskLedger, and frozen TapeConsensus copy. "
                "Stage (a) ws_parse is an approximation: json.dumps+loads + WSEventPrefilter timed outside "
                "handle_event plus parse_rfq_msg inside handle_event."
            ),
            "primary_cohort": primary_name,
            "tape_copy": tape_copy_info,
            "cohorts": {
                "A": {
                    "n": sum_a["n"],
                    "recorded_service_median_ms": sum_a["recorded_service"]["median_ms"],
                    "recorded_service_p95_ms": sum_a["recorded_service"]["p95_ms"],
                    "recorded_service_max_ms": sum_a["recorded_service"]["max_ms"],
                    "harness_median_ms": sum_a["totals"]["harness_median_ms"],
                    "harness_p95_ms": sum_a["totals"]["harness_p95_ms"],
                    "leg_resolution_share": sum_a["leg_resolution"]["leg_resolution_share"],
                    "pricer_reached_n": sum_a["pricer"]["reached_n"],
                },
                "B": {
                    "n": sum_b["n"],
                    "raw_window_n": cohort_meta["cohort_b_raw_window_n"],
                    "stale_at_intake_skipped": cohort_meta["cohort_b_stale_at_intake_skipped"],
                    "legs_total": sum_b["leg_resolution"]["legs_total"],
                    "legs_resolved": sum_b["leg_resolution"]["legs_resolved"],
                    "leg_resolution_share": sum_b["leg_resolution"]["leg_resolution_share"],
                    "rfqs_all_legs_resolved": sum_b["leg_resolution"]["rfqs_all_legs_resolved"],
                    "rfqs_all_legs_resolved_share": sum_b["leg_resolution"]["rfqs_all_legs_resolved_share"],
                    "pricer_reached_n": sum_b["pricer"]["reached_n"],
                },
            },
            "stages": primary["stages"],
            "totals": primary["totals"],
            "pricer": primary["pricer"],
            "live_send_rtt": live_send,
            "verdict": {
                "pure_pricing_p95_ms": pure_p95,
                "bar_ms": PYO3_BAR_MS,
                "pyo3_escalation_required": pyo3_req,
            },
            "cohort_a_full": sum_a,
            "cohort_b_full": sum_b,
        }

        out_path = Path(args.out_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote JSON report: {out_path}")
        _print_table(report)
        return 0
    finally:
        if tape_svc is not None:
            tape_svc.stop()
        if args.keep_scratch:
            print(f"Kept scratch dir: {scratch_dir}")
        else:
            shutil.rmtree(scratch_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
