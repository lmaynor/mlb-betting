# Fix brief: cut the cache-retention formatting drag (OPS-232 fix pass)

Luc authorized this fix pass Dec 26, 2026 23:00 CT. You (agy) are the
code hand. A coordinator verifies everything after you; your own
claims are not the verification.

## Project

`~/workspace/beezy/bestbook-witness-rs/` — Rust port of the BestBook
witness, byte-identical to the Python reference on a 12,744-record
chain. Build report: `~/workspace/beezy/WITNESS-RUST-BUILD-2026-12-26.md`
(read the "Throughput on this VM" and "Board cache" sections).

## The problem (measured, from the build report)

Adding board-cache retention (backlog item 4) made the witness
SLOWER per input byte than the tuned Python it is meant to replace:

- Full chain (12,744 records, 2,689 MB): pre-retention build
  397.9 CPU-s (6.8 MB/s/core); final build with retention
  440.8 CPU-s (6.1 MB/s/core).
- Dedicated 3-segment run (seg7457-7459, 4,173 records, 809 MB):
  final Rust build 98.4 CPU-s (8.2 MB/s/core) vs OPS-228 Python
  73.2 CPU-s (11.1 MB/s/core). Rust uses ~1.35x the Python's CPU
  per input byte on this slice.
- Isolated 300-record slice of seg7455: final build ~4.7 CPU-s vs
  ~2.9 CPU-s for the no-retention build. The delta is the
  retention formatting: "every applied price/line is also
  formatted once for the cache store. The tape paths are
  unaffected."

## The mechanism (the exact code to fix)

1. `src/model.rs`, `Price::from_sj`: every price object created
   anywhere in the fold is converted to a `Value` tree AND eagerly
   formatted with `py_dumps` into `Price.full_text: Rc<str>`,
   purely so a future board-cache save can splice the text in.
   Prices churn constantly (updates replace Price objects), while
   the cache saves at most every 900 s (`BOARD_CACHE_SAVE_S` in
   `src/board_cache.rs`) and in replay mode never saves at all.
   Nearly every one of these eager formats is discarded unused.
2. `src/model.rs`, `template_segments`: every wholesale line
   creation formats the line's object up to three times
   (`template_plain`, `template_pre`, `template_post`) via
   `py_dumps`, eagerly, for the same rarely-used save. The source
   tree is then dropped.

## The fix

Defer the retention formatting until a cache save actually asks
for it: lazy, memoized formatting per price and per line (format
on first save use, keep the text after that), instead of eager
formatting at apply time. Retain whatever structured data is
needed to produce the EXACT same text later.

Design notes you must reckon with:

- Memory is a hard constraint, not a preference. The first cache
  implementation (full Value trees retained for every line/price)
  was OOM-killed twice on this 6 GB box, peaking at 2.57 GB. The
  current build's full-board retention lands at ~1.0 GB RSS
  (dedicated replay peak 740 MB; cache-load peak ~1,055 MB)
  because a price's retained text is ~200 B vs a ~1.3 KB Value
  tree. A full board holds ~646k prices and ~166k lines. A naive
  "retain every tree, format at save" will blow this budget;
  measure peak RSS and keep it in the current class. Ideas if the
  naive shape does not fit: reconstruct a price's text at save
  time from its already-retained scalar fields plus a cheap
  key-order/key-set descriptor (the ten extracted fields are the
  object's known keys; fall back to eager retention for any
  object with extra keys, unexpected order, or non-scalar
  values), and the analogous treatment for line templates.
  Whatever shape you choose, the fallback path for unusual
  objects must produce byte-identical output, not an error.
- The cache save itself must stay a streaming write in the ~5 s
  class for the ~210 MB live cache (currently 4.9 s). Moving some
  formatting INTO the save is acceptable (that is the point of
  deferring it), but the save may not materialize a second full
  payload tree/string, and its measured time will be re-checked.
- `line_cache_text` output must stay byte-identical: the saved
  file's "lines" section round-trips byte-identical against the
  Python-written original, and that will be re-proven.
- Tape emission behavior must not change at all. Parity is
  byte-identity against the Python reference on the 80-record
  gate and the full 12,744-record chain; both will be re-run
  against your build. A faster build that diverges is a failed
  build.

## Scope

- Touch only what the fix needs (expected: `src/model.rs`,
  `src/board_cache.rs`; `src/value.rs` / `src/witness.rs` only if
  genuinely required). No CLI changes, no new modes, no behavior
  changes outside the retention formatting.
- All existing unit tests must keep passing (`cargo test
  --release`, 6 tests). Add tests for the lazy path (format on
  first use, memoization, the unusual-object fallback) where the
  shape warrants it.
- Build with `~/.cargo/bin/cargo build --release`. No new
  dependencies unless the fix truly needs one (say why if so).

## Smoke check you can run yourself

```
cd ~/workspace/beezy/bestbook-witness-rs
./target/release/bestbook-witness-rs replay \
  --mapping reference/bestbook_mapping.json \
  --out-all /tmp/agy300_all.jsonl --out-nba /tmp/agy300_nba.jsonl \
  --max-records 300 -- \
  ~/workspace/beezy/bestbook-eval/bestbook_stream_seg7455.jsonl.gz
```

The JSON summary's `cpu_s` is the isolated drag measure (pre-fix
~4.7 CPU-s on the report's footing; ~3.7 on a quieter box). Your
fix should move it materially toward the ~2.9 no-retention figure.
The outputs must byte-match the pre-fix outputs (the coordinator
holds copies; check yours against `shadow/gate80/py/` outputs with
`--max-records 80` for a quick parity smoke).

## Deliverable from you

A short summary: what the drag was in your reading, what you
changed (files and mechanism), any design tradeoff you made on
memory, and your own smoke numbers. The coordinator then re-runs
the full verification (gate + chain parity, three-way CPU bench,
cache round-trip) independently.
