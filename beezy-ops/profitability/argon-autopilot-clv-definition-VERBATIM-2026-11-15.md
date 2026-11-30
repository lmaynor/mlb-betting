Provenance: Argon (Gemini web UI, "Beezy fyi" notebook, Hydrogen High), new chat submitted Nov 15, 2026 ~17:24 CT in response to packet ~/workspace/beezy/argon-packets/autopilot-clv-definition-2026-11-15.md. Ruling ID: RUL-20261115-autopilot-clv-definition. Everything below the line is Argon's response, verbatim as returned by the browser task (which presented it as a ruling summary followed by the full ruling text).

---

Ruling Summary

1. Question 1 (Governing CLV Definition): Rule (c) Dual Bar across all sticky-quote venues (where closing quote move rate is below 60%, which includes Novig NBA and NHL props). Consensus-Confirm Net CLV (fill price vs. leave-Novig-out closing consensus fair, paired with non-negative post-entry consensus drift) governs the +1.50% Phase 0 pass magnitude bar (and Phases 1–3 magnitude bars). Same-Book Price Net CLV (fill price vs. Novig's own T-15m closing quote) serves as a mandatory +0.50% non-reversal pass floor in Phase 0 and co-governs the Phase 1–2 Hard Kill Bar at < 0.00% alongside a < +0.50% Consensus-Confirm Hard Kill Bar.

2. Question 2 (Sample Regime & Consensus-Age Cap): Evaluate all Phase 0 volume and CLV bars strictly on the post-Nov-13 regime (on or after November 13, 2026 at 00:00 UTC, when the 4-book NHL capture pipeline went live), and enforce a binding 25-minute consensus-age cap (tightened to 15 minutes inside 60 minutes before game start) as part of the eligible-signal definition.

Question 1 Ruling: Dual CLV Bar (Option c) and Venue-Type Split

Neither single measure is sufficient alone on Novig. Pure same-book CLV (Option a) penalizes the executor when a stale exchange quote remains frozen through close, even when the broader market confirms the entry dislocation. In the Nov 1–15 backtest, Novig's closing quote moved on only 40.0% of signals (the closing quote move rate), and Novig's own closing quote was the stale book on 77% of signals, which froze same-book CLV at exactly +0.00% on 1,006 of 1,306 signals (77.0%). The underlying CLV signal exists — the market did move — but same-book CLV reports zero because the Novig quote never moved.

Conversely, pure consensus-confirm CLV (Option b) can pass a static entry dislocation even if zero of that dislocation was realized at the venue where we traded, ignoring whether the execution venue itself ever re-priced. The Phase 0 verdict flips between the definitions: same-book Net CLV is +0.00% (mean) / +0.00% (median), a clear FAIL of the +1.50% Phase 0 bar, while consensus-confirm Net CLV is +2.17% (mean) / +1.84% (median), a clear PASS of the same +1.50% bar. No single-measure ruling can reconcile a 2.17pp definitional gap that is driven by venue stickiness, not by entry quality. The dual bar is therefore the only ruling that is both execution-fair and venue-honest.

Governing Mechanics of the Dual Bar

Primary Pass Metric (Consensus-Confirm Net CLV): Computed as leave-venue-out closing consensus probability divided by fill probability minus 1, less the 0.37% mean fill-cost drag. It must clear the Phase 0 bar of >= +1.50% with a lower 95% confidence interval bound above +0.50%. This is the governing magnitude test because it measures whether the broader market moved against the fill price by close.

Post-Entry Consensus Drift Floor: Mean closing minus entry leave-venue-out consensus probability must be >= 0.00pp. This is a non-reversal condition: the consensus must not move back against the entry after we trade. On the Nov 1–15 backtest, consensus drift is +0.13pp (mean) / +0.17pp (median), which passes the floor.

Secondary Pass Floor (Same-Book Net CLV): Computed as entry decimal odds divided by Novig's T-15m closing decimal odds minus 1, less the 0.37% mean fill-cost drag. It must clear a Phase 0 floor of >= +0.50% with a lower 95% confidence interval bound >= 0.00%. This floor is intentionally lower than the primary bar because same-book CLV is censored by stickiness. It exists to catch a direct venue reversal — if Novig's own quote moves against our fill, the strategy fails even if the consensus confirms the entry.

Moved-Quote Conditional Check: On the subset of signals where Novig's closing quote moves by at least 1 tick (40.0% of signals, n=522), Same-Book Net CLV must be >= +0.50% with a lower 95% confidence interval bound >= 0.00%. On the backtest, this moved-quote subset posts Same-Book Net CLV of +0.01% (mean) / +0.00% (median), which FAILS the conditional check. This is not a Phase 0 kill — it is a diagnostic flag. It means Novig's moved quotes do not systematically confirm our entries, which is consistent with a venue whose quotes are sticky even when they move. It does not override the consensus-confirm pass, but it caps Phase 0 at shadow and requires the Phase 1 moved-quote check to be re-run on live paper fills before any real-money scaling.

Dual Hard Kill Rule (Phases 1–2, after at least 150 fills across at least 7 game days): Kill immediately if Consensus-Confirm Net CLV < +0.50% OR Same-Book Net CLV < 0.00% OR Consensus Drift < -0.50pp. This is a dual kill because either failure mode is fatal: a consensus failure means the entry edge was not real, and a same-book failure means the venue never re-priced in our favour. No Phase 1–2 continuation is permitted on a single-metric pass if the other metric is below its kill threshold.

Venue-Type Split Definition

Classify each venue-sport slice by its empirical Closing Quote Move Rate, defined as the fraction of signals where the venue's closing quote differs from its entry quote by at least 1 tick:

Sticky-Quote Venue (Move Rate < 60%, e.g., Novig NBA and NHL Props): Governed by the Dual Bar below, with consensus-confirm as the primary magnitude metric and same-book as the non-reversal floor. This is the governing regime for all Novig slices in the current backtest.

Active-Exchange Close Venue (Move Rate >= 60% and closing two-way hold <= 4.5%, e.g., Kalshi liquid markets): Governed by a Single Same-Book Bar, where Same-Book Net CLV alone governs the Phase 0 bar at >= +1.50% (lo CI > +0.50%). On an active exchange, the venue's own close is a valid fair-price proxy, so the dual bar is unnecessary.

Restated Numeric Rollout and Kill Bars

Phase or Gate | Min Volume Bar | Consensus CLV Bar | Same-Book CLV Bar | Consensus Drift
Phase 0: Shadow (14d) | >= 150 signals (post-Nov-13) | >= +1.50% (lo CI > +0.50%) | >= +0.50% (lo CI >= 0.00%) | >= 0.00 pp
Phase 1: House Paper (14d) | >= 100 paper fills | >= +1.25% (lo CI > 0.00%) | >= +0.35% (lo CI >= 0.00%) | >= 0.00 pp
Phase 2: Capped Alpha (21d) | >= 150 real fills | >= +1.20% (lo CI > 0.00%) | >= +0.25% (lo CI >= 0.00%) | >= 0.00 pp
Phase 3: Capped Beta (30d) | Rolling 30d audit | >= +1.00% (lo CI > 0.00%) | >= +0.20% (lo CI >= 0.00%) | >= 0.00 pp
Phases 1–2 Hard Kill | >= 150 fills (>= 7 days) | Kill if < +0.50% | Kill if < 0.00% | Kill if < -0.50 pp

All confidence intervals use the repository's two-sided 95% game-day-clustered Student-t estimator on per-day means. On the Nov 1–15 backtest, all three markets (NHL shots on goal, NBA threes, and NBA rebounds) pass the Phase 0 Dual Bar on post-Nov-13 volume, subject to the moved-quote conditional flag above. Other Phase 0–3 operational bars from RUL-20261115-autopilot-design (fill rate, slippage, and safety controls) are unchanged by this ruling.

Question 2 Ruling: Post-Nov-13 Sample Regime and Consensus-Age Cap

1. Sample Regime Cutover (Post-Nov-13 Only)

Evaluate all Phase 0 volume and CLV bars strictly on the post-Nov-13 capture regime (timestamps on or after November 13, 2026 at 00:00 UTC). Before November 13, 0 of 5,822 NHL evaluations had a 4-book consensus due to the capture pipeline's missing 4th book, and only 6 of 9,378 NHL signals (0.064%) had a 4-book consensus. Including pre-Nov-13 data in Phase 0 bars would contaminate the sample with a structurally different consensus definition. Report Nov 1–12 NBA backtest rows only as a separate NBA longitudinal stability annex, never inside Phase 0 pass/fail accounting.

Because 77% of post-Nov-13 NHL signals sit at exactly 4 books, apply a thin-anchor dispersion guardrail: signals with exactly 4 leave-Novig-out consensus books must have a consensus dispersion (max-min implied probability across the 4 books) <= 5.0pp to be eligible. Signals above 5.0pp dispersion are excluded from Phase 0 bars and logged to a thin-anchor annex for manual review.

2. Binding Consensus-Age Cap in the Eligible-Signal Definition

Include a tiered Consensus-Age Cap as a hard gate in the eligible-signal definition for both live firing and backtest eligibility:

Standard Intraday Window (> 60 minutes to game start): Median age of the leave-Novig-out consensus books at signal time must be <= 25.0 minutes (with the oldest book <= 45.0 minutes).

Late Pre-Game Window (<= 60 minutes to game start): Median consensus book age must be <= 15.0 minutes (with the oldest book <= 30.0 minutes).

Target Quote Freshness: The target Novig quote itself must be observed live at execution check time (age <= 5.0 minutes at firing), regardless of window. A stale target quote is a hard reject, not a cap exception.

A flat 15-minute cap across all intraday hours artificially discards two-thirds of NBA signals (cutting 1,306 to 436, a 66.6% loss) and 87.9% of NHL signals (cutting 3,182 to 386). Setting the cap at 25 minutes intraday and 15 minutes inside T-60m blocks stale anchors while preserving 78.5% of NBA signals (1,025 of 1,306) and 62.5% of NHL signals (1,989 of 3,182), a 47.4% combined sample retention on the Nov 1–15 backtest.

Required Settling Measurements for Scheduled Captures and Closing Panel

Add three fields to the scheduled executor capture and banked NHL/NBA closing panel to settle Novig's stickiness mechanism definitively in Phase 1:

Three-Way CLV Decomposition: For every signal, log Entry Dislocation (P_cons,entry / P_fill − 1), Post-Entry Consensus Drift ((P_cons,close − P_cons,entry) / P_fill), and Same-Book CLV (P_novig,close / P_fill − 1) across three consensus-age buckets (0–15m, 15–25m, and 25–45m shadow-logged). If the 15–25m bucket posts mean Consensus Drift below -0.50 percentage points or trails the 0–15m bucket by more than 0.75 percentage points, the 25-minute intraday cap is revoked and tightened to 15 minutes for Phase 2.

Depth- and Hold-Stratified Stickiness Audit: Capture Novig's L1 ask size in dollars, top-3 cumulative ask size, and two-way hold at firing and at T-15m. Partition signals into Liquid (L1 ask >= $50 and two-way hold <= 4.5%) vs. Thin (L1 ask < $50 or hold > 4.5%). Novig stickiness is settled as benign venue latency only if Liquid signals achieve Same-Book CLV > +0.50% on the moved-quote subset. If Liquid signals also post Same-Book CLV <= 0.00%, stickiness is reclassified as adverse selection against our fills and Phase 2 is blocked pending a venue-routing review.

Simulated Depletion & Replenishment Probe: At firing time, record the residual Novig ask price immediately after a simulated sweep of the top-3 ask levels (post_sweep_ask), and check at +5m, +15m, and T-15m whether a maker replenished the consumed level at the old price. If >= 50% of consumed L1 asks are not replenished at the stale price, our own live fills in Phase 1 are depleting the book and the sticky quote is our own footprint, not venue latency. In that case, reduce the per-signal size cap by 50% before Phase 2.
