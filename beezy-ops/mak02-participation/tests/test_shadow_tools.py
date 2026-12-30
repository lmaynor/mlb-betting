"""Unit tests for OPS-226 S2 pure-speed Step 4 shadow/stress tooling."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys

import pytest

_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from shadow_tools import shadow_guard, shadow_launch, shadow_read, stage_budgets, stress_replay


def _parse_iso_z(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()


def _make_sample_templates(n: int = 10) -> list[dict]:
    return [
        {
            "market_ticker": f"KXMVECROSSCATEGORY-T{i}",
            "contracts_raw": 10.0,
            "target_cost_dollars": 10.0,
            "target_cost_excludes_fees": 0,
            "legs": [
                {"event_ticker": "KXNBAGAME-26DEC30CHIMIA", "market_ticker": f"LEG1-{i}", "side": "yes"},
                {"event_ticker": "KXNBAGAME-26DEC30PORBOS", "market_ticker": f"LEG2-{i}", "side": "no"},
            ],
            "game_keys": ["nba:2026-12-30:CHI@MIA", "nba:2026-12-30:POR@BOS"],
            "earliest_start_ts": 1798700000.0,
        }
        for i in range(n)
    ]


def _make_core_row(
    rfq_id: str,
    *,
    action: str | None = "abstain",
    reason: str = "S2_OUT_OF_BAND",
    queue_ipc_ms: float = 40.0,
    handoff_ms: float = 5.0,
    eval_ms: float = 120.0,
    commit_ms: float = 2.0,
    enqueue_ms: float = 1.5,
    base_ns: int = 1_000_000_000_000,
) -> dict:
    t_ws = base_ns
    t_recv = t_ws + int(queue_ipc_ms * 1e6)
    t_eval_start = t_recv + int(handoff_ms * 1e6)
    t_eval_done = t_eval_start + int(eval_ms * 1e6)
    t_committed = t_eval_done + int(commit_ms * 1e6)
    t_journal = t_committed + int(enqueue_ms * 1e6)
    return {
        "rfq_id": rfq_id,
        "seq": 0,
        "action": action,
        "reason": reason,
        "eval_path": "pool",
        "re_evaluated": False,
        "t_dispatched": t_ws,
        "t_recv": t_recv,
        "t_eval_start": t_eval_start,
        "t_eval_done": t_eval_done,
        "t_committed": t_committed,
        "t_journal_enqueued": t_journal,
    }


def _verdict_map(report: dict) -> dict[str, dict]:
    return {row["stage_id"]: row for row in report["stages"]}


# ---------------------------------------------------------------------------
# stage_budgets tests
# ---------------------------------------------------------------------------

def test_compute_percentiles_ms_empty_and_values():
    assert stage_budgets.compute_percentiles_ms([]) == {
        "count": 0, "p50": None, "p95": None, "p99": None, "max": None,
    }
    vals = [float(i) for i in range(1, 101)]  # 1..100
    stats = stage_budgets.compute_percentiles_ms(vals)
    assert stats["count"] == 100
    # Matches s2-intake/src/replay.rs: round((n - 1) * pct)
    assert stats["p50"] == pytest.approx(51.0)
    assert stats["p95"] == pytest.approx(95.0)
    assert stats["p99"] == pytest.approx(99.0)
    assert stats["max"] == pytest.approx(100.0)


def test_stage_budgets_all_pass_with_shadow_timings_and_live_slice():
    intake_metrics = {
        "frames_in": 3130,
        "drops_emitted": 1650,
        "drops_overflowed": 0,
        "peak_rss_mb": 22.5,
        "stage1_ms": {"count": 3100, "p50": 0.4, "p95": 3.2, "p99": 8.0, "max": 12.1},
        "queue_wait_dispatched_ms": {"count": 1450, "p50": 15.0, "p95": 180.0, "p99": 290.0, "max": 410.0},
    }
    core_rows = [
        _make_core_row(f"a-{i}", action="abstain", eval_ms=100.0 + i)
        for i in range(20)
    ] + [
        _make_core_row(f"q-{i}", action="quote", reason="S2_QUOTE", eval_ms=150.0, queue_ipc_ms=120.0)
        for i in range(5)
    ] + [
        _make_core_row("live-1", action="abstain", eval_ms=90.0, queue_ipc_ms=50.0),
        _make_core_row("live-2", action="quote", reason="S2_QUOTE", eval_ms=110.0, queue_ipc_ms=60.0),
        # early exit should be excluded from decided & dry-sent counts
        _make_core_row("ee-1", action=None, reason="early_exit", eval_ms=0.0, enqueue_ms=0.0),
    ]
    broker_timings = {
        "broker_rtt_ms": [30.0, 45.0, 60.0, 90.0],
        "send_ack_ms": [120.0, 200.0, 350.0, 420.0],
    }
    confirm_timings = {
        "confirm_lane_ms": [80.0, 150.0, 220.0, 310.0],
    }
    manifest = {"live_rfq_ids": ["live-1", "live-2"]}

    report = stage_budgets.compute_budgets(
        intake_metrics=intake_metrics,
        core_rows=core_rows,
        broker_timings=broker_timings,
        confirm_timings=confirm_timings,
        stress_manifest=manifest,
    )
    vm = _verdict_map(report)
    assert report["all_measured_pass"] is True
    assert report["failed_stages"] == []
    assert report["unmeasured_stages"] == []
    assert report["counts"]["decided_rows"] == 27
    assert report["counts"]["dry_sent_rows"] == 6
    assert report["counts"]["abstain_rows"] == 21
    for sid in (
        "stage1_intake",
        "stage2_queue_wait",
        "stage3_ipc_handoff",
        "stage4_eval",
        "stage5_broker_ack",
        "stage5_broker_send",
        "stage6_journal_enqueue",
        "e2e_decided",
        "e2e_dry_sent",
        "confirm_fast_lane",
    ):
        assert vm[sid]["verdict"] == "PASS", sid
    assert vm["stage5_broker_ack"]["tag"] == "shadow"
    assert vm["stage5_broker_send"]["tag"] == "shadow"
    assert report["live_slice"]["e2e_decided"]["verdict"] == "PASS"
    assert report["live_slice"]["e2e_dry_sent"]["verdict"] == "PASS"

    table = stage_budgets.format_table(report)
    assert "PASS" in table
    assert "shadow" in table
    assert "OVERALL (measured budgets): PASS" in table


def test_stage_budgets_detects_failures_and_unmeasured_shadow_fields(tmp_path):
    intake_metrics = {
        "frames_in": 100,
        "stage1_ms": {"count": 100, "p50": 5.0, "p95": 20.0, "p99": 30.0, "max": 40.0},  # FAIL (>15)
        "queue_wait_dispatched_ms": {"count": 50, "p50": 100.0, "p95": 400.0, "p99": 500.0, "max": 600.0},  # FAIL (>350)
    }
    core_rows = [
        _make_core_row(
            "bad-1",
            action="abstain",
            handoff_ms=40.0,    # FAIL (>25)
            eval_ms=900.0,      # FAIL (>850)
            enqueue_ms=15.0,    # FAIL (>10)
            queue_ipc_ms=400.0, # e2e decided = 400+40+900+2 = 1342 FAIL (>1250)
        ),
        _make_core_row(
            "bad-q",
            action="quote",
            reason="S2_QUOTE",
            handoff_ms=40.0,
            eval_ms=900.0,
            enqueue_ms=15.0,
            queue_ipc_ms=1200.0,  # e2e dry-sent > 2000 FAIL
        ),
    ]
    report = stage_budgets.compute_budgets(intake_metrics=intake_metrics, core_rows=core_rows)
    vm = _verdict_map(report)
    assert report["all_measured_pass"] is False
    for sid in (
        "stage1_intake",
        "stage2_queue_wait",
        "stage3_ipc_handoff",
        "stage4_eval",
        "stage6_journal_enqueue",
        "e2e_decided",
        "e2e_dry_sent",
    ):
        assert vm[sid]["verdict"] == "FAIL", sid
    assert vm["stage5_broker_ack"]["verdict"] == "UNMEASURED"
    assert vm["stage5_broker_send"]["verdict"] == "UNMEASURED"
    assert vm["confirm_fast_lane"]["verdict"] == "UNMEASURED"

    # CLI round-trip
    im_path = tmp_path / "intake.json"
    cm_path = tmp_path / "core.jsonl"
    out_path = tmp_path / "budgets.json"
    im_path.write_text(json.dumps(intake_metrics), encoding="utf-8")
    cm_path.write_text("\n".join(json.dumps(r) for r in core_rows) + "\n", encoding="utf-8")
    rc = stage_budgets.main([
        "--intake-metrics", str(im_path),
        "--core-metrics", str(cm_path),
        "--out", str(out_path),
    ])
    assert rc == 1
    saved = json.loads(out_path.read_text(encoding="utf-8"))
    assert saved["all_measured_pass"] is False
    assert "stage1_intake" in saved["failed_stages"]


def test_stage_budgets_confirm_lane_fail():
    report = stage_budgets.compute_budgets(
        intake_metrics=None,
        core_rows=[_make_core_row("r1")],
        confirm_timings={"confirm_lane_ms": [200.0, 400.0, 750.0]},
    )
    vm = _verdict_map(report)
    assert vm["confirm_fast_lane"]["verdict"] == "FAIL"
    assert vm["confirm_fast_lane"]["p95_ms"] == pytest.approx(750.0)


# ---------------------------------------------------------------------------
# stress_replay tests
# ---------------------------------------------------------------------------

def test_stress_corpus_shape_pacing_and_lifecycle_refs(tmp_path):
    corpus_path = tmp_path / "stress.ndjson"
    manifest_path = tmp_path / "manifest.json"
    base_ts = 1798670000.0
    manifest = stress_replay.build_stress_corpus(
        corpus_path,
        templates=_make_sample_templates(12),
        seed=42,
        base_ts=base_ts,
        manifest_out=manifest_path,
    )

    assert manifest["burst_count"] == 3000
    assert manifest["snapshot_count"] == 1650  # 55%
    assert manifest["fresh_count"] == 1350     # 45%
    assert manifest["live_count"] == 100       # 5/s * 20s
    assert manifest["lifecycle_count"] == 30
    assert manifest["total_frames"] == 3130
    assert manifest_path.exists()

    lines = [json.loads(line) for line in corpus_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 3130

    at_ms_vals = [float(rec["at_ms"]) for rec in lines]
    assert at_ms_vals == sorted(at_ms_vals), "corpus must be sorted by at_ms"
    assert at_ms_vals[0] >= 0.0
    assert max(at_ms_vals) >= 19800.0  # spans seconds 0-20

    fresh_set = set(manifest["fresh_rfq_ids"])
    snapshot_set = set(manifest["snapshot_rfq_ids"])
    live_set = set(manifest["live_rfq_ids"])
    assert fresh_set.isdisjoint(snapshot_set)
    assert fresh_set.isdisjoint(live_set)

    at_ms_by_rfq: dict[str, float] = {}
    live_ages: list[float] = []
    snapshot_ages: list[float] = []
    fresh_ages: list[float] = []
    lifecycle_frames: list[tuple[float, dict]] = []

    for rec in lines:
        at_ms = float(rec["at_ms"])
        frame = json.loads(rec["frame"])
        typ = frame["type"]
        msg = frame["msg"]
        if typ == "rfq_created":
            rid = msg["id"]
            at_ms_by_rfq[rid] = at_ms
            created_ts = _parse_iso_z(msg["created_ts"])
            if rid in live_set:
                inj_ts = base_ts + at_ms / 1000.0
                live_ages.append(abs(created_ts - inj_ts))
            elif rid in snapshot_set:
                snapshot_ages.append(base_ts - created_ts)
            elif rid in fresh_set:
                fresh_ages.append((base_ts + at_ms / 1000.0) - created_ts)
        elif typ == "quote_accepted":
            lifecycle_frames.append((at_ms, msg))
        else:
            raise AssertionError(f"unexpected frame type: {typ}")

    assert len(live_ages) == 100
    assert all(diff < 1e-4 for diff in live_ages), "live frames must have created_ts == injection time"
    assert len(snapshot_ages) == 1650
    assert all(20.0 <= age <= 3600.0 + 1e-3 for age in snapshot_ages)
    assert len(fresh_ages) == 1350
    assert all(0.0 <= age <= 10.0 + 1e-3 for age in fresh_ages)

    # All 30 lifecycle frames reference real fresh rfq_ids, 50 ms after target's at_ms
    assert len(lifecycle_frames) == 30
    for lc_at_ms, msg in lifecycle_frames:
        rid = msg["rfq_id"]
        assert rid in fresh_set
        assert rid in at_ms_by_rfq
        assert lc_at_ms == pytest.approx(at_ms_by_rfq[rid] + 50.0, abs=1e-3)


def test_stress_corpus_deterministic_and_reads_funnel_db_ro(tmp_path):
    db_path = tmp_path / "funnel.sqlite3"
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE funnel_rfqs (
            market_ticker TEXT, contracts_raw REAL, target_cost_dollars REAL,
            target_cost_excludes_fees INTEGER, legs_json TEXT,
            game_keys_json TEXT, earliest_start_ts REAL
        )
        """
    )
    legs_json = json.dumps([
        {"event_ticker": "KXNBAGAME-26DEC30CHIMIA", "market_ticker": "L1", "side": "yes"},
        {"event_ticker": "KXNBAGAME-26DEC30PORBOS", "market_ticker": "L2", "side": "no"},
    ])
    conn.execute(
        "INSERT INTO funnel_rfqs VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("KXMVECROSS-DB", 10.0, 10.0, 0, legs_json, '["nba:2026-12-30:CHI@MIA"]', 1798700000.0),
    )
    conn.commit()
    conn.close()

    tpls = stress_replay.load_funnel_templates(str(db_path))
    assert len(tpls) == 1

    out1 = tmp_path / "c1.ndjson"
    out2 = tmp_path / "c2.ndjson"
    stress_replay.build_stress_corpus(
        out1, db_path=str(db_path), burst_count=40, live_duration_s=2.0,
        lifecycle_count=5, seed=99, base_ts=1798670000.0,
    )
    stress_replay.build_stress_corpus(
        out2, db_path=str(db_path), burst_count=40, live_duration_s=2.0,
        lifecycle_count=5, seed=99, base_ts=1798670000.0,
    )
    assert out1.read_text(encoding="utf-8") == out2.read_text(encoding="utf-8")


def test_live_state_dir_guards():
    with pytest.raises(ValueError):
        stress_replay._assert_not_live_dir(stress_replay.LIVE_S2_STATE_DIR)
    with pytest.raises(ValueError):
        shadow_launch._assert_shadow_dir_safe(shadow_launch.LIVE_S2_STATE_DIR)


# ---------------------------------------------------------------------------
# shadow_guard and shadow_read smoke tests
# ---------------------------------------------------------------------------

def test_shadow_guard_evaluate_cycle_ok_and_trips():
    baseline = {
        "ts": 1000.0,
        "consumer_id": "ops226_s2",
        "broker_denied_baseline": 1,
        "broker_429_baseline": 0,
        "funnel_median_latency_ms_baseline": 50.0,
    }
    ok_res = shadow_guard.evaluate_cycle(
        baseline=baseline,
        runner_status={"state": "RUNNING", "ts": 1050.0},
        runner_err=None,
        broker_status={
            "denied_by_consumer": {"ops226_s2": 1},
            "429s_by_consumer": {"ops226_s2": 0},
            "last_429_age_s": None,
        },
        broker_err=None,
        recent_median_ms=80.0,
        recent_count=20,
        funnel_err=None,
        now=1060.0,
    )
    assert ok_res["tripped"] is False

    trip_res = shadow_guard.evaluate_cycle(
        baseline=baseline,
        runner_status={"state": "HALTED", "ts": 1050.0},
        runner_err=None,
        broker_status={
            "denied_by_consumer": {"ops226_s2": 5},
            "429s_by_consumer": {"ops226_s2": 2},
            "last_429_age_s": 5.0,
        },
        broker_err=None,
        recent_median_ms=150.0,
        recent_count=20,
        funnel_err=None,
        now=1060.0,
    )
    assert trip_res["tripped"] is True
    assert any("runner_not_running" in r for r in trip_res["reasons"])
    assert any("live_429_after_shadow_start" in r for r in trip_res["reasons"])
    assert any("live_latency_regression" in r for r in trip_res["reasons"])


def test_shadow_read_runs_cleanly_on_temp_shadow_dir(tmp_path):
    from funnel import FunnelStore
    from journal import Journal
    from s2_clv import S2ClvStore

    j = Journal(str(tmp_path / "journal.sqlite3"))
    j.close()
    f = FunnelStore(str(tmp_path / "funnel.sqlite3"))
    f.close()
    c = S2ClvStore(str(tmp_path / "s2_clv.sqlite3"))
    c.close()

    report = shadow_read.check_shadow_journal(tmp_path, now=1798670000.0)
    assert report["ok"] is True
    assert report["schema_errors"] == []
    assert report["s2_read"]["ok"] is True
    assert report["final_read"]["integrity_ok"] is True
    assert report["final_read"]["funnel_ok"] is True
    assert report["decisions"]["total"] == 0
    text = shadow_read.format_report(report)
    assert "Status: OK" in text
