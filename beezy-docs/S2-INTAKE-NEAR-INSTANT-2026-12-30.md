# S2 intake near-instant fix — Dec 30, 2026 (OPS-226)

**Outcome: S2's intake now drops dead RFQs on the venue's clock, at the
door, and decides fresh ones first. Two versions shipped today. V1 (receipt-
age shed, 30 s) went live at 21:24Z and shed 168,663 stale RFQs in its first
31 minutes, every one funnel-recorded. Neon's pure-speed ruling then landed
(21:43Z) and corrected the design: freshness must be measured on venue age
(now − the RFQ's created_ts), dropped at intake rather than at decision
time, with newest-first ordering and rfq_deleted eviction. V2 implements
exactly that stopgap scope and went live at 22:04Z, again under the $5
canary bound (journal-verified after each restart: `s2_canary_cap_applied`
per_quote_cap 5.0 over the standing 25.0; kill latch clear; shard-1 cash
$300.0000 from the runner's own balance poll). In v2's first 30 minutes:
19,268 stale drops (every one on the venue clock), 1,099 rfq_deleted
evictions, decided receipt-to-decision median 1.6 s, and no quote sent —
the flow that survived the screens abstained on price, so the canary is
still unsettled.**

Authority: Luc's direction, Dec 30, 2026, 3:08 PM CT ("I think we need near
instant right") and 3:42 PM CT ("We need pure speed"), a freeze exception
for this fix in the same class as the kill-site removal. No term, cap,
stop, or pricing logic changed. Evaluation stayed serial throughout: no
thread pool, no worker processes (Neon section 1 disagreement, accepted).

## What was wrong

Receipt-to-decision latency was almost all intake queue wait. On connect
(and on every reconnect) the venue dumps the whole open RFQ book; the runner
decided items one at a time at ~0.77 s median service, in queue order, with
no RFQ-age limit. This morning's burst: median wait 1,505 s (funnel cohort),
all 3 sends rejected rfq_closed, and every S2 quote decision on record
(Dec 26-30) was made on an RFQ 259 s to 5 hours old. Pricing, the broker,
and the send path together cost ~1 s and were never the problem (timeline
report S2-FIRST-SENDS-TIMELINE-2026-12-30.md).

## V1 — receipt-age shed (commit da15233, live 21:24:54Z–22:04Z)

- DeadlineEventQueue gained an opt-in 30 s freshness shed at pop time
  (default off; control and S1 untouched), drop accounting to the funnel as
  STALE_AT_INTAKE with ages, and a decided pre-check (an rfq_created whose
  journal decision already exists returns it in ~8 ms instead of re-running
  the ~0.77 s path).
- Replay on the journaled burst (541 funnel rows, 20:02:25.4–20:02:39.0Z;
  the timeline report counted 573 by its own extraction): old intake decided
  0 of 541 within 30 s of receipt; simulated v1 decided 55 (quote 1 at
  2.75 s instead of 40.6 s) and shed 486.
- Live: 11 drain batches shed **168,663** RFQs in 31 minutes (reconnect
  dumps of ~20k each kept arriving; ws_connects reached 44), all
  funnel-recorded. 2,714 journal decisions, all abstains, 0 sends, 0 kills.
  Sampled decided rows still showed median receipt-to-decision 27.4 s
  (p95 32.0 s): the decider kept chewing the head of each new dump while
  sheds only happened at pop. Better than 1,505 s by 55x, not near-instant.
  That gap is precisely what Neon flagged an hour later.

## V2 — the Neon stopgap (commit 839fb09, live 22:04:25Z)

Stacked on da15233, pushed via the Git Data API with exact-SHA verification
(remote tip, tree, and parent all match local). Full suite, run
independently by the parent: **570 passed** (562 at v1 + 8 net new/updated),
0 failed. Code by agy from written briefs; both diffs reviewed line by line.

1. **Venue-age freshness, bound 15 s** (Neon's suggested value; the v1 30 s
   receipt bound was never preregistered, so the bound was still open).
   `created_ts` is parsed from the venue message (ISO-8601 or epoch;
   Kalshi's RFQ object carries it). Drop rule: venue_age > 15 s at intake
   -> dropped before enqueue; re-checked at pop with queue_wait journaled
   separately. If a message ever lacks created_ts, the check falls back to
   receipt age and the record is flagged basis="receipt_fallback"
   (disclosed deviation: Neon's design assumes created_ts is always
   present; production messages carry it, and a silent no-check fallback
   would be worse).
2. **Drop at intake, not decision time**: the drop happens inside
   put_rfq on the WS thread, so a stale connect snapshot never allocates a
   queue slot or a decision. The pop re-check remains as a backstop for
   items admitted just under the bound (same venue-age basis).
3. **Newest-first ordering** for klass==0 RFQs when the bound is active
   (heap key = −receipt_ts). klass==1 game-window ordering and lifecycle
   priority are unchanged; with the bound off (other arms) ordering is
   byte-for-byte legacy.
4. **rfq_deleted eviction**: the prefilter tombstones the rfq_id in the
   queue the moment an rfq_deleted frame arrives (before the known-RFQ
   check, so still-queued RFQs are covered, not just handled ones). Queued
   items are evicted at pop and late re-deliveries are dropped at intake,
   both journaled as RFQ_DELETED_EVICTED with queue_wait.
5. **Accounting**: every drop writes a funnel row carrying venue_age_s,
   queue_wait_s, created_ts, drop_stage (intake|queue), and basis in its
   eligibility entry; decision_latency_ms on drop rows is our hold time
   (queue_wait), not the venue age. One log event per reason per drain.

### Replay proof for v2

The journal never recorded created_ts before today, so the burst cohort's
venue ages at receipt are unknowable after the fact. The v2 replay
(~/workspace/beezy/s2-intake-replay-v2.py) therefore sweeps the unknown
offset a = venue age at receipt over the same 541-row cohort with measured
service times, through a faithful model of the shipped intake:

| a (venue age at receipt) | intake drops | pop sheds | decided | venue age at decision | burst drain |
|---|---|---|---|---|---|
| 0 s (all brand-new) | 0 | 511 | 30 | med 2.1 s, max 15.6 s | 28.9 s |
| 5 s | 0 | 516 | 25 | med 6.4 s, max 15.8 s | 24.1 s |
| 10 s | 0 | 520 | 21 | med 11.1 s, max 16.9 s | 20.4 s |
| 60 s | 541 | 0 | 0 | — | 0 s |
| 600 s (stale snapshot) | 541 | 0 | 0 | — | 0 s |

Read: in the worst case (a full burst of brand-new RFQs) v2 decides fewer
RFQs than v1's simulation (30 vs 55) because the bound is tighter and
newest-first spends service on the freshest — and every one of those
decisions lands inside the RFQ's plausible life, with the whole burst
resolved in under 30 s instead of ~45 minutes. A genuinely stale snapshot
costs zero service and zero queue time. After any burst, fresh flow faces
an empty queue and decides in ~service time (median 0.75 s).

### How the shipped shape maps to Neon's ruling

- Kept, as Neon endorsed: cheap screens before expensive pricing (the v1
  decided pre-check) and the stale_at_intake journal reason code.
- Adopted in full: dual-timestamp venue-age drop, drop at intake,
  newest-first ordering, rfq_deleted eviction, serial evaluation, no
  thread pool. The Rust split (s2-intake + 3-lane UDS) is Neon's Phase
  design, not today's stopgap; nothing built today blocks it, and the
  queue's drop-record shape already carries the fields drops.sock would
  need (rfq_id, receipt_ts, created_ts, reason).
- P0 booking guard (a), ambiguous POST: already implemented in the frozen
  engine and NOT re-touched. A generic transport failure on POST /quotes
  leaves the quote Q_SEND_UNCERTAIN, fully reserved, sends paused, and
  release requires the Step F reconcile to prove venue absence across
  >=2 clean REST rounds spanning >=120 s (SEND_UNCERTAIN_ABSENT_ROUNDS /
  SEND_UNCERTAIN_GRACE_S in s2_engine.py). Terminal venue answers
  (409 rfq_closed, 429, final rejections) are classified separately and
  are not ambiguous. No phantom-release path exists in the serial code.
- P0 booking guard (b), rfq_id-keyed idempotent promotion: NOT implemented,
  flagged rather than silently skipped. Reason: the race it guards
  (quote_accepted arriving before the POST returns 201) is unreachable
  under serial evaluation — the send and its mark_sent complete inside
  the same main-loop handling before any queued quote_accepted is
  handled, quotes are persisted with their rfq_id before the send, and
  the Step D/F reconciles promote INTENT/SEND_UNCERTAIN rows from venue
  records. It becomes a hard precondition the moment any worker-process
  evaluation is built (Neon Step 1e), and is recorded here as owed for
  that step, not for this one.
- One disagreement, stated plainly: Neon says drop at intake INSTEAD of
  decision time; v2 drops at intake AND keeps a pop-time re-check on the
  same venue-age bound. An RFQ admitted at venue age 14.9 s can still be
  dead by the time a busy loop pops it; the re-check is the only thing
  that stops that send. It cannot drop anything Neon's design would have
  kept alive at decision, because it applies the identical bound on the
  identical clock.

## Deploys

Two restarts, each following the re-arm procedure. Before the v1 restart
the Kalshi rate broker was found DOWN (its systemd unit had been wiped by
a runtime replacement — the known /etc loss) and was restored through its
own `service_guard.py --ensure` (unit reinstalled, service active, socket
live 21:23:13Z); the v1 run's spend journal confirms broker-attributed
reads under consumer ops226_s2 afterward. Both restarts: broker socket
confirmed in the runner unit, kill latch clear (0 kill events across both
windows), shard-1 cash $300.0000 from the runner's own `s2_shard_balance`
polls, canary marker untouched and the $5 bound journaled in force in each
new run, fills 0 throughout. No rollback was needed at either step.

## Live observation, v2 (30+ minutes from the 22:04:25Z arm)

Window: arm 22:04:25Z, measured to 22:35:24Z (status RUNNING, armed,
killed=false, ws_connects 24). All numbers from the funnel, journal, and
runner log of the v2 run:

- **Stale drops: 19,268**, all funnel-recorded, every one on basis
  venue_created_ts (zero receipt-fallback in production — venue messages
  carry created_ts as documented). 9,756 dropped at intake, 9,512 at the
  pop re-check. Venue ages at drop: median 22.0 s, p95 66.3 s, max 279 s.
  Queue wait on drops: median 0.0 s (the intake half never waited), p95
  23.9 s (the pop-recheck half waited behind the startup burst's head).
- **Evictions: 1,099** RFQ_DELETED_EVICTED, all caught at pop from
  rfq_deleted tombstones (venue ages 15.7–39.0 s).
- **Decided: 348 journal decisions, all ABSTAIN; 0 QUOTE decisions, 0
  sends, 0 venue responses, 0 kills.** No quote reached an open RFQ in
  this window because nothing that survived the screens priced to a
  quote — the canary remains unsettled and the $5 bound remains in force
  (marker present at window end).
- **Fresh receipt-to-decision latency** (71 recorded decided rows —
  retention-protected plus the 1% audit sample; the journal's 348
  decisions are the full count): **median 1.585 s, p95 9.949 s, max
  23.4 s; 50 of 71 within 2 s, 65 of 71 within 5 s.** Against the old
  intake's 1,505 s median and v1's 27.4 s median / 32.0 s p95, that is
  the near-instant behavior for the typical fresh RFQ. Stated plainly:
  the ~2 s p95 goal is met at the median but not yet at p95 in a window
  dominated by the startup connect burst plus 24 reconnect dumps — the
  p95 tail is serial service time (~0.75 s times queue position among
  admitted fresh items), which is exactly the remaining gap Neon's Rust
  front-end / worker-process design (Steps 1–5 of the ruling) is meant
  to close. Nothing in v2 blocks that path.
- Spend journal: 15 entries since the arm, all broker-attributed reads
  under consumer ops226_s2. skipped_already_decided stayed 0 — reconnect
  re-deliveries are now caught earlier by the stale and eviction paths;
  the pre-check remains as backstop.

## What did not change

Frozen terms, caps, stops, bands, pricing logic, decide logic, fee code,
the canary rule, and the Jan 3 / Jan 17 / Jan 20 gates all stand. The
control arm and S1 were not touched (every v2 behavior is gated on the
freshness bound being set, which only S2 sets; the one shared-code change,
the prefilter's put helper, delegates to the legacy put for S1's queue
subclass, preserving its behavior exactly — covered by the full suite).
Money state is unchanged: realized $2.20 all-time, automated $0, fills 0.
