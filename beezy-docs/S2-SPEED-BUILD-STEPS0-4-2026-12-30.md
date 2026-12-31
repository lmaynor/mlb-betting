# S2 pure-speed build, Steps 0-4 — program report (OPS-226)

Authority: Luc, Dec 30, 2026, 3:51 PM CT: "Build Steps 0-4 now; cutover stays
my call." Spec: Neon ruling verbatim at
~/workspace/beezy/argon-rulings/2026-12-30-s2-pure-speed-NEON-RULING.md
(cover: ~/workspace/beezy/NEON-S2-SPEED-CONSULT-2026-12-30.md).
Step 5 (live cutover) is NOT authorized. This program stops at a proven
shadow and reports.

Base state at program start (Dec 30, 2026, ~21:52Z):
- Live arm: ops-226-runner.service running commit da15233 (stopgap v1:
  receipt-age pop-time shed, 30 s bound) since 21:24:30Z, $5 canary in
  force, kill latch clear. Nothing in Steps 0-4 restarts or reconfigures it.
- Branch beezy-ops/ops-226-read-budget-build2 tip at program start: 839fb09
  (stopgap v2: venue-age intake drop 15 s, newest-first, rfq_deleted
  eviction; committed by the stopgap lane, not deployed by this program).
- Steps 1 and 3 build on 839fb09 in the worktree
  ~/workspace/beezy/s2-read-budget-wt (code dir beezy-ops/mak02-participation).

## Pre-Step-0 finding: phantom-quote exposure of the LIVE serial runner

Checked before Step 0, per the program's stop-and-report rule. Verdict:
**the live serial runner (da15233) is NOT exposed to the phantom-quote
failure today.** Code evidence (s2_engine.py, S2Engine.process_rfq):
- An ambiguous send outcome (timeout/5xx that is not a classified final
  venue rejection) sets the quote state to Q_SEND_UNCERTAIN and sets the
  journal `sends_paused` meta; it does NOT call `ledger.release_quote` and
  does NOT pop `_reserved_since_read`. journal.py defines Q_SEND_UNCERTAIN
  as "send attempted, outcome unknown: STAYS RESERVED", and the state is in
  QUOTE_RESERVED_STATES, so the reservation keeps counting against every
  cap, including the $5 canary bound.
- Sends stay paused until S2Runner._maybe_resume_sends finds zero quotes
  in reserved states in both the journal and the ledger; engine
  resume_sends itself refuses while any Q_SEND_UNCERTAIN remains.
  Resolution is against venue evidence (recovery protocol / recovery
  quotes lookup), which is the pending_reconcile pattern in substance.
- The only send-failure paths that release the reservation are provably
  pre-transmission (S2SendFreshnessError / S2QuotesStopped raise in
  S2TransportGuard.send_quote before the transport call) or classified
  final venue rejections (HTTP 429 terminal class, or
  _final_venue_rejection: the venue answered, so no phantom can exist).
- The second P0 (quote_accepted before POST returns 201) also cannot bite
  today: handling is serial, so an acceptance frame is processed only
  after process_rfq has marked the quote sent; and on_quote_accepted
  returns IGNORED unless the quote is in Q_SENT/Q_ACKED, so an early
  acceptance cannot double-count exposure. Both races become live only
  under concurrent evaluation, exactly as the ruling framed them. Step 1
  still adds the explicit pending_reconcile state and rfq_id-keyed
  idempotent promotion, as ruled, ahead of the worker pool.

No live patch was made or is needed. This section is the record.

## Step 0 — profile the current runner (DONE, commit 5adb606)

Harness: beezy-ops/mak02-participation/s2_profile_replay.py (new file,
nothing else touched). Full S2Runner.handle_event replay, zero network,
fake transport, frozen copy of the live tape (1.18 GB / 1.82M lines,
covering only ts 1798666942-1798668104: the Dec 30 morning tape has
rolled off under the firehose policy, as expected). Raw numbers:
~/workspace/beezy/step0-profile-2026-12-30.json.

Cohort A (recorded burst window 20:02-20:12Z, n=1,354 decided RFQs):

| Stage | Median | p95 | Share of service |
|---|---|---|---|
| (a) WS parse | 0.18 ms | 0.27 ms | 0.1% |
| (b) BestBook lookup | 0.49 ms | 12.0 ms | 0.3% med / 3.2% p95 |
| (c) Metadata/broker calls | ~0 | ~0 | 0.012 calls/RFQ (balance is runner-polled, not per-RFQ) |
| (d) Pricing (decide_s2) | 0.26 ms | 0.48 ms | ~0% (348 pricer-reached RFQs) |
| (e) Send | ~0 in harness | — | live POST RTT measured separately: median 90.2 ms, p95 111.1 ms (n=5, all HTTP 409) |
| (f) Journal writes | 148.6 ms | 313.3 ms | 85.6% med / 83.4% p95 |

Harness service total: median 173.6 ms, p95 375.6 ms. The same cohort's
recorded live service time was median 763 ms, p95 1,897 ms: the harness
understates live totals (fresh small scratch DBs vs the live 734 MB
journal / 467 MB funnel, no CPU contention), but the stage ranking is
the design input, and Stage 4 verifies budgets live.

Cohort B (recent prop-heavy window, n=139 replayable of 22,150; the rest
were v1 stale sheds with no legs recorded): tape lookup p95 147.4 ms at
141.8 calls/RFQ (the resolve path is the tail), journal write median
189.7 ms, total median 233.8 ms / p95 646.9 ms.

**Verdict (the ruling's Step 0 question): pure pricing p95 = 0.48 ms
against the 850 ms bar. The Python pricer stays. The PyO3 escalation
does NOT trigger.** Pricing is three orders of magnitude under the bar;
it was never the bottleneck. The bottleneck is journal writes (~85% of
service time, sqlite commits on the decision path), which is exactly
what Step 1(c) (async single-writer journal, Stage 6 budget 10 ms
enqueue) and Step 1(a) (background tape snapshot; Stage 4 lookup bar
10 ms p95) target.

Accounting honesty: the six canonical stages account for 86.0% of
median and 86.8% of p95 service time, short of the ruling's >=95%
accounting line. With the two named residual buckets the harness
measured separately (prop-pricing exclusive work outside the decide
wrapper, p95 8.6 ms on A and 165.3 ms on prop-heavy B; journal reads,
p95 5.7 ms on A) the accounted share reaches ~90.5% at p95 on A. The
remainder is inter-call glue: leg-assembly orchestration, risk-ledger
checks, and decision-object construction. The verdict does not rest on
the residual: pricing was measured directly at the decide_s2 wrapper,
not by subtraction. Recorded as a partial miss on the accounting
sub-bar, with the residual composition named, rather than rounding it
up to a pass.

### Fold-in addendum (Dec 30, 2026): websocket servicing and reconnect churn

Evidence folded in from the coverage/witness investigation
(~/workspace/beezy/S2-COVERAGE-WITNESS-BREAK-2026-12-30.md), measured
here from the live state dir for the current arm window (da15233,
armed 21:24:30Z; funnel data through 22:42:26Z, 1.30 h):

- The venue closes the runner's RFQ websocket with code 1011,
  "keepalive ping timeout" (runner_error.log, verbatim close reason).
  In the arm window the stream recorded 78 connects (~59 reconnects
  per hour, counting counter resets), each one re-dumping the open
  book into intake.
- The funnel absorbed 200,120 rows in the window (~2,560 rows/min):
  198,375 (99.1%) were STALE_AT_INTAKE sheds and 1,101 were
  RFQ_DELETED_EVICTED. Per-minute rows arrive in bursts of roughly
  5,000-13,000 (the re-dump signature) separated by quiet minutes.
  Per connect, ~2,566 funnel-recorded frames (the investigation's
  ~20k figure counts raw frames before the prefilter).
- Where this sits in the Step 0 table: WS servicing is stage (a)
  work, but it runs on the WS thread, competing for the same shared
  ~1.5 CPUs as the decision loop. Per reconnect the WS thread must
  parse ~2.6k funnel-bound frames (stage (a) median 0.18 ms each)
  plus the prefilter-dropped raw frames, while the main thread is
  inside ~150 ms journal commits (stage (f), 5+ per RFQ). The ping
  servicing (10 s interval in KalshiRFQStream) loses that contention
  often enough to draw a 1011 close about once a minute. The churn is
  therefore a measured consequence of the same two costs the table
  already names (serial service dominated by journal writes, and
  per-frame Python parse), amplified by the reconnect re-dump loop:
  each reconnect costs the decider ~2.6k more frames of queue work.
  Step 1's decoupling (async journal, snapshot tape) shrinks the
  main-thread blocking; the Rust intake removes the class entirely
  (stage 1 p95 0.081 ms per frame, drops at intake, native async
  ping/pong). Step 4's shadow evidence will carry reconnect counts
  and shed rows/min as measured quantities, per the fold-in request.

### Fold-in note: the three 409 sends and the missing "sent" stamp

Verified in the live journal: all 35 quotes ever built sit in state
"unsent" with no venue_quote_id and no sent_ts. The three Dec 30
sends each carry a complete s2_send_rejected_final event (venue
409, code rfq_closed, at 20:03:04Z, 20:08:41Z, 20:09:29Z): the POST
was transmitted and the venue answered; mark_sent correctly never
ran, because no live quote ever existed at the venue. The journal's
evidence of the attempts is complete; "0 sent-stamped" is a counting
definition (mark_sent runs only on a 201), not missing evidence.
Scope decision: LEFT AS IS. This program's Step 1 journal work does
not touch the send-stamp path (the async writer is events-only and
opt-in; the P0 reconcile promotion calls mark_sent only when a venue
quote is proven to exist). Stamping rejected sends as "sent" would
change journal accounting semantics ahead of the Jan 3 / Jan 20
reads, whose treatment of Q_UNSENT + rejected_final as "attempted,
never live" is the truthful record.

## Step 1 — decouple s2-core internals (IN PROGRESS)

### Step 1A (DONE, commits 68ce735 + 4bca541)

Suite 570 -> 587 passed, 0 failed; test_s2_isolation green (frozen
manifest intact, root s2_* count still 9). All mechanisms opt-in and
default-off; the live path is unchanged.
- (a) Tape snapshot: TapeConsensus gained an RLock and an
  external_poll_only mode (lookups never read the file); new
  TapeSnapshotService polls on a background thread (0.2 s) and serves
  lookups from memory. Tests prove identical outputs to a directly
  polled consensus and zero file reads after warm-up.
- (b) Metadata cache: S2TransportGuard.get_leg_market_status_cached
  (per-ticker, TTL from new S2Config field metadata_cache_ttl_s,
  default None = disabled; failures/None never cached), wired at the
  one production caller, S2Runner._lookup_leg_market_status.
- (c) Async journal: NEW module journal_async.py,
  AsyncEventJournal(journal.Journal) with async_events flag (journal.py
  itself is in the frozen manifest set and was NOT edited). When on,
  event() enqueues and a single writer thread batches (256 rows /
  25 ms) with one commit per batch; flush_events() barrier; on writer
  failure or a full queue it falls back to synchronous inserts and
  counts them (never loses a row). Barriers were added at exactly
  three points, each guarded by getattr(..., "async_events", False):
  S2Engine.recovery_protocol entry, S2Engine.recovery_sweep entry, and
  S2Runner.record_operating_day_if_eligible before its events read.
  Tests: 3,000-event burst drains in <= 5 s, order preserved, enqueue
  p95 <= 10 ms, fallback path lands every row.
- Honest finding that drives Step 1A.2: the snapshot service removes
  foreground file I/O, but Cohort B stage (b) totals did NOT improve
  (direct p95 227.5 ms, snapshot p95 263.1 ms on the current tape
  copy, vs Step 0's 147.4 ms on the earlier copy): the cost is
  in-memory Python work, dominated by TapeConsensus.lines_for doing a
  full scan of the keyed-row dict on every call (~144 calls/RFQ on
  prop-heavy flow). Step 1A.2 (below) indexes it.

### Step 1A.2 (DONE, commit 783f713 — verified by the successor coordinator, Dec 30)

Ownership note: the original coordinator ended after dispatching 1A.2
(the agy log was 0 bytes; nothing had landed). Re-dispatched and
verified in this lane. agy report in ~/workspace/beezy/step1a2-agy.log.

- Diff: consensus_tape.py only (+16/-1) plus new
  tests/test_tape_lines_index.py (236 lines). Suite 587 -> 590 passed,
  0 failed. Targeted re-run by the coordinator: test_tape_lines_index +
  test_consensus_tape + test_tape_snapshot, 21/21 passed.
- Exactness: a maintained `_lines_by_prefix` index (prefix 4-tuple ->
  set of float line values), updated in `_ingest_line` at the single
  `_keyed` insertion point and cleared in `_reset_state`. Adds-only is
  exact: no code path deletes individual `_keyed` keys (`_poison_key`
  revokes claims without deleting keyed rows); every key comes from
  `_tickerless_row_key`, which constructs a 5-tuple with a finite
  float k[4], so insert-time float storage preserves semantics.
  Scan-equality tests cover ingest, re-poll, reset + re-warm, and the
  twin-poison path.
- Scale check: 200,050 keyed rows, 1,000 hot-prefix calls: indexed
  median 0.0023 ms vs 24.65 ms for the old scan (~10,700x).
- Cohort B re-measurement (paired before/after on the SAME frozen
  tape copy, 158.7 MB / 246k lines; the copy is smaller than Step 1A's,
  so the before numbers differ from 1A's): stage (b) tape lookup
  per-RFQ total p95, direct 41.23 -> 3.18 ms; snapshot 42.49 -> 3.18
  ms. The ruling's Stage 4 lookup bar (p95 <= 10 ms) is now met under
  BOTH readings (per-call and per-RFQ total) on this cohort.
- Residual named by agy (not chased here): prop_pricing_excl work
  outside stages a-f is now Cohort B's dominant residual (~5.8 ms
  median, ~62 ms p95); it sits inside the Stage 4 evaluation budget
  (850 ms), not the lookup budget.

## Step 2 — build Rust s2-intake (DONE, commit bcf7687)

Crate: beezy-ops/mak02-participation/s2-intake/ (19 files, source only;
target/ gitignored). cargo test 11/11 passed, 0 warnings (verified
independently by the parent, plus a --help smoke of the release binary).

SCREENS.md disposition: of the 30 pre-decision screens in the Python
waterfall, exactly the frame-only top-of-waterfall set is RUST
(unparsed, claim-once dedup, deleted tombstone, venue-age freshness,
non-NBA prefilter, queue saturation eviction, pop re-check). Everything
else is CORE, mostly on a precedence argument the parent accepts: the
decide_s2 shape/quantity/leg-count checks are frame-computable, but
Python evaluates stateful checks (journal pre-check, ESPN staleness,
leg build, kill gates) BEFORE them, so dropping them in Rust would
change the emitted reason code on frames that fail the earlier checks.
The "ratified exclusions" are the admission same_game/timing_dead
proofs, which are CORE because they depend on the schedule cache and a
1% deterministic audit sample. The exact-$10 preview is part of the
shape checks and is CORE for the same precedence reason. This is the
ruling's invariant applied honestly (a Rust screen may only drop what
Python drops first, with the same code), at the price of a smaller
Rust screen set than the ruling sketched.

Standalone replay (5,000 frames / 14 s, synthesized from recorded
funnel legs: 2,750 snapshot, 1,750 fresh, 500 rfq_deleted):
- Stage 1 (WS intake + parse + dedup + freshness/screens): p50 0.022 ms,
  p95 0.081 ms (bar 15), p99 0.146 ms (bar 50), max 2.2 ms.
- Drops emitted == received == 2,751 (2,750 STALE_AT_INTAKE at intake,
  1 RFQ_DELETED_EVICTED at queue), 0 overflowed.
- Queue wait for dispatched: p95 9.1 ms, max 64.8 ms (ceiling 1,000 ms).
  Peak queue depth 10 of 512.
- Peak RSS 13.3 MB (bar 128 MB).
- Broker permits: exactly 1 acquire granted for the replay's single
  connect (consumer ops226_s2_intake, tier 0, read_general, against a
  recording fake broker), 0 denied.
- Fresh flow: 1,750 enqueued, 1,749 dispatched inside the window.

Independent re-verification by the successor coordinator (Dec 30):
cargo test --release 11/11 passed; a fresh make_replay.py corpus
(5,000 frames, same profile) replayed end to end: Stage 1 p95
0.084 ms, p99 0.159 ms, drops emitted == received == 2,752, peak RSS
13.41 MB. Matches the recorded numbers.

Addendum (Dec 31, commit 8a2db82): live mode had never been exercised
end to end, and it could not connect on this VM — egress goes through
the env HTTP proxy, which the Python runner's websockets library
honors and the Rust intake did not. ws.rs now resolves the proxy from
the environment (NO_PROXY honored), tunnels CONNECT to the venue
host, and runs TLS + the same signed handshake over the tunnel;
proxy credentials are never logged (ProxyConfig's Debug shows
host/port/has_auth only). cargo test 13/13 including fake-CONNECT-
proxy tests; the tunnel was verified against the venue host and then
live in the Step 4 shadow. Found by the shadow launch, recorded as a
Step 2 completeness gap.

Deviations (flagged, accepted): async-tungstenite 0.32 instead of
tokio-tungstenite (identical connect API with handshake headers; it was
in the local cargo cache); rfq_deleted eviction is O(log N) on the
512-capped BTreeMap behind an O(1) HashMap key lookup (the ruling says
O(1); at cap 512 the removal is at most ~9 comparisons — no measurable
effect at the Stage 1 numbers above); rustls ring provider for the
live-mode RSA-PSS signing. New reason code DUPLICATE_AT_INTAKE
introduced for claim-once re-delivery drops, as the brief directed;
it is recorded here for ratification (it only ever appears on
drops.sock records, which Step 3's journal writer maps to a log event,
never a funnel decision).

Housekeeping from Step 0: the Step 0 harness originally landed as
s2_profile_replay.py, which broke the frozen s2_* module count in
test_s2_isolation (569 passed, 1 failed at the Step 0 tip). Renamed to
profile_replay.py in commit f3a5ed3; isolation tests pass (3/3) and the
suite baseline is restored to fully green. The same test freezes
journal.py and five other control-arm modules by hash (manifest
verify): Step 1 was re-briefed so the async journal is a subclass in a
new module (journal_async.py) and no frozen file is edited.

### Step 1B (DONE, commits 0db4e1e + 820459b — verified by the successor coordinator, Dec 30)

Suite 590 -> 600 passed, 0 failed (+7 P0 guard tests, +3 pool tests).
Diff scope verified: only s2_engine.py modified among shipped modules,
plus new speed_core.py, parity_replay.py, and the two test files; the
frozen manifest set is untouched (test_s2_isolation + test_manifest
pass; root s2_*.py count still 9).

(d) P0 booking guards. The map matters: most of the substance already
existed (Q_SEND_UNCERTAIN holds the reservation, sends_paused, Step F
of _reconcile_cross_stores_and_venue already scanned uncertain sends
against the user_filter=self cursor-complete venue lookup, and the
two-scan / 120 s absent rule already existed with S1's constants).
What 1B added on top, in s2_engine.py only, via the existing Journal
event/meta APIs:
- An explicit pending_reconcile:{quote_id} meta plus an
  s2_pending_reconcile event at the moment a send lands in
  Q_SEND_UNCERTAIN, and s2_pending_reconcile_resolved events on every
  resolution path (found -> mark_sent with the venue id, reservation
  intact, no second send; terminal venue states; absent after the
  two scans -> release exactly once, Q_UNSENT with the note
  send_uncertain_absent_on_venue). resume_sends now also refuses while
  any pending_reconcile:* meta exists (defense in depth).
- rfq_id-keyed acceptance promotion: _pending_acceptances stashes a
  full acceptance payload when quote_accepted arrives while the quote
  is Q_INTENT or Q_SEND_UNCERTAIN (returns PROMOTED_PENDING,
  idempotent overwrite; unknown rfq still IGNORED). The stash drains
  exactly once through the normal acceptance path after mark_sent, at
  both promotion points (process_rfq send success after read-back
  verification, and the recovery "found" promotion). A quote that
  fails read-back verification has its stash discarded, so it can
  never be confirmed by a racing acceptance.
- Startup hydration: verified, no gap. main() runs a pre-arm engine's
  recovery_protocol and blocks arming (s2_arm_blocked_unresolved_recovery)
  unless all state is terminal; s2_runner.py unchanged.
- Synthetic tests (test_s2_p0_guards.py, 7 tests): timeout-after-create
  resolves "found" with the reservation intact and no second send;
  HTTP 504 with the quote never on the venue releases exactly once
  after two absent scans spanning >= 120 s and not before;
  acceptance-before-201 confirms exactly once and books exposure once;
  duplicate acceptance is a no-op; unknown rfq is IGNORED.

(e) Evaluate/commit seam + worker pool. process_rfq is now
commit_evaluation(evaluate_rfq(...)) with the journal decided
pre-check still ahead of evaluate. evaluate_rfq performs no journal
writes, no ledger mutation, no transport calls, and no balance
refresh (the refresh is commit-side, post-reserve); its reads are
journal.killed, integrity/envelope halt reads, the outage flag, the
component index (skipped when the caller passes one, as workers do),
and pure reserve previews. speed_core.py runs evaluation in forked
worker processes (pool size min(3, cpu_count) = 3) with
OMP_NUM_THREADS=1, OPENBLAS_NUM_THREADS=1, MKL_NUM_THREADS=1 set in
children, a write-blocked journal proxy, and a send-forbidden
transport; results return in caller sequence order with a
commit-ordered drain. Tests prove evaluate under a write-blocked
journal for priced and abstained RFQs, field-for-field pool/serial
equality on a 30-RFQ batch, and the child env caps.

Parity (the ruling's Phase A bar): parity_replay.py replays Cohort A
(1,354 decided RFQs from the live funnel DB) through a pristine
5adb606 worktree and the candidate. agy's run: 0 outcome diffs, all 4
reader sections identical. Independently re-run by the successor
coordinator against a fresh frozen tape copy: n_ref = n_cand = 1,354,
outcome_diffs = 0, reader_diff_sections = []. PASS.

## Step 3 — S2_INTAKE_MODE adapter (DONE, commits b4af822 + 6b048a3 — verified by the successor coordinator, Dec 30)

Suite 600 -> 607 passed, 0 failed (+7 adapter tests, including a real
s2-intake --mode replay --external-consumer -> core_runtime --shadow
contract test). python_direct is untouched (s2_runner.py unchanged in
both commits) and the frozen manifest set is untouched. Rust: the
replay mode gained opt-in --external-consumer / --drain-timeout-s
flags (default behavior unchanged); cargo test still 11/11.

Wiring: core_runtime.py (S2_INTAKE_MODE=rust_uds entry point) builds
runner-equivalent state with the Step 1A mechanisms on (async event
journal, tape snapshot service), runs engine.recovery_protocol BEFORE
connecting the intake client and before the first work.sock credit
(Phase C invariant, verified in code: recovery at core_runtime.py:428,
initial credits at :1013). Evaluation runs in the speed_core pool
(pool_size 3, forked before any thread-spawning state to avoid fork
deadlocks); commit is strictly in dispatch sequence order; a credit is
released only after commit. If component version or any halt flag
flips between evaluation and commit, the RFQ is re-evaluated
in-process first (0 re-evaluations in both parity runs). Drops route
through the v2 journaling code unchanged (STALE_AT_INTAKE /
RFQ_DELETED_EVICTED via _record_stale_drops; DUPLICATE_AT_INTAKE /
UNPARSED_AT_INTAKE as journal log events only). A GameState kwarg bug
in core_runtime was caught by the harness launch and fixed in 6b048a3.

Parity (artifacts in /tmp/s2-rust-uds-parity-out/, re-read and
confirmed by the successor coordinator):
- Run 1 (decisions): Cohort A 1,354 RFQs, frames all-fresh, through
  the 5adb606 reference vs s2-intake replay -> core_runtime --shadow:
  outcome_diffs = 0, reader_diff_sections = [] (all 9 s2_read
  sections identical). Intake stage-1 p95 0.110 ms; queue wait p95
  1.25 ms. Honest pacing note: the first attempt at 25 ms/RFQ pacing
  against a 1.76 GB tape saturated the core (284 dispatched, 1,070
  queue-aged drops; the 284 that evaluated still matched with 0
  diffs). The passing run used uniform 60 ms/RFQ pacing (a faster
  average rate than the recorded window, but not the recorded burst
  shape) with 0 drops. Run 1 therefore proves DECISION parity; burst-
  shape drop behavior is Run 2's and Step 4's evidence, not Run 1's.
- Run 2 (drop accounting): 1,000-frame mixed corpus (550 snapshot-
  stale / 350 fresh / 100 deleted) through the branch tip's
  python_direct v2 vs rust_uds: 550/550 STALE_AT_INTAKE drops matched
  on (rfq_id, reason, drop_stage=intake) within tolerance
  (venue_age max delta 0.293 s vs the 0.5 s tolerance; queue_wait
  exact), 349/349 fresh outcomes with 0 diffs, and exactly 1 explained
  timing-race row: mix-20261230-000026 was deleted 14.3 ms after
  creation; the Rust path had already dispatched it (queue p95
  1.51 ms) and decided ABSTAIN/FV_MISSING, while Python still held it
  in queue and evicted it. The race is a consequence of the speed
  itself (the request was still open at the Rust path's decision
  instant; core's pre-submit deleted_set re-check covers the send
  path), disclosed rather than tuned away.

Addendum (commit 62d431d): the Step 4 tooling lane found that
core_runtime exited on UDS lane EOF instead of reconnecting, which
would have broken any intake restart. Fixed: per-lane reconnect with
backoff (100 ms doubling to a 2 s cap), work-connection generations
guarding commits and credits, and abandoned in-flight evaluations
counted and never committed (the venue re-dumps the book on the new
connect, so still-open requests return as fresh frames; the intake
does not replay drops after a restart, so core dedupes nothing).
Verified by an integration test that SIGKILLs the real intake
mid-run: core survives, re-issues the credit window exactly once on
generation 2, the held evaluation is abandoned
(abandoned_on_reconnect = 1, never journaled), and post-restart
decisions match the reference with 0 diffs. Suite 620 at that point.
A one-line follow-up (38232b0) makes stress_replay pass
reconnect=False so the one-shot stress run exits on intake EOF.
## Step 4 — burst stress and live shadow (STRESS DONE; LIVE SHADOW STOPPED EARLY — see blocker)

Tooling: commit 29b28bb (shadow_tools/: stress_replay, stage_budgets,
shadow_launch, shadow_guard, shadow_read; suite 616).

Stress run 1 (~/workspace/beezy/s2-stress-run-1) was invalid as
measurement (corpus templates from old recorded legs that no longer
resolve on the live tape — all 160 dispatches ABSTAIN FV_MISSING at
assembly — and a burst profile of 45% created-now frames instead of
the ruling's snapshot-plus-injections shape), but it produced one
real fact: with the queue saturated (peak depth 512), dispatched
queue wait was p95 500 ms / max 986 ms (the 1,000 ms eviction ceiling
held) and core assembly on the full 1.1 GB live tape costs roughly
100-200 ms per frame, so excess burst flow sheds at pop/queue exactly
as designed (502 pop + 788 queue drops of 1,450 enqueued). The 4B/4C
tooling fixes (commits 2bfed59, fdfa030) corrected the corpus profile
and template selection and the stage_budgets accounting.

Stress run 2 (~/workspace/beezy/s2-stress-run-2, after the 4B/4C
corpus fixes: snapshot-profile burst, templates filtered to 112
resolving leg-sets / 230 pricing-reached templates from the live
funnel, quote-class empty because the live funnel holds zero QUOTE
rows in 24 h):
- Stage 1 PASS: p95 0.05 ms (bar 15). Stage 4 PASS: evaluation p95
  151 ms (bar 850) over 98 pool-evaluated frames (all abstained in
  evaluation; quote-eligible subset NO_DATA, no shadow quote was
  produced, so stage 7b dry-sent and the confirm lane stayed
  UNMEASURED, and stage 5 stays UNMEASURED in shadow by construction
  — its live evidence remains Step 0's measured POST p95 111 ms
  against the 600 ms budget).
- End-to-end PASS where it binds: receipt-to-decision p95 1,087 ms
  overall and 662 ms for the live-injected class, against the
  1,250 ms bar.
- Three sub-budgets FAIL as stamped, with the boundary analysis
  recorded rather than rounded away: stage 2 (live-injected queue
  wait, stamped as the t_recv - t_dispatched upper bound) p95
  513 ms vs 350 — real queueing under the stress's sustained ~15/s
  decision demand, which exceeds live flow rates by design of the
  test; at parity-run load the same wait measured p95 1.25-1.5 ms.
  Stage 3 p95 102 ms vs 25 — the stamp is taken after main-process
  assembly (leg building), so it charges assembly to the IPC budget;
  the UDS hop itself is sub-ms. Stage 6 p95 108 ms vs 10 — the stamp
  is taken after the commit tail (CLV update + synchronous funnel
  finish); the async journal enqueue it names was unit-proven at
  p95 <= 10 ms in Step 1A. All three stamps should move to their
  named boundaries before any future budget verdict is quoted from
  them; the numbers above are the honest as-stamped results.

Live shadow (Step 4 Phase B): NOT COMPLETED to the ruling's bar.
Two launches:
1. Dec 30, 23:55:27Z — intake could not connect at all: this VM's
   egress goes through the env HTTP proxy, which the Python runner's
   websockets library honors and the Rust intake did not (Step 2
   completeness gap; live mode had never been exercised end to end).
   Fixed as the Step 2 addendum (commit 8a2db82: env-proxy CONNECT
   tunnel + TLS over it, credentials never logged; cargo 13/13;
   tunnel verified against the venue host). The shadow guard also
   false-tripped on the live runner's status cadence (the runner
   writes status every ~140-200 s; the guard default was tighter)
   and was re-run with --max-status-age-s 420.
2. Dec 31, 00:06:03Z — relaunched. The estate rate broker was DOWN
   (socket refusing connections; it had granted the first launch's
   permits at 23:55Z and died in between). This lane restored it once
   via the broker's own recovery path (service_guard.py --ensure,
   00:08:05Z, exit 0) — flagged here because the broker is shared
   estate infrastructure, not this program's: its outage window and
   the guard cadence that left it down ~10+ minutes are the estate's
   to review. The intake then connected, and the shadow took real
   flow: a 10,031-frame connect burst in ~17 s (4,435 STALE_AT_INTAKE
   sheds journaled, ~261 rows/s), 181 dispatches, all decided
   (181 ABSTAIN: 155 FV_MISSING, 19 LEG_BUILD_FAILED, 7 BOOK_COUNT;
   0 shadow sends, as designed), receipt-to-decision p50 335 ms /
   p95 574 ms / max 1,346 ms on live flow. shadow_read over the
   shadow journal: reader status OK, 0 warnings, 0 errors.
   STOPPED at 00:14:14Z by the coordinator after ~6 minutes of
   connected flow: the shadow guard tripped (SHADOW_ABORT) because
   the LIVE arm's runner status froze (last funnel write 00:01:10Z,
   last journal write 00:04:57Z, decisions flat at 623,334, process
   not found afterward). The live arm's silence began during the
   broker outage and BEFORE the shadow's first connected frame
   (00:08Z); the first shadow launch had already been stopped for
   ~2 minutes when the runner's last writes landed. The shadow did
   not cause the stall, but the guard's rule is the guard's rule:
   with the live arm down for an undiagnosed reason, the shadow does
   not keep running on a judgment call. The live runner was NOT
   restarted by this program (outside its authority); it needs the
   parent/ops lane's hands.
   Unmet shadow bars, stated plainly: duration ~6 min of connected
   flow vs the required >= 2 h; no forced-reconnect burst was run
   (the Step 3 addendum's SIGKILL-restart integration test stands as
   the reconnect evidence instead); the pre-game-window span is
   partial (the window covered early-evening pre-game flow only).
   Re-run condition: live arm healthy and broker stable, then a
   fresh >= 2 h shadow with the forced reconnect at ~1 h.

## Cutover

Step 5 remains Luc's call. Nothing in this program flips S2_INTAKE_MODE
on the live arm.

## Records (program close, Dec 31, 2026)

- Code: branch beezy-ops/ops-226-read-budget-build2 pushed via the
  Git Data API; remote tip 8a2db82 read back and equal to the local
  tip (chain 839fb09 -> 8a2db82, 16 commits, every recreated SHA
  matched). Full Python suite at the tip: 629 passed, 0 failed.
  Cargo: 13/13.
- Registry: OPS-226 step note appended in WORKSTREAMS.md;
  check_registry.py PASS (501 rows, 0 violations, 0 warnings).
  check_framework.py shows exactly the 9 pre-existing OWED-NEON MOD
  items and nothing from this program.
- Docs: this report, the registry, and the step briefs pushed to
  beezy-ops/reference-docs-2026-12-27 under beezy-docs/, tip
  88038495, blob SHAs read back equal to the local files.
- Nothing from this program is left running: the shadow and its
  guard are stopped, all agy sessions completed, no processes owned
  by this program remain. The estate rate broker is running (restored
  at 00:08:05Z via its own service_guard --ensure, invoked by this
  lane during the shadow incident; see Step 4). The live OPS-226
  runner was still silent at program close (last journal write
  00:04:57Z) and was not restarted by this program; it is flagged to
  the parent as the estate's next action, ahead of any shadow re-run
  or cutover decision.
