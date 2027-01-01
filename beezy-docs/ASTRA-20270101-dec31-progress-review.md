## Q1. Direction and trajectory

The work is correcting identifiable causes of lost opportunities, but **the observed commercial trajectory is zero automated fills and zero automated revenue**. The packet reports 0 fills and 0 executions all time, $0 automated realized profit, and a closed first hurdle month at $0 automated revenue. The $2.20 all-time realized profit is not automated revenue. The fixed build is live at the $5 canary, but the canary has not cleared. **At the observed conversion rate, the projection is 0 fills and $0 automated realized profit by the Jan 17 stop, and $0 additional S2 automated profit by the Feb 14 deadline under the current stop date.** Those are baseline projections, not forecasts that repairs cannot change the outcome. [§0]

The Jan 20 bar remains mathematically possible but has no demonstrated fill or profit rate behind it. From Jan 2 through Jan 17, the Appendix counts 16 possible slates and a maximum of 160 fills at the frozen 10-fills-per-day cap. Reaching 100 requires 6.25 fills per slate on average; after another lost slate it requires 100 of 150 possible fills, or 6.67 per slate. The Jan 20 bar also requires a $250/month run-rate and LB95 above zero, neither of which follows from hitting the fill count. Appendix D illustrates approximately $125 net over a 15–16-day observation and $1.25 per fill at 100 fills; the actual read must use its specified run-rate and confidence calculation. [§0; Appendix D, Q4]

The Feb 14 hurdle is more constrained than a single late run-rate target. Month 1 is already closed at $0 automated revenue, and the hurdle requires at least $500/month combined net for two consecutive months within the stated deadline. The packet does not supply the precise measurement windows or a projection for other combined-net contributors. With S2 quoting stopped Jan 17 absent an amendment, and no demonstrated automated fills or positive unit economics, **the packet does not establish a path to satisfying both consecutive months by Feb 14**. The owner must get an explicit calendar and combined-revenue calculation, rather than treat a possible Jan 20 run-rate as proof of the hurdle. [§0; Appendix D, Q4]

## Q2. Critical path and sequence

**I disagree with Neon’s designation of a single, mandatory one-restart Rust-plus-WS2 critical path.** Rust intake is an important candidate for fixing the measured intake wall; a working evaluator, fresh consumed prices, a cleared canary, coverage, landed quotes, fills, and positive economics are also necessary. The evidence does not yet show that the proposed Rust cutover delivers all of them. WS2 has independent evidence and can address a demonstrated production defect sooner. [§§2–3, 7, 9; Appendix D, Q1]

The sequence should be:

1. **Keep the fixed $5 canary operating and measure the Jan 1 slate.** The bound and transactional reserve true-up passed the recorded probe cells and live cell, reconciliation was clean, and the fixed build restarted with zero initial conservation discrepancy. The one prior send did not clear the canary. Preserve the exact-cent, venue-confirmed clearance requirement. [§§0–1, 11; Appendix A, Q3]

2. **Prepare and deploy WS2 independently after integration and production preflight**, including its overlapping runner changes and the already-built attribution and name-matching fixes where verified together. Score actual reader lag, acted-on ages, conservation, uptime, and quote outcomes after deployment. This is not a claim that WS2 alone fixes the intake queue: its own full-evaluation p95 was 3.3 seconds, against the 0.5-second candidate bar. [§§7–8]

3. **Make Rust readiness an independently demonstrated gate**, including fresh-flow throughput, decision parity on common inputs, game-state behavior, and correctly separated stage timings. The 2b replay explains why intake work is urgent, but the Rust shadow’s raw burst was predominantly stale rows and its live sample did not reach pool evaluation. Rust is therefore not yet demonstrated to eliminate the whole bottleneck or meet the live candidate bar. [§§2, 9]

4. **Use Jan 2 as a measured decision point, not a presumed pass.** Read the actual canary, candidate and cap-abstention results; submit Branch B only if its stated deadlock evidence is present. Do not treat a canary-cap amendment as already authorized. Keep the 15-second arrival threshold until the stated capacity and $25 interlocks are demonstrated; the 15–45-second band’s venue survival remains unmeasured. [§0; Appendices B–D]

5. **Run coverage and operational recovery in parallel.** Prop artifacts are restored and scheduled, but the cron’s player-count alert range needs correction after the trunk top-up. Deploy the already-built failure attribution and name-matching changes when integrated and verified. Their replay evidence supports action, while their live yield remains to be measured. [§8]

I also disagree with Neon’s implication that moving the journal work clears evaluator throughput. WS2 removes roughly 270 ms of the measured 391 ms of journal work from the decision path, while deliberately retaining synchronous decision and money-critical writes; its measured evaluator p95 remains 3.3 seconds. That is evidence for preserving durability and measuring the remaining bottleneck, not for claiming the 500 ms bar is solved. [§7; Appendix D, Q1]

Retain the Jan 3, Jan 7, and Jan 14 checkpoints as **early-warning reviews**, not as assurances of reachability. I agree with Neon’s fallback judgment: if a usable cutover slips past Jan 3, 100 fills remains mathematically possible but requires roughly 7.7–8.3 fills per remaining slate under the stated 12–13-slate assumption, against zero observed fills. Put the extension-or-stop fork to Luc on Jan 4 if that slip occurs, with positive early unit economics and an explicit owner amendment required for any extension. An amended evaluation cannot retroactively make the original Jan 20 bar pass. [§0; Appendix D, Q4]

## Q3. Shadow evidence and deployment choice

**Deploy WS2 first on its own evidence after integrated preflight; do not cut Rust over on the partial shadow evidence.** Also do not make an uninterrupted two-hour wall-clock run the only acceptable way to obtain the missing evidence. A stable host can run the original bar, but the substantive gaps must be measured explicitly. [§§7, 9]

WS2’s two replay runs totaled 2 hours 4 minutes, although one was interrupted by reboot. Across 10,650 decisions, the report records zero errors, zero conservation discrepancy, and zero unresolved outcomes after flush and WAL recovery; reader-lag p95 was 0.0 seconds in each run, with worst samples of 3.14 and 0.56 seconds. The reader-induced 600-second rejection measure was 0.099% and 0.0%, and the second run’s journal enqueue p95 was 0.0076 ms. These are enough to justify a controlled independent deployment, not enough to assert production intake or evaluation latency has passed. [§7]

For Rust, the longest uninterrupted shadow was about 1 hour 43 minutes; the formal two-hour bar did not pass. Attempt 5’s decided-path p95 was 1,132 ms against 1,250 ms, but attempt 4’s was 2,100 ms. Stage 3 failed as stamped in both; the stamp includes assembly, so that failure does not establish that the IPC hop itself is slow. Stages 1, 2, and 4 lacked live measurements, and only six RFQs overlapped between arm and shadow, all abstentions, with two matching on both action and reason. The Rust path has never transmitted. [§9]

**Settling measurements:**

- For WS2, on a representative active slate, verify reader-lag p50 ≤2 seconds and p95 ≤5 seconds, reader-induced 600-second rejects below 1%, no conservation discrepancies or orphan outcomes, and functioning silence/lag fail-closed gates. Separately report candidate receipt-to-decision latency, acted-on age, and live uptime; do not substitute reader performance for evaluator performance. [§§2, 7; Appendix D, Q1]
- For Rust, obtain a continuous two-hour run on a stable machine if available, with instrumented stage boundaries, plus a controlled common-input replay that exercises quote and abstain decisions, game-state gates, reconnects, and fresh-flow load. Measure host aging, candidate eviction, receipt-to-decision p95, end-to-end p95 under reconnect, journal conservation, and action-and-reason parity. The target bars are host aging below 1%, eviction below 15%, candidate p95 ≤500 ms, and reconnect-burst ceiling ≤1,250 ms. A controlled replay must be labeled as such; it cannot prove live send behavior. [§9; Appendices B, D]

Evidence that would change my answer is a completed run that closes those gaps, including representative fresh flow and quote-path parity, followed by a clean integrated preflight. Conversely, WS2 production conservation errors, stalls, or lag-gate failures would justify rollback and block its continued use. The four VM replacements establish why the original window was missed; they do not establish the missing performance or parity results. [§§7, 9]

## Q4. FV-first frontier

**Rank a working canary, fresh consumed data, and end-to-end plumbing ahead of broad FV expansion.** Coverage work proceeds in parallel where it is already built or low-cost and cannot displace those tasks. A1 is an operational restoration, not a new model build: its three prop families were already live as unanchored model fair value, and the missing artifacts are now restored and scheduled. Verify that the daily artifact is generated and loaded, and correct the now-too-narrow player-count alert. [§§5, 8]

A2 earns limited pre-Jan-17 build hours: **complete the already-planned one-slate live shadow and admission decision for the existing ladder-fitted derivation**. It served 434 of 877 later-print instances, with −0.11c bias, 1.02c MAE, 2.97c p95 error and no observed divergence over 8c; its earned distance ranges and hard refusals must remain in force. The same-sample comparison favors the fitted method, and the plain method failed the stated full-served-set bars. But the grade is one slate, 28 market groups, and its later-print witness measures agreement with market ladder pricing, not settlement truth or takeability. [§6]

Its settling measurement is the planned second-slate live shadow: real ladder coverage, refusal reasons, error against an independent available witness, and the live rate of divergence over 8c, stratified by the earned totals and spread bands. Retain the stated |bias| ≤1.5c and MAE ≤2.0c admission bars where a valid comparison exists, choose and document the uncertainty shade using the observed error distribution, and require the existing kill and cap controls before quoting. A shadow without a valid witness cannot itself establish predictive accuracy. [§6; Appendix D, Q1]

Do not put Bucket B into live FV-first service before its individual gates pass. B1 is large—5,739 baskets—but the refined game model has never been fitted or graded, the prior totals claim failed, and live model weight is zero. First measure whether witness retention recovers the 16,893 B1 leg instances that were priced later; it cannot resolve the 8,241 never-keyed instances by itself. MOD-48’s 0.03-percentage-point miss makes it a plausible later refinement candidate, not a passed gate. None of the stated B models earns live admission by proximity or bucket size. [§5]

I disagree with any reading of Neon’s general 8c witness-divergence rule that applies it as a live gate to A1. The packet says the finished A1 models have 12–15c median model-versus-market disagreement where a witness exists, while their recorded Tier-2 outcome ECE is 0.009–0.015. Applying that rule would contradict the stated A1 admission basis; monitor and evaluate those models on their own established outcome criteria. [§5; Appendix D, Q1]

## Q5. Arb scan

**Bank this as a research result; do not add an arb execution build to S2 before Jan 17.** The scan found 10,081 of 62,732 markets, or 16.1%, in net-of-recorded-fees episodes under the 10-second screen, with 2.39c median peak edge; the approximately 24,500-episode firm core is still a count from one favorable peak hour. The exchange leg can be a standing order with recorded size, but the sportsbook leg is only priced as recorded. Slippage, sportsbook limits and account standing, and money movement are excluded. [§10]

The hand-verified MGM–Kalshi episode establishes a recorded overlap with exchange size; it does not establish that MGM would have honored the sportsbook leg. A settling test for a future arb program would need timestamped, matched attempts against the sportsbook itself, recording the offered stake and price, acceptance or rejection, final accepted price and size, exchange execution, and all costs. The packet contains no such honorability measurement or authorization for a live sportsbook test. It is therefore not evidence of executable S2 maker revenue, and building an arb lane now competes with a program that has zero fills and a Jan 17 stop. [§§0, 10]

## Q6. New build objects

**The existing plan and lanes suffice for the immediate build scope; the gap is execution, integration, measurement, and calendar.** I do not propose another production object. WS2 already contains the decoupled reader, asynchronous funnel records and two fail-closed tape gates; WS4 contains failure-map attribution on both execution paths; the name-matching fix is built; and the fitted ladder module and its live-shadow plan already exist. Rust’s missing evidence calls for completing and instrumenting its existing validation, not for assuming another architecture. [§§6–9]

The concrete work still required includes resolving the reported runner-file overlaps, verifying the combined tree, correcting the cron’s obsolete player-count alert range, and obtaining the measurements in Q3 and Q7. Those are completion and validation of existing objects, not new product builds. The cron correction settles when a topped-up artifact such as the reported 323-player Jan 2 artifact passes a realistic check while a genuinely missing or implausible artifact still alerts. [§§7–8]

## Q7. Missing evidence

The following specific observations would materially change confidence in direction:

1. **A post-fix venue-confirmed canary send:** its read-back count, local trued-up reserve, venue collateral delta to the cent, quote lifecycle, and any fill. The current canary has not cleared. [§§0–1]

2. **A current active-slate funnel with denominators at every transition:** unique arrivals by age at receipt; host-aged claims; screen-passing and evicted claims; priced candidates; cap abstentions by collateral band; POSTs, acknowledgments, 409s, landed quotes, fills, and settlements. Include receipt-to-decision and venue-age-at-POST distributions. The last corrected slate showed candidate p95 298,854.5 ms on 86 observations and only one POST-age observation. [§2; Appendix C, Q2]

3. **Actual fill economics and uncertainty:** per-fill size, fees, realized net, quote-to-fill conversion, closing and subsequent markout, settlement/reconciliation, and the calculation of LB95 and monthly run-rate. There are no fills from which to estimate these today. [§0; Appendix D, Q4]

4. **Production WS2 results on a representative slate:** reader lag, acted-on quote age, tape silence, 600-second rejection causes, evaluator latency, and conservation after restart and recovery. Replay evidence is strong for the reader but is not the live deployment result. [§§3, 7]

5. **Rust’s missing operational proof:** a stable continuous shadow window, correctly separated stage measurements, representative fresh-claim throughput, common-input quote and reason parity, live-game-state cases, startup catch-up time, and eventual broker/send behavior under the approved canary. The observed shadow had no pool-evaluation cases and no live quote-path parity sample. [§9]

6. **Coverage after the restored artifacts and integrated fixes:** daily artifact generation and load success, live A1 priceability, the full FV_MISSING failure map, surname-resolution outcomes, and the share of B1 absences recovered by retained witnesses. The 87.5% served-family result is a replay, while B1 includes both later-priced and never-keyed instances. [§§5, 8]

7. **A second-slate A2 shadow grade:** coverage and refusal counts by market and distance band, divergence-guard trips, error against valid independent witnesses, and subsequent settlement outcomes where available. The existing grade is one slate and measures reproduction of later market prints. [§6]

8. **A calendar reconciliation for the Feb 14 hurdle:** the exact two consecutive measurement months, combined-net contributions from all eligible sources, and the revenue still required in each window. The packet reports Month 1 at $0 automated revenue but does not give enough combined-net or window detail to calculate a defensible hurdle forecast. [§0]

9. **Venue survival for older arrivals, if the 45-second amendment is reconsidered:** attempts and 409 rates separately for 0–15, 15–25, and 25–45 seconds, with live landed-quote counts and fresh-flow latency under load. The Appendix explicitly records no direct evaluations in the 25–45-second band. [Appendix B, Q1 and Q3]

10. **Runtime reliability:** a representative continuous uptime record, reboot and restart counts, recovery duration, and arm status/decision continuity. The packet records four VM replacements during the Rust night and arm restart loops, but not their underlying trigger. [§§7, 9]