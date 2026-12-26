"""
OPS-226 S2 service guard -- keep the ops-226-runner systemd service installed
and active; never touch the runner process itself.

Why this exists: the OPS-226 S2 runner's permanent home is the systemd unit
`ops-226-runner` (installed at /etc/systemd/system/ops-226-runner.service,
canonical copy in the S2 state dir). systemd owns restarting the runner
process (Restart=on-failure). This guard restores the unit if /etc is wiped
across a VM replacement:

  * Unit file missing or drifted from the canonical copy -> install it,
    daemon-reload, enable (done even when killed so startup recovery can run).
  * Campaign kill switch tripped AND service active -> alert, exit 3 (do not
    restart an already-running process).
  * Campaign kill switch tripped AND service NOT active -> start the service
    so `s2_runner.py` can execute its startup kill-recovery sweep (cancel any
    resting S2 quotes and exit 0 without arming), emit
    `service_guard_killed_recovery_start`, exit 3.
  * Not killed and service not active -> start it, emit
    `service_guard_restored`, exit 0.
  * Everything in place -> silent, exit 0.

The guard NEVER launches, terminates, or signals the runner process directly;
only systemd does. Stale-quote liability while the runner is down or hung is
covered by the independent TTL watchdog (ttl-watchdog service), not by this
guard. Actions are appended to the S2 state dir health.log.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import health_check as hc  # noqa: E402
from s2_config import S2_STATE_DIR  # noqa: E402

UNIT_NAME = "ops-226-runner.service"
DEFAULT_STATE_DIR = os.path.expanduser(S2_STATE_DIR)
DEFAULT_UNIT_DEST = os.path.join("/etc/systemd/system", UNIT_NAME)


def _default_run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def ensure_service(
    *,
    state_dir: str,
    journal_path: str,
    unit_dest: str = DEFAULT_UNIT_DEST,
    run_fn=_default_run,
    stdout=None,
) -> int:
    """One guard cycle. Returns 0 (in place or restored) or 3 (killed)."""
    out = sys.stdout if stdout is None else stdout
    state_dir = os.path.abspath(os.path.expanduser(state_dir))
    journal_path = os.path.abspath(os.path.expanduser(journal_path))
    health_log_path = os.path.join(state_dir, "health.log")
    canonical = os.path.join(state_dir, UNIT_NAME)

    def _alert(event: str, **fields) -> None:
        rec = hc.append_health_log(health_log_path, "alert", event, **fields)
        out.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
        out.flush()

    # 1. Check kill switch state first; still restore unit so recovery start is possible.
    # A missing journal (pre-first-launch) reads as not killed.
    try:
        killed, kill_reason = hc.read_kill_state(journal_path)
    except Exception:  # noqa: BLE001
        killed, kill_reason = False, None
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

    # 3. Service active?
    rc, output = run_fn(["systemctl", "is-active", UNIT_NAME])
    is_active = rc == 0 and output.strip() == "active"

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
    p = argparse.ArgumentParser(description="Restore/verify the ops-226-runner systemd service.")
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
