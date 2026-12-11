# MAK-02 Speed Package Build — 2026-11-27

**Bottom line:** the fill-test quoter no longer evaluates RFQs one at a time. Intake
claims each RFQ once and enqueues it newest-first; a pool of 8 worker threads runs
the full evaluation (gates, copula pricing, sizing, submit) concurrently; an RFQ
that waits more than 60 seconds in the queue is skipped unpriced instead of being
submitted into a near-certain rfq_closed. On real banked tape through the real
pricer, the pool cut the median submit age from 34.2s to 17.6s on a 4,416-RFQ
burst (p90 59.3s to 33.6s), and from 4.5s to 1.8s on a 600-RFQ burst closer to a
live poll batch (p90 6.8s to 3.3s). The set of RFQs quoted was identical in both
modes: concurrency changed when quotes land, not which ones.

Commit: `5f126e0` on `feat/mak-02-gate-relaxation` (on top of `3547ae1`), local
only, not pushed, no PR. Live worktree and its running process untouched.

## Why

Measured live on Nov 26: submissions that reached Kalshi at RFQ ages 90.5s and
19.8s died HTTP 409 rfq_closed; the one at 8.7s landed and rests open. Day tally:
18 attempts, 1 landed. The serial evaluation line was the bottleneck: a quotable
RFQ waited behind every reject ahead of it, and the full Gaussian-copula pricing
pass ran one RFQ at a time under a quoter-wide lock that also serialized the
confirm path behind pricing.

## Design

**Intake (`FillTestQuoter.submit_rfq_created`)** — the stream handler and the 5s
REST poll now call this instead of evaluating inline. It is a claim + heap push
and never blocks on pricing:

1. Known-deleted RFQs are pruned at intake with the same REJ_RFQ_DELETED record
   the evaluator writes; they are not claimed, so repeat deliveries prune (and
   log) again, exactly as the serial path behaved.
2. The RFQ id is claimed by atomic test-and-set (`_claim_rfq`, an OrderedDict
   under `_set_lock`, FIFO-bounded at 100,000 ids; an evicted id returns to
   being re-evaluable, the pre-pool behavior and the safe direction to fail).
   A duplicate delivery from stream + poll loses the claim and is dropped: an
   RFQ is evaluated at most once.
3. The payload is pushed onto a `queue.PriorityQueue` keyed by negative
   `created_ts` (newest first; unknown ages last), with a monotonic sequence as
   stable tiebreak so heap comparisons never reach the payload dicts.

**Worker pool** — `start_eval_pool()` spawns `cfg.eval_workers` daemon threads
(default 8; `--eval-workers` on the runner). Each worker dequeues and runs the
unchanged evaluation pipeline (`_evaluate_rfq_created`, the old `on_rfq_created`
body), then stamps `queue_wait_sec` (dequeue time minus Kalshi creation time)
onto the QUOTED, SUBMIT_ERROR, RFQ_DELETED_BEFORE_SUBMIT, and
REJ_RFQ_STALE_QUEUE records, alongside the existing `rfq_age_at_submit_sec`.

**Queue-age budget** — at dequeue, if the RFQ's creation age already exceeds
`cfg.queue_max_age_sec` (default 60s; `--queue-max-age-sec`), the worker logs
SKIPPED / REJ_RFQ_STALE_QUEUE and moves on without pricing. Unknown-age RFQs are
evaluated (age unknown is not age stale). 60s is a generous ceiling against the
Nov 26 evidence (survival is a seconds game); the age stamps now in the log let
it be tuned from data.

**Pre-submit re-checks** — unchanged and still last-before-POST inside the
worker: the deleted-set read (abort with RFQ_DELETED_BEFORE_SUBMIT) and a fresh
age read at the submit point.

**Locking** — the quoter-wide RLock is gone from the evaluation path. What
remains, with a strict partial order (lifecycle lock first, leaf locks singly,
never the reverse):

- `_lock` (RLock): lifecycle events only (quote_accepted / quote_executed /
  rfq_deleted / settle / sweep), serialized exactly as before. Workers never
  take it, so the 3-second HVM confirm window never waits behind pricing.
- `_set_lock`: the deleted-RFQ set and the claimed-RFQ set.
- `_exposure_lock`: exposure book and balance on the evaluation path,
  including the check-and-book critical section (below). Lifecycle exposure
  mutations take it nested inside `_lock`, always in that order.
- `_filter_lock`: `classify_rfq_record` — `RFQFilterState` is mutable
  streaming state and is not thread-safe. Classification is cheap next to
  copula pricing, so serializing it costs little.
- The ledger (sqlite, internal lock, `check_same_thread=False`) and the
  decision log (internal lock, one line per locked write) were already
  thread-safe and are unchanged. The pricer reads the fair book (atomic
  reference swap on rebuild) and the tip-off gate is a pure check over the
  poller's current snapshot; neither needed changes.
- `create_quote` is called with NO locks held, so submits overlap and a slow
  venue response never stalls other workers or the confirm path.

## The atomicity argument for exposure booking

`evaluate_fire` is a pure function: it decides QUOTED against a committed
snapshot. Under concurrency that snapshot can be stale by the time a worker
submits, so the snapshot verdict alone cannot authorize spending. The submit
path therefore re-validates at booking time, in one critical section under
`_exposure_lock`:

1. Recompute headroom from the CURRENT book (open quotes + filled-unsettled +
   reservations) and the current balance.
2. If the quote's collateral exceeds that headroom, the worker books nothing
   and records SKIPPED / AGGREGATE_CAP (the same reason the pipeline itself
   uses; the per-quote cap is a config constant the pipeline already enforced
   and cannot move between the two checks).
3. Otherwise it writes a reservation — `ExposureBook.reservations[rfq_id] =
   collateral` — before releasing the lock. Reservations count toward
   `committed()`, so every other worker's snapshot and re-check sees the money
   as spent from that instant.

The POST happens after the critical section. On success the reservation
converts atomically to an open quote (`convert_reservation`, same lock); on a
submit error, an ambiguous exception, a cap-race loss, or a
deleted-before-submit abort, the reservation is released under the same lock.
There is no interleaving in which two workers both observe the same headroom
and both spend it: observing and reserving are one locked step, and the
reservation is visible to all later observers before the POST is even issued.
Open quotes continue to reserve pessimistically until expiry/fill/settlement,
exactly the book's existing semantics; settlement sweeping and the confirm
path keep their previous order and locking.

## Config defaults chosen

- `eval_workers = 8` — enough to keep the pricing line drained through a poll
  batch on this host class; the benchmark shows the box (1.5 shared vCPU) is
  CPU-bound well before 8 threads saturate, so more workers would mostly add
  contention. 1 reproduces serial evaluation through the same queue.
- `queue_max_age_sec = 60.0` — deliberately generous versus the observed
  survival window (8.7s landed; 19.8s died). Its job is to stop workers from
  burning pricing time on RFQs that are already hopeless, not to fine-tune
  the cutoff; the age stamps will support tightening it from live data.
- Claim set bound 100,000 ids, deleted set bound unchanged at 50,000.

## Benchmark

The shipped dry-run harness cannot produce this comparison: it replays tape
records through `evaluate_fire` only — no pricer, no queue, no submit path.
The benchmark therefore uses the fallback the task allows, but with real data
rather than synthetic RFQs: raw `rfq` payloads from the banked recorder tape
(segment 2 of Nov 26, the 6–7 PM CT hour — the quoter's own live window;
4,416 RFQs) driven through the full `FillTestQuoter` with the real
`KalshiRFQPricer`. Harness choices, all deliberate: the fair book is rebuilt
from the tape's own fire-record leg snapshots (269 tickers) with freshness
pinned so the staleness gate never binds mid-run; `target_cost_dollars` is
restored onto payloads from the records' parsed field (the recorder's stored
payload is trimmed; the live wire carried it, proven by the quoter's
size_fields capture); the gate snapshot marks every sampled game pregame with
a fresh timestamp per call; caps and balance are inflated in-harness (and the
caps_only_test startup ceiling patched in-process) so the aggregate cap
cannot truncate the sample; the dequeue age budget is set huge so it never
binds; submit is the instant DryRunClient, so the live REST submit cost is
excluded from both modes identically; all RFQs are stamped created at the
burst release instant, so ages measure pure queue + evaluation latency.
Script: `~/workspace/beezy/speed-package-benchmark-2026-11-27.py`; raw
output: `/tmp/speed-bench/bench_result.json`.

Results (ages on the 274 RFQs quoted in BOTH modes — the quoted sets were
identical, id for id):

| burst | mode | median | p90 | max | wall |
|---|---|---|---|---|---|
| 4,416 RFQs | serial (1 worker) | 34.2s | 59.3s | 64.5s | 64.7s |
| 4,416 RFQs | pool (8 workers) | 17.6s | 33.6s | 37.8s | 37.9s |
| 600 RFQs | serial (1 worker) | 4.5s | 6.8s | 7.6s | 7.7s |
| 600 RFQs | pool (8 workers) | 1.8s | 3.3s | 3.6s | 3.6s |

Read honestly: the gain is ~1.7–2.5x, not 8x. The pricing pass is pure-Python
CPU work and this VM has 1.5 shared vCPUs, so threads mostly interleave
rather than truly parallelize; the win comes from overlapping the pricing of
many RFQs with each other's non-CPU stretches and from never letting one slow
16-leg copula pass hold the whole line. At live poll-batch scale (~100–600
RFQs), the pool's p90 of ~3.3s sits comfortably inside the observed survival
window. On a host with real cores (the recorder's GCE class) the same code
should scale further; that is a placement question, not another code change.

## Tests

New tests in `tests/test_rfq_fill_test.py` (9):

- ExposureBook reservation semantics (reserve counts toward committed and
  headroom; convert moves it to an open quote; release frees it).
- Config validation (`eval_workers >= 1`, `queue_max_age_sec > 0`).
- Parallel headroom exactness: 12 quotable fires at $4.50 against $13.50 of
  headroom with 8 workers and a deliberately slow pricer produce exactly 3
  quotes and exactly 9 AGGREGATE_CAP skips — never 4 quotes, under any
  interleaving (the argument above is the proof sketch; the test is the
  tripwire).
- Per-quote cap under parallel load: over-cap fires skip PER_QUOTE_CAP while
  in-cap fires quote, concurrently.
- Duplicate delivery: the same RFQ submitted from two threads at a barrier is
  claimed once, priced once, quoted once; a later poll re-delivery also
  loses the claim.
- Stale-queue skip: an RFQ already 3,600s old at dequeue is skipped
  REJ_RFQ_STALE_QUEUE with the pricer never invoked.
- Deleted-before-submit inside a worker: a deletion delivered mid-pricing
  aborts the submit, releases the reservation, and books no exposure.
- Single-worker pool sanity + `queue_wait_sec` / `rfq_age_at_submit_sec`
  stamps on QUOTED records.
- Intake pruning: known-deleted RFQs are refused at intake without being
  claimed (repeat deliveries prune and log again).

Targeted: `tests/test_rfq_fill_test.py` 40 passed (31 pre-existing + 9 new);
pool tests repeated 3x with no flakiness. Adjacent files
(`test_kalshi_rfq.py`, `test_rfq_image_packaging.py`,
`test_kalshi_rfq_replay.py`): 162 passed.

Full repo suite: **5,659 passed, 2 skipped, 0 failed** in 659s (CI venv
`~/workspace/mod04d-fix/ci-venv`; log `/tmp/full_suite_speedpkg.log`) — the
5,650-test latency-fix baseline plus exactly the 9 new tests.

## What did not change

Every gate, cap, and sizing rule is byte-for-byte in effect: the ratified
filter, `evaluate_fire`'s 10-step pipeline and shadow fields, kelly and
caps_only_test modes, tonight's caps ($10 per quote / $100 aggregate / $200
ceiling), the ESPN live-game hard blocker, ENABLE/STOP flag semantics and
fail-closed behavior, the settlement sweep, and the 2.0s no-retry confirm path
inside its 3s HVM window. The synchronous `on_rfq_created` entry point is
unchanged for offline callers and tests (it evaluates inline with
queue_wait_sec 0.0). The dry-run replay path is untouched.

One behavioral note: claim-once replaces the serial path's incidental
re-evaluation of still-open RFQs on later poll passes. An RFQ is now evaluated
exactly once per run; if it skips, it is not repriced minutes later when books
move. That is the intended trade — RFQs die in seconds, and re-pricing stale
ids was queue poison — but it is a real change in coverage semantics and is
recorded here for the Friday settlement review.

## Neon pre-deploy fixes (RUL-20261127) — appended Nov 27, 2026

Neon reviewed the pool design (verbatim:
`argon-rulings/RUL-20261127-neon-speed-package-verbatim.md`) and returned
**deploy with named changes**: two P0 races, P1 hardening, P2 tuning. All
in-scope items are implemented in commit `c1ae5ed` on
`feat/mak-02-gate-relaxation` (on top of `5f126e0`), local only, not pushed,
no PR. The live worktree and its running process were never touched. Two
Neon items were explicitly NOT taken: the dedicated HTTP session for the
confirm path (Neon P1) — the confirm already runs on the serialized
lifecycle thread with its own no-retry, unpaced request path, and no code in
the ruling's scope asked for transport surgery — and the age-bucket survival
logging (P2), which the existing `rfq_age_at_submit_sec` stamps already
support at analysis time.

### 1. Ambiguous submit errors (P0) — fixed

Before: both submit-error handlers released the reservation. A timeout, 5xx,
or transport drop after Kalshi had accepted the quote freed headroom another
worker could spend, while a live quote sat untracked at the venue.

Now: `KalshiAPIError` carries `.status` (client.py), and the submit path
splits on it. A 4xx (400/409 rfq_closed/422, and 429 — Kalshi rejects 429
BEFORE processing) is a definitive rejection: release + `SUBMIT_ERROR`,
exactly as before. Everything else — 5xx, any non-API exception, and a 201
response whose body carries no quote id (a response-parse failure) — parks
the reservation in a new `ExposureBook.pending_reconcile` bucket (still
counted in `committed()`) and logs `SUBMIT_AMBIGUOUS`. The runner's existing
60s sweep now also calls `reconcile_pending_submits()`: FOUND at the venue
(`client.get_quotes(status="open")`, the read the production RFQ client
already exposed) writes the ledger row exactly as the success path does and
converts the hold to an open quote (`SUBMIT_RECONCILED` / `FOUND`); NOT
FOUND releases only after `reconcile_min_checks` (2) checks spanning at
least `reconcile_min_span_sec` (60s — the span covers the venue's
read-after-write lag) (`SUBMIT_RECONCILED` / `NOT_FOUND_RELEASED`). A failed
venue read leaves everything parked for the next sweep. The whole
reserve-to-resolve region is restructured around a `resolved` flag +
`finally` guard: any exception escaping the handled paths (ledger write,
decision log) parks the reservation for reconciliation rather than leaking
it or freeing spent headroom. In-memory pending state does not survive a
restart — by design: hydration (item 3) re-seeds from the venue, which is
where a landed quote is visible.

### 2. Acceptance before the POST returns (P0) — fixed

What `RFQMaker.on_quote_accepted` actually did before: it looks the quote up
in the ledger by quote_id and returns `"IGNORED"` when the row is missing or
not `"open"` — no confirm, no record, no retry. In the pool the worker
writes the ledger row only after `create_quote` returns, so an acceptance
delivered over the websocket in that gap was silently dropped and the 3s
confirm window lapsed. (In the serial era the same gap existed but was
narrower; the pool widened it by moving the POST off the lifecycle thread.)

Fix, at the `FillTestQuoter` seam (the maker is unchanged): when the maker
returns IGNORED, the quoter checks whether the quote_id is unknown to the
ledger AND the rfq holds an in-flight reservation or a pending_reconcile
entry. If so, the acceptance is buffered by rfq_id (first one wins,
duplicates no-op) and the handler returns `BUFFERED_EARLY_ACCEPTANCE`. The
submit success path — and the reconcile-found path — replay the buffer the
moment the ledger row exists, through the normal `on_quote_accepted` path
(flags, last look, confirm). Exactly-once rests on the maker's own state
machine (open → accepted → confirmed): a later duplicate delivery IGNOREs
against the confirmed state and cannot re-buffer, because the ledger row now
exists. A buffered acceptance whose quote provably never existed (definitive
submit error, deleted/stale abort, reconcile not-found) is dropped with a
`QUOTE_ACCEPTED_EARLY` / `DROPPED` record. Writing the ledger row from the
lifecycle thread instead was rejected: the lifecycle thread does not hold
the pricer's decision (legs, bids, collateral), and fabricating a row
without them would corrupt the last-look checks that read it.

### 3. Startup hydration (P1) — fixed

`FillTestQuoter.start()` now hydrates before the SESSION_START record (and
therefore before intake opens in the runner). Live mode only, and only when
the client exposes `get_quotes` (the production client does; offline stubs
skip with a warning, dry-run/shadow skip by mode). Open venue quotes are
claimed by rfq_id so neither stream nor poll can re-quote them. A quote with
a ledger row seeds `open_quotes` at its recorded collateral. A quote with NO
ledger row (host swap onto a fresh ledger) seeds a separate
`ExposureBook.hydrated_quotes` bucket at reconstructed collateral —
contracts × max(yes_bid, no_bid), the pricer's own formula, from the venue
quote + RFQ, falling back to the per-quote cap with a loud warning — because
`_sync_open_exposure` would drop a ledger-less `open_quotes` entry at the
first acceptance event. Hydrated entries release on their RFQ's
`rfq_deleted`, and the reconcile sweep prunes any the venue stops listing
open (moving the collateral to `filled_unsettled` when the ledger shows the
quote filled). Filled ledger quotes whose market Kalshi has not settled
seed `filled_unsettled`. Any venue read failure logs
`SESSION_START_REFUSED` / `HYDRATION_FAILED` and raises — the start fails
closed, mirroring the caps_only_test refusal. Counts ride the SESSION_START
record and a `HYDRATION` event.

### 4. Defaults (P1/P2) — changed

`eval_workers` 8 → 4 and `queue_max_age_sec` 60 → 20 in both
`FillTestConfig` and the runner's argparse defaults. New
`submit_max_age_sec` (default 25, `--submit-max-age-sec`) enforced at the
pre-submit re-check: an RFQ older than the ceiling aborts before the POST
with `REJ_RFQ_STALE_SUBMIT` (reservation released — no POST was sent) and
the usual age stamps. The runner pins `OMP_NUM_THREADS`,
`OPENBLAS_NUM_THREADS`, and `MKL_NUM_THREADS` to `1` via
`os.environ.setdefault` before the pricer stack imports numpy. Two existing
tests pinned wider age budgets where their subject was the stamp or the
deletion abort, not staleness. Note for the benchmark script: it sets the
queue budget huge in-harness but does not pin `submit_max_age_sec`, so a
re-run against this commit needs `--`/cfg attention for the serial arm,
whose submit ages exceed 25s by design.

### 5. Settlement sweep audit (P1) — verified safe, regression-tested

`sweep_settlements` iterates only `filled_unsettled`, and `settle()` pops
only from `filled_unsettled`: it cannot clear reservations,
pending_reconcile entries, or hydrated quotes. `_sync_open_exposure`
touches only `open_quotes`, and a quote enters `open_quotes` strictly after
its ledger row exists on both the submit path and the reconcile-found path,
so the sync cannot clobber a just-created quote. No code change; a
regression test pins all four buckets across a sweep + sync.

### Tests

15 new tests in `tests/test_rfq_fill_test.py` (file total **55 passed**):
ambiguous headroom hold + SUBMIT_AMBIGUOUS logging; 5xx parks vs 4xx
releases; no-quote-id response parks; reconcile FOUND books the quote;
reconcile NOT FOUND releases only after 2 checks spanning ≥60s (a mutable
clock proves the span, not just the count); the acceptance race (acceptance
delivered inside `create_quote` — buffered, then exactly one confirm and
one booking after the POST returns); the race through an ambiguous submit
(confirm fires after reconcile); hydration on restart (ledger-backed seed +
claim), on a fresh ledger (reconstruction + release on rfq_deleted),
unsettled-fills seeding (settled markets excluded), and hydration failure
refusing the start; the new defaults + config validation; the
stale-at-submit skip; the BLAS env pins; and the sweep/sync safety test.
Spot-checked against the pre-fix tree: the race, ambiguous, hydration, and
stale tests all FAIL on `5f126e0` code and pass on `c1ae5ed`. Adjacent files
(`test_kalshi_rfq.py`, `test_rfq_image_packaging.py`,
`test_kalshi_rfq_replay.py`): 162 passed, unchanged. **Full repo suite:
5,674 passed, 2 skipped, 0 failed** in 604s (CI venv
`~/workspace/mod04d-fix/ci-venv`; log `/tmp/full_suite_neonfix.log`) — the
5,659-test speed-package baseline plus exactly the 15 new tests.

## Hydration fix: the venue's creator filter (Nov 27, 2026, commit 521ef66)

At the host swap, the c1ae5ed build failed closed at startup on
kalshi-quoter-1: `_hydrate_from_venue()` called `get_quotes(status="open")`
unfiltered, and Kalshi's GET /communications/quotes returned HTTP 403
"Either creator_user_id or rfq_creator_user_id must be filled." The same
call shape backed `reconcile_pending_submits()`, so both venue-read paths
were broken. Auth, secrets, the balance read ($171.3163), host, and network
were all proven good; the one call shape was the only defect. It shipped
because the fix lane's tests stubbed the client with a permissive fake
whose `get_quotes` accepted the unfiltered call.

Root cause: the quotes list endpoint requires a creator filter
(docs.kalshi.com Get Quotes: `creator_user_id` / `rfq_creator_user_id`
query params; the quote object carries both fields). The quoter never
supplied one because it did not know its own user id.

Fix (branch `feat/mak-02-hydration-fix` on top of c1ae5ed, worktree
`~/workspace/mlb-betting-hydrationfix`; local only, not pushed):

- `rfq_client.py`: `get_quotes` now exists exactly once, in `_RFQReads`
  (shared by the demo, production-quoting, and read-only clients), with an
  optional `creator_user_id` parameter; the two per-class duplicates are
  deleted. A new `_RFQReads.get_quote(quote_id)` serves the by-id read,
  which needs no filter. The wire-facts header documents the 403 and the
  id sources.
- `rfq_fill_test.py`: both call sites now go through one helper,
  `FillTestQuoter._venue_open_quotes()`, which resolves our user id via
  `_resolve_creator_user_id()` and issues the filtered read, so hydration
  and reconcile cannot drift into different call shapes again. Resolution
  order: `cfg.creator_user_id` -> `KALSHI_CREATOR_USER_ID` env -> process
  cache -> bootstrap from a single-quote read of any quote id in the
  ledger (most recent first, any state). The runner wires the env var
  into cfg (`scripts/kalshi_rfq_fill_test.py`).
- Id source choice: the bootstrap is primary because it needs no new
  configuration and reads the exact field the filter compares against,
  stamped by the venue on our own quotes (the VM's ledger holds quote ids,
  e.g. 0f835f0f). `GET /communications/id` was considered and deliberately
  NOT used: it returns the public communications id, a salted-hash
  pseudonym distinct from the user id. The cfg/env override is the
  explicit fallback for an empty-ledger first start. The id value is
  never hardcoded.
- Fail-closed preserved: an undeterminable id raises `_CreatorIdUnknown`
  before any wire call; hydration records SESSION_START_REFUSED with the
  distinct reason `CREATOR_ID_UNKNOWN` and raises; reconcile catches it
  and stays parked. A failed venue read still refuses hydration with
  `HYDRATION_FAILED`, as before.

Regression tests (the ones that would have caught this): the file's venue
fakes (`_AmbiguousClient`, `_VenueClient`) are now contract-faithful —
their `get_quotes` raises the venue's real 403 KalshiAPIError unless a
creator filter is present, and records every request; the test harness
wires the fake venue identity into cfg by default (`wire_creator_id`).
3 new tests: hydration bootstraps the id from a ledger quote (asserts
every list read carried the bootstrapped filter and the open quote
seeded); hydration with no id source refuses with CREATOR_ID_UNKNOWN and
never issues the unfiltered call; reconcile with the id source lost stays
parked and attempts no read. The existing reconcile-found test now also
asserts the filter was on the wire. Verified against the pre-fix tree:
the new tests fail on c1ae5ed with the exact production error
(`GET /communications/quotes -> HTTP 403: Either creator_user_id or
rfq_creator_user_id must be filled.`). Fill-test file: **58 passed**
(55 prior + 3 new). **Full repo suite: 5,677 passed, 2 skipped, 0
failed** in 3,582s wall (CI venv; the box was shared with a concurrent
suite run; log `/tmp/full_suite_hydrationfix.log`) — the 5,674-test
c1ae5ed baseline plus exactly the 3 new tests.

Cherry-pick note for the thin-pricing branch: the change touches
`mlb/execution/kalshi/rfq_client.py` and `mlb/execution/kalshi/rfq_fill_test.py`
(plus the runner script and tests). In rfq_fill_test.py the hunks sit in
the config dataclass tail, the quoter `__init__`, and the
hydration/reconcile region (new `_resolve_creator_user_id` /
`_venue_open_quotes` helpers immediately before `_hydrate_from_venue`) —
none of them overlap the price-derivation region, so the cherry-pick
should apply cleanly.


---

## Thin pricing + acceptance package (Nov 27, 2026) — MAK-02 Step g

**Commit `79cbe22`** on branch `feat/mak-02-thin-pricing` (worktree
`~/workspace/mlb-betting-thinprice`, based on `c1ae5ed`; local only, not
pushed, no PR). Three files: `mlb/execution/kalshi/rfq_fill_test.py`,
`scripts/kalshi_rfq_fill_test.py`, `tests/test_rfq_fill_test.py`. Deploys as
the follow-on release after the host swap verifies (the swap ships
`c1ae5ed`); every new runner flag defaults to the ratified value, so the
quoter-host unit contract picks the package up unchanged.

### Where the demanded edge lived

The fat edge was never in the fill-test quoter. The shared pricer's combo
derivation (`ev/kalshi_rfq_pricer.py`, `_price_combo`) sets the NO bid at
`(1 − p_yes_cons)` minus a demanded edge of 1.5c per leg, floored at 3.5c,
capped at 6c. That pricer is shared with the paper filter and tape grading,
where the bar is Window-1 evidence design, so it stays byte-for-byte
untouched. The thin re-derivation lives in the live path only:
`FillTestQuoter._apply_thin_pricing` re-runs the same derivation with the
demanded edge replaced — same conservative fair, same tick flooring
(pricer cfg tick, 0.01), same 0.99 cap, same contracts/collateral
arithmetic (cash-denominated RFQs recompute contracts at the submitted
price, floor+1 per RUL-20261126), EV/ROI recomputed at the submitted
price. Kelly sizing mode never reaches it.

### The shade: tail-aware schedule (Luc + Neon RUL-20261127b)

Luc's directive (Nov 27, 9:17 AM CT): price thin in general, compound
pennies. Neon's amendment, adopted the same morning: a flat 1c shade on
NO is a 20–50% tax on the buyer's YES price at the longshot tails where
this flow lives (fair NO 90–95c), so the shade scales with the YES price.
`FillTestConfig.thin_shade_cents` (runner `--thin-shade-cents`) is now the
schedule's mid-band ANCHOR; bands key on the fair NO price in cents (the
conservative fair the quote derives from):

| Fair NO | Band | Shade (anchor 1.0) |
|---|---|---|
| < 86c | `low` | anchor + 1 = 2c |
| 86–92c | `mid` | anchor = 1c |
| ≥ 93c, copula joint > independence product | `tail_corr` | anchor − 1 = 0c |
| ≥ 93c, otherwise | `tail` | anchor = 1c |

The correlation branch compares the decision's `p_yes_true` (the unbiased
copula joint) against the product of the leg snapshots' `p_leg` values —
the same priced legs the joint covers. Rationale: where positive
correlation exists, independent-leg pricers overprice NO, so quoting
copula fair still holds hidden edge. A missing leg snapshot fails to the
full anchor shade, never to the discount. Known approximation: leg
snapshots carry unpadded `p_leg` while the joint applies the +0.008 PROT
YES pad internally, so a PROT leg can show a small spurious lift at the
tail; the error direction is a 1c-thinner quote on a rare shape, accepted.
Sub-50c fairs cannot occur past the pricer's longshot gate (p_cons ≤ 0.35
leaves fair NO ≥ 65c) and take the low band if one ever appears.

**Tier B call:** the strict bound is untouched. Tier B's `p̄_u = 1.0` on
unpriced legs lives inside `p_yes_cons`; the schedule applies on top of
the bounded fair exactly as it applies to Tier A's fair. (Neon's separate
suggestion to replace the bound with an empirical prior was NOT taken —
out of scope for this build and a filter-policy change, not a pricing
one.)

**Shadow logging:** QUOTED, SUBMIT_ERROR, SUBMIT_AMBIGUOUS, and both
SUBMIT_RECONCILED records carry `price_cents` (submitted), `bar_price_cents`
(the pre-thin derivation's price), `thin_shade_cents` (the APPLIED shade
for that quote), and `thin_band`. SESSION_START logs the anchor, the full
`thin_schedule_cents`, `quote_ttl_sec`, and both per-quote caps.

**Startup safety:** live caps-mode start refuses when ANY schedule value
falls outside [0, 5] cents (equivalently anchor outside [1, 4]) —
SESSION_START_REFUSED / THIN_SHADE_INVALID + RuntimeError, mirroring the
caps refusal, deliberately not a `__post_init__` check. The schedule is
computed raw (tail_corr = anchor − 1) so an anchor of 0 cannot hide
behind a floored 0; the applied tail_corr shade is floored at 0 at use
time for unvalidated (dry-run) configs.

### Resting-quote TTL (RUL-20261127b)

A real venue cancel exists and is wired: `RFQProdQuoteClient.delete_quote`
→ `DELETE /communications/quotes/{id}` (the same call the maker's own
cancel path uses). `FillTestQuoter.cancel_expired_quotes()` runs on the
runner's 60s sweep: ledger quotes in state `open` (resting, unaccepted)
older than `quote_ttl_sec` (config + `--quote-ttl-sec`, default 60) are
deleted at the venue; the exposure hold releases ONLY on venue
confirmation (a failed delete keeps the quote and its hold for the next
sweep — no bookkeeping-only release), the ledger row is marked
`cancelled`/`QUOTE_TTL`, and a `QUOTE_TTL_CANCELLED` record logs quote
id, age, and released collateral. Accepted/confirmed quotes are never
TTL-cancelled; the 3s confirm path owns them.

### Tier A per-quote cap raise (Luc, Nov 27, 10:26 AM CT)

Per-quote cap is tier-aware in caps_only_test mode: Tier A (zero unpriced
legs) = $40 (`tier_a_per_quote_cap`, runner `--tier-a-per-quote-cap`),
Tier B stays $10. Kelly mode keeps the flat $10 for both tiers. Aggregate
$100 and the $200 caps_only_test ceiling/startup balance check are
unchanged. `evaluate_fire` carries the applied cap on every
QuoteEvaluation and EVALUATION record (`per_quote_cap`), and the caps-mode
shadow limit is tier-aware so would-quote telemetry grades the live
policy from either mode. Hydration's unreconstructable-quote fallback
hold now uses the max cap ($40) so an unknown resting quote can never
understate committed.

### Tests

Fill-test file: **70 passed** (15 new across the package: Tier A/B thin
prices at the shade; schedule band matrix incl. both band edges and both
correlation branches; cash-denominated contract recompute at the low-band
shade; Kelly mode byte-for-byte bar price; caps enforced at thin
collateral for Tier B + Tier A admitted at the same size; aggregate cap
at thin collateral; SUBMIT_ERROR shadow fields; startup refusal at
anchors 0/−1/5/6 with 4.0 the allowed upper boundary and SESSION_START
schedule logging; runner flags; TTL cancel + collateral recycle,
failed-delete keeps the hold, confirmed quotes never cancelled; Tier A
$25 admitted / $40 boundary / Tier B $25 rejected / Kelly flat cap /
aggregate past $100). Three pre-existing tests that pinned a configured
$5/$10 cap for Tier A fires now set `tier_a_per_quote_cap` explicitly to
the same value (their subject is cap enforcement at a configured cap,
not the production default). Five pool fixtures were re-based to a
low-band fair (p_yes_true 0.46 → fair NO 0.52, thin price 0.50, same
$4.50 booked collateral their assertions pin).

**Full repo suite: 5,689 passed, 2 skipped, 0 failed** in 1,017s (CI venv
`~/workspace/mod04d-fix/ci-venv`; log `/tmp/full_suite_thinprice3.log`) —
the 5,674-test `c1ae5ed` baseline plus exactly the 15 new tests. Runtime
was VM-contended (a parallel lane's suite shared the host).

## Combined deploy (thin pricing + hydration fix) — STOPPED AT GATE 2, Nov 27, 2026

Composition: branch `feat/mak-02-combined-deploy` (worktree
~/workspace/mlb-betting-combined) from c1ae5ed; cherry-picked 79cbe22 (thin
pricing + acceptance) then 521ef66 (hydration fix). Two content conflicts,
both pure additive unions in the config tail (rfq_fill_test.py FillTestConfig
fields; scripts/kalshi_rfq_fill_test.py runner kwargs) — resolved by keeping
both sides verbatim. Combined HEAD **e011b1e**. Union verified exactly:
diff vs the thin tip reproduces the hydration commit (274 insertions) and
diff vs the hydration tip reproduces the thin commit (763 insertions).

- **Gate 1 (suite): PASS.** tests/test_rfq_fill_test.py on the combined
  tree in the CI venv: **73 passed, 0 failed** (58 hydration-tree + 15
  thin). The full repo suite was started but terminated when Gate 2
  failed; it did not complete and no full-suite count is claimed for
  e011b1e.
- **Gate 2 (read-only live proof): FAIL — deploy stopped, nothing
  deployed.** Balance read via the combined tree's production client:
  $171.3163 (shard 0 $71.3063 / shard 1 $100.0100), as expected. But the
  creator-id ledger bootstrap resolved NOTHING: `GET
  /communications/quotes/{id}` returns **HTTP 404 not_found for all three
  ledger quote ids** (919d9c34…, 5845ed1e…, 0f835f0f…) — Kalshi purges
  closed quotes from the by-id read, so no surviving ledger quote can
  stamp our creator_user_id. The dev decision log and runner log contain
  no creator_user_id either, and no KALSHI_CREATOR_USER_ID override is
  set in any runner, unit, or host file. Per the gate's terms ("if the
  bootstrap cannot resolve the id from the dev ledger, say so and stop —
  do not deploy blind"), the deploy halted here. No new id source was
  improvised (GET /communications/id remains deliberately excluded by
  the hydration lane: it returns a salted-hash communications pseudonym,
  not the user id the quotes filter compares against).
- **State after the stop:** kalshi-quoter.service untouched (still in
  this morning's fail-closed state; the c1ae5ed release remains
  installed, never started successfully), dev-VM runner untouched, GCS
  flags untouched, no money moved, balance verified unchanged at
  $171.3163.
- **What unblocks it:** a creator-id source that survives quote closure —
  e.g. capturing creator_user_id from the POST /communications/quotes
  response at submit time into the ledger (the next quote this account
  ever lands would seed it), or Luc supplying the account user id for
  the KALSHI_CREATOR_USER_ID env override. Either is a code/config
  decision for the parent; the hydration fix's fail-closed behavior is
  working exactly as designed.

## Quotes-filter fix + combined deploy — LIVE, Nov 27, 2026 (commit ce51c7d)

The Gate-2 stop above rested on a wrong premise: that the quoter needs its
own user id to read its quotes. It does not. The id hunt (ledger bootstrap,
env override) was chasing a parameter the venue never asked for.

- **The spec finding.** Kalshi's current OpenAPI spec
  (docs.kalshi.com/openapi.yaml) names the GET /communications/quotes
  parameters `quote_creator_user_id` (deprecated) and the modern
  `user_filter=self` ("Filter for quotes created by the authenticated
  user", oneof=self). The hydration fix (521ef66, combined as e011b1e)
  passed the filter as `creator_user_id` — a name the spec does not
  contain — so the venue ignored it and returned the missing-filter 403.
  The venue's own 403 text ("Either creator_user_id or
  rfq_creator_user_id must be filled") names fields, not wire parameters,
  which is how the wrong name looked right. The contract-faithful fake in
  the hydration lane's tests accepted the kwarg it was handed, so the
  defect passed the suite; the fake has been rebuilt to the real
  signature (below).
- **The learned user id** (via a create-read-delete RFQ round trip; the
  RFQ object's creator_user_id stamp; our own account identifier, not a
  credential): `fd7bf4e7-093e-4833-859d-ed80a2d29411`. Recorded for
  completeness — the deployed code no longer needs it, because
  user_filter=self resolves the user server-side.
- **The fix (commit ce51c7d on feat/mak-02-combined-deploy, new combined
  HEAD ce51c7d01bbb8adb2fc60e06300ebe2e591930ee).**
  `rfq_client._RFQReads.get_quotes(status, own=False,
  quote_creator_user_id=None)`: own=True sends `user_filter=self`; the
  optional explicit-id parameter carries the correctly named
  `quote_creator_user_id`. `FillTestQuoter._venue_open_quotes()` is now
  the one self-filtered read for hydration and reconcile. The creator-id
  machinery was removed cleanly rather than left as a dead parallel path:
  `_resolve_creator_user_id`, the ledger bootstrap, `cfg.creator_user_id`,
  the `KALSHI_CREATOR_USER_ID` env wiring in the runner, the
  `_CreatorIdUnknown` exception and the CREATOR_ID_UNKNOWN refusal are
  all gone. Fail-closed survives intact: a failed venue read during
  hydration still refuses the start (SESSION_START_REFUSED /
  HYDRATION_FAILED), and reconcile still stays parked on a failed read
  (regression-tested both ways).
- **Tests.** The fakes now enforce the real contract: HTTP 403 unless
  user_filter=self or a correctly named quote_creator_user_id is present,
  requests recorded, and any other kwarg is a TypeError. In a scratch
  worktree, the updated hydration/reconcile tests FAIL on e011b1e (9
  failed) and pass on ce51c7d. tests/test_rfq_fill_test.py: **72 passed**
  (the combined tree's 73 minus the three creator-id tests, replaced by
  two: self-filter hydration, failed-read reconcile). Full repo suite in
  the CI venv: **5,691 passed, 2 skipped, 0 failed** (515 s).
- **Read-only live proof, re-run with the FIXED code** (production
  read-only client, dev VM): `get_quotes(status='open', own=True)` ->
  HTTP 200, 0 open quotes — the exact call that 403'd at this morning's
  start, now through the code the quoter itself calls.
- **Deploy.** deploy.sh installed ce51c7d on kalshi-quoter-1 (versioned
  release + atomic `current` flip, smoke check passed); unit flags
  contract unchanged (no new flags passed; the runner/argparse defaults
  carry the ratified values). Pre-start posture re-verified: dev-VM
  runner down, no supervisor cron, GCS ENABLE present / STOP absent,
  zero open quotes at the venue. `systemctl enable --now
  kalshi-quoter.service` at 17:22:57 UTC; service active since.
- **Live verification (decision log, /var/log/kalshi-quoter).**
  SESSION_START (ts 1795800188.67), verbatim fields: `"balance":
  171.3163, "enabled": true, "env_enabled": true, "stopped": false,
  "readable": true, "hydration": {"filled_unsettled": 0,
  "hydrated_quotes": 0, "open_quotes": 0, "skipped": false},
  "thin_shade_cents": 1.0, "thin_schedule_cents": {"low": 2.0, "mid":
  1.0, "tail": 1.0, "tail_corr": 0.0}, "quote_ttl_sec": 60.0,
  "per_quote_collateral_cap": 10.0, "tier_a_per_quote_cap": 40.0,
  "sizing_mode": "caps_only_test"`. No SESSION_START_REFUSED for the new
  start (the log's two refusals are this morning's c1ae5ed attempts).
  Hydration ran (not skipped) and seeded zero — matching the venue's
  verified zero open quotes.
- **Flow, first ~11 minutes (1,365 decision records):** 1,342
  EVALUATION/SKIPPED with the healthy funnel on top (REJ_COMBO_LEG_LIVE
  550 — the ESPN hard blocker working on a live Friday slate;
  REJ_COMBO_LEG_UNCOVERED 319; REJ_COMBO_LEG_COUNT 173;
  REJ_COMBO_LEG_UNVALIDATED 107; NOT_DENOMINATOR 53;
  REJ_COMBO_NOT_LONGSHOT 46; PER_QUOTE_CAP 41), 10 EVALUATION/QUOTED,
  **9 quotes landed (QUOTED)**, 1 QUOTE_TTL_CANCELLED (the 60 s TTL
  cancel executed against the venue), 1 SUBMIT_ERROR. First landed
  quote, verbatim: quote_id `9406cb25-6775-8bb7-9e66-cf1a8f279417`,
  rfq_id `de8e2f27-df39-4ffb-9cdb-84513446fc27`, tier A, price_cents
  90.0 against bar_price_cents 85.0, `"thin_band": "mid",
  "thin_shade_cents": 1.0`, `"per_quote_cap": 40.0`, collateral $11.70
  (above the old $10 cap — the Tier A raise working as approved),
  rfq_age_at_submit_sec 1.72, queue_wait_sec 1.43. A follow-up read-only
  proof minutes later showed 0 open quotes: with the 60 s TTL and fast
  RFQ turnover, no quote happened to be resting at that instant; the
  service remained active and the log kept growing (1,403 records).
- **State:** quoting is LIVE on kalshi-quoter-1 under the standing
  fill-test authorization. No acceptance/fill yet at verification time;
  acceptance remains the open measurement (Neon RUL-20261127b's
  telemetry read applies from here).
