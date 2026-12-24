"""Tests for service_guard.py (tmp dirs, fake systemctl; no real systemd)."""

from __future__ import annotations

import io
import os

import service_guard as sg
from journal import Journal

UNIT_BODY = "[Unit]\nDescription=test\n"


def _make_journal(path: str, *, kill_reason: str | None = None) -> str:
    j = Journal(path)
    if kill_reason is not None:
        j.trip_kill(kill_reason, ts=1000.0)
    j.close()
    return path


def _state(tmp_path, *, kill_reason=None):
    state_dir = tmp_path / "state"
    state_dir.mkdir()
    (state_dir / sg.UNIT_NAME).write_text(UNIT_BODY)
    jpath = _make_journal(str(state_dir / "journal.sqlite3"), kill_reason=kill_reason)
    return state_dir, jpath


def test_in_place_and_active_is_silent_noop(tmp_path):
    state_dir, jpath = _state(tmp_path)
    dest = tmp_path / "etc" / sg.UNIT_NAME
    dest.parent.mkdir()
    dest.write_text(UNIT_BODY)
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        return 0, "active"

    stdout = io.StringIO()
    rc = sg.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest), run_fn=fake_run, stdout=stdout,
    )
    assert rc == 0
    assert stdout.getvalue() == ""
    assert calls == [["systemctl", "is-active", sg.UNIT_NAME]]


def test_missing_unit_is_installed_and_service_started(tmp_path):
    state_dir, jpath = _state(tmp_path)
    dest = tmp_path / "etc" / sg.UNIT_NAME
    dest.parent.mkdir()
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 3, "inactive"
        return 0, ""

    stdout = io.StringIO()
    rc = sg.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest), run_fn=fake_run, stdout=stdout,
    )
    assert rc == 0
    assert dest.read_text() == UNIT_BODY
    verbs = [c[1] for c in calls]
    assert verbs == ["daemon-reload", "enable", "is-active", "start"]
    assert "service_guard_restored" in stdout.getvalue()


def test_killed_campaign_installs_and_starts_nothing(tmp_path):
    state_dir, jpath = _state(tmp_path, kill_reason="manual_stop")
    dest = tmp_path / "etc" / sg.UNIT_NAME
    dest.parent.mkdir()
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        return 0, "active"

    stdout = io.StringIO()
    rc = sg.ensure_service(
        state_dir=str(state_dir), journal_path=jpath,
        unit_dest=str(dest), run_fn=fake_run, stdout=stdout,
    )
    assert rc == 3
    assert calls == []
    assert not dest.exists()
    assert "service_guard_killed_no_start" in stdout.getvalue()
    assert os.path.exists(state_dir / "health.log")
