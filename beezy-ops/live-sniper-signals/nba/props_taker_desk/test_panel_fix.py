#!/usr/bin/env python3
"""OPS-100 acceptance tests for the witness-panel fix:

  1. Roll-rebuild seeding restores the pairs a roll wiped — at the
     cursor level (seed rows return in stream order) and at the
     loader level (the production panel loader, pointed at a small
     post-roll live segment, holds a player whose only pair lives
     in the roll archive; with seeding off, or on the legacy scan,
     it does not).
  2. Seeding never admits a pair the loader's own rules reject:
     stale pairs, simultaneity failures, and bad-sum pairs seeded
     from an archive are still rejected by load_bestbook_panel.
  3. Seed rows evict as the live segment grows past the window.
  4. The per-cycle panel log is written, parses, and stays bounded
     (rotation at the size cap).
  5. Divergence investigation: the OPS-64 cursor's row set equals
     the legacy full scan's at EVERY prefix of a chunked append
     stream (chunks split mid-line, window eviction exercised) —
     i.e. for byte-available data the cursor cannot diverge from
     the tape.

Run: ~/.build1-venv/bin/python test_panel_fix.py
All fixtures are synthetic tapes in temp dirs; the live tape and
the live desk are never touched.
"""
import gzip
import json
import os
import random
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import tape_cursor  # noqa: E402
import witness as W  # noqa: E402
import panel_log  # noqa: E402

MARKET = "player_rebounds"
GAME = "MIAIND"
NOW = time.time()


def row(player, book, line, side, prob, t, game=GAME):
    return {"source": "bestbook", "market": MARKET, "period": "full",
            "game": game, "bb_event": "nba:2026-12-07-MIA-IND",
            "player": player, "book": book, "line": line,
            "side": side, "prob": prob, "t": t}


def pair(player, book="fd", line=9.5, t0=None, p_over=0.55, p_under=0.50):
    t0 = NOW - 120 if t0 is None else t0
    return [row(player, book, line, "yes", p_over, t0),
            row(player, book, line, "no", p_under, t0 + 30)]


def write_tape(path: Path, rows) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def write_archive(tape: Path, rows, ts="20261207T173149Z") -> Path:
    arc = tape.with_name(tape.name + f".{ts}.jsonl.gz")
    with gzip.open(arc, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return arc


def fresh_cursor(path: Path, tail_bytes: int) -> tape_cursor.TailCursor:
    return tape_cursor.TailCursor(path, MARKET, tail_bytes,
                                  (b'"bestbook"',))


def test_seed_restores_rows_across_roll():
    with tempfile.TemporaryDirectory() as td:
        tape = Path(td) / "bestbook_books.jsonl"
        arch_rows = pair("ivica zubac") + pair("andrew nembhard", book="pb")
        live_rows = pair("kelly oubre", book="fliff", t0=NOW - 60)
        write_archive(tape, arch_rows)
        write_tape(tape, live_rows)
        cur = fresh_cursor(tape, tail_bytes=64 * 1024)
        got = cur.rows()
        players = [r["player"] for r in got]
        assert players == ["ivica zubac", "ivica zubac",
                           "andrew nembhard", "andrew nembhard",
                           "kelly oubre", "kelly oubre"], players
        snap = cur.snapshot()
        assert snap["seed_rows"] == 4, snap
        assert snap["seeded_from"] and "173149" in snap["seeded_from"][0], snap
        assert snap["lag_bytes"] == 0, snap
        print("seed restores rows across roll: PASS", snap["stats"])


def test_seed_loader_level():
    with tempfile.TemporaryDirectory() as td:
        tape = Path(td) / "bestbook_books.jsonl"
        write_archive(tape, pair("ivica zubac"))
        write_tape(tape, pair("kelly oubre", book="fliff", t0=NOW - 60))
        old_tape = W.BESTBOOK_TAPE
        W.BESTBOOK_TAPE = tape
        try:
            os.environ.pop("BEEZY_TAPE_SEED", None)
            os.environ["BEEZY_TAPE_CURSOR"] = "1"
            panel, meta = W.load_bestbook_panel({GAME}, market=MARKET,
                                                now=NOW)
            from mlb_core.data.player_names import norm_name
            assert (GAME, norm_name("ivica zubac")) in panel, \
                f"seeded pair missing from panel: {list(panel)}"
            assert meta["panel_composition"][GAME][norm_name("ivica zubac")]["books"] == ["fd"]
            # Seeding off: the post-roll panel loses the archived pair.
            os.environ["BEEZY_TAPE_SEED"] = "0"
            tape_cursor._registry.clear()
            panel2, _ = W.load_bestbook_panel({GAME}, market=MARKET, now=NOW)
            assert (GAME, norm_name("ivica zubac")) not in panel2
            assert (GAME, norm_name("kelly oubre")) in panel2
            # Legacy scan (pre-OPS-100 behavior): same loss.
            os.environ.pop("BEEZY_TAPE_SEED", None)
            os.environ["BEEZY_TAPE_CURSOR"] = "0"
            panel3, _ = W.load_bestbook_panel({GAME}, market=MARKET, now=NOW)
            assert (GAME, norm_name("ivica zubac")) not in panel3
            os.environ["BEEZY_TAPE_CURSOR"] = "1"
        finally:
            W.BESTBOOK_TAPE = old_tape
            tape_cursor._registry.clear()
        print("seed loader level (on restores / off & legacy lose): PASS")


def test_seed_never_admits_rejected_pairs():
    with tempfile.TemporaryDirectory() as td:
        tape = Path(td) / "bestbook_books.jsonl"
        stale = pair("stale player", t0=NOW - 2000)          # age > 900 cap
        bad = pair("bad player", book="pb", p_over=0.85,
                   p_under=0.75)                              # sum 1.60 > 1.25
        split = [row("split player", "fd", 9.5, "yes", 0.55, NOW - 1500),
                 row("split player", "fd", 9.5, "no", 0.50, NOW - 100)]
        # split: sides 1400 s apart (> 300) AND stale; use fresh but split:
        split = [row("split player", "fd", 9.5, "yes", 0.55, NOW - 800),
                 row("split player", "fd", 9.5, "no", 0.50, NOW - 100)]
        write_archive(tape, stale + bad + split)
        write_tape(tape, pair("kelly oubre", book="fliff", t0=NOW - 60))
        old_tape = W.BESTBOOK_TAPE
        W.BESTBOOK_TAPE = tape
        try:
            panel, meta = W.load_bestbook_panel({GAME}, market=MARKET,
                                                now=NOW)
            from mlb_core.data.player_names import norm_name
            for p in ("stale player", "bad player", "split player"):
                assert (GAME, norm_name(p)) not in panel, \
                    f"rejected pair admitted for {p}"
            assert (GAME, norm_name("kelly oubre")) in panel
            assert meta["rejected_bad_pairs"] >= 1, meta
            assert meta["rejected_stale_pairs"] >= 1, meta
        finally:
            W.BESTBOOK_TAPE = old_tape
            tape_cursor._registry.clear()
        print("seed never admits loader-rejected pairs: PASS")


def test_seed_eviction():
    with tempfile.TemporaryDirectory() as td:
        tape = Path(td) / "bestbook_books.jsonl"
        write_archive(tape, pair("ivica zubac"))
        write_tape(tape, pair("kelly oubre", book="fliff", t0=NOW - 60))
        tail = 4096
        cur = fresh_cursor(tape, tail_bytes=tail)
        cur.rows()
        assert cur.snapshot()["seed_rows"] == 2
        filler = [row("filler player", "fd", 1.5, "yes", 0.5, NOW - 30)
                  for _ in range(400)]
        with open(tape, "a", encoding="utf-8") as f:
            for r in filler:
                f.write(json.dumps(r) + "\n")
        cur.rows()
        snap = cur.snapshot()
        assert snap["seed_rows"] == 0, snap
        assert snap["seeded_from"] == [], snap
        print("seed eviction as live segment grows: PASS")


def test_panel_log_written_and_bounded():
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "panel_composition.jsonl"
        meta = {"source": "bestbook", "rows_used": 10,
                "panel_composition": {GAME: {"ivica zubac": {
                    "books": ["fd"], "n_books": 1, "lines": [9.5],
                    "n_pairs": 1, "freshest_pair_age_s": 90.0,
                    "stalest_pair_age_s": 120.0}}}}
        cursor = {"file_size": 100, "end_offset": 100, "lag_bytes": 0,
                  "cached_rows": 5, "seed_rows": 2,
                  "seeded_from": ["x.jsonl.gz"], "stats": {"seeds": 1}}
        for i in range(30):
            panel_log.log_panel_cycle(meta, {}, {"witness_none": i},
                                      cursor, path=path, max_bytes=2048)
        lines = path.read_text().strip().splitlines()
        assert lines, "no panel log lines"
        for ln in lines:
            rec = json.loads(ln)
            assert rec["composition"][GAME]["ivica zubac"]["n_pairs"] == 1
            assert rec["cursor"]["seed_rows"] == 2
        backup = path.with_suffix(path.suffix + ".1")
        assert backup.exists(), "rotation backup missing"
        total = path.stat().st_size + backup.stat().st_size
        assert total <= 2048 + 2 * max(len(ln) for ln in lines) + 4096, total
        print(f"panel log written and bounded: PASS "
              f"({len(lines)} lines live, total {total} B)")


def legacy_rows(path: Path, tail_bytes: int):
    out = []
    for line in tape_cursor.legacy_tail_rows(path, tail_bytes):
        if '"bestbook"' not in line or MARKET not in line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if isinstance(r, dict) and r.get("market") == MARKET:
            out.append(r)
    return out


def test_cursor_legacy_equivalence_chunked():
    rng = random.Random(20261207)
    with tempfile.TemporaryDirectory() as td:
        tape = Path(td) / "tape.jsonl"
        all_rows = []
        for i in range(600):
            all_rows += pair(f"player {i % 40}", book="fd",
                             line=1.5 + (i % 9), t0=NOW - 5000 + i * 7)
        blob = "".join(json.dumps(r) + "\n" for r in all_rows).encode()
        tail = 16384
        cur = fresh_cursor(tape, tail_bytes=tail)
        tape.write_bytes(b"")
        pos = 0
        steps = 0
        while pos < len(blob):
            step = rng.randint(1, 9000)  # splits lines mid-way, often
            chunk = blob[pos:pos + step]
            with open(tape, "ab") as f:
                f.write(chunk)
            pos += len(chunk)
            got = cur.rows()
            want = legacy_rows(tape, tail)
            assert got == want, \
                f"divergence at byte {pos}: cursor {len(got)} vs legacy {len(want)}"
            steps += 1
        print(f"cursor==legacy at every chunked prefix: PASS "
              f"({steps} appends, {len(blob)} bytes, tail {tail})")


def main():
    test_seed_restores_rows_across_roll()
    test_seed_loader_level()
    test_seed_never_admits_rejected_pairs()
    test_seed_eviction()
    test_panel_log_written_and_bounded()
    test_cursor_legacy_equivalence_chunked()
    print("ALL PANEL FIX TESTS PASS")


if __name__ == "__main__":
    main()
