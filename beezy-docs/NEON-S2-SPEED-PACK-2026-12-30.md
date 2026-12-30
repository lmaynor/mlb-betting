# Consult pack: S2 RFQ decision path, pure speed redesign
For: Neon (Gemini web UI, NotebookLM "Beezy.FYI" notebook)
Date: Dec 30, 2026. Asked by Luc: "Ask Neon to help write better code. That's where rust may be best" / "We need pure speed".

## Situation (measured today, not estimated)
- S2 is a live Kalshi RFQ maker (frozen terms; $5 canary bound until one venue-confirmed send). On websocket connect, the venue delivers thousands of already-open RFQs in about 14 seconds. The Python runner prices them serially, first-in-first-out, at about 2 per second. Median wait from receipt to first decision in today's window: 1,042 seconds (17.4 minutes); 541 of 573 recorded RFQs waited over 5 minutes. RFQ lifetimes are tens of seconds. Result: all 3 sends today were rejected rfq_closed; across Dec 26-30, all 30 quote decisions were made at RFQ ages of 259 to 18,022 seconds and none produced a venue-confirmed send.
- Stage costs per quote: pricing + broker + send about 1 second total; broker round trip 89-91 ms; the BestBook tape (via the Rust follower) is about 1.5 seconds old at the head. The bottleneck is intake queueing and serial decision, not I/O.
- A Python fix is in flight today: drop RFQs older than a freshness bound at decision time (journaled stale_at_intake), cheap screens before expensive pricing, added concurrency. Expected to stop the worst waste; not expected to reach near-instant under burst load.
- Existing Rust precedent in the estate: the BestBook witness follower is Rust; a measured hill-climb took it from 1.7x to 3.3-5x stream rate with byte-identical output. Standing doctrine: Rust for hot paths, Python fallback, cutovers are Luc's call.
- The rate broker is a separate Python service on a unix socket and is the estate-wide Kalshi rate control (measured Basic tier); every Kalshi request must stay broker-attributed. The journal's accounting semantics feed dated reads (Jan 3 pulse check, Jan 20 read) and must not change.

## Question
Design the pure-speed S2 decision path. Target: an RFQ arriving in steady state is decided (priced or abstained) within 2 seconds of receipt at p95, including during a connect burst of several thousand RFQs, without changing pricing logic, terms, caps, guards, or journal accounting semantics.

Please rule on:
1. Language and process split: which stages move to Rust (websocket intake, queue, fair-value evaluation, send path, journaling), which stay Python, and how they connect. The design must keep every Kalshi request broker-attributed.
2. Queue discipline: drop policy, ordering, and backpressure under burst; how the connect-burst backlog is handled so fresh flow is never stuck behind it.
3. A per-stage latency budget that sums to the 2 second p95 target, with the measurement that proves each stage meets it.
4. Cutover: how to build and prove the new path (shadow replay against journaled bursts, decision parity checks) and switch the live arm with one restart, with rollback.
5. What NOT to build: anything in this design that is gold-plating for current RFQ volumes.

Output: a ruling with buildable steps in order, each with its settling measurement. Disagreements with the in-flight Python fix's shape are welcome and will be flagged, not averaged.
