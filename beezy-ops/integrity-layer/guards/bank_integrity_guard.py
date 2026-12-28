#!/usr/bin/env python3
"""OPS-62 bank integrity guard: INV-01 (tape segment order, hourly
leg), INV-09 (append-only bank monotonicity), INV-10 (partial-write
integrity). RUL-20261206.

Hourly (default): tape_files() integer-order validation + recorder
HWM consistency; size/row high-water marks and last-line integrity
for the hot JSONL banks (NBA books tape, all-league books tape,
shadow decisions). Nightly (--nightly): adds the settlement bank
index, rolled-segment .gz CRC checks for segments not yet verified,
and parquet footer checks under the settlement bank.

INV-09 is roll-aware for the two books tapes (bank total = live + all
roll archives, chain continuity at segment joins, marks recorded per
completed segment, with retention of oldest archives supported). Banks
without rolls keep the original live-file check unchanged.

A shrink against a bank's high-water mark is a 0-strike PAGE and
marks the bank blocked in this guard's state; the OPS-58 feed
builder refuses to read a blocked shadow_decisions bank (see
build_executor_feed.py). Silent on a healthy pass.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from integrity_common import Guard, count_lines, last_line_parses  # noqa: E402

BEEZY = os.path.expanduser("~/workspace/beezy")
EVAL_DIR = os.path.join(BEEZY, "bestbook-eval")
DESK_DIR = os.path.join(BEEZY, "live-sniper-signals", "nba",
                        "props_taker_desk")
HOT_BANKS = {
    "nba_books_tape": os.path.join(
        BEEZY, "live-sniper-signals", "nba", "bestbook_books.jsonl"),
    "all_league_books_tape": os.path.join(
        BEEZY, "live-odds-measurement", "bestbook_books.jsonl"),
    "shadow_decisions": os.path.join(DESK_DIR, "shadow_decisions.jsonl"),
}
SETTLEMENT_BANK = os.path.join(BEEZY, "settlement-bank", "index.jsonl")
HWM_PATH = os.path.join(BEEZY, "integrity-layer", "state",
                        "recorder_seg_hwm.json")


def check_tape_order(g: Guard, eval_dir: str) -> None:
    """INV-01 hourly leg: the bank's segment order must validate
    (tape_files raises on a misorder since OPS-62) and the recorder's
    persisted HWM must sit below the next free index."""
    sys.path.insert(0, eval_dir)
    try:
        import bestbook_query
        files = bestbook_query.tape_files()
    except Exception as exc:
        g.trip("inv01_tape_order",
               f"INV-01 tape segment order invalid: {exc}", page=True)
        return
    g.clean("inv01_tape_order")
    seg_idx = [bestbook_query._seg_index(k) for k, _p, _gz in files
               if k != "LIVE"]
    if seg_idx and os.path.exists(HWM_PATH):
        try:
            hwm = int(json.load(open(HWM_PATH))["hwm_index"])
        except Exception:
            hwm = None
        if hwm is not None and hwm >= max(seg_idx) + 1:
            g.trip("inv01_hwm",
                   f"INV-01 recorder segment HWM {hwm} is not below "
                   f"the next free index {max(seg_idx) + 1}; the next "
                   f"roll would reuse a segment number", page=True)
            return
    g.clean("inv01_hwm")


def _extract_t(line: bytes) -> float | None:
    s = line.strip()
    if not s:
        return None
    try:
        obj = json.loads(s)
    except Exception:
        return None
    if not isinstance(obj, dict):
        return None
    t = obj.get("t")
    if isinstance(t, (int, float)) and not isinstance(t, bool):
        v = float(t)
        if v == v and v != float("inf") and v != float("-inf"):
            return v
    return None


def _first_row_t(path: str, is_gz: bool = False) -> float | None:
    """'t' of the first row that carries one (bounded scan)."""
    opener = gzip.open if is_gz else open
    try:
        with opener(path, "rb") as f:
            for _ in range(1000):
                line = f.readline()
                if not line:
                    return None
                t = _extract_t(line)
                if t is not None:
                    return t
    except Exception:
        return None
    return None


def _list_rolls(live_path: str) -> dict[str, tuple[str, bool]]:
    parent = os.path.dirname(live_path)
    base = os.path.basename(live_path)
    prefix = f"{base}."
    try:
        entries = os.listdir(parent or ".")
    except OSError:
        return {}
    rolls: dict[str, tuple[str, bool]] = {}
    for fname in entries:
        if not fname.startswith(prefix):
            continue
        rest = fname[len(prefix):]
        if rest.endswith(".jsonl.gz"):
            stem = rest[:-len(".jsonl.gz")]
            is_gz = True
        elif rest.endswith(".jsonl"):
            stem = rest[:-len(".jsonl")]
            is_gz = False
        else:
            continue
        if not stem:
            continue
        if stem not in rolls or not is_gz:
            rolls[stem] = (os.path.join(parent, fname), is_gz)
    return dict(sorted(rolls.items()))


def _measure_segment(path: str, is_gz: bool) -> dict:
    opener = gzip.open if is_gz else open
    raw_bytes = 0
    rows = 0
    first_t = None
    head_buf = b""
    tail_buf = b""
    tail_cap = 1024 * 1024
    with opener(path, "rb") as f:
        while True:
            chunk = f.read(8 * 1024 * 1024)
            if not chunk:
                break
            raw_bytes += len(chunk)
            rows += chunk.count(b"\n")
            if first_t is None:
                head_buf += chunk
                if b"\n" in head_buf:
                    lines = head_buf.split(b"\n")
                    head_buf = lines.pop()
                    for line in lines:
                        t = _extract_t(line)
                        if t is not None:
                            first_t = t
                            head_buf = b""
                            break
            if len(chunk) >= tail_cap:
                tail_buf = chunk[-tail_cap:]
            else:
                tail_buf = (tail_buf + chunk)[-tail_cap:]
    if first_t is None and head_buf:
        t = _extract_t(head_buf)
        if t is not None:
            first_t = t
    last_t = None
    if tail_buf:
        if raw_bytes > len(tail_buf):
            if b"\n" in tail_buf:
                tail_buf = tail_buf.split(b"\n", 1)[1]
            else:
                tail_buf = b""
        for line in reversed(tail_buf.split(b"\n")):
            t = _extract_t(line)
            if t is not None:
                last_t = t
                break
    return {
        "raw_bytes": raw_bytes,
        "rows": rows,
        "first_t": first_t,
        "last_t": last_t,
    }


def _cheap_segment(path: str, is_gz: bool, disk_bytes: int) -> dict:
    if is_gz:
        if disk_bytes >= 4:
            with open(path, "rb") as f:
                f.seek(-4, os.SEEK_END)
                raw_bytes = struct.unpack("<I", f.read(4))[0]
        else:
            raw_bytes = 0
    else:
        raw_bytes = disk_bytes
    return {
        "raw_bytes": raw_bytes,
        "rows": None,
        "first_t": _first_row_t(path, is_gz=is_gz),
        "last_t": None,
    }


def _check_bank_rolled(g: Guard, name: str, path: str,
                       rolls: dict[str, tuple[str, bool]]) -> None:
    roll_all = g.state.setdefault("roll", {})
    rstate = roll_all.setdefault(name, {"segments": {}, "retention_events": []})
    rstate.setdefault("segments", {})
    rstate.setdefault("retention_events", [])
    segments = rstate["segments"]
    problems: list[str] = []

    stems = sorted(rolls.keys())
    recorded_stems = sorted(segments.keys())
    vanished = [s for s in recorded_stems if s not in rolls]
    if vanished:
        k = len(vanished)
        if k < len(recorded_stems) and vanished == recorded_stems[:k]:
            vanished_bytes = sum(
                int(segments[s].get("raw_bytes") or 0) for s in vanished
            )
            vanished_rows = sum(
                int(segments[s]["rows"]) for s in vanished
                if segments[s].get("rows") is not None
            )
            if rstate.get("total_bytes_hwm") is not None:
                rstate["total_bytes_hwm"] = max(
                    0, int(rstate["total_bytes_hwm"]) - vanished_bytes
                )
            if rstate.get("total_rows_hwm") is not None:
                rstate["total_rows_hwm"] = max(
                    0, int(rstate["total_rows_hwm"]) - vanished_rows
                )
            rstate["retention_events"].append({
                "ts": g.now,
                "files": vanished,
                "raw_bytes": vanished_bytes,
            })
            rstate["retention_events"] = rstate["retention_events"][-20:]
            for s in vanished:
                del segments[s]
        else:
            problems.append(
                f"recorded segment(s) missing mid-chain: {', '.join(vanished)}"
            )

    newest_stem = stems[-1]
    second_newest_stem = stems[-2] if len(stems) >= 2 else None
    for stem in stems:
        seg_path, is_gz = rolls[stem]
        form = "gz" if is_gz else "plain"
        disk_bytes = os.path.getsize(seg_path)
        if stem in segments:
            rec = segments[stem]
            if rec.get("form") != form:
                m = _measure_segment(seg_path, is_gz)
                rows_mismatch = (
                    rec.get("rows") is not None and m["rows"] != rec.get("rows")
                )
                first_t_mismatch = (
                    (rec.get("first_t") is not None
                     or rec.get("rows") is not None)
                    and m["first_t"] != rec.get("first_t")
                )
                if rows_mismatch or first_t_mismatch:
                    problems.append(
                        f"archive {stem} changed content across "
                        f"{rec.get('form')}->{form}: "
                        f"rows {rec.get('rows')}->{m['rows']}, "
                        f"first_t {rec.get('first_t')}->{m['first_t']}"
                    )
                else:
                    segments[stem] = {
                        "disk_bytes": disk_bytes,
                        "raw_bytes": m["raw_bytes"],
                        "rows": m["rows"],
                        "first_t": m["first_t"],
                        "last_t": m["last_t"],
                        "form": form,
                    }
            elif disk_bytes != rec.get("disk_bytes"):
                if stem == newest_stem:
                    m = _measure_segment(seg_path, is_gz)
                    rows_ok = (
                        rec.get("rows") is None
                        or m["rows"] is None
                        or m["rows"] >= rec["rows"]
                    )
                    bytes_ok = m["raw_bytes"] >= rec["raw_bytes"]
                    first_t_ok = m["first_t"] == rec.get("first_t")
                    if rows_ok and bytes_ok and first_t_ok:
                        segments[stem] = {
                            "disk_bytes": disk_bytes,
                            "raw_bytes": m["raw_bytes"],
                            "rows": m["rows"],
                            "first_t": m["first_t"],
                            "last_t": m["last_t"],
                            "form": form,
                        }
                    else:
                        problems.append(
                            f"archive {stem} changed size on disk: "
                            f"{rec.get('disk_bytes')} -> {disk_bytes}"
                        )
                else:
                    problems.append(
                        f"archive {stem} changed size on disk: "
                        f"{rec.get('disk_bytes')} -> {disk_bytes}"
                    )
        else:
            if stem == newest_stem or stem == second_newest_stem:
                m = _measure_segment(seg_path, is_gz)
            else:
                m = _cheap_segment(seg_path, is_gz, disk_bytes)
            segments[stem] = {
                "disk_bytes": disk_bytes,
                "raw_bytes": m["raw_bytes"],
                "rows": m["rows"],
                "first_t": m["first_t"],
                "last_t": m["last_t"],
                "form": form,
            }

    live_first_t = _first_row_t(path, is_gz=False)
    newest_rec = segments[newest_stem]
    if newest_rec.get("last_t") is not None and live_first_t is not None:
        if abs(live_first_t - newest_rec["last_t"]) > 5.0:
            problems.append(
                f"chain gap at head: newest archive last row t "
                f"{newest_rec['last_t']} vs live first row t {live_first_t}"
            )
    if len(stems) >= 2:
        prev_stem = stems[-2]
        prev_rec = segments[prev_stem]
        if (prev_rec.get("last_t") is not None
                and newest_rec.get("first_t") is not None):
            if abs(newest_rec["first_t"] - prev_rec["last_t"]) > 5.0:
                problems.append(
                    f"chain gap between segments {prev_stem} and {newest_stem}"
                )
    if (rstate.get("live_first_t") is not None
            and live_first_t != rstate["live_first_t"]
            and newest_stem == rstate.get("newest_stem")
            and len(rolls) == rstate.get("segments_seen")):
        problems.append("live file first row changed without a roll")

    live_size = os.path.getsize(path)
    live_rows = count_lines(path)
    total_bytes = live_size + sum(int(segments[s]["raw_bytes"]) for s in stems)
    total_bytes_hwm = rstate.get("total_bytes_hwm")
    if total_bytes_hwm is not None and total_bytes < int(total_bytes_hwm):
        problems.append(
            f"bank total shrank (roll-aware): "
            f"{total_bytes_hwm} -> {total_bytes}"
        )

    if all(segments[s].get("rows") is not None for s in stems):
        total_rows = live_rows + sum(int(segments[s]["rows"]) for s in stems)
    else:
        total_rows = None

    total_rows_hwm = rstate.get("total_rows_hwm")
    if (total_rows is not None and total_rows_hwm is not None
            and total_rows < int(total_rows_hwm)):
        problems.append(
            f"bank total rows shrank (roll-aware): "
            f"{total_rows_hwm} -> {total_rows}"
        )

    if problems:
        g.trip(
            f"inv09_{name}",
            f"INV-09 roll integrity failed for {name}: "
            f"{'; '.join(problems)} ({path}); bank marked blocked for "
            f"downstream readers",
            page=True,
        )
        g.set_blocked(name, True)
    else:
        g.clean(f"inv09_{name}")
        g.set_blocked(name, False)
        rstate["total_bytes_hwm"] = max(
            rstate.get("total_bytes_hwm") or 0, total_bytes
        )
        if total_rows is not None:
            rstate["total_rows_hwm"] = max(
                rstate.get("total_rows_hwm") or 0, total_rows
            )
        rstate["live_first_t"] = live_first_t
        rstate["newest_stem"] = newest_stem if stems else None
        rstate["segments_seen"] = len(rolls)
        hwm_map = g.state.setdefault("hwm", {})
        existing_rows = (hwm_map.get(name) or {}).get("rows")
        hwm_map[name] = {
            "bytes": total_bytes,
            "rows": total_rows if total_rows is not None else (
                existing_rows or live_rows
            ),
            "ts": g.now,
        }


def check_bank(g: Guard, name: str, path: str, wait_s: float = 2.0) -> None:
    if not os.path.exists(path):
        g.trip(f"inv09_{name}", f"INV-09 bank missing: {name} at {path}",
               page=True)
        return
    rolls = _list_rolls(path)
    if rolls:
        _check_bank_rolled(g, name, path, rolls)
    else:
        size = os.path.getsize(path)
        rows = count_lines(path)
        mark = g.hwm(name)
        if mark and (size < int(mark["bytes"]) or rows < int(mark["rows"])):
            g.trip(f"inv09_{name}",
                   f"INV-09 bank shrank: {name} bytes {mark['bytes']} -> "
                   f"{size}, rows {mark['rows']} -> {rows} ({path}); bank "
                   f"marked blocked for downstream readers", page=True)
            g.set_blocked(name, True)
        else:
            g.clean(f"inv09_{name}")
            g.set_blocked(name, False)
            if not mark or size > int(mark["bytes"]) or rows > int(mark["rows"]):
                g.set_hwm(name, bytes_=size, rows=rows)
    # INV-10: ends with newline + last line parses (one re-read).
    ok = last_line_parses(path)
    if not ok and wait_s:
        time.sleep(wait_s)
        ok = last_line_parses(path)
    if not ok:
        g.trip(f"inv10_{name}",
               f"INV-10 partial write suspected: {name} does not end "
               f"with a newline or its last line does not parse "
               f"({path})", page_after=2)
    else:
        g.clean(f"inv10_{name}")


def check_gz_segments(g: Guard, eval_dir: str) -> None:
    """Nightly: CRC-verify rolled segments not verified before
    (state watermark on mtime), newest first, at most 3 per run."""
    import glob as globmod
    done = g.state.get("gz_verified") or {}
    files = sorted(globmod.glob(os.path.join(
        eval_dir, "bestbook_stream_seg*.jsonl.gz")),
        key=os.path.getmtime, reverse=True)
    checked = 0
    for path in files:
        if checked >= 3:
            break
        key = os.path.basename(path)
        if done.get(key) == os.path.getsize(path):
            continue
        checked += 1
        try:
            with gzip.open(path, "rb") as f:
                while f.read(8 * 1024 * 1024):
                    pass
            done[key] = os.path.getsize(path)
            g.clean(f"inv10_gz_{key}")
        except Exception as exc:
            g.trip(f"inv10_gz_{key}",
                   f"INV-10 rolled segment failed CRC/read: {key} "
                   f"({exc})", page=True)
    g.state["gz_verified"] = done


def check_parquet(g: Guard, root: str) -> None:
    """Nightly: every parquet under the settlement bank must carry
    the PAR1 footer magic (and parse via pyarrow when available)."""
    import glob as globmod
    bad = 0
    for path in globmod.glob(os.path.join(root, "**", "*.parquet"),
                             recursive=True):
        ok = False
        try:
            with open(path, "rb") as f:
                f.seek(-8, os.SEEK_END)
                ok = f.read(8)[-4:] == b"PAR1"
            if ok:
                try:
                    import pyarrow.parquet as pq
                    pq.read_metadata(path)
                except ImportError:
                    pass
        except Exception:
            ok = False
        if not ok:
            bad += 1
            g.trip(f"inv10_parquet_{os.path.basename(path)}",
                   f"INV-10 parquet footer invalid: {path}", page=True)
    if not bad:
        g.clean("inv10_parquet_any")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nightly", action="store_true")
    ap.add_argument("--now", type=float, default=None)
    ap.add_argument("--state-dir", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--eval-dir", default=EVAL_DIR)
    ap.add_argument("--no-wait", action="store_true",
                    help="skip the INV-10 2s re-read (tests)")
    args = ap.parse_args()
    g = Guard("bank_integrity_guard", args.state_dir, args.now,
              args.dry_run)
    check_tape_order(g, args.eval_dir)
    wait = 0.0 if args.no_wait else 2.0
    for name, path in HOT_BANKS.items():
        check_bank(g, name, path, wait)
    if args.nightly:
        check_bank(g, "settlement_bank", SETTLEMENT_BANK, wait)
        check_gz_segments(g, args.eval_dir)
        check_parquet(g, os.path.join(BEEZY, "settlement-bank"))
    g.save()
    return 1 if g.trips else 0


if __name__ == "__main__":
    sys.exit(main())
