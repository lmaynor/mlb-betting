#!/usr/bin/env python3
"""
bestbook-witness-rs/tape_compress_sweep.py -- OPS-232 tape
compression sweep (Luc-adopted policy, 2026-12-27).

Independent of the roll. Finds rotated BestBook tape files
(bestbook_books.jsonl.<UTC stamp>.jsonl) in the production tape
stores that still sit uncompressed, compresses each one, verifies
the compressed copy byte-for-byte against the original (sha256 of
the original vs sha256 of the decompressed copy), and only then
deletes the .jsonl.

Rules (binding):
  * Never trust an existing .gz twin: at least one on disk is a
    truncated gzip left by a killed background gzip. A twin is
    used only if it verifies byte-for-byte; if it fails, it is
    renamed aside (bytes preserved, never deleted) to
    <twin>.truncated-<stamp> and a fresh copy is compressed to a
    non-colliding name, verified, and moved into the canonical
    <name>.gz place.
  * A .jsonl is deleted only after a compressed copy of it has
    been produced (or found) AND verified in this run.
  * One file at a time, ascending size (quick wins first, and the
    freed space builds headroom for the large files).
  * Stops at the first failure (quota, I/O, verify mismatch) and
    logs a visible SWEEP_FAIL / GZIP_FAIL line to supervisor.log;
    nothing fails silently.
  * Refuses to start a file when free space on the store is under
    MIN_FREE_BYTES (a gzip needs room for its output while the
    original still occupies its space).

Runs outside the ops-232-witness control group: the supervisor
launches it with systemd-run (transient unit), and the manual
relief run uses systemd-run too, so a witness-unit restart cannot
kill an in-flight compression the way it killed the old
`nohup gzip &` children (KillMode=control-group).

Usage:
  tape_compress_sweep.py                 # sweep all default dirs
  tape_compress_sweep.py --one PATH      # single rotated file
  tape_compress_sweep.py --dirs D1 D2    # explicit dirs

Exit codes: 0 = all candidates done or none pending; 3 = a file
failed (run stopped); 4 = another sweep holds the lock.
"""

from __future__ import annotations

import argparse
import fcntl
import gzip
import hashlib
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
SUPERVISOR_LOG = os.path.join(HERE, "live", "supervisor.log")
LOCK_PATH = os.path.join(HERE, "live", ".sweep.lock")
_BEEZY = os.path.dirname(HERE)  # tape stores are siblings of this project dir
DEFAULT_DIRS = [
    os.path.join(_BEEZY, "live-odds-measurement"),
    os.path.join(_BEEZY, "live-sniper-signals", "nba"),
]
ROTATED_RE = re.compile(r"^bestbook_books\.jsonl\.\d{8}T\d{6}Z\.jsonl$")
MIN_AGE_S = 300          # do not touch a rotation younger than this
MIN_FREE_BYTES = 2 * 1024**3
GZIP_LEVEL = "1"         # relief speed; observed ratio ~15-18:1 on this tape


def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg: str) -> None:
    line = f"[{_ts()}] {msg}"
    print(line, flush=True)
    try:
        with open(SUPERVISOR_LOG, "a") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def sha256_of_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_of_gzip_stream(path: str) -> str:
    h = hashlib.sha256()
    with gzip.open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_gz(gz_path: str, want_sha256: str) -> bool:
    """True iff gz_path fully decompresses to bytes hashing to want."""
    try:
        return sha256_of_gzip_stream(gz_path) == want_sha256
    except (OSError, EOFError):
        return False


def compress_to(src: str, dst_part: str) -> None:
    """gzip -1 src -> dst_part via the gzip CLI (fast, streams)."""
    with open(dst_part, "wb") as out:
        proc = subprocess.run(
            ["gzip", "-" + GZIP_LEVEL, "-c", src],
            stdout=out, stderr=subprocess.PIPE,
        )
    if proc.returncode != 0:
        raise OSError(
            f"gzip exited {proc.returncode}: "
            f"{proc.stderr.decode(errors='replace').strip()[-300:]}"
        )


def process_one(path: str) -> bool:
    """Compress + verify + retire one rotated .jsonl. True on success."""
    size = os.path.getsize(path)
    free = shutil.disk_usage(os.path.dirname(path)).free
    if free < MIN_FREE_BYTES:
        log(f"SWEEP_FAIL {path} reason=low_free_space free={free} "
            f"(refusing to start; F7 space check)")
        return False
    log(f"SWEEP_BEGIN {path} bytes={size}")
    t0 = time.time()
    try:
        want = sha256_of_file(path)
    except OSError as exc:
        log(f"SWEEP_FAIL {path} reason=hash_original_failed {exc}")
        return False

    twin = path + ".gz"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    if os.path.exists(twin):
        if verify_gz(twin, want):
            gz_size = os.path.getsize(twin)
            os.unlink(path)
            log(f"SWEEP_OK_EXISTING {path} bytes={size} gz_bytes={gz_size} "
                f"freed={size - gz_size} secs={time.time() - t0:.0f} "
                f"(pre-existing twin verified byte-for-byte)")
            return True
        # Twin is bad (truncated/corrupt). Preserve its bytes under a
        # side name, then compress fresh into the canonical place.
        aside = f"{twin}.truncated-{stamp}"
        os.rename(twin, aside)
        log(f"SWEEP_TWIN_BAD {twin} failed verification; preserved as {aside}")

    part = twin + ".part"
    try:
        compress_to(path, part)
    except OSError as exc:
        log(f"GZIP_FAIL {path} reason=compress_failed {exc}")
        try:
            os.unlink(part)
        except OSError:
            pass
        return False
    if not verify_gz(part, want):
        log(f"GZIP_FAIL {path} reason=verify_mismatch_after_compress")
        try:
            os.unlink(part)
        except OSError:
            pass
        return False
    os.rename(part, twin)
    gz_size = os.path.getsize(twin)
    os.unlink(path)
    log(f"SWEEP_OK {path} bytes={size} gz_bytes={gz_size} "
        f"freed={size - gz_size} secs={time.time() - t0:.0f}")
    return True


def candidates(dirs: list[str]) -> list[str]:
    found: list[str] = []
    now = time.time()
    for d in dirs:
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for name in names:
            if not ROTATED_RE.match(name):
                continue
            p = os.path.join(d, name)
            try:
                st = os.stat(p)
            except OSError:
                continue
            if now - st.st_mtime < MIN_AGE_S:
                continue
            found.append(p)
    found.sort(key=lambda p: os.path.getsize(p))
    return found


def _enforce_retention() -> None:
    """Retention cap (Luc, 2026-12-28): after a clean sweep, while
    this process still holds the sweep lock, delete oldest
    compressed rolls beyond the fixed cap. Lives in
    tape_retention_cap.py; failures are logged there and here,
    never silent, and never change the sweep's own exit code."""
    try:
        import tape_retention_cap
        tape_retention_cap.enforce_cap()
    except Exception as exc:  # noqa: BLE001 - must surface, not crash
        log(f"RETENTION_FAIL sweep_hook_exception {exc}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--one", metavar="PATH")
    ap.add_argument("--dirs", nargs="*", default=None)
    args = ap.parse_args()

    os.makedirs(os.path.dirname(LOCK_PATH), exist_ok=True)
    lock_fh = open(LOCK_PATH, "w")
    try:
        fcntl.flock(lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log("SWEEP_SKIP another sweep holds the lock")
        return 4

    if args.one:
        targets = [args.one]
    else:
        targets = candidates(args.dirs or DEFAULT_DIRS)
    if not targets:
        log("SWEEP_IDLE no uncompressed rotations pending")
        _enforce_retention()
        return 0
    log(f"SWEEP_RUN files={len(targets)}")
    for path in targets:
        if not os.path.exists(path):
            continue
        if not process_one(path):
            log(f"SWEEP_STOP stopped at {path}; remaining files untouched")
            return 3
    log("SWEEP_DONE all pending rotations compressed and verified")
    _enforce_retention()
    return 0


if __name__ == "__main__":
    sys.exit(main())
