# S2 branch reconciliation: one deployable build (OPS-226)

Date: Dec 30, 2026 (lane run Dec 31, 2026 UTC). Task: reconcile the two S2 code
lines into one deployable build, ready for a re-arm that has NOT been
authorized. Nothing was deployed and the runner was not started; the arm
stays paused on Luc's order (pause marker in place, verified below).

## Bottom line

One reconciled branch: **beezy-ops/ops-226-reconciled at
5a00fcf4fae96bff865fbf1e72ae9f6484369ef0**, a merge of the speed-build tip
8a2db82 and the liveness tip 8edcd70 over their common base, the live stopgap
build 839fb09. The two lines never actually disagreed about consensus_tape.py
semantics: Step 1A.2's lines_for index and the liveness poll() read bound
live in different functions of the same file. The three textual merge
conflicts were Step 1A's RLock wrap and external_poll_only parameter
colliding with the liveness patch's context lines, and they are resolved by
keeping both mechanisms verbatim. Full suite on the reconciled build: 645
passed, 2 skipped, 0 failed. The poll-fix replay re-run on the reconciled
code reproduces the liveness lane's proof exactly (512 bounded calls,
identical 1,426,299 rows). Step 3 parity stands unre-run: every
decision-path module is byte-identical to the speed tip.

## The two lines, and what each had that the other lacked

Both lines descend from 839fb09 (the live stopgap build: venue-age intake
drop at 15 s, newest-first, rfq_deleted eviction, screens), which is their
merge base.

- Speed line (beezy-ops/ops-226-read-budget-build2, tip 8a2db82, 16 commits
  over 839fb09): Step 0 profiling harness; Step 1A tape snapshot service,
  metadata cache, async single-writer journal; Step 1A.2 lines_for prefix
  index (consensus_tape.py); Step 1B P0 booking guards and the
  evaluate/commit worker pool; Step 2 Rust s2-intake; Step 3
  S2_INTAKE_MODE adapter (core_runtime + intake_client, rust_uds behind the
  toggle); Step 4 shadow/stress tooling.
- Liveness line (beezy-ops/ops-226-liveness-fixes, tip 8edcd70, 4 commits
  over 839fb09): fc4e8ec in-process liveness watchdog (240 s bound, exit 1)
  plus the service-guard stall backstop; 3dbe6cf guard systemctl timeout
  fix; 183f062 the TapeConsensus.poll() per-call read bound (the wedge root
  fix); 8edcd70 the deliberate-pause marker checks (guard and runner
  startup) plus the watchdog faulthandler stack dump.

Overlap was exactly three files: consensus_tape.py, s2_config.py,
s2_runner.py. s2_config.py (pause helper at the top vs one S2Config field)
and s2_runner.py (watchdog and pause check vs the metadata-cache wiring and
one journal flush barrier) touched disjoint regions and auto-merged;
s2_service_guard.py is the liveness version unchanged (the speed line never
touched it), and s2_engine.py is the speed version unchanged (the liveness
line never touched it).

## The consensus_tape.py question, answered

Did the two changes truly conflict? In provenance only, not in substance:

- Step 1A.2 (783f713) maintains a `_lines_by_prefix` index, updated in
  `_ingest_line` at the single `_keyed` insertion point, cleared in
  `_reset_state`, and read by `lines_for`. It does not touch the read path.
- Step 1A (68ce735) wrapped `_read_from` and `poll` in the TapeConsensus
  RLock and added the `external_poll_only` constructor parameter and the
  snapshot warm-tail branch in `poll`.
- The liveness fix (183f062) adds the `POLL_READ_BUDGET_BYTES` constant, a
  `poll_read_budget_bytes` constructor parameter, a `max_bytes` keyword to
  `_read_from` with a budget break after each ingested line, and passes the
  budget from `poll`'s steady-state return.

The liveness patch was written against the pre-Step-1A file, so its hunks
landed on the same signature and body lines Step 1A had rewritten: three
conflict regions (constructor, `_read_from`, `poll`). Resolution, by hand:

- Constructor carries both parameters (`external_poll_only`,
  `poll_read_budget_bytes`) and both assignments.
- `_read_from` keeps the speed line's RLock wrapper and gains the
  `max_bytes` keyword; the budget break sits inside the locked loop at the
  exact point the liveness patch put it (after a complete line is
  ingested, offset committed after the loop), so a budget stop always
  resumes from a complete-line boundary.
- `poll` keeps the speed line's lock and the external_poll_only warm-tail
  branch, gains the liveness docstring paragraph, and its steady-state
  return passes `max_bytes=self.poll_read_budget_bytes`.
- Warm reads stay unbounded, as in both parents: `_warm()` and the
  snapshot service's first-sight warm-tail read call `_read_from` without
  `max_bytes`. Only the steady-state poll path is budgeted.

## What the reconciled build carries

- The stopgap intake as the live path, unchanged (python_direct;
  s2_runner.py's decision loop is the speed tip's, plus the liveness
  watchdog and pause check around it).
- The poll() per-call read bound (4 MB, POLL_READ_BUDGET_BYTES).
- The lines_for prefix index.
- The Step 1B booking guards (pending_reconcile bookkeeping, rfq_id-keyed
  acceptance promotion, evaluate/commit seam and worker pool) in
  s2_engine.py / speed_core.py, byte-identical to the speed tip.
- The liveness watchdog with faulthandler stack dumps, the guard stall
  backstop, and the guard timeout fix.
- The pause-marker checks: the service guard checks `pause.active` after
  unit install and before every start path, and the runner exits 0 without
  arming if started while the marker exists.
- The rust_uds adapter behind S2_INTAKE_MODE, defaulting to python_direct
  (core_runtime.py: the mode resolves to python_direct unless the variable
  is set to rust_uds). With the toggle off, the build behaves as the
  current live arm does. The Step 5 cutover remains Luc's separate call
  and is not taken, pre-staged, or defaulted anywhere in this branch.

Deliberately left out: nothing from either line was dropped. The Step 4
shadow/stress tooling (shadow_tools/, profile_replay.py, parity_replay.py)
rides along as tooling only; it is not part of the live path. No behavior
was re-tuned during the merge: the only hand-written code in the merge
commit is the three conflict resolutions described above.

## Proof

Full suite (`.rw-venv` python, pytest tests/ in
beezy-ops/mak02-participation): **645 passed, 2 skipped, 0 failed** in
62 s. Baselines measured the same way: speed tip 629 passed; liveness
branch 588 passed (per its lane report). The reconciled count is the union
with no losses: the 16 net-new tests over the speed tip are the liveness
line's test files (test_s2_liveness_watchdog.py, test_launch_guards.py,
and the poll-budget additions to test_consensus_tape.py), and the 2 skips
arrive with them. Targeted re-run of the five tape/guard files
(test_launch_guards, test_s2_liveness_watchdog, test_consensus_tape,
test_tape_lines_index, test_tape_snapshot): 46 passed.

Poll-fix replay, re-run on the reconciled code. The original proof segment
(bestbook_books.jsonl.20261231T011550Z.jsonl, 2,143,289,201 bytes) was
deleted from the tape store by retention, but the proof directory's
hardlink (~/workspace/beezy/s2-poll-proof/replay/tape.jsonl) preserves the
identical bytes, and the re-run used them (same segment, same script, only
the import path pointed at the reconciled worktree; the script and the
original proof directory were not modified):

- Old semantics (poll_read_budget_bytes=None): ONE poll() call, 161.1 s,
  1,426,299 rows ingested.
- Fixed semantics (4 MB budget): 512 poll() calls, slowest call 0.514 s,
  drain 122.9 s back-to-back, final offset exactly the segment size,
  1,426,299 rows ingested.

Row counts are identical between the two semantics and identical to the
liveness lane's original proof on the same segment (512 calls, 1,426,299
rows; its slowest call was 0.702 s and its single old-semantics call
86.5 s; the wall-clock differences are this box's load, the structure and
the counts are the same). The reconciled code changes no consensus rows.

Step 3 parity: NOT re-run, on diff evidence. The reconciliation's diff
against the speed tip (git diff 8a2db82..5a00fcf) is exactly the liveness
line's seven files (consensus_tape.py, s2_config.py, s2_runner.py,
s2_service_guard.py, and the three test files), 809 insertions and 5
deletions, the same shape as the liveness line's own diff against
839fb09. s2_engine.py, speed_core.py, core_runtime.py, intake_client.py,
journal.py, journal_async.py, parity_replay.py and the whole s2-intake
crate are byte-identical to the speed tip, so the Step 3 parity evidence
(0 outcome diffs on Cohort A decisions, drop accounting matched) was
produced against exactly the decision code this branch carries. Inside
consensus_tape.py, the only change relative to the speed tip is the poll
read bound (six hunks: the constant, the constructor parameter, the
`_read_from` keyword and break, the poll docstring and budgeted return);
the lines_for index, `_ingest_line`, `_reset_state`, the RLock and
TapeSnapshotService are untouched, and the replay above proves the bound
yields identical rows.

Pause marker: still in place in the state dir
(~/workspace/beezy/mak02-participation-s2/pause.active, Luc's order of
Dec 30, 19:19 CT), and the reconciled s2_config.read_pause_state returns
its payload on a read-only import check. Guard and runner-startup pause
behavior is covered by test_launch_guards in the green suite; the guard
file itself is byte-identical to the liveness tip, whose live pause proof
is in S2-ARM-LIVENESS-FIXES-2026-12-30.md. Nothing was started, stopped, or
re-armed by this lane.

## Push and the re-arm statement

The branch is pushed to lmaynor/mlb-betting as
beezy-ops/ops-226-reconciled via the Git Data API route; the merge commit
was the only object missing server-side (both parents were already
ref-reachable), and the created ref was read back at exactly
5a00fcf4fae96bff865fbf1e72ae9f6484369ef0.

A re-arm, when Luc orders it, deploys beezy-ops/ops-226-reconciled at
5a00fcf4fae96bff865fbf1e72ae9f6484369ef0 and nothing else: the existing
procedure (guard --clear-pause, guard start, then journal verification of
s2_canary_cap_applied at the $5 bound, the shard-1 balance, and
s2_runner_start) runs this build. Until then the arm stays paused.
