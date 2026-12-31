#!/usr/bin/env python3
"""OPS-226 S2 pure-speed Step 4: Neon ruling section 3 stage budget evaluator.

Reads:
  * `intake_metrics.json` emitted by `s2-intake --mode replay --metrics-out`
  * `core_stage_metrics.jsonl` emitted by `core_runtime.py`
  * optional `broker_timings.json` (shadow broker RTT / send-ack timings)
  * optional `confirm_timings.json` (confirm fast-lane timings)
  * optional `stress_manifest.json` (to slice live-injected RFQs separately)

Budget ceilings (Neon ruling section 3, p95 ms):
  * Stage 1 (WS intake + parse + dedup + cheap screens): 15 ms
  * Stage 2 (Rust priority queue wait):                  350 ms
  * Stage 3 (UDS IPC + worker handoff):                  25 ms
  * Stage 4 (FV lookup + pricing + caps/guards):         850 ms
  * Stage 5 (Rate broker + POST /quotes + booking):      600 ms (labeled shadow; ack <= 120 ms)
  * Stage 6 (Async journal enqueue):                     10 ms
  * Stage 7 / End-to-end decided (t_committed - t_ws_recv):   1,250 ms
  * Stage 7 / End-to-end dry-sent (t_committed - t_ws_recv):  2,000 ms
  * Confirm fast-lane (lifecycle receipt -> confirm):         600 ms

Timestamp note (corrected boundaries, Dec 30, 2026 shadow-fix lane):
`s2-intake`'s `DispatchEnvelope` now carries three distinct monotonic stamps
— `recv_mono_ns` (WS receive, Stage 1 start), `screened_mono_ns` (screening
complete, Stage 1 end / Stage 2 start), and `dispatched_mono_ns` (pop +
work.sock send, Stage 2 end / Stage 3 start) — and `core_runtime.py` stores
them as `t_ws_recv`, `t_screened`, `t_dispatched`, plus:
  * `t_eval_start`: core process start on the dispatch, BEFORE assembly
    (Stage 3 end / Stage 4 start). Assembly is leg resolution, which the
    ruling's section 1 table budgets inside Stage 4, so Stage 4 measures
    `t_eval_done - t_eval_start` for pool-evaluated AND assembly early-exit
    rows alike.
  * `t_decided` (= `t_eval_done`): decision produced (Stage 4 end).
  * `t_journal_enqueued`: stamped inside commit immediately after
    `commit_evaluation` hands the decision record to the journal
    (Stage 6 = `t_journal_enqueued - t_decided`). Legacy rows without
    `t_decided` fall back to the old `t_journal_enqueued - t_committed`.
  * End-to-end uses `t_committed - t_ws_recv`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

BUDGETS_MS: dict[str, float] = {
    "stage1_intake": 15.0,
    "stage2_queue_wait": 350.0,
    "stage3_ipc_handoff": 25.0,
    "stage4_eval": 850.0,
    "stage5_broker_send": 600.0,
    "stage5_broker_ack": 120.0,
    "stage6_journal_enqueue": 10.0,
    "e2e_decided": 1250.0,
    "e2e_dry_sent": 2000.0,
    "confirm_fast_lane": 600.0,
}


def compute_percentiles_ms(values_ms: list[float]) -> dict[str, Any]:
    """Compute count/p50/p95/p99/max matching `s2-intake/src/replay.rs` indexing."""
    if not values_ms:
        return {"count": 0, "p50": None, "p95": None, "p99": None, "max": None}
    s = sorted(float(v) for v in values_ms)
    n = len(s)

    def pick(pct: float) -> float:
        idx = int(round((n - 1) * pct))
        idx = max(0, min(n - 1, idx))
        return round(s[idx], 3)

    return {
        "count": n,
        "p50": pick(0.50),
        "p95": pick(0.95),
        "p99": pick(0.99),
        "max": round(s[-1], 3),
    }


def load_core_metrics(path: str | Path) -> list[dict[str, Any]]:
    """Load `core_stage_metrics.jsonl` rows."""
    p = Path(path)
    if not p.exists():
        return []
    rows: list[dict[str, Any]] = []
    with p.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def _extract_ms_list(payload: Any, keys: tuple[str, ...]) -> list[float]:
    if payload is None:
        return []
    if isinstance(payload, list):
        return [float(x) for x in payload if isinstance(x, (int, float))]
    if isinstance(payload, dict):
        for k in keys:
            val = payload.get(k)
            if isinstance(val, list):
                return [float(x) for x in val if isinstance(x, (int, float))]
    return []


def _stats_from_intake_field(intake_metrics: dict[str, Any] | None, field: str) -> dict[str, Any]:
    if not intake_metrics or not isinstance(intake_metrics.get(field), dict):
        return {"count": 0, "p50": None, "p95": None, "p99": None, "max": None}
    raw = intake_metrics[field]
    count = int(raw.get("count") or 0)
    if count <= 0:
        return {"count": 0, "p50": None, "p95": None, "p99": None, "max": None}
    return {
        "count": count,
        "p50": round(float(raw["p50"]), 3) if raw.get("p50") is not None else None,
        "p95": round(float(raw["p95"]), 3) if raw.get("p95") is not None else None,
        "p99": round(float(raw["p99"]), 3) if raw.get("p99") is not None else None,
        "max": round(float(raw["max"]), 3) if raw.get("max") is not None else None,
    }


def _verdict_entry(
    stage_id: str,
    label: str,
    stats: dict[str, Any],
    budget_ms: float | None,
    *,
    note: str | None = None,
    label_tag: str | None = None,
) -> dict[str, Any]:
    p95 = stats.get("p95")
    count = int(stats.get("count") or 0)
    if count <= 0 or p95 is None:
        verdict = "UNMEASURED" if note and "not recorded" in note.lower() else "NO_DATA"
    elif budget_ms is None:
        verdict = "INFO"
    elif float(p95) <= float(budget_ms):
        verdict = "PASS"
    else:
        verdict = "FAIL"
    return {
        "stage_id": stage_id,
        "label": label,
        "tag": label_tag,
        "budget_p95_ms": budget_ms,
        "count": count,
        "p50_ms": stats.get("p50"),
        "p95_ms": p95,
        "p99_ms": stats.get("p99"),
        "max_ms": stats.get("max"),
        "verdict": verdict,
        "note": note,
    }


def _ns_delta_ms(row: dict[str, Any], end_key: str, start_key: str) -> float | None:
    end = row.get(end_key)
    start = row.get(start_key)
    if not isinstance(end, (int, float)) or not isinstance(start, (int, float)):
        return None
    if end <= 0 or start <= 0:
        return None
    diff = float(end) - float(start)
    if diff < 0:
        return None
    return diff / 1e6


def _ws_recv_key(row: dict[str, Any]) -> str:
    return "t_ws_recv" if isinstance(row.get("t_ws_recv"), (int, float)) and row["t_ws_recv"] > 0 else "t_dispatched"


def compute_budgets(
    *,
    intake_metrics: dict[str, Any] | None,
    core_rows: list[dict[str, Any]],
    broker_timings: Any = None,
    confirm_timings: Any = None,
    stress_manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute Neon ruling section 3 table and PASS/FAIL verdicts."""
    stage1_stats = _stats_from_intake_field(intake_metrics, "stage1_ms")
    stage2_all_stats = _stats_from_intake_field(intake_metrics, "queue_wait_dispatched_ms")
    stage2_live_intake_stats = _stats_from_intake_field(intake_metrics, "queue_wait_live_ms")

    # Classify rows:
    #   * pool_rows: evaluated (non-assembly early-exit) rows with an action
    #   * early_exit_rows: assembly early-exits (carry t_committed, excluded from stage 4)
    #   * decided_rows: EVERY decided frame, including assembly early-exits
    #   * dry_sent_rows: frames whose outcome was a shadow send (action == "quote")
    pool_rows = [
        r for r in core_rows
        if r.get("reason") != "early_exit"
        and r.get("eval_path") != "assembly"
        and r.get("action") is not None
    ]
    early_exit_rows = [
        r for r in core_rows
        if r.get("reason") == "early_exit" or r.get("eval_path") == "assembly"
    ]
    decided_rows = [
        r for r in core_rows
        if (r.get("action") is not None) or (r.get("reason") == "early_exit")
    ]
    dry_sent_rows = [
        r for r in decided_rows
        if str(r.get("action") or "").lower() == "quote"
    ]
    pool_abstain_rows = [
        r for r in pool_rows
        if str(r.get("action") or "").lower() != "quote"
    ]
    pool_quote_rows = [
        r for r in pool_rows
        if str(r.get("action") or "").lower() == "quote"
    ]
    pool_not_exercised = len(pool_rows) == 0

    live_ids: set[str] = set()
    if stress_manifest and stress_manifest.get("live_rfq_ids"):
        live_ids = {str(x) for x in stress_manifest["live_rfq_ids"]}

    # Stage 2 (live class binds the 350 ms p95 bar; all dispatched is INFO).
    # Ruling boundary: t_dispatched - t_screened, from the intake's own
    # stamps. In a live shadow (no stress manifest) the live class is every
    # non-connect-snapshot dispatch, which the intake reports directly as
    # queue_wait_live_ms.
    if stage2_live_intake_stats["count"] > 0:
        stage2_live_stats = stage2_live_intake_stats
        stage2_live_note = "live class from intake_metrics.queue_wait_live_ms (t_dispatched - t_screened)"
    elif live_ids:
        live_q_ms = [
            d for r in core_rows
            if str(r.get("rfq_id") or "") in live_ids
            and (d := _ns_delta_ms(r, "t_dispatched", "t_screened")) is not None
        ]
        stage2_live_stats = compute_percentiles_ms(live_q_ms)
        stage2_live_note = "t_dispatched - t_screened for live-injected ids (core row stamps)"
    else:
        stage2_live_stats = {"count": 0, "p50": None, "p95": None, "p99": None, "max": None}
        stage2_live_note = "no intake queue_wait_live_ms and no stress_manifest live_rfq_ids provided"

    # Stage 3 per the ruling: t_eval_start - t_dispatched, with t_eval_start
    # stamped when the core takes the dispatch into processing (before
    # assembly). This is the UDS hop + handoff only; assembly is Stage 4.
    stage3_core_ms = [
        d for r in core_rows if (d := _ns_delta_ms(r, "t_eval_start", "t_dispatched")) is not None
    ]
    stage23_ipc_ms = [
        d for r in core_rows if (d := _ns_delta_ms(r, "t_eval_start", _ws_recv_key(r))) is not None
    ]
    # Stage 4 includes assembly early-exit rows: they are decided by leg
    # resolution inside Stage 4's boundary. Pool-only slices stay separate.
    stage4_rows = pool_rows + early_exit_rows
    stage4_all_ms = [
        d for r in stage4_rows if (d := _ns_delta_ms(r, "t_eval_done", "t_eval_start")) is not None
    ]
    stage4_abstain_ms = [
        d for r in pool_abstain_rows if (d := _ns_delta_ms(r, "t_eval_done", "t_eval_start")) is not None
    ]
    stage4_quote_ms = [
        d for r in pool_quote_rows if (d := _ns_delta_ms(r, "t_eval_done", "t_eval_start")) is not None
    ]

    def _stage6_delta(r: dict[str, Any]) -> float | None:
        if isinstance(r.get("t_decided"), (int, float)):
            return _ns_delta_ms(r, "t_journal_enqueued", "t_decided")
        return _ns_delta_ms(r, "t_journal_enqueued", "t_committed")

    stage6_ms = [
        d for r in stage4_rows if (d := _stage6_delta(r)) is not None
    ]
    e2e_decided_ms = [
        d for r in decided_rows if (d := _ns_delta_ms(r, "t_committed", _ws_recv_key(r))) is not None
    ]
    e2e_ee_count = sum(
        1 for r in early_exit_rows if _ns_delta_ms(r, "t_committed", _ws_recv_key(r)) is not None
    )
    e2e_pool_count = sum(
        1 for r in pool_rows if _ns_delta_ms(r, "t_committed", _ws_recv_key(r)) is not None
    )
    e2e_dry_sent_ms = [
        d for r in dry_sent_rows if (d := _ns_delta_ms(r, "t_committed", _ws_recv_key(r))) is not None
    ]

    # Stage 5: optional shadow broker/send timings (labeled shadow).
    broker_send_ms = _extract_ms_list(broker_timings, ("send_ack_ms", "broker_send_ms", "send_durations_ms"))
    broker_ack_ms = _extract_ms_list(broker_timings, ("broker_rtt_ms", "broker_ack_ms", "read_rtt_ms"))
    if not broker_send_ms and core_rows:
        broker_send_ms = [
            d for r in dry_sent_rows if (d := _ns_delta_ms(r, "t_send_ack", "t_decided")) is not None
        ]
    if not broker_ack_ms and core_rows:
        broker_ack_ms = [
            d for r in core_rows if (d := _ns_delta_ms(r, "t_broker_ack", "t_broker_req")) is not None
        ]

    # Confirm fast-lane: lifecycle receipt -> fake confirm call.
    confirm_lane_ms = _extract_ms_list(
        confirm_timings,
        ("confirm_lane_ms", "lifecycle_to_confirm_ms", "confirm_durations_ms"),
    )
    if not confirm_lane_ms and isinstance(confirm_timings, list):
        for item in confirm_timings:
            if isinstance(item, dict):
                d = _ns_delta_ms(item, "t_confirm_call", "t_lifecycle_recv")
                if d is not None:
                    confirm_lane_ms.append(d)

    stage2_live_entry = _verdict_entry(
        "stage2_queue_wait_live",
        "2. Queue wait (live-injected)",
        stage2_live_stats,
        BUDGETS_MS["stage2_queue_wait"],
        note=stage2_live_note,
    )
    stage4_note = (
        "pool not exercised (0 pool-evaluated frames); stage 4 rows are assembly early-exits only"
        if pool_not_exercised
        else None
    )
    e2e_decided_note = (
        f"includes {e2e_ee_count} assembly early-exit + {e2e_pool_count} pool-evaluated rows"
        if e2e_decided_ms
        else None
    )

    rows_out = [
        _verdict_entry(
            "stage1_intake",
            "1. WS intake + parse + dedup + screens",
            stage1_stats,
            BUDGETS_MS["stage1_intake"],
        ),
        stage2_live_entry,
        _verdict_entry(
            "stage2_queue_wait_all",
            "2a. Rust priority queue wait (all dispatched)",
            stage2_all_stats,
            None,
            note="informational: all dispatched frames from intake_metrics.queue_wait_dispatched_ms",
        ),
        _verdict_entry(
            "stage3_ipc_handoff",
            "3. UDS IPC + worker handoff (core-side)",
            compute_percentiles_ms(stage3_core_ms),
            BUDGETS_MS["stage3_ipc_handoff"],
            note="t_eval_start - t_dispatched (core process start, before assembly)",
        ),
        _verdict_entry(
            "stage2_plus_3_ipc",
            "2+3. WS recv -> core process start",
            compute_percentiles_ms(stage23_ipc_ms),
            None,
            note="informational: stage 1 + 2 + 3 span (t_eval_start - t_ws_recv)",
        ),
        _verdict_entry(
            "stage4_eval",
            "4. FV lookup + pricing + caps/guards",
            compute_percentiles_ms(stage4_all_ms),
            BUDGETS_MS["stage4_eval"],
            note=stage4_note,
        ),
        _verdict_entry(
            "stage4_eval_abstain",
            "4a. Eval (abstained)",
            compute_percentiles_ms(stage4_abstain_ms),
            BUDGETS_MS["stage4_eval"],
        ),
        _verdict_entry(
            "stage4_eval_quote",
            "4b. Eval (quote-eligible)",
            compute_percentiles_ms(stage4_quote_ms),
            BUDGETS_MS["stage4_eval"],
        ),
        _verdict_entry(
            "stage5_broker_ack",
            "5a. Broker RTT / ack (shadow)",
            compute_percentiles_ms(broker_ack_ms),
            BUDGETS_MS["stage5_broker_ack"],
            label_tag="shadow",
            note=(
                "not recorded by current ShadowRecordingTransport"
                if not broker_ack_ms
                else "measured shadow broker UDS round trip"
            ),
        ),
        _verdict_entry(
            "stage5_broker_send",
            "5. Broker + send + booking (shadow)",
            compute_percentiles_ms(broker_send_ms),
            BUDGETS_MS["stage5_broker_send"],
            label_tag="shadow",
            note=(
                "not recorded by current ShadowRecordingTransport"
                if not broker_send_ms
                else "measured shadow transport send duration"
            ),
        ),
        _verdict_entry(
            "stage6_journal_enqueue",
            "6. Async journal enqueue",
            compute_percentiles_ms(stage6_ms),
            BUDGETS_MS["stage6_journal_enqueue"],
            note="t_journal_enqueued - t_decided (stamp inside commit, right after commit_evaluation)",
        ),
        _verdict_entry(
            "e2e_decided",
            "7a. End-to-end decided (t_committed - t_ws_recv)",
            compute_percentiles_ms(e2e_decided_ms),
            BUDGETS_MS["e2e_decided"],
            note=e2e_decided_note,
        ),
        _verdict_entry(
            "e2e_dry_sent",
            "7b. End-to-end dry-sent (t_committed - t_ws_recv)",
            compute_percentiles_ms(e2e_dry_sent_ms),
            BUDGETS_MS["e2e_dry_sent"],
        ),
        _verdict_entry(
            "confirm_fast_lane",
            "Confirm fast-lane (lifecycle -> confirm)",
            compute_percentiles_ms(confirm_lane_ms),
            BUDGETS_MS["confirm_fast_lane"],
            label_tag="shadow",
            note=(
                "not recorded by current ShadowRecordingTransport"
                if not confirm_lane_ms
                else "measured lifecycle receipt to fake confirm call"
            ),
        ),
    ]

    # Optional slice: synthetic live-injected RFQs from stress_manifest.json.
    live_slice: dict[str, Any] | None = None
    if live_ids:
        live_decided = [r for r in decided_rows if str(r.get("rfq_id") or "") in live_ids]
        live_sent = [r for r in dry_sent_rows if str(r.get("rfq_id") or "") in live_ids]
        live_ee = [r for r in early_exit_rows if str(r.get("rfq_id") or "") in live_ids]
        live_pool = [r for r in pool_rows if str(r.get("rfq_id") or "") in live_ids]
        live_e2e_dec = [
            d for r in live_decided if (d := _ns_delta_ms(r, "t_committed", _ws_recv_key(r))) is not None
        ]
        live_e2e_sent = [
            d for r in live_sent if (d := _ns_delta_ms(r, "t_committed", _ws_recv_key(r))) is not None
        ]
        live_ee_e2e = sum(
            1 for r in live_ee if _ns_delta_ms(r, "t_committed", _ws_recv_key(r)) is not None
        )
        live_pool_e2e = sum(
            1 for r in live_pool if _ns_delta_ms(r, "t_committed", _ws_recv_key(r)) is not None
        )
        live_e2e_note = (
            f"includes {live_ee_e2e} assembly early-exit + {live_pool_e2e} pool-evaluated rows"
            if live_e2e_dec
            else None
        )
        live_slice = {
            "live_injected_total": len(live_ids),
            "live_decided_count": len(live_decided),
            "live_dry_sent_count": len(live_sent),
            "live_early_exit_count": len(live_ee),
            "live_pool_count": len(live_pool),
            "queue_wait": stage2_live_entry,
            "e2e_decided": _verdict_entry(
                "live_e2e_decided",
                "Live-injected E2E decided",
                compute_percentiles_ms(live_e2e_dec),
                BUDGETS_MS["e2e_decided"],
                note=live_e2e_note,
            ),
            "e2e_dry_sent": _verdict_entry(
                "live_e2e_dry_sent",
                "Live-injected E2E dry-sent",
                compute_percentiles_ms(live_e2e_sent),
                BUDGETS_MS["e2e_dry_sent"],
            ),
        }

    measured_verdicts = [
        r["verdict"]
        for r in rows_out
        if r["budget_p95_ms"] is not None and r["verdict"] in ("PASS", "FAIL")
    ]
    failed_stages = [r["stage_id"] for r in rows_out if r["verdict"] == "FAIL"]
    unmeasured_stages = [
        r["stage_id"] for r in rows_out if r["verdict"] in ("UNMEASURED", "NO_DATA")
    ]
    if live_slice:
        for key in ("e2e_decided", "e2e_dry_sent"):
            v = live_slice[key]["verdict"]
            if v == "FAIL":
                failed_stages.append(live_slice[key]["stage_id"])
            if v in ("PASS", "FAIL"):
                measured_verdicts.append(v)

    return {
        "stages": rows_out,
        "live_slice": live_slice,
        "pool_not_exercised": pool_not_exercised,
        "counts": {
            "core_rows_total": len(core_rows),
            "decided_rows": len(decided_rows),
            "pool_rows": len(pool_rows),
            "early_exit_rows": len(early_exit_rows),
            "dry_sent_rows": len(dry_sent_rows),
            "abstain_rows": len(decided_rows) - len(dry_sent_rows),
            "pool_abstain_rows": len(pool_abstain_rows),
            "intake_frames_in": intake_metrics.get("frames_in") if intake_metrics else None,
            "intake_drops_emitted": intake_metrics.get("drops_emitted") if intake_metrics else None,
            "intake_drops_overflowed": intake_metrics.get("drops_overflowed") if intake_metrics else None,
            "intake_peak_rss_mb": intake_metrics.get("peak_rss_mb") if intake_metrics else None,
        },
        "failed_stages": failed_stages,
        "unmeasured_stages": unmeasured_stages,
        "all_measured_pass": (
            len(failed_stages) == 0
            and len(measured_verdicts) > 0
            and not pool_not_exercised
        ),
    }


def _fmt_ms(val: float | None) -> str:
    return "-" if val is None else f"{val:.2f}"


def format_table(report: dict[str, Any]) -> str:
    """Format a human-readable budget table with a PASS/FAIL line per budget."""
    lines = [
        f"{'Stage':<49} {'N':>6} {'p50':>8} {'p95':>8} {'max':>8} {'Budget':>8}  {'Verdict':<10}",
        "-" * 105,
    ]
    for r in report["stages"]:
        budget_s = "-" if r["budget_p95_ms"] is None else f"{r['budget_p95_ms']:.0f}"
        label = r["label"]
        if r.get("tag") and f"({r['tag']})" not in label:
            label = f"{label} [{r['tag']}]"
        lines.append(
            f"{label:<49} {r['count']:>6} {_fmt_ms(r['p50_ms']):>8} {_fmt_ms(r['p95_ms']):>8} "
            f"{_fmt_ms(r['max_ms']):>8} {budget_s:>8}  {r['verdict']:<10}"
        )
        if r.get("note"):
            lines.append(f"    note: {r['note']}")

    if report.get("live_slice"):
        ls = report["live_slice"]
        lines.append("-" * 105)
        for key in ("e2e_decided", "e2e_dry_sent"):
            r = ls[key]
            budget_s = f"{r['budget_p95_ms']:.0f}" if r["budget_p95_ms"] is not None else "-"
            lines.append(
                f"{r['label']:<49} {r['count']:>6} {_fmt_ms(r['p50_ms']):>8} {_fmt_ms(r['p95_ms']):>8} "
                f"{_fmt_ms(r['max_ms']):>8} {budget_s:>8}  {r['verdict']:<10}"
            )
            if r.get("note"):
                lines.append(f"    note: {r['note']}")

    lines.append("-" * 105)
    summary = "PASS" if report["all_measured_pass"] else "FAIL"
    pool_msg = (
        " | POOL NOT EXERCISED (0 pool-evaluated frames; stage 4 measured on assembly early-exits only)"
        if report.get("pool_not_exercised")
        else ""
    )
    lines.append(
        f"OVERALL (measured budgets): {summary}{pool_msg} | failed={report['failed_stages']} "
        f"| unmeasured={report['unmeasured_stages']}"
    )
    return "\n".join(lines)


def _load_optional_json(path: str | None) -> Any:
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"input file not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Compute Neon ruling section 3 stage budgets")
    p.add_argument("--intake-metrics", default=None, help="Path to s2-intake metrics JSON")
    p.add_argument("--core-metrics", required=True, help="Path to core_stage_metrics.jsonl")
    p.add_argument("--broker-timings", default=None, help="Optional shadow broker/send timings JSON")
    p.add_argument("--confirm-timings", default=None, help="Optional confirm fast-lane timings JSON")
    p.add_argument("--stress-manifest", default=None, help="Optional stress_manifest.json for live slice")
    p.add_argument("--out", default=None, help="Optional output JSON report path")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    intake_metrics = _load_optional_json(args.intake_metrics)
    core_rows = load_core_metrics(args.core_metrics)
    broker_timings = _load_optional_json(args.broker_timings)
    confirm_timings = _load_optional_json(args.confirm_timings)
    stress_manifest = _load_optional_json(args.stress_manifest)

    report = compute_budgets(
        intake_metrics=intake_metrics,
        core_rows=core_rows,
        broker_timings=broker_timings,
        confirm_timings=confirm_timings,
        stress_manifest=stress_manifest,
    )
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(format_table(report))
    return 0 if report["all_measured_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
