# OPS-226 cold-start fix — Dec 31, 2026

Lane for the wedge-fix build's live startup stall (deploy report:
~/workspace/beezy/OPS-226-WEDGE-FIX-DEPLOY-2026-12-31.md). **Nothing was
deployed. The arm stays live on the funnel-fix tip `0d290bb`. The fix is
built and proven on branch `beezy-ops/ops-226-wedge-fix`, new tip
`2c059ab`, on top of the wedge fix `4a6e0e8`. Re-deploy is Luc's call.**

## Bottom line

The wedge build's two live starts did not stall in the code the wedge fix
changed. They stalled on startup work that grows with total journal
history, in code identical on both builds: every status write re-counted
all 648k decisions by scanning the decisions table end to end, and every
start re-scanned the entire funnel history to reconcile a few hundred
stranded claims. On this VM, with a cold page cache after the deploy
stop/start and the sibling arms sharing the disk, the first status write
landed past the service guard's 600 s bound twice. The fix makes both
operations bounded: the decisions total is a running counter, and startup
reconciliation scans only the window since the last completed
reconciliation. Proven against a copy of the live stores: a steady-state
cold start writes its first RUNNING status in about 58 s and completes
its loop iterations cleanly, where the pre-fix code never finished three
iterations in 150 s.

## Reproduction (step 1-2 of the brief)

- Consistent copy of the live stores taken read-only (SQLite online
  backup, live arm untouched and deciding throughout) at
  ~/workspace/beezy/ops226-coldstart/state/: journal.sqlite3 932 MB,
  funnel.sqlite3 645 MB, s2_clv.sqlite3, s2_risk.sqlite3,
  venue_reconcile.sqlite3, plus the small state files. Live contents at
  copy time: 648,192 decisions, 1,324,693 events, 198,491 funnel claims,
  198,014 funnel outcomes, 477 unresolved claims, 0 orphan outcomes.
- Harness (~/workspace/beezy/ops226-coldstart/repro_cold_start.py) runs
  the REAL `s2_runner.main()` startup path from the wedge worktree
  against a scratch copy of that state, offline (stub Kalshi client,
  stub ESPN poller, stub WS stream, exactly as
  tests/test_r2fix_f_s2_startup.py stubs them), with per-phase timers on
  every startup phase, a /proc/self/io sampler, and faulthandler armed.
  It never arms against production: the client is a stub, no credentials
  are loaded, no venue traffic occurs.

Pre-fix repro (build 4a6e0e8 code, copied live state, run1.log): the
process never completed 5 loop iterations in 150 s. The faulthandler
dump at 150 s shows the main thread inside
`status_payload -> journal.count_decisions` (journal.py:221), called
from run_s2_loop's status write. Read bytes reached 1.24 GB in 150 s.

Per-phase timings from that repro (cold start, copied live state):

| Phase | Time |
|---|---|
| manifest.verify | 0.31 s |
| Journal open | 0.01 s |
| pre-arm recovery_protocol | 0.05 s |
| S2Runner.__init__ | 6.60 s |
| reconcile_stranded_funnel_claims | 18.90 s |
| - unresolved_funnel_claims | 8.90 s |
| - record_funnel_outcomes_bulk (477 rows) | 0.25 s |
| - orphan_funnel_outcomes | 7.03 s |
| clv_sweep (per call) | 4.1-7.3 s |
| status_payload, 1st call | 14.98 s |
| status_payload, 2nd call | 37.03 s |

## Root cause

Two history-proportional operations sit on the startup and status path:

1. `S2Runner.status_payload` -> `Journal.count_decisions()` ran
   `SELECT COUNT(*) FROM decisions` with no usable counting index, a
   full scan of the decisions table (648k wide rows with JSON payloads,
   the bulk of the 932 MB journal) on EVERY status write (every 15 s).
   Measured standalone against the copy: 26.4 s for the plain count.
   In the repro it cost 15.0 s, then 37.0 s per call and kept growing
   under cache pressure. This is the phase the faulthandler caught, and
   it is why no wedge-build start ever produced a verified decision:
   decisions are only visible through runner_status.json, and the status
   write itself was the bottleneck, on the main thread, inside the loop.
2. `reconcile_stranded_funnel_claims` ran two full anti-join scans,
   `unresolved_funnel_claims` and `orphan_funnel_outcomes`, over all
   198k claims x 198k outcomes at every start, to resolve 477 stranded
   claims and 0 orphans (8.9 s + 7.0 s warm; 21.2 s + 7.5 s cold).

What the startup path was doing with the I/O: it was mostly READING,
not writing. The deploy report measured ~0.8-1.1 GB written per stalled
start from outside the process; the in-process sampler shows the
dominant flow is repeated full reads of the decisions table and funnel
tables (1.24 GB read in 150 s, 28 MB written in the repro). The writes
the deploy lane saw are consistent with WAL churn from the
reconciliation inserts and event writes riding alongside those scans;
either way, no part of the ~1 GB of traffic was necessary work: the
pending startup work was 477 claim resolutions and one integer (the
decisions total).

Why 0d290bb starts fine on the same code: its post-rollback starts ran
with a warm page cache and small stranded-claim counts, reconciling in
45 s. The wedge starts ran cold (fresh checkout, stop/start, machine
churn) against the same history-sized scans. The defect is the scaling,
not the wedge diff: the wedge diff (journal.py bulk chunking,
s2_runner.py flush chunking) touches no startup code, verified by
`git diff 0d290bb 4a6e0e8`.

## The fix (branch beezy-ops/ops-226-wedge-fix, on top of 4a6e0e8)

Commits: `7f104de` (counter + windowed reconciliation), `f92c0f1`
(manifest re-freeze), `f74bda2` (window indexes), `2c059ab` (manifest
re-freeze). Files: journal.py, s2_runner.py, manifest.json,
tests/test_s2_cold_start_fix.py (new). The main-loop chunked-flush
behavior from the wedge fix is unchanged. Pricing, caps, frozen terms,
anchors, split policy and S2_INTAKE_MODE are untouched.

1. **Running decisions counter.** `Journal.record_decision` bumps a
   `decisions_total` counter in journal meta inside its own transaction
   (record_decision is the only writer of decision rows). The counter
   seeds itself with one full COUNT(*) the first time it is read or
   bumped on a journal that predates it. `count_decisions()` unfiltered
   is O(1) thereafter; the filtered forms (action/band) keep the SQL
   scan — their callers are offline readers, not the status path.
2. **Windowed startup reconciliation.** The journal records
   `funnel_reconciled_through_ts`, the cutoff of the last COMPLETED
   reconciliation. `reconcile_stranded_funnel_claims` scans only claims
   and outcomes at or after (watermark - 1 h overlap); the 1 h overlap
   absorbs claim_ts clock skew and claims written by a process that died
   before its own start's reconciliation. The watermark advances only
   after both scans and writes complete; any failure leaves it
   untouched, so nothing is ever skipped unreconciled. Soundness:
   funnel claims are written only by a running runner process, so every
   claim older than the window was already covered by an earlier start's
   completed reconciliation. The first start on a watermark-less journal
   still scans everything once and sets the watermark.
3. **Window indexes.** `ix_funnel_claims_claim_ts` on
   funnel_claims(claim_ts) and `ix_funnel_outcomes_recorded_ts` on
   funnel_outcomes(recorded_ts), created in the journal schema block
   (IF NOT EXISTS): the window is a range scan (verified in the query
   plan), not a filtered table scan. First open on an existing journal
   builds them once (12.8 s on the copied live journal).

## Proof

Cold starts against the copied live state, page cache evicted before
each start (posix_fadvise DONTNEED), harness-driving the real main()
with stubbed venue surface (run3a.log, run3b.log):

First start on the fixed build (one-time costs, by design): Journal
open 12.79 s (index build), startup reconcile 41.31 s (the one full
scan; resolves all 477 stranded claims and sets the watermark), first
status_payload 40.58 s (includes the one-time counter seed), second
status_payload 0.40 s. First RUNNING status written at ~152 s;
main() returned rc 0 after 5 iterations. Post-run checks on the copy:
meta decisions_total = 648,192 = actual COUNT(*); unresolved claims 0.

Second start (the steady state every future restart gets): Journal
open 0.01 s, reconcile 29.21 s (range scan over the 14,530 claims in
the 1 h overlap window; the residual cost is cold-cache random reads,
one probe per window claim — bounded by one hour of intake volume, NOT
by total history), status_payload 0.03 s, first RUNNING status at
~58 s, 5 loop iterations complete, rc 0. Stated bound: first RUNNING
status within 120 s of process start on this state, vs the guard's
600 s stall bound and the pre-fix repro that never reached a third
iteration in 150 s.

Tests:
- New module tests/test_s2_cold_start_fix.py, 5 tests, all pass on the
  fix: counter correctness with no full scan after seeding (verified by
  SQL trace), counter seeding from pre-counter history, watermark
  windowing (spy-verified since_ts), watermark untouched on reconcile
  failure, and the timing repro below.
- The timing test uses only pre-fix APIs, so it runs on 4a6e0e8 too:
  on a synthetic history of 200k claims/outcomes + 60k fat decision
  rows (~1 GB), page cache evicted, the second startup's reconcile +
  count took **7.72 s on 4a6e0e8 (fails the 5.0 s bound: the stall)**
  and **1.43 s on the fix**.
- Full suite on the new tip: **673 passed, 2 skipped** (668 pre-existing
  + 5 new). The wedge fix's main-loop regression tests
  (tests/test_s2_wedge_fix.py) pass unchanged: no backslide.

## What remains true and what is Luc's

- The arm is live on 0d290bb, whose in-loop wedge (240 s watchdog exits
  under post-restart backlog) is still unrepaired live; the wedge fix's
  main-loop chunking remains proven and is preserved in this build.
- This build (2c059ab) is NOT deployed. A re-deploy decision is Luc's,
  and the Jan 2, 2027 06:00Z gate read is unaffected by this lane.
- One residual, reported plainly: the steady-state start still spends
  ~24-29 s in the windowed reconcile on a cold cache (random reads over
  the last hour of claims). It does not grow with journal history. If a
  future start ever needs it smaller, the overlap window (1 h) is the
  knob; it was left at 1 h because claim_ts comes from venue-side
  timestamps and the skew evidence does not justify tightening it now.
- Housekeeping: the repro scratch worktree at 4a6e0e8 was removed; the
  copied state and harness logs stay under
  ~/workspace/beezy/ops226-coldstart/ (state/, run3/, run*.log).
