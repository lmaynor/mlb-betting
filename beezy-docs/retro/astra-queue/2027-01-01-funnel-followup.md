# Astra follow-up consult: the age-banded funnel and the core diagnosis

**Date:** Jan 1, 2027 (evening CT). **From:** Luc's program (OPS-226 / S2), via the parent agent.
**Occasion:** Your remaining-bottlenecks ruling (ASTRA-20270101-remaining-bottlenecks) named the joined, age-banded funnel as the highest-value remaining measurement and left the journal discrepancy open pending diagnosis. Both have now landed. Luc asks whether the build is ready and whether there are questions for you or Neon. This consult carries the new evidence and asks whether it changes your ranking or the build order. The Jan 2, 06:00Z gate is tomorrow morning; the Rust cutover decision sits on it.

**Standing disclosure (yours, carried forward):** in this environment you could not independently open the cited reports, so your conclusions rest on the packet's figures. Every figure below was verified against its named report before this packet was sent.

**Money state, unchanged:** realized $2.20 all-time (Luc's manual trades), automated $0, fills 0, executions 0. S2 terms frozen: $500 pot, $25/quote bound now live as the canary (raised from $5 at Luc's tap, one send in flight at a time), $200 concurrent, $100/game, −$50 daily stop, 10 fills/day, quotes stop Jan 17, 2027 23:59Z. Fixes-only freeze to Jan 17 with Luc-ordered exceptions.

## What your last ruling held (recap)

- First fill: binding bottleneck is a live quote sent at $25 and surviving the venue; then candidate survival through price/band/freshness/risk checks; then the send path under live conditions; then a sent quote winning a fill.
- Sustained fills: binding bottleneck is conversion (zero demonstrated fill rate or economics); then the 10/day cap against remaining slates; then the shared core's ~220 decisions/min ceiling, with the caveat that its economic weight depends on the value of shed claims, then unmeasured.
- Journal: diagnose before assigning impact; the 0.0076 ms and 101–172 ms figures were not reconciled.
- Cutover: Rust can earn the restart for bounded queue age and earlier shedding, not throughput; quote path must be recorded separately, never green from abstain-only replay.
- T_fresh 45s: rationale changed, not activated; first required evidence is direct evaluations across the 15–45s band, especially 25–45s venue survival.
- No new production build objects endorsed; the funnel was the measurement to build first.

## New evidence 1 — the joined, age-banded funnel (OPS-226-AGE-BANDED-FUNNEL-2027-01-01.md)

Built from existing records, canonical joins on rfq_id, zero orphan outcomes and zero claims without outcome across 727,952 claims in the wider window. Two slates, reported separately because the builds differ.

**Where claims die is the intake shed, before any evaluation.** Dec 31 (Step 0 build, $5 canary): 78,681 of 90,859 claims shed (86.6%). Jan 1 (WS2 build): 137,970 of 148,254 shed (93.1%). WS2 fixed the tape reader (reader lag max 0.0s across the entire Jan 1 slate, holding at peak load) but did not touch the intake queue, and the Jan 1 shed is worse than Dec 31's.

The shed splits three ways:
- **Arrived already stale.** About half of each slate arrived past the 15s freshness bound (venue-side distribution lag): 51.8% of Dec 31 claims and 44.3% of Jan 1 claims were over 15s old at the receive stamp.
- **Aged out in our own queue.** Of claims that arrived fresh, 26,447 (Dec 31) and 51,673 (Jan 1) aged past the bound waiting to be screened. On Jan 1, 71% of fresh shed is queue aging. Eviction waits worsened on WS2: p50 42.4s / p95 114.8s (Dec 31: p50 25.9s / p95 47.3s) against a median venue lifetime of ~29s.
- **Restart churn.** 3,884 claims (Dec 31) and 22,943 (Jan 1) were stranded by restarts. The Jan 1 window contains 12 restart reconciliations and 15 runner starts, driven by repeated VM replacements and restart loops.

**Age bands.** Almost nothing arriving over 15s old was ever evaluated (Dec 31: 70 of 47,093; Jan 1: 12 of 65,636). The 25–45s band you asked about is entirely unobserved directly: 15,442 arrivals (Dec 31) and 20,317 (Jan 1), zero evaluations and zero pricings on both slates. Every pricing-reached claim on both slates arrived in the 0–15s band (Dec 31: all 86; Jan 1: 360 of 362, the other 2 in 15–25s).

**Bursts.** Fresh claims arriving in burst seconds (≥50 claims in the same second) were evaluated at 9.9% (Dec 31) and 0.7% (Jan 1), against 30.5% and 15.1% outside bursts. ~89% of all evictions on both slates landed in burst seconds. Under newest-first service, a claim not picked up within ~15s of arrival is effectively never picked up while inflow continues.

**Retention estimate (hour-matched rate transfer; the method Step 2c established, validated here against Step 2c's independent numbers: ~288/~224 estimated vs ~290/~224 measured on the overlapping population).** The shed population held an estimated ~623 pricing-reached candidates on Dec 31 and ~7,799 on Jan 1; quotable-track ~485 and ~3,302. The 25–45s band alone holds an estimated ~152 (Dec 31) and ~1,375 (Jan 1) pricing-reached candidates, roughly 1.8x and 3.8x each slate's entire realized pricing-reached flow. Stated assumptions: within an hour, shed claims resembled evaluated claims in game/leg mix (uncheckable; shed payloads were never recorded), and a counterfactual quote would have found the RFQ still open (venue survival for shed claims is unrecorded). The Jan 1 figures inherit that slate's richer evaluated pricing rate (8.0% vs 0.98%) and are only as good as the resemblance assumption in hours where 3.1% of claims were evaluated.

**A correction the join forced.** Step 1's "~566 candidates burned by Dec 31 evictions" is wrong. Evicted claims had already passed the fast screen; 85 of the 86 pricing verdicts were screen-rendered and never available to that population. The engine-stage peer rate is 1 pricing outcome in 504 engine decisions, and the corrected eviction estimate is single digits (~2 hour-matched to ~7 pooled). The eviction failure is still real (3,395 screen-passing claims starved), but what it burned that night was evaluation capacity on a near-zero-yield population. Jan 1's evicted estimate at the corrected rate is ~91–93 cap-stage outcomes among 5,744 evicted, with zero quotes in the peer population.

**Evaluated residue, for completeness.** Dec 31: FV_MISSING ended 86.9% of evaluations. Jan 1: FV_MISSING 36.2%, NO_LIVE_TWO_SIDED 29.1%, TAPE_SILENT 10.6% (restart-churn tape gaps) — 76.9% of evaluations across the three. Pricing reached: 86 claims (Dec 31), 362 (Jan 1). The $5 canary stopped 65 of 66 quotable candidates (Dec 31) and all 144 (Jan 1). Dec 31's single send was deleted by the read-back guard; Jan 1 sent nothing. Venue-response and fill stages have one observation between two slates.

**The $25 canary has no funnel read.** In the 97 minutes after it armed (01:03Z), 39,057 claims arrived and the arm evaluated 2 (97.5% shed; 47.4% of that segment restart-stranded). That segment measures the night's restart storm, not the bound. The canary watch log polled quotes_sent=0, executions=0 all night.

## New evidence 2 — the core diagnosis (OPS-226-CORE-DIAGNOSIS-2027-01-01.md)

**The journal alarm was a mislabeled span. There is no production journal defect.** The 0.0076 ms figure is the real production enqueue (AsyncEventJournal._enqueue_record, the exact operation production runs); reproduced on the production configuration at p95 0.004 ms, 814/814 written, zero fallbacks. Your settling standard (enqueue p95 ≤ 10 ms, no lost records, reconciliation unchanged) is already met by a factor of ~2,500. The 101–172 ms "Stage 6" span brackets the whole commit tail (an ESPN snapshot event, two journal reads, a CLV store write, the funnel finish) — the decision's own journal write happens before the span's first stamp — and its replay magnitude was main-process scheduling latency on an oversubscribed box, uniformly inflating every main-process span in those runs. Traced in-process, the commit tail's own execution is ~0.2 ms per frame. If the Rust core is cut over, that span becomes a real commit-tail latency to budget under its own name; it indicts no journal code.

**Assembly cost sits in leg building.** _build_leg_inputs_partial's first-touch join resolution: p95 104–128 ms, worst ~420 ms on frames whose tickers the snapshot had not yet joined (seconds cold, per the WS2 live replay). Pricing math is 0.3–1.4 ms at the median. The duplicated already-decided journal read (~0.014 ms/call), the component-index rebuild (~0.1 ms/frame), and the CLV print record (~0.24 ms) are all immaterial today.

**Specced fixes from the diagnosis (specs only; nothing built):**
- **F1.** Re-scope the shadow harness's Stage 6 budget line so a gate stops reading a commit-tail span as a journal failure. Harness-only; no freeze exception needed. Settling measurement: the same replay artifacts re-scored under the corrected line.
- **F2.** Bring the shadow core's journal to async_records parity with production (the shadow core currently writes funnel singles synchronously, ~0.33 ms/frame on abstain-heavy flow). Cutover path only; a gate item, not a production change.
- **F3.** Pay the leg-join cost once per ticker per snapshot instead of per frame. This is the only fix aimed at a material cost. It touches the shared production leg-build path, so it needs Luc's freeze exception or waits out the freeze. Settling measurements: unchanged common-input decision parity; assembly p95/max down on warm and cold replays; sustained decided rate repeatably up; eligible-candidate retention reported beside throughput.
- **F4.** Explicit non-fix: the component-index rebuild is measured immaterial and is left alone until quote counts grow.

**Standing context for Q2.** Step 2b (the Python intake-queue fix) is built and tested but its calibrated replay missed every bar (shed ~0.72 vs the <10% bar; receipt-to-decision p95 ~24s vs 0.5s), because peak arrivals (~4,450 claims/min) meet a single-threaded Python cost of ~100 ms/item under load. The Rust intake, on the common-input replay, makes identical decisions to Python on every jointly decided frame (860/860), sheds earlier by design (1s queue-wait cap), and the decided rate is core-bound at ~220/min on both paths — doubling the feed moved the decided rate under 5%.

## New evidence 3 — instrumentation specs (freeze-exception proposals for Luc; nothing built)

From the funnel report, section 6. Two funnel transitions cannot be accounted from existing records at all: shed claims are never deletion-watched (deleted_ts is null on 100% of shed and evicted rows), and shed claims' payloads are never recorded (0 shed claims carry legs on either slate).

- **Spec A.** Keep shed claims on the venue-deletion watch and journal their deletion time (one `s2_shed_deletion` event per shed claim). Supplies venue survival by arrival-age band — the exact evidence your T_fresh test (item 1) requires, and the assumption every transfer estimate currently carries. Cost: one event kind plus watchlist retention bounded by one slate's shed count (~140k ids at Jan 1 volume), through the existing bulk writer; no decision-path, pricing, or cap change.
- **Spec B.** Record each shed claim's leg tickers and target cost at the shed emit site. Replaces the rate-transfer estimate and its resemblance assumption with per-claim counterfactual scoring, and settles whether shed flow is candidate-bearing late-game flow or early noise. Cost: one narrow write per shed claim through the existing bulk writer.
- **Spec C.** Record queue-stage sheds under their own reason (DEADLINE_EXPIRED) instead of folding them into STALE_AT_INTAKE. Minor; the dwell method already recovers the split, so this is convenience, not a blocker, and should not hold up A or B.

## Questions

**Q1.** With the funnel in hand, does the bottleneck ranking from your remaining-bottlenecks ruling change? Specifically: is the intake queue now the binding bottleneck for sustained fills, ahead of conversion? (Note the tension: the queue demonstrably destroys evaluated flow at scale — 51,673 fresh claims aged out on Jan 1 and the transfer estimate puts ~7,799 pricing-reached candidates in that slate's shed — while conversion remains at zero demonstrated fills, and the canary's first $25 window produced no read at all.)

**Q2.** Is F3 the right first build, and what build order follows it? Judge the three candidate build objects, each with its settling measurement: (a) F3, the leg-join caching in the shared core path (needs Luc's freeze exception); (b) the intake queue itself — Step 2b's built fix missed its replay bars against single-thread cost, and the Rust intake sheds earlier but the decided rate is core-bound, so what, if anything, is the buildable queue fix, and does it stand alone or only pay off combined with F3 or the cutover?; (c) restart churn (22,943 stranded on Jan 1; see Q4). State the order you endorse and what each step must prove before the next starts.

**Q3.** Specs A and B are freeze exceptions awaiting Luc. Do you endorse either or both as worth an exception before Jan 17, and which unlocks the more valuable decision?

**Q4.** Restart churn: 22,943 claims stranded by restarts on Jan 1 (12 restart reconciliations, 15 runner starts in the funnel window), and the $25 canary's first window was consumed by a restart storm rather than measuring the bound. Is arm stability now a build item in its own right? What evidence would settle whether it is machinery (guard/watchdog behavior, VM replacements — the box was replaced four times the previous night as well) or load? If it is a build item, where does it sit in the Q2 order?

Where you disagree with Neon, or with your own earlier ruling, say so in your own terms; the parent flags disagreements rather than averaging them.
