#!/usr/bin/env python3
"""
bestbook-witness-rs/tape_retention_cap.py -- tape retention cap
(Luc's decision, 2026-12-28 23:42 CT: "Cap the tape stores at a
fixed size, oldest rolls go first").

Companion to tape_compress_sweep.py. The sweep imports and calls
enforce_cap() at the end of every clean run, while it still holds
the sweep lock, so retention can never race a compression. This
module also runs standalone (it takes the same lock itself).

Rule:
  * The combined size of all canonical compressed rolls
    (bestbook_books.jsonl.<UTC stamp>.jsonl.gz) across the two
    production tape stores is capped at TAPE_CAP_BYTES.
  * If the total exceeds the cap, delete oldest rolls first,
    ordered by roll stamp across BOTH stores, until the total is
    at or under the cap.
  * Never deleted:
      - uncompressed (.jsonl) rolls -- they go through the sweep's
        verified compression first;
      - the live file (bestbook_books.jsonl, no stamp);
      - a compressed roll whose raw .jsonl twin still exists
        (the sweep retires the raw only after byte-for-byte
        verification, so a surviving twin means "not verified");
      - .truncated-* asides and .part files (not canonical rolls);
      - the newest compressed roll in each store;
      - any roll modified in the last MIN_AGE_S seconds;
      - anything outside the two tape stores.
  * Fail closed: the manifest must open for append before any
    deletion; each deletion is written to the manifest and
    fsynced BEFORE the file is unlinked; the first failure of
    any kind stops the run with a loud RETENTION_FAIL log line.
    Nothing fails silently.

Cap arithmetic (census 2026-12-29T05:45Z, see
beezy-docs/TAPE-RETENTION-CAP-2026-12-28.md):
  compressed footprint  116,212,545,763 B = 108.23 GiB (3,128 rolls)
  recent growth (roll-stamp days Dec 22-28)  52.79 GiB / 7 d
                                             = 7.54 GiB/day
  window Dec 29 -> Jan 20, 2027 reads        22 days
  margin                                     22 x 7.54 = 165.9 GiB
  cap = 108.23 + 166.77 = 275 GiB = 295,279,001,600 B
The cap is sized to bind growth right around the Jan 20 reads,
not to cut into banked history now. Luc can tighten it.

Manifest: live/tape_retention_manifest.jsonl, one JSON object per
line: a "run" record for every enforcement pass, one "delete"
record per deleted roll (path, bytes, roll stamp, covered-from
stamp, deleted_at, totals before/after).

Exit codes (standalone): 0 = enforced or under cap;
3 = failure (stopped, see log); 4 = another sweep holds the lock.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SUPERVISOR_LOG = os.path.join(HERE, "live", "supervisor.log")
LOCK_PATH = os.path.join(HERE, "live", ".sweep.lock")
MANIFEST_PATH = os.path.join(HERE, "live", "tape_retention_manifest.jsonl")
_BEEZY = os.path.dirname(HERE)
DEFAULT_DIRS = [
    os.path.join(_BEEZY, "live-odds-measurement"),
    os.path.join(_BEEZY, "live-sniper-signals", "nba"),
]
GZ_RE = re.compile(r"^bestbook_books\.jsonl\.(\d{8}T\d{6}Z)\.jsonl\.gz$")
TAPE_CAP_BYTES = 275 * 1024**3  # 295,279,001,600 B; arithmetic above
MIN_AGE_S = 900                  # do not touch a roll modified this recently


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


def list_rolls(dirs: list[str]) -> list[dict]:
    """All canonical compressed rolls in the stores, with metadata."""
    rolls: list[dict] = []
    for d in dirs:
        try:
            names = os.listdir(d)
        except OSError:
            continue
        nameset = set(names)
        stamped = []
        for name in names:
            m = GZ_RE.match(name)
            if not m:
                continue
            p = os.path.join(d, name)
            try:
                st = os.stat(p)
            except OSError:
                continue
            stamped.append({
                "path": p,
                "dir": d,
                "stamp": m.group(1),
                "bytes": st.st_size,
                "mtime": st.st_mtime,
                "raw_twin_exists": (name[:-3] in nameset),  # strip ".gz"
                "covers_from": None,
            })
        stamped.sort(key=lambda r: r["stamp"])
        for i, r in enumerate(stamped):
            if i > 0:
                r["covers_from"] = stamped[i - 1]["stamp"]
        rolls.extend(stamped)
    return rolls


def enforce_cap(dirs: list[str] | None = None,
                cap_bytes: int = TAPE_CAP_BYTES) -> dict:
    """Enforce the cap. Caller must hold the sweep lock (the sweep
    does; the standalone main takes it). Returns a result dict."""
    dirs = dirs or DEFAULT_DIRS
    rolls = list_rolls(dirs)
    total = sum(r["bytes"] for r in rolls)
    result = {"total_before": total, "cap_bytes": cap_bytes,
              "deleted": [], "total_after": total}
    run_rec = {"event": "run", "at": _ts(), "cap_bytes": cap_bytes,
               "total_before": total, "rolls": len(rolls)}

    # Fail closed: manifest must be writable before anything else.
    try:
        manifest = open(MANIFEST_PATH, "a")
    except OSError as exc:
        log(f"RETENTION_FAIL manifest_unwritable {MANIFEST_PATH} {exc} "
            f"(nothing deleted)")
        result["error"] = f"manifest unwritable: {exc}"
        return result

    with manifest:
        def emit(rec: dict) -> None:
            manifest.write(json.dumps(rec) + "\n")
            manifest.flush()
            os.fsync(manifest.fileno())

        emit(run_rec)
        if total <= cap_bytes:
            log(f"RETENTION_OK total={total} cap={cap_bytes} "
                f"under_cap deleted=0")
            emit({"event": "run_end", "at": _ts(), "deleted": 0,
                  "total_after": total})
            return result

        now = time.time()
        newest_per_dir = {}
        for r in rolls:
            cur = newest_per_dir.get(r["dir"])
            if cur is None or r["stamp"] > cur["stamp"]:
                newest_per_dir[r["dir"]] = r
        protected = {r["path"] for r in newest_per_dir.values()}

        def eligible(r: dict) -> bool:
            if r["raw_twin_exists"]:
                return False
            if r["path"] in protected:
                return False
            if now - r["mtime"] < MIN_AGE_S:
                return False
            return True

        candidates = sorted((r for r in rolls if eligible(r)),
                            key=lambda r: r["stamp"])
        running = total
        for r in candidates:
            if running <= cap_bytes:
                break
            rec = {"event": "delete", "path": r["path"],
                   "bytes": r["bytes"], "roll_stamp": r["stamp"],
                   "covers_from": r["covers_from"],
                   "covers_to": r["stamp"], "deleted_at": _ts(),
                   "total_before_run": total,
                   "total_after_this_deletion": running - r["bytes"],
                   "cap_bytes": cap_bytes}
            try:
                emit(rec)  # logged + fsynced BEFORE the unlink
                os.unlink(r["path"])
            except OSError as exc:
                log(f"RETENTION_FAIL {r['path']} {exc} "
                    f"(stopping; remaining rolls untouched)")
                result["error"] = str(exc)
                emit({"event": "run_end", "at": _ts(),
                      "deleted": len(result["deleted"]),
                      "total_after": running, "error": str(exc)})
                return result
            running -= r["bytes"]
            result["deleted"].append(rec)
            log(f"RETENTION_DELETE {r['path']} bytes={r['bytes']} "
                f"roll={r['stamp']} total_now={running} cap={cap_bytes}")
        result["total_after"] = running
        emit({"event": "run_end", "at": _ts(),
              "deleted": len(result["deleted"]), "total_after": running})
        if running > cap_bytes:
            log(f"RETENTION_FAIL still_over_cap total={running} "
                f"cap={cap_bytes} (no eligible rolls left; nothing "
                f"further deleted)")
            result["error"] = "still over cap: no eligible rolls left"
        else:
            log(f"RETENTION_DONE deleted={len(result['deleted'])} "
                f"total_before={total} total_after={running} "
                f"cap={cap_bytes}")
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dirs", nargs="*", default=None)
    ap.add_argument("--wait-lock", type=int, default=0, metavar="SEC",
                    help="retry the sweep lock for up to SEC seconds")
    args = ap.parse_args()

    os.makedirs(os.path.dirname(LOCK_PATH), exist_ok=True)
    lock_fh = open(LOCK_PATH, "w")
    deadline = time.time() + max(0, args.wait_lock)
    while True:
        try:
            fcntl.flock(lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            if time.time() >= deadline:
                log("RETENTION_SKIP another sweep holds the lock")
                return 4
            time.sleep(20)
    result = enforce_cap(args.dirs)
    return 3 if result.get("error") else 0


if __name__ == "__main__":
    sys.exit(main())
