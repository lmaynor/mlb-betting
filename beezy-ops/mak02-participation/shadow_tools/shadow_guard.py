#!/usr/bin/env python3
"""OPS-226 S2 pure-speed Step 4: live shadow contention monitor (`shadow_guard.py`).

Every 60 s (configurable via `--interval-s`) checks:
  (a) Live runner status file (`~/workspace/beezy/mak02-participation-s2/runner_status.json`)
      is fresh and `state == "RUNNING"`.
  (b) Rate-broker `status` op over UDS: live consumer `ops226_s2` denied count
      and any 429s since shadow start (baseline snapshot taken at start).
  (c) Live funnel recent decision latency (last 10 min median
      `decision_latency_ms` from `funnel.sqlite3`, opened strictly read-only)
      vs pre-shadow baseline snapshot.

If any check trips (live 429 attributable after shadow start, runner not
RUNNING / stale, or live median service > 2x baseline), writes
`<shadow_dir>/SHADOW_ABORT.json` with the reason and exits nonzero. Prints one
line per check per cycle to its log (and stdout).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import socket
import sqlite3
import statistics
import sys
import time
from typing import Any
import urllib.parse

DEFAULT_LIVE_DIR = "~/workspace/beezy/mak02-participation-s2"
DEFAULT_SHADOW_DIR = "~/workspace/beezy/mak02-participation-s2-shadow"
DEFAULT_BROKER_SOCKET = "/home/hatch/workspace/beezy/kalshi-rate-broker/kalshi_rate_broker.sock"
LIVE_CONSUMER_ID = "ops226_s2"
ABORT_FILENAME = "SHADOW_ABORT.json"


def _utc_iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def query_broker_status(socket_path: str, timeout_s: float = 2.0) -> dict[str, Any]:
    """Send `{"op":"status"}` to the rate broker UDS and return the parsed dict."""
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout_s)
        sock.connect(str(socket_path))
        sock.sendall(b'{"op":"status"}\n')
        buf = b""
        while b"\n" not in buf:
            chunk = sock.recv(8192)
            if not chunk:
                break
            buf += chunk
        if not buf:
            raise RuntimeError("empty response from rate broker status op")
        line = buf.split(b"\n", 1)[0]
        data = json.loads(line.decode("utf-8"))
        if not isinstance(data, dict):
            raise RuntimeError(f"unexpected broker status payload type: {type(data).__name__}")
        return data
    finally:
        try:
            sock.close()
        except OSError:
            pass


def read_live_runner_status(status_path: str | Path) -> dict[str, Any]:
    return json.loads(Path(status_path).read_text(encoding="utf-8"))


def query_recent_median_latency_ms(
    funnel_db_path: str | Path,
    *,
    now: float,
    window_s: float = 600.0,
) -> tuple[float | None, int]:
    """Read median `decision_latency_ms` over `[now - window_s, now]` strictly read-only."""
    abs_path = os.path.abspath(os.path.expanduser(str(funnel_db_path)))
    quoted = urllib.parse.quote(abs_path, safe="/")
    conn = sqlite3.connect(f"file:{quoted}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            """
            SELECT decision_latency_ms
            FROM funnel_rfqs
            WHERE received_ts >= ? AND received_ts <= ?
              AND decision_latency_ms IS NOT NULL
            """,
            (float(now) - float(window_s), float(now)),
        ).fetchall()
    finally:
        conn.close()
    vals = [float(r[0]) for r in rows if r[0] is not None]
    if not vals:
        return None, 0
    return float(statistics.median(vals)), len(vals)


def take_baseline(
    *,
    broker_socket: str,
    funnel_db_path: str | Path,
    consumer_id: str = LIVE_CONSUMER_ID,
    window_s: float = 600.0,
    now: float | None = None,
    override_median_ms: float | None = None,
) -> dict[str, Any]:
    """Snapshot broker counters and pre-shadow live median service latency."""
    ts = time.time() if now is None else float(now)
    broker = query_broker_status(broker_socket)
    denied = int((broker.get("denied_by_consumer") or {}).get(consumer_id, 0))
    n429 = int((broker.get("429s_by_consumer") or {}).get(consumer_id, 0))
    if override_median_ms is not None:
        med_ms: float | None = float(override_median_ms)
        med_n = -1
    else:
        med_ms, med_n = query_recent_median_latency_ms(funnel_db_path, now=ts, window_s=window_s)
    return {
        "ts": ts,
        "utc": _utc_iso(ts),
        "consumer_id": consumer_id,
        "broker_denied_baseline": denied,
        "broker_429_baseline": n429,
        "broker_last_429_age_s": broker.get("last_429_age_s"),
        "funnel_median_latency_ms_baseline": med_ms,
        "funnel_baseline_sample_count": med_n,
        "window_s": float(window_s),
    }


def evaluate_cycle(
    *,
    baseline: dict[str, Any],
    runner_status: dict[str, Any] | None,
    runner_err: str | None,
    broker_status: dict[str, Any] | None,
    broker_err: str | None,
    recent_median_ms: float | None,
    recent_count: int,
    funnel_err: str | None,
    now: float,
    max_status_age_s: float = 180.0,
    latency_mult_threshold: float = 2.0,
) -> dict[str, Any]:
    """Evaluate all three contention checks and return structured result + trip reasons."""
    trips: list[str] = []
    checks: dict[str, dict[str, Any]] = {}
    start_ts = float(baseline["ts"])
    consumer_id = str(baseline.get("consumer_id") or LIVE_CONSUMER_ID)

    # (a) Live runner status freshness and state == RUNNING.
    if runner_err is not None or runner_status is None:
        trips.append(f"runner_status_unreadable: {runner_err}")
        checks["runner"] = {"ok": False, "detail": f"error={runner_err}"}
    else:
        state = str(runner_status.get("state") or "")
        r_ts = runner_status.get("ts")
        age_s = (now - float(r_ts)) if isinstance(r_ts, (int, float)) else None
        if state != "RUNNING":
            trips.append(f"runner_not_running: state={state!r}")
        elif age_s is None or age_s > max_status_age_s:
            trips.append(f"runner_status_stale: age_s={age_s}")
        ok = (state == "RUNNING") and (age_s is not None and age_s <= max_status_age_s)
        checks["runner"] = {
            "ok": ok,
            "state": state,
            "age_s": round(age_s, 1) if age_s is not None else None,
            "detail": f"state={state} age_s={age_s:.1f}" if age_s is not None else f"state={state} age_s=None",
        }

    # (b) Broker status: live consumer denied count & any 429s after shadow start.
    if broker_err is not None or broker_status is None:
        checks["broker"] = {"ok": False, "detail": f"error={broker_err}"}
        trips.append(f"broker_status_unreadable: {broker_err}")
    else:
        denied_now = int((broker_status.get("denied_by_consumer") or {}).get(consumer_id, 0))
        n429_now = int((broker_status.get("429s_by_consumer") or {}).get(consumer_id, 0))
        denied_delta = denied_now - int(baseline.get("broker_denied_baseline", 0))
        n429_delta = n429_now - int(baseline.get("broker_429_baseline", 0))
        last_429_age = broker_status.get("last_429_age_s")
        recent_429_after_start = (
            isinstance(last_429_age, (int, float))
            and (now - float(last_429_age)) > start_ts + 0.5
        )
        ok = n429_delta <= 0
        if n429_delta > 0:
            trips.append(
                f"live_429_after_shadow_start: consumer={consumer_id} delta_429={n429_delta}"
            )
        elif recent_429_after_start:
            # Global broker 429 occurred after shadow start; log it clearly on the broker line.
            pass
        checks["broker"] = {
            "ok": ok,
            "consumer_id": consumer_id,
            "denied_now": denied_now,
            "denied_delta": denied_delta,
            "n429_now": n429_now,
            "n429_delta": n429_delta,
            "last_429_age_s": last_429_age,
            "detail": (
                f"consumer={consumer_id} denied={denied_now}(+{denied_delta}) "
                f"429={n429_now}(+{n429_delta}) last_429_age_s={last_429_age}"
            ),
        }

    # (c) Live funnel recent median decision latency vs baseline (> 2x trips).
    base_med = baseline.get("funnel_median_latency_ms_baseline")
    if funnel_err is not None:
        checks["latency"] = {"ok": False, "detail": f"error={funnel_err}"}
        trips.append(f"funnel_unreadable: {funnel_err}")
    else:
        tripped_lat = False
        ratio: float | None = None
        if (
            recent_median_ms is not None
            and isinstance(base_med, (int, float))
            and float(base_med) > 0.0
        ):
            ratio = float(recent_median_ms) / float(base_med)
            if ratio > float(latency_mult_threshold):
                tripped_lat = True
                trips.append(
                    f"live_latency_regression: median_ms={recent_median_ms:.2f} "
                    f"baseline_ms={float(base_med):.2f} ratio={ratio:.2f}x"
                )
        checks["latency"] = {
            "ok": not tripped_lat,
            "recent_median_ms": round(recent_median_ms, 2) if recent_median_ms is not None else None,
            "recent_count": recent_count,
            "baseline_median_ms": round(float(base_med), 2) if isinstance(base_med, (int, float)) else None,
            "ratio": round(ratio, 3) if ratio is not None else None,
            "detail": (
                f"median_ms={recent_median_ms if recent_median_ms is None else f'{recent_median_ms:.2f}'} "
                f"n={recent_count} baseline_ms={base_med if base_med is None else f'{float(base_med):.2f}'} "
                f"ratio={ratio if ratio is None else f'{ratio:.2f}x'}"
            ),
        }

    return {
        "ts": now,
        "utc": _utc_iso(now),
        "tripped": len(trips) > 0,
        "reasons": trips,
        "reason": "; ".join(trips) if trips else None,
        "checks": checks,
    }


def write_abort_file(shadow_dir: Path, payload: dict[str, Any]) -> Path:
    shadow_dir.mkdir(parents=True, exist_ok=True)
    abort_path = shadow_dir / ABORT_FILENAME
    abort_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return abort_path


def _emit_line(line: str, log_fh: Any | None) -> None:
    print(line, flush=True)
    if log_fh is not None:
        log_fh.write(line + "\n")
        log_fh.flush()


def run_guard(
    *,
    live_dir: str | Path = DEFAULT_LIVE_DIR,
    shadow_dir: str | Path = DEFAULT_SHADOW_DIR,
    broker_socket: str = DEFAULT_BROKER_SOCKET,
    consumer_id: str = LIVE_CONSUMER_ID,
    interval_s: float = 60.0,
    max_status_age_s: float = 180.0,
    window_s: float = 600.0,
    latency_mult_threshold: float = 2.0,
    override_baseline_median_ms: float | None = None,
    log_path: str | Path | None = None,
    once: bool = False,
) -> int:
    ldir = Path(live_dir).expanduser().resolve()
    sdir = Path(shadow_dir).expanduser().resolve()
    status_path = ldir / "runner_status.json"
    funnel_path = ldir / "funnel.sqlite3"
    sdir.mkdir(parents=True, exist_ok=True)

    log_fh = open(log_path, "a", encoding="utf-8") if log_path else None
    try:
        baseline = take_baseline(
            broker_socket=broker_socket,
            funnel_db_path=funnel_path,
            consumer_id=consumer_id,
            window_s=window_s,
            override_median_ms=override_baseline_median_ms,
        )
        _emit_line(
            f"[{baseline['utc']}] BASELINE consumer={consumer_id} "
            f"denied={baseline['broker_denied_baseline']} "
            f"429={baseline['broker_429_baseline']} "
            f"median_ms={baseline['funnel_median_latency_ms_baseline']} "
            f"n={baseline['funnel_baseline_sample_count']}",
            log_fh,
        )

        while True:
            now = time.time()
            runner_status = None
            runner_err = None
            try:
                runner_status = read_live_runner_status(status_path)
            except Exception as exc:  # noqa: BLE001
                runner_err = repr(exc)

            broker_status = None
            broker_err = None
            try:
                broker_status = query_broker_status(broker_socket)
            except Exception as exc:  # noqa: BLE001
                broker_err = repr(exc)

            recent_med = None
            recent_n = 0
            funnel_err = None
            try:
                recent_med, recent_n = query_recent_median_latency_ms(
                    funnel_path, now=now, window_s=window_s
                )
            except Exception as exc:  # noqa: BLE001
                funnel_err = repr(exc)

            result = evaluate_cycle(
                baseline=baseline,
                runner_status=runner_status,
                runner_err=runner_err,
                broker_status=broker_status,
                broker_err=broker_err,
                recent_median_ms=recent_med,
                recent_count=recent_n,
                funnel_err=funnel_err,
                now=now,
                max_status_age_s=max_status_age_s,
                latency_mult_threshold=latency_mult_threshold,
            )

            # One line per check per cycle.
            for key in ("runner", "broker", "latency"):
                chk = result["checks"][key]
                verdict = "OK" if chk["ok"] else "TRIP"
                _emit_line(f"[{result['utc']}] CHECK {key} {verdict} {chk['detail']}", log_fh)

            if result["tripped"]:
                abort_payload = {
                    **result,
                    "baseline": baseline,
                }
                abort_path = write_abort_file(sdir, abort_payload)
                _emit_line(f"[{result['utc']}] ABORT written={abort_path} reason={result['reason']}", log_fh)
                return 1

            if once:
                return 0
            time.sleep(max(1.0, float(interval_s)))
    finally:
        if log_fh is not None:
            log_fh.close()


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="OPS-226 S2 live shadow contention guard")
    p.add_argument("--live-dir", default=DEFAULT_LIVE_DIR)
    p.add_argument("--shadow-dir", default=DEFAULT_SHADOW_DIR)
    p.add_argument("--broker-socket", default=DEFAULT_BROKER_SOCKET)
    p.add_argument("--consumer-id", default=LIVE_CONSUMER_ID)
    p.add_argument("--interval-s", type=float, default=60.0)
    p.add_argument("--max-status-age-s", type=float, default=180.0)
    p.add_argument("--window-s", type=float, default=600.0)
    p.add_argument("--latency-mult-threshold", type=float, default=2.0)
    p.add_argument("--baseline-median-ms", type=float, default=None)
    p.add_argument("--log", default=None, help="Optional append log file path")
    p.add_argument("--once", action="store_true", help="Run a single check cycle and exit")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    return run_guard(
        live_dir=args.live_dir,
        shadow_dir=args.shadow_dir,
        broker_socket=args.broker_socket,
        consumer_id=args.consumer_id,
        interval_s=args.interval_s,
        max_status_age_s=args.max_status_age_s,
        window_s=args.window_s,
        latency_mult_threshold=args.latency_mult_threshold,
        override_baseline_median_ms=args.baseline_median_ms,
        log_path=args.log,
        once=bool(args.once),
    )


if __name__ == "__main__":
    raise SystemExit(main())
