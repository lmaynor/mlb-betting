# AGY BRIEF — OPS-232 Build 1: witness follower throughput (Neon spec)

Work in this repo only: `~/workspace/beezy/bestbook-witness-rs-build1/`,
branch `ops-232-build1-throughput` (baseline commit d8b8cc0 = the
production source of Dec 29, 2026). Commit per logical step with
clear messages. Do NOT touch anything outside this repo. Do NOT
deploy, do NOT restart any service, do NOT write into `live/`,
`../bestbook-eval/`, or the production project dir.

## The one absolute rule

PARITY IS ABSOLUTE. The follower's emitted tape bytes for any
input record sequence must remain byte-identical to the baseline
build's. The CPython-parity data panics in witness.rs (float()
TypeError cases etc.) are by design and stay. `py_dumps` formatting
rules do not change. If a design point below conflicts with
parity, parity wins and you flag it in your final summary.

## Why

Production postmortem (TAPE-STALENESS-ROOT-CAUSE-2026-12-29.md):
at the Dec 29 evening peak the follower processed at ~0.95x stream
rate and fell ~64 min behind, because (a) the supervisor restarts
the follower at every 2 GiB tape roll (15 restarts in 71 min, each
reloading the board cache), (b) the ~195 MB JSON board cache is
rewritten in full every save (2–9 s each), and (c) tape writes
panic after a retry loop when the disk quota answers EDQUOT.
Build 1 removes all three and adds the Dec 26 Neon Rank 4 hot-path
item (Ranks 1–3 are already in the baseline: typed borrowed parse
in raw.rs, interned book/side + FxHashMap, Canonical/Custom price
repr, streaming typed cache load — verify before assuming, do not
rebuild them).

## Build items

### 1. In-process roll-without-restart

- The Witness output layer (both tapes independently) tracks the
  exact bytes on the open segment: initial size from file metadata
  at open (append mode), plus every byte written since.
- Before writing a row that would push the current segment past
  ROLL_LIMIT − 4 MiB (ROLL_LIMIT default 2 GiB, the ceiling is
  non-negotiable), roll first: flush, close, rename the segment to
  `<tape path>.<UTC %Y%m%dT%H%M%SZ>.jsonl` (exactly the existing
  rotation naming the compression sweep discovers), create a fresh
  segment at the tape path with mode 0660, continue writing.
  BoardState stays hot in RAM; zero reload; the roll pause is the
  flush+rename+open time only.
- Tape paths may be symlinks (production): resolve the canonical
  target at open with fs::canonicalize and roll the TARGET (rename
  target, recreate target); writes keep going through the original
  path.
- Add a `--roll-bytes N` follow/replay flag (and env
  WITNESS_ROLL_BYTES) overriding ROLL_LIMIT for tests; default
  2147483648.
- Rolls are counted, with max roll pause ms, in the run stats
  (item 5).
- Supervisor: edit `live_supervisor.sh` in this repo so a roll no
  longer restarts the follower: remove the maybe_roll
  stop/roll/relaunch duty (keep a TAPE_STATUS size log), keep the
  state shim, cache mirror, mapping build, stale-output check,
  and sweep duties; add `nice -n 19` to the systemd-run launches
  of tape_compress_sweep.py (the out-of-band janitor: compresses
  rotations, verifies sha256, retires originals) — the retention
  cap script already enforces the total-bytes ceiling out-of-band.
  Header comments updated to describe the new division of duties.
  This script is delivered as code only; it is NOT installed.

### 2. Base-plus-delta board-cache persistence (new src/board_store.rs)

Replaces the recurring full-JSON cache rewrites on the follow
path. Legacy JSON load/save stays for migration and export (below).

- Base snapshot `bestbook_board.base`: header (magic `BBWB1`,
  format version, the cache pos serialized as JSON, built_utc)
  followed by the board's lines, each length-prefixed, serialized
  with the EXISTING line cache text (board_cache::line_cache_text,
  the exact bytes the JSON cache would carry for that line), the
  whole payload streamed through a zstd encoder into the file via
  BufWriter. Add `zstd = "0.14"` to Cargo.toml (present in the
  local registry cache; build must work offline).
- Delta log `bestbook_board.delta`: append-only. Each flush
  appends one record per dirty line: length-prefixed line_id +
  payload (the line's current cache text) or a tombstone frame
  for a line no longer on the board, each record ending with a
  CRC32 (implement a small CRC32 in-module; no new dep) so a torn
  tail from a kill -9 is detected on load and the delta is
  truncated at the last good record.
- Dirty tracking: BoardState records which line ids changed.
  BoardState::apply must mark dirty: every line in msg.lines,
  every line_ref in msg.prices and msg.removed_prices, every id
  in msg.removed, and on resync every held line. The cache layer
  drains the set at each flush. (Witness::process_diff already
  computes the affected set; BoardState-level marking is the
  robust place — do it there.)
- Flush cadence on the follow path: every 30 s of fold (checked
  at the existing checkpoint cadence) and at the stop-at
  rendezvous. A flush serializes only the dirty lines. Target:
  sub-20 ms typical; durations recorded for stats (item 5).
- Load: if a base exists, stream-decode (zstd) and parse lines
  via the existing Line::from_sj path; then replay the delta in
  order (later record wins; tombstone removes). Apply the legacy
  loader's doubt semantics: pos segment rotated away, cache older
  than BOARD_CACHE_MAX_AGE_S (judge by the newest of base/delta
  mtime), or any structural corruption in the BASE → ignore the
  whole cache (empty board, caller's position), exactly like
  load_board_cache. A corrupt delta RECORD only truncates the
  delta tail, never the base.
- Compaction: when the delta file exceeds 64 MiB (checked at each
  flush), rewrite the base from the current in-RAM board
  (streamed, tmp + rename), then truncate the delta to zero.
  Count compactions in stats.
- Follow-path wiring: the 900 s JSON save cadence and the 180 s
  mid-poll JSON save are replaced by the delta flush cadence
  above. pos.json/state.json writes are unchanged. Startup order:
  new-format cache first; if absent, legacy JSON cache via
  load_board_cache (migration); the first checkpoint then writes
  the new format. The stop-at rendezvous writes a final delta
  flush + compaction (so shard caches rendezvous complete), and
  merge-caches must assemble new-format caches: extend
  merge-caches to read base+delta inputs and write a merged
  new-format cache (same disjointness/position checks).
- Export CLI: `cache-export --dir <shadow_dir> --out <path>`
  loads the new-format cache and writes the legacy JSON cache via
  the existing save_board_cache, byte-format identical, for any
  consumer that still needs a JSON snapshot. The existing `cache`
  CLI keeps working on JSON caches.

### 3. Lightweight 2-thread pipeline (follow mode)

- Reader thread: owns stream enumeration (tape_files), segment
  open/seek (including the gz skip-by-decompress path), line
  splitting, and parse_line. It attaches to each parsed record
  its position-after (segment key, offset, next live_seg), the
  exact bookkeeping the poll loop maintains today. Records are
  grouped into chunks (default 512 records) and sent over a
  bounded std::sync::mpsc::sync_channel(8). Added RSS from
  buffering must stay under 20 MiB.
- Folder thread: owns the Witness, the position, checkpoints,
  cache flushes, state writes, mapping reloads — every side
  effect, in exact stream order, byte-identical emissions.
  Position adopts each record's attached position as it folds.
- Preserve observable behavior: state.json written at least as
  often as today (after every idle poll cycle and every ~20 s
  during a heavy fold); the 20 s flush cadence during a fold;
  stop-at-key rendezvous (reader stops before the stop key,
  closes the channel with a terminal marker; folder drains, does
  the final cache write, exits); shard filtering unchanged;
  ckpt-index lines appended at the same checkpoints with the
  same content.
- When caught up, the reader waits poll_ms and rescans, exactly
  the current poll rhythm; no busy spin.
- NO rayon, no data-parallel fold. BoardState stays
  single-threaded in the folder. Replay mode stays
  single-threaded (it shares the Witness).

### 4. EDQUOT/ENOSPC resilience

- Log sink (new src/log.rs): all follower/witness runtime logging
  goes through it. Writes to stderr under a Mutex, errors ignored,
  dropped lines counted in an AtomicU64 exposed in stats. Nothing
  in the logging path may panic. (This kills the Defect C stderr
  panic: eprintln! panics when stderr write fails.)
- The final machine-readable summary lines (replay/follow stats)
  are written with ignored-error writes.
- Cache/delta/base write failures: non-fatal. Warn via the sink,
  skip the checkpoint, run one janitor reclaim (below), keep
  folding.
- Tape write/flush failures: replace write_tape/flush_tape's
  retry-then-panic with this state machine:
  1. On error: run ONE synchronous janitor reclaim, then retry
     the write up to 3 times with backoff 100 ms, 500 ms, 2 s.
  2. Janitor reclaim (in-process, bounded, journaled to the sink
     and a reclaim journal file in the shadow dir): delete, in
     order — stale *.tmp files in the tape dirs and shadow dir;
     uncompressed rotations whose compressed twin exists (the
     sweep's verified twins: a `.jsonl.gz` sibling of matching
     name); oldest compressed rotations while total tape bytes
     exceed the retention ceiling (275 GiB, read the constant
     from tape_retention_cap.py's value and mirror it). NEVER
     touch live tape paths, the current segment, stream files,
     pos/state, or the board base/delta.
  3. Still failing: enter DEGRADED_DISK_FULL. Update the status
     file (below), fire the out-of-band alert immediately and
     again at 5 min (alert = status file update + an alert file
     in /tmp, which is a different filesystem, + sink line).
     Keep folding into RAM: BoardState and the in-RAM position
     keep advancing; emitted rows are counted (dropped_records,
     dropped_bytes) instead of written. Probe writability every
     5 s (create+write+sync+delete a probe file in the tape dir).
  4. First successful probe: force a clean roll — close the
     current segment as-is, open a fresh segment whose FIRST line
     on BOTH tapes is one JSON control line:
     {"type": "RECOVERY_GAP", "gap_start_utc": "<iso>",
      "gap_end_utc": "<iso>", "dropped_records": N}
     (gap stamps from the first/last dropped records' recv_utc),
     clear the degraded state in the status file, resume.
  5. Degraded continuously for 15 min: exit cleanly with process
     exit code 78 (EXIT_DISK_EXHAUSTED), never a panic, after a
     final status-file update.
- Status file: `<shadow_dir>/witness_status.bin`, pre-allocated
  at startup to a fixed 256 bytes (create + set_len once), then
  updated only via FileExt::write_at (pwrite) at offset 0 with a
  fixed-layout record: state byte (0=OK, 1=DEGRADED_DISK_FULL),
  degraded-since epoch, dropped_records, dropped_bytes,
  last-probe epoch, episode count. Padding zeroed. Because the
  blocks are pre-allocated, status updates keep working on a
  full disk.
- The tape sink must sit behind a small internal abstraction so
  unit tests can inject write failures (a trait or an enum with a
  test double — keep it minimal).

### 5. Instrumentation (acceptance evidence)

- Per-record fold+emit latency: time Witness::process per record
  in the folder/replay loops into a log-scale bucket histogram;
  report count and approximate p50/p99/max in stats.
- Delta-flush durations: keep every duration (30 s cadence, few
  hundred per run max); report exact p50/p99/max.
- Roll count/max pause, compaction count, delta flush count,
  dropped log lines, dropped records/bytes, degraded episodes:
  in a stats JSON written at exit to `--stats-out <path>` (follow
  and replay) and merged into state.json's writes as extra keys
  (existing keys unchanged).

## Tests

- `cargo test --release` green: all 25 baseline tests plus new
  unit tests covering: roll boundary (a row that would cross the
  limit rolls first; concatenation of segments equals the
  unrolled byte stream), base+delta round-trip (incl. tombstone
  and torn-tail truncation), dirty-set draining, RECOVERY_GAP
  emission after injected failures clear, degraded state machine
  (enter on persistent failure, exit code path after the
  15-minute condition — test with an injected clock or a
  shortened threshold parameter, do not sleep 15 minutes),
  status-file fixed layout round-trip.
- Commit per item (1–5), tests green at each commit.

## Final summary (required from you)

Commits with hashes; what each build item landed as; every
deviation from this brief and why; anything unbuildable as
written; the exact commands to run the three acceptance cases
(peak-hour follow replay, kill -9 cache reload, EDQUOT fault
injection) against your build.
