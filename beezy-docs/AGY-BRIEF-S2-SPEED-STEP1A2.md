# AGY BRIEF: OPS-226 S2 pure-speed build, Step 1A.2 — index TapeConsensus.lines_for (kill the full scan)

Worktree: ~/workspace/beezy/s2-read-budget-wt (repo /home/hatch/workspace/mlb-betting-main)
Code dir: beezy-ops/mak02-participation/
Branch: beezy-ops/ops-226-read-budget-build2 (base: Step 1A tip, 4bca541).
Python: /home/hatch/workspace/.rw-venv/bin/python.

Problem (measured in Step 1A): TapeConsensus.lines_for
(consensus_tape.py:1152) computes
`sorted({float(k[4]) for k in self._keyed if k[:4] == prefix})` — a full
scan of the entire keyed-row dict on EVERY call, under the lock.
Prop-heavy RFQs make ~144 tape calls; Cohort B stage (b) totals were
p95 147 ms (Step 0, direct) and p95 263 ms (Step 1A snapshot service —
the scan dominates; removing foreground file I/O was not enough). The
ruling's Stage 4 bar is bestbook_lookup_ms p95 <= 10 ms; under a
per-RFQ-total reading this scan alone breaks it, and under a per-call
reading it eats the whole budget. Fix the scan.

Hard constraints:
- consensus_tape.py ONLY (plus tests and profile_replay.py flags if
  needed). No other shipped file changes. Behavior identical: for any
  tape state, lines_for returns exactly what the scan returns today
  (same values, same sorted order), and every other TapeConsensus
  method is untouched in behavior.
- Full suite before/after; report both counts (baseline 587 passed).
  The live runner is not restarted; nothing deploys. Do NOT push.

Implement:
- A maintained index `self._lines_by_prefix: dict[tuple, set[float]]`
  mapping the 4-tuple prefix (bb_event, market, period, subject) to the
  set of float(k[4]) line values, updated at EVERY site that mutates
  self._keyed: _store_row (key insertion), the prune loop around
  line 650 (key removal — check whether it deletes keys; if it does,
  the index must drop values whose last key vanished: maintain a
  per-(prefix, value) refcount dict if removal exists, else document
  why adds-only is exact), and _reset_state (clear both).
- lines_for becomes: with the lock, return
  sorted(self._lines_by_prefix.get(prefix, ())) — copying semantics
  identical to today (a fresh list).
- Mind the key shape: _keyed keys are tuples of length >= 5 where
  k[:4] is the prefix and k[4] is the line; verify from _store_row and
  the key constructors, including any key with a non-float-castable
  k[4] (today's code would raise inside the set comprehension on such
  a key when its prefix matches... check: the comprehension only
  evaluates float(k[4]) for keys whose k[:4] == prefix; a bad k[4]
  under a queried prefix would raise today. Your index build evaluates
  float(k[4]) at insert time for EVERY key — if any real key has a
  non-float k[4], insert-time evaluation changes failure behavior.
  Check the key constructors; if all k[4] are numeric by construction,
  say so with the code reference; if not, store the raw k[4] in the
  index and float() at query time to preserve semantics exactly.)

Tests (extend tests/test_consensus_tape.py or a new
tests/test_tape_lines_index.py):
- Build a fixture tape with multiple prefixes, repeated lines, and
  multiple books; assert lines_for output equals a brute-force scan
  implementation (copy the old expression into the test) for every
  prefix present and for absent prefixes, before and after additional
  ingests (polls) and after a _reset_state + re-warm.
- If the prune path deletes keys: a test that exercises it and asserts
  index/scan equality afterwards.
- A scale check: ingest a synthetic tape producing >= 200k keyed rows,
  then time 1,000 lines_for calls for a hot prefix; assert the median
  per-call time is < 0.5 ms (the scan on 200k keys cannot meet this;
  the index trivially does). Keep the fixture generation fast
  (synthesize rows programmatically, not via a giant file).

Measurement: re-run profile_replay.py Cohort B with
--cohort-b-end-ts 1798668102.27, both direct and --snapshot-tape, and
report stage (b) median/p95 before vs after (before numbers are in the
Step 1A report: direct p95 227.5 ms, snapshot p95 263.1 ms on the
current tape copy; your run uses a fresh copy — report the fresh
before/after pair from the SAME copy by running the pre-change code
from a stash or a scratch worktree if needed; if that is impractical,
say so and compare against the 1A numbers with the caveat).

Commit on the branch:
"OPS-226 S2 speed Step 1A.2: lines_for prefix index (kill full _keyed scan)"
Report: commit SHA, suite counts, where _keyed mutates and how the
index stays exact (incl. the prune/refcount answer and the k[4] type
answer), the scale-check timing, the Cohort B before/after numbers,
and any deviation.
