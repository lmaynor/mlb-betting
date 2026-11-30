#!/usr/bin/env python3
"""BestBook tape retention / aging policy.

Built Nov 29, 2026 (uptime/efficiency lane). Retuned Nov 29, 2026 to the
owner's keep-only-what-testing-needs policy ("We can keep what we need
for testing, but throw away the rest"). This script ages out CLOSED
segments only:

  - Raw stream segments   bestbook-eval/bestbook_stream_seg*.jsonl.gz
                          keep 48 HOURS, then delete. The raw bank only
                          serves short replay windows (the staleness
                          screener replays days, not weeks).
  - Normalized tape rolls live-odds-measurement/bestbook_books.jsonl.*.jsonl.gz
                          live-sniper-signals/nba/bestbook_books.jsonl.*.jsonl.gz
                          DATE RULE: segments dated before 2026-12-21 are
                          kept until 2026-12-21 regardless of age, because
                          the tick-resolution prop-weights re-run (target
                          Dec 20, 2026) replays the Nov 30 - Dec 19 tape
                          and must not be starved. From 2026-12-21 onward
                          the same segments fall under a rolling 7-day
                          keep, like everything else.
  - The CBB closes bank   cbb/benchmark/bestbook_closes.jsonl is PERMANENT
                          (extracted closes, not firehose) and is never
                          matched by any pattern here.

The ACTIVE files (bestbook_stream.jsonl, bestbook_books.jsonl) are being
written by the recorder/witness right now and are NEVER matched: only
closed .gz segments are eligible, and only by mtime age.

Every run appends one JSON record to fleet/retention_log.jsonl listing
what it deleted (apply mode) or would delete (report-only mode), with
sizes, so the policy's effect is auditable. A per-run cap (default 500
files / 20 GB) bounds any single run.

Usage:
  bestbook_retention.py                # report-only (dry run)
  bestbook_retention.py --apply        # delete files past their age limit
"""
import glob, json, os, sys, time
from datetime import datetime, timezone

HOME = os.path.expanduser("~")
LOG = os.path.join(HOME, "workspace/beezy/fleet/retention_log.jsonl")
DAY = 86400
HOUR = 3600
MAX_FILES_PER_RUN = 500
MAX_BYTES_PER_RUN = 20 * 1024**3
POLICY_VERSION = "2026-11-29-owner-keep-for-testing"

# The Dec 20, 2026 tick-resolution prop-weights re-run replays the
# Nov 30 - Dec 19 normalized tape. Normalized segments dated before this
# instant are untouchable until it passes; afterwards a rolling 7-day
# keep governs them. (Owner policy, Nov 29, 2026.)
NORMALIZED_PROTECT_UNTIL = datetime(2026, 12, 21, tzinfo=timezone.utc).timestamp()
NORMALIZED_KEEP_DAYS_AFTER = 7

RAW_PATTERN = os.path.join(
    HOME, "workspace/beezy/bestbook-eval/bestbook_stream_seg*.jsonl.gz")
RAW_KEEP_HOURS = 48

NORMALIZED_PATTERNS = [
    ("normalized_measurement", os.path.join(
        HOME, "workspace/beezy/live-odds-measurement/bestbook_books.jsonl.*.jsonl.gz")),
    ("normalized_nba", os.path.join(
        HOME, "workspace/beezy/live-sniper-signals/nba/bestbook_books.jsonl.*.jsonl.gz")),
]


def iso(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalized_deletable(mtime, now):
    """(deletable, rule) for a normalized roll under the date rule."""
    if mtime < NORMALIZED_PROTECT_UNTIL and now < NORMALIZED_PROTECT_UNTIL:
        return False, "protected_until_2026-12-21_for_dec20_weights_rerun"
    cutoff = now - NORMALIZED_KEEP_DAYS_AFTER * DAY
    return mtime < cutoff, "rolling_7d_after_2026-12-21"


def main():
    apply = "--apply" in sys.argv
    now = time.time()
    actions, kept = [], []
    total_bytes = 0

    def consider(label, path, deletable, rule, keep_desc):
        nonlocal total_bytes
        try:
            st = os.stat(path)
        except OSError:
            return
        rec = {"label": label, "path": path, "size_mb": round(st.st_size / 1e6, 1),
               "age_days": round((now - st.st_mtime) / DAY, 2),
               "keep": keep_desc, "rule": rule}
        if deletable:
            if len(actions) >= MAX_FILES_PER_RUN or total_bytes + st.st_size > MAX_BYTES_PER_RUN:
                rec["action"] = "would_delete_capped" if not apply else "delete_capped_skipped"
                kept.append(rec)
                return
            rec["action"] = "deleted" if apply else "would_delete"
            if apply:
                os.remove(path)
            actions.append(rec)
            total_bytes += st.st_size
        else:
            kept.append(rec)

    for path in sorted(glob.glob(RAW_PATTERN)):
        try:
            mtime = os.stat(path).st_mtime
        except OSError:
            continue
        consider("raw_stream", path, mtime < now - RAW_KEEP_HOURS * HOUR,
                 "raw_48h", "48h")

    for label, pattern in NORMALIZED_PATTERNS:
        for path in sorted(glob.glob(pattern)):
            try:
                mtime = os.stat(path).st_mtime
            except OSError:
                continue
            deletable, rule = normalized_deletable(mtime, now)
            consider(label, path, deletable, rule,
                     "until_2026-12-21_then_7d")

    summary = {"ts_utc": iso(now), "mode": "apply" if apply else "report-only",
               "policy_version": POLICY_VERSION,
               "n_would_or_did_delete": len(actions),
               "mb_freed_or_freeable": round(total_bytes / 1e6, 1),
               "actions": actions,
               "n_kept": len(kept)}
    with open(LOG, "a") as f:
        f.write(json.dumps(summary) + "\n")
    print(f"bestbook retention ({summary['mode']}, policy {POLICY_VERSION}): "
          f"{len(actions)} file(s), {summary['mb_freed_or_freeable']} MB "
          f"{'freed' if apply else 'would be freed'}; {len(kept)} segment(s) kept")
    for a in actions:
        print(f"  {a['action']}: {a['path']} ({a['size_mb']} MB, age {a['age_days']}d, "
              f"rule {a['rule']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
