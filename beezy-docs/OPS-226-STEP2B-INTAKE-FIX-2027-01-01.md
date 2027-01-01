# OPS-226 Step 2b — Intake and Evaluation Queue Fix: Built, Measured, NOT Deployed

Date: 2027-01-01. Lane: OPS-226 Step 2b under Neon ruling
`argon-rulings/RUL-20261231-s2-readback-restart.md` (Q4), evidence base
`OPS-226-STEP1-PLUMBING-AUDIT-2026-12-31.md`. Branch
`beezy-ops/ops-226-step2b-intake`, tip `6730242`. Live arm untouched (still
the Step 0 build `2d29281`, RUNNING, $5 canary state intact).

## Bottom line

Both queue failures from the Step 1 audit are real, and both are now fixed
in the best structural form the Python path supports: the intake drain picks
up the newest arrivals first instead of working in arrival order, the
evaluation queue serves the request closest to expiring first instead of
the newest first, and the audit-log writes that were costing about 150 ms of
fsync time on every evaluation no longer block the decision path. The
package is built, fully tested (720 passed, 2 skipped), and committed with
its manifest re-freeze.

It is **not deployed**, and the reason is measured, not cautious: replaying
the real Dec 31 arrival stream through a calibrated simulation of the old
and new queue designs shows the new design still misses the ruling's Step 2
bars by a wide margin (steady-state shed about 72% modeled against a bar of
under 10%; evaluation-queue losses about 71% of screen-passing against a
bar of under 15%; receipt-to-decision p95 about 24 seconds against a bar of
0.5 seconds). The binding constraint is not queue order. It is that peak
arrival clusters (up to about 74 requests per second in the worst minute,
4,451 in the peak minute) meet a single-threaded Python screen and
evaluation path whose effective per-item cost under production contention
is roughly 20 to 50 times its idle cost. Queue order decides who starves;
it cannot create the 5 to 10 times throughput the bars require. Per the
ruling, that finding is exactly the condition under which the Rust
s2-intake cutover stops being a fallback and becomes the decision. That
decision belongs to the parent and Luc; this lane did not cut over, and it
did not deploy a Python change whose own pre-live evidence says it cannot
pass the Jan 2 gate, because deploying it would also confound the gate's
build attribution on measurement day.

## What was starving each queue (Step 1 evidence, restated)

- **Intake claim queue.** One drain thread consumed websocket frames in
  arrival (FIFO) order and ran admission plus the fast screen inline. On
  the Dec 31 slate, 28,794 fresh arrivals (36.6% of all shed) aged past the
  15-second freshness bound while waiting for that thread; dwell p50 was
  19.5 seconds. During peak clusters the thread was still screening
  minutes-old requests while fresh ones expired behind them.
- **Evaluation queue.** Screen-passing requests waited in a newest-first
  heap. 100% of the 3,317 evicted_deleted rows in the gate population were
  queue starvation: wait p50 26.1 seconds against a venue lifetime p50 of
  28.9 seconds, evaluation time exactly zero (deletion discovered at
  pickup). Decided rows never waited more than 14.4 seconds; evicted rows
  waited up to 192 seconds. About 566 pricing candidates burned.
- **Restart-stranded claims** (3,884 rows, 4.9% of shed) are a separate
  mechanism: claims left without outcomes across runner restarts, closed by
  the startup reconciliation (`reconcile_stranded_funnel_claims`). Queue
  order does not govern them; their count follows hard-death frequency, and
  this package reduces them only indirectly, by shrinking the time a claim
  spends in flight. Named separately here per the lane instructions; no
  code change was made to the reconciliation itself.

## What changed (branch beezy-ops/ops-226-step2b-intake)

1. `9e68c1f` — the Step 1 quotes_sent counter fix, picked up as ordered:
   the status counter now counts a quote once on transmission evidence
   (venue id / sent timestamp set by `Journal.mark_sent`, or the
   send_uncertain state), seeded at startup from the new
   `Journal.transmitted_quote_ids()`; `quotes_resting` reports the old
   resting-only figure alongside. 4 tests.
2. `49aef22` — the Step 2b queue package (agy-built per
   `AGY-BRIEF-S2-STEP2B-QUEUES.md`, diff-reviewed by this lane):
   - `runner.py` `IntakeDrain` gains a `newest_first` mode: a heap keyed
     by negated frame timestamp under a condition variable, so under
     backlog the drain screens the freshest arrivals first and stale
     frames are shed at admission instead of consuming screen budget.
     Malformed items fall back to oldest, `submit` never raises, `stop()`
     still drains fully, and the default FIFO path is byte-for-byte the
     old behavior (base runner and S1 unaffected). One worker thread is
     kept: bench evidence showed threaded screening is slower on this box
     (689 items/s at 1 thread vs 366/s at 2), so the ruling's decoupling
     is achieved by ordering and by the async journal below, not threads.
   - `admission.py` `DeadlineEventQueue`: under the freshness bound (an
     S2-only configuration), klass-0 heap order changes from newest-first
     to earliest-venue-created-first (deadline order). The pop-time
     shedding order (tombstone before staleness) and all no-bound
     behavior are unchanged. The three pinning tests were rewritten to
     assert the new order with the audit cited.
   - `s2_runner.py` `main()`: the intake drain is wired `newest_first=True`,
     and the journal becomes `AsyncEventJournal(journal_path,
     async_events=True)`. Only `event()` writes move to the batched async
     writer (bounded queue, one commit per batch of up to 256 rows or
     25 ms, insertion order preserved, synchronous fallback if the writer
     dies, `close()` flushes). Decisions, quotes, and funnel records, the
     records of record, stay synchronous. 6 new tests.
3. `6730242` — manifest re-freeze at `49aef22`; `manifest.py verify` OK.

Frozen per the ruling and untouched: T_fresh = 15s, anchors, the
fuzzy/exact split policy, every cap and sizing rule, pricing math, the send
path and its guards, journal durability pragmas, clock calibration.

## Pre-live measurements

**Service costs (bench, this box).** Admission alone about 0.05 ms/item;
fast screen mean about 2 ms idle. Evaluation (`handle_event`) mean 345 to
916 ms across bench runs, and the write profile shows why: per evaluation,
synchronous journal commits on the production filesystem cost about 391 ms
in total (`Journal.event` 3 calls about 150 ms, `record_decision` about
122 ms, `record_funnel_claim` about 64 ms, `record_funnel_outcome` about
56 ms), while the pricing math itself is noise. The fsync mechanism was
verified directly: on the production filesystem a synchronous
`Journal.event` costs 57.3 ms/call; the async enqueue costs 0.007 ms/call,
and 300 of 300 events landed after flush. So the async change removes
about 150 ms of every evaluation from the decision path. The remaining
about 242 ms of synchronous decision/funnel writes stays by design.

**Queue simulation (the deploy-gate evidence).** A two-stage discrete-event
simulation replayed the real Dec 31 arrival stream (90,859 claims from the
funnel snapshot; extraction reproduced the audit's outcome counts exactly)
through the intake and evaluation stages, with service distributions from
the bench and recorded timings. Uncalibrated, the simulation reproduces
nothing (2 aged sheds vs the real 28,794), which is itself the finding that
production contention, not idle cost, governs this system. Calibrated with
an intake contention multiplier of 50 (effective screen about 100 ms/item
under load) and main-loop evaluation availability of 0.15 (the loop also
polls tape, ticks the engine, sweeps settlements and recovery), it
reproduces the night: 503 decided (real 504), 30,488 aged sheds (real
28,794), steady-state shed share 0.742 (real 0.7251), stage-2 losses 88%
(real 85%). Two disclosed caveats: Dec 31 ran three builds (the funnel fix
landed mid-window), so the fitted contention partly prices in since-fixed
stalls; and venue lifetimes are sampled from eviction discovery times,
which are upper bounds, biasing the stale-vs-evicted split inside stage 2
(the totals are calibrated, the split is indicative).

Results at that calibration (bars in brackets):

| Variant | Steady shed [<0.10] | Decided | Evicted share of screen-passing [<0.15] | Receipt-to-decision p95 [≤0.5s] |
|---|---|---|---|---|
| Old (FIFO intake, newest-first eval) | 0.742 | 503 | ~0.88 | — |
| Newest intake + deadline-order eval | 0.720 | 465 | 0.833 | 37.1s |
| **This package (+ async events)** | **0.726** | **702** | **0.711** | **23.6s** |
| Newest-first eval + async (ordering ablation) | — | 549 | 0.829 | — |
| FIFO intake + deadline-order + async | — | 640 | 0.755 | — |
| 3 intake workers + deadline-order + async | 0.514 | — | 0.852 | — |

Deadline-order evaluation beats newest-first in every pairing (702 vs 549
decided with async events; 0.711 vs 0.829 evicted share). Newest-first
intake beats FIFO modestly. Sensitivity: even granting the evaluation loop
twice the availability (0.30), the package reaches 983 decided with shed
share still 0.723 and receipt-to-decision p95 still 17 seconds. No variant,
including tripled intake workers, approaches any bar. The gap is a factor
of roughly 5 to 10 in effective throughput at peak, not a tuning distance.

## Honest gap list against the Step 2 bars

Evaluated on the Jan 1 active slate after a deploy that did not happen;
modeled values are this lane's pre-live evidence for the package:

- Conservation / orphan errors = 0: a live-measurement bar. Nothing in the
  package touches conservation accounting; the counter fix improves the
  send accounting it reads. Not settleable pre-live.
- Steady-state unique shed_stale < 10%: **modeled about 72%, miss.** The
  dominant term is upstream of the queues: at peak clusters the arrival
  rate exceeds single-threaded Python screen throughput under contention
  by enough that most arrivals age out regardless of service order.
- Evicted_deleted among screen-passing < 15%: **modeled about 71%, miss.**
  Deadline ordering cuts the loss rate versus newest-first (about 88% to
  about 71%) but cannot clear the bar at these arrival rates.
- Candidate receipt-to-decision p95 ≤ 500 ms: **modeled about 24 s, miss.**
  Even the async-events service reduction leaves queue wait dominant.
- Venue_age at POST p95 ≤ 5.0 s: only 1 POST exists in the Dec 31 record;
  the package shortens decision latency but no pre-live evidence supports
  this bar either. It stands or falls with the same throughput gap.
- Fresh candidates ≥ 20: the package raises decided candidates about 40%
  in simulation (503 to 702 across the full slate); whether the Jan 1
  slate's 20:00Z–01:00Z window yields 20 fresh candidates is a live
  measurement the package supports but does not settle.

## Decision and what happens next

- **No deploy.** The deploy gate in this lane's instructions required
  pre-live evidence supporting the bars; the evidence says the opposite
  for three of the four measurable bars. The package stays on its branch,
  green and frozen, ready to deploy on the parent's or Luc's order (for
  example as the best Python state ahead of a cutover, or if the Jan 2
  gate's Branch logic prefers it), but this lane does not put it live on
  its own evidence.
- **The Rust cutover call is now the live question.** The ruling names the
  Rust s2-intake front-end as the fallback when the Python path cannot
  meet the bars; this report is the measurement that condition describes.
  The cutover remains a separate decision (its wiring is at branch tip
  `305fe6d`, dark, and its ≥2h shadow re-run is still owed), and the
  Jan 2, 2027 06:00Z gate will read the Step 0 build's plumbing as things
  stand.
- The Step 1 audit's arrived-stale population (58.5% of shed) is untouched
  by this lane and remains the parent's separate Step 2c / Neon thread.
- Live arm state at lane close: RUNNING on the Step 0 build, PID 2476
  (guard-restored after the Jan 1 machine replacement), `canary_5usd.active`
  present, quotes_sent = 0, conservation clean per the Step 0 read-back.
  Records: this report and the OPS-226 registry row updated and pushed to
  `beezy-ops/reference-docs-2026-12-27` (docs commit de2a6c5e; this addendum re-pushed).
