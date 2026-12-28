# Astra round-2 consolidated ruling — OPS-225 and OPS-226

**Neither arm is signed off, and neither is launch-ready.**

| Scope | Verdict |
|---|---|
| Shared layer | **NOT SIGNED OFF** |
| OPS-225 S1 — CODE | **NOT SIGNED OFF** |
| OPS-225 S1 — LOGIC | **NOT SIGNED OFF** |
| OPS-226 S2 — CODE | **NOT SIGNED OFF** |
| OPS-226 S2 — LOGIC | **NOT SIGNED OFF** |

The submission makes material progress: it adds event-consistent tape constituents, receipt timestamps, market-status polling, fractional S2 read-back counts, recurring S2 sweeps, headroom reservations, and an independent watchdog implementation. The named tests are useful evidence for their fixtures. They do not establish the end-to-end properties below, and several asserted fixes fail on paths visible in the supplied code.

This ruling is based on the supplied packet. I have not independently run the reported 334-test suite, verified the manifest hashes, inspected the omitted frozen files or service-unit body, or reproduced the demo probe.

Luc’s decisions remain in force. S1’s reduced estimand and descriptive read are approved; the frozen 35% criterion and accumulated-fill halt definition stand. Luc’s redirect supersedes the S1-CLV gate for S2. The demo answers are admitted within their stated limits. Objection 19’s replacement remains open for Luc. Sign-off would not itself launch, fund, or unpause either arm.

## Shared layer — NOT SIGNED OFF

**Event-consistent constituents are an improvement, but identity still needs to be checked at last look.** The direct and complement paths now reject mixed constituent events. However, both arms’ last-look calculations retrieve current constituents by ticker without comparing their `bb_event` to the game saved with the quote. A reused ticker can therefore supply a coherent consensus for a different event at confirmation.

- **Replacement:** require the current constituent event, normalized to the saved game identity, to match each quoted leg before using its prices. Decline on mismatch.
- **Measurement:** replay a ticker reused between submission and acceptance, including out-of-order updates; independently reconstruct the expected event and verify no cross-event confirm.

**The three-second confirmation clock is still not established at the venue.** S1 permits a call up to three seconds after receipt, with no allowance for acceptance-to-receipt or outbound latency. S2 subtracts 0.5 seconds, but the packet does not measure that margin under load; its `handle_event` also manufactures a handler-entry anchor when the receipt stamp is missing. That path can confirm after unaccounted queue delay.

- **Replacement:** carry a mandatory monotonic receipt stamp from the socket boundary, fail closed if absent, and set a conservative call deadline using measured acceptance-to-receipt and call-to-venue latency. Recheck at the actual transport boundary.
- **Measurement:** inject queue, journal, hook, and network delays; compare venue acceptance and confirmation timestamps across normal and stressed traffic, including missing anchors.

**The watchdog is useful but does not establish the ten-second TTL.** It is not installed. With a 10-second TTL, two-second grace and five-second sweep interval, even a healthy sweep can initiate deletion after the stated TTL; network and processing delays add more. It only owns journal rows with a known venue quote ID, so a crash after venue creation but before that ID is persisted leaves a quote it cannot identify. A successful delete is logged, but terminal status and executions are not reconciled by the watchdog. Account contention, pagination and one-writer operation also remain unmeasured.

- **Replacement:** supervise an account-aware watchdog that can resolve ambiguous sends using durable intent and complete venue history, retain ownership and exposure until terminal reconciliation, alert and retry failures, and enforce a measured expiry service objective consistent with the frozen TTL. Do not touch control quotes.
- **Measurement:** kill or hang each arm at every create/ack journal boundary under concurrent control traffic; reconcile all venue pages, quotes and executions, and report deletion-to-terminal latency, expiry lateness, rate limits and control latency.

**Market-status polling is an available guard, not a scratch oracle.** A market can remain active despite information relevant to a scratch, and polling has latency. S2 additionally samples its status-check clocks *before* fetching status; a real provider that stamps the response after the request can appear future-dated and decline healthy quotes. S1’s per-leg checks do not recheck the first status after later polls and journal work.

- **Replacement:** timestamp each completed response, validate all statuses against a fresh clock immediately before confirmation, and fail closed if the status or identity is unavailable or too old. Describe the residual scratch limitation explicitly.
- **Measurement:** exercise live-clock multi-leg polling, closure during sequential polls, delayed/unavailable responses and venue status propagation on demo.

## OPS-225 S1

### CODE — NOT SIGNED OFF

**Kill recovery can still release exposure without terminal evidence.** In `run_kill_recovery`, an executed-list exception becomes an empty list. After a successful delete and an absent open listing, that empty result permits cancellation. The repeated-absence path also uses open-list absence and quote age; two rounds can occur immediately, and neither proves a quote did not execute or disappear from an incomplete page. The no-ID uncertain-send path has the same issue.

- **Replacement:** preserve every reservation until authoritative cancellation/expiry or a complete, successfully paginated execution and quote-history reconciliation establishes the terminal outcome. Book executions before release; persist unresolved cases and escalate. A time grace may govern retries but is not proof of absence.
- **Measurement:** replay failed and truncated executed lists, pagination, execution during delete, missing venue IDs, rapid repeated rounds and restarts; reconcile every reservation to venue evidence.

**The close selector can accept a post-tip capture.** S1’s `_is_valid_pregame_obs` checks constituent observation times but not `capture_ts`. A capture made after tip using old constituent timestamps can outrank a genuinely pregame capture.

- **Replacement:** require capture before the applicable start, as well as event identity, qualifying book evidence and the conservative constituent-age rule; select the latest capture satisfying all conditions.
- **Measurement:** replay valid pregame followed by post-tip captures with pre-tip source timestamps, changed book membership and delayed game-start signals.

### LOGIC — NOT SIGNED OFF

The reduced descriptive estimand is coherent and remains approved. The read still cannot establish all its claimed completeness:

- S1’s read starts from local executions and positions, not an independently reconciled venue execution population. Its integrity verdict can be `met` without venue reconciliation. Missing local records are invisible.
- The CLV halt trigger uses `fills_accounting()["fills_total"]`, which excludes quarantined prints and depends on the CLV store rather than all accumulated journal fills. Thus 20 accumulated fills with quarantined or absent prints need not activate the frozen count trigger.
- The safety field named `missed_confirm_penalties` is an internal proxy, not a measured venue penalty. It cannot establish zero venue penalties.

**Replacement:** reconcile a complete venue execution and cash inventory to journal records before favorable read verdicts; count accumulated fills from reconciled execution evidence for the frozen halt trigger, report excluded observations and handle an unavailable mean as an explicit integrity condition. Label internal missed-confirm evidence as a proxy and leave the venue-penalty criterion inconclusive when venue evidence is unavailable. **Measurement:** remove or corrupt local executions and prints, vary quarantine at the 20-fill boundary, and compare acceptance, timeout and penalty records against venue evidence.

The settlement point criterion and interval are now separately reported. A `met` result under the prescribed precision convention does **not** imply a positive interval lower bound. The 35% PnL ratio remains defined only when total PnL is positive; gross-loss share is diagnostic, pending Luc’s decision.

### Worked baskets A and B

These are reconstructed one-contract examples with an empty ledger and unspecified gates assumed to pass. They are not evidence of live quotes or fills.

| Calculation | A | B |
|---|---:|---:|
| Selected-leg product | 0.1537063843 | 0.1621815691 |
| Raw NO fair: \(1-\text{product}\) | 0.8462936157 | 0.8378184309 |
| Raw-fair band; minutes to earliest start | Primary; 424.26 | Primary; 834.93 |
| Nearest tick before reserve | $0.85 | $0.84 |
| Reserve, because time out \(>120\) minutes | $0.010 | $0.010 |
| Fair less reserve | 0.8362936157 | 0.8278184309 |
| Floor to $0.01 tick | **$0.83** | **$0.82** |
| Quote minus raw fair, rounded | −$0.0163 | −$0.0178 |
| Fee reserve \(\lceil0.07p(1-p)\rceil_{0.0001}\) | \(\lceil0.009877\rceil=\$0.0099\) | \(\lceil0.010332\rceil=\$0.0104\) |
| Worst loss \(p+\text{fee}\) | **$0.8399** | **$0.8304** |
| NO win \(1-p-\text{fee}\) | +$0.1601 | +$0.1696 |
| YES win \(-p-\text{fee}\) | −$0.8399 | −$0.8304 |

Both worst losses fit the $1 quote cap. The supplied inputs do not prove the remaining book, freshness, identity, transmission or venue gates.

A’s individual quote-time leg probabilities are unavailable, so its historical leg CLV cannot be recovered.

For B, the banked movements are:

- MIA: \((0.3310215954-0.3382301592)\times100=-0.72085638\) cents.
- LAL: \((0.4899425638-0.5427309391)\times100=-5.27883753\) cents.
- Arithmetic mean: \((-0.72085638-5.27883753)/2=-2.999846955\) cents per leg.

This is **not a valid complete close**: LAL’s aggregate observation was 1,438.26 seconds before tip, exceeding 900 seconds, and MIA’s constituent timestamps were not retained. The observed-leg mean is −0.720856 cents only if MIA independently qualifies.

For B, the pre-fee settlement statistic is \(1-0.8378184309=+0.1621815691\) for a NO win and \(0-0.8378184309=-0.8378184309\) for a YES win. No actual settlement is established.

## OPS-226 S2

### CODE — NOT SIGNED OFF

**The normal startup path closes the ledger before querying it.** `main` calls `pre_arm_engine.ledger.close()` and then evaluates `pre_arm_engine.integrity_halted`, whose property reads that closed ledger when the journal integrity flag is absent. A clean startup can therefore raise a SQLite closed-database error before the live loop starts. The submitted loop test bypasses this actual `main` path.

- **Replacement:** evaluate and retain all recovery and halt status while the ledger is open, close it afterward, and refuse arming if recovery is unresolved or incomplete.
- **Measurement:** run the actual `main` startup with clean, halted, orphaned and unavailable-venue fixtures; verify the loop starts only for a fully reconciled clean state.

**Recovery does not consistently gate arming or retain terminal uncertainty.** The startup check ignores `pre_arm_recovery["all_terminal"]`; unresolved intents, uncertain sends or orphan reservations can remain while the loop starts. Normal periodic work calls kill recovery only when killed, so a non-killed ambiguous send or read-back failure need not receive the cross-store recovery sweep. Recovery also treats a successful scan returning no row after delete as cancellation; its scans do not demonstrate complete pagination.

- **Replacement:** keep sends disabled until all startup ambiguity is reconciled; schedule bounded recovery for unresolved states even without a kill; require authoritative terminal evidence and complete paginated history before release.
- **Measurement:** exercise startup and running recovery with absent, incomplete, paginated and failed listings, accepted-before-delete and execution-during-cancel cases, including restart.

**The live last-look path is not demonstrated to confirm healthy markets.** `_check_leg_markets_s2` takes `confirm_wall` and `mono_now` before polling; the normal transport stamps a fresh response after polling, making its age negative and causing a stale-status decline. The supplied test clocks are fixed and conceal that ordering. In addition, tape freshness is evaluated at receipt time rather than the actual last-look time, so delayed handling can use data older than the stated three-second window.

- **Replacement:** sample clocks after each poll and again immediately before confirm; evaluate tape and all market statuses at that final time, with the mandatory receipt deadline.
- **Measurement:** run the real provider with advancing wall and monotonic clocks, delayed sequential polls, queued acceptance and stale tape; verify healthy confirms and stale declines.

**Settlement reconciliation is not shown to be independent venue cash reconciliation.** The sweep reconstructs outcomes from leg results and invokes local `settlement.reconcile_position`; the supplied tests show consistency with locally recorded cash events, not a comparison to complete venue cash and settlement records. Leg reconstruction also needs explicit treatment of venue leg-miss or void rules before it can stand in for the basket’s authoritative result.

- **Replacement:** ingest authoritative basket settlement and cash records with durable identifiers, reconcile them to each execution and fee, and keep unmatched or ambiguous positions open and reserved.
- **Measurement:** compare the full lifecycle with venue statements, including voids, allowed leg misses, delayed fees, partial records and restart.

### LOGIC — NOT SIGNED OFF

**The $500 figure is not established as a hard maximum.** The new headroom check is directionally correct under its assumed count and fee bounds. But read-back occurs after quote creation, and the supplied race test itself books a 40-contract execution after reserving for 29. A larger count, an actual fee above the unmeasured reserve, or premature release can exceed reserved headroom before the halt reacts.

- **Replacement:** retain the frozen pre-bound and read-back chain, but describe $500 as conditional on those bounds unless the venue can enforce a pre-acceptance maximum. If a hard maximum is required, use a venue-enforced quantity/collateral limit or reserve against a demonstrated upper bound before creation; retain exposure through the delete race.
- **Measurement:** measure create-to-read-back, acceptance and delete-to-terminal races, count distributions and actual maker fees; stress simultaneous fills and settlement ordering against the maximum realized loss.

**Operating-day projection remains vulnerable to incomplete operating-day evidence.** The code can record zero-fill days while the loop runs, but it treats any nonempty set of `s2_operating_day` events as complete; outages, missing event days, and the definition of an eligible day are not independently reconciled. It also unions slate dates with operating dates, which can mix different date concepts.

- **Replacement:** freeze and construct a complete eligible operating-day calendar from service/availability and slate evidence, map fills consistently to that calendar, and make the projection inconclusive when coverage is unknown.
- **Measurement:** compare the read’s denominator with a day-by-day independent service, schedule and quote journal, including zero-fill and outage days.

The accumulated-fill trigger and fully observed eligible mean are now implemented as described for S2, including an integrity halt when no eligible mean exists. The maker fee remains a documented known-unknown: a 0.07 reserve exceeds the cited 0.035 coefficient, but the probe did not measure the actual maker charge.

### Worked target-cost basket cfe38cb1

The retained row has \(T=\$10.00\), raw NO fair \(0.6590190\), four books per leg, 742.4 minutes to earliest start and two distinct game keys. The packet identifies ticker dates of Dec 26 and Dec 25; actual scheduled start timestamps are needed to establish the same-ET-slate gate. This is therefore a **conditional price and risk calculation**, not proof of eligibility.

1. \(0.603\le0.6590190\le0.90\): primary band. Since \(742.4>120\), reserve is $0.010.
2. \(0.6590190-0.010=0.6490190\); flooring to the cent gives **\(p=\$0.64\)**. Tick delta is \(0.64-0.6590190=-0.0190190\), or −$0.0190 rounded.
3. Requester counter price is \(1-0.64=0.36\). The planning bound is
   \[
   C_{\text{bound}}=\left\lceil\frac{10}{0.36}\right\rceil
   =\lceil27.777\ldots\rceil=\mathbf{28}.
   \]
4. Fee reserve is
   \[
   \left\lceil0.07(28)(0.64)(0.36)\right\rceil_{0.0001}
   =\lceil0.451584\rceil_{0.0001}
   =\mathbf{\$0.4516}.
   \]
5. Planned worst case is
   \[
   28(0.64)+0.4516=17.92+0.4516
   =\mathbf{\$18.3716}\le \$25.
   \]
   With an empty ledger, this fits the $200 concurrent and $100 per-game limits, charging $18.3716 to concurrent exposure and to each game during reservation.
6. Actual count is not determined by the row. Venue read-back is required. Preserve fractional hundredths; compute \(0.64C+\text{fee bound}(C,0.64)\). A count above 28 or worst case above $25 calls for deletion, integrity halt and reconciliation; unavailable read-back calls for deletion while retaining exposure.
7. For actual executed count \(C\) and actual maker fee \(F\), NO-win cashflow is \(0.36C-F\); YES-win cashflow is \(-0.64C-F\). The maker fee is unmeasured. An unfilled quote requires client-side deletion; venue expiry cannot be assumed.
