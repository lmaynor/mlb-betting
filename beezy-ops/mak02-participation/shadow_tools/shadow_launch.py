#!/usr/bin/env python3
"""OPS-226 S2 pure-speed Step 4: live shadow launcher (`shadow_launch.py`).

Starts `s2-intake --mode live` + `core_runtime.py --shadow` against the shadow
state dir (`~/workspace/beezy/mak02-participation-s2-shadow`). NOTHING writes
to the live S2 state dir (`~/workspace/beezy/mak02-participation-s2`).

Credentials are loaded in memory only via `secrets_loader.load_kalshi_credentials`
and passed ONLY via the `s2-intake` child process environment
(`S2_INTAKE_KALSHI_KEY_ID`, `S2_INTAKE_KALSHI_KEY_PEM`). They are never logged,
printed, written to disk, or passed to `core_runtime.py`.

Actions:
  * default (start): launches `s2-intake` and `core_runtime.py --shadow`, writes
    `<shadow_dir>/shadow_session.json`.
  * `--stop`: SIGTERMs core first, then intake, waiting for clean exit.
  * `--force-reconnect`: SIGTERMs ONLY intake and relaunches it (new broker
    permit, new connect burst) while core keeps running.

NOTE (Step 3 blocker): `core_runtime.py` / `intake_client.py` at Step 3 commit
`6b048a3` does NOT implement lane reconnect after `work.sock` EOF — when
`s2-intake` is SIGTERMed, `core_runtime._run_work_loop()` breaks out on EOF and
exits. `--force-reconnect` reports `core_alive_after_intake_exit` accurately.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from typing import Any

_THIS_DIR = Path(__file__).resolve().parent
_PKG_DIR = _THIS_DIR.parent
_REPO_ROOT = _PKG_DIR.parent.parent
if str(_PKG_DIR) not in sys.path:
    sys.path.insert(0, str(_PKG_DIR))
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import secrets_loader  # noqa: E402

DEFAULT_SHADOW_DIR = "~/workspace/beezy/mak02-participation-s2-shadow"
LIVE_S2_STATE_DIR = Path("~/workspace/beezy/mak02-participation-s2").expanduser().resolve()
DEFAULT_BROKER_SOCKET = "/home/hatch/workspace/beezy/kalshi-rate-broker/kalshi_rate_broker.sock"
DEFAULT_TAPE_PATH = "/home/hatch/workspace/beezy/live-odds-measurement/bestbook_books.jsonl"
DEFAULT_INTAKE_BIN = str(_PKG_DIR / "s2-intake" / "target" / "release" / "s2-intake")
DEFAULT_CORE_SCRIPT = str(_PKG_DIR / "core_runtime.py")
DEFAULT_PYTHON = sys.executable

SESSION_FILENAME = "shadow_session.json"


def _utc_iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _assert_shadow_dir_safe(shadow_dir: Path) -> Path:
    resolved = shadow_dir.expanduser().resolve()
    if resolved == LIVE_S2_STATE_DIR or LIVE_S2_STATE_DIR in resolved.parents:
        raise ValueError(f"refusing to use live S2 state dir as shadow dir: {resolved}")
    return resolved


def _session_path(shadow_dir: Path) -> Path:
    return shadow_dir / SESSION_FILENAME


def _load_session(shadow_dir: Path) -> dict[str, Any]:
    sp = _session_path(shadow_dir)
    if not sp.exists():
        raise FileNotFoundError(f"shadow session file not found: {sp}")
    return json.loads(sp.read_text(encoding="utf-8"))


def _save_session(shadow_dir: Path, session: dict[str, Any]) -> Path:
    sp = _session_path(shadow_dir)
    tmp = sp.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(session, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, sp)
    return sp


def _pid_alive(pid: int | None) -> bool:
    if not pid or pid <= 0:
        return False
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _sigterm_and_wait(pid: int | None, timeout_s: float = 30.0) -> dict[str, Any]:
    if not pid or pid <= 0:
        return {"pid": pid, "was_alive": False, "exited": True, "timed_out": False}
    if not _pid_alive(pid):
        return {"pid": int(pid), "was_alive": False, "exited": True, "timed_out": False}
    try:
        os.kill(int(pid), signal.SIGTERM)
    except ProcessLookupError:
        return {"pid": int(pid), "was_alive": False, "exited": True, "timed_out": False}
    deadline = time.monotonic() + max(0.5, float(timeout_s))
    while time.monotonic() < deadline:
        if not _pid_alive(pid):
            return {"pid": int(pid), "was_alive": True, "exited": True, "timed_out": False}
        time.sleep(0.1)
    return {"pid": int(pid), "was_alive": True, "exited": False, "timed_out": True}


def _spawn_intake(
    *,
    intake_bin: str,
    socket_dir: Path,
    broker_socket: str,
    freshness_bound_s: float,
    kalshi_env: str,
    stdout_log: Path,
    stderr_log: Path,
) -> subprocess.Popen[Any]:
    # Load credentials strictly in memory; attach ONLY to s2-intake child env.
    key_id, pem_bytes = secrets_loader.load_kalshi_credentials(kalshi_env)
    child_env = dict(os.environ)
    child_env["S2_INTAKE_KALSHI_KEY_ID"] = key_id
    child_env["S2_INTAKE_KALSHI_KEY_PEM"] = pem_bytes.decode("utf-8")

    cmd = [
        str(intake_bin),
        "--mode", "live",
        "--socket-dir", str(socket_dir),
        "--broker-socket", str(broker_socket),
        "--freshness-bound-s", str(freshness_bound_s),
        # Live Stage 1 / Stage 2 latency surface (rewritten every 5 s).
        "--metrics-out", str(socket_dir.parent / "intake_metrics.json"),
    ]
    out_fh = stdout_log.open("a", encoding="utf-8")
    err_fh = stderr_log.open("a", encoding="utf-8")
    try:
        return subprocess.Popen(
            cmd,
            env=child_env,
            stdout=out_fh,
            stderr=err_fh,
            start_new_session=True,
            close_fds=True,
        )
    finally:
        out_fh.close()
        err_fh.close()


def _spawn_core(
    *,
    python_bin: str,
    core_script: str,
    socket_dir: Path,
    shadow_dir: Path,
    tape_path: str,
    pool_size: int | None,
    connect_timeout_s: float,
    stdout_log: Path,
    stderr_log: Path,
) -> subprocess.Popen[Any]:
    child_env = dict(os.environ)
    # Never leak Kalshi creds to core_runtime in shadow mode.
    child_env.pop("S2_INTAKE_KALSHI_KEY_ID", None)
    child_env.pop("S2_INTAKE_KALSHI_KEY_PEM", None)
    child_env["S2_INTAKE_MODE"] = "rust_uds"
    child_env.setdefault("OMP_NUM_THREADS", "1")
    child_env.setdefault("OPENBLAS_NUM_THREADS", "1")
    child_env.setdefault("MKL_NUM_THREADS", "1")

    cmd = [
        str(python_bin),
        str(core_script),
        "--socket-dir", str(socket_dir),
        "--state-dir", str(shadow_dir),
        "--tape", str(tape_path),
        "--shadow",
        "--connect-timeout-s", str(connect_timeout_s),
    ]
    if pool_size is not None:
        cmd.extend(["--pool-size", str(pool_size)])

    out_fh = stdout_log.open("a", encoding="utf-8")
    err_fh = stderr_log.open("a", encoding="utf-8")
    try:
        return subprocess.Popen(
            cmd,
            env=child_env,
            stdout=out_fh,
            stderr=err_fh,
            start_new_session=True,
            close_fds=True,
        )
    finally:
        out_fh.close()
        err_fh.close()


def start_shadow(
    *,
    shadow_dir: str | Path = DEFAULT_SHADOW_DIR,
    broker_socket: str = DEFAULT_BROKER_SOCKET,
    tape_path: str = DEFAULT_TAPE_PATH,
    intake_bin: str = DEFAULT_INTAKE_BIN,
    core_script: str = DEFAULT_CORE_SCRIPT,
    python_bin: str = DEFAULT_PYTHON,
    kalshi_env: str = "production",
    freshness_bound_s: float = 15.0,
    pool_size: int | None = None,
    connect_timeout_s: float = 30.0,
) -> dict[str, Any]:
    sdir = _assert_shadow_dir_safe(Path(shadow_dir))
    sock_dir = sdir / "socks"
    sdir.mkdir(parents=True, exist_ok=True)
    sock_dir.mkdir(parents=True, exist_ok=True)

    sp = _session_path(sdir)
    if sp.exists():
        existing = json.loads(sp.read_text(encoding="utf-8"))
        if _pid_alive(existing.get("intake_pid")) or _pid_alive(existing.get("core_pid")):
            raise RuntimeError(
                f"shadow session already running (intake_pid={existing.get('intake_pid')}, "
                f"core_pid={existing.get('core_pid')}); run --stop first"
            )

    logs = {
        "intake_stdout": str(sdir / "s2-intake.stdout.log"),
        "intake_stderr": str(sdir / "s2-intake.stderr.log"),
        "core_stdout": str(sdir / "core_runtime.stdout.log"),
        "core_stderr": str(sdir / "core_runtime.stderr.log"),
    }

    intake_proc = _spawn_intake(
        intake_bin=intake_bin,
        socket_dir=sock_dir,
        broker_socket=broker_socket,
        freshness_bound_s=freshness_bound_s,
        kalshi_env=kalshi_env,
        stdout_log=Path(logs["intake_stdout"]),
        stderr_log=Path(logs["intake_stderr"]),
    )
    try:
        core_proc = _spawn_core(
            python_bin=python_bin,
            core_script=core_script,
            socket_dir=sock_dir,
            shadow_dir=sdir,
            tape_path=tape_path,
            pool_size=pool_size,
            connect_timeout_s=connect_timeout_s,
            stdout_log=Path(logs["core_stdout"]),
            stderr_log=Path(logs["core_stderr"]),
        )
    except Exception:
        _sigterm_and_wait(intake_proc.pid, timeout_s=10.0)
        raise

    now = time.time()
    session = {
        "state": "RUNNING",
        "intake_pid": intake_proc.pid,
        "core_pid": core_proc.pid,
        "started_ts": now,
        "started_utc": _utc_iso(now),
        "state_dir": str(sdir),
        "socket_dir": str(sock_dir),
        "broker_socket": str(broker_socket),
        "tape_path": str(Path(tape_path).expanduser().resolve()),
        "intake_bin": str(intake_bin),
        "core_script": str(core_script),
        "kalshi_env": kalshi_env,
        "freshness_bound_s": float(freshness_bound_s),
        "pool_size": pool_size,
        "logs": logs,
        "reconnect_count": 0,
    }
    _save_session(sdir, session)
    return session


def stop_shadow(
    *,
    shadow_dir: str | Path = DEFAULT_SHADOW_DIR,
    timeout_s: float = 30.0,
) -> dict[str, Any]:
    """SIGTERM core first, then intake, and wait for clean exit."""
    sdir = _assert_shadow_dir_safe(Path(shadow_dir))
    session = _load_session(sdir)
    core_res = _sigterm_and_wait(session.get("core_pid"), timeout_s=timeout_s)
    intake_res = _sigterm_and_wait(session.get("intake_pid"), timeout_s=timeout_s)
    now = time.time()
    session["state"] = "STOPPED" if (core_res["exited"] and intake_res["exited"]) else "STOP_INCOMPLETE"
    session["stopped_ts"] = now
    session["stopped_utc"] = _utc_iso(now)
    session["stop_result"] = {"core": core_res, "intake": intake_res}
    _save_session(sdir, session)
    return session


def force_reconnect_intake(
    *,
    shadow_dir: str | Path = DEFAULT_SHADOW_DIR,
    timeout_s: float = 30.0,
) -> dict[str, Any]:
    """SIGTERM ONLY s2-intake and relaunch it while core stays running."""
    sdir = _assert_shadow_dir_safe(Path(shadow_dir))
    session = _load_session(sdir)
    old_intake_pid = session.get("intake_pid")
    core_pid = session.get("core_pid")

    core_alive_before = _pid_alive(core_pid)
    stop_res = _sigterm_and_wait(old_intake_pid, timeout_s=timeout_s)

    # Brief pause to allow socket unlink/cleanup before relaunch.
    time.sleep(0.1)
    new_intake = _spawn_intake(
        intake_bin=session["intake_bin"],
        socket_dir=Path(session["socket_dir"]),
        broker_socket=session["broker_socket"],
        freshness_bound_s=float(session.get("freshness_bound_s", 15.0)),
        kalshi_env=str(session.get("kalshi_env", "production")),
        stdout_log=Path(session["logs"]["intake_stdout"]),
        stderr_log=Path(session["logs"]["intake_stderr"]),
    )

    now = time.time()
    core_alive_after = _pid_alive(core_pid)
    session["intake_pid"] = new_intake.pid
    session["previous_intake_pid"] = old_intake_pid
    session["reconnect_count"] = int(session.get("reconnect_count", 0)) + 1
    session["last_reconnect_ts"] = now
    session["last_reconnect_utc"] = _utc_iso(now)
    session["last_reconnect_result"] = {
        "old_intake_stop": stop_res,
        "new_intake_pid": new_intake.pid,
        "core_pid": core_pid,
        "core_alive_before": core_alive_before,
        "core_alive_after": core_alive_after,
    }
    _save_session(sdir, session)
    return session


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="OPS-226 S2 live shadow launcher")
    p.add_argument("--shadow-dir", default=DEFAULT_SHADOW_DIR)
    p.add_argument("--broker-socket", default=DEFAULT_BROKER_SOCKET)
    p.add_argument("--tape", default=DEFAULT_TAPE_PATH)
    p.add_argument("--intake-bin", default=DEFAULT_INTAKE_BIN)
    p.add_argument("--core-script", default=DEFAULT_CORE_SCRIPT)
    p.add_argument("--python-bin", default=DEFAULT_PYTHON)
    p.add_argument("--env", dest="kalshi_env", default="production", choices=("production", "demo"))
    p.add_argument("--freshness-bound-s", type=float, default=15.0)
    p.add_argument("--pool-size", type=int, default=None)
    p.add_argument("--connect-timeout-s", type=float, default=30.0)
    p.add_argument("--stop-timeout-s", type=float, default=30.0)
    act = p.add_mutually_exclusive_group()
    act.add_argument("--stop", action="store_true", help="SIGTERM core first, then intake")
    act.add_argument(
        "--force-reconnect",
        action="store_true",
        help="SIGTERM only intake and relaunch it (new broker permit, new connect burst)",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.stop:
        res = stop_shadow(shadow_dir=args.shadow_dir, timeout_s=args.stop_timeout_s)
        print(json.dumps(res, indent=2, sort_keys=True))
        return 0 if res.get("state") == "STOPPED" else 1
    if args.force_reconnect:
        res = force_reconnect_intake(shadow_dir=args.shadow_dir, timeout_s=args.stop_timeout_s)
        print(json.dumps(res, indent=2, sort_keys=True))
        return 0
    res = start_shadow(
        shadow_dir=args.shadow_dir,
        broker_socket=args.broker_socket,
        tape_path=args.tape,
        intake_bin=args.intake_bin,
        core_script=args.core_script,
        python_bin=args.python_bin,
        kalshi_env=args.kalshi_env,
        freshness_bound_s=args.freshness_bound_s,
        pool_size=args.pool_size,
        connect_timeout_s=args.connect_timeout_s,
    )
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
