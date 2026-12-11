# RUL-20261126 — Neon review of the MAK-03 Novig live maker package

Source: Gemini web app, Neon High (picker verified "Deeper analysis — 4 Neon", High — Extra thorough), new chat https://gemini.google.com/app/ea3dfaf32a2aabe8 ("Novig Trading Bot Safety Review"), run Nov 26, 2026, 3:43–3:45 PM CT. Consult pack: the MAK-03 design as built, the NOV-03 paper study context, verification results (full suite 5,654 passed), dry-run proof, the key-ID blocker, and the memo's six open items. Verbatim below.

---

Verdict: PASS as a dark build; HARD BLOCK on live production enablement. The defensive posture is solid—NOVIG_PROD_ARMED=1, pre-network GET-only readonly isolation, fail-closed GCS flags, unset aggregate cap blocking quotes, and clean separation from paper paths make the package safe to keep merged dark. However, the post-placement lifecycle has state-machine holes (UNKNOWN order orphaning, missing crash/restart reconciliation, unspecified active-quote cancellation, and unverified live API parsing) that will leak exposure or feed stale resting bids to sharp flow once armed.

Rulings on Open Items

| # | Item | Ruling | Severity / Action |
|---|---|---|---|
| 1 | Paper ladder coexistence | Keep live dark through Dec 4 checkpoint | Early live only as a tiny, isolated NHL SOG plumbing canary (non-experiment markets) |
| 2 | Control-rung formula | Keep unchanged (fair_floor - study_delta) | Verify conservative tick rounding and dispersion-gate interaction |
| 3 | Dispersion pause (2c) | Acceptable initial guardrail; unvalidated | Audit single-book 0.0 degeneracy; stratify live banked dispersion before scaling |
| 4 | Settlement resolvers | Hard-scope live to NHL SOG only | Enforce market allowlist in config/code until NBA/NFL resolvers land |
| 5 | UNKNOWN exposure & sync | BLOCKER — requires open-order reconcile + watchlist | Reconcile against open orders (not just fills); book pessimistic exposure |
| 6 | Silent boot balance failure | Fix before unattended runs | Emit structured boot-refusal event to JSONL/GCS before exiting |

1. Coexistence with the Paper Ladder

Keep live dark until at least the Dec 4 checkpoint, then promote only rungs that clear their paper bars (with a live adverse-selection haircut).

Prior evidence is too thin for real sizing: 31 settled fills on $5.60 total stake (~$0.18 average stake) establishes plumbing feasibility, not an edge estimate, and paper fills do not price real queue priority or toxic counterparty selection.

Self-impact contaminates the paper experiment: On thin prop books like NHL SOG, a live $5 resting bid changes top-of-book depth and can trigger trades that the paper ladder logs as independent fills, breaking the cleanliness of the Nov 29 experiment.

Narrow exception (plumbing canary only): Pre-Dec 4 live enablement is defensible only to validate real Novig order mechanics (post-only placement, client-ID reconciliation, cancel, NHL SOG settlement), under four hard constraints:

NHL SOG markets only.

Deepest/safest rung only (3c or control—never 1c or 2c prior to Dec 4).

Tiny aggregate cap ($15–$25 total) and a hard stop after 5–10 lifecycle completions.

Markets quoted live are explicitly tagged and excluded from the paper ladder's statistical tally.

2. Control-Rung Semantics in Live

Keep fair_floor - study_delta unchanged in live. Reusing the exact formula preserves fill-for-fill comparability against paper—which is the only clean way to measure real execution drag (queue loss plus adverse-selection delta) once live fills accumulate.

Two verification checks before enabling the control rung:

Conservative rounding: Confirm the formula always rounds down to Novig's valid bid tick increment, never up.

Dispersion-gate asymmetry: The spec notes that clean rungs pause above 2c dispersion. If the control rung intentionally bypasses the dispersion pause on the theory that fair_floor self-protects, verify that fair_floor requires at least 2 fresh sharp reference books (so a single outlier or stale book cannot drag the floor upward) and is hard-capped at or below consensus fair.

3. Dispersion Pause Coverage (2c Threshold)

2c is a defensible starting guardrail, not a validated optimum—and may be too loose for the 1c rung. If sharp books disagree by 1.8c, bidding at fair - 1c still leaves your resting bid above the lowest sharp book's fair value, inviting immediate sniping. Conversely, on higher-vig props like NHL SOG, a flat 2c cap may choke quote volume.

Before tuning or trusting this gate for live capital, require three pieces of evidence once the Nov 29 ladder starts banking live dispersion:

Degenerate-input audit (code check now): Verify what dispersion returns when only 1 reference book is present. If n_books == 1 evaluates to dispersion == 0.0, the gate silently passes with zero cross-book corroboration. Require n_books of at least 2 (ideally 3) or fail closed.

Trigger-rate distribution: Log p25/p50/p75/p90/p95 of banked dispersion by sport/market and exact block rates at 1.0c, 1.5c, 2.0c, and 3.0c. Because dry-run assumed 0.0 dispersion and hit 99% balance utilization ($247.57 / $250), you currently have zero visibility into true quote throughput.

Bucketed paper EV and markout: Stratify settled paper EV and post-fill price markout by dispersion bucket (0–1c, 1–2c, above 2c) crossed with rung offset. Test whether a rung-relative rule (dispersion less than or equal to offset) outperforms a flat 2c threshold.

4. Settlement Resolver Coverage

Hard-scope live enablement to NHL SOG via an explicit market allowlist in code/config. Do not accept UNRECONCILED with manual review on NBA/NFL, even at $5 caps.

Exposure-book corruption: Either UNRECONCILED fills stay counted as unsettled indefinitely (wedging your aggregate committed cap with zombie slots), or they release exposure without verified PnL (breaking live drawdown and bankroll accounting).

Operational drag: Manual settlement reconciliation on a one-person operation destroys closed-loop verification and contaminates live-vs-paper ladder tracking. Add NBA/NFL to the live allowlist only after their resolvers are wired into the protocol and backtested on settled paper fills.

5. UNKNOWN Placements Booking No Exposure

BLOCKER — fix before any live order, even at $5 caps. There are two coupled flaws here:

Wrong reconciliation target: Reconciling an ambiguous 5xx POST by querying fills alone will almost always return empty for a post-only resting bid, because a newly accepted passive bid sits in open orders, not fills. That turns routine transient 5xxs into false UNKNOWNs.

Kill-switch and cap bypass: Excluding UNKNOWN intents from exposure_book and open_order_map means a live order that actually landed will (a) never be cancelled when you flip STOP, (b) sit unmonitored through injury news or puck drop, (c) escape your aggregate cap, and (d) allow duplicate re-quoting on the next cycle during an API hiccup, multiplying a $5 cap into stacked zombie exposure.

Required fix:

Reconcile ambiguous POSTs against order status by client ID / venue open orders in addition to fills.

If status remains unresolved, pessimistically book full intent cost into exposure_book, block re-quoting that market, and persist the intent to an on-disk/GCS UNKNOWN watchlist that retries lookup and explicit cancel-by-client-ID until a healthy 200 venue snapshot confirms terminal status (CANCELLED, FILLED, or confirmed absent after propagation window).

Add a circuit breaker: 2 or more concurrent unresolved UNKNOWN intents halt new quoting automatically.

6. Boot-Time Balance Failure Silent in Decision Log

Non-blocking for an interactive manual canary, but require a fix before any scheduled/unattended run. Because this is a trivial change (wrap the initial balance read, emit a structured SESSION_START_REFUSED record with exception type/message to JSONL and flush to GCS, then exit non-zero), bundle it with the blockers above so the append-only decision log remains the complete audit trail of every boot attempt.

Unlisted Flaws Blocking Enablement

1. Missing Crash / Restart Startup Reconciliation (HARD BLOCKER)

Nothing in the build spec describes hydrating state from Novig on process start. If the runner crashes (OOM, host preemption, network drop, unhandled exception) with live resting bids on the book, a restarted process boots with an empty open_order_map and exposure_book—re-quoting over its own resting orders, breaching caps, missing fills, and leaving pre-crash quotes live even after STOP.

Required fix: On start(), query Novig for all live open orders and unsettled fills matching the bot's client-ID namespace before entering the quote loop. Best pattern for a passive maker: cancel all resting bot-namespaced orders on boot (clean slate, zero stale post-crash quotes), confirm 0 open bot orders, and hydrate unsettled positions/fills into exposure_book.

2. Missing Active Quote-Invalidation & Pre-Game Cancel Sweeps (HARD BLOCKER)

The spec covers entry gates (fair value, dispersion, cross-ask) and cancel-on-STOP, but specifies no lifecycle management for quotes already resting on the book. On sports exchanges, unmaintained resting bids are pure adverse-selection bait.

Verify or implement four active cancel triggers before live:

Fair-value drift cancel: Cancel resting bids when updated consensus fair drops enough to compress edge below a floor (or cross above fair).

Dispersion-spike cancel: Cancel existing resting clean-rung bids immediately when cross-book dispersion breaches 2c (don't just skip new quotes while old ones sit exposed during breaking news).

Pre-event cutoff sweep: Hard T-minus sweep (e.g., T-15m or T-10m before puck drop) cancelling all resting bids on approaching games so no quote leaks into live/in-play trading.

Max quote TTL + feed-staleness cancel: Cancel all resting quotes if upstream reference feeds go stale beyond a threshold (e.g., 60–120s) or a quote ages past its TTL.

3. STOP and Fail-Closed Flag Transitions Must Cancel Venue-Side (HARD BLOCKER)

Two subtle kill-switch edge cases to verify:

Venue-backed STOP: When STOP fires, fetch open bot-namespaced orders directly from Novig (not just the local open_order_map) and cancel with retry + post-cancel verification that 0 bot orders remain open.

Mid-run unreadable flag: If GCS flag polling fails mid-session and fails closed as stopped, confirm it executes the full cancel-open-quotes path before exiting—not merely halting new quotes while leaving resting bids live. Also confirm flags are polled every loop tick, not only at boot.

4. Unverified Live Venue Plumbing & Unit Semantics (HARD BLOCKER)

Because the corrupted 1-byte API key ID prevented even a read-only balance call, zero live Novig payloads have been parsed by this client. Before enabling the maker loop:

Audit "per-quote cap" vs. "per-quote liability" ($5.00 each): On a binary bid at price p, buying YES/NO has max loss equal to cost (p × Q), whereas laying/selling has liability (1 − p) × Q. Verify Novig's exact order-sizing unit (stake, contracts, or payout) against both fields at extreme prices (e.g., 20c and 80c) so a $5 cap cannot accidentally post a $20 liability or $25 cost.

Verify post-only rejection handling: Confirm a venue post-only cross rejection maps to a clean REJECTED_POST_ONLY (not a 5xx/UNKNOWN branch) and never loops indefinitely on the same crossing price.

Verify per-market no-stacking / fill cap: Confirm the engine will not repeatedly re-quote and re-fill the same market after getting picked off, draining the aggregate cap into a single mispriced line.

Live balance buffer: Dry-run committed $247.57 against $250 (99%). Enforce a live available_balance reconciliation check and reserve buffer alongside the aggregate committed cap.

Required Sequence Before Live Enablement

Fix code blockers (stay dark): Add open-order reconciliation + persistent pessimistic UNKNOWN watchlist, clean-slate boot cancel + unsettled-exposure hydration, active cancel sweeps (drift, dispersion spike, T-minus cutoff, stale feed), venue-backed STOP/unreadable-flag cancel, n_books minimum check on dispersion, hard NHL SOG allowlist, and boot-failure JSONL logging.

Restore API key & run read-only verification: Re-store the valid API key ID; run production-readonly to verify real balance, open-orders, and fills schema parsing.

Run single-order live smoke test: Place one minimum-size deep off-market post-only bid (cannot fill), confirm deterministic client-ID visibility on Novig's open-orders endpoint, cancel it, and confirm clean removal.

Hold for Dec 4 paper checkpoint: Keep the automated loop dark until the Nov 29 ladder produces its first banked dispersion distribution and Dec 4 read (unless executing a strictly isolated, capped NHL SOG plumbing canary excluded from paper tallies).

Want me to draft the exact state-machine spec for UNKNOWN reconciliation and boot hydration?

---

Iggy arbitration notes (Nov 26, 2026, checked against the code before reporting to Luc):
- Item 5 CONFIRMED in code: LiveMakerVenue._reconcile_ambiguous reconciles via fills_for(client_id) only; the venue class has list_open_orders but the ambiguous path never consults it. A landed resting bid would indeed read as UNKNOWN.
- The remaining code checks (boot hydration, cancel triggers, dispersion n_books degeneracy) are queued with the pre-enablement fix pass; none affects the dark posture.
