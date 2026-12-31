"""Tests for the S2 stall-without-exit liveness bound (2026-12-31).

Covers _LivenessWatchdog (trips on stalled progress, quiet while progress
arrives, forces exit code 1 in a wedged subprocess) and a healthy
run_s2_loop with the watchdog armed.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
import time

import admission as adm
from journal import Journal
from s2_config import S2Config, s2_candidate_config
from s2_engine import S2Engine
from s2_runner import S2Runner, _LivenessWatchdog, run_s2_loop

MODULE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOW = 1798066800.0


def test_watchdog_trips_when_progress_stalls():
    exits: list[int] = []
    journal_calls: list[int] = []
    wd = _LivenessWatchdog(
        bound_s=0.3,
        check_interval_s=0.05,
        exit_fn=exits.append,
        journal_event_fn=lambda: journal_calls.append(1),
    )
    wd.progress()
    wd.start()
    deadline = time.time() + 5.0
    while not exits and time.time() < deadline:
        time.sleep(0.05)
    wd.stop()
    assert exits == [1]
    assert journal_calls == [1]


def test_watchdog_quiet_while_progress_arrives():
    exits: list[int] = []
    wd = _LivenessWatchdog(
        bound_s=0.3, check_interval_s=0.05, exit_fn=exits.append
    )
    wd.start()
    end = time.time() + 0.8
    while time.time() < end:
        wd.progress()
        time.sleep(0.05)
    wd.stop()
    time.sleep(0.4)
    assert exits == []


def test_watchdog_wedged_subprocess_exits_1():
    """Traced-stall replay: progress stops, the watchdog must kill the process."""
    script = textwrap.dedent(
        """
        import time
        from s2_runner import _LivenessWatchdog

        wd = _LivenessWatchdog(bound_s=2.0)
        wd.progress()
        wd.start()
        time.sleep(60)  # the wedge: no further progress, ever
        """
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=MODULE_DIR,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 1
    assert "s2_liveness_watchdog_exit" in proc.stderr


def test_run_s2_loop_healthy_with_watchdog_armed(tmp_path):
    cur_now = [NOW]
    j = Journal(str(tmp_path / "journal.sqlite3"))
    cfg = S2Config(require_probe_confirmation=False, intake_freshness_bound_s=30.0)
    eng = S2Engine(
        j, cfg=cfg, transport=None, armed=False, env={},
        clock=lambda: cur_now[0], mono_clock=lambda: 100.0, state_dir=str(tmp_path),
    )
    logs: list[tuple[str, str, dict]] = []

    def log_fn(level: str, event: str, **kwargs):
        logs.append((level, event, kwargs))

    runner = S2Runner(
        engine=eng, journal=j, tape=None, espn_state=lambda: None,
        cfg=s2_candidate_config(cfg), s2_cfg=cfg, funnel=None,
        log_fn=log_fn, clock=lambda: cur_now[0], mono_clock=lambda: 100.0,
        parlay_client=None,
    )
    dq = adm.DeadlineEventQueue(
        maxsize=10, clock=lambda: cur_now[0],
        freshness_bound_s=cfg.intake_freshness_bound_s,
    )
    rc = run_s2_loop(
        runner,
        ev_queue=dq,
        funnel=None,
        clock=lambda: cur_now[0],
        max_iterations=2,
        poll_timeout_s=0.0,
        close_stores_on_exit=False,
        run_startup_recovery=False,
        force_due_on_start=True,
        liveness_bound_s=60.0,
    )
    assert rc == 0


def test_watchdog_trip_dumps_thread_stacks(capfd):
    """The trip must name the wedge: faulthandler dumps every thread's
    stack to stderr before the exit (stall diagnosis lane, 2026-12-31)."""
    exits: list[int] = []
    wd = _LivenessWatchdog(
        bound_s=0.3, check_interval_s=0.05, exit_fn=exits.append
    )
    wd.progress()
    wd._trip()
    assert exits == [1]
    err = capfd.readouterr().err
    assert "s2_liveness_watchdog_exit" in err
    assert "_trip" in err  # the faulthandler stack dump reached stderr


def test_runner_main_exits_paused_without_arming(tmp_path):
    """Deliberate pause (Luc's order, 2026-12-30): with pause.active in
    the state dir, a start exits 0 before credentials/arming and writes a
    paused status, so a boot-time or manual start cannot resurrect the
    arm while it is deliberately down."""
    import json as _json

    import s2_runner

    journal_path = tmp_path / "journal.sqlite3"
    (tmp_path / "pause.active").write_text(
        _json.dumps({"reason": "unit test pause", "set_by": "test", "ts": 1.0})
    )
    rc = s2_runner.main(["--journal", str(journal_path), "--env", "production"])
    assert rc == 0
    status = _json.loads((tmp_path / "runner_status.json").read_text())
    assert status["mode"] == "paused"
    assert status["paused"] is True
    assert status["pause_reason"] == "unit test pause"
