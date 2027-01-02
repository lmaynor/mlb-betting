# Astra ruling: S2 / OPS-226 remaining bottlenecks

**Evidence basis.** This ruling uses the figures and descriptions in Luc’s Jan 1 consult packet. I could not independently open the cited reports: the command environment failed to start. Conclusions about the production journal path and the proposed cutover therefore remain conditional on the underlying reports and deployment checks. The workspace is read-only, so this ruling has not been saved to a file.

## Q1. Ranked bottlenecks

### First fill

1. **A live quote must first be sent at the $25 canary bound and survive the venue. This is the binding observed bottleneck.** The raised bound is active, but `quotes_sent` remains zero. The $5 watch demonstrated 28 cap-stage stops, not that a $25 quote will be sent, accepted, remain competitive, or fill. The Dec 31 re-score is encouraging but is not an evening live result.
2. **A candidate must survive the remaining price, band, freshness, and risk checks.** At $25, 55 of 86 priced Dec 31 candidates still failed the cap and 20 failed the band; only 11 were quotable in that re-score. Tonight’s equivalent funnel is not yet reported.
3. **The quote and send path must work under live conditions.** The new tape-carry path has replay and unit coverage, but no live exercise in the first-hour watch. Rust’s quote-class and send-path load timing is also unmeasured.
4. **A sent quote must be accepted and filled.** There is no live evidence yet that the current prices win fills. One send in flight constrains concurrency, but the packet does not establish it as the present blocker.

The next decisive evidence is the canary report: candidate counts and reasons at each gate, send attempts, venue responses, quote lifetime, cancellations, and fills. A fill cannot be inferred from a quotable candidate.

### Sustained fills at the Jan 20 bar

1. **Conversion from eligible opportunities to fills is the binding unproven bottleneck.** There have been zero automated fills. Neither the $25 re-score nor faster intake establishes a fill rate or positive economics.
2. **The 10-fill daily cap and remaining eligible slate days impose a hard feasibility bound.** One hundred fills require at least ten days at the cap, with no allowance for missed days. Count the remaining quote-enabled days through the Jan 17 stop and measure the required fills per day against actual opportunity and conversion; do not treat 100 as reachable merely because the arithmetic permits it.
3. **The shared core’s approximately 220 decisions/minute ceiling limits which claims can be evaluated during bursts.** At the measured 4,450/min feed, about 95% are shed. Whether that ceiling is the *economic* bottleneck depends on the quote and fill value of claims lost, not claim count alone.
4. **Pricing, cap and band eligibility, and venue survival constrain the usable fraction of evaluated claims.** Their combined live funnel at $25 remains unknown.
5. **Journal latency, startup and recovery, and quote-path timing are unresolved operational risks.** The journal discrepancy requires diagnosis before assigning its production impact.

**Disagreement with Neon:** Rust does not, on this evidence, clear the measured decision-throughput wall or establish recovery of the claimed candidate burn. The shared serial core is the measured ceiling. The number of economically useful candidates lost remains unmeasured.

The financial hurdle remains distinct from the Jan 20 S2 bar. Automated realized profit is **$0**; the stated **$2.20 realized** came from Luc’s manual Kalshi trades. The packet’s reconciliation says $1,000 combined net is still required by Feb 14.

## Q2. Core and journal response

**First diagnose the journal discrepancy; then make narrowly scoped Python fixes only where measurements show they remove material delay or preserve valuable opportunities. Accept the approximately 220/min ceiling as the planning baseline until such a fix proves otherwise. Do not authorize a core port on this evidence.**

- **Journal diagnosis and, if warranted, fix.** Trace the production and replay call paths and timestamp boundaries from the decision loop through enqueue and any serialization, lock, backpressure, or flush work. Establish whether Stage 6 measures the same operation as the WS2 harness. If the live path blocks the decision loop, a bounded fix belongs within fixes-only scope. **Settling measurement:** production-equivalent, loaded replay and live telemetry identify the path and show enqueue p95 at or below 10 ms, with no lost journal records, bounded queue growth, and unchanged reconciliation.
- **Targeted Python optimization, conditional on profiling.** Profile assembly on representative fresh claims, including bursts; remove a demonstrated avoidable cost without changing decisions or weakening risk controls. **Settling measurement:** common-input decision parity, including price and size, plus a repeatable increase in sustained decided claims/minute on the same box and workload, with decided receipt-to-decision latency and shedding reported. Also report eligible-candidate retention: raw throughput alone does not prove improved fill prospects.
- **Core port: not endorsed now.** The measured ceiling makes a port conceivable, but the packet does not establish that a port can be built, validated, and safely deployed within the freeze or that lost throughput is the binding economic constraint. Reconsider only with authorization and evidence that targeted fixes are insufficient and lost eligible opportunities justify the work. A proposed port would need common-input parity, risk and recovery tests, and the same sustained-load and candidate-retention measurements before deployment.
- **Accept the ceiling provisionally.** This is a planning decision, not a claim that it is harmless. **Settling measurement:** live burst telemetry linking arrival rate, shed reason and age, decisions, quote eligibility, sends, and fills. If eligible opportunity loss is material, revisit the optimization priority.

The evidence does **not** reconcile the 101–172 ms Stage 6 figure with the harness’s 0.0076 ms enqueue figure. Both are reported on WS2-related paths, but the packet does not identify equivalent boundaries or prove which production operation the replay stamp measures. It would be premature to call either measurement wrong or to attribute the replay delay to production enqueue.

## Q3. Rust cutover at the Jan 2 gate

**Rust can earn the restart for bounded queue age and earlier overload shedding, not for increasing decisions per minute.** The common-input parity evidence and measured shed discipline are meaningful. The restart remains conditional on an operationally ready rollback, startup and recovery checks on representative live-scale state, and resolution of any deployment-specific failure that makes the restart unsafe. The prior 21-minute warm-up warning matters at the live tape scale.

The gate should record separately:

- **Parity:** common-input core decisions agree, while intake sheds are enumerated.
- **Overload behavior:** queue age, shed rate, and decided latency under representative bursts, with the unchanged core ceiling explicit.
- **Recovery:** one healthy process, reconciliation without orphaned claims, reader catch-up, and acceptable live-scale warm-up.
- **Quote path:** quote-class and send-path timing remain unproven until exercised; they must not be marked green from abstain-only replay.

**Disagreement with Neon:** the original green criterion of under 10% shed cannot be claimed at the tested peak, where approximately 95–97% was shed. Nor does the evidence support calling Rust the throughput fix. If the operational gates above cannot be met, keep Python live, finish the journal and core-path diagnosis, and revisit the cutover when its bounded-age benefit can be deployed safely. Do not delay the already deployed WS2 reader for Rust.

## Q4. T_fresh 45 seconds

**Change the interlock’s rationale, but do not activate 45 seconds yet.** The $25 canary marker satisfies the literal bound condition; it does not establish normal $25 operating performance, venue survival, or fill economics. Rust’s current “green” definition also has not been met, and Rust alone cannot cure the core ceiling.

A 45-second step should require all of the following:

1. **Opportunity and venue evidence for the added age band.** Record direct evaluations across 15–45 seconds, especially the currently unobserved 25–45-second band. Measure whether the referenced venue prices remain available and executable at evaluation and send, plus acceptance, cancellations, fills, and adverse movement or markout by age band. The packet does not supply a sample size or an acceptable survival threshold; set those before reading the result.
2. **Freshness and queue controls demonstrated under load.** Preserve separate venue age and host queue age, the proposed host-queue hard drop, newest-first handling, and the acted-on-age staleness rule. Measure their actual behavior through bursts; widening venue age must not conceal long host delay.
3. **Capacity and risk evidence for the expanded input.** Show the incremental claims evaluated, shed, quoted, and filled by age band, and whether admitting them displaces fresher, more valuable claims or worsens decision latency. Keep all frozen exposure and stop controls.
4. **A working $25 live canary.** Show actual sends and venue responses under the single-send limit before using the bound’s activation as evidence of operational readiness.

Rust may be an appropriate prerequisite if it demonstrably enforces the intended queue-age discipline in production, but **Rust live is not a substitute for venue-survival or core-capacity evidence**. Conversely, the unachieved under-10%-shed threshold should not be relabeled green. Any revised interlock and 45-second deployment require Luc’s authorization under the freeze.

## Q5. Additional build objects

**No additional production build object is endorsed from this packet.** First use the existing canary, freshness clocks, failure maps, replay, and corrected timing work to close the decision gaps. A new production object would add deployment and validation risk before the live funnel shows which loss matters.

The highest-value measurement work is a joined, age-banded funnel from received claim through shed or decision, eligibility, send, venue response, and fill, using existing instrumentation where possible. Its settling result is an attributable account of where opportunities disappear, including the 25–45-second venue-survival gap and whether burst shedding loses useful candidates. If existing records cannot support that account, propose the smallest instrumentation change as a separate, measured freeze exception.

The Jan 4 fork remains Luc’s: an S2 amendment creates a new bar and cannot retroactively pass the original.
