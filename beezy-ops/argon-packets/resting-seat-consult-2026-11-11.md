# Argon consult packet: resting seat (Part A) + same-player Candidate 2 re-ruling (Part B)

Assembled 2026-11-11. Self-contained: every number Argon needs is inline. Argon has no repo access.

---

## SEND TEXT (paste as the chat message, with this file attached)

Argon, two decisions from Luc's desk, both on the Kalshi desk.

Part A is an architecture consult: we have now PROVEN on the demo exchange that we can post resting limit orders directly on MVE combo tickers (GTC and post-only both work, queue position is readable, cancellation works after a one-line client fix). The RFQ responder seat stays closed on measured evidence (fast-crossing would-fills grade −40.6c; laying at resting prices reproduces +9.0c). We need your design decisions for a resting/posting seat: which market classes first and which never, how quotes are constructed from our fair book, combo resting vs single-market resting order, demo-test sizing and inventory limits, and a pre-registered demo resting test with numeric thresholds and a judgment-date rule. Luc's constraints: demo money only, no production key exists, the profitability gate and any production-key escalation remain Luc's call, and maker fees must be inside the unit economics (note the fee correction in A3: the MVE maker multiplier makes the roundtrip fee at 50c roughly 1.75c, not the ~0.88c base-rate figure).

Part B is a re-ruling request on your Candidate 2 (same-player pairs). Your calibration prong failed at +9.2pp against your ±2pp bar, but our Nov 10 audit showed that failure was measured on a requester-selected population whose marginals are biased by construction; on the full settled-prop universe the same consensus is calibrated (−0.30pp at ≥4 books), and NBA threes specifically reads −5.64pp on the full universe vs +9.94pp in the combo-leg population. Your rho table was not impeached. We ask you to re-rule the calibration prong with a Population-A control: does Candidate 2 advance, under what corrected calibration test (control, bar, sample), and what stays gated on the production key vs decidable now? Your original Nov 13, 2026 judgment date: confirm it or move it, with the corrected test specified either way.

Reply per part in this format: VERDICT / DESIGN DECISIONS (Part A) or RE-RULING (Part B) / PRE-REGISTERED TEST + THRESHOLDS / KILL RULES / EVIDENCE BASIS. Numbers, not adjectives.

---

## PART A — Resting-seat architecture consult

### A1. The seat contrast, measured (why resting, why not responding)

From the Nov 10, 2026 audit of our RFQ analysis (Luc challenged it: "the house always wins"; the audit split the verdict):

- Tape-verified RFQ-window fills (a print ≥ our bid within 10 min of combo creation; 107 of 131 within 60s, median first print 30s, i.e. the RFQ trade itself): **−40.58c/contract, day-cluster 95% CI [−56.1, −26.5], n=131**.
- Fills that crossed only on prints >10 min after creation: **+0.01c [−6.0, +13.7], n=65**. The toxicity is in the RFQ moment, not the prices.
- Laying at RESTING traded prices, fully priced combos, reproduced on the same tape: **+9.0c/contract [+0.1, +16.4]**. Prior passes agree in direction: Nov 2 +10.9c, same-game +12.5c, same-player +5.92c.
- Bounded fills (≥1 unpriced leg) −37.62c [−54.8, −29.5] vs exact-priced fills −8.22c [−16.0, +12.0]: the bounded tail is the worst of the responder book, and it is why your Candidate 1 cap exists.
- Doctrine that survived the audit: the house wins by POSTING the price and letting retail cross it; improvement-quoting inverts the seat. Measured cost of the inversion ≈ 50c/contract (−40.6c at our bid vs +9.0c at the resting price, on their respective populations).

Today's Candidate 1 replay (zero-override, post-#212/#213/#214 code, Oct 16–Nov 1 settled corpus, 207,868 traded combos) is the freshest exhibit of the same contrast, and it is also a caution against over-reading lay-at-market:

- Threshold (i), quotes on ≥80% of the measured SGP pool: **FAIL**, 3,422/8,423 = 40.6% quoted (best alternative reading: 76.9% of the fully-priced SGP pool). The bar was not reachable even under the cap-16 measured config (55.6%); the binding gates are the longshot cap and the cap itself, both deliberate.
- Threshold (ii), capped-cohort (1–3 unpriced legs, quoted) day-clustered lay-at-market ≥ +5.0c: **FAIL at +4.19c [−0.26, +6.63], n=2,611** (day-weighted +0.81c). The 0–3 cohort grades +4.86c; the unconditioned population +6.15c.
- Would-fill on the same primary cohort: **−28.71c [−48.31, −4.42], n=37 fills**. Lay-at-market positive, would-fill deeply negative, on the identical cohort: the seat, not the price, is the variable.
- Your kill rule (cohort ≤ 0.0c → revert cap to 0) was **NOT triggered** (+4.19c > 0.0c). PR #220 (Candidate 1 defaults: SGP on, cap 3, bounded pricing requires an SGP anchor) is open and unmerged; merging is Luc's call and is not assumed by anything in this packet.

### A2. Mechanics, verified (demo test, Nov 11, 2026)

- A member API key CAN post a resting limit order directly on an MVE combo ticker, no RFQ involved. Proven on the demo exchange both ways: plain `good_till_canceled` through our client, and a second order with `post_only: true`. Both rested, both were visible in the UNSIGNED public orderbook (aggregated as the book's only level), both cancelled cleanly; demo balance unchanged ($97.7850), zero fills, zero resting at the end.
- Queue position is observable: `GET /portfolio/orders/{order_id}/queue_position` returned 0.00 for a test order (empty book); a per-market queue_positions endpoint also exists. Our client has no method for either yet.
- Partial-fill observability is structural: order objects carry `initial_count_fp` / `fill_count_fp` / `remaining_count_fp` as separate fields. Not exercised live (test orders never traded).
- Amend exists: decreasing size or changing expiry preserves queue position; increasing size or changing price forfeits it.
- Demo caveat: demo inventory is synthetic and narrow (2,997 active MVE markets, 100% KXMVECROSSCATEGORY, all shard 1, all 2-leg in sample; no sports same-game combo inventory). The mechanism is the generic V2 order API; production enablement for Luc's account class is NOT proven and is exactly what a production key would decide.
- Repo defect found by the test (prerequisite #1): `KalshiClient.cancel_order` sends query param `ticker`; the exchange 404s because V2 cancel auto-routing requires **`market_ticker`**. One-line fix. A resting seat on the unpatched client could post orders it cannot cancel.
- `KalshiVenue` is deliberately IOC-only ("TAKER ONLY: every order is immediate_or_cancel; there is no resting-order path"), so resting is a venue-level addition on top of the existing client: GTC/post-only path, queue-position reads, cancel fix. Read-after-write lag is ~1s: reconciliation must key on `client_order_id`, not on fast empty reads.

### A3. Mechanics from the official docs (Nov 10, 2026 research) + the fee correction

- RFQ quotes are private, two-sided, implicitly for the FULL RFQ size. On acceptance the exchange fills the **earliest open quote at that price on that side**, which can be a different maker's quote. Acceptance is a binding lock, not a fill: combos are High Volatility Markets, **3s confirm window + 1s execution timer**; missed confirms accrue penalties (temporary quote-creation rate limits; no numeric quota published). A confirmed post-only quote whose order would cross at execution is cancelled and counts as a penalty identical to a missed confirm.
- Queue priority: re-sending an unchanged price preserves your place in line; repricing loses it. Both seats reward being early at a price rather than best at the last instant.
- Fees do not decide between the seats on KXMVE: the RFQ quoter and the filled resting maker pay the identical maker fee (KXMVE maker multiplier 2 → **0.035 coefficient**, half the taker formula; ~0.875c max per contract at a 50c price vs 1.75c taker). No fee to cancel a resting order; no penalty regime attaches to book orders. Resting inverts the responder's terms: cancellable any time, no confirm obligation.
- **Fee correction (Nov 11, 2026, from an independent maker witness, ianbtc777's Substack review):** the standard-market maker coefficient is 0.0175 (≈0.44c per side at 50c, ~0.88c roundtrip). On MVE combos the multiplier of 2 doubles that: **≈0.88c per side at 50c, roughly 1.75c roundtrip**. Our resting-seat unit economics had not priced the doubled figure in. Against the +9.0c tape reproduction, 1.75c is material. Any design you return must carry fees inside the unit economics at the MVE coefficient, not the base rate.
- Witness corroboration, graded as self-report: a practicing small maker reports his RFQ fills "regularly land at or below my estimate of fair value" post-fee (matches our −40.6c mechanism finding; his hypothesis is negotiated fee terms, ours is the fill mechanism, and the gate does not depend on his). His only quantified profit was a manual Novig run: $20k+ profit on $500k+ volume (+4% of volume) on a venue with **zero maker fees**; he states no profit figure for his Kalshi bot operation. Fee routing per venue/market class is therefore a design input, not an afterthought.
- Structural fact (Moshrefi 2026, arXiv 2607.14430, ~23M Kalshi moneyline trades, NBA/NHL/MLB, Mar–May 2026): cross-game parlays are **overpriced vs leg-product fair, growing in leg count (2-leg ≈ 0.99×, 10-leg ≈ 1.22×)**, even with legs drawn from the calibrated regime. The parlay product is priced above fair at the venue level; that markup is the poster's side of the market. Caveat from our sweep: trades are not quotes, so the taker edge after the ~7%·p(1−p) fee is smaller than the calibration gap.

### A4. Risk controls available to steal (OSS review, Nov 11, 2026)

From a live (private-source) Kalshi MM write-up and our own review; all three are adopted as candidate controls, your call which are load-bearing:

1. **Reconciliation kill switch:** adopt exchange balance/positions every 30s; any fill that does not match an expected quote trips the kill switch. This is the control for the fill mechanics we cannot model, including queue-priority fills of a quote we did not think was live.
2. **Last look as FULL revalidation:** on any fill-relevant event, re-price with fresh leg prices AND re-check every risk limit, not a price-only check. (The write-up claims a 49 ms median acceptance→confirm across 436 live confirmations; unverifiable, but the discipline transfers to a resting cancel/reprice loop.)
3. **Leg-price velocity rule:** legs "sometimes jump 25–50 cents in a second or two"; suppress or widen quoting while leg prices move faster than a threshold. Our staleness gates cover snapshot AGE, not velocity; this is a different control aimed at the pickoff window.
4. Supporting disciplines from the same review: leg prices recorded at arrival, pricing policy locked before the judged window (judge only post-lock data), and a declined-quotes control diagnostic (realised edge on quotes the taker refused vs accepted, as a pickoff detector). An independent simulator (MIT, real Kalshi books, invented acceptance) also reproduces our qualitative result: naive quoting believed +4.68c, earned −2.84c; correlation-aware −1.04c; correlation+AS-overlay −0.82c. Correlation cuts the loss; it does not flip the responder sign.

### A5. Which fairs the resting book may quote from (post-trims state, Nov 11, 2026)

- **NHL saves (trained model): TRUSTED.** The one proven edge in the book: encompassing/blend c +0.75 (t 7.3), n=7,350, LL better than market; officials gate requires beating the ≥4-book median by ≥3.0pp. (Decay noted: ROI5 +12.2% 2024 → −1.5% 2025; Dec 21 / n=400 decides flagship-or-demote.)
- **NFL hierarchical props: NOT TRUSTED for quoting.** Removed from live serving today (PR #215); the engine lost to the de-vigged median market on every audited stat. Offline rebuild only; nothing resting may be priced off it.
- **NBA assists: out of officials** today; NBA rebounds/threes continue inside the soft-book filter only.
- **NHL trained skater goals/assists/points: display-only** plus an exchange/soft shadow cohort; not official-grade fairs.
- **SGP joints: via the relation-keyed rho table** (PR #214, merged): keys are (relation, stat pair); measured cells carry over unchanged; unmeasured different-player pairs get the measured pooled default 0.081; unmeasured same-player pairs get NO default and fail closed. See Part B for the two measured same-player cells.
- **Consensus fairs in general:** on the full settled-prop universe the consensus is calibrated (−2.95pp overall, −0.30pp at ≥4 books, Population A). The +3 to +5.5pp low bias exists only inside traded combos (Population B) and is requester selection, not a builder defect (audit, Test 1). Quote construction must therefore NOT apply a blanket bias correction to the fairs.

### A6. Decisions we need from you (Part A)

1. **Market classes:** which classes does a resting book post on FIRST (e.g. fully-priced cross-game combo tickers where flow already exists? single markets where our fairs are strongest, i.e. NHL saves-adjacent? SGP-anchored combos?), and which classes does it NEVER post on (bounded/unpriced-leg combos? same-player until Part B resolves? long-leg-count tails?).
2. **Quote construction:** how is a resting quote derived from the fair book (offset from fair in cents, per class; how queue priority changes the offset, given repricing forfeits position; when is amend-vs-cancel-and-repost preferred)? Which fairs from A5 are admissible inputs per class?
3. **Order of build:** combo resting quotes first, or single-market resting first? State the deciding consideration (flow addressability: an RFQ arrives pre-addressed with guaranteed size; a resting combo order only meets flow sent to that exact leg combination, while single markets concentrate flow but face the sharpest books).
4. **Demo-test sizing and inventory:** per-order size, per-market and per-day inventory caps, max open orders, and loss limits for a DEMO-money test whose books are synthetic (cross-category only, near-empty). What can such a test actually measure (fill rate? queue dynamics? adverse selection on fill?) and what can it not?
5. **Pre-registered demo resting test:** exact design, numeric pass/fail thresholds, sample-size or duration rule, and a judgment-date rule. Include the fee load at the MVE coefficient (1.75c roundtrip at 50c) inside every P&L figure.
6. **Escalation evidence:** exactly what measured result, at what threshold, would justify taking a production-key request to Luc (his profitability gate is the decision this feeds; the key itself is his call and no key exists today). Also state what result kills the resting seat outright, the way −40.6c killed the responder seat.

Constraints restated: demo only; no production key exists and none is requested by this consult; no spend beyond existing infrastructure; the three build prerequisites (cancel `market_ticker` fix, venue resting path, queue-position reads) are accepted as the pre-build list and are not part of your design problem.

---

## PART B — Same-player Candidate 2: re-ruling the calibration prong

### B1. Your original terms (quoted back, Nov 10, 2026 directions)

Promotion threshold: "Promote allow_same_player = True to shadow defaults only if the isolated same-player cohort achieves day-clustered lay-at-market P&L >= +4.0c/contract with a 95% lower confidence bound >= -3.0c/contract, joint hit-rate calibration error within +/-2.0 percentage points, and would-fill P&L strictly better than the baseline -21.5c/contract."

Kill criterion: "Keep same-player pairs permanently hard-rejected (allow_same_player = False) for any stat pair where replay lay-at-market P&L is <= 0.0c/contract or where realized joint probability exceeds the Gaussian-copula priced probability by more than +1.5 percentage points (e.g., NBA pts x threes where 1.58x realized lift exceeds Kalshi's ~1.53x market lift)."

Judgment: "November 13, 2026 on the Oct 16–Nov 1 historical replay (~5,642 combos), followed by n = 200 settled same-player shadow quotes once the production shadow recorder is live." Config: `allow_same_player` flag default False; rho 0.70 NBA pts×threes and 0.76 NFL rec_yds×receptions (your packet values) plus a +0.05 rho safety buffer on any pair where realized lift exceeds Kalshi's ~1.53× charge; unmeasured pairs hard-rejected.

### B2. The grade as measured (Nov 10, 2026, missing-evidence run)

Population: 7,386 combos rejected solely as REJ_SGP_SAME_PLAYER out of 88,620 replayed records (your packet figure was ~5,642 of the 76,246 quote-pass pool; universes differ).

- **Lay-at-market prong: PASS.** +5.92c/contract, day-clustered 95% CI [+2.94, +8.41]. Clears your +4.0c bar; the lower bound clears your −3.0c floor.
- **Would-fill prong: PASS on your stated test.** −10.05c [−32.76, +25.57] (71 simulated fills under a same-player-relaxed pricer), strictly better than the −21.5c baseline. Still negative, CI spans zero.
- **Calibration prong: FAIL.** Realized vs copula-predicted joint hit rate, pooled across all measured pairs: realized 0.570 vs predicted 0.478 = **+9.2pp error**, against your ±2.0pp bar. It fails on every pair individually (+6.5pp to +13.5pp; points×threes +8.6pp, points×rebounds +13.5pp, n=3,515 instances).
- Rho table (fresh full-corpus measurement, Gaussian-copula MLE, game-clustered bootstrap): NBA pts×threes **rho 0.70 [0.60, 0.80]**, realized lift 1.47× fresh (Nov 2 study set: 1.58×, the figure in your kill example; the pair sits on the 1.53× flag boundary depending on leg universe). NFL rec_yds×receptions **rho 0.78 [0.70, 0.85]** (refines Nov 2's 0.76), realized lift 1.30×. Market side: Kalshi's implied lift on the one pair with a real 2-leg sample (NFL rec_yds×receptions, n=55) is median 1.53×, exactly the stated average charge, while realized is 1.30×: on lift, Kalshi overcharges this pair. Independent corroboration of the 0.70: the Haber system's latent rho for NBA pts×threes over ~22,500 player-games is +0.65 to +0.71.

### B3. Why the calibration prong, as specified, cannot be scored on Population B (Nov 10 audit, Test 1)

The calibration instances are legs inside traded combos (Population B). The audit priced the SAME consensus builder on two populations, Oct 16–Nov 1, 2026:

| Population | n (unique legs) | Overall bias (realized − fair) | Band 0.35–0.80 | ≥4 books |
|---|---|---|---|---|
| A: every settled prop market, priced pre-commence | 5,919 | **−2.95pp** | −4.66pp | **−0.30pp** |
| B: legs inside traded combos, priced at combo creation | 13,623 | **+3.18pp** | **+5.47pp** | +1.92pp |

- The +9.2pp joint error decomposes into the marginals: on the exact pair instances, mean per-leg marginal bias runs +5.0 to +10.2pp, and across all distinct priced legs in the corpus +6.8pp. The joint error is roughly the sum of two marginal errors fed into the copula, not evidence the rho values are wrong. The realized-rho MLE is fit to outcomes given those same marginals, so **the rho table is not impeached**; the audit states this explicitly.
- The population flip is stat-specific and large: **NBA threes reads −5.64pp in Population A vs +9.94pp in Population B.** Your kill example (NBA pts×threes, via its threes leg) therefore flips sign depending on which population the calibration is scored on. A kill criterion that fires on B alone would permanently reject a pair whose marginals are calibrated on the full universe.
- No mechanical channel explains B's bias (de-vig method, soft-book drag, one-sided hold factor, timestamp leakage each ≤ ~0.5pp; construction audit clean, leave-Kalshi-out verified). B's bias is requester selection: which legs get bundled, and when. One residual suspect stays open: exact-rung strike semantics (B exact-rung band bias +6.79pp vs curve +4.07pp).
- Audit's stated consequence, verbatim in substance: pair-level calibration verdicts drawn from Population B alone, including your "+1.5pp realized-joint-exceeds-copula" kill criterion and the +9.2pp fail, need a Population-A control before they can kill a pair. The promotion case for NBA pts×threes now rests on its lay-at-market (+5.92c pooled cohort) and the A-side control, not on B calibration.

### B4. What we ask you to re-rule (Part B)

1. **Does Candidate 2 advance?** Given lay-at-market PASS, would-fill PASS-on-your-test, and a calibration prong whose failure is attributable to population selection rather than to rho: state the disposition per pair (NBA pts×threes; NFL rec_yds×receptions), not just pooled. If a pair advances, to what: shadow defaults with `allow_same_player = True`, or a narrower state?
2. **The corrected calibration test:** specify it exactly. Name the control (our proposal: score realized-vs-copula joint error on Population-A instances, i.e. same-player pairs drawn from the full settled-prop universe priced pre-commence, not from traded combos; or score the B instances on bias-corrected marginals), the bar (does ±2.0pp survive, and against which quantity: raw joint error, or joint error net of the two legs' A-population marginal bias?), and the sample (which corpus window, minimum instances per pair).
3. **The +0.05 rho buffer:** your terms apply it where realized lift exceeds the 1.53× charge. Fresh measurement puts NBA pts×threes lift at 1.47× (Nov 2: 1.58×) and NFL rec_yds×receptions at 1.30× realized vs 1.53× implied. Does the buffer still attach to pts×threes, and is lift (not rho) the governing comparison, as the NFL pair suggests (implied rho 0.52–0.54 vs realized rho 0.78, yet lift overcharged)?
4. **Gating split:** what, if anything, remains gated on the production key (your original terms put the n=200 settled shadow after promotion), and what is decidable now on replay evidence alone? Note the constraint: no production key exists, no shadow recorder is live, and both are Luc's decisions, so a ruling that requires the shadow to proceed is a ruling that waits.
5. **Judgment date:** your original date was **November 13, 2026**. Confirm it stands under the corrected test, or move it, with the corrected test specified either way. If the corrected test needs a measurement we have not run (e.g. a Population-A same-player instance build), name it and its inputs; the rebuilt evidence store persists (208,272 combos, 13,623 settled legs), so it is a rerun, not a rebuild.
6. **Kill rules, restated:** rewrite the per-pair kill criterion so it cannot fire on a Population-B artifact. State what evidence, on which population, permanently rejects a pair.

Out of scope for Part B: the by-pair split of the Direction 2 population grade (one ~10-minute replay rerun, still owed on our side), and NHL same-player pairs (goals×points lift 2.38× is mechanical containment, copula is the wrong shape; assists×goals is unmeasurable at n=48) — rule on them only if your corrected test changes their treatment.
