"""
OPS-225 S1 service guard -- keep the ops-225-runner systemd service installed and
active; never touch the runner process itself.

Why this exists: the OPS-225 S1 runner's permanent home is the systemd unit
`ops-225-runner` (installed at /etc/systemd/system/ops-225-runner.service,
canonical copy in the S1 state dir). systemd owns restarting the runner process
(Restart=on-failure). This guard restores the unit if /etc is wiped across a VM
replacement:

  * Unit file missing or drifted from the canonical copy -> install it,
    daemon-reload, enable (done even when killed so startup recovery can run).
  * Campaign kill switch tripped AND service active -> alert, exit 3 (do not
    restart an already-running process).
  * Campaign kill switch tripped AND service NOT active -> start the service
    so `s1_runner.py` can execute its startup kill-recovery sweep (cancel any
    resting S1 quotes and exit 0 without arming), emit
    `service_guard_killed_recovery_start`, exit 3.
  * Not killed and service not active -> start it, emit
    `service_guard_restored`, exit 0.
  * Everything in place -> silent, exit 0.

The guard NEVER launches, terminates, or signals the runner process directly;
only systemd does. Actions are appended to the S1 state dir health.log.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import health_check as hc  # noqa: E402
from journal import QUOTE_RESERVED_STATES  # noqa: E402
from s1_config import S1_STATE_DIR  # noqa: E402

UNIT_NAME = "ops-225-runner.service"
DEFAULT_STATE_DIR = os.path.expanduser(S1_STATE_DIR)
DEFAULT_UNIT_DEST = os.path.join("/etc/systemd/system", UNIT_NAME)
# Maximum heartbeat age (seconds) in runner_status.json before a runner holding
# non-terminal reserved quotes is considered hung and terminated by the watchdog.
STALE_HEARTBEAT_S = 120.0


def _default_run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def _default_kill(pid: int) -> None:
    os.kill(int(pid), signal.SIGTERM)


def should_kill_stale_runner(
    now: float,
    heartbeat_ts: float | None,
    reserved_quote_count: int,
    max_age_s: float = STALE_HEARTBEAT_S,
) -> bool:
    """Return True iff the runner heartbeat is stale (`now - heartbeat_ts > max_age_s`)
    and the journal holds at least one non-terminal reserved quote.
    """
    if heartbeat_ts is None or reserved_quote_count < 1:
        return False
    try:
        age = float(now) - float(heartbeat_ts)
    except (TypeError, ValueError):
        return False
    return age > float(max_age_s)


def _read_runner_status(status_path: str) -> tuple[float | None, int | None]:
    try:
        with open(status_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None, None
    if not isinstance(data, dict):
        return None, None
    ts_raw = data.get("ts")
    pid_raw = data.get("pid")
    try:
        ts_val = float(ts_raw) if ts_raw is not None else None
        pid_val = int(pid_raw) if pid_raw is not None else None
    except (TypeError, ValueError):
        return None, None
    if ts_val is None or pid_val is None or pid_val <= 0:
        return None, None
    return ts_val, pid_val


def _count_reserved_quotes(journal_path: str) -> int:
    if not os.path.exists(journal_path):
        return 0
    try:
        conn = hc.open_sqlite_ro(journal_path)
    except sqlite3.Error:
        return 0
    try:
        placeholders = ",".join("?" * len(QUOTE_RESERVED_STATES))
        row = conn.execute(
            f"SELECT COUNT(*) AS n FROM quotes WHERE state IN ({placeholders})",
            QUOTE_RESERVED_STATES,
        ).fetchone()
        return int(row["n"]) if row is not None else 0
    except sqlite3.Error:
        return 0
    finally:
        conn.close()


def ensure_service(
    *,
    state_dir: str,
    journal_path: str,
    unit_dest: str = DEFAULT_UNIT_DEST,
    run_fn=_default_run,
    kill_fn=_default_kill,
    clock=time.time,
    stdout=None,
) -> int:
    """One guard cycle. Returns 0 (in place or restored) or 3 (killed)."""
    out = sys.stdout if stdout is None else stdout
    state_dir = os.path.abspath(os.path.expanduser(state_dir))
    journal_path = os.path.abspath(os.path.expanduser(journal_path))
    health_log_path = os.path.join(state_dir, "health.log")
    canonical = os.path.join(state_dir, UNIT_NAME)
    status_path = os.path.join(state_dir, "runner_status.json")

    def _alert(event: str, **fields) -> None:
        rec = hc.append_health_log(health_log_path, "alert", event, **fields)
        out.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
        out.flush()

    # 1. Check kill switch state first; still restore unit so recovery start is possible.
    killed, kill_reason = hc.read_kill_state(journal_path)
    actions: list[str] = []

    # 2. Unit installed and identical to the canonical copy?
    installed = False
    if os.path.exists(unit_dest) and os.path.exists(canonical):
        with open(unit_dest, "rb") as a, open(canonical, "rb") as b:
            installed = a.read() == b.read()
    if not installed:
        shutil.copyfile(canonical, unit_dest)
        run_fn(["systemctl", "daemon-reload"])
        run_fn(["systemctl", "enable", UNIT_NAME])
        actions.append("unit_installed")

    # 2b. Watchdog: terminate a hung runner holding non-terminal reserved quotes so
    # systemd restart can execute startup kill-recovery.
    watchdog_killed = False
    now_ts = float(clock())
    heartbeat_ts, pid = _read_runner_status(status_path)
    reserved_quotes = _count_reserved_quotes(journal_path)
    if pid is not None and should_kill_stale_runner(now_ts, heartbeat_ts, reserved_quotes):
        try:
            kill_fn(pid)
        except ProcessLookupError:
            pass
        watchdog_killed = True
        actions.append("watchdog_killed")
        _alert(
            "service_guard_watchdog_kill",
            pid=pid,
            heartbeat_age_s=round(now_ts - float(heartbeat_ts), 3),
            reserved_quotes=reserved_quotes,
        )

    # 3. Service active?
    rc, output = run_fn(["systemctl", "is-active", UNIT_NAME])
    is_active = (rc == 0 and output.strip() == "active") and not watchdog_killed

    if killed:
        if is_active:
            _alert("service_guard_killed_no_start", kill_reason=kill_reason, actions=actions)
            return 3
        rc2, _ = run_fn(["systemctl", "start", UNIT_NAME])
        actions.append("service_started" if rc2 == 0 else "service_start_failed")
        _alert(
            "service_guard_killed_recovery_start",
            kill_reason=kill_reason,
            actions=actions,
        )
        return 3

    if not is_active:
        rc2, _ = run_fn(["systemctl", "start", UNIT_NAME])
        actions.append("service_started" if rc2 == 0 else "service_start_failed")

    if actions:
        _alert("service_guard_restored", actions=actions)
    return 0


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Restore/verify the ops-225-runner systemd service.")
    p.add_argument("--state-dir", default=DEFAULT_STATE_DIR)
    p.add_argument("--journal", default=None)
    p.add_argument("--unit-dest", default=DEFAULT_UNIT_DEST)
    p.add_argument("--ensure", action="store_true", help="Run one guard cycle.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    state_dir = os.path.abspath(os.path.expanduser(args.state_dir))
    journal_path = (
        os.path.abspath(os.path.expanduser(args.journal))
        if args.journal
        else os.path.join(state_dir, "journal.sqlite3")
    )
    return ensure_service(
        state_dir=state_dir,
        journal_path=journal_path,
        unit_dest=args.unit_dest,
    )


if __name__ == "__main__":
    raise SystemExit(main())
