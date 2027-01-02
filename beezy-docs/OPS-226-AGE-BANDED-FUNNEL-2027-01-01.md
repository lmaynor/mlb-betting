# OPS-226 Joined Age-Banded Funnel — Dec 31, 2026 and Jan 1, 2027 slates

Lane: the joined, age-banded funnel Astra named the highest-value remaining
measurement in ASTRA-20270101-remaining-bottlenecks.md (Q5). Built entirely
from existing records; no instrumentation was built or deployed in this lane.
Sources: consistent `.backup` snapshots of the live journal and funnel
stores taken 2027-01-02T02:39:51Z (retained in
~/workspace/beezy/age-funnel-state/, with the analysis scripts). All joins
are canonical on `rfq_id`; every miss is counted below, none dropped
silently.

Windows, matching the settling measurement's convention (claims keyed by
`claim_ts`): Dec 31 slate = 2026-12-31 20:00Z to 2027-01-01 01:00Z, Step 0
build, $5 canary throughout. Jan 1 slate = 2027-01-01 20:00Z to the
02:39:51Z snapshot, WS2 build; $5 canary until 01:03Z (Luc's 19:03 CT
Branch B tap), $25 single-send after. The canary lane's report
(OPS-226-CANARY-25-2027-01-01.md) had NOT landed when this ran; the canary
split below is read from the live journal (snapshot) plus the
`canary_25usd.active` marker and the canary25-watch log, which polled
quotes_sent=0, executions=0 all night.

Arrival age = (ws_recv_ts − created_ts) + clock_offset_s, the
production-recorded fields Step 1 used.

## Plain-language summary

On both slates, opportunities disappear overwhelmingly at one stage: the
intake shed, before any evaluation. Dec 31 lost 86.6% of its 90,859 claims
there; Jan 1 lost 93.1% of its 148,254. Almost nothing that arrived older
than 15 seconds was ever evaluated on either slate (Dec 31: 70 of 47,093;
Jan 1: 12 of 65,636), so the 25–45s band Astra asked about remains
directly unobserved: 15,442 arrivals on Dec 31 and 20,317 on Jan 1, zero
evaluations, zero pricings. Its value can only be estimated by transfer
(section 5).

The shed is not one mechanism. Roughly half of each slate arrived already
older than the 15s freshness bound (venue-side distribution lag: 51.8% of
Dec 31 claims, 44.3% of Jan 1 claims were over 15s old at the receive
stamp). Of the claims that arrived fresh, the intake queue itself ate
most of them: 26,447 fresh Dec 31 claims and 51,673 fresh Jan 1 claims
aged past the bound waiting to be screened. Restart churn stranded a
further 3,884 (Dec 31) and 22,943 (Jan 1) claims. WS2 fixed the tape
reader (reader lag max 0.0s across the whole Jan 1 slate); it did not
touch this queue, and the Jan 1 shed is worse than Dec 31's.

Of the claims that were evaluated, the dominant killer is missing fair
value: 86.9% of Dec 31 evaluations and 36.2% of Jan 1 evaluations ended
FV_MISSING, with Jan 1 adding NO_LIVE_TWO_SIDED (29.1%) and TAPE_SILENT
(10.6%, the restart-churn tape gaps). Pricing was reached by 86 claims on
Dec 31 and 362 on Jan 1. The $5 canary then stopped 65 of 66 quotable
Dec 31 candidates and all 144 quotable Jan 1 candidates. Dec 31's single
send was deleted by the read-back guard (the known breach) and Jan 1 sent
nothing at all, so fills are zero on both slates and the venue-response
stage has exactly one observation in two slates.

After the $25 canary armed at 01:03Z, the arm evaluated 2 claims in 97
minutes (39,057 claims arrived; 97.5% shed, 47% of them restart-stranded).
That segment is a restart artifact, not a $25 verdict: the funnel cannot
yet say what $25 does, because almost no flow reached a decision while
it was armed.

Burst shedding does lose useful candidates, on direct evidence: fresh
claims arriving in burst seconds (≥50 claims/s) were evaluated at 9.9%
(Dec 31) and 0.7% (Jan 1), against 30.5% and 15.1% outside bursts, and
~89% of all evictions on both slates landed in burst seconds. The
transfer estimate puts the useful-candidate content of burst-window shed
at roughly 40 pricing-reached on Dec 31 and roughly 1,600 on Jan 1
(estimate, method and caveats in section 5).

One earlier number is corrected by this join: Step 1's "~566 candidates
burned" by Dec 31 evictions applies a pricing rate (86/504) that mixes
screen-rendered verdicts into the engine population. The corrected
engine-stage estimate is single digits (section 5.3).

Two things cannot be accounted from existing records at all: whether a
shed claim's RFQ was still open at the venue when a counterfactual quote
would have posted (no deletion watch on shed claims; `deleted_ts` is null
on 100% of shed and evicted funnel rows), and what a shed claim actually
asked for (legs and target cost are never recorded for shed claims; 0 of
67,641 Dec 31 and 0 of 108,321 Jan 1 shed claims with funnel rows carry
`legs_json`). Section 6 specs the smallest instrumentation that would
supply each, as freeze-exception proposals for Luc. Nothing was built.

## 1. Feasibility per transition

| # | Transition | Carried? | Evidence |
|---|---|---|---|
| 1 | Claim receipt (venue created, host received) | YES | `funnel_claims` carries created_ts, ws_recv_ts, clock_offset_s for 100% of claims in both windows (0 nulls in 239,113 claims). |
| 1a | Raw frames incl. duplicate re-deliveries | NO | Claims are unique by construction (claim-once). The aggregated `dup_ignored` event the funnel fix describes produced 0 events in either window, so duplicate arrivals, if any, left no countable record. Received counts here are unique-claim counts. |
| 2 | Intake shed | YES | `funnel_outcomes` outcome=shed_stale with reason for 100% of shed. Reason set is coarse: DEADLINE_EXPIRED never appears (queue sheds record as STALE_AT_INTAKE); the aged-in-queue vs arrived-stale split is recoverable from outcome timestamps by Step 1's dwell method (done in section 2/3). |
| 3 | Decision with reason | YES | Exactly one `decisions` row per evaluated claim on both slates (8,783/8,783; 4,540/4,540); `funnel_outcomes` carries the canonical outcome+reason for 100% of claims. Global join integrity: 727,952 claims = 727,952 outcomes, 0 orphan outcomes, 0 claims without outcome, 0 unresolved in either window. |
| 4 | Pricing outcome | YES | `decisions` action/reason identifies pricing-reached (QUOTE, PER_QUOTE_CAP, OUT_OF_BAND) per claim. Cross-validated two ways: the pricing set from `decisions` equals the set implied by outcome reasons on both slates (fast-screen-only delta = 0). |
| 5 | Cap stage | YES | PER_QUOTE_CAP vs QUOTE split is exact per claim; fair/price fields are recorded, so re-scoring under another bound is possible offline (Step 2c did it for Dec 31). |
| 6 | Send | YES | `quotes` (sent_ts, venue_quote_id, state) + `quote_sent` events. Dec 31: 1 send. Jan 1: 0. |
| 7 | Venue response | PARTIAL | Carried when a send exists: the Dec 31 send's terminal state (cancelled, after the read-back guard's delete) is recorded. No 409 rfq_closed occurred in either window (only one send exists). Nothing to carry for un-sent flow. |
| 8 | Fill | YES (vacuous) | `executions` joins via quote_id; 0 executions on both slates because no send survived. |
| 9 | Venue survival of shed/evicted claims | NO | `funnel_rfqs.deleted_ts` is null for 100% of shed rows and 100% of evicted rows probed on both slates. An evicted claim's deletion is known only by its outcome stamp (discovery time), not a venue deletion time; shed claims are never deletion-watched. Spec A, section 6. |
| 10 | Shed claim payload (legs, target cost) | NO | 0 shed claims carry `legs_json` on either slate (Step 2c verified the same for Dec 31). Per-claim counterfactual replay is impossible; only rate transfer (section 5). Spec B, section 6. |
| 11 | WS2 clocks (Jan 1) | YES | `s2_tape_clocks` events for 4,533 of 4,540 evaluated claims (99.85%; 7 missing, async-flush timing at snapshot edge, counted not hidden). `s2_fv_missing_legs` 1,639 events vs 1,641 FV_MISSING decisions (2 short, same cause class). |
| 12 | Funnel store (funnel.sqlite3) | PARTIAL | A retention store, not the canonical funnel: it covers 87.8% of Dec 31 claims and 79.8% of Jan 1 claims (plus 3 rows on Dec 31 belonging to no claim). The journal is canonical since the Dec 31 funnel fix; all funnel numbers here are journal-based, with the funnel store used only for the legs/deleted_ts probes above. |

## 2. Dec 31, 2026 slate (Step 0 build, $5 canary) — 20:00Z–01:00Z

Population reconciles exactly to the settling measurement: 90,859 claims;
shed_stale 78,681; evicted_deleted 3,395; fast_abstained 8,279; decided
504; discrepancy 0. (Sub-splits differ from Step 1's live-read basis by
at most 3 rows: fresh-band STALE_AT_INTAKE 28,791 here vs 28,794 there;
the 15–45s band is 32,535 arrivals here vs 32,534 in Step 2c, a one-row
window-edge difference. Outcome totals are exact.)

### 2.1 Funnel by arrival-age band

| Arrival age | Claims | Shed | Evicted | Evaluated | Pricing-reached | Quotable-track | QUOTE |
|---|---|---|---|---|---|---|---|
| 0–15s | 43,766 (48.2%) | 31,736 | 3,317 | 8,713 | 86 | 66 | 1 |
| 15–25s | 17,093 (18.8%) | 16,952 | 71 | 70 | 0 | 0 | 0 |
| 25–45s | 15,442 (17.0%) | 15,437 | 5 | 0 | 0 | 0 | 0 |
| 45s+ | 14,558 (16.0%) | 14,556 | 2 | 0 | 0 | 0 | 0 |
| **Total** | **90,859** | **78,681 (86.6%)** | **3,395 (3.7%)** | **8,783 (9.7%)** | **86** | **66** | **1** |

Send: 1 (the QUOTE). Venue response: accepted, then deleted by the
read-back guard within the same second; terminal state cancelled. Fills: 0.

### 2.2 Where the shed went

Shed reasons: STALE_AT_INTAKE 74,797 (95.1% of shed);
RESTART_STRANDED_CLAIM 3,884 (4.9%).

Fresh-band (arrived ≤15s) shed, split by Step 1's dwell method: 26,447
aged past the bound in the intake claim queue; ~2,344 shed at the
boundary (total age at shed within ~0.2s of the bound; Step 1's
shedder-clock population); 2,945 restart-stranded. Everything that
arrived fresh and died at intake died in our own queues or in the
night's kill/restart gap.

Arrived-stale shed: all 46,945 shed in the >15s bands arrived already
past the bound (venue-side distribution lag; Step 1's batch evidence
stands: batches' freshest frame typically ~12s old at receipt).

Evictions: 3,395, queue wait p50 25.9s / p95 47.3s against a median venue
lifetime of ~29s (Step 1) — evaluation starvation under newest-first
service, 89.0% of fresh evictions in burst seconds.

### 2.3 Evaluated flow

Decision reasons (8,783): FV_MISSING 7,631 (86.9%), SAME_GAME 317,
ESPN_SNAPSHOT_STALE 274, TIMING 153, QUANTITY_OUT_OF_RANGE 153,
STALE_INPUT 137, PER_QUOTE_CAP 65, OUT_OF_BAND 20, BOOK_COUNT 18,
STOP_KILLED 12, other 3, QUOTE 1. Pricing-reached = 86 (0.98% of
evaluated, 0.09% of claims), all in the 0–15s arrival band.

## 3. Jan 1, 2027 slate (WS2 build) — 20:00Z–02:39:51Z

148,254 claims (the window runs to the snapshot because the task scoped
it "through tonight"; the closer comparator to Dec 31's five hours is
the pre-$25 segment below: 109,197 claims in 5h03m).

### 3.1 Funnel by arrival-age band

| Arrival age | Claims | Shed | Evicted | Evaluated | Pricing-reached | Quotable-track | QUOTE |
|---|---|---|---|---|---|---|---|
| 0–15s | 82,618 (55.7%) | 72,696 | 5,394 | 4,528 | 360 | 142 | 0 |
| 15–25s | 26,055 (17.6%) | 25,746 | 297 | 12 | 2 | 2 | 0 |
| 25–45s | 20,317 (13.7%) | 20,276 | 41 | 0 | 0 | 0 | 0 |
| 45s+ | 19,264 (13.0%) | 19,252 | 12 | 0 | 0 | 0 | 0 |
| **Total** | **148,254** | **137,970 (93.1%)** | **5,744 (3.9%)** | **4,540 (3.1%)** | **362** | **144** | **0** |

Sends: 0. Fills: 0.

### 3.2 Where the shed went

Shed reasons: STALE_AT_INTAKE 115,027 (83.4%); RESTART_STRANDED_CLAIM
22,943 (16.6% — the night's repeated VM replacements and restart loops;
12 restart reconciliations and 15 runner starts fall in this window).

Fresh-band shed dwell split: 51,673 aged past the bound in the intake
queue; 229 at the boundary; 20,794 restart-stranded. The queue-aging
mechanism is intact on the WS2 build: WS2 decoupled the tape reader,
not the Python intake/admission path, and 71% of fresh shed is queue
aging. Eviction queue wait worsened: p50 42.4s / p95 114.8s.

### 3.3 Evaluated flow

Decision reasons (4,540): FV_MISSING 1,641 (36.2%), NO_LIVE_TWO_SIDED
1,320 (29.1%), TAPE_SILENT 482 (10.6%), SAME_GAME 277, OUT_OF_BAND 218,
PER_QUOTE_CAP 144, ESPN_SNAPSHOT_STALE 132, TIMING 127,
QUANTITY_OUT_OF_RANGE 104, BOOK_COUNT 75, STALE_INPUT 15, other 5,
QUOTE 0. Pricing-reached = 362 (8.0% of evaluated — a far richer
evaluated mix than Dec 31's 0.98%, because candidate flow concentrated
in the late games and the screen now renders pricing verdicts), of
which quotable-track 144, all stopped at the $5 cap; band stops 218.

WS2 clocks on the evaluated flow: reader lag max 0.0s across the slate
(the reader never fell behind; the deploy's purpose, holding at peak
load). Acted-on witness age p50 439s / p95 638s is market cadence, not
reader lag; 12.9% of decided legs priced on witness quotes over the
600s bound's edge (acted_on > 600s share 0.1289 of 10,059 legs).

### 3.4 Canary split (from the live journal; the canary report had not landed)

| Segment | Claims | Shed | Evicted | Evaluated | Pricing-reached | Sends |
|---|---|---|---|---|---|---|
| $5 (20:00Z–01:03Z) | 109,197 | 99,894 | 4,765 | 4,538 | 362 | 0 |
| $25 single-send (01:03Z–02:39:51Z) | 39,057 | 38,076 | 979 | 2 | 0 | 0 |

The $25 segment's evaluated count is 2 (one FV_MISSING, one TIMING).
47.4% of its claims were restart-stranded. No conclusion about $25
pricing, survival, or fills can be drawn from this segment; it measures
the night's restart churn, not the bound.

## 4. Burst shedding and useful candidates

Direct evidence (no counterfactual needed): the evaluation probability
of a fresh claim collapses inside burst seconds (≥50 claims received in
the same second).

| Slate | Burst seconds | Fresh in burst | Evaluated share, burst | Evaluated share, non-burst | Fresh evicted in burst |
|---|---|---|---|---|---|
| Dec 31 | 271 | 22,501 (51.4% of fresh) | 9.9% | 30.5% | 2,953 of 3,317 (89.0%) |
| Jan 1 | 557 | 55,316 (67.0% of fresh) | 0.7% | 15.1% | 4,788 of 5,394 (88.8%) |

Under newest-first service, a claim not picked up within ~15s of
arrival is effectively never picked up while inflow continues (Step 1),
and bursts are exactly when inflow continues. The shed that bursts
cause is therefore not random loss: it is the systematic loss of
whatever arrived during the busiest seconds, which on both slates is
when candidate-bearing late-game flow also concentrates. The estimated
useful content of that loss is in section 5.4.

## 5. Retention estimate: what the shed and evicted populations held

### 5.1 Method (stated, per the task)

A true per-claim counterfactual is impossible: shed claims' payloads
were never recorded (feasibility #10), so no shed claim can be re-run
through the decision rules. The estimate is a rate transfer, the method
Step 2c established and the ruling's own Step 1 used: within each
arrival hour, take the rate at which claims that WERE evaluated at
arrival reached pricing (and the quotable-track subset), and apply it
to the unevaluated population that arrived in the same hour. Two
variants are reported: hour-matched (primary; candidate flow is an
hour-concentrated phenomenon, so pooled rates mislead) and pooled
(sensitivity). Every figure in this section is an ESTIMATE under this
method, labeled as such wherever it is used. Assumptions, stated once:
(a) within an hour, shed claims resembled evaluated claims in game and
leg mix — uncheckable, because shed payloads are unrecorded; this is
the estimate's main assumption; (b) a counterfactual quote posted
seconds after arrival would have found the RFQ still open — venue
survival for shed claims is unrecorded (feasibility #9), so this is
assumed, not measured; (c) quotes are not fills, and no fill rate
exists to apply (two slates produced one send and zero fills).

Validation: on the one population an independent lane already measured
this way — Dec 31's 15–45s STALE_AT_INTAKE shed (31,447) — this
transfer gives ~288 pricing-reached and ~224 quotable-track, against
Step 2c's ~290 and ~224. The method reproduces the prior lane's result
on overlapping ground.

Peer groups differ by population, and the difference matters:
- Shed claims were never screened, so their peer rate is the full
  evaluated-at-arrival population (fast_abstained + decided).
- Evicted claims had already PASSED the fast screen and died waiting
  for the engine, so their peer rate is the engine-stage (decided
  outcome) population only. Section 5.3 shows why using any other peer
  rate for evicted claims is wrong, and corrects the figure in
  circulation.

### 5.2 Shed (STALE_AT_INTAKE) — estimated pricing-reached / quotable-track, hour-matched

Dec 31 (population 74,797; pooled variant 732 / 562):

| Arrival band | Population | Est. pricing-reached | Est. quotable-track |
|---|---|---|---|
| 0–15s | 28,791 | ~167 | ~133 |
| 15–25s | 16,113 | ~136 | ~106 |
| 25–45s | 15,337 | ~152 | ~118 |
| 45s+ | 14,556 | ~168 | ~128 |
| **Total** | **74,797** | **~623** | **~485** |

Jan 1 (population 115,027; pooled variant 9,172 / 3,648):

| Arrival band | Population | Est. pricing-reached | Est. quotable-track |
|---|---|---|---|
| 0–15s | 51,902 | ~3,242 | ~1,394 |
| 15–25s | 23,632 | ~1,622 | ~686 |
| 25–45s | 20,276 | ~1,375 | ~581 |
| 45s+ | 19,217 | ~1,560 | ~641 |
| **Total** | **115,027** | **~7,799** | **~3,302** |

Reading: the 25–45s band alone holds an estimated ~152 (Dec 31) and
~1,375 (Jan 1) pricing-reached candidates that were never evaluated —
the direct answer to Astra's Q4 evidence gap #1 is that the band is
worth roughly 1.8x (Dec 31) to 3.8x (Jan 1) the entire realized
pricing-reached flow of its slate, under the transfer assumptions.
The Jan 1 estimates are larger because Jan 1's evaluated flow priced
at 8.0% (vs 0.98%): the transfer inherits that rate, and the estimate
is only as good as the resemblance assumption in hours where the
evaluated share was 3.1% of claims. The Jan 1 post-$25 hours contribute
essentially nothing to the basis (2 evaluated claims), so no estimate
is offered for the post-$25 segment itself. Restart-stranded shed
(3,884 / 22,943) is excluded from the transfer populations: it is a
restart artifact, not freshness flow, and its claims' arrival hours
span the restart gaps.

Under the current production cap code, quotable-track is not quotes:
Step 2c's re-score of Dec 31's realized set converted quotable-track
to quotes at 1/66 under the $5 canary and 11/66 under the $25 bound.
Applying those same conversions to the Dec 31 shed estimate gives
roughly 7 quotes at $5 and roughly 81 at $25 from the shed population
alone — an estimate stacked on an estimate, reported only to size the
cap interaction, not as a forecast.

### 5.3 Evicted — corrected estimate, and a correction to Step 1

Evicted claims passed the fast screen (the screen runs at intake,
before enqueue; a screen verdict would have made the outcome
fast_abstained, first-writer-wins). Their counterfactual peer is the
decided-outcome population: Dec 31, 504 engine decisions containing
exactly 1 pricing outcome (the QUOTE; the 65 cap and 20 band verdicts
were screen-rendered and unreachable for a screen survivor); Jan 1,
248 engine decisions containing 4 pricing outcomes (all PER_QUOTE_CAP,
from ledger-state gates the screen cannot see) and 0 quotes.

Estimated evicted outcomes at the engine-stage rate: Dec 31 ≈ 2
(hour-matched) to ≈ 7 (pooled) quote-shaped outcomes among 3,395
evicted; Jan 1 ≈ 91 (hour-matched) to ≈ 93 (pooled) cap-stage outcomes
among 5,744 evicted, with 0 quotes in the peer population on either
slate.

CORRECTION: Step 1's plumbing audit estimated "~566 candidates burned"
by the Dec 31 evictions, applying a "decided population's pricing rate
(86 of 504 = 17.1%)". The numerator is wrong for that population: 85 of
the 86 pricing verdicts were rendered by the fast screen as
fast_abstained outcomes, so they were never available to a population
defined by having passed the screen. The decided-outcome population's
own pricing count is 1 of 504 (0.2%), and the corrected estimate is
single digits, not ~566. (For contrast, transferring at the full
evaluated rate — which wrongly charges evicted claims with the
screen's 87% FV_MISSING mortality they had already survived — gives
~13, a lower bound. The engine-stage figure above is the defensible
one.) The eviction failure remains real — 3,395 screen-passing claims
waited a median 25.9s for an evaluation that never ran — but what it
burned on Dec 31 was evaluation capacity on a population whose
engine-stage yield that night was near zero, not ~566 candidates.
Any gate material carrying the ~566 figure should be updated.

### 5.4 Burst-window loss (estimate)

Hour-matched transfer applied to fresh STALE_AT_INTAKE shed, split by
whether the claim arrived in a burst second: Dec 31 — burst population
15,012, est. ~40 pricing-reached / ~34 quotable; non-burst 13,779,
est. ~127 / ~99. Jan 1 — burst 29,460, est. ~1,624 / ~700; non-burst
22,442, est. ~1,618 / ~694. Caveat: hour-matching cannot fully separate
a burst effect from an hour effect (bursts concentrate in particular
hours), so the per-capita burst discount in these numbers is partly an
hour-mix artifact. The burst conclusion does not rest on the transfer:
it rests on the direct evaluation-share collapse and the eviction
concentration in section 4, which are observed, not estimated.

## 6. Instrumentation specs (freeze-exception proposals — NOT built)

Per the task, nothing below was built or deployed. Each is written as
a freeze exception for Luc's decision: change, cost, what it unlocks.

### Spec A — deletion watch for shed claims (supplies feasibility #9)

Change: when a claim is shed (intake or queue), retain its rfq_id on
the venue-deletion watch the transport already maintains for live
quotes until the venue's rfq_deleted frame for it arrives or the slate
ends; on deletion, journal one `s2_shed_deletion` event (rfq_id,
deleted_ts). The transport already receives these frames; evicted
claims prove the path. No decision-path, pricing, or cap change.
Cost: one event kind plus watchlist retention bounded by one slate's
shed count (~140k ids at Jan 1 volume); emit through the existing bulk
outcome writer. No new standing infrastructure.
Unlocks: venue survival by arrival-age band — whether an RFQ in the
25–45s band is still open at counterfactual evaluation and send time.
This is the exact evidence Astra's T_fresh test (Q4 item 1) requires
and the assumption (b) every transfer estimate in section 5 currently
carries. It converts the largest stated assumption in the funnel into
a measurement.

### Spec B — minimal shed payload record (supplies feasibility #10)

Change: at the same emit site that writes a shed outcome, record the
claim's leg tickers and target cost (both present in the received
frame; the funnel drop record already touches them) as compact fields
on the outcome row or one `s2_shed_payload` event per shed claim.
Cost: one small write per shed claim (~140k rows/slate at Jan 1
volume, narrow rows), through the existing bulk writer; retention
follows the journal's existing policy.
Unlocks: per-claim counterfactual scoring of the shed population —
game/leg mix, target-cost distribution, and direct application of the
recorded decision rules to recorded fields — replacing the hour-rate
transfer and its resemblance assumption (a). Also settles whether
shed flow is candidate-bearing late-game flow or early noise, which
the transfer can only assume.

### Spec C — distinct queue-stage shed reason (minor; supplies #2's gap)

Change: at the existing outcome emit site, record queue-stage sheds
with reason DEADLINE_EXPIRED instead of folding them into
STALE_AT_INTAKE (the claim-boundary fix already preserves this reason
on the drop record; the canonical outcome currently does not).
Cost: a reason-mapping change at one emit site plus tests; no new
writes.
Unlocks: direct stage attribution (arrived-stale vs aged-in-queue)
without the dwell arithmetic sections 2.2/3.2 had to use. Convenience,
not a blocker: the dwell method works, so this spec is optional and
should not hold up A or B.

## 7. Join-miss ledger (nothing dropped silently)

- Claims without outcome: 0 (Dec 31), 0 (Jan 1). Orphan outcomes
  (outcome with no claim): 0 globally. Unresolved at snapshot: 0.
- Decisions rows for claims outside the window claim sets: not joined
  (joins were claim-set-driven by construction); decisions rows per
  evaluated claim: exactly 1 on both slates.
- Tape-clock events vs evaluated claims, Jan 1: 4,533 vs 4,540 (7
  missing, 0.15%). FV-leg events vs FV_MISSING decisions: 1,639 vs
  1,641 (2 missing). Both consistent with async-journal flush timing
  at the snapshot edge, the same effect the WS2 deploy watch observed
  mid-hour and saw resolve by the hour sample.
- Funnel-store rows belonging to no claim: 3 (Dec 31), 0 (Jan 1)
  (unclaimed drop records; the store is not canonical, see #12).
- Duplicate arrivals: not countable (feasibility #1a).

## 8. Bottom line for the gate

Where opportunities disappear, in order, both slates: (1) the intake
shed, 86.6% and 93.1% of all claims, split between venue-side arrival
age (about half), our own intake queue aging (26.4k and 51.7k fresh
claims), and restart stranding (3.9k and 22.9k); (2) fair-value and
live-two-sided coverage on the evaluated residue (86.9% FV_MISSING on
Dec 31; FV_MISSING + NO_LIVE_TWO_SIDED + TAPE_SILENT = 76.9% of Jan 1
evaluations); (3) the per-quote cap on the quotable residue (65 of 66
and 144 of 144 stopped, both at $5); (4) at the send stage, one
observation in two slates, killed by our own read-back guard. The
25–45s band is the largest single unobserved population: an estimated
~152 and ~1,375 pricing-reached candidates across the two slates,
behind two named record gaps that Specs A and B would close. The $25
canary has no funnel read yet: it armed into a restart storm and
evaluated 2 claims. Burst shedding is losing useful candidates on
observed evidence, not just estimate. And the ~566 evicted-candidate
figure in circulation is corrected to single digits by the join in
section 5.3.
