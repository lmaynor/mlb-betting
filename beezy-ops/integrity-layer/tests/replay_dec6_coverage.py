#!/usr/bin/env python3
"""OPS-62 mandatory historical replay: INV-04 coverage against the
Dec 6, 2026 tape state.

The coverage guard is a point-in-time check: it resolves the priced
games against the loader's own 48 MB tail window of the live NBA
tape. The live tape file of Dec 6 night is preserved as the
rotation closing 20261207T033609Z, so this replay decompresses that
rotation and runs the desk witness guard's own resolution logic
(witness_guard.resolved_counts_diag, OPS-61 + OPS-62 counters)
against it for slate 2026-12-06.

Expected (OPS-61 guard run, WITNESS-READTIME-FIX-2026-12-06.md):
ORLCLE, LACMIN, LALOKC, WSHNY, MILUTAH DARK; SACDEN resolved
(4,183 rows at OPS-61's run moment; the count differs here because
the tail window sits at the rotation's close, the verdict is the
same). Cross-check across the night's rotations: at the 003057Z
close no game is dark yet; games go dark one by one as their rows
age out of the tail after their games end (005643Z: MILUTAH;
013605Z: + ORLCLE; 022127Z: + WSHNY; 033609Z: all five).
"""
import gzip
import os
import shutil
import sys

sys.path.insert(0, os.path.expanduser(
    "~/workspace/beezy/live-sniper-signals/nba/props_taker_desk"))
import witness as W  # noqa: E402
import witness_guard as wg  # noqa: E402

NBA_DIR = os.path.expanduser("~/workspace/beezy/live-sniper-signals/nba")
ROTATION = "bestbook_books.jsonl.20261207T033609Z.jsonl.gz"
DATE = "2026-12-06"


def main() -> int:
    scratch = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           ".scratch")
    os.makedirs(scratch, exist_ok=True)
    tape = os.path.join(scratch, "dec6_tape.jsonl")
    src = os.path.join(NBA_DIR, ROTATION)
    with gzip.open(src, "rb") as g, open(tape, "wb") as f:
        shutil.copyfileobj(g, f, length=8 * 1024 * 1024)
    print(f"tape state: {ROTATION} decompressed "
          f"({os.path.getsize(tape) / 1e6:.0f} MB), guard tail "
          f"{W.TAIL_BYTES // (1024 * 1024)} MB")
    games = wg.slate_games(DATE)
    print(f"priced games for {DATE}: {sorted(games)}")
    W.BESTBOOK_TAPE = W.Path(tape)
    counts, diag = wg.resolved_counts_diag(set(games), W.TAIL_BYTES)
    dark = []
    for g in sorted(games):
        status = "OK" if counts.get(g, 0) > 0 else "DARK"
        if status == "DARK":
            dark.append(g)
        print(f"{g} resolved_rows={counts.get(g, 0)} status={status}")
    print(f"resolution: conflicts={diag['conflicts']} "
          f"recovered_share={diag['fallback_recovered_share']}")
    print(f"DARK games ({len(dark)}): {', '.join(dark)}")
    expected_dark = {"ORLCLE", "LACMIN", "LALOKC", "WSHNY", "MILUTAH"}
    ok = expected_dark.issubset(set(dark)) and counts.get("SACDEN", 0) > 0
    print("REPLAY VERDICT:", "PASS" if ok else "FAIL",
          "(five named dark games dark, SACDEN resolved)")
    os.remove(tape)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
