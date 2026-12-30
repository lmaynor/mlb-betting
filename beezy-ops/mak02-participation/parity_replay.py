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
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from dataclasses import replace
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
        rfq_id = str(row["rfq_id"])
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

    # Flush async writers before reading funnel & journal reader rollups.
    funnel_writer.close(timeout=15.0)
    if getattr(journal, "async_events", False):
        journal.flush_events()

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
        "outcome_diff_count": len(outcome_diffs),
        "reader_diff_sections": sorted(reader_diffs.keys()),
        "reader_diffs": reader_diffs,
        "first_10_outcome_diffs": outcome_diffs[:10],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OPS-226 S2 parity replay harness")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--code-dir", help="Single code dir to replay")
    parser.add_argument("--ref-code-dir", help="Reference code dir for compare mode")
    parser.add_argument("--cand-code-dir", help="Candidate code dir for compare mode")
    parser.add_argument("--funnel-db", default=DEFAULT_FUNNEL_DB)
    parser.add_argument("--tape-src", default=DEFAULT_TAPE_SRC)
    parser.add_argument("--tape-copy", help="Reuse existing frozen tape copy")
    parser.add_argument("--tape-head-ts", type=float, default=None)
    parser.add_argument("--scratch-dir", help="Scratch dir for worker state")
    parser.add_argument("--out", help="Output JSON path (single mode or diff JSON)")
    parser.add_argument("--out-dir", help="Output dir for compare mode artifacts")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args(argv)

    if args.worker:
        return _worker_run(args)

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
            ]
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
        for label, code_dir, out_json in (
            ("ref", args.ref_code_dir, ref_json),
            ("cand", args.cand_code_dir, cand_json),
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
            ]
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
