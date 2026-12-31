"""Tests for the launch-day service guards (tmp dirs, fake systemctl).

Covers s2_service_guard.py (OPS-226 runner) and watchdog_service_guard.py
(ttl-watchdog), installed 2026-12-26 under Luc's S2 launch decision.
"""

from __future__ import annotations

import io
import json
import time

import s2_service_guard as s2g
import watchdog_service_guard as wdg
from journal import Journal

UNIT_BODY = "[Unit]\nDescription=test\n"


def _make_journal(path: str, *, kill_reason: str | None = None) -> str:
    j = Journal(path)
    if kill_reason is not None:
        j.trip_kill(kill_reason, ts=1000.0)
    j.close()
    return path


def _s2_state(tmp_path, *, kill_reason=None):
    state_dir = tmp_path / "s2state"
    state_dir.mkdir()
    (state_dir / s2g.UNIT_NAME).write_text(UNIT_BODY)
    jpath = _make_journal(str(state_dir / "journal.sqlite3"), kill_reason=kill_reason)
    return state_dir, jpath


def test_s2_guard_in_place_and_active_is_silent_noop(tmp_path):
    state_dir, jpath = _s2_state(tmp_path)
    dest = tmp_path / "etc" / s2g.UNIT_NAME
    dest.parent.mkdir()
    dest.write_text(UNIT_BODY)
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        return 0, "active"

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest), run_fn=fake_run, stdout=stdout,
    )
    assert rc == 0
    assert stdout.getvalue() == ""
    assert calls == [["systemctl", "is-active", s2g.UNIT_NAME]]


def test_s2_guard_missing_unit_installed_and_service_started(tmp_path):
    state_dir, jpath = _s2_state(tmp_path)
    dest = tmp_path / "etc" / s2g.UNIT_NAME
    dest.parent.mkdir()
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 3, "inactive"
        return 0, ""

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest), run_fn=fake_run, stdout=stdout,
    )
    assert rc == 0
    assert dest.read_text() == UNIT_BODY
    verbs = [c[1] for c in calls]
    assert verbs == ["daemon-reload", "enable", "is-active", "start"]
    assert "service_guard_restored" in stdout.getvalue()


def test_s2_guard_killed_and_inactive_starts_for_recovery_exit3(tmp_path):
    state_dir, jpath = _s2_state(tmp_path, kill_reason="manual_stop")
    dest = tmp_path / "etc" / s2g.UNIT_NAME
    dest.parent.mkdir()
    dest.write_text(UNIT_BODY)
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 3, "inactive"
        return 0, ""

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest), run_fn=fake_run, stdout=stdout,
    )
    assert rc == 3
    assert "service_guard_killed_recovery_start" in stdout.getvalue()
    assert ["systemctl", "start", s2g.UNIT_NAME] in calls


def test_s2_guard_killed_and_active_alerts_no_start_exit3(tmp_path):
    state_dir, jpath = _s2_state(tmp_path, kill_reason="manual_stop")
    dest = tmp_path / "etc" / s2g.UNIT_NAME
    dest.parent.mkdir()
    dest.write_text(UNIT_BODY)
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        return 0, "active"

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest), run_fn=fake_run, stdout=stdout,
    )
    assert rc == 3
    assert "service_guard_killed_no_start" in stdout.getvalue()
    assert ["systemctl", "start", s2g.UNIT_NAME] not in calls


def test_s2_guard_missing_journal_reads_not_killed(tmp_path):
    state_dir = tmp_path / "s2state"
    state_dir.mkdir()
    (state_dir / s2g.UNIT_NAME).write_text(UNIT_BODY)
    dest = tmp_path / "etc" / s2g.UNIT_NAME
    dest.parent.mkdir()
    dest.write_text(UNIT_BODY)

    def fake_run(cmd):
        return 0, "active"

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir),
        journal_path=str(state_dir / "journal.sqlite3"),
        unit_dest=str(dest), run_fn=fake_run, stdout=stdout,
    )
    assert rc == 0
    assert stdout.getvalue() == ""


def _wd_state(tmp_path):
    state_dir = tmp_path / "wdstate"
    state_dir.mkdir()
    (state_dir / wdg.UNIT_NAME).write_text(UNIT_BODY)
    return state_dir


def test_watchdog_guard_in_place_and_active_is_silent_noop(tmp_path):
    state_dir = _wd_state(tmp_path)
    dest = tmp_path / "etc" / wdg.UNIT_NAME
    dest.parent.mkdir()
    dest.write_text(UNIT_BODY)
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        return 0, "active"

    stdout = io.StringIO()
    rc = wdg.ensure_service(state_dir=str(state_dir), unit_dest=str(dest), run_fn=fake_run, stdout=stdout)
    assert rc == 0
    assert stdout.getvalue() == ""
    assert calls == [["systemctl", "is-active", wdg.UNIT_NAME]]


def test_watchdog_guard_missing_unit_installed_and_started(tmp_path):
    state_dir = _wd_state(tmp_path)
    dest = tmp_path / "etc" / wdg.UNIT_NAME
    dest.parent.mkdir()
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 3, "inactive"
        return 0, ""

    stdout = io.StringIO()
    rc = wdg.ensure_service(state_dir=str(state_dir), unit_dest=str(dest), run_fn=fake_run, stdout=stdout)
    assert rc == 0
    assert dest.read_text() == UNIT_BODY
    verbs = [c[1] for c in calls]
    assert verbs == ["daemon-reload", "enable", "is-active", "start"]
    assert "watchdog_service_guard_restored" in stdout.getvalue()


# --- S2 stall-without-exit backstop (2026-12-31) ---


def _s2_state_with_status(tmp_path, *, status_age_s: float):
    state_dir, jpath = _s2_state(tmp_path)
    (state_dir / "runner_status.json").write_text(
        json.dumps({"ts": time.time() - status_age_s})
    )
    dest = tmp_path / "etc" / s2g.UNIT_NAME
    dest.parent.mkdir()
    dest.write_text(UNIT_BODY)
    return state_dir, jpath, dest


def _fake_run_with_service_age(calls: list, service_age_s: float):
    def fake_run(cmd):
        calls.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 0, "active"
        if cmd[:2] == ["systemctl", "show"]:
            start_us = int(
                (time.clock_gettime(time.CLOCK_MONOTONIC) - service_age_s) * 1_000_000
            )
            return 0, str(start_us)
        return 0, ""

    return fake_run


def test_s2_guard_stale_heartbeat_old_service_restarts(tmp_path, monkeypatch):
    # Bound shrunk for the test: CLOCK_MONOTONIC is seconds since boot, so
    # a 1000 s-old service is impossible on a freshly replaced VM.
    monkeypatch.setattr(s2g, "STALL_STATUS_BOUND_S", 60.0)
    state_dir, jpath, dest = _s2_state_with_status(tmp_path, status_age_s=1000.0)
    calls = []
    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest),
        run_fn=_fake_run_with_service_age(calls, service_age_s=120.0),
        stdout=stdout,
    )
    assert rc == 0
    assert ["systemctl", "restart", s2g.UNIT_NAME] in calls
    assert "service_guard_stall_restart" in stdout.getvalue()
    assert "stall_restart" in stdout.getvalue()


def test_s2_guard_stale_heartbeat_young_service_not_restarted(tmp_path, monkeypatch):
    monkeypatch.setattr(s2g, "STALL_STATUS_BOUND_S", 60.0)
    state_dir, jpath, dest = _s2_state_with_status(tmp_path, status_age_s=1000.0)
    calls = []
    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest),
        run_fn=_fake_run_with_service_age(calls, service_age_s=30.0),
        stdout=stdout,
    )
    assert rc == 0
    assert ["systemctl", "restart", s2g.UNIT_NAME] not in calls
    assert stdout.getvalue() == ""


def test_s2_guard_fresh_heartbeat_no_extra_systemctl_calls(tmp_path):
    state_dir, jpath, dest = _s2_state_with_status(tmp_path, status_age_s=10.0)
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        return 0, "active"

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest), run_fn=fake_run, stdout=stdout,
    )
    assert rc == 0
    assert stdout.getvalue() == ""
    assert calls == [["systemctl", "is-active", s2g.UNIT_NAME]]


def test_s2_guard_stale_heartbeat_unreadable_service_age_fails_safe(tmp_path):
    state_dir, jpath, dest = _s2_state_with_status(tmp_path, status_age_s=1000.0)
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 0, "active"
        if cmd[:2] == ["systemctl", "show"]:
            return 0, "not-a-number"
        return 0, ""

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest), run_fn=fake_run, stdout=stdout,
    )
    assert rc == 0
    assert ["systemctl", "restart", s2g.UNIT_NAME] not in calls
    assert stdout.getvalue() == ""


def test_s2_guard_stall_restart_client_timeout_is_not_a_crash(tmp_path, monkeypatch):
    """Regression (2026-12-31 00:55Z live): systemctl restart of the wedged
    runner outlasted the guard's 60 s client timeout and the guard died with
    a traceback before writing its health.log alert, even though systemd
    completed the restart. A client timeout must be recorded, not raised."""
    import subprocess as _sp

    monkeypatch.setattr(s2g, "STALL_STATUS_BOUND_S", 60.0)
    state_dir, jpath, dest = _s2_state_with_status(tmp_path, status_age_s=1000.0)
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 0, "active"
        if cmd[:2] == ["systemctl", "show"]:
            start_us = int(
                (time.clock_gettime(time.CLOCK_MONOTONIC) - 120.0) * 1_000_000
            )
            return 0, str(start_us)
        if cmd[:2] == ["systemctl", "restart"]:
            raise _sp.TimeoutExpired(cmd, 60)
        return 0, ""

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest), run_fn=fake_run, stdout=stdout,
    )
    assert rc == 0
    assert "service_guard_stall_restart" in stdout.getvalue()
    assert "stall_restart_requested" in stdout.getvalue()


# --- Deliberate pause (Luc's order, 2026-12-30) ---


def _write_pause_marker(state_dir, reason="test pause"):
    (state_dir / "pause.active").write_text(
        json.dumps({"reason": reason, "set_by": "test", "ts": 1.0})
    )


def _fake_run_inactive(calls: list):
    def fake_run(cmd):
        calls.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 1, "inactive"
        return 0, ""

    return fake_run


def test_s2_guard_paused_inactive_never_starts(tmp_path):
    state_dir, jpath, dest = _s2_state_with_status(tmp_path, status_age_s=10.0)
    _write_pause_marker(state_dir)
    calls = []
    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest), run_fn=_fake_run_inactive(calls), stdout=stdout,
    )
    assert rc == 0
    assert stdout.getvalue() == ""  # the pause stays quiet
    assert not any(c[:2] == ["systemctl", "start"] for c in calls)
    assert not any(c[:2] == ["systemctl", "restart"] for c in calls)


def test_s2_guard_paused_takes_precedence_over_kill_recovery_start(tmp_path):
    state_dir, jpath = _s2_state(tmp_path, kill_reason="manual_stop")
    dest = tmp_path / "etc" / s2g.UNIT_NAME
    dest.parent.mkdir()
    dest.write_text(UNIT_BODY)
    _write_pause_marker(state_dir)
    calls = []
    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest), run_fn=_fake_run_inactive(calls), stdout=stdout,
    )
    assert rc == 0  # NOT the killed path's exit 3
    assert not any(c[:2] == ["systemctl", "start"] for c in calls)


def test_s2_guard_paused_active_stale_no_restart_alerts(tmp_path, monkeypatch):
    monkeypatch.setattr(s2g, "STALL_STATUS_BOUND_S", 60.0)
    state_dir, jpath, dest = _s2_state_with_status(tmp_path, status_age_s=1000.0)
    _write_pause_marker(state_dir)
    calls = []
    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest),
        run_fn=_fake_run_with_service_age(calls, service_age_s=120.0),
        stdout=stdout,
    )
    assert rc == 0
    assert not any(c[:2] == ["systemctl", "restart"] for c in calls)
    assert not any(c[:2] == ["systemctl", "start"] for c in calls)
    assert "service_guard_paused_but_active" in stdout.getvalue()


def test_s2_guard_set_and_clear_pause_cli(tmp_path):
    state_dir, jpath = _s2_state(tmp_path)
    rc = s2g.main([
        "--state-dir", str(state_dir), "--journal", jpath,
        "--set-pause", "--reason", "cli test pause",
    ])
    assert rc == 0
    marker = state_dir / "pause.active"
    assert marker.exists()
    assert json.loads(marker.read_text())["reason"] == "cli test pause"
    rc = s2g.main([
        "--state-dir", str(state_dir), "--journal", jpath, "--clear-pause",
    ])
    assert rc == 0
    assert not marker.exists()


def test_read_pause_state_variants(tmp_path):
    from s2_config import read_pause_state

    assert read_pause_state(str(tmp_path)) is None
    (tmp_path / "pause.active").write_text(json.dumps({"reason": "r"}))
    assert read_pause_state(str(tmp_path)) == {"reason": "r"}
    (tmp_path / "pause.active").write_text("not json")
    assert read_pause_state(str(tmp_path)) == {}  # present but unreadable: still paused
