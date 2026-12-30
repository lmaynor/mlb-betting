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
