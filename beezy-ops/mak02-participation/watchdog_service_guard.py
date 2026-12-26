"""
watchdog_service_guard.py -- keep the ttl-watchdog systemd service installed
and active; never touch the watchdog process itself.

Why this exists: the independent TTL cancellation watchdog's permanent home is
the systemd unit `ttl-watchdog` (installed at
/etc/systemd/system/ttl-watchdog.service, canonical copy in the watchdog state
dir ~/workspace/beezy/ttl-watchdog/). systemd owns restarting the watchdog
process (Restart=on-failure). But /etc does not survive a VM replacement on
this runtime -- proven 2026-12-24 15:50Z -- so this guard, run by the
ttl-watchdog-guard cron, is the restore path:

  * Unit file missing or drifted from the canonical copy -> install it,
    daemon-reload, enable. Alert line emitted.
  * Service not active -> start it. Alert line emitted.
  * Everything in place -> silent, exit 0.

The watchdog has no campaign kill switch: cancelling stale quotes past their
TTL is safe for every arm state, including a killed arm (a killed arm's
resting quotes are exactly what must not be left live). The guard NEVER
launches, terminates, or signals the watchdog process; only systemd does.
Actions are appended to the watchdog state dir health.log.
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

UNIT_NAME = "ttl-watchdog.service"
DEFAULT_STATE_DIR = os.path.expanduser("~/workspace/beezy/ttl-watchdog")
DEFAULT_UNIT_DEST = os.path.join("/etc/systemd/system", UNIT_NAME)


def _default_run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def ensure_service(
    *,
    state_dir: str,
    unit_dest: str = DEFAULT_UNIT_DEST,
    run_fn=_default_run,
    stdout=None,
) -> int:
    """One guard cycle. Returns 0 (in place or restored)."""
    out = sys.stdout if stdout is None else stdout
    state_dir = os.path.abspath(os.path.expanduser(state_dir))
    health_log_path = os.path.join(state_dir, "health.log")
    canonical = os.path.join(state_dir, UNIT_NAME)

    def _alert(event: str, **fields) -> None:
        rec = hc.append_health_log(health_log_path, "alert", event, **fields)
        out.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
        out.flush()

    actions: list[str] = []

    # 1. Unit installed and identical to the canonical copy?
    installed = False
    if os.path.exists(unit_dest) and os.path.exists(canonical):
        with open(unit_dest, "rb") as a, open(canonical, "rb") as b:
            installed = a.read() == b.read()
    if not installed:
        shutil.copyfile(canonical, unit_dest)
        run_fn(["systemctl", "daemon-reload"])
        run_fn(["systemctl", "enable", UNIT_NAME])
        actions.append("unit_installed")

    # 2. Service active?
    rc, output = run_fn(["systemctl", "is-active", UNIT_NAME])
    if rc != 0 or output.strip() != "active":
        rc2, _ = run_fn(["systemctl", "start", UNIT_NAME])
        actions.append("service_started" if rc2 == 0 else "service_start_failed")

    if actions:
        _alert("watchdog_service_guard_restored", actions=actions)
    return 0


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Restore/verify the ttl-watchdog systemd service.")
    p.add_argument("--state-dir", default=DEFAULT_STATE_DIR)
    p.add_argument("--unit-dest", default=DEFAULT_UNIT_DEST)
    p.add_argument("--ensure", action="store_true", help="Run one guard cycle.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    state_dir = os.path.abspath(os.path.expanduser(args.state_dir))
    return ensure_service(state_dir=state_dir, unit_dest=args.unit_dest)


if __name__ == "__main__":
    raise SystemExit(main())
