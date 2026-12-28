#!/usr/bin/env python3
"""Reference replay driver: runs the SNAPSHOT copy of the current
Python witness (reference/bestbook_witness.py + bestbook_query.py)
over recorded stream files from an empty board, writing shadow
tapes. This is the byte-parity reference for the Rust port.

All witness state/output paths are patched into a shadow workdir;
the live witness's files are never touched. BESTBOOK_KEY is
removed from the environment so refresh_mapping can never launch
a mapping build (which would write mapping files); the mapping
is loaded read-only from --mapping.
"""
import argparse
import gzip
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
    ap.add_argument("--mapping", required=True)
    ap.add_argument("--out-all", required=True)
    ap.add_argument("--out-nba", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--max-records", type=int, default=0)
    ap.add_argument("--skip-records", type=int, default=0)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()

    os.makedirs(a.workdir, exist_ok=True)
    bq.MAPPING_PATH = a.mapping
    bq.CACHE_PATH = os.path.join(a.workdir, "no_board_cache.json")
    bw.STATE_PATH = os.path.join(a.workdir, "no_state.json")
    bw.OUT_ALL = a.out_all
    bw.OUT_NBA = a.out_nba

    w = bw.Witness()
    n = 0
    skipped_parse = 0
    total_bytes = 0
    t0 = time.time()
    done = False
    for path in a.files:
        if done:
            break
        f = gzip.open(path, "rb") if path.endswith(".gz") else open(path, "rb")
        with f:
            for raw in f:
                total_bytes += len(raw)
                try:
                    rec = json.loads(raw)
                except Exception:
                    skipped_parse += 1
                    continue
                n += 1
                if n <= a.skip_records:
                    continue
                try:
                    w.process(rec)
                except Exception:
                    print(f"PROCESS-RAISED at parsed record {n} "
                          f"in {path}", file=sys.stderr)
                    raise
                if a.max_records and (n - a.skip_records) >= a.max_records:
                    done = True
                    break
    w.out_all.close()
    w.out_nba.close()
    print(json.dumps({
        "records": n, "skipped_parse": skipped_parse,
        "input_bytes": total_bytes, "emitted": w.emitted,
        "emitted_nba": w.emitted_nba,
        "lines_in_state": len(w.state.lines),
        "elapsed_s": round(time.time() - t0, 3)}))


if __name__ == "__main__":
    main()
