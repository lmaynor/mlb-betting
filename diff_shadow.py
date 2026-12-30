#!/usr/bin/env python3
"""Continuous byte-diff of two growing shadow tapes.

Compares the common prefix of the Python and Rust shadow tapes.
Both followers append whole rows only, so one tape's flushed
content must always be a prefix of the other's (modulo flush
timing); any byte divergence inside the common prefix is a real
parity break and is reported with its line number and both
versions of the first differing line.

Usage:
  diff_shadow.py [--watch] [--interval S] [--status PATH]
                 PY_TAPE RS_TAPE
"""
import argparse
import json
import os
import sys
import time

CHUNK = 1 << 20


def first_diff(a_path, b_path):
    """Return (common_prefix_bytes, diff_offset_or_None,
    a_size, b_size)."""
    a_size = os.path.getsize(a_path) if os.path.exists(a_path) else 0
    b_size = os.path.getsize(b_path) if os.path.exists(b_path) else 0
    if a_size == 0 or b_size == 0:
        # One side has not created/flushed its tape yet.
        return 0, None, a_size, b_size
    n = min(a_size, b_size)
    off = 0
    with open(a_path, "rb") as fa, open(b_path, "rb") as fb:
        while off < n:
            take = min(CHUNK, n - off)
            ca = fa.read(take)
            cb = fb.read(take)
            if ca != cb:
                for i in range(take):
                    if ca[i] != cb[i]:
                        return n, off + i, a_size, b_size
            off += take
    return n, None, a_size, b_size


def line_at(path, offset):
    """(line_number, line_text) of the line containing offset."""
    with open(path, "rb") as f:
        data = f.read(offset + 1)
        line_no = data.count(b"\n") + 1
        start = data.rfind(b"\n", 0, offset) + 1
        f.seek(start)
        line = f.readline(65536)
    return line_no, line.decode("utf-8", "replace").rstrip("\n")


def check(a_path, b_path):
    n, diff, a_size, b_size = first_diff(a_path, b_path)
    status = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "compared_bytes": n,
        "py_bytes": a_size,
        "rs_bytes": b_size,
        "diverged": diff is not None,
        "diff_offset": diff,
    }
    if diff is not None:
        ln_a, txt_a = line_at(a_path, diff)
        ln_b, txt_b = line_at(b_path, diff)
        status["py_line_no"] = ln_a
        status["rs_line_no"] = ln_b
        status["py_line"] = txt_a[:400]
        status["rs_line"] = txt_b[:400]
    return status


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--interval", type=float, default=10.0)
    ap.add_argument("--status")
    ap.add_argument("py_tape")
    ap.add_argument("rs_tape")
    a = ap.parse_args()
    while True:
        st = check(a.py_tape, a.rs_tape)
        print(json.dumps(st), flush=True)
        if a.status:
            tmp = a.status + ".tmp"
            with open(tmp, "w") as f:
                json.dump(st, f, indent=1)
            os.replace(tmp, a.status)
        if st["diverged"]:
            print("DIVERGENCE — see diff_offset/lines above",
                  file=sys.stderr, flush=True)
            if not a.watch:
                return 1
        if not a.watch:
            return 0
        time.sleep(a.interval)


if __name__ == "__main__":
    sys.exit(main())
