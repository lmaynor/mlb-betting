"""Tests for health_check.py (tmp dirs, monkeypatched wrappers; no procs/signals/network)."""

from __future__ import annotations

import io
import json
import os
import sqlite3
from datetime import datetime, timezone

import health_check as hc
from journal import Journal


def _make_journal(path: str, *, kill_reason: str | None = None) -> str:
    j = Journal(path)
    if kill_reason is not None:
        j.trip_kill(kill_reason, ts=1000.0)
    j.close()
    return path


def _read_samples(state_dir: str) -> list[dict]:
    conn = sqlite3.connect(os.path.join(state_dir, "availability.sqlite3"))
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM samples ORDER BY id").fetchall()]
    finally:
        conn.close()


def _read_windows(state_dir: str) -> list[dict]:
    conn = sqlite3.connect(os.path.join(state_dir, "availability.sqlite3"))
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM eligible_windows ORDER BY game_key").fetchall()]
    finally:
        conn.close()


def test_killed_journal_exits_3_no_restart(tmp_path):
    state_dir = tmp_path / "state"
    pkg_dir = tmp_path / "pkg"
    state_dir.mkdir()
    pkg_dir.mkdir()
    jpath = _make_journal(str(state_dir / "journal.sqlite3"), kill_reason="manual_stop")

    launched = []
    stdout = io.StringIO()
    rc = hc.run_check(
        state_dir=str(state_dir),
        package_dir=str(pkg_dir),
        journal_path=jpath,
        now_fn=lambda: 2000.0,
        cmdline_provider=lambda: {},
        launch_fn=lambda cmd, cwd: launched.append((cmd, cwd)),
        espn_fetcher=lambda _url: {"events": []},
        stdout=stdout,
    )
    assert rc == 3
    assert launched == []
    samples = _read_samples(str(state_dir))
    assert len(samples) == 1
    assert samples[0]["state"] == "killed"
    assert json.loads(samples[0]["detail_json"])["kill_reason"] == "manual_stop"
    assert "campaign_killed" in stdout.getvalue()
    log_lines = [json.loads(line) for line in (state_dir / "health.log").read_text().splitlines()]
    assert any(l["level"] == "alert" and l["event"] == "campaign_killed" for l in log_lines)


def test_find_runner_pids_filters_near_misses_and_self():
    my_pid = os.getpid()
    parent_pid = os.getppid()
    fake_procs = {
        my_pid: ["/home/hatch/workspace/.minutes-venv/bin/python", "runner.py", "--env", "production", "--arm"],
        parent_pid: ["/home/hatch/workspace/.minutes-venv/bin/python", "runner.py", "--env", "production", "--arm"],
        101: ["/opt/other-venv/bin/python", "novig_runner.py", "--env", "production", "--arm"],
        102: ["/opt/other-venv/bin/python", "runner.py", "--env", "production", "--arm"],
        103: ["/home/hatch/workspace/.minutes-venv/bin/python", "health_check.py", "--once"],
        104: ["/home/hatch/workspace/.minutes-venv/bin/python", "runner.py", "--env", "demo", "--arm"],
        105: ["/home/hatch/workspace/.minutes-venv/bin/python", "runner.py", "--env", "production"],
        106: ["/bin/bash", "-c", "cd /pkg && /home/hatch/workspace/.minutes-venv/bin/python runner.py --env production --arm"],
        200: ["/home/hatch/workspace/.minutes-venv/bin/python", "runner.py", "--env", "production", "--arm"],
    }
    assert hc.find_runner_pids(lambda: fake_procs) == [200]


def test_alive_and_fresh_heartbeat_exits_0_no_output(tmp_path):
    state_dir = tmp_path / "state"
    pkg_dir = tmp_path / "pkg"
    state_dir.mkdir()
    pkg_dir.mkdir()
    jpath = _make_journal(str(state_dir / "journal.sqlite3"))
    now = 5000.0
    (state_dir / "runner_status.json").write_text(json.dumps({
        "ts": now - 30.0,
        "env": "production",
        "mode": "armed",
        "pid": 4242,
        "ws_connects": 2,
        "decisions_total": 7,
        "killed": False,
        "kill_reason": None,
    }))

    launched = []
    stdout = io.StringIO()
    rc = hc.run_check(
        state_dir=str(state_dir),
        package_dir=str(pkg_dir),
        journal_path=jpath,
        now_fn=lambda: now,
        cmdline_provider=lambda: {
            4242: ["/home/hatch/workspace/.minutes-venv/bin/python", "runner.py", "--env", "production", "--arm"]
        },
        launch_fn=lambda cmd, cwd: launched.append((cmd, cwd)),
        espn_fetcher=lambda _url: {"events": []},
        stdout=stdout,
    )
    assert rc == 0
    assert launched == []
    assert stdout.getvalue() == ""
    assert not (state_dir / "health.log").exists()
    samples = _read_samples(str(state_dir))
    assert len(samples) == 1
    assert samples[0]["state"] == "armed_healthy"
    detail = json.loads(samples[0]["detail_json"])
    assert detail["pid"] == 4242
    assert detail["decisions_total"] == 7
    assert detail["ws_connects"] == 2


def test_absent_and_manifest_failed_exits_4_no_launch(tmp_path):
    state_dir = tmp_path / "state"
    pkg_dir = tmp_path / "pkg"
    state_dir.mkdir()
    pkg_dir.mkdir()
    jpath = _make_journal(str(state_dir / "journal.sqlite3"))

    launched = []
    stdout = io.StringIO()
    rc = hc.run_check(
        state_dir=str(state_dir),
        package_dir=str(pkg_dir),
        journal_path=jpath,
        now_fn=lambda: 6000.0,
        cmdline_provider=lambda: {},
        verify_manifest_fn=lambda _pkg: False,
        launch_fn=lambda cmd, cwd: launched.append((cmd, cwd)),
        espn_fetcher=lambda _url: {"events": []},
        stdout=stdout,
    )
    assert rc == 4
    assert launched == []
    samples = _read_samples(str(state_dir))
    assert samples[0]["state"] == "manifest_blocked"
    assert "manifest_failed_no_restart" in stdout.getvalue()


def test_absent_manifest_ok_restarts_ok(tmp_path):
    state_dir = tmp_path / "state"
    pkg_dir = tmp_path / "pkg"
    state_dir.mkdir()
    pkg_dir.mkdir()
    jpath = _make_journal(str(state_dir / "journal.sqlite3"))

    launched = []
    stdout = io.StringIO()
    rc = hc.run_check(
        state_dir=str(state_dir),
        package_dir=str(pkg_dir),
        journal_path=jpath,
        now_fn=lambda: 7000.0,
        cmdline_provider=lambda: {},
        verify_manifest_fn=lambda _pkg: True,
        launch_fn=lambda cmd, cwd: launched.append((cmd, cwd)),
        verify_restart_fn=lambda **_kw: (True, {"pid": 9001, "decisions_total": 0}),
        espn_fetcher=lambda _url: {"events": []},
        stdout=stdout,
    )
    assert rc == 0
    assert len(launched) == 1
    assert "runner.py --env production --arm" in launched[0][0][2]
    assert "setsid nohup" in launched[0][0][2]
    samples = _read_samples(str(state_dir))
    assert samples[0]["state"] == "restarted_ok"
    detail = json.loads(samples[0]["detail_json"])
    assert detail["pid"] == 9001
    assert detail["reason"] == "absent"
    assert "runner_restarted" in stdout.getvalue()


def test_parse_espn_eligible_windows_and_refresh_failure(tmp_path):
    tip_iso = "2026-12-24T00:30:00Z"
    tip_ts = datetime.fromisoformat(tip_iso.replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()
    payload = {
        "events": [
            {
                "date": tip_iso,
                "competitions": [
                    {
                        "competitors": [
                            {"homeAway": "home", "team": {"abbreviation": "LAL"}},
                            {"homeAway": "away", "team": {"abbreviation": "NYK"}},
                        ]
                    }
                ],
            },
            {"date": "bad-date", "competitions": []},
        ]
    }
    windows = hc.parse_espn_eligible_windows(payload)
    assert len(windows) == 1
    day_et, game_key, ws, we = windows[0]
    # 2026-12-24T00:30:00Z is 2026-12-23 19:30 EST -> ET slate date 2026-12-23
    assert day_et == "2026-12-23"
    assert game_key == "nba:2026-12-23:NYK@LAL"
    assert ws == tip_ts - 3600.0
    assert we == tip_ts - 600.0

    # Refresh persists windows, then fetch failure keeps existing rows and logs warning.
    state_dir = tmp_path / "state"
    avail = hc.AvailabilityStore(str(state_dir / "availability.sqlite3"))
    try:
        n = hc.refresh_eligible_windows(avail, tip_ts, fetcher=lambda _url: payload)
        assert n == 2  # today + tomorrow calls both returned the same event (upserted)
        logs = []

        def _boom(_url):
            raise RuntimeError("espn down")

        hc.refresh_eligible_windows(
            avail, tip_ts, fetcher=_boom, log_fn=lambda lvl, ev, **kw: logs.append((lvl, ev, kw))
        )
        assert len(logs) == 2
        assert all(l[0] == "warning" and l[1] == "espn_scoreboard_failed" for l in logs)
    finally:
        avail.close()
    assert len(_read_windows(str(state_dir))) == 1


def test_default_verify_restart_matching_pid_succeeds(tmp_path):
    now = [1000.0]

    def clock():
        return now[0]

    def sleep(dt):
        now[0] += dt

    status_path = tmp_path / "runner_status.json"
    status_path.write_text(json.dumps({
        "ts": now[0],
        "env": "production",
        "mode": "armed",
        "pid": 9001,
        "killed": False,
    }))
    fake_procs = {
        9001: ["/home/hatch/workspace/.minutes-venv/bin/python", "runner.py", "--env", "production", "--arm"],
    }
    assert hc.RESTART_VERIFY_TIMEOUT_SEC == 150.0
    ok, facts = hc.default_verify_restart(
        journal_path=str(tmp_path / "journal.sqlite3"),
        status_path=str(status_path),
        prev_decisions=3,
        cmdline_provider=lambda: fake_procs,
        timeout_sec=2.0,
        decision_gap_sec=0.0,
        clock_fn=clock,
        sleep_fn=sleep,
        count_decisions_fn=lambda _p: 3,
    )
    assert ok is True
    assert facts["pid"] == 9001
    assert facts["pids"] == [9001]


def test_default_verify_restart_mismatched_pid_fails(tmp_path):
    now = [1000.0]

    def clock():
        return now[0]

    def sleep(dt):
        now[0] += dt

    status_path = tmp_path / "runner_status.json"
    status_path.write_text(json.dumps({
        "ts": now[0],
        "env": "production",
        "mode": "armed",
        "pid": 4242,
        "killed": False,
    }))
    fake_procs = {
        9001: ["/home/hatch/workspace/.minutes-venv/bin/python", "runner.py", "--env", "production", "--arm"],
    }
    ok, facts = hc.default_verify_restart(
        journal_path=str(tmp_path / "journal.sqlite3"),
        status_path=str(status_path),
        prev_decisions=3,
        cmdline_provider=lambda: fake_procs,
        timeout_sec=2.0,
        decision_gap_sec=0.0,
        clock_fn=clock,
        sleep_fn=sleep,
        count_decisions_fn=lambda _p: 3,
    )
    assert ok is False
    assert facts["pids"] == [9001]
    assert facts["hb_fresh"] is True
    assert facts["hb_pid"] == 4242
    assert facts["mode"] == "armed"
    assert facts["killed"] is False
    assert now[0] > 1002.0


def test_monitor_only_absent_alerts_no_launch(tmp_path):
    state_dir = tmp_path / "state"
    pkg_dir = tmp_path / "pkg"
    state_dir.mkdir()
    pkg_dir.mkdir()
    jpath = _make_journal(str(state_dir / "journal.sqlite3"))

    launched = []
    terminated = []
    stdout = io.StringIO()
    rc = hc.run_check(
        state_dir=str(state_dir),
        package_dir=str(pkg_dir),
        journal_path=jpath,
        now_fn=lambda: 8000.0,
        cmdline_provider=lambda: {},
        verify_manifest_fn=lambda _pkg: True,
        launch_fn=lambda cmd, cwd: launched.append((cmd, cwd)),
        terminate_fn=lambda pid: terminated.append(pid),
        espn_fetcher=lambda _url: {"events": []},
        stdout=stdout,
        monitor_only=True,
    )
    assert rc == 0
    assert launched == []
    assert terminated == []
    samples = _read_samples(str(state_dir))
    assert samples[0]["state"] == "absent_down"
    assert "runner_absent_monitor" in stdout.getvalue()


def test_monitor_only_hung_alerts_no_terminate_no_launch(tmp_path):
    state_dir = tmp_path / "state"
    pkg_dir = tmp_path / "pkg"
    state_dir.mkdir()
    pkg_dir.mkdir()
    jpath = _make_journal(str(state_dir / "journal.sqlite3"))
    now = 9000.0
    (state_dir / "runner_status.json").write_text(json.dumps({
        "ts": now - 3600.0,
        "env": "production",
        "mode": "armed",
        "pid": 4242,
        "ws_connects": 1,
        "decisions_total": 3,
        "killed": False,
        "kill_reason": None,
    }))

    launched = []
    terminated = []
    stdout = io.StringIO()
    rc = hc.run_check(
        state_dir=str(state_dir),
        package_dir=str(pkg_dir),
        journal_path=jpath,
        now_fn=lambda: now,
        cmdline_provider=lambda: {
            4242: ["/home/hatch/workspace/.minutes-venv/bin/python", "runner.py", "--env", "production", "--arm"]
        },
        verify_manifest_fn=lambda _pkg: True,
        launch_fn=lambda cmd, cwd: launched.append((cmd, cwd)),
        terminate_fn=lambda pid: terminated.append(pid),
        espn_fetcher=lambda _url: {"events": []},
        stdout=stdout,
        monitor_only=True,
    )
    assert rc == 0
    assert launched == []
    assert terminated == []
    samples = _read_samples(str(state_dir))
    assert samples[0]["state"] == "hung_down"
    assert "runner_hung_monitor" in stdout.getvalue()
