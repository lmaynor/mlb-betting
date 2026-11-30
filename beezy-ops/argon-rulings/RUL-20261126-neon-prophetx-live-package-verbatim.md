# RUL-20261126 — Neon review of the MAK-04 ProphetX live two-sided quoting package

Source: Gemini web app, Neon High (picker verified "Deeper analysis — 4 Neon", High), new chat https://gemini.google.com/app/65ec6164bbc402ef ("ProphetX Quoter Code Review and Gate Decision"), run Nov 26, 2026, 3:31–3:39 PM CT. Consult pack: the MAK-04 design as built, verification results, dry-run evidence, and the memo's six open items. Verbatim below; source-citation chips appeared inline in the page next to the fee, quantity, settlement, balance, and ladder passages.

---

Verdict as a dark build: Conditional pass — safe to keep dark and advance to sandbox and venue verification, but DO NOT enable live trading until four code-level blockers are fixed alongside your checklist. The defensive scaffolding is strong: three-tier client isolation, construction-time order guards, fail-closed storage flags, zero existing-file regressions, and disciplined fencing of unverified venue semantics. The gaps that should block enablement are not plumbing carelessness — they are live microstructure traps (a 60-minute passive TTL with no drift-cancel or model-staleness gate), a likely dimensional bug in the fee-drag gate, and missing crash-recovery and resettlement state handling.

## Rulings on Open Items

### 1. Spread floor vs. market reality

Ruling: Reject (c) now. Adopt (b) at 1.0c for initial live validation — but only after adding cancel-on-drift protection, and do not expect pure passive spread capture to scale on main rungs.

- Why not (c) (near-main / alt rungs) now: Alt lines run 2–6c wide because key-number sensitivity and adverse selection are higher. Quoting them off book-mid is circular and loses to sharper takers; quoting them off a main-rung model extrapolates unvalidated tail probabilities. Treat alt-rung pricing as a separate Phase 2 modeling project, not a config lever to unlock volume on a dark build.
- Why not (a) (1.5c floor): At 3 of 72 views (4%), you starve your live test of fills and cannot validate execution, reconciliation, or adverse selection. Worse, the 4% of main-rung books wider than 1.5c are disproportionately stale, thin, or pending injury news — concentrating toxicity rather than avoiding it.
- Why (b) (1.0c floor) requires a microstructure caveat: On a 1.0c-wide book centered at fair (0.495 / 0.505), quoting fair - 1.0c (0.490) puts you 0.5c behind top-of-book on both sides. Passive retail flow will fill the $25+ ahead of you; you will mostly get filled when the market moves against you (adverse selection). That means the 1.0c floor is not a profit lever — it is a validation lever. Use it to prove the pipeline (fills, settlement, reconcile, STOP), not to prove the edge. Do not scale size or lower the floor to 0.5c until you have measured live fill rates and adverse selection on at least 20–30 settled markets.

### 2. Fee model conservatism

Ruling: Keep the one-sided conservative model both pre-verification AND during initial live trading.

External verification note: ProphetX's CFTC-certified fee schedule (August 14, 2026) lists 2% of net profits per market. Still verify directly on your account, because ProphetX's November 2026 changelog also distinguishes adjusted_maker_price and adjusted_taker_price.

Critical units check on fee_rate * (1 - p): For a buy at probability price q = p − δ (true probability p, probability offset δ = 0.01, fee rate f = 0.02):

- Per $1 of payout (probability space): Gross edge is δ. Exact one-sided expected fee drag is f·p(1−q), which peaks at 0.25f = 0.5c at p = 0.50, not 1.0c.
- Per $1 staked (ROI space): Gross edge is δ/q. Exact one-sided expected fee drag is f·p(1−q)/q ≈ f(1−p). At p = 0.50, q = 0.49, gross ROI is +2.04% and fee drag is −1.04%, leaving +1.00% net ROI.
- The trap: If your evaluator compares fee_rate * (1 - p) (stake space) directly against offset = 0.01 (probability space), it mixes units and overstates fee drag by a factor of 1/q (2x at 50/50, 4x at 25/75), falsely dropping every underdog and coinflip. Verify both sides of the inequality live in the same space: δ > f·p(1−q).

Post-verification rule: Even after confirming per-market netting, do not switch to assuming two-sided netting. Instead, gate on a measured live two-sided completion rate ρ (starting at ρ = 0 until 50+ settled live markets prove otherwise): d_eff = (1−ρ)·d_one-sided + ρ·d_netted-pair

### 3. Quantity semantics (fenced, assumed USD stake)

Ruling: Good fence. Note that ProphetX's Direct Link API documentation defines quantity as US dollars risked (rounded half-up to 2 decimal places, $1 minimum), while other v4/FIX paths expect contracts — so your sandbox proof must hit the exact path your live client uses.

Before trusting the current path or any rework to contracts/shares, require four guards:

- Typed unit boundary: Wrap quantities in explicit domain types (StakeUSD vs. Contracts) across the client, evaluator, and exposure book — never pass raw floats/decimals across layers.
- Non-50c sandbox round-trip proof: Submit a minimal sandbox order on both a favorite (~75c) and an underdog (~25c) and reconcile balance_before - balance_after against order.quantity and order.price to prove stake vs. contract semantics unambiguously.
- Pre-accounting venue rounding: Apply exact venue rounding (round-half-up to $0.01, enforce $1.00 floor) inside the evaluator before reserving exposure so local accounting matches submitted order quantities exactly — do not round only at submission.
- Live exposure-divergence kill switch: On every reconcile cycle, assert local locked exposure matches the venue's open-order exposure within $1.00; fail closed to STOP on divergence so a unit error cannot compound past order #1.

### 4. Settlement payload mapping (normalized rows seam)

Ruling: Clean architectural seam, but incomplete against real ProphetX settlement behavior. Harden the adapter before enablement:

- Strict fail-closed adapter validation: Because the raw payload is unguessed, any missing key, null amount, unknown enum, or negative balance must reject the row and freeze the market (or stop the quoter) rather than clearing committed risk. Log raw payloads alongside normalized rows.
- Resettlement and in-place mutation support: ProphetX's API documentation warns that fill rows are rewritten in place and can be corrected, with resettlement possible. If your sweep marks settled orders immutable on first sight, corrections and voids will silently corrupt P&L and inventory. Key your sweep state on (order_id, tx_id) and support delta re-adjustments on previously settled orders. Also honor the reporting last_synced_at watermark before treating reconciliation as final.
- Full non-terminal / abnormal state coverage: Normalized rows must explicitly handle push (stake returned, zero fee), void (refunded), wiped (engine-cancelled on live transition, self-match, or ALO crossing — note ProphetX returns no reason field for wiped), and invalid (activation-time balance failure).

### 5. Mixed drop-reason attribution

Ruling: Not cosmetic — it corrupts post-hoc grading and cap-sizing analysis. Fix it before enablement.

Collapsing two distinct side drop reasons into one market-level string via inventory cap > aggregate cap > minimum stake breaks replay diagnostics. If Side A hits aggregate cap (portfolio constraint) while Side B fails fee_drag or min_stake (market profitability constraint), logging only aggregate cap falsely marks an unviable two-sided market as "capital-constrained," inflating your estimate of returns to scale. Fix: Keep the top-level summary reason if convenient, and add per-side fields (side_a_status, side_a_reason, side_b_status, side_b_reason — or full failing-gate lists per side) to every JSONL row. The pure evaluator already computes both sides, so this is a logging-only change — but do not collect live grading data until it lands, or you will mis-attribute cap pressure as unprofitability.

### 6. Balance default ($200 baseline before start() read)

Ruling: Not airtight. Remove the $200 default completely from production paths.

Three holes exist when a non-zero default sits in live code:

- Exception / fallback leak: If the initial balance read throws, times out, or returns a partial payload, the quoter silently proceeds with $200 phantom capital against a $0 or underfunded account. In production-orders mode, initialize balance = None, fail closed if start() cannot fetch a live balance, and pass $200 strictly as an explicit fixture in offline/dry-run code.
- Structural ordering vs. convention: Do not rely on start() merely calling get_balance() before the loop. Assert balance is not None and balance_age <= max_age inside the submission gate itself so no refactor or reconnect path can bypass it.
- Mid-session drift: ProphetX validates cash balance at order activation (not submission), marking shortfalls invalid with no reason field. Refresh available cash periodically (and after fills/settlements) and cap effective quoting capacity at min(aggregate_cap, available_cash - buffer).

## Unlisted Flaws That Should Block Enablement

### Blocker A: 60-minute TTL with no cancel-on-drift, no model-staleness gate, and no T-15m active pull

This is the largest live-PnL risk in the package.

- Stale quotes vs. 240s book gate: Skipping books older than 240 seconds does nothing to protect a quote already resting for 59 minutes. If fair moves 1c in that hour, your resting order is now a free option. Add cancel-on-drift (cancel and re-evaluate when |resting_price - target_price| >= 0.5c–1.0c or if resting_price approaches/crosses updated fair), a 60-minute TTL turns your book into free optionality for informed takers.
- Broken interaction with inventory skew: Because "a market with resting quotes is never re-quoted," once a quote rests, inventory can build on one side and the quoter cannot apply the 0.5c inventory skew right when you need it most.
- Unchecked model-snapshot age: Live mode refuses to start without a model snapshot file, but the spec mentions no maximum age for that snapshot. A stale model (e.g., from yesterday's slate) silently misprices every quote.
- No explicit T-15m cancel sweep: A quote placed at T-20m with a 60-minute TTL remains live across T-15m into the in-play window, when spreads widen, news breaks, and your pregame model is invalid.

Required fix: Enforce model_snapshot_max_age on every cycle (cancel open quotes if stale); add cancel-on-fair-drift (and cancel/re-evaluate remaining quotes when a fill changes inventory, rather than freezing the market); and add a hard T-15m cancel sweep.

### Blocker B: Discrete price-ladder snapping & ALO rejection handling

ProphetX's matching engine uses an integer American odds ladder (get_price_ladder, with no values between -100 and +100). Computing continuous probability targets (fair - 0.01, skewed by 0.5c) requires conservative rounding onto valid ladder ticks (strictly away from fair, lowering implied probability). If you submit unrounded continuous prices, the venue will reject them — or worse, round them toward fair, silently erasing your edge. Because ALO orders that cross the book are silently wiped without a reason field, you need explicit handling of wiped / invalid transitions in the exposure book plus a circuit breaker that trips STOP on repeated unexplained wiped / invalid bursts.

### Blocker C: Crash-recovery / startup exchange hydration & idempotency keys

The design tracks open quotes and filled-unsettled inventory in an exposure book, but specifies no startup hydration from the venue. If the process crashes, restarts, or redeploys mid-slate with resting orders already on ProphetX, start() will assume zero open exposure, re-quote the same markets, violate no stacking, double-quote live markets, and breach the $50 aggregate cap.

Required fix: On start(), pull all live open orders, open positions, and current cash balance from ProphetX before the first evaluation cycle, rebuild the exposure book from venue truth, and assign deterministic client_order_id values (e.g., derived from market_id + side + cycle) so network timeouts cannot trigger duplicate submissions on retry.

### Non-blocking items (note now, fix before scaling past $50 cap)

- Sequential STOP cancel latency: Canceling one-by-one at 1.2s pacing takes ~12 seconds at $50 cap (10 orders) — survivable now, dangerous at $500+. Verify whether a bulk cancel or cancel-all endpoint is enabled on your key tier.
- Unpaired leg failure: With 1.2s spacing between Side A and Side B submissions, a cap/rate-limit/ALO failure on one side can leave a one-sided naked position. Add an atomicity guard: if the second leg fails, immediately cancel the first or reduce the pair to a single-side quote only when the single-side EV still clears all gates.
- Market fee-regime guard: Confirm during venue verification whether any Game Lines market can switch to a different fee regime (e.g., per-contract or taker-only) that would invalidate the 2% netting assumption.

## Pre-Enablement Gate Summary

| Gate | Status | Required Action Before Flipping Live |
|---|---|---|
| Dark isolation & test suite | Ready | Keep existing guards intact. |
| Spread floor (Item 1) | Decide / Tune | Set to 1.0c for live validation (reject alt rungs for Phase 1), paired with drift-cancel. |
| Fee gate math (Item 2) | Blocker | Verify/fix probability-space vs. stake-space units (offset > fee_rate * p * (1 - q)); keep one-sided drag until live completion rate is measured. |
| Stale-quote & T-15m controls | Blocker | Add model-snapshot max-age check, cancel-on-fair-drift, and T-15m cancel sweep. |
| Price ladder & wiped handling | Blocker | Snap conservatively to get_price_ladder, re-check EV post-snap, trip circuit breaker on wiped / invalid bursts. |
| Crash recovery & balance (Item 6) | Blocker | Hydrate open orders/positions/balance on start(), remove $200 live default, add deterministic client_order_id. |
| Quantity & Settlement (Items 3–4) | Checklist | Prove stake vs. contract at 25c and 75c in sandbox; handle resettlements, voids, pushes, and last_synced_at. |
| Per-side drop logging (Item 5) | Quick Fix | Log both sides' drop reasons in JSONL before collecting live grading data. |
