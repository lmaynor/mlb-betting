#!/usr/bin/env python3
"""OPS-226 S2 pure-speed live launcher (`core_launch.py`).

NOTE: Intentionally NOT named `s2_*.py` (test_s2_isolation asserts exactly 9
`s2_*.py` modules at package root).

Supervises `s2-intake --mode live` and `core_runtime.py --env <env> --arm`
together against `<state_dir>` (defaulting to the live S2 state dir).

Credentials are loaded in memory via `secrets_loader.load_kalshi_credentials`
and placed ONLY in the `s2-intake` child process environment
(`S2_INTAKE_KALSHI_KEY_ID`, `S2_INTAKE_KALSHI_KEY_PEM`). They are never logged,
printed, written to disk, or inherited by `core_runtime.py` (which loads its
own credentials via `secrets_loader`, mirroring `s2_runner.py`).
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

_PKG_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _PKG_DIR.parent.parent
if str(_PKG_DIR) not in sys.path:
    sys.path.insert(0, str(_PKG_DIR))
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from s2_config import S2_STATE_DIR, read_pause_state  # noqa: E402
import secrets_loader  # noqa: E402

DEFAULT_STATE_DIR = S2_STATE_DIR
DEFAULT_BROKER_SOCKET = "/home/hatch/workspace/beezy/kalshi-rate-broker/kalshi_rate_broker.sock"
DEFAULT_TAPE_PATH = "/home/hatch/workspace/beezy/live-odds-measurement/bestbook_books.jsonl"
DEFAULT_INTAKE_BIN = str(_PKG_DIR / "s2-intake" / "target" / "release" / "s2-intake")
DEFAULT_CORE_SCRIPT = str(_PKG_DIR / "core_runtime.py")
DEFAULT_PYTHON = sys.executable

SESSION_FILENAME = "core_session.json"


def _utc_iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _save_session(state_dir: Path, session: dict[str, Any]) -> Path:
    sp = state_dir / SESSION_FILENAME
    tmp = sp.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(session, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, sp)
    return sp


def build_launch_plan(
    *,
    state_dir: str | Path = DEFAULT_STATE_DIR,
    socket_dir: str | Path | None = None,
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
    """Resolve paths, commands, and deliberate-pause status before spawning anything."""
    sdir = Path(state_dir).expanduser().resolve()
    sock_dir = (
        Path(socket_dir).expanduser().resolve()
        if socket_dir is not None
        else (sdir / "core-socks")
    )
    resolved_tape = str(Path(tape_path).expanduser().resolve())
    pause_state = read_pause_state(str(sdir))

    intake_cmd = [
        str(intake_bin),
        "--mode", "live",
        "--socket-dir", str(sock_dir),
        "--broker-socket", str(broker_socket),
        "--freshness-bound-s", str(freshness_bound_s),
    ]
    core_cmd = [
        str(python_bin),
        str(core_script),
        "--socket-dir", str(sock_dir),
        "--state-dir", str(sdir),
        "--tape", resolved_tape,
        "--env", str(kalshi_env),
        "--arm",
        "--connect-timeout-s", str(connect_timeout_s),
    ]
    if pool_size is not None:
        core_cmd.extend(["--pool-size", str(pool_size)])

    logs = {
        "intake_stdout": str(sdir / "s2-intake.stdout.log"),
        "intake_stderr": str(sdir / "s2-intake.stderr.log"),
        "core_stdout": str(sdir / "core_runtime.stdout.log"),
        "core_stderr": str(sdir / "core_runtime.stderr.log"),
    }
    return {
        "paused": pause_state is not None,
        "pause_state": pause_state,
        "state_dir": str(sdir),
        "socket_dir": str(sock_dir),
        "broker_socket": str(broker_socket),
        "tape_path": resolved_tape,
        "intake_bin": str(intake_bin),
        "core_script": str(core_script),
        "python_bin": str(python_bin),
        "kalshi_env": str(kalshi_env),
        "freshness_bound_s": float(freshness_bound_s),
        "pool_size": pool_size,
        "intake_cmd": intake_cmd,
        "core_cmd": core_cmd,
        "logs": logs,
    }


def _spawn_intake(
    plan: dict[str, Any],
    *,
    key_id: str,
    pem_bytes: bytes,
) -> subprocess.Popen[Any]:
    child_env = dict(os.environ)
    child_env["S2_INTAKE_KALSHI_KEY_ID"] = key_id
    child_env["S2_INTAKE_KALSHI_KEY_PEM"] = pem_bytes.decode("utf-8")

    out_fh = Path(plan["logs"]["intake_stdout"]).open("a", encoding="utf-8")
    err_fh = Path(plan["logs"]["intake_stderr"]).open("a", encoding="utf-8")
    try:
        return subprocess.Popen(
            plan["intake_cmd"],
            env=child_env,
            stdout=out_fh,
            stderr=err_fh,
            start_new_session=True,
            close_fds=True,
        )
    finally:
        out_fh.close()
        err_fh.close()


def _spawn_core(plan: dict[str, Any]) -> subprocess.Popen[Any]:
    child_env = dict(os.environ)
    child_env.pop("S2_INTAKE_KALSHI_KEY_ID", None)
    child_env.pop("S2_INTAKE_KALSHI_KEY_PEM", None)
    child_env["S2_INTAKE_MODE"] = "rust_uds"
    child_env.setdefault("OMP_NUM_THREADS", "1")
    child_env.setdefault("OPENBLAS_NUM_THREADS", "1")
    child_env.setdefault("MKL_NUM_THREADS", "1")

    out_fh = Path(plan["logs"]["core_stdout"]).open("a", encoding="utf-8")
    err_fh = Path(plan["logs"]["core_stderr"]).open("a", encoding="utf-8")
    try:
        return subprocess.Popen(
            plan["core_cmd"],
            env=child_env,
            stdout=out_fh,
            stderr=err_fh,
            start_new_session=True,
            close_fds=True,
        )
    finally:
        out_fh.close()
        err_fh.close()


def _stop_child(proc: subprocess.Popen[Any] | None, *, timeout_s: float = 30.0) -> int | None:
    if proc is None:
        return None
    rc = proc.poll()
    if rc is not None:
        return int(rc)
    try:
        proc.terminate()
    except ProcessLookupError:
        return proc.poll()
    try:
        return int(proc.wait(timeout=max(0.5, float(timeout_s))))
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        return proc.poll()


def run_core_supervisor(
    *,
    state_dir: str | Path = DEFAULT_STATE_DIR,
    socket_dir: str | Path | None = None,
    broker_socket: str = DEFAULT_BROKER_SOCKET,
    tape_path: str = DEFAULT_TAPE_PATH,
    intake_bin: str = DEFAULT_INTAKE_BIN,
    core_script: str = DEFAULT_CORE_SCRIPT,
    python_bin: str = DEFAULT_PYTHON,
    kalshi_env: str = "production",
    freshness_bound_s: float = 15.0,
    pool_size: int | None = None,
    connect_timeout_s: float = 30.0,
    stop_timeout_s: float = 30.0,
) -> int:
    """Launch and supervise `s2-intake` + `core_runtime.py`, honoring deliberate pause."""
    plan = build_launch_plan(
        state_dir=state_dir,
        socket_dir=socket_dir,
        broker_socket=broker_socket,
        tape_path=tape_path,
        intake_bin=intake_bin,
        core_script=core_script,
        python_bin=python_bin,
        kalshi_env=kalshi_env,
        freshness_bound_s=freshness_bound_s,
        pool_size=pool_size,
        connect_timeout_s=connect_timeout_s,
    )
    if plan["paused"]:
        reason = (plan["pause_state"] or {}).get("reason")
        print(
            json.dumps(
                {
                    "paused": True,
                    "reason": reason,
                    "state_dir": plan["state_dir"],
                },
                sort_keys=True,
            )
        )
        return 0

    sdir = Path(plan["state_dir"])
    sock_dir = Path(plan["socket_dir"])
    sdir.mkdir(parents=True, exist_ok=True)
    sock_dir.mkdir(parents=True, exist_ok=True)

    key_id, pem_bytes = secrets_loader.load_kalshi_credentials(plan["kalshi_env"])
    intake_proc = _spawn_intake(plan, key_id=key_id, pem_bytes=pem_bytes)
    try:
        core_proc = _spawn_core(plan)
    except Exception:
        _stop_child(intake_proc, timeout_s=10.0)
        raise

    now = time.time()
    session: dict[str, Any] = {
        "state": "RUNNING",
        "intake_pid": intake_proc.pid,
        "core_pid": core_proc.pid,
        "started_ts": now,
        "started_utc": _utc_iso(now),
        "state_dir": plan["state_dir"],
        "socket_dir": plan["socket_dir"],
        "broker_socket": plan["broker_socket"],
        "tape_path": plan["tape_path"],
        "intake_bin": plan["intake_bin"],
        "core_script": plan["core_script"],
        "kalshi_env": plan["kalshi_env"],
        "freshness_bound_s": plan["freshness_bound_s"],
        "pool_size": plan["pool_size"],
        "logs": plan["logs"],
    }
    _save_session(sdir, session)

    stop_sig: list[int] = []

    def _on_signal(signum: int, _frame: Any) -> None:
        if not stop_sig:
            stop_sig.append(signum)

    prev_term = signal.signal(signal.SIGTERM, _on_signal)
    prev_int = signal.signal(signal.SIGINT, _on_signal)

    core_exited_first: int | None = None
    intake_exited_first: int | None = None
    try:
        while not stop_sig:
            c_rc = core_proc.poll()
            i_rc = intake_proc.poll()
            if c_rc is not None:
                core_exited_first = int(c_rc)
                break
            if i_rc is not None:
                intake_exited_first = int(i_rc)
                break
            time.sleep(0.2)
    finally:
        # Mirror shadow stop order: core first, then intake.
        final_core_rc = _stop_child(core_proc, timeout_s=stop_timeout_s)
        final_intake_rc = _stop_child(intake_proc, timeout_s=stop_timeout_s)
        signal.signal(signal.SIGTERM, prev_term)
        signal.signal(signal.SIGINT, prev_int)

    stop_ts = time.time()
    session["state"] = "STOPPED"
    session["stopped_ts"] = stop_ts
    session["stopped_utc"] = _utc_iso(stop_ts)
    session["core_rc"] = final_core_rc
    session["intake_rc"] = final_intake_rc
    session["stop_signal"] = stop_sig[0] if stop_sig else None
    _save_session(sdir, session)

    if core_exited_first is not None:
        return core_exited_first
    if intake_exited_first is not None:
        return intake_exited_first if intake_exited_first != 0 else 1
    if final_core_rc is not None:
        return int(final_core_rc)
    return 1


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="OPS-226 S2 live rust_uds launcher")
    p.add_argument("--state-dir", default=DEFAULT_STATE_DIR)
    p.add_argument("--socket-dir", default=None)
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
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    return run_core_supervisor(
        state_dir=args.state_dir,
        socket_dir=args.socket_dir,
        broker_socket=args.broker_socket,
        tape_path=args.tape,
        intake_bin=args.intake_bin,
        core_script=args.core_script,
        python_bin=args.python_bin,
        kalshi_env=args.kalshi_env,
        freshness_bound_s=args.freshness_bound_s,
        pool_size=args.pool_size,
        connect_timeout_s=args.connect_timeout_s,
        stop_timeout_s=args.stop_timeout_s,
    )


if __name__ == "__main__":
    raise SystemExit(main())
