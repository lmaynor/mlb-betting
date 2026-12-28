# Neon Design Consult Ruling: Exact-Strike Pricing, Key-Number Correction, PROT Props, and Anchored Prop Ladders

Saved verbatim from the Gemini web UI consult, Dec 27, 2026 (conversation "Neon Consult Pack", Beezy.FYI NotebookLM notebook attached). Pack: ~/workspace/beezy/retro/neon-queue/2026-12-27-exact-strike-midpoint-and-prot-pricing.md (with Dec 27 addendum carrying Luc's prop-pricing ruling).

Provenance note (parent, Dec 27, 2026): the answering model was Gemini Neon throughout. Two in-progress generations at thinking level High were lost to browser resets and one attempt returned a "can't respond right now" error; the completed ruling below was delivered at thinking level Medium (UI showed "Neon Medium" at delivery) after a "continue" prompt. The ruling is complete and covers every question. If Luc wants a High-thinking re-run for the record, that is his call.

---

Neon Design Consult Ruling: Exact-Strike Pricing, Key-Number Correction, PROT Props, and Anchored Prop Ladders

Date: December 27, 2026

Governing scope: S2 (OPS-226) and control (OPS-223) RFQ leg pricing; Beezy.FYI prop ladder / ALT pricing architecture.

Note on execution: Nothing ships until Luc explicitly says go. All thresholds below are ready to copy into the build spec as written.

Part 2 Rulings (Questions 1–6)

Question 1: Adopt the Midpoint as Default?

Ruling: ADOPT (with bracket-gap and sport-scope guards).

When the direct line (N − 0.5) has fewer than 2 valid two-sided books, but both bracketing half-point lines (N − 1.5 and N + 0.5) are priced on the tape, price the leg at the midpoint of the two brackets' de-vigged consensus probabilities:

P̂(X ≥ N) = [P(over N − 1.5) + P(over N + 0.5)] / 2

Basis: On 93 live-tape NBA totals and spreads (Dec 26 pregame), the midpoint has virtually zero bias (mean +0.0003), MAE 0.0073, and 90th-percentile absolute error 0.0176; closing-data checks show MAE 0.0035 (NBA totals, n = 10) and 0.0039 (NFL totals, n = 24). For a binary Kalshi RFQ leg where the exact strike N maps strictly to book line N − 0.5 with no push, the midpoint error is bounded by half the difference between the two adjacent point masses, [P(X = N − 1) − P(X = N)] / 2.

Monotonicity invariant (hard fail-closed): Require P(over N − 1.5) > P(over N + 0.5). If the gap is ≤ 0, reject the constructed price as a stale/crossed-feed artifact.

Question 2: Book-Count Standard for a Constructed Price (and Single-Book Direct Lines)

Ruling: Require 1+ valid two-sided book per bracket (minimum 2 distinct books across the two brackets combined, or 1 book quoting both brackets simultaneously is acceptable ONLY if its quote is fresh and two-sided — see below), and USE the midpoint to corroborate or replace a 1-book direct line.

1. Bracketed construction (direct line absent):

Minimum standard: 1+ valid two-sided book on N − 1.5 AND 1+ valid two-sided book on N + 0.5 (matching Fact 4, where no demanded NBA total/spread strike had 2+ books on both brackets when the direct line was absent; requiring 2+ per side would recover ~0% of this bucket).

Cross-book preference: Prefer at least 2 distinct books across the two brackets combined when available; if both brackets come from the same single book, allow it in v1 only as a separate journaled sub-tier (constructed_single_book_bracket) so the Jan 20 read can isolate single-venue ladder error.

De-vigging rule: Strip vig with Power/log de-vig (matching the standing two-way de-vig standard) before averaging. Reject any bracket whose two-way overround exceeds 8.5%.

2. Direct line exists at exactly 1 valid two-sided book (32% of demanded totals, 18% of spreads):

When brackets also exist (1+ valid book per side): Compute the midpoint P̂_mid and compare it to the single direct book's de-vigged price P_direct,1.

If |P_direct,1 − P̂_mid| ≤ 0.015 (within ~2× live-tape MAE): corroborated — use P_direct,1 (tagged direct_1book_corroborated).

If |P_direct,1 − P̂_mid| > 0.015: fail-closed / reject the leg (likely a stale single-book print or feed mismatch). Do not blindly replace the direct book with the midpoint when they materially disagree.

When brackets do NOT exist: Leave the 1-book direct line unpriced for v1 (preserves the standing 2-valid-book integrity rule against lone stale prints).

Question 3: Key-Number Correction

Ruling: DO NOT activate a key-number correction in NBA v1; adopt a bracket-gap circuit breaker + pre-registered football key-number spec before NFL/NCAAF exposure goes live.

(a) Trigger: Use a hybrid trigger once football is in scope:

Primary structural trigger (football margins): Fixed key-number list {3, 4, 7, 10} (plus secondary monitor {6, 14}).

General data-driven trigger (all sports/totals): Bracket gap G = P(over N − 1.5) − P(over N + 0.5) > 0.045 (note: NBA tape median gap is 0.023, 90th pct 0.050).

(b) Split rule (when triggered on football key numbers):

Replace the midpoint with a historical landing-mass ratio split:

P̂(X ≥ N) = P(over N + 0.5) + G · w_N / (w_{N−1} + w_N)

where w_k is the empirical pre-game point-mass landing frequency at margin/total k (e.g., NFL margin 3 carries ~15.5% mass vs ~3% at margin 2, so the midpoint understates the favorite's cover probability across 3 by roughly half the spike's excess).

Fallback when w_k is unmeasured for a strike: Assign the asymmetry conservatively against our side (against the maker/taker direction we are quoting/buying), bounded inside [P(over N + 0.5), P(over N − 1.5)].

Required measurement before enabling football spreads: Commission one clean pregame NFL spread ladder measurement on held data (the TEN@LV Dec 27 in-game ladder showing gap 0.106 at 3 is noisy and suggestive only; do not set a live football threshold from it).

(c) Does it bind in NBA today? No. In NBA totals and spreads, median gap is 0.023 and live-tape midpoint bias is +0.0003 (MAE 0.0073). Adding a key-number split in NBA would fit noise. NBA guardrail only: if gap > 0.075 on an NBA total/spread (above the measured tape max of 0.073), reject the constructed price as likely corrupt/stale.

Question 4: Scope — Team Totals, Period Totals, and Player Props

(a) Team totals & period totals: ADOPT the exact same midpoint construction and book-count/staleness rules from Questions 1–2 and 6. The arithmetic is identical; the thinner ladders simply mean fewer strikes will have both brackets present, which is safe under fail-closed rules.

(b) Player props: REJECT the 1-point bracket midpoint construction for player props (adjacent rungs sit ~5 points apart on exchanges; averaging across 5 points is distributional interpolation, not a bracket identity). Replacement: the anchored distribution construction ruled in the Part 3 Addendum below.

Question 5: PROT Variant Pricing

Ruling: CONDITIONAL ADOPT for v1 with a starter/bench split for P(C) and a hard P(C) ceiling; confine PROT pricing to leg-fair adjustment only (no binary-settlement rewrite required inside the basket formula, provided the leg fair reflects expected payout).

Algebra verification (Fact 5): Let F be the plain pre-tip fair probability and C be the event that the player enters in the 1H, does not return after halftime (including OT), and has not hit the threshold. Under rules_secondary, the contract resolves to the pre-tip fair price F_pretip in event C (and settles on actual stats otherwise). Taking expectations at pre-tip where F_pretip ≈ F:

F_PROT,Yes = F + P(C) · F_pretip ≈ F · (1 + P(C))

(Note: verify cap F_PROT,Yes ≤ 1.0, and strictly note that in the plain twin's rules_secondary, the never-plays branch is handled separately — both plain and PROT must be evaluated conditioned on the player actually entering the game in 1H.)

Allowed P(C) parameterization for v1: Use a starter/bench split (not a flat league constant, which misprices bench rotation players vs starters, and not an unvalidated per-player model). Estimate P(C_starter) and P(C_bench) empirically from historical NBA boxscores/PBP (minutes in 1H > 0, minutes in 2H = 0) stratified by threshold region or conservative unconditional upper bound for starters vs bench.

Hard P(C) ceiling: Leave any PROT leg unpriced if P(C) > 0.08 (8%) or if the player carries a questionable/minutes-restriction/injury-return tag (where 2H exit risk spikes well above baseline rotation noise).

Fractional settlement inside the basket fair math: In a multi-leg combo, a voided/fair-price leg behaves in expectation like multiplying the combo payout by F_pretip on that leg (assuming independence between the injury exit event C and other legs in the combo). Therefore, replacing the leg's plain fair F with F_PROT,Yes = F(1 + P(C)) preserves the expected-value math for the basket only when the player's 2H exit is uninformative about the other legs' outcomes. Exclusion guard: Do not price PROT legs inside same-game baskets that also carry a teammate's usage/minutes/points prop or team total (where a key player exiting at halftime positively correlates with teammate stats and negatively correlates with team total).

Question 6: Guardrails (Staleness & Journaling)

Ruling:

1. Staleness bound: The constructed leg's effective staleness is the maximum (worst) age of the two bracketing lines:

age_constructed = max(age_{N−1.5}, age_{N+0.5})

Apply the exact same standing per-leg staleness limit to age_constructed. Additionally, require synchronization: |ts_{N−1.5} − ts_{N+0.5}| ≤ 120 seconds so a moving line does not produce a torn bracket.

2. Mandatory journal flags: Yes. Every constructed leg must write the following structured tags to the decision journal so the Jan 20 read can cleanly slice performance:

price_source: direct_2book | direct_1book_corroborated | midpoint_bracket | midpoint_single_book_bracket | anchored_dist_prop | prot_adjusted

bracket_gap (numeric, for midpoint constructions)

max_bracket_age_sec and bracket_sync_delta_sec

key_number_flag (boolean)

prot_p_c (numeric, for PROT legs)

Part 3 Addendum Rulings (Prop Ladder Construction & ALT Consequence)

Addendum (a): The Anchoring Method

Ruling: ADOPT Method (i) — Hard Anchor-Shift at the Main Line (shape-only model), with the anchor winning outright at the main line.

Construction: Take the sanctioned player-stat count distribution D_model(x), shift its location parameter (or log-rate / logit intercept, preserving dispersion/shape) so that the shifted distribution's cumulative probability at the de-vigged multi-book main line exactly equals the market consensus:

P_anchored(X > L_main) = P_mkt,devig(X > L_main)

Read every off-main ladder strike L off P_anchored(X > L).

Why Method (i) beats Method (ii) (strike-by-strike blend):

1. Zero internal arbitrage / monotonicity guarantee: Shifting one coherent discrete distribution strictly preserves P(X > L1) > P(X > L2) across all strikes. Strike-by-strike blending between a model and sparse exchange rungs frequently introduces crossing/non-monotone steps and artificial bumps between quoted rungs.

2. Honors the empirical record: Across the program's probability audits (Nov 24 audit, MOD-04 backtests, OPS-193), no prop family beats the market consensus head-on at the main line. Letting the model pull the main-line anchor away from market consensus injects documented noise directly into the anchor that feeds every rung.

What happens when anchor and model disagree at the main line: The anchor wins outright at the main line for RFQ ladder pricing (c = 0 at the anchor itself). If the raw model disagrees with the main line by more than a sanity bound (e.g., |P_model − P_mkt| > 0.10), log an anchor_model_divergence flag in the journal (useful for diagnostics/monitoring without contaminating the ladder fair).

Addendum (b): Which Families Are Sanctioned for v1

Ruling: Split into 3 tiers — Sanctioned (3), Unpriced / Blocked (3).

Rebounds (81,750 legs) — SANCTIONED (Tier 1) — MOD-REB-v2 with mandatory Beta calibration (b ≈ 0.31–0.33); never consume raw probabilities. Best Tier-2 record in the program, blend uplift across [0.15, 0.40].

Assists (54,004 legs) — SANCTIONED (Tier 1) — MOD-AST-v2 (NOT MOD-52, which graded BELOW BAR on frozen holdout). Passes every Tier-2 bar as a calibrated distribution source (c* = 0.21).

Made Threes (67,985 legs) — SANCTIONED (Tier 1) — MOD-3PM-v2 (NOT MOD-43, which is ungraded due to player-ID crosswalk defect). Passes every Tier-2 bar (c* = 0.26) and is the only family with an OPS-193 executable claim (+4.58% [+3.15, +5.96]).

Points (207,066 legs) — UNPRICED (Blocked in v1) — Reject using the incumbent points distribution for ladder shape today. MOD-46 failed decisively (LL diff +0.0246, slope 0.179, ECE 0.0807), and the incumbent is already demoted to LEVEL-ONLY under MOD-02 — a level-only model has no sanctioned shape to price off-main rungs. Re-evaluate only after a calibrated points distribution passes Tier-2 holdout calibration.

Combos (PRA/PR/PA/RA + PROT) — UNPRICED (Blocked in v1) — MOD-02 holds combo weights at 0 until MOD-03's joint model earns weight back. Do not construct combo ladders by summing three independent marginals.

Steals, Blocks, Stocks & Small Families — UNPRICED (Blocked in v1) — Blocks failed OPS-193 entirely below zero (-2.86%), steals is an unders-only lead, and no sanctioned distribution model of record exists.

Addendum (c): The Tail Guard

Ruling: Dual guard (probability band + strike-distance cap), wider than the taker funnel because the requester chooses — with a single-exchange rung witness check.

1. RFQ Maker Tail Guard (wider than taker's 0.15–0.85):

Probability band: Admit strikes whose anchored fair falls in [0.08, 0.92] (reject < 0.08 or > 0.92 where discrete tail variance and 1-cent tick quantization dominate edge).

Strike-distance cap: Reject any strike more than ±1.5σ (or ±2 standard rungs for count stats) from the main line anchor — specifically:

Rebounds / Assists: max ±3.0 from main line (e.g., Brandon Miller AST main 3.5: 5.5 at fair ~0.17 is ADMITTED; 7.5 at fair ~0.065 is BLOCKED by both the 0.08 probability floor and the ±3.0 distance cap).

Made Threes: max ±2.0 from main line.

Interaction with taker funnel: The standing [0.15, 0.85] guard remains strictly unchanged for the taker funnel (where we choose to hit a posted price). In the RFQ maker context, we quote our fair and the requester chooses, justifying [0.08, 0.92] only under the distance cap and journal tagging.

2. Lone Exchange Rung as Witness (Kevin Huerter Example 2: main 9.5, NovigP 14.5 at 0.201):

A single exchange rung is never used to pull or fit the anchor/shape.

It may serve as a veto-only sanity witness when present:

If |P_anchored − P_witness| ≤ 0.04: pass (corroborated).

If |P_anchored − P_witness| > 0.04: veto (leave unpriced) and log witness_disagreement. Do not shrink toward the lone rung.

Addendum (d): Anchor Validity

Ruling: Keep the standing 2+ valid two-sided book rule on the main line anchor; leave anchorless ladder-only players unpriced in v1.

1. Minimum books on main line anchor: 2+ valid two-sided books (matching the join's standing rule). Because the anchor feeds every rung on the player's ladder, loosening the anchor to 1 book propagates single-book errors across 5–10 strikes simultaneously.

2. Freshness: Same standing per-leg staleness bound on the main line consensus timestamp at decision time.

3. Anchorless players (no main line, only 1–2 exchange rungs): Stay unpriced. A single deep exchange ladder (e.g., Novig's own rungs) is not an acceptable anchor substitute in v1 — without a multi-book main-line consensus, there is no independent reference to strip vig accurately or guard against stale/mispriced exchange prints.

The ALT Consequence (Luc: "which would inform ALT")

Ruling: Same anchored mathematical construction; DIFFERENT execution/risk guards for RFQ maker vs. ALT taker.

1. Shared core: Both Kalshi RFQ prop legs and sportsbook/exchange ALT lines are the same mathematical object (a strike away from the main line) and must use the same anchored distribution engine (MOD-REB-v2 Beta-calibrated, MOD-AST-v2, MOD-3PM-v2, hard-anchored to the 2+ book de-vigged main line).

2. Why the guards must differ:

RFQ Maker (passive quoting): We publish our fair; the requester takes the opposite side. Wider probability band [0.08, 0.92], 2+ book main-line anchor, veto-only witness check.

ALT Taker (hitting posted lines, e.g., LAD-04): We pay a posted price and carry full adverse-selection/winner's-curse risk when hitting outliers. ALT taker must keep the stricter guards:

Probability band stays at [0.15, 0.85] (no deep tails).

Minimum 4 two-sided books on the main line anchor (or 3+ two-way books directly at the ALT rung itself for direct ALT consensus).

Require out-of-sample tail calibration certification (ECE ≤ 0.015 inside the fired slice) before any live capital fires.

3. Retroactive reading of LAD-04: LAD-04's failure (rebounds pooled -14.0%, tail overprediction +7.1pp; points -10.9%; threes -0.5% on +200 rungs) indicted unanchored raw model tails, not necessarily anchored distributional shape. Because LAD-04 fed raw unanchored distributions into +200 longshots, any location bias at the main line compounded dramatically into the tail. However, LAD-04 does not clear anchored ALT taker betting automatically: it establishes that the re-test of LAD-04 using the anchored construction must be run on banked snapshots before any ALT taker lane goes live.
