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
  * Deliberate pause marker present (`pause.active` in the state dir;
    Luc's order, 2026-12-30) -> never start or restart the service: the
    arm is intentionally down and no automatic path may resurrect it.
    Takes precedence over every start path below, including the
    kill-recovery start. If the service is somehow active, emit
    `service_guard_paused_but_active` (a transient state: the runner's
    own startup pause check exits 0 without arming). Otherwise silent,
    exit 0. The unit install above still runs while paused, so a VM
    replacement during the pause does not lose the unit.
  * Campaign kill switch tripped AND service active -> alert, exit 3 (do not
    restart an already-running process).
  * Campaign kill switch tripped AND service NOT active -> start the service
    so `s2_runner.py` can execute its startup kill-recovery sweep (cancel any
    resting S2 quotes and exit 0 without arming), emit
    `service_guard_killed_recovery_start`, exit 3.
  * Not killed and service not active -> start it, emit
    `service_guard_restored`, exit 0.
  * Not killed, service active, but the runner's status heartbeat
    (runner_status.json ts) is stale past STALL_STATUS_BOUND_S AND this
    service instance is older than the same bound -> the runner is wedged
    with every output frozen while systemd sees a live process (traced
    2026-12-31 00:30:25Z), so ask systemd to restart it and emit
    `service_guard_stall_restart`, exit 0. This is the external backstop
    for the runner's in-process _LivenessWatchdog; the service-age
    requirement rules out restarting a still-starting runner, and any
    unreadable input fails safe (no restart).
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
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import health_check as hc  # noqa: E402
from s2_config import PAUSE_MARKER_NAME, S2_STATE_DIR, read_pause_state  # noqa: E402

UNIT_NAME = "ops-226-runner.service"
CORE_UNIT_NAME = "ops-226-core.service"
INTAKE_MODE_FILENAME = "intake_mode"
MODE_PYTHON_DIRECT = "python_direct"
MODE_RUST_UDS = "rust_uds"
DEFAULT_STATE_DIR = os.path.expanduser(S2_STATE_DIR)
DEFAULT_UNIT_DEST = os.path.join("/etc/systemd/system", UNIT_NAME)

# Stall-without-exit backstop bound (2026-12-31). A healthy runner rewrites
# runner_status.json every 15 s, so a heartbeat older than 600 s means the
# loop has been frozen for 40 missed writes; requiring the service instance
# itself to be older than 600 s rules out a runner still in startup.
STALL_STATUS_BOUND_S = 600.0


def _status_ts_age_s(state_dir: str) -> float | None:
    """Age in seconds of runner_status.json's ts, or None if unreadable."""
    try:
        with open(os.path.join(state_dir, "runner_status.json")) as f:
            ts = float(json.load(f)["ts"])
    except Exception:  # noqa: BLE001
        return None
    return time.time() - ts


def read_intake_mode(state_dir: str) -> str:
    """Return `'rust_uds'` iff `<state_dir>/intake_mode` strips to `'rust_uds'`.

    Every other case (missing, unreadable, other content) returns `'python_direct'`,
    failing safe to the incumbent Python runner.
    """
    path = os.path.join(os.path.abspath(os.path.expanduser(state_dir)), INTAKE_MODE_FILENAME)
    try:
        with open(path, encoding="utf-8") as fh:
            raw = fh.read().strip()
    except OSError:
        return MODE_PYTHON_DIRECT
    return MODE_RUST_UDS if raw == MODE_RUST_UDS else MODE_PYTHON_DIRECT


def _service_age_s(run_fn, unit_name: str = UNIT_NAME) -> float | None:
    """Seconds since the service's main process started, or None if unknown."""
    rc, output = run_fn(
        [
            "systemctl",
            "show",
            unit_name,
            "--property=ExecMainStartTimestampMonotonic",
            "--value",
        ]
    )
    if rc != 0:
        return None
    try:
        start_mono_us = int(str(output).strip())
    except (TypeError, ValueError):
        return None
    if start_mono_us <= 0:
        return None
    return time.clock_gettime(time.CLOCK_MONOTONIC) - start_mono_us / 1_000_000.0


def _default_run(cmd: list[str]) -> tuple[int, str]:
    # 300 s, not 60: `systemctl restart` of a wedged runner waits out the
    # unit's TimeoutStopSec (120 s) before SIGKILL, so a 60 s client
    # timeout fires mid-restart (traced live 2026-12-31 00:55Z: the guard
    # crashed with TimeoutExpired and its health.log alert was lost,
    # though systemd completed the restart). A timeout that still expires
    # returns rc 124 instead of raising, so the guard records the outcome
    # rather than dying with a traceback.
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return 124, "timeout after 300s"
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def ensure_service(
    *,
    state_dir: str,
    journal_path: str,
    unit_dest: str | None = None,
    unit_name: str | None = None,
    canonical_unit: str | None = None,
    run_fn=_default_run,
    stdout=None,
) -> int:
    """One guard cycle. Returns 0 (in place or restored) or 3 (killed)."""
    out = sys.stdout if stdout is None else stdout
    state_dir = os.path.abspath(os.path.expanduser(state_dir))
    journal_path = os.path.abspath(os.path.expanduser(journal_path))
    health_log_path = os.path.join(state_dir, "health.log")

    if unit_name is None:
        mode = read_intake_mode(state_dir)
        if mode == MODE_RUST_UDS:
            selected_unit = CORE_UNIT_NAME
            state_canonical = os.path.join(state_dir, CORE_UNIT_NAME)
            default_canonical = (
                state_canonical
                if os.path.exists(state_canonical)
                else os.path.join(HERE, "shadow_tools", CORE_UNIT_NAME)
            )
        else:
            selected_unit = UNIT_NAME
            default_canonical = os.path.join(state_dir, UNIT_NAME)
    else:
        selected_unit = unit_name
        default_canonical = os.path.join(state_dir, selected_unit)

    other_unit = UNIT_NAME if selected_unit == CORE_UNIT_NAME else CORE_UNIT_NAME
    canonical = canonical_unit if canonical_unit is not None else default_canonical
    resolved_unit_dest = (
        unit_dest
        if unit_dest is not None
        else os.path.join("/etc/systemd/system", selected_unit)
    )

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
    if os.path.exists(resolved_unit_dest) and os.path.exists(canonical):
        with open(resolved_unit_dest, "rb") as a, open(canonical, "rb") as b:
            installed = a.read() == b.read()
    if not installed:
        shutil.copyfile(canonical, resolved_unit_dest)
        run_fn(["systemctl", "daemon-reload"])
        run_fn(["systemctl", "enable", selected_unit])
        actions.append("unit_installed")

    # 3. Service active?
    rc, output = run_fn(["systemctl", "is-active", selected_unit])
    is_active = rc == 0 and output.strip() == "active"

    # 3b. Deliberate pause: while the marker exists, no start path below
    # may run (not the normal restore, not the kill-recovery start, not
    # the stall restart). The unit install in step 2 has already run, so
    # the unit survives a VM replacement during the pause; only process
    # starts are suppressed.
    pause_state = read_pause_state(state_dir)
    if pause_state is not None:
        if is_active:
            _alert(
                "service_guard_paused_but_active",
                pause_reason=pause_state.get("reason"),
                actions=actions,
            )
        elif actions:
            # Unit restored while paused: keep the forensic record in
            # health.log without a stdout alert line, so the pause stays
            # quiet on the hook/cron alert paths.
            hc.append_health_log(
                health_log_path,
                "info",
                "service_guard_paused_unit_restored",
                actions=actions,
            )
        return 0

    # 3c. Cross-unit cutover stop: never let both python_direct and rust_uds run together.
    # In python_direct with no intake_mode file and no installed core unit, skip checking
    # ops-226-core so the legacy systemctl call sequence remains untouched.
    check_other = (selected_unit == CORE_UNIT_NAME) or (
        os.path.exists(os.path.join(state_dir, INTAKE_MODE_FILENAME))
        or os.path.exists(os.path.join(os.path.dirname(resolved_unit_dest), CORE_UNIT_NAME))
    )
    if check_other:
        rc_other, out_other = run_fn(["systemctl", "is-active", other_unit])
        if rc_other == 0 and out_other.strip() == "active":
            run_fn(["systemctl", "stop", other_unit])
            actions.append(
                "python_unit_stopped"
                if selected_unit == CORE_UNIT_NAME
                else "core_unit_stopped"
            )

    if killed:
        if is_active:
            _alert("service_guard_killed_no_start", kill_reason=kill_reason, actions=actions)
            return 3
        rc2, _ = run_fn(["systemctl", "start", selected_unit])
        actions.append("service_started" if rc2 == 0 else "service_start_failed")
        _alert(
            "service_guard_killed_recovery_start",
            kill_reason=kill_reason,
            actions=actions,
        )
        return 3

    if not is_active:
        rc2, _ = run_fn(["systemctl", "start", selected_unit])
        actions.append("service_started" if rc2 == 0 else "service_start_failed")

    if is_active:
        # Stall-without-exit backstop: an active service can still be a
        # wedged runner (frozen journal/status, live process), which
        # systemd's Restart=on-failure never sees. The status file is read
        # first (no systemctl call) so a healthy or just-restarted runner
        # costs nothing; only a provably stale heartbeat escalates to the
        # service-age check and, if both bounds are exceeded, a restart.
        status_age = _status_ts_age_s(state_dir)
        if status_age is not None and status_age > STALL_STATUS_BOUND_S:
            service_age = _service_age_s(run_fn, selected_unit)
            if service_age is not None and service_age > STALL_STATUS_BOUND_S:
                try:
                    rc3, _ = run_fn(["systemctl", "restart", selected_unit])
                    restart_action = (
                        "stall_restart" if rc3 == 0 else "stall_restart_failed"
                    )
                except subprocess.TimeoutExpired:
                    # systemd accepts the restart job before the client
                    # waits on it; a client-side timeout does not cancel
                    # the restart (proven live 2026-12-31 00:55Z). Record
                    # it as requested, never crash the guard.
                    restart_action = "stall_restart_requested"
                actions.append(restart_action)
                _alert(
                    "service_guard_stall_restart",
                    status_age_s=round(status_age, 1),
                    service_age_s=round(service_age, 1),
                    bound_s=STALL_STATUS_BOUND_S,
                    actions=actions,
                )
                return 0

    if actions:
        _alert("service_guard_restored", actions=actions)
    return 0


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Restore/verify the ops-226-runner systemd service.")
    p.add_argument("--state-dir", default=DEFAULT_STATE_DIR)
    p.add_argument("--journal", default=None)
    p.add_argument("--unit-dest", default=None)
    p.add_argument("--ensure", action="store_true", help="Run one guard cycle.")
    p.add_argument("--set-pause", action="store_true",
                   help="Write the deliberate-pause marker and exit (no guard cycle).")
    p.add_argument("--clear-pause", action="store_true",
                   help="Remove the deliberate-pause marker and exit (no guard cycle).")
    p.add_argument("--reason", default=None, help="Pause reason recorded in the marker.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    state_dir = os.path.abspath(os.path.expanduser(args.state_dir))
    if args.set_pause:
        marker = os.path.join(state_dir, PAUSE_MARKER_NAME)
        payload = {
            "reason": args.reason,
            "set_by": "s2_service_guard --set-pause",
            "ts": round(time.time(), 4),
        }
        with open(marker, "w") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True)
        print(json.dumps({"pause_marker": marker, **payload}, sort_keys=True))
        return 0
    if args.clear_pause:
        marker = os.path.join(state_dir, PAUSE_MARKER_NAME)
        existed = os.path.exists(marker)
        if existed:
            os.remove(marker)
        print(json.dumps({"pause_marker": marker, "cleared": existed}, sort_keys=True))
        return 0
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
