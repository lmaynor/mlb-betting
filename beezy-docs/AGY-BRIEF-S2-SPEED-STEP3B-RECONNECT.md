# AGY BRIEF: OPS-226 S2 pure-speed build, Step 3 addendum — UDS lane reconnect in intake_client / core_runtime

Worktree: ~/workspace/beezy/s2-read-budget-wt (repo /home/hatch/workspace/mlb-betting-main)
Code dir: beezy-ops/mak02-participation/
Branch: beezy-ops/ops-226-read-budget-build2 (base: 29b28bb; suite baseline 616 passed).
Python: /home/hatch/workspace/.rw-venv/bin/python.

Problem (found by the Step 4 tooling lane, verified in code): when
s2-intake exits, core_runtime exits instead of reconnecting the three
UDS lanes. RustIntakeClient.run_lifecycle_loop / run_drops_loop return
on EOF (intake_client.py), and S2CoreRuntime._run_work_loop breaks on
work.sock EOF, after which run() closes the client and the state and
exits. The ruling's Step 4 live shadow must span a forced intake
restart (new broker permit, new connect burst) while core keeps
running, and Phase C's operating picture assumes core survives intake
restarts. Fix the client/runtime, in intake_client.py and
core_runtime.py only (plus tests). No s2_*.py edits, no frozen
manifest set edits, no behavior change to python_direct. No push, no
live restart.

Implement:
- Lane reconnect with backoff: each lane (lifecycle, work, drops)
  reconnects independently when its socket hits EOF or a send/recv
  error, with bounded backoff (start 100 ms, double to a 2 s cap),
  until shutdown is requested. The intake process is the server; on
  its restart the socket files reappear in the same socket dir.
- Work-loop survival: _run_work_loop must not exit on work-lane EOF.
  While the work lane is down: stop dispatching (no new evaluations),
  keep lifecycle/drops handling alive on their lanes, and wait for the
  lane to return. On work-lane reconnect, re-issue the initial credit
  window (n = pool_size) exactly once for the new connection.
- In-flight abandonment: dispatches sent on the old work connection
  that never committed are abandoned on reconnect (the intake's queue
  died with its process; the venue re-dumps the book on the new
  connect, so fresh copies of anything still open arrive as new
  frames). Abandoned evaluations must never commit after the reconnect
  (guard commits by connection generation: each work connection has a
  generation number; commit_evaluation results from an older
  generation are discarded and counted in the runtime stats as
  abandoned_on_reconnect). Sequence-order commit bookkeeping must not
  deadlock waiting for an abandoned sequence number: on reconnect,
  advance the commit frontier past abandoned sequences.
- Credit accounting: credits belong to a connection generation. On a
  new generation, reset the in-flight count to zero and issue the
  fresh window; completions arriving from worker pipes for an old
  generation release no credit on the new connection.
- Drops/lifecycle lanes: on reconnect, resume reading; drop batches
  in flight at EOF may be lost ONLY if the intake died before
  receiving them (intake-side concern, already bounded by its ring);
  core must not duplicate-journal a re-delivered batch if the intake
  replays one (if the intake does not replay, say so in your report
  and dedupe nothing).
- Shutdown stays clean: SIGTERM during a lane outage still drains and
  exits promptly (reconnect loops observe the shutdown event).

Tests (extend tests/test_s2_intake_adapter.py):
- Integration: real s2-intake binary in replay --external-consumer
  mode + S2CoreRuntime --shadow over a slow-paced replay corpus;
  SIGKILL the intake mid-run; relaunch it against the same socket dir
  with the remaining corpus; assert core stays alive, reconnects all
  three lanes, re-issues credits, dispatches resume, decisions after
  the restart match the uninterrupted reference outcomes for the
  frames both runs decided (reuse the parity outcome comparison on a
  small corpus), and stats count the abandoned in-flight evaluations.
- Unit: generation guard — a fabricated old-generation evaluation
  result presented after reconnect is discarded, never committed, and
  the commit frontier advances.

Full suite before/after; report both counts. The Step 3 parity runs
do not need re-running for this change IF the uninterrupted path is
byte-identical in behavior (argue it in your report: reconnect code
only activates on EOF/error); the adapter tests plus your new
integration test must pass.

Commit on the branch:
"OPS-226 S2 speed Step 3 addendum: UDS lane reconnect (core survives intake restart)"
Report: commit SHA, suite counts, how generation guarding and the
commit frontier work, whether the intake replays drops after restart,
and any deviation.
