# OPS-62 Bank Integrity Guard Re-scope, Dec 30, 2026: INV-09 and INV-01 under the rolling-window tape policy

Luc's decision (main chat, Dec 30, 2026, about 12:34 PM CT):
"Re-scope the guard to the new rolling-window policy."

## Why the guard was paging

The bank integrity guard's INV-09 still judged the two books
tapes (all_league_books_tape, nba_books_tape) against the old
banked, append-only chain: bank totals could only grow against a
banked-era high-water mark (1.218 TB / 736 GB), every recorded
roll had to stay on disk in chain order, and the live file's first
row had to continue the newest roll's last row within 5 s. After
the Dec 30 firehose purge (TAPE-POLICY-EXECUTION-2026-12-30.md,
160.6 GB deleted), those premises are false by design, so the
guard paged hourly and held both banks blocked: at diagnosis the
state showed inv09_all_league_books_tape at 52 consecutive trips
and inv09_nba_books_tape at 45, with `blocked` =
[all_league_books_tape, nba_books_tape]. The two live failure
messages were exactly the retired premises: "recorded segment(s)
missing mid-chain" (2,469 recorded rolls, all deleted by the
ruling) plus "bank total shrank (roll-aware): 1218016437385 ->
2750819132" for all-league, and a head "chain gap" that was in
fact a 63 s timestamp overlap at the roll join for NBA.

## What the guard now checks (bank_integrity_guard.py)

INV-09 for a rolled bank is now a window check
(_check_bank_window). Retired: bank-total bytes/rows monotonicity
against the banked-era HWM, chain continuity at segment joins,
mid-chain segment loss, and per-segment chain bookkeeping (the
legacy per-bank roll state is pruned by the guard itself on first
sight; it described a bank shape that no longer exists). Kept and
proven, every run, on the current window only:

- (a) Presence and liveness: the live file must exist (unchanged
  missing-bank trip) and must be advancing (a write within
  LIVE_STALE_S = 1800 s; size cross-checked against the previous
  run). Once a bank has rotated, its newest roll must be present;
  a bank that had a roll and now has none trips "newest roll
  missing".
- (b) Newest roll integrity: the newest roll is measured end to
  end every run (full decompressed read for .gz, which surfaces
  CRC and truncation errors; full read for plain). It must be
  non-empty, end with a newline with a parseable last line
  (tail_ok, computed in _measure_segment), and be byte- and
  row-identical to its first complete measurement; a completed
  roll that changes trips "changed after completion".
- (c) Partial last line on the live file: INV-10, unchanged
  (last_line_parses with the 2 s re-read).
- (d) Retention enforcement: at most one superseded roll group
  may linger beside the newest, and only while its newest file
  is younger than RETENTION_MAX_AGE_S = 2700 s (retention deletes
  a group at 900 s of age and the sweep runs per-roll and
  ~5-minutely, so 45 min is >2x the worst legitimate lifetime).
  Three or more roll groups, or a superseded group older than
  the bound, trips.

INV-01 (raw stream, bestbook-eval): no code change was needed and
none was made. tape_files() never required contiguity, so the
window shape (frozen corpus segments 9189-9243 plus the newest
cut segment, everything between deleted) validates as-is, and
the recorder-HWM leg still has teeth under the window precisely
because retention always keeps the newest cut segment: if it
went missing, the on-disk maximum would fall to the corpus and
the HWM (9442 at check time) would trip the leg. Both legs are
proven on traced cases below.

Untouched: the settlement, decision-drift, witness-coverage and
mapping guards; the non-rolled-bank INV-09 path (shadow_decisions,
settlement bank index); the nightly gz-CRC and parquet legs of
this guard.

## Traced proof (integrity-layer/tests/test_invariants.py)

The OPS-77 chain-test class was replaced by TestInv09RollingWindow
and TestInv01WindowShape; every case is built in scratch space,
no production tape was touched. All 18 INV-01/09/10 tests pass
(13 new cases):

- Healthy window passes and clears a pre-seeded legacy block:
  state seeded with blocked=[rollbank], a banked-era segment
  chain and a 10^12-byte HWM; the guard evaluates clean, unblocks
  through its own set_blocked path, prunes the legacy roll state,
  and records window state.
- (a) live file missing -> inv09 trip (PAGE).
- (a) newest roll deleted after a recorded run -> "newest roll
  missing" trip + blocked.
- (a) live file aged 3600 s by utime with no size change ->
  "not advancing" trip + blocked; appending a row restores a
  clean, unblocked run.
- (b) newest .gz roll replaced by non-gzip bytes -> "unreadable
  or corrupt" trip + blocked.
- (b) plain newest roll ending mid-line -> "truncated" trip +
  blocked.
- (b) a valid row appended to a completed plain roll ->
  "changed after completion" trip + blocked.
- (c) INV-10 torn last line on a live file -> inv10 trip
  (pre-existing test, still passing).
- (d) three roll groups -> "retention window exceeded" trip +
  blocked; two groups with the older aged 3600 s -> "retention
  not enforced" trip; two fresh groups -> clean.
- Policy negative case: a live file starting an hour past the
  newest roll's last row (the by-design follower gap) does NOT
  trip.
- INV-01: scratch eval dir with corpus-style segments (9000,
  9001) + newest cut 9950 + LIVE and HWM 9950 -> clean; deleting
  seg9950 -> inv01_hwm trips; an unparseable segment name ->
  inv01_tape_order trips.

Full suite: 53 passed, 9 failed. All 9 failures are in other
guards' test classes (INV-02 witness coverage x4, INV-06
decision drift x2, INV-05 panel x2, witness board cache x1);
none is in INV-01/09/10, and the guards under those tests do not
import bank_integrity_guard (verified by grep), so they are
independent of this change and were left alone per scope.

## Production result

First clean run of the re-scoped guard (the hook's own
interpreter and invocation, no --dry-run): started
2026-12-30T18:43:49Z, silent, exit 0; state updated_utc
2026-12-30T18:43:50Z. A second run at 18:44:20Z was also clean
and stable (no self-trip from the recorded window state).

- blocked: [] (both banks cleared through the guard's own
  set_blocked/clean path on a passing evaluation; no state file
  was hand-edited).
- inv09 trip counters for both banks reset to 0 consecutive.
- Window state recorded: nba_books_tape newest roll
  20261230T165855Z (plain, 1,407,096 rows), live 2,098,858,058 B;
  all_league_books_tape newest roll 20261230T182401Z (plain,
  3,374,041 rows), live 962,351,206 B at first run.
- Downstream view verified with the exact read
  build_executor_feed.py and stream_supervisor.py perform on
  bank_integrity_guard_state.json: blocked = [] (their only
  action key is shadow_decisions, which these trips never
  blocked; the books-tape flags they read alongside are now
  cleared).

## Addendum, Dec 31, 2026: first catch under the re-scoped retention check, and the age-basis correction it exposed

At 2026-12-31T00:01:21Z the guard paged and blocked
nba_books_tape: "retention not enforced: superseded roll
20261230T223120Z is 5400s old, beyond the 2700s bound"
(consecutive trips: 1). The store did hold a superseded roll
group beside the newest at that moment, so the window was, at
that instant, unenforced. This is the first genuine catch by
the re-scoped check (d), and the trace around it is the proof
the kept retention check works; it also exposed a flaw in the
check's own age basis, corrected below.

Timeline (UTC; retention manifest and guard state):

- 22:31:20Z: roll 20261230T223120Z cut on nba_books_tape and
  becomes the newest roll. The sweep's next periodic pass
  (22:32:47Z) deletes the group it superseded (20261230T204222Z).
- 23:58:53Z: roll 20261230T235853Z cut; the 223120Z group
  becomes superseded. The periodic sweep pass at 23:58:20Z had
  run 33 s before the cut.
- 00:01:21Z: the guard runs, sees the superseded group, trips,
  blocks the bank.
- 00:03:32Z: the sweep's next periodic pass deletes the
  223120Z group (2,143,289,123 bytes; manifest delete record),
  279 s after the roll. The deletion that restored the window
  was the sweep's own; no manual deletion was needed or made.

Why the sweep had not removed it sooner: it had not failed,
errored, or skipped the store. live_supervisor.sh launches
tape_compress_sweep.py only periodically (~5 min; manifest
passes at 23:53:13Z, 23:58:20Z, 00:03:32Z), and the 23:58:20Z
pass landed 33 s before the roll, so the group waited one
period. One premise correction, here and in
tape_compress_sweep.py's docstring (both now fixed in the
docstring): no per-roll sweep launcher exists in the current
machinery. Grep of live_supervisor.sh and the Rust follower
source finds only the periodic launch; the sweep's --one mode
has no caller. The worst legitimate enforcement lag is one
sweep period (~5-6 min) after a roll, which a 45-min bound
absorbs easily when measured from the right instant.

That basis was the real defect. _check_bank_window aged a
superseded group from its own file mtime. A roll's mtime is
its cut time, and the roll then spends a full roll period as
the newest roll before it is superseded at all: on
nba_books_tape a fill takes ~87 min at the evening rate, so at
the 23:58:53Z cut the 223120Z group was already 5,253 s old
by mtime, nearly double the 2,700 s bound, and any guard run
landing between a roll and the sweep's next pass would trip.
(The all-league store fills a roll in ~27-31 min, under the
bound, which is why only the slow store paged.) The check's
intent was to bound how long a superseded group may linger
beside the newest; it measured the wrong clock.

Fix (bank_integrity_guard.py, check (d) only; the bound is
unchanged at RETENTION_MAX_AGE_S = 2700 s): linger is now
measured from the newest roll's cut (its file mtime), the
instant the extra group became superseded. A superseded group
still present 45 min after the newest roll was cut still
trips, so a dead sweep is still caught. The trip message now
reports the linger and the newest roll's stem.

Traced proof (integrity-layer/tests/test_invariants.py,
TestInv09RollingWindow): the stale-extra case was re-based to
the corrected basis (newest roll aged 3600 s with the
superseded group still present -> "retention not enforced"
trip + blocked), and a new regression case replays the
production numbers exactly (superseded group aged 5,400 s by
mtime, newest roll cut 147 s before the run -> clean, no
block). Window classes (INV-01/09): 15/15 pass (14 before,
+1 new case). Full suite: 53 passed / 10 failed, and the
failure set is identical to the baseline measured immediately
before this fix (INV-02 x4, INV-05 x3, INV-06 x2, witness
board cache x1; none imports bank_integrity_guard). The
baseline differs from this report's 53/9 by one INV-05 case
(test_inv05_share_judged_population) that fails independently
of this module.

Production proof, all on live flow with no manual deletion:

- The store has been inside the window since the sweep's
  00:03:32Z deletion (read-only grouping probe at 00:15Z:
  exactly one roll group, 20261230T235853Z, nothing pending).
- The next two natural roll cycles on this store each
  self-enforced on the sweep's first following pass: roll
  20261231T003443Z cut at 00:34:43Z superseded the 235853Z
  group, deleted by the sweep at 00:37:14Z (151 s later);
  roll 20261231T005541Z cut at 00:55:41Z superseded the
  003443Z group, deleted at 00:57:51Z (130 s later).
- The guard's own next run, 2026-12-31T01:01:21Z, evaluated
  clean under the corrected basis and cleared the block
  through its own path: blocked = [], inv09_nba_books_tape
  consecutive trips reset to 0. No guard state was
  hand-edited at any point in this catch.
