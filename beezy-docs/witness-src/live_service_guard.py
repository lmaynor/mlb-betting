#!/usr/bin/env python3
"""
bestbook-witness-rs/live_service_guard.py -- keep the
ops-232-witness systemd service installed and active; never touch
the witness processes themselves.

Modeled on soak_service_guard.py (and, through it, the OPS-223
mak02 service guard). systemd owns restarting the live supervisor
(Restart=always in the unit). But /etc does not survive a VM
replacement on this runtime -- proven 2026-12-24 15:50Z, when a
replacement wiped runtime-created units while the home directory
survived. This guard is the restore path, run by the
ops-232-witness-guard cron every 5 minutes:

  * Unit file missing or drifted from the canonical copy (kept in
    this project dir) -> install it, daemon-reload, enable. Alert.
  * Service not active -> start it. Alert.
  * Everything in place -> silent, exit 0.

The guard NEVER launches, terminates, or signals the witness
follower; only systemd and live_supervisor.sh do. Actions are
appended to live/guard.log and alert lines are printed to stdout.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
UNIT_NAME = "ops-232-witness.service"
CANONICAL = os.path.join(HERE, UNIT_NAME)
UNIT_DEST = os.path.join("/etc/systemd/system", UNIT_NAME)
GUARD_LOG = os.path.join(HERE, "live", "guard.log")


def _run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def _alert(event: str, **fields) -> None:
    rec = {
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "event": event,
        **fields,
    }
    os.makedirs(os.path.dirname(GUARD_LOG), exist_ok=True)
    with open(GUARD_LOG, "a") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")
    print(json.dumps(rec, sort_keys=True))
    sys.stdout.flush()


def ensure() -> int:
    actions: list[str] = []

    # 1. Unit installed and identical to the canonical copy?
    installed = False
    if os.path.exists(UNIT_DEST):
        with open(UNIT_DEST, "rb") as fh:
            dest_bytes = fh.read()
        with open(CANONICAL, "rb") as fh:
            canon_bytes = fh.read()
        installed = dest_bytes == canon_bytes
    if not installed:
        shutil.copyfile(CANONICAL, UNIT_DEST)
        _run(["systemctl", "daemon-reload"])
        _run(["systemctl", "enable", UNIT_NAME])
        actions.append("unit_installed")

    # 2. Service active?
    rc, out = _run(["systemctl", "is-active", UNIT_NAME])
    if rc != 0 or out.strip() != "active":
        rc2, out2 = _run(["systemctl", "start", UNIT_NAME])
        actions.append("service_started" if rc2 == 0 else "service_start_failed")
        if rc2 != 0:
            _alert("live_guard_start_failed", detail=out2.strip()[-500:])
            return 1

    if actions:
        _alert("live_guard_restored", actions=actions)
    return 0


if __name__ == "__main__":
    if "--ensure" not in sys.argv:
        print("usage: live_service_guard.py --ensure", file=sys.stderr)
        sys.exit(2)
    sys.exit(ensure())
