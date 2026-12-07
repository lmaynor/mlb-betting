#!/usr/bin/env python3
"""OPS-87 Trim 2 — batch-vs-stream parity checker.

Builds the reference the way production does today (a fresh
``build_executor_feed`` batch build over the full decisions file,
written with the builder's own feed/manifest writer, then the
executor's own ``run_dry`` over the result) and compares it against a
stream supervisor work dir (replay or tail) for one slate date:

  - typed live feed bytes, byte for byte
  - typed paper feed bytes, byte for byte
  - manifests, field for field except ``built_utc`` and ``builder``
  - the dry-run verdict set (WOULD_SUBMIT / REFUSED with reasons,
    client order ids, stakes, and the exact create_order kwargs),
    normalized only for the run timestamp
  - the selection funnel (matched / deduped / invalid / excluded /
    reboot_window_excluded / live / paper)

Usage:
  python3 stream_parity.py build-ref --date D [--decisions P] --ref-dir DIR
  python3 stream_parity.py compare  --date D --ref-dir DIR --stream-dir DIR
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_executor_feed as feed_mod
import prop_executor
from config import PropExecConfig

VOLATILE_MANIFEST_FIELDS = {"built_utc", "builder"}


def _norm_dry_rows(path: str) -> list[str]:
    out = []
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for ln in f:
            if not ln.strip():
                continue
            row = json.loads(ln)
            row.pop("ts_utc", None)
            out.append(json.dumps(row, sort_keys=True))
    return sorted(out)


def build_ref(args) -> int:
    counters = {"lines_scanned": 0}
    rows = list(feed_mod._iter_verified_rows(args.decisions, counters))
    _live, _paper, stats = feed_mod.build_feed(rows, args.date)
    os.makedirs(args.ref_dir, exist_ok=True)
    live_path = os.path.join(args.ref_dir,
                             f"feed_live_v1_{args.date}.jsonl")
    paper_path = os.path.join(args.ref_dir,
                              f"feed_paper_v1_{args.date}.jsonl")
    feed_mod._write_typed_feed_and_manifest(
        live_path, stats["typed_live"], date=args.date, shard="live")
    feed_mod._write_typed_feed_and_manifest(
        paper_path, stats["typed_paper"], date=args.date, shard="paper")
    funnel = {k: stats[k] for k in (
        "matched", "deduped", "invalid", "excluded",
        "reboot_window_excluded", "live", "paper")}
    with open(os.path.join(args.ref_dir, "funnel.json"), "w",
              encoding="utf-8") as f:
        json.dump(funnel, f, indent=2)
    dry_out = os.path.join(args.ref_dir, "ref_dry.jsonl")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = prop_executor.run_dry(live_path, PropExecConfig.load(),
                                   out_path=dry_out, run_date=args.date)
    print(f"reference built for {args.date}: funnel={funnel} "
          f"run_dry rc={rc} ({buf.getvalue().strip()})")
    return 0


def _read_bytes(path: str) -> bytes | None:
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        return f.read()


def _manifest_cmp(ref_path: str, stream_path: str) -> tuple[bool, str]:
    try:
        with open(ref_path, encoding="utf-8") as f:
            ref = json.load(f)
        with open(stream_path, encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"manifest unreadable: {exc}"
    for k in VOLATILE_MANIFEST_FIELDS:
        ref.pop(k, None)
        got.pop(k, None)
    if ref == got:
        return True, "manifest fields match (built_utc/builder excluded)"
    return False, f"manifest differs: ref={ref} stream={got}"


def _stream_funnel(stream_dir: str, date: str) -> dict | None:
    journal = os.path.join(stream_dir, "journal.jsonl")
    funnel = None
    if not os.path.exists(journal):
        return None
    with open(journal, encoding="utf-8") as f:
        for ln in f:
            if not ln.strip():
                continue
            rec = json.loads(ln)
            if rec.get("kind") == "FEED_UPDATED" and rec.get("date") == date:
                funnel = rec["funnel"]
    return funnel


def compare(args) -> int:
    date = args.date
    checks: list[tuple[str, bool, str]] = []
    for shard, name in (("live", f"feed_live_v1_{date}.jsonl"),
                        ("paper", f"feed_paper_v1_{date}.jsonl")):
        ref_b = _read_bytes(os.path.join(args.ref_dir, name))
        got_b = _read_bytes(os.path.join(args.stream_dir, "feeds", name))
        checks.append((f"{shard} feed bytes", ref_b == got_b,
                       f"ref={None if ref_b is None else len(ref_b)}B "
                       f"stream={None if got_b is None else len(got_b)}B"))
        ok, msg = _manifest_cmp(
            os.path.join(args.ref_dir, name + ".manifest.json"),
            os.path.join(args.stream_dir, "feeds",
                         name + ".manifest.json"))
        checks.append((f"{shard} manifest", ok, msg))

    ref_v = _norm_dry_rows(os.path.join(args.ref_dir, "ref_dry.jsonl"))
    got_v = _norm_dry_rows(os.path.join(args.stream_dir,
                                        f"final_dry_{date}.jsonl"))
    checks.append(("dry verdict set", ref_v == got_v,
                   f"ref={len(ref_v)} rows stream={len(got_v)} rows"
                   + ("" if ref_v == got_v else
                      f" ref_only={sorted(set(ref_v)-set(got_v))[:2]} "
                      f"stream_only={sorted(set(got_v)-set(ref_v))[:2]}")))

    with open(os.path.join(args.ref_dir, "funnel.json"),
              encoding="utf-8") as f:
        ref_funnel = json.load(f)
    got_funnel = _stream_funnel(args.stream_dir, date)
    checks.append(("selection funnel", ref_funnel == got_funnel,
                   f"ref={ref_funnel} stream={got_funnel}"))

    all_ok = True
    for name, ok, msg in checks:
        all_ok = all_ok and ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {msg}")
    print(f"PARITY {'PASS' if all_ok else 'FAIL'} for {date}: "
          f"{sum(1 for _, ok, _ in checks if ok)}/{len(checks)} checks")
    return 0 if all_ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build-ref")
    b.add_argument("--date", required=True)
    b.add_argument("--decisions", default=feed_mod.DEFAULT_DECISIONS_PATH)
    b.add_argument("--ref-dir", required=True)
    b.set_defaults(fn=build_ref)
    c = sub.add_parser("compare")
    c.add_argument("--date", required=True)
    c.add_argument("--ref-dir", required=True)
    c.add_argument("--stream-dir", required=True)
    c.set_defaults(fn=compare)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
