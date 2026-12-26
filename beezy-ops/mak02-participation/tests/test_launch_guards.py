"""Tests for the launch-day service guards (tmp dirs, fake systemctl).

Covers s2_service_guard.py (OPS-226 runner) and watchdog_service_guard.py
(ttl-watchdog), installed 2026-12-26 under Luc's S2 launch decision.
"""

from __future__ import annotations

import io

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
