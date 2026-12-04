#!/usr/bin/env python3
"""Live smoke run for tape_reader: one source per process invocation so
peak RSS is measured cleanly. Prints one JSON object.

Usage: smoke_run.py <path> <tape_source> [n_latency_calls]
"""
import collections
import json
import resource
import sys
import time

sys.path.insert(0, "/home/hatch/workspace/beezy/tape-layer")
import tape_reader as tr


def main():
    path, source = sys.argv[1], sys.argv[2]
    n_calls = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    r = tr.TapeReader()
    r.add_source(path, source)
    t0 = time.perf_counter()
    consumed = r.refresh()
    refresh_s = time.perf_counter() - t0
    as_of = int(time.time() * 1000)
    header, rows = r.iter_latest_by_market(as_of, tape_source=source)
    dist = collections.Counter(row["hydration_status"] for row in rows)
    fresh = sum(1 for row in rows if row["is_fresh"])
    lat = []
    for _ in range(n_calls):
        t1 = time.perf_counter()
        r.iter_latest_by_market(as_of, tape_source=source)
        lat.append((time.perf_counter() - t1) * 1000.0)
    lat.sort()
    p99 = lat[min(len(lat) - 1, int(0.99 * len(lat)))]
    print(json.dumps({
        "path": path,
        "tape_source": source,
        "refresh_s": round(refresh_s, 2),
        "rows_consumed": consumed,
        "raw_row_count": header["raw_row_count"],
        "distinct_market_key_count": header["distinct_market_key_count"],
        "rows_materialized": len(rows),
        "hydration_distribution": dict(dist),
        "is_fresh_rows": fresh,
        "poller_heartbeat_by_venue_ms": header["poller_heartbeat_by_venue_ms"],
        "read_latency_ms_median": round(lat[len(lat) // 2], 2),
        "read_latency_ms_p99": round(p99, 2),
        "peak_rss_mb": round(
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1),
    }, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
