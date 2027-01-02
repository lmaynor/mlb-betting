The funnel changes my ranking: **intake survival and arm stability are now demonstrated constraints on the opportunity to get fills. Conversion remains the binding *unproven economic condition*.** I would not call the queue the sole binding bottleneck for sustained fills until a stable arm sends enough quotes to measure venue survival and conversion. The estimated shed candidates make the queue economically plausible, but they do not establish how many were priceable, still open, quotable, or fillable.

My conclusions rely on the figures in this packet; I have not independently opened the cited reports. No Neon ruling was included, so I cannot identify a disagreement with Neon.

### Q1. Bottleneck ranking

For the **first fill**, I now rank the constraints:

1. **Stable operation long enough to produce a valid canary read.** The first $25 window was dominated by restart churn, so it tells us little about the bound.
2. **Fresh candidate survival through intake and evaluation.** The queue demonstrably aged out 51,673 fresh claims on Jan 1, and burst-time evaluation nearly disappeared.
3. **A qualifying quote sent and surviving the venue**, followed by a fill. These remain unmeasured, rather than demonstrated successes.

For **sustained fills**, there are two gates with different evidentiary status:

- **Operational supply:** queue aging, restart churn, and the core service rate demonstrably suppress evaluation. Their relative contribution should be measured under a stable arm; the figures given should not be added as though the populations were necessarily disjoint.
- **Economic conversion:** venue survival, quote acceptance, fills, and economics remain essentially unknown. More evaluated flow cannot establish sustained profitability by itself.

I therefore revise my earlier ordering: **the queue and stability belong ahead of conversion in the operational build order, while conversion remains the decisive economic unknown.** The ~7,799 Jan 1 estimate is a reason to investigate, not an estimate of recoverable quotes or fills. The unrecorded shed payloads, low evaluated fraction, and unobserved venue survival make it too uncertain for that claim. The correction from ~566 to single digits for Dec 31 evictions reinforces the need to distinguish funnel stages before applying peer rates.

### Q2 and Q4. Build order

**First, diagnose and stabilize restart churn.** This is a build item in its own right because it both strands work and prevents the canary from answering its question. Begin with a timestamped reconciliation of runner exits, exit reasons and signals, watchdog actions, VM replacement and boot events, resource pressure, queue depth, and load. The key comparison is whether restarts follow resource or load thresholds, or instead originate in VM replacement, guards, deployments, or watchdog decisions. Do not infer causality from their coincidence with a busy slate.

The settling evidence is a stable, representative observation window with attributable restart events, no unexplained restart loop, and materially lower restart-stranded counts. If the cause is external VM replacement, report that dependency rather than claiming a code fix. The canary should then produce a readable funnel under the existing controls; it need not produce a fill to prove stability.

**Second, F3 is the first core performance build I endorse**, subject to Luc’s freeze exception. Its measured first-touch join cost is large enough to target, unlike the journal and index work. Test it against the actual cold and warm conditions, including cache invalidation and snapshot changes. Before advancing it toward production, require:

- Common-input decision parity, including snapshot transitions and cold joins.
- Lower assembly p95 and maximum on representative cold and warm replay.
- A repeatable increase in sustained decided rate under the calibrated load.
- Eligible-candidate retention and queue age reported alongside throughput, so faster processing does not conceal a worse selection outcome.

F3 does not have to wait for every stability investigation to finish as **offline work**, but I would not attribute a live improvement to it during unresolved restart churn.

**Third, re-evaluate the intake queue with the faster core.** The evidence does not support deploying Step 2b as a standalone capacity fix: it missed its calibrated bars, and the shared core limits both paths. The buildable queue objective is **bounded age and explicit, early shedding**, not a promise to process every arrival. The Rust intake may provide that property, but its one-second cap also discards opportunities; evaluate it jointly with the measured core capacity and selection policy.

Use common-input replay and representative bursts to compare the combined path against the incumbent on decision parity, queue-age distribution, fresh eligible retention, shed reasons, and downstream pricing and quoting outcomes. A queue change earns its place if it improves useful, timely flow or makes overload behavior safer and more predictable—not merely because its queue is shorter. Do not revive the <10% shed target as an assumed achievable outcome without a capacity calculation against actual arrival rates.

**Finally, consider Rust cutover at the gate on its own evidence.** F1 should correct the mislabeled harness budget now; F2 is a cutover parity item. Neither is evidence of a production journal defect. A cutover needs separately recorded quote-path results as well as abstain-path parity, bounded queue age, and a stable restart plan. The reported 860/860 jointly decided frames do not by themselves establish parity for frames shed by one path or prove quote-path behavior. A Jan 2 deadline is not evidence: if the required checks are absent, the decision should remain unproven.

### Q3. Instrumentation exceptions

I endorse **both A and B**, with **A first** because venue survival by age band is the more direct missing input to the T_fresh decision. In particular, no direct evaluations exist in the 25–45-second band, so neither the transfer estimate nor the volume of arrivals justifies raising the freshness bound.

B is valuable because it can test whether shed flow resembles evaluated flow and identify potentially candidate-bearing segments. Its output should be described as **counterfactual scoring**, not observed quote or fill yield: scoring still depends on reconstructible market inputs and decision-time state, and does not establish that the RFQ remained open.

Before either exception is deployed, verify on traced cases that the watch and writes are bounded, that events join and reconcile correctly, and that the added volume does not degrade the intake or journal path. For A, define what happens across restarts and when a deletion is never observed; otherwise missing deletion timestamps could be mistaken for survival. Spec C is useful housekeeping but should not gate A or B.

The immediate decision for Luc is thus whether to authorize the narrowly scoped **A/B instrumentation** and **F3** exceptions. In parallel, investigate restart causality and correct the harness budget. The $25 canary needs a stable, interpretable read before its effect can be judged.
