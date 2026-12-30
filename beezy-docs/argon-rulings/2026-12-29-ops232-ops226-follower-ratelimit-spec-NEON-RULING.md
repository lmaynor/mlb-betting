# Provenance

- Source: Neon design-boss consult, Gemini web UI, returned verbatim by the parent's browser consult run and recorded here unchanged.
- Conversation: "Neon Consult Pack" (https://gemini.google.com/app/7e9464a7c73dc2fb), signed in as Luc Maynor.
- Notebook attached: NotebookLM "Beezy.FYI", via the @ Gemini Notebook connector, re-attached for each part.
- Model and thinking verification: Neon High and thinking level High verified at the start of the consult and re-checked immediately before Part 4 (the final part); no drift, no correction needed.
- Consult date/time: Tuesday, December 29, 2026, 10:17-10:24 PM CT (Part 4 sent about 10:20 PM CST; the ruling completed about 10:23 PM CST).
- Procedure: Parts 1, 2 and 3 were sent in order, each ending with the hold line, each acknowledged before the next part was sent; Part 4 then asked for the ruling in full.
- Relation to prior rulings, per the ruling's own text: it carries an explicit [REVISION OF 2026-12-26 Witness Ruling] (overturning the Dec 26 rejection of incremental/delta board-cache persistence) and a [REFINEMENT OF 2026-12-27 Rust Witness Ruling] (maintaining the rejection of rayon data-parallelism over BoardState while permitting a lightweight 2-thread in-process pipeline).
- The ruling text below is verbatim and complete; nothing paraphrased, nothing dropped.

---

Neon Build Spec & Design Ruling: Rust Witness Follower Throughput (OPS-232) and Runner Rate-Limit Architecture (OPS-226)

Date: December 29, 2026

Scope: Strictly limited to (1) Rust witness follower throughput, roll handling, cache persistence, and EDQUOT resilience (OPS-232), and (2) S2 (OPS-226) runner read-budget handling and estate-wide Kalshi rate-limit allocation. Pricing policy, fee coefficients, split fuzzy policy, and already-fixed venue contract defects are out of scope and untouched.

Prior rulings cross-checked: Dec 26 and Dec 27 BestBook witness rulings in Beezy.FYI (where the OPS-232 Rust port measured 665 MiB peak RSS, a 22 s cache load, and 0.82x Python CPU on roughly 1.5 shared cores) and the Nov 26 concurrency ruling.

Explicit Revisions to Prior Neon Rulings:
- [REVISION OF 2026-12-26 Witness Ruling]: Overturns my Dec 26 rejection of incremental/delta board-cache persistence. On Dec 26, saves ran every 15 minutes with a restart-reload storm and Python parsing dominated CPU. The Dec 27 and Dec 29 evidence (2 to 9 s synchronous mid-poll full rewrites, a 760 s stale mirrored cache, and tight VM RAM prohibiting background board clones) invalidates that premise; base-plus-delta cache persistence is now adopted.
- [REFINEMENT OF 2026-12-27 Rust Witness Ruling]: Maintains my rejection of rayon data-parallelism over BoardState, while permitting a lightweight 2-thread in-process pipeline (I/O and JSON parse decoupled from sequential fold and emit) with no BoardState duplication.

Q1: Follower Optimization Design
Ruling: Ship a single-process, roll-without-restart Rust follower combining (a) in-process 2 GiB tape rolls, (b) base-plus-delta board-cache persistence, (c) Dec 27 hot-path wins, and (d) a lightweight 2-thread parse/fold pipeline, with automated parallel-fold cold catch-up only as a supervisor recovery mode. Hold line_id-sharded fold or a VM move strictly as a conditional Stage 2 if Stage 1 misses the 2.0x replay bar.

Mechanism (Staged Pair)
1. Stage 1A (Primary Throughput Recovery): In-Process Roll-Without-Restart Preserving the 2 GiB Hard Ceiling. Remove the supervisor restart-on-roll behavior completely. Today's 15 restarts in roughly 70 minutes (one every 8 minutes) reload a ~195 MiB board cache each time. Inside witness.rs, track exact bytes written on the open active tape handle. Before writing any record that would exceed 2 GiB minus 4 MiB (preserving the non-negotiable 2 GiB uncompressed ceiling), flush the BufWriter, close and atomically rename the rolled segment, open a fresh active segment, and keep BoardState hot in RAM with zero reload. Preserve disk-quota protection with an out-of-band janitor running at nice -n 19: compresses rolled segments (gzip -1 or zstd -1) and enforces a hard total-bytes retention ceiling across rolled segments (deleting oldest verified-archived segments first).
2. Stage 1B ([REVISION OF 2026-12-26]): Incremental Base-Plus-Delta Board-Cache Persistence + Dec 27 Hot-Path Wins. Replace recurring 195 MiB full JSON rewrites during active polls with a compact binary/zstd base snapshot (board_cache.base) plus an append-only dirty-line delta log (board_cache.delta). Track mutated line_id keys in a dirty set; every 30 s, flush only lines mutated since the prior flush (typically tens to hundreds of KiB, sub-20 ms). Compact base + delta into a fresh board_cache.base only when board_cache.delta exceeds 64 MiB or during off-peak windows, streaming directly via BufWriter. Pair with the Dec 27 Ranks 1 to 4 hot-path fixes in model.rs, witness.rs, and board_cache.rs: borrowed &str typed stream deserialization (RawMsg), interned book/side symbols with FxHashMap (keeping IndexMap where insertion order governs), the 2-variant CanonicalPrice/Custom enum, dropping the 210 MiB retained JSON text store from RAM, and a single reusable per-record emit buffer. Provide an offline witness cache-export CLI if any consumer still requires a legacy JSON snapshot.
3. Stage 1C: Lightweight 2-Thread In-Process Pipeline + Automated Cold-Catchup Parallel Fold. Split the follower into two threads connected by a bounded channel of 8 records: Thread 1 reads stream files and parses RawMsg into compact owned/arena chunks; Thread 2 folds BoardState sequentially and emits byte-identical tape rows. This adds under 20 MiB RSS, overlaps disk I/O and parsing with folding, and preserves byte-identical parity. Keep the verified parallel-fold catch-up strictly as an automated supervisor recovery mode, triggered only when staleness exceeds 120 s after an outage or deploy, never as standing live mode.
4. Stage 2 (Conditional Backup Only): Build ONLY if Stage 1 fails the Q2 2.0x replay bar: either 2-way line_id-sharded folding with deterministic per-record output merge (if host CPU headroom exists) or relocating the follower to a larger VM (only if pidstat proves VM CPU steal caps available cores below 0.35).

Rejected Alternatives and What They Lose
- Keeping full 195 MiB cache rewrites (even without roll restarts): Retains 2 to 9 s synchronous pauses mid-poll and the 760 s stale mirrored-cache failure mode.
- Promoting parallel-fold catch-up to standing live mode: Converts a low-latency stream follower into a micro-batch system, duplicates BoardState trees on a RAM-bound VM, and adds repeated cutover failure modes.
- Fine-grained rayon parallelism inside BoardState: Adds synchronization complexity and nondeterministic ordering risk to byte-identical parity while delivering poor returns on a shared-core VM.
- Lifting the 2 GiB uncompressed tape ceiling: Violates the non-negotiable Dec 27 disk-quota safety control.

Settling Measurement
100% SHA-256 byte-identical tape parity against the reference Dec 29 output across both the full 60-minute peak replay and a kill -9 delta reload. Zero supervisor restarts across at least 5 consecutive 2 GiB tape rolls, delta-flush p99 pause at most 50 ms, and peak RSS at most 450 MiB (down from 665 MiB).

Q2: Acceptance Benchmark (Measurable 2x Bar)
Ruling: Define 2x on wall-clock throughput over the full banked Dec 29 peak hour WITH in-process 2 GiB rolls and compaction included, plus live lag bounds.

Mechanism and Exact Pass Numbers
1. Offline Pre-Deploy Benchmark (Replayed Dec 29 Peak Hour):
Input: The exact 60-minute Dec 29, 2026 peak overlapping slate (NBA, bowls, NHL, CBB) where the prior build measured ~0.95x stream rate, including at least 3 real in-process 2 GiB tape rolls and at least 1 base + delta compaction inside the timed window.
Hardware and memory budget: Executed on the actual production VM class (~1.5 shared vCPUs) alongside realistic co-tenant load, logged with pidstat -u (user/sys/steal), under a hard memory cap of peak RSS at most 450 MiB and zero swap usage.
Pass bars (all required):
- Sustained wall-clock throughput: Full 60-minute peak hour completes in at most 30.0 minutes wall clock (at least 2.00x peak stream rate).
- Trough stability: Worst 5-minute rolling window throughput at least 1.75x (proves rolls and compaction never stall the follower below live rate).
- Pause bounds: Single-record fold-plus-emit p99 at most 250 ms; in-process tape-roll pause max at most 1.0 s; delta-flush pause p99 at most 50 ms.
- Parity and crash reload: 100% SHA-256 tape match (concatenated across rolled files) against the reference Dec 29 tape; mid-replay kill -9 after at least 10 delta flushes reloads base + delta in at most 5.0 s and finishes with 100% byte-identical tape output.
2. Live Full-Slate Acceptance Bound (Production Proof):
Duration: At least 3 consecutive peak hours on a full multi-sport overlapping slate (at least 3 overlapping leagues, spanning at least 10 live 2 GiB rolls).
Pass bars (all required):
- Follower emitted-stamp lag (emit_ts - stream_ingest_ts): median at most 5 s, p95 at most 15 s, max at most 30 s, with zero upward drift (15-minute rolling lag slope at most 0 s/min).
- Runner-visible lag over upstream stream: On marquee overlapping games, runner_tape_age - upstream_stream_age at most 30 s (p95).
- Headroom and memory: peak RSS at most 450 MiB; zero supervisor restarts; live CPU usage at most 50% of available VM CPU share.

Rejected Alternatives and What They Lose
- CPU-normalized microbenchmarks (3-segment isolated runs): Hide wall-clock stalls from disk I/O, tape rolls, compaction, and co-tenant steal.
- Short 5-minute or off-peak replays: Miss the 8-minute roll cadence, compaction overhead, and peak multi-league contention that caused tonight's 0.95x failure.

Settling Measurement
Archived benchmark report JSON + pidstat -u trace + /usr/bin/time -v peak RSS + SHA-256 parity digest from the 60-minute Dec 29 replay on the production VM class, followed by the 3-hour live full-slate lag report.

Q3: The EDQUOT Panic
Ruling: Fold EDQUOT/ENOSPC resilience directly into Build 1 right now (do NOT sequence separately). Replace every panicking write path with typed, non-panicking handling and explicit degraded mode.

Mechanism
1. Eliminate all panicking stdout/stderr writes: Remove bare println!/eprintln! from the Rust follower (Rust panics on stderr EDQUOT/EPIPE). Route all logs through a non-panicking write!().ok() sink with an in-memory counter for dropped log lines.
2. Typed write-error handling (EDQUOT, ENOSPC, EIO) split by target:
- Board-cache / delta writes: Non-fatal. Log non-panicking warning, skip the checkpoint, trigger async janitor purge, and continue folding in RAM.
- Active tape writes:
Step 1 (Bounded reclaim and retry): Synchronously invoke the janitor once to purge the oldest verified-archived segment, then retry the write up to 3 times with bounded backoff (100 ms, 500 ms, 2,000 ms).
Step 2 (Explicit degraded mode, zero panic, zero silent freeze): If retries fail, transition to DEGRADED_DISK_FULL. Signal status immediately without allocating new disk blocks (update a pre-allocated fixed-size status file via pwrite at offset 0 AND fire an out-of-band webhook/alert) so the runner immediately sees tape_status = DEGRADED_DISK_FULL and abstains cleanly rather than reading a silently frozen tape. Keep folding upstream stream records into BoardState in RAM (incrementing dropped_records_disk_full) while probing reclaim/write every 5 s.
Step 3 (Clean recovery roll): On the first successful probe write, force an immediate clean tape roll (preventing a torn segment), write a RECOVERY_GAP record containing (gap_start_ts, gap_end_ts, dropped_records) as line 1 of the new segment, clear DEGRADED_DISK_FULL, and resume normal emission.
Step 4 (Hard escalation ceiling): Emit an operator alert immediately at t = 0 s and again at t = 5 min; exit cleanly with explicit code EXIT_DISK_EXHAUSTED (never a Rust panic) only if DEGRADED_DISK_FULL persists continuously for 15 minutes without reclaim recovery.

Rejected Alternatives and What They Lose
- Sequencing EDQUOT separately: Leaves a known fatal panic inside the exact write path currently being rewritten, risking a silent tape freeze on the first quota incident after the throughput fix ships.
- Crash-and-supervisor-restart on EDQUOT: Triggers a tight crash loop reloading cache onto a full disk, burning VM CPU and masking the quota failure.
- Dropping writes silently without DEGRADED_DISK_FULL or a recovery roll: Leaves the runner consuming silently stale tape or broken half-written JSONL lines.

Settling Measurement
Fault-injection test running the follower against a quota-capped 16 MiB tmpfs/loop mount filled to 100% mid-stream: 0 panics across tape, cache, and stderr writes; DEGRADED_DISK_FULL flag and alert raised within 5 s; BoardState continues advancing in RAM; freeing space produces a clean rolled segment beginning with a valid RECOVERY_GAP record and zero truncated JSONL lines.

Q4: Runner Read-Budget Behavior ((a) through (d))
Grounding in Kalshi's verified API rate-limit contract: Kalshi meters accounts in separate Read and Write token buckets. GET /portfolio/balance sits in its own tiny bucket: 1 call/s on Basic and Advanced with zero burst, and Kalshi explicitly advises reacting to first 429s. A 429 carries no penalty or cooldown and returns X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset, and X-RateLimit-Cost (omitting Retry-After), whereas pre-bucket capacity 429s may return Retry-After. That explains why S2 died on a routine balance read at 03:45Z: two estate callers hitting /portfolio/balance inside the same second immediately trigger a 429.

Element-by-Element Rulings
1. Element (a) (Read 429 / transient 5xx / timeout degrades with backoff and self-recovery): RATIFY WITH TWO TIGHTENINGS.
Mechanism: Header-aware backoff: Honor Retry-After if present; otherwise use max(X-RateLimit-Reset, base_backoff) plus full jitter (200 ms base on general reads, 1,200 ms base on /portfolio/balance to clear its 1/s zero-burst refill, doubling to a 30 s cap, max 3 retries per poll cycle before yielding to the next scheduled cycle). Reconciliation exception: Decisions may continue evaluating/abstaining on last-known state during read degradation, BUT a latched SEND_UNCERTAIN MUST remain latched and retry its scoped venue lookup with header-aware backoff until HTTP 200 confirms quote state.
Rejected alternative: Hard-stopping on any 429 (turns a 50 ms refill blip into permanent downtime) or blind immediate retry loops (amplifies thundering-herd 429s).
Settling measurement: Injected 429 (with X-RateLimit-Reset and with Retry-After) and 503 on balance/quotes reads produce 0 runner exits, journaled backoff entries, and clean self-recovery on the first 200.
2. Element (b) (Send-path safety unchanged; 300 s pre-send balance bound; abstain-not-die): RATIFY ABSTAIN-NOT-DIE AND LATCH; AMEND 300 s TO CONDITIONAL 300 s (IDLE) / 60 s (ACTIVE) + EVENT-DRIVEN REFRESH + TERMINAL WRITE 429 CLASSIFICATION.
Is 300 s the right freshness bound for a send? Yes (300 s) when idle (open_quotes == 0, zero fills in the last 5 minutes, no transfer), because Kalshi balance only changes on fills, settlements, or transfers. No when active (open_quotes greater than 0 or a fill/settlement occurred in the last 5 minutes): Tighten to at most 60 s PLUS mandatory event-driven balance refresh immediately after any fill, settlement, cancel-confirm, or insufficient-balance 400 (spaced at least 1.5 s apart to respect the 1/s balance bucket), always applying effective_free_cash = last_shard_balance - local_reserved_since_read. Without fresh balance inside the applicable bound, S2 logs ABSTAIN_STALE_BALANCE and stays alive.
Explicit Write-Path 429 Classification (consistent with my Nov 26 concurrency ruling): An HTTP 429 returned on POST /communications/quotes is a definitive pre-execution rejection (zero ambiguity), NOT SEND_UNCERTAIN. Release the reservation immediately, classify TERMINAL_REJECT_RATE_LIMIT, backoff new quote sends by max(Retry-After, X-RateLimit-Reset, 2 s), and never latch SEND_UNCERTAIN. Keep SEND_UNCERTAIN strictly for network timeouts, dropped sockets, and 5xx. Keep POST /confirm isolated on reserved write-bucket headroom so read backoff never endangers the 3-second confirm window.
Rejected alternative: Static 300 s polling with no post-fill invalidation (invites stale-balance 400 rejects after fills) or aggressive 5 to 10 s balance polling (starves Kalshi's 1/s balance bucket).
Settling measurement: Simulated balance stall past 300 s (idle) or 60 s (active quote) emits ABSTAIN_STALE_BALANCE with 0 sends and 0 runner exits; simulated fill triggers a spaced balance refresh; simulated POST 429 releases reservation without latching SEND_UNCERTAIN.
3. Element (c) (Sustained read outage parks in distinct self-clearing state): RATIFY DISTINCT STATE; REPLACE 15 MINUTES PARK BOUND WITH 5 MINUTES PARK + 15 MINUTES OPERATOR PAGE + 2-ROUND RECOVERY.
Is 15 minutes the right outage bound? No. Waiting 15 minutes leaves S2 sitting in degraded blindness for 10 minutes after its idle 300 s balance freshness has already expired.
Mechanism: At 5 minutes (300 s) of continuous read failure, enter PARKED_READ_OUTAGE (completely separate from SEND_UNCERTAIN): stop all new quote evaluations/sends, issue cancel requests for any open resting quotes over Kalshi's separate Write bucket (with header-aware backoff if those cancels hit 429s), drop read polling to a 60 s recovery heartbeat, and log a WARN. At 15 minutes of continuous PARKED_READ_OUTAGE, fire a high-severity operator alert/page while remaining alive in self-clearing probe mode. Self-clear criterion: Require 2 consecutive clean HTTP 200 probe rounds (balance + scoped quotes-list, spaced at least 5 s apart) before returning from PARKED_READ_OUTAGE to ACTIVE, preventing rapid flapping during an ongoing external read flood.
Rejected alternative: 15-minute park delay (excessive unmonitored resting-quote exposure), hard process exit on sustained 429s (recreates tonight's permanent death), or single-200 self-clear (flaps on a transient success inside an ongoing flood).
Settling measurement: Injected 6-minute continuous read 429 transitions at 300 s into PARKED_READ_OUTAGE, cancels resting quotes via Write bucket, probes at 60 s, stays parked across a single 200 followed by a 429, and self-clears cleanly only after 2 consecutive 200s.
4. Element (d) (Journal planned read budget and trim free polling): RATIFY WITH CONCRETE CADENCE AND STRUCTURED SPEND JOURNAL.
Mechanism: Trim S2's own balance poll to 120 s while idle (open_quotes == 0), 30 s while quotes rest, plus event-driven refresh on fills/settlements/400-balance-rejects (hard 2.0 s minimum inter-call spacing; steady-state spend at most 0.033 req/s, under 3.5% of Kalshi's 1/s balance bucket). Stop polling GET /communications/quotes when open_quotes == 0 and pending_reconcile == 0; poll at 15 s only while quotes rest or reconcile (with WebSocket lifecycle events primary). Query GET /account/limits once at boot to journal exact tier limits. Log every Kalshi REST call (ts, consumer_id, endpoint_class, status, x_ratelimit_remaining, x_ratelimit_reset, retry_after_s, latency_ms) to an estate spend journal summarized per minute per consumer.
Rejected alternative: Unlogged constant polling (blinds attribution and wastes the 1/s balance bucket during idle windows) or blindly trusting other consumers to self-restrain.
Settling measurement: Over a 30-minute idle run, S2 emits at most 16 balance reads and 0 quotes-list reads; 100% of calls appear in the per-minute consumer journal.
5. Exhaustive Hard-Stop List (What Should EVER Hard-Stop S2 Immediately):
Nothing outside these five conditions may permanently halt S2:
a. Terminal Auth / Contract Failure: HTTP 401, or HTTP 403 on a verified valid endpoint/scoped filter (revoked key, wrong subaccount permissions, or breaking API change).
b. Financial / Risk Cap Breach: Daily loss hits the $50 daily stop, concurrent exposure exceeds $200, per-game exposure exceeds $100, or predicted vs. actual shard reserve diverges by more than $0.02.
c. Unreconcilable State Corruption: Corrupt local exposure ledger or unknown venue position/quote breaching hard caps.
d. Explicit Operator STOP Flag (canceling open venue quotes before exit).
e. Unrecoverable Local Risk-Journal Disk Exhaustion (EDQUOT/ENOSPC preventing recording live risk commitments for more than 15 minutes).
All transient venue/network failures (429, 5xx, timeouts, stale tape, ESPN proxy drops, single terminal 400 quote rejections) degrade, abstain, or park with self-clearing recovery.

Q5: Budget Allocation Across Estate Kalshi Consumers
Ruling: Journaling plus S2's own restraint is NOT ENOUGH. Implement a lightweight, priority-tiered local rate broker (kalshi_rate_broker) plus shared /portfolio/balance caching inside beezy_exec/venues/kalshi/ for all VM consumers, paired with a strict off-VM client cap and a CI ban on unbrokered Kalshi HTTP calls.

Mechanism
1. Shared Local Rate Broker (kalshi_rate_broker, UNIX socket or flock-backed local daemon, ~150 to 200 LOC):
All Kalshi REST callers in beezy_exec/venues/kalshi/ pass a mandatory consumer_id and priority_tier to acquire tokens from three independent local buckets mirroring Kalshi's actual limits (initialized from GET /account/limits at boot): read_general, read_balance, and write_orders.
Explicit Priority Allocation when S2_LIVE=1:
- Tier 0 (CRITICAL_LIVE: S2 confirms, cancels, reconciliation, S2 event-driven balance): Hard 40% reservation of read_general, 60% hard reservation of write_orders, and exclusive live-fetch priority on read_balance (global 1.1 s spacing lock).
- Tier 1 (STANDARD_OPS: RFQ control, live recorders, shadow runners): Capped at 40% of read_general, 0 direct hits to GET /portfolio/balance (instead served from the broker's shared 10 s cached balance response, eliminating multi-consumer collisions on Kalshi's 1/s zero-burst balance bucket).
- Tier 2 (AD_HOC / taker tests / backfills): Hard-capped at 10% of read_general, auto-paused to 0 tokens whenever X-RateLimit-Remaining drops below 30% of bucket capacity or any 429 occurred in the last 60 s, and hard-blocked from GET /portfolio/balance and bulk market scans while S2_LIVE=1.
Fail-safe boundary: If the local broker socket is unreachable, Tier 0 (POST /confirm, cancels, active reconciliation) fails open directly to Kalshi with local backoff so the broker can never block a 3-second confirm; Tier 1 and Tier 2 fail closed (queue locally).
Off-VM ad hoc scripts (e.g., Windows PC): Must run through the same SDK's AD_HOC_REMOTE profile (at most 1 req/s, zero /portfolio/balance calls, public unauthenticated endpoints or banked tape for market data).
Immediate Zero-Cost Capacity Win: Verify current account tier via GET /account/limits and, once one API order has landed on the account, execute Kalshi's free self-serve Basic to Advanced upgrade (POST /account/api_usage_level/upgrade), raising reads 200 to 300 tokens/s and writes 100 to 300 tokens/s with 3 s write burst.
CI Enforcement: Add an import-linter rule failing any PR that invokes Kalshi REST endpoints without a registered consumer_id through beezy_exec/venues/kalshi/.

Rejected Alternatives and What They Lose
- Journaling plus S2 restraint alone: Purely forensic; cannot stop an ad hoc taker script from exhausting the shared account budget and killing S2 on its next balance read, as happened at 03:45Z.
- Full single-writer reverse proxy rewriting all Kalshi HTTP traffic and auth: Too heavy for a Friday Jan 1 close and adds a single point of failure in front of the 3-second confirm path.
- Hard single-writer rule banning all non-S2 reads during live windows: Blocks legitimate RFQ control and recorder reads that S2's own reconciliation depends on.

Settling Measurement
10-minute concurrent load test running S2 (Tier 0) + RFQ control (Tier 1) + a noisy Tier 2 script hammering reads and balance: 0 Tier 0 429s, 0 /portfolio/balance 429s, Tier 2 automatically paused whenever headroom dips below 30%, S2 read latency p95 under 500 ms, and 100% of calls attributed by consumer_id in the spend journal.

Q6: Sequencing and Acceptance for a Friday Jan 1, 2027 Close
Ruling: Ship Build 2 (Runner Read-Budget + Rate Broker) FIRST on Wednesday Dec 30, ship Build 1 (Rust Follower Throughput + EDQUOT) SECOND by Thursday afternoon Dec 31, hold live S2 re-arm until BOTH builds clear their traced acceptance cases, and target the $5 canary re-arm Thursday evening Dec 31 so the first live full slate (Dec 31 evening or Fri Jan 1 bowl slate) proves both builds in production.

Sequencing Rationale and Rejected Order
Why Build 2 ships first (Wed Dec 30), Build 1 ships second (Wed PM to Thu Dec 31), and live re-arm waits for both: Build 2 is ~3 to 5 hours of Python SDK/runner work; landing it first immediately protects the shared Kalshi account budget before any further live or ad hoc traffic can kill S2 again, and its broker + header-aware backoff are prerequisites for a safe canary. Build 1 is Rust + benchmark work requiring the full 60-minute replay and fault-injection suite; it ships second because its 2x proof cannot be faked in an afternoon. Holding live S2 re-arm until Build 1 also passes prevents burning another full slate producing 100% stale-tape abstains on a now-protected rate budget.
Rejected sequences and what they lose:
- Re-arming live after Build 2 before Build 1 lands: Guarantees another evening of zero sends on 64-minute-stale tape.
- Shipping Build 1 before Build 2: Leaves S2 vulnerable to permanent kalshi_429 death during its own $5 canary balance read and first live slate.

Mandatory Traced Acceptance Cases Before S2 Re-Arms
Build 2 Traced Cases (all 4 must pass):
1. Case 2.1 (Transient read 429/503): Header-aware backoff, zero runner exit, clean self-recovery on 200.
2. Case 2.2 (Sustained 6-minute read 429 outage): Transitions to PARKED_READ_OUTAGE at 300 s, cancels resting quote via Write bucket, probes at 60 s, self-clears only after 2 consecutive 200s, never touches SEND_UNCERTAIN.
3. Case 2.3 (Write 429 vs. timeout): POST 429 releases reservation (TERMINAL_REJECT_RATE_LIMIT, no latch); socket timeout latches SEND_UNCERTAIN and self-clears via scoped HTTP 200 lookup.
4. Case 2.4 (Multi-consumer contention): 10-minute Tier 0 + Tier 1 + noisy Tier 2 run yields 0 Tier 0 429s, 0 balance 429s, and 100% consumer_id attribution.
Build 1 Traced Cases (all 3 must pass):
1. Case 1.1 (Dec 29 peak-hour 2x replay): 60-minute peak stream finishes in at most 30.0 min wall time (at least 2.00x), worst 5-minute window at least 1.75x, peak RSS at most 450 MiB, at least 3 in-process 2 GiB rolls (0 restarts, max roll pause at most 1.0 s), at least 1 compaction, 100% SHA-256 tape parity.
2. Case 1.2 (Delta crash-recovery parity): kill -9 after at least 10 delta flushes restarts in at most 5.0 s and finishes with 100% byte-identical tape output.
3. Case 1.3 (EDQUOT fault injection): Full 16 MiB loop mount triggers 0 panics, DEGRADED_DISK_FULL alert within 5 s, continuous RAM folding, and clean recovery roll with RECOVERY_GAP record upon space release.
Preserved Owner Canary Re-Arm Gate (Thu Dec 31 Evening):
Confirm shard_1_cash at least $300, clean pushed git_sha, Build 1 live lag at most 30 s, and Build 2 broker active (0 429s). Arm S2 capped at $5 per quote until one venue-confirmed HTTP 201 send lands on shard 1 AND actual Kalshi reserved balance matches predicted reserve to the cent ($0.00 discrepancy). Upon exact-cent match, restore the $25 per-quote bound (and execute the free Basic -> Advanced tier upgrade if still on Basic).

Measurable Definition of Done (DoD)
Build 2 DoD: Cases 2.1 to 2.4 passed and archived; all active VM Kalshi consumers routed through kalshi_rate_broker with CI enforcement merged; canary send lands at $5 with exact-cent reserve match and restores $25; zero 429-induced runner deaths across the first live full slate.
Build 1 DoD: Cases 1.1 to 1.3 passed and archived; deployed on the production VM; clears all five live production 2x proofs below on the first live full slate (lag, rolls, CPU headroom, backlog drain, runner-side verification).

Production Proof of the 2x Claim on the First Live Full Slate (Beyond Replay)
Replay verifies offline speed; production verifies sustained 2x headroom under real VM steal, live recorder I/O, real disk pressure, and real multi-league ingest. All five are required:
1. Zero lag accumulation: follower_lag_s = emit_ts - stream_ingest_ts holds median at most 5 s, p95 at most 15 s, max at most 30 s, with 15-minute rolling lag slope at most 0 s/min.
2. In-process roll stability: At least 10 live 2 GiB rolls complete with 0 supervisor restarts, max roll pause at most 1.0 s, delta-flush p99 at most 50 ms, and peak RSS at most 450 MiB.
3. Measured CPU headroom (at least 2x): Continuous pidstat -u / cgroup telemetry shows follower_cpu_share at most 50% of the VM's available CPU budget throughout the peak 30-minute ingest burst.
4. Live backlog-drain proof (direct physical 2x test in production): Execute one controlled 5-minute pause of the follower during an active evening peak (while S2 is momentarily disarmed or in shadow check, or during a 5-minute pre-slate peak window with full ingest active) and measure drain time. If the follower returns to under 5 s lag while live ingest continues at 1.0x: clearing a 5-minute peak backlog in at most 5.0 minutes wall time while simultaneously absorbing 1.0x live ingest physically proves at least 2.0x sustained production throughput (1.0x live plus at least 1.0x backlog drain).
5. Runner-side end-to-end verification: Marquee overlapping games show runner_tape_age - upstream_stream_age at most 30 s (p95), zero runner abstains attributable to follower-position tape staleness, and zero EDQUOT panics.

Registry Filing Note
File this build spec at beezy-docs/argon-rulings/2026-12-29-ops232-ops226-follower-ratelimit-spec-NEON-RULING.md and link it on OPS-232 and OPS-226:
Build 2 (Ship First, Wed Dec 30): Header-aware read backoff (Retry-After / X-RateLimit-Reset), idle 300 s / active 60 s event-refreshed balance bound (ABSTAIN_STALE_BALANCE, never die), POST 429 classified terminal (no latch), 5 min PARKED_READ_OUTAGE (cancels resting quotes, 60 s probe, 2-round self-clear, 15 min page), trimmed polling (120 s idle / 30 s active balance), and kalshi_rate_broker with Priority Tiers 0/1/2 + shared 10 s balance cache + free Basic -> Advanced upgrade check.
Build 1 (Ship Second, Thu Dec 31): In-process 2 GiB roll-without-restart + nice -n 19 quota janitor, base-plus-delta board-cache persistence (30 s dirty flush, 64 MiB / off-peak compaction; revises Dec 26 ruling), Dec 27 Ranks 1 to 4 hot-path Rust fixes, 2-thread parse/fold pipeline (automated parallel-fold recovery only when staleness greater than 120 s), and non-panicking EDQUOT reclaim + DEGRADED_DISK_FULL + RECOVERY_GAP roll.
Close Gate (Fri Jan 1, 2027): All 7 traced acceptance cases pass before re-arm -> $5 canary until 1 confirmed HTTP 201 with exact-cent reserve match -> restore $25 -> 3-hour live full-slate proof including the 5-minute live catch-up drain proving at least 2.0x in production.
