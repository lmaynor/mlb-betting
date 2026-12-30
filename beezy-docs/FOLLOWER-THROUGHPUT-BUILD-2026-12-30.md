# OPS-232 Build 1: Rust witness follower throughput build

Date: 2026-12-30. Lane: OPS-232 (witness tape staleness), Build 1 of the Neon
spec filed at
`~/workspace/beezy/argon-rulings/2026-12-29-ops232-ops226-follower-ratelimit-spec-NEON-RULING.md`.
Code hand: agy (default model), worktree
`~/workspace/beezy/bestbook-witness-rs-build1/`, branch
`ops-232-build1-throughput`, tip `f536152`. Diff reviewed by the lane parent
before acceptance testing. NOT deployed; the production follower was not
restarted by this lane.

## What was tested, what happened, what it means (plain language)

The Dec 29 root-cause report showed the BestBook feed was healthy all evening
while our Rust witness follower fell about 64 minutes behind at peak: it
processed the stream at roughly 0.95x the rate the stream arrived, and every
tape roll forced a supervisor restart that reloaded a ~195 MB board cache from
disk. Build 1 set out to fix that: rolls inside the process with no restart, a
compact base-plus-delta board cache instead of full ~195 MB JSON rewrites, a
2-thread read/fold pipeline, and disk-full (EDQUOT) handling that degrades
instead of panicking.

All five build items were built and committed by agy, the code builds clean,
and all 35 unit tests pass (25 pre-existing + 10 new). On a 200,000-record
slice of the Dec 29 peak window, the new binary's output tapes are
byte-identical to the old binary's (SHA-256 match on both tapes) — the speed
work did not change what the follower writes.

The crash test (kill -9 mid-stream) worked as designed: the restart found a
torn delta tail, truncated it back to the last committed record, and resumed
from the last committed position. The disk-full test on a 16 MiB capped mount
worked as designed: the follower raised DEGRADED_DISK_FULL about 1 second
after the disk filled, kept folding in RAM while counting 533,583 dropped
records across two episodes, never panicked, and on free space produced a
clean roll whose first line is a valid RECOVERY_GAP record on both tapes.
The same machinery then proved itself unplanned at full scale: during the
first acceptance replay attempt, the workspace hit its write quota (os error
122) and both test followers degraded, counted ~850k dropped records each,
and recovered cleanly with RECOVERY_GAP rolls when space freed. Zero panics.

What did NOT pass as written: the headline speed bar. Across four attempts
(the first polluted by a workspace quota fill, the second stopped early,
the third killed by a VM reboot at segment 13, the fourth and most complete
stopped at 75% after two more quota episodes), the new follower folded the
peak hour at 0.62x-1.05x the stream rate depending on box load, best
sustained windows near 1.0x, against the brief's 2.00x bar (30.0 minutes
wall) and 1.75x worst-window bar. The structural criteria passed: 8
in-process rolls with zero restarts, max roll pause 77 ms (bar 1,000 ms),
25 compactions. Three numeric bars missed badly: delta-flush p99 was
seconds (bar 50 ms), per-record fold+emit p99 was 1,073.7 ms on the clean
run (bar 250 ms), and peak RSS reached 907 MiB (bar 450 MiB) because the
replay board grows to 121,021 lines, several times the live board the bar
was calibrated on. Byte parity against the pre-Build-1 binary passed
everywhere it could be measured: a 200,000-record slice is byte-identical,
and the most complete follow run is byte-identical to the baseline replay
over the baseline's surviving span (2,897,389,853 all-tape bytes and
1,361,498,704 nba-tape bytes, the first 1,049 stream-seconds). A
full-window reference never survived: the baseline replay itself was
killed at 28% by the workspace quota, panicking while printing to stderr
(os error 122), the exact panicking-write defect Build 1 removes. Full
detail in case 1.1 below.

The reload bar (base+delta reload in at most 5.0 s after kill -9) is met on
CPU cost and not demonstrated on wall clock on this shared box: loading a
store of 8,988 lines plus 120,350 delta records costs 2.5-2.7 s of CPU, but
measured wall time to "start pos" was 9.1-18.5 s across six trials because the
box was running at load average 3-12 the whole evening (a three-shard
production catch-up, the production follower, a hillclimb harness, the S2
desk, and this lane's own runs). On the acceptance's stated conditions
(production VM class with realistic co-tenant load) the CPU cost implies a
pass; on this box tonight the wall number does not show it. The same
contention caveat applies to the case 1.1 wall clock above.

Bottom line: the build is correct (byte-parity everywhere measurable,
crash-safe, disk-full-safe) and structurally removes the two known drags
(restart-on-roll and full-cache rewrites). The 2x speed claim is NOT met:
the measured fold rate on the peak-hour corpus is about 1.0x the stream
rate in the best conditions seen tonight, roughly the old build's live
rate, because the sequential fold of fat snapshot records (about 130
records per 268 MB segment, median 268-537 ms of fold per record) is the
binding cost and the design correctly forbids parallelizing it. The wins
that did land are recovery-side: reload after kill -9 is seconds of CPU
instead of a ~195 MB JSON parse, rolls cost 77 ms instead of a restart,
and disk-full degrades instead of killing the follower (proven three times
tonight, once at production scale). Recommendation: do not deploy on the
2x claim; if this build is deployed, deploy it for the resilience and
recovery properties with eyes open that peak-hour staleness will persist
near current levels, and take the delta-flush fix (drop the per-flush
sync, shorter cadence) as the next build's first item. Nothing here blocks
the Friday close for the S2 lane; the production bridge lane keeps the
tape current operationally in the meantime.

## What agy built (diff summary)

Baseline commit `d8b8cc0` is the production source as of Dec 29. Five commits,
one per brief item:

1. `d1e2ce8` Item 1, in-process roll: `RollingTape` tracks exact bytes on the
   open handle; before a row would cross the effective limit (2 GiB minus
   4 MiB) it flushes, closes, atomically renames to
   `<target>.<UTC stamp>.jsonl` (collision-safe, matches the compression
   sweep's discovery pattern), and opens a fresh segment; BoardState stays in
   RAM. The supervisor script loses its restart-on-roll duty (it keeps tape
   status logging and launches the compression sweep at `nice -n 19`).
2. `17a79d9` Item 2, base-plus-delta board store (`board_store.rs`, new):
   binary base snapshot (magic `BBWB1`, zstd level 1, streamed via BufWriter,
   tmp+rename) holding each line's exact tape text; append-only delta log of
   CRC32-framed upsert/tombstone records that take effect only at commit
   records; a torn or corrupt tail is truncated to the last commit on load,
   leaving the base intact. Dirty lines flush every 30 s; compaction into a
   fresh base when the delta passes 64 MiB. Load keeps the legacy doubt
   semantics (stale by newest-file mtime, rotated-away position, or any
   corruption means the cache is ignored). Legacy JSON cache is read once
   for migration when no store exists. `cache-export` CLI emits the legacy
   JSON snapshot offline (plus the final boards); `merge-caches` reads the
   new format. The Dec 27 Ranks 1-4 hot-path work was verified present in
   the baseline (typed borrowed parse, interned book/side with FxHashMap,
   2-variant price enum, streaming cache load); Rank 4's reusable emit
   buffer was already effectively covered by the typed emitter.
3. `ddd7ebf` Item 3, 2-thread pipeline (follow mode): a reader thread reads
   stream lines in exact order, attaches the position-after to each line,
   and sends chunks of up to 512 records over a bounded `sync_channel(8)`;
   the folder thread parses, folds BoardState sequentially, and owns every
   side effect (tapes, checkpoints, state). No rayon, no parallel fold; the
   parallel catch-up remains a supervisor recovery mode only. Deviation from
   the brief's letter: the brief said thread 1 "reads and parses"; agy reads
   and splits lines on thread 1 and parses on the folder thread. Parse cost
   therefore stays on the folder's critical path (see throughput notes).
4. `d0d4807` Item 4, EDQUOT resilience (`log.rs`, new; `witness.rs`):
   all logging routes through a non-panicking sink with a dropped-lines
   counter; every tape/cache/state write path returns `io::Result` and is
   handled (the remaining panics are data-invariant assertions, not I/O).
   Tape write failure: one synchronous janitor reclaim, retries at
   100/500/2000 ms, then DEGRADED_DISK_FULL: a pre-allocated 256-byte status
   file is updated by pwrite (state byte, degraded-since, dropped
   records/bytes, last probe, episode count), an alert file fires at entry
   and at 5 minutes, folding continues in RAM counting dropped records,
   probes run every 5 s, and the first successful probe forces a clean roll
   whose new segment begins with a RECOVERY_GAP record (gap start, gap end,
   dropped count) on both tapes. Fifteen continuous degraded minutes exits
   cleanly with code 78 (EXIT_DISK_EXHAUSTED), never a panic. The janitor
   deletes tmp files first, then uncompressed rotations with a `.gz` twin,
   then oldest `.gz` rotations over the 275 GiB cap, and never touches live
   tapes, stream files, positions, or the board store. One weakening to
   note: the janitor accepts a `.gz` twin on existence plus non-empty size,
   where the compression sweep itself verifies hashes before deleting; a
   follow-up should require the sweep's verification record before the
   janitor deletes the only uncompressed copy.
5. `f536152` Item 5, latency instrumentation: log-scale histograms for
   per-record fold+emit and delta-flush durations, compaction and roll
   counters, max roll pause; `--stats-out <path>` writes the run stats JSON
   in follow and replay; state.json gains the same fields as extra keys
   (existing keys unchanged).

`cargo build --release --offline` is clean and `cargo test` passes 35/35.

## Acceptance case 1.3: EDQUOT fault injection (PASS)

Fixture: `unshare -rm` with a 16 MiB tmpfs as the shadow dir, filled to
~3 MiB headroom mid-stream (seg9217 window offset), per
`~/workspace/beezy/build1-acceptance/run_case13_inner.sh`.

- Disk full at epoch 1798607840; DEGRADED_DISK_FULL raised at 1798607841
  (alert file) — 1 s, bar is 5 s.
- Zero panics (the process later exited only on the harness SIGTERM).
- BoardState kept advancing in RAM: episode 1 folded and counted
  153,372 dropped records (96,371,816 bytes) before space was freed.
- On free space: clean roll; the first line of both new segments is
  `{"type": "RECOVERY_GAP", "gap_start_utc": "2026-12-30T02:06:34.318344+00:00", "gap_end_utc": "2026-12-30T02:07:51.693681+00:00", "dropped_records": 153372}`.
- Every line of the post-recovery segments validates as JSON except the
  final line of each, torn by the fixture's SECOND fill (the 16 MiB mount
  refilled ~2 s after recovery at full fold speed and that write failed
  mid-row, starting episode 2). The staged fill/free cycle itself produced
  zero truncated lines; the torn tail is the next episode's failed write,
  the same torn-tail any streaming writer leaves when a write fails
  mid-row, and the reason the delta loader and tape consumers already
  tolerate a torn final line.
- Status file: 256 bytes, fixed layout decodes cleanly (episodes=2,
  cumulative dropped_records=533,583, dropped_bytes=333,375,831).

Unplanned second proof, same night: during the first case 1.1 attempt the
workspace quota filled (os error 122, EDQUOT). Both running test followers
entered DEGRADED_DISK_FULL, reclaimed (nothing eligible), dropped 847,007
and 880,310 records respectively while folding in RAM, and recovered with
RECOVERY_GAP rolls when space freed. Zero panics. Evidence:
`~/workspace/beezy/build1-acceptance/edquot_incident_evidence.txt`.

## Acceptance case 1.2: kill -9 and reload (PASS on consistency; reload wall time conditional, see above)

Run: new-build follow over seg9217-9226 fed one segment per 40 s from the
window offset; kill -9 after 11 observed delta flushes (delta file
65,073,541 bytes). Pre-kill tapes: all 532,603,693 bytes, nba 265,821,588.

- The restart logged `board delta truncated 5737670 torn tail bytes` (the
  kill landed mid-append; the uncommitted tail was discarded) and
  `board store loaded: 9735 lines (+130464 delta)`, resuming at the last
  committed position (seg9220, offset 248,345,587, records 489).
- Consistency against an uninterrupted new-build follow over the same ten
  segments (fresh run after the first comparison run was polluted by the
  workspace quota incident): the killed run's tape is exactly the
  uninterrupted tape with one duplicated window. All tape: 2,996,942 lines
  vs 2,711,018 uninterrupted; the pre-kill prefix (852,243 lines,
  532,603,693 bytes) is byte-identical, the restart re-emitted 285,924
  lines (the rows between the last committed store position and the kill
  point, duplicated exactly once), and the remaining suffix aligns
  byte-for-byte from uninterrupted line 566,319. NBA tape: same result
  (prefix 417,573 lines byte-identical, duplicated window 135,752 lines,
  suffix aligned). Final boards are identical: `cache-export` of both
  shadows yields the same 15,484 lines (exports byte-equal except the
  `live_seg` name, an artifact of the scratch stream dirs).
- Reload timing (dedicated benchmark, crashed store copied before restart):
  kill at delta=42,819,211 bytes; restart loaded 8,570 lines + 97,608 delta
  records. CPU cost of spawn-to-start-pos 1.9-2.7 s across trials; wall
  6.4-18.5 s under load average 3-12 (see the contention note in the
  summary). A second store shape (8,988 lines + 120,350 delta records,
  59 MB delta) cost 2.50-2.69 s CPU per load.

## Acceptance case 1.1: peak-hour replay (the 2x test)

Window (fixed): stream stamps 2026-12-30T02:06:29Z to the end of seg9262,
files seg9217..seg9262 in `~/workspace/beezy/bestbook-eval/`, follow start =
seg9217 uncompressed byte offset 134,095,026 (69 pre-window records skipped).
Reference: the pre-Build-1 binary replaying the identical input (established
project parity pattern). Co-tenant conditions: this VM is shared with the
production witness operation (the production follower, a three-shard
catch-up for most of the evening, the compression sweep), a sibling
hillclimb harness, and the S2 desk. Load average during the attempts ranged
1.2-12.4 on the 1.5-vCPU cell, and the workspace write quota filled three
times (os error 122), interrupting attempts 1 and 4 and killing the
baseline reference at 28%. One attempt was killed by a VM reboot. The
acceptance's "realistic co-tenant load" was therefore exceeded for much of
the night; the best sustained rates below come from the quietest windows
(load average near 1-2) and are the fairest read of the build.

Results, most complete attempt (run new4, follow mode, fresh board,
stopped by the lane at 75% of the window after two quota episodes;
trajectory consistent with attempts 1-3):

- Fold rate: 2,776 stream-seconds in 2,735 wall-seconds = 1.01x overall
  (attempt 2: 0.62x under load average 5-9; attempt 3: 0.68x; attempt 4's
  quietest stretch: about 1.05x). Bar: the full 3,690 s window in at most
  1,800 s (2.00x). NOT MET; projected full-window wall about 61 minutes.
- Worst 5-minute rolling window: attempt 2 measured worst 0.38x, best
  0.96x; no attempt sustained a 1.75x window. NOT MET.
- In-process rolls: 8 total across both tapes (including 2 recovery rolls
  after the quota episodes), zero follower restarts. Bar: at least 3 rolls,
  zero restarts. MET.
- Max roll pause: 77.09 ms. Bar: at most 1,000 ms. MET.
- Compactions inside the window: 25. Bar: at least 1. MET.
- Delta flush: 57 flushes, p50 3,607 ms, p99 34,290 ms (the tail is
  quota-incident stalls; incident-free flushes of 17-28 MB appends still
  ran 1,311-6,481 ms). Bar: p99 at most 50 ms. NOT MET.
- Per-record fold+emit: p50 268.4 ms, p99 2,147.5 ms, max 30,908.9 ms
  (max during a quota stall; the clean uninterrupted case 1.2 run measured
  p50 536.9 ms, p99 1,073.7 ms). Bar: p99 at most 250 ms. NOT MET. A
  stream record is a fat snapshot message (seg9217: 132 records, 268 MB;
  63 folded records emitted 29,753 rows in a probe), so per-record fold
  folds hundreds of lines; per emitted row the cost is roughly 1-2 ms.
- Peak RSS: 907 MiB (bar: at most 450 MiB, zero swap). NOT MET on RSS.
  The replay board grows to 121,021 lines over this window (the live board
  the bar was calibrated on is roughly 10-26k lines, ~195 MB of cache);
  the follower's own swap use was not isolated from the box's.
- Emitted before the stop: 12,782,309 all rows, 6,172,170 nba rows.
- Parity: the baseline reference replay was killed at 28% of the window
  by the quota (it panicked printing to stderr, os error 122, rc=101; its
  tapes end at stream stamp 1798597438.39 with a valid final line). Over
  that surviving span the follow run's output is byte-identical to the
  baseline's: all-tape 2,897,389,853 bytes, SHA-256
  `aaf14de9f7d37c81d4c7fbbe2a3f3cc9dab8fa7fc391d360507368a4c955f930`;
  nba-tape 1,361,498,704 bytes, SHA-256
  `8efdc1eceb34d83572bf51d349899928190f632e700f9ea4cd883fa69a1072d1`
  (verified with cmp over the full span, both tapes). Together with the
  byte-exact 200,000-record slice and case 1.2's complete internal
  consistency, parity is established everywhere the environment allowed
  it to be measured; the full-window 100% hash comparison was not
  obtained because no reference run survived the night.

## Fast parity slice (PASS, pre-acceptance gate)

Baseline vs new binary, replay over seg9217-9219, 200,000 stream records
from the window offset: all-tape SHA-256 `d5621e8c516b433e1fe7d3dd31e235b2e2e46a1b4cfc25d1288565b8fbae1232`
and nba-tape SHA-256 `a3b0cfb9c91525f16c8fdd67c6714530fab47ac0b58802f0cdd07c23075dd4c7`
identical for both binaries (350,040 all rows, 200,701 nba rows).

## Known gaps and deviations (honest list)

- Delta flushes are folder-blocking and slow when the dirty set is large:
  measured flush durations of 1.3-5.8 s for 16-28 MB appends (26k dirty
  lines) under load, one 44.8 s outlier during the quota incident, against
  the brief's sub-20 ms target and the acceptance's 50 ms p99. The flush
  cost scales with distinct lines dirtied since the last flush and includes
  a full `sync_all` of the growing delta file. This is the build's main
  remaining throughput defect. Fixes to try next, in order: drop the
  per-flush `sync_all` (commits are CRC-framed; a process crash already
  cannot tear past the last commit, the sync only buys power-loss
  durability the design does not require), flush on a shorter cadence so
  each append is smaller, or move the append to a background thread fed by
  a snapshot of the dirty set.
- The fold-latency histogram measures `Witness::process` per stream record
  (parse sits outside the timed region, so it understates true per-record
  cost). A stream record here is a fat snapshot message: seg9217 holds 132
  records in 268 MB and 63 folded records emitted 29,753 rows in a probe
  run. On the uninterrupted case 1.2 run the per-record fold+emit p50 was
  536.9 ms and p99 was 1,073.7 ms (max 1,436.8 ms), against the brief's
  250 ms p99 bar: a miss on the letter of the bar. Per emitted row the cost
  is roughly 1-2 ms. The bar as written implies a sustained ~8 MB/s fold
  of snapshot messages; neither the old nor the new build's sequential fold
  reaches it, which is the deeper reason the follower sits near 1x on this
  corpus rather than 2x (see case 1.1).
- The reader thread re-skips the resume offset through the gzip decoder on
  every poll (inherited baseline behavior). At live-tail offsets this burns
  CPU continuously; it does not block catch-up, but it caps tail-following
  headroom on a 1.5-CPU box.
- Parse runs on the folder thread (item 3 deviation above), so the
  pipeline offloads I/O and decompression only.
- The janitor's `.gz`-twin check is existence-based (item 4 note above).
- The RECOVERY_GAP record's `dropped_records` is the follower's cumulative
  counter, not the count for the gap it heads: in the most complete case
  1.1 attempt, the second episode's gap record (gap 02:52:02Z) carries
  811,377, of which 596,196 belonged to the first episode (gap
  02:34:31Z); the second gap's own loss was 215,181. A consumer summing
  gap records would double-count. Fix: snapshot the counter at
  degraded-entry and emit the episode delta.
- If the base snapshot exists but is ignored (corrupt), the follower does
  not fall back to an older legacy JSON cache; it starts from an empty
  board at its saved position. That matches the legacy doubt semantics
  (any doubt ignores the cache) and is the conservative choice.

## Files and records

- Code: `~/workspace/beezy/bestbook-witness-rs-build1/`, branch
  `ops-232-build1-throughput`, tip `f536152` (not merged, not deployed).
- Acceptance harnesses and evidence: `~/workspace/beezy/build1-acceptance/`
  (harness scripts, case logs, proc samples, progress traces, hashes).
  Large scratch tapes were deleted after hashing to protect the workspace
  quota; everything cited here is reproducible from the harnesses and the
  banked segments.
- Registry: OPS-232 step note appended in `~/workspace/beezy/WORKSTREAMS.md`.
