"""
mak02-participation/health_check.py -- reboot-persistent runner supervisor.

Read-only against the campaign journal (SQLite URI mode=ro). Writes only its own
stores/logs: `<state-dir>/availability.sqlite3`, `<state-dir>/health.log`, and
`<state-dir>/health_check.lock`.

Exit codes:
  0  healthy (no stdout, no health.log line), lock already held (silent), or
     restarted successfully (alert emitted)
  3  campaign journal kill switch is active (NEVER restarts)
  4  frozen manifest verification failed (NEVER restarts)
  5  restart attempted and verification failed

Monitor-only mode (`--monitor-only`, used by the cron since the runner moved
under the ops-223-runner systemd service on 2026-12-24): the check keeps the
kill-switch check, the heartbeat check, availability samples, and alerts, but
NEVER terminates or launches the runner -- the service owns restarting. A dead
or hung runner records an `absent_down`/`hung_down` sample and emits an alert
line; exit code stays 0 so the alert line is the signal.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shlex
import signal
import sqlite3
import subprocess
import sys
import time
import urllib.parse
from datetime import datetime, timedelta
from typing import Callable
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import journal as journal_mod                                     # noqa: E402
from runner import fetch_espn_json                                # noqa: E402

ET = ZoneInfo("America/New_York")
DEFAULT_STATE_DIR = os.path.expanduser("~/workspace/beezy/mak02-participation")
DEFAULT_PYTHON_BIN = os.path.expanduser("~/workspace/.minutes-venv/bin/python")
ESPN_SCOREBOARD_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={date}"
)
HEARTBEAT_MAX_AGE_SEC = 120.0
RESTART_TERM_WAIT_SEC = 10.0
RESTART_VERIFY_TIMEOUT_SEC = 150.0
RESTART_DECISION_GAP_SEC = 3.0

_AVAIL_SCHEMA = """
CREATE TABLE IF NOT EXISTS samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    state TEXT NOT NULL,
    detail_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_samples_ts ON samples(ts);

CREATE TABLE IF NOT EXISTS eligible_windows (
    day_et TEXT NOT NULL,
    game_key TEXT NOT NULL,
    window_start_ts REAL NOT NULL,
    window_end_ts REAL NOT NULL,
    PRIMARY KEY(day_et, game_key)
);
"""


# ---- read-only journal helpers --------------------------------------------------
def open_sqlite_ro(path: str) -> sqlite3.Connection:
    """Open an existing SQLite database strictly read-only via URI mode=ro."""
    abs_path = os.path.abspath(os.path.expanduser(path))
    quoted = urllib.parse.quote(abs_path, safe="/")
    conn = sqlite3.connect(f"file:{quoted}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def read_kill_state(journal_path: str) -> tuple[bool, str | None]:
    """Read `journal.KILL_KEY` from the campaign journal read-only."""
    conn = open_sqlite_ro(journal_path)
    try:
        row = conn.execute(
            "SELECT value FROM meta WHERE key = ?",
            (journal_mod.KILL_KEY,),
        ).fetchone()
        if row is None or row["value"] is None:
            return False, None
        return True, str(row["value"])
    finally:
        conn.close()


def count_journal_decisions(journal_path: str) -> int:
    """Return total rows in `decisions` from the campaign journal read-only."""
    conn = open_sqlite_ro(journal_path)
    try:
        row = conn.execute("SELECT COUNT(*) AS n FROM decisions").fetchone()
        return int(row["n"]) if row is not None else 0
    finally:
        conn.close()


# ---- availability store ---------------------------------------------------------
class AvailabilityStore:
    """SQLite WAL store owned by health_check.py."""

    def __init__(self, path: str):
        self.path = os.path.abspath(os.path.expanduser(path))
        parent = os.path.dirname(self.path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(_AVAIL_SCHEMA)
        self._conn.commit()

    def record_sample(self, ts: float, state: str, detail: dict | None = None) -> None:
        self._conn.execute(
            "INSERT INTO samples (ts, state, detail_json) VALUES (?, ?, ?)",
            (float(ts), str(state), json.dumps(detail or {}, sort_keys=True, default=str)),
        )
        self._conn.commit()

    def upsert_eligible_windows(
        self,
        windows: list[tuple[str, str, float, float]],
    ) -> int:
        if not windows:
            return 0
        self._conn.executemany(
            """
            INSERT INTO eligible_windows (day_et, game_key, window_start_ts, window_end_ts)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(day_et, game_key) DO UPDATE SET
                window_start_ts = excluded.window_start_ts,
                window_end_ts = excluded.window_end_ts
            """,
            windows,
        )
        self._conn.commit()
        return len(windows)

    def close(self) -> None:
        self._conn.close()


# ---- health log -----------------------------------------------------------------
def append_health_log(
    log_path: str,
    level: str,
    event: str,
    *,
    ts: float | None = None,
    **fields,
) -> dict:
    """Append a structured JSON line to health.log and return the record."""
    rec = {
        "ts": round(time.time() if ts is None else float(ts), 4),
        "level": level,
        "event": event,
    }
    rec.update(fields)
    abs_path = os.path.abspath(os.path.expanduser(log_path))
    parent = os.path.dirname(abs_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(abs_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
        fh.flush()
    return rec


# ---- ESPN eligible windows ------------------------------------------------------
def _parse_iso_ts(raw: str | None) -> float | None:
    if not raw or not isinstance(raw, str):
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return None
    return dt.timestamp()


def parse_espn_eligible_windows(payload: dict) -> list[tuple[str, str, float, float]]:
    """Pure parser turning decoded ESPN NBA scoreboard JSON into eligible pregame windows.

    Returns rows `(day_et, game_key, window_start_ts, window_end_ts)` with the frozen
    10-60 minute pregame window `[tip - 3600, tip - 600]`.
    """
    if not isinstance(payload, dict):
        return []
    out: list[tuple[str, str, float, float]] = []
    for ev in payload.get("events") or []:
        if not isinstance(ev, dict):
            continue
        tip_ts = _parse_iso_ts(ev.get("date"))
        if tip_ts is None:
            continue
        comps = ev.get("competitions") or []
        if not comps or not isinstance(comps[0], dict):
            continue
        home_abbr = None
        away_abbr = None
        for comp in comps[0].get("competitors") or []:
            if not isinstance(comp, dict):
                continue
            ha = str(comp.get("homeAway") or "").lower()
            team = comp.get("team") or {}
            abbr = str(team.get("abbreviation") or "").strip().upper()
            if not abbr:
                continue
            if ha == "home":
                home_abbr = abbr
            elif ha == "away":
                away_abbr = abbr
        if not home_abbr or not away_abbr:
            continue
        day_et = datetime.fromtimestamp(tip_ts, ET).date().isoformat()
        game_key = f"nba:{day_et}:{away_abbr}@{home_abbr}"
        out.append((day_et, game_key, tip_ts - 3600.0, tip_ts - 600.0))
    return out


def refresh_eligible_windows(
    avail: AvailabilityStore,
    now: float,
    *,
    fetcher: Callable[[str], dict] = fetch_espn_json,
    log_fn: Callable[..., dict] | None = None,
) -> int:
    """Fetch ESPN NBA scoreboard for today and tomorrow (ET) and upsert windows."""
    today_et = datetime.fromtimestamp(now, ET).date()
    dates = [today_et, today_et + timedelta(days=1)]
    total = 0
    for d in dates:
        ymd = d.strftime("%Y%m%d")
        url = ESPN_SCOREBOARD_URL.format(date=ymd)
        try:
            payload = fetcher(url)
            windows = parse_espn_eligible_windows(payload)
            total += avail.upsert_eligible_windows(windows)
        except Exception as exc:  # noqa: BLE001
            if log_fn is not None:
                log_fn(
                    "warning",
                    "espn_scoreboard_failed",
                    ts=now,
                    date=ymd,
                    error_type=type(exc).__name__,
                    detail=str(exc)[:200],
                )
    return total


# ---- process inspection & heartbeat --------------------------------------------
def default_cmdline_provider() -> dict[int, list[str]]:
    """Scan `/proc/*/cmdline` and return `{pid: argv_tokens}`."""
    result: dict[int, list[str]] = {}
    try:
        entries = os.listdir("/proc")
    except OSError:
        return result
    for name in entries:
        if not name.isdigit():
            continue
        pid = int(name)
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as fh:
                raw = fh.read()
        except OSError:
            continue
        if not raw:
            continue
        tokens = [part.decode("utf-8", errors="replace") for part in raw.split(b"\x00") if part]
        if tokens:
            result[pid] = tokens
    return result


def _normalize_tokens(cmdline) -> list[str]:
    if isinstance(cmdline, str):
        try:
            return shlex.split(cmdline)
        except ValueError:
            return cmdline.split()
    if isinstance(cmdline, (list, tuple)):
        return [str(t) for t in cmdline]
    return []


def is_runner_cmdline(cmdline) -> bool:
    """True iff argv matches the live production armed minutes-venv runner."""
    tokens = _normalize_tokens(cmdline)
    if not tokens:
        return False
    has_venv = any(".minutes-venv" in tok for tok in tokens)
    has_runner = any(tok == "runner.py" or tok.endswith("/runner.py") for tok in tokens)
    has_env = "--env" in tokens
    has_prod = "production" in tokens
    has_arm = "--arm" in tokens
    return has_venv and has_runner and has_env and has_prod and has_arm


def find_runner_pids(
    cmdline_provider: Callable[[], dict[int, list[str]]] = default_cmdline_provider,
    *,
    exclude_pids: set[int] | None = None,
) -> list[int]:
    """Return sorted PIDs matching the armed production runner, excluding self and parent."""
    excluded = {os.getpid(), os.getppid()} if exclude_pids is None else set(exclude_pids)
    raw = cmdline_provider()
    items = raw.items() if isinstance(raw, dict) else raw
    matched: list[int] = []
    for pid, cmdline in items:
        pid_int = int(pid)
        if pid_int in excluded:
            continue
        if is_runner_cmdline(cmdline):
            matched.append(pid_int)
    return sorted(matched)


def read_heartbeat(
    status_path: str,
    now: float,
    *,
    max_age_sec: float = HEARTBEAT_MAX_AGE_SEC,
) -> tuple[bool, dict | None]:
    """Read `<state-dir>/runner_status.json` -> `(is_fresh, parsed_dict_or_none)`."""
    if not os.path.exists(status_path):
        return False, None
    try:
        with open(status_path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError, TypeError):
        return False, None
    if not isinstance(data, dict):
        return False, None
    ts_raw = data.get("ts")
    if ts_raw is None:
        return False, data
    try:
        ts = float(ts_raw)
    except (TypeError, ValueError):
        return False, data
    fresh = (now - ts) <= max_age_sec
    return fresh, data


# ---- restart helpers (thin wrappers for testability) ----------------------------
def build_restart_command(
    package_dir: str,
    state_dir: str,
    *,
    python_bin: str = DEFAULT_PYTHON_BIN,
) -> list[str]:
    """Build the detached bash command matching the original lane launch.

    The runner's stderr goes to a dedicated append-only error log
    (`<state-dir>/runner_error.log`), separate from the stdout firehose:
    a launch banner (UTC timestamp + runner PID) is appended before start
    and an exit banner (UTC timestamp + exit code) when the runner exits
    for any reason, so kill-class deaths (OOM/SIGKILL, exit 137) leave a
    record even though the runner itself cannot log them.
    """
    stdout_log = os.path.join(state_dir, "runner-stdout.log")
    error_log = os.path.join(state_dir, "runner_error.log")
    wrapper = (
        f"{shlex.quote(python_bin)} runner.py --env production --arm "
        f">> {shlex.quote(stdout_log)} 2>> {shlex.quote(error_log)} & "
        f"pid=$!; "
        f"echo \"=== runner launch $(date -u +%Y-%m-%dT%H:%M:%SZ) pid=$pid ===\" "
        f">> {shlex.quote(error_log)}; "
        f"wait $pid; ec=$?; "
        f"echo \"=== runner exit $(date -u +%Y-%m-%dT%H:%M:%SZ) pid=$pid code=$ec ===\" "
        f">> {shlex.quote(error_log)}"
    )
    inner = (
        f"cd {shlex.quote(package_dir)} && "
        f"setsid nohup /bin/bash -c {shlex.quote(wrapper)} < /dev/null &"
    )
    return ["/bin/bash", "-c", inner]


def default_verify_manifest(
    package_dir: str,
    *,
    python_bin: str = DEFAULT_PYTHON_BIN,
) -> bool:
    """Verify the frozen manifest in a subprocess using the minutes-venv Python."""
    try:
        proc = subprocess.run(
            [python_bin, "-c", "import manifest; raise SystemExit(0 if manifest.verify() else 1)"],
            cwd=package_dir,
            capture_output=True,
            text=True,
            timeout=30,
        )
        return proc.returncode == 0
    except Exception:  # noqa: BLE001
        return False


def default_launch(cmd: list[str], cwd: str) -> None:
    """Launch the detached runner command."""
    subprocess.run(cmd, cwd=cwd, check=False, timeout=15)


def default_pid_exists(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def default_terminate_pid(
    pid: int,
    *,
    wait_sec: float = RESTART_TERM_WAIT_SEC,
    kill_fn: Callable[[int, int], None] = os.kill,
    exists_fn: Callable[[int], bool] = default_pid_exists,
    sleep_fn: Callable[[float], None] = time.sleep,
    clock_fn: Callable[[], float] = time.monotonic,
) -> None:
    """Send SIGTERM, wait up to `wait_sec`, then SIGKILL if still alive."""
    try:
        kill_fn(pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    deadline = clock_fn() + wait_sec
    while clock_fn() < deadline:
        if not exists_fn(pid):
            return
        sleep_fn(0.2)
    if exists_fn(pid):
        try:
            kill_fn(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def default_verify_restart(
    *,
    journal_path: str,
    status_path: str,
    prev_decisions: int,
    cmdline_provider: Callable[[], dict[int, list[str]]] = default_cmdline_provider,
    timeout_sec: float = RESTART_VERIFY_TIMEOUT_SEC,
    decision_gap_sec: float = RESTART_DECISION_GAP_SEC,
    clock_fn: Callable[[], float] = time.time,
    sleep_fn: Callable[[float], None] = time.sleep,
    count_decisions_fn: Callable[[str], int] = count_journal_decisions,
) -> tuple[bool, dict]:
    """Wait up to 150s for a matching runner pid, fresh armed heartbeat for that pid, and decisions check."""
    deadline = clock_fn() + timeout_sec
    last_facts: dict = {"pids": [], "hb_fresh": False, "hb_pid": None, "mode": None, "killed": None}
    while clock_fn() <= deadline:
        now = clock_fn()
        pids = find_runner_pids(cmdline_provider)
        hb_fresh, hb = read_heartbeat(status_path, now)
        hb_pid = hb.get("pid") if isinstance(hb, dict) else None
        mode = hb.get("mode") if isinstance(hb, dict) else None
        killed = hb.get("killed") if isinstance(hb, dict) else None
        last_facts = {
            "pids": pids,
            "hb_fresh": hb_fresh,
            "hb_pid": hb_pid,
            "mode": mode,
            "killed": killed,
            "status_ts": hb.get("ts") if isinstance(hb, dict) else None,
        }
        if pids and hb_fresh and hb_pid in pids and mode == "armed" and killed is False:
            d1 = count_decisions_fn(journal_path)
            sleep_fn(decision_gap_sec)
            d2 = count_decisions_fn(journal_path)
            last_facts["decisions_sample_1"] = d1
            last_facts["decisions_sample_2"] = d2
            last_facts["prev_decisions"] = prev_decisions
            advancing = d2 > d1
            stable_armed = d1 >= prev_decisions and d2 >= prev_decisions
            if advancing or stable_armed:
                return True, {"pid": pids[0], "pids": pids, "decisions_total": d2, "advancing": advancing}
        sleep_fn(1.0)
    return False, last_facts


# ---- main check flow ------------------------------------------------------------
def run_check(
    *,
    state_dir: str,
    package_dir: str,
    journal_path: str,
    now_fn: Callable[[], float] = time.time,
    cmdline_provider: Callable[[], dict[int, list[str]]] = default_cmdline_provider,
    read_kill_fn: Callable[[str], tuple[bool, str | None]] = read_kill_state,
    count_decisions_fn: Callable[[str], int] = count_journal_decisions,
    verify_manifest_fn: Callable[[str], bool] = default_verify_manifest,
    launch_fn: Callable[[list[str], str], None] = default_launch,
    terminate_fn: Callable[[int], None] = default_terminate_pid,
    verify_restart_fn: Callable[..., tuple[bool, dict]] = default_verify_restart,
    espn_fetcher: Callable[[str], dict] = fetch_espn_json,
    stdout=None,
    monitor_only: bool = False,
) -> int:
    """Execute one health-check cycle (caller holds the flock).

    With `monitor_only=True` the cycle never terminates or launches the
    runner (the systemd service owns restarting); a dead or hung runner is
    recorded as an availability sample and alerted instead.
    """
    out = sys.stdout if stdout is None else stdout
    state_dir = os.path.abspath(os.path.expanduser(state_dir))
    package_dir = os.path.abspath(os.path.expanduser(package_dir))
    journal_path = os.path.abspath(os.path.expanduser(journal_path))
    os.makedirs(state_dir, exist_ok=True)

    status_path = os.path.join(state_dir, "runner_status.json")
    health_log_path = os.path.join(state_dir, "health.log")
    avail_path = os.path.join(state_dir, "availability.sqlite3")

    def _log(level: str, event: str, **fields) -> dict:
        rec = append_health_log(health_log_path, level, event, **fields)
        if level == "alert":
            out.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
            out.flush()
        return rec

    avail = AvailabilityStore(avail_path)
    try:
        now = now_fn()

        def _handle_killed(reason: str | None) -> int:
            avail.record_sample(now, "killed", {"kill_reason": reason})
            _log("alert", "campaign_killed", ts=now, kill_reason=reason)
            return 3

        # 1. Kill switch check (never restart a killed campaign).
        try:
            killed, kill_reason = read_kill_fn(journal_path)
        except Exception as exc:  # noqa: BLE001
            avail.record_sample(now, "journal_error", {"error_type": type(exc).__name__})
            _log("alert", "journal_read_failed", ts=now, error_type=type(exc).__name__, detail=str(exc)[:200])
            return 5
        if killed:
            return _handle_killed(kill_reason)

        # 2. Find matching runner PIDs.
        pids = find_runner_pids(cmdline_provider)

        # 3. Read heartbeat.
        hb_fresh, hb = read_heartbeat(status_path, now)
        if pids and hb_fresh:
            avail.record_sample(
                now,
                "armed_healthy",
                {
                    "pid": pids[0],
                    "pids": pids,
                    "decisions_total": hb.get("decisions_total") if isinstance(hb, dict) else None,
                    "ws_connects": hb.get("ws_connects") if isinstance(hb, dict) else None,
                },
            )
            return 0

        if monitor_only:
            down_state = "hung_down" if pids else "absent_down"
            avail.record_sample(
                now,
                down_state,
                {
                    "pids": pids,
                    "status_ts": hb.get("ts") if isinstance(hb, dict) else None,
                    "supervisor": "systemd:ops-223-runner",
                },
            )
            _log(
                "alert",
                "runner_hung_monitor" if pids else "runner_absent_monitor",
                ts=now,
                pids=pids,
                status_ts=hb.get("ts") if isinstance(hb, dict) else None,
            )
            return 0

        if pids and not hb_fresh:
            reason = "hung"
            _log(
                "alert",
                "runner_hung_restart",
                ts=now,
                pids=pids,
                status_ts=hb.get("ts") if isinstance(hb, dict) else None,
            )
            for pid in pids:
                terminate_fn(pid)
        else:
            reason = "absent"
            _log("alert", "runner_absent_restart", ts=now)

        # 4. Restart: verify manifest, re-check kill, launch, verify.
        if not verify_manifest_fn(package_dir):
            avail.record_sample(now, "manifest_blocked", {"reason": reason})
            _log("alert", "manifest_failed_no_restart", ts=now, reason=reason)
            return 4

        killed, kill_reason = read_kill_fn(journal_path)
        if killed:
            return _handle_killed(kill_reason)

        try:
            prev_decisions = count_decisions_fn(journal_path)
        except Exception:  # noqa: BLE001
            prev_decisions = 0

        cmd = build_restart_command(package_dir, state_dir)
        launch_fn(cmd, package_dir)

        ok, facts = verify_restart_fn(
            journal_path=journal_path,
            status_path=status_path,
            prev_decisions=prev_decisions,
            cmdline_provider=cmdline_provider,
            clock_fn=now_fn,
            count_decisions_fn=count_decisions_fn,
        )
        post_now = now_fn()
        if ok:
            sample_state = "hung_restarted" if reason == "hung" else "restarted_ok"
            avail.record_sample(post_now, sample_state, {"pid": facts.get("pid"), "reason": reason})
            _log("alert", "runner_restarted", ts=post_now, reason=reason, **facts)
            return 0

        avail.record_sample(post_now, "restart_failed", {"reason": reason, **facts})
        _log("alert", "runner_restart_failed", ts=post_now, reason=reason, **facts)
        return 5
    finally:
        # 5. Refresh eligible windows on every run (graceful degradation on fetch failure).
        try:
            refresh_eligible_windows(avail, now_fn(), fetcher=espn_fetcher, log_fn=_log)
        finally:
            avail.close()


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Reboot-persistent supervisor for mak02 runner.")
    p.add_argument("--state-dir", default=DEFAULT_STATE_DIR)
    p.add_argument("--package-dir", default=HERE)
    p.add_argument("--journal", default=None)
    p.add_argument("--once", action="store_true", help="Run a single health check cycle.")
    p.add_argument(
        "--monitor-only",
        action="store_true",
        help="Never terminate or launch the runner; alert on a dead or hung runner instead (the systemd service owns restarting).",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    state_dir = os.path.abspath(os.path.expanduser(args.state_dir))
    package_dir = os.path.abspath(os.path.expanduser(args.package_dir))
    journal_path = (
        os.path.abspath(os.path.expanduser(args.journal))
        if args.journal
        else os.path.join(state_dir, "journal.sqlite3")
    )
    os.makedirs(state_dir, exist_ok=True)
    lock_path = os.path.join(state_dir, "health_check.lock")
    with open(lock_path, "a+", encoding="utf-8") as lock_fh:
        try:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        try:
            return run_check(
                state_dir=state_dir,
                package_dir=package_dir,
                journal_path=journal_path,
                monitor_only=args.monitor_only,
            )
        finally:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


if __name__ == "__main__":
    raise SystemExit(main())
