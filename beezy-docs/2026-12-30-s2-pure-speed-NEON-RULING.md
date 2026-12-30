# Neon ruling: S2 pure-speed decision path (Rust intake split)
- Date: Dec 30, 2026 (consult run 21:43-21:47Z, Gemini web UI, NotebookLM "Beezy.FYI" notebook; selector verified Neon High, thinking High, immediately before the final send)
- Pack: ~/workspace/beezy/NEON-S2-SPEED-PACK-2026-12-30.md
- Asked by Luc: "Ask Neon to help write better code. That's where rust may be best" / "We need pure speed"
- Everything below the line is the ruling verbatim.

---

Ruling: Split S2 into a thin Rust front-end (s2-intake) owning WebSocket intake, connect-burst quarantine, newest-first queueing, rfq_deleted tombstoning, and frozen top-of-waterfall stateless screens, coupled over a 3-lane Unix Domain Socket (UDS) with credit-based backpressure to the existing Python runner (s2-core) owning fair-value pricing (in 2–3 worker processes), Kalshi sends via the unchanged Python rate broker, and single-writer canonical journaling. This eliminates the 1,042-second FIFO queue collapse and hits ≤ 2.0 s p95 receipt-to-decision even during a multi-thousand-RFQ connect burst, with zero rewrite of frozen pricing logic, terms, caps, guards, or Jan 3 / Jan 20 journal accounting semantics.

1. Language & Process Split (and Critique of the In-Flight Python Fix)

Only the high-fan-in, burst-exposed front-end moves to Rust; the low-frequency (~6 quote decisions/day) pricing, broker-attributed execution, and accounting serializer stay in Python.

Stage | Owner | Exact Responsibility | Why Here
WebSocket Intake | Rust (s2-intake) | Kalshi WS connect (gated by rate-broker permit), ping/pong keepalive, reconnect backoff, typed serde parsing of rfq_created, rfq_deleted, quote_accepted, quote_executed. | Absorbs 3,000+ connect-burst frames in <15 ms without Python GIL stalls or heartbeat drops.
Queue & Burst Control | Rust (s2-intake) | Connect-snapshot quarantine, claim-once dedup, dual-timestamp freshness drop (stale_at_intake), O(1) rfq_deleted eviction, newest-first bounded heap, credit-based dispatch, and frozen stateless pre-screens (strictly matching Python's top-of-waterfall precedence). | Keeps 95%+ of dead/stale/junk flow from ever allocating Python objects or entering a FIFO kernel socket buffer.
Fair-Value Evaluation | Python (s2-core worker pool) | Exact frozen Gaussian-copula pricer, BestBook in-memory lookup (updated asynchronously off-path), leg resolution, shading, caps, and guards across min(3, vcpu_count) pre-forked worker processes. | Preserves 100% pricing parity under frozen terms; avoids weeks of numerical Rust porting for ~5% surviving flow.
Send & Confirm Path | Python (s2-core asyncio loop) | Atomic exposure reservation (exposure_lock), Kalshi POST /quotes, PUT /confirm, DELETE /quotes, and startup GET /quotes hydration through the existing Python rate broker over its UDS. | Broker RTT is ~90 ms regardless of client language; keeps live-money reconciliation and 3s confirm logic in one proven state machine.
Journaling | Python (s2-core async writer) | Single-writer canonical journal consuming both Python decisions and Rust's micro-batched intake-drop records (stale_at_intake, etc.). | Guarantees zero schema/accounting drift for the Jan 3 and Jan 20 reads and avoids dual-writer file corruption or re-implementing Python's serializer in Rust.

IPC & Broker Attribution Contract

Three dedicated UDS lanes between s2-intake and s2-core (preventing head-of-line blocking):

lifecycle.sock (Priority 0): quote_accepted, quote_executed, and rfq_deleted for active/in-flight RFQs bypass all queueing so the 3-second combo confirm window is never delayed behind RFQs.

work.sock (Priority 1 — credit-based pull): s2-intake holds at most K RFQs in flight in s2-core (K = worker_count, i.e., 2–3). s2-core sends a compact credit ack upon completing each evaluation; s2-intake then pops the single newest surviving RFQ. Keeping the queue inside Rust instead of the kernel UDS buffer preserves newest-first ordering and O(1) rfq_deleted eviction right up to the millisecond Python starts work.

drops.sock (Priority 2 — batched, loss-free): s2-intake emits micro-batched drop envelopes (every 100 ms or 64 records, carrying rfq_id, receipt_ts, created_ts, frozen reason code, and required accounting fields) into a bounded in-memory ring (64k records, ~10 MB) drained asynchronously by s2-core's background journal writer. Connect-burst journaling never blocks WS reads or work.sock.

100% Broker Attribution: Every Kalshi REST call (POST /quotes, PUT /confirm, DELETE /quotes, GET /quotes) continues through the existing Python rate broker on its unix socket. In addition, s2-intake acquires a ws_connect permit over the same rate-broker unix socket before opening or reconnecting the Kalshi WebSocket, so every Kalshi network action—REST and WS—is broker-attributed under the estate Basic-tier budget.

Disagreements with the In-Flight Python Fix

Keep two pieces of the in-flight fix—cheap screens before expensive pricing and the stale_at_intake journal reason code—because both transfer directly into the final design. Push back on four parts of its shape:

Dropping at decision time instead of intake time (and receipt-age vs. venue-age): Popping stale items at decision time in a FIFO Python queue still forces live RFQs to wait behind thousands of connect-burst parses and synchronous journal writes. Worse, if the freshness check uses now - receipt_ts instead of now - created_ts, a 2-hour-old connect-snapshot RFQ looks 0 seconds old on arrival and floods the pricer.

Thread-pool concurrency inside Python: Adding Python worker threads around CPU-bound pricing triggers GIL convoying, processor-sharing stretch (making concurrent pricings all finish late), and heartbeat/3-second-confirm starvation on a small VM. If Python runs concurrent pricing at all, use min(3, vcpu_count) worker processes (ProcessPoolExecutor) with OMP_NUM_THREADS=1, OPENBLAS_NUM_THREADS=1, and MKL_NUM_THREADS=1, not a thread pool.

Concurrency without atomic booking race fixes: Concurrent evaluation opens two P0 live-money bugs immediately: (a) releasing the $5 canary reservation on an ambiguous HTTP timeout/5xx creates a phantom live quote and breaches the cap (requires pending_reconcile until REST confirms), and (b) quote_accepted arriving on WS before POST /quotes returns HTTP 201 causes a missed 3s confirm or double-counted exposure (requires rfq_id-keyed reservations with idempotent lifecycle promotion).

Over-building Python concurrency as a stopgap: If the in-flight fix ships today to stop bleeding ahead of Jan 3, scope it strictly to dual-timestamp stale_at_intake, newest-first ordering, rfq_deleted eviction, and cheap screens first—and keep evaluation serial (or 2-process with the P0 booking fixes) rather than sinking time into a multi-threaded Python engine that s2-intake supersedes.

2. Queue Discipline Under Burst

Connect-Burst Quarantine (Fresh Flow Never Stuck Behind Backlog):

Measure both venue_age = now - created_ts (using server-timestamp offset calibration at WS handshake) and queue_wait = now - receipt_ts.

At intake, immediately drop any RFQ with venue_age > T_fresh (journaled stale_at_intake). Use S2's frozen freshness bound if already locked by today's fix; if still open, set T_fresh = 15s (consistent with venue evidence where <10s landed while 19.8s+ died rfq_closed).

Tag any frame arriving during the connect snapshot with created_ts < ws_connect_ts as is_connect_snapshot = true. Live arrivals (created_ts >= ws_connect_ts) strictly preempt any surviving fresh snapshot items.

Ordering (Newest-First, Never FIFO):

Store surviving candidates in a bounded Rust BTreeMap<(Reverse<PriorityTier>, created_ts, rfq_id), Rfq> (where PriorityTier::Live > PriorityTier::Snapshot), popping from the max (newest) end. Under any burst, the freshest RFQ is always decided first instead of causing a FIFO domino collapse where every queued RFQ ages past expiration.

Three-Point Eviction & Drop Policy:

At intake (O(1)): Drop duplicates via a 100k-entry ring/LRU claim-once set; drop if already in deleted_set; drop if venue_age > T_fresh; drop if failing frozen top-of-waterfall stateless screens (preserving exact precedence—e.g., ratified exclusions and exact-$10 preview before unmapped-leg checks so exclusion partition counts never shift).

While queued (O(1)): On rfq_deleted, insert rfq_id into deleted_set and remove it from the BTreeMap immediately (emitting its drop record to drops.sock without touching Python).

At pop and pre-submit: Re-check venue_age > T_fresh and queue_wait > 1.0s before dispatching on work.sock; s2-core re-checks deleted_set and venue_age immediately before POST /quotes.

Backpressure Under Burst:

Cap the BTreeMap at MAX_QUEUE_DEPTH = 512 surviving fresh RFQs. If saturated, evict the oldest (min created_ts) entry and emit a stale_at_intake drop record.

Never apply TCP backpressure to the Kalshi WebSocket reader—draining WS frames into s2-intake is strictly non-blocking so ping/pongs never time out and trigger reconnect-burst loops.

3. Per-Stage Latency Budget (≤ 2,000 ms p95)

Stage p95 budgets sum conservatively to 2,000 ms on the full quote-send path (~0.5% of flow), 1,250 ms on priced abstentions (~4.5%), and 15 ms on intake-dropped/screened RFQs (~95%). Upstream BestBook tape lag (~1.5s at head) is tracked separately as market-data age under S2's existing staleness guard, not added to receipt-to-decision wait.

Stage | p95 Budget | Path Applicability | Settling Measurement (Proves Stage Meets Budget)
1. WS Intake + Parse + Dedup + Freshness / Cheap Screens (s2-intake) | 15 ms | All RFQs (100%) | Monotonic delta t_screened - t_ws_recv on a 5,000-RFQ / 14s burst replay: p95 ≤15 ms, p99 ≤50 ms, 0 WS heartbeat drops.
2. Rust Priority Queue Wait (s2-intake) | 350 ms | Surviving RFQs (~5%) | t_dispatched - t_screened for fresh live RFQs injected during a 3,000-RFQ connect burst: p95 ≤350 ms, hard eviction ceiling 1,000 ms.
3. UDS IPC + Worker Handoff (work.sock -> worker) | 25 ms | Surviving RFQs (~5%) | Shared CLOCK_MONOTONIC_RAW delta t_eval_start - t_dispatched across 1,000 dispatched RFQs: p95 ≤25 ms.
4. Fair-Value Lookup + Pricing + Caps/Guards (s2-core worker) | 850 ms | Surviving RFQs (~5%) | t_decided - t_eval_start split by abstained vs. quote-eligible: p95 ≤850 ms, with bestbook_lookup_ms separately verified ≤10 ms p95 (zero inline disk/tail stalls).
5. Rate Broker + Kalshi POST /quotes + Booking (s2-core + broker) | 600 ms | Quote-eligible (~0.5%) | t_broker_ack - t_broker_req ≤120 ms p95 and t_send_ack - t_decided ≤600 ms p95; 100% of sends verified in broker attribution log.
6. Async Journal Enqueue (s2-core writer) | 10 ms | All decided RFQs | t_journal_enqueued - t_decided ≤10 ms p95; full 3,000-RFQ burst drains to disk in ≤5 s with 0 lost rows.
7. OS / Shared-VM Scheduling Headroom | 150 ms | End-to-end margin | End-to-end t_send_ack - t_ws_recv ≤2,000 ms p95 (and t_decided - t_ws_recv ≤1,250 ms p95 for priced abstentions).
Total (Full Quote-Send Path) | 2,000 ms | — | Measured end-to-end across connect-burst replay and 2h live shadow.

Side-Channel SLA (Confirm Fast-Lane): quote_accepted over lifecycle.sock (≤5 ms) + pre-confirm sanity check (≤50 ms) + broker-prioritized confirm permit (≤100 ms) + Kalshi PUT /confirm (≤400 ms) = ≤600 ms p95 (5x inside Kalshi's 3-second combo confirm timer).

Escalation check on Stage 4: If Step 0 profiling reveals that pure CPU pricing alone (after removing inline BestBook I/O and redundant REST metadata calls) exceeds 850 ms p95, extract only the numeric copula kernel into a small PyO3 Rust extension called by Python rather than porting the full pricer.

4. Cutover, Parity Proof & Rollback

Phase A — Offline Replay & Decision Parity

Deterministic Parity Harness: Replay the Dec 26–30 recorded bursts (including today's 14s connect burst and 573-RFQ window) under a frozen virtual clock through both (a) the reference Python path (with identical freshness cutoff and cheap-screen waterfall) and (b) s2-intake + s2-core --dry-run.

Pass bar: 100.0% ID-for-ID match on observed counts, primary rejection/abstention reason codes, quoted prices/sizes, and exact rollup output of the Jan 3 / Jan 20 journal reader scripts (0 diffs).

Wall-Clock Burst Stress Replay: Replay a 3,000–5,000 RFQ connect burst in 14 seconds while simultaneously injecting synthetic live RFQs (created_ts = now) at 5 RFQs/sec throughout seconds 0–20.

Pass bar: Injected live RFQs hit receipt-to-decision p95 ≤1,250 ms (and receipt-to-dry-send p95 ≤2,000 ms), 0 dropped journal rows, and s2-intake RSS ≤128 MB.

Phase B — Live Shadow Proof (Zero Live Sends)

Run s2-intake + s2-core --shadow live for at least 2 hours spanning one active pre-game window and one forced WS reconnect burst:

Pass bar: Steady-state receipt-to-decision p95 ≤1,250 ms (including during the forced reconnect burst), 0 schema warnings from the Jan 3 / Jan 20 readers, 100% broker attribution on WS connects, and 0 unhandled exceptions.

Phase C — One-Restart Live Cutover & Instant Rollback (Owner's Call)

Switch mechanism: Single config toggle S2_INTAKE_MODE=rust_uds (new) vs. S2_INTAKE_MODE=python_direct (existing Python fallback), managed under one systemd target (s2-maker) so s2-intake and s2-core start/stop atomically.

Startup hydration invariant: On restart, s2-core hydrates live open quotes and unsettled positions from Kalshi via the rate broker before issuing its first work.sock credits to s2-intake. This guarantees zero double-quoting and preserves the $5 canary bound across restarts.

Cutover: Flip S2_INTAKE_MODE=rust_uds -> run one systemctl restart s2-maker (~5–10s downtime) -> verify connect burst clears in <15s and fresh flow decides in ≤2.0 s p95 -> monitor for the first venue-confirmed canary send.

Rollback (< 10s, zero data loss): Trigger immediately on any journal parser error, broker-attribution miss, s2-intake crash loop (>2 restarts/5m), sustained p95 > 2.0s for 5m, or any missed 3s confirm. Flip S2_INTAKE_MODE=python_direct -> one systemctl restart s2-maker. Because journal schema, broker protocol, and the Python fallback are unchanged, rollback leaves zero corrupt state.

5. What NOT to Build

Do NOT port the pricing engine, Gaussian copula, or terms/caps/guards to Rust. At ~6 quote decisions/day and ~600–750 ms Python pricing, a full Rust pricer risks floating-point/parity drift under frozen terms for zero relief on the actual 1,042s queueing bottleneck.

Do NOT rewrite the Python rate broker in Rust. Broker RTT is already 89–91 ms, and Basic-tier venue rate limits—not IPC overhead—govern throughput; rewriting an estate-wide service adds cross-lane risk to save ~50 ms on a handful of daily sends.

Do NOT move canonical journal serialization into Rust (no dual-writer journal). Re-implementing Python's exact JSON/accounting serializer in Rust recreates the py_dumps parity tax already paid on the BestBook witness right before the Jan 3 and Jan 20 reads.

Do NOT build shared-memory ring buffers (mmap/Aeron/ZeroMQ) or gRPC/Protobuf. Length-prefixed NDJSON over local UDS handles >50,000 msgs/sec at <0.2 ms latency—200x above S2's connect-burst peak—and stays trivially inspectable.

Do NOT add a second BestBook tape parser inside s2-intake. Keep BestBook parsing in s2-core's async snapshot updater; if UNMAPPED_ALL_LEGS filtering moves to s2-intake later, push only a flat mapped-ticker set over UDS rather than duplicating tape ingestion.

Do NOT build speculative pre-pricing, quote-replace loops, or multi-host scaling. One host with s2-intake + 2–3 Python workers has >10x headroom over peak Sunday NFL volumes at the $5 canary cap.

6. Buildable Steps in Order

Step | Action | Settling Measurement
Step 0: Decompose the 1s Quote Cost & 2/s Serial Rate | Instrument today's Python runner on a 10-minute replay of Dec 30 data to split wall/CPU time across: (a) WS parse, (b) BestBook lookup/tailing, (c) market-metadata/broker calls per RFQ, (d) pure pricing math, (e) send, and (f) journal write. | Timing table accounting for ≥95% of per-RFQ wall time; confirms whether pure pricing alone is ≤850 ms p95 (confirming Python pricer stays) or requires a targeted PyO3 math kernel.
Step 1: Decouple s2-core Internals (Zero Behavior Change) | Inside Python: (a) move BestBook tailing to a background thread swapping an immutable in-memory snapshot; (b) cache static market metadata (eliminating redundant broker lookups); (c) move journal writes to a single-writer background thread with batched flushing; (d) add the P0 booking guards (pending_reconcile on ambiguous POST errors, rfq_id-keyed reservation promotion on early quote_accepted, startup hydration); (e) wire min(3, vcpu_count) worker processes with OMP/OPENBLAS/MKL_NUM_THREADS=1. | Unit + replay suite passes with 100% decision/journal parity; bestbook_lookup_ms p95 ≤10 ms; t_journal_enqueued p95 ≤10 ms; synthetic early-quote_accepted and HTTP-504 tests pass with 0 cap leaks.
Step 2: Build Rust s2-intake (WS + Queue + 3-Lane UDS) | Build s2-intake in Rust (tokio, tokio-tungstenite, serde): broker-permitted WS connect over the rate-broker UDS, typed frame parser, connect-snapshot quarantine, dual-timestamp stale_at_intake drop, 100k claim-once dedup, rfq_deleted O(1) eviction, bounded 512-item newest-first BTreeMap, frozen top-of-waterfall stateless screens, and 3-lane UDS (lifecycle.sock, credit-based work.sock, batched drops.sock). | Standalone replay of a 5,000-RFQ / 14s burst achieves Stage 1 p95 ≤15 ms, RSS ≤128 MB, 0 dropped accounting envelopes, and 100% broker-permit attribution on connects/reconnects.
Step 3: Wire S2_INTAKE_MODE Adapter in s2-core | Add the rust_uds intake client alongside the untouched python_direct fallback behind S2_INTAKE_MODE, connecting lifecycle.sock to the asyncio confirm fast-lane, work.sock credits to the pricing worker pool, and drops.sock to the canonical journal writer. | End-to-end deterministic replay of Dec 26–30 bursts produces 0 diffs against the reference Python path on observed counts, rejection reasons, quote prices/sizes, and Jan 3 / Jan 20 reader outputs.
Step 4: Wall-Clock Burst Stress & Live Shadow | Run wall-clock burst replay (3,000-RFQ connect burst + 5 live RFQs/sec), then run s2-intake + s2-core --shadow live for ≥2 h including one forced reconnect burst. | All 7 stage budgets in Section 3 pass simultaneously; live RFQs during reconnect burst decide in ≤1,250 ms p95 (dry-send ≤2,000 ms p95); confirm fast-lane simulates ≤600 ms p95; 0 journal schema warnings.
Step 5: One-Restart Live Cutover (Owner's Call) | Flip S2_INTAKE_MODE=rust_uds with the frozen $5 canary bound and execute one systemctl restart s2-maker; observe connect-burst drain and first live quote attempts. | Connect burst clears in <15s; steady-state receipt-to-decision p95 ≤2.0 s; rfq_closed rejects caused by >10s intake lag drop to 0; first venue-confirmed canary send lands cleanly with 100% broker attribution and clean Jan 3 pulse-check journal read.
