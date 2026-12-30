# Neon consult cover: S2 pure-speed decision path

- Date: Dec 30, 2026.
- Luc's ask, verbatim: "Ask Neon to help write better code. That's where rust may be best" / "We need pure speed".
- Route: Gemini web UI, NotebookLM "Beezy.FYI" notebook. Selector verified on Neon High with thinking High immediately before the final send. Run 21:43-21:47Z, Dec 30, 2026.
- Pack: ~/workspace/beezy/NEON-S2-SPEED-PACK-2026-12-30.md
- Ruling, saved verbatim: ~/workspace/beezy/argon-rulings/2026-12-30-s2-pure-speed-NEON-RULING.md

## The ruling in one paragraph

Split S2 into a thin Rust front-end (s2-intake) owning websocket intake, connect-burst quarantine, newest-first queueing, rfq_deleted tombstoning, and the frozen top-of-waterfall stateless screens, coupled over a 3-lane Unix domain socket (lifecycle, credit-pulled work, batched drops) with credit-based backpressure to the existing Python runner (s2-core), which keeps fair-value pricing in 2 to 3 worker processes, Kalshi sends through the unchanged Python rate broker, and single-writer canonical journaling. Per-stage p95 budgets sum to the 2 second receipt-to-decision target (15 ms intake, 350 ms queue wait, 25 ms IPC, 850 ms pricing, 600 ms broker and send, 10 ms journal enqueue, 150 ms headroom). Build order: Step 0 profile the current 1 second quote cost, Step 1 decouple s2-core internals with zero behavior change, Step 2 build s2-intake, Step 3 wire the S2_INTAKE_MODE adapter, Step 4 burst stress plus a 2 hour live shadow, Step 5 a one-restart live cutover that stays Luc's call, with a sub-10-second rollback to the Python path. No pricing logic, terms, caps, guards, or journal accounting semantics change.

## Four disagreements with the in-flight Python fix (Neon's, flagged not averaged)

1. Drop timing and age basis: dropping stale RFQs at decision time still leaves fresh flow queued behind thousands of burst parses and journal writes, and a freshness check on receipt age (now minus receipt_ts) instead of venue age (now minus created_ts) makes a 2-hour-old connect-snapshot RFQ look brand new. Drops belong at intake, on venue age.
2. Thread-pool concurrency in Python: worker threads around CPU-bound pricing invite GIL convoying and starve the heartbeat and the 3 second confirm. If Python prices concurrently at all, it should be min(3, vcpu_count) worker processes with OMP, OPENBLAS, and MKL thread counts pinned to 1.
3. Concurrency shipped without the atomic booking fixes is unsafe on live money (the two P0 findings below).
4. Scope of the stopgap: if the Python fix ships today to stop the bleeding before Jan 3, scope it strictly to dual-timestamp stale_at_intake, newest-first ordering, rfq_deleted eviction, and cheap screens first, with evaluation serial (or 2-process with the P0 fixes), rather than building a multi-threaded Python engine that s2-intake supersedes.

Kept from the in-flight fix: cheap screens before expensive pricing, and the stale_at_intake journal reason code. Both transfer into the ruled design.

## Two P0 booking-race findings (live money, from the ruling)

1. Releasing the $5 canary reservation on an ambiguous POST outcome (HTTP timeout or 5xx) can leave a phantom live quote at the venue and breach the cap. Reservations must sit in pending_reconcile until REST confirms the quote does not exist.
2. A quote_accepted frame arriving on the websocket before POST /quotes returns HTTP 201 can cause a missed 3 second confirm or double-counted exposure. Reservations must be keyed by rfq_id with idempotent lifecycle promotion.

Both fixes are folded into build Step 1 (decouple s2-core internals), ahead of any concurrency increase.

## What this note is

This cover is the filing record only. The ruling text governs and is preserved verbatim at the path above. The Step 5 cutover remains Luc's call; nothing in this filing authorizes it.
