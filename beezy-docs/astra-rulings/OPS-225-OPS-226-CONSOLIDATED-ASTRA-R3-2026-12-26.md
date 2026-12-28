# Astra round-3 consolidated ruling — OPS-225 and OPS-226

**Neither arm is signed off. Neither is launch-ready on this packet.**

| Scope | Verdict |
|---|---|
| Shared layer | **NOT SIGNED OFF** |
| OPS-225 S1 — CODE | **NOT SIGNED OFF** |
| OPS-225 S1 — LOGIC | **NOT SIGNED OFF** |
| OPS-226 S2 — CODE | **NOT SIGNED OFF** |
| OPS-226 S2 — LOGIC | **NOT SIGNED OFF** |

The round-2 changes address several specific defects. In particular, last-look event identity is checked, missing S2 receipt anchors decline, status clocks are sampled after polling, S1 rejects post-tip close captures, and S2 checks startup recovery before arming. Those changes deserve credit. They do not establish the terminal-evidence, expiry, and independent-reconciliation properties described below.

This is a ruling on the supplied packet. I have **not** independently run the reported 357 tests, verified the hashes, inspected the omitted frozen bodies or complete service unit, or reproduced the demo probe. Fixture tests establish behavior for their fixtures; they do not establish venue pagination, latency, fee, or settlement guarantees.

Luc’s decisions remain in force: S1’s reduced estimand and descriptive read are approved; the frozen 35% criterion and accumulated-fill halt definition stand; the S1-CLV gate is superseded for S2; objection 19’s replacement is unapproved; and the $500 wording remains Luc’s decision. The watchdog is built but not installed. This ruling does not launch, fund, install, or unpause either arm.

## Shared layer — NOT SIGNED OFF

### Confirmation timing

The mandatory receipt anchor and 2.5-second call budget improve the implementation. The half-second allowance is nevertheless **unmeasured**, and the clock starts at receipt rather than venue acceptance. A boundary check before the transport call does not establish when confirmation reaches the venue. The demo’s three-second timeout does not measure acceptance-to-receipt plus outbound latency under production load.

**Replacement:** retain the monotonic anchor and fail-closed behavior; instrument acceptance-to-receipt and call-to-venue latency and set the call deadline from a measured, conservative end-to-end budget. If the budget cannot be supported, decline rather than claim a venue-timed guarantee.

**Measurement:** compare venue acceptance and confirmation timestamps with socket receipt and transport-call timestamps under normal and stressed traffic, including queue and network delays. Report late or missed confirmations and the latency distribution used to set the margin.

### TTL and watchdog

The in-process sweep is a useful primary cancellation attempt. It cannot operate while its runner is hung. The watchdog backstop waits until **more than 12 seconds** from its journal anchor before attempting deletion: a 10-second TTL plus two-second grace, followed by up to another sweep interval and processing/network delay. Its reported `delete_latency_s` is creation-to-**delete initiation**, not deletion-to-terminal latency or proof of expiry at ten seconds. The unit specifies a two-second interval; the Python default remains five seconds.

The watchdog is also unable to identify a venue-created quote whose ID was never persisted, and it neither establishes complete pagination nor reconciles executions and terminal outcomes. The arm’s recovery is unavailable while that arm is dead or hung. Restricting deletion to proven successor ownership protects the control arm, but leaves the ambiguous-send case unresolved.

**Replacement:** use durable, uniquely attributable send intents and a supervised account-aware recovery process that can resolve ambiguous sends from complete venue history without guessing control ownership. Keep exposure reserved until cancellation, expiry, or execution is authoritatively reconciled. Schedule cancellation early enough for a measured service objective consistent with the frozen TTL; retry and alert on failures.

**Measurement:** kill or hang each runner at every intent/create/ack persistence boundary, with concurrent control traffic. Reconcile all pages of venue quotes and executions, and measure quote age at delete initiation, delete-to-terminal time, expiry lateness, rate limits, and control impact. Demonstrate the watchdog’s actual supervised installation before relying on it.

### Status and tape checks

The event-identity checks and post-poll clock ordering address the named round-2 paths. REST market status is still a lifecycle guard, not a scratch oracle: an active market may not reflect scratch-relevant information, and polling has propagation latency.

There is also a final-snapshot issue: both arms calculate price and adverse movement from an initial qualifying book set, then may remove books during final age revalidation without recomputing the median, basket fair, or adverse-move check. If at least three books remain, the decision can use a median containing a book that has aged out.

**Replacement:** at the final check, construct one immutable set of qualifying constituents, recompute per-leg medians, adverse moves and basket fair from that set, and validate statuses and deadline at the transport boundary. Continue to describe scratch coverage as limited to the available status input.

**Measurement:** use advancing clocks and four or more books so a price-moving book ages out during sequential polling while three remain; compare the confirmed decision with an independent reconstruction. Also measure closure and scratch-information propagation on the venue.

## OPS-225 S1

### CODE — NOT SIGNED OFF

**Kill recovery still treats absence as terminal evidence.** `run_kill_recovery` now retains exposure on the tested fetch exceptions, and its absent rounds span 120 seconds. But it still cancels after a successful delete and absent open/executed listings, and it marks a no-ID uncertain send unsent after repeated absence. The packet does not establish complete pagination or that an empty result rules out delayed execution. Waiting longer does not itself prove absence. The named grace test confirms the release behavior; it does not prove it is safe.

**Replacement:** retain reservations for uncertain sends and cancellations until authoritative terminal status or a complete, successfully paginated quote and execution history establishes the outcome. Book execution evidence before releasing exposure; persist and escalate unresolved cases.

**Measurement:** replay failed and truncated pages, delayed execution records, execution during delete, missing venue IDs, restarts and repeated absent scans. Reconcile every released reservation to the venue record.

The close selector’s new strict pre-tip capture check resolves the specific post-tip-capture defect. The accumulated-fill count now includes journal positions and the tested quarantined-fill case.

### LOGIC — NOT SIGNED OFF

The **reduced descriptive estimand remains approved**: the wide window plus the frozen recorded-control stratum in the overlap, reported separately. It does not support a claim about unrestricted overlap quoting.

The read is more candid when venue reconciliation is absent, but its proposed reconciliation compares only **aggregate execution count and aggregate net cash**. Matching totals can conceal a missing execution offset by an extra one, or offsetting cash errors. Other favorable sub-verdicts can still be returned while venue integrity is inconclusive.

**Replacement:** ingest a complete venue inventory with durable execution, quote, settlement and cash identifiers; match records individually, report unmatched items and gate claims of complete population or settlement on that reconciliation. Preserve the separate sub-verdicts, but label results local until independently reconciled.

**Measurement:** substitute or omit equal numbers of executions and create offsetting cash discrepancies while preserving both aggregate totals. The read must identify each mismatch and avoid a complete-population claim.

The internal missed-confirm count is correctly labeled a proxy, with the venue-penalty criterion inconclusive. The frozen 35% PnL ratio remains defined only for positive total PnL; gross-loss share is diagnostic, not a replacement. A settlement `met` under the prescribed precision convention does not imply a positive interval lower bound.

### Worked baskets A and B

These are reconstructed **one-contract** calculations with an empty ledger and unspecified gates assumed to pass. They are not evidence of live eligibility, a send, a fill, or settlement.

| Calculation | A | B |
|---|---:|---:|
| Selected-leg product | 0.1537063843 | 0.1621815691 |
| Raw NO fair, \(1-\text{product}\) | 0.8462936157 | 0.8378184309 |
| Raw-fair band; minutes to earliest start | Primary; 424.26 | Primary; 834.93 |
| Nearest tick before reserve | $0.85 | $0.84 |
| Reserve, time out \(>120\) minutes | $0.010 | $0.010 |
| Fair less reserve | 0.8362936157 | 0.8278184309 |
| Floor to $0.01 tick | **$0.83** | **$0.82** |
| Quote minus raw fair, rounded | −$0.0163 | −$0.0178 |
| Fee reserve, \(\lceil0.07p(1-p)\rceil_{0.0001}\) | \(\lceil0.009877\rceil=\$0.0099\) | \(\lceil0.010332\rceil=\$0.0104\) |
| Worst loss, \(p+\text{fee}\) | **$0.8399** | **$0.8304** |
| NO-win cashflow, \(1-p-\text{fee}\) | +$0.1601 | +$0.1696 |
| YES-win cashflow, \(-p-\text{fee}\) | −$0.8399 | −$0.8304 |

Both calculated worst losses fit the $1 per-quote cap, conditional on the assumed one-contract execution and fee reserve. The supplied inputs do not establish the other gates.

A’s individual quote-time leg probabilities are unavailable, so its historical leg CLV cannot be reconstructed.

For B, the banked movements are:

- MIA: \((0.3310215954-0.3382301592)\times100=-0.72085638\) cents.
- LAL: \((0.4899425638-0.5427309391)\times100=-5.27883753\) cents.
- Arithmetic mean: \((-0.72085638-5.27883753)/2=-2.999846955\) cents per leg.

That is **not a valid complete close**. LAL’s aggregate observation was 1,438.26 seconds before tip, outside the 900-second limit, and MIA’s constituent timestamps were not retained. The observed-leg mean is −0.720856 cents only if MIA independently qualifies.

For B, the pre-fee settlement statistic would be \(1-0.8378184309=+0.1621815691\) for a NO win, or \(0-0.8378184309=-0.8378184309\) for a YES win. Neither outcome is established.

## OPS-226 S2

### CODE — NOT SIGNED OFF

**Recovery can still release exposure without terminal evidence.** The closed-ledger startup defect is fixed, startup checks `all_terminal`, and periodic recovery now runs without a kill when reservations exist. Those gates depend on the recovery result being sound. It is not yet sound: `_venue_quote_lookup` calls status listings without demonstrated complete pagination, and the cancel-pending and uncertain-send paths release on a successful scan returning no row after deletion. Intent, orphan and uncertain-send paths also treat repeated absence plus grace as proof.

S2 additionally marks a last-look decline `Q_DECLINED` and releases the reservation immediately. The demo says a non-confirm cancels at acceptance plus three seconds; the packet does not establish terminal cancellation at the instant of the local decline or reconcile a possible intervening venue event.

**Replacement:** retain the reservation through a declined acceptance until authoritative terminal cancellation or execution evidence arrives. For all recovery paths, require authoritative terminal status or complete paginated history with an established completeness boundary; keep ambiguous cases reserved and disarmed.

**Measurement:** replay partial pages, delayed history, a delete/acceptance race, local decline before venue timeout, execution during cancellation, and restart at each state transition. Verify that no reservation is released before terminal evidence and every execution is booked.

**Settlement is not independently reconciled.** `settlement_sweep` can reconstruct an outcome from leg results, write a local settlement, call local cash reconciliation, and pass the resulting cashflow into the risk ledger. Thus the assertion that ambiguous positions always remain reserved is too broad: a locally reconstructed result can settle and release them without an independent basket settlement and cash comparison. Allowed leg misses and voids require authoritative treatment.

**Replacement:** ingest authoritative basket settlement and cash records with durable identifiers, including fee adjustments, voids and leg-miss rules. Keep the position open and reserved when the basket result or cash is missing or ambiguous; local reconstruction may be diagnostic.

**Measurement:** reconcile the complete lifecycle to venue statements across voids, allowed misses, delayed fees, partial records and restarts; inject a locally plausible but venue-different result and verify exposure remains reserved.

### LOGIC — NOT SIGNED OFF

**The $500 maximum remains conditional.** Headroom reservation is useful under its quantity and fee assumptions. Read-back and deletion occur after creation, and the submitted anomaly fixture permits an execution larger than the pre-bound before a halt can react. Five demo executions support the observed behavior in those cells; they do not establish a universal maximum or measure the maker fee. Whether Luc changes the preregistered wording is his decision; this ruling does not change it.

**Replacement:** if a hard maximum is required, obtain a venue-enforced pre-acceptance quantity or collateral limit, or reserve against a demonstrated enforceable upper bound before creation and retain exposure throughout cancellation. Otherwise state explicitly that the maximum depends on the quantity and fee bounds holding, subject to Luc’s decision.

**Measurement:** measure create-to-read-back, acceptance and delete-to-terminal races, actual maker fees, and simultaneous executions; compare maximum realized loss with reserved headroom. Establish the enforceability and scope of any venue limit.

**The projection and safety read can still overstate evidence.** The operating-day change detects missing dates in the journal’s window and includes recorded zero-fill days, but one event per date does not establish availability throughout a day or an independently complete eligible calendar. The S2 read also calls internal confirmation-failure and deadline events “penalties” and can return safety `MET` with no independent venue-penalty evidence. Its integrity `MET` is based on local execution and cash consistency, not an independent venue population.

**Replacement:** freeze an eligible-day definition and reconcile a day-by-day calendar against independent service, availability and slate evidence; make coverage inconclusive when unknown. Label confirm events as a proxy and make the venue-penalty criterion inconclusive without venue evidence. Gate venue-completeness claims on identifier-level reconciliation.

**Measurement:** compare the denominator against service and schedule records for partial outages, stopped services, zero-fill days and restarts; compare proxy events and local executions against complete venue timeout, penalty, execution and cash records.

### Worked target-cost basket cfe38cb1

The retained row has \(T=\$10.00\), raw NO fair \(0.6590190\), four books per leg, 742.4 minutes to earliest start and two distinct game keys. The ticker dates are Dec 26 and Dec 25; actual scheduled start timestamps are needed to establish the same-ET-slate gate. This is a **conditional price and risk calculation**, not proof of eligibility.

1. \(0.603\le0.6590190\le0.90\): primary band. Since \(742.4>120\), the reserve is $0.010.
2. \(0.6590190-0.010=0.6490190\). Flooring to a cent gives **\(p=\$0.64\)**. The tick delta is \(0.64-0.6590190=-0.0190190\), or −$0.0190 rounded.
3. Requester counter price is \(1-0.64=0.36\). The frozen planning bound is
   \[
   C_{\text{bound}}=\left\lceil\frac{10}{0.36}\right\rceil
   =\lceil27.777\ldots\rceil=\mathbf{28}.
   \]
4. The fee reserve is
   \[
   \left\lceil0.07(28)(0.64)(0.36)\right\rceil_{0.0001}
   =\left\lceil0.451584\right\rceil_{0.0001}
   =\mathbf{\$0.4516}.
   \]
5. Planned worst case is
   \[
   28(0.64)+0.4516=17.92+0.4516
   =\mathbf{\$18.3716}\le \$25.
   \]
   With an empty ledger, this fits the $200 concurrent and $100 per-game limits, charging $18.3716 to concurrent exposure and to each game during reservation.
6. The row does not determine actual count. Venue read-back is required, preserving fractional hundredths. For read-back count \(C\), calculate \(0.64C+\text{fee bound}(C,0.64)\). A count above 28 or worst case above $25 triggers deletion and an integrity halt; unavailable read-back triggers deletion while exposure is retained pending reconciliation.
7. For actual executed count \(C\) and actual maker fee \(F\), NO-win cashflow is \(0.36C-F\); YES-win cashflow is \(-0.64C-F\). The actual maker fee remains unmeasured. An unfilled quote needs client-side cancellation; venue expiry cannot be assumed.
