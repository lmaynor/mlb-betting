# S2 pure-speed Step 4 live shadow RE-RUN — Dec 30, 2026 (OPS-226)

**Outcome: Step 4 is NOT complete. The re-run failed its bar in
21 minutes, and it produced two findings that matter more than the
stage numbers.**

The shadow ran on the reconciled build (core_runtime from
beezy-ops/ops-226-reconciled at 5a00fcf; the s2-intake binary is from
the speed worktree, and the crate source is byte-identical between
8a2db82 and 5a00fcf, verified by git diff before launch). The live arm
was never disturbed: it stayed RUNNING the whole run, its decisions
advanced 623,620 -> 623,791+, quotes_sent stayed 0, the contention
guard logged OK on every cycle and never aborted, and the live
consumer's broker 429 count did not move (+0). All shadow state lived
in ~/workspace/beezy/mak02-participation-s2-shadow-rerun; the live
state dir was only ever read.

## Finding 1 — concurrent subscriptions receive disjoint RFQ streams

Over the full run, the shadow's funnel recorded 15,649 distinct
rfq_ids and the live arm's funnel recorded 2,980 in the same window.
**The intersection is zero, in both directions, on the full sets:**
none of the shadow's 75 decided rfq_ids appears anywhere in the live
funnel (all-time), and none of the live arm's 145 window decisions
appears anywhere in the shadow funnel. The venue's communications
channel does not broadcast each RFQ to every one of this account's
connections; concurrent connections receive different flow.

Consequence for the program: a side-by-side live shadow cannot
evidence decision parity against the live arm, because there is no
shared stream to compare on. The parity question in this run is
therefore not "diffs explained" but "no overlap exists to diff" —
zero shared frames, so zero comparable pairs, and no diff was
silently dropped. Decision parity evidence remains the offline
record (Steps 1B and 3: 0 diffs on 1,354 replayed RFQs, reader
outputs identical). Any future live parity claim needs a different
arrangement (for example a shadow run while the live arm is paused),
which is a decision above this lane.

## Finding 2 — the Rust intake's connections stop delivering, and it never notices

Two connections, same shape:

- Connection 1 (intake pid 7831, broker ws_connect permit
  ops226_s2_intake #1 at 03:23:48Z): connect burst of 9,755 funnel
  rows by 03:24:20Z (9,746 STALE_AT_INTAKE, 9 RFQ_DELETED_EVICTED),
  last core log line 03:24:43Z, then silence. 0 dispatches. No
  reconnect was attempted in the following 7 minutes.
- A diagnostic forced reconnect at 03:32:00Z (intake pid 9127,
  permit #2) restored flow immediately: 75 decisions between
  03:32:01Z and 03:32:19Z. Then silence again from ~03:32:20Z for
  the remaining 13 minutes until the run was stopped at 03:45:32Z.
  No reconnect was attempted.

Broker accounting is exact: acquired_by_consumer for
ops226_s2_intake went 0 -> 1 -> 2 across the whole run (initial
connect + the one forced reconnect), denied 0. **Natural
self-reconnects by the Rust intake: 0.** The scheduled forced
reconnect at the 1-hour mark was never reached; the only forced
reconnect performed was the diagnostic one at +8m12s, and it is
counted as such, not as the scheduled one.

Two mechanisms fit the silence, and this run does not fully separate
them: (a) the venue closes the connection (the same 1011 keepalive
churn the Python arm rides at ~1/minute — its error log shows the
closes continuing through the run) and the close never surfaces
through the egress-proxy CONNECT tunnel into the intake's
stream.next(), which has no read/inactivity timeout, so the loop
parks in epoll with the proxy TCP still ESTABLISHED; (b) under
Finding 1's partitioning, flow follows the most recent connection,
so each shadow connection held the flow only until the live arm's
next reconnect took it back. The defect that stands under BOTH
readings: **run_live_ws_loop has no inactivity bound** — no maximum
silence after which the intake tears down and re-acquires a broker
permit to reconnect. The settling experiment for (a) vs (b): run two
shadow intakes concurrently with the live arm's stream untouched and
watch whether the second starves the first in step with reconnects,
or run one shadow intake alone (live arm paused; Luc's call).

What did work in the reconnect path: core_runtime survived the
forced intake restart exactly as the Step 3 addendum designed —
work generation advanced to 2, each UDS lane reconnected once,
abandoned_on_reconnect = 0, and post-restart decisions flowed. The
Step 3 SIGKILL-restart evidence now has a live counterpart.

## The run in numbers

- Wall clock: 03:23:48Z -> 03:45:32Z = 21m44s (bar: >= 2 h — NOT met).
  Connected flow: ~1 min (conn 1) + ~2-4 min (conn 2).
- Core totals: 75 dispatches, 75 committed decisions, all ABSTAIN
  assembly early-exits (S2_ABSTAIN_FV_MISSING 67,
  S2_ABSTAIN_BOOK_COUNT 4, S2_LEG_BUILD_FAILED 4); pool-evaluated
  frames 0; drops received 23,654 (15,645 funnel-recorded:
  15,633 STALE_AT_INTAKE + 12 RFQ_DELETED_EVICTED; 8,009 non-NBA
  log-only); shadow sends 0 (shadow_sent_count 0, by construction).
- Journal readers: shadow_read status OK, 0 warnings, 0 errors.
- Guard: baseline live consumer denied=4 / 429=3; every cycle OK;
  no SHADOW_ABORT written; guard stopped with the run.

## Stage budgets as stamped (live sample, n = 75 decided, all in the post-reconnect burst)

Budgets are the Neon ruling section 3 p95 values. "As stamped" means
the number the current stamps produce; where a stamp's boundary is
not the ruling's boundary, that is stated, as in the Step 4 stress
report. Nothing is rounded into a pass.

| Stage | p50 | p95 | Max | Budget p95 | Verdict |
|---|---|---|---|---|---|
| 1. WS intake + parse + dedup + screens | — | — | — | 15 ms | NO_DATA in live mode |
| 2. Rust queue wait (live class) | — | — | — | 350 ms | NO_DATA as its own stamp |
| 2+3. WS recv -> core work.sock recv (combined, informational) | 402.47 | 1,212.88 | 1,604.99 | — | INFO |
| 3. UDS IPC + worker handoff (core-side stamp) | 132.90 | 592.36 | 1,076.10 | 25 ms | FAIL as stamped |
| 4. FV lookup + pricing + caps/guards | — | — | — | 850 ms | NO_DATA (pool not exercised) |
| 5. Broker + send + booking (shadow) | — | — | — | 600 ms | UNMEASURED |
| 5a. Broker ack (shadow) | — | — | — | 120 ms | UNMEASURED |
| 6. Async journal enqueue | — | — | — | 10 ms | NO_DATA as stamped |
| 7a. End-to-end decided | 545.96 | 1,564.20 | 1,932.78 | 1,250 ms | FAIL as stamped |
| 7b. End-to-end dry-sent | — | — | — | 2,000 ms | NO_DATA (0 quotes) |
| Confirm fast-lane | — | — | — | 600 ms | UNMEASURED |

Boundary analysis, stage by stage:

- Stage 1: live-mode s2-intake emits no metrics file (metrics-out
  exists only in replay mode), so there is no live stamp. The
  replay evidence stands from Step 2 (p95 0.084 ms against the
  15 ms bar). A live Stage 1 number requires an intake metrics
  surface that does not exist yet.
- Stage 2: the DispatchEnvelope carries only recv_mono_ns (stored
  as t_dispatched), so queue wait and IPC are not separable in live
  stamps; the combined 2+3 upper bound is p95 1,212.88 ms, which
  cannot satisfy the 350 ms Stage 2 bar on this sample. The sample
  is burst-dominated by construction (all 75 dispatches arrived in
  one 18-second post-reconnect burst on a box also running the live
  arm); at Step 3 parity-run load the same wait measured p95
  1.25-1.5 ms. Both facts are the record; neither is a pass.
- Stage 3: FAIL as stamped, same boundary defect as stress run 2
  (102 ms there): the stamp t_eval_start - t_recv is taken after
  main-process assembly (leg building), so assembly time is charged
  to the IPC budget. The UDS hop itself measured sub-ms in Step 3.
  The stamp should move to the ruling's boundary before any future
  verdict is quoted from it.
- Stage 4: NO_DATA. Every dispatched frame exited at assembly
  (FV_MISSING / BOOK_COUNT / LEG_BUILD_FAILED), so the worker pool
  evaluated 0 frames — the same shape as the first shadow (181 of
  181 early-exit). Stage 4's live evidence remains the stress
  run's pool measurement (p95 151 ms against 850 ms).
- Stage 5 and the confirm lane: UNMEASURED, and by construction.
  No frame produced a shadow quote in this run (0 of 75), so a
  no-send shadow had nothing to send or confirm. This is
  shadow-path evidence of absence, not live-send evidence of any
  kind. Stage 5's only measurement remains Step 0's live POST
  p95 111 ms against the 600 ms budget.
- Stage 6: NO_DATA as stamped — early-exit rows stamp
  t_journal_enqueued == t_committed, and there were no pool rows.
  The async enqueue the budget names was unit-proven at p95
  <= 10 ms in Step 1A.
- Stage 7a (end-to-end decided): FAIL as stamped on this sample
  (p95 1,564.20 ms vs 1,250 ms; n=75, all early-exit, all inside
  the burst, with the live arm sharing the box). The first
  shadow's calmer sample measured p95 574 ms on n=181. Neither
  sample is the ruling's steady-state 2-hour population; the bar
  is not met by this run.

## Parity

Not measurable in this arrangement — see Finding 1. Overlap
between the shadow's decided set and the live arm's decided set:
0 of 75 and 0 of 145; overlap between the full funnel sets:
0 of 15,649 x 2,980. There are no shared frames, so there are no
diffs to name and none were dropped. Offline parity (Steps 1B/3)
is unchanged and remains the parity evidence of record.

## Verdict on Step 4

Step 4's stress half passed on Dec 30 (report
S2-SPEED-BUILD-STEPS0-4-2026-12-30.md). Its live-shadow half has
now been attempted twice and has failed twice, for two different
reasons (first: the live arm wedged and the guard stopped the run;
this time: the shadow's own intake connections stopped delivering
and the run had nothing to measure after ~4 minutes of flow). The
>= 2 h shadow with a forced reconnect at ~1 h, the stage budgets on
a steady-state population, and any live parity comparison remain
unproven. Step 4 is therefore NOT complete, and Step 5 (cutover)
stays exactly where Luc left it: his call, with this report saying
plainly that the shadow evidence does not yet support it.

Named follow-ups (not built by this lane):
1. An inactivity bound in run_live_ws_loop (no frame for N seconds
   -> broker-permitted reconnect), with the settling experiment
   above to separate venue-close-swallowing from flow partitioning.
2. A live-mode Stage 1 metrics surface in s2-intake, and moving
   the Stage 3 / Stage 6 stamps to the ruling's boundaries (already
   owed from the stress report).
3. A parity arrangement that shares a stream (offline replay
   stands until then).

## Records

- Shadow session: ~/workspace/beezy/mak02-participation-s2-shadow-rerun/
  (shadow_session.json, core_stage_metrics.jsonl,
  stage_budgets_report.json, shadow_read_report.json,
  shadow_guard.log, journals). Session stopped cleanly 03:45:32Z;
  no shadow or guard process remains running.
- Live arm: untouched and still running on 5a00fcf, $5 canary in
  force, 0 sends, 0 fills; realized $2.20 all-time unchanged.
