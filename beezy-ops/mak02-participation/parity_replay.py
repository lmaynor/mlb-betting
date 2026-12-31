#!/usr/bin/env python3
"""OPS-226 S2 pure-speed parity harness (`parity_replay.py`).

NOTE: Intentionally NOT named `s2_*.py` (test_s2_isolation asserts exactly 9
`s2_*.py` modules at package root).

Replays Cohort A funnel rows (received_ts in [1798660920, 1798661520),
decision_latency_ms IS NOT NULL) read-only from the live funnel SQLite DB
against a single frozen copy of the BestBook tape, driving
`S2Runner.handle_event("rfq_created", ...)` in receipt order inside an
isolated subprocess for each `--code-dir`.

Dumps per-RFQ outcomes:
  {rfq_id, action, reason, fair_no, quote_price, resolved_quantity, eligibility_json}
plus the deterministic `s2_read.build_read(...)` journal reader rollup.

Compare mode (`--ref-code-dir` + `--cand-code-dir`) runs both against the
identical frozen tape copy and diffs both per-RFQ outcomes and reader rollups.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import queue
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

DEFAULT_FUNNEL_DB = "/home/hatch/workspace/beezy/mak02-participation-s2/funnel.sqlite3"
DEFAULT_TAPE_SRC = "/home/hatch/workspace/beezy/live-odds-measurement/bestbook_books.jsonl"

COHORT_A_START = 1798660920.0  # 2026-12-30 20:02:00Z
COHORT_A_END = 1798661520.0    # 2026-12-30 20:12:00Z

OUTCOME_FIELDS = (
    "rfq_id",
    "action",
    "reason",
    "fair_no",
    "quote_price",
    "resolved_quantity",
    "eligibility_json",
)


def _choose_scratch_parent(min_free_bytes: int) -> Path:
    candidates = [
        Path(tempfile.gettempdir()),
        Path("/var/tmp"),
        Path.home() / "workspace" / "beezy",
    ]
    for cand_dir in candidates:
        try:
            if not cand_dir.exists():
                continue
            if shutil.disk_usage(cand_dir).free >= min_free_bytes:
                return cand_dir
        except OSError:
            continue
    return Path.home() / "workspace" / "beezy"


def _copy_tape_and_max_ts(src: Path, dst: Path) -> tuple[int, float]:
    shutil.copyfile(src, dst)
    size = dst.stat().st_size
    max_ts = 0.0
    with dst.open("rb") as fh:
        fh.seek(max(0, size - 65536))
        for raw in reversed(fh.read().splitlines()):
            if not raw.strip():
                continue
            try:
                t = json.loads(raw).get("t")
                if isinstance(t, (int, float)):
                    max_ts = float(t)
                    break
            except (ValueError, TypeError):
                continue
    if max_ts <= 0.0:
        max_ts = COHORT_A_START
    return size, max_ts


def _load_window(
    funnel_db_path: str,
    start: float,
    end: float,
    limit: int | None = None,
) -> list[dict[str, Any]]:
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
        sql = (
            f"SELECT {cols} FROM funnel_rfqs "
            "WHERE received_ts >= ? AND received_ts < ? "
            "AND legs_json IS NOT NULL "
            "ORDER BY received_ts ASC"
        )
        params: list[Any] = [float(start), float(end)]
        if limit is not None and limit > 0:
            sql += " LIMIT ?"
            params.append(int(limit))
        return [dict(r) for r in con.execute(sql, params).fetchall()]
    finally:
        con.close()


def _load_cohort_a(funnel_db_path: str, limit: int | None = None) -> list[dict[str, Any]]:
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
        sql = (
            f"SELECT {cols} FROM funnel_rfqs "
            "WHERE received_ts >= ? AND received_ts < ? "
            "AND decision_latency_ms IS NOT NULL "
            "ORDER BY received_ts ASC"
        )
        params: list[Any] = [COHORT_A_START, COHORT_A_END]
        if limit is not None and limit > 0:
            sql += " LIMIT ?"
            params.append(int(limit))
        return [dict(r) for r in con.execute(sql, params).fetchall()]
    finally:
        con.close()


def _reconstruct_rfq_msg(row: dict[str, Any]) -> dict[str, Any]:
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


class _FakeClient:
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


class _FakeTransport:
    def __init__(
        self,
        cash_dollars: str = "100.00",
        exchange_index: int = 1,
        qty_lookup: Callable[[str], float | None] | None = None,
    ):
        self.client = _FakeClient(cash_dollars=cash_dollars, exchange_index=exchange_index)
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


def _worker_run(args: argparse.Namespace) -> int:
    code_dir = str(Path(args.code_dir).resolve())
    repo_root = str(Path(code_dir).parents[1])
    # Put target code_dir and its repo_root strictly first on sys.path.
    sys.path.insert(0, repo_root)
    sys.path.insert(0, code_dir)

    from consensus_tape import TapeConsensus
    from engine import ENABLE_ENV_FLAG
    from funnel import FunnelStore, FunnelWriter
    from journal import Journal
    from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
    from s2_clv import S2ClvStore
    from s2_config import default_s2_config, s2_candidate_config
    from s2_engine import S2Engine
    import s2_read
    from s2_runner import KnownRFQSet, MetricsRecorder, S2Runner

    if args.window_start is not None and args.window_end is not None:
        rows = _load_window(args.funnel_db, args.window_start, args.window_end, limit=args.limit)
    else:
        rows = _load_cohort_a(args.funnel_db, limit=args.limit)
    tape_path = str(Path(args.tape_copy).resolve())
    tape_head_ts = float(args.tape_head_ts)

    scratch_root = Path(args.scratch_dir).resolve()
    scratch_root.mkdir(parents=True, exist_ok=True)
    cfg = replace(default_s2_config(), state_dir=str(scratch_root), require_probe_confirmation=False)
    cand_cfg = s2_candidate_config(cfg)

    cur_now = [tape_head_ts]
    mono_now = [1000.0]

    journal = Journal(str(scratch_root / "journal.sqlite3"))
    funnel_store = FunnelStore(str(scratch_root / "funnel.sqlite3"), defer_commits=True)
    funnel_writer = FunnelWriter(funnel_store)
    clv_store = S2ClvStore(str(scratch_root / "s2_clv.sqlite3"))
    tape = TapeConsensus(tape_path)

    def _qty_lookup(rfq_id: str) -> float | None:
        q = journal.quote_for_rfq(rfq_id)
        return float(q["quantity"]) if (q is not None and q.get("quantity") is not None) else None

    transport = _FakeTransport(
        exchange_index=cfg.quoting_exchange_index,
        qty_lookup=_qty_lookup,
    )
    engine = S2Engine(
        journal,
        cfg=cfg,
        transport=transport,
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: cur_now[0],
        mono_clock=lambda: mono_now[0],
        state_dir=str(scratch_root),
        broker=None,
    )

    # Synthetic ESPN snapshot matching profile_replay.py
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
        start_ts = float(earliest) if isinstance(earliest, (int, float)) else (tape_head_ts + 7200.0)
        for gk in gks:
            if not isinstance(gk, str) or gk in games:
                continue
            home, away = "HOME", "AWAY"
            parts = gk.split(":")
            if len(parts) == 3 and "@" in parts[2]:
                away, home = parts[2].split("@", 1)
            games[gk] = GameState(gk, f"evt-{len(games)}", start_ts, "pre", "STATUS_SCHEDULED", home, away)

    def _espn_fn():
        return GameStateSnapshot(games=games, fetched_at=cur_now[0])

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

    max_syn_now = tape_head_ts
    dec_by_rfq: dict[str, dict[str, Any]] = {}

    def _capture_outcome(rfq_id: str, dec) -> None:
        j_dec = journal.decision_for_rfq(rfq_id)
        if j_dec is not None:
            dec_by_rfq[rfq_id] = {
                "action": j_dec.get("action"),
                "reason": j_dec.get("reason"),
                "fair_no": j_dec.get("fair_no"),
                "quote_price": j_dec.get("quote_price"),
                "resolved_quantity": j_dec.get("resolved_quantity"),
            }
        elif dec is not None:
            dec_by_rfq[rfq_id] = {
                "action": getattr(dec, "action", None),
                "reason": getattr(dec, "reason", None),
                "fair_no": getattr(dec, "fair_no", None),
                "quote_price": getattr(dec, "quote_price", None),
                "resolved_quantity": getattr(dec, "resolved_quantity", None),
            }
        else:
            dec_by_rfq[rfq_id] = {
                "action": None,
                "reason": None,
                "fair_no": None,
                "quote_price": None,
                "resolved_quantity": None,
            }

    if args.intake_mode == "intake":
        from admission import DeadlineEventQueue, GameScheduleCache
        from runner import IntakeOutcomeSink, WSEventPrefilter, build_schedule_mapping
        from s2_runner import _record_stale_drops

        ev_queue = DeadlineEventQueue(
            maxsize=20000,
            clock=lambda: cur_now[0],
            freshness_bound_s=cfg.intake_freshness_bound_s,
            claim_limit=100000,
        )
        sched_cache = GameScheduleCache()
        sched_cache.update(build_schedule_mapping(tape, _espn_fn()))
        sink = IntakeOutcomeSink()

        def _screen_fn(msg, event_ts, meta):
            if args.fast_screen != "on":
                return False
            outcome = runner.fast_screen(msg, received_ts=event_ts)
            if outcome is None:
                return False
            sink.add_fast_abstain({"outcome": outcome, "meta": meta, "received_ts": event_ts})
            return True

        pre = WSEventPrefilter(
            ev_queue,
            runner.known_rfqs,
            schedule_cache=sched_cache,
            admission_cfg=cand_cfg,
        )
        pre._rfq_created_sink = lambda item: (
            pre.process_rfq_created_intake(item, screen_fn=_screen_fn, outcome_sink=sink),
            True,
        )[1]

        for row in rows:
            rec_ts = float(row["received_ts"])
            syn_now = max(rec_ts, tape_head_ts)
            if syn_now > max_syn_now:
                max_syn_now = syn_now
            cur_now[0] = syn_now
            mono_now[0] += 0.01
            msg = _reconstruct_rfq_msg(row)
            msg["_s2_ws_recv_ts"] = syn_now
            pre("rfq_created", msg, syn_now)

        while True:
            try:
                typ, q_msg, recv_ts, meta = ev_queue.get(timeout=0)
            except queue.Empty:
                break
            dec = runner.handle_event(
                typ,
                q_msg,
                received_ts=recv_ts,
                admission=meta or None,
            )
            rfq_id = str(q_msg.get("id") or q_msg.get("rfq_id") or "")
            if rfq_id:
                _capture_outcome(rfq_id, dec)

        stale = ev_queue.drain_stale_records()
        rest: list[dict[str, Any]] = []
        for rec in stale:
            if rec.get("reason") == "DUPLICATE_RFQ":
                sink.add_dup({"rfq_id": rec.get("rfq_id"), "ts": rec.get("shed_ts")})
            else:
                rest.append(rec)
        if rest:
            _record_stale_drops(
                funnel_writer,
                rest,
                bound_s=cfg.intake_freshness_bound_s,
                log_fn=lambda *a, **k: None,
            )
            runner.record_drop_outcomes(rest)
        runner.record_intake_outcomes(sink)
        for row in rows:
            rfq_id = str(row["rfq_id"])
            if rfq_id not in dec_by_rfq:
                _capture_outcome(rfq_id, None)
    else:
        for row in rows:
            rec_ts = float(row["received_ts"])
            syn_now = max(rec_ts, tape_head_ts)
            if syn_now > max_syn_now:
                max_syn_now = syn_now
            cur_now[0] = syn_now
            mono_now[0] += 0.01
            msg = _reconstruct_rfq_msg(row)
            dec = runner.handle_event(
                "rfq_created",
                msg,
                received_ts=syn_now,
                receipt_mono=mono_now[0],
            )
            _capture_outcome(str(row["rfq_id"]), dec)

    # Flush async writers before reading funnel & journal reader rollups.
    funnel_writer.close(timeout=15.0)
    if getattr(journal, "async_events", False):
        journal.flush_events()
    conservation = journal.funnel_conservation()

    f_con = sqlite3.connect(str(scratch_root / "funnel.sqlite3"))
    f_con.row_factory = sqlite3.Row
    try:
        elig_map = {
            str(r["rfq_id"]): r["eligibility_json"]
            for r in f_con.execute("SELECT rfq_id, eligibility_json FROM funnel_rfqs").fetchall()
        }
    finally:
        f_con.close()

    outcomes: list[dict[str, Any]] = []
    for row in rows:
        rfq_id = str(row["rfq_id"])
        d_info = dec_by_rfq.get(rfq_id, {})
        outcomes.append({
            "rfq_id": rfq_id,
            "action": d_info.get("action"),
            "reason": d_info.get("reason"),
            "fair_no": d_info.get("fair_no"),
            "quote_price": d_info.get("quote_price"),
            "resolved_quantity": d_info.get("resolved_quantity"),
            "eligibility_json": elig_map.get(rfq_id),
        })

    # Invoke s2_read.py's reader entry point over the scratch stores with pinned `now`.
    read_store = FunnelStore(str(scratch_root / "funnel.sqlite3"))
    try:
        reader_rollup = s2_read.build_read(
            clv_store,
            journal,
            now=max_syn_now + 1.0,
            risk_ledger=engine.ledger,
            funnel_store=read_store,
        )
    finally:
        read_store.close()
        clv_store.close()
        engine.ledger.close()
        journal.close()

    payload = {
        "code_dir": code_dir,
        "n_rfqs": len(outcomes),
        "tape_head_ts": tape_head_ts,
        "intake_mode": args.intake_mode,
        "fast_screen": args.fast_screen,
        "conservation": conservation,
        "outcomes": outcomes,
        "reader_rollup": reader_rollup,
    }
    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


def _diff_reports(ref: dict[str, Any], cand: dict[str, Any]) -> dict[str, Any]:
    ref_map = {r["rfq_id"]: r for r in ref["outcomes"]}
    cand_map = {r["rfq_id"]: r for r in cand["outcomes"]}
    all_ids = [r["rfq_id"] for r in ref["outcomes"]]
    seen = set(all_ids)
    for r in cand["outcomes"]:
        if r["rfq_id"] not in seen:
            all_ids.append(r["rfq_id"])

    outcome_diffs: list[dict[str, Any]] = []
    for rid in all_ids:
        rr = ref_map.get(rid)
        cr = cand_map.get(rid)
        if rr != cr:
            field_diffs = {}
            for k in OUTCOME_FIELDS:
                rv = None if rr is None else rr.get(k)
                cv = None if cr is None else cr.get(k)
                if rv != cv:
                    field_diffs[k] = {"ref": rv, "cand": cv}
            outcome_diffs.append({"rfq_id": rid, "diffs": field_diffs})

    reader_diffs: dict[str, Any] = {}
    ref_rd = ref.get("reader_rollup") or {}
    cand_rd = cand.get("reader_rollup") or {}
    for k in sorted(set(ref_rd.keys()) | set(cand_rd.keys())):
        if ref_rd.get(k) != cand_rd.get(k):
            reader_diffs[k] = {"ref": ref_rd.get(k), "cand": cand_rd.get(k)}

    return {
        "ref_code_dir": ref["code_dir"],
        "cand_code_dir": cand["code_dir"],
        "n_ref": ref["n_rfqs"],
        "n_cand": cand["n_rfqs"],
        "conservation_ref": ref.get("conservation"),
        "conservation_cand": cand.get("conservation"),
        "outcome_diff_count": len(outcome_diffs),
        "reader_diff_sections": sorted(reader_diffs.keys()),
        "reader_diffs": reader_diffs,
        "first_10_outcome_diffs": outcome_diffs[:10],
    }


def _iso_z(epoch_s: float) -> str:
    return datetime.fromtimestamp(epoch_s, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _default_s2_intake_bin(code_dir: Path) -> Path:
    return code_dir / "s2-intake" / "target" / "release" / "s2-intake"


def _build_espn_games_dict(rows: list[dict[str, Any]], tape_head_ts: float) -> dict[str, Any]:
    games: dict[str, Any] = {}
    for row in rows:
        gk_raw = row.get("game_keys_json")
        if not gk_raw:
            continue
        try:
            gks = json.loads(gk_raw)
        except (TypeError, ValueError):
            continue
        earliest = row.get("earliest_start_ts")
        start_ts = float(earliest) if isinstance(earliest, (int, float)) else (tape_head_ts + 7200.0)
        for gk in gks:
            if not isinstance(gk, str) or gk in games:
                continue
            home, away = "HOME", "AWAY"
            parts = gk.split(":")
            if len(parts) == 3 and "@" in parts[2]:
                away, home = parts[2].split("@", 1)
            games[gk] = {
                "game_key": gk,
                "event_id": f"evt-{len(games)}",
                "start_ts": start_ts,
                "state": "pre",
                "detail": "STATUS_SCHEDULED",
                "home_abbr": home,
                "away_abbr": away,
            }
    return {"games": games}


def _extract_state_report(
    *,
    code_dir: str,
    state_dir: Path,
    rfq_ids: list[str],
    tape_head_ts: float,
    reader_now: float,
    include_reader: bool = True,
) -> dict[str, Any]:
    repo_root = str(Path(code_dir).parents[1])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    if code_dir not in sys.path:
        sys.path.insert(0, code_dir)

    from journal import Journal
    from s2_clv import S2ClvStore
    from s2_config import default_s2_config
    from s2_engine import S2Engine
    from funnel import FunnelStore
    import s2_read

    j_con = sqlite3.connect(str(state_dir / "journal.sqlite3"))
    j_con.row_factory = sqlite3.Row
    try:
        dec_by_rfq = {
            str(r["rfq_id"]): dict(r)
            for r in j_con.execute(
                "SELECT rfq_id, action, reason, fair_no, quote_price, resolved_quantity FROM decisions"
            ).fetchall()
        }
    finally:
        j_con.close()

    f_con = sqlite3.connect(str(state_dir / "funnel.sqlite3"))
    f_con.row_factory = sqlite3.Row
    try:
        funnel_rows = {
            str(r["rfq_id"]): dict(r)
            for r in f_con.execute(
                "SELECT rfq_id, decision_action, decision_reason, eligibility_json FROM funnel_rfqs"
            ).fetchall()
        }
    finally:
        f_con.close()

    outcomes: list[dict[str, Any]] = []
    for rid in rfq_ids:
        d_info = dec_by_rfq.get(rid, {})
        f_info = funnel_rows.get(rid, {})
        outcomes.append({
            "rfq_id": rid,
            "action": d_info.get("action"),
            "reason": d_info.get("reason"),
            "fair_no": d_info.get("fair_no"),
            "quote_price": d_info.get("quote_price"),
            "resolved_quantity": d_info.get("resolved_quantity"),
            "eligibility_json": f_info.get("eligibility_json"),
        })

    drop_rows: dict[str, dict[str, Any]] = {}
    for rid, fr in funnel_rows.items():
        reason = fr.get("decision_reason")
        if reason in ("STALE_AT_INTAKE", "RFQ_DELETED_EVICTED"):
            elig_raw = fr.get("eligibility_json")
            meta: dict[str, Any] = {}
            if elig_raw:
                try:
                    parsed = json.loads(elig_raw)
                    if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
                        meta = parsed[0]
                except (ValueError, TypeError):
                    meta = {}
            drop_rows[rid] = {
                "rfq_id": rid,
                "reason": reason,
                "drop_stage": meta.get("drop_stage"),
                "venue_age_s": meta.get("venue_age_s"),
                "queue_wait_s": meta.get("queue_wait_s"),
                "basis": meta.get("basis"),
            }

    reader_rollup = None
    if include_reader:
        cfg = replace(default_s2_config(), state_dir=str(state_dir), require_probe_confirmation=False)
        journal = Journal(str(state_dir / "journal.sqlite3"))
        clv_store = S2ClvStore(str(state_dir / "s2_clv.sqlite3"))
        engine = S2Engine(
            journal,
            cfg=cfg,
            transport=None,
            armed=False,
            clock=lambda: reader_now,
            state_dir=str(state_dir),
            broker=None,
        )
        read_store = FunnelStore(str(state_dir / "funnel.sqlite3"))
        try:
            reader_rollup = s2_read.build_read(
                clv_store,
                journal,
                now=reader_now,
                risk_ledger=engine.ledger,
                funnel_store=read_store,
            )
        finally:
            read_store.close()
            engine.ledger.close()
            clv_store.close()
            journal.close()

    return {
        "code_dir": code_dir,
        "n_rfqs": len(outcomes),
        "tape_head_ts": tape_head_ts,
        "outcomes": outcomes,
        "drop_rows": drop_rows,
        "reader_rollup": reader_rollup,
    }


def _run_rust_uds_stack(
    *,
    code_dir: Path,
    intake_bin: Path,
    replay_path: Path,
    events_json: Path,
    sock_dir: Path,
    state_dir: Path,
    tape_copy: Path,
    espn_json: Path,
    tape_head_ts: float,
    freshness_bound_s: float = 15.0,
    drain_timeout_s: float = 120.0,
    pool_size: int | None = None,
    serial: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Warm core_runtime (including 727 MB tape load), THEN anchor replay frames & launch s2-intake."""
    sock_dir.mkdir(parents=True, exist_ok=True)
    state_dir.mkdir(parents=True, exist_ok=True)
    intake_metrics_path = state_dir / "intake_replay_metrics.json"
    summary_path = state_dir / "core_summary.json"
    spec_path = state_dir / "core_worker_spec.json"
    spec_path.write_text(
        json.dumps({
            "code_dir": str(code_dir),
            "intake_bin": str(intake_bin),
            "replay_path": str(replay_path),
            "events_json": str(events_json),
            "intake_metrics_path": str(intake_metrics_path),
            "summary_path": str(summary_path),
            "sock_dir": str(sock_dir),
            "state_dir": str(state_dir),
            "tape_copy": str(tape_copy),
            "espn_json": str(espn_json),
            "tape_head_ts": float(tape_head_ts),
            "freshness_bound_s": float(freshness_bound_s),
            "drain_timeout_s": float(drain_timeout_s),
            "pool_size": pool_size,
            "serial": bool(serial),
        }),
        encoding="utf-8",
    )
    env = dict(os.environ)
    env["S2_INTAKE_MODE"] = "rust_uds"
    res = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve()),
            "--rust-core-worker",
            "--scratch-dir", str(spec_path),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"rust_uds stack failed (rc={res.returncode}):\n"
            f"stdout={res.stdout}\nstderr={res.stderr}"
        )
    intake_metrics = json.loads(intake_metrics_path.read_text(encoding="utf-8"))
    core_summary = json.loads(summary_path.read_text(encoding="utf-8"))
    return intake_metrics, core_summary


def _rust_core_worker(spec_path: str) -> int:
    import asyncio

    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    code_dir = spec["code_dir"]
    repo_root = str(Path(code_dir).parents[1])
    sys.path.insert(0, repo_root)
    sys.path.insert(0, code_dir)

    import core_runtime

    replay_now = float(spec["tape_head_ts"])
    clock_fn = lambda: replay_now  # noqa: E731
    espn_fn = core_runtime._load_espn_games_snapshot(spec["espn_json"], clock_fn)

    runtime = core_runtime.S2CoreRuntime(
        socket_dir=spec["sock_dir"],
        state_dir=spec["state_dir"],
        tape_path=spec["tape_copy"],
        shadow=True,
        pool_size=spec["pool_size"],
        serial=bool(spec["serial"]),
        espn_state=espn_fn,
        clock=clock_fn,
        connect_timeout_s=30.0,
        replay_mode=True,
        start_tape_poller=False,
    )
    # Pre-build state (including TapeSnapshotService.caught_up() + recovery + pool fork)
    # BEFORE anchoring replay created_ts so frames do not age during tape load.
    runtime._build_state()
    runtime._build_state = lambda: None  # type: ignore[method-assign]

    events = json.loads(Path(spec["events_json"]).read_text(encoding="utf-8"))
    replay_path = Path(spec["replay_path"])
    anchor = time.time()
    with replay_path.open("w", encoding="utf-8") as fh:
        for ev in events:
            if ev["kind"] == "rfq_deleted":
                frame = json.dumps(
                    {"type": "rfq_deleted", "msg": {"id": ev["rfq_id"]}},
                    separators=(",", ":"),
                )
            else:
                msg = dict(ev["msg"])
                msg["created_ts"] = _iso_z(anchor + float(ev["created_offset_s"]))
                frame = json.dumps(
                    {"type": "rfq_created", "msg": msg},
                    separators=(",", ":"),
                )
            fh.write(
                json.dumps({"at_ms": ev["at_ms"], "frame": frame}, separators=(",", ":"))
                + "\n"
            )

    intake_cmd = [
        spec["intake_bin"],
        "--mode", "replay",
        "--replay-file", str(replay_path),
        "--metrics-out", spec["intake_metrics_path"],
        "--socket-dir", spec["sock_dir"],
        "--freshness-bound-s", str(spec["freshness_bound_s"]),
        "--external-consumer",
        "--drain-timeout-s", str(spec["drain_timeout_s"]),
    ]
    intake_proc = subprocess.Popen(
        intake_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        summary = asyncio.run(runtime.run())
        in_out, in_err = intake_proc.communicate(timeout=30)
        if intake_proc.returncode != 0:
            sys.stderr.write(f"s2-intake failed (rc={intake_proc.returncode}):\n{in_err}\n{in_out}\n")
            return 1
    finally:
        if intake_proc.poll() is None:
            intake_proc.terminate()
            intake_proc.wait(timeout=5)

    Path(spec["summary_path"]).write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return 0


def _run_python_direct_drop_worker(args: argparse.Namespace) -> int:
    code_dir = str(Path(args.code_dir).resolve())
    repo_root = str(Path(code_dir).parents[1])
    sys.path.insert(0, repo_root)
    sys.path.insert(0, code_dir)

    from admission import DeadlineEventQueue
    from consensus_tape import TapeConsensus
    from engine import ENABLE_ENV_FLAG
    from funnel import FunnelStore, FunnelWriter
    from journal import Journal
    from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
    from s2_clv import S2ClvStore
    from s2_config import default_s2_config, s2_candidate_config
    from s2_engine import S2Engine
    from s2_runner import KnownRFQSet, MetricsRecorder, S2Runner, _record_stale_drops

    tape_head_ts = float(args.tape_head_ts)
    scratch_root = Path(args.scratch_dir).resolve()
    scratch_root.mkdir(parents=True, exist_ok=True)
    cfg = replace(
        default_s2_config(),
        state_dir=str(scratch_root),
        require_probe_confirmation=False,
    )
    cand_cfg = s2_candidate_config(cfg)

    raw_espn = json.loads(Path(args.espn_games_json).read_text(encoding="utf-8"))
    games: dict[str, GameState] = {}
    for gk, info in (raw_espn.get("games") or {}).items():
        games[gk] = GameState(
            game_key=str(info["game_key"]),
            event_id=str(info["event_id"]),
            start_ts=float(info["start_ts"]) if info.get("start_ts") is not None else 0.0,
            state=str(info["state"]),
            detail=str(info["detail"]),
            home=str(info.get("home", info.get("home_abbr", "HOME"))),
            away=str(info.get("away", info.get("away_abbr", "AWAY"))),
        )

    cur_now = [tape_head_ts]
    mono_now = [1000.0]

    journal = Journal(str(scratch_root / "journal.sqlite3"))
    funnel_store = FunnelStore(str(scratch_root / "funnel.sqlite3"), defer_commits=True)
    funnel_writer = FunnelWriter(funnel_store)
    clv_store = S2ClvStore(str(scratch_root / "s2_clv.sqlite3"))
    tape = TapeConsensus(str(Path(args.tape_copy).resolve()))

    def _qty_lookup(rfq_id: str) -> float | None:
        q = journal.quote_for_rfq(rfq_id)
        return float(q["quantity"]) if (q is not None and q.get("quantity") is not None) else None

    transport = _FakeTransport(
        exchange_index=cfg.quoting_exchange_index,
        qty_lookup=_qty_lookup,
    )
    engine = S2Engine(
        journal,
        cfg=cfg,
        transport=transport,
        armed=True,
        env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: cur_now[0],
        mono_clock=lambda: mono_now[0],
        state_dir=str(scratch_root),
        broker=None,
    )
    runner = S2Runner(
        engine=engine,
        journal=journal,
        tape=tape,
        espn_state=lambda: GameStateSnapshot(games=games, fetched_at=cur_now[0]),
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

    ev_queue = DeadlineEventQueue(
        maxsize=20_000,
        clock=time.time,
        freshness_bound_s=cfg.intake_freshness_bound_s,
    )
    events = json.loads(Path(args.mixed_events_json).read_text(encoding="utf-8"))
    anchor = time.time()
    t0 = time.monotonic()
    all_rfq_ids: list[str] = []
    seen_ids: set[str] = set()
    claimed_ids: set[str] = set()
    import threading

    feeder_done = threading.Event()

    def _feeder() -> None:
        try:
            for ev in events:
                at_s = float(ev["at_ms"]) / 1000.0
                target = t0 + at_s
                rem = target - time.monotonic()
                if rem > 0:
                    time.sleep(rem)
                recv_ts = time.time()
                kind = ev["kind"]
                if kind == "rfq_deleted":
                    rid = str(ev["rfq_id"])
                    ev_queue.evict_rfq(rid)
                    if rid in runner.known_rfqs:
                        ev_queue.put_lifecycle(("rfq_deleted", {"id": rid}, recv_ts))
                else:
                    rid = str(ev["rfq_id"])
                    if rid not in seen_ids:
                        seen_ids.add(rid)
                        all_rfq_ids.append(rid)
                    # Match s2-intake's claim-once dedup so duplicate ids don't double-enter.
                    if rid in claimed_ids:
                        continue
                    claimed_ids.add(rid)
                    msg = dict(ev["msg"])
                    msg["created_ts"] = _iso_z(anchor + float(ev["created_offset_s"]))
                    ev_queue.put_rfq_status(
                        ("rfq_created", msg, recv_ts),
                        klass=0,
                        sort_key=-recv_ts,
                        deadline=None,
                        sampled=False,
                    )
        finally:
            feeder_done.set()

    # Run feeder on a dedicated thread (mirroring s2_runner.py's ws_thread) so
    # handle_event() never blocks put_rfq_status() / evict_rfq().
    feeder_thread = threading.Thread(target=_feeder, name="parity-ws-feeder", daemon=True)
    feeder_thread.start()

    while True:
        try:
            typ, item_msg, item_ts, meta = ev_queue.get(timeout=0.02)
        except queue.Empty:
            if feeder_done.is_set() and ev_queue.qsize() == 0:
                break
            continue
        mono_now[0] += 0.01
        runner.handle_event(
            typ,
            item_msg,
            received_ts=tape_head_ts if typ == "rfq_created" else item_ts,
            admission=meta or None,
            receipt_mono=mono_now[0],
        )
    feeder_thread.join(timeout=5.0)

    stale_records = ev_queue.drain_stale_records()
    if stale_records:
        _record_stale_drops(
            funnel_writer,
            stale_records,
            bound_s=cfg.intake_freshness_bound_s,
            log_fn=runner._log,
        )

    funnel_writer.close(timeout=15.0)
    if getattr(journal, "async_events", False):
        journal.flush_events()
    clv_store.close()
    engine.ledger.close()
    journal.close()

    report = _extract_state_report(
        code_dir=code_dir,
        state_dir=scratch_root,
        rfq_ids=all_rfq_ids,
        tape_head_ts=tape_head_ts,
        reader_now=tape_head_ts + 1.0,
        include_reader=False,
    )
    Path(args.out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


def _generate_mixed_events(
    funnel_db_path: str,
    *,
    count: int = 1000,
    duration_ms: float = 14000.0,
    seed: int = 20261230,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Generate a mixed corpus matching `make_replay.py`: 55% snapshot-stale, 35% fresh, 10% deleted.

    Stores relative `created_offset_s` so both `python_direct` and `rust_uds` can
    anchor identically to their own run start wall clock.
    """
    uri = f"file:{funnel_db_path}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = [
            dict(r)
            for r in con.execute(
                """
                SELECT market_ticker, contracts_raw, target_cost_dollars,
                       target_cost_excludes_fees, legs_json, game_keys_json,
                       earliest_start_ts
                FROM funnel_rfqs
                WHERE legs_json IS NOT NULL AND legs_json != ''
                LIMIT 2000
                """
            ).fetchall()
        ]
    finally:
        con.close()

    templates: list[dict[str, Any]] = []
    for r in rows:
        try:
            legs = json.loads(r["legs_json"])
        except (TypeError, ValueError):
            continue
        if not isinstance(legs, list) or not legs:
            continue
        templates.append({
            "market_ticker": r["market_ticker"] or "KXMVECROSSCATEGORY-REPLAY",
            "contracts_raw": r["contracts_raw"],
            "target_cost_dollars": r["target_cost_dollars"],
            "target_cost_excludes_fees": r["target_cost_excludes_fees"],
            "legs": legs,
            "game_keys_json": r["game_keys_json"],
            "earliest_start_ts": r["earliest_start_ts"],
        })
    if not templates:
        raise RuntimeError(f"no usable legs_json rows found in {funnel_db_path}")

    rng = random.Random(seed)
    step_ms = duration_ms / max(1, count)
    n_snapshot = int(round(count * 0.55))
    n_fresh = int(round(count * 0.35))
    n_deleted = count - n_snapshot - n_fresh
    kinds = ["snapshot"] * n_snapshot + ["fresh"] * n_fresh + ["deleted"] * n_deleted
    rng.shuffle(kinds)

    created_ids: list[str] = []
    events: list[dict[str, Any]] = []
    for i, kind in enumerate(kinds):
        at_ms = round(min(duration_ms, max(0.0, (i + rng.random()) * step_ms)), 3)
        if kind == "deleted" and not created_ids:
            kind = "snapshot"
        if kind == "deleted":
            target_id = created_ids[rng.randrange(len(created_ids))]
            events.append({
                "at_ms": at_ms,
                "kind": "rfq_deleted",
                "rfq_id": target_id,
            })
        else:
            tpl = templates[i % len(templates)]
            rfq_id = f"mix-{seed}-{i:06d}"
            created_ids.append(rfq_id)
            if kind == "snapshot":
                venue_age_s = rng.uniform(20.0, 3600.0)
                created_offset_s = -venue_age_s
            else:
                venue_age_s = rng.uniform(0.0, 10.0)
                created_offset_s = (at_ms / 1000.0) - venue_age_s
            msg: dict[str, Any] = {
                "id": rfq_id,
                "market_ticker": tpl["market_ticker"],
                "mve_selected_legs": tpl["legs"],
            }
            if tpl["contracts_raw"] is not None:
                msg["contracts_fp"] = f"{float(tpl['contracts_raw']):.2f}"
            if tpl["target_cost_dollars"] is not None:
                msg["target_cost_dollars"] = float(tpl["target_cost_dollars"])
            if tpl["target_cost_excludes_fees"] is not None:
                msg["target_cost_excludes_fees"] = bool(int(tpl["target_cost_excludes_fees"]))
            events.append({
                "at_ms": at_ms,
                "kind": kind,
                "rfq_id": rfq_id,
                "created_offset_s": created_offset_s,
                "msg": msg,
            })
    return events, templates


def _diff_drop_parity(py_rep: dict[str, Any], rust_rep: dict[str, Any]) -> dict[str, Any]:
    py_drops = py_rep.get("drop_rows") or {}
    ru_drops = rust_rep.get("drop_rows") or {}
    all_drop_ids = sorted(set(py_drops.keys()) | set(ru_drops.keys()))

    drop_exact = 0
    drop_within_tol = 0
    drop_diffs: list[dict[str, Any]] = []
    venue_age_tol_count = 0
    queue_wait_tol_count = 0
    max_venue_age_delta = 0.0
    max_queue_wait_delta = 0.0

    for rid in all_drop_ids:
        pd = py_drops.get(rid)
        rd = ru_drops.get(rid)
        if pd is None or rd is None:
            drop_diffs.append({"rfq_id": rid, "python_direct": pd, "rust_uds": rd})
            continue
        if (
            pd.get("reason") != rd.get("reason")
            or pd.get("drop_stage") != rd.get("drop_stage")
        ):
            drop_diffs.append({"rfq_id": rid, "python_direct": pd, "rust_uds": rd})
            continue
        va_delta = abs(float(pd.get("venue_age_s") or 0.0) - float(rd.get("venue_age_s") or 0.0))
        qw_delta = abs(float(pd.get("queue_wait_s") or 0.0) - float(rd.get("queue_wait_s") or 0.0))
        if va_delta > max_venue_age_delta:
            max_venue_age_delta = va_delta
        if qw_delta > max_queue_wait_delta:
            max_queue_wait_delta = qw_delta
        if va_delta > 0.5 or qw_delta > 1.0:
            drop_diffs.append({
                "rfq_id": rid,
                "python_direct": pd,
                "rust_uds": rd,
                "venue_age_delta_s": round(va_delta, 4),
                "queue_wait_delta_s": round(qw_delta, 4),
            })
            continue
        if va_delta == 0.0 and qw_delta == 0.0:
            drop_exact += 1
        else:
            drop_within_tol += 1
            if va_delta > 0.0:
                venue_age_tol_count += 1
            if qw_delta > 0.0:
                queue_wait_tol_count += 1

    # Compare decided outcomes for fresh (non-dropped) RFQs.
    py_out = {r["rfq_id"]: r for r in (py_rep.get("outcomes") or [])}
    ru_out = {r["rfq_id"]: r for r in (rust_rep.get("outcomes") or [])}
    fresh_ids = [
        rid for rid in sorted(set(py_out.keys()) | set(ru_out.keys()))
        if rid not in py_drops and rid not in ru_drops
    ]
    fresh_diffs: list[dict[str, Any]] = []
    for rid in fresh_ids:
        po = py_out.get(rid)
        ro = ru_out.get(rid)
        if po != ro:
            field_diffs = {}
            for k in OUTCOME_FIELDS:
                pv = None if po is None else po.get(k)
                rv = None if ro is None else ro.get(k)
                if pv != rv:
                    field_diffs[k] = {"python_direct": pv, "rust_uds": rv}
            fresh_diffs.append({"rfq_id": rid, "diffs": field_diffs})

    py_by_reason: dict[str, int] = {}
    for d in py_drops.values():
        r = str(d.get("reason"))
        py_by_reason[r] = py_by_reason.get(r, 0) + 1
    ru_by_reason: dict[str, int] = {}
    for d in ru_drops.values():
        r = str(d.get("reason"))
        ru_by_reason[r] = ru_by_reason.get(r, 0) + 1

    return {
        "n_python_direct_drops": len(py_drops),
        "n_rust_uds_drops": len(ru_drops),
        "python_direct_drops_by_reason": py_by_reason,
        "rust_uds_drops_by_reason": ru_by_reason,
        "drop_exact_matches": drop_exact,
        "drop_tolerance_matches": drop_within_tol,
        "venue_age_tol_matches": venue_age_tol_count,
        "queue_wait_tol_matches": queue_wait_tol_count,
        "max_venue_age_delta_s": round(max_venue_age_delta, 4),
        "max_queue_wait_delta_s": round(max_queue_wait_delta, 4),
        "drop_diff_count": len(drop_diffs),
        "first_20_drop_diffs": drop_diffs[:20],
        "n_fresh_compared": len(fresh_ids),
        "fresh_outcome_diff_count": len(fresh_diffs),
        "first_20_fresh_diffs": fresh_diffs[:20],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OPS-226 S2 parity replay harness")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--drop-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--rust-core-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--code-dir", help="Single code dir to replay")
    parser.add_argument("--ref-code-dir", help="Reference code dir for compare mode")
    parser.add_argument("--cand-code-dir", help="Candidate code dir for compare mode")
    parser.add_argument("--rust-uds", action="store_true", help="Run parity through s2-intake + core_runtime --shadow")
    parser.add_argument("--drop-parity", action="store_true", help="With --rust-uds: run mixed-corpus drop accounting parity")
    parser.add_argument("--s2-intake-bin", default=None, help="Path to s2-intake release binary")
    parser.add_argument("--espn-games-json", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--mixed-events-json", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--mixed-count", type=int, default=1000)
    parser.add_argument("--mixed-duration-ms", type=float, default=14000.0)
    parser.add_argument("--mixed-seed", type=int, default=20261230)
    parser.add_argument("--cohort-step-ms", type=float, default=25.0)
    parser.add_argument("--pool-size", type=int, default=None)
    parser.add_argument("--serial", action="store_true")
    parser.add_argument("--funnel-db", default=DEFAULT_FUNNEL_DB)
    parser.add_argument("--tape-src", default=DEFAULT_TAPE_SRC)
    parser.add_argument("--tape-copy", help="Reuse existing frozen tape copy")
    parser.add_argument("--tape-head-ts", type=float, default=None)
    parser.add_argument("--scratch-dir", help="Scratch dir for worker state")
    parser.add_argument("--out", help="Output JSON path (single mode or diff JSON)")
    parser.add_argument("--out-dir", help="Output dir for compare mode artifacts")
    parser.add_argument("--window-start", type=float, default=None, help="Optional window start epoch seconds (inclusive)")
    parser.add_argument("--window-end", type=float, default=None, help="Optional window end epoch seconds (exclusive)")
    parser.add_argument("--intake-mode", choices=("direct", "intake"), default="direct")
    parser.add_argument("--fast-screen", choices=("off", "on"), default="off")
    parser.add_argument("--ref-fast-screen", choices=("off", "on"), default=None)
    parser.add_argument("--cand-fast-screen", choices=("off", "on"), default=None)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args(argv)

    if (args.window_start is None) != (args.window_end is None):
        parser.error("--window-start and --window-end must be specified together")

    if args.worker:
        return _worker_run(args)
    if args.drop_worker:
        return _run_python_direct_drop_worker(args)
    if args.rust_core_worker:
        return _rust_core_worker(args.scratch_dir)

    if args.rust_uds:
        this_code_dir = Path(__file__).resolve().parent
        cand_dir = Path(args.cand_code_dir).resolve() if args.cand_code_dir else this_code_dir
        intake_bin = Path(args.s2_intake_bin).resolve() if args.s2_intake_bin else _default_s2_intake_bin(cand_dir)
        out_dir = Path(args.out_dir or tempfile.mkdtemp(prefix="s2_rust_uds_parity_")).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        tape_src = Path(args.tape_src)
        parent = _choose_scratch_parent(int(tape_src.stat().st_size * 1.2) + 50_000_000)
        rc = 0
        with tempfile.TemporaryDirectory(prefix="s2_rust_parity_", dir=str(parent)) as td:
            td_path = Path(td)
            if args.tape_copy:
                tape_copy = Path(args.tape_copy).resolve()
                head_ts = args.tape_head_ts if args.tape_head_ts is not None else COHORT_A_START
            else:
                tape_copy = td_path / "bestbook_frozen.jsonl"
                t0 = time.perf_counter()
                size, head_ts = _copy_tape_and_max_ts(tape_src, tape_copy)
                print(f"copied frozen tape ({size} bytes, head_ts={head_ts}) in {time.perf_counter() - t0:.2f}s")

            if args.ref_code_dir:
                rows = _load_cohort_a(args.funnel_db, limit=args.limit)
                espn_json = td_path / "cohort_a_espn.json"
                espn_json.write_text(
                    json.dumps(_build_espn_games_dict(rows, head_ts)),
                    encoding="utf-8",
                )
                ref_json = out_dir / "run1_ref_outcomes.json"
                t0 = time.perf_counter()
                ref_cmd = [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--worker",
                    "--code-dir", str(Path(args.ref_code_dir).resolve()),
                    "--funnel-db", str(Path(args.funnel_db).resolve()),
                    "--tape-copy", str(tape_copy),
                    "--tape-head-ts", str(head_ts),
                    "--scratch-dir", str(td_path / "run1_ref"),
                    "--out", str(ref_json),
                ]
                if args.limit is not None:
                    ref_cmd += ["--limit", str(args.limit)]
                subprocess.run(ref_cmd, check=True)
                print(f"run1 ref ({args.ref_code_dir}) completed in {time.perf_counter() - t0:.2f}s")

                # Reconstruct Cohort A all-fresh (created_ts = received_ts - 1.0).
                replay_path = td_path / "cohort_a_replay.ndjson"
                cohort_events_json = td_path / "cohort_a_events.json"
                cohort_events: list[dict[str, Any]] = []
                rfq_ids: list[str] = []
                for idx, row in enumerate(rows):
                    at_ms = idx * float(args.cohort_step_ms)
                    msg = _reconstruct_rfq_msg(row)
                    cohort_events.append({
                        "at_ms": at_ms,
                        "kind": "fresh",
                        "rfq_id": str(row["rfq_id"]),
                        "created_offset_s": (at_ms / 1000.0) - 1.0,
                        "msg": msg,
                    })
                    rfq_ids.append(str(row["rfq_id"]))
                cohort_events_json.write_text(json.dumps(cohort_events), encoding="utf-8")

                run1_state = td_path / "run1_rust_state"
                t0 = time.perf_counter()
                in_m, core_s = _run_rust_uds_stack(
                    code_dir=cand_dir,
                    intake_bin=intake_bin,
                    replay_path=replay_path,
                    events_json=cohort_events_json,
                    sock_dir=td_path / "run1_socks",
                    state_dir=run1_state,
                    tape_copy=tape_copy,
                    espn_json=espn_json,
                    tape_head_ts=head_ts,
                    freshness_bound_s=15.0,
                    drain_timeout_s=max(120.0, len(rows) * 0.1),
                    pool_size=args.pool_size,
                    serial=bool(args.serial),
                )
                print(
                    f"run1 rust_uds ({cand_dir}) completed in {time.perf_counter() - t0:.2f}s "
                    f"(dispatched={in_m['dispatched_by_intake']} drops_emitted={in_m['drops_emitted']} "
                    f"eval_mode={core_s['eval_mode']} re_evaluated={core_s['stats']['re_evaluated']})"
                )
                max_syn_now = max([head_ts] + [float(r["received_ts"]) for r in rows])
                cand_rep = _extract_state_report(
                    code_dir=str(cand_dir),
                    state_dir=run1_state,
                    rfq_ids=rfq_ids,
                    tape_head_ts=head_ts,
                    reader_now=max_syn_now + 1.0,
                    include_reader=True,
                )
                cand_json = out_dir / "run1_rust_outcomes.json"
                cand_json.write_text(json.dumps(cand_rep, indent=2, sort_keys=True) + "\n", encoding="utf-8")
                ref_rep = json.loads(ref_json.read_text(encoding="utf-8"))
                diff1 = _diff_reports(ref_rep, cand_rep)
                diff1["intake_metrics"] = in_m
                diff1["core_summary"] = core_s
                (out_dir / "run1_parity_diff.json").write_text(
                    json.dumps(diff1, indent=2, sort_keys=True) + "\n", encoding="utf-8"
                )
                print(
                    f"run1 parity: n_ref={diff1['n_ref']} n_cand={diff1['n_cand']} "
                    f"outcome_diffs={diff1['outcome_diff_count']} "
                    f"reader_diff_sections={diff1['reader_diff_sections']}"
                )
                if diff1["outcome_diff_count"] or diff1["reader_diff_sections"]:
                    print(json.dumps(diff1["first_10_outcome_diffs"], indent=2, sort_keys=True))
                    if diff1["reader_diffs"]:
                        print(json.dumps(diff1["reader_diffs"], indent=2, sort_keys=True))
                    rc = 1

            if args.drop_parity:
                events, templates = _generate_mixed_events(
                    str(Path(args.funnel_db).resolve()),
                    count=int(args.mixed_count),
                    duration_ms=float(args.mixed_duration_ms),
                    seed=int(args.mixed_seed),
                )
                espn_json2 = td_path / "mixed_espn.json"
                espn_json2.write_text(
                    json.dumps(_build_espn_games_dict(templates, head_ts)),
                    encoding="utf-8",
                )
                mixed_events_json = td_path / "mixed_events.json"
                mixed_events_json.write_text(json.dumps(events), encoding="utf-8")

                py_out_json = out_dir / "run2_python_direct.json"
                t0 = time.perf_counter()
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).resolve()),
                        "--drop-worker",
                        "--code-dir", str(cand_dir),
                        "--tape-copy", str(tape_copy),
                        "--tape-head-ts", str(head_ts),
                        "--espn-games-json", str(espn_json2),
                        "--mixed-events-json", str(mixed_events_json),
                        "--scratch-dir", str(td_path / "run2_py_state"),
                        "--out", str(py_out_json),
                    ],
                    check=True,
                )
                print(f"run2 python_direct completed in {time.perf_counter() - t0:.2f}s")

                # Anchor rust_uds mixed NDJSON after core_runtime warms the tape.
                replay2_path = td_path / "mixed_replay.ndjson"
                all_rfq_ids2: list[str] = []
                seen2: set[str] = set()
                for ev in events:
                    if ev["kind"] != "rfq_deleted":
                        rid = str(ev["rfq_id"])
                        if rid not in seen2:
                            seen2.add(rid)
                            all_rfq_ids2.append(rid)

                run2_state = td_path / "run2_rust_state"
                t0 = time.perf_counter()
                in_m2, core_s2 = _run_rust_uds_stack(
                    code_dir=cand_dir,
                    intake_bin=intake_bin,
                    replay_path=replay2_path,
                    events_json=mixed_events_json,
                    sock_dir=td_path / "run2_socks",
                    state_dir=run2_state,
                    tape_copy=tape_copy,
                    espn_json=espn_json2,
                    tape_head_ts=head_ts,
                    freshness_bound_s=15.0,
                    drain_timeout_s=120.0,
                    pool_size=args.pool_size,
                    serial=bool(args.serial),
                )
                print(
                    f"run2 rust_uds completed in {time.perf_counter() - t0:.2f}s "
                    f"(dispatched={in_m2['dispatched_by_intake']} drops_emitted={in_m2['drops_emitted']} "
                    f"eval_mode={core_s2['eval_mode']} re_evaluated={core_s2['stats']['re_evaluated']})"
                )
                py_rep2 = json.loads(py_out_json.read_text(encoding="utf-8"))
                ru_rep2 = _extract_state_report(
                    code_dir=str(cand_dir),
                    state_dir=run2_state,
                    rfq_ids=all_rfq_ids2,
                    tape_head_ts=head_ts,
                    reader_now=head_ts + 1.0,
                    include_reader=False,
                )
                ru_out_json = out_dir / "run2_rust_uds.json"
                ru_out_json.write_text(json.dumps(ru_rep2, indent=2, sort_keys=True) + "\n", encoding="utf-8")
                diff2 = _diff_drop_parity(py_rep2, ru_rep2)
                diff2["intake_metrics"] = in_m2
                diff2["core_summary"] = core_s2
                (out_dir / "run2_drop_parity_diff.json").write_text(
                    json.dumps(diff2, indent=2, sort_keys=True) + "\n", encoding="utf-8"
                )
                print(
                    f"run2 drop parity: py_drops={diff2['n_python_direct_drops']} "
                    f"ru_drops={diff2['n_rust_uds_drops']} "
                    f"exact={diff2['drop_exact_matches']} "
                    f"tol={diff2['drop_tolerance_matches']} "
                    f"(venue_age_tol={diff2['venue_age_tol_matches']}, queue_wait_tol={diff2['queue_wait_tol_matches']}, "
                    f"max_va={diff2['max_venue_age_delta_s']}s, max_qw={diff2['max_queue_wait_delta_s']}s) "
                    f"drop_diffs={diff2['drop_diff_count']} "
                    f"fresh_compared={diff2['n_fresh_compared']} "
                    f"fresh_outcome_diffs={diff2['fresh_outcome_diff_count']}"
                )
                if diff2["drop_diff_count"] or diff2["fresh_outcome_diff_count"]:
                    print(json.dumps(diff2["first_20_drop_diffs"], indent=2, sort_keys=True))
                    print(json.dumps(diff2["first_20_fresh_diffs"], indent=2, sort_keys=True))
                    rc = 1

        if not (args.ref_code_dir or args.drop_parity):
            parser.error("--rust-uds requires --ref-code-dir and/or --drop-parity")
        return rc

    if args.code_dir and not (args.ref_code_dir or args.cand_code_dir):
        out_path = Path(args.out or "parity_single.json").resolve()
        tape_src = Path(args.tape_src)
        parent = _choose_scratch_parent(int(tape_src.stat().st_size * 1.2) + 50_000_000)
        with tempfile.TemporaryDirectory(prefix="s2_parity_", dir=str(parent)) as td:
            td_path = Path(td)
            if args.tape_copy:
                tape_copy = Path(args.tape_copy).resolve()
                head_ts = args.tape_head_ts if args.tape_head_ts is not None else COHORT_A_START
            else:
                tape_copy = td_path / "bestbook_frozen.jsonl"
                _size, head_ts = _copy_tape_and_max_ts(tape_src, tape_copy)
            cmd = [
                sys.executable,
                str(Path(__file__).resolve()),
                "--worker",
                "--code-dir", str(Path(args.code_dir).resolve()),
                "--funnel-db", str(Path(args.funnel_db).resolve()),
                "--tape-copy", str(tape_copy),
                "--tape-head-ts", str(head_ts),
                "--scratch-dir", str(td_path / "run"),
                "--out", str(out_path),
                "--intake-mode", args.intake_mode,
                "--fast-screen", args.fast_screen,
            ]
            if args.window_start is not None and args.window_end is not None:
                cmd += ["--window-start", str(args.window_start), "--window-end", str(args.window_end)]
            if args.limit is not None:
                cmd += ["--limit", str(args.limit)]
            subprocess.run(cmd, check=True)
        print(f"wrote {out_path}")
        return 0

    if not (args.ref_code_dir and args.cand_code_dir):
        parser.error("provide either --code-dir or both --ref-code-dir and --cand-code-dir")

    out_dir = Path(args.out_dir or tempfile.mkdtemp(prefix="s2_parity_out_")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    tape_src = Path(args.tape_src)
    parent = _choose_scratch_parent(int(tape_src.stat().st_size * 1.2) + 50_000_000)
    with tempfile.TemporaryDirectory(prefix="s2_parity_", dir=str(parent)) as td:
        td_path = Path(td)
        if args.tape_copy:
            tape_copy = Path(args.tape_copy).resolve()
            head_ts = args.tape_head_ts if args.tape_head_ts is not None else COHORT_A_START
        else:
            tape_copy = td_path / "bestbook_frozen.jsonl"
            t0 = time.perf_counter()
            size, head_ts = _copy_tape_and_max_ts(tape_src, tape_copy)
            print(f"copied frozen tape ({size} bytes, head_ts={head_ts}) in {time.perf_counter() - t0:.2f}s")

        ref_json = out_dir / "ref_outcomes.json"
        cand_json = out_dir / "cand_outcomes.json"
        ref_fs = args.ref_fast_screen if args.ref_fast_screen is not None else args.fast_screen
        cand_fs = args.cand_fast_screen if args.cand_fast_screen is not None else args.fast_screen
        for label, code_dir, out_json, fs_mode in (
            ("ref", args.ref_code_dir, ref_json, ref_fs),
            ("cand", args.cand_code_dir, cand_json, cand_fs),
        ):
            cmd = [
                sys.executable,
                str(Path(__file__).resolve()),
                "--worker",
                "--code-dir", str(Path(code_dir).resolve()),
                "--funnel-db", str(Path(args.funnel_db).resolve()),
                "--tape-copy", str(tape_copy),
                "--tape-head-ts", str(head_ts),
                "--scratch-dir", str(td_path / f"run_{label}"),
                "--out", str(out_json),
                "--intake-mode", args.intake_mode,
                "--fast-screen", fs_mode,
            ]
            if args.window_start is not None and args.window_end is not None:
                cmd += ["--window-start", str(args.window_start), "--window-end", str(args.window_end)]
            if args.limit is not None:
                cmd += ["--limit", str(args.limit)]
            t0 = time.perf_counter()
            subprocess.run(cmd, check=True)
            print(f"replayed {label} ({code_dir}) in {time.perf_counter() - t0:.2f}s -> {out_json}")

    ref_data = json.loads(ref_json.read_text(encoding="utf-8"))
    cand_data = json.loads(cand_json.read_text(encoding="utf-8"))
    diff = _diff_reports(ref_data, cand_data)
    diff_path = out_dir / "parity_diff.json"
    diff_path.write_text(json.dumps(diff, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(
        f"parity: n_ref={diff['n_ref']} n_cand={diff['n_cand']} "
        f"outcome_diffs={diff['outcome_diff_count']} "
        f"reader_diff_sections={diff['reader_diff_sections']}"
    )
    if diff["outcome_diff_count"] or diff["reader_diff_sections"]:
        print(json.dumps(diff["first_10_outcome_diffs"], indent=2, sort_keys=True))
        if diff["reader_diffs"]:
            print(json.dumps(diff["reader_diffs"], indent=2, sort_keys=True))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
