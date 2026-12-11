# RUL-20261127 — Neon review of the MAK-02 speed package (parallel evaluation pool, commit 5f126e0)

Consult run by Iggy via the Gemini web app, model picker "Neon High", 2026-11-27 12:25–12:32 AM CT. Packet: the parallel-pool design (newest-first priority queue, claim-once intake, 8 workers, reservation-based atomic booking, 60s queue-age budget), the Nov 26 live evidence (409 deaths at 90.5s/19.8s, landed at 8.7s, 18 attempts / 1 landed), and the tape-replay benchmark (identical quoted sets; median submit age 34.2s → 17.6s, p90 59.3s → 33.6s; live-batch median 4.5s → 1.8s). Four questions: booking soundness, worker/age defaults, claim-once, confirm-window/settlement risk. Response below is VERBATIM.

---

Verdict: Deploy with named changes. The core shift—newest-first priority queue, claim-once intake, concurrent evaluation, and lock-free POST behind an atomic reservation—fixes the serial head-of-line bottleneck that killed 17 of 18 attempts on Nov 26. However, shipping as-is exposes live capital and your 3-second confirm SLA to two severe concurrency races (ambiguous POST errors and quote_accepted arriving before HTTP 201 returns), plus GIL/rate-limit starvation from running 8 CPU-bound Python threads in the same process as the confirm path.

1. Reservation-Based Atomic Booking

The critical section prevents two workers from spending the same aggregate headroom in the happy path, assuming every mutation to open_quotes, filled_unsettled, and reservations holds exposure_lock. Four real interleavings still break accounting, double-book RFQs, or leak headroom:

Ambiguous POST errors creating phantom quotes (headroom breach):

Worker W1 reserves $10, releases exposure_lock, and sends POST /quotes.

Kalshi accepts the quote, then the socket times out or resets (or returns 502/503/504) before W1 reads the response.

Under the current rule ("on submit error... the reservation is released"), W1 frees the $10. W2 spends it, breaching the $100 cap (and creating an untracked live quote on Kalshi).

Fix: Only release immediately on pre-send failures or definitive 4xx rejections (400, 409 rfq_closed, 422). On timeouts, transport drops, or 5xx, transition the reservation to pending_reconcile (keeping headroom locked) until a lightweight REST query against Kalshi's open quotes confirms whether the quote exists.

WebSocket quote_accepted arriving before POST /quotes returns (double-counting or missed confirm):

W1 reserves $10 keyed by rfq_id, releases exposure_lock, and sends POST /quotes.

Kalshi creates quote_id, matches it, and pushes quote_accepted over WS before W1 finishes reading HTTP 201 and re-acquiring exposure_lock.

The lifecycle thread looks up quote_id in open_quotes and misses. Worse, if lifecycle books filled_unsettled anyway and W1 inserts open_quotes[quote_id] 5ms later, $10 is double-counted as $20 forever because no second close event will arrive.

Fix: Key active reservations by rfq_id inside exposure_lock. Allow lifecycle to promote a reservation by rfq_id directly into accepted/filled (recording quote_id), and require W1's post-HTTP-201 conversion to check whether lifecycle already advanced that rfq_id/quote_id before inserting into open_quotes.

Double-booking on restart or high-volume FIFO wrap:

Restart: Because the claim set and exposure book live in memory ("at most once per run"), restarting while quotes are resting open causes the first 5s poll to re-claim and double-quote those RFQs (and undercount aggregate exposure). Hydrate open quotes and unsettled positions from Kalshi at startup before enabling intake, seeding both the exposure book and the claim set.

FIFO eviction: At 4,400 RFQs/hr, 100k IDs wraps in ~22.7 hours (safe vs. ~3h auto-close). On a heavy NFL/March Madness slate (>35k RFQs/hr), 100k wraps in <3 hours and still-open RFQs can be re-claimed. Enforce rfq_id uniqueness inside exposure_lock (reject if already reserved or open) as defense-in-depth.

Permanent reservation leaks:

Any unhandled exception or response-parsing error (KeyError, JSON decode failure) between reserving and converting/releasing will leak $10 permanently unless wrapped in a strict try/finally guard (10 leaks permanently wedges the $100 cap).

Missing explicit (connect, read) HTTP timeouts on POST /quotes lets a half-open socket pin both a worker thread and $10 indefinitely.

Snapshot-to-reserve blind spot (future risk): Re-checking flat $10 per-quote and $100 aggregate caps inside exposure_lock is sound for this test. If you later add per-game, per-leg, or bankroll-fraction sizing limits, two workers sizing from the same snapshot will simultaneously clear the aggregate cap while double-loading the same correlated leg unless those limits are also checked and reserved inside the same lock.

2. Worker Count (8) & Queue-Age Budget (60s)

Neither default is optimal for this workload; both should be tightened before deployment.

Reduce workers from 8 to min(4, vcpu_count) (typically 2–4 on a small GCE box):

Evidence in your benchmark: Moving from serial to 8 threads cut latency by ~2x on the full Nov 26 tape (34.2s → 17.6s median; 59.3s → 33.6s p90) and ~2–2.5x on the 600-RFQ burst (4.5s → 1.8s median; 6.8s → 3.3s p90) on 1.5 shared vCPUs. That ceiling reflects ~1.5 cores (plus LIFO ordering and C-extension/I/O release)—not 8x scaling.

Why 8 hurts: Beyond physical core count, extra CPU-bound Python threads add GIL contention, OS context-switching, and processor-sharing stretch: if 8 pricings time-slice across 2 cores, all 8 finish late instead of the 2 newest landing in a quarter of the time.

BLAS thread explosion check: Pin OMP_NUM_THREADS=1, OPENBLAS_NUM_THREADS=1, and MKL_NUM_THREADS=1 in the worker process environment so NumPy/SciPy inside the Gaussian-copula pricer does not spawn nested thread pools per worker.

Sweep N = 2, 3, 4, 6, 8 on the exact target GCE instance type; if you later need more than ~4-core pricing throughput, move pricing to a ProcessPoolExecutor rather than adding threads.

Tighten the queue-age budget from 60s to 15s–20s (max 25s for diagnostics):

Evidence in your live tape: 8.7s landed; 19.8s and 90.5s died with 409 rfq_closed; serial median of 34.2s yielded 1/18 landed. On GCE with a stable WebSocket (no 30s proxy drops), fresh RFQs will arrive sub-second rather than pre-aged via 5s poll backfills.

Why 60s hurts: Allowing a worker to dequeue a 30s–55s-old RFQ during a brief lull burns CPU on flow that is almost certainly already closed—blocking fresh <1s RFQs arriving immediately behind it—and invites adverse selection on the rare RFQs that do stay open that long (typically stale/off-market lines).

Set the dequeue cutoff to 15s–20s and enforce a matching pre-submit cutoff (e.g., 20s–25s), logging HTTP 201 vs. 409 rates in 5-second age buckets (0–5s, 5–10s, 10–15s, 15–20s, 20–25s) to calibrate empirically.

3. Claim-Once Semantics

Claim-once is acceptable and the right default. Re-evaluating open RFQs every 5s poll converts O(N) work into O(N×TTL/5s), primarily re-running permanent structural rejects (unsupported markets, live games, bad leg counts) and starving fresh intake.

Because Kalshi parlay quotes are maker-priced rather than matching a taker's fixed limit price, genuine "price improvement" on re-evaluation rarely flips an already-priced RFQ from unquotable to quotable. The only classes where a re-check can recover real EV are transient-state rejects, not priced rejects:

Temporary headroom exhaustion (CAP_EXCEEDED / CAP_RACE_LOSS): A +EV RFQ rejected purely because $100 was committed, where a resting quote expires or cancels 3 seconds later.

Transient feed gaps: A leg rejected for a momentarily stale or missing sportsbook consensus update that refreshes seconds later.

Borderline full-RFQ cap flips: Rare cases where a fair-value drift lowers the maker's required dollar risk on a fixed-size RFQ from >$10 to ≤$10.

None of these justify holding up deploy or restoring blanket poll re-evaluation. Keep claim-once, log reject reason codes with RFQ age, and only build a bounded single-retry queue for CAP_EXCEEDED / transient-feed codes later if telemetry shows material missed EV inside the <15s window.

4. 3-Second Confirm Window & Settlement Sweep

Even though lifecycle events never wait on an evaluation lock, they still share the Python GIL, CPU scheduler, HTTP connection pool, Kalshi rate-limit bucket, and exposure_lock. Four mechanisms endanger confirms and settlements:

GIL and CPU starvation (high risk to 3s confirms): Eight CPU-bound Python threads saturating a 1.5–2 vCPU host create GIL convoying, OS run-queue delays, and cyclic GC pauses. That directly adds latency to reading the quote_accepted WS frame, routing it to the lifecycle thread, and firing POST /confirm—and can stall WS ping/pong heartbeats long enough to drop the socket right after a quote lands. Cutting workers to ≤ vCPU count (or isolating pricing into worker processes) is the primary fix.

Shared HTTP pool and rate-limit contention (high risk to 3s confirms): Burst submissions from concurrent workers plus the 5s poll can saturate a shared requests/urllib3 connection pool (default pool_maxsize=10) or trip Kalshi write rate limits (429) right when POST /confirm fires. Give the confirm/cancel path a dedicated persistent HTTP session and reserved client-side rate-limit headroom so confirms never queue behind new quote submissions.

quote_accepted before POST /quotes returns (high risk to 3s confirms): If the lifecycle thread refuses or fails to confirm an acceptance whose quote_id is not yet in open_quotes (per Question 1), you blow the 3-second window on your fastest fills—the exact quotes most likely to get accepted immediately.

Settlement sweep blocking or clobbering state:

If the settlement sweep executes synchronous REST calls on the same serialized lifecycle thread, any slow API response or timeout directly queues quote_accepted confirms behind it and breaches the 3-second window. Run settlement REST polling off the confirm thread and pass only fast in-memory state updates into exposure_lock.

Ensure the settlement sweep only reconciles confirmed/filled positions and never clears active reservations, pending_reconcile entries, or freshly-created open_quotes that lag a REST snapshot.

Audit exposure_lock to verify zero network calls, disk writes, or synchronous logging happen while holding it.

Ranked Pre-Deploy Changes

| Priority | Change | Reason |
|---|---|---|
| P0 (Blocker) | Handle WS quote_accepted arriving before POST /quotes HTTP 201 returns (key reservations by rfq_id; idempotent state promotion). | Prevents missed 3-second confirms and double-counted/leaked exposure. |
| P0 (Blocker) | Stop releasing reservations on ambiguous submit errors (timeout/reset/5xx); mark pending_reconcile and resolve via REST, with try/finally rollback and explicit HTTP (connect, read) timeouts. | Prevents phantom live quotes breaching the $100 cap and prevents permanent reservation leaks wedging the engine. |
| P1 (Before Live) | Cut workers from 8 to min(4, vcpu_count) (2–4 on small GCE), pin OMP/OPENBLAS/MKL_NUM_THREADS=1, and isolate POST /confirm on a dedicated HTTP session with reserved rate-limit priority. | Protects the 3-second confirm window and WS keepalives from GIL starvation, socket exhaustion, and 429s. |
| P1 (Before Live) | Hydrate open quotes/unsettled positions at startup (seeding exposure book + claim set), enforce rfq_id uniqueness under exposure_lock, and move settlement REST I/O off the confirm-handling thread. | Prevents post-restart double-booking and prevents slow settlement polls from blocking 3s confirms. |
| P2 (Tune at Launch) | Drop queue-age budget from 60s to 15s–20s (20s–25s pre-submit ceiling) and log 201-vs-409 survival rates in 5s age buckets. | Stops wasting CPU on dead >20s RFQs and cuts stale-line adverse selection. |
