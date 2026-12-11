#!/usr/bin/env python3
"""Self-capture poller for NFL injury reports (nflverse release files).

Why this exists: nflverse's injuries_<season>.csv carried the league data
exchange's per-record ModifiedDt stamp as `date_modified` through 2024
(100% fill, 2015-2024). The upstream data exchange service
(www.nfl.info/nfldataexchange) has been retired, nflverse's pipeline moved
to the NFL Shield API (api.nfl.com) for 2025+, and the new files carry no
modification stamp. The stamps cannot be restored for 2025+.

This poller is the forward fix: it snapshots the nflverse release file for
a season and diffs each new capture against the previous one, appending
every changed/new/removed player-week row to change_log.csv with OUR
capture timestamp. These stamps mean "first seen changed by us at this
capture" -- they are NOT league ModifiedDt values, and their resolution is
bounded by the poll cadence and by nflverse's own rebuild cadence (daily,
~07:00 UTC, Sep-Feb). See RUN-NOTE.md and REPORT.md.

Usage:
    python3 poll_injuries.py                      # poll the current season
    python3 poll_injuries.py --season 2026 2025   # poll specific seasons
    python3 poll_injuries.py --register-baseline ../injuries_2025.csv --season 2025
        # register an already-captured local file as a season's baseline
        # snapshot (stamped with the file's mtime) without downloading

Stdlib only. No scheduling is registered by this script.
"""

import argparse
import csv
import hashlib
import io
import os
import sys
import urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SNAP_DIR = os.path.join(HERE, "snapshots")
LOG_PATH = os.path.join(HERE, "change_log.csv")
RELEASE_URL = (
    "https://github.com/nflverse/nflverse-data/releases/download/"
    "injuries/injuries_{season}.csv"
)
UA = "Beezy Research (beezy.fyi; research@beezy.fyi)"

KEY_FIELDS = ["season", "season_type", "game_type", "team", "week", "gsis_id"]
LOG_FIELDS = [
    "captured_utc", "season", "season_type", "game_type", "team", "week",
    "gsis_id", "full_name", "change_type", "changed_fields",
    "old_values", "new_values",
]


def utcnow():
    return datetime.now(timezone.utc)


def stamp(dt):
    return dt.strftime("%Y%m%dT%H%M%SZ")


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def current_season(now=None):
    """NFL season year for a date: Aug-Feb belongs to the fall's season."""
    now = now or utcnow()
    if now.month >= 8:
        return now.year
    return now.year - 1


def snapshot_path(season, dt):
    return os.path.join(SNAP_DIR, f"injuries_{season}__{stamp(dt)}.csv")


def latest_snapshot(season):
    if not os.path.isdir(SNAP_DIR):
        return None
    names = sorted(
        n for n in os.listdir(SNAP_DIR)
        if n.startswith(f"injuries_{season}__") and n.endswith(".csv")
    )
    return os.path.join(SNAP_DIR, names[-1]) if names else None


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def append_log(rows):
    exists = os.path.exists(LOG_PATH)
    with open(LOG_PATH, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if not exists:
            w.writeheader()
        for r in rows:
            w.writerow(r)


def read_rows(raw_bytes):
    text = raw_bytes.decode("utf-8")
    reader = csv.DictReader(io.StringIO(text))
    rows = {}
    for row in reader:
        key = tuple((row.get(k) or "") for k in KEY_FIELDS)
        rows[key] = row
    return rows, reader.fieldnames


def diff_rows(old_rows, new_rows):
    changes = []
    for key, new in new_rows.items():
        old = old_rows.get(key)
        if old is None:
            changes.append(("NEW", key, new, [], "", ""))
            continue
        changed = [c for c in new if c not in KEY_FIELDS and (old.get(c) or "") != (new.get(c) or "")]
        if changed:
            changes.append((
                "CHANGED", key, new, changed,
                "; ".join(f"{c}={old.get(c) or ''}" for c in changed),
                "; ".join(f"{c}={new.get(c) or ''}" for c in changed),
            ))
    for key, old in old_rows.items():
        if key not in new_rows:
            changes.append(("REMOVED", key, old, [], "", ""))
    return changes


def log_row(captured, season, change):
    ctype, key, row, _fields, old_v, new_v = change
    d = dict(zip(KEY_FIELDS, key))
    return {
        "captured_utc": iso(captured),
        "season": season,
        "season_type": d["season_type"],
        "game_type": d["game_type"],
        "team": d["team"],
        "week": d["week"],
        "gsis_id": d["gsis_id"],
        "full_name": row.get("full_name", ""),
        "change_type": ctype,
        "changed_fields": ";".join(_fields),
        "old_values": old_v,
        "new_values": new_v,
    }


def register_baseline(season, path):
    with open(path, "rb") as f:
        raw = f.read()
    mtime = datetime.fromtimestamp(os.path.getmtime(path), tz=timezone.utc)
    dest = snapshot_path(season, mtime)
    os.makedirs(SNAP_DIR, exist_ok=True)
    with open(dest, "wb") as f:
        f.write(raw)
    rows, _ = read_rows(raw)
    append_log([{
        "captured_utc": iso(mtime), "season": season, "season_type": "",
        "game_type": "", "team": "", "week": "", "gsis_id": "",
        "full_name": "", "change_type": "BASELINE_SEASON",
        "changed_fields": "",
        "old_values": "",
        "new_values": f"{len(rows)} rows; sha256={sha256_bytes(raw)[:16]}",
    }])
    print(f"[{season}] baseline registered from {path} "
          f"({len(rows)} rows, captured {iso(mtime)}) -> {dest}")


def poll(season):
    url = RELEASE_URL.format(season=season)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as resp:
        raw = resp.read()
    now = utcnow()
    prev = latest_snapshot(season)
    if prev is None:
        dest = snapshot_path(season, now)
        os.makedirs(SNAP_DIR, exist_ok=True)
        with open(dest, "wb") as f:
            f.write(raw)
        rows, _ = read_rows(raw)
        append_log([{
            "captured_utc": iso(now), "season": season, "season_type": "",
            "game_type": "", "team": "", "week": "", "gsis_id": "",
            "full_name": "", "change_type": "BASELINE_SEASON",
            "changed_fields": "", "old_values": "",
            "new_values": f"{len(rows)} rows; sha256={sha256_bytes(raw)[:16]}",
        }])
        print(f"[{season}] baseline snapshot banked ({len(rows)} rows) -> {dest}")
        return
    with open(prev, "rb") as f:
        prev_raw = f.read()
    if sha256_bytes(prev_raw) == sha256_bytes(raw):
        print(f"[{season}] no change since {os.path.basename(prev)}")
        return
    dest = snapshot_path(season, now)
    with open(dest, "wb") as f:
        f.write(raw)
    old_rows, _ = read_rows(prev_raw)
    new_rows, _ = read_rows(raw)
    changes = diff_rows(old_rows, new_rows)
    append_log([log_row(now, season, c) for c in changes])
    counts = {}
    for c in changes:
        counts[c[0]] = counts.get(c[0], 0) + 1
    print(f"[{season}] {len(changes)} changed rows {counts} -> {dest}; "
          f"logged at {iso(now)}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--season", type=int, nargs="*", default=None,
                    help="season(s) to poll (default: current season)")
    ap.add_argument("--register-baseline", metavar="PATH", default=None,
                    help="register a local capture as the baseline for --season")
    args = ap.parse_args(argv)
    if args.register_baseline:
        if not args.season or len(args.season) != 1:
            ap.error("--register-baseline needs exactly one --season")
        register_baseline(args.season[0], args.register_baseline)
        return 0
    seasons = args.season if args.season else [current_season()]
    for s in seasons:
        poll(s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
