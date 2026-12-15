#!/usr/bin/env python3
"""Restart-window labeling (OPS-79, Dec 7, 2026; re-keyed by the
owner's OPS-81 ruling, Dec 7, 2026; widened by the owner's OPS-84
ruling, Dec 7, 2026).

The machine is a systemd-nspawn container that restarts about every
2 hours (host-side lifecycle, not an incident). Every restart — and
every manual supervisor restart — guarantees a raw-stream stall,
which INV-11 turns into a no-witness window by design.

OPS-79 first labeled rows within +/-5 min of a container *boot*
(fleet/boots.jsonl). Its acceptance replay showed that window
captures only 8.2% of the FIRE_NO_WITNESS mass: the mass follows
*process restarts* (writer/desk, manual or boot-driven) with a
~25-40 min recovery tail, and the big Dec 7 07Z cluster traced to a
manual restart 38 min before the boot, not to the boot itself.

The owner's OPS-81 ruling re-keys the window on process starts:

    [start - 300 s, start + 2700 s)   for every writer/desk start

OPS-81's acceptance then showed two measured cluster classes still
outside that window: the pre-boot teardown stalls (rows written
while the witness was already stalling as the container was being
torn down, up to ~22 min before the following process start) and a
recovery cluster running past the +45 min close (up to ~76 min
after the governing start). The owner's OPS-84 ruling (Dec 7, 2026,
09:15 CT) widens the window to cover both, sized from those
measured positions:

    [start - 1800 s, start + 4800 s)   for every writer/desk start

The mechanism is unchanged: excluded rows are labeled and counted
in the consumers' stats, never silently dropped.

This module is the single source of truth for that window. It is
used by:

  * desk.py — stamps each decision row with ``reboot_window`` at
    write time (additive field; no existing field changes value);
  * decision_drift_guard.py — excludes restart-window rows from
    the F2 trailing-3h share denominator (cumulative share keeps
    them, labeled);
  * build_executor_feed.py — excludes restart-window VERIFIED rows
    from the executor feed, labeled in the build stats.

Start times come from fleet/process_starts.jsonl, the maintained
record built by fleet/build_process_starts.py from the supervisors'
own logs (desk starts exact from the desk log; witness starts
estimated and bracketed from the witness log — see that file).
Rows that predate the flag are derived the same way from their
``ts``/``t`` timestamp; an explicit boolean ``reboot_window`` field
stamped by the desk wins over derivation.

The loader never raises: a missing, unreadable, or torn starts file
yields an empty start list (no rows flagged) rather than failing
the caller. Start times are cached and re-read when the file's
mtime changes, since restarts accrue ~11/day and the desk is
long-lived. (The field name stays ``reboot_window`` — it is written
into production decision rows and named in guard/feed stats; the
OPS-81 ruling changed the window's definition, not its label.)
"""
from __future__ import annotations

import bisect
import json
import os

STARTS_PATH = os.path.expanduser(
    "~/workspace/beezy/fleet/process_starts.jsonl")
WINDOW_PRE_S = 1800.0   # window opens 30 min before a process start
                        # (OPS-84: worst measured teardown-stall row
                        # sits 1,299 s before its governing start)
WINDOW_POST_S = 4800.0  # and closes 80 min after it (half-open)
                        # (OPS-84: worst measured recovery-cluster
                        # row sits 4,527 s after its governing start)

_CACHE: dict = {"path": None, "mtime": None, "size": None, "starts": []}


def load_start_times(path: str | None = None) -> list[float]:
    """Sorted process-start epoch seconds (mtime-cached).

    The cache is keyed by path: a missing file yields [] (never
    another path's starts). A read failure after a successful stat
    returns the last good list for that path. Never raises.
    """
    p = path or STARTS_PATH
    try:
        st = os.stat(p)
    except OSError:
        return []
    if (_CACHE["path"] == p and _CACHE["mtime"] == st.st_mtime
            and _CACHE["size"] == st.st_size):
        return list(_CACHE["starts"])
    starts: list[float] = []
    try:
        with open(p, encoding="utf-8", errors="ignore") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue  # torn last line mid-append: skip it
                s = r.get("start_epoch")
                if isinstance(s, (int, float)):
                    starts.append(float(s))
    except OSError:
        if _CACHE["path"] == p:
            return list(_CACHE["starts"])
        return []
    starts.sort()
    _CACHE.update(path=p, mtime=st.st_mtime, size=st.st_size,
                  starts=starts)
    return list(starts)


def in_reboot_window(ts: float | None, path: str | None = None) -> bool:
    """True when epoch ``ts`` is in [start-1800s, start+4800s) for
    any recorded writer/desk process start."""
    if ts is None:
        return False
    try:
        ts = float(ts)
    except (TypeError, ValueError):
        return False
    starts = load_start_times(path)
    if not starts:
        return False
    # candidate starts satisfy start <= ts + PRE and start > ts - POST
    i = bisect.bisect_right(starts, ts + WINDOW_PRE_S)
    j = bisect.bisect_right(starts, ts - WINDOW_POST_S)
    return i > j


def row_reboot_window(row: dict, path: str | None = None) -> bool:
    """Restart-window status for a decision row.

    An explicit boolean ``reboot_window`` field (stamped by the desk
    since OPS-79) wins. Legacy rows without the field are derived
    from their ``ts`` (ISO) or ``t`` (epoch) timestamp.
    """
    flag = row.get("reboot_window")
    if isinstance(flag, bool):
        return flag
    ts = row.get("ts")
    if isinstance(ts, str):
        try:
            from datetime import datetime

            return in_reboot_window(
                datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp(),
                path,
            )
        except Exception:
            pass
    t = row.get("t")
    if isinstance(t, (int, float)):
        return in_reboot_window(float(t), path)
    return False
