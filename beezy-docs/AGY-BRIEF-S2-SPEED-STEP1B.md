# AGY BRIEF: OPS-226 S2 pure-speed build, Step 1B — P0 booking guards, evaluate/commit seam, worker pool, parity harness

Worktree: ~/workspace/beezy/s2-read-budget-wt (repo /home/hatch/workspace/mlb-betting-main)
Code dir: beezy-ops/mak02-participation/
Branch: beezy-ops/ops-226-read-budget-build2 (base: Step 1A commits at tip).
Python: /home/hatch/workspace/.rw-venv/bin/python.
Spec: Neon ruling ~/workspace/beezy/argon-rulings/2026-12-30-s2-pure-speed-NEON-RULING.md,
Step 1 items (d) and (e) and the Phase A parity bar.

Hard constraints:
- The live runner is NOT restarted or reconfigured; nothing deploys.
  Do NOT push.
- FROZEN MANIFEST SET — do NOT edit candidate.py, journal.py, risk.py,
  engine.py, settlement.py, or manifest.py (manifest.verify() hashes
  them as the OPS-223 control candidate's frozen identity). The
  pending_reconcile bookkeeping in (d) uses ONLY the existing Journal
  API (event, meta_set, meta_get, meta_del — all already used by
  s2_engine.py). New modules must NOT be named s2_*.py at the package
  root (test_s2_isolation asserts exactly 9): the pool module is
  speed_core.py, the parity harness is parity_replay.py.
- process_rfq's external behavior must not change: the full existing
  suite stays green, and the parity harness (below) must show 0 diffs
  against the pre-Step-1 reference. If a clean seam cannot be cut
  without behavior change, STOP that part and report the blocker
  instead of forcing it (see (e)).
- Full suite before and after; report both counts. Expected baseline:
  570 passed, 0 failed (Step 0 tip + the profile_replay rename fix +
  Step 1A additions will have raised the count; report the actual
  before/after numbers from your own runs).

## (d) P0 booking guards (s2_engine.py only; NO journal.py edits — use the existing Journal event/meta APIs)

First MAP what exists and write the map into your report: today's
ambiguous-send path (Q_SEND_UNCERTAIN + sends_paused + recovery), the
recovery protocol's uncertain-send resolution (find it: s2_runner.py
references engine.recovery_protocol; runner.py:1561 checks states
Q_SENT/Q_ACKED/Q_SEND_UNCERTAIN), and the recovery quotes lookup
(user_filter=self, cursor-complete; added in 387280a). Then add ONLY
what is missing from the following:

1. Explicit pending_reconcile: when a send lands in Q_SEND_UNCERTAIN,
   also write a journal event kind "s2_pending_reconcile" {quote_id,
   rfq_id, note} and set journal meta f"pending_reconcile:{quote_id}"
   = send ts. Resolution (in the recovery protocol path, wherever S2's
   uncertain sends are resolved today — extend that code, do not build
   a parallel resolver): look the rfq up in venue evidence (recovery
   quotes lookup by rfq_id). Found -> promote: mark_sent with the
   venue quote id, state Q_SENT, clear the meta, event
   "s2_pending_reconcile_resolved" {outcome: "found"}. Absent ->
   require TWO consecutive complete scans spanning >= 120 s (mirror
   S1's SEND_UNCERTAIN_ABSENT_ROUNDS = 2 / SEND_UNCERTAIN_GRACE_S =
   120.0; track rounds via journal meta keys per quote, the way
   s1_runner.py does) before releasing: ledger.release_quote,
   state Q_UNSENT with note "send_uncertain_absent_on_venue", clear
   metas, event {outcome: "absent_released"}. While any
   pending_reconcile meta exists, resume_sends must refuse (verify it
   already refuses via Q_SEND_UNCERTAIN in QUOTE_RESERVED_STATES; if
   the meta check adds anything, say what).
2. rfq_id-keyed idempotent acceptance promotion: S2Engine gains
   _pending_acceptances: dict[str, dict] keyed by rfq_id.
   on_quote_accepted: if the quote row exists but is not yet in
   (Q_SENT, Q_ACKED) — i.e., Q_INTENT or Q_SEND_UNCERTAIN — stash the
   full acceptance payload (accepted_side, fair_now, inputs_fresh,
   game_ok, receipt_mono, accept_mono, adverse_move, decline_reason,
   leg_markets_ok, now) and return "PROMOTED_PENDING" (a repeated
   acceptance for the same rfq overwrites identically — idempotent).
   If no quote row exists, keep returning "IGNORED". At the two points
   where a quote becomes Q_SENT (the mark_sent after a successful send
   in process_rfq, and the pending_reconcile "found" promotion): after
   marking, if a pending acceptance exists for that rfq, pop it and run
   the normal acceptance path (the existing on_quote_accepted body)
   exactly once with the stashed payload. The confirm side effects
   (confirm_quote call, state transitions, ledger booking) must occur
   exactly once per rfq across any interleaving.
3. Startup hydration: verify S2Runner's startup already hydrates open
   quotes/unsettled positions from the venue before arming (recovery
   protocol at start; s2_arm_blocked_unresolved_recovery events exist).
   If a gap exists (arming possible before hydration completes), close
   it minimally and name the change; if none, state that with the code
   references. (The rust_uds credit gate that consumes hydration is
   Step 3; here only the engine/runner invariant matters.)
4. Tests (tests/test_s2_p0_guards.py), all with scripted fake
   transports in the style of tests/test_s2_balance_fixes.py:
   - POST raises a timeout AFTER the venue actually created the quote
     (fake get_quotes-by-rfq returns it): process_rfq leaves the
     reservation held and sends paused; recovery resolves "found":
     quote Q_SENT with the venue id, reservation intact, no second
     send attempted.
   - POST raises HTTP 504 and the venue never has the quote: after two
     absent scans spanning >= 120 s (fake clock), the reservation is
     released exactly once, state Q_UNSENT, sends resumable; before
     the grace, no release.
   - quote_accepted delivered BEFORE process_rfq's send returns (fake
     transport's send_quote invokes engine.on_quote_accepted mid-call):
     exactly one confirm_quote call, exposure booked once, final state
     consistent; a duplicate acceptance afterwards changes nothing.
   - quote_accepted for an unknown rfq: "IGNORED", no state change.
   - Existing ambiguous-send tests (test_s2_balance_fixes.py and any
     SEND_UNCERTAIN tests) still pass unchanged.

## (e) Evaluate/commit seam + worker pool (new file speed_core.py; s2_engine.py seam only)

Goal: the CPU-bound evaluation (runner-side leg assembly inputs are
already built by the caller; the engine seam starts at process_rfq)
splits into a pure evaluation half and a commit half, so evaluation can
run in worker processes while ALL journal/ledger/send effects stay in
the main process, in dispatch order.

- In s2_engine.py, cut process_rfq into:
  evaluate_rfq(rfq, snapshot_ts, now=None, *, book_counts=None,
  component_index=None) -> EvaluatedDecision, and
  commit_evaluation(ev, now=None) -> S2Decision, with
  process_rfq(...) = commit_evaluation(evaluate_rfq(...)) preserving
  the exact current behavior, ordering of journal writes, and return
  values. EvaluatedDecision is a frozen dataclass carrying everything
  commit needs (decision fields, component id/games, reserve figures
  res_fee/res_wc/c_bound, book fields, freshness fields, quote_id,
  observed_ts, decision_to_send_ms inputs). HARD RULE: evaluate_rfq
  must perform NO journal writes, NO ledger mutation, NO transport
  calls except reads that today's process_rfq performs before the
  reserve point ONLY if they are also needed to compute the decision
  (list every such read in your report; the balance refresh is a
  commit-side effect — if today's code interleaves it with decision
  computation, keep the read in evaluate as a pure read via the guard
  and the state mutation in commit; if that is impossible without
  behavior change, STOP and report).
  The journal decision_for_rfq pre-check stays in process_rfq BEFORE
  evaluate (it is a read; workers never run it).
  The component index: when component_index is passed, evaluate uses
  it instead of _component_index_from_journal(); commit establishes
  components in the journal exactly as today.
- speed_core.py: EvaluationWorker pool over multiprocessing (fork):
  worker_main(conn) builds its own S2Engine with a WRITE-BLOCKED
  journal proxy (any write method raises) and a fake transport whose
  send_quote raises (workers never send); env in children set before
  heavy imports: OMP_NUM_THREADS=1, OPENBLAS_NUM_THREADS=1,
  MKL_NUM_THREADS=1. Pool size = min(3, os.cpu_count()) (= 3 here).
  S2CorePool.evaluate_batch(requests) -> list[EvaluatedDecision]
  returns results tagged with the caller's sequence numbers; a
  commit-ordered drain helper yields them in sequence order for the
  parity/dry-run path.
- Tests (tests/test_s2_core_pool.py): evaluate_rfq with a write-blocked
  journal completes for a priced RFQ and an abstained RFQ (proving the
  seam is journal-free); pool of 3 evaluates a batch of >= 30 recorded-
  shape RFQs (build them like the tests do, with S2LegInput fixtures)
  and every EvaluatedDecision equals the serial evaluate_rfq output
  field-for-field; child env caps verified via a worker echo of
  os.environ.

## Parity harness (new file parity_replay.py)

- Inputs: Cohort A funnel rows (received_ts in [1798660920,
  1798661520), decision_latency_ms NOT NULL) from the read-only live
  funnel DB; a frozen tape copy made at harness start (as
  profile_replay.py does); fake transport (as in Step 0's harness).
- Runs the SAME cohort through a code dir given by --code-dir (the
  harness imports that dir's modules in a subprocess with its own
  scratch journal/funnel/risk state), driving
  S2Runner.handle_event("rfq_created", ...) in receipt order with the
  clock pinned per RFQ, and dumps per-RFQ outcomes {rfq_id, action,
  reason, fair_no, quote_price, resolved_quantity} + the funnel
  eligibility_json per RFQ to a JSON file.
- Also runs the journal readers over each run's scratch journal:
  invoke s2_read.py's reader entry points the way its CLI does (read
  the file; if it has no importable reader function, run its CLI with
  the scratch paths and capture the JSON stdout) and save outputs.
- Procedure (you run it): reference = a pristine worktree of base
  commit 5adb606 (Step 0 tip, pre-Step-1) created under /tmp (git
  worktree add from the repo); candidate = this worktree at your
  Step 1B tip. Diff outcomes and reader outputs.
- PASS bar: 0 diffs on per-RFQ outcomes and reader rollups. Any diff:
  report the first 10 differing RFQs with both sides' values and STOP
  (do not tune the code to the harness without reporting).

Commits on the branch:
1. "OPS-226 S2 speed Step 1B: P0 booking guards (pending_reconcile, rfq-keyed acceptance promotion)"
2. "OPS-226 S2 speed Step 1B: evaluate/commit seam + worker pool + parity harness"
Report: commit SHAs, suite counts before/after, the (d)(1) map of what
already existed vs what you added, the (e) list of pre-reserve reads in
evaluate (or the stop-and-report blocker), parity diff result (0 diffs
or the differing rows), and any deviation.
