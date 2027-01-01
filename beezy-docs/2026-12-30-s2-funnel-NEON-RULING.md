# Neon ruling: S2 funnel, what stands between here and a first landed quote
# Consult run Dec 30, 2026, 11:08-11:12 PM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: Neon selected as the highest tier offered; Thinking Level High selected.
# Conversation: https://gemini.google.com/app/1a88783497bc96f5 , titled "S2 Funnel Ruling".
# Pack: ~/workspace/beezy/NEON-S2-FUNNEL-PACK-2026-12-30.md
# Evidence: ~/workspace/beezy/S2-FUNNEL-SINCE-REARM-2026-12-30.md
# SAVED VERBATIM BELOW.

Ruling: Hold T_fresh = 15s, anchors, split policy, and caps unchanged. Do not relax T_fresh to chase Window B's aged flow—every send from that flow died HTTP 409 rfq_closed because it was already minutes old. The pack's premise ("fair value vs. T_fresh") is confounded by a late-night slate mismatch, an unreconciled 738-row accounting break between funnel and journal, and serial queue starvation that evicted 2,798 fresh RFQs before decision. Named next change (strictly inside frozen terms): after a 15-minute offline check ruling out a BestBook/mapping regression in Window A, ship Intake Fast-Screen Hoisting + Dedup-Before-Freshness + 1:1 Canonical Funnel Accounting so unpriceable and over-cap RFQs abstain in <1 ms instead of clogging the 1.6s serial worker behind a 77% pre-decision eviction rate. Keep Jan 3 as the post-canary landed-quotes/day pulse check, but insert a 24-hour Active-Slate Plumbing & Canary Gate (read Jan 2 at 06:00Z) so we do not burn three holiday slates waiting on an unsettled $5 canary.

Evidence Audit: What I Do Not Trust in This Pack

Five defects in the pack prevent taking the headline numbers at face value:

Broken conservation of mass (+738 unreconciled rows): Window A reports 78,601 received, 75,711 shed (>15s), 2,798 evicted deleted, and 830 decided. Those three outcomes sum to 79,339—exceeding 78,601 by 738. Meanwhile, 75,711 + 2,798 + 92 = 78,601 exactly, matching the caveat's 92 funnel-recorded decisions. That means 78,601 is only the count of written funnel rows, while 88.9% (738 of 830) of journal-decided RFQs either bypassed the funnel (e.g., an uninstrumented REST poll path), failed to write funnel rows, or were double-counted into sheds/evictions. Until received_unique == shed + evicted + decided reconciles 1:1 on rfq_id, the 96.3% shed rate and 3.6% deletion rate are not valid population shares.

Unexplained 96.3% venue_age > 15s shed rate over 2.6 steady-state hours: Newly created WebSocket RFQs arrive at ~0.5–2s age, not >15s. Shedding 75,711 RFQs (~29,120/hr) as >15s across 2.6 hours means one of three very different things is happening, and the pack cannot distinguish them: (a) duplicate re-counting of standing open RFQs (which remain open up to ~3 hours on Kalshi) from a periodic REST poll or frequent WS reconnects hitting the freshness check before rfq_id deduplication; (b) self-inflicted intake lag or host clock skew, where serial Python work leaves fresh frames unread in the socket buffer past 15s; or (c) genuine upstream delivery delay. Reporting median receipt-to-decision (~1.6s) without created_ts-to-receipt, created_ts-to-decision, or p95 hides buffer lag completely.

Severe slate / time-of-day confound between Windows B and A: Window B (Dec 30, 20:01Z–00:30Z = 3:01 PM–7:30 PM ET) covered 4.5 hours of prime pre-game slate before Wednesday night tipoffs. Window A (Dec 31, 02:28:38Z–~05:05Z = 9:28 PM–12:05 AM ET) covered 2.6 hours of late-night / in-play / overnight flow, when East and Central games are already live or finished and next-day exact prop books are thin or unposted. Comparing candidate formation across those two windows without stratifying by sport, pre-game vs. in-play, and game-leg vs. prop-leg mix confounds T_fresh with the overnight slate.

The 72.8% coverage vs. 0-candidate contradiction (and unstated gate order): Consensus coverage barely moved from Window B (76.7%) to Window A (72.8%, −3.9 pp), yet no fair value jumped +16.6 pp (66.5% -> 83.1%) and candidate pricing collapsed from 4.72% (374 / 7,927) to 0.00% (0 / 830) (expected 39.2 candidates at Window B's rate; p < 10^-16 if stationary). The pack neither defines whether 72.8% is leg-level or combo-level coverage nor states gate precedence. If cheap screens (timing abstain 43, quantity out of range 41, same-game 38, leg build failed 5) run before fair value, then 690 of 690 (100.0%) of screen-passing RFQs failed no fair value—which points to either a live BestBook/mapping regression in the fixed build or an overnight slate completely devoid of fully-anchored combos.

Conflating "zero priced" with "zero candidates" under the $5 canary cap: In Window B, 98.7% of candidates died before pricing—210 of 374 (56.1%) stopped at the per-quote cap (the $5 canary bound on price-only full-RFQ quotes) and 159 (42.5%) out of band—leaving only 5 priced out of 7,927 decisions (0.063%). At that exact rate, 830 decisions expect only 0.52 priced quotes (P(0) = 59.2%). Zero priced quotes in 830 decisions is statistically unremarkable; zero candidate-pricing rows (0 vs. 39.2 expected) is the real alarm.

Q1. Binding Constraint & Reading of T_fresh = 15s

Binding constraint: Not T_fresh = 15s shedding minutes-old flow. The binding constraint on a first landed quote is a two-stage squeeze on fresh flow:

Stage 1 (Intake -> Candidate Pricing): Zero of 830 decisions reached candidate pricing in Window A—driven by an unseparated mix of (a) serial-queue eviction of 2,798 fresh RFQs (77.1% of the 3,628 fresh survivors, assuming journal-decided rows are distinct from evicted rows) while the 1.6s serial worker churned through unpriceable flow, (b) late-night slate sparsity, and (c) an unruled-out fair-value/BestBook regression on the fixed build.

Stage 2 (Candidate Pricing -> First Landed Send): Once active-slate candidate flow resumes, the frozen $5 canary cap eliminates over half of candidates (210/374 = 56.1% in Window B) until a single ≤$5, in-band quote lands and unlocks the $25 per-quote bound. That makes sub-second survival of the rare ≤$5 fresh candidate non-negotiable.

How I read my own T_fresh = 15s against this evidence:
My Dec 30 T_fresh = 15s ruling stands provisionally, not unconditionally.

Why it does not reopen for minutes-old flow: Window B's 5 priced sends (and all 30 Dec 26–30 quote decisions at ages of 259–18,022s) proved that minutes-old RFQs return 409 rfq_closed. Widening T_fresh to recover Window B's aged flow just re-manufactures 409s and re-clogs serial evaluation.

Where T_fresh = 15s was only half-implemented: My Dec 30 ruling specified T_fresh = 15s paired with (1) server-timestamp clock-offset calibration, (2) 100k claim-once deduplication before the freshness check, and (3) non-blocking Rust intake so live RFQs never age inside an unread socket buffer. The stopgap kept serial Python evaluation and shed 96.3% of frames. Until we see the venue_age_at_recv histogram of unique steady-state arrivals with verified clock offset, we do not know whether T_fresh = 15s is cutting off genuine 15–45s executable flow (note our Nov 29 tape showed median combo time-to-trade of 131s and median rest of 109s before venue-gone, though Nov 26 live submits at 19.8s already hit rfq_closed) or simply shedding duplicate polls and socket-buffered frames.

Trigger to amend T_fresh: Hold at 15s now. Only if the post-dedup, clock-calibrated audit shows that >20% of unique, newly-created RFQs arrive cleanly in the 15s–45s age band, pass fair value, and remain un-deleted at the venue does T_fresh earn a bounded amendment (to 30s–45s, never minutes).

Q2. The Named Change, Expected Funnel Effect & Settling Measurement

P0 Prerequisite (15-Minute Read-Only Check Before Touching Code)

Before deploying the change below, run two read-only queries against Window A's journal and raw intake logs:

Fair-value liveness check: Inspect a 50-row sample of Window A's 690 no fair value rows (plus gate execution order) to confirm whether misses were legitimately unposted/in-play late-night legs or a BestBook/anchor lookup bug in the fixed build. If a lookup bug exists, patch it first.

Shed decomposition: Deduplicate the 75,711 sheds by rfq_id and bucket unique sheds by venue_age_at_recv (15–30s, 30–60s, 60–300s, >300s) alongside host-vs-Kalshi clock offset.

Named Change (Strictly Inside Frozen Terms)

Intake Fast-Screen Hoisting + Dedup-Before-Freshness + 1:1 Canonical Funnel Accounting.

No anchors are relaxed, no caps or split-policy rules change, and no pricing math changes. Four concrete mechanical edits:

Dedup before freshness + full timestamping: Run the claim-once rfq_id filter before venue_age > 15s so REST re-polls and reconnect duplicates log as dup_ignored rather than stale_at_intake. Stamp created_ts, ws_recv_ts, eval_start_ts, and decided_ts (plus server-header clock offset) on every unique RFQ.

Single-writer 1:1 funnel/journal reconciliation: Emit funnel outcome records from the same canonical writer as the decision journal (eliminating the 92/830 under-recording gap) with an hourly conservation assertion received_unique == shed_stale + evicted_deleted + fast_abstained + decided.

Hoist zero-I/O exact-parity pre-screens ahead of the serial queue: Before enqueueing a fresh RFQ into the 1.6s serial worker, run an O(1) in-memory check (using the background-updated BestBook/consensus snapshot and cached market metadata—zero inline REST/broker calls) that immediately abstains and journals with canonical reason codes any RFQ guaranteed to fail under frozen terms:

Missing required leg anchor / no fair value (preserving exact-only prop policy and fuzzy game-leg policy identically) and book count;

quantity out of range and active per-quote cap ($5 canary while unsettled, automatically flipping to $25 upon the first venue-confirmed send);

Stateless same-game and timing abstain checks.

Decouple WS frame drain from serial pricing: Keep WebSocket reading and intake fast-screening non-blocking (separate task/thread or the planned s2-intake boundary) so surviving candidate-eligible RFQs never sit in an unread TCP buffer while the serial pricer finishes a prior quote.

Expected Funnel Effect (Evaluated on One Active Pre-Game Slate, ~20:00Z–01:00Z)

Because frozen terms forbid loosening anchors or caps, this change does not artificially inflate fair-value coverage; it stops unpriceable flow (~95–99% of intake) from starving and evicting the ~1–5% of fresh RFQs that can reach candidate pricing and survive the $5 canary.

Funnel Stage | Window A Observed (Late Night, 2.6h) | Expected Post-Change (Active Pre-Game Slate, ~4h) | Basis
Funnel-to-Journal Parity | 92 / 830 (11.1%); +738 mismatch | 100.0% (0 row delta) | Single-writer canonical emission
Shed at Intake (>15s) | 75,711 / 78,601 (96.3%, un-deduped) | <5–10% of steady-state unique arrivals (connect snapshot still 100% shed) | [Neon estimate — basis: removing duplicate open-book re-polls and non-blocking WS drain; if >20% persists, flags clock/venue lag]
Evicted Deleted Before Decision | 2,798 (~77% of fresh survivors) | <15% of screen-passing candidate-eligible RFQs (instant <500ms preview cancels still harmlessly fast-abstain/evict) | [Neon estimate — basis: >90% serial queue load removed by <1ms intake pre-screens]
Receipt-to-Decision Latency | ~1.6s median (p95 unreported) | ≤10 ms p95 on fast-abstained; ≤500 ms p95 on candidate-eligible RFQs; venue_age at submit ≤5s p95 | [Neon estimate — basis: eliminating inline I/O and head-of-line queue wait behind no fair value abstentions]
Decision Mix (no fair value) | 690 / 830 (83.1%) | ~60–70% of all unique fresh decisions on active pre-game slate (~75–85% overnight) | [Neon estimate — basis: Window B's 66.5% active-slate rate; frozen anchors unchanged]
Reached Candidate Pricing | 0 / 830 (0.0%) | ~3%–5% of unique fresh decisions (≥50–150 candidates per 4h pre-game slate) | [Neon estimate — basis: Window B's ≥4.7% candidate rate across 3–4× more un-evicted fresh decisions]
Priced -> Landed Sends | 0 priced / 0 sent | 1–3 priced sends pre-canary -> ≥1 venue-confirmed send settling the $5 canary; once lifted to $25, 10–30+ landed/day | [Neon estimate — basis: Window B's 1.3% priced-per-candidate pre-canary rate, plus unlocking the 56% cap-blocked pool once $5 -> $25 lifts; ~70–75% land rate at <5s submit age per Nov 29 24% venue-churn baseline]

Settling Measurement (Proves Whether the Change Worked)

Run across one complete active pre-game slate (at least 4 continuous hours spanning 20:00Z–01:00Z, Dec 31 or Jan 1) with deterministic replay parity verified beforehand (0 diffs on canonical reason codes and prices against the current engine on Window A/B journaled inputs):

Accounting & Plumbing Pass: 0 funnel-vs-journal discrepancy across 100% of unique RFQs; steady-state unique >15s shed rate <10%; evicted_deleted among screen-passing candidate-eligible RFQs <15%; candidate receipt-to-decision ≤500 ms p95 and venue_age at POST /quotes ≤5.0s p95.

Funnel Unblock Pass: ≥20 fresh RFQs reach candidate pricing on that active pre-game slate (refuting Window A's 0-candidate freeze).

Canary Clearance Pass: ≥1 venue-confirmed send lands (0 409 rfq_closed rejects with venue_age > 10s), settling the $5 canary and automatically restoring the frozen $25 per-quote bound.

Q3. Checkpoint Framing (Jan 3 Pulse Check vs. Earlier Gate)

Ruling: Do not abandon Jan 3, and do not wait for Jan 3. Split the read into two sequential checkpoints because bare "landed quotes/day on Jan 3" misframes an unsettled-$5-canary funnel with zero candidates and broken intake telemetry:

Checkpoint 1 — 24-Hour Active-Slate Plumbing & Canary Gate (Read Jan 2, 06:00Z / midnight CT, covering Dec 31 and Jan 1 pre-game slates):

Primary metrics: 100% funnel/journal reconciliation, steady-state unique >15s shed rate (<10%), candidate-eligible eviction rate (<15%), fresh candidate count (≥20/slate), and canary settled (≥1 venue-confirmed send).

Decision branches at Jan 2 06:00Z:

Plumbing metrics fail (e.g., >20% unique steady-state >15s sheds or BestBook regression): Fix immediately—do not run blind into Jan 3.

Plumbing passes and candidates ≥20, yet 0 quotes price because ~100% of in-band candidates exceed $5: Surface immediately as a canary-sizing deadlock (owner decision on whether to keep waiting for a ≤$5 fresh combo vs. raising only the unsettled canary bound inside the existing $25 cap)—not an anchor problem and not a T_fresh problem.

Canary clears (≥1 venue-confirmed send): The $25 per-quote bound activates automatically and starts the clean clock for Checkpoint 2.

Checkpoint 2 — Standing Jan 3 Pulse Check (Evaluated strictly on post-canary $25-cap active-slate hours):

Retains the standing ≥10 landed quotes/day bar (normalized to post-canary active-slate days so pre-canary $5 hours do not dilute the denominator), paired with 409 rfq_closed submit-reject rate <30% (consistent with Kalshi's ~24% natural cancel churn even at 1.4s submit age).

If post-canary landed quotes still run under 10/day with clean plumbing, the standing postmortem rule remains in full force: audit plumbing and leg-mapping coverage first—do not loosen anchors or pricing.
