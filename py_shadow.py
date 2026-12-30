#!/usr/bin/env python3
"""Python shadow follower: runs the SNAPSHOT copy of the current
Python witness against the LIVE stream from a given start
position, writing shadow tapes. Pairs with the Rust `follow`
mode for continuous byte-diffing.

The driver mirrors Witness.run()'s loop (iter_records passes +
refresh_mapping + 2s poll) but with every state/output path
patched into the shadow workdir. The one deliberate difference:
it never writes the live state file or board cache paths — those
are patched to shadow-local files. BESTBOOK_KEY is removed from
the environment so refresh_mapping can never launch a mapping
build; the mapping file itself is the live one, read-only, so
hourly reloads track the same table the Rust follower reloads.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "reference")
sys.path.insert(0, REF)
os.environ.pop("BESTBOOK_KEY", None)

import bestbook_query as bq  # noqa: E402
import bestbook_witness as bw  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mapping", required=True,
                    help="live mapping file, read-only")
    ap.add_argument("--stream-dir", required=True,
                    help="directory holding the live stream bank")
    ap.add_argument("--out-all", required=True)
    ap.add_argument("--out-nba", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--pos-json", required=True)
    ap.add_argument("--max-polls", type=int, default=0)
    a = ap.parse_args()

    os.makedirs(a.workdir, exist_ok=True)
    # iter_records/tape_files resolve against bestbook_query's
    # BASE (the reference snapshot dir); point them at the live
    # stream bank instead. STREAM_PATH and the segment glob both
    # derive from BASE at call time via os.path.join(BASE, ...),
    # except STREAM_PATH is a module constant — patch both.
    bq.BASE = a.stream_dir
    bq.STREAM_PATH = os.path.join(a.stream_dir, "bestbook_stream.jsonl")
    bq.MAPPING_PATH = a.mapping
    bq.CACHE_PATH = os.path.join(a.workdir, "board_cache.json")
    bw.STATE_PATH = os.path.join(a.workdir, "witness_state.json")
    bw.OUT_ALL = a.out_all
    bw.OUT_NBA = a.out_nba

    w = bw.Witness()
    w.pos = json.loads(a.pos_json)
    print(f"[py-shadow] start pos={w.pos}", flush=True)
    polls = 0
    while True:
        n0 = w.emitted
        for pos, rec in bq.iter_records(w.pos):
            w.pos = pos
            w.process(rec)
        w.out_all.flush()
        w.out_nba.flush()
        w.refresh_mapping()
        polls += 1
        if w.emitted != n0:
            print(f"[py-shadow] poll {polls}: emitted={w.emitted} "
                  f"pos={w.pos}", flush=True)
        if a.max_polls and polls >= a.max_polls:
            print(f"[py-shadow] max-polls reached ({a.max_polls})",
                  flush=True)
            return
        time.sleep(2.0)


if __name__ == "__main__":
    main()
