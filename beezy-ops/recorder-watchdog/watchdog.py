#!/usr/bin/env python3
"""Standalone watchdog for the Kalshi RFQ tape recorder.

Checks GCS for recent `.jsonl` tape chunks across the current and previous UTC
date folders, alerts on confirmed stalls, and optionally resets the recorder VM
via the Compute Engine REST API.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from typing import Callable, Iterable, TextIO
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

AUTO_REBOOT = True
STALL_SECONDS = 600
RECHECK_WAIT_SECONDS = 180
REBOOT_COOLDOWN_SECONDS = 3600
RECOVERY_WAIT_SECONDS = 600
RECOVERY_POLL_INTERVAL_SECONDS = 60

BUCKET_PREFIX = "gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production"
INSTANCE_NAME = "kalshi-recorder-1"
INSTANCE_ZONE = "us-central1-a"
PROJECT_ID = "concrete-crow-445205-m4"
GCLOUD_BIN = os.path.expanduser("~/google-cloud-sdk/bin/gcloud")
STATE_FILENAME = "state.json"

CHICAGO_TZ = ZoneInfo("America/Chicago")

STATE_KEYS = (
    "last_seen_chunk_ts",
    "last_alert_ts",
    "last_reboot_ts",
    "stall_since_ts",
)


@dataclass(frozen=True)
class ChunkRecord:
    """Metadata for a single GCS object from `gcloud storage ls -l`."""

    name: str
    uri: str
    upload_ts: float
    size_bytes: int = 0


@dataclass(frozen=True)
class FolderListing:
    """Result of listing a single GCS UTC-date folder."""

    folder_url: str
    ok: bool
    records: tuple[ChunkRecord, ...] = ()
    error: str | None = None


def utc_date_folders(now: float, prefix: str = BUCKET_PREFIX) -> tuple[str, str]:
    """Return (current_utc_folder, previous_utc_folder) URLs for `now`."""
    current_date = datetime.fromtimestamp(now, tz=timezone.utc).date()
    previous_date = current_date - timedelta(days=1)
    base = prefix.rstrip("/")
    return (
        f"{base}/{current_date.isoformat()}/",
        f"{base}/{previous_date.isoformat()}/",
    )


def parse_iso_utc_timestamp(ts_str: str) -> float:
    """Parse an ISO-8601 UTC timestamp such as `2026-11-28T00:10:10Z` to epoch seconds."""
    normalized = ts_str.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def parse_ls_line(line: str) -> ChunkRecord | None:
    """Parse one line from `gcloud storage ls -l`.

    Returns None for blank lines, directory headers, and `TOTAL:` summary lines.
    Raises ValueError if a non-ignored line cannot be parsed.
    """
    stripped = line.strip()
    if not stripped:
        return None
    if stripped.startswith("TOTAL:"):
        return None
    if stripped.endswith(":") or stripped.endswith("/"):
        return None

    parts = stripped.split(maxsplit=2)
    if len(parts) != 3:
        raise ValueError(f"Unparseable listing line: {line!r}")

    size_str, ts_str, uri = parts
    try:
        size_bytes = int(size_str)
    except ValueError as exc:
        raise ValueError(f"Invalid size in listing line: {line!r}") from exc

    if not uri.startswith("gs://"):
        raise ValueError(f"Invalid GCS URI in listing line: {line!r}")

    try:
        upload_ts = parse_iso_utc_timestamp(ts_str)
    except ValueError as exc:
        raise ValueError(f"Invalid timestamp in listing line: {line!r}") from exc

    name = uri.rstrip("/").rsplit("/", 1)[-1]
    return ChunkRecord(name=name, uri=uri, upload_ts=upload_ts, size_bytes=size_bytes)


def parse_ls_output(stdout: str) -> list[ChunkRecord]:
    """Parse the full stdout of `gcloud storage ls -l` into ChunkRecord items."""
    records: list[ChunkRecord] = []
    for line in stdout.splitlines():
        record = parse_ls_line(line)
        if record is not None:
            records.append(record)
    return records


def newest_chunk(records: Iterable[ChunkRecord]) -> ChunkRecord | None:
    """Return the newest `.jsonl` ChunkRecord by upload timestamp, or None."""
    jsonl_records = [r for r in records if r.name.endswith(".jsonl")]
    if not jsonl_records:
        return None
    return max(jsonl_records, key=lambda r: (r.upload_ts, r.name))


def select_newest_across_folders(
    listings: Iterable[FolderListing],
) -> tuple[ChunkRecord | None, str | None]:
    """Pick the newest `.jsonl` chunk across folder listings.

    Returns `(chunk, None)` on success, or `(None, error_description)` if all
    listings failed or no `.jsonl` chunks were found.
    """
    listing_list = list(listings)
    ok_listings = [item for item in listing_list if item.ok]
    if not ok_listings:
        errors = [
            f"{item.folder_url}: {item.error or 'unknown error'}"
            for item in listing_list
        ]
        return None, "failed to list GCS folders (" + "; ".join(errors) + ")"

    all_records: list[ChunkRecord] = []
    for item in ok_listings:
        all_records.extend(item.records)

    chunk = newest_chunk(all_records)
    if chunk is None:
        failed = [
            f"{item.folder_url}: {item.error or 'unknown error'}"
            for item in listing_list
            if not item.ok
        ]
        detail = "no .jsonl chunk objects found"
        if failed:
            detail += " (other folder errors: " + "; ".join(failed) + ")"
        return None, detail

    return chunk, None


def chunk_age_seconds(chunk: ChunkRecord, now: float) -> float:
    """Return chunk age in seconds at `now`."""
    return now - chunk.upload_ts


def is_stale(age: float, stall_seconds: float = STALL_SECONDS) -> bool:
    """Return True strictly when `age > stall_seconds`."""
    return age > stall_seconds


def reboot_allowed(
    now: float,
    last_reboot_ts: float | None,
    auto_reboot: bool = AUTO_REBOOT,
    cooldown_seconds: float = REBOOT_COOLDOWN_SECONDS,
) -> bool:
    """Return True if auto-reboot is enabled and outside the cooldown window."""
    if not auto_reboot:
        return False
    if last_reboot_ts is None:
        return True
    return (now - last_reboot_ts) >= cooldown_seconds


def reboot_block_reason(
    now: float,
    last_reboot_ts: float | None,
    auto_reboot: bool = AUTO_REBOOT,
    cooldown_seconds: float = REBOOT_COOLDOWN_SECONDS,
) -> str | None:
    """Return a plain-language reason why reboot is blocked, or None if allowed."""
    if not auto_reboot:
        return "auto-reboot is disabled."
    if last_reboot_ts is not None:
        elapsed = now - last_reboot_ts
        if elapsed < cooldown_seconds:
            remaining = cooldown_seconds - elapsed
            return (
                f"reboot cooldown is active (last reboot {format_duration(elapsed)} ago, "
                f"{format_duration(remaining)} remaining)."
            )
    return None


def default_state() -> dict[str, float | None]:
    """Return a fresh state dictionary with all expected keys set to None."""
    return {key: None for key in STATE_KEYS}


def load_state(state_path: Path) -> dict[str, float | None]:
    """Load state from `state_path`, returning defaults if absent or invalid."""
    state = default_state()
    if not state_path.exists():
        return state
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return state
    if not isinstance(raw, dict):
        return state
    for key in STATE_KEYS:
        val = raw.get(key)
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            state[key] = float(val)
        else:
            state[key] = None
    return state


def save_state(state_path: Path, state: dict[str, float | None]) -> None:
    """Atomically write `state` to `state_path` via temp file + rename."""
    payload = {key: state.get(key) for key in STATE_KEYS}
    state_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{state_path.name}.",
        suffix=".tmp",
        dir=str(state_path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, state_path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def format_duration(seconds: float) -> str:
    """Format a duration in plain language (seconds under 1m, otherwise minutes)."""
    secs = max(0, round(seconds))
    if secs < 60:
        unit = "second" if secs == 1 else "seconds"
        return f"{secs} {unit}"
    mins = round(secs / 60)
    unit = "minute" if mins == 1 else "minutes"
    return f"{mins} {unit}"


def format_dual_ts(ts: float, reference_now: float | None = None) -> str:
    """Format an epoch timestamp in America/Chicago and UTC."""
    ct_dt = datetime.fromtimestamp(ts, tz=CHICAGO_TZ)
    utc_dt = datetime.fromtimestamp(ts, tz=timezone.utc)

    ct_clock = ct_dt.strftime("%I:%M %p").lstrip("0")
    ct_tz = ct_dt.tzname() or "CT"
    utc_clock = utc_dt.strftime("%H:%M UTC")

    include_ct_date = False
    include_utc_date = False
    if reference_now is not None:
        ref_ct = datetime.fromtimestamp(reference_now, tz=CHICAGO_TZ)
        ref_utc = datetime.fromtimestamp(reference_now, tz=timezone.utc)
        include_ct_date = ct_dt.date() != ref_ct.date()
        include_utc_date = utc_dt.date() != ref_utc.date()

    ct_part = (
        f"{ct_dt.strftime('%b %d')} {ct_clock} {ct_tz}"
        if include_ct_date
        else f"{ct_clock} {ct_tz}"
    )
    utc_part = (
        f"{utc_dt.strftime('%Y-%m-%d')} {utc_clock}"
        if include_utc_date
        else utc_clock
    )
    return f"{ct_part} ({utc_part})"


def format_selftest_ts(ts: float) -> str:
    """Format an exact timestamp with seconds in UTC and America/Chicago."""
    utc_dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    ct_dt = datetime.fromtimestamp(ts, tz=CHICAGO_TZ)
    ct_clock = ct_dt.strftime("%I:%M:%S %p").lstrip("0")
    ct_tz = ct_dt.tzname() or "CT"
    return (
        f"{utc_dt.strftime('%Y-%m-%d %H:%M:%S UTC')} "
        f"({ct_dt.strftime('%Y-%m-%d')} {ct_clock} {ct_tz})"
    )


def list_folder(
    folder_url: str,
    gcloud_bin: str = GCLOUD_BIN,
    timeout: int = 30,
) -> FolderListing:
    """Run `gcloud storage ls -l` on a single folder and parse its output."""
    try:
        proc = subprocess.run(
            [gcloud_bin, "storage", "ls", "-l", folder_url],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return FolderListing(
            folder_url=folder_url,
            ok=False,
            error=f"timed out after {timeout}s",
        )
    except OSError as exc:
        return FolderListing(
            folder_url=folder_url,
            ok=False,
            error=f"failed to run gcloud: {exc}",
        )

    if proc.returncode != 0:
        err_msg = (proc.stderr or proc.stdout or "").strip() or f"exit code {proc.returncode}"
        first_line = err_msg.splitlines()[0]
        return FolderListing(folder_url=folder_url, ok=False, error=first_line)

    try:
        records = parse_ls_output(proc.stdout)
    except ValueError as exc:
        return FolderListing(folder_url=folder_url, ok=False, error=str(exc))

    return FolderListing(folder_url=folder_url, ok=True, records=tuple(records))


def fetch_utc_folder_listings(
    now: float,
    prefix: str = BUCKET_PREFIX,
    gcloud_bin: str = GCLOUD_BIN,
) -> list[FolderListing]:
    """List both the current and previous UTC date folders."""
    current_url, previous_url = utc_date_folders(now, prefix=prefix)
    return [
        list_folder(current_url, gcloud_bin=gcloud_bin),
        list_folder(previous_url, gcloud_bin=gcloud_bin),
    ]


def get_access_token(gcloud_bin: str = GCLOUD_BIN, timeout: int = 30) -> str:
    """Obtain an OAuth2 access token from `gcloud auth print-access-token`."""
    try:
        proc = subprocess.run(
            [gcloud_bin, "auth", "print-access-token"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"gcloud auth print-access-token timed out after {timeout}s") from exc
    except OSError as exc:
        raise RuntimeError(f"failed to run gcloud auth print-access-token: {exc}") from exc

    if proc.returncode != 0:
        err_msg = (proc.stderr or proc.stdout or "").strip() or f"exit code {proc.returncode}"
        raise RuntimeError(f"gcloud auth print-access-token failed: {err_msg}")

    token = proc.stdout.strip()
    if not token:
        raise RuntimeError("gcloud auth print-access-token returned an empty token")
    return token


def trigger_instance_reset(
    project_id: str = PROJECT_ID,
    zone: str = INSTANCE_ZONE,
    instance: str = INSTANCE_NAME,
    gcloud_bin: str = GCLOUD_BIN,
    timeout: int = 30,
) -> None:
    """Issue a Compute Engine REST API reset for the recorder instance."""
    token = get_access_token(gcloud_bin=gcloud_bin, timeout=timeout)
    url = (
        f"https://compute.googleapis.com/compute/v1/projects/{project_id}"
        f"/zones/{zone}/instances/{instance}/reset"
    )
    req = urllib.request.Request(
        url,
        data=b"{}",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", None) or resp.getcode()
            if status < 200 or status >= 300:
                raise RuntimeError(f"reset API returned HTTP {status}")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"reset API returned HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"reset API request failed: {exc.reason}") from exc


def read_newest_chunk(
    now: float,
    fetch_listings: Callable[[float], Iterable[FolderListing]],
) -> tuple[ChunkRecord | None, str | None]:
    """Fetch listings for `now` and select the newest `.jsonl` chunk."""
    listings = list(fetch_listings(now))
    return select_newest_across_folders(listings)


def run_selftest(
    fetch_listings: Callable[[float], Iterable[FolderListing]] = fetch_utc_folder_listings,
    now_fn: Callable[[], float] = time.time,
    stdout: TextIO | None = None,
) -> int:
    """Run the read-only selftest path: no state writes, no sleeps, no reboots."""
    out = stdout if stdout is not None else sys.stdout
    now = now_fn()
    chunk, err = read_newest_chunk(now, fetch_listings)
    if err is not None or chunk is None:
        print(f"WATCHDOG_ERROR: {err}", file=out)
        return 2

    age = chunk_age_seconds(chunk, now)
    print(f"Newest chunk: {chunk.name}", file=out)
    print(f"Upload time:  {format_selftest_ts(chunk.upload_ts)}", file=out)
    print(f"Age:          {round(age)} seconds", file=out)
    return 0


def run_watchdog(
    fetch_listings: Callable[[float], Iterable[FolderListing]] = fetch_utc_folder_listings,
    now_fn: Callable[[], float] = time.time,
    sleep_fn: Callable[[float], None] = time.sleep,
    reset_fn: Callable[[], None] = trigger_instance_reset,
    state_path: Path | None = None,
    stdout: TextIO | None = None,
    auto_reboot: bool = AUTO_REBOOT,
    stall_seconds: float = STALL_SECONDS,
    recheck_wait_seconds: float = RECHECK_WAIT_SECONDS,
    reboot_cooldown_seconds: float = REBOOT_COOLDOWN_SECONDS,
    recovery_wait_seconds: float = RECOVERY_WAIT_SECONDS,
    recovery_poll_interval_seconds: float = RECOVERY_POLL_INTERVAL_SECONDS,
) -> int:
    """Execute one full watchdog cycle. Returns process exit code (0 or 2)."""
    out = stdout if stdout is not None else sys.stdout
    resolved_state_path = (
        state_path
        if state_path is not None
        else Path(__file__).resolve().parent / STATE_FILENAME
    )
    state = load_state(resolved_state_path)

    first_now = now_fn()
    chunk1, err1 = read_newest_chunk(first_now, fetch_listings)
    if err1 is not None or chunk1 is None:
        print(f"WATCHDOG_ERROR: {err1}", file=out)
        return 2

    age1 = chunk_age_seconds(chunk1, first_now)
    if not is_stale(age1, stall_seconds):
        state["last_seen_chunk_ts"] = chunk1.upload_ts
        state["stall_since_ts"] = None
        save_state(resolved_state_path, state)
        return 0

    sleep_fn(recheck_wait_seconds)
    recheck_now = now_fn()
    chunk2, err2 = read_newest_chunk(recheck_now, fetch_listings)
    if err2 is not None or chunk2 is None:
        print(
            f"WATCHDOG_ERROR: recheck failed after stale detection: {err2}",
            file=out,
        )
        return 2

    age2 = chunk_age_seconds(chunk2, recheck_now)
    if not is_stale(age2, stall_seconds):
        state["last_seen_chunk_ts"] = chunk2.upload_ts
        state["stall_since_ts"] = None
        save_state(resolved_state_path, state)
        return 0

    if state.get("stall_since_ts") is None:
        state["stall_since_ts"] = first_now
    state["last_seen_chunk_ts"] = chunk2.upload_ts
    state["last_alert_ts"] = recheck_now
    save_state(resolved_state_path, state)

    alert_line = (
        f"Tape recorder stopped banking. "
        f"Last chunk landed {format_dual_ts(chunk2.upload_ts, recheck_now)}, "
        f"{format_duration(age2)} ago."
    )

    if not reboot_allowed(
        recheck_now,
        state.get("last_reboot_ts"),
        auto_reboot=auto_reboot,
        cooldown_seconds=reboot_cooldown_seconds,
    ):
        reason = reboot_block_reason(
            recheck_now,
            state.get("last_reboot_ts"),
            auto_reboot=auto_reboot,
            cooldown_seconds=reboot_cooldown_seconds,
        )
        print(f"{alert_line} No reboot attempted: {reason}", file=out)
        return 0

    try:
        reset_fn()
    except Exception as exc:
        print(f"{alert_line} Reboot attempt failed: {exc}", file=out)
        return 0

    reboot_ts = now_fn()
    state["last_reboot_ts"] = reboot_ts
    save_state(resolved_state_path, state)

    pre_stall_ts = chunk2.upload_ts
    elapsed = 0.0
    recovered_chunk: ChunkRecord | None = None
    recovered_now = reboot_ts

    while elapsed < recovery_wait_seconds:
        wait_step = min(recovery_poll_interval_seconds, recovery_wait_seconds - elapsed)
        sleep_fn(wait_step)
        elapsed += wait_step
        poll_now = now_fn()
        poll_chunk, poll_err = read_newest_chunk(poll_now, fetch_listings)
        if poll_err is None and poll_chunk is not None and poll_chunk.upload_ts > pre_stall_ts:
            recovered_chunk = poll_chunk
            recovered_now = poll_now
            break

    if recovered_chunk is not None:
        total_gap = recovered_chunk.upload_ts - pre_stall_ts
        state["last_seen_chunk_ts"] = recovered_chunk.upload_ts
        state["stall_since_ts"] = None
        save_state(resolved_state_path, state)
        print(
            f"{alert_line} Reboot issued at {format_dual_ts(reboot_ts, recovered_now)}. "
            f"Banking resumed at {format_dual_ts(recovered_chunk.upload_ts, recovered_now)}. "
            f"Total gap {format_duration(total_gap)}.",
            file=out,
        )
    else:
        end_now = now_fn()
        print(
            f"{alert_line} Reboot issued at {format_dual_ts(reboot_ts, end_now)}, "
            f"but banking has NOT resumed within {format_duration(recovery_wait_seconds)}. "
            f"A human needs to look.",
            file=out,
        )
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Watchdog for the Kalshi RFQ tape recorder GCS output.",
    )
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="Run only the GCS read path and print the newest chunk, upload time, and age.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    if args.selftest:
        return run_selftest()
    return run_watchdog()


if __name__ == "__main__":
    sys.exit(main())
